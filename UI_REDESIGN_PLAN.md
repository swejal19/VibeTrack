# VibeTrack — Complete Website UI Redesign Plan (`UI_REDESIGN_PLAN.md`)

**Branch:** `feat/ui-ux-redesign` (branched from `deploy/production-readiness` @ `1d96e0c`)
**Status:** Planning & audit complete — **awaiting explicit user approval before modifying any frontend UI files.**
**Unrelated unstaged file preserved untouched:** `ml/experiments/colab_e2_e4.ipynb` (6-line notebook diff, will not be staged/modified).

---

## 1. Existing Frontend Stack & Baseline Verification

- **Framework:** React `19.1.1`, React Router `7.9.4`, Create React App (`react-scripts 5.0.1`)
- **HTTP & Media:** `axios 1.13.2`, `react-webcam 7.2.0`
- **Data Viz:** `chart.js 4.5.1`, `react-chartjs-2 5.3.1`
- **Motion:** `gsap 3.13.0`, `@gsap/react 2.1.2`
- **Icons:** `react-icons 5.5.0` *(we will standardize on `react-icons/fi` Feather line icons — zero new packages!)*
- **Unused/heavy deps noted (NOT removed during redesign unless approved):** `@lottiefiles/dotlottie-react`, `@splinetool/react-spline`
- **Baseline Tests (`npm test -- --watchAll=false`):** **PASS** — `1/1` suite, **`13/13` tests passed** (`3.54s`).
- **Baseline Build (`npm run build`):** **PASS** — `main.90ec9d95.js` (`74.93 kB` gzip), `main.7ee220d8.css` (`3.91 kB` gzip).
- **Before-redesign screenshots:** Not yet captured (will capture live desktop/tablet/mobile screenshots via browser verification during execution before switching styles).

---

## 2. Skills Installed & Resource Evaluation

All 5 requested repositories were shallow-cloned locally to `.agents/skills/` (kept local, **not** committed to Git unless requested):

