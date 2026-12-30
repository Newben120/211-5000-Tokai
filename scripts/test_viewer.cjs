// Drives the built site in a headless browser and checks that each control does what it says.
//   npm run build && node scripts/test_viewer.cjs [desk|sign|phone] [outDir]
const http = require('http'), fs = require('fs'), path = require('path');
const { chromium, devices } = require('playwright');
const ROOT = process.env.DIST || path.join(__dirname, '..', 'dist');
const TYPE = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.glb': 'model/gltf-binary', '.png': 'image/png', '.wasm': 'application/wasm' };
const part = process.argv[2] || 'desk', OUT = process.argv[3];
let bad = 0;
const ok = (name, pass, info = '') => { if (!pass) bad += 1; console.log(`${pass ? 'ok  ' : 'FAIL'} ${name} ${info}`); };

const server = http.createServer((q, r) => {
  const f = path.join(ROOT, path.normalize(decodeURIComponent(q.url.split('?')[0])).replace(/\/$/, '/index.html'));
  fs.readFile(f, (e, b) => { r.writeHead(e ? 404 : 200, { 'content-type': TYPE[path.extname(f)] || 'application/octet-stream' }); r.end(b); });
});

async function main() {
  await new Promise((done) => { server.listen(0, done); });
  const url = `http://localhost:${server.address().port}/?debug`;
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const context = await browser.newContext(part === 'phone'
    ? { ...devices['iPhone 13'], deviceScaleFactor: 1 }
    : { viewport: { width: 900, height: 560 }, reducedMotion: 'reduce', acceptDownloads: true });
  const page = await context.newPage();
  page.setDefaultTimeout(12000);
  const log = [];
  page.on('pageerror', (e) => log.push(`pageerror ${e.message}`));
  page.on('console', (m) => { if (['error', 'warning'].includes(m.type()) && !/GPU stall|swiftshader/i.test(m.text())) log.push(m.text().slice(0, 200)); });
  await page.goto(url);
  await page.waitForFunction(() => window.k20, null, { timeout: 90000 });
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
  await require('./viewer_checks.cjs')[part]({ page, click, option, tab, slide, settle, shot, moved, camera, ok });
  ok('no console errors', !log.length, [...new Set(log)].join(' | '));
  await browser.close();
  server.close();
  console.log(bad ? `${bad} failed` : 'all passed');
  process.exit(bad ? 1 : 0);
}
main().catch((e) => { console.error('FAIL', e.message.slice(0, 1500)); process.exit(1); });
