// 00:10–00:17  VISUAL STORYTELLING — "EVERY FRAME HAS A PURPOSE."
// Letterboxed 2.39:1 procedural cinematography: landscape, light-streak speed ramp, grade split, eclipse.
const L = require('./lib');
const { W, H, F, C, E, clamp, lerp, prog, noise1, rng, text, glow, layer, blit, TAU } = L;

const BAR = (H - 803) / 2;

// ---------- landscape ----------
function ridge(x, i) {
  const f = 0.0016 * (1 + i * 0.6);
  return noise1(x * f + i * 17) * 0.6 + noise1(x * f * 2.3 + i * 5) * 0.28 + noise1(x * f * 6 + i * 3) * 0.12;
}
function landscape(ctx, t, o = {}) {
  const { camX = 0, zoom = 1, sunY = 600, warmth = 1 } = o;
  ctx.save();
  ctx.translate(W / 2, H / 2); ctx.scale(zoom, zoom); ctx.translate(-W / 2, -H / 2);
  const sky = ctx.createLinearGradient(0, 0, 0, 720);
  sky.addColorStop(0, '#06080c'); sky.addColorStop(0.38, '#17151a'); sky.addColorStop(0.62, '#5a3a22');
  sky.addColorStop(0.8, '#b97b3e'); sky.addColorStop(0.9, '#e9c07c'); sky.addColorStop(1, '#f4dca6');
  ctx.fillStyle = sky; ctx.fillRect(-200, -200, W + 400, H + 400);
  const sx = W / 2 + 140 + camX * 0.05;
  // sun + halo
  const halo = ctx.createRadialGradient(sx, sunY, 0, sx, sunY, 700);
  halo.addColorStop(0, `rgba(255,236,190,${0.75 * warmth})`); halo.addColorStop(0.15, `rgba(240,190,110,${0.35 * warmth})`); halo.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = halo; ctx.fillRect(-200, -200, W + 400, H + 400);
  ctx.fillStyle = '#fff3d6'; ctx.beginPath(); ctx.arc(sx, sunY, 42, 0, TAU); ctx.fill();
  // god rays
  ctx.save(); ctx.globalCompositeOperation = 'lighter';
  for (let k = 0; k < 9; k++) {
    const a = -Math.PI / 2 + (k - 4) * 0.22 + noise1(t * 0.2 + k) * 0.04;
    ctx.fillStyle = `rgba(255,210,140,${0.035 * warmth})`;
    ctx.beginPath(); ctx.moveTo(sx, sunY);
    ctx.lineTo(sx + Math.cos(a - 0.05) * 1600, sunY + Math.sin(a - 0.05) * 1600); ctx.lineTo(sx + Math.cos(a + 0.05) * 1600, sunY + Math.sin(a + 0.05) * 1600); ctx.fill();
  }
  ctx.restore();
  const cols = ['#7d5a3a', '#4d3727', '#2a1f19', '#16110e', '#070605'];
  for (let i = 0; i < 5; i++) {
    const base = 610 + i * 78, amp = 70 + i * 40, par = camX * (0.12 + i * 0.32);
    ctx.fillStyle = cols[i];
    ctx.beginPath(); ctx.moveTo(-220, H + 220);
    for (let x = -220; x <= W + 220; x += 10) ctx.lineTo(x, base - (ridge(x - par, i) * 0.5 + 0.5) * amp);
    ctx.lineTo(W + 220, H + 220); ctx.closePath(); ctx.fill();
    // fog band above the next layer
    if (i < 4) {
      const fy = base + 30;
      const fg = ctx.createLinearGradient(0, fy - 90, 0, fy + 60);
      fg.addColorStop(0, 'rgba(230,180,120,0)'); fg.addColorStop(0.6, `rgba(220,170,115,${0.16 - i * 0.03})`); fg.addColorStop(1, 'rgba(220,170,115,0)');
      ctx.fillStyle = fg; ctx.fillRect(-200, fy - 90, W + 400, 150);
    }
  }
  ctx.restore();
  L.dust(ctx, t, 70, 31, { col: '#ffe2b0', a: 0.5, size: 2.2, speed: 14, drift: [0.6, -0.3] });
}

