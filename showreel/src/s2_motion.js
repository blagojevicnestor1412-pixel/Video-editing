// 00:03–00:10  MOTION GRAPHICS — "DESIGN IN MOTION." + animated infographics / UI
const L = require('./lib');
const { W, H, F, C, E, clamp, lerp, prog, kf, spring, noise1, text, measureChars, glow, smear, rrect, TAU } = L;

// ---------------- shapes intro ----------------
function shapes(ctx, t) {
  // gold circle condensing from full frame (match-cut from the hook's period)
  const r = lerp(1300, 90, E.outExpo(prog(t, 0, 0.5))) * (t > 0.3 ? 1 + 0.16 * Math.sin((t - 0.3) * 16) * Math.exp(-(t - 0.3) * 5) : 1);
  const scatter = E.inBack(prog(t, 1.05, 1.45), 2.2);
  const decor = prog(t, 1.45, 1.6);
  const cx = W / 2, cy = H / 2;
  // orbit ring
  const orb = E.outExpo(prog(t, 0.55, 1.15)) * (1 - scatter);
  if (orb > 0) {
    ctx.save(); ctx.strokeStyle = C.silver; ctx.globalAlpha = 0.45 * orb; ctx.lineWidth = 1.5;
    ctx.setLineDash([3, 9]); ctx.lineDashOffset = -t * 40;
    ctx.beginPath(); ctx.arc(cx, cy, 250 + 40 * scatter, -Math.PI / 2 + t * 0.6, -Math.PI / 2 + t * 0.6 + TAU * orb); ctx.stroke();
    ctx.setLineDash([]);
    ctx.globalAlpha = 0.25 * orb;
    ctx.beginPath(); ctx.arc(cx, cy, 400, 0, TAU * orb); ctx.stroke();
    ctx.restore();
  }
  const sp = spring(t - 0.5, 1.8, 0.42);
  const out = [[-1, -1], [-1, 1], [1, 1]];
  const items = [
    { kind: 'sq', tx: -390, rot: sp * Math.PI / 2 + t * 0.4, lab: '01 / FORM' },
    { kind: 'tri', tx: 390, rot: -sp * Math.PI * 2 / 3 - t * 0.3, lab: '03 / MOTION' },
  ];
  // connectors
  if (t > 0.5 && scatter < 1) {
    ctx.save(); ctx.strokeStyle = C.mid; ctx.lineWidth = 1.5; ctx.globalAlpha = clamp(sp) * (1 - scatter);
    ctx.beginPath(); ctx.moveTo(cx - 390 * sp, cy); ctx.lineTo(cx + 390 * sp, cy); ctx.stroke();
    [-390, -195, 195, 390].forEach(o => { ctx.fillStyle = C.silver; ctx.fillRect(cx + o * sp - 3, cy - 3, 6, 6); });
    ctx.restore();
  }
  items.forEach((it, i) => {
    if (t < 0.5) return;
    const [ox, oy] = out[i * 2];
    const x = cx + it.tx * sp + ox * 1300 * scatter, y = cy + oy * 700 * scatter;
    ctx.save(); ctx.translate(x, y); ctx.rotate(it.rot);
    const s = 75 * clamp(sp * 1.2, 0, 1.3);
    ctx.globalAlpha = 1 - scatter * 0.5;
    if (it.kind === 'sq') { ctx.strokeStyle = C.silverHi; ctx.lineWidth = 3; ctx.strokeRect(-s, -s, 2 * s, 2 * s); ctx.fillStyle = 'rgba(185,189,196,0.08)'; ctx.fillRect(-s, -s, 2 * s, 2 * s); }
    else { ctx.fillStyle = C.white; ctx.beginPath(); for (let k = 0; k < 3; k++) { const a = -Math.PI / 2 + k * TAU / 3; ctx.lineTo(Math.cos(a) * s * 1.2, Math.sin(a) * s * 1.2); } ctx.closePath(); ctx.fill(); }
    ctx.restore();
    ctx.save(); ctx.font = F('Mono', 15); ctx.fillStyle = C.silver; ctx.textAlign = 'center';
    ctx.globalAlpha = E.outCubic(prog(t, 0.8, 1.0)) * (1 - scatter);
    ctx.fillText(it.lab, x, y + 150); ctx.restore();
  });
  // main circle (shrinks + scatters to the top-right corner as decor)
  const ccx = cx + 760 * scatter, ccy = cy - 380 * scatter, cr = r * (1 - 0.55 * scatter);
  ctx.save();
  ctx.fillStyle = L.goldGrad(ctx, ccx - cr, ccy - cr, ccx + cr, ccy + cr);
  ctx.beginPath(); ctx.arc(ccx, ccy, cr, 0, TAU); ctx.fill();
  ctx.restore();
  if (t > 0.6) { ctx.save(); ctx.font = F('Mono', 15); ctx.fillStyle = C.silver; ctx.textAlign = 'center'; ctx.globalAlpha = E.outCubic(prog(t, 0.8, 1.0)) * (1 - scatter); ctx.fillText('02 / RHYTHM', ccx, ccy + 150); ctx.restore(); }
  return decor;
}

