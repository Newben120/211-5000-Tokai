import {
  BoxGeometry, BufferAttribute, BufferGeometry, CylinderGeometry, DataTexture, Float32BufferAttribute, Group, LinearFilter, LinearMipmapLinearFilter, Mesh,
  MeshStandardMaterial, NoColorSpace, RepeatWrapping, RGBAFormat, SRGBColorSpace,
} from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { random, stoneMaps } from './track.js';

// A plain platform as long as the train, not that of any real station. Usual measures of a platform for electric trains
// in Japan: 1.10 m above the rails, edge 1.56 m from the middle of the track, warning blocks from 0.8 m behind the edge.

export const PLATFORM = { top: 1.1, edge: 1.56, half: 42.5, depth: 5.2, fall: 0.01 };   // fall: the water runs off to the back
const COPING = 0.6;                      // slabs along the edge
const OVERHANG = 0.32;                   // of the slabs over the wall
const BLOCK = { from: 0.8, width: 0.4, pitch: 0.3 };
const GROUND_Y = -0.64;
const FENCE = 0.25;                      // room it takes at the back and the ends
const GONE = 150;                        // metres of travel after which it is out of sight

/** Blocks with 5 x 5 studs and, on the side away from the track, a bar: one block of 0.4 x 0.3 m. */
function warningBlock(size = 256) {
  const [w, h] = [size, size * 0.75];
  const height = new Float32Array(w * h);
  const rnd = random(5);
  for (let j = 0; j < h; j++) {
    for (let i = 0; i < w; i++) {
      const x = (i + 0.5) / w * BLOCK.width;                   // metres from the side of the track
      const z = (j + 0.5) / h * BLOCK.pitch;
      const cell = (v) => ((v / 0.3) * 5) % 1 - 0.5;
      const stud = x < 0.3 ? Math.hypot(cell(x), cell(z)) * 0.06 : 1;
      const bar = Math.abs(x - 0.35);
      const joint = Math.min(x, BLOCK.width - x, z, BLOCK.pitch - z);
      height[j * w + i] = Math.max(1 - Math.max(stud - 0.007, 0) / 0.005, 1 - Math.max(bar - 0.009, 0) / 0.005, 0) - (joint < 0.0025 ? 1.2 : 0);
    }
  }
  const color = new Uint8Array(w * h * 4);
  const normal = new Uint8Array(w * h * 4);
  const at = (i, j) => height[((j + h) % h) * w + ((i + w) % w)];
  for (let j = 0; j < h; j++) {
    for (let i = 0; i < w; i++) {
      const k = (j * w + i) * 4;
      const t = at(i, j) < 0 ? 0.5 : 0.93 + 0.05 * Math.min(at(i, j), 1) + (rnd() - 0.5) * 0.05;
      color.set([214 * t, 168 * t, 28 * t, 255], k);
      const n = [(at(i - 1, j) - at(i + 1, j)) * 0.9, (at(i, j - 1) - at(i, j + 1)) * 0.9, 1];
      const l = Math.hypot(...n);
      normal.set([...n.map((v) => (v / l * 0.5 + 0.5) * 255), 255], k);
    }
  }
  return [texture(color, w, h, SRGBColorSpace), texture(normal, w, h, NoColorSpace)];
}

function texture(data, w, h, colorSpace) {
  const t = new DataTexture(data, w, h, RGBAFormat);
  Object.assign(t, { colorSpace, wrapS: RepeatWrapping, wrapT: RepeatWrapping, magFilter: LinearFilter, minFilter: LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 8, needsUpdate: true });
  return t;
}

/** Cast concrete: fine grain, a few pores and faint stains that repeat with the tile. */
function concrete(size = 256) {
  const rnd = random(29);
  const data = new Uint8Array(size * size * 4);
  const waves = Array.from({ length: 9 }, () => [1 + Math.floor(rnd() * 5), Math.floor(rnd() * 5), rnd() * 6.28, 0.008]);
  for (let j = 0; j < size; j++) {
    for (let i = 0; i < size; i++) {
      let v = 0.93 + (rnd() - 0.5) * 0.09 - (rnd() < 0.006 ? 0.22 : 0);
      for (const [a, b, p, s] of waves) v += s * Math.sin(((a * i + b * j) / size) * 2 * Math.PI + p);
      data.set([178 * v, 173 * v, 163 * v, 255], (j * size + i) * 4);
    }
  }
  return texture(data, size, size, SRGBColorSpace);
}

