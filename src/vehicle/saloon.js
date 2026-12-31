import {
  CanvasTexture, Color, CustomBlending, InstancedBufferAttribute, InstancedMesh, LinearMipmapLinearFilter, Matrix3, Matrix4, NoColorSpace, OneFactor,
  OneMinusSrcAlphaFactor, RepeatWrapping, SRGBColorSpace, TextureLoader, Vector2, Vector3,
} from 'three';
import { loadCarModel, VehicleLoadError } from './glb.js';
import { StrapSway } from './straps.js';

// Saloon of one car: its own model, light that was computed beforehand, and tiling surface details.
// Radiance of a surface = albedo x (lamp light x lamp level + daylight x day level); a level of 1 lights the
// average surface with radiance 1. See blender/bake_interior.py for how the two lights are stored.

const LAMP_GLOW = new Color(1, 0.965, 0.87);
/** The room for reflections, in the frame of the car. */
const ROOM = { min: new Vector3(-1.4, 1.18, -8.25), max: new Vector3(1.4, 3.465, 9.5) };

/** Surface detail per material: tile, colour multipliers at tone 0 and 1, strength of the relief, and roughness gained per tone; wax = roughness and strength of the reflections on a polished floor (N1). */
const LOOK = {
  im_wall: { tile: 'wall', far: 0.4, lo: [0.9, 0.9, 0.89], hi: [1.1, 1.1, 1.11], bump: 0.5, rough: 0.1 },
  im_door: { tile: 'wall', far: 0.4, lo: [0.9, 0.9, 0.89], hi: [1.1, 1.1, 1.11], bump: 0.5, rough: 0.1 },
  im_ceiling: { tile: 'wall', far: 0.4, lo: [0.96, 0.96, 0.95], hi: [1.04, 1.04, 1.05], bump: 0.15, rough: 0.06 },
  im_ceiling_mid: { tile: 'wall', far: 0.4, lo: [0.96, 0.96, 0.95], hi: [1.04, 1.04, 1.05], bump: 0.15, rough: 0.06 },
  im_board: { tile: 'wall', lo: [0.95, 0.95, 0.95], hi: [1.05, 1.05, 1.05], bump: 0.2, rough: 0.06 },
  im_lid: { tile: 'wall', lo: [0.95, 0.95, 0.95], hi: [1.05, 1.05, 1.05], bump: 0.2, rough: 0.06 },
  im_frame: { tile: 'wall', lo: [0.94, 0.94, 0.93], hi: [1.06, 1.06, 1.07], bump: 0.2, rough: 0.06 },
  im_floor_red: { tile: 'floor', far: 0.25, lo: [0.72, 0.72, 0.72], hi: [1.36, 1.36, 1.36], bump: 0.7, rough: -0.22, wax: [0.05, 1.5] },
  im_floor_olive: { tile: 'floor', far: 0.25, lo: [0.72, 0.72, 0.72], hi: [1.36, 1.36, 1.36], bump: 0.7, rough: -0.22, wax: [0.05, 1.5] },
  im_mat_yellow: { tile: 'mat', lo: [0.34, 0.3, 0.42], hi: [1.35, 1.35, 1.3], bump: 1 },
  im_moquette: { tile: 'moquette', lo: [0.55, 0.45, 0.45], hi: [1.6, 1.85, 1.8], bump: 0.7, pile: 0.8, blend: true, seat: [[0.58, 0.46, 0.55], [1.45, 1.78, 1.85]] },
  im_moquette_priority: { tile: 'priority', lo: [0.94, 0.86, 0.8], hi: [1.25, 1.95, 2.1], bump: 0.7, pile: 0.6, blend: true, seat: [[0.70, 0.66, 1.3], [1.22, 1.62, 3.6]] },
  im_kick: { tile: 'perforated', lo: [0.02, 0.02, 0.02], hi: [1.1, 1.1, 1.1], bump: 0.6, metal: true },
  im_steel: { tile: 'steel', far: 0.4, lo: [0.86, 0.86, 0.86], hi: [1.12, 1.12, 1.12], bump: 1, rough: 0.12 },
  im_steel_dark: { tile: 'steel', far: 0.4, lo: [0.86, 0.86, 0.86], hi: [1.12, 1.12, 1.12], bump: 1, rough: 0.12 },
  im_kick_plain: { tile: 'steel', far: 0.4, lo: [0.86, 0.86, 0.86], hi: [1.12, 1.12, 1.12], bump: 1, rough: 0.12 },
};

