// 00:00–00:03  THE HOOK — "ATTENTION IS EVERYTHING."
const L = require('./lib');
const { W, H, F, C, E, clamp, lerp, prog, kf, spring, noise1, text, measureChars, glow, smear, brackets, dust, layer, blit } = L;

function shake(t, hits) {
  let x = 0, y = 0, r = 0;
  for (const [h, amp] of hits) {
    const d = t - h; if (d < 0 || d > 0.6) continue;
    const k = amp * Math.exp(-d * 9);
    x += noise1(d * 40 + h * 10) * k; y += noise1(d * 40 + 50 + h * 10) * k; r += noise1(d * 30 + 99) * k * 0.0008;
  }
  return [x, y, r];
}

function hud(ctx, t, a, dark = false) {
  if (a <= 0) return;
  const col = dark ? C.black : C.silver;
  ctx.save(); ctx.globalAlpha = a;
  brackets(ctx, 64, 64, W - 128, H - 128, 34, col, 1.5, 0.7);
  ctx.font = F('Mono', 17); ctx.fillStyle = col; ctx.textBaseline = 'middle';
  const fr = Math.floor(t * 30);
  const tc = `00:00:${String(Math.floor(t)).padStart(2, '0')}:${String(fr % 30).padStart(2, '0')}`;
  ctx.globalAlpha = a * 0.85;
  ctx.textAlign = 'right'; ctx.fillText(tc, W - 96, H - 96);
  ctx.fillText('3840 × 2160  ·  30 FPS', W - 96, 96);
  ctx.textAlign = 'left'; ctx.fillText('SHOWREEL — 2026', 120, H - 96);
  ctx.fillText('REC', 120, 96);
  ctx.fillStyle = C.gold; ctx.globalAlpha = a * (Math.sin(t * 9) > -0.2 ? 1 : 0.25);
  ctx.beginPath(); ctx.arc(104, 96, 6, 0, Math.PI * 2); ctx.fill();
  ctx.restore();
}

