import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import pymysql.err
from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_cursor, rollback_quietly
from extensions import limiter
from services.cloudinary_service import (
    ImageValidationError,
    delete_profile_photo,
    format_profile_photo_url,
    upload_profile_photo,
    validate_image_file,
)
from services.email_service import is_brevo_configured, send_password_reset_email

auth_bp = Blueprint("auth", __name__)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
GENERIC_RESET_MESSAGE = (
    "If an account with that email exists, a password reset link has been sent."
)


def _normalize_email(value):
    if not isinstance(value, str):
        return ""
    return value.strip().lower()


def _is_valid_email(email):
    return bool(email) and len(email) <= 254 and bool(_EMAIL_RE.match(email))


def _validate_password_strength(password):
    if not isinstance(password, str) or len(password) < 8:
        return "Password must be at least 8 characters"
    if len(password) > 128:
        return "Password must be 128 characters or fewer"
    if not any(c.isupper() for c in password):
        return "Password must contain an uppercase letter"
    if not any(c.isdigit() for c in password):
        return "Password must contain a number"
    return None


def _hash_reset_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ----------------------- LOGIN -----------------------
@auth_bp.route("/login", methods=["POST"])
@limiter.limit("10 per minute")
def login():
    data = request.get_json(silent=True) or {}
    email = _normalize_email(data.get("email"))
    password = data.get("password")

    if not email or not isinstance(password, str) or not password:
        return jsonify({"error": "Invalid credentials"}), 401

    with get_cursor(dictionary=True) as (_conn, cursor):
        cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()

    if user and check_password_hash(user["password"], password):
        access_token = create_access_token(identity=str(user["id"]))

        return jsonify({
            "message": "Login successful",
            "token": access_token,
            "user": {"id": user["id"], "name": user["name"], "email": user["email"]},
        }), 200

    return jsonify({"error": "Invalid credentials"}), 401


# ----------------------- PROFILE FETCH -----------------------
@auth_bp.route("/profile", methods=["GET"])
@jwt_required()
def get_profile():
    user_id = int(get_jwt_identity())

    with get_cursor(dictionary=True) as (_conn, cursor):
        cursor.execute(
            "SELECT id, name, email, profile_photo FROM users WHERE id=%s",
            (user_id,),
        )
        user = cursor.fetchone()

    if not user:
        return jsonify({"error": "User not found"}), 404

    if user["profile_photo"]:
        backend_url = current_app.config.get("BACKEND_URL", "")
        user["profile_photo"] = format_profile_photo_url(user["profile_photo"], backend_url)

    return jsonify(user), 200


# ----------------------- PROFILE UPDATE -----------------------
@auth_bp.route("/profile", methods=["PUT"])
@jwt_required()
def update_profile():
    user_id = int(get_jwt_identity())

    new_name = (request.form.get("name") or "").strip()
    profile_photo = request.files.get("profile_photo")

    if not new_name:
        return jsonify({"error": "Name is required"}), 400
    if len(new_name) > 100:
        return jsonify({"error": "Name must be 100 characters or fewer"}), 400

    backend_url = current_app.config.get("BACKEND_URL", "")
    has_new_photo = profile_photo is not None and bool(profile_photo.filename)
    validated_bytes = None

    if has_new_photo:
        try:
            validated_bytes = validate_image_file(profile_photo)
        except ImageValidationError as exc:
            return jsonify({"error": str(exc)}), 400

    old_public_id = None
    new_url = None
    new_public_id = None

    if has_new_photo:
        with get_cursor(dictionary=True) as (_conn, cursor):
            cursor.execute(
                "SELECT profile_photo_public_id FROM users WHERE id=%s",
                (user_id,),
            )
            existing = cursor.fetchone()
            if not existing:
                return jsonify({"error": "User not found"}), 404
            old_public_id = existing.get("profile_photo_public_id")

        try:
            new_url, new_public_id = upload_profile_photo(
                user_id, validated_bytes, current_app.config
            )
        except RuntimeError:
            current_app.logger.error("Cloudinary upload failed: service not configured")
            return jsonify({"error": "Image upload service is not configured"}), 503
        except Exception as exc:
            current_app.logger.exception("Cloudinary upload error: %s", type(exc).__name__)
            return jsonify({"error": "Failed to upload profile photo"}), 502

    with get_cursor(dictionary=True) as (conn, cursor):
        try:
            if has_new_photo:
                cursor.execute(
                    "UPDATE users SET name=%s, profile_photo=%s, profile_photo_public_id=%s WHERE id=%s",
                    (new_name, new_url, new_public_id, user_id),
                )
                conn.commit()
                response_photo = new_url
            else:
                cursor.execute(
                    "UPDATE users SET name=%s WHERE id=%s",
                    (new_name, user_id),
                )
                cursor.execute(
                    "SELECT profile_photo FROM users WHERE id=%s",
                    (user_id,),
                )
                row = cursor.fetchone()
                conn.commit()
                response_photo = format_profile_photo_url(
                    row["profile_photo"] if row else None,
                    backend_url,
                )
        except Exception:
            rollback_quietly(conn)
            if new_public_id:
                delete_profile_photo(new_public_id, current_app.config)
            raise

    if old_public_id and new_public_id and old_public_id != new_public_id:
        delete_profile_photo(old_public_id, current_app.config)

    return jsonify({"message": "Profile updated successfully", "profile_photo": response_photo}), 200


