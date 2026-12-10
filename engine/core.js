import * as THREE from '/node_modules/three/build/three.module.js';
export { THREE };
import { normalizeFormat, safeRect, feedCropRect } from '/engine/format.mjs';
// Frame size and rate come from the job: script.json "format" (engine/format.mjs), landscape 1920x1080 at 30 fps without it.
// A job whose script.json cannot be read stops here with an error; it never falls back to landscape silently.
const JOB_ID = typeof location !== 'undefined' ? new URLSearchParams(location.search).get('job') : null;
async function loadScript() {
  if (!JOB_ID) return {};   // main.js reports the missing ?job=
  const r = await fetch(`/jobs/${JOB_ID}/script.json`, { cache: 'no-store' });
  if (!r.ok) throw new Error(`cannot read script.json of job "${JOB_ID}" (HTTP ${r.status})`);
  return (await r.json()) || {};
}
const SCRIPT0 = await loadScript(), FORMAT = normalizeFormat(SCRIPT0.format);
// Which platform this render is for: "shorts" (YouTube, the default) or "reels" (?variant=reels). Only the end card
// of a short differs: on YouTube a Short can link to the full video, on Instagram it cannot.
export const VARIANT = typeof location !== 'undefined' && new URLSearchParams(location.search).get('variant') === 'reels' ? 'reels' : 'shorts';
// The channel's own mark: <work folder>/brand/brand.json { name, handle, logo, position } (served as /brand/*).
async function loadBrand() {
  if (!JOB_ID || !(FORMAT.h > FORMAT.w)) return null;
  try { const r = await fetch('/brand/brand.json', { cache: 'no-store' }); const b = r.ok ? await r.json() : null; return b && (b.name || b.logo || b.handle) ? b : null; } catch { return null; }
}
export const BRAND = await loadBrand();
// The paper's record (jobs/<id>/paper/meta.json: title, authors, id, license) and the narration voice of this job, for
// the credits an end card has to show. PAPER is null for a job without a paper (the smoke fixtures).
async function loadPaper() {
  if (!JOB_ID) return null;
  try { const r = await fetch(`/jobs/${JOB_ID.split('/shorts/')[0]}/paper/meta.json`, { cache: 'no-store' }); return r.ok ? await r.json() : null; } catch { return null; }
}
export const PAPER = await loadPaper();
// Same defaults as scripts/tts.py: script.json "tts", else Kokoro af_heart for English and Supertonic F1 otherwise.
const TTS0 = SCRIPT0.tts || {}, ENGINE0 = TTS0.engine || (String(SCRIPT0.lang || 'en').toLowerCase().startsWith('en') ? 'kokoro' : 'supertonic');
export const VOICE = ENGINE0 === 'kokoro' ? `Kokoro ${TTS0.voice || 'af_heart'} (Apache-2.0)` : ENGINE0 === 'supertonic' ? `Supertonic 3 ${TTS0.voice || 'F1'} (OpenRAIL-M)` : '';
// "Chen, Delong" -> "Delong Chen"; one author by name, two as "A and B", more as "A et al." (never "et al." for two).
export function authorLine(authors = (PAPER && PAPER.authors) || []) {
  const n = authors.map(a => { const [last, first] = String(a).split(',').map(x => x.trim()); return first ? `${first} ${last}` : last; }).filter(Boolean);
  return n.length > 2 ? `${n[0]} et al.` : n.join(' and ');
}
// The lines every end card carries: authors, arXiv id, the paper's license, "not affiliated" and the narration voice.
export function creditLines() {
  if (!PAPER) return VOICE ? [`Narration: ${VOICE}`] : [];
  const one = (PAPER.authors || []).length === 1;
  return [authorLine(), PAPER.id ? `arXiv ${PAPER.id}` : '', PAPER.license ? `Paper license: ${PAPER.license}` : '',
    `Not affiliated with the author${one ? '' : 's'}`, VOICE ? `Narration: ${VOICE}` : ''].filter(Boolean);
}
export const W = FORMAT.w, H = FORMAT.h, FPS = FORMAT.fps;
// Portrait jobs (shorts): SAFE is the area platform UI never covers, FEED the centred 4:5 crop. Landscape: the whole frame.
export const PORTRAIT = H > W, SAFE = safeRect(FORMAT), FEED = feedCropRect(FORMAT);
// Portrait: the bottom of SAFE is the caption band (two lines of large captions, engine/main.js); scenes draw above it.
export const CAPTION_BAND = PORTRAIT ? Math.round(H * 232 / 1920) : 0;
// The look of a full video: "light" (white paper, black ink lines and bold rounded type; the default) or "dark" (the
// dark blue-gray of the first videos), from script.json "style": { "theme": "dark" | "light" }. Shorts keep their black.
export const THEME = PORTRAIT ? 'dark' : (SCRIPT0.style?.theme === 'dark' ? 'dark' : 'light');
export const LIGHT = THEME === 'light';
// Latin text uses bundled fonts (engine/fonts) so every machine draws identical glyphs and widths: Liberation Sans (the
// Arial-metric font Linux already used) in the dark theme, Nunito (rounded, SIL OFL) in the light one.
// Hangul and other scripts they lack fall through to the system fonts after them.
export const FONT = (LIGHT ? '"P2V Round",' : '') + '"P2V Sans","Apple SD Gothic Neo","Noto Sans KR","Malgun Gothic",sans-serif';
if (typeof document !== 'undefined' && document.fonts) {
  const faces = [['P2V Sans', '400', 'LiberationSans-Regular.ttf'], ['P2V Sans', '700', 'LiberationSans-Bold.ttf']];
  if (LIGHT) faces.push(['P2V Round', '200 1000', 'Nunito.ttf']);
  for (const [family, weight, file] of faces) {
    try {
      const face = new FontFace(family, `url(/engine/fonts/${file})`, { weight });
      await face.load(); document.fonts.add(face);
    } catch (e) { console.warn('bundled font failed, using system fonts:', file, e); }
  }
}

