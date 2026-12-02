// 00:17–00:25  PREMIUM ANIMATION — 3D gold torus, 3D phone + app UI, metal card, portfolio wall.
const L = require('./lib');
const { W, H, F, C, E, clamp, lerp, prog, spring, noise1, text, glow, rrect, layer, blit, rot, norm, dot, TAU, mapImage, makeLayer } = L;

const FOC = 1400;
function project(p, dist = 1400, cx = W / 2, cy = H / 2) { const z = p[2] + dist; const k = FOC / Math.max(z, 1e-3); return [cx + p[0] * k, cy + p[1] * k, z]; }
const LIGHT = norm([-0.45, -0.85, -0.55]);
const LIGHT2 = norm([0.8, -0.2, -0.4]);

function studio(ctx, t, spotX = W / 2, a = 1) {
  ctx.fillStyle = '#060606'; ctx.fillRect(0, 0, W, H);
  if (a <= 0) return;
  ctx.save(); ctx.globalAlpha = a;
  L.radial(ctx, spotX, 260, 1200, [[0, 'rgba(70,64,56,0.75)'], [0.45, 'rgba(28,26,24,0.5)'], [1, 'rgba(0,0,0,0)']]);
  const fl = ctx.createLinearGradient(0, 700, 0, H);
  fl.addColorStop(0, 'rgba(0,0,0,0)'); fl.addColorStop(0.2, 'rgba(30,28,26,0.55)'); fl.addColorStop(1, 'rgba(8,8,8,0.9)');
  ctx.fillStyle = fl; ctx.fillRect(0, 700, W, H - 700);
  ctx.restore();
}

// ---------------- gold torus ----------------
function goldShade(n, v) {
  const d = Math.max(0, dot(n, LIGHT)), d2 = Math.max(0, dot(n, LIGHT2));
  const nv = dot(n, v);
  const r = [2 * nv * n[0] - v[0], 2 * nv * n[1] - v[1], 2 * nv * n[2] - v[2]];
  const spec = Math.pow(Math.max(0, dot(r, LIGHT)), 36), spec2 = Math.pow(Math.max(0, dot(r, LIGHT2)), 18);
  const env = clamp((-r[1] - 0.25) * 2.2) * 0.55 + Math.exp(-Math.pow(r[1] * 6, 2)) * 0.25; // softbox above + horizon band
  const fres = Math.pow(1 - Math.abs(nv), 3);
  const k = 0.1 + 0.55 * d + 0.25 * d2 + env;
  let R = 200 * k + 255 * (spec * 1.1 + spec2 * 0.4) + 60 * fres;
  let G = 158 * k + 238 * (spec * 1.1 + spec2 * 0.4) + 45 * fres;
  let B = 86 * k + 200 * (spec * 1.1 + spec2 * 0.4) + 25 * fres;
  return `rgb(${Math.min(255, R) | 0},${Math.min(255, G) | 0},${Math.min(255, B) | 0})`;
}
function torus(ctx, o) {
  const { R = 260, r = 40, rx = 0, ry = 0, rz = 0, pos = [0, 0, 0], U = 120, V = 30, dist = 1400 } = o;
  const quads = [];
  const P = [], N = [];
  for (let i = 0; i < U; i++) {
    P[i] = []; N[i] = [];
    const u = i / U * TAU;
    for (let j = 0; j < V; j++) {
      const v = j / V * TAU;
      const n0 = [Math.cos(u) * Math.cos(v), Math.sin(u) * Math.cos(v), Math.sin(v)];
      const p0 = [(R + r * Math.cos(v)) * Math.cos(u), (R + r * Math.cos(v)) * Math.sin(u), r * Math.sin(v)];
      const p = rot(p0, rx, ry, rz); p[0] += pos[0]; p[1] += pos[1]; p[2] += pos[2];
      P[i][j] = p; N[i][j] = rot(n0, rx, ry, rz);
    }
  }
  for (let i = 0; i < U; i++) for (let j = 0; j < V; j++) {
    const i2 = (i + 1) % U, j2 = (j + 1) % V;
    const ps = [P[i][j], P[i2][j], P[i2][j2], P[i][j2]];
    const c = [(ps[0][0] + ps[2][0]) / 2, (ps[0][1] + ps[2][1]) / 2, (ps[0][2] + ps[2][2]) / 2];
    if (c[2] + dist < 30) continue;
    const n = norm([N[i][j][0] + N[i2][j2][0], N[i][j][1] + N[i2][j2][1], N[i][j][2] + N[i2][j2][2]]);
    const v = norm([-c[0], -c[1], -dist - c[2]]);
    if (dot(n, v) < -0.05) continue;
    quads.push({ z: c[2], pts: ps.map(q => project(q, dist)), col: goldShade(n, v) });
  }
  quads.sort((a, b) => b.z - a.z);
  ctx.save(); ctx.lineJoin = 'round'; ctx.lineWidth = 0.9;
  for (const q of quads) {
    ctx.beginPath(); ctx.moveTo(q.pts[0][0], q.pts[0][1]);
    for (let k = 1; k < 4; k++) ctx.lineTo(q.pts[k][0], q.pts[k][1]);
    ctx.closePath(); ctx.fillStyle = q.col; ctx.fill(); ctx.strokeStyle = q.col; ctx.stroke();
  }
  ctx.restore();
}

