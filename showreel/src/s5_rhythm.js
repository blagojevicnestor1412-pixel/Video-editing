// 00:25–00:33  RHYTHM & IMPACT — beat-cut montage + "PRECISION." "CREATIVITY." "IMPACT."
const L = require('./lib');
const { W, H, F, C, E, clamp, lerp, prog, spring, noise1, hash, rng, text, measureChars, glow, smear, layer, blit, TAU } = L;

// [start, end, sceneIndex, sourceLocalTime, variant]
const SHOTS = [
  [0.0, 0.25, 0, 1.78, 'push'], [0.25, 0.5, 3, 0.45, 'rot'], [0.5, 0.75, 2, 5.62, 'push'],
  [0.75, 1.0, 1, 4.6, 'slide'], [1.0, 1.25, 3, 3.7, 'push'], [1.25, 1.5, 2, 1.05, 'rot'],
  [3.0, 3.25, 3, 5.5, 'push'], [3.25, 3.5, 2, 0.8, 'slide'],
  [5.0, 5.25, 0, 0.66, 'push'], [5.25, 5.5, 1, 2.3, 'rot'],
  [7.0, 7.125, 3, 0.9, 'push'], [7.125, 7.25, 2, 5.9, 'push'], [7.25, 7.375, 1, 5.2, 'push'], [7.375, 7.5, 0, 2.2, 'push'],
];

function montage(ctx, t, sh) {
  const { renderScene } = require('./timeline');
  const [a, b, idx, src, v] = sh;
  const lt = t - a;
  const p = E.outExpo(prog(lt, 0, 0.22));
  ctx.save();
  ctx.translate(W / 2, H / 2);
  const s = 1.16 - 0.16 * p + lt * 0.08;
  ctx.scale(s, s);
  if (v === 'rot') ctx.rotate((1 - p) * 0.06 * (idx % 2 ? 1 : -1));
  if (v === 'slide') ctx.translate((1 - p) * 140, 0);
  ctx.translate(-W / 2, -H / 2);
  renderScene(ctx, idx, src + lt);
  ctx.restore();
  const fl = 1 - prog(lt, 0, 0.08);
  if (fl > 0) { ctx.fillStyle = `rgba(255,248,235,${0.28 * fl})`; ctx.fillRect(0, 0, W, H); }
}