| Resource | Status | How It Will Be Used |
| --- | --- | --- |
| **`heydamir/unslop`** (CC-BY-4.0) | Installed & `SKILL.md` + `tokens.md` read | Drives our 9-pass audit & redesign order (spacing → color → icons → copy → type → layout → details → visuals → motion). |
| **`Nutlope/hallmark`** (v2.0.0) | Installed & `SKILL.md` read | Enforces *The Floor* hard rules (`:root` tokens, `overflow-x: clip`, `:focus-visible`, `prefers-reduced-motion`, no tracked uppercase eyebrows, no purple/blue gradients, no emoji icons, no nested cards). |
| **`pbakaus/impeccable`** (v4.13.20) | Installed & `SKILL.md` read | Guides surface modes (*Persuade* on `/`, *Operate* on `/vibetrack`, `/profile`, auth pages), contrast/UX audit, and verification polish. |
| **`lucasmarkes/hairline`** (MIT) | Installed & `README.md` + `hairline-create/SKILL.md` read | Reference for optional lightweight pointer-reactive isometric SVG line figure on the landing page (no heavy WebGL needed, zero deps). |
| **`vellum-ai/originkit`** | Installed & `SKILL.md` read | Evaluated — fetching new components requires an API key (10/day). Note: existing `UmberFlute.js` WebGL2 button is already in the repo (see Open Decision below). |
| **`meta/astryx`** | Evaluated via official docs | **Compatible technically** (React `19.1.1` meets Astryx's React 19 req; ships pre-compiled CSS + `@stylexjs/stylex`), **but NOT recommended to install**: adds a large enterprise component suite unnecessary for VibeTrack's 7-page app and conflicts with our minimal-dependency goal. We adopt its token-cascade and accessible focus/state principles via pure CSS variables instead. |
| **Fontshare / Google Fonts** | Selected | `Cabinet Grotesk` (Display) + `Satoshi` (UI/Body) from Fontshare; `JetBrains Mono` (tabular figures) from Google Fonts. |
| **Supahero / MotionSites / GSAP / 21st.dev** | Reference | Asymmetric split hero composition (Supahero), restrained `cubic-bezier(0.22, 1, 0.36, 1)` motion & ScrollTrigger reveals (MotionSites + GSAP), crisp interactive control patterns (21st.dev). |

---

## 3. Existing UI Audit (Unslop + Impeccable Findings)

Heavy AI-generated design tells found across the current codebase:
1. **Purple/blue gradients & neon glows everywhere:**
   - `Header.css`: `linear-gradient(45deg, #4568dc, #b06ab3)`, `box-shadow: 0 4px 90px rgba(66, 0, 75, 0.685)`, white glow button shadows.
   - `LandingPage.css`: `#ffffff -> #9b6bff` gradient headings, `#8638fc -> #be5cff` story heading, radial purple wash, `cursor-glow` orb, glowing floating `music-glass-card`.
   - `Profile.css`: `text-shadow: 0 0 26px rgba(29,185,84,0.6)` neon green glows on headings, `box-shadow: 10px 4px 30px purple`, leftover Spotify green `#1db954`.
   - `Auth.css`: `backdrop-filter: blur(50px)`, giant blurred floating purple blobs (`blob-left`, `blob-right`), glowing purple input focus.
   - `VibeTrack.css`: `vibe-blob` pink/cyan/purple washes, grid overlay, glowing halo.
   - `App.css`: `linear-gradient(90deg, #6a5acd, #9041ff)`, `#1db954` Spotify-green "Open in Apple Music" button & loading bars, pink heart glow burst.
2. **Inconsistent typography & design tokens:**
   - `Poppins` everywhere (overused default), no monospace tabular numerals for streaks/dates/timecodes.
   - Three conflicting variable schemes (`--primary-color`, `--gs-accent1/--gs-accent2`, hardcoded `#6a5acd`/`#1db954`/`#8b5cf6`).
   - Mixed radii (`10/12/14/16/18/20/22/26/28px`) and off-grid paddings (`58px 28px`, `34px 28px`, `42px 22px`).
   - `index.css` is empty.
3. **Emoji overuse as UI chrome:**
   - Header logo `🎶`, MusicSection `🎵`, `🌐`, `❤️`, `🎧`, ProfilePage `❤️`, `🧠`, `🔮`, `🔥`, `✖`, MoodCharts `📈`, `🍩`, `📊`, `🎯`, LandingPage hover emojis around CTA.
4. **Auth page inconsistency & leftover Spotify copy:**
   - `ForgotPasswordPage.js` and `ResetPasswordPage.js` do **not** render `<Header />` and import `Home.css` instead of `Auth.css` (completely mismatched layout).
   - `public/index.html` meta description still says `"personalized Spotify music recommendations"`.
   - `LoginPage.js` / `SignupPage.js` say `"saved playlists"` (app saves liked songs, not playlists).
   - `LandingPage.js` has jarring full-white `curved-story-section` sandwiched between black curved pseudo-elements + filler line-broken copy and heavy rotating per-character GSAP animations.
5. **Motion & CSS hygiene defects:**
   - `transition: all` in `App.css`, `Auth.css`, `LandingPage.css`.
   - `overflow-x: hidden` instead of `overflow-x: clip` on `body`/`html`.
   - Missing `:focus-visible` outlines and missing `prefers-reduced-motion: reduce` fallbacks.
   - `cursor-glow` mousemove listener running continuously on desktop.
   - `Header.css` uses `box-shadow` glow and un-scoped `.primary`, `.login`, `.signup` class names.
   - `Profile.css` defines global `*, *::before, *::after` and `html, body` overrides inside a page CSS file.
   - `MusicSection` / `Header` / `EmotionDisplay` tests rely on exact text & `aria-label`s — must preserve strictly!

---

## 4. Page Inventory & Functionality Checklist (100% Preserved)

| Route | Component | Mode | Existing Functionality to Preserve |
| --- | --- | --- | --- |
| `/` | `LandingPage.js` | Persuade | Auth-aware Header (Login/Sign Up vs Logout), CTA navigates to `/vibetrack` (auth) or `/login` (guest), 6 feature items (carousel/interactive), story section, 3-step flow, Footer links. |
| `/login` | `LoginPage.js` | Operate | Email/password form, client validation, `loginUser()`, `AuthContext.login()`, `getSafeRedirectPath()`, spinner, error/success messages, links to `/forgot-password` & `/signup`, `PublicOnlyRoute`. |
| `/signup` | `SignupPage.js` | Operate | Name/email/password form, strength meter (`weak`/`medium`/`strong`), client validation, `signupUser()`, redirect to `/login`, link to `/login`, `PublicOnlyRoute`. |
| `/forgot-password` | `ForgotPasswordPage.js` | Operate | Email form, validation, `forgotPassword()`, loading & status message, back to `/login`. *(Add consistent `<Header />` & shared Auth layout!)* |
| `/reset-password` | `ResetPasswordPage.js` | Operate | Reads `email`/`token` from query string (redirects to `/forgot-password` if missing), new + confirm password validation, strength indicator, `resetPassword()`, redirect to `/login`, back to `/login`. *(Add consistent `<Header />` & shared Auth layout!)* |
| `/vibetrack` | `VibeTrackApp.js` | Operate | Protected route, `WebcamFeed` (start camera, capture JPEG, cancel, upload <=5 MB JPEG/PNG/WebP, canvas compression, reset), `EmotionDisplay` (`formatEmotion()`, 7 states + empty + processing), `MusicSection` (language filter across 7 options, 3-per-page prev/next/refresh, single shared `<audio>` 30s preview with error handling, `Open in Apple Music` link, Like button with heart state & duplicate handling, empty/error/loading states), retry error banner. |
| `/profile` | `ProfilePage.js` | Operate | Protected route, fetch profile (handles 401/403/422 logout redirect), instant avatar upload (compress 800px -> Cloudinary), update full name, change password, liked songs grid (artist, date, external link, remove button), mood history timeline (UTC dates), streak/dominant mood/summary card, `MoodCharts` (Line, Doughnut, Bar, Radar), auto-dismiss toast. |
| `*` | `LandingPage.js` | Persuade | Wildcard fallback route preserved. |

---

## 5. Page-by-Page Redesign Plan

1. **Foundation (`src/styles/tokens.css`, `src/index.css`, `public/index.html`):**
   - Load `Cabinet Grotesk` + `Satoshi` (Fontshare) and `JetBrains Mono` (Google Fonts).
   - Update `public/index.html` meta description (replace leftover Spotify wording with Apple Music/iTunes).
   - Create `src/styles/tokens.css` with the complete `DESIGN.md` palette, typography, spacing, radii, shadows, motion tokens, `:focus-visible`, `overflow-x: clip`, and `prefers-reduced-motion`.
   - Clean up global rules in `src/index.css` & `src/App.css` (remove unused legacy `.song-placeholder`, `.spotify-embeds` glow styles, global scrollbar neon gradients, `transition: all`).
2. **Shared Chrome (`Header.js/.css`, `Footer.js`):**
   - Matte `#0B0B0C` sticky bar (`60px`) with subtle bottom hairline, clean wordmark + tiny inline geometric waveform SVG mark (no emoji).
   - Feather line icons (`react-icons/fi`), crisp button hierarchy (`Login` ghost, `Sign Up` solid warm off-white, `Logout` subtle danger hover). Preserve **100%** of exact test labels (`Login`, `Sign Up`, `Home`, `Profile`, `Back`, `Logout`).
   - Minimal 4-column studio Footer using semantic `<button>`/`<Link>` styling, zero glows.
3. **Landing Page (`LandingPage.js/.css`):**
   - **Hero (Asymmetric Split, Supahero-inspired):** Left column — restrained `Cabinet Grotesk` headline (*"Music tuned to how you look"* or preserve *"AI That Listens to Your Mood"* cleanly without per-char rotation), 1 crisp sentence, primary warm off-white CTA (`Let's Start` — crisp button, zero glow/floating emojis). Right column — live, **realistic product preview card** built in code (matte studio listening module showing a subtle detected mood readout, minimal audio waveform hairline bars, and album-sleeve-style track bar — zero fake stats!).
   - **Capabilities / Engine Section:** Replace floating overlapping blur carousel with a clean 3×2 hairline grid (or interactive tabbed preview + quiet cards) using `Fi` icons and crisp sentence-case titles. Preserve all 6 existing features & titles.
   - **Story Section:** Replace jarring white-curve section with a cohesive matte dark editorial band separated by a single `1px` hairline rule, clean readable `62ch` measure, strong hierarchy.
   - **How It Works (`01`–`03`):** Clean horizontal 3-column numbered index (`01`, `02`, `03` in `JetBrains Mono`) separated by subtle hairlines, collapsing neatly on tablet/mobile.
   - **Motion:** Single `gsap.matchMedia()`-guarded entrance (fade + `10px` rise, `420ms`, `power3.out`) and subtle ScrollTrigger reveals. Completely removes `cursor-glow`, floating blobs, and parallax tilt gimmicks.
4. **Authentication Pages (`LoginPage.js`, `SignupPage.js`, `ForgotPasswordPage.js`, `ResetPasswordPage.js`, `Auth.css`):**
   - All 4 pages share one clean centered studio layout with `<Header />`, matte `#18181B` card (`max-width: 420px`, `1px solid var(--border-subtle)`), no floating blurred blobs, clean labeled/accessible inputs (`44px`), `Fi` icons, crisp amber password-strength bar, subtle semantic feedback banners.
5. **VibeTrack Workspace (`VibeTrackApp.js/.css`, `WebcamFeed.js`, `EmotionDisplay.js`, `MusicSection.js`):**
   - Asymmetric workspace layout (`minmax(0, 1fr)` camera/capture + emotion status column on left, wide recommendation panel on right on desktop; stacked cleanly on tablet/mobile).
   - `WebcamFeed`: clean studio viewfinder frame (`1px` border, corner tick marks — signature detail!), crisp labeled icon buttons (`FiUpload`, `FiCamera`, `FiX`, `FiRotateCcw`) with accessible tooltips.
   - `EmotionDisplay`: compact matte status readout showing clean `Fi` / minimal mood icon badge + capitalized emotion name in `Cabinet Grotesk` (zero gradient text!). Preserves `formatEmotion()` export and exact rendered emotion text for tests.
   - `MusicSection`: clean language `<select>`, crisp track rows with `64px` artwork, title/artist, top-right Heart icon (`FiHeart` — preserving `aria-label="Like ${song.name}"`), bottom-right Play/Pause (`FiPlay`/`FiPause`) + clean amber/off-white `Open in Apple Music` pill (`aria-label` & exact text preserved!), quiet monospace pagination counter (`1 / 6`), minimal loading bars in amber.
6. **Profile & Analytics (`ProfilePage.js/.css`, `MoodCharts.js`):**
   - Remove leftover Spotify green (`#1db954`), purple text-shadow glows, and global CSS resets.
   - Top row: compact profile summary card (clean square-rounded avatar, edit overlay/button, tabular streak & dominant mood stats) beside clean side-by-side *Account Details* & *Change Password* forms.
   - Liked Songs: clean 3/2/1-column hairline list with artwork-free compact rows (song, artist, UTC date, `Open` link, `FiX` remove button).
   - Mood History + Summary: 2-column split (scrollable hairline timeline with amber dots + quiet summary block).
   - Weekly Analytics (`MoodCharts.js`): chart hierarchy — Line chart full-width/lead (`#D97736` amber), paired with clean Doughnut, Bar (clean text labels instead of giant emojis on x-axis), and Radar charts styled with matte gridlines & `JetBrains Mono` ticks.

---

## 6. Files Expected to Change

**New files:**
- `frontend/emotune-frontend/src/styles/tokens.css`
- `DESIGN.md`, `UI_REDESIGN_PLAN.md`, `UI_CHANGELOG.md`, `UI_TEST_REPORT.md`

**Modified frontend files (presentation layer only — zero backend/API/state changes):**
- `frontend/emotune-frontend/public/index.html`
- `frontend/emotune-frontend/src/index.css`
- `frontend/emotune-frontend/src/App.css`
- `frontend/emotune-frontend/src/components/Header.js` & `Header.css`
- `frontend/emotune-frontend/src/components/Footer.js`
- `frontend/emotune-frontend/src/components/WebcamFeed.js`
- `frontend/emotune-frontend/src/components/EmotionDisplay.js`
- `frontend/emotune-frontend/src/components/MusicSection.js`
- `frontend/emotune-frontend/src/components/MoodCharts.js`
- `frontend/emotune-frontend/src/pages/LandingPage.js` & `LandingPage.css`
- `frontend/emotune-frontend/src/pages/LoginPage.js`
- `frontend/emotune-frontend/src/pages/SignupPage.js`
- `frontend/emotune-frontend/src/pages/ForgotPasswordPage.js`
- `frontend/emotune-frontend/src/pages/ResetPasswordPage.js`
- `frontend/emotune-frontend/src/pages/Auth.css`
- `frontend/emotune-frontend/src/pages/VibeTrackApp.js` & `VibeTrack.css`
- `frontend/emotune-frontend/src/pages/ProfilePage.js` & `Profile.css`
- `frontend/emotune-frontend/src/pages/Home.css` (footer styles aligned to tokens)

**Strictly untouched:**
- All `backend/` files, database configs, `render.yaml`, `vercel.json`, `.github/workflows/ci.yml`, `ml/` files, `.env*`, `AuthContext.js`, `ProtectedRoute.js`, `api/backend.js`, `App.js` routing & guards.

---

## 7. Open Decisions for User Approval

1. **Accent color:** Approve **Warm Studio Amber (`#D97736`)** on matte graphite (`#111113`), or prefer a different accent (e.g., slate blue/teal/sage/monochrome)?
2. **Hero CTA (`UmberFlute.js`):** Replace the heavy WebGL2 `UmberFlute` button with a crisp, accessible, zero-overhead studio primary button (recommended for speed & restraint), OR keep `UmberFlute` restyled in matte graphite/amber?
3. **Hero visual:** Build a pure-code live studio product preview card in the hero (recommended — zero deps, super crisp), OR add a lightweight Hairline isometric line figure?
4. **Emojis in `EmotionDisplay`:** Replace all UI chrome emojis (`🎶`, `❤️`, `📈`, etc.) with clean Feather line icons; for the 7 **detected emotion** states, should we use clean line icons (recommended for visual consistency) or keep minimal expressive face emojis only inside `EmotionDisplay`?
