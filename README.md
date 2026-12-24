# VibeTrack 
AI-Based Emotion Detection & Music Recommendation

VibeTrack is a full-stack web application that detects facial emotions
through a webcam or uploaded image and recommends music based on the
detected mood and selected language.

## Features

-   Detects 7 facial emotions: Angry, Disgust, Fear, Happy, Neutral,
    Sad, and Surprise.
-   Supports webcam capture and image upload.
-   Recommends mood- and language-based songs using the Apple iTunes
    Search API.
-   Provides 30-second song previews and Apple Music links.
-   User authentication with JWT.
-   Saves liked songs and mood history.
-   Profile photo uploads and mood analytics.

## Tech Stack

-   **Frontend:** React, React Router, Chart.js, GSAP, Axios
-   **Backend:** Python, Flask, Flask-JWT-Extended
-   **Database:** TiDB Cloud (MySQL-compatible)
-   **Machine Learning:** TensorFlow/Keras, CNN, OpenCV, FER2013
-   **External Services:** Apple iTunes Search API, Cloudinary, Brevo,
    Hugging Face Hub
-   **Deployment:** Vercel (frontend), Render (backend)

## Emotion Detection Model

- Trained a CNN on the FER2013 facial expression dataset.
- Uses 48×48 grayscale images to classify seven emotions.
- Achieved **60.56% test accuracy** and a **0.5676 macro F1-score**.
- The model is approximately **1.48 MB** and is compatible with TensorFlow 2.20.0.
- The trained model is hosted on Hugging Face Hub. The backend loads a local copy when available and otherwise downloads it from Hugging Face.

## Run Locally

### 1. Clone the repository

``` bash
git clone https://github.com/swejal19/VibeTrack.git
cd VibeTrack
```

### 2. Set up the backend

``` bash
cd backend
python -m venv venv
```

Activate the virtual environment:

``` bash
# Windows PowerShell
venv\Scripts\Activate.ps1

# macOS/Linux
source venv/bin/activate
```

Install dependencies:

``` bash
pip install -r requirements-dev.txt
```

Create a `.env` file using `.env.example` and add the required database,
security, Cloudinary, and Brevo configuration.

Start the backend:

``` bash
python app.py
```

### 3. Set up the frontend

Open another terminal:

``` bash
cd frontend/emotune-frontend
npm install
```

Create a `.env` file and set the backend URL:

``` env
REACT_APP_API_URL=http://127.0.0.1:5000
```

Start the frontend:

``` bash
npm start
```

## Deployment

-   **Backend:** Deployed on Render. The backend uses environment
    variables for configuration and downloads the emotion model from
    Hugging Face when no local model is available.
-   **Frontend:** Deployed on Vercel. Set `REACT_APP_API_URL` to the
    deployed Render backend URL.

## Repository Structure

``` text
VibeTrack/
├── backend/
│   ├── routes/
│   ├── services/
│   ├── ml/
│   ├── tests/
│   └── app.py
├── frontend/
│   └── emotune-frontend/
└── ml/
    ├── preprocessing.py
    ├── baseline_model.ipynb
    └── experiments/
```

## Security

- Uses JWT-based authentication to protect user-specific API endpoints.
- Keeps database credentials, API keys, and application secrets in environment variables.
- Uses backend-side validation for incoming emotion-detection image requests.
- Configures CORS to allow requests from approved frontend origins.
- Do not commit `.env` files or expose secret keys in the repository.