// ---------------- PRECISION ----------------
function precision(ctx, lt) {
  L.bg(ctx, '#060606');
  const z = 1 + lt * 0.03;
  ctx.save(); ctx.translate(W / 2, H / 2); ctx.scale(z, z); ctx.translate(-W / 2, -H / 2);
  const g = E.outExpo(prog(lt, 0, 0.35));
  // construction grid
  ctx.save(); ctx.strokeStyle = 'rgba(255,255,255,0.06)'; ctx.lineWidth = 1;
  for (let k = 1; k < 12; k++) { const x = k * W / 12; ctx.beginPath(); ctx.moveTo(x, H / 2 - H / 2 * g); ctx.lineTo(x, H / 2 + H / 2 * g); ctx.stroke(); }
  for (let k = 1; k < 8; k++) { const y = k * H / 8; ctx.beginPath(); ctx.moveTo(W / 2 - W / 2 * g, y); ctx.lineTo(W / 2 + W / 2 * g, y); ctx.stroke(); }
  ctx.restore();
  const font = F('Semi', 176), track = 8;
  const m = measureChars(ctx, 'PRECISION.', font, track);
  const ox = W / 2 - m.width / 2, base = 600, top = base - 128;
  // crosshair lines converging to the word box
  ctx.save(); ctx.strokeStyle = C.silver; ctx.lineWidth = 1; ctx.globalAlpha = 0.5;
  const c1 = E.outExpo(prog(lt, 0.02, 0.3));
  [[ox - 30, 0, ox - 30, H], [ox + m.width + 30, H, ox + m.width + 30, 0], [0, top - 30, W, top - 30], [W, base + 30, 0, base + 30]].forEach(([x0, y0, x1, y1]) => {
    ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(lerp(x0, x1, c1), lerp(y0, y1, c1)); ctx.stroke();
  });
  ctx.restore();
  let right = ox;
  m.chars.forEach((c, i) => {
    const t0 = 0.14 + i * 0.05, d = lt - t0;
    if (d < 0) return;
    const bx = ox + c.x - 4, bw = c.w + 8;
    const bs = lerp(1.5, 1, E.outExpo(clamp(d / 0.1)));
    ctx.save(); ctx.strokeStyle = i === m.chars.length - 1 ? C.gold : 'rgba(185,189,196,0.55)'; ctx.lineWidth = 1;
    ctx.translate(bx + bw / 2, (top + base) / 2 + 8); ctx.scale(bs, bs);
    ctx.strokeRect(-bw / 2, -(base - top) / 2 - 12, bw, base - top + 24); ctx.restore();
    // corner nodes
    ctx.fillStyle = C.silver; [[bx, top - 4], [bx + bw, top - 4], [bx, base + 20], [bx + bw, base + 20]].forEach(([x, y]) => ctx.fillRect(x - 2, y - 2, 4, 4));
    const snap = E.outBack(clamp((d - 0.04) / 0.12), 3);
    if (d > 0.04) {
      ctx.save(); ctx.font = font; ctx.fillStyle = c.ch === '.' ? C.gold : C.white;
      ctx.fillText(c.ch, ox + c.x, base - 14 * (1 - snap)); ctx.restore();
    }
    right = ox + c.x + c.w;
  });
  // width dimension line
  const da = clamp(prog(lt, 0.14, 0.25));
  if (da > 0) {
    ctx.save(); ctx.globalAlpha = da; ctx.strokeStyle = C.goldHi; ctx.fillStyle = C.goldHi; ctx.lineWidth = 1.5;
    const y = top - 80;
    ctx.beginPath(); ctx.moveTo(ox, y); ctx.lineTo(right, y); ctx.stroke();
    [[ox, 1], [right, -1]].forEach(([x, dir]) => { ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + 10 * dir, y - 6); ctx.lineTo(x + 10 * dir, y + 6); ctx.fill(); ctx.fillRect(x - 0.75, y - 14, 1.5, 28); });
    ctx.font = F('MonoMed', 17); ctx.textAlign = 'center';
    ctx.fillText(`W ${Math.round((right - ox) * 2)} PX`, (ox + right) / 2, y - 18);
    // height
    const hx = ox - 90;
    ctx.beginPath(); ctx.moveTo(hx, top - 12); ctx.lineTo(hx, base + 20); ctx.stroke();
    ctx.save(); ctx.translate(hx - 18, (top + base) / 2); ctx.rotate(-Math.PI / 2); ctx.fillText('H 264 PX', 0, 0); ctx.restore();
    ctx.restore();
  }
  // coordinates + ruler
  ctx.save(); ctx.font = F('MonoMed', 16); ctx.fillStyle = C.silver; ctx.globalAlpha = 0.85;
  const jit = 1 - prog(lt, 0.2, 0.8);
  const X = 1920 + noise1(lt * 30) * 220 * jit, Y = 1080 + noise1(lt * 30 + 9) * 140 * jit;
  ctx.fillText(`X ${X.toFixed(2).padStart(7, '0')}   Y ${Y.toFixed(2).padStart(7, '0')}`, 120, 130);
  ctx.textAlign = 'right'; ctx.fillText('SNAP · 0.5 PX   ALIGN · CENTER', W - 120, 130);
  ctx.textAlign = 'left';
  const ry = 860, rp = E.outExpo(prog(lt, 0.05, 0.5));
  ctx.strokeStyle = 'rgba(185,189,196,0.6)'; ctx.lineWidth = 1;
  for (let x = 240; x <= 240 + 1440 * rp; x += 12) { const big = ((x - 240) / 12) % 10 === 0; ctx.beginPath(); ctx.moveTo(x, ry); ctx.lineTo(x, ry + (big ? 22 : 10)); ctx.stroke(); }
  const mk = lerp(240, 1680, E.inOutCubic(prog(lt, 0.2, 1.2)));
  ctx.fillStyle = C.gold; ctx.beginPath(); ctx.moveTo(mk, ry - 4); ctx.lineTo(mk - 7, ry - 16); ctx.lineTo(mk + 7, ry - 16); ctx.fill();
  ctx.restore();
  // gold underline snap
  const ul = E.outExpo(prog(lt, 0.7, 0.95));
  ctx.fillStyle = C.gold; ctx.fillRect(ox, base + 52, m.width * ul, 3);
  ctx.restore();
}