// ---------------- rounded slab (phone / card) ----------------
function outline(w, h, r, seg = 6) {
  const pts = [];
  const corners = [[w / 2 - r, -h / 2 + r, -Math.PI / 2], [w / 2 - r, h / 2 - r, 0], [-w / 2 + r, h / 2 - r, Math.PI / 2], [-w / 2 + r, -h / 2 + r, Math.PI]];
  for (const [cx, cy, a0] of corners) for (let k = 0; k <= seg; k++) {
    const a = a0 + k / seg * Math.PI / 2; pts.push([cx + Math.cos(a) * r, cy + Math.sin(a) * r, Math.cos(a), Math.sin(a)]);
  }
  return pts;
}
function slab(ctx, tex, o) {
  const { w, h, r, depth, rx = 0, ry = 0, rz = 0, pos = [0, 0, 0], side = [40, 40, 44], back = '#101012', dist = 1400, n = 10 } = o;
  const X = p => { const q = rot(p, rx, ry, rz); return [q[0] + pos[0], q[1] + pos[1], q[2] + pos[2]]; };
  const ol = outline(w, h, r);
  const front = ol.map(([x, y]) => X([x, y, -depth / 2])), backP = ol.map(([x, y]) => X([x, y, depth / 2]));
  const fN = rot([0, 0, -1], rx, ry, rz);
  const camV = p => norm([-p[0], -p[1], -dist - p[2]]);
  const center = X([0, 0, 0]);
  const frontVis = dot(fN, camV(X([0, 0, -depth / 2]))) > 0;
  // back face
  if (!frontVis) {
    ctx.save(); ctx.beginPath();
    backP.forEach((p, i) => { const s = project(p, dist); i ? ctx.lineTo(s[0], s[1]) : ctx.moveTo(s[0], s[1]); });
    ctx.closePath(); ctx.fillStyle = back; ctx.fill(); ctx.restore();
  }
  // sides
  ctx.save(); ctx.lineWidth = 0.8;
  for (let i = 0; i < ol.length; i++) {
    const i2 = (i + 1) % ol.length;
    const nn = rot(norm([ol[i][2] + ol[i2][2], ol[i][3] + ol[i2][3], 0]), rx, ry, rz);
    const mid = [(front[i][0] + backP[i2][0]) / 2, (front[i][1] + backP[i2][1]) / 2, (front[i][2] + backP[i2][2]) / 2];
    const vv = camV(mid);
    if (dot(nn, vv) <= 0) continue;
    const dif = Math.max(0, dot(nn, LIGHT)) * 0.8 + Math.max(0, dot(nn, LIGHT2)) * 0.5;
    const rr = 2 * dot(nn, vv);
    const refl = [rr * nn[0] - vv[0], rr * nn[1] - vv[1], rr * nn[2] - vv[2]];
    const sp = Math.pow(Math.max(0, dot(refl, LIGHT)), 20) + Math.pow(Math.max(0, dot(refl, LIGHT2)), 12) * 0.6;
    const k = 0.35 + dif;
    const col = `rgb(${Math.min(255, side[0] * k + 230 * sp) | 0},${Math.min(255, side[1] * k + 225 * sp) | 0},${Math.min(255, side[2] * k + 215 * sp) | 0})`;
    const q = [front[i], front[i2], backP[i2], backP[i]].map(p => project(p, dist));
    ctx.beginPath(); ctx.moveTo(q[0][0], q[0][1]); for (let k2 = 1; k2 < 4; k2++) ctx.lineTo(q[k2][0], q[k2][1]); ctx.closePath();
    ctx.fillStyle = col; ctx.fill(); ctx.strokeStyle = col; ctx.stroke();
  }
  ctx.restore();
  if (frontVis && tex) {
    mapImage(ctx, tex, (u, v) => { const p = X([(u - 0.5) * w, (v - 0.5) * h, -depth / 2 - 0.2]); return project(p, dist); }, n);
  }
  return { center: project(center, dist), frontVis };
}

