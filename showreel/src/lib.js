// Core motion-design toolkit: easing, springs, noise, typography, 3D projection, layers.
const { createCanvas, GlobalFonts } = require('@napi-rs/canvas');

const W = 1920, H = 1080;          // logical design space (rendered at SCALE x)
const SCALE = Number(process.env.SCALE || 2); // 2 => 3840x2160
const FPS = 30;

// ---------- fonts ----------
const ID = '/usr/share/fonts/opentype/inter/';
const JB = '/usr/share/fonts/truetype/jetbrains-mono/';
const fonts = {
  Black: ID + 'InterDisplay-Black.otf', XBold: ID + 'InterDisplay-ExtraBold.otf',
  Bold: ID + 'InterDisplay-Bold.otf', Semi: ID + 'InterDisplay-SemiBold.otf',
  Med: ID + 'InterDisplay-Medium.otf', Reg: ID + 'InterDisplay-Regular.otf',
  Light: ID + 'InterDisplay-Light.otf', XLight: ID + 'InterDisplay-ExtraLight.otf',
  Thin: ID + 'InterDisplay-Thin.otf',
  Mono: JB + 'JetBrainsMono-Regular.ttf', MonoMed: JB + 'JetBrainsMono-Medium.ttf',
  MonoBold: JB + 'JetBrainsMono-Bold.ttf',
  Serif: '/usr/share/fonts/truetype/crosextra/Caladea-Italic.ttf',
};
for (const [k, p] of Object.entries(fonts)) GlobalFonts.registerFromPath(p, 'F' + k);
const F = (w, size) => `${size}px F${w}`;

// ---------- palette ----------
const C = {
  black: '#050505', ink: '#0B0B0C', char: '#141416', grey: '#1E1F22', mid: '#3A3C40',
  silver: '#B9BDC4', silverHi: '#E4E7EC', white: '#EEEAE3', gold: '#C8A25A',
  goldHi: '#EBCF8E', goldLo: '#7A5E2C',
};

// ---------- math ----------
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const lerp = (a, b, t) => a + (b - a) * t;
const prog = (t, a, b) => clamp((t - a) / (b - a));
const mix = (a, b, t) => a.map((v, i) => lerp(v, b[i], t));
const TAU = Math.PI * 2;

const E = {
  lin: x => x,
  inQuad: x => x * x, outQuad: x => 1 - (1 - x) * (1 - x),
  inCubic: x => x * x * x, outCubic: x => 1 - Math.pow(1 - x, 3),
  inOutCubic: x => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2,
  outQuart: x => 1 - Math.pow(1 - x, 4), inQuart: x => x ** 4,
  outQuint: x => 1 - Math.pow(1 - x, 5),
  inOutQuint: x => x < .5 ? 16 * x ** 5 : 1 - Math.pow(-2 * x + 2, 5) / 2,
  inExpo: x => x === 0 ? 0 : Math.pow(2, 10 * x - 10),
  outExpo: x => x === 1 ? 1 : 1 - Math.pow(2, -10 * x),
  inOutExpo: x => x === 0 ? 0 : x === 1 ? 1 : x < .5 ? Math.pow(2, 20 * x - 10) / 2 : (2 - Math.pow(2, -20 * x + 10)) / 2,
  outBack: (x, s = 1.70158) => 1 + (s + 1) * Math.pow(x - 1, 3) + s * Math.pow(x - 1, 2),
  inBack: (x, s = 1.70158) => (s + 1) * x * x * x - s * x * x,
  inOutSine: x => -(Math.cos(Math.PI * x) - 1) / 2,
};
// cubic-bezier easing (like AE/CSS) for custom curves
function bezier(p1x, p1y, p2x, p2y) {
  const cx = 3 * p1x, bx = 3 * (p2x - p1x) - cx, ax = 1 - cx - bx;
  const cy = 3 * p1y, by = 3 * (p2y - p1y) - cy, ay = 1 - cy - by;
  const sx = t => ((ax * t + bx) * t + cx) * t, sy = t => ((ay * t + by) * t + cy) * t;
  const dx = t => (3 * ax * t + 2 * bx) * t + cx;
  return x => {
    let t = x;
    for (let i = 0; i < 8; i++) { const e = sx(t) - x; const d = dx(t); if (Math.abs(e) < 1e-5 || Math.abs(d) < 1e-6) break; t -= e / d; }
    return sy(clamp(t));
  };
}
E.snap = bezier(0.7, 0, 0.1, 1);      // aggressive anticipation-then-snap
E.glide = bezier(0.22, 1, 0.36, 1);   // premium soft landing
E.whip = bezier(0.85, 0, 0.15, 1);