const VERTEX_DECL = /* glsl */ `#include <common>
attribute vec2 lightUv;
uniform mat4 carInverse;
varying vec2 vLightUv, vSeat;
varying vec3 vCar, vTile, vTileN;`;
const VERTEX_MAIN = /* glsl */ `#include <project_vertex>
{
  vec4 q = vec4(transformed, 1.0);
  #ifdef USE_INSTANCING
  q = instanceMatrix * q;
  #endif
  vCar = (carInverse * modelMatrix * q).xyz;
  vTile = transformed;                      // details stick to a door leaf that moves
  vTileN = objectNormal;
  vLightUv = lightUv;
  vSeat = uv;
}`;
const FRAGMENT_DECL = /* glsl */ `#include <common>
varying vec2 vLightUv, vSeat;
varying vec3 vCar, vTile, vTileN;
uniform mat4 carInverse;
float relief = 0.0;                         // light gained or lost on a slope that the baked light does not know
uniform mat3 probeTurn;
uniform vec3 probeAt, roomMin, roomMax, lampLevel, dayLevel;
uniform vec2 lightScale;
uniform float probeOn;
#ifdef LIGHT_PICTURE
uniform sampler2D lampMap, dayMap;
#endif
#ifdef SEAT
uniform sampler2D seatMap;                  // slopes and tone of one cover, four side by side
uniform vec3 seatLo, seatHi;
vec3 seatTexel;
#endif
#ifdef DETAIL
uniform sampler2D detailMap;
uniform vec4 detail;                        // 1 / tile size, relief, roughness per tone, pile
uniform vec3 toneLo, toneHi;
vec3 tileTexel, tileA, tileB;
vec3 tileAt(vec2 p, vec2 dx, vec2 dy) {
  vec3 t = textureGrad(detailMap, p * detail.x, dx * detail.x, dy * detail.x).rgb;
  // the same picture, turned and far larger, breaks up the repetition
  float far = texture2D(detailMap, mat2(0.8, 0.6, -0.6, 0.8) * p * detail.x * 0.093).b;
  return vec3(t.rg * 2.0 - 1.0, t.b + (far - TONE_MEAN) * TONE_FAR);
}
#endif`;