// ---------------- CREATIVITY ----------------
function creativity(ctx, lt) {
  L.bg(ctx, C.white);
  L.radial(ctx, W / 2, H / 2, 1100, [[0, 'rgba(255,255,255,0.5)'], [1, 'rgba(180,170,150,0.25)']]);
  const z = 1.02 + lt * 0.03;
  ctx.save(); ctx.translate(W / 2, H / 2); ctx.scale(z, z); ctx.translate(-W / 2, -H / 2);
  // burst shapes
  const r = rng(77);
  for (let i = 0; i < 22; i++) {
    const ang = r() * TAU, dist = 380 + r() * 560, t0 = 0.04 + r() * 0.25, kind = Math.floor(r() * 6), size = 18 + r() * 44, spin = (r() - 0.5) * 6;
    const d = lt - t0; if (d <= 0) continue;
    const p = E.outExpo(clamp(d / 0.7));
    const x = W / 2 + Math.cos(ang) * dist * p * 1.25 + noise1(lt + i) * 10, y = 540 + Math.sin(ang) * dist * p * 0.7;
    const s = spring(d, 2.2, 0.4) * size;
    ctx.save(); ctx.translate(x, y); ctx.rotate(spin * p + lt * spin * 0.2);
    const gold = i % 3 === 0;
    ctx.fillStyle = gold ? C.gold : C.black; ctx.strokeStyle = gold ? C.gold : C.black; ctx.lineWidth = 5; ctx.lineCap = 'round';
    if (kind === 0) { ctx.beginPath(); ctx.arc(0, 0, s * 0.6, 0, TAU); ctx.fill(); }
    else if (kind === 1) { ctx.beginPath(); ctx.arc(0, 0, s * 0.7, 0, TAU); ctx.stroke(); }
    else if (kind === 2) { ctx.beginPath(); ctx.arc(0, 0, s * 0.7, 0, Math.PI); ctx.fill(); }
    else if (kind === 3) { ctx.beginPath(); for (let k = 0; k <= 20; k++) { const xx = (k / 20 - 0.5) * s * 2.2; const yy = Math.sin(k / 20 * TAU * 1.5) * s * 0.3; k ? ctx.lineTo(xx, yy) : ctx.moveTo(xx, yy); } ctx.stroke(); }
    else if (kind === 4) { ctx.beginPath(); for (let k = 0; k < 3; k++) { const a = -Math.PI / 2 + k * TAU / 3; ctx.lineTo(Math.cos(a) * s * 0.75, Math.sin(a) * s * 0.75); } ctx.closePath(); ctx.stroke(); }
    else { ctx.fillRect(-s * 0.6, -3, s * 1.2, 6); ctx.fillRect(-3, -s * 0.6, 6, s * 1.2); }
    ctx.restore();
  }
  // squiggle
  const sq = E.inOutCubic(prog(lt, 0.35, 0.9));
  if (sq > 0) {
    ctx.save(); ctx.strokeStyle = C.gold; ctx.lineWidth = 8; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    ctx.beginPath();
    for (let k = 0; k <= 160 * sq; k++) { const u = k / 160; const x = lerp(560, 1360, u), y = 700 + Math.sin(u * TAU * 3 + lt * 4) * 16; k ? ctx.lineTo(x, y) : ctx.moveTo(x, y); }
    ctx.stroke(); ctx.restore();
  }
  const font = F('XBold', 188);
  const word = 'CREATIVITY.';
  const m = measureChars(ctx, word, font, -2);
  const ox = W / 2 - m.width / 2, base = 610;
  m.chars.forEach((c, i) => {
    const d = lt - i * 0.035; if (d <= 0) return;
    const s = Math.min(spring(d, 2.4, 0.5), 1.12);
    const rotA = (hash(i * 3.1) - 0.5) * 1.4 * (1 - clamp(s));
    const bob = Math.sin(lt * 7 + i * 0.8) * 7 * clamp(d * 3);
    ctx.save(); ctx.translate(ox + c.x + c.w / 2, base - 65 + bob); ctx.rotate(rotA); ctx.scale(s, s);
    ctx.font = font; ctx.fillStyle = (c.ch === '.' || i === 4) ? L.goldGrad(ctx, -c.w / 2, -150, c.w / 2, 0) : C.black;
    ctx.fillText(c.ch, -c.w / 2, 65);
    ctx.restore();
  });
  ctx.restore();
}

