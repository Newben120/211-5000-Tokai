// Turns the raw export (build/<id>.glb) into the web model (assets/web/<id>.glb).
// No shape is removed: static neighbours that share a material are joined and the numbers are Draco coded.
//   node scripts/pack.mjs [carId ...]              also packs build/<id>_interior.glb where it exists
import { existsSync, statSync } from 'node:fs';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, draco, join, prune } from '@gltf-transform/functions';
import draco3d from 'draco3dgltf';
import formation from '../data/formation.json' with { type: 'json' };

const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  'draco3d.encoder': await draco3d.createEncoderModule(), 'draco3d.decoder': await draco3d.createDecoderModule(),
});
const tris = (doc) => doc.getRoot().listNodes().reduce((n, o) => n + (o.getMesh()?.listPrimitives() ?? []).reduce((a, p) => a + (p.getIndices() ?? p.getAttribute('POSITION')).getCount() / 3, 0), 0);
const draws = (doc) => doc.getRoot().listNodes().reduce((n, o) => n + (o.getMesh()?.listPrimitives().length ?? 0), 0);
const materials = (doc) => new Set(doc.getRoot().listMeshes().flatMap((m) => m.listPrimitives().map((p) => p.getMaterial()?.getName())));
const ids = process.argv.slice(2);
for (const id of formation.cars.flatMap((c) => [c.id, `${c.id}_interior`])) {
  if (ids.length && !ids.some((i) => id.startsWith(i))) continue;
  if (id.endsWith('_interior') && !existsSync(`build/${id}.glb`)) continue;
  const from = `build/${id}.glb`, to = `assets/web/${id}.glb`;
  const doc = await io.read(from);
  const before = [tris(doc), draws(doc)];
  const named = materials(doc);
  await doc.transform(
    dedup({ keepUniqueNames: true }),               // the viewer tells materials apart by name, even if their numbers are the same
    join({ keepNamed: false, keepMeshes: false, filter: (n) => /^uf_/.test(n.getName()) }),
    prune({ keepLeaves: true, keepExtras: true, keepAttributes: true }),
    draco({ method: 'edgebreaker', quantizePosition: 16, quantizeNormal: 12, quantizeTexcoord: 14, quantizationVolume: 'mesh', encodeSpeed: 3, decodeSpeed: 7 }),
  );
  const lost = [...named].filter((n) => !materials(doc).has(n));
  if (lost.length) throw new Error(`${id}: materials lost: ${lost.join(', ')}`);
  await io.write(to, doc);
  if (tris(doc) !== before[0]) throw new Error(`${id}: ${before[0]} triangles became ${tris(doc)}`);
  console.log(`PACKED ${id} ${before[0]} tris, ${before[1]} -> ${draws(doc)} draws, ${(statSync(from).size / 1e6).toFixed(2)} -> ${(statSync(to).size / 1e6).toFixed(2)} MB`);
}
