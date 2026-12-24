# VibeTrack — UI Redesign Changelog (`UI_CHANGELOG.md`)

**Branch:** `feat/ui-ux-redesign` (from `deploy/production-readiness` @ `1d96e0c`)
**Scope:** Strictly presentation layer (CSS, typography, icons, layout, landing preview, motion). Zero backend, DB, API, ML, routing, auth, state, CI, or env modifications.

---

## 1. Skill Cleanup (Local Only — Excluded via `.git/info/exclude`)
Reduced 5 full GitHub repo clones in `.agents/skills/` down to 6 minimal skill directories (`10.5 MB` total, every folder retaining `SKILL.md` + `LICENSE`):
- `unslop` (`18` files, `1.41 MB`)
- `hallmark` (`187` files, `6.75 MB`)
- `impeccable` (`69` files, `2.19 MB`)
- `hairline-create` (`14` files, `0.15 MB`)
- `hairline-adopt` (`2` files, `0 MB`)
- `originkit` (`2` files, `0 MB`)

---

## 2. Design System & Foundation
- **`frontend/emotune-frontend/public/index.html`** — Loaded `Cabinet Grotesk` & `Satoshi` (Fontshare) and `JetBrains Mono` (Google Fonts); updated `theme-color` to `#111113`; replaced leftover `"Spotify"` wording in meta description with `"curated 30-second music previews and personal mood analytics"`.
- **`frontend/emotune-frontend/src/styles/tokens.css`** *(new)* — Centralized `:root` tokens for matte graphite neutral ramp (`#0B0B0C` / `#111113` / `#18181B` / `#222226`), warm studio amber accent (`#D97736`), WCAG-verified ink colors (nudged `--text-muted` to `#928E86` and added `--negative-text: #F2797D`), 4px spacing scale, nested radii, `overflow-x: clip` on `html, body`, global `:focus-visible` amber ring, quiet matte scrollbar, and global `prefers-reduced-motion: reduce`.
- **`frontend/emotune-frontend/src/index.css`** — Imports `./styles/tokens.css`.
- **`frontend/emotune-frontend/src/App.css`** — Replaced purple/blue gradients, Spotify green (`#1db954`), `transition: all`, and heavy blur with token-driven studio cards, buttons, analog corner-bracket `.media-viewport`, `.emotion-card`, `.music-card`, `.song-card` grid, amber loading bars, and clean responsive breakpoints. Preserved legacy CSS class selectors (`.spotify-embeds`, `.spotify-open-btn`, etc.) for full selector compatibility.

## 3. Shared Chrome & Authentication Pages
- **`src/components/Header.js` & `Header.css`** — Matte translucent `64px` top bar with bottom hairline, inline 4-bar geometric SVG soundwave mark (replaces `🎶`), `react-icons/fi` icons, clean button hierarchy. Fixed logo `aria-label` from `"VibeTrack home"` to `"VibeTrack"` so it does not collide with the `Home` nav button. All route/auth logic and exact button labels preserved.
- **`src/components/Footer.js` & `src/pages/Home.css`** — Matte studio 4-column footer using the geometric wordmark and `FiGithub`/`FiLinkedin`/`FiInstagram`.
- **`src/pages/Auth.css`** — Removed `backdrop-filter: blur(50px)` and floating purple blurred blobs. Unified matte `#18181B` card (`max-width: 420px`), `44px` labeled inputs, semantic alerts, and crisp password-strength bar.
- **`src/pages/LoginPage.js` & `SignupPage.js`** — Added proper `<label htmlFor>`, `Fi` icons, `role="alert"` on messages, `gsap.matchMedia()` reduced-motion-safe entrance, and updated copy from `"saved playlists"` to `"liked tracks"`.
- **`src/pages/ForgotPasswordPage.js` & `ResetPasswordPage.js`** — Added `<Header />` and migrated from `Home.css` to shared `Auth.css` so all 4 auth pages share one consistent studio layout.

## 4. Landing Page
- **`src/pages/LandingPage.js` & `LandingPage.css`** —
  - Replaced heavy WebGL2 `UmberFlute` hero button with lightweight accessible studio primary button (`Let's Start`, identical navigation target).
  - Replaced floating tilted card + `cursor-glow` + emoji burst + rotating per-char text with an asymmetric studio hero and a custom pure-code **Studio Deck** preview clearly badged `Illustrative preview` (concentric vinyl sleeve, animated CSS waveform bars, timecode, interactive 3-mood preview switcher).
  - Replaced overlapping blur carousel with a clean 3×2 hairline capabilities grid (`Fi` icons, all 6 existing features preserved).
  - Replaced jarring white curved pseudo-element story band with a matte `#0B0B0C` editorial section.
  - Updated 3-step flow with `JetBrains Mono` indices (`01`, `02`, `03`).
  - Guarded GSAP entrances & ScrollTrigger reveals with `gsap.matchMedia("(prefers-reduced-motion: no-preference)")`.

