// Master timeline: PORTFOLIO_SHOWREEL — scene table, transitions, global finishing.
const L = require('./lib');
const { W, H, C, E, prog, clamp, layer, blit } = L;

const SCENES = [
  { id: 'S1_HOOK', name: 'The Hook', start: 0, end: 3, mod: './s1_hook' },
  { id: 'S2_MOTION_GRAPHICS', name: 'Motion Graphics', start: 3, end: 10, mod: './s2_motion' },
  { id: 'S3_STORYTELLING', name: 'Visual Storytelling', start: 10, end: 17, mod: './s3_story' },
  { id: 'S4_PREMIUM', name: 'Premium Animation', start: 17, end: 23.5, mod: './s4_premium' },
  { id: 'S5_RHYTHM', name: 'Rhythm & Impact', start: 23.5, end: 28, offset: 1.5, mod: './s5_rhythm' },
  { id: 'S6_OUTRO', name: 'The Outro', start: 28, end: 36, mod: './s6_outro' },
];
const DURATION = 36;
const mods = {};
function scene(i) {
  const s = SCENES[i];
  if (!mods[s.id]) { try { mods[s.id] = require(s.mod); } catch (e) { if (e.code !== 'MODULE_NOT_FOUND') throw e; mods[s.id] = { render: (ctx, t) => { L.bg(ctx, '#200'); L.text(ctx, s.id + ' ' + t.toFixed(2), W / 2, H / 2, L.F('Bold', 60)); } }; } }
  return mods[s.id];
}
// render scene i at local time lt (exposed for montage / thumbnails)
function renderScene(ctx, i, lt) { scene(i).render(ctx, lt); }

let vignette = null;
function drawVignette(ctx) {
  if (!vignette) {
    vignette = L.makeLayer(W, H, 0.5);
    const g = vignette.x.createRadialGradient(W / 2, H / 2, H * 0.35, W / 2, H / 2, H * 1.05);
    g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(0,0,0,0.55)');
    vignette.x.fillStyle = g; vignette.x.fillRect(0, 0, W, H);
  }
  blit(ctx, vignette, 1);
}

function renderFrame(ctx, t) {
  ctx.setTransform(L.SCALE, 0, 0, L.SCALE, 0, 0);
  ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over'; ctx.filter = 'none';
  let idx = SCENES.findIndex(s => t >= s.start && t < s.end);
  if (idx < 0) idx = SCENES.length - 1;
  const s = SCENES[idx];
  ctx.save();
  scene(idx).render(ctx, t - s.start + (s.offset || 0));
  ctx.restore();

  // ---- transition S2 -> S3: light-line aperture opens into the letterboxed film ----
  if (t >= 9.55 && t < 10) {
    const p = prog(t, 9.55, 10);
    const lineW = W * E.outExpo(prog(t, 9.55, 9.78));
    const open = E.inOutExpo(prog(t, 9.74, 10));
    const hh = 803 * open;
    if (hh > 0.5) {
      const Lr = layer('trans');
      scene(2).render(Lr.x, t - 10);
      ctx.save(); ctx.beginPath(); ctx.rect(0, H / 2 - hh / 2, W, hh); ctx.clip();
      blit(ctx, Lr); ctx.restore();
    }
    ctx.save();
    L.glow(ctx, g => { g.fillStyle = C.white; g.fillRect(W / 2 - lineW / 2, H / 2 - hh / 2 - 2, lineW, 4); g.fillRect(W / 2 - lineW / 2, H / 2 + hh / 2 - 2, lineW, 4); }, 26, 1.3 * (1 - open * 0.7));
    ctx.fillStyle = C.white; ctx.globalAlpha = 1 - open;
    ctx.fillRect(W / 2 - lineW / 2, H / 2 - hh / 2 - 1, lineW, 2); ctx.fillRect(W / 2 - lineW / 2, H / 2 + hh / 2 - 1, lineW, 2);
    ctx.restore();
  }

  drawVignette(ctx);
  // global fade from black / to black
  const fin = 1 - prog(t, 0, 0.05), fout = prog(t, DURATION - 0.6, DURATION - 0.05);
  const a = Math.max(fin, fout);
  if (a > 0) { ctx.fillStyle = `rgba(0,0,0,${a})`; ctx.fillRect(0, 0, W, H); }
}

module.exports = { SCENES, DURATION, renderFrame, renderScene };
