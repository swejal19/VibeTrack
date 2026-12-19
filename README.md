# 🎵 VibeTrack

An AI-powered emotion-detection music recommender that detects facial emotions from a webcam or uploaded photo and recommends mood- and language-matched songs via the **Apple iTunes Search API** (with 30-second previews, Apple Music links, and cloud persistence).

## Tech Stack

- **Frontend (Vercel):** React 19, React Router 7, `react-webcam`, Chart.js, GSAP, WebGL2 (`UmberFlute` CTA), Axios/Fetch
- **Backend (Render):** Flask 3, Gunicorn (`--workers 1 --threads 2 --timeout 120`), Flask-JWT-Extended, Flask-Limiter, PyMySQL + `certifi`
- **Database & Cloud:** TiDB Cloud Starter (MySQL 8-compatible, TLS), Cloudinary (profile photos), Brevo HTTPS API (password-reset emails)
- **Music API:** Apple iTunes Search API (no API key or login required, 15-min in-memory TTL cache)
- **ML:** TensorFlow `2.20.0` / Keras CNN, OpenCV Haar Cascade, FER2013 (`48×48` grayscale, 7 classes), Hugging Face Hub

## Key Features

- Real-time webcam capture or photo upload with server-side image validation (`JPEG`/`PNG`/`WebP`, ≤ 4 MB)
- 7-class facial emotion recognition: `angry`, `disgust`, `fear`, `happy`, `neutral`, `sad`, `surprise`
- Mood- & language-matched recommendations (`All`, `English`, `Hindi`, `Punjabi`, `Spanish`, `Tamil`, `Korean`) with 30s previews, fallback artwork, and Apple Music links
- Duplicate-safe liked songs (`UNIQUE(user_id, track_id)`) storing track, artist, album, artwork, nullable preview, and track URL
- JWT auth, centralized `AuthContext` (route- & auth-aware header, safe redirects, cross-tab sync), rate-limited auth endpoints, and Brevo password reset
- Cloudinary profile photos, UTC-consistent paginated mood history, streak summary, and Chart.js analytics
- Responsive UI across desktop, tablet, and mobile (`320px–1440px`)

## Project Structure

```text
VibeTrack/
├── .github/workflows/ci.yml        # Hygiene, backend pytest, frontend test & build
├── render.yaml                     # Render Blueprint (free-tier Python web service)
├── backend/
│   ├── app.py                      # App factory, CORS, security headers, /health, /ready
│   ├── config.py                   # Centralized env loading & fail-fast prod validation
│   ├── db.py                       # PyMySQL + TiDB Cloud TLS helper
│   ├── extensions.py               # In-memory Flask-Limiter
│   ├── Procfile                    # Single-worker Gunicorn start command
│   ├── runtime.txt                 # python-3.10.13
│   ├── requirements.txt            # Production dependencies
│   ├── requirements-dev.txt        # Dev/test dependencies
│   ├── .env.example
│   ├── routes/                     # auth, ml, mood, music blueprints
│   ├── services/                   # cloudinary, email (Brevo), itunes
│   ├── ml/emotion_model.py         # Lazy local/Hugging Face loader & inference
│   ├── scripts/verify_schema.py    # Read-only DB schema verifier
│   └── tests/                      # Unit tests (unittest / pytest)
├── frontend/emotune-frontend/
│   ├── vercel.json                 # SPA rewrite & security headers
│   ├── .env.example
│   ├── public/default-album.png
│   └── src/
│       ├── api/backend.js
│       ├── context/AuthContext.js
│       ├── components/             # Header, MusicSection, WebcamFeed, MoodCharts, UmberFlute, etc.
│       ├── pages/                  # Landing, Login, Signup, Forgot/Reset, VibeTrack, Profile
│       └── App.test.js
└── ml/
    ├── preprocessing.py
    ├── baseline_model.ipynb
    ├── realtime_emotion.py
    └── experiments/                # Controlled E2–E4 scripts, Colab notebook, conversion & test eval
```

## Emotion Model (E3 — Production)

Trained on **FER2013** (`48×48` grayscale, `[0, 1]`, 7 classes, `356,743` parameters) using full train split (`22,967`), online facial augmentation, dampened `sqrt` class weights, and `ReduceLROnPlateau`. Converted to TF `2.20.0` (`include_optimizer=False`) with bit-exact weights (`22/22` tensors).