## 5. VibeTrack Workspace & Profile Analytics
- **`src/pages/VibeTrackApp.js` & `VibeTrack.css`** — Asymmetric matte listening room layout (camera + emotion readout stacked left, recommendations right; single column on tablet/mobile), clean empty state with `FiHeadphones`, floating accessible error banner.
- **`src/components/WebcamFeed.js`** — Switched to `FiCamera`/`FiUpload`/`FiX`/`FiRotateCcw` with concise visible labels (`Upload`, `Start Camera`, `Capture`). All camera/upload/compression/reset logic preserved.
- **`src/components/EmotionDisplay.js`** — Clean matte readout card keeping expressive face emojis **only** for the 7 detected emotions alongside capitalized `formatEmotion()` text labels.
- **`src/components/MusicSection.js`** — Switched UI chrome emojis to `FiMusic`/`FiGlobe`/`FiHeart`/`FiPlay`/`FiPause`/`FiSkipBack`/`FiSkipForward`/`FiRefreshCw`/`FiExternalLink`; added quiet monospace pagination counter (`1 / N`). All `aria-label`s, `Open in Apple Music` text, audio playback, and API logic preserved.
- **`src/pages/ProfilePage.js` & `Profile.css`** — Removed leftover Spotify green (`#1db954`), purple text-shadow glows, and global `*, html, body` resets. Organized into clean profile summary card (tabular streak/dominant mood), side-by-side account & password forms, liked songs hairline grid, scrollable mood history timeline with amber dots, quiet summary stats, and accessible toast (`role="status"`).
- **`src/components/MoodCharts.js`** — Restrained studio chart palette (`#D97736` amber lead + muted ochre/slate/sage/terracotta/taupe/steel), matte gridlines, `JetBrains Mono` ticks, full-width lead Line chart, clean Bar/Doughnut/Radar hierarchy, and text axis labels instead of giant emojis.

---

## 6. Landing Page Enhancement (Concept A + B Blend) & Playback Bug Fix

### Disappearing Play/Pause Button Fix (`src/components/MusicSection.js`)
- **Root Cause:** `stopPreview()` called `audio.removeAttribute("src"); audio.load()` while `playingId` was still set, and `audio.play()` rejections with `AbortError` (fired whenever switching tracks mid-load) unconditionally set `failedPreviews[song.id] = true`, unmounting `.preview-btn` even while audio played.
- **Fix:**
  - Added `activeTrackIdRef` cleared **before** resetting `audio.src` in `stopPreview()`.
  - Ignored `AbortError` and stale `play()` promise rejections (`activeTrackIdRef.current !== requestedId`).
  - Hardened `<audio onError>` to ignore empty-`src` resets and events without `audioEl.error`.
  - Kept the button mounted whenever actively playing (`!failedPreviews[song.id] || isPlaying`).
- **Regression Test (`src/App.test.js`):** Added `"MusicSection keeps play/pause button visible across AbortError switch, pause, and ended"`.

### Landing Page Redesign (`src/pages/LandingPage.js` & `LandingPage.css`)
- **Hero (Turntable Poster + Harmonic Oscilloscope):** Oversized `Cabinet Grotesk` masked headline reveal (`"Sound follows your expression."`), large partially cropped animated vinyl record + geometric tonearm with desktop pointer parallax, subtle SVG film grain, supporting dual-sine harmonic oscilloscope SVG horizon, and interactive 5-mood transport strip (`Neutral / Happy / Sad / Angry / Surprise`) clearly marked `Illustrative`.
- **Quiet Marquee Strip:** Hairline scrolling band of the 7 real emotions & 6 supported languages (pauses on hover, static under reduced motion).
- **Sticky Feature Stack (`#features`):** Sticky left editorial heading + `01 / 06` progress rail paired with 6 varied visual panels & bespoke single-stroke SVG schematics.
- **Editorial Manifesto Band:** Oversized statement with scroll-scrubbed amber vertical accent rule.
- **How It Works (`#how-it-works`):** Staggered 3-step editorial layout linked by a scroll-drawn amber SVG connector (`stroke-dashoffset` via `ScrollTrigger`).
- **Final Closing CTA:** Centered invitation framed by subtle concentric vinyl-groove SVG arcs + high-contrast `Let's Start` button.