# ----------------------- CHANGE PASSWORD -----------------------
@auth_bp.route("/change-password", methods=["POST"])
@jwt_required()
def change_password():
    user_id = int(get_jwt_identity())
    data = request.get_json(silent=True) or {}

    old_password = data.get("old_password")
    new_password = data.get("new_password")

    if not isinstance(old_password, str) or not old_password or not isinstance(new_password, str) or not new_password:
        return jsonify({"error": "All fields are required"}), 400

    strength_error = _validate_password_strength(new_password)
    if strength_error:
        return jsonify({"error": strength_error}), 400

    with get_cursor(dictionary=True) as (conn, cursor):
        cursor.execute("SELECT password FROM users WHERE id=%s", (user_id,))
        user = cursor.fetchone()

        if not user:
            return jsonify({"error": "User not found"}), 404

        if not check_password_hash(user["password"], old_password):
            return jsonify({"error": "Old password is incorrect"}), 401

        hashed = generate_password_hash(new_password)
        try:
            cursor.execute("UPDATE users SET password=%s WHERE id=%s", (hashed, user_id))
            conn.commit()
        except Exception:
            rollback_quietly(conn)
            raise

    return jsonify({"message": "Password updated successfully"}), 200


# ----------------------- SIGNUP -----------------------
@auth_bp.route("/signup", methods=["POST"])
@limiter.limit("5 per minute")
def signup():
    data = request.get_json(silent=True) or {}
    raw_name = data.get("name")
    name = raw_name.strip() if isinstance(raw_name, str) else ""
    email = _normalize_email(data.get("email"))
    password = data.get("password")

    if not name or not email or not isinstance(password, str) or not password:
        return jsonify({"error": "All fields are required"}), 400

    if len(name) < 2 or len(name) > 100:
        return jsonify({"error": "Name must be between 2 and 100 characters"}), 400

    if not _is_valid_email(email):
        return jsonify({"error": "Please enter a valid email address"}), 400

    strength_error = _validate_password_strength(password)
    if strength_error:
        return jsonify({"error": strength_error}), 400

    with get_cursor(dictionary=True) as (conn, cursor):
        cursor.execute("SELECT id FROM users WHERE email=%s", (email,))
        if cursor.fetchone():
            return jsonify({"error": "User already exists"}), 409

        hashed = generate_password_hash(password)
        try:
            cursor.execute(
                "INSERT INTO users (name, email, password) VALUES (%s, %s, %s)",
                (name, email, hashed),
            )
            conn.commit()
        except pymysql.err.IntegrityError:
            rollback_quietly(conn)
            return jsonify({"error": "User already exists"}), 409
        except Exception:
            rollback_quietly(conn)
            raise

        cursor.execute("SELECT id, name, email FROM users WHERE email=%s", (email,))
        new_user = cursor.fetchone()

    return jsonify({"user": new_user}), 201


