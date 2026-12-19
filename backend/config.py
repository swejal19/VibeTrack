import logging
import os
from datetime import timedelta
from urllib.parse import urlparse

from dotenv import load_dotenv

# Load .env before any route modules read environment variables.
# Existing OS / hosting environment variables always take precedence.
load_dotenv(override=False)

logger = logging.getLogger(__name__)

_KNOWN_PLACEHOLDER_SECRETS = {
    "",
    "change-me",
    "dev-secret-change-in-production",
    "dev-jwt-secret-change-in-production",
    "your-secret-key",
    "your-jwt-secret-key",
}


def parse_bool(value, default=False):
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def normalize_url(value):
    if not value:
        return ""
    return value.strip().rstrip("/")


def _is_missing_or_placeholder(value):
    if value is None:
        return True
    cleaned = str(value).strip()
    if not cleaned:
        return True
    return cleaned.lower() in _KNOWN_PLACEHOLDER_SECRETS or cleaned.lower().startswith("change-me")


def _is_https_url(value):
    parsed = urlparse(value)
    return parsed.scheme == "https" and bool(parsed.netloc)


def _is_localhost_origin(origin):
    parsed = urlparse(origin)
    hostname = (parsed.hostname or "").lower()
    return hostname in {"localhost", "127.0.0.1", "0.0.0.0"}


def parse_allowed_origins(raw_origins, frontend_url, is_strict):
    origins = []

    if raw_origins:
        for item in raw_origins.split(","):
            cleaned = normalize_url(item)
            if cleaned and cleaned not in origins:
                origins.append(cleaned)

    if frontend_url and frontend_url not in origins:
        origins.append(frontend_url)

    if not is_strict:
        for dev_origin in ("http://127.0.0.1:3000", "http://localhost:3000"):
            if dev_origin not in origins:
                origins.append(dev_origin)

    return origins


def build_config(overrides=None):
    env_override = (overrides or {}).get("APP_ENV") or (overrides or {}).get("FLASK_ENV")
    app_env = (env_override or os.getenv("FLASK_ENV") or "development").strip().lower()
    is_strict = app_env in {"production", "staging"}
    is_production = app_env == "production"

    frontend_url = normalize_url((overrides or {}).get("FRONTEND_URL") if (overrides and "FRONTEND_URL" in overrides) else os.getenv("FRONTEND_URL"))
    backend_url = normalize_url((overrides or {}).get("BACKEND_URL") if (overrides and "BACKEND_URL" in overrides) else os.getenv("BACKEND_URL"))
    raw_allowed_origins = (
        overrides["ALLOWED_ORIGINS"]
        if (overrides and "ALLOWED_ORIGINS" in overrides)
        else os.getenv("ALLOWED_ORIGINS")
    )
    if isinstance(raw_allowed_origins, (list, tuple)):
        allowed_origins = [normalize_url(o) for o in raw_allowed_origins if normalize_url(o)]
    else:
        allowed_origins = parse_allowed_origins(
            raw_allowed_origins,
            frontend_url,
            is_strict=is_strict,
        )

    debug_env = os.getenv("FLASK_DEBUG")
    if is_strict:
        debug = False
    elif debug_env is not None:
        debug = parse_bool(debug_env, default=False)
    else:
        debug = app_env == "development"

    max_content_mb = int(os.getenv("MAX_CONTENT_LENGTH_MB", "6"))
    jwt_expires_days = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_DAYS", "7"))

    raw_secret_key = os.getenv("FLASK_SECRET_KEY")
    raw_jwt_secret = os.getenv("JWT_SECRET_KEY")

    mysql_host = os.getenv("MYSQL_HOST", "" if is_strict else "localhost")
    mysql_port = int(os.getenv("MYSQL_PORT", "4000" if is_strict else "3306"))
    mysql_ssl_ca = os.getenv("MYSQL_SSL_CA", "").strip()
    raw_ssl_enabled = os.getenv("MYSQL_SSL_ENABLED")
    if raw_ssl_enabled is not None:
        mysql_ssl_enabled = parse_bool(raw_ssl_enabled, default=is_strict)
    else:
        mysql_ssl_enabled = (
            is_strict
            or mysql_port == 4000
            or "tidbcloud.com" in mysql_host.lower()
            or bool(mysql_ssl_ca)
        )

    config = {
        "APP_ENV": app_env,
        "DEBUG": debug,
        "TESTING": app_env == "testing",
        "SECRET_KEY": raw_secret_key if raw_secret_key else ("dev-secret-change-in-production" if not is_strict else ""),
        "JWT_SECRET_KEY": raw_jwt_secret if raw_jwt_secret else ("dev-jwt-secret-change-in-production" if not is_strict else ""),
        "JWT_ACCESS_TOKEN_EXPIRES": timedelta(days=jwt_expires_days),
        "FRONTEND_URL": frontend_url,
        "BACKEND_URL": backend_url,
        "ALLOWED_ORIGINS": allowed_origins,
        "MAX_CONTENT_LENGTH": max_content_mb * 1024 * 1024,
        # Database (TiDB Cloud Starter / MySQL via PyMySQL)
        "MYSQL_HOST": mysql_host,
        "MYSQL_PORT": mysql_port,
        "MYSQL_USER": os.getenv("MYSQL_USER", "" if is_strict else "root"),
        "MYSQL_PASSWORD": os.getenv("MYSQL_PASSWORD", ""),
        "MYSQL_DB": os.getenv("MYSQL_DB", "" if is_strict else "vibetrack_db"),
        "MYSQL_SSL_ENABLED": mysql_ssl_enabled,
        "MYSQL_SSL_CA": mysql_ssl_ca,
        "MYSQL_CONNECT_TIMEOUT": int(os.getenv("MYSQL_CONNECT_TIMEOUT", "5")),
        "MYSQL_READ_TIMEOUT": int(os.getenv("MYSQL_READ_TIMEOUT", "15")),
        "MYSQL_WRITE_TIMEOUT": int(os.getenv("MYSQL_WRITE_TIMEOUT", "15")),
        # Rate limiting (in-memory for single-worker deployment; no Redis required)
        "RATELIMIT_ENABLED": parse_bool(
            os.getenv("RATELIMIT_ENABLED"),
            default=(app_env != "testing"),
        ),
        "RATELIMIT_HEADERS_ENABLED": True,
        # Cloudinary (profile photos)
        "CLOUDINARY_CLOUD_NAME": os.getenv("CLOUDINARY_CLOUD_NAME", ""),
        "CLOUDINARY_API_KEY": os.getenv("CLOUDINARY_API_KEY", ""),
        "CLOUDINARY_API_SECRET": os.getenv("CLOUDINARY_API_SECRET", ""),
        # Brevo transactional email (password reset)
        "BREVO_API_KEY": os.getenv("BREVO_API_KEY", ""),
        "BREVO_SENDER_EMAIL": os.getenv("BREVO_SENDER_EMAIL", ""),
        "BREVO_SENDER_NAME": os.getenv("BREVO_SENDER_NAME", "VibeTrack"),
        # Spotify API (hardened in Phase 5)
        "SPOTIFY_CLIENT_ID": os.getenv("SPOTIFY_CLIENT_ID", ""),
        "SPOTIFY_CLIENT_SECRET": os.getenv("SPOTIFY_CLIENT_SECRET", ""),
        "SPOTIFY_REDIRECT_URI": os.getenv("SPOTIFY_REDIRECT_URI", ""),
    }

    if overrides:
        filtered = {
            k: v
            for k, v in overrides.items()
            if k not in {"FRONTEND_URL", "BACKEND_URL", "ALLOWED_ORIGINS"}
        }
        config.update(filtered)

    validate_config(config, is_strict=is_strict, is_production=is_production)
    return config