// ---------------- app screen texture ----------------
let screenL = null;
function appScreen(u) {
  const SW = 380, SH = 800;
  if (!screenL) screenL = makeLayer(SW, SH, L.SCALE);
  const s = screenL; const g = s.x;
  g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, s.c.width, s.c.height); g.setTransform(s.c.ls, 0, 0, s.c.ls, 0, 0);
  rrect(g, 0, 0, SW, SH, 56); g.fillStyle = '#050505'; g.fill();
  g.save(); rrect(g, 10, 10, SW - 20, SH - 20, 46); g.clip();
  const bgG = g.createLinearGradient(0, 0, 0, SH); bgG.addColorStop(0, '#16161a'); bgG.addColorStop(1, '#0b0b0d');
  g.fillStyle = bgG; g.fillRect(0, 0, SW, SH);
  // status bar + island
  g.fillStyle = C.white; g.font = F('Semi', 15); g.fillText('9:41', 40, 44);
  rrect(g, SW / 2 - 52, 24, 104, 30, 15); g.fillStyle = '#000'; g.fill();
  g.fillStyle = C.white; g.fillRect(SW - 76, 34, 22, 11); g.fillRect(SW - 52, 36, 3, 7);
  g.font = F('Reg', 15); g.fillStyle = '#8d9097'; g.fillText('Good evening,', 32, 104);
  g.font = F('Bold', 30); g.fillStyle = C.white; g.fillText('Portfolio', 32, 140);
  g.beginPath(); g.arc(SW - 52, 122, 20, 0, TAU); g.fillStyle = L.goldGrad(g, SW - 72, 102, SW - 32, 142); g.fill();
  // balance card
  rrect(g, 24, 168, SW - 48, 150, 22); g.fillStyle = L.goldGrad(g, 24, 168, SW - 24, 318, Math.sin(u * 1.4) * 0.5); g.fill();
  g.fillStyle = 'rgba(0,0,0,0.75)'; g.font = F('Med', 14); g.fillText('TOTAL REVENUE', 46, 204);
  const bal = 48920.4 * E.outExpo(prog(u, 0.25, 1.5));
  g.font = F('Bold', 38); g.fillStyle = '#0a0a0a';
  g.fillText('€' + bal.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }), 44, 256);
  g.font = F('Semi', 14); g.fillStyle = 'rgba(0,0,0,0.7)'; g.fillText('▲ 12.4%  this month', 46, 292);
  // chart
  const d = E.inOutCubic(prog(u, 0.55, 1.8));
  const cx0 = 32, cx1 = SW - 32, cy0 = 350, cy1 = 470;
  g.strokeStyle = 'rgba(255,255,255,0.06)'; g.lineWidth = 1;
  for (let k = 0; k < 4; k++) { g.beginPath(); g.moveTo(cx0, lerp(cy0, cy1, k / 3)); g.lineTo(cx1, lerp(cy0, cy1, k / 3)); g.stroke(); }
  if (d > 0) {
    const fy = x => 0.5 + 0.28 * Math.sin(x * 7.5 + 0.6) * (1 - x * 0.4) + x * 0.35 - 0.15 + 0.06 * Math.sin(x * 23);
    g.beginPath();
    for (let k = 0; k <= 60 * d; k++) { const x = k / 60; const px = lerp(cx0, cx1, x), py = lerp(cy1, cy0, clamp(fy(x))); k ? g.lineTo(px, py) : g.moveTo(px, py); }
    g.strokeStyle = C.goldHi; g.lineWidth = 3; g.stroke();
    const px = lerp(cx0, cx1, d), py = lerp(cy1, cy0, clamp(fy(d)));
    g.fillStyle = C.white; g.beginPath(); g.arc(px, py, 5, 0, TAU); g.fill();
  }
  // list
  const rows = [['Brand Film — Aurora', '€4,800'], ['Launch Promo — Nova', '€3,200'], ['UI Motion Pack', '€2,150']];
  g.font = F('Med', 13); g.fillStyle = '#8d9097'; g.fillText('RECENT PROJECTS', 32, 512);
  rows.forEach(([a, b], i) => {
    const e = E.glide(prog(u, 0.9 + i * 0.15, 1.5 + i * 0.15));
    if (e <= 0) return;
    const y = 530 + i * 72;
    g.save(); g.globalAlpha = e; g.translate(80 * (1 - e), 0);
    rrect(g, 24, y, SW - 48, 60, 16); g.fillStyle = '#1d1d21'; g.fill();
    g.beginPath(); g.arc(56, y + 30, 16, 0, TAU); g.fillStyle = i === 0 ? C.gold : '#34353a'; g.fill();
    g.fillStyle = C.white; g.font = F('Semi', 15); g.fillText(a, 84, y + 35);
    g.textAlign = 'right'; g.fillStyle = C.goldHi; g.fillText(b, SW - 40, y + 35); g.textAlign = 'left';
    g.restore();
  });
  // nav
  rrect(g, 60, SH - 96, SW - 120, 58, 29); g.fillStyle = '#1f1f23'; g.fill();
  const act = Math.min(3, Math.floor(clamp(prog(u, 2.0, 2.8)) * 2 + 0.0)) ;
  const ax = lerp(60 + 32, 60 + 32 + (SW - 184) / 3, E.inOutCubic(prog(u, 2.2, 2.5)));
  g.beginPath(); g.arc(ax, SH - 67, 18, 0, TAU); g.fillStyle = C.gold; g.fill();
  for (let k = 0; k < 4; k++) { g.beginPath(); g.arc(92 + k * (SW - 184) / 3, SH - 67, 5, 0, TAU); g.fillStyle = C.white; g.fill(); }
  g.restore();
  return s.c;
}

