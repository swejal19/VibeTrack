# 🎵 VibeTrack: AI-Based Emotion-Detection Music Recommender System

> A full-stack web application that detects your emotions via webcam or photo upload and recommends mood-matched songs using the **Apple iTunes Search API**, with in-app 30-second audio previews, mood analytics, and cloud persistence.

## 🌟 Overview

**VibeTrack** combines facial emotion recognition (CNN + OpenCV) with zero-auth music discovery powered by Apple's iTunes Search API, user authentication, mood tracking, and cloud-backed storage.

### Key Highlights

- **Emotion Detection**: Captures facial expressions through a webcam or uploaded photo and classifies 7 emotions — Angry, Disgust, Fear, Happy, Neutral, Sad, and Surprise.
- **Music Recommendations (Apple iTunes Search API)**: Recommends mood- and language-matched tracks (English, Hindi, Punjabi, Spanish, Tamil, Korean) with album artwork, 30-second playable previews when available, and direct Apple Music links — **no Spotify account or API key required**.
- **Mood Tracking & Analytics**: Stores mood history and liked songs in TiDB Cloud Starter (MySQL 8-compatible) with UTC consistency, pagination, streaks, and Chart.js visualizations.
- **Cloud-Ready Stack**: TiDB Cloud Starter (TLS), Cloudinary profile photos, Brevo transactional emails (HTTPS API), and rate-limited authentication.

## 🛠️ Tech Stack

### Frontend

- **React 19** (`react-scripts` 5) & **React Router 7**
- **react-webcam** — Real-time webcam capture with upload compression & camera error handling
- **Chart.js / react-chartjs-2** — Mood timeline, distribution, bar, and radar charts
- **GSAP** — Landing and auth animations
- **Axios & Fetch API** — REST API communication
- **Vercel** — Static SPA hosting (configured via `vercel.json` rewrites)

### Backend

- **Flask 3** & **Gunicorn** (`--workers 1 --threads 2 --timeout 120`)
- **Flask-JWT-Extended** — Bearer JWT authentication
- **Flask-Limiter** — In-memory rate limiting on auth and password-reset endpoints
- **PyMySQL + certifi** — Pure-Python TLS-encrypted connection to **TiDB Cloud Starter** (MySQL 8-compatible)
- **Cloudinary + Pillow** — Validated, CDN-backed profile photo storage
- **Brevo HTTPS API** — Transactional password-reset emails (works on hosts blocking SMTP ports)
- **Apple iTunes Search API** — No-auth music search with bounded 15-minute in-memory TTL cache

### Machine Learning

- **TensorFlow/Keras (`2.20.0`)** — CNN facial emotion classification model
- **OpenCV (`opencv-python-headless`)** — Haar Cascade face detection
- **FER2013 Dataset** — 7 emotion categories (`48×48` grayscale input)
- **Hugging Face Hub** — Automatic fallback download for `best_emotion_model.h5`

## 📁 Project Structure

```text
VibeTrack/
│
├── .github/workflows/
│   └── ci.yml                          # Hygiene, backend pytest, and frontend build/test CI
│
├── backend/
│   ├── app.py                          # Flask app factory, CORS, headers, /health, /ready
│   ├── config.py                       # Centralized env loader & fail-fast prod validation
│   ├── db.py                           # PyMySQL helper with TiDB Cloud TLS & cursor cleanup
│   ├── extensions.py                   # Flask-Limiter configuration (in-memory)
│   ├── Procfile                        # Production Gunicorn start command
│   ├── runtime.txt                     # Python 3.10.13 runtime pin
│   ├── requirements.txt                # Production Python dependencies
│   ├── requirements-dev.txt            # Dev/test dependencies (pytest)
│   ├── .env.example                    # Safe backend env template
│   │
│   ├── routes/
│   │   ├── auth_routes.py              # Signup, login, profile, password change/reset, refresh
│   │   ├── ml_routes.py                # Validated /api/detect-emotion wrapper around CNN model
│   │   ├── mood_routes.py              # Mood history (paginated), analytics, summary/streak
│   │   └── music_routes.py             # iTunes recommendations & liked songs CRUD
│   │
│   ├── services/
│   │   ├── cloudinary_service.py       # Image validation, Cloudinary upload & cleanup
│   │   ├── email_service.py            # Brevo HTTPS transactional email client
│   │   └── itunes_service.py           # iTunes Search API client, normalization & TTL cache
│   │
│   ├── ml/
│   │   └── emotion_model.py            # Model loading (local/HF) and inference (untouched)
│   │
│   ├── scripts/
│   │   └── verify_schema.py            # Read-only TiDB Cloud / MySQL schema & data verifier
│   │
│   └── tests/                          # Unit tests (unittest / pytest compatible)
│       ├── _test_helpers.py
│       ├── test_config_and_health.py
│       ├── test_auth_and_cloudinary.py
│       └── test_music_and_ml.py
│
├── frontend/emotune-frontend/
│   ├── vercel.json                     # SPA rewrite rules for deep links
│   ├── package.json
│   ├── .env.example                    # Safe frontend env template
│   ├── public/
│   │   └── default-album.png           # Fallback album artwork
│   └── src/
│       ├── api/backend.js              # Normalized API client & photo URL resolver
│       ├── context/AuthContext.js      # Centralized auth state, safe redirects & cross-tab sync
│       ├── components/                 # Header, Footer, WebcamFeed, MusicSection, MoodCharts, etc.
│       ├── pages/                      # Landing, Login, Signup, Forgot/Reset, VibeTrack, Profile
│       ├── App.js
│       └── App.test.js
│
├── ml/                                 # Training notebook, preprocessing & local scripts
│   ├── baseline_model.ipynb
│   ├── preprocessing.py
│   └── realtime_emotion.py
│
└── README.md
```

