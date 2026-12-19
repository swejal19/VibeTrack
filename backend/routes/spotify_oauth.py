import base64
import hashlib
import logging
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import requests
from flask import Blueprint, current_app, jsonify, redirect, request
from flask_jwt_extended import decode_token, get_jwt_identity, jwt_required

from db import get_cursor, rollback_quietly

logger = logging.getLogger(__name__)

spotify_oauth_bp = Blueprint("spotify_oauth_bp", __name__)

SPOTIFY_AUTH_URL = "https://accounts.spotify.com/authorize"
SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"
SPOTIFY_ME_URL = "https://api.spotify.com/v1/me"
SPOTIFY_SCOPES = "user-read-private user-read-email user-top-read playlist-read-private"
OAUTH_STATE_TTL_MINUTES = 10
REQUEST_TIMEOUT_SECONDS = 10
TOKEN_EXPIRY_LEEWAY_SECONDS = 60
MAX_RETRY_AFTER_SECONDS = 3

# Per-user refresh locks prevent concurrent requests from double-refreshing the same token.
_refresh_locks_guard = threading.Lock()
_refresh_locks = {}


def _get_user_refresh_lock(user_id):
    with _refresh_locks_guard:
        lock = _refresh_locks.get(user_id)
        if lock is None:
            lock = threading.Lock()
            _refresh_locks[user_id] = lock
        return lock


def _get_spotify_credentials():
    client_id = str(current_app.config.get("SPOTIFY_CLIENT_ID") or "").strip()
    client_secret = str(current_app.config.get("SPOTIFY_CLIENT_SECRET") or "").strip()
    redirect_uri = str(current_app.config.get("SPOTIFY_REDIRECT_URI") or "").strip()
    return client_id, client_secret, redirect_uri


def _is_spotify_configured():
    client_id, client_secret, redirect_uri = _get_spotify_credentials()
    return bool(client_id and client_secret and redirect_uri)


def _hash_state(raw_state):
    return hashlib.sha256(raw_state.encode("utf-8")).hexdigest()


def _utc_now_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _store_oauth_state(user_id, raw_state):
    now = _utc_now_naive()
    expires_at = now + timedelta(minutes=OAUTH_STATE_TTL_MINUTES)
    state_hash = _hash_state(raw_state)

    with get_cursor() as (conn, cursor):
        try:
            cursor.execute("DELETE FROM oauth_states WHERE expires_at < %s", (now,))
            cursor.execute(
                """
                INSERT INTO oauth_states (state_hash, user_id, expires_at)
                VALUES (%s, %s, %s)
                """,
                (state_hash, int(user_id), expires_at),
            )
            conn.commit()
        except Exception:
            rollback_quietly(conn)
            raise


def _consume_oauth_state(raw_state):
    """Look up and delete a single-use OAuth state row atomically. Returns user_id or None."""
    if not raw_state:
        return None

    now = _utc_now_naive()
    state_hash = _hash_state(raw_state)

    with get_cursor() as (conn, cursor):
        try:
            cursor.execute(
                "SELECT user_id, expires_at FROM oauth_states WHERE state_hash = %s",
                (state_hash,),
            )
            row = cursor.fetchone()
            cursor.execute("DELETE FROM oauth_states WHERE state_hash = %s", (state_hash,))
            conn.commit()
        except Exception:
            rollback_quietly(conn)
            raise

    if not row:
        return None

    user_id, expires_at = row
    if not expires_at or expires_at < now:
        return None
    return int(user_id)


def _delete_oauth_state_quietly(raw_state):
    if not raw_state:
        return
    try:
        with get_cursor() as (conn, cursor):
            cursor.execute(
                "DELETE FROM oauth_states WHERE state_hash = %s",
                (_hash_state(raw_state),),
            )
            conn.commit()
    except Exception:
        pass


def _build_auth_url(state):
    client_id, _client_secret, redirect_uri = _get_spotify_credentials()
    params = {
        "response_type": "code",
        "client_id": client_id,
        "scope": SPOTIFY_SCOPES,
        "redirect_uri": redirect_uri,
        "state": state,
        "show_dialog": "true",
    }
    return f"{SPOTIFY_AUTH_URL}?{urlencode(params)}"


def spotify_request_with_retry(method, url, **kwargs):
    """Issue a Spotify HTTP request with timeout and bounded single retry on HTTP 429."""
    kwargs.setdefault("timeout", REQUEST_TIMEOUT_SECONDS)
    resp = requests.request(method, url, **kwargs)

    if resp.status_code == 429:
        retry_after_raw = resp.headers.get("Retry-After", "1")
        try:
            delay = min(max(float(retry_after_raw), 0.1), MAX_RETRY_AFTER_SECONDS)
        except (TypeError, ValueError):
            delay = 1.0
        time.sleep(delay)
        resp = requests.request(method, url, **kwargs)

    return resp