// floating decor shapes during the type section
function decor(ctx, t, a) {
  if (a <= 0) return;
  ctx.save(); ctx.globalAlpha = a;
  const fl = (k) => noise1(t * 0.6 + k * 10) * 10;
  ctx.fillStyle = L.goldGrad(ctx, 1640, 80, 1800, 240);
  ctx.beginPath(); ctx.arc(1720, 160 + fl(1), 40, 0, TAU); ctx.fill();
  ctx.save(); ctx.translate(200, 900 + fl(2)); ctx.rotate(t * 0.5); ctx.strokeStyle = C.silver; ctx.lineWidth = 2; ctx.strokeRect(-34, -34, 68, 68); ctx.restore();
  ctx.save(); ctx.translate(1700, 920 + fl(3)); ctx.rotate(-t * 0.4); ctx.fillStyle = C.white; ctx.globalAlpha *= 0.85;
  ctx.beginPath(); for (let k = 0; k < 3; k++) { const an = -Math.PI / 2 + k * TAU / 3; ctx.lineTo(Math.cos(an) * 36, Math.sin(an) * 36); } ctx.closePath(); ctx.fill(); ctx.restore();
  ctx.restore();
}

// ---------------- kinetic type ----------------
function typeBlock(ctx, t) {
  const f1 = F('XBold', 250), fS = F('Serif', 200), f2 = F('XBold', 250);
  const m1 = measureChars(ctx, 'DESIGN', f1, -4);
  const mIn = measureChars(ctx, 'in', fS, 0);
  const m2 = measureChars(ctx, 'MOTION.', f2, -4);
  const gap = 40;
  const w2 = mIn.width + gap + m2.width;
  const b1 = 500, b2 = 760;
  const ox1 = W / 2 - m1.width / 2, ox2 = W / 2 - w2 / 2;

  // DESIGN — gold block wipe reveal
  const lead = lerp(ox1 - 60, ox1 + m1.width + 60, E.inOutQuart(prog(t, 1.25, 1.67)));
  const trail = lerp(ox1 - 60, ox1 + m1.width + 60, E.inOutQuart(prog(t, 1.37, 1.85)));
  if (t > 1.25) {
    ctx.save(); ctx.beginPath(); ctx.rect(0, 0, trail, H); ctx.clip();
    text(ctx, 'DESIGN', ox1, b1, f1, { track: -4, align: 0, fill: C.white });
    ctx.restore();
    if (lead > trail + 0.5) { ctx.fillStyle = C.gold; ctx.fillRect(trail, b1 - 190, lead - trail, 215); }
  }
  // "in" — serif accent rising from a mask
  const pin = E.glide(prog(t, 1.72, 2.15));
  if (pin > 0) {
    ctx.save(); ctx.beginPath(); ctx.rect(ox2 - 20, b2 - 220, mIn.width + 40, 260); ctx.clip();
    text(ctx, 'in', ox2, b2 + 160 * (1 - pin), fS, { align: 0, fill: L.goldGrad(ctx, ox2, b2 - 150, ox2 + mIn.width, b2) });
    ctx.restore();
  }
  // MOTION. — echo trails converging
  const mx = ox2 + mIn.width + gap;
  const conv = E.outExpo(prog(t, 1.85, 2.5));
  const echoA = prog(t, 1.85, 1.98) * (1 - prog(t, 2.4, 2.65));
  const off = 260 * (1 - conv);
  if (t > 1.85) {
    for (let k = 4; k >= 1; k--) {
      ctx.save(); ctx.globalAlpha *= echoA * (0.55 - k * 0.1);
      text(ctx, 'MOTION.', mx + off * k * 0.6 + k * 14 * (1 - prog(t, 2.4, 2.65)), b2, f2, { track: -4, align: 0, fill: null, stroke: C.silver, lw: 1.5 });
      ctx.restore();
    }
    const v = 260 * (E.outExpo(prog(t + 1 / 30, 1.85, 2.5)) - conv);
    ctx.save(); ctx.globalAlpha *= clamp(prog(t, 1.85, 2.03));
    smear(ctx, -v * 2.5, 0, g => text(g, 'MOTION.', mx + off * 0.2, b2, f2, {
      track: -4, align: 0, fill: C.white,
      per: (i, c, cx) => { g.translate(cx, b2); if (c.ch === '.') g.fillStyle = C.gold; },
    }), 8);
    ctx.restore();
  }
  return { ox1, ox2, b1, b2, w: Math.max(m1.width, w2) };
}