def validate_config(config, is_strict, is_production):
    if not is_strict:
        if _is_missing_or_placeholder(os.getenv("FLASK_SECRET_KEY")):
            logger.warning("Using development fallback for FLASK_SECRET_KEY.")
        if _is_missing_or_placeholder(os.getenv("JWT_SECRET_KEY")):
            logger.warning("Using development fallback for JWT_SECRET_KEY.")
        return

    errors = []

    flask_secret = config.get("SECRET_KEY", "")
    if _is_missing_or_placeholder(flask_secret):
        errors.append("FLASK_SECRET_KEY is missing or uses a placeholder value")
    elif len(str(flask_secret)) < 32:
        errors.append("FLASK_SECRET_KEY must be at least 32 characters")

    jwt_secret = config.get("JWT_SECRET_KEY", "")
    if _is_missing_or_placeholder(jwt_secret):
        errors.append("JWT_SECRET_KEY is missing or uses a placeholder value")
    elif len(str(jwt_secret)) < 32:
        errors.append("JWT_SECRET_KEY must be at least 32 characters")

    for key in ("MYSQL_HOST", "MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_DB"):
        if _is_missing_or_placeholder(config.get(key)):
            errors.append(f"{key} is required in {config['APP_ENV']}")

    for key in ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET"):
        if _is_missing_or_placeholder(config.get(key)):
            errors.append(f"{key} is required in {config['APP_ENV']}")

    for key in ("BREVO_API_KEY", "BREVO_SENDER_EMAIL"):
        if _is_missing_or_placeholder(config.get(key)):
            errors.append(f"{key} is required in {config['APP_ENV']}")

    frontend_url = config.get("FRONTEND_URL", "")
    if not _is_https_url(frontend_url):
        errors.append("FRONTEND_URL must be a valid https:// URL")

    backend_url = config.get("BACKEND_URL", "")
    if not _is_https_url(backend_url):
        errors.append("BACKEND_URL must be a valid https:// URL")

    origins = config.get("ALLOWED_ORIGINS") or []
    if not origins:
        errors.append("ALLOWED_ORIGINS (or FRONTEND_URL) must define at least one exact origin")
    else:
        for origin in origins:
            if origin == "*" or "*" in origin:
                errors.append("ALLOWED_ORIGINS must not contain wildcard '*'")
            elif is_production and _is_localhost_origin(origin):
                errors.append(f"ALLOWED_ORIGINS must not include localhost origin in production: {origin}")

    if is_production:
        for key in ("SPOTIFY_CLIENT_ID", "SPOTIFY_CLIENT_SECRET", "SPOTIFY_REDIRECT_URI"):
            if _is_missing_or_placeholder(config.get(key)):
                errors.append(f"{key} is required in production")
        redirect_uri = config.get("SPOTIFY_REDIRECT_URI", "")
        if redirect_uri and not _is_https_url(redirect_uri):
            errors.append("SPOTIFY_REDIRECT_URI must be a valid https:// URL in production")

    if errors:
        joined = "\n  - ".join(errors)
        raise RuntimeError(
            f"Invalid {config['APP_ENV']} configuration. Startup aborted:\n  - {joined}"
        )
