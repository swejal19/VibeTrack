import logging
import re
import threading
import time

import requests

logger = logging.getLogger(__name__)

ITUNES_SEARCH_URL = "https://itunes.apple.com/search"
REQUEST_TIMEOUT_SECONDS = 10
DEFAULT_LIMIT = 18
MAX_LIMIT = 25
CACHE_TTL_SECONDS = 15 * 60  # 15 minutes (protects Apple's ~20 req/min soft limit)
CACHE_MAX_ENTRIES = 128

EMOTION_QUERY_MAP = {
    "happy": "upbeat pop happy",
    "sad": "acoustic chill sad",
    "angry": "rock alternative energy",
    "fear": "ambient calm instrumental",
    "surprise": "dance electronic upbeat",
    "disgust": "indie lofi chill",
    "neutral": "soft instrumental chill",
}

LANGUAGE_QUERY_MAP = {
    "english": "",
    "hindi": "bollywood hindi",
    "punjabi": "punjabi",
    "spanish": "latin pop reggaeton",
    "tamil": "tamil",
    "korean": "kpop",
    "french": "french pop",
}

# Stronger mood+language query overrides for regional accuracy on the iTunes Search API.
REGIONAL_QUERY_OVERRIDES = {
    ("happy", "tamil"): "tamil kuthu dance",
    ("sad", "tamil"): "tamil sad",
    ("angry", "tamil"): "tamil mass rock",
    ("neutral", "tamil"): "tamil melody",
    ("surprise", "tamil"): "tamil party dance",
    ("fear", "tamil"): "tamil instrumental calm",
    ("disgust", "tamil"): "tamil indie",
    ("happy", "hindi"): "bollywood party dance",
    ("sad", "hindi"): "bollywood sad romantic",
    ("angry", "hindi"): "bollywood rock energy",
    ("neutral", "hindi"): "hindi acoustic chill",
    ("happy", "punjabi"): "punjabi upbeat bhangra",
    ("sad", "punjabi"): "punjabi sad acoustic",
    ("happy", "korean"): "kpop upbeat dance",
    ("sad", "korean"): "kpop ballad",
    ("happy", "spanish"): "latin pop upbeat",
    ("sad", "spanish"): "latin ballad",
}

LANGUAGE_COUNTRY_MAP = {
    "hindi": "IN",
    "punjabi": "IN",
    "tamil": "IN",
    "spanish": "ES",
    "french": "FR",
}

_ARTWORK_SIZE_RE = re.compile(r"/\d+x\d+(bb\.[a-zA-Z0-9]+)$")

_cache_lock = threading.Lock()
_search_cache = {}  # key -> (expires_at_monotonic, list_of_tracks)


class ItunesSearchError(RuntimeError):
    """Raised when Apple's iTunes Search API request fails or returns invalid data."""


class ItunesTimeoutError(ItunesSearchError):
    """Raised when Apple's iTunes Search API request times out."""


def _is_safe_http_url(value):
    if not isinstance(value, str):
        return False
    cleaned = value.strip()
    return cleaned.startswith("https://") or cleaned.startswith("http://")


def _upscale_artwork_url(item):
    raw = item.get("artworkUrl100") or item.get("artworkUrl60") or item.get("artworkUrl30") or ""
    if not _is_safe_http_url(raw):
        return ""
    cleaned = raw.strip()
    # Upgrade standard 100x100bb thumbnails to sharper 600x600bb artwork when matched.
    return _ARTWORK_SIZE_RE.sub(r"/600x600\1", cleaned)


def build_itunes_query(emotion, language="", default_country="US"):
    """Build (search_term, country_code) for Apple's iTunes Search API."""
    norm_emotion = (emotion or "neutral").strip().lower()
    norm_language = (language or "").strip().lower()
    if norm_language == "all":
        norm_language = ""

    override = REGIONAL_QUERY_OVERRIDES.get((norm_emotion, norm_language))
    if override:
        term = override
    else:
        mood_terms = EMOTION_QUERY_MAP.get(norm_emotion, "pop music")
        lang_terms = LANGUAGE_QUERY_MAP.get(norm_language, "")
        term = f"{lang_terms} {mood_terms}".strip()

    fallback_country = (default_country or "US").strip().upper()
    if len(fallback_country) != 2 or not fallback_country.isalpha():
        fallback_country = "US"

    country = LANGUAGE_COUNTRY_MAP.get(norm_language, fallback_country)
    return term, country