// ---------- light-streak tunnel with speed ramp ----------
function speed(t) { // shot-local time 0..1.6
  if (t < 0.45) return 7;
  if (t < 0.6) return lerp(7, 0.35, E.inOutCubic(prog(t, 0.45, 0.6)));
  if (t < 1.2) return 0.35;
  if (t < 1.35) return lerp(0.35, 11, E.inCubic(prog(t, 1.2, 1.35)));
  return 11;
}
function travel(t) { let d = 0; const dt = 1 / 240; for (let x = 0; x < t; x += dt) d += speed(x) * dt; return d; }
function tunnel(ctx, t) {
  const vp = [W / 2, 560];
  const g = ctx.createRadialGradient(vp[0], vp[1], 0, vp[0], vp[1], 1100);
  g.addColorStop(0, '#2a2118'); g.addColorStop(0.4, '#0c0b0b'); g.addColorStop(1, '#040404');
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  const D = travel(t) * 900, v = speed(t);
  const r = rng(99);
  ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.lineCap = 'round';
  // tunnel segment frames
  for (let k = 0; k < 10; k++) {
    let z = ((k * 400 - D * 0.6) % 4000 + 4000) % 4000 + 120;
    const s = 900 / z;
    ctx.strokeStyle = `rgba(185,189,196,${clamp(0.25 - z / 16000) * 0.8})`; ctx.lineWidth = 1.2;
    L.rrect(ctx, vp[0] - 1500 * s, vp[1] - 800 * s, 3000 * s, 1400 * s, 60 * s); ctx.stroke();
  }
  for (let i = 0; i < 170; i++) {
    const side = r() < 0.5 ? -1 : 1;
    const lane = r();
    const ang = side < 0 ? lerp(Math.PI * 0.62, Math.PI * 1.15, lane) : lerp(-Math.PI * 0.15, Math.PI * 0.38, lane);
    const rad = 900 + r() * 700, z0 = r() * 4000, warm = r() < 0.7;
    const z = ((z0 - D) % 4000 + 4000) % 4000 + 60;
    const len = 30 + v * 120;
    const p = zz => { const s = 900 / zz; return [vp[0] + Math.cos(ang) * rad * s, vp[1] + Math.sin(ang) * rad * s * 0.6]; };
    const [x0, y0] = p(z), [x1, y1] = p(z + len);
    const a = clamp(1.2 - z / 3600) * (0.55 + r() * 0.45);
    ctx.strokeStyle = warm ? `rgba(240,196,120,${a})` : `rgba(220,228,240,${a})`;
    ctx.lineWidth = clamp(2.5 * 900 / z, 0.6, 9);
    ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
  }
  ctx.restore();
  glow(ctx, gg => { gg.fillStyle = 'rgba(255,220,160,0.9)'; gg.beginPath(); gg.ellipse(vp[0], vp[1], 120, 30, 0, 0, TAU); gg.fill(); }, 60, 0.8);
  // time-remap HUD
  const hx = 120, hy = H - BAR - 110, hw = 300, hh = 60;
  ctx.save(); ctx.globalAlpha = 0.9;
  ctx.font = F('MonoMed', 14); ctx.fillStyle = C.silver;
  ctx.fillText(`TIME REMAP  ·  ${Math.round(v / 7 * 100)}%`, hx, hy - 14);
  ctx.strokeStyle = 'rgba(255,255,255,0.15)'; ctx.strokeRect(hx, hy, hw, hh);
  ctx.beginPath(); ctx.strokeStyle = C.goldHi; ctx.lineWidth = 2;
  for (let k = 0; k <= 80; k++) { const u = k / 80 * 1.6; const yy = hy + hh - speed(u) / 11 * (hh - 6) - 3; k ? ctx.lineTo(hx + k / 80 * hw, yy) : ctx.moveTo(hx, yy); }
  ctx.stroke();
  const px = hx + t / 1.6 * hw; ctx.fillStyle = C.white; ctx.fillRect(px - 1, hy - 4, 2, hh + 8);
  ctx.restore();
}