| Metric | Original (E0) | **Production (E3)** | Delta |
|---|---:|---:|---:|
| Official Test Accuracy (`n=7,178`) | 54.51% | **60.56%** | **+6.05 pp** |
| Official Test Cross-Entropy | 1.7694 | **1.0574** | **−0.7120** |
| Official Test Macro F1 | 0.5128 | **0.5676** | **+0.0548** |
| Weighted F1 | — | **0.6020** | — |
| Model Size | 4.35 MB | **1.48 MB** | **−66.0%** |
| Peak RSS (1-thread CPU) | ~325 MB | **~267 MB** | **−58 MB** |
| Warm Single-Image Latency | ~60–94 ms | **~62 ms** | — |

- Weights are **not committed to Git**; `backend/ml/emotion_model.py` loads local `backend/ml/best_emotion_model.h5` if present, otherwise downloads automatically from Hugging Face Hub: https://huggingface.co/Swejal/vibetrack-emotion-model
- Deduplicated test audit (`n=6,646`): `59.46%` accuracy, `1.0842` CE, `0.5422` Macro F1.

## Local Setup

### Prerequisites
- Python `3.10+`, Node.js `18+` (CI uses `22`)
- TiDB Cloud Starter (or MySQL 8), Cloudinary, and Brevo account

### Backend
```bash
cd backend
python -m venv venv
venv\Scripts\Activate.ps1        # Linux/macOS: source venv/bin/activate
pip install -r requirements-dev.txt
```
Copy `backend/.env.example` → `backend/.env` and configure:
- `FLASK_ENV`, `FLASK_SECRET_KEY`, `JWT_SECRET_KEY`, `FRONTEND_URL`, `BACKEND_URL`, `ALLOWED_ORIGINS`
- `MYSQL_HOST`, `MYSQL_PORT` (`4000` for TiDB), `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DB`, `MYSQL_SSL_ENABLED=True`
- `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`
- `BREVO_API_KEY`, `BREVO_SENDER_EMAIL`, `BREVO_SENDER_NAME`
- `ITUNES_COUNTRY=US`, `ITUNES_SEARCH_LIMIT=18`, `RATELIMIT_ENABLED=True`

Verify DB schema and run:
```bash
python scripts/verify_schema.py
python app.py
```

Required tables: `users` (incl. `profile_photo_public_id`), `liked_songs` (`track_id`, `track_name`, `artist_name`, `album_name`, `artwork_url`, `preview_url`, `track_url`, `liked_at`, `UNIQUE(user_id, track_id)`), and `mood_history`.

### Frontend
```bash
cd frontend/emotune-frontend
npm ci
```
Create `.env` from `.env.example` with `REACT_APP_API_URL=http://127.0.0.1:5000`, then run:
```bash
npm start
```

## Tests & CI

```bash
# Backend (from backend/)
python -m unittest discover -s tests -v

# Frontend (from frontend/emotune-frontend/)
CI=true npm test -- --watchAll=false
CI=true npm run build
```

## Deployment

### Backend (Render)
- Use [render.yaml](render.yaml) Blueprint or create a Web Service with **Root Directory:** `backend`, **Build:** `pip install -r requirements.txt`, **Start:** `gunicorn app:app --workers 1 --threads 2 --timeout 120 --bind 0.0.0.0:$PORT --access-logfile - --error-logfile -`, **Health Check:** `/health`.
- Keep `--workers 1` on 512 MB free-tier plans.
- Set `FLASK_ENV=production`, 32+ char secrets, and exact `https://` values for `FRONTEND_URL`, `BACKEND_URL`, and `ALLOWED_ORIGINS` (startup aborts otherwise).
- Probes: `GET /health` (liveness), `GET /ready` (DB readiness).

### Frontend (Vercel)
- Import repo with **Root Directory:** `frontend/emotune-frontend`, Framework: **Create React App**.
- Set `REACT_APP_API_URL=https://<your-render-service>.onrender.com` (no trailing slash).
- `vercel.json` handles SPA deep-link rewrites and security headers.

## Security

- Werkzeug password hashing, SHA-256 hashed single-use reset tokens (`hmac.compare_digest`), non-enumerating password reset, and rate-limited auth endpoints.
- Strict server-side image validation for profile uploads (Cloudinary) and emotion detection.
- Exact CORS origin allowlist, `MAX_CONTENT_LENGTH` limits, security response headers, and `ProxyFix` in production.
- Secrets (`.env`), datasets, uploads, sessions, and `.h5` weights are excluded from Git.