// ---------- the light theme ----------
// Scenes are written with the dark palette in mind (C.white text, dark translucent panels, faint white borders), and
// every video ever made draws that way. In the light theme the canvas translates each colour as it is set, so the same
// code draws the light look: a neutral that was dark becomes paper, one that was light becomes ink; a faint white border
// becomes a solid ink line; strokes get thicker and type one step bolder; accent colours stay, a little deeper when they
// are text or a line on white. Subtitles and other chrome opt out with withoutTheme().
let THEMING = LIGHT;
export function withoutTheme(fn) { const was = THEMING; THEMING = false; try { return fn(); } finally { THEMING = was; } }
const NAMED = { white: [255, 255, 255], black: [0, 0, 0], transparent: [0, 0, 0, 0] };
function parseColor(s) {
  s = String(s).trim().toLowerCase();
  if (NAMED[s]) { const [r, g, b, a = 1] = NAMED[s]; return [r, g, b, a]; }
  let m = /^#([0-9a-f]{3,8})$/.exec(s);
  if (m) {
    let h = m[1]; if (h.length <= 4) h = [...h].map(c => c + c).join('');
    return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16), h.length === 8 ? parseInt(h.slice(6, 8), 16) / 255 : 1];
  }
  m = /^rgba?\(\s*([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)(?:[\s,/]+([\d.]+%?))?\s*\)$/.exec(s);
  if (m) return [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : m[4].endsWith('%') ? parseFloat(m[4]) / 100 : +m[4]];
  m = /^hsla?\(\s*([\d.]+)[\s,]+([\d.]+)%[\s,]+([\d.]+)%(?:[\s,/]+([\d.]+))?\s*\)$/.exec(s);
  if (m) { const [r, g, b] = hsl2rgb(+m[1] / 360, +m[2] / 100, +m[3] / 100); return [r, g, b, m[4] === undefined ? 1 : +m[4]]; }
  return null;
}
function rgb2hsl(r, g, b) {
  r /= 255; g /= 255; b /= 255;
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, d = mx - mn;
  if (!d) return [0, 0, l];
  const s = l > .5 ? d / (2 - mx - mn) : d / (mx + mn);
  const h = mx === r ? (g - b) / d + (g < b ? 6 : 0) : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return [h / 6, s, l];
}
function hsl2rgb(h, s, l) {
  if (!s) return [l * 255, l * 255, l * 255].map(Math.round);
  const q = l < .5 ? l * (1 + s) : l + s - l * s, p = 2 * l - q;
  const f = t => { t = (t + 1) % 1; return t < 1 / 6 ? p + (q - p) * 6 * t : t < .5 ? q : t < 2 / 3 ? p + (q - p) * (2 / 3 - t) * 6 : p; };
  return [f(h + 1 / 3), f(h), f(h - 1 / 3)].map(v => Math.round(v * 255));
}
const TCACHE = new Map();
/** The light-theme form of a dark-theme colour. use: 'fill' | 'stroke' | 'text'. */
export const INK = '#111111';   // the outline and text black of the light theme; never translated
export function lightColor(color, use = 'fill') {
  if (color === INK) return INK;
  const key = use + '|' + color;
  if (TCACHE.has(key)) return TCACHE.get(key);
  const c = parseColor(color);
  let out = color;
  if (c) {
    let [r, g, b, a] = c, [h, sat, l] = rgb2hsl(r, g, b);
    const neutral = sat < .22 || l < .1 || l > .93;
    if (use === 'text') { if (!neutral || l > .5) { l = .07; sat = 0; a = Math.max(a, .9); } else { l = 1; sat = 0; } }   // all text is ink (white on a dark chip)
    else if (neutral) {                               // dark becomes paper, light becomes ink
      if (l <= .5) l = 1 - l * .15;
      else if (use === 'fill' && a < .3) { l = 1; a = Math.min(1, a * 10); }   // a faint white wash is a white box
      else { l = (1 - l) * .25; if (use !== 'fill') a = a >= .1 ? 1 : Math.min(1, a * 4); }
      sat *= .4;
    } else if (use === 'fill') a = Math.min(1, a < .5 ? a * 2.6 : a);   // a pale tint reads as a clear colour on white
    else if (l > .55) { l = .42; sat = Math.min(1, sat * 1.1); }       // a light accent as a line on white
    [r, g, b] = hsl2rgb(h, sat, l);
    out = a >= 1 ? '#' + [r, g, b].map(v => v.toString(16).padStart(2, '0')).join('') : `rgba(${r},${g},${b},${+a.toFixed(3)})`;
  }
  TCACHE.set(key, out); return out;
}
/** A colour as the current theme draws it, for code that needs the value itself (a THREE.Color, a gradient computed by hand). */
export const themed = (color, use = 'fill') => (LIGHT ? lightColor(color, use) : color);
// Boxes drawn so far in this frame (canvas pixels), so text inside one keeps a clear gap to its edges: INSET from the
// box's outline at the top and bottom. Text that would come closer is drawn a little smaller (at most 15%: the box is
// the scene's to size, see references/scene-authoring.md).
const BOXES = [], INSET = 12, SCALE_FLOOR = .85;
export function resetBoxes() { BOXES.length = 0; }
function noteBox(ctx, x, y, w, h) {
  const m = ctx.getTransform(), a = m.transformPoint({ x, y }), b = m.transformPoint({ x: x + w, y: y + h });
  BOXES.push({ x0: Math.min(a.x, b.x), y0: Math.min(a.y, b.y), x1: Math.max(a.x, b.x), y1: Math.max(a.y, b.y) });
}
function boxFit(ctx, x, y, m) {
  if (!BOXES.length) return 1;
  const T = ctx.getTransform(), sc = Math.hypot(T.a, T.b) || 1, p = T.transformPoint({ x, y });
  const asc = m.actualBoundingBoxAscent * sc, desc = m.actualBoundingBoxDescent * sc;
  const mid = p.y + (desc - asc) / 2;
  let box = null;   // the smallest box around the middle of the text
  for (const b of BOXES) if (p.x >= b.x0 && p.x <= b.x1 && mid >= b.y0 && mid <= b.y1 && (!box || (b.x1 - b.x0) * (b.y1 - b.y0) < (box.x1 - box.x0) * (box.y1 - box.y0))) box = b;
  if (!box || asc <= 0) return 1;
  let k = 1;
  k = Math.min(k, (p.y - box.y0 - INSET) / asc);
  if (desc > 0) k = Math.min(k, (box.y1 - INSET - p.y) / desc);
  return Math.max(SCALE_FLOOR, Math.min(1, k));
}
const isInk = s => { const c = parseColor(s); if (!c) return false; const [, sat, l] = rgb2hsl(c[0], c[1], c[2]); return l < .3 && (sat < .3 || l < .12); };
if (LIGHT && typeof CanvasRenderingContext2D !== 'undefined') {
  // SRC maps each translated value (as the canvas reads it back) to the colour the scene asked for: a value read back
  // and set again is not turned twice, and text takes its colour from what the scene asked for, not from the fill form.
  const P = CanvasRenderingContext2D.prototype, SRC = new Map();
  const FS = Object.getOwnPropertyDescriptor(P, 'fillStyle');   // the canvas's own setter, before the patch
  for (const [prop, use] of [['fillStyle', 'fill'], ['strokeStyle', 'stroke'], ['shadowColor', 'fill']]) {
    const d = Object.getOwnPropertyDescriptor(P, prop);
    Object.defineProperty(P, prop, { configurable: true, get: d.get, set(v) {
      if (!THEMING || typeof v !== 'string' || SRC.has(v)) return d.set.call(this, v);
      d.set.call(this, lightColor(v, use)); const got = d.get.call(this);
      if (!SRC.has(got)) SRC.set(got, v);
    } });
  }
  const fillText = P.fillText;
  P.fillText = function (...args) {                   // text is ink: black, or white on a dark chip
    const fs = FS.get.call(this);
    if (!THEMING || typeof fs !== 'string' || !SRC.has(fs)) return fillText.apply(this, args);
    const t = lightColor(SRC.get(fs), 'text'), f = this.font, maxW = args[3];
    const size = k => font.set.call(this, f.replace(/(\d+(?:\.\d+)?)px/, (_, px) => Math.max(8, Math.floor(px * k)) + 'px'));
    let k = 1, m = this.measureText(args[0]);
    if (maxW > 0 && m.width > maxW) k = maxW / m.width;   // larger type in a fixed width: smaller until it fits, not squeezed
    k = Math.min(k, boxFit(this, args[1], args[2], m));   // and clear of the edges of the box it sits in
    if (k < 1) size(k);
    FS.set.call(this, t); try { return fillText.apply(this, args); } finally { FS.set.call(this, fs); font.set.call(this, f); }
  };
  for (const fn of ['stroke', 'strokeRect']) {        // ink lines bold, coloured lines a little bolder; hairlines stay
    const orig = P[fn];
    P[fn] = function (...args) {
      const lw = this.lineWidth;
      if (!THEMING || lw < 1.5) return orig.apply(this, args);
      this.lineWidth = isInk(this.strokeStyle) ? Math.max(5.5, lw * 2) : lw * 1.5;
      try { return orig.apply(this, args); } finally { this.lineWidth = lw; }
    };
  }
  // Type one step bolder (at least 700) and the small and middle sizes larger: labels inside boxes read at a glance.
  // Titles (60 px and up) keep their size.
  const lightFont = v => v.replace(/^(\d{3})\s/, (_, w) => `${Math.min(900, Math.max(700, +w + 200))} `)
    .replace(/(^|\s)(\d+(?:\.\d+)?)px/, (_, sp, px) => { px = +px; return sp + Math.round(px <= 34 ? px * 1.35 : px < 60 ? Math.min(60, px * 1.15) : px) + 'px'; });
  const font = Object.getOwnPropertyDescriptor(P, 'font');
  Object.defineProperty(P, 'font', { configurable: true, get: font.get, set(v) {
    if (THEMING && typeof v === 'string') v = lightFont(v);
    font.set.call(this, v);
  } });
  const stop = CanvasGradient.prototype.addColorStop;
  CanvasGradient.prototype.addColorStop = function (o, color) { return stop.call(this, o, THEMING ? lightColor(color, 'fill') : color); };
}
export const C = {
  bg: '#0b0f14', green: '#76b900', cyan: '#3fd0ff', orange: '#ff9f43', pink: '#ff5c8a',
  purple: '#a78bfa', yellow: '#ffd166', gray: '#8892a0', white: '#f2f5f8', red: '#ff5252', dim: '#3a4452'
};
// A short has a plain black background: the frame holds the subject, the text and the captions, and nothing behind
// them (the user's decision after seeing tinted and animated backdrops). Landscape keeps its dark blue-gray.
if (PORTRAIT) C.bg = '#000000';
// The accent of a short: one colour chosen for the paper ("short": { "accent": "#rrggbb" } in its script.json), which
// the portrait templates use for the paper's own bars, the payoff number and the end card. A landscape job has none
// and keeps C.green everywhere, as it always did.
export const ACCENT = PORTRAIT && /^#[0-9a-f]{6}$/i.test(String(SCRIPT0.short?.accent ?? '')) ? SCRIPT0.short.accent.toLowerCase() : C.green;
export const CAMS = [
  { name: 'Front wide', yaw: 0, fov: 100, len: 7, pos: [1.1, 1.9, 0], color: 0x76b900 },
  { name: 'Front tele', yaw: 0, fov: 30, len: 14, pos: [1.2, 1.95, 0], color: 0x3fd0ff },
  { name: 'Cross left', yaw: 70, fov: 100, len: 6, pos: [0.6, 1.9, -0.8], color: 0xff9f43 },
  { name: 'Cross right', yaw: -70, fov: 100, len: 6, pos: [0.6, 1.9, 0.8], color: 0xffd166 },
  { name: 'Rear left', yaw: 145, fov: 90, len: 6, pos: [-1.7, 1.8, -0.7], color: 0xff5c8a },
  { name: 'Rear right', yaw: -145, fov: 90, len: 6, pos: [-1.7, 1.8, 0.7], color: 0xa78bfa },
];
export const hex = n => '#' + n.toString(16).padStart(6, '0');