// ---------- eclipse ----------
function eclipse(ctx, t, tr) { // t: shot-local (0..1.7+), tr: transition 0..1 into torus
  ctx.fillStyle = '#030303'; ctx.fillRect(0, 0, W, H);
  const r = rng(5);
  ctx.save();
  for (let i = 0; i < 260; i++) {
    const x = r() * W, y = r() * H, s = r() * 1.6 + 0.3, tw = 0.5 + 0.5 * Math.sin(t * 3 + i);
    ctx.globalAlpha = (0.25 + 0.6 * r()) * tw * (1 - tr); ctx.fillStyle = '#e8e6e0';
    ctx.fillRect(x + t * 6, y, s, s);
  }
  ctx.restore();
  const rise = E.inOutSine(prog(t, -1.6, 1.7));
  let cx = W / 2, cy = lerp(1330, 1210, rise), R = 760;
  cx = lerp(cx, W / 2, tr); cy = lerp(cy, H / 2, E.inOutCubic(tr)); R = lerp(R, 260, E.inOutCubic(tr));
  const peak = Math.exp(-Math.pow((t - 0.85) / 0.18, 2));
  const inten = 0.35 + 0.65 * E.inOutSine(prog(t, -1.6, 0.8)) + peak * 0.6;
  // corona
  const co = ctx.createRadialGradient(cx, cy, R * 0.98, cx, cy, R * (1.45 - tr * 0.3));
  co.addColorStop(0, `rgba(255,226,170,${0.55 * inten * (1 - tr * 0.8)})`); co.addColorStop(0.25, `rgba(200,150,80,${0.22 * inten * (1 - tr)})`); co.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = co; ctx.fillRect(0, 0, W, H);
  // sphere
  const sg = ctx.createRadialGradient(cx - R * 0.3, cy - R * 0.5, R * 0.1, cx, cy, R);
  sg.addColorStop(0, '#0d0c0b'); sg.addColorStop(1, '#020202');
  ctx.fillStyle = sg; ctx.beginPath(); ctx.arc(cx, cy, R, 0, TAU); ctx.fill();
  // rim light (strongest at top), becomes full ring in the transition
  const span = lerp(0.62, Math.PI, E.inOutCubic(tr));
  const rim = g => {
    g.lineCap = 'round';
    for (let k = 0; k < 3; k++) {
      g.strokeStyle = k === 0 ? `rgba(255,240,205,${clamp(inten)})` : `rgba(232,190,110,${0.5 * inten})`;
      g.lineWidth = [3, 7, 14][k] * (1 - tr * 0.5);
      g.beginPath(); g.arc(cx, cy, R - 1, -Math.PI / 2 - span * (1 - k * 0.12), -Math.PI / 2 + span * (1 - k * 0.12)); g.stroke();
    }
  };
  glow(ctx, rim, 40, 1.4);
  rim(ctx);
  // diamond ring flare + anamorphic streak
  const fl = peak * (1 - tr);
  if (fl > 0.01) {
    const fx = cx, fy = cy - R;
    glow(ctx, g => { g.fillStyle = '#fff6e0'; g.beginPath(); g.arc(fx, fy, 30, 0, TAU); g.fill(); }, 50, 1.5 * fl);
    ctx.save(); ctx.globalCompositeOperation = 'lighter';
    const st = ctx.createLinearGradient(fx - 900, 0, fx + 900, 0);
    st.addColorStop(0, 'rgba(255,215,150,0)'); st.addColorStop(0.5, `rgba(255,235,200,${0.9 * fl})`); st.addColorStop(1, 'rgba(255,215,150,0)');
    ctx.fillStyle = st; ctx.fillRect(fx - 900, fy - 2.5, 1800, 5);
    ctx.globalAlpha = 0.4 * fl; ctx.fillRect(fx - 900, fy - 10, 1800, 20);
    ctx.restore();
  }
  return { cx, cy, R };
}

// ---------- titles ----------
function title(ctx, str, y, t0, t1, opts = {}) {
  return (t) => {
    const fin = opts.fin || 0.45, fout = opts.fout || 0.25;
    const a = E.outCubic(prog(t, t0, t0 + fin)) * (1 - E.inCubic(prog(t, t1 - fout, t1)));
    if (a <= 0) return;
    const tr = lerp(opts.track0 || 70, opts.track1 || 26, (opts.trackEase || E.glide)(prog(t, t0, opts.trackEnd || t1)));
    const font = F(opts.w || 'Light', opts.size || 84);
    const blur = 14 * (1 - E.outCubic(prog(t, t0, t0 + fin + 0.05)));
    ctx_title(this_ctx, str, y, font, tr, a, blur, opts.fill || C.white);
  };
}
let this_ctx = null;
function ctx_title(ctx, str, y, font, track, a, blur, fill) {
  ctx.save(); ctx.globalAlpha = a;
  if (blur > 0.5) ctx.filter = `blur(${blur.toFixed(1)}px)`;
  text(ctx, str, W / 2, y, font, { track, fill });
  ctx.restore();
}

function letterbox(ctx, k = 1) {
  const b = BAR * k;
  ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, b); ctx.fillRect(0, H - b, W, b);
}

function punch(ctx, t, cut, amt = 0.09) {
  const k = 1 + amt * (1 - E.outExpo(prog(t, cut, cut + 0.35)));
  ctx.translate(W / 2, H / 2); ctx.scale(k, k); ctx.translate(-W / 2, -H / 2);
}

