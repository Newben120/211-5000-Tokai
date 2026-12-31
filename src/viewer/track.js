import {
  BoxGeometry, BufferGeometry, CircleGeometry, Color, DataTexture, Euler, Float32BufferAttribute, Group, IcosahedronGeometry,
  InstancedMesh, LinearFilter, LinearMipmapLinearFilter, Matrix4, Mesh, MeshStandardMaterial, NoColorSpace, RepeatWrapping, RGBAFormat,
  SRGBColorSpace, Vector3,
} from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

// Plain ballasted track, separate from the vehicle. Rail top is y = 0 and the gauge is measured between the rail heads.

const GAUGE = 1.067;
const RAIL_STEP = 3;
const HEAD = 0.065; // 50 kg/m rail
const RAIL_HEIGHT = 0.153;
const PITCH = 0.6; // sleeper spacing
const TILE = 2.4; // ballast texture size; a multiple of PITCH so the track can scroll by one tile unnoticed
const LENGTH = 408;
const BALLAST_Y = -0.205;
const GROUND_Y = -0.62;
const NEAR_TILES = 7; // tiles with loose stones in close views

/** Small deterministic generator, so every visit shows the same stones. */
export function random(seed) {
  let s = seed;
  return () => {
    s = (s + 0x6d2b79f5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Tiling crushed-stone colour and normal maps: many-sided stones laid over each other in random order. */
export function stoneMaps(size, cells, seed, tints, contrast = 1) {
  const rnd = random(seed);
  const height = new Float32Array(size * size);
  const tone = new Float32Array(size * size * 3).fill(0.42 - 0.18 * contrast);
  const cell = size / cells;
  const count = Math.round(cells * cells * 2.1);
  for (let n = 0; n < count; n++) {
    const cx = rnd() * size;
    const cy = rnd() * size;
    const radius = cell * (0.5 + rnd() * 0.42);
    const turn = rnd() * Math.PI * 2;
    const sides = 5 + Math.floor(rnd() * 3);
    const planes = Array.from({ length: sides }, (_, i) => {
      const a = turn + ((i + (rnd() - 0.5) * 0.7) / sides) * Math.PI * 2;
      return [Math.cos(a), Math.sin(a), radius * (0.62 + rnd() * 0.38)];
    });
    const tint = tints[Math.floor(rnd() * tints.length)];
    const light = 1 + (rnd() * 0.5 - 0.28) * contrast;
    const tx = (rnd() - 0.5) * 0.9;
    const ty = (rnd() - 0.5) * 0.9;
    const base = 0.35 + (n / count) * 0.5;
    const reach = Math.ceil(radius);
    for (let j = -reach; j <= reach; j++) {
      for (let i = -reach; i <= reach; i++) {
        let inside = Infinity;
        for (const [px, py, d] of planes) inside = Math.min(inside, d - (px * i + py * j));
        if (inside <= 0) continue;
        const at = ((Math.round(cy + j) + size) % size) * size + ((Math.round(cx + i) + size) % size);
        const rim = Math.min(inside / (radius * 0.38), 1);
        height[at] = base + ((i * tx + j * ty) / radius) * 0.3 + rim * 0.34;
        const grain = light * (0.9 + 0.1 * rim + (rnd() - 0.5) * 0.12 * contrast);
        for (let c = 0; c < 3; c++) tone[at * 3 + c] = (tint[c] / 255) * grain;
      }
    }
  }
  const at = (x, y) => height[((y + size) % size) * size + ((x + size) % size)];
  const color = new Uint8Array(size * size * 4);
  const normal = new Uint8Array(size * size * 4);
  const toByte = (v) => Math.max(0, Math.min(255, Math.round(v * 255)));
  const r = Math.max(2, Math.round(cell * 0.28));
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const k = (y * size + x) * 4;
      const h = at(x, y);
      // Stones that lie lower than their surroundings are shaded by them.
      const around = (at(x - r, y) + at(x + r, y) + at(x, y - r) + at(x, y + r)) / 4;
      const shade = 1 - Math.min(Math.max((around - h) * 1.5, 0), 0.75) * contrast;
      for (let c = 0; c < 3; c++) color[k + c] = toByte(tone[(k / 4) * 3 + c] * shade);
      color[k + 3] = 255;
      const dx = (at(x - 1, y) - at(x + 1, y)) * cell * 0.24;
      const dy = (at(x, y - 1) - at(x, y + 1)) * cell * 0.24;
      const l = 1 / Math.hypot(dx, dy, 1);
      normal[k] = toByte(dx * l * 0.5 + 0.5);
      normal[k + 1] = toByte(dy * l * 0.5 + 0.5);
      normal[k + 2] = toByte(l * 0.5 + 0.5);
      normal[k + 3] = 255;
    }
  }
  return [color, normal].map((data, i) => {
    const t = new DataTexture(data, size, size, RGBAFormat);
    t.colorSpace = i === 0 ? SRGBColorSpace : NoColorSpace;
    t.wrapS = t.wrapT = RepeatWrapping;
    t.minFilter = LinearMipmapLinearFilter;
    t.magFilter = LinearFilter;
    t.generateMipmaps = true;
    t.anisotropy = 8;
    t.needsUpdate = true;
    return t;
  });
}

/** Loose stones for close views: one tile of the bed, repeated around the camera target. */
function looseStones(count, tints, surface) {
  const rnd = random(23);
  const shapes = Array.from({ length: 6 }, () => {
    const g = new IcosahedronGeometry(1, 0);
    const p = g.attributes.position;
    // Corners shared by several faces must move together.
    const moved = new Map();
    for (let i = 0; i < p.count; i++) {
      const key = [p.getX(i), p.getY(i), p.getZ(i)].map((v) => v.toFixed(3)).join();
      if (!moved.has(key)) moved.set(key, 0.72 + rnd() * 0.5);
      const k = moved.get(key);
      p.setXYZ(i, p.getX(i) * k, p.getY(i) * k * 0.72, p.getZ(i) * k);
    }
    return g;
  });
  const n = shapes[0].attributes.position.count;
  const position = new Float32Array(count * n * 3);
  const color = new Float32Array(count * n * 3);
  const v = new Vector3();
  const turn = new Euler();
  const tint = new Color();
  for (let s = 0; s < count; s++) {
    const radius = 0.017 + rnd() * 0.017;
    let x;
    let z;
    do {
      x = (rnd() * 2 - 1) * 2.55;
      z = rnd() * TILE;
    } while ((Math.abs(x) < 1.04 && Math.abs(((z / PITCH) % 1) - 0.5) * PITCH < 0.15) || Math.abs(Math.abs(x) - (GAUGE + HEAD) / 2) < 0.1);
    const y = surface(x) + radius * (rnd() * 0.5 - 0.1);
    turn.set((rnd() - 0.5) * 1.2, rnd() * 6.28, (rnd() - 0.5) * 1.2);
    const [r, g, b] = tints[Math.floor(rnd() * tints.length)];
    tint.setRGB(r / 255, g / 255, b / 255, SRGBColorSpace).multiplyScalar(0.72 + rnd() * 0.6);
    const shape = shapes[s % shapes.length].attributes.position;
    for (let i = 0; i < n; i++) {
      v.fromBufferAttribute(shape, i).multiplyScalar(radius).applyEuler(turn);
      position.set([v.x + x, v.y + y, v.z + z], (s * n + i) * 3);
      color.set([tint.r, tint.g, tint.b], (s * n + i) * 3);
    }
  }
  shapes.forEach((g) => g.dispose());
  const g = new BufferGeometry();
  g.setAttribute('position', new Float32BufferAttribute(position, 3));
  g.setAttribute('color', new Float32BufferAttribute(color, 3));
  g.computeVertexNormals();
  return g;
}

/** Extrude an open or closed (x, y) outline along z. UV is metres / tile. */
function extrude(points, { zStep = LENGTH, jitter = null, closed = false } = {}) {
  const pts = closed ? [...points, points[0]] : points;
  const run = [0];
  for (let i = 1; i < pts.length; i++) run.push(run[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  const rows = Math.round(LENGTH / zStep);
  const position = [];
  const uv = [];
  const index = [];
  for (let r = 0; r <= rows; r++) {
    const z = -LENGTH / 2 + r * zStep;
    pts.forEach(([x, y], i) => {
      position.push(x, y + (jitter ? jitter(i, r) : 0), z);
      uv.push(run[i] / TILE, z / TILE);
    });
  }
  const n = pts.length;
  for (let r = 0; r < rows; r++) {
    for (let i = 0; i < n - 1; i++) {
      const a = r * n + i;
      index.push(a, a + n, a + 1, a + 1, a + n, a + n + 1);
    }
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new Float32BufferAttribute(position, 3));
  g.setAttribute('uv', new Float32BufferAttribute(uv, 2));
  g.setIndex(index);
  return g;
}

function flat(geometry) {
  const g = geometry.toNonIndexed();
  g.computeVertexNormals();
  geometry.dispose();
  return g;
}

function railGeometry() {
  const h = HEAD / 2;
  const top = [[-0.024, 0], [0.024, 0]];
  // Outline of a 50 kg/m rail, clockwise from the head so that faces point outward.
  const rest = [
    [0.024, 0], [h - 0.003, -0.002], [h, -0.009], [h, -0.034], [0.0085, -0.046], [0.0075, -0.075], [0.0085, -0.122],
    [0.0635, -0.141], [0.0635, -RAIL_HEIGHT], [-0.0635, -RAIL_HEIGHT], [-0.0635, -0.141], [-0.0085, -0.122],
    [-0.0075, -0.075], [-0.0085, -0.046], [-h, -0.034], [-h, -0.009], [-h + 0.003, -0.002], [-0.024, 0],
  ];
  // Short pieces: the 3 mm wide faces shine through the cars as a dotted line when they run the whole length.
  return { head: flat(extrude(top, { zStep: RAIL_STEP })), body: flat(extrude(rest, { zStep: RAIL_STEP })) };
}

function sleeperGeometry() {
  const g = new BoxGeometry(2, 0.17, 0.27, 8, 1, 1);
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i);
    const upper = p.getY(i) > 0;
    // Concrete sleeper: narrower on top, slightly waisted in the middle and level under the rails.
    const middle = Math.max(0, 1 - Math.abs(x) / 0.35);
    if (upper) {
      p.setZ(i, p.getZ(i) * 0.72);
      p.setY(i, p.getY(i) - middle * 0.025);
      p.setX(i, x * 0.985);
    }
  }
  return flat(g);
}

function fasteningGeometry() {
  const parts = [new BoxGeometry(0.16, 0.008, 0.17)];
  for (const s of [-1, 1]) {
    parts.push(new BoxGeometry(0.05, 0.022, 0.07).rotateZ(-0.25 * s).translate(0.078 * s, 0.018, 0));
    parts.push(new BoxGeometry(0.026, 0.03, 0.026).translate(0.09 * s, 0.032, 0));
  }
  const g = mergeGeometries(parts);
  parts.forEach((x) => x.dispose());
  return g;
}

export class Track {
  /** @param {{textureSize?: number, stones?: number, prepareMaterial?: (m: import('three').Material) => void}} [options] */
  constructor({ textureSize = 1024, stones = 2600, prepareMaterial } = {}) {
    this.group = new Group();
    this.group.name = 'track';
    this.moving = new Group();
    this.group.add(this.moving);
    this.offset = 0;

    const tints = [[146, 139, 131], [134, 126, 118], [156, 149, 141], [124, 113, 104], [140, 127, 113], [116, 112, 108]];
    const [stoneColor, stoneNormal] = stoneMaps(textureSize, 44, 7, tints);
    const [soilColor, soilNormal] = stoneMaps(textureSize / 2, 60, 11, [[134, 129, 120], [128, 123, 114], [138, 132, 122], [124, 118, 109]], 0.45);
    for (const t of [soilColor, soilNormal]) t.repeat.setScalar(640 / TILE);
    this.textures = [stoneColor, stoneNormal, soilColor, soilNormal];
    const m = {
      ballast: new MeshStandardMaterial({ name: 'track_ballast', map: stoneColor, normalMap: stoneNormal, roughness: 0.95 }),
      soil: new MeshStandardMaterial({ name: 'track_soil', map: soilColor, normalMap: soilNormal, roughness: 1 }),
      concrete: new MeshStandardMaterial({ name: 'track_concrete', color: 0x928c81, roughness: 0.88 }),
      rail: new MeshStandardMaterial({ name: 'track_rail_side', color: 0x574439, roughness: 0.82, metalness: 0.25 }),
      head: new MeshStandardMaterial({ name: 'track_rail_head', color: 0xb9bab9, roughness: 0.24, metalness: 1 }),
      fastening: new MeshStandardMaterial({ name: 'track_fastening', color: 0x4a3a30, roughness: 0.8, metalness: 0.3 }),
      stones: new MeshStandardMaterial({ name: 'track_stones', vertexColors: true, roughness: 0.95 }),
    };
    m.ballast.normalScale.setScalar(1.1);
    m.soil.normalScale.setScalar(0.35);
    this.materials = Object.values(m);
    this.materials.forEach((x) => prepareMaterial?.(x));

    // Ballast bed. The jitter repeats every tile along z, so scrolling by one tile is seamless.
    const profile = [[-3.1, GROUND_Y - 0.02], [-2.5, -0.46], [-1.95, -0.24], [-1.6, BALLAST_Y], [-1.05, BALLAST_Y], [-0.72, BALLAST_Y - 0.01],
      [-0.4, BALLAST_Y - 0.004], [0, BALLAST_Y - 0.004], [0.4, BALLAST_Y - 0.004], [0.72, BALLAST_Y - 0.01], [1.05, BALLAST_Y], [1.6, BALLAST_Y],
      [1.95, -0.24], [2.5, -0.46], [3.1, GROUND_Y - 0.02]];
    const rnd = random(3);
    const rowsPerTile = 8;
    const noise = Array.from({ length: profile.length * rowsPerTile }, () => (rnd() - 0.5) * 0.028);
    const bed = extrude(profile, { zStep: TILE / rowsPerTile, jitter: (i, r) => noise[(r % rowsPerTile) * profile.length + i] });
    bed.computeVertexNormals();
    this.#mesh(bed, m.ballast, this.moving);

    const ground = new CircleGeometry(320, 64).rotateX(-Math.PI / 2).translate(0, GROUND_Y, 0);
    this.#mesh(ground, m.soil, this.moving);

    const rails = railGeometry();
    for (const s of [-1, 1]) {
      const x = s * (GAUGE + HEAD) / 2;
      this.#mesh(rails.body, m.rail, this.group).position.x = x;
      this.#mesh(rails.head, m.head, this.group).position.x = x;
    }

    const count = Math.round(LENGTH / PITCH);
    const sleepers = new InstancedMesh(sleeperGeometry(), m.concrete, count);
    const fastenings = new InstancedMesh(fasteningGeometry(), m.fastening, count * 2);
    const matrix = new Matrix4();
    const tint = new Color();
    for (let i = 0; i < count; i++) {
      const z = -LENGTH / 2 + (i + 0.5) * PITCH;
      sleepers.setMatrixAt(i, matrix.makeTranslation(0, -RAIL_HEIGHT - 0.012 - 0.085, z));
      // Four shades in turn: one ballast tile holds four sleepers, so scrolling stays seamless.
      sleepers.setColorAt(i, tint.setScalar([1, 0.93, 0.97, 0.9][i % 4]));
      for (const s of [0, 1]) {
        fastenings.setMatrixAt(i * 2 + s, matrix.makeTranslation((s ? 1 : -1) * (GAUGE + HEAD) / 2, -RAIL_HEIGHT - 0.006, z));
      }
    }
    const surface = (x) => {
      const i = Math.max(profile.findIndex((p) => p[0] >= x), 1);
      const [[x0, y0], [x1, y1]] = [profile[i - 1], profile[i]];
      return y0 + ((y1 - y0) * (x - x0)) / (x1 - x0);
    };
    this.stones = new InstancedMesh(looseStones(stones, tints, surface), m.stones, NEAR_TILES);
    this.stones.visible = false;
    for (const x of [sleepers, fastenings, this.stones]) {
      x.receiveShadow = true;
      x.frustumCulled = false;
      this.moving.add(x);
    }
    this.instanced = [sleepers, fastenings, this.stones];
  }

  /** @param {number} tiles how many tiles of loose stones to draw around the camera, odd */
  setStones(tiles) {
    this.stones.count = Math.min(tiles, NEAR_TILES);
    this.detailTile = undefined;
  }

  /** Lay the loose stones around a position on the track; null removes them (distant views do not resolve them). */
  setDetail(z) {
    this.stones.visible = z !== null;
    if (z === null) return;
    const { count } = this.stones;
    const first = Math.round(z / TILE) - (count - 1) / 2;
    if (first === this.detailTile) return;
    this.detailTile = first;
    const matrix = new Matrix4();
    // Tiles start on a sleeper boundary, as LENGTH is a multiple of TILE counted from the end of the track.
    for (let i = 0; i < count; i++) this.stones.setMatrixAt(i, matrix.makeTranslation(0, 0, (first + i) * TILE));
    this.stones.instanceMatrix.needsUpdate = true;
  }

  #mesh(geometry, material, parent) {
    const mesh = new Mesh(geometry, material);
    mesh.receiveShadow = true;
    parent.add(mesh);
    return mesh;
  }

  /** Move the track bed under the standing train. @param {number} distance metres travelled toward +z */
  scroll(distance) {
    this.offset = (this.offset + distance) % TILE;
    this.moving.position.z = -this.offset;
  }

  dispose() {
    this.group.removeFromParent();
    const geometries = new Set();
    this.group.traverse((o) => o.geometry && geometries.add(o.geometry));
    geometries.forEach((g) => g.dispose());
    this.instanced.forEach((x) => x.dispose());
    this.materials.forEach((x) => x.dispose());
    this.textures.forEach((x) => x.dispose());
  }
}
