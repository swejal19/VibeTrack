import logging

import requests
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from db import get_cursor, rollback_quietly
from routes.spotify_oauth import get_valid_spotify_token, spotify_request_with_retry

logger = logging.getLogger(__name__)

spotify_bp = Blueprint("spotify_bp", __name__)

SPOTIFY_SEARCH_URL = "https://api.spotify.com/v1/search"

EMOTION_TO_GENRE = {
    "happy": "pop upbeat",
    "sad": "acoustic chill",
    "angry": "rock metal",
    "fear": "ambient",
    "surprise": "dance electronic",
    "disgust": "indie lo-fi",
    "neutral": "soft instrumental",
}

SUPPORTED_LANGUAGES = ["english", "hindi", "punjabi", "spanish", "tamil", "korean"]

LANGUAGE_QUERY_MAP = {
    "english": "",
    "hindi": "hindi bollywood",
    "punjabi": "punjabi sidhu moose wala ap dhillon karan aujla",
    "spanish": "reggaeton latin",
    "tamil": "tamil kollywood",
    "korean": "kpop",
    "french": "french chanson",
}


@spotify_bp.route("/recommendations", methods=["GET"])
@jwt_required()
def get_recommendations():
    user_id = int(get_jwt_identity())
    access_token, err = get_valid_spotify_token(user_id)

    if err == "not_connected":
        return jsonify({"error": "Spotify not connected for this user"}), 400
    if err == "not_configured":
        return jsonify({"error": "Spotify integration is not configured"}), 503
    if err == "refresh_failed":
        return jsonify({"error": "Spotify session expired. Please reconnect."}), 401

    emotion = (request.args.get("emotion") or "neutral").strip().lower()
    language = (request.args.get("language") or "").strip().lower()

    genre = EMOTION_TO_GENRE.get(emotion, "pop")
    lang_keywords = LANGUAGE_QUERY_MAP.get(language, "")
    query = f"{genre} {lang_keywords}".strip()

    try:
        response = spotify_request_with_retry(
            "GET",
            SPOTIFY_SEARCH_URL,
            params={"q": query, "type": "track", "limit": 18},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if response.status_code == 401:
            refreshed_token, refresh_err = get_valid_spotify_token(user_id, force_refresh=True)
            if refresh_err:
                return jsonify({"error": "Spotify session expired. Please reconnect."}), 401
            response = spotify_request_with_retry(
                "GET",
                SPOTIFY_SEARCH_URL,
                params={"q": query, "type": "track", "limit": 18},
                headers={"Authorization": f"Bearer {refreshed_token}"},
            )
    except requests.Timeout:
        return jsonify({"error": "Spotify request timed out"}), 504
    except requests.RequestException as exc:
        logger.warning("Spotify recommendations request failed: %s", type(exc).__name__)
        return jsonify({"error": "Spotify service unavailable"}), 502

    if response.status_code == 429:
        return jsonify({"error": "Spotify rate limit reached. Please try again shortly."}), 429
    if response.status_code != 200:
        logger.warning("Spotify search API returned status %s", response.status_code)
        return jsonify({"error": "Spotify request failed"}), 502

    data = response.json().get("tracks", {}).get("items", [])
    tracks = []

    for item in data:
        artists = item.get("artists") or []
        album_images = (item.get("album") or {}).get("images") or []
        external_urls = item.get("external_urls") or {}
        tracks.append({
            "id": item.get("id"),
            "name": item.get("name"),
            "artist": artists[0]["name"] if artists else "Unknown Artist",
            "image": album_images[0]["url"] if album_images else "",
            "preview": item.get("preview_url"),
            "url": external_urls.get("spotify", ""),
        })

    return jsonify({
        "emotion": emotion,
        "language": language or "all",
        "tracks": tracks,
    }), 200


@spotify_bp.route("/like-song", methods=["POST"])
@jwt_required()
def like_song():
    data = request.get_json(silent=True) or {}

    user_id = int(get_jwt_identity())
    raw_song_id = data.get("song_id")
    raw_song_name = data.get("song_name")

    if not isinstance(raw_song_id, str) or not raw_song_id.strip():
        return jsonify({"error": "Missing song_id"}), 400

    song_id = raw_song_id.strip()
    if len(song_id) > 255:
        return jsonify({"error": "Invalid song_id"}), 400

    song_name = raw_song_name.strip()[:255] if isinstance(raw_song_name, str) else None

    try:
        with get_cursor() as (conn, cursor):
            try:
                cursor.execute(
                    """
                    INSERT IGNORE INTO liked_songs (user_id, song_id, song_name)
                    VALUES (%s, %s, %s)
                    """,
                    (user_id, song_id, song_name),
                )
                conn.commit()
                if cursor.rowcount == 0:
                    return jsonify({"message": "Song already liked"}), 200
                return jsonify({"message": "Song liked successfully"}), 201
            except Exception:
                rollback_quietly(conn)
                raise
    except Exception as exc:
        logger.exception("DB insert error in like_song: %s", type(exc).__name__)
        return jsonify({"error": "Failed to like song"}), 500


@spotify_bp.route("/liked-songs", methods=["GET"])
@jwt_required()
def get_liked_songs():
    user_id = int(get_jwt_identity())

    try:
        with get_cursor() as (_conn, cursor):
            cursor.execute(
                "SELECT song_id, song_name, liked_at FROM liked_songs WHERE user_id = %s ORDER BY liked_at DESC",
                (user_id,),
            )
            rows = cursor.fetchall()

        liked_songs = [
            {
                "song_id": row[0],
                "song_name": row[1],
                "liked_at": row[2].strftime("%Y-%m-%d") if row[2] else None,
            }
            for row in rows
        ]

        return jsonify({"liked_songs": liked_songs}), 200
    except Exception as exc:
        logger.exception("DB fetch error in get_liked_songs: %s", type(exc).__name__)
        return jsonify({"error": "Failed to fetch liked songs"}), 500


@spotify_bp.route("/liked-songs/<string:song_id>", methods=["DELETE"])
@jwt_required()
def remove_liked_song(song_id):
    user_id = int(get_jwt_identity())

    try:
        with get_cursor() as (conn, cursor):
            try:
                cursor.execute(
                    "DELETE FROM liked_songs WHERE user_id = %s AND song_id = %s",
                    (user_id, song_id),
                )
                conn.commit()
            except Exception:
                rollback_quietly(conn)
                raise

        return jsonify({"message": "Song removed successfully"}), 200
    except Exception as exc:
        logger.exception("DB delete error in remove_liked_song: %s", type(exc).__name__)
        return jsonify({"error": "Failed to remove song"}), 500