/** Strip along the train between two points of the cross section. uv in metres divided by `tile`: u across, v along. */
function strip([x0, y0], [x1, y1], half, tile, step, shade) {
  const n = Math.max(1, Math.round((2 * half) / step));
  const across = Math.hypot(x1 - x0, y1 - y0);
  const position = [];
  const uv = [];
  const color = [];
  const index = [];
  for (let i = 0; i <= n; i++) {
    const z = -half + (2 * half * i) / n;
    for (const [x, y, u] of [[x0, y0, 0], [x1, y1, across]]) {
      position.push(x, y, z);
      uv.push(u / tile[0], z / tile[1]);
      const c = shade ? shade(i, u) : 1;
      color.push(c, c, c);
    }
    if (i < n) {
      const a = i * 2;
      index.push(a, a + 2, a + 1, a + 1, a + 2, a + 3);
    }
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new Float32BufferAttribute(position, 3));
  g.setAttribute('uv', new Float32BufferAttribute(uv, 2));
  g.setAttribute('color', new Float32BufferAttribute(color, 3));
  g.setIndex(index);
  g.computeVertexNormals();
  return g;
}

export class Platform {
  /** @param {{prepareMaterial?: (m: import('three').Material) => void}} [options] */
  constructor({ prepareMaterial } = {}) {
    this.group = new Group();
    this.group.name = 'platform';
    this.group.visible = false;
    this.side = null;
    this.travelled = 0;
    this.prepareMaterial = prepareMaterial;
  }

  /** @param {null | 'L' | 'R'} side the side of the train as in the car data: L = +x */
  setSide(side) {
    this.side = side;
    if (side && !this.built) this.#build();
    this.group.scale.x = side === 'R' ? -1 : 1;
    this.travelled = 0;
    this.scroll(0);
  }

  /** Where one can stand, while the train stands at the platform; side 1 = 山側 (+x), -1 = 海側. */
  get ground() {
    if (!this.side || this.travelled) return null;
    const { top, edge, half, depth, fall } = PLATFORM;
    return { side: this.side === 'R' ? -1 : 1, top, edge, fall, back: edge + depth - FENCE, half: half - FENCE };
  }

  /** The train leaves the platform behind. @param {number} distance metres travelled toward +z */
  scroll(distance) {
    this.travelled += distance;
    this.group.position.z = -this.travelled;
    this.group.visible = this.side !== null && Math.abs(this.travelled) < GONE;
  }

  /** The train stands again: a platform is there. @returns {boolean} whether something has changed */
  arrive() {
    if (!this.side || !this.travelled) return false;
    this.travelled = 0;
    this.scroll(0);
    return true;
  }

  /**
   * Not drawn where it would hide the train: with the camera in it or below its edge, or when somebody looks from that side at what is under the floor.
   * @param {import('three').Vector3} eye @param {import('three').Vector3 | null} target what the camera turns round
   */
  prepare(eye, target) {
    const beyond = (this.side === 'R' ? -eye.x : eye.x) > PLATFORM.edge - 0.1;
    const blocks = beyond && (eye.y < PLATFORM.top + 0.12 || (target !== null && target.y < PLATFORM.top && Math.abs(target.x) < PLATFORM.edge));
    this.group.visible = this.side !== null && Math.abs(this.travelled) < GONE && !blocks;
  }

  #build() {
    this.built = true;
    const { top, edge, half, depth, fall: slope } = PLATFORM;
    const [asphalt, asphaltNormal] = stoneMaps(512, 72, 19, [[104, 102, 99], [96, 95, 93], [112, 109, 105], [88, 87, 86]], 0.5);
    const slab = concrete();
    const [block, blockNormal] = warningBlock();
    this.textures = [asphalt, asphaltNormal, slab, block, blockNormal];
    const make = (name, options) => {
      const m = new MeshStandardMaterial({ name: `platform_${name}`, roughness: 0.92, ...options });
      this.prepareMaterial?.(m);
      return m;
    };
    const m = {
      asphalt: make('asphalt', { map: asphalt, normalMap: asphaltNormal, vertexColors: true }),
      slab: make('slab', { map: slab, vertexColors: true }),
      wall: make('wall', { color: 0xc4c0b6, map: slab, vertexColors: true }),
      block: make('block', { map: block, normalMap: blockNormal, roughness: 0.7 }),
      steel: make('fence', { color: 0xc9ccca, roughness: 0.55, metalness: 0.1 }),
    };
    m.asphalt.normalScale.setScalar(0.5);
    this.materials = Object.values(m);
    const add = (geometries, material, cast = false) => {
      const g = geometries.length > 1 ? mergeGeometries(geometries) : geometries[0];
      const mesh = new Mesh(g, material);
      mesh.receiveShadow = true;
      mesh.castShadow = cast;
      this.group.add(mesh);
    };