// The car's own frame gives the plane of a tile: floor (z, x), sides (z, y), ends (x, y).
const DETAIL_COLOR = /* glsl */ `#include <color_fragment>
#ifdef DETAIL
{
  vec3 n = abs(vTileN), dx = dFdx(vTile), dy = dFdy(vTile);
  if (n.z > max(n.x, n.y)) {
    tileTexel = tileAt(vTile.xy, dx.xy, dy.xy); tileA = vec3(1.0, 0.0, 0.0); tileB = vec3(0.0, 1.0, 0.0);
  } else {
    #ifdef DETAIL_BLEND
    float k = smoothstep(0.35, 0.65, n.y / (n.x + n.y));
    #else
    float k = step(n.x, n.y);
    #endif
    vec3 a = k < 1.0 ? tileAt(vTile.zy, dx.zy, dy.zy) : vec3(0.0), b = k > 0.0 ? tileAt(vTile.zx, dx.zx, dy.zx) : vec3(0.0);
    tileTexel = mix(a, b, k); tileA = vec3(0.0, 0.0, 1.0); tileB = normalize(vec3(k, 1.0 - k, 0.0));
  }
  diffuseColor.rgb *= mix(toneLo, toneHi, tileTexel.b);
}
#endif
#ifdef SEAT
seatTexel = texture2D(seatMap, vSeat).rgb;
diffuseColor.rgb *= mix(seatLo, seatHi, seatTexel.b);
#endif`;
const DETAIL_ROUGH = /* glsl */ `#include <roughnessmap_fragment>
#ifdef DETAIL
roughnessFactor = clamp(roughnessFactor + (tileTexel.b - 0.5) * detail.z, 0.05, 1.0);
#endif`;
const DETAIL_NORMAL = /* glsl */ `#include <normal_fragment_maps>
#ifdef DETAIL
{
  mat3 toView = mat3(viewMatrix) * transpose(mat3(carInverse));
  vec3 slope = (tileA * tileTexel.x + tileB * tileTexel.y) * detail.y;
  #ifdef SEAT
  vec3 px = dFdx(vCar), py = dFdy(vCar);
  vec2 sx = dFdx(vSeat), sy = dFdy(vSeat);
  float turn = sign(sx.x * sy.y - sy.x * sx.y);
  vec2 fold = (seatTexel.rg * 2.0 - 1.0) * 0.8;
  slope += turn * (normalize(px * sy.y - py * sx.y + 1e-9) * fold.x + normalize(py * sx.x - px * sy.x + 1e-9) * fold.y);
  #endif
  // most light comes from above and from the middle of the car
  relief = dot(slope, vec3(-0.45 * sign(vCar.x), 0.75, 0.3));
  normal = normalize(normal + toView * slope);
  // pile catches light at a glancing angle
  diffuseColor.rgb *= 1.0 + detail.w * pow(1.0 - clamp(dot(normal, normalize(vViewPosition)), 0.0, 1.0), 3.0);
}
#endif`;
const LIGHT = /* glsl */ `
#ifdef LIGHT_PICTURE
vec3 lampL = texture2D(lampMap, vLightUv).rgb, dayL = texture2D(dayMap, vLightUv).rgb;
#else
vec3 lampL = vec3(vLightUv.x), dayL = vec3(vLightUv.y);
#endif
vec3 baked = lampL * lampL * lightScale.x * lampLevel + dayL * dayL * lightScale.y * dayLevel;
baked *= clamp(1.0 + relief, 0.3, 1.3);
irradiance += PI * baked;
#ifdef ENVMAP_TYPE_PMREM
{
  // reflection of the room: the ray meets the walls of a box, and the cube picture is looked up from its centre
  vec3 r = reflect(-geometryViewDir, geometryNormal);
  r = normalize(mix(r, geometryNormal, pow4(material.roughness)));
  r = normalize(mat3(carInverse) * transformDirectionByInverseViewMatrix(r, viewMatrix));
  vec3 e = max((roomMax - vCar) / r, (roomMin - vCar) / r);
  vec3 q = vCar + r * max(min(min(e.x, e.y), e.z), 0.02) - probeAt;
  float open = clamp(dot(baked, vec3(0.333)) / max(dot(lampLevel + dayLevel, vec3(0.333)) * 0.45, 1e-4), 0.0, 1.0);
  vec3 seen = textureLod(envMap, probeTurn * q, roughnessToMip(material.roughness)).rgb;
  seen = mix(seen, vec3(dot(seen, vec3(0.2126, 0.7152, 0.0722))), metalnessFactor * 0.7);   // white balance, as for the baked light
  radiance += seen * envMapIntensity * probeOn * mix(0.25, 1.0, open);
}
#endif`;

const load = (url, options = {}) => new TextureLoader().loadAsync(url).then((t) => Object.assign(t, options));
let shared = null;                      // pictures used by all cars, fetched with the first saloon

/** Cut the strip of details into textures that repeat. */
function cutTiles(image, { size, tiles }) {
  return Object.fromEntries(Object.entries(tiles).map(([name, t]) => {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = size;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    ctx.drawImage(image, 0, t.row * size, size, size, 0, 0, size, size);
    const { data } = ctx.getImageData(0, 0, size, size);
    let mean = 0;
    for (let i = 2; i < data.length; i += 4) mean += data[i];
    const texture = Object.assign(new CanvasTexture(canvas), { colorSpace: NoColorSpace, wrapS: RepeatWrapping, wrapT: RepeatWrapping, minFilter: LinearMipmapLinearFilter, anisotropy: 8 });
    return [name, { ...t, texture, mean: mean / (data.length / 4) / 255 }];
  }));
}