// ---------------- metal card texture ----------------
let cardBase = null, cardL = null;
function cardTex(sweep) {
  const CW = 560, CH = 350;
  if (!cardBase) {
    cardBase = makeLayer(CW, CH, L.SCALE);
    const g = cardBase.x;
    rrect(g, 0, 0, CW, CH, 26); g.save(); g.clip();
    const bgG = g.createLinearGradient(0, 0, CW, CH); bgG.addColorStop(0, '#1b1b1d'); bgG.addColorStop(1, '#070708');
    g.fillStyle = bgG; g.fillRect(0, 0, CW, CH);
    const r = L.rng(3);
    for (let y = 0; y < CH; y += 0.75) { g.fillStyle = `rgba(255,255,255,${r() * 0.035})`; g.fillRect(0, y, CW, 0.5); }
    // chip
    rrect(g, 48, 120, 76, 58, 10); g.fillStyle = L.goldGrad(g, 48, 120, 124, 178); g.fill();
    g.strokeStyle = 'rgba(60,40,10,0.6)'; g.lineWidth = 1.2;
    [[48, 140, 124, 140], [48, 158, 124, 158], [86, 120, 86, 178]].forEach(([a, b, c2, d]) => { g.beginPath(); g.moveTo(a, b); g.lineTo(c2, d); g.stroke(); });
    // ring mark
    g.strokeStyle = L.goldGrad(g, CW - 110, 40, CW - 50, 100); g.lineWidth = 4;
    g.beginPath(); g.arc(CW - 80, 70, 26, 0, TAU); g.stroke();
    g.fillStyle = C.goldHi; g.beginPath(); g.arc(CW - 80, 70, 6, 0, TAU); g.fill();
    g.font = F('MonoMed', 26); g.fillStyle = '#d9d6cf'; g.fillText('••••  ••••  ••••  2026', 48, 250);
    g.font = F('Semi', 15); g.fillStyle = '#8c8f95'; g.fillText('PREMIUM  ·  MOTION STUDIO', 48, 300);
    g.font = F('Bold', 22); g.fillStyle = L.goldGrad(g, CW - 160, 280, CW - 40, 310); g.textAlign = 'right'; g.fillText('BLACK', CW - 48, 305);
    g.restore();
    cardL = makeLayer(CW, CH, L.SCALE);
  }
  const g = cardL.x;
  g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, cardL.c.width, cardL.c.height); g.drawImage(cardBase.c, 0, 0);
  g.setTransform(cardL.c.ls, 0, 0, cardL.c.ls, 0, 0);
  g.save(); rrect(g, 0, 0, CW, CH, 26); g.clip();
  const bx = lerp(-300, CW + 300, sweep);
  const sg = g.createLinearGradient(bx - 140, 0, bx + 140, CH * 0.4);
  sg.addColorStop(0, 'rgba(255,255,255,0)'); sg.addColorStop(0.5, 'rgba(255,248,230,0.22)'); sg.addColorStop(1, 'rgba(255,255,255,0)');
  g.globalCompositeOperation = 'lighter'; g.fillStyle = sg; g.fillRect(0, 0, CW, CH);
  g.restore();
  return cardL.c;
}

