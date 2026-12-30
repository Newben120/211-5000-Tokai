// Saves the comparison views of the built site as JPEG, panels hidden.
//   npm run build && node scripts/capture.cjs <outDir> [cabs|front|rear|light]      without a group: all, one after the other
const fs = require('fs'), path = require('path');
const { openSite } = require('./open_site.cjs');

const CAR_VIEWS = ['side-r', 'side-l', 'roof', 'under-r', 'under-l', 'under-below', 'bogie-front', 'bogie-rear', 'display-side-r', 'display-side-l'];
const cars = (...ids) => ids.flatMap((id) => [...CAR_VIEWS, id.startsWith('kuha') ? 'coupler-front' : 'coupler-rear'].map((v) => [v, id, 'neutral']));
const cabs = (...lighting) => ['front', 'rear'].flatMap((end) => lighting.map((l) => [`cab-${end}-oblique`, null, l]));
// [view, car or null for the whole set, lighting]
const GROUPS = {
  cabs: [...['front', 'rear'].flatMap((end) => ['face', 'display'].map((v) => [`cab-${end}-${v}`, null, 'neutral'])), ...cabs('neutral', 'day'),
    ['side-r', null, 'neutral'], ['side-l', null, 'neutral'], ['roof', null, 'day'], ['oblique', null, 'day']],
  front: cars('kumoha211-5046', 'moha210-5046'),
  rear: cars('saha211-5003', 'kuha210-5315'),
  light: [...cabs('dusk', 'night'), ['oblique', null, 'dusk'], ['oblique', null, 'night'],
    ...['kumoha211-5046', 'saha211-5003', 'kuha210-5315'].map((id) => ['display-side-l', id, 'night'])],
};

async function main() {
  const [out, group] = process.argv.slice(2);
  if (!out || (group && !GROUPS[group])) throw new Error(`usage: capture.cjs <outDir> [${Object.keys(GROUPS).join('|')}]`);
  fs.mkdirSync(out, { recursive: true });
  const { page, close } = await openSite({ viewport: { width: 1280, height: 720 }, reducedMotion: 'reduce' });
  await page.keyboard.press('KeyH');
  await page.waitForTimeout(3000); // the hint about the hidden panels fades
  for (const [view, car, lighting] of group ? GROUPS[group] : Object.values(GROUPS).flat()) {
    await page.evaluate(([v, c, l]) => {
      const { viewer, formation } = window.k20;
      viewer.setLighting(l);
      viewer.applyView(v, c && formation.car(c), { animate: false });
    }, [view, car, lighting]);
    await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(out, `${car ?? 'k20'}_${view}_${lighting}.jpg`), type: 'jpeg', quality: 84, timeout: 60000 });
  }
  await close();
}
main().catch((e) => { console.error(e.message); process.exit(1); });