// 5 s, beat-locked: 0–1 grade split · 1–2 light tunnel · 2–5 eclipse (flare on the beat at 2.5) → torus
function render(ctx, t) {
  this_ctx = ctx;
  if (t < 1.0) {
    // SHOT A — grade split (LOG vs GRADED) under "EVERY FRAME"
    const lt = t;
    const G = layer('grade');
    landscape(G.x, t, { camX: -60 - lt * 90, zoom: 1.4 - E.outCubic(prog(lt, -0.3, 1.0)) * 0.12, sunY: 618 });
    const div = lerp(W * 0.9, W * 0.1, E.inOutExpo(prog(lt, 0.06, 0.78)));
    ctx.save();
    ctx.filter = 'saturate(0.25) contrast(0.68) brightness(1.08)';
    ctx.drawImage(G.c, 0, 0, W, H);
    ctx.restore();
    ctx.save(); ctx.beginPath(); ctx.rect(div, 0, W - div, H); ctx.clip();
    ctx.filter = 'contrast(1.12) saturate(1.15)';
    ctx.drawImage(G.c, 0, 0, W, H); ctx.restore();
    // divider with a short light trail (reads the speed)
    const v = W * 0.8 * (E.inOutExpo(prog(lt + 1 / 30, 0.06, 0.78)) - E.inOutExpo(prog(lt, 0.06, 0.78)));
    if (v > 2) { const g = ctx.createLinearGradient(div, 0, div + v * 3, 0); g.addColorStop(0, 'rgba(255,255,255,0.35)'); g.addColorStop(1, 'rgba(255,255,255,0)'); ctx.fillStyle = g; ctx.fillRect(div, 0, v * 3, H); }
    ctx.fillStyle = C.white; ctx.fillRect(div - 1, 0, 2, H);
    const hy = H / 2 + 210;
    ctx.save(); ctx.beginPath(); ctx.arc(div, hy, 26, 0, TAU); ctx.fillStyle = C.white; ctx.fill();
    ctx.fillStyle = C.black; ctx.beginPath(); ctx.moveTo(div - 6, hy - 7); ctx.lineTo(div - 13, hy); ctx.lineTo(div - 6, hy + 7); ctx.moveTo(div + 6, hy - 7); ctx.lineTo(div + 13, hy); ctx.lineTo(div + 6, hy + 7); ctx.fill();
    ctx.restore();
    ctx.save(); ctx.font = F('MonoMed', 16); ctx.fillStyle = C.white; ctx.globalAlpha = 0.9;
    ctx.fillText('LOG  ·  S-LOG3', 120, BAR + 60);
    ctx.textAlign = 'right'; ctx.fillText('GRADED  ·  REC.709', W - 120, BAR + 60); ctx.restore();
    title(ctx, 'EVERY FRAME', H / 2 + 20, 0.04, 1.02, { size: 96, fin: 0.18, fout: 0.08, track0: 90, track1: 24, trackEnd: 0.45, trackEase: E.outExpo })(t);
  } else if (t < 2.0) {
    // SHOT B — light tunnel, speed ramp compressed to 1 s
    ctx.save(); punch(ctx, t, 1.0);
    tunnel(ctx, (t - 1.0) * 1.6);
    ctx.restore();
    title(ctx, 'HAS A', H / 2 + 260, 1.04, 2.02, { size: 76, fin: 0.16, fout: 0.08, track0: 110, track1: 40, trackEnd: 1.4, trackEase: E.outExpo })(t);
  } else {
    // SHOT C — eclipse: fast rise, flare on the beat (2.5), match-cut ring into the 3D torus at 5.0
    const lt = t - 2.0;
    const e = lt < 0.5 ? -1.6 + lt * 4.9 : 0.85 + (lt - 0.5);
    const tr = E.inOutCubic(prog(t, 4.5, 5.0));
    ctx.save(); punch(ctx, t, 2.0, 0.07);
    const push = 1 + 0.05 * E.outCubic(prog(t, 2.5, 4.5)) * (1 - tr);
    ctx.translate(W / 2, H * 0.62); ctx.scale(push, push); ctx.translate(-W / 2, -H * 0.62);
    eclipse(ctx, e, tr);
    ctx.restore();
    title(ctx, 'PURPOSE.', 300, 2.38, 4.55, { size: 132, w: 'Light', fin: 0.22, fout: 0.2, track0: 110, track1: 44, trackEnd: 3.1, trackEase: E.outExpo, fill: '#F1DDB0' })(t);
  }
  // cut accents: flash frames + light leak
  [1.0, 2.0].forEach(c => {
    const d = t - c; if (d < 0 || d > 0.15) return;
    ctx.fillStyle = `rgba(255,240,215,${0.5 * (1 - d / 0.15)})`; ctx.fillRect(0, 0, W, H);
  });
  const lk = Math.exp(-Math.pow((t - 2.0) / 0.18, 2));
  if (lk > 0.02) {
    ctx.save(); ctx.globalCompositeOperation = 'lighter';
    const g = ctx.createRadialGradient(W * 0.8, H * 0.3, 0, W * 0.8, H * 0.3, 900);
    g.addColorStop(0, `rgba(255,150,60,${0.5 * lk})`); g.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H); ctx.restore();
  }
  letterbox(ctx, 1 - E.inOutCubic(prog(t, 4.45, 4.95)));
}

module.exports = { render, landscape, tunnel, eclipse };