// ---------------- floating UI cards ----------------
function floatCard(ctx, kind, x, y, a, t) {
  if (a <= 0) return;
  const s = clamp(a, 0, 1.2);
  ctx.save(); ctx.translate(x, y + noise1(t * 0.8 + x) * 8); ctx.scale(s, s); ctx.globalAlpha = clamp(a);
  const w = kind === 'notif' ? 330 : 230, h = kind === 'notif' ? 86 : 104;
  ctx.save(); ctx.shadowColor = 'rgba(0,0,0,0.6)'; ctx.shadowBlur = 40; ctx.shadowOffsetY = 20;
  rrect(ctx, -w / 2, -h / 2, w, h, 20); ctx.fillStyle = 'rgba(28,28,31,0.94)'; ctx.fill(); ctx.restore();
  rrect(ctx, -w / 2 + 0.5, -h / 2 + 0.5, w - 1, h - 1, 20); ctx.strokeStyle = 'rgba(255,255,255,0.1)'; ctx.stroke();
  if (kind === 'notif') {
    ctx.beginPath(); ctx.arc(-w / 2 + 44, 0, 22, 0, TAU); ctx.fillStyle = L.goldGrad(ctx, -w / 2 + 22, -22, -w / 2 + 66, 22); ctx.fill();
    ctx.strokeStyle = '#111'; ctx.lineWidth = 3.5; ctx.lineCap = 'round'; ctx.beginPath(); ctx.moveTo(-w / 2 + 34, 1); ctx.lineTo(-w / 2 + 41, 8); ctx.lineTo(-w / 2 + 54, -7); ctx.stroke();
    ctx.font = F('Semi', 19); ctx.fillStyle = C.white; ctx.fillText('New client booked', -w / 2 + 82, -4);
    ctx.font = F('Reg', 15); ctx.fillStyle = '#8d9097'; ctx.fillText('Brand film  ·  €4,800', -w / 2 + 82, 20);
  } else if (kind === 'ctr') {
    ctx.font = F('XBold', 40); ctx.fillStyle = C.white; ctx.fillText('+312%', -w / 2 + 24, 6);
    ctx.font = F('MonoMed', 13); ctx.fillStyle = C.goldHi; ctx.fillText('CTR UPLIFT', -w / 2 + 26, 34);
  } else {
    for (let k = 0; k < 5; k++) star(ctx, -w / 2 + 34 + k * 34, -12, 13, L.goldGrad(ctx, -40, -30, 40, 10));
    ctx.font = F('MonoMed', 13); ctx.fillStyle = '#b0b3b9'; ctx.fillText('5.0  CLIENT RATING', -w / 2 + 22, 32);
  }
  ctx.restore();
}
function star(ctx, x, y, r, fill) {
  ctx.beginPath();
  for (let k = 0; k < 10; k++) { const a = -Math.PI / 2 + k * Math.PI / 5, rr = k % 2 ? r * 0.45 : r; ctx.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr); }
  ctx.closePath(); ctx.fillStyle = fill; ctx.fill();
}

function sideTitle(ctx, t, word, tag, sub, x, align, t0, t1, size = 200) {
  const e = E.glide(prog(t, t0, t0 + 0.6)), ex = E.inCubic(prog(t, t1 - 0.3, t1));
  if (e <= 0 || ex >= 1) return;
  const base = 610;
  ctx.save();
  ctx.beginPath(); ctx.rect(0, base - 200, W, 240); ctx.clip();
  text(ctx, word, x, base + 230 * (1 - e) + 230 * ex, F('XBold', size), { track: -4, align, fill: C.white, per: (i, c, cx) => { ctx.translate(cx, base + 230 * (1 - e) + 230 * ex); if (c.ch === '.') ctx.fillStyle = C.gold; } });
  ctx.restore();
  ctx.save(); ctx.globalAlpha = E.outCubic(prog(t, t0 + 0.2, t0 + 0.6)) * (1 - ex);
  ctx.font = F('MonoMed', 18); ctx.fillStyle = C.goldHi; ctx.textAlign = align === 0 ? 'left' : 'right';
  ctx.fillText(tag, x, base - 230);
  ctx.font = F('Light', 26); ctx.fillStyle = C.silver; ctx.fillText(sub, x, base + 80);
  ctx.restore();
}