function render(ctx, t) {
  const hits = [[0.5, 22], [1.0, 10], [1.5, 26]];
  const [sx, sy, sr] = shake(t, hits);

  // ---------- 0.0–0.5 : line build-up ----------
  if (t < 0.5) {
    L.bg(ctx, C.black);
    const grow = E.outExpo(prog(t, 0.04, 0.34));
    const collapse = E.inExpo(prog(t, 0.36, 0.5));
    const w = 640 * grow * (1 - collapse);
    ctx.save();
    glow(ctx, g => { g.fillStyle = C.goldHi; g.fillRect(W / 2 - w / 2, H / 2 - 2, w, 4); }, 24, 1.2);
    ctx.fillStyle = C.goldHi; ctx.fillRect(W / 2 - w / 2, H / 2 - 1, w, 2);
    // tick marks that travel with the line ends
    ctx.fillStyle = C.silver; ctx.globalAlpha = grow * (1 - collapse);
    ctx.fillRect(W / 2 - w / 2 - 1, H / 2 - 12, 2, 24); ctx.fillRect(W / 2 + w / 2 - 1, H / 2 - 12, 2, 24);
    ctx.font = F('Mono', 15); ctx.textAlign = 'center'; ctx.fillStyle = C.silver;
    ctx.globalAlpha = grow * (1 - collapse) * 0.7;
    ctx.fillText('INITIALIZING SEQUENCE', W / 2, H / 2 + 46);
    ctx.restore();
    return;
  }

  // ---------- 0.5–1.0 : ATTENTION slam ----------
  if (t < 1.0) {
    const lt = t - 0.5;
    L.bg(ctx, C.black);
    L.radial(ctx, W / 2, H / 2, 900, [[0, 'rgba(60,58,56,0.55)'], [1, 'rgba(0,0,0,0)']]);
    ctx.save();
    ctx.translate(W / 2 + sx, H / 2 + sy); ctx.rotate(sr);
    const punch = 1 + 0.07 * (1 - E.outExpo(prog(lt, 0, 0.45)));
    ctx.scale(punch, punch); ctx.translate(-W / 2 - lt * 70, -H / 2);
    // giant ghost outline (parallax depth)
    ctx.save(); ctx.globalAlpha = 0.09;
    ctx.translate(W / 2 + lt * 160, H / 2); ctx.scale(2.6, 2.6); ctx.translate(-W / 2, -H / 2);
    text(ctx, 'ATTENTION', W / 2, H / 2 + 80, F('Black', 240), { track: -6, fill: null, stroke: C.silver, lw: 1 });
    ctx.restore();
    const font = F('Black', 236);
    const m = measureChars(ctx, 'ATTENTION', font, -6);
    const n = m.chars.length;
    text(ctx, 'ATTENTION', W / 2, H / 2 + 84, font, {
      track: -6, fill: C.white,
      per: (i, c, cx) => {
        const order = Math.abs(i - (n - 1) / 2);
        const d = lt - order * 0.014;
        const p = E.outExpo(clamp(d / 0.32));
        const p2 = E.outExpo(clamp((d - 0.012) / 0.32));
        const s = lerp(2.4, 1, p);
        const yOff = lerp(-260 * Math.sign(i - 4 || 1) * 0.0 + 140, 0, p);
        if (d < 0) return false;
        ctx.translate(cx + c.w / 2, H / 2 + 84 + yOff);
        ctx.scale(s, s);
        ctx.translate(-c.w / 2, 0);
        ctx.globalAlpha = clamp(d / 0.05);
        // vertical motion smear from velocity
        const vel = (lerp(140, 0, p) - lerp(140, 0, p2)) * 6;
        if (Math.abs(vel) > 2) {
          smear(ctx, 0, vel, g => { g.fillStyle = C.white; g.font = font; g.fillText(c.ch, 0, 0); }, 8);
          return false;
        }
      },
    });
    ctx.restore();
    // impact flash
    const fl = Math.exp(-lt * 22);
    ctx.fillStyle = `rgba(238,234,227,${fl * 0.85})`; ctx.fillRect(0, 0, W, H);
    // thin rules
    ctx.fillStyle = C.gold; ctx.globalAlpha = E.outExpo(prog(lt, 0.1, 0.4));
    const rw = 300 * E.outExpo(prog(lt, 0.1, 0.45));
    ctx.fillRect(W / 2 - rw / 2, H / 2 + 150, rw, 2);
    ctx.globalAlpha = 1;
    return;
  }

  // ---------- 1.0–1.5 : IS (inverted) ----------
  if (t < 1.5) {
    const lt = t - 1.0;
    L.bg(ctx, C.white);
    ctx.save();
    ctx.translate(sx * 0.6, sy * 0.6);
    // mask expands from center
    const mw = W * E.outExpo(prog(lt, 0, 0.18));
    ctx.save();
    ctx.beginPath(); ctx.rect(W / 2 - mw / 2, 0, mw, H); ctx.clip();
    const z = 1 + lt * 0.12;
    ctx.translate(W / 2, H / 2); ctx.scale(z, z); ctx.translate(-W / 2, -H / 2);
    text(ctx, 'IS', W / 2, H / 2 + 190, F('Black', 560), { track: -20, fill: C.black });
    ctx.restore();
    // context label
    const la = E.outExpo(prog(lt, 0.05, 0.25));
    ctx.fillStyle = C.black; ctx.globalAlpha = la;
    ctx.fillRect(120, 150, 6, 40);
    ctx.font = F('MonoMed', 22); ctx.textBaseline = 'middle';
    ctx.fillText('ATTENTION', 142 - (1 - la) * 30, 171);
    ctx.globalAlpha = 1;
    // sweeping line
    const lx = lerp(-200, W + 200, E.inOutCubic(prog(lt, 0.0, 0.5)));
    ctx.fillStyle = C.black; ctx.fillRect(lx, H - 210, 220, 3);
    ctx.fillStyle = C.goldLo; ctx.fillRect(lx - 260, H - 210, 40, 3);
    brackets(ctx, 64, 64, W - 128, H - 128, 34, C.black, 1.5, 0.5);
    ctx.restore();
    return;
  }

  // ---------- 1.5–3.0 : EVERYTHING. + zoom through the dot ----------
  const lt = t - 1.5;
  const S = layer('s1ev');
  const g = S.x;
  L.bg(g, C.black);
  const warm = E.outCubic(prog(lt, 0, 0.9));
  L.radial(g, W / 2, H / 2 + 120, 1100, [[0, `rgba(120,92,48,${0.42 * warm})`], [0.5, `rgba(40,32,22,${0.25 * warm})`], [1, 'rgba(0,0,0,0)']]);
  dust(g, t, 90, 7, { a: 0.55 * warm, size: 1.6, speed: 26 });
  const font = F('Black', 206);
  const word = 'EVERYTHING.';
  const m = measureChars(g, word, font, -4);
  const push = 1 + lt * 0.05;
  g.save();
  g.translate(W / 2 + sx, H / 2 + sy); g.rotate(sr); g.scale(push, push); g.translate(-W / 2, -H / 2);
  const base = H / 2 + 74;
  const ox = W / 2 - m.width / 2;
  // mask: letters rise from below a baseline
  g.save();
  g.beginPath(); g.rect(0, 0, W, base + 40); g.clip();
  m.chars.forEach((c, i) => {
    const d = lt - i * 0.022;
    if (d <= 0) return;
    const p = spring(d, 2.6, 0.55);
    const y = lerp(230, 0, clamp(p, 0, 1.2));
    const vel = Math.abs(y - lerp(230, 0, clamp(spring(d - 1 / 60, 2.6, 0.55), 0, 1.2))) * 4;
    g.save();
    g.translate(ox + c.x, base + y);
    const isDot = c.ch === '.';
    const fillStyle = isDot ? L.goldGrad(g, 0, -120, c.w, 0) : C.white;
    smear(g, 0, vel, gg => { gg.font = font; gg.fillStyle = fillStyle; gg.fillText(c.ch, 0, 0); }, 6);
    g.restore();
  });
  g.restore();
  // specular sweep across letters (re-draw glyphs with a moving highlight band)
  const sw = prog(lt, 0.55, 1.05);
  if (sw > 0 && sw < 1) {
    const bx = lerp(ox - 300, ox + m.width + 300, E.inOutCubic(sw));
    const gr = g.createLinearGradient(bx - 170, 0, bx + 170, 0);
    gr.addColorStop(0, 'rgba(235,207,142,0)'); gr.addColorStop(0.5, 'rgba(250,232,185,0.95)'); gr.addColorStop(1, 'rgba(235,207,142,0)');
    g.save(); g.font = font; g.fillStyle = gr;
    m.chars.forEach(c => { if (c.ch !== '.') g.fillText(c.ch, ox + c.x, base); });
    g.restore();
  }
  // gold rule under word
  const rp = E.outExpo(prog(lt, 0.3, 0.8));
  g.fillStyle = C.gold; g.globalAlpha = 0.9;
  g.fillRect(W / 2 - 220 * rp, base + 70, 440 * rp, 2);
  g.globalAlpha = 1;
  g.restore();
  hud(g, t, E.outCubic(prog(lt, 0.15, 0.45)) * (1 - prog(lt, 1.0, 1.15)));

  // dot position (for zoom-through)
  const dotC = m.chars[m.chars.length - 1];
  const dx = (W / 2 + (ox + dotC.x + 21.5 - W / 2) * push) + sx;
  const dy = (H / 2 + (base - 19 - H / 2) * push) + sy;
  const zp = prog(lt, 1.02, 1.5);
  if (zp <= 0) { blit(ctx, S); return; }
  // zoom through the gold period with radial zoom blur
  L.bg(ctx, C.black);
  const zz = Math.pow(90, E.inExpo(zp) * 0.9 + zp * 0.1);
  const steps = 6;
  for (let i = 0; i < steps; i++) {
    const s = zz * (1 - i * 0.035 * Math.min(1, zp * 3));
    ctx.save(); ctx.globalAlpha = 1 / (i + 1);
    const cxT = lerp(dx, W / 2, E.inOutCubic(zp)), cyT = lerp(dy, H / 2, E.inOutCubic(zp));
    ctx.translate(cxT, cyT); ctx.scale(s, s); ctx.translate(-dx, -dy);
    ctx.drawImage(S.c, 0, 0, W, H); ctx.restore();
  }
  // converge into solid gold (match cut to scene 2)
  const fillA = E.inCubic(prog(lt, 1.38, 1.5));
  ctx.fillStyle = L.goldGrad(ctx, 0, 0, W, H);
  ctx.globalAlpha = fillA; ctx.fillRect(0, 0, W, H); ctx.globalAlpha = 1;
}

module.exports = { render, hud, shake };