function sharedPictures(base) {
  shared ??= Promise.all([
    load(`${base}atlas.webp`, { flipY: false, colorSpace: SRGBColorSpace, anisotropy: 8 }),
    load(`${base}seat.webp`, { flipY: false, colorSpace: NoColorSpace, wrapS: RepeatWrapping, anisotropy: 8 }),
    load(`${base}detail.webp`),
    fetch(`${base}detail.json`).then((r) => r.json()),
  ]).then(([atlas, seat, strip, meta]) => ({ atlas, seat, tiles: cutTiles(strip.image, meta) })).catch((e) => {
    shared = null;
    throw e;
  });
  return shared;
}

export class Saloon {
  constructor(car, scene, { atlas, seat, tiles, lamp, day }) {
    this.car = car;
    this.root = scene.getObjectByName(`${car.id}_interior`) ?? scene;
    this.root.removeFromParent();
    this.pictures = { atlas, seat, tiles, lamp, day };
    this.materials = new Map();
    this.uniforms = {
      carInverse: { value: new Matrix4() },
      probeTurn: { value: new Matrix3() },
      probeAt: { value: new Vector3() },
      probeOn: { value: 0 },
      roomMin: { value: ROOM.min },
      roomMax: { value: ROOM.max },
      lampLevel: { value: new Color(0.5, 0.5, 0.5) },
      dayLevel: { value: new Color(0.3, 0.3, 0.3) },
      lightScale: { value: new Vector2(...(this.root.userData.light ?? [9, 9])) },
      lampMap: { value: lamp },
      dayMap: { value: day },
    };
    this.lampsOn = true;
    this.level = { lamp: 0.5, day: [0.3, 0.3, 0.3] };
    this.cutoutLamps = [];
    this.#bind();
    this.#straps();
    this.#attachLeaves();
    this.place();
    this.#light();
  }

  // ---- Binding ----