// damped spring (overshoot). t in seconds since trigger
function spring(t, freq = 3.2, damp = 0.32) {
  if (t <= 0) return 0;
  const w = TAU * freq;
  return 1 - Math.exp(-damp * w * t) * Math.cos(w * Math.sqrt(1 - damp * damp) * t);
}
// keyframe interpolation: kf(t, [[t,v,ease?],...]) ease applies to segment ending at that key
function kf(t, keys) {
  if (t <= keys[0][0]) return keys[0][1];
  for (let i = 1; i < keys.length; i++) {
    const [t1, v1, e] = keys[i];
    if (t <= t1) {
      const [t0, v0] = keys[i - 1];
      const p = (e || E.inOutCubic)((t - t0) / (t1 - t0));
      return lerp(v0, v1, p);
    }
  }
  return keys[keys.length - 1][1];
}

// deterministic hash/noise
function hash(n) { n = Math.sin(n * 127.1 + 311.7) * 43758.5453123; return n - Math.floor(n); }
function noise1(x) { const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f); return lerp(hash(i), hash(i + 1), u) * 2 - 1; }
function rng(seed) { let s = seed >>> 0 || 1; return () => { s ^= s << 13; s ^= s >>> 17; s ^= s << 5; return ((s >>> 0) % 100000) / 100000; }; }

// ---------- canvas layers ----------
function makeLayer(w = W, h = H, scale = SCALE) {
  const c = createCanvas(Math.round(w * scale), Math.round(h * scale));
  const x = c.getContext('2d');
  x.setTransform(scale, 0, 0, scale, 0, 0);
  c.ls = scale;
  return { c, x };
}
const layerPool = {};
function layer(name, scale = SCALE) {
  const key = name + '@' + scale;
  if (!layerPool[key]) layerPool[key] = makeLayer(W, H, scale);
  const L = layerPool[key];
  L.x.setTransform(1, 0, 0, 1, 0, 0);
  L.x.globalAlpha = 1; L.x.globalCompositeOperation = 'source-over'; L.x.filter = 'none';
  L.x.clearRect(0, 0, L.c.width, L.c.height);
  L.x.setTransform(scale, 0, 0, scale, 0, 0);
  return L;
}
// draw a full-frame layer onto ctx (in logical coordinates)
function blit(ctx, L, alpha = 1, op = 'source-over') {
  ctx.save(); ctx.globalAlpha = alpha; ctx.globalCompositeOperation = op;
  ctx.drawImage(L.c, 0, 0, W, H); ctx.restore();
}

// glow: draw fn into a low-res layer, blur and add on top
function glow(ctx, fn, radius = 30, strength = 1, op = 'lighter') {
  const L = layer('glow', 0.5);
  fn(L.x);
  const B = layer('glowB', 0.5);
  B.x.filter = `blur(${radius * 0.5}px)`;
  B.x.setTransform(1, 0, 0, 1, 0, 0);
  B.x.drawImage(L.c, 0, 0);
  B.x.filter = 'none';
  ctx.save(); ctx.globalCompositeOperation = op; ctx.globalAlpha = clamp(strength, 0, 1);
  ctx.drawImage(B.c, 0, 0, W, H);
  if (strength > 1) { ctx.globalAlpha = strength - 1; ctx.drawImage(B.c, 0, 0, W, H); }
  ctx.restore();
}

// directional motion blur via averaged multi-draw (alpha 1/(i+1) trick)
function smear(ctx, dx, dy, fn, n = 7) {
  const len = Math.hypot(dx, dy);
  if (len < 0.8) { fn(ctx); return; }
  n = Math.max(2, Math.min(n, Math.ceil(len / 3)));
  const a0 = ctx.globalAlpha;
  for (let i = 0; i < n; i++) {
    const k = i / (n - 1) - 0.5;
    ctx.save(); ctx.translate(dx * k, dy * k); ctx.globalAlpha = a0 / (i + 1);
    fn(ctx); ctx.restore();
  }
}
// motion-blur a whole layer
function smearLayer(ctx, L, dx, dy, alpha = 1, n = 9) {
  const len = Math.hypot(dx, dy);
  if (len < 0.8) return blit(ctx, L, alpha);
  n = Math.max(2, Math.min(n, Math.ceil(len / 4)));
  // accumulate into temp layer for correct averaging
  const T = layer('smearTmp');
  T.x.setTransform(1, 0, 0, 1, 0, 0);
  for (let i = 0; i < n; i++) {
    const k = i / (n - 1) - 0.5;
    T.x.globalAlpha = 1 / (i + 1);
    T.x.drawImage(L.c, dx * k * SCALE, dy * k * SCALE);
  }
  T.x.globalAlpha = 1;
  blit(ctx, T, alpha);
}