// ---------------- portfolio wall ----------------
let thumbs = null, centerTile = null;
function getThumbs() {
  if (thumbs) return thumbs;
  const { renderScene, SCENES } = require('./timeline');
  const list = [0.75, 1.2, 1.95, 4.75, 7.6, 10.8, 12.0, 13.9, 15.7, 17.7, 19.9, 22.2, 27.6, 29.5, 31.1, 37.6, 2.4, 8.6, 11.2, 16.0];
  thumbs = list.map(gt => {
    const i = SCENES.findIndex(s => gt >= s.start && gt < s.end);
    const Lr = makeLayer(W, H, L.SCALE * 0.25);
    renderScene(Lr.x, i, gt - SCENES[i].start);
    return Lr.c;
  });
  return thumbs;
}
function getCenterTile() {
  if (centerTile) return centerTile;
  const { renderScene } = require('./timeline');
  const Lr = makeLayer(W, H, L.SCALE * 0.5);
  renderScene(Lr.x, 4, 0);
  centerTile = Lr.c;
  return centerTile;
}
function wall(ctx, t) {
  // t: 0..1.5 (local within wall phase)
  const th = getThumbs(), ct = getCenterTile();
  const pull = E.outCubic(prog(t, 0, 0.9));
  const rush = E.inExpo(prog(t, 0.95, 1.5));
  const rushR = E.inOutCubic(prog(t, 0.95, 1.45));
  let dist = lerp(lerp(900, 2300, pull), 350, rush);
  const rx = lerp(lerp(0.62, 0.42, pull), 0, rushR), ry = lerp(lerp(0.34, 0.16, pull), 0, rushR), rz = lerp(lerp(-0.14, -0.06, pull), 0, rushR);
  const offX = lerp(lerp(380, 60, pull), 0, rushR), offY = lerp(lerp(-120, 0, pull), 0, rushR);
  ctx.fillStyle = '#050505'; ctx.fillRect(0, 0, W, H);
  L.radial(ctx, W / 2, H / 2, 1100, [[0, 'rgba(60,52,40,0.45)'], [1, 'rgba(0,0,0,0)']]);
  const TW = 480, TH = 270, G = 34, cols = 7, rows = 5;
  const tiles = [];
  let k = 0;
  for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
    const cx = (i - (cols - 1) / 2) * (TW + G), cy = (j - (rows - 1) / 2) * (TH + G);
    const isC = i === 3 && j === 2;
    const img = isC ? ct : th[(k++ * 7 + j) % th.length];
    const tl = p => { const q = rot([p[0] + offX, p[1] + offY, 0], rx, ry, rz); return project(q, dist); };
    const c0 = tl([cx - TW / 2, cy - TH / 2]), c1 = tl([cx + TW / 2, cy + TH / 2]);
    if (c0[2] < 30 || c1[2] < 30) continue;
    tiles.push({ img, cx, cy, isC, tl, z: (c0[2] + c1[2]) / 2 });
  }
  tiles.sort((a, b) => b.z - a.z);
  for (const tile of tiles) {
    const { img, cx, cy, tl, isC } = tile;
    const a = isC ? 1 : clamp(1 - rush * 1.5) * (0.55 + 0.45 * pull);
    const mp = (u, v) => tl([cx + (u - 0.5) * TW, cy + (v - 0.5) * TH]);
    const corners = [mp(0, 0), mp(1, 0), mp(1, 1), mp(0, 1)];
    const minx = Math.min(...corners.map(c => c[0])), maxx = Math.max(...corners.map(c => c[0]));
    const miny = Math.min(...corners.map(c => c[1])), maxy = Math.max(...corners.map(c => c[1]));
    if (maxx < -50 || minx > W + 50 || maxy < -50 || miny > H + 50) continue;
    ctx.save(); ctx.globalAlpha = a;
    mapImage(ctx, img, mp, isC ? 6 : 3);
    ctx.beginPath(); corners.forEach((c, i) => i ? ctx.lineTo(c[0], c[1]) : ctx.moveTo(c[0], c[1])); ctx.closePath();
    ctx.strokeStyle = isC ? `rgba(200,162,90,${0.9 * (1 - rush)})` : 'rgba(255,255,255,0.12)'; ctx.lineWidth = isC ? 2 : 1; ctx.stroke();
    ctx.restore();
  }
  return rush;
}

