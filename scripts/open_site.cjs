// Serves the built site (dist/, or the folder in DIST) and opens it in a headless browser. With SITE=<url> it opens the published site instead.
const http = require('http'), fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const ROOT = process.env.DIST || path.join(__dirname, '..', 'dist');
const SITE = process.env.SITE;
const TYPE = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.glb': 'model/gltf-binary', '.png': 'image/png', '.webp': 'image/webp', '.wasm': 'application/wasm', '.mp3': 'audio/mpeg' };

/** @returns {Promise<{page: import('playwright').Page, log: string[], close: () => Promise<void>}>} log: errors and warnings of the page */
exports.openSite = async (contextOptions) => {
  const server = http.createServer((q, r) => {
    const f = path.join(ROOT, path.normalize(decodeURIComponent(q.url.split('?')[0])).replace(/\/$/, '/index.html'));
    fs.readFile(f, (e, b) => { r.writeHead(e ? 404 : 200, { 'content-type': TYPE[path.extname(f)] || 'application/octet-stream' }); r.end(b); });
  });
  await new Promise((done) => { server.listen(0, done); });
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'], ...(SITE && process.env.HTTPS_PROXY && { proxy: { server: process.env.HTTPS_PROXY } }) });
  const page = await (await browser.newContext(contextOptions)).newPage();
  const log = [];
  page.on('pageerror', (e) => log.push(`pageerror ${e.message}`));
  page.on('console', (m) => { if (['error', 'warning'].includes(m.type()) && !/GPU stall|swiftshader/i.test(m.text())) log.push(m.text().slice(0, 200)); });
  await page.goto(`${SITE || `http://localhost:${server.address().port}/`}?debug`);
  // A script error before the page is ready ends the wait at once.
  await Promise.race([
    page.waitForFunction(() => window.k20, null, { timeout: 90000 }),
    new Promise((_, no) => { const t = setInterval(() => { const e = log.find((l) => l.startsWith('pageerror')); if (e) { clearInterval(t); no(new Error(e)); } }, 300); t.unref(); }),
  ]);
  return { page, log, close: async () => { await browser.close(); server.close(); } };
};
