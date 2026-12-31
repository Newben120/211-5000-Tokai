// Drives the built site in a headless browser and checks that each control does what it says.
//   npm run build && node scripts/test_viewer.cjs [desk|sign|phone|tilt|inside|cab|platform|doors|sound|late] [outDir]
const path = require('path');
const { devices } = require('playwright');
const { openSite } = require('./open_site.cjs');
const part = process.argv[2] || 'desk', OUT = process.argv[3];
let bad = 0;
const ok = (name, pass, info = '') => { if (!pass) bad += 1; console.log(`${pass ? 'ok  ' : 'FAIL'} ${name} ${info}`); };

async function main() {
  const { page, log, close } = await openSite(part === 'phone'
    ? { ...devices['iPhone 13'], deviceScaleFactor: 1 }
    : part === 'tilt' ? { viewport: { width: 874, height: 402 }, hasTouch: true, isMobile: true, deviceScaleFactor: 1, reducedMotion: 'reduce' }
    : { viewport: { width: 900, height: 560 }, reducedMotion: 'reduce', acceptDownloads: true });
  page.setDefaultTimeout(30000);
  const click = (name, scope = page) => scope.getByRole('button', { name, exact: true }).first().click();
  const option = (group, name) => page.getByRole('radiogroup', { name: group }).getByRole('radio', { name, exact: true }).check();
  const tab = (name) => page.getByRole('tab', { name }).click();
  const camera = () => page.evaluate(() => window.k20.viewer.camera.position.toArray().map((n) => +n.toFixed(2)));
  const slide = async (name, n) => { await page.getByRole('slider', { name }).fill(String(n)); };
  const settle = () => page.waitForTimeout(250);
  const shot = async (name) => { if (OUT) { await page.waitForTimeout(400); await page.screenshot({ path: path.join(OUT, `${part}_${name}.png`), timeout: 60000 }); } };
  const moved = async (name, act) => {
    const a = await camera(); await act(); await settle(); const b = await camera();
    ok(name, Math.hypot(...a.map((v, i) => v - b[i])) > 0.05, `${a} -> ${b}`);
  };

  ok('four cars', await page.evaluate(() => window.k20.formation.cars.length) === 4);
  const checks = require('./viewer_checks.cjs')[part];
  await checks({ page, click, option, tab, slide, settle, shot, moved, camera, ok });
  const odd = log.filter((l) => !checks.expected?.test(l));
  ok('no console errors', !odd.length, [...new Set(odd)].join(' | '));
  await close();
  console.log(bad ? `${bad} failed` : 'all passed');
  process.exit(bad ? 1 : 0);
}
main().catch((e) => { console.error('FAIL', e.message.slice(0, 1500)); process.exit(1); });
