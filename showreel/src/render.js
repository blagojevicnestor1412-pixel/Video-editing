// Render worker: node src/render.js <startFrame> <endFrame> <out.mkv>   (env SCALE, CRF)
// Streams raw RGBA frames straight into ffmpeg (visually-lossless intermediate).
const { spawn } = require('child_process');
const L = require('./lib');
const { renderFrame } = require('./timeline');
const [a, b, out] = process.argv.slice(2);
const start = Number(a), end = Number(b);
const PW = Math.round(L.W * L.SCALE), PH = Math.round(L.H * L.SCALE);
const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', `${PW}x${PH}`, '-r', '30', '-i', '-',
  '-c:v', 'libx264', '-preset', process.env.PRESET || 'veryfast', '-crf', process.env.CRF || '8', '-pix_fmt', process.env.PIX || 'yuv444p',
  '-g', '30', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', out], { stdio: ['pipe', 'inherit', 'inherit'] });
const canvas = L.createCanvas(PW, PH), ctx = canvas.getContext('2d');
const write = buf => new Promise(res => { if (!ff.stdin.write(buf)) ff.stdin.once('drain', res); else res(); });
(async () => {
  const t0 = Date.now();
  for (let f = start; f < end; f++) {
    renderFrame(ctx, f / L.FPS);
    const img = ctx.getImageData(0, 0, PW, PH);
    await write(Buffer.from(img.data.buffer, img.data.byteOffset, img.data.byteLength));
    if ((f - start) % 30 === 0) process.stderr.write(`[${start}-${end}] frame ${f} ${((Date.now() - t0) / (f - start + 1)).toFixed(0)}ms/f\n`);
  }
  ff.stdin.end();
  ff.on('close', code => { process.stderr.write(`[${start}-${end}] done code=${code} in ${((Date.now() - t0) / 1000).toFixed(0)}s\n`); process.exit(code); });
})();
