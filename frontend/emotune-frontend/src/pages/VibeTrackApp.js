import React, { useState, useEffect } from "react";
import { FiHeadphones } from "react-icons/fi";
import MusicSection from "../components/MusicSection";
import WebcamFeed from "../components/WebcamFeed";
import EmotionDisplay from "../components/EmotionDisplay";
import Header from "../components/Header";
import "./VibeTrack.css";

const VALID_EMOTIONS = [
  "angry",
  "disgust",
  "fear",
  "happy",
  "neutral",
  "sad",
  "surprise",
];

function VibeTrackApp() {
  const [emotion, setEmotion] = useState(null);
  const [isProcessing, setIsProcessing] = useState(false);
  const [image, setImage] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (sessionStorage.getItem("freshLogin")) {
      setEmotion(null);
      setImage(null);

      localStorage.removeItem("detectedEmotion");
      localStorage.removeItem("detectedImage");

      sessionStorage.removeItem("freshLogin");
      return;
    }

    // Clear any legacy raw webcam image left in localStorage by older builds.
    localStorage.removeItem("detectedImage");

    const savedEmotion = localStorage.getItem("detectedEmotion");
    if (VALID_EMOTIONS.includes(savedEmotion)) {
      setEmotion(savedEmotion);
    }
  }, []);

  const handleRetry = () => {
    setError(null);
    setEmotion(null);
  };

  return (
    <div className="content-wrapper vibe-page vibe-track-page">
      <Header />

      <main className="vibe-container">
        <section className="vibe-hero">
          <h1 className="vibe-title">Listening room</h1>
          <p className="vibe-sub">
            Capture or upload a photo to detect your mood and load 30-second
            previews.
          </p>
        </section>

        <div className="vibe-workspace">
          <div className="vibe-left-col">
            <section className="webcam-card vibe-card">
              <WebcamFeed
                savedImage={image}
                setEmotion={(emo) => {
                  if (VALID_EMOTIONS.includes(emo)) {
                    setEmotion(emo);
                    localStorage.setItem("detectedEmotion", emo);
                  } else {
                    setEmotion(null);
                    localStorage.removeItem("detectedEmotion");
                  }
                }}
                setImage={(img) => {
                  setImage(img);
                }}
                setProcessing={setIsProcessing}
                setError={setError}
              />
            </section>

            <EmotionDisplay
              emotion={emotion}
              isProcessing={isProcessing}
              image={image}
            />
          </div>

          <div className="vibe-right-col">
            {emotion ? (
              <MusicSection emotion={emotion} />
            ) : (
              <div className="vibe-card vibe-empty-music">
                <div className="vibe-empty-icon" aria-hidden="true">
                  <FiHeadphones />
                </div>
                <h2>Recommendations ready</h2>
                <p className="no-emotion-text">
                  Detect an emotion on the left to load matching songs and
                  30-second previews.
                </p>
              </div>
            )}
          </div>
        </div>

        {error && (
          <div className="error-banner vibe-error" role="alert">
            <p>{error}</p>
            <button type="button" onClick={handleRetry}>
              Try Again
            </button>
          </div>
        )}
      </main>
    </div>
  );
}

export default VibeTrackApp;
