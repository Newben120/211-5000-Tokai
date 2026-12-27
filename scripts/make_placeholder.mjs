// Writes simple stand-in models to assets/web/placeholder/ for testing the viewer controls.
// They carry the node names of CONTRACT.md and nothing else of the real train: plain grey, no livery, no lettering.
//   node scripts/make_placeholder.mjs
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import * as THREE from 'three';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';

// GLTFExporter reads its own blobs through FileReader, which Node does not have.
globalThis.FileReader ??= class {
  async readAsArrayBuffer(blob) {
    this.result = await blob.arrayBuffer();
    this.onloadend?.();
  }
};

const root = new URL('../', import.meta.url);
const read = async (path) => JSON.parse(await readFile(new URL(path, root)));
const formation = await read('data/formation.json');
const dimensions = await read('data/dimensions.json');
const displays = await read('data/displays.json');
const dim = Object.fromEntries(Object.entries(dimensions.values).map(([k, v]) => [k, v.value]));

const material = (name, color, extra = {}) => new THREE.MeshStandardMaterial({ name, color, roughness: 0.7, ...extra });
const mats = {
  body: material('mat_placeholder_body', 0x9a9a9a),
  door: material('mat_placeholder_door', 0x787878),
  dark: material('mat_placeholder_dark', 0x3c3c3c),
  wheel: material('mat_placeholder_wheel', 0x5a5a5a),
  display: material('mat_display_blank', 0x111111),
  head: material('mat_lens_head', 0xdddddd),
  tail: material('mat_lens_tail', 0x8a8a8a),
};

const node = (name, parent, position = [0, 0, 0]) => {
  const o = new THREE.Group();
  o.name = name;
  o.position.set(...position);
  parent?.add(o);
  return o;
};
const mesh = (name, geometry, mat, parent, position = [0, 0, 0]) => {
  const o = new THREE.Mesh(geometry, mat);
  o.name = name;
  o.position.set(...position);
  parent.add(o);
  return o;
};
const box = (...size) => new THREE.BoxGeometry(...size);

function display(name, parent, position, [w, h], yaw) {
  const g = new THREE.PlaneGeometry(w, h).rotateY(yaw);
  // CONTRACT.md: (0, 0) is the lower left corner in Blender, which glTF stores with v running downward.
  const uv = g.attributes.uv;
  for (let i = 0; i < uv.count; i++) uv.setY(i, 1 - uv.getY(i));
  mesh(name, g, mats.display, parent, position);
}

function addBody(car, parent) {
  const half = dim.bodyWidth / 2;
  const body = node('body', parent);
  mesh('shell', box(dim.bodyWidth - 0.16, dim.roofHeight - dim.floorHeight, car.bodyLength), mats.body, body, [0, (dim.roofHeight + dim.floorHeight) / 2, 0]);
  for (const [side, sign] of [['L', 1], ['R', -1]]) {
    dimensions.side.doorCentres.toSorted((a, b) => b - a).forEach((z, i) => {
      for (const [leaf, dir] of [['a', 1], ['b', -1]]) {
        const door = node(`door_${side}${i + 1}_${leaf}`, body, [0, 0, z]);
        mesh(`door_${side}${i + 1}_${leaf}_panel`, box(0.05, 1.83, 0.64), mats.door, door, [sign * (half - 0.05), 2.08, dir * 0.33]);
      }
    });
    const z = car.sideDisplay === 'roll-large' ? 8.95 : -3.98 * sign;
    display(`display_side_${side}`, body, [sign * (half + 0.01), 3.165, z], displays.types[car.sideDisplay].size, (sign * Math.PI) / 2);
  }
  if (!car.cab) return;
  const s = car.cab === 'front' ? 1 : -1;
  const face = (s * car.bodyLength) / 2 + s * 0.02;
  display(`display_front_${car.cab}`, body, [0, 3.405, face], displays.types.front.size, s > 0 ? 0 : Math.PI);
  for (const [side, x] of [['L', 1], ['R', -1]]) {
    const disc = (r) => new THREE.CylinderGeometry(r, r, 0.03, 24).rotateX(Math.PI / 2);
    mesh(`headlight_${car.cab}_${side}`, disc(0.07), mats.head, body, [x * 0.865, 1.735, face]);
    mesh(`taillight_${car.cab}_${side}`, disc(0.055), mats.tail, body, [x * 1.145, 1.735, face]);
  }
}

