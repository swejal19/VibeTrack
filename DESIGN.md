# VibeTrack — Design System (`DESIGN.md`)

> Single source of truth for VibeTrack's redesigned visual identity on branch `feat/ui-ux-redesign`.
> Derived from **Unslop**, **Hallmark v2.0.0**, and **Impeccable v4.13.20** craft rules.
> Strict scope: visual tokens and presentation guidelines only. Zero changes to backend, APIs, routes, or business logic.

---

## 1. Brand Direction & Personality

- **Product:** VibeTrack turns a webcam capture or uploaded photo into 7-class facial emotion detection, 30-second Apple Music/iTunes previews, saved tracks, and weekly mood analytics.
- **Character:** *Tactile, nocturnal, editorial.* Feels like a late-night listening room and analog studio console rather than a neon AI SaaS template.
- **World:** Matte charcoal hardware, warm vinyl sleeve lighting, hairline metal rules, and quiet paper-toned ink.
- **Surface Modes:**
  - **Persuade** (`/` LandingPage): Asymmetric editorial hero, restrained studio mood, clear product preview, generous vertical rhythm.
  - **Operate** (`/vibetrack`, `/profile`, `/login`, `/signup`, `/forgot-password`, `/reset-password`): Crisp scanability, calm matte surfaces, tabular figures, zero distracting backgrounds.
- **Signature Detail:** Quiet **analog timecode & hairline rule** motif — `1px` warm hairlines, nested radii, and monospace tabular counters for step numbers (`01`–`03`), pagination (`1 / 6`), streaks, and mood timestamps.

### Explicitly Banned ("Anti-Slop Floor")
- Purple-to-blue gradients, radial glowing blobs, cursor-following glow orbs.
- Heavy `backdrop-filter: blur(50px)` glassmorphism and colored box/text shadows.
- Emojis as UI chrome icons (`🎶`, `🎵`, `📈`, `🍩`, `📊`, `🎯`, `🧠`, `🔮`, `❤️`, `🎧`, `🌐`, `✖`).
- Gradient headline text, uppercase tracked eyebrow labels, italic display emphasis.
- Nested cards inside cards, rainbow chart bars, `transition: all`, or looping pulse/bounce animations on static elements.
- Leftover Spotify branding (`#1db954` green, Spotify meta descriptions).

---

## 2. Color Tokens (`:root`)

All colors must be consumed via CSS custom properties declared in `src/styles/tokens.css` (imported once in `src/index.css`). Zero raw hex/rgb literals outside `tokens.css` (except Chart.js JS bridge reading computed CSS vars).

### Neutral Ramp (Matte Graphite with Subtle Warm Tint)
| Token | Value | Role |
| --- | --- | --- |
| `--bg-void` | `#0B0B0C` | Deepest surface (sticky header backing, footer base) |
| `--bg-canvas` | `#111113` | Primary page background |
| `--bg-surface` | `#18181B` | Cards, panels, auth containers |
| `--bg-raised` | `#222226` | Inputs, hover states, active rows, controls |
| `--border-subtle` | `rgba(244, 241, 234, 0.08)` | Default hairline divider & card border |
| `--border-strong` | `rgba(244, 241, 234, 0.16)` | Interactive hover / focus border |
| `--text-primary` | `#F4F1EA` | Headlines, primary copy (verified `16.72:1` on canvas, `15.71:1` on surface) |
| `--text-secondary` | `#A8A49B` | Supporting copy, labels, secondary icons (verified `7.59:1` on canvas, `7.13:1` on surface) |
| `--text-muted` | `#928E86` | Captions, timestamps, meta (bumped from `#807C74` `4.26:1` → verified `>= 4.8:1` on raised, `> 5.3:1` on canvas/surface) |

### Accent (Single Intentional Hue — Warm Studio Amber)
| Token | Value | Role |
| --- | --- | --- |
| `--accent` | `#D97736` | Active selections, focus highlights, timeline line, primary chart lead |
| `--accent-hover` | `#E5884A` | Hover state for accent controls |
| `--accent-soft` | `rgba(217, 119, 54, 0.14)` | Subtle tinted chip/active surface |
| `--accent-ink` | `#0B0B0C` | High-contrast dark ink placed on `--accent` (> 7:1) |

### Semantic Colors (Toned Down)
| Token | Value | Role |
| --- | --- | --- |
| `--positive` | `#4CC38A` | Success feedback, saved state |
| `--positive-soft` | `rgba(76, 195, 138, 0.12)` | Success banner background |
| `--negative` | `#E5484D` | Error borders, indicators (`4.53:1` on surface) |
| `--negative-text` | `#F2797D` | Error text on dark surfaces (verified `6.59:1` on surface) |
| `--negative-soft` | `rgba(229, 72, 77, 0.12)` | Error banner background |
| `--warning` | `#E5A93C` | Weak password / neutral caution states |

### Chart Series Palette (Restrained, Purposeful — MoodCharts)
Used only inside `MoodCharts.js` when multiple emotion categories must be distinguished:
- Primary / Lead: `#D97736` (Amber)
- Secondary neutrals & muted studio hues: `#E5A93C` (Ochre), `#8B9BB4` (Slate), `#4CC38A` (Sage), `#C96A5B` (Terracotta), `#9C968A` (Warm Taupe), `#6B6E78` (Steel)

---

## 3. Typography (Fontshare + Monospace)

Loaded in `public/index.html`:
- **Display:** `Cabinet Grotesk` (Fontshare, weights `500`, `600`) — page & hero titles, section headings.
- **Interface / Body:** `Satoshi` (Fontshare, weights `400`, `500`, `600`) — navigation, forms, cards, body copy.
- **Mono / Figures:** `JetBrains Mono` (Google Fonts, weights `400`, `500`) — `tabular-nums` for streaks, timestamps, step indices, chart ticks, pagination.