// ---------------- IMPACT ----------------
function impact(ctx, lt) {
  L.bg(ctx, '#040404');
  const amp = 34 * Math.exp(-lt * 6);
  const sx = noise1(lt * 45) * amp, sy = noise1(lt * 45 + 30) * amp;
  const glowA = Math.exp(-lt * 3);
  L.radial(ctx, W / 2, H / 2, 1200, [[0, `rgba(150,110,50,${0.5 * glowA + 0.12})`], [1, 'rgba(0,0,0,0)']]);
  // shockwaves
  [[0, C.white, 1], [0.07, C.goldHi, 0.8], [0.16, C.silver, 0.5]].forEach(([d0, col, a]) => {
    const d = lt - d0; if (d < 0 || d > 0.7) return;
    const p = E.outCubic(d / 0.7);
    ctx.save(); ctx.strokeStyle = col; ctx.globalAlpha = a * (1 - p); ctx.lineWidth = lerp(34, 1, p);
    ctx.beginPath(); ctx.ellipse(W / 2 + sx, H / 2 + sy, 60 + 1500 * p, (60 + 1500 * p) * 0.55, 0, 0, TAU); ctx.stroke(); ctx.restore();
  });
  // debris streaks
  const r = rng(13);
  ctx.save(); ctx.lineCap = 'round';
  for (let i = 0; i < 90; i++) {
    const ang = r() * TAU, sp = 600 + r() * 1600, dd = Math.min(lt, 1.2);
    const dist = sp * (1 - Math.exp(-dd * 3)) / 3 * 3.2;
    const vel = sp * Math.exp(-dd * 3);
    const x = W / 2 + Math.cos(ang) * (80 + dist), y = H / 2 + Math.sin(ang) * (40 + dist) * 0.7;
    const len = vel * 0.045;
    ctx.strokeStyle = i % 3 ? `rgba(235,207,142,${0.9 * Math.exp(-lt * 2.2)})` : `rgba(240,240,240,${0.8 * Math.exp(-lt * 2.2)})`;
    ctx.lineWidth = 1 + r() * 3;
    ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x - Math.cos(ang) * len, y - Math.sin(ang) * len * 0.7); ctx.stroke();
  }
  ctx.restore();
  // text
  const T = layer('impactTxt');
  const g = T.x;
  const font = F('Black', 330);
  const slam = E.outQuart(prog(lt, 0, 0.13));
  const s = 1.7 - 0.7 * slam + lt * 0.025;
  g.save(); g.translate(W / 2 + sx, H / 2 + sy); g.scale(s, s); g.translate(-W / 2, -H / 2);
  const m = measureChars(g, 'IMPACT.', font, -8);
  const ox = W / 2 - m.width / 2, base = H / 2 + 118;
  text(g, 'IMPACT.', W / 2, base, font, { track: -8, fill: C.white, per: (i, c, cx) => { g.translate(cx, base); if (c.ch === '.') g.fillStyle = C.gold; } });
  // gold fill sweep
  const gs = E.inOutCubic(prog(lt, 0.5, 0.95));
  if (gs > 0) {
    g.save(); g.beginPath(); g.rect(ox - 20, 0, (m.width + 40) * gs, H); g.clip();
    text(g, 'IMPACT.', W / 2, base, font, { track: -8, fill: L.goldGrad(g, ox, base - 250, ox + m.width * 0.35, base + 30, 0.6) });
    g.restore();
  }
  g.restore();
  const ex = E.inExpo(prog(lt, 1.12, 1.45));
  if (lt < 0.13) {
    const v = (1 - slam) * 60;
    for (let i = 0; i < 4; i++) { ctx.save(); ctx.globalAlpha = 1 / (i + 1); const k = 1 + i * 0.02 * v / 20; ctx.translate(W / 2, H / 2); ctx.scale(k, k); ctx.translate(-W / 2, -H / 2); ctx.drawImage(T.c, 0, 0, W, H); ctx.restore(); }
  } else if (ex <= 0) blit(ctx, T);
  else {
    const strips = 7, sh = H / strips;
    for (let k = 0; k < strips; k++) {
      const dir = k % 2 ? 1 : -1, off = dir * W * 1.3 * ex * (0.8 + 0.2 * hash(k));
      ctx.save(); ctx.beginPath(); ctx.rect(0, k * sh, W, sh + 0.5); ctx.clip();
      const n = 5;
      for (let i = 0; i < n; i++) { ctx.globalAlpha = 1 / (i + 1); ctx.drawImage(T.c, 0, 0, T.c.width, T.c.height, off - dir * i * 30 * ex, 0, W, H); }
      ctx.restore();
    }
  }
  const fl = Math.exp(-lt * 14);
  ctx.fillStyle = `rgba(255,250,240,${0.9 * fl})`; ctx.fillRect(0, 0, W, H);
}

function render(ctx, t) {
  const sh = SHOTS.find(s => t >= s[0] && t < s[1]);
  if (sh) return montage(ctx, t, sh);
  if (t >= 1.5 && t < 3.0) return precision(ctx, t - 1.5);
  if (t >= 3.5 && t < 5.0) return creativity(ctx, t - 3.5);
  if (t >= 5.5 && t < 7.0) return impact(ctx, t - 5.5);
  // 7.5–8.0: dramatic pause
  L.bg(ctx, '#000');
  const lt = t - 7.5;
  const a = Math.sin(Math.PI * clamp(prog(lt, 0.05, 0.45)));
  if (a > 0) {
    glow(ctx, g => { g.fillStyle = C.goldHi; g.beginPath(); g.arc(W / 2, H / 2, 10, 0, TAU); g.fill(); }, 30, a);
    ctx.fillStyle = C.goldHi; ctx.globalAlpha = a; ctx.beginPath(); ctx.arc(W / 2, H / 2, 6, 0, TAU); ctx.fill(); ctx.globalAlpha = 1;
  }
}

module.exports = { render };
