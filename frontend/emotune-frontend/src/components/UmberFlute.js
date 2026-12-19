/* eslint-disable */
// Umber Flute — Originkit (adapted to plain JS & compact button sizing for VibeTrack)

import React, { useEffect, useRef, useState } from "react";

const MAX_DPR = 2;
const PIXEL_CAP = 2.6e6;
const PERSPECTIVE = 1000;
const MARGIN_X = 0.25;
const MARGIN_T = 0.2;
const MARGIN_B = 0.45;
const UNIT_H = 200;

const LOOP_S = 3.1;

// Scene motion: [mean, cos, sin] of the loop phase, in scene units.
const EDGE_A0 = [-58.76, 33.63, -3.4];
const EDGE_A1 = [0.1736, -0.339, 0.0943];
const EDGE_A2 = [1.66, 1.769, -0.579];
const DISC_X = [-163.8, 4.18, 4.16];
const DISC_Y = [-18.4, 34.2, -14.96];
const DISC_R = [156.2, -2.74, -7.41];
const POOL_K = [1.089, -0.089, 0.344];
const POOL_AT = [-139.7, 133.2];
const POOL_TINT = 2.0;
const GLOW_K = [0.175, -0.175, 0];
const GLOW_AT = [-250, 20];
const LIGHT_SIZE = [230, 200];

// Reeds.
const REEDS = 6;
const REED_M = 0.275;
const REED_DY = 22.1;
const REED_JOINT = 0.05;
const REED_LENS = 0.04;

// Scene tone.
const GROUND_GX = 0.088;
const GROUND_GY = -0.853;
const SOFT = 6.07;
const SHADE_SINK = 0.107;
const EMBER_GLOW = 0.106;
const EMBER_WIDE = 11.1;
const EMBER_LINE = 0.2;
const EMBER_THIN = 4.2;

// Glass.
const FROST_K = 1.0;
const FROST_OFF = 4 / 200;
const FROST_D = 10 / 200;
const TOP_K = 0.22;
const TOP_D = 4 / 200;
const HAZE_K = 0.12;
const HAZE_D = 14 / 200;
const SHADOW_A = 0.22;
const SHADOW_DY = 0.06;
const SHADOW_D = 0.11;

const LABEL_SIZE = 0.302;

// Interaction.
const LENS_R = 62;
const LENS_MAG = 1.5;
const LENS_RIM = 1.35;
const PRISM = 0.12;
const STRETCH = 0.4;
const STRETCH_V = 700;
const PULSE = 0.35;
const WOBBLE = 22;
const WOBBLE_DECAY = 3.2;
const SQUISH = 0.975;

const DEFAULT_FONT = {
  fontFamily: '"Poppins", "Inter", system-ui, sans-serif',
  fontWeight: 700,
  letterSpacing: "0.01em",
};

const DEFAULT_SCENE = {
  ground: "#4A3A6B",
  shade: "#12061E",
  ember: "#C6AFFF",
  glow: "#7B5CFF",
};

const DEFAULT_PLACEMENT = { x: 0, y: 0, angle: 0, tilt: 0 };
const DEFAULT_RESPONSE = { lens: 5, bend: 5, prism: 5, ripple: 5 };
const DEFAULT_ADVANCED = {
  refraction: 100,
  step: 100,
  frost: 100,
  joints: 100,
  rim: 100,
  shadow: 100,
};

function clamp(x, a, b) {
  return x < a ? a : x > b ? b : x;
}

function resolveRGB(el, c, fb) {
  const prev = el.style.color;
  el.style.color = "";
  el.style.color = c;
  const out = getComputedStyle(el).color;
  el.style.color = prev;
  const m = out.match(/[\d.]+/g);
  if (!m || m.length < 3) return fb;
  return [+m[0], +m[1], +m[2]];
}

function sdRoundRect(x, y, hw, hh, r) {
  const qx = Math.abs(x) - hw + r;
  const qy = Math.abs(y) - hh + r;
  return Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) + Math.min(Math.max(qx, qy), 0) - r;
}

function harm(k, co, si) {
  return k[0] + k[1] * co + k[2] * si;
}

function fontPx(v) {
  if (typeof v === "number") return v > 0 ? v : null;
  if (typeof v !== "string") return null;
  const m = v.trim().match(/^([\d.]+)\s*(px|rem|em)?$/i);
  if (!m) return null;
  const n = parseFloat(m[1]) * (m[2] && m[2].toLowerCase() !== "px" ? 16 : 1);
  return n > 0 ? n : null;
}

const f = (x) => x.toFixed(4);

const VS = `#version 300 es
void main() {
    vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}`;

