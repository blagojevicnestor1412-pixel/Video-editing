// Render the HTML posters to PNG with headless Chromium (Playwright).
//   node render.js [OUT_DIR]
// Exact Instagram size (1x) plus a 2x master; lists the font faces that
// actually loaded so a silent fallback font cannot slip through.
const { chromium } = require('playwright');
const path = require('path'), fs = require('fs');
const HERE = __dirname;
const OUT = process.argv[2] || path.join(HERE, 'export');
const JOBS = [['story.html', 1080, 1920, 'DIARA_za_Baric_story_1080x1920'],
              ['feed.html', 1080, 1350, 'DIARA_za_Baric_feed_1080x1350']];
(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const b = await chromium.launch();
  for (const [file, w, h, name] of JOBS) {
    if (!fs.existsSync(path.join(HERE, file))) continue;
    for (const [scale, suf] of [[1, ''], [2, '@2x']]) {
      const pg = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: scale });
      await pg.goto('file://' + path.join(HERE, file));
      await pg.evaluate(() => document.fonts.ready);
      await pg.waitForTimeout(300);
      if (scale === 1) {
        const f = await pg.evaluate(() => [...new Set([...document.fonts]
          .filter(f => f.status === 'loaded').map(f => `${f.family} ${f.weight} ${f.style}`))]);
        console.log(file, 'fonts loaded:', f.join(' | '));
      }
      await pg.locator('.poster').screenshot({ path: path.join(OUT, `${name}${suf}.png`) });
      await pg.close();
    }
  }
  await b.close();
  console.log('written to', OUT);
})();