function addRunningGear(car, parent) {
  const r = dim.wheelDiameter / 2;
  for (const [i, sign] of [[1, 1], [2, -1]]) {
    const bogie = node(`bogie_${i}`, parent, [0, 0, (sign * dim.bogieCentres) / 2]);
    for (const x of [-1, 1]) mesh('frame', box(0.12, 0.2, dim.wheelbase + 0.5), mats.dark, bogie, [x * 0.95, 0.55, 0]);
    mesh('bolster', box(1.9, 0.18, 0.4), mats.dark, bogie, [0, 0.62, 0]);
    for (const [k, dir] of [[1, 1], [2, -1]]) {
      const axle = node(`axle_${k}`, bogie, [0, r, (dir * dim.wheelbase) / 2]);
      mesh('shaft', new THREE.CylinderGeometry(0.08, 0.08, 1.7, 16).rotateZ(Math.PI / 2), mats.wheel, axle);
      for (const x of [-1, 1]) {
        mesh('wheel', new THREE.CylinderGeometry(r, r, 0.12, 40).rotateZ(Math.PI / 2), mats.wheel, axle, [x * 0.56, 0, 0]);
        mesh('mark', box(0.13, r * 0.7, 0.05), mats.door, axle, [x * 0.56, r * 0.45, 0]); // makes the rotation visible
      }
    }
  }
  for (const [end, sign] of [['front', 1], ['rear', -1]]) {
    const coupler = node(`coupler_${end}`, parent, [0, 0.88, sign * 9.2]);
    mesh('head', box(0.26, 0.3, 0.8), mats.dark, coupler, [0, 0, sign * 0.4]);
  }
  mesh('boxes', box(2.4, 0.55, 5), mats.dark, node('underfloor', parent), [0, 0.8, 0]);
  mesh('aircon', box(1.8, 0.3, 2.4), mats.dark, node('roof', parent), [0, dim.airconTop - 0.15, 3]);
  mesh('floor', box(2.6, 0.04, 18), mats.dark, node('interior_provisional', parent), [0, dim.floorHeight + 0.04, 0]);
}

/** Single-arm linkage with its dimensions in the node extras, as read by src/vehicle/pantograph.js. */
function addPantograph(parent) {
  const link = {
    panto_L1: 1.056, panto_L2: 1.319, panto_crank: 0.163, panto_crank_angle: 2.6616, panto_rod_length: 0.6653,
    panto_A_y: 3.86, panto_A_z: 0, panto_B_y: 3.85, panto_B_z: 0.5271, panto_alpha_folded: 0.0698, panto_alpha_raised: 0.6042,
  };
  const pantograph = node('pantograph', parent, [0, 0, dimensions.roof.pantograph.z]);
  Object.assign(pantograph.userData, link);
  const lower = node('panto_lower', pantograph, [0, link.panto_A_y, link.panto_A_z]);
  mesh('arm', box(0.08, 0.05, link.panto_L1), mats.dark, lower, [0, 0, link.panto_L1 / 2]);
  const upper = node('panto_upper', lower, [0, 0, link.panto_L1]);
  mesh('arm', box(0.06, 0.04, link.panto_L2), mats.dark, upper, [0, 0, -link.panto_L2 / 2]);
  const pin = node('panto_pin', upper);
  pin.position.set(0, Math.sin(link.panto_crank_angle), Math.cos(link.panto_crank_angle)).multiplyScalar(-link.panto_crank);
  const rod = node('panto_rod', pantograph, [-0.065, link.panto_B_y, link.panto_B_z]);
  mesh('arm', box(0.03, 0.03, link.panto_rod_length), mats.dark, rod, [0, 0, link.panto_rod_length / 2]);
  const head = node('panto_head', upper, [0, 0, -link.panto_L2]);
  mesh('strip', box(1.6, 0.04, 0.3), mats.dark, head, [0, 0.06, 0]);
}

const out = new URL('assets/web/placeholder/', root);
await mkdir(out, { recursive: true });
for (const car of formation.cars) {
  const scene = new THREE.Scene();
  const parent = node(car.id, scene);
  parent.userData.placeholder = true;
  addBody(car, parent);
  addRunningGear(car, parent);
  if (car.pantographs) addPantograph(parent);
  const glb = await new GLTFExporter().parseAsync(scene, { binary: true });
  await writeFile(new URL(`${car.id}.glb`, out), Buffer.from(glb));
  console.log(`assets/web/placeholder/${car.id}.glb ${(glb.byteLength / 1024).toFixed(0)} KB`);
}