// ---------------- dashboard ----------------
function card(ctx, x, y, w, h) {
  ctx.save();
  ctx.shadowColor = 'rgba(0,0,0,0.65)'; ctx.shadowBlur = 50; ctx.shadowOffsetY = 24;
  rrect(ctx, x, y, w, h, 20); ctx.fillStyle = '#121214'; ctx.fill();
  ctx.restore();
  ctx.save();
  rrect(ctx, x, y, w, h, 20); ctx.clip();
  const g = ctx.createLinearGradient(x, y, x, y + h);
  g.addColorStop(0, 'rgba(255,255,255,0.06)'); g.addColorStop(0.4, 'rgba(255,255,255,0.0)');
  ctx.fillStyle = g; ctx.fillRect(x, y, w, h);
  ctx.restore();
  ctx.save(); rrect(ctx, x + 0.5, y + 0.5, w - 1, h - 1, 20); ctx.strokeStyle = 'rgba(255,255,255,0.09)'; ctx.lineWidth = 1; ctx.stroke(); ctx.restore();
}
function label(ctx, s, x, y, col = C.silver, size = 14, a = 1) {
  ctx.save(); ctx.font = F('MonoMed', size); ctx.fillStyle = col; ctx.globalAlpha *= a; ctx.textBaseline = 'middle'; ctx.fillText(s, x, y); ctx.restore();
}
const DATA = [0.18, 0.22, 0.2, 0.31, 0.29, 0.42, 0.38, 0.52, 0.61, 0.58, 0.76, 0.92];
function curveY(u) { // smooth interpolation over DATA (u 0..1)
  const f = u * (DATA.length - 1), i = Math.min(DATA.length - 2, Math.floor(f)), k = f - i;
  const s = k * k * (3 - 2 * k);
  return lerp(DATA[i], DATA[i + 1], s);
}
function lineChart(ctx, t, x, y, w, h) {
  card(ctx, x, y, w, h);
  label(ctx, 'ENGAGEMENT  ·  LAST 12 MONTHS', x + 32, y + 40);
  const cnt = Math.round(248 * E.outExpo(prog(t, 3.3, 4.5)));
  ctx.save(); ctx.font = F('XBold', 88); ctx.fillStyle = C.white; ctx.fillText(`+${cnt}%`, x + 28, y + 140); ctx.restore();
  // pill
  const pa = E.outBack(prog(t, 4.2, 4.5));
  ctx.save(); ctx.translate(x + 380, y + 108); ctx.scale(pa, pa);
  rrect(ctx, 0, -20, 128, 40, 20); ctx.fillStyle = 'rgba(200,162,90,0.16)'; ctx.fill();
  ctx.font = F('MonoBold', 16); ctx.fillStyle = C.goldHi; ctx.textBaseline = 'middle'; ctx.fillText('▲ 34.2%', 16, 1); ctx.restore();
  // chart
  const cx0 = x + 40, cx1 = x + w - 40, cy0 = y + 200, cy1 = y + h - 60;
  ctx.save(); ctx.strokeStyle = 'rgba(255,255,255,0.07)'; ctx.setLineDash([4, 8]); ctx.lineWidth = 1;
  for (let k = 0; k <= 4; k++) { const yy = lerp(cy0, cy1, k / 4); ctx.beginPath(); ctx.moveTo(cx0, yy); ctx.lineTo(cx1, yy); ctx.stroke(); }
  ctx.restore();
  const months = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];
  months.forEach((m, i) => label(ctx, m, lerp(cx0, cx1, i / 11) - 12, cy1 + 30, C.mid, 12, clamp(prog(t, 3.2 + i * 0.03, 3.5 + i * 0.03))));
  const d = E.inOutCubic(prog(t, 3.35, 4.7));
  if (d <= 0) return;
  const pt = u => [lerp(cx0, cx1, u), lerp(cy1, cy0, curveY(u))];
  const N = 120;
  ctx.save();
  ctx.beginPath(); ctx.moveTo(cx0, cy1);
  for (let k = 0; k <= N * d; k++) { const [px, py] = pt(k / N); ctx.lineTo(px, py); }
  const [hx, hy] = pt(d);
  ctx.lineTo(hx, hy); ctx.lineTo(hx, cy1); ctx.closePath();
  const ag = ctx.createLinearGradient(0, cy0, 0, cy1); ag.addColorStop(0, 'rgba(200,162,90,0.35)'); ag.addColorStop(1, 'rgba(200,162,90,0)');
  ctx.fillStyle = ag; ctx.fill();
  ctx.beginPath();
  for (let k = 0; k <= N * d; k++) { const [px, py] = pt(k / N); k ? ctx.lineTo(px, py) : ctx.moveTo(px, py); }
  ctx.lineTo(hx, hy);
  ctx.strokeStyle = C.goldHi; ctx.lineWidth = 4; ctx.lineJoin = 'round'; ctx.stroke();
  ctx.restore();
  // head + guide + tooltip
  ctx.save();
  ctx.strokeStyle = 'rgba(235,207,142,0.35)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(hx, hy); ctx.lineTo(hx, cy1); ctx.stroke();
  glow(ctx, g => { g.fillStyle = C.goldHi; g.beginPath(); g.arc(hx, hy, 14, 0, TAU); g.fill(); }, 20, 1);
  ctx.fillStyle = C.white; ctx.beginPath(); ctx.arc(hx, hy, 7, 0, TAU); ctx.fill();
  const tipA = clamp(prog(t, 3.5, 3.7)) * (1 - prog(t, 4.9, 5.1) * 0);
  ctx.globalAlpha = tipA;
  const tx = Math.min(hx + 18, cx1 - 150), ty = hy - 70;
  rrect(ctx, tx, ty, 140, 48, 10); ctx.fillStyle = C.white; ctx.fill();
  ctx.font = F('MonoBold', 15); ctx.fillStyle = C.black; ctx.textBaseline = 'middle';
  ctx.fillText(`${(curveY(d) * 1340).toFixed(0)}K VIEWS`, tx + 14, ty + 25);
  ctx.restore();
}
function donut(ctx, t, x, y, w, h) {
  card(ctx, x, y, w, h);
  label(ctx, 'RETENTION', x + 28, y + 36);
  const cx = x + w / 2, cy = y + h / 2 + 18, R = 88;
  const p = 0.87 * E.outExpo(prog(t, 3.45, 4.6));
  ctx.save(); ctx.lineCap = 'round'; ctx.lineWidth = 16;
  ctx.strokeStyle = '#26272b'; ctx.beginPath(); ctx.arc(cx, cy, R, 0, TAU); ctx.stroke();
  if (p > 0.001) {
    const g = ctx.createLinearGradient(cx - R, cy - R, cx + R, cy + R); g.addColorStop(0, C.goldLo); g.addColorStop(1, C.goldHi);
    ctx.strokeStyle = g; ctx.beginPath(); ctx.arc(cx, cy, R, -Math.PI / 2, -Math.PI / 2 + TAU * p); ctx.stroke();
  }
  // tick ring
  ctx.strokeStyle = 'rgba(255,255,255,0.12)'; ctx.lineWidth = 1.5;
  for (let k = 0; k < 60; k++) { const a = k / 60 * TAU, r0 = R + 18, r1 = R + (k % 5 ? 22 : 28); ctx.beginPath(); ctx.moveTo(cx + Math.cos(a) * r0, cy + Math.sin(a) * r0); ctx.lineTo(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1); ctx.stroke(); }
  ctx.font = F('Bold', 52); ctx.fillStyle = C.white; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillText(`${Math.round(p * 100)}%`, cx, cy + 2);
  ctx.restore();
}
function bars(ctx, t, x, y, w, h) {
  card(ctx, x, y, w, h);
  label(ctx, 'REACH', x + 28, y + 36);
  ctx.save(); ctx.font = F('Bold', 40); ctx.fillStyle = C.white; ctx.textAlign = 'right';
  ctx.fillText(`${(1.2 * E.outExpo(prog(t, 3.6, 4.6))).toFixed(1)}M`, x + w - 28, y + 50); ctx.restore();
  const vals = [0.35, 0.5, 0.42, 0.66, 0.58, 0.8, 1.0];
  const bw = 26, gapb = (w - 56 - bw * vals.length) / (vals.length - 1);
  const by = y + h - 36, bh = h - 120;
  vals.forEach((v, i) => {
    const p = E.outBack(prog(t, 3.6 + i * 0.07, 4.1 + i * 0.07), 2.4);
    const hh = bh * v * p;
    const bx = x + 28 + i * (bw + gapb);
    ctx.save(); rrect(ctx, bx, by - hh, bw, Math.max(hh, 0.1), 6);
    ctx.fillStyle = i === vals.length - 1 ? L.goldGrad(ctx, bx, by - hh, bx + bw, by) : (i % 2 ? '#4a4c52' : '#34363b');
    ctx.fill(); ctx.restore();
  });
}
function controls(ctx, t, x, y, w, h, cursor) {
  card(ctx, x, y, w, h);
  const cols = [x + 32, x + 262, x + 492];
  const names = ['MOTION BLUR', 'COLOR GRADE', 'SOUND FX'];
  const times = [4.3, 4.5, 4.7];
  cols.forEach((cx, i) => {
    label(ctx, names[i], cx, y + 40, C.silver, 13);
    const on = E.outBack(prog(t, times[i], times[i] + 0.25), 2);
    ctx.save(); rrect(ctx, cx, y + 62, 64, 32, 16);
    ctx.fillStyle = on > 0.5 ? C.gold : '#2a2b2f'; ctx.globalAlpha = 1; ctx.fill();
    ctx.fillStyle = C.white; ctx.beginPath(); ctx.arc(cx + 16 + 32 * on, y + 78, 12, 0, TAU); ctx.fill(); ctx.restore();
    label(ctx, on > 0.5 ? 'ON' : 'OFF', cx + 78, y + 79, on > 0.5 ? C.goldHi : C.mid, 13);
  });
  // slider
  label(ctx, 'INTENSITY', x + 32, y + 136, C.silver, 13);
  const sv = lerp(0.18, 0.86, E.inOutCubic(prog(t, 4.95, 5.3)));
  const sx0 = x + 32, sx1 = x + 440, syy = y + 172;
  ctx.save(); ctx.fillStyle = '#2a2b2f'; rrect(ctx, sx0, syy - 3, sx1 - sx0, 6, 3); ctx.fill();
  ctx.fillStyle = C.gold; rrect(ctx, sx0, syy - 3, (sx1 - sx0) * sv, 6, 3); ctx.fill();
  ctx.fillStyle = C.white; ctx.beginPath(); ctx.arc(sx0 + (sx1 - sx0) * sv, syy, 13, 0, TAU); ctx.fill(); ctx.restore();
  label(ctx, `${Math.round(sv * 100)}`, sx1 + 20, syy, C.white, 15);
  // render button
  const bx = x + w - 210, byy = y + 128, bw = 176, bh = 64;
  const press = 1 - 0.06 * Math.sin(Math.PI * prog(t, 5.4, 5.55));
  const pr = E.inOutCubic(prog(t, 5.5, 6.0));
  ctx.save(); ctx.translate(bx + bw / 2, byy + bh / 2); ctx.scale(press, press); ctx.translate(-bw / 2, -bh / 2);
  rrect(ctx, 0, 0, bw, bh, 32); ctx.fillStyle = '#e9e5de'; ctx.fill();
  ctx.save(); rrect(ctx, 0, 0, bw, bh, 32); ctx.clip(); ctx.fillStyle = C.gold; ctx.fillRect(0, 0, bw * pr, bh); ctx.restore();
  ctx.font = F('Bold', 20); ctx.fillStyle = C.black; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillText(pr >= 1 ? 'EXPORTED ✓' : pr > 0 ? `RENDERING ${Math.round(pr * 100)}%` : 'RENDER', bw / 2, bh / 2 + 1);
  ctx.restore();
}
function cursorAt(t) {
  const P = [[4.05, 1520, 1000], [4.28, 1305, 745], [4.48, 1535, 745], [4.68, 1765, 745], [4.9, 1213, 829], [5.3, 1490, 829], [5.4, 1775, 822], [6.2, 1790, 860]];
  if (t < P[0][0]) return null;
  let x = P[P.length - 1][1], y = P[P.length - 1][2];
  for (let i = 1; i < P.length; i++) if (t <= P[i][0]) {
    const k = E.inOutCubic(prog(t, P[i - 1][0] + 0.02, P[i][0] - 0.03));
    x = lerp(P[i - 1][1], P[i][1], k); y = lerp(P[i - 1][2], P[i][2], k); break;
  }
  return [x, y];
}
function drawCursor(ctx, t, ox, oy) {
  const c = cursorAt(t); if (!c) return;
  const [x, y] = [c[0] + ox, c[1] + oy];
  const clicks = [4.3, 4.5, 4.7, 4.95, 5.4];
  clicks.forEach(ct => {
    const d = t - ct; if (d < 0 || d > 0.4) return;
    ctx.save(); ctx.strokeStyle = C.goldHi; ctx.globalAlpha = (1 - d / 0.4); ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(x, y, 8 + 50 * E.outCubic(d / 0.4), 0, TAU); ctx.stroke(); ctx.restore();
  });
  const press = clicks.some(ct => t >= ct && t < ct + 0.1) ? 0.86 : 1;
  ctx.save(); ctx.translate(x, y); ctx.scale(press * 1.3, press * 1.3);
  ctx.globalAlpha = clamp(prog(t, 4.05, 4.15)) * (1 - clamp(prog(t, 6.0, 6.25)));
  ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, 26); ctx.lineTo(7, 20); ctx.lineTo(12, 31); ctx.lineTo(17, 29); ctx.lineTo(12, 18); ctx.lineTo(21, 18); ctx.closePath();
  ctx.fillStyle = C.white; ctx.fill(); ctx.strokeStyle = C.black; ctx.lineWidth = 1.5; ctx.stroke();
  ctx.restore();
}