## ✨ Features

- [x] Facial emotion detection via webcam or photo upload (7 emotions)
- [x] Server-side Base64 & image validation before inference (size, format, dimensions)
- [x] Mood- and language-matched music recommendations via **Apple iTunes Search API** (no API key or login required)
- [x] In-app 30-second song preview playback with graceful handling for missing previews/artwork
- [x] Direct Apple Music track links and duplicate-safe liked songs storage (`itunes:<trackId>` with artist, album, artwork, nullable preview & track URL metadata)
- [x] Centralized `AuthContext` with route- and auth-aware header navigation, safe login/logout redirects (`/` on logout, `/vibetrack` on login, preserved protected destinations), and cross-tab sync
- [x] Responsive CSS Grid music recommendation cards (desktop, laptop, tablet, mobile, down to `320px`) with top-right Like and bottom-right Play/Apple Music controls
- [x] User registration, login, profile editing, password change & reset (non-enumerating, hashed single-use tokens)
- [x] Brevo HTTPS transactional password-reset emails
- [x] Cloudinary profile photo upload with server-side validation and cleanup on replacement
- [x] Rate-limited auth & password-reset endpoints (`429` JSON response)
- [x] Mood history (UTC-consistent, paginated), weekly analytics charts & streak summary
- [x] Health & readiness endpoints (`GET /health`, `GET /ready`) and fail-fast production config
- [x] Automated backend/frontend tests, strict production build, and GitHub Actions CI

## 🚀 Local Setup

### Prerequisites

- **Python 3.10+** (production pinned to `python-3.10.13`)
- **Node.js 22+** (or 18+ LTS)
- **TiDB Cloud Starter** cluster (or local MySQL 8.0)
- **Cloudinary** account (profile photos)
- **Brevo** account with a verified sender email (password-reset emails)

### 1. Clone the Repository

```bash
git clone https://github.com/swejal19/VibeTrack.git
cd VibeTrack
```

### 2. Backend Setup

```bash
cd backend
python -m venv venv
```

Activate the virtual environment:

- **Windows (PowerShell):** `venv\Scripts\Activate.ps1`
- **Linux/macOS:** `source venv/bin/activate`

Install dependencies:

```bash
pip install -r requirements-dev.txt
```

### 3. Configure Backend Environment Variables

Copy `backend/.env.example` to `backend/.env` and fill in your credentials:

```env
FLASK_ENV=development
FLASK_SECRET_KEY=replace-with-32-plus-char-random-secret
JWT_SECRET_KEY=replace-with-32-plus-char-random-secret
JWT_ACCESS_TOKEN_EXPIRES_DAYS=7
MAX_CONTENT_LENGTH_MB=6

FRONTEND_URL=http://127.0.0.1:3000
BACKEND_URL=http://127.0.0.1:5000
ALLOWED_ORIGINS=http://127.0.0.1:3000,http://localhost:3000

# TiDB Cloud Starter (TLS enabled automatically on port 4000 / tidbcloud.com)
MYSQL_HOST=gateway01.<region>.prod.aws.tidbcloud.com
MYSQL_PORT=4000
MYSQL_USER=<prefix>.root
MYSQL_PASSWORD=<password>
MYSQL_DB=vibetrack_db
MYSQL_SSL_ENABLED=True
MYSQL_SSL_CA=

# Music Recommendations (Apple iTunes Search API — no API key required)
ITUNES_COUNTRY=US
ITUNES_SEARCH_LIMIT=18

# Cloudinary (profile photos — requires create + delete permissions)
CLOUDINARY_CLOUD_NAME=<cloud-name>
CLOUDINARY_API_KEY=<api-key>
CLOUDINARY_API_SECRET=<api-secret>

# Rate limiting & Brevo transactional email (HTTPS API)
RATELIMIT_ENABLED=True
BREVO_API_KEY=<xkeysib-...>
BREVO_SENDER_EMAIL=<verified-sender-email>
BREVO_SENDER_NAME=VibeTrack
```