  #bind() {
    const meshes = [];
    this.root.traverse((o) => o.isMesh && meshes.push(o));
    for (const mesh of meshes) {
      const g = mesh.geometry;
      const light = g.attributes.uv1 ?? (mesh.material.name === 'im_print' || mesh.material.name === 'im_decal' ? null : g.attributes.uv);
      if (light) g.setAttribute('lightUv', light);
      if (g.attributes.uv1) g.deleteAttribute('uv1');
      let picture = false;
      for (let p = mesh; p && p !== this.root; p = p.parent) {
        if (p.name === 'saloon_lit' || p.name === 'saloon_seat' || /^door_.*_in$/.test(p.name)) picture = true;
        if (/_(fine|print)$/.test(p.name)) break;
      }
      const lampNode = /^cutout_lamp_([LR])_(\d)/.exec(mesh.name);
      mesh.material = this.#material(mesh.material, picture, lampNode?.[0]);
      if (lampNode) this.cutoutLamps.push({ side: lampNode[1], door: Number(lampNode[2]), material: mesh.material });
      mesh.castShadow = !mesh.material.transparent && mesh.material.name !== 'im_tube';
      mesh.receiveShadow = true;
      mesh.matrixAutoUpdate = false;
      mesh.updateMatrix();
    }
  }

  #material(source, picture, own = '') {
    const key = `${source.name}|${picture}|${own}`;
    if (this.materials.has(key)) return this.materials.get(key);
    const m = source.clone();
    this.materials.set(key, m);
    const look = LOOK[m.name];
    const tile = look && this.pictures.tiles[look.tile];
    const uniforms = { ...this.uniforms };
    m.defines = { ...m.defines };
    if (picture) m.defines.LIGHT_PICTURE = 1;
    if (tile) {
      m.defines.DETAIL = 1;
      m.defines.TONE_MEAN = tile.mean.toFixed(4);
      m.defines.TONE_FAR = (look.far ?? 0).toFixed(3);         // not for ribs and holes, which would turn into stripes
      if (look.blend) m.defines.DETAIL_BLEND = 1;
      Object.assign(uniforms, {
        detailMap: { value: tile.texture },
        detail: { value: [1 / tile.metres, tile.relief * look.bump, look.rough ?? 0, look.pile ?? 0] },
        toneLo: { value: new Vector3(...look.lo) },
        toneHi: { value: new Vector3(...look.hi) },
      });
    }
    if (look?.seat) {
      m.defines.SEAT = 1;
      Object.assign(uniforms, { seatMap: { value: this.pictures.seat }, seatLo: { value: new Vector3(...look.seat[0]) }, seatHi: { value: new Vector3(...look.seat[1]) } });
    }
    if (m.name === 'im_print' || m.name === 'im_decal') m.map = this.pictures.atlas;
    if (m.name === 'im_tube') m.emissive.copy(LAMP_GLOW);
    if (look?.wax) [m.roughness, m.envMapIntensity] = look.wax;
    if (m.name === 'im_ring') m.color.multiplyScalar(1.3);      // milky plastic, lit through as well
    if (m.name === 'im_decal') m.transparent = true;
    const glass = m.name === 'im_glass';
    if (m.transparent) m.depthWrite = false;
    if (glass) Object.assign(m, { opacity: 0.05, envMapIntensity: 2, blending: CustomBlending, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor });
    m.dithering = true;
    m.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, uniforms);
      shader.vertexShader = shader.vertexShader.replace('#include <common>', VERTEX_DECL).replace('#include <project_vertex>', VERTEX_MAIN);
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', FRAGMENT_DECL)
        .replace('#include <color_fragment>', DETAIL_COLOR)
        .replace('#include <roughnessmap_fragment>', DETAIL_ROUGH)
        .replace('#include <normal_fragment_maps>', DETAIL_NORMAL)
        .replace('#include <lights_fragment_maps>', LIGHT);
    };
    m.customProgramCacheKey = () => 'saloon';
    m.needsUpdate = true;
    return m;
  }

  #straps() {
    const node = this.root.getObjectByName('straps');
    if (!node) return;
    const { places, light } = node.userData;
    const kinds = ['strap_grey', 'strap_orange'].map((n) => node.getObjectByName(n));
    const straps = [];
    for (let i = 0; i < places.length; i += 5) {
      const [x, y, z, across, kind] = places.slice(i, i + 5);
      const k = (i / 5) * 2;
      straps.push({ at: new Vector3(x, y, z), across: Boolean(across), kind, light: [light[k], light[k + 1]] });
    }
    this.sway = new StrapSway(straps);
    this.strapMeshes = [];
    kinds.forEach((source, kind) => {
      if (!source) return;
      const own = straps.map((s, i) => ({ ...s, i })).filter((s) => s.kind === kind);
      const parts = [];
      source.traverse((o) => o.isMesh && parts.push(o));
      for (const part of parts) {
        const mesh = new InstancedMesh(part.geometry, part.material, own.length);
        mesh.name = `straps_${kind}`;
        mesh.geometry.setAttribute('lightUv', new InstancedBufferAttribute(new Float32Array(own.flatMap((s) => s.light)), 2));
        mesh.castShadow = false;
        mesh.receiveShadow = true;
        this.strapMeshes.push({ mesh, index: own.map((s) => s.i) });
        node.add(mesh);
      }
      source.removeFromParent();
    });
    this.#poseStraps();
  }

  #poseStraps() {
    for (const { mesh, index } of this.strapMeshes ?? []) {
      index.forEach((i, k) => mesh.setMatrixAt(k, this.sway.matrix(i)));
      mesh.instanceMatrix.needsUpdate = true;
      mesh.boundingSphere ??= (mesh.computeBoundingSphere(), mesh.boundingSphere);
    }
  }

  /** The inner faces of the doors ride on the leaves of the body. */
  #attachLeaves() {
    this.leaves = [];
    for (const { node, name } of this.car.doors) {
      const inner = this.root.getObjectByName(`${name}_in`);
      if (!inner) continue;
      inner.traverse((o) => { o.matrixAutoUpdate = true; });
      this.leaves.push({ inner, outer: node });
    }
  }

  /** Follow the door leaves of the body. */
  moveLeaves() {
    for (const { inner, outer } of this.leaves) inner.position.z = outer.position.z;
  }

  /** Roller blinds between cab and saloon. @param {string} name 'driver' or 'door' @param {number} down 1 = lowered, 0 = rolled up */
  setBlind(name, down) {
    const cloth = this.root.getObjectByName(`cab_blind_${name}`);
    const rail = this.root.getObjectByName(`cab_blind_${name}_rail`);
    if (!cloth || !rail) return;
    const drop = (rail.userData.drop ??= cloth.position.y - rail.position.y);
    const v = 0.015 + 0.985 * Math.min(Math.max(down, 0), 1);
    cloth.scale.y = v;
    rail.position.y = cloth.position.y - drop * v;
    for (const o of [cloth, rail]) {
      o.updateMatrix();
      o.updateMatrixWorld(true);
    }
  }

  // ---- Light ----

  /** @param {{lamp: number, day: [number, number, number]}} level radiance of an average white surface under each light */
  setLevel(level) {
    this.level = level;
    this.#light();
  }

  setLamps(on) {
    this.lampsOn = Boolean(on);
    this.#light();
  }

  #light() {
    this.uniforms.lampLevel.value.setScalar(this.lampsOn ? this.level.lamp : 0);
    this.uniforms.dayLevel.value.setRGB(...this.level.day);
    this.dressForProbe(false);
  }

  /**
   * Lamps and windows are far brighter than a screen can show. Reflections need their real strength, so they get it
   * while the picture of the room is taken.
   */
  dressForProbe(on) {
    for (const m of this.materials.values()) {
      if (m.name === 'im_tube') m.emissiveIntensity = !this.lampsOn ? 0 : on ? this.level.lamp * 45 : Math.max(this.level.lamp * 9, 2.4);
      if (m.name === 'im_glass') m.emissive.setRGB(...(on ? this.level.day.map((v) => v * 9) : [0, 0, 0]));
    }
  }

  /** @param {'L' | 'R'} side @param {boolean} on lamps over the doors that stay shut */
  setCutout(side, on) {
    for (const l of this.cutoutLamps) if (l.side === side) {
      l.material.emissive.setRGB(1, 0.09, 0.03);
      l.material.emissiveIntensity = on ? 1.6 : 0;
    }
  }

  /**
   * Reflections of the room.
   * @param {import('three').Texture | null} texture filtered cube picture taken at `at` (frame of the car)
   */
  setProbe(texture, at) {
    this.uniforms.probeOn.value = texture ? 1 : 0;
    if (at) this.uniforms.probeAt.value.copy(at);
    this.uniforms.probeTurn.value.setFromMatrix4(this.root.matrixWorld);
    if (!texture) return;
    for (const m of this.materials.values()) {
      if (!m.envMap) m.needsUpdate = true;
      m.envMap = texture;
    }
  }

  /** Call when the car has moved. */
  place() {
    this.root.updateWorldMatrix(true, true);
    this.uniforms.carInverse.value.copy(this.root.matrixWorld).invert();
  }

  /** @param {number} dt seconds @param {{lateral: number, longitudinal: number, vertical: number}} motion m/s² @returns {boolean} still moving */
  update(dt, motion) {
    if (!this.sway) return false;
    const active = this.sway.update(dt, motion);
    if (active) this.#poseStraps();
    return active;
  }

  dispose() {
    this.root.removeFromParent();
    this.root.traverse((o) => { o.geometry?.dispose(); if (o.isInstancedMesh) o.dispose(); });
    for (const m of this.materials.values()) m.dispose();
    this.pictures.lamp.dispose();
    this.pictures.day.dispose();
  }
}

/**
 * Load the saloon of a car.
 * @param {import('./car.js').Car} car
 * @param {{base: string, signal?: AbortSignal, onProgress?: Function}} options base: folder of the car models, ending with a slash
 */
export async function loadSaloon(car, { base, signal, onProgress }) {
  const pictures = `${base}interior/`;
  try {
    const [gltf, common, lamp, day] = await Promise.all([
      loadCarModel(`${base}${car.id}_interior.glb`, { carId: car.id, signal, onProgress }),
      sharedPictures(pictures),
      ...['lamp', 'day'].map((k) => load(`${pictures}${car.id}_${k}.webp`, { flipY: false, colorSpace: NoColorSpace, anisotropy: 4 })),
    ]);
    return new Saloon(car, gltf.scene, { ...common, lamp, day });
  } catch (cause) {
    throw cause instanceof VehicleLoadError ? cause : new VehicleLoadError('network', { carId: car.id, cause });
  }
}
