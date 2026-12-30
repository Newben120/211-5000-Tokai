// Serves the built site (dist/, or the folder in DIST) and opens it in a headless browser.
const http = require('http'), fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const ROOT = process.env.DIST || path.join(__dirname, '..', 'dist');
const TYPE = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.glb': 'model/gltf-binary', '.png': 'image/png', '.wasm': 'application/wasm' };

/** @returns {Promise<{page: import('playwright').Page, log: string[], close: () => Promise<void>}>} log: errors and warnings of the page */
exports.openSite = async (contextOptions) => {
  const server = http.createServer((q, r) => {
    const f = path.join(ROOT, path.normalize(decodeURIComponent(q.url.split('?')[0])).replace(/\/$/, '/index.html'));
    fs.readFile(f, (e, b) => { r.writeHead(e ? 404 : 200, { 'content-type': TYPE[path.extname(f)] || 'application/octet-stream' }); r.end(b); });
  });
  await new Promise((done) => { server.listen(0, done); });
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const page = await (await browser.newContext(contextOptions)).newPage();
  const log = [];
  page.on('pageerror', (e) => log.push(`pageerror ${e.message}`));
  page.on('console', (m) => { if (['error', 'warning'].includes(m.type()) && !/GPU stall|swiftshader/i.test(m.text())) log.push(m.text().slice(0, 200)); });
  await page.goto(`http://localhost:${server.address().port}/?debug`);
  await page.waitForFunction(() => window.k20, null, { timeout: 90000 });
  return { page, log, close: async () => { await browser.close(); server.close(); } };
};