export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a, b, t) => a + (b - a) * t;
export const ease = t => (t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
export const eo = t => 1 - Math.pow(1 - t, 3);
export const seg = (t, a, b) => (b > a ? clamp((t - a) / (b - a)) : t >= b ? 1 : 0);   // zero-length window: a step, not NaN
export function rng(seed) { let s = seed >>> 0; return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }

// ---------- renderer ----------
export const glc = document.createElement('canvas');
glc.width = W; glc.height = H;
export const renderer = new THREE.WebGLRenderer({ canvas: glc, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(W, H, false);
renderer.outputColorSpace = THREE.SRGBColorSpace;

export function baseScene(bg = 0x0b0f14, fog = true) {
  if (LIGHT) bg = parseInt(lightColor('#' + bg.toString(16).padStart(6, '0')).slice(1, 7), 16);   // a light backdrop
  const sc = new THREE.Scene();
  sc.background = new THREE.Color(bg);
  if (fog) sc.fog = new THREE.Fog(bg, 60, 190);
  sc.add(new THREE.HemisphereLight(0xcfe2ff, 0x1a1f26, 1.3));
  const d = new THREE.DirectionalLight(0xffffff, 1.8); d.position.set(30, 60, 20); sc.add(d);
  return sc;
}
export function persp(fov = 45) { return new THREE.PerspectiveCamera(fov, W / H, 0.1, 3000); }
export function look(cam, p, t) { cam.position.set(p[0], p[1], p[2]); cam.lookAt(t[0], t[1], t[2]); }

export function makeCar(color = 0x76b900, opacity = 1) {
  const g = new THREE.Group();
  const m = new THREE.MeshStandardMaterial({ color, roughness: .45, metalness: .25, transparent: opacity < 1, opacity });
  const body = new THREE.Mesh(new THREE.BoxGeometry(4.6, 0.85, 1.9), m); body.position.y = 0.75; g.add(body);
  const cab = new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.65, 1.7), new THREE.MeshStandardMaterial({ color: 0x1b2430, roughness: .2, metalness: .6, transparent: opacity < 1, opacity })); cab.position.set(-0.25, 1.45, 0); g.add(cab);
  const wm = new THREE.MeshStandardMaterial({ color: 0x111111, roughness: .9, transparent: opacity < 1, opacity });
  for (const [x, z] of [[1.5, .95], [1.5, -.95], [-1.5, .95], [-1.5, -.95]]) {
    const w = new THREE.Mesh(new THREE.CylinderGeometry(.38, .38, .3, 16), wm); w.rotation.x = Math.PI / 2; w.position.set(x, .38, z); g.add(w);
  }
  g.userData.mats = [m, cab.material, wm];
  return g;
}
export function setOpacity(g, o) {
  g.traverse(ch => { if (ch.material) { ch.material.transparent = true; ch.material.opacity = (ch.userData.baseOpacity ?? 1) * o; } });
}
export function makeFrustum(fovDeg, len, color, aspect = 0.6) {
  const g = new THREE.Group();
  const hw = Math.tan(fovDeg * Math.PI / 360) * len, hh = hw * aspect;
  const c = [[len, hh, hw], [len, hh, -hw], [len, -hh, -hw], [len, -hh, hw]];
  const lp = [];
  for (const p of c) lp.push(0, 0, 0, ...p);
  for (let i = 0; i < 4; i++) lp.push(...c[i], ...c[(i + 1) % 4]);
  const lg = new THREE.BufferGeometry(); lg.setAttribute('position', new THREE.Float32BufferAttribute(lp, 3));
  const lm = new THREE.LineBasicMaterial({ color, transparent: true, opacity: .9 });
  g.add(new THREE.LineSegments(lg, lm));
  const fp = [];
  for (let i = 0; i < 4; i++) fp.push(0, 0, 0, ...c[i], ...c[(i + 1) % 4]);
  const fg = new THREE.BufferGeometry(); fg.setAttribute('position', new THREE.Float32BufferAttribute(fp, 3));
  const fm = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: .12, side: THREE.DoubleSide, depthWrite: false });
  g.add(new THREE.Mesh(fg, fm));
  g.userData = { lm, fm };
  return g;
}
export function rigFrusta(scale = 1) {
  const g = new THREE.Group(); const list = [];
  for (const cdef of CAMS) {
    const f = makeFrustum(cdef.fov, cdef.len * scale, cdef.color);
    f.position.set(...cdef.pos); f.rotation.y = cdef.yaw * Math.PI / 180;
    const cube = new THREE.Mesh(new THREE.BoxGeometry(.22, .18, .22), new THREE.MeshBasicMaterial({ color: cdef.color }));
    f.add(cube);
    g.add(f); list.push(f);
  }
  g.userData.list = list; return g;
}
export function frustumAlpha(f, a) { f.userData.lm.opacity = .9 * a; f.userData.fm.opacity = .12 * a; f.visible = a > 0.01; }