const FS = `#version 300 es
precision highp float;
uniform vec2 uRes;
uniform vec4 uBox;
uniform float uRad;
uniform float uPx;
uniform vec4 uEdge;
uniform vec2 uLight;
uniform vec4 uDisc;
uniform vec2 uReed;
uniform vec4 uLook;
uniform vec4 uHand;
uniform vec4 uLens;
uniform vec3 uVel;
uniform vec4 uWob;
uniform vec3 uGround;
uniform vec3 uShade;
uniform vec3 uEmber;
uniform vec3 uGlow;
out vec4 outColor;

float sdRound(vec2 p, vec2 b, float r) {
    vec2 q = abs(p) - b + r;
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}

vec3 scene(vec2 q) {
    float dA = q.y - (uEdge.x + uEdge.y * q.x + uEdge.z * 0.001 * q.x * q.x);
    float dB = uDisc.z - length(q - uDisc.xy);
    float d = max(dA, dB);
    float cover = 1.0 / (1.0 + exp(-d / ${f(SOFT)}));
    vec3 ground = uGround * max(0.0, 1.0 + ${f(GROUND_GX)} * q.x / 300.0 + ${f(GROUND_GY)} * q.y / 100.0);
    vec3 col = mix(ground, uShade - ${f(SHADE_SINK)}, cover);
    float e = d / ${f(EMBER_WIDE)};
    float t = d / ${f(EMBER_THIN)};
    col += uEmber * (${f(EMBER_GLOW)} * exp(-e * e) + ${f(EMBER_LINE)} * exp(-t * t));
    vec2 lp = (q - vec2(${f(POOL_AT[0])}, ${f(POOL_AT[1])})) / vec2(${f(LIGHT_SIZE[0])}, ${f(LIGHT_SIZE[1])});
    vec2 lg = (q - vec2(${f(GLOW_AT[0])}, ${f(GLOW_AT[1])})) / vec2(${f(LIGHT_SIZE[0])}, ${f(LIGHT_SIZE[1])});
    float lit = 0.55 + 0.45 * cover;
    col += uGround * ${f(POOL_TINT)} * uLight.x * exp(-dot(lp, lp)) * lit;
    col = max(col, 0.0);
    vec3 tint = uGlow / max(dot(uGlow, vec3(0.3, 0.59, 0.11)), 0.02);
    return col * mix(vec3(1.0), tint, uLight.y * exp(-dot(lg, lg)));
}

vec3 reed(float i, float x, float y, float n, float rw) {
    float c = (i + 0.5) * rw - 0.5 * n * rw;
    float wob = uWob.y * sin(18.0 * uWob.z - abs(c - uWob.x) / 45.0) * step(abs(c - uWob.x) / 45.0, 18.0 * uWob.z);
    vec2 q = vec2(c + x * uReed.x + wob, y + (i - 0.5 * (n - 1.0)) * uReed.y);
    return scene(q);
}

void main() {
    vec2 frag = vec2(gl_FragCoord.x, uRes.y - gl_FragCoord.y);
    vec2 p = frag - uBox.xy;
    float H = uBox.w * 2.0;
    float W = uBox.z * 2.0;
    float sd = sdRound(p, uBox.zw, uRad);
    float cover = clamp(0.5 - sd, 0.0, 1.0);

    float ss = sdRound(p - vec2(0.0, ${f(SHADOW_DY)} * H), uBox.zw, uRad);
    float shadow = uLook.w * ${f(SHADOW_A)} * exp(-max(ss, 0.0) / (${f(SHADOW_D)} * H));
    vec2 ed = min(frag, uRes - frag);
    shadow *= smoothstep(0.0, 0.12 * H, min(ed.x, ed.y));
    if (cover <= 0.0) {
        outColor = vec4(0.0, 0.0, 0.0, shadow);
        return;
    }

    float su = ${f(UNIT_H)} / H;
    float n = uDisc.w;
    float rw = W * su / n;
    float xs = (p.x + uBox.z) * su;
    float y = p.y * su;
    float i = clamp(floor(xs / rw), 0.0, n - 1.0);
    float x = xs - (i + 0.5) * rw;

    float w = 0.0;
    float rr = 2.0;
    vec2 rel = p * su - uHand.xy;
    if (uLens.x > 0.0) {
        vec2 sr = vec2(dot(rel, uVel.xy), dot(rel, vec2(-uVel.y, uVel.x)));
        rr = length(sr * vec2(1.0 / uVel.z, sqrt(uVel.z))) / uLens.x;
        w = 1.0 - smoothstep(1.0 - 1.5 * su * uPx / uLens.x, 1.0, rr);
    }

    vec3 col = vec3(0.0);
    if (w < 1.0) {
        col = reed(i, x, y, n, rw);
        float toJ = 0.5 * rw - abs(x);
        float aa = 1.2 * su;
        if (toJ < aa) {
            float j = i + sign(x);
            if (j >= 0.0 && j <= n - 1.0) {
                vec3 nb = reed(j, x - sign(x) * rw, y, n, rw);
                col = mix(nb, col, 0.5 + 0.5 * toJ / aa);
            }
        }
        float u2 = 2.0 * x / rw;
        float jl = toJ / (1.6 * su * uPx);
        col += uLook.y * (${f(REED_LENS)} * u2 * u2 * u2 * u2 + ${f(REED_JOINT)} * exp(-jl * jl));
    }
    if (w > 0.0) {
        vec2 c0 = uHand.xy + vec2(0.0, uHand.z);
        float t = min(rr * rr, 1.0);
        vec2 v = rel * mix(1.0 / uLens.y, uLens.z, t);
        vec3 lc;
        if (uLens.w > 0.0) {
            float dsp = uLens.w * t;
            lc = vec3(scene(c0 + v * (1.0 - dsp)).r, scene(c0 + v).g, scene(c0 + v * (1.0 + dsp)).b);
        } else {
            lc = scene(c0 + v);
        }
        float e1 = (rr - 0.86) / 0.07;
        lc *= 1.0 - 0.25 * exp(-e1 * e1);
        vec2 dir = rel / max(length(rel), 1e-3);
        float low = max(dot(dir, vec2(0.45, 0.89)), 0.0);
        lc += 0.24 * smoothstep(0.5, 0.92, rr) * (1.0 - smoothstep(0.92, 1.0, rr)) * low * low * vec3(1.0, 0.96, 0.9);
        float e2 = (rr - 0.97) / max(0.035, 1.2 * su * uPx / uLens.x);
        lc += (0.18 + 0.4 * max(dot(dir, vec2(-0.6, -0.8)), 0.0)) * exp(-e2 * e2);
        vec2 hl = (rel / uLens.x - vec2(-0.36, -0.42)) / vec2(0.16, 0.11);
        lc += 0.22 * exp(-dot(hl, hl));
        col = mix(col, lc, w);
    }

    float ax = abs(p.x);
    float inner = uBox.z - uRad;
    float yb = ax <= inner ? uBox.w : uBox.w - uRad + sqrt(max(uRad * uRad - (ax - inner) * (ax - inner), 0.0));
    float dBot = max(yb - p.y, 0.0) / H;
    float dE = max(-sd, 0.0);
    float frost = uLook.x * ${f(FROST_K)} * exp(-max(dBot - ${f(FROST_OFF)}, 0.0) / ${f(FROST_D)});
    frost += uLook.x * ${f(TOP_K)} * exp(-(p.y + uBox.w) / (${f(TOP_D)} * H));
    frost += uLook.x * ${f(HAZE_K)} * exp(-dE / (${f(HAZE_D)} * H));
    col = mix(col, vec3(0.93, 0.93, 0.94), clamp(frost * (1.0 - 0.65 * w), 0.0, 1.0));

    float lineD = dE / (0.9 * uPx);
    col = mix(col, vec3(0.93, 0.92, 0.92), clamp(uLook.z * 0.85 * exp(-lineD * lineD), 0.0, 1.0));

    outColor = vec4(clamp(col, 0.0, 1.0) * cover, cover) + vec4(0.0, 0.0, 0.0, shadow * (1.0 - cover));
}`;

