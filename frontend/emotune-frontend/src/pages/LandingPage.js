import React, { useLayoutEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  FiMusic,
  FiCamera,
  FiHeadphones,
  FiActivity,
  FiBarChart2,
  FiShield,
  FiArrowRight,
  FiPlay,
} from "react-icons/fi";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

import Header from "../components/Header";
import Footer from "../components/Footer";
import { useAuth } from "../context/AuthContext";
import "./LandingPage.css";

gsap.registerPlugin(ScrollTrigger);

const FEATURES = [
  {
    title: "Emotion detection",
    text: "Captures a frame from your webcam or uploaded photo and classifies it across seven expressions.",
    icon: FiCamera,
  },
  {
    title: "Mood-matched tracks",
    text: "Queries Apple's iTunes catalog by detected mood and language with playable 30-second previews.",
    icon: FiMusic,
  },
  {
    title: "Continuous listening",
    text: "Move between energetic, calm, or reflective tracks without manually building search queries.",
    icon: FiHeadphones,
  },
  {
    title: "Mood history",
    text: "Every detection is logged to a chronological timeline so you can see how your days unfold.",
    icon: FiActivity,
  },
  {
    title: "Weekly analytics",
    text: "Track your streak, dominant mood, and seven-day distribution across four clean charts.",
    icon: FiBarChart2,
  },
  {
    title: "Private by design",
    text: "Raw webcam and uploaded face photos are processed for classification and never stored.",
    icon: FiShield,
  },
];

const PREVIEW_MOODS = [
  {
    id: "calm",
    label: "Neutral",
    query: "soft instrumental chill",
    track: "Late Night Tape",
    artist: "Illustrative preview",
    bars: [0.35, 0.62, 0.45, 0.78, 0.55, 0.4, 0.7, 0.5, 0.3, 0.58, 0.44, 0.65],
  },
  {
    id: "happy",
    label: "Happy",
    query: "upbeat pop happy",
    track: "Warm Window Light",
    artist: "Illustrative preview",
    bars: [0.55, 0.9, 0.72, 0.95, 0.65, 0.85, 0.92, 0.6, 0.78, 0.88, 0.58, 0.82],
  },
  {
    id: "sad",
    label: "Sad",
    query: "acoustic chill sad",
    track: "Rain on Cedar",
    artist: "Illustrative preview",
    bars: [0.22, 0.38, 0.3, 0.48, 0.34, 0.25, 0.42, 0.28, 0.2, 0.36, 0.24, 0.32],
  },
];

const STEPS = [
  {
    num: "01",
    title: "Detect emotion",
    text: "Take a quick snapshot with your camera or upload a photo in supported formats.",
  },
  {
    num: "02",
    title: "Classify expression",
    text: "A lightweight CNN analyzes the face crop into one of seven emotion classes.",
  },
  {
    num: "03",
    title: "Listen and track",
    text: "Stream 30-second previews, open tracks in Apple Music, like favorites, and review weekly trends.",
  },
];