export function project(v3, cam) {
  const v = v3.clone().project(cam);
  return { x: (v.x + 1) / 2 * W, y: (1 - v.y) / 2 * H, z: v.z };
}

// ---------- procedural street world ----------
export const SEM = {
  road: '#8a5fb0', sidewalk: '#f05ae0', building: '#a3aab4', vegetation: '#7cc142', car: '#3d7bff', pole: '#e0e0e0', terrain: '#b4f08c', truck: '#00c8c8'
};
export const REAL = { road: '#3b3f46', sidewalk: '#8f8a82', vegetation: '#4f8a3a', pole: '#c9c9c9', terrain: '#6b8a4a' };
export function makeWorld(seed = 7) {
  const r = rng(seed); const boxes = [];
  const add = (cls, x0, y0, z0, x1, y1, z1, real) => boxes.push({ cls, min: [x0, y0, z0], max: [x1, y1, z1], real: real || REAL[cls] || '#888' });
  // ground
  add('road', -60, -0.05, -6, 130, 0, 6);
  add('sidewalk', -60, -0.05, -9, 130, 0.15, -6); add('sidewalk', -60, -0.05, 6, 130, 0.15, 9);
  add('terrain', -60, -0.05, -32, 130, 0.05, -9); add('terrain', -60, -0.05, 9, 130, 0.05, 32);
  const facades = ['#c9b79c', '#a9706a', '#8f9aa6', '#d8cfc0', '#7d8a96', '#b58b6b'];
  for (const side of [-1, 1]) {
    let x = -60;
    while (x < 125) {
      const len = 8 + r() * 14, gap = 2 + r() * 5, h = 6 + r() * 22, d0 = 11 + r() * 3, d1 = d0 + 8 + r() * 10;
      const z0 = side < 0 ? -d1 : d0, z1 = side < 0 ? -d0 : d1;
      add('building', x, 0, z0, x + len, h, z1, facades[Math.floor(r() * facades.length)]);
      x += len + gap;
    }
    for (let tx = -55; tx < 125; tx += 9 + r() * 6) {
      const z = side * 7.6; add('vegetation', tx - 1.2, 2.2, z - 1.2, tx + 1.2, 5 + r() * 2, z + 1.2); add('pole', tx - .15, 0, z - .15, tx + .15, 2.3, z + .15, '#5a4632');
    }
    for (let px = -50; px < 125; px += 25 + r() * 10) add('pole', px - .1, 0, side * 6.4 - .1, px + .1, 6, side * 6.4 + .1);
  }
  const carCols = ['#c0392b', '#ecf0f1', '#2c3e50', '#2980b9', '#7f8c8d', '#f1c40f'];
  const cars = [];
  for (let i = 0; i < 9; i++) {
    const x = -40 + i * 18 + r() * 8, lane = r() < .5 ? -3 : 3;
    const c = { cls: 'car', min: [x - 2.3, 0, lane - .95], max: [x + 2.3, 1.5, lane + .95], real: carCols[i % carCols.length] };
    boxes.push(c); cars.push(c);
  }
  return { boxes, cars };
}
// sample points on box surfaces (top + 4 sides; ground boxes: top only)
export function samplePoints(boxes, density, seed = 3, opts = {}) {
  const r = rng(seed); const pts = [];
  for (const b of boxes) {
    const [x0, y0, z0] = b.min, [x1, y1, z1] = b.max;
    const flat = (y1 - y0) < 0.3;
    const faces = flat ? [['y', y1]] : [['y', y1], ['x', x0], ['x', x1], ['z', z0], ['z', z1]];
    const dmul = (b.cls === 'terrain') ? .35 : (b.cls === 'road' || b.cls === 'sidewalk') ? .8 : 1;
    for (const [ax, v] of faces) {
      let area, gen;
      if (ax === 'y') { area = (x1 - x0) * (z1 - z0); gen = () => [lerp(x0, x1, r()), v, lerp(z0, z1, r())]; }
      else if (ax === 'x') { area = (y1 - y0) * (z1 - z0); gen = () => [v, lerp(y0, y1, r()), lerp(z0, z1, r())]; }
      else { area = (x1 - x0) * (y1 - y0); gen = () => [lerp(x0, x1, r()), lerp(y0, y1, r()), v]; }
      const n = Math.round(area * density * dmul);
      for (let i = 0; i < n; i++) {
        const p = gen();
        if (opts.filter && !opts.filter(p, b)) continue;
        let real = b.real;
        if (b.cls === 'road' && Math.abs(p[2]) < .12 && (Math.floor(p[0] / 3) % 2 === 0)) real = '#e8e8e8';
        pts.push({ p, cls: b.cls, real, box: b });
      }
    }
  }
  return pts;
}
export function turbo(t) {
  t = clamp(t);
  const r = clamp(0.1357 + t * (4.5974 - t * (42.3277 - t * (130.5887 - t * (150.5666 - t * 58.1375)))));
  const g = clamp(0.0914 + t * (2.1856 + t * (4.8052 - t * (14.0195 - t * (4.2109 + t * 2.7747)))));
  const b = clamp(0.1067 + t * (12.5925 - t * (60.1097 - t * (109.0745 - t * (88.5066 - t * 26.8183)))));
  return [r, g, b];
}