function dashboard(ctx, t, headerA) {
  const camX = lerp(50, -50, E.inOutSine(prog(t, 3.0, 6.4)));
  const zoom = lerp(1.05, 1.0, E.outCubic(prog(t, 3.0, 4.4)));
  const cards = [
    { f: lineChart, r: [120, 250, 940, 600], d: 1.0, t0: 3.0 },
    { f: donut, r: [1100, 250, 330, 320], d: 1.35, t0: 3.12 },
    { f: bars, r: [1460, 250, 340, 320], d: 1.55, t0: 3.22 },
    { f: controls, r: [1100, 610, 700, 240], d: 1.2, t0: 3.34 },
  ];
  ctx.save();
  ctx.translate(W / 2, H / 2); ctx.scale(zoom, zoom); ctx.translate(-W / 2, -H / 2);
  // top bar
  const ba = E.outExpo(prog(t, 3.0, 3.6)) * (1 - E.inCubic(prog(t, 6.0, 6.35)));
  ctx.save(); ctx.translate(camX * 0.8, 0);
  ctx.fillStyle = 'rgba(255,255,255,0.1)'; ctx.fillRect(120, 200, 1680 * ba, 1);
  ctx.globalAlpha = ba;
  label(ctx, 'LIVE', 1700, 160, C.silver, 14);
  ctx.fillStyle = C.gold; ctx.globalAlpha = ba * (Math.sin(t * 8) > 0 ? 1 : 0.3); ctx.beginPath(); ctx.arc(1684, 160, 5, 0, TAU); ctx.fill();
  ctx.globalAlpha = ba; label(ctx, 'v2.6  ·  DASHBOARD', 1440, 160, C.mid, 14);
  ctx.restore();
  cards.forEach((c, i) => {
    const e = E.glide(prog(t, c.t0, c.t0 + 0.6));
    const ex = E.inBack(prog(t, 5.95 + i * 0.06, 6.35 + i * 0.06), 2);
    if (e <= 0 || ex >= 1) return;
    const [x, y, w, h] = c.r;
    ctx.save();
    ctx.translate(camX * c.d, 50 * (1 - e) - 70 * ex);
    ctx.translate(x + w / 2, y + h / 2); const s = 1 - 0.08 * ex; ctx.scale(s, s); ctx.translate(-x - w / 2, -y - h / 2);
    ctx.globalAlpha = e * (1 - ex);
    ctx.beginPath(); ctx.rect(x - 80, y - 80, w + 160, (h + 160) * E.outExpo(prog(t, c.t0, c.t0 + 0.5))); ctx.clip();
    c.f(ctx, t, x, y, w, h);
    ctx.restore();
  });
  drawCursor(ctx, t, camX * 1.2, 0);
  ctx.restore();
}