```css
--font-display: 'Cabinet Grotesk', 'Satoshi', system-ui, -apple-system, sans-serif;
--font-sans: 'Satoshi', system-ui, -apple-system, sans-serif;
--font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, monospace;
```

### Type Scale
| Role | Token | Size | Line Height | Weight | Tracking |
| --- | --- | --- | --- | --- | --- |
| Meta / Caption | `--text-xs` | `0.75rem` (12px) | `1.35` | `400` | `0.01em` |
| Secondary / Helper | `--text-sm` | `0.875rem` (14px) | `1.45` | `400` | `0` |
| Body / Nav / Inputs | `--text-base` | `0.9375rem` (15px) | `1.55` | `400` / `500` | `0` |
| Card Title / Subhead | `--text-lg` | `1.125rem` (18px) | `1.35` | `500` | `-0.01em` |
| Section Heading | `--text-2xl` | `clamp(1.75rem, 2.5vw, 2.25rem)` | `1.15` | `500` | `-0.02em` |
| Stat Figure | `--text-stat` | `clamp(1.75rem, 2vw, 2rem)` | `1.05` | `500` | `-0.02em` (`tabular-nums`) |
| Hero Headline | `--text-hero` | `clamp(2.35rem, 4.8vw, 4.25rem)` | `1.04` | `500` | `-0.03em` |

**Rules:** Sentence case everywhere; no `700–900` weights; no negative tracking on text `< 16px`; no italics for emphasis.

---

## 4. Spacing, Layout & Radii

### 4px Spacing Scale
`--space-1: 4px`, `--space-2: 8px`, `--space-3: 12px`, `--space-4: 16px`, `--space-5: 20px`, `--space-6: 24px`, `--space-8: 32px`, `--space-10: 40px`, `--space-12: 48px`, `--space-16: 64px`, `--space-20: 80px`, `--space-24: 96px`.

### Container & Grid Rules
- Max container width: `1240px` (`1280px` on `/profile` & `/vibetrack`), centered with responsive side gutters (`24px` desktop, `16px` mobile).
- `html, body { overflow-x: clip; }` (never `100vw` or `overflow-x: hidden`).
- Grid image tracks use `minmax(0, 1fr)`; display headings use `min-width: 0; overflow-wrap: break-word;`.
- Breakpoints: `1440px` (wide), `1024px` (laptop), `768px` (tablet), `600px` (mobile), `360px` (small mobile).

### Nested Radii
- `--radius-xs`: `4px` (keycaps, tiny tags)
- `--radius-sm`: `8px` (buttons, inputs, small controls, album art inside `16px` card)
- `--radius-md`: `12px` (song rows, sub-panels, toast notifications)
- `--radius-lg`: `16px` (cards, auth container, webcam frame)
- `--radius-full`: `9999px` (avatars, audio play/pause button where appropriate)

---

## 5. Components & States

- **Buttons:** Height `40px` default (`36px` header nav, `44px` hero CTA, `>= 40px` mobile touch targets).
  - *Primary:* `--text-primary` fill (`#F4F1EA`), `--bg-void` ink (`#0B0B0C`). No glow. Hover darkens subtly to `#E5E0D6`; active `scale(0.98)`.
  - *Accent (sparingly):* `--accent` fill, `--accent-ink` text.
  - *Secondary:* `--bg-raised` fill, `1px solid var(--border-subtle)`, `--text-primary` text.
  - *Ghost / Text:* transparent fill, `--text-secondary` text, hover `--text-primary`.
  - *Danger (Logout / Remove):* ghost or raised border; hover tints `--negative` text & `--negative-soft` bg.
- **Inputs & Selects:** `44px` height, `--bg-raised`, `1px solid var(--border-subtle)`, `--radius-sm`. Focus: `--border-strong` + instant `2px solid var(--accent)` `:focus-visible` outline (`outline-offset: 2px`).
- **Cards:** `--bg-surface`, `1px solid var(--border-subtle)`, `--radius-lg`, `24px` padding (`16px` mobile). Flat hairline depth — zero blur, zero colored glow, zero nested card-in-card clutter.
- **Header (`Header.js`):** Single `60px` sticky top bar, opaque translucent `#0B0B0C` (subtle `92%` alpha + `1px` bottom hairline). Wordmark left (clean SVG waveform mark or plain wordmark in `Cabinet Grotesk`, no emoji), route/auth-aware actions right.
- **Icons:** `react-icons/fi` (Feather thin stroke `1.5–1.75`, zero new npm packages!). Uniform `16px` in buttons/nav, `18px` in cards/lists, inheriting text color.
- **Focus & Accessibility:** Instant `:focus-visible` ring on every interactive control (`outline: 2px solid var(--accent); outline-offset: 2px`). Minimum `4.5:1` text contrast. Proper `aria-label`s preserved on icon-only controls.

---

## 6. Motion & Reduced Motion

- **Single easing curve:** `--ease-out: cubic-bezier(0.22, 1, 0.36, 1);`
- **Durations:**
  - `--dur-fast: 140ms` (hover, press, focus-color)
  - `--dur-mid: 220ms` (dropdowns, toasts, state swaps)
  - `--dur-enter: 420ms` (single page-load / ScrollTrigger fade + `10px` rise)
- **Rules:** Transition only `color`, `background-color`, `border-color`, `opacity`, `transform`. Never `transition: all`, never animate `width`/`height`/`top`/`left`. Respect `@media (prefers-reduced-motion: reduce)` in both CSS and GSAP (`gsap.matchMedia()`).
