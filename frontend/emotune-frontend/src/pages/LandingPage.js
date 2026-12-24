import React, { useLayoutEffect, useRef, useState, useMemo, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import {
  FiArrowRight,
  FiCamera,
  FiMusic,
  FiHeadphones,
  FiActivity,
  FiBarChart2,
  FiShield,
} from "react-icons/fi";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

import Header from "../components/Header";
import Footer from "../components/Footer";
import { useAuth } from "../context/AuthContext";
import "./LandingPage.css";

gsap.registerPlugin(ScrollTrigger);

const MOOD_PRESETS = [
  { id: "neutral", label: "Neutral", query: "soft instrumental chill", freq: 1.6, amp: 20, rpm: "33 RPM", side: "SIDE A" },
  { id: "happy", label: "Happy", query: "upbeat pop happy", freq: 2.8, amp: 34, rpm: "45 RPM", side: "SIDE B" },
  { id: "sad", label: "Sad", query: "acoustic chill sad", freq: 1.05, amp: 14, rpm: "33 RPM", side: "SIDE A" },
  { id: "angry", label: "Angry", query: "rock alternative energy", freq: 4.1, amp: 38, rpm: "45 RPM", side: "SIDE B" },
  { id: "surprise", label: "Surprise", query: "dance electronic upbeat", freq: 3.3, amp: 30, rpm: "45 RPM", side: "SIDE A" },
];

const MARQUEE_ITEMS = [
  "Angry",
  "Disgust",
  "Fear",
  "Happy",
  "Neutral",
  "Sad",
  "Surprise",
  "English",
  "Hindi",
  "Punjabi",
  "Spanish",
  "Tamil",
  "Korean",
];

const FEATURES = [
  {
    index: "01",
    title: "Emotion detection",
    text: "Captures a frame from your webcam or uploaded photo and classifies it across seven expressions using a compact 48×48 grayscale CNN.",
    meta: "7 classes · OpenCV + CNN",
    icon: FiCamera,
    visual: "viewfinder",
  },
  {
    index: "02",
    title: "Mood-matched previews",
    text: "Translates each detected mood and selected language into Apple iTunes queries with playable 30-second audio previews.",
    meta: "6 languages · 30s audio",
    icon: FiMusic,
    visual: "bars",
  },
  {
    index: "03",
    title: "Continuous listening",
    text: "Switch moods, refresh recommendations, save favorites, or open the full track directly in Apple Music when no preview is available.",
    meta: "iTunes API · TTL cache",
    icon: FiHeadphones,
    visual: "wave",
  },
  {
    index: "04",
    title: "Mood timeline",
    text: "Logs every detection with a UTC timestamp so you can revisit shifts across days instead of relying on memory.",
    meta: "Chronological log",
    icon: FiActivity,
    visual: "spine",
  },
  {
    index: "05",
    title: "Weekly analytics",
    text: "Review your streak, dominant mood, and seven-day distribution across timeline, bar, doughnut, and radar views.",
    meta: "4 chart views",
    icon: FiBarChart2,
    visual: "distribution",
  },
  {
    index: "06",
    title: "Private by design",
    text: "Raw webcam captures and uploaded face photos are processed solely for classification and are never stored on disk or in your browser.",
    meta: "Zero photo retention",
    icon: FiShield,
    visual: "shield",
  },
];

const STEPS = [
  {
    num: "01",
    title: "Capture a moment",
    text: "Open your camera or upload a photo in JPEG, PNG, or WebP format.",
  },
  {
    num: "02",
    title: "Classify expression",
    text: "The face crop is analyzed locally on the backend across seven emotion classes.",
  },
  {
    num: "03",
    title: "Listen and reflect",
    text: "Preview matching songs, save favorites to your profile, and follow weekly mood trends.",
  },
];

/** Build a smooth SVG sine-harmonic path for the oscilloscope horizon. */
function buildWavePath(width, midY, amp, freq, phase, samples = 96) {
  const pts = [];
  for (let i = 0; i <= samples; i++) {
    const x = (i / samples) * width;
    const t = (i / samples) * Math.PI * 2;
    // Taper gently at both horizontal edges so the wave breathes cleanly into the frame.
    const envelope = Math.sin((i / samples) * Math.PI);
    const y =
      midY +
      Math.sin(t * freq + phase) * amp * envelope +
      Math.sin(t * (freq * 1.9) - phase * 0.7) * (amp * 0.24) * envelope;
    pts.push(`${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`);
  }
  return pts.join(" ");
}

const FeatureVisual = ({ type }) => {
  if (type === "viewfinder") {
    return (
      <svg className="lp-feat-svg" viewBox="0 0 180 96" fill="none" aria-hidden="true">
        <path d="M18 32V18H32M148 18H162V32M162 64V78H148M32 78H18V64" stroke="#D97736" strokeWidth="1.5" />
        <rect x="64" y="22" width="52" height="52" rx="4" stroke="rgba(244,241,234,0.28)" strokeDasharray="3 3" />
        <circle cx="90" cy="48" r="14" stroke="rgba(244,241,234,0.42)" />
        <line x1="90" y1="12" x2="90" y2="20" stroke="rgba(244,241,234,0.22)" />
        <line x1="90" y1="76" x2="90" y2="84" stroke="rgba(244,241,234,0.22)" />
      </svg>
    );
  }
  if (type === "bars") {
    const heights = [22, 42, 60, 34, 72, 48, 28, 64, 40, 54, 30, 46];
    return (
      <svg className="lp-feat-svg" viewBox="0 0 180 96" fill="none" aria-hidden="true">
        {heights.map((h, idx) => (
          <rect
            key={idx}
            x={16 + idx * 13}
            y={(96 - h) / 2}
            width="6"
            height={h}
            rx="3"
            fill={idx === 4 || idx === 7 ? "#D97736" : "rgba(244,241,234,0.24)"}
          />
        ))}
      </svg>
    );
  }
  if (type === "wave") {
    return (
      <svg className="lp-feat-svg" viewBox="0 0 180 96" fill="none" aria-hidden="true">
        <path d={buildWavePath(180, 48, 26, 2.2, 0.3, 48)} stroke="#D97736" strokeWidth="1.6" />
        <path d={buildWavePath(180, 48, 16, 1.5, 1.4, 48)} stroke="rgba(244,241,234,0.28)" strokeWidth="1.2" />
        <line x1="0" y1="48" x2="180" y2="48" stroke="rgba(244,241,234,0.08)" />
      </svg>
    );
  }
  if (type === "spine") {
    const nodes = [24, 42, 60, 78];
    return (
      <svg className="lp-feat-svg" viewBox="0 0 180 96" fill="none" aria-hidden="true">
        <line x1="36" y1="16" x2="36" y2="82" stroke="rgba(244,241,234,0.18)" />
        {nodes.map((y, idx) => (
          <g key={y}>
            <circle cx="36" cy={y} r="4.5" fill={idx === 1 ? "#D97736" : "#18181B"} stroke={idx === 1 ? "#D97736" : "rgba(244,241,234,0.45)"} strokeWidth="1.4" />
            <line x1="52" y1={y} x2={140 - (idx % 2) * 24} y2={y} stroke="rgba(244,241,234,0.22)" strokeWidth="2" strokeLinecap="round" />
          </g>
        ))}
      </svg>
    );
  }
  if (type === "distribution") {
    const widths = [110, 62, 84, 38, 96];
    return (
      <svg className="lp-feat-svg" viewBox="0 0 180 96" fill="none" aria-hidden="true">
        {widths.map((w, idx) => (
          <g key={idx}>
            <rect x="24" y={18 + idx * 14} width="132" height="6" rx="3" fill="rgba(244,241,234,0.08)" />
            <rect x="24" y={18 + idx * 14} width={w} height="6" rx="3" fill={idx === 0 ? "#D97736" : "rgba(244,241,234,0.34)"} />
          </g>
        ))}
      </svg>
    );
  }
  return (
    <svg className="lp-feat-svg" viewBox="0 0 180 96" fill="none" aria-hidden="true">
      <circle cx="90" cy="48" r="30" stroke="rgba(244,241,234,0.16)" />
      <circle cx="90" cy="48" r="20" stroke="#D97736" strokeWidth="1.4" strokeDasharray="4 4" />
      <path d="M82 48l5 5 11-11" stroke="#F4F1EA" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
};

const LandingPage = () => {
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();
  const rootRef = useRef(null);
  const vinylStageRef = useRef(null);
  const [moodIdx, setMoodIdx] = useState(0);
  const [activeFeatIdx, setActiveFeatIdx] = useState(0);

  const activeMood = MOOD_PRESETS[moodIdx];

  const primaryWave = useMemo(
    () => buildWavePath(1200, 72, activeMood.amp, activeMood.freq, 0.25, 110),
    [activeMood.amp, activeMood.freq]
  );
  const secondaryWave = useMemo(
    () => buildWavePath(1200, 72, activeMood.amp * 0.62, activeMood.freq * 0.72, 1.8, 110),
    [activeMood.amp, activeMood.freq]
  );

  // Subtle pointer-responsive tilt on the vinyl stage (desktop only, no React re-renders).
  useEffect(() => {
    const stage = vinylStageRef.current;
    if (!stage) return undefined;

    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced) return undefined;

    const onMove = (e) => {
      if (window.innerWidth < 900) return;
      const nx = e.clientX / window.innerWidth - 0.5;
      const ny = e.clientY / window.innerHeight - 0.5;
      stage.style.transform = `translate3d(${(nx * -18).toFixed(1)}px, ${(ny * -14).toFixed(1)}px, 0)`;
    };

    window.addEventListener("pointermove", onMove, { passive: true });
    return () => window.removeEventListener("pointermove", onMove);
  }, []);

  useLayoutEffect(() => {
    const mm = gsap.matchMedia();

    mm.add("(prefers-reduced-motion: no-preference)", () => {
      const ctx = gsap.context(() => {
        // Hero masked headline reveal
        gsap.from(".lp2-mask-line", {
          yPercent: 105,
          duration: 0.72,
          stagger: 0.09,
          ease: "power3.out",
        });

        gsap.from(".lp2-hero-fade", {
          opacity: 0,
          y: 14,
          duration: 0.55,
          stagger: 0.07,
          delay: 0.18,
          ease: "power3.out",
          clearProps: "transform",
        });

        gsap.from(".lp2-vinyl-wrap", {
          opacity: 0,
          scale: 0.94,
          duration: 0.85,
          delay: 0.12,
          ease: "power3.out",
          clearProps: "transform",
        });

        // Subtle vinyl parallax as user leaves hero
        gsap.to(".lp2-vinyl-wrap", {
          yPercent: 12,
          ease: "none",
          scrollTrigger: {
            trigger: ".lp2-hero",
            start: "top top",
            end: "bottom top",
            scrub: true,
          },
        });

        // Scroll-linked feature active index
        gsap.utils.toArray(".lp2-feat-panel").forEach((panel, idx) => {
          ScrollTrigger.create({
            trigger: panel,
            start: "top 62%",
            end: "bottom 38%",
            onEnter: () => setActiveFeatIdx(idx),
            onEnterBack: () => setActiveFeatIdx(idx),
          });
        });

        // Manifesto subtle parallax line
        gsap.fromTo(
          ".lp2-manifesto-line",
          { scaleY: 0 },
          {
            scaleY: 1,
            ease: "none",
            scrollTrigger: {
              trigger: ".lp2-manifesto",
              start: "top 78%",
              end: "center 55%",
              scrub: true,
            },
          }
        );

        // Scroll-drawn How It Works connector line
        const connector = rootRef.current?.querySelector(".lp2-step-line-fill");
        if (connector && typeof connector.getTotalLength === "function") {
          const len = connector.getTotalLength();
          gsap.set(connector, { strokeDasharray: len, strokeDashoffset: len });
          gsap.to(connector, {
            strokeDashoffset: 0,
            ease: "none",
            scrollTrigger: {
              trigger: ".lp2-steps-section",
              start: "top 72%",
              end: "center 48%",
              scrub: true,
            },
          });
        }

        // Gentle section fade-ups
        gsap.utils.toArray(".lp2-reveal").forEach((el) => {
          gsap.from(el, {
            opacity: 0,
            y: 22,
            duration: 0.52,
            ease: "power3.out",
            clearProps: "transform",
            scrollTrigger: {
              trigger: el,
              start: "top 85%",
              once: true,
            },
          });
        });
      }, rootRef);

      return () => ctx.revert();
    });

    return () => mm.revert();
  }, []);

  const handleStart = () => navigate(isAuthenticated ? "/vibetrack" : "/login");

  return (
    <div className="lp2-page" ref={rootRef}>
      <Header />

      {/* ---------------- HERO: The Turntable Poster + Harmonic Wave ---------------- */}
      <section className="lp2-hero">
        <div className="lp2-grain" aria-hidden="true" />

        {/* Large half-cropped interactive vinyl + tonearm stage */}
        <div className="lp2-vinyl-wrap" aria-hidden="true">
          <div className="lp2-vinyl-parallax" ref={vinylStageRef}>
            <div className="lp2-vinyl-disc">
              <div className="lp2-vinyl-grooves" />
              <div className="lp2-vinyl-sheen" />
              <div className="lp2-vinyl-label">
                <span className="lp2-label-side">{activeMood.side}</span>
                <strong className="lp2-label-mood">{activeMood.label}</strong>
                <span className="lp2-label-rpm">{activeMood.rpm}</span>
                <span className="lp2-vinyl-spindle" />
              </div>
            </div>

            {/* Minimalist geometric tonearm */}
            <svg className="lp2-tonearm" viewBox="0 0 220 340" fill="none">
              <circle cx="174" cy="46" r="24" fill="#18181B" stroke="rgba(244,241,234,0.18)" strokeWidth="1.5" />
              <circle cx="174" cy="46" r="8" fill="#D97736" />
              <path
                d="M174 46 L142 194 L108 268"
                stroke="#A8A49B"
                strokeWidth="3.5"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <rect
                x="92"
                y="260"
                width="16"
                height="30"
                rx="3"
                transform="rotate(24 100 275)"
                fill="#222226"
                stroke="#D97736"
                strokeWidth="1.4"
              />
            </svg>
          </div>
        </div>

        {/* Harmonic Oscilloscope horizon wave (Concept B accent) */}
        <div className="lp2-wave-horizon" aria-hidden="true">
          <svg
            className="lp2-wave-svg"
            viewBox="0 0 1200 144"
            preserveAspectRatio="none"
          >
            <line x1="0" y1="72" x2="1200" y2="72" className="lp2-wave-axis" />
            <path d={secondaryWave} className="lp2-wave-line is-secondary" />
            <path d={primaryWave} className="lp2-wave-line is-primary" />
          </svg>
        </div>

        <div className="lp2-hero-inner">
          <div className="lp2-hero-copy">
            <h1 className="lp2-hero-title">
              <span className="lp2-mask">
                <span className="lp2-mask-line">Sound follows</span>
              </span>
              <span className="lp2-mask">
                <span className="lp2-mask-line">your expression.</span>
              </span>
            </h1>

            <p className="lp2-hero-sub lp2-hero-fade">
              A quiet listening room powered by facial expression recognition —
              capturing how you look and playing previews that fit the moment.
            </p>
          </div>

          {/* Tactile bottom transport strip */}
          <div className="lp2-transport lp2-hero-fade">
            <div className="lp2-transport-cta">
              <button
                type="button"
                className="vt-btn-primary lp2-start-btn"
                onClick={handleStart}
              >
                <span>Let's Start</span>
                <FiArrowRight className="lp2-btn-arrow" aria-hidden="true" />
              </button>

              <a href="#features" className="lp2-explore-link">
                Explore features
              </a>
            </div>

            <div className="lp2-mood-bar">
              <div
                className="lp2-mood-pills"
                role="group"
                aria-label="Illustrative hero mood preview"
              >
                {MOOD_PRESETS.map((m, idx) => (
                  <button
                    key={m.id}
                    type="button"
                    className={`lp2-mood-pill ${moodIdx === idx ? "is-active" : ""}`}
                    onClick={() => setMoodIdx(idx)}
                    aria-pressed={moodIdx === idx}
                  >
                    {m.label}
                  </button>
                ))}
              </div>
              <span className="lp2-illustrative-note">
                Illustrative · {activeMood.query}
              </span>
            </div>
          </div>
        </div>
      </section>

      {/* ---------------- QUIET MARQUEE STRIP ---------------- */}
      <div className="lp2-marquee" aria-label="Supported emotions and languages">
        <div className="lp2-marquee-track">
          {[...MARQUEE_ITEMS, ...MARQUEE_ITEMS].map((item, idx) => (
            <span key={`${item}-${idx}`} className="lp2-marquee-item">
              {item}
            </span>
          ))}
        </div>
      </div>

      {/* ---------------- STICKY FEATURE STACK (Hallmark #16) ---------------- */}
      <section className="lp2-features-section" id="features">
        <div className="lp2-features-inner">
          <aside className="lp2-features-sticky">
            <span className="lp2-counter">
              {String(activeFeatIdx + 1).padStart(2, "0")} / 06
            </span>
            <h2 className="lp2-section-title">
              Built like a listening instrument
            </h2>
            <p className="lp2-section-desc">
              Every stage stays purposeful — from the frame you capture to the
              previews you play and the history you keep.
            </p>
            <div className="lp2-progress-rail" aria-hidden="true">
              <div
                className="lp2-progress-fill"
                style={{ transform: `scaleX(${(activeFeatIdx + 1) / FEATURES.length})` }}
              />
            </div>
          </aside>

          <div className="lp2-features-stream">
            {FEATURES.map(({ index, title, text, meta, icon: Icon, visual }, idx) => (
              <article
                key={index}
                className={`lp2-feat-panel ${activeFeatIdx === idx ? "is-current" : ""}`}
              >
                <div className="lp2-feat-visual">
                  <FeatureVisual type={visual} />
                </div>
                <div className="lp2-feat-copy">
                  <div className="lp2-feat-meta-row">
                    <span className="lp2-feat-num">{index}</span>
                    <span className="lp2-feat-meta">{meta}</span>
                  </div>
                  <h3>
                    <Icon className="lp2-feat-icon" aria-hidden="true" />
                    <span>{title}</span>
                  </h3>
                  <p>{text}</p>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* ---------------- EDITORIAL MANIFESTO BAND ---------------- */}
      <section className="lp2-manifesto lp2-reveal">
        <div className="lp2-manifesto-inner">
          <div className="lp2-manifesto-line" aria-hidden="true" />
          <div className="lp2-manifesto-body">
            <h2 className="lp2-manifesto-quote">
              Playlists stay static while your mood keeps shifting from morning
              focus to midnight quiet.
            </h2>
            <p className="lp2-manifesto-note">
              VibeTrack skips endless genre folders and reads a single
              expression — turning the moment you are in into music worth
              hearing, without keeping your photo.
            </p>
          </div>
        </div>
      </section>

      {/* ---------------- HOW IT WORKS (Scroll-Drawn Line) ---------------- */}
      <section className="lp2-steps-section" id="how-it-works">
        <div className="lp2-steps-inner">
          <div className="lp2-steps-head lp2-reveal">
            <h2 className="lp2-section-title">From expression to soundtrack</h2>
          </div>

          <div className="lp2-steps-connector" aria-hidden="true">
            <svg viewBox="0 0 1000 12" fill="none" preserveAspectRatio="none">
              <line x1="0" y1="6" x2="1000" y2="6" stroke="rgba(244,241,234,0.10)" strokeWidth="1.5" />
              <line x1="0" y1="6" x2="1000" y2="6" className="lp2-step-line-fill" stroke="#D97736" strokeWidth="1.5" />
            </svg>
          </div>

          <div className="lp2-steps-grid">
            {STEPS.map((step, idx) => (
              <div
                key={step.num}
                className={`lp2-step-card lp2-reveal lp2-step-offset-${idx}`}
              >
                <span className="lp2-step-num">{step.num}</span>
                <h3>{step.title}</h3>
                <p>{step.text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ---------------- FINAL CTA WITH VINYL ARCS ---------------- */}
      <section className="lp2-closing lp2-reveal">
        <svg className="lp2-closing-arcs" viewBox="0 0 900 420" fill="none" aria-hidden="true">
          {[120, 175, 230, 285, 340, 395].map((r) => (
            <circle
              key={r}
              cx="450"
              cy="420"
              r={r}
              stroke={r === 230 ? "rgba(217,119,54,0.34)" : "rgba(244,241,234,0.07)"}
              strokeWidth={r === 230 ? "1.3" : "1"}
            />
          ))}
        </svg>

        <div className="lp2-closing-inner">
          <h2 className="lp2-closing-title">
            Ready to hear what fits tonight?
          </h2>
          <p className="lp2-closing-sub">
            Open the listening room, capture an expression, and start previewing.
          </p>
          <button
            type="button"
            className="vt-btn-primary lp2-start-btn"
            onClick={handleStart}
          >
            <span>Let's Start</span>
            <FiArrowRight className="lp2-btn-arrow" aria-hidden="true" />
          </button>
        </div>
      </section>

      <Footer />
    </div>
  );
};

export default LandingPage;