    const rnd = random(41);
    const patches = Array.from({ length: 200 }, () => 0.93 + rnd() * 0.12);
    const worn = (i) => patches[i % 200];
    const fall = (x) => top - slope * (x - edge);
    const at = (d) => [edge + d, fall(edge + d)];
    const { from, width, pitch } = BLOCK;
    const back = edge + depth;
    add([strip(at(COPING), at(from), half, [0.7, 0.7], 2, worn), strip(at(from + width), at(depth), half, [0.7, 0.7], 2, worn)], m.asphalt);
    // slabs of 1 m along the edge, each with its own shade
    const slabs = [];
    const count = Math.round(2 * half);
    for (let i = 0; i < count; i++) {
      const g = new BoxGeometry(COPING - 0.004, 0.16, 1 - 0.006).translate(edge + COPING / 2, top - 0.08, -half + i + 0.5);
      const c = 0.9 + rnd() * 0.14;
      g.setAttribute('color', new BufferAttribute(new Float32Array(g.attributes.position.count * 3).fill(c), 3));
      slabs.push(g);
    }
    add(slabs, m.slab, true);
    add([strip(at(from), at(from + width), half, [width, pitch], 85)], m.block);
    const wallX = edge + OVERHANG;
    const low = [wallX, GROUND_Y];
    add([
      strip(low, [wallX, top - 0.15], half, [0.7, 0.7], 2, worn),
      strip([back, fall(back)], [back, GROUND_Y], half, [0.7, 0.7], 2, worn),
    ], m.wall, true);
    // ends of the bank
    const ends = [];
    for (const s of [-1, 1]) {
      const g = new BufferGeometry();
      const p = [[wallX, GROUND_Y], [back, GROUND_Y], [back, fall(back)], [wallX, fall(wallX) - 0.02]];
      const order = s > 0 ? [0, 1, 2, 0, 2, 3] : [0, 2, 1, 0, 3, 2];
      g.setAttribute('position', new Float32BufferAttribute(p.flatMap(([x, y]) => [x, y, s * half]), 3));
      g.setAttribute('uv', new Float32BufferAttribute(p.flatMap(([x, y]) => [x / 0.7, y / 0.7]), 2));
      g.setAttribute('color', new Float32BufferAttribute(new Float32Array(12).fill(1), 3));
      g.setIndex(order);
      g.computeVertexNormals();
      ends.push(g);
    }
    add(ends, m.wall);
    // fence at the back and round both ends
    const parts = [];
    const x = back - 0.12;
    const y = fall(x);
    const span = half - 0.12;
    const posts = 42;
    for (let i = 0; i <= posts; i++) parts.push(new BoxGeometry(0.05, 1.12, 0.05).translate(x, y + 0.56, -span + (2 * span * i) / posts));
    for (const h of [0.35, 0.72, 1.1]) parts.push(new CylinderGeometry(0.021, 0.021, 2 * span, 10).rotateX(Math.PI / 2).translate(x, y + h, 0));
    const inner = edge + 1.35;
    for (const s of [-1, 1]) {
      for (const h of [0.35, 0.72, 1.1]) parts.push(new CylinderGeometry(0.021, 0.021, x - inner, 10).rotateZ(Math.PI / 2).translate((x + inner) / 2, y + h, s * span));
      for (const px of [inner, (x + inner) / 2]) parts.push(new BoxGeometry(0.05, 1.12, 0.05).translate(px, fall(px) + 0.56, s * span));
    }
    add(parts, m.steel);
  }

  dispose() {
    this.group.removeFromParent();
    this.group.traverse((o) => o.geometry?.dispose());
    this.materials?.forEach((x) => x.dispose());
    this.textures?.forEach((x) => x.dispose());
  }
}
