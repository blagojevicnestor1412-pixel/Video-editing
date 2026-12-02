// Contact-sheet preview: node src/preview.js out.png t1 t2 ...   (renders at SCALE env, default 0.25)
process.env.SCALE = process.env.SCALE || '0.25';
const L = require('./lib');
const { renderFrame } = require('./timeline');
const fs = require('fs');
const [out, ...ts] = process.argv.slice(2);
const times = ts.map(Number);
const cols = Math.min(4, times.length), rows = Math.ceil(times.length / cols);
const fw = Math.round(L.W * L.SCALE), fh = Math.round(L.H * L.SCALE);
const sheet = L.createCanvas(cols * fw + (cols - 1) * 6, rows * (fh + 22));
const sx = sheet.getContext('2d');
sx.fillStyle = '#333'; sx.fillRect(0, 0, sheet.width, sheet.height);
const frame = L.createCanvas(fw, fh), fx = frame.getContext('2d');
times.forEach((t, i) => {
  const t0 = Date.now();
  renderFrame(fx, t);
  const x = (i % cols) * (fw + 6), y = Math.floor(i / cols) * (fh + 22);
  sx.drawImage(frame, x, y + 22);
  sx.fillStyle = '#fff'; sx.font = '14px FMono'; sx.fillText(`t=${t.toFixed(2)}  (${Date.now() - t0}ms)`, x + 4, y + 16);
});
fs.writeFileSync(out, sheet.toBuffer('image/png'));
console.log('wrote', out);
