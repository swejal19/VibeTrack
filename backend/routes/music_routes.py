import logging

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from db import get_cursor, rollback_quietly
from services.itunes_service import (
    DEFAULT_LIMIT,
    ItunesSearchError,
    ItunesTimeoutError,
    search_itunes_tracks,
)

logger = logging.getLogger(__name__)

music_bp = Blueprint("music_bp", __name__)

SUPPORTED_LANGUAGES = ["english", "hindi", "punjabi", "spanish", "tamil", "korean"]


def _clean_text(value, max_len):
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned[:max_len] if cleaned else None


def _clean_url(value, max_len=1024):
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    if not cleaned or not (cleaned.startswith("https://") or cleaned.startswith("http://")):
        return None
    return cleaned[:max_len]


@music_bp.route("/recommendations", methods=["GET"])
@jwt_required()
def get_recommendations():
    emotion = (request.args.get("emotion") or "neutral").strip().lower()
    language = (request.args.get("language") or "").strip().lower()

    default_country = current_app.config.get("ITUNES_COUNTRY", "US")
    limit = int(current_app.config.get("ITUNES_SEARCH_LIMIT", DEFAULT_LIMIT))

    try:
        tracks = search_itunes_tracks(
            emotion=emotion,
            language=language,
            limit=limit,
            default_country=default_country,
        )
    except ItunesTimeoutError:
        return jsonify({"error": "Music search timed out. Please try again."}), 504
    except ItunesSearchError:
        return jsonify({"error": "Music recommendations are temporarily unavailable."}), 502

    return jsonify({
        "emotion": emotion,
        "language": language or "all",
        "source": "itunes",
        "tracks": tracks,
    }), 200


@music_bp.route("/like-song", methods=["POST"])
@jwt_required()
def like_song():
    data = request.get_json(silent=True) or {}

    user_id = int(get_jwt_identity())
    raw_track_id = data.get("track_id")
    if not isinstance(raw_track_id, str) or not raw_track_id.strip():
        return jsonify({"error": "Missing track_id"}), 400

    track_id = raw_track_id.strip()
    if len(track_id) > 255:
        return jsonify({"error": "Invalid track_id"}), 400

    track_name = _clean_text(data.get("track_name"), 255)
    artist_name = _clean_text(data.get("artist_name"), 255)
    album_name = _clean_text(data.get("album_name"), 255)
    artwork_url = _clean_url(data.get("artwork_url"), 1024)
    preview_url = _clean_url(data.get("preview_url"), 1024)
    track_url = _clean_url(data.get("track_url"), 1024)

    try:
        with get_cursor() as (conn, cursor):
            try:
                cursor.execute(
                    """
                    INSERT IGNORE INTO liked_songs (
                        user_id, track_id, track_name, artist_name,
                        album_name, artwork_url, preview_url, track_url
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        user_id,
                        track_id,
                        track_name,
                        artist_name,
                        album_name,
                        artwork_url,
                        preview_url,
                        track_url,
                    ),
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


@music_bp.route("/liked-songs", methods=["GET"])
@jwt_required()
def get_liked_songs():
    user_id = int(get_jwt_identity())

    try:
        with get_cursor() as (_conn, cursor):
            cursor.execute(
                """
                SELECT track_id, track_name, artist_name, album_name,
                       artwork_url, preview_url, track_url, liked_at
                FROM liked_songs
                WHERE user_id = %s
                ORDER BY liked_at DESC
                """,
                (user_id,),
            )
            rows = cursor.fetchall()

        liked_songs = [
            {
                "track_id": row[0],
                "track_name": row[1],
                "artist_name": row[2],
                "album_name": row[3],
                "artwork_url": row[4],
                "preview_url": row[5],
                "track_url": row[6],
                "liked_at": row[7].strftime("%Y-%m-%d") if row[7] else None,
            }
            for row in rows
        ]

        return jsonify({"liked_songs": liked_songs}), 200
    except Exception as exc:
        logger.exception("DB fetch error in get_liked_songs: %s", type(exc).__name__)
        return jsonify({"error": "Failed to fetch liked songs"}), 500


@music_bp.route("/liked-songs/<string:track_id>", methods=["DELETE"])
@jwt_required()
def remove_liked_song(track_id):
    user_id = int(get_jwt_identity())

    try:
        with get_cursor() as (conn, cursor):
            try:
                cursor.execute(
                    "DELETE FROM liked_songs WHERE user_id = %s AND track_id = %s",
                    (user_id, track_id),
                )
                conn.commit()
            except Exception:
                rollback_quietly(conn)
                raise

        return jsonify({"message": "Song removed successfully"}), 200
    except Exception as exc:
        logger.exception("DB delete error in remove_liked_song: %s", type(exc).__name__)
        return jsonify({"error": "Failed to remove song"}), 500