// soft gaussian sprite material
export function splatMaterial(size = 60) {
  return new THREE.ShaderMaterial({
    uniforms: { uSize: { value: size }, uGlobal: { value: 1 }, uMax: { value: 140 } },
    vertexShader: `attribute vec3 color; attribute float alpha; attribute float psize; varying vec3 vC; varying float vA; uniform float uSize; uniform float uMax;
      void main(){ vC=color; vA=alpha; vec4 mv=modelViewMatrix*vec4(position,1.0); gl_PointSize=min(uMax,uSize*psize*12.0/max(0.5,-mv.z)); gl_Position=projectionMatrix*mv; }`,
    fragmentShader: `varying vec3 vC; varying float vA; uniform float uGlobal;
      void main(){ vec2 d=gl_PointCoord-0.5; float a=exp(-dot(d,d)*14.0)*vA*uGlobal; if(a<0.02) discard; gl_FragColor=vec4(vC,a); }`,
    transparent: true, depthWrite: false
  });
}
export function makePointsObj(n, size = 60) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
  g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
  g.setAttribute('alpha', new THREE.BufferAttribute(new Float32Array(n), 1));
  g.setAttribute('psize', new THREE.BufferAttribute(new Float32Array(n).fill(1), 1));
  const o = new THREE.Points(g, splatMaterial(size)); o.frustumCulled = false; return o;
}
export function colorArr(hexStr) { const c = new THREE.Color(hexStr); return [c.r, c.g, c.b]; }