function render(ctx, t) {
  L.bg(ctx, '#070708');
  const gridA = E.outCubic(prog(t, 0.25, 0.9)) * (1 - prog(t, 6.3, 6.6));
  const camX = lerp(50, -50, E.inOutSine(prog(t, 3.0, 6.4)));
  L.lineGrid(ctx, 120, '#ffffff', 0.035 * gridA, W / 2 + camX * 0.3, H / 2);
  L.dotGrid(ctx, 40, 2, '#ffffff', 0.06 * gridA, W / 2 + camX * 0.3, H / 2);
  L.radial(ctx, W / 2, H / 2, 1000, [[0, `rgba(90,72,40,${0.18 * gridA})`], [1, 'rgba(0,0,0,0)']]);

  // big slow ring
  ctx.save(); ctx.strokeStyle = C.silver; ctx.globalAlpha = 0.06 * gridA; ctx.lineWidth = 1; ctx.setLineDash([2, 14]);
  ctx.beginPath(); ctx.arc(W / 2 + camX * 0.5, H / 2, 620, t * 0.1, t * 0.1 + TAU); ctx.stroke(); ctx.restore();

  if (t < 1.6) shapes(ctx, t);
  decor(ctx, t, (t < 1.6 ? prog(t, 1.4, 1.6) : 1) * 0.5 * (1 - prog(t, 2.75, 3.1)));

  // type: full-size then compress into header
  if (t > 1.0) {
    const k = E.inOutQuint(prog(t, 2.72, 3.2));
    const s = lerp(1, 0.16, k);
    const exitA = 1 - E.inCubic(prog(t, 5.95, 6.3));
    const pivX = W / 2, pivY = 600;
    const tx = lerp(pivX, 120 + 1250 * 0.16 / 2, k), ty = lerp(pivY, 145, k);
    ctx.save(); ctx.globalAlpha = exitA;
    ctx.translate(tx, ty + lerp(0, -10, k)); const z = 1 + 0.03 * prog(t, 1.25, 2.72) * (1 - k);
    ctx.scale(s * z, s * z); ctx.translate(-pivX, -pivY);
    typeBlock(ctx, t);
    ctx.restore();
  }
  if (t > 2.9) dashboard(ctx, t);
}

module.exports = { render };
