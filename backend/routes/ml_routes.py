import base64
import binascii
import io
import logging

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from PIL import Image, UnidentifiedImageError

from db import get_cursor, rollback_quietly
from ml.emotion_model import predict_emotion

logger = logging.getLogger(__name__)

ml_bp = Blueprint("ml_bp", __name__)

# Protect against oversized payloads and decompression bombs without altering emotion_model.py.
Image.MAX_IMAGE_PIXELS = 25_000_000
MAX_EMOTION_IMAGE_BYTES = 4 * 1024 * 1024  # 4 MB decoded
MAX_EMOTION_DIMENSION = 4096
ALLOWED_DATA_URI_PREFIXES = ("data:image/jpeg", "data:image/jpg", "data:image/png", "data:image/webp")
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}


def _decode_and_validate_image(raw_input):
    if not isinstance(raw_input, str) or not raw_input.strip():
        raise ValueError("No image provided")

    image_data = raw_input.strip()
    if image_data.startswith("data:"):
        header, sep, payload = image_data.partition(",")
        if not sep:
            raise ValueError("Malformed image data URI")
        if not header.lower().startswith(ALLOWED_DATA_URI_PREFIXES):
            raise ValueError("Unsupported image format. Allowed formats: JPEG, PNG, WebP")
        image_data = payload

    # Strip embedded newlines/spaces before strict base64 decoding.
    compact = "".join(image_data.split())
    if not compact:
        raise ValueError("Empty image payload")

    missing_padding = len(compact) % 4
    if missing_padding:
        compact += "=" * (4 - missing_padding)

    # Reject clearly oversized encoded payloads before allocating decoded bytes.
    max_b64_len = ((MAX_EMOTION_IMAGE_BYTES + 2) // 3) * 4 + 4
    if len(compact) > max_b64_len:
        raise ValueError("Image must be 4 MB or smaller")

    try:
        image_bytes = base64.b64decode(compact, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Invalid Base64 image data") from exc

    if not image_bytes or len(image_bytes) > MAX_EMOTION_IMAGE_BYTES:
        raise ValueError("Image must be between 1 byte and 4 MB")

    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            fmt = (img.format or "").upper()
            width, height = img.size
            img.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError) as exc:
        raise ValueError("Uploaded data is not a valid image") from exc

    if fmt not in ALLOWED_IMAGE_FORMATS:
        raise ValueError("Unsupported image format. Allowed formats: JPEG, PNG, WebP")
    if width < 1 or height < 1 or width > MAX_EMOTION_DIMENSION or height > MAX_EMOTION_DIMENSION:
        raise ValueError(
            f"Image dimensions must be between 1x1 and {MAX_EMOTION_DIMENSION}x{MAX_EMOTION_DIMENSION} pixels"
        )

    return image_bytes


@ml_bp.route("/detect-emotion", methods=["POST"])
@jwt_required()
def detect_emotion():
    data = request.get_json(silent=True) or {}
    if "image" not in data:
        return jsonify({"error": "No image provided"}), 400

    try:
        image_bytes = _decode_and_validate_image(data["image"])
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    try:
        # Calls the untouched CNN emotion detection model directly with validated bytes.
        emotion = predict_emotion(image_bytes)
    except ValueError:
        return jsonify({"error": "Invalid image data"}), 400
    except Exception as exc:
        logger.exception("Emotion detection inference error: %s", type(exc).__name__)
        return jsonify({"error": "Emotion detection failed"}), 500

    if not emotion:
        return jsonify({"status": "no-face", "emotion": None}), 200

    user_id = int(get_jwt_identity())

    try:
        with get_cursor() as (conn, cursor):
            try:
                cursor.execute(
                    "INSERT INTO mood_history (user_id, mood) VALUES (%s, %s)",
                    (user_id, emotion),
                )
                conn.commit()
            except Exception:
                rollback_quietly(conn)
                raise
    except Exception as exc:
        logger.exception("Mood history insert error: %s", type(exc).__name__)
        return jsonify({"error": "Failed to save mood history"}), 500

    return jsonify({"status": "success", "emotion": emotion}), 200