// ---------- 2D helpers ----------
export function txt(ctx, s, x, y, o = {}) {
  const { size = 40, color = C.white, align = 'left', weight = 600, alpha = 1, base = 'alphabetic', maxW } = o;
  if (alpha <= 0) return;
  ctx.save(); ctx.globalAlpha = alpha; ctx.fillStyle = color; ctx.textAlign = align; ctx.textBaseline = base;
  ctx.font = `${weight} ${size}px ${FONT}`;
  if (o.shadow) { ctx.shadowColor = 'rgba(0,0,0,.8)'; ctx.shadowBlur = 12; }
  ctx.fillText(s, x, y, maxW); ctx.restore();
}
export function rrect(ctx, x, y, w, h, r, fill, stroke, lw = 2, alpha = 1) {
  if (alpha <= 0) return;
  if (LIGHT && THEMING) {   // the light theme draws every box with the same black outline, filled boxes and bars included
    if (stroke) stroke = INK;
    else if (fill && w >= 16 && h >= 16) { stroke = INK; lw = 2; }
    if (stroke && w >= 16 && h >= 16) noteBox(ctx, x, y, w, h);
  }
  ctx.save(); ctx.globalAlpha = alpha; ctx.beginPath(); ctx.roundRect(x, y, w, h, r);
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw; ctx.stroke(); }
  ctx.restore();
}
export function panel(ctx, x, y, w, h, alpha = 1, border = 'rgba(255,255,255,.12)') {
  rrect(ctx, x, y, w, h, 18, 'rgba(14,20,28,.82)', border, 2, alpha);
}
export function arrow(ctx, x1, y1, x2, y2, color, lw = 4, prog = 1, alpha = 1, head = 16) {
  if (prog <= 0 || alpha <= 0) return;
  const x = lerp(x1, x2, prog), y = lerp(y1, y2, prog);
  ctx.save(); ctx.globalAlpha = alpha; ctx.strokeStyle = color; ctx.fillStyle = color; ctx.lineWidth = lw; ctx.lineCap = 'round';
  ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x, y); ctx.stroke();
  const a = Math.atan2(y2 - y1, x2 - x1);
  ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x - head * Math.cos(a - .45), y - head * Math.sin(a - .45)); ctx.lineTo(x - head * Math.cos(a + .45), y - head * Math.sin(a + .45)); ctx.closePath(); ctx.fill();
  ctx.restore();
}
export function chip(ctx, s, x, y, color, alpha = 1, size = 26) {
  if (alpha <= 0) return;
  ctx.save(); ctx.font = `700 ${size}px ${FONT}`; const w = ctx.measureText(s).width + size * (LIGHT ? 1.5 : 1.1); ctx.restore();
  if (LIGHT) { const S = size * 1.35, cy = y + size * .08 - S * .28; rrect(ctx, x, cy - S * .95, w, S * 1.9, S * .95, color, null, 0, alpha * .95); }   // the larger light type, with room around it
  else rrect(ctx, x, y - size * 1.05, w, size * 1.5, size * .75, color, null, 0, alpha * .95);
  txt(ctx, s, x + w / 2, y + size * .08, { size, color: '#0b0f14', align: 'center', weight: 800, alpha });
  return w;
}
// mini "camera image" tile
export function drawMini(ctx, x, y, w, h, ci, ti, alpha = 1) {
  if (alpha <= 0) return;
  const col = hex(CAMS[ci].color);
  ctx.save(); ctx.globalAlpha = alpha;
  ctx.beginPath(); ctx.roundRect(x, y, w, h, 6); ctx.clip();
  const g = ctx.createLinearGradient(0, y, 0, y + h); g.addColorStop(0, '#24384f'); g.addColorStop(.55, '#3c5672'); g.addColorStop(.56, '#2a2d33'); g.addColorStop(1, '#1d1f24');
  ctx.fillStyle = g; ctx.fillRect(x, y, w, h);
  const hz = y + h * .55, vx = x + w * (.5 + .25 * Math.sin(ci * 1.7 + ti * .25));
  ctx.fillStyle = '#4a4e57'; ctx.beginPath(); ctx.moveTo(vx - w * .04, hz); ctx.lineTo(vx + w * .04, hz); ctx.lineTo(x + w * 1.1, y + h); ctx.lineTo(x - w * .1, y + h); ctx.closePath(); ctx.fill();
  ctx.fillStyle = 'rgba(255,255,255,.7)'; ctx.fillRect(vx - 1, hz + (h * .45) * ((ti * .2) % 1), 2, h * .08);
  // buildings
  for (let i = 0; i < 4; i++) { const bx = x + ((i * 0.27 + ci * .13 + ti * .015) % 1) * w; const bh = h * (.18 + .25 * ((i * 7 + ci) % 5) / 5); ctx.fillStyle = 'rgba(160,170,185,.55)'; ctx.fillRect(bx, hz - bh, w * .12, bh); }
  // car
  const cx = x + w * ((.3 + ti * .04 + ci * .2) % 1); ctx.fillStyle = '#d9534f'; ctx.fillRect(cx, y + h * .66, w * .12, h * .1);
  ctx.restore();
  rrect(ctx, x, y, w, h, 6, null, col, 2.5, alpha);
}

