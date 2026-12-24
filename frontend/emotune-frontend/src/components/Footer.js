import React from "react";
import { FiGithub, FiLinkedin, FiInstagram } from "react-icons/fi";
import "../pages/Home.css";

const Footer = () => {
  return (
    <footer className="footer">
      <div className="footer-container">
        <div className="footer-section brand">
          <div className="footer-wordmark">
            <svg width="16" height="16" viewBox="0 0 18 18" fill="none" aria-hidden="true">
              <rect x="1.5" y="6" width="2" height="6" rx="1" fill="currentColor" />
              <rect x="5.5" y="3" width="2" height="12" rx="1" fill="currentColor" />
              <rect x="9.5" y="5" width="2" height="8" rx="1" fill="currentColor" />
              <rect x="13.5" y="7" width="2" height="4" rx="1" fill="currentColor" />
            </svg>
            <h2>VibeTrack</h2>
          </div>
          <p>
            Facial emotion detection paired with curated 30-second music previews
            and personal mood tracking.
          </p>
        </div>

        <div className="footer-section">
          <h4>Navigation</h4>
          <ul>
            <li><a href="/">Home</a></li>
            <li><a href="/profile">Profile</a></li>
            <li><a href="/login">Login</a></li>
          </ul>
        </div>

        <div className="footer-section">
          <h4>Capabilities</h4>
          <ul>
            <li>Emotion Detection</li>
            <li>Mood History</li>
            <li>Music Previews</li>
          </ul>
        </div>

        <div className="footer-section">
          <h4>Connect</h4>
          <div className="social-icons">
            <button type="button" className="social-btn" aria-label="GitHub">
              <FiGithub />
            </button>
            <button type="button" className="social-btn" aria-label="LinkedIn">
              <FiLinkedin />
            </button>
            <button type="button" className="social-btn" aria-label="Instagram">
              <FiInstagram />
            </button>
          </div>
        </div>
      </div>

      <div className="footer-bottom">
        <span>© 2026 VibeTrack</span>
        <span>Built for real-time listening</span>
      </div>
    </footer>
  );
};

export default Footer;