const LandingPage = () => {
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();
  const rootRef = useRef(null);
  const [previewIdx, setPreviewIdx] = useState(0);

  const activePreview = PREVIEW_MOODS[previewIdx];

  useLayoutEffect(() => {
    const mm = gsap.matchMedia();

    mm.add("(prefers-reduced-motion: no-preference)", () => {
      const ctx = gsap.context(() => {
        gsap.from(".lp-hero-enter", {
          opacity: 0,
          y: 14,
          duration: 0.48,
          stagger: 0.06,
          ease: "power3.out",
          clearProps: "transform",
        });

        gsap.utils.toArray(".lp-reveal").forEach((el) => {
          gsap.from(el, {
            opacity: 0,
            y: 18,
            duration: 0.45,
            ease: "power3.out",
            clearProps: "transform",
            scrollTrigger: {
              trigger: el,
              start: "top 86%",
              once: true,
            },
          });
        });
      }, rootRef);

      return () => ctx.revert();
    });

    return () => mm.revert();
  }, []);

  return (
    <div className="landing-wrapper" ref={rootRef}>
      <Header />

      {/* ---------------- HERO (Asymmetric Studio Split) ---------------- */}
      <section className="lp-hero">
        <div className="lp-hero-inner">
          <div className="lp-hero-copy">
            <h1 className="lp-hero-title lp-hero-enter">
              Music tuned to how you feel right now.
            </h1>

            <p className="lp-hero-subtitle lp-hero-enter">
              Detect your expression in seconds, listen to curated 30-second
              previews, and track your emotional rhythm over time.
            </p>

            <div className="lp-hero-actions lp-hero-enter">
              <button
                type="button"
                className="vt-btn-primary lp-cta-btn"
                onClick={() => navigate(isAuthenticated ? "/vibetrack" : "/login")}
              >
                <span>Let's Start</span>
                <FiArrowRight aria-hidden="true" />
              </button>

              <a href="#how-it-works" className="lp-secondary-link">
                See how it works
              </a>
            </div>
          </div>

          <div
            className="lp-preview-shell lp-hero-enter"
            aria-label="Illustrative preview of VibeTrack studio deck"
          >
            <div className="lp-preview-head">
              <span className="lp-preview-status">
                <span className="lp-preview-dot" aria-hidden="true" />
                <span>Studio deck</span>
              </span>
              <span className="lp-preview-badge">Illustrative preview</span>
            </div>

            <div className="lp-preview-frame">
              <div className="lp-preview-vinyl" aria-hidden="true">
                <div className="lp-vinyl-ring" />
                <div className="lp-vinyl-core" />
              </div>

              <div className="lp-preview-meta">
                <span className="lp-preview-label">Detected mood</span>
                <strong className="lp-preview-mood">{activePreview.label}</strong>
                <span className="lp-preview-query">{activePreview.query}</span>
              </div>
            </div>

            <div className="lp-preview-waveform" aria-hidden="true">
              {activePreview.bars.map((height, idx) => (
                <span
                  key={idx}
                  className="lp-wave-bar"
                  style={{
                    transform: `scaleY(${height})`,
                    animationDelay: `${idx * 70}ms`,
                  }}
                />
              ))}
            </div>

            <div className="lp-preview-track">
              <div className="lp-preview-track-info">
                <span className="lp-track-name">{activePreview.track}</span>
                <span className="lp-track-sub">{activePreview.artist}</span>
              </div>
              <span className="lp-preview-play" aria-hidden="true">
                <FiPlay />
              </span>
            </div>

            <div className="lp-preview-progress" aria-hidden="true">
              <div className="lp-preview-progress-bar" />
            </div>

            <div className="lp-preview-time">
              <span>0:12</span>
              <span>0:30 preview</span>
            </div>

            <div
              className="lp-preview-switcher"
              role="group"
              aria-label="Preview mood states"
            >
              {PREVIEW_MOODS.map((m, idx) => (
                <button
                  key={m.id}
                  type="button"
                  className={`lp-mood-pill ${previewIdx === idx ? "is-active" : ""}`}
                  onClick={() => setPreviewIdx(idx)}
                  aria-pressed={previewIdx === idx}
                >
                  {m.label}
                </button>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* ---------------- CAPABILITIES GRID ---------------- */}
      <section className="lp-section lp-reveal" id="features">
        <div className="lp-section-inner">
          <div className="lp-section-head">
            <h2 className="lp-section-title">Inside the VibeTrack engine</h2>
            <p className="lp-section-desc">
              Every piece connects cleanly, from frame capture and CNN
              classification to playable previews and weekly mood charts.
            </p>
          </div>

          <div className="lp-features-grid">
            {FEATURES.map(({ title, text, icon: Icon }) => (
              <article key={title} className="lp-feature-item">
                <div className="lp-feature-icon" aria-hidden="true">
                  <Icon />
                </div>
                <h3>{title}</h3>
                <p>{text}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* ---------------- EDITORIAL STORY BAND ---------------- */}
      <section className="lp-story-band lp-reveal">
        <div className="lp-story-inner">
          <h2 className="lp-story-title">
            Playlists stay static while your mood keeps moving.
          </h2>
          <p className="lp-story-text">
            Most music apps only read clicks, genres, and past history. When
            your energy shifts mid-afternoon or late at night, searching through
            the same folders feels disconnected. VibeTrack bridges that moment
            by reading a single expression and surfacing tracks that match how
            you actually feel — privately, without saving your photo.
          </p>
        </div>
      </section>

      {/* ---------------- HOW IT WORKS (01 — 03) ---------------- */}
      <section className="lp-section lp-reveal" id="how-it-works">
        <div className="lp-section-inner">
          <div className="lp-section-head">
            <h2 className="lp-section-title">From expression to soundtrack</h2>
          </div>

          <div className="lp-steps-grid">
            {STEPS.map((step) => (
              <div key={step.num} className="lp-step-item">
                <span className="lp-step-num">{step.num}</span>
                <h3>{step.title}</h3>
                <p>{step.text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <Footer />
    </div>
  );
};

export default LandingPage;