> Never commit `.env` files or expose API secrets publicly. In `staging` / `production`, startup aborts automatically if required secrets are missing, shorter than 32 characters (`FLASK_SECRET_KEY` / `JWT_SECRET_KEY`), or use insecure `http://` URLs.

### 4. Verify Database Schema

Your TiDB Cloud / MySQL database requires:
- `users` (including `profile_photo_public_id`; no Spotify token columns required)
- `liked_songs` (`track_id`, `track_name`, `artist_name`, `album_name`, `artwork_url`, nullable `preview_url`, `track_url`, `liked_at`, and `UNIQUE(user_id, track_id)`)
- `mood_history`

(`oauth_states` and `users.spotify_*` have been removed after migrating off Spotify.)

Verify connectivity and schema with:

```bash
cd backend
python scripts/verify_schema.py
```

### 5. Start the Backend

```bash
cd backend
python app.py
```

Health & readiness endpoints:

- `GET http://127.0.0.1:5000/` — server status
- `GET http://127.0.0.1:5000/health` — liveness probe (`200 {"status": "ok"}`)
- `GET http://127.0.0.1:5000/ready` — DB readiness probe (`200` / `503`)

### 6. Frontend Setup

```bash
cd frontend/emotune-frontend
npm ci
```

Create `frontend/emotune-frontend/.env` from `.env.example`:

```env
REACT_APP_API_URL=http://127.0.0.1:5000
```

Start the dev server:

```bash
npm start
```

Runs at `http://localhost:3000`.

## 🧪 Testing & CI

- **Backend unit tests** (from `backend/`):
  ```bash
  python -m pytest -v tests
  # or without pytest:
  python -m unittest discover -s tests -v
  ```
- **Frontend tests & production build** (from `frontend/emotune-frontend/`):
  ```bash
  CI=true npm test -- --watchAll=false
  CI=true npm run build
  ```
- **GitHub Actions** (`.github/workflows/ci.yml`) runs repository hygiene checks, backend unit tests, and frontend tests/build on pushes and PRs.

## ☁️ Production Deployment Notes

- **Backend (Render or equivalent)**:
  - Root directory: `backend`
  - Build command: `pip install -r requirements.txt`
  - Start command (`backend/Procfile`): `gunicorn app:app --workers 1 --threads 2 --timeout 120 --bind 0.0.0.0:$PORT --access-logfile - --error-logfile -`
  - Use **`--workers 1`** on 512 MB RAM plans (TensorFlow + CNN peak RSS measured locally at ~325 MB).
  - Set `FLASK_ENV=production`, fresh 32+ char secrets, and `https://` values for `FRONTEND_URL`, `BACKEND_URL`, and `ALLOWED_ORIGINS`. No music API credentials needed!
- **Frontend (Vercel)**:
  - Root directory: `frontend/emotune-frontend`
  - Set `REACT_APP_API_URL` to your deployed HTTPS backend URL and rebuild.
  - SPA deep-link rewrites are handled by `frontend/emotune-frontend/vercel.json`.

## 🧠 ML Model Details

The CNN emotion detection model is trained on **FER2013** and is **kept untouched** by all deployment/backend changes:

- **Input:** `48×48` grayscale facial images
- **Output:** 7 emotion classes (Angry, Disgust, Fear, Happy, Neutral, Sad, Surprise)
- **Model Size:** ~4.35 MB (`best_emotion_model.h5`)
- **Training Accuracy:** ~82.64% | **Validation Accuracy:** ~54.55%
- **Measured Local CPU Baseline:** ~3.8–5.6s cold load, ~94 ms warm inference, ~325 MB peak RSS

The `.h5` file is **not committed to GitHub**. `backend/ml/emotion_model.py` loads `backend/ml/best_emotion_model.h5` if present locally, or downloads it automatically from Hugging Face Hub:

https://huggingface.co/Swejal/vibetrack-emotion-model

## 🔐 Security Practices

- Passwords hashed with Werkzeug; password-reset tokens stored as SHA-256 hashes and verified via `hmac.compare_digest`.
- Non-enumerating password-reset responses and rate-limited auth endpoints (`Flask-Limiter`).
- Raw webcam images are **not** persisted in `localStorage`.
- Strict server-side image validation for both profile photo uploads (Cloudinary) and emotion detection inputs.
- Exact env-driven CORS origins, security response headers, and `MAX_CONTENT_LENGTH` request limits.
- `.env`, uploads, session files, datasets, and `.h5` model weights are excluded from Git.

---

**Made with ❤️ for emotion-aware music discovery 🎵**
