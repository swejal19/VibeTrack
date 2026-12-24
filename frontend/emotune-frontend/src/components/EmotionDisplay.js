import React from "react";
import "../App.css";

export const formatEmotion = (emotion) => {
  if (!emotion) return "";
  return emotion.charAt(0).toUpperCase() + emotion.slice(1);
};

const EMOTION_MAP = {
  angry: { emoji: "😡" },
  disgust: { emoji: "🤢" },
  fear: { emoji: "😨" },
  happy: { emoji: "😄" },
  neutral: { emoji: "😐" },
  sad: { emoji: "😢" },
  surprise: { emoji: "😲" },
};

const EmotionDisplay = ({ emotion, isProcessing }) => {
  if (!emotion) {
    return (
      <div className="emotion-card">
        <h2>Current vibe</h2>
        <div className="emotion-result">
          {isProcessing ? (
            <span className="emotion-processing">Analyzing expression...</span>
          ) : (
            <span className="emotion-idle">No expression detected yet</span>
          )}
        </div>
      </div>
    );
  }

  const { emoji } = EMOTION_MAP[emotion?.toLowerCase()] || {
    emoji: "😐",
  };

  return (
    <div className="emotion-card">
      <h2>Current vibe</h2>
      <div className="emotion-result">
        {isProcessing ? (
          <span className="emotion-processing">Analyzing expression...</span>
        ) : (
          <>
            <span className="emoji" aria-hidden="true">
              {emoji}
            </span>
            <span className="emotion-text">{formatEmotion(emotion)}</span>
          </>
        )}
      </div>
    </div>
  );
};

export default EmotionDisplay;