# ----------------------- FORGOT PASSWORD -----------------------
@auth_bp.route("/forgot-password", methods=["POST"])
@limiter.limit("5 per 15 minutes")
def forgot_password():
    data = request.get_json(silent=True) or {}
    email = _normalize_email(data.get("email"))

    if not _is_valid_email(email):
        return jsonify({"error": "Please enter a valid email address"}), 400

    # Check email provider configuration before touching DB so we never leak account existence.
    if not is_brevo_configured(current_app.config):
        current_app.logger.error("Password reset skipped: Brevo email service is not configured")
        return jsonify({"error": "Email service is not configured"}), 503

    with get_cursor(dictionary=True) as (conn, cursor):
        cursor.execute("SELECT id, name, email FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()

        if not user:
            return jsonify({"message": GENERIC_RESET_MESSAGE}), 200

        raw_token = secrets.token_urlsafe(32)
        token_hash = _hash_reset_token(raw_token)
        expiry = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1)

        try:
            cursor.execute(
                "UPDATE users SET reset_token=%s, reset_expiry=%s WHERE id=%s",
                (token_hash, expiry, user["id"]),
            )
            conn.commit()
        except Exception:
            rollback_quietly(conn)
            raise

        frontend_url = current_app.config.get("FRONTEND_URL", "")
        query = urlencode({"token": raw_token, "email": user["email"]})
        reset_link = f"{frontend_url}/reset-password?{query}"

        try:
            send_password_reset_email(
                to_email=user["email"],
                user_name=user["name"],
                reset_link=reset_link,
                config=current_app.config,
            )
        except Exception as exc:
            current_app.logger.error("Password reset email delivery failed: %s", type(exc).__name__)
            try:
                cursor.execute(
                    "UPDATE users SET reset_token=NULL, reset_expiry=NULL WHERE id=%s",
                    (user["id"],),
                )
                conn.commit()
            except Exception:
                rollback_quietly(conn)

    return jsonify({"message": GENERIC_RESET_MESSAGE}), 200


# ----------------------- RESET PASSWORD -----------------------
@auth_bp.route("/reset-password", methods=["POST"])
@limiter.limit("10 per 15 minutes")
def reset_password():
    data = request.get_json(silent=True) or {}
    email = _normalize_email(data.get("email"))
    raw_token = data.get("token")
    new_password = data.get("new_password")

    if not email or not isinstance(raw_token, str) or not raw_token or not isinstance(new_password, str) or not new_password:
        return jsonify({"error": "All fields are required"}), 400

    strength_error = _validate_password_strength(new_password)
    if strength_error:
        return jsonify({"error": strength_error}), 400

    candidate_hash = _hash_reset_token(raw_token.strip())

    with get_cursor(dictionary=True) as (conn, cursor):
        cursor.execute(
            "SELECT id, reset_token, reset_expiry FROM users WHERE email=%s",
            (email,),
        )
        user = cursor.fetchone()

        stored_hash = user.get("reset_token") if user else None
        if not user or not stored_hash or not hmac.compare_digest(stored_hash, candidate_hash):
            return jsonify({"error": "Invalid token or email"}), 400

        expiry = user.get("reset_expiry")
        if not expiry or expiry < datetime.now(timezone.utc).replace(tzinfo=None):
            return jsonify({"error": "Reset token has expired"}), 400

        hashed = generate_password_hash(new_password)

        try:
            cursor.execute(
                "UPDATE users SET password=%s, reset_token=NULL, reset_expiry=NULL WHERE id=%s",
                (hashed, user["id"]),
            )
            conn.commit()
        except Exception:
            rollback_quietly(conn)
            raise

    return jsonify({"message": "Password reset successfully"}), 200


@auth_bp.route("/refresh-token", methods=["POST"])
@jwt_required()
def refresh_token():
    user_id = get_jwt_identity()
    new_token = create_access_token(identity=user_id)
    return jsonify({"token": new_token})
