// Saves the signs that the viewer draws as images for the offline renders (blender/render.py).
//   node scripts/export_signs.mjs [service] [destination]      e.g. local nagoya; default: the start setting of displays.json
// Needs Playwright with Chromium.
import { writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { execSync } from 'node:child_process';
import { createServer } from 'vite';

const FILES = { 'roll-narrow': 'narrow', 'roll-large': 'large', 'led-3color': 'led', front: 'front' };
const root = new URL('..', import.meta.url);
const load = createRequire(`${execSync('npm root -g').toString().trim()}/`);
const { chromium } = load('playwright');

const server = await createServer({ root: root.pathname, logLevel: 'error', server: { port: 0 } });
await server.listen();
const browser = await chromium.launch();
try {
  const page = await browser.newPage();
  const base = server.resolvedUrls.local[0];
  await page.route('**/blank', (r) => r.fulfill({ contentType: 'text/html', body: '<!doctype html>' }));
  await page.goto(`${base}blank`);
  const images = await page.evaluate(async ({ types, service, destination }) => {
    const { DisplaySet } = await import('/src/vehicle/displays.js');
    const signs = new DisplaySet(await (await fetch('/data/displays.json')).json());
    if (service) signs.setServiceType(service, { animate: false });
    if (destination) signs.setDestination(destination, { animate: false });
    return types.map((t) => signs.sign(t).glowCanvas.toDataURL('image/png'));
  }, { types: Object.keys(FILES), service: process.argv[2], destination: process.argv[3] });
  await Promise.all(Object.values(FILES).map((name, i) => writeFile(new URL(`assets/textures/sign_${name}.png`, root), Buffer.from(images[i].split(',')[1], 'base64'))));
} finally {
  await browser.close();
  await server.close();
}