// ---------- typography ----------
function measureChars(ctx, str, font, track = 0) {
  ctx.save(); ctx.font = font;
  const xs = []; let x = 0;
  for (const ch of str) { const w = ctx.measureText(ch).width; xs.push({ ch, x, w }); x += w + track; }
  ctx.restore();
  return { chars: xs, width: x - track };
}
// draw string with tracking, per-char callback for transforms. align: 0 left .5 center 1 right
function text(ctx, str, x, y, font, opts = {}) {
  const { track = 0, align = 0.5, fill = C.white, per, stroke, lw = 2, baseline = 'alphabetic' } = opts;
  const m = measureChars(ctx, str, font, track);
  const ox = x - m.width * align;
  ctx.save(); ctx.font = font; ctx.textBaseline = baseline;
  m.chars.forEach((c, i) => {
    ctx.save();
    const cx = ox + c.x;
    if (per) { const r = per(i, c, cx); if (r === false) { ctx.restore(); return; } }
    else ctx.translate(cx, y);
    if (fill) { ctx.fillStyle = fill; ctx.fillText(c.ch, 0, 0); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw; ctx.strokeText(c.ch, 0, 0); }
    ctx.restore();
  });
  ctx.restore();
  return m;
}

// ---------- shapes ----------
function rrect(ctx, x, y, w, h, r) {
  r = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
}
function goldGrad(ctx, x0, y0, x1, y1, shift = 0) {
  const g = ctx.createLinearGradient(x0, y0, x1, y1);
  const s = v => clamp(v + shift * 0.25, 0, 1);
  g.addColorStop(0, '#6E5426'); g.addColorStop(s(0.35), '#C8A25A'); g.addColorStop(s(0.5), '#F3DDA4');
  g.addColorStop(s(0.62), '#C39A4E'); g.addColorStop(1, '#5E4520');
  return g;
}
function silverGrad(ctx, x0, y0, x1, y1) {
  const g = ctx.createLinearGradient(x0, y0, x1, y1);
  g.addColorStop(0, '#8C9096'); g.addColorStop(0.45, '#F2F4F7'); g.addColorStop(0.55, '#C3C7CD'); g.addColorStop(1, '#6D7177');
  return g;
}
// corner brackets / viewfinder marks
function brackets(ctx, x, y, w, h, len = 24, col = C.silver, lw = 1.5, a = 1) {
  ctx.save(); ctx.strokeStyle = col; ctx.lineWidth = lw; ctx.globalAlpha *= a;
  ctx.beginPath();
  ctx.moveTo(x, y + len); ctx.lineTo(x, y); ctx.lineTo(x + len, y);
  ctx.moveTo(x + w - len, y); ctx.lineTo(x + w, y); ctx.lineTo(x + w, y + len);
  ctx.moveTo(x + w, y + h - len); ctx.lineTo(x + w, y + h); ctx.lineTo(x + w - len, y + h);
  ctx.moveTo(x + len, y + h); ctx.lineTo(x, y + h); ctx.lineTo(x, y + h - len);
  ctx.stroke(); ctx.restore();
}
function bg(ctx, col = C.black) { ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = col; ctx.fillRect(0, 0, ctx.canvas.width, ctx.canvas.height); ctx.restore(); }
function radial(ctx, cx, cy, r, stops) {
  const g = ctx.createRadialGradient(cx, cy, 0, cx, cy, r);
  stops.forEach(([o, c]) => g.addColorStop(o, c));
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
}
// fine grid / dot field
function dotGrid(ctx, step, r, col, a, ox = 0, oy = 0) {
  ctx.save(); ctx.fillStyle = col; ctx.globalAlpha *= a;
  const sx = ((ox % step) + step) % step, sy = ((oy % step) + step) % step;
  for (let x = sx - step; x < W + step; x += step) for (let y = sy - step; y < H + step; y += step) ctx.fillRect(x - r / 2, y - r / 2, r, r);
  ctx.restore();
}
function lineGrid(ctx, step, col, a, ox = 0, oy = 0, lw = 1) {
  ctx.save(); ctx.strokeStyle = col; ctx.globalAlpha *= a; ctx.lineWidth = lw; ctx.beginPath();
  const sx = ((ox % step) + step) % step, sy = ((oy % step) + step) % step;
  for (let x = sx; x < W; x += step) { ctx.moveTo(x, 0); ctx.lineTo(x, H); }
  for (let y = sy; y < H; y += step) { ctx.moveTo(0, y); ctx.lineTo(W, y); }
  ctx.stroke(); ctx.restore();
}

// ---------- 3D ----------
function rot(p, rx, ry, rz) {
  let [x, y, z] = p;
  let c = Math.cos(rx), s = Math.sin(rx); [y, z] = [y * c - z * s, y * s + z * c];
  c = Math.cos(ry); s = Math.sin(ry); [x, z] = [x * c + z * s, -x * s + z * c];
  c = Math.cos(rz); s = Math.sin(rz); [x, y] = [x * c - y * s, x * s + y * c];
  return [x, y, z];
}
function cam(f = 1400, cx = W / 2, cy = H / 2, dist = 1400) {
  return p => { const z = p[2] + dist; const k = f / Math.max(z, 1); return [cx + p[0] * k, cy + p[1] * k, z, k]; };
}
const norm = v => { const l = Math.hypot(...v) || 1; return v.map(a => a / l); };
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