function render(ctx, t) {
  // ===== A: torus (0–1.6) with fly-through =====
  if (t < 1.6) {
    const back = E.outCubic(prog(t, 0.1, 0.7));
    studio(ctx, t, W / 2, back);
    const fly = E.inExpo(prog(t, 1.15, 1.6));
    // BRANDS. behind the ring
    const be = E.glide(prog(t, 0.3, 0.9));
    if (be > 0) {
      ctx.save(); ctx.globalAlpha = be * (1 - fly);
      const s = lerp(1.18, 1, be) + t * 0.02;
      ctx.translate(W / 2, H / 2); ctx.scale(s, s); ctx.translate(-W / 2, -H / 2);
      text(ctx, 'BRANDS.', W / 2, H / 2 + 115, F('Black', 330), { track: lerp(40, -6, be), fill: L.silverGrad(ctx, 0, 380, 0, 660) });
      ctx.restore();
      ctx.save(); ctx.globalAlpha = E.outCubic(prog(t, 0.6, 0.9)) * (1 - fly);
      ctx.font = F('MonoMed', 18); ctx.fillStyle = C.goldHi; ctx.fillText('01 — BRAND FILMS', 120, 130);
      ctx.textAlign = 'right'; ctx.fillStyle = C.silver; ctx.fillText('IDENTITY · CAMPAIGNS · LAUNCHES', W - 120, H - 110);
      ctx.restore();
    }
    // floor shadow
    ctx.save(); ctx.globalAlpha = 0.6 * back * (1 - fly);
    const sh = ctx.createRadialGradient(W / 2, 900, 0, W / 2, 900, 340);
    sh.addColorStop(0, 'rgba(0,0,0,0.9)'); sh.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = sh; ctx.save(); ctx.translate(W / 2, 900); ctx.scale(1, 0.16); ctx.translate(-W / 2, -900); ctx.fillRect(0, 500, W, 800); ctx.restore();
    ctx.restore();
    const r = lerp(3, 46, E.outExpo(prog(t, 0.02, 0.75)));
    const rx = lerp(0, 1.0, E.inOutCubic(prog(t, 0.08, 0.9))) * (1 - E.inOutCubic(prog(t, 1.0, 1.45)));
    const ry = Math.sin(t * 1.3) * 0.35 * (1 - fly), rz = t * 0.35;
    const z = -1330 * fly;
    // next scene visible through the hole during fly-through
    if (fly > 0) {
      const kz = FOC / Math.max(1400 + z, 1);
      const hole = (260 - r) * kz;
      ctx.save(); ctx.beginPath(); ctx.arc(W / 2, H / 2 + lerp(0, 0, fly), hole, 0, TAU); ctx.clip();
      phoneScene(ctx, 1.6 + (t - 1.6) * 0.5, true);
      ctx.restore();
    }
    torus(ctx, { R: 260, r, rx, ry, rz, pos: [0, Math.sin(t * 2) * 6 * (1 - fly), z] });
    return;
  }
  // ===== B: phone (1.6–4.8) =====
  if (t < 4.8) { phoneScene(ctx, t, false); return; }
  // ===== C: metal card (4.8–6.5) =====
  if (t < 6.5) { cardScene(ctx, t); return; }
  // ===== D: portfolio wall (6.5–8.0) =====
  const W2 = layer('wall');
  const rush = wall(W2.x, t - 6.5);
  if (rush > 0.02) {
    L.bg(ctx, '#050505');
    const steps = 5;
    for (let i = 0; i < steps; i++) {
      const s = 1 + i * 0.03 * rush;
      ctx.save(); ctx.globalAlpha = 1 / (i + 1);
      ctx.translate(W / 2, H / 2); ctx.scale(1 / s, 1 / s); ctx.translate(-W / 2, -H / 2);
      ctx.drawImage(W2.c, 0, 0, W, H); ctx.restore();
    }
  } else blit(ctx, W2);
  // flash on the cut from card
  const d = t - 6.5; if (d < 0.15) { ctx.fillStyle = `rgba(255,245,225,${0.5 * (1 - d / 0.15)})`; ctx.fillRect(0, 0, W, H); }
}

