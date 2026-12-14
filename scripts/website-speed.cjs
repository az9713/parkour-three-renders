// node scripts/website-speed.cjs : plays the website two times (serve.py must run) and prints film frames per second for each shot
const { chromium } = require(require('child_process').execSync('npm root -g').toString().trim() + '/playwright');
const SHOTS = [['atrium', 0, 107], ['descent', 107, 257], ['crossing', 257, 335], ['return', 335, 465], ['stage', 465, 554]];
(async () => {
  const b = await chromium.launch({ channel: 'chrome', args: ['--force_high_performance_gpu'] });
  const p = await b.newPage({ viewport: { width: 1400, height: 950 } });
  const at = f => p.waitForFunction(x => document.body.dataset.frame === String(x), f, { timeout: 180000 });
  await p.goto('http://localhost:8123/'); await at(0);
  for (const run of [1, 2]) {
    await p.evaluate(() => { site.play(false); site.seek(0); }); await at(0);
    await p.evaluate(() => { site.play(true); window.log = []; const t0 = performance.now(); let was = -1; (function k() { const f = +document.body.dataset.frame; if (f !== was) log.push([was = f, performance.now() - t0]); if (f < 553) requestAnimationFrame(k); })(); });
    await at(553); await p.waitForTimeout(200); const L = await p.evaluate(() => log);
    console.log(`run ${run}: ${(L.at(-1)[1] / 1000).toFixed(1)} s (film: 18.5 s), ${L.length} of 554 frames drawn`);
    for (const [n, a, z] of SHOTS) { const s = L.filter(x => x[0] >= a && x[0] < z); console.log(`  ${n}: ${((s.at(-1)[0] - s[0][0]) / (s.at(-1)[1] - s[0][1]) * 1000).toFixed(1)} per second, ${s.length} of ${z - a} drawn`); }
  }
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