def save_tokens(user_id, access_token, refresh_token, expires_in):
    expires_at = int(time.time()) + int(expires_in)

    with get_cursor() as (conn, cursor):
        try:
            cursor.execute(
                """
                UPDATE users
                SET spotify_access_token=%s, spotify_refresh_token=%s, spotify_expires_at=%s
                WHERE id=%s
                """,
                (access_token, refresh_token, expires_at, user_id),
            )
            conn.commit()
        except Exception:
            rollback_quietly(conn)
            raise


def refresh_user_token(refresh_token):
    """Refresh a Spotify access token. Returns (access_token, new_refresh_token_or_None, expires_in)."""
    if not refresh_token or not _is_spotify_configured():
        return None, None, None

    client_id, client_secret, _redirect_uri = _get_spotify_credentials()
    auth_header = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()

    try:
        resp = requests.post(
            SPOTIFY_TOKEN_URL,
            data={"grant_type": "refresh_token", "refresh_token": refresh_token},
            headers={"Authorization": f"Basic {auth_header}"},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        logger.warning("Spotify token refresh network error: %s", type(exc).__name__)
        return None, None, None

    if resp.status_code != 200:
        logger.warning("Spotify token refresh failed with status %s", resp.status_code)
        return None, None, None

    try:
        data = resp.json()
    except ValueError:
        return None, None, None

    access_token = data.get("access_token")
    expires_in = data.get("expires_in")
    new_refresh = data.get("refresh_token")

    if not access_token or not expires_in:
        return None, None, None

    return access_token, new_refresh, expires_in


def get_valid_spotify_token(user_id, force_refresh=False):
    """Return a valid Spotify access token for user_id, refreshing safely under a per-user lock.

    Returns (access_token, error_code) where error_code is one of:
    None, 'not_connected', 'not_configured', 'refresh_failed'.
    """
    lock = _get_user_refresh_lock(user_id)
    with lock:
        with get_cursor() as (_conn, cursor):
            cursor.execute(
                """
                SELECT spotify_access_token, spotify_refresh_token, spotify_expires_at
                FROM users WHERE id=%s
                """,
                (user_id,),
            )
            row = cursor.fetchone()

        if not row or not row[0]:
            return None, "not_connected"

        access_token, refresh_token, expires_at = row

        try:
            expires_ts = float(expires_at) if expires_at is not None else 0.0
        except (TypeError, ValueError):
            expires_ts = 0.0

        needs_refresh = force_refresh or (time.time() + TOKEN_EXPIRY_LEEWAY_SECONDS >= expires_ts)
        if not needs_refresh:
            return access_token, None

        if not _is_spotify_configured():
            return None, "not_configured"

        new_access, rotated_refresh, expires_in = refresh_user_token(refresh_token)
        if not new_access or not expires_in:
            return None, "refresh_failed"

        save_tokens(user_id, new_access, rotated_refresh or refresh_token, expires_in)
        return new_access, None


@spotify_oauth_bp.route("/spotify/init", methods=["POST"])
@jwt_required()
def init_spotify_oauth():
    """Preferred OAuth start: authenticates via Authorization header (never puts JWT in URL)."""
    if not _is_spotify_configured():
        return jsonify({"error": "Spotify integration is not configured"}), 503

    user_id = int(get_jwt_identity())
    state = secrets.token_urlsafe(32)
    _store_oauth_state(user_id, state)

    return jsonify({"auth_url": _build_auth_url(state)}), 200


@spotify_oauth_bp.route("/login/spotify", methods=["GET"])
def login_spotify():
    """Legacy redirect entry point kept for compatibility; uses DB-backed single-use state."""
    if not _is_spotify_configured():
        return jsonify({"error": "Spotify integration is not configured"}), 503

    token = request.args.get("token")
    if not token:
        return jsonify({"error": "Token missing"}), 400

    try:
        decoded = decode_token(token)
        user_id = int(decoded["sub"])
    except Exception:
        return jsonify({"error": "Invalid token"}), 401

    logger.warning("Deprecated GET /api/login/spotify used; prefer POST /api/spotify/init")
    # Always generate server-side CSPRNG state and persist in oauth_states.
    state = secrets.token_urlsafe(32)
    _store_oauth_state(user_id, state)
    return redirect(_build_auth_url(state))


@spotify_oauth_bp.route("/callback/spotify", methods=["GET"])
def spotify_callback():
    frontend_url = current_app.config.get("FRONTEND_URL", "")
    error = request.args.get("error")
    code = request.args.get("code")
    state = request.args.get("state")

    if error:
        _delete_oauth_state_quietly(state)
        return redirect(f"{frontend_url}/profile?spotify=cancelled")

    if not code or not state:
        return redirect(f"{frontend_url}/profile?spotify=error")

    user_id = _consume_oauth_state(state)
    if not user_id:
        return redirect(f"{frontend_url}/profile?spotify=invalid_state")

    if not _is_spotify_configured():
        return redirect(f"{frontend_url}/profile?spotify=error")

    client_id, client_secret, redirect_uri = _get_spotify_credentials()
    auth_header = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()

    try:
        token_resp = requests.post(
            SPOTIFY_TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
            },
            headers={"Authorization": f"Basic {auth_header}"},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        logger.warning("Spotify token exchange network error: %s", type(exc).__name__)
        return redirect(f"{frontend_url}/profile?spotify=error")

    if token_resp.status_code != 200:
        logger.warning("Spotify token exchange failed with status %s", token_resp.status_code)
        return redirect(f"{frontend_url}/profile?spotify=error")

    try:
        data = token_resp.json()
    except ValueError:
        return redirect(f"{frontend_url}/profile?spotify=error")

    access_token = data.get("access_token")
    refresh_token = data.get("refresh_token")
    expires_in = data.get("expires_in")

    if not access_token or not expires_in:
        return redirect(f"{frontend_url}/profile?spotify=error")

    save_tokens(user_id, access_token, refresh_token, expires_in)
    return redirect(f"{frontend_url}/profile?spotify=connected")


@spotify_oauth_bp.route("/check-spotify", methods=["GET"])
@jwt_required()
def check_spotify():
    user_id = int(get_jwt_identity())

    with get_cursor() as (_conn, cursor):
        cursor.execute(
            "SELECT spotify_access_token FROM users WHERE id=%s",
            (user_id,),
        )
        row = cursor.fetchone()

    return jsonify({"connected": bool(row and row[0])}), 200


@spotify_oauth_bp.route("/spotify/me", methods=["GET"])
@jwt_required()
def spotify_me():
    user_id = int(get_jwt_identity())
    access_token, err = get_valid_spotify_token(user_id)

    if err == "not_connected":
        return jsonify({"connected": False}), 200
    if err == "not_configured":
        return jsonify({"error": "Spotify integration is not configured"}), 503
    if err == "refresh_failed":
        return jsonify({"connected": False, "error": "Spotify session expired. Please reconnect."}), 401

    try:
        user_resp = spotify_request_with_retry(
            "GET",
            SPOTIFY_ME_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if user_resp.status_code == 401:
            refreshed_token, refresh_err = get_valid_spotify_token(user_id, force_refresh=True)
            if refresh_err:
                return jsonify({"connected": False, "error": "Spotify session expired. Please reconnect."}), 401
            user_resp = spotify_request_with_retry(
                "GET",
                SPOTIFY_ME_URL,
                headers={"Authorization": f"Bearer {refreshed_token}"},
            )
    except requests.RequestException as exc:
        logger.warning("Spotify profile fetch failed: %s", type(exc).__name__)
        return jsonify({"error": "Spotify service unavailable"}), 502

    if user_resp.status_code == 429:
        return jsonify({"error": "Spotify rate limit reached. Please try again shortly."}), 429
    if user_resp.status_code != 200:
        return jsonify({"error": "Failed to fetch Spotify profile"}), 502

    profile = user_resp.json()
    images = profile.get("images") or []

    return jsonify({
        "connected": True,
        "id": profile.get("id"),
        "email": profile.get("email"),
        "display_name": profile.get("display_name"),
        "country": profile.get("country"),
        "product": profile.get("product"),
        "image": images[0]["url"] if images else None,
    }), 200


@spotify_oauth_bp.route("/spotify/disconnect", methods=["POST"])
@jwt_required()
def disconnect_spotify():
    user_id = int(get_jwt_identity())

    with get_cursor() as (conn, cursor):
        try:
            cursor.execute(
                """
                UPDATE users
                SET spotify_access_token = NULL,
                    spotify_refresh_token = NULL,
                    spotify_expires_at = NULL
                WHERE id = %s
                """,
                (user_id,),
            )
            conn.commit()
        except Exception:
            rollback_quietly(conn)
            raise

    return jsonify({"message": "Spotify disconnected successfully"}), 200