function phoneScene(ctx, t, inHole) {
  const u = t - 1.6;
  studio(ctx, t, 1250, 1);
  const turn = E.inCubic(prog(t, 4.35, 4.8));
  const px = lerp(500, -450, turn);
  const ry = lerp(-0.5, 0.25, E.inOutSine(prog(t, 1.4, 4.4))) + turn * (Math.PI / 2 - 0.25) + Math.sin(t * 1.1) * 0.03;
  const rx = 0.07 + Math.sin(t * 0.9) * 0.03, rz = -0.035;
  const enter = inHole ? 1 : 1;
  // shadow
  ctx.save(); ctx.globalAlpha = 0.55;
  const sh = ctx.createRadialGradient(W / 2 + px * 0.9, 985, 0, W / 2 + px * 0.9, 985, 260);
  sh.addColorStop(0, 'rgba(0,0,0,0.95)'); sh.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.save(); ctx.translate(W / 2 + px * 0.9, 985); ctx.scale(1, 0.14); ctx.translate(-W / 2 - px * 0.9, -985); ctx.fillStyle = sh; ctx.fillRect(0, 700, W, 600); ctx.restore();
  ctx.restore();
  // UI cards behind the phone
  const cardsP = [
    { k: 'ctr', x: 1770, y: 250, d: 0.6, t0: 2.25 },
    { k: 'notif', x: 790, y: 820, d: 1.4, t0: 2.05 },
    { k: 'stars', x: 1730, y: 880, d: 1.1, t0: 2.45 },
  ];
  const par = (ry) * 220;
  const exitC = E.inBack(prog(t, 4.2, 4.5));
  cardsP.filter(c => c.d < 1).forEach(c => floatCard(ctx, c.k, c.x + par * c.d + (px - 500) * 0.4, c.y, spring(t - c.t0, 2.2, 0.45) * (1 - exitC), t));
  slab(ctx, appScreen(u), { w: 380, h: 800, r: 58, depth: 34, rx, ry, rz, pos: [px, -20 + Math.sin(t * 1.6) * 8, 160], side: [70, 72, 78], n: 9 });
  cardsP.filter(c => c.d >= 1).forEach(c => floatCard(ctx, c.k, c.x + par * c.d + (px - 500) * 0.4, c.y, spring(t - c.t0, 2.2, 0.45) * (1 - exitC), t));
  if (!inHole) sideTitle(ctx, t, 'APPS.', '02 — DIGITAL PRODUCTS', 'UI animation · product demos', 130, 0, 1.75, 4.55);
}

function cardScene(ctx, t) {
  studio(ctx, t, 520, 1);
  const lt = t - 4.8;
  const open = spring(lt, 1.3, 0.5);
  const ry = lerp(-Math.PI / 2, -0.38, open) + lt * 0.12;
  const rx = 0.32 + Math.sin(t * 1.2) * 0.04, rz = lerp(0.0, -0.12, open);
  const sweep = prog(lt, 0.3, 1.4);
  ctx.save(); ctx.globalAlpha = 0.5;
  const sh = ctx.createRadialGradient(510, 960, 0, 510, 960, 380);
  sh.addColorStop(0, 'rgba(0,0,0,0.95)'); sh.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.save(); ctx.translate(510, 960); ctx.scale(1, 0.14); ctx.translate(-510, -960); ctx.fillStyle = sh; ctx.fillRect(0, 600, W, 700); ctx.restore();
  ctx.restore();
  const z = lerp(400, 0, E.outCubic(prog(lt, 0, 0.8)));
  slab(ctx, cardTex(sweep), { w: 560, h: 350, r: 26, depth: 7, rx, ry, rz, pos: [-450, -10 + Math.sin(t * 1.5) * 8, z], side: [150, 120, 70], back: '#0e0e10', n: 8 });
  glow(ctx, g => { const p = Math.exp(-Math.pow((lt - 0.85) / 0.2, 2)); if (p > 0.02) { g.fillStyle = `rgba(255,240,210,${p})`; g.beginPath(); g.ellipse(510, 520, 260 * p, 10, -0.2, 0, TAU); g.fill(); } }, 30, 1.2);
  sideTitle(ctx, t, 'PRODUCTS.', '03 — PRODUCT LAUNCHES', 'Commercials · 3D product reveals', W - 130, 1, 5.0, 6.6, 168);
}

module.exports = { render, torus, slab, phoneScene, cardScene };