// affine-map image triangle (s0,s1,s2) to dest (d0,d1,d2)
function tri(ctx, img, s0, s1, s2, d0, d1, d2) {
  const [x0, y0] = s0, [x1, y1] = s1, [x2, y2] = s2;
  const [u0, v0] = d0, [u1, v1] = d1, [u2, v2] = d2;
  const den = x0 * (y2 - y1) - x1 * y2 + x2 * y1 + (x1 - x2) * y0;
  if (Math.abs(den) < 1e-9) return;
  const a = -(y0 * (u2 - u1) - y1 * u2 + y2 * u1 + (y1 - y2) * u0) / den;
  const b = (y0 * (v2 - v1) - y1 * v2 + y2 * v1 + (y1 - y2) * v0) / den;
  const c = (x0 * (u2 - u1) - x1 * u2 + x2 * u1 + (x1 - x2) * u0) / den;
  const d = -(x0 * (v2 - v1) - x1 * v2 + x2 * v1 + (x1 - x2) * v0) / den;
  const e = (x0 * (y2 * u1 - y1 * u2) + y0 * (x1 * u2 - x2 * u1) + (x2 * y1 - x1 * y2) * u0) / den;
  const f = (x0 * (y2 * v1 - y1 * v2) + y0 * (x1 * v2 - x2 * v1) + (x2 * y1 - x1 * y2) * v0) / den;
  // expand dest triangle slightly to hide seams
  const cxm = (u0 + u1 + u2) / 3, cym = (v0 + v1 + v2) / 3, ex = 0.6;
  const g = (u, v) => { const dx = u - cxm, dy = v - cym, l = Math.hypot(dx, dy) || 1; return [u + dx / l * ex, v + dy / l * ex]; };
  const A = g(u0, v0), B = g(u1, v1), Cc = g(u2, v2);
  ctx.save();
  ctx.beginPath(); ctx.moveTo(A[0], A[1]); ctx.lineTo(B[0], B[1]); ctx.lineTo(Cc[0], Cc[1]); ctx.closePath(); ctx.clip();
  ctx.transform(a, b, c, d, e, f);
  ctx.drawImage(img, 0, 0);
  ctx.restore();
}
// texture-map an image onto a surface given mapper (u,v in 0..1) -> screen [x,y]
function mapImage(ctx, img, mapper, n = 8) {
  const iw = img.width, ih = img.height;
  const P = [];
  for (let j = 0; j <= n; j++) { P[j] = []; for (let i = 0; i <= n; i++) P[j][i] = mapper(i / n, j / n); }
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
    const s = (ii, jj) => [ii / n * iw, jj / n * ih];
    tri(ctx, img, s(i, j), s(i + 1, j), s(i, j + 1), P[j][i], P[j][i + 1], P[j + 1][i]);
    tri(ctx, img, s(i + 1, j), s(i + 1, j + 1), s(i, j + 1), P[j][i + 1], P[j + 1][i + 1], P[j + 1][i]);
  }
}

// ---------- particles ----------
function dust(ctx, t, n, seed, opts = {}) {
  const { col = C.goldHi, a = 0.6, size = 2, speed = 20, area = [0, 0, W, H], drift = [0, -1] } = opts;
  const r = rng(seed);
  ctx.save(); ctx.fillStyle = col;
  for (let i = 0; i < n; i++) {
    const px = r(), py = r(), z = 0.3 + r() * 0.7, ph = r() * TAU;
    let x = area[0] + ((px * area[2] + drift[0] * speed * z * t + Math.sin(t * 0.7 + ph) * 12) % area[2] + area[2]) % area[2];
    let y = area[1] + ((py * area[3] + drift[1] * speed * z * t) % area[3] + area[3]) % area[3];
    const tw = 0.5 + 0.5 * Math.sin(t * (1 + r() * 3) + ph);
    ctx.globalAlpha = a * z * tw;
    const s = size * z;
    ctx.beginPath(); ctx.arc(x, y, s, 0, TAU); ctx.fill();
  }
  ctx.restore();
}

module.exports = {
  W, H, SCALE, FPS, F, C, clamp, lerp, prog, mix, TAU, E, bezier, spring, kf, hash, noise1, rng,
  makeLayer, layer, blit, glow, smear, smearLayer, measureChars, text, rrect, goldGrad, silverGrad,
  brackets, bg, radial, dotGrid, lineGrid, rot, cam, norm, dot, sub, cross, tri, mapImage, dust, createCanvas,
};