// ---------- 2D primitives that almost every job drew for itself (same signatures as in those jobs) ----------
// fade(S, k, a, b): 0 -> 1 over the part [a, b] of sentence k's window, eased. The usual alpha of a thing that appears with a sentence.
export const fade = (S, k, a = 0, b = .2) => eo(seg(S.P(k), a, b));
export function dot(ctx, x, y, r, color, a = 1) {
  if (a <= 0) return;
  ctx.save(); ctx.globalAlpha = a; ctx.fillStyle = color; ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fill(); ctx.restore();
}
export function ring(ctx, x, y, r, color, a = 1, lw = 3, dash = null) {
  if (a <= 0) return;
  ctx.save(); ctx.globalAlpha = a; ctx.strokeStyle = color; ctx.lineWidth = lw; if (dash) ctx.setLineDash(dash);
  ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.stroke(); ctx.restore();
}
// A polyline through pts [[x, y], ...]. prog 0..1 draws it progressively (the last segment is cut where prog ends).
export function line(ctx, pts, color, a = 1, lw = 4, dash = null, prog = 1) {
  if (a <= 0 || prog <= 0 || pts.length < 2) return;
  const n = (pts.length - 1) * clamp(prog), k = Math.floor(n), f = n - k;
  ctx.save(); ctx.globalAlpha = a; ctx.strokeStyle = color; ctx.lineWidth = lw; ctx.lineJoin = 'round'; ctx.lineCap = 'round';
  if (dash) ctx.setLineDash(dash);
  ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]);
  for (let i = 1; i <= k; i++) ctx.lineTo(pts[i][0], pts[i][1]);
  if (k < pts.length - 1 && f > 0) ctx.lineTo(lerp(pts[k][0], pts[k + 1][0], f), lerp(pts[k][1], pts[k + 1][1], f));
  ctx.stroke(); ctx.restore();
}
export function cross(ctx, x, y, r, a = 1, color = C.red, lw = 6) {
  line(ctx, [[x - r, y - r], [x + r, y + r]], color, a, lw); line(ctx, [[x + r, y - r], [x - r, y + r]], color, a, lw);
}
export function check(ctx, x, y, r, a = 1, color = C.green, lw = 6) { line(ctx, [[x - r, y], [x - r * .3, y + r * .7], [x + r, y - r * .8]], color, a, lw); }
// A person as a pictogram: head and shoulders, standing on (x, y); s is about half the width.
export function person(ctx, x, y, s, a = 1, color = C.yellow) {
  if (a <= 0) return;
  dot(ctx, x, y - s * 1.35, s * .38, color, a);
  ctx.save(); ctx.globalAlpha = a; ctx.fillStyle = color; ctx.beginPath(); ctx.ellipse(x, y - s * .35, s * .62, s * .55, 0, Math.PI, 0); ctx.fill(); ctx.restore();
}
// A car seen from above, centred on (x, y), 2s long, heading up at ang = 0 (radians, clockwise).
export function carTop(ctx, x, y, s, ang, color, a = 1) {
  if (a <= 0) return;
  ctx.save(); ctx.translate(x, y); ctx.rotate(ang);
  rrect(ctx, -s * .45, -s, s * .9, s * 2, s * .25, color, 'rgba(0,0,0,.45)', 2, a);
  rrect(ctx, -s * .34, -s * .6, s * .68, s * .36, s * .1, 'rgba(11,15,20,.75)', null, 0, a);
  ctx.restore();
}
// Two axes with arrowheads from the corner (x, y + h), with their labels. For a sketch; data charts are in templates.js.
export function axes(ctx, x, y, w, h, a, xLabel = '', yLabel = '') {
  arrow(ctx, x, y + h, x + w, y + h, 'rgba(255,255,255,.5)', 3, 1, a, 12);
  arrow(ctx, x, y + h, x, y - 10, 'rgba(255,255,255,.5)', 3, 1, a, 12);
  txt(ctx, xLabel, x + w, y + h + 34, { size: 20, color: C.gray, align: 'right', alpha: a });
  txt(ctx, yLabel, x + 12, y - 18, { size: 20, color: C.gray, alpha: a });
}
// A grid of rounded cells in the box; fill(row, col) returns the cell's colour, or a falsy value for no cell.
export function grid(ctx, x, y, w, h, rows, cols, a, fill) {
  if (a <= 0) return;
  const cw = w / cols, ch = h / rows, g = Math.min(3, cw * .08);
  for (let i = 0; i < rows; i++) for (let j = 0; j < cols; j++) {
    const f = fill(i, j); if (f) rrect(ctx, x + j * cw + g / 2, y + i * ch + g / 2, cw - g, ch - g, Math.min(6, cw * .15), f, null, 0, a);
  }
}
