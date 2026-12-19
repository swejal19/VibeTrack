import io
import logging
import uuid

from PIL import Image, UnidentifiedImageError

logger = logging.getLogger(__name__)

# Protect against image decompression bombs.
Image.MAX_IMAGE_PIXELS = 25_000_000

MAX_PROFILE_PHOTO_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_IMAGE_DIMENSION = 4096

ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
}

ALLOWED_PIL_FORMATS = {
    "JPEG",
    "PNG",
    "WEBP",
}

PROFILE_PHOTO_FOLDER = "vibetrack/profile_photos"


class ImageValidationError(ValueError):
    """Raised when an uploaded image fails server-side validation."""


def is_cloudinary_configured(config):
    return all(
        bool(str(config.get(key) or "").strip())
        for key in ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET")
    )


def format_profile_photo_url(value, backend_url=""):
    """Return full HTTPS/HTTP URLs (e.g. Cloudinary) unchanged; prefix legacy /uploads paths."""
    if not value:
        return None
    cleaned = str(value).strip()
    if not cleaned:
        return None
    if cleaned.startswith(("http://", "https://")):
        return cleaned
    base = (backend_url or "").rstrip("/")
    return f"{base}{cleaned}" if base else cleaned


def validate_image_file(file_storage, max_bytes=MAX_PROFILE_PHOTO_BYTES):
    """Validate uploaded image size, MIME type, decoded format, and dimensions.

    Never trusts the client-supplied filename. Returns validated raw image bytes.
    """
    if file_storage is None:
        raise ImageValidationError("No image file provided")

    mimetype = (getattr(file_storage, "mimetype", "") or "").lower().strip()
    if mimetype not in ALLOWED_MIME_TYPES:
        raise ImageValidationError("Unsupported image type. Allowed formats: JPEG, PNG, WebP")

    stream = file_storage.stream
    if hasattr(stream, "seek"):
        stream.seek(0)
    raw_bytes = stream.read(max_bytes + 1)

    if not raw_bytes:
        raise ImageValidationError("Uploaded image file is empty")

    if len(raw_bytes) > max_bytes:
        raise ImageValidationError("Image must be 5 MB or smaller")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img_format = (img.format or "").upper()
            width, height = img.size
            img.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError) as exc:
        logger.warning("Rejected invalid uploaded image: %s", type(exc).__name__)
        raise ImageValidationError("Uploaded file is not a valid image") from exc

    if img_format not in ALLOWED_PIL_FORMATS:
        raise ImageValidationError("Unsupported image format. Allowed formats: JPEG, PNG, WebP")

    if width < 1 or height < 1 or width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
        raise ImageValidationError(
            f"Image dimensions must be between 1x1 and {MAX_IMAGE_DIMENSION}x{MAX_IMAGE_DIMENSION} pixels"
        )

    return raw_bytes


def upload_profile_photo(user_id, image_bytes, config):
    """Upload validated image bytes to Cloudinary with a server-generated public ID.

    Returns (secure_url, public_id).
    """
    if not is_cloudinary_configured(config):
        raise RuntimeError("Cloudinary credentials are not configured")

    import cloudinary
    import cloudinary.uploader

    cloudinary.config(
        cloud_name=config["CLOUDINARY_CLOUD_NAME"],
        api_key=config["CLOUDINARY_API_KEY"],
        api_secret=config["CLOUDINARY_API_SECRET"],
        secure=True,
    )

    unique_name = f"user_{int(user_id)}_{uuid.uuid4().hex}"
    result = cloudinary.uploader.upload(
        io.BytesIO(image_bytes),
        folder=PROFILE_PHOTO_FOLDER,
        public_id=unique_name,
        resource_type="image",
        overwrite=False,
        unique_filename=False,
        transformation=[
            {"width": 512, "height": 512, "crop": "limit"},
            {"quality": "auto", "fetch_format": "auto"},
        ],
    )

    secure_url = result.get("secure_url")
    public_id = result.get("public_id")
    if not secure_url or not public_id:
        raise RuntimeError("Cloudinary upload response missing secure_url or public_id")

    return secure_url, public_id


def delete_profile_photo(public_id, config):
    """Best-effort deletion of a previous Cloudinary profile photo asset."""
    if not public_id or not is_cloudinary_configured(config):
        return False

    try:
        import cloudinary
        import cloudinary.uploader

        cloudinary.config(
            cloud_name=config["CLOUDINARY_CLOUD_NAME"],
            api_key=config["CLOUDINARY_API_KEY"],
            api_secret=config["CLOUDINARY_API_SECRET"],
            secure=True,
        )
        cloudinary.uploader.destroy(public_id, resource_type="image", invalidate=True)
        return True
    except Exception as exc:
        logger.warning("Failed to delete old Cloudinary asset: %s", type(exc).__name__)
        return False