export default function UmberFlute({
  label = "Let's Start",
  link = "",
  onClick,
  className = "",
  background = "transparent",
  font,
  textColor = "#FFFFFF",
  reeds = 7,
  buttonWidth = 220,
  buttonHeight = 62,
  radius = 31,
  scene,
  placement,
  response,
  speed = 3.8,
  advanced,
  style,
}) {
  const sc = { ...DEFAULT_SCENE, ...scene };
  const pl = { ...DEFAULT_PLACEMENT, ...placement };
  const rs = { ...DEFAULT_RESPONSE, ...response };
  const adv = { ...DEFAULT_ADVANCED, ...advanced };
  const fnt = { ...DEFAULT_FONT, ...font };

  const rootRef = useRef(null);
  const stageRef = useRef(null);
  const canvasRef = useRef(null);
  const wakeRef = useRef(() => {});
  const pressRef = useRef(() => {});
  const focusRef = useRef(() => {});

  const bw = Math.max(80, buttonWidth);
  const bh = Math.max(24, buttonHeight);
  const rr = clamp(radius, 0, Math.min(bw, bh) / 2);
  const stageW = bw + 2 * MARGIN_X * bh;
  const stageH = bh * (1 + MARGIN_T + MARGIN_B);

  const [fallback, setFallback] = useState(false);
  const [size, setSize] = useState({ w: bw, h: bh });

  const u = Math.max(0.1, Math.min(size.w / bw, size.h / bh));
  const colorKey = [sc.ground, sc.shade, sc.ember, sc.glow].join("|");

  const tfRef = useRef("");
  const tiltRef = useRef(0);
  const tfDirtyRef = useRef(true);
  const live = useRef({ sc, pl, rs, adv, speed, reeds, bw, bh, rr, colorKey, u });
  live.current = { sc, pl, rs, adv, speed, reeds, bw, bh, rr, colorKey, u };
  const clickRef = useRef(onClick);
  clickRef.current = onClick;

  useEffect(() => {
    tfDirtyRef.current = true;
    wakeRef.current();
  });

  useEffect(() => {
    const root = rootRef.current;
    const stage = stageRef.current;
    const canvas = canvasRef.current;
    if (!root || !stage || !canvas) return;
    const mq =
      typeof window.matchMedia === "function"
        ? window.matchMedia("(prefers-reduced-motion: reduce)")
        : { matches: false };

    let clock = 0;
    let ptrIn = false;
    let ptrDown = false;
    let focused = false;
    let hasPtr = false;
    let cx = 0;
    let cy = 0;
    let lx = 0;
    let ly = 0;
    let ptrDirty = false;
    let ex = 0;
    let exv = 0;
    let ey = 0;
    let eyv = 0;
    let hov = 0;
    let hovV = 0;
    let lr = 0;
    let lrv = 0;
    let vx = 0;
    let vxv = 0;
    let vy = 0;
    let vyv = 0;
    let hxPrev = 0;
    let hyPrev = 0;
    let pz = 0;
    let pzv = 0;
    let rL = 0;
    let rT = 0;
    let rS = 1;
    let sq = 1;
    let sqv = 0;
    let wobX = 0;
    let wobT = 99;
    let wobA = 0;

    let gl = null;
    try {
      gl = canvas.getContext("webgl2", {
        alpha: true,
        antialias: false,
        depth: false,
        stencil: false,
        premultipliedAlpha: true,
        preserveDrawingBuffer: false,
        powerPreference: "low-power",
      });
    } catch {
      gl = null;
    }
    if (!gl) {
      setFallback(true);
      return;
    }

    let prog = null;
    let vao = null;
    const U = {};
    let lost = false;
    let colorsAt = "";

    const uni = new Float64Array(52).fill(NaN);
    const set1 = (slot, name, v) => {
      if (uni[slot] === v) return;
      uni[slot] = v;
      gl.uniform1f(U[name], v);
    };
    const set3 = (slot, name, c) => {
      if (uni[slot] === c[0] && uni[slot + 1] === c[1] && uni[slot + 2] === c[2]) return;
      uni[slot] = c[0];
      uni[slot + 1] = c[1];
      uni[slot + 2] = c[2];
      gl.uniform3f(U[name], c[0] / 255, c[1] / 255, c[2] / 255);
    };
    const set4 = (slot, name, a, b, c, d) => {
      if (uni[slot] === a && uni[slot + 1] === b && uni[slot + 2] === c && uni[slot + 3] === d) return;
      uni[slot] = a;
      uni[slot + 1] = b;
      uni[slot + 2] = c;
      uni[slot + 3] = d;
      gl.uniform4f(U[name], a, b, c, d);
    };

    const build = () => {
      const sh = (type, src) => {
        const s = gl.createShader(type);
        if (!s) return null;
        gl.shaderSource(s, src);
        gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS) && !gl.isContextLost()) {
          console.warn("UmberFlute shader:", gl.getShaderInfoLog(s));
          gl.deleteShader(s);
          return null;
        }
        return s;
      };
      const vs = sh(gl.VERTEX_SHADER, VS);
      const fs = sh(gl.FRAGMENT_SHADER, FS);
      if (!vs || !fs) return false;
      const p = gl.createProgram();
      if (!p) return false;
      gl.attachShader(p, vs);
      gl.attachShader(p, fs);
      gl.linkProgram(p);
      gl.deleteShader(vs);
      gl.deleteShader(fs);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS) && !gl.isContextLost()) {
        console.warn("UmberFlute link:", gl.getProgramInfoLog(p));
        gl.deleteProgram(p);
        return false;
      }
      prog = p;
      vao = gl.createVertexArray();
      for (const n of [
        "uRes", "uBox", "uRad", "uPx", "uEdge", "uLight", "uDisc",
        "uReed", "uLook", "uHand", "uLens", "uVel", "uWob",
        "uGround", "uShade", "uEmber", "uGlow",
      ]) {
        U[n] = gl.getUniformLocation(p, n);
      }
      gl.useProgram(p);
      uni.fill(NaN);
      colorsAt = "";
      return true;
    };

    if (!build()) {
      setFallback(true);
      return;
    }

    let ground = [74, 58, 107];
    let shade = [18, 6, 30];
    let ember = [198, 175, 255];
    let glow = [123, 92, 255];
    const bakeColors = () => {
      const p = live.current;
      if (p.colorKey === colorsAt) return;
      colorsAt = p.colorKey;
      ground = resolveRGB(root, p.sc.ground, [74, 58, 107]);
      shade = resolveRGB(root, p.sc.shade, [18, 6, 30]);
      ember = resolveRGB(root, p.sc.ember, [198, 175, 255]);
      glow = resolveRGB(root, p.sc.glow, [123, 92, 255]);
    };

    let W = root.clientWidth || bw;
    let H = root.clientHeight || bh;
    let shown = 1;
    let q = 1;
    let wantResize = true;
    const applySize = () => {
      const p = live.current;
      const cssW = (p.bw + 2 * MARGIN_X * p.bh) * p.u;
      const cssH = p.bh * (1 + MARGIN_T + MARGIN_B) * p.u;
      const dpr = Math.min(MAX_DPR, window.devicePixelRatio || 1);
      let bs = Math.min(MAX_DPR, dpr * clamp(shown, 1, 2)) * q;
      bs = Math.min(bs, Math.sqrt(PIXEL_CAP / Math.max(1, cssW * cssH)));
      const bw2 = Math.max(1, Math.round(cssW * bs));
      const bh2 = Math.max(1, Math.round(cssH * bs));
      if (canvas.width !== bw2) canvas.width = bw2;
      if (canvas.height !== bh2) canvas.height = bh2;
      wantResize = false;
    };

    const ro =
      typeof ResizeObserver === "function"
        ? new ResizeObserver((es) => {
            const r = es[0].contentRect;
            if (!r.width || !r.height) return;
            W = r.width;
            H = r.height;
            const b = root.getBoundingClientRect();
            const s = W > 0 ? b.width / W : 1;
            if (Math.abs(s - shown) > shown * 0.05) shown = s;
            wantResize = true;
            setSize((pv) =>
              Math.abs(pv.w - W) < 0.5 && Math.abs(pv.h - H) < 0.5
                ? pv
                : { w: W, h: H }
            );
            wake();
          })
        : null;
    if (ro) ro.observe(root);

    const onMove = (e) => {
      if (e.clientX === cx && e.clientY === cy && hasPtr && e.type === "pointermove") return;
      cx = e.clientX;
      cy = e.clientY;
      hasPtr = true;
      ptrDirty = true;
      wake();
    };
    const onLeave = (e) => {
      if (e.pointerType === "touch" && ptrDown) return;
      hasPtr = false;
      ptrIn = false;
      ptrDown = false;
      wake();
    };
    const onDown = (e) => {
      onMove(e);
      mapPointer(true);
      if (!ptrIn) return;
      ptrDown = true;
      press(lx);
    };
    const onUp = (e) => {
      ptrDown = false;
      if (e.pointerType === "touch") {
        hasPtr = false;
        ptrIn = false;
      }
      wake();
    };
    const onScroll = () => {
      if (hasPtr) ptrDirty = true;
    };

    root.addEventListener("pointermove", onMove);
    root.addEventListener("pointerenter", onMove);
    root.addEventListener("pointerleave", onLeave);
    root.addEventListener("pointerdown", onDown);
    window.addEventListener("pointerup", onUp);
    window.addEventListener("pointercancel", onUp);
    window.addEventListener("scroll", onScroll, { passive: true, capture: true });

    const mapPointer = (readRect) => {
      if (!hasPtr) return;
      const p = live.current;
      if (readRect) {
        ptrDirty = false;
        const r = root.getBoundingClientRect();
        rL = r.left;
        rT = r.top;
        rS = W > 0 ? r.width / W : 1;
      }
      const X0 = (cx - rL) / (rS || 1) - (W / 2 + (p.pl.x / 100) * W);
      const Y0 = (cy - rT) / (rS || 1) - (H / 2 + (p.pl.y / 100) * H);
      const an = (-p.pl.angle * Math.PI) / 180;
      const X = X0 * Math.cos(an) - Y0 * Math.sin(an);
      const Y = X0 * Math.sin(an) + Y0 * Math.cos(an);
      const th = (clamp(p.pl.tilt, -80, 80) * Math.PI) / 180;
      const P = PERSPECTIVE * p.u;
      const den = P * Math.cos(th) + Y * Math.sin(th);
      const yy = Math.abs(den) > 1e-6 ? (Y * P) / den : 0;
      const xx = (X * (P - yy * Math.sin(th))) / P;
      lx = xx / p.u / sq;
      ly = yy / p.u / sq;
      ptrIn = sdRoundRect(lx, ly, p.bw / 2, p.bh / 2, p.rr) < (ptrIn ? 4 : 0);
    };

    const press = (x) => {
      if (mq.matches) return;
      const p = live.current;
      wobX = (x / p.bh) * UNIT_H;
      wobT = 0;
      wobA = (p.rs.ripple / 5) * WOBBLE;
      sqv -= 0.9;
      pzv += 9;
      wake();
    };
    pressRef.current = (x) => press(x);
    focusRef.current = (on) => {
      focused = on;
      wake();
    };

    let onScreen = true;
    let tabVisible = !document.hidden;
    const io =
      typeof IntersectionObserver === "function"
        ? new IntersectionObserver((es) => {
            onScreen = es[es.length - 1].isIntersecting;
            wake();
          })
        : null;
    if (io) io.observe(root);

    const onVis = () => {
      tabVisible = !document.hidden;
      wake();
    };
    document.addEventListener("visibilitychange", onVis);

    const onLost = (e) => {
      e.preventDefault();
      lost = true;
    };
    const onRestore = () => {
      lost = false;
      if (build()) {
        wantResize = true;
        wake();
      }
    };
    canvas.addEventListener("webglcontextlost", onLost);
    canvas.addEventListener("webglcontextrestored", onRestore);
    mq.addEventListener?.("change", wake);

    const spring = (x, v, to, w, dt, z = 2) => {
      v += (w * w * (to - x) - z * w * v) * dt;
      x += v * dt;
      if (Math.abs(x - to) < 1e-4 && Math.abs(v) < 1e-3) return [to, 0];
      return [x, v];
    };

    const step = (dt) => {
      const p = live.current;
      const reduced = mq.matches;
      clock += dt * (reduced ? 0 : clamp(p.speed, 0, 10) / 5);
      const hot = (ptrIn || ptrDown) && !reduced;
      const tx = hot ? clamp(lx / p.bw, -0.5, 0.5) : 0;
      const ty = hot ? clamp(ly / p.bh, -0.5, 0.5) : 0;
      [ex, exv] = spring(ex, exv, tx, hot ? 46 : 14, dt);
      [ey, eyv] = spring(ey, eyv, ty, hot ? 46 : 14, dt);
      [hov, hovV] = spring(hov, hovV, hot || (focused && !reduced) ? 1 : 0, 20, dt);
      [lr, lrv] = spring(lr, lrv, hot || (focused && !reduced) ? 1 : 0, 16, dt, 1.1);
      const hx = ex * (p.bw / p.bh) * UNIT_H;
      const hy = ey * UNIT_H;
      const rvx = dt > 0 ? (hx - hxPrev) / dt : 0;
      const rvy = dt > 0 ? (hy - hyPrev) / dt : 0;
      hxPrev = hx;
      hyPrev = hy;
      [vx, vxv] = spring(vx, vxv, rvx, 14, dt);
      [vy, vyv] = spring(vy, vyv, rvy, 14, dt);
      [pz, pzv] = spring(pz, pzv, 0, 22, dt, 0.7);
      [sq, sqv] = spring(sq, sqv, ptrDown && ptrIn && !reduced ? SQUISH : 1, 34, dt, 0.9);
      if (wobT < 99) {
        wobT += dt;
        if (wobA * Math.exp(-WOBBLE_DECAY * wobT) < 0.05) wobT = 99;
      }
    };

    const draw = () => {
      if (lost || !prog) return;
      const p = live.current;
      if (wantResize) applySize();
      bakeColors();
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.useProgram(prog);
      gl.bindVertexArray(vao);

      const k = canvas.width / ((p.bw + 2 * MARGIN_X * p.bh) * p.u);
      const unit = k * p.u;
      const hw = (p.bw / 2) * unit;
      const hh = (p.bh / 2) * unit;
      gl.uniform2f(U.uRes, canvas.width, canvas.height);
      set4(0, "uBox", canvas.width / 2, (MARGIN_T * p.bh + p.bh / 2) * unit, hw, hh);
      set1(4, "uRad", p.rr * unit);
      set1(5, "uPx", k);

      const ph = (clock / LOOP_S) * Math.PI * 2;
      const co = Math.cos(ph);
      const si = Math.sin(ph);
      set4(8, "uEdge", harm(EDGE_A0, co, si), harm(EDGE_A1, co, si), harm(EDGE_A2, co, si), 0);
      gl.uniform2f(U.uLight, Math.max(0, harm(POOL_K, co, si)), Math.max(0, harm(GLOW_K, co, si)));
      const n = Math.round(clamp(p.reeds, 2, 16));
      set4(12, "uDisc", harm(DISC_X, co, si), harm(DISC_Y, co, si), harm(DISC_R, co, si), n);
      const stepY = REED_DY * (p.adv.step / 100) * (REEDS / n);
      gl.uniform2f(U.uReed, REED_M * (p.adv.refraction / 100), stepY);
      set4(20, "uLook", p.adv.frost / 100, p.adv.joints / 100, p.adv.rim / 100, p.adv.shadow / 100);
      const ri = clamp((ex + 0.5) * n - 0.5, 0, n - 1);
      set4(24, "uHand", ex * (p.bw / p.bh) * UNIT_H, ey * UNIT_H, (ri - 0.5 * (n - 1)) * stepY, 0);
      const R = Math.max(0, lr) * (p.rs.lens / 5) * LENS_R;
      const bend = p.rs.bend / 5;
      const mag = Math.max(0.3, 1 + (LENS_MAG - 1) * bend * (1 + PULSE * pz));
      set4(44, "uLens", R > 0.5 ? R : 0, mag, 1 + (LENS_RIM - 1) * bend, (p.rs.prism / 5) * PRISM);
      const sp = Math.hypot(vx, vy);
      gl.uniform3f(
        U.uVel,
        sp > 1e-3 ? vx / sp : 1,
        sp > 1e-3 ? vy / sp : 0,
        1 + STRETCH * Math.tanh(sp / STRETCH_V)
      );
      const wa = wobT < 99 ? wobA * Math.exp(-WOBBLE_DECAY * wobT) : 0;
      set4(28, "uWob", wobX, wa, wobT < 99 ? wobT : 0, 0);
      set3(32, "uGround", ground);
      set3(35, "uShade", shade);
      set3(38, "uEmber", ember);
      set3(41, "uGlow", glow);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    };

    let raf = 0;
    let lastTick = -1;
    let lastDraw = -1;
    const gaps = new Float64Array(9);
    const sorted = new Float64Array(9);
    let gi = 0;
    let gn = 0;
    let every = 1;
    let tick = 0;
    let slowFor = 0;
    let fastFor = 0;
    let lastTf = "";

    const frame = (now) => {
      raf = 0;
      if (!onScreen || !tabVisible || lost) {
        lastTick = -1;
        lastDraw = -1;
        return;
      }
      if (lastTick >= 0) {
        gaps[gi] = now - lastTick;
        gi = (gi + 1) % 9;
        gn = Math.min(9, gn + 1);
      }
      lastTick = now;
      if (gn >= 5) {
        for (let i = 0; i < gn; i++) sorted[i] = gaps[i];
        const period = sorted.subarray(0, gn).sort()[gn >> 1];
        const x = 16.7 / Math.max(1, period);
        if (x < every - 0.1 || x >= every + 1.1) every = Math.max(1, Math.floor(x + 0.1));
      }
      if (++tick < every) {
        raf = requestAnimationFrame(frame);
        return;
      }
      tick = 0;
      const dt = lastDraw < 0 ? 1 / 60 : Math.min(0.1, (now - lastDraw) / 1000);
      if (lastDraw >= 0) {
        const late = now - lastDraw > clamp(every * 16.7, 16, 33.4) * 1.45;
        slowFor = late ? slowFor + dt : 0;
        fastFor = late ? 0 : fastFor + dt;
        if (slowFor > 0.6 && q > 0.61) {
          q = Math.max(0.6, q - 0.2);
          slowFor = 0;
          fastFor = 0;
          wantResize = true;
        } else if (fastFor > 5 && q < 1) {
          q = Math.min(1, q + 0.2);
          fastFor = -10;
          wantResize = true;
        }
      }
      lastDraw = now;
      if (ptrDirty || sqv !== 0) mapPointer(ptrDirty);
      step(dt);
      const p = live.current;
      const looping = !mq.matches && p.speed > 0;
      const springs =
        exv !== 0 || eyv !== 0 || hovV !== 0 || sqv !== 0 ||
        lrv !== 0 || vxv !== 0 || vyv !== 0 || pzv !== 0 || wobT < 99;
      const tf =
        tfRef.current +
        ` rotateX(${tiltRef.current.toFixed(4)}rad)` +
        (sq !== 1 ? ` scale(${sq.toFixed(4)})` : "");
      if (tf !== lastTf || tfDirtyRef.current) {
        stage.style.transform = tf;
        lastTf = tf;
        tfDirtyRef.current = false;
      }
      draw();
      if (looping || springs) raf = requestAnimationFrame(frame);
      else {
        lastTick = -1;
        lastDraw = -1;
        if (q < 1) {
          q = 1;
          wantResize = true;
          draw();
        }
      }
    };

    function wake() {
      if (raf === 0) raf = requestAnimationFrame(frame);
    }
    wakeRef.current = wake;
    wake();

    return () => {
      cancelAnimationFrame(raf);
      raf = -1;
      wakeRef.current = () => {};
      pressRef.current = () => {};
      focusRef.current = () => {};
      if (ro) ro.disconnect();
      if (io) io.disconnect();
      root.removeEventListener("pointermove", onMove);
      root.removeEventListener("pointerenter", onMove);
      root.removeEventListener("pointerleave", onLeave);
      root.removeEventListener("pointerdown", onDown);
      window.removeEventListener("pointerup", onUp);
      window.removeEventListener("pointercancel", onUp);
      window.removeEventListener("scroll", onScroll, { capture: true });
      document.removeEventListener("visibilitychange", onVis);
      canvas.removeEventListener("webglcontextlost", onLost);
      canvas.removeEventListener("webglcontextrestored", onRestore);
      mq.removeEventListener?.("change", wake);
      if (vao) gl.deleteVertexArray(vao);
      if (prog) gl.deleteProgram(prog);
    };
  }, []);

  const px = (v) => `${v.toFixed(2)}px`;
  const sw = stageW * u;
  const sh = stageH * u;
  const tilt = (clamp(pl.tilt, -80, 80) * Math.PI) / 180;
  const tfBase =
    `translate(${px((pl.x / 100) * size.w)}, ${px((pl.y / 100) * size.h)}) rotate(${pl.angle}deg) ` +
    `perspective(${px(PERSPECTIVE * u)})`;
  const stageTf = `${tfBase} rotateX(${tilt.toFixed(4)}rad)`;
  tfRef.current = tfBase;
  tiltRef.current = tilt;

  const capCy = (MARGIN_T * bh + bh / 2) * u;
  const external = /^https?:\/\//i.test(link);

  const targetStyle = {
    position: "absolute",
    left: px(MARGIN_X * bh * u),
    top: px(MARGIN_T * bh * u),
    width: px(bw * u),
    height: px(bh * u),
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    boxSizing: "border-box",
    padding: 0,
    margin: 0,
    border: "none",
    borderRadius: px(rr * u),
    background: fallback
      ? `linear-gradient(180deg, rgba(255,255,255,0.12), rgba(255,255,255,0) 32%, rgba(236,236,240,0.4) 100%), linear-gradient(100deg, ${sc.ground} 0%, ${sc.shade} 45%, ${sc.ground} 70%, ${sc.shade} 100%)`
      : "transparent",
    boxShadow: fallback
      ? "inset 0 0 0 1.5px rgba(236,235,235,0.75), 0 8px 24px rgba(123, 92, 255, 0.35)"
      : "none",
    cursor: "pointer",
    textDecoration: "none",
    color: textColor,
    fontFamily: fnt.fontFamily,
    fontWeight: fnt.fontWeight ?? 700,
    fontStyle: fnt.fontStyle || "normal",
    letterSpacing: fnt.letterSpacing ?? "0.01em",
    fontSize: px((fontPx(fnt.fontSize) ?? LABEL_SIZE * bh) * u),
    lineHeight: 1,
    textAlign: "center",
    whiteSpace: "nowrap",
    WebkitTapHighlightColor: "transparent",
    outlineOffset: px(4 * u),
    pointerEvents: "auto",
    touchAction: "pan-y",
    textShadow: "0 1px 10px rgba(0, 0, 0, 0.45)",
  };

  const labelEl = (
    <span
      style={{
        display: "block",
        textAlign: "center",
        textIndent: fnt.letterSpacing ?? "0.01em",
        pointerEvents: "none",
      }}
    >
      {label}
    </span>
  );

  const handlers = {
    onClick: () => clickRef.current?.(),
    onFocus: (e) => focusRef.current(e.currentTarget.matches(":focus-visible")),
    onBlur: () => focusRef.current(false),
    onKeyDown: (e) => {
      if (e.key === "Enter" || e.key === " ") pressRef.current(0);
    },
  };

  return (
    <div
      ref={rootRef}
      className={className}
      style={{
        position: "relative",
        display: "inline-block",
        width: px(bw),
        height: px(bh),
        maxWidth: "100%",
        background,
        overflow: "visible",
        userSelect: "none",
        WebkitUserSelect: "none",
        touchAction: "pan-y",
        ...style,
      }}
    >
      <div
        ref={stageRef}
        style={{
          position: "absolute",
          left: px(size.w / 2 - sw / 2),
          top: px(size.h / 2 - capCy),
          width: px(sw),
          height: px(sh),
          transform: stageTf,
          transformOrigin: `50% ${px(capCy)}`,
          pointerEvents: "none",
        }}
      >
        <canvas
          ref={canvasRef}
          aria-hidden="true"
          style={{
            position: "absolute",
            inset: 0,
            width: "100%",
            height: "100%",
            display: fallback ? "none" : "block",
            pointerEvents: "none",
          }}
        />
        {link ? (
          <a
            href={link}
            target={external ? "_blank" : undefined}
            rel={external ? "noopener noreferrer" : undefined}
            draggable={false}
            style={targetStyle}
            {...handlers}
          >
            {labelEl}
          </a>
        ) : (
          <button type="button" style={targetStyle} {...handlers}>
            {labelEl}
          </button>
        )}
      </div>
    </div>
  );
}