def _get_cached(cache_key):
    now = time.monotonic()
    with _cache_lock:
        entry = _search_cache.get(cache_key)
        if not entry:
            return None
        expires_at, tracks = entry
        if expires_at <= now:
            _search_cache.pop(cache_key, None)
            return None
        return [dict(t) for t in tracks]


def _set_cached(cache_key, tracks):
    now = time.monotonic()
    with _cache_lock:
        if len(_search_cache) >= CACHE_MAX_ENTRIES:
            expired_keys = [k for k, (exp, _v) in _search_cache.items() if exp <= now]
            for k in expired_keys:
                _search_cache.pop(k, None)
            if len(_search_cache) >= CACHE_MAX_ENTRIES:
                oldest_key = min(_search_cache, key=lambda k: _search_cache[k][0])
                _search_cache.pop(oldest_key, None)
        _search_cache[cache_key] = (now + CACHE_TTL_SECONDS, [dict(t) for t in tracks])


def clear_cache():
    """Clear the in-memory iTunes search cache (used by tests)."""
    with _cache_lock:
        _search_cache.clear()


def _normalize_tracks(results, limit):
    seen_ids = set()
    tracks = []

    for item in results:
        if not isinstance(item, dict):
            continue
        if item.get("wrapperType") and item.get("wrapperType") != "track":
            continue
        kind = item.get("kind")
        if kind and kind != "song":
            continue

        raw_id = item.get("trackId")
        name = item.get("trackName")
        if not raw_id or not isinstance(name, str) or not name.strip():
            continue

        track_id = f"itunes:{raw_id}"
        if track_id in seen_ids:
            continue
        seen_ids.add(track_id)

        artist = item.get("artistName")
        artist_name = artist.strip() if isinstance(artist, str) and artist.strip() else "Unknown Artist"

        album = item.get("collectionName")
        album_name = album.strip() if isinstance(album, str) and album.strip() else None

        preview_url = item.get("previewUrl")
        preview = preview_url.strip() if _is_safe_http_url(preview_url) else None

        view_url = item.get("trackViewUrl") or item.get("collectionViewUrl") or ""
        url = view_url.strip() if _is_safe_http_url(view_url) else ""

        tracks.append({
            "id": track_id,
            "source": "itunes",
            "name": name.strip(),
            "artist": artist_name,
            "album": album_name,
            "image": _upscale_artwork_url(item),
            "preview": preview,
            "url": url,
        })

        if len(tracks) >= limit:
            break

    return tracks


def search_itunes_tracks(emotion, language="", limit=DEFAULT_LIMIT, default_country="US"):
    """Query Apple's iTunes Search API and return normalized VibeTrack track dicts."""
    bounded_limit = max(1, min(int(limit), MAX_LIMIT))
    term, country = build_itunes_query(emotion, language, default_country=default_country)
    cache_key = (term.lower(), country, bounded_limit)

    cached = _get_cached(cache_key)
    if cached is not None:
        return cached

    # Request a small buffer so non-song/duplicate entries don't shrink results below limit.
    fetch_limit = min(bounded_limit + 5, 50)

    try:
        resp = requests.get(
            ITUNES_SEARCH_URL,
            params={
                "term": term,
                "media": "music",
                "entity": "song",
                "limit": fetch_limit,
                "country": country,
            },
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.Timeout as exc:
        logger.warning("iTunes Search API request timed out")
        raise ItunesTimeoutError("Music search request timed out") from exc
    except requests.RequestException as exc:
        logger.warning("iTunes Search API request failed: %s", type(exc).__name__)
        raise ItunesSearchError("Music service unavailable") from exc

    if resp.status_code != 200:
        logger.warning("iTunes Search API returned status %s", resp.status_code)
        raise ItunesSearchError(f"Music search failed with status {resp.status_code}")

    try:
        payload = resp.json()
    except ValueError as exc:
        raise ItunesSearchError("Music service returned invalid JSON") from exc

    results = payload.get("results")
    if not isinstance(results, list):
        raise ItunesSearchError("Music service returned unexpected payload")

    tracks = _normalize_tracks(results, limit=bounded_limit)
    _set_cached(cache_key, tracks)
    return tracks
