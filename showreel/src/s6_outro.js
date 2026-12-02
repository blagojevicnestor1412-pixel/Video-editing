// 00:33–00:41  THE OUTRO — "MORE THAN JUST EDITING." / "LET'S CREATE SOMETHING DIFFERENT." / end mark
const L = require('./lib');
const { W, H, F, C, E, clamp, lerp, prog, spring, text, measureChars, glow, TAU } = L;
const BRAND = (process.env.BRAND_NAME || '').toUpperCase();

function render(ctx, t) {
  L.bg(ctx, '#040404');
  L.radial(ctx, W / 2, H / 2 + 80, 1100, [[0, 'rgba(70,58,40,0.32)'], [1, 'rgba(0,0,0,0)']]);
  L.dust(ctx, t, 40, 91, { a: 0.35 * clamp(t / 1.5), size: 1.5, speed: 10 });

  // ---- MORE THAN JUST EDITING. ----
  if (t < 3.1) {
    const words = ['MORE', 'THAN', 'JUST', 'EDITING.'];
    const font = F('Light', 80), track = 20, sp = 46;
    const ms = words.map(w => measureChars(ctx, w, font, track));
    const total = ms.reduce((a, m) => a + m.width, 0) + sp * (words.length - 1);
    let x = W / 2 - total / 2;
    const base = 560;
    const exit = prog(t, 2.55, 3.05);
    let edX = 0, edW = 0;
    words.forEach((w, i) => {
      const t0 = 0.45 + i * 0.22;
      const e = E.glide(prog(t, t0, t0 + 0.7));
      const ex = E.inCubic(clamp(exit * 1.6 - i * 0.18));
      const a = e * (1 - ex);
      if (a > 0) {
        ctx.save(); ctx.globalAlpha = a;
        const blur = 12 * (1 - e) + 10 * ex;
        if (blur > 0.4) ctx.filter = `blur(${blur.toFixed(1)}px)`;
        text(ctx, w, x, base + 26 * (1 - e) - 40 * ex, i === 3 ? F('Semi', 80) : font, { track, align: 0, fill: i === 3 ? C.white : '#CFCBC4' });
        ctx.restore();
      }
      if (i === 3) { edX = x; edW = ms[i].width; }
      x += ms[i].width + sp;
    });
    // gold line: grows at center, then slides under EDITING.
    const g1 = E.outExpo(prog(t, 0.05, 0.45));
    const mv = E.inOutQuint(prog(t, 1.05, 1.6));
    const lw = lerp(260 * g1, edW, mv), lx = lerp(W / 2 - 130 * g1, edX, mv), ly = base + 34;
    const la = 1 - E.inCubic(prog(t, 2.6, 3.0));
    if (lw > 0.5 && la > 0) {
      glow(ctx, g => { g.fillStyle = C.goldHi; g.fillRect(lx, ly - 1.5, lw, 3); }, 18, 0.9 * la);
      ctx.fillStyle = C.gold; ctx.globalAlpha = la; ctx.fillRect(lx, ly - 1, lw, 2); ctx.globalAlpha = 1;
    }
  }

  // ---- LET'S CREATE / SOMETHING DIFFERENT. ----
  if (t > 2.95 && t < 5.9) {
    const z = 1 + (t - 3) * 0.015;
    const ex = E.inCubic(prog(t, 5.35, 5.85));
    ctx.save(); ctx.globalAlpha = 1 - ex;
    ctx.translate(W / 2, H / 2); ctx.scale(z + ex * 0.04, z + ex * 0.04); ctx.translate(-W / 2, -H / 2);
    if (ex > 0.02) ctx.filter = `blur(${(ex * 10).toFixed(1)}px)`;
    const l1 = E.glide(prog(t, 3.05, 3.75)), l2 = E.glide(prog(t, 3.28, 4.0));
    const b1 = 470, b2 = 640;
    ctx.save(); ctx.beginPath(); ctx.rect(0, b1 - 100, W, 128); ctx.clip();
    text(ctx, "LET'S CREATE", W / 2, b1 + 120 * (1 - l1), F('Light', 92), { track: lerp(40, 22, l1), fill: '#D9D5CE' });
    ctx.restore();
    ctx.save(); ctx.beginPath(); ctx.rect(0, b2 - 125, W, 160); ctx.clip();
    const f2 = F('Bold', 118);
    const mS = measureChars(ctx, 'SOMETHING ', f2, 2), mD = measureChars(ctx, 'DIFFERENT.', f2, 2);
    const x0 = W / 2 - (mS.width + mD.width) / 2;
    const yy = b2 + 150 * (1 - l2);
    text(ctx, 'SOMETHING ', x0, yy, f2, { track: 2, align: 0, fill: C.white });
    const gx = x0 + mS.width;
    const shimmer = prog(t, 4.0, 4.9);
    text(ctx, 'DIFFERENT.', gx, yy, f2, { track: 2, align: 0, fill: L.goldGrad(ctx, gx, yy - 110, gx + mD.width, yy, lerp(-2, 2, shimmer)) });
    ctx.restore();
    // side rules
    const r = E.outExpo(prog(t, 3.6, 4.3));
    ctx.fillStyle = 'rgba(200,162,90,0.8)';
    const m1 = measureChars(ctx, "LET'S CREATE", F('Light', 92), 22);
    ctx.fillRect(W / 2 - m1.width / 2 - 40 - 140 * r, b1 - 32, 140 * r, 1.5);
    ctx.fillRect(W / 2 + m1.width / 2 + 40, b1 - 32, 140 * r, 1.5);
    ctx.restore();
  }

  // ---- END MARK ----
  if (t > 5.6) {
    const cy = BRAND ? 430 : 470;
    const ring = E.inOutCubic(prog(t, 5.7, 6.5));
    const dotS = spring(t - 6.35, 2.2, 0.45);
    const R = 74;
    const draw = g => {
      g.save(); g.lineCap = 'round'; g.lineWidth = 3.5; g.strokeStyle = L.goldGrad(g, W / 2 - R, cy - R, W / 2 + R, cy + R, Math.sin(t * 1.5));
      g.beginPath(); g.arc(W / 2, cy, R, -Math.PI / 2, -Math.PI / 2 + TAU * ring); g.stroke();
      if (dotS > 0) { g.fillStyle = C.goldHi; g.beginPath(); g.arc(W / 2, cy, 12 * dotS, 0, TAU); g.fill(); }
      g.restore();
    };
    glow(ctx, draw, 24, 0.8);
    draw(ctx);
    // orbiting tick while the ring draws
    if (ring > 0 && ring < 1) {
      const a = -Math.PI / 2 + TAU * ring;
      glow(ctx, g => { g.fillStyle = '#fff4dc'; g.beginPath(); g.arc(W / 2 + Math.cos(a) * R, cy + Math.sin(a) * R, 6, 0, TAU); g.fill(); }, 16, 1.5);
    }
    let y = cy + R + 110;
    if (BRAND) {
      const e = E.glide(prog(t, 6.45, 7.1));
      ctx.save(); ctx.globalAlpha = e;
      text(ctx, BRAND, W / 2, y + 20 * (1 - e), F('XBold', 64), { track: lerp(40, 16, e), fill: C.white });
      ctx.restore(); y += 70;
    }
    const e2 = E.glide(prog(t, 6.6, 7.2)), e3 = E.glide(prog(t, 6.8, 7.4));
    ctx.save(); ctx.globalAlpha = e2;
    text(ctx, 'SHOWREEL — 2026', W / 2, y + 14 * (1 - e2), F('MonoMed', 24), { track: lerp(24, 12, e2), fill: C.silver });
    ctx.globalAlpha = e3 * 0.75;
    text(ctx, 'AVAILABLE FOR SELECT PROJECTS', W / 2, y + 52 + 14 * (1 - e3), F('Mono', 17), { track: 7, fill: '#8a8d93' });
    ctx.restore();
  }
}

module.exports = { render };
