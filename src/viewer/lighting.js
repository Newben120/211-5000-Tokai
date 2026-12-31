import { BackSide, DirectionalLight, Group, Mesh, PMREMGenerator, Scene, ShaderMaterial, SphereGeometry, Vector3 } from 'three';

// Four lighting set-ups. Sky and reflections come from one procedural shader; nothing is downloaded.
// Colours are linear radiance, so they are given as numbers and not as display colours.
// inside: light on an average white surface in the saloon, from its lamps and from the sky, and the exposure for a view from there.

const dir = (azimuth, elevation) => {
  const a = (azimuth * Math.PI) / 180;
  const e = (elevation * Math.PI) / 180;
  return new Vector3(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e));
};

/** Azimuth 0 = +z (中津川方), 90 = +x (山側), -90 = -x (海側). */
/**
 * inside: exposure for the saloon, levels of its lamps and of daylight there. cab: exposure in the driver's cab against that in the
 * saloon, and how much its own light is raised there. By day somebody at the desk sees the line ahead and the dark desk at once,
 * which one exposure for both cannot show.
 */
export const LIGHTING = {
  neutral: {
    label: '中立検証', exposure: 1.0, env: 0.92, under: 0.45,
    zenith: [0.72, 0.72, 0.72], horizon: [0.6, 0.6, 0.6], ground: [0.3, 0.3, 0.3], curve: 0.8,
    boxes: 2.2, trees: 0.2, haze: 0, tree: [0.2, 0.2, 0.2],
    sun: dir(-58, 48), sunColor: [1, 1, 1], sunIntensity: 1.9, glow: 0,
    emission: { roll: 0.12, led: 1.1, beam: 25, cabin: 0, halo: 0.25 },
    inside: { exposure: 1.5, lamp: 0.235, day: [0.145, 0.145, 0.145], cab: [1, 1.45] },
  },
  day: {
    label: '昼間', exposure: 1.0, env: 1.0, under: 0.6,
    zenith: [0.3, 0.385, 0.54], horizon: [0.84, 0.9, 0.97], ground: [0.4, 0.38, 0.345], curve: 0.42,
    boxes: 0, trees: 1, haze: 0.35, tree: [0.13, 0.145, 0.1],
    sun: dir(-62, 46), sunColor: [1, 0.945, 0.86], sunIntensity: 4.2, glow: 1,
    emission: { roll: 0.12, led: 1.3, beam: 25, cabin: 0.05, halo: 0.25 },
    inside: { exposure: 1.6, lamp: 0.18, day: [0.165, 0.175, 0.19], cab: [0.85, 1.7] },
  },
  dusk: {
    label: '夕暮れ', exposure: 1.25, env: 0.95, under: 0.58,
    zenith: [0.14, 0.17, 0.225], horizon: [0.46, 0.39, 0.345], ground: [0.13, 0.115, 0.1], curve: 0.4,
    boxes: 0, trees: 1, haze: 1, tree: [0.035, 0.033, 0.036],
    sun: dir(-38, 7), sunColor: [1, 0.6, 0.32], sunIntensity: 2.6, glow: 1.5,
    emission: { roll: 0.6, led: 1.2, beam: 45, cabin: 0.5, halo: 0.6 },
    inside: { exposure: 1.35, lamp: 0.34, day: [0.08, 0.071, 0.071], cab: [1.15, 1.26] },
  },
  night: {
    label: '夜間', exposure: 1.5, env: 1.0, under: 0.5,
    zenith: [0.008, 0.01, 0.016], horizon: [0.034, 0.036, 0.045], ground: [0.012, 0.012, 0.013], curve: 0.4,
    boxes: 0.5, trees: 1, haze: 0, tree: [0.004, 0.004, 0.005],
    sun: dir(-50, 62), sunColor: [0.82, 0.9, 1], sunIntensity: 0.42, glow: 0,
    emission: { roll: 0.85, led: 1.15, beam: 70, cabin: 0.75, halo: 1 },
    inside: { exposure: 1.4, lamp: 0.32, day: [0.004, 0.0045, 0.006], cab: [1.45, 1] },
  },
};

/** Same curve as three.js NeutralToneMapping. */
function neutralToneMap(rgb, exposure) {
  const start = 0.76;
  let c = rgb.map((v) => v * exposure);
  const low = Math.min(...c);
  const offset = low < 0.08 ? low - 6.25 * low * low : 0.04;
  c = c.map((v) => v - offset);
  const peak = Math.max(...c);
  if (peak < start) return c;
  const d = 1 - start;
  const newPeak = 1 - (d * d) / (peak + d - start);
  const g = 1 - 1 / (0.15 * (peak - newPeak) + 1);
  return c.map((v) => ((v * newPeak) / peak) * (1 - g) + newPeak * g);
}

const vertexShader = /* glsl */ `
varying vec3 vDir;
void main() {
  vDir = (modelMatrix * vec4(position, 0.0)).xyz;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  #ifdef BACKDROP
  gl_Position.z = gl_Position.w * 0.99999;
  #endif
}`;

const fragmentShader = /* glsl */ `
uniform vec3 zenith, horizon, ground, tree, sun, sunColor;
uniform float curve, boxes, trees, haze, glow;
varying vec3 vDir;

float strip(vec3 d, float angle, float halfWidth) {
  // Long ceiling light parallel to the train.
  float a = atan(d.x, d.y);
  float across = 1.0 - smoothstep(halfWidth * 0.75, halfWidth, abs(a - angle));
  return across * step(0.0, d.y) * (1.0 - smoothstep(0.86, 0.95, abs(d.z)));
}

void main() {
  vec3 d = normalize(vDir);
  vec3 c = mix(horizon, zenith, pow(clamp(d.y, 0.0, 1.0), curve));
  float cosSun = max(dot(d, sun), 0.0);
  c += sunColor * glow * (0.22 * pow(cosSun, 6.0) * haze + 0.9 * pow(cosSun, 90.0) * haze);
  #ifdef BACKDROP
  // The fogged ground ends in the horizon colour; the ground colour shows only when looking up from under the track.
  c = mix(c, mix(ground, horizon, 0.35), smoothstep(-0.15, -0.6, d.y));
  #else
  c = mix(c, ground, smoothstep(0.0, -0.1, d.y));
  float az = atan(d.z, d.x);
  float ridge = 0.06 + 0.018 * sin(az * 5.0 + 0.7) + 0.012 * sin(az * 13.0) + 0.006 * sin(az * 37.0);
  c = mix(c, tree, trees * smoothstep(ridge + 0.012, ridge - 0.012, d.y) * smoothstep(-0.03, 0.0, d.y));
  c += boxes * vec3(strip(d, 0.7, 0.14) + strip(d, -0.7, 0.14) + 0.6 * strip(d, 0.0, 0.18) + 0.42 * strip(d, 1.24, 0.24) + 0.42 * strip(d, -1.24, 0.24));
  #endif
  gl_FragColor = vec4(c, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

function skyMaterial(backdrop) {
  const uniforms = {};
  for (const k of ['zenith', 'horizon', 'ground', 'tree', 'sun', 'sunColor']) uniforms[k] = { value: new Vector3() };
  for (const k of ['curve', 'boxes', 'trees', 'haze', 'glow']) uniforms[k] = { value: 0 };
  return new ShaderMaterial({
    name: backdrop ? 'sky_backdrop' : 'sky_reflection',
    uniforms, vertexShader, fragmentShader,
    defines: backdrop ? { BACKDROP: 1 } : {},
    side: BackSide, depthWrite: false, fog: false,
  });
}

function applySky(material, mode) {
  for (const [k, u] of Object.entries(material.uniforms)) {
    if (Array.isArray(mode[k])) u.value.fromArray(mode[k]);
    else if (mode[k].isVector3) u.value.copy(mode[k]);
    else u.value = mode[k];
  }
}

/** Sky, reflections, key light and shadow frustum. */
export class Lighting {
  constructor(renderer, scene, { shadowSize }) {
    this.gain = 1;
    this.open = 0;
    this.renderer = renderer;
    this.scene = scene;
    this.group = new Group();
    this.environments = new Map();

    this.geometry = new SphereGeometry(1, 48, 24);
    this.sky = new Mesh(this.geometry, skyMaterial(true));
    this.sky.frustumCulled = false;
    this.sky.renderOrder = -10;
    this.sky.scale.setScalar(50);

    this.key = new DirectionalLight(0xffffff, 1);
    this.key.castShadow = true;
    this.key.shadow.mapSize.set(shadowSize, shadowSize / 2);
    this.key.shadow.bias = -0.0004;
    this.key.shadow.normalBias = 0.012;
    this.key.shadow.radius = 2.2;
    this.group.add(this.sky, this.key, this.key.target);
    scene.add(this.group);
    this.focus = { z: 0, half: 42 };
  }

  #environment(id) {
    if (!this.environments.has(id)) {
      this.pmrem ??= new PMREMGenerator(this.renderer);
      const scene = new Scene();
      const material = skyMaterial(false);
      applySky(material, LIGHTING[id]);
      scene.add(new Mesh(this.geometry, material));
      this.environments.set(id, this.pmrem.fromScene(scene, 0, 0.1, 10));
      material.dispose();
    }
    return this.environments.get(id).texture;
  }

  set(id) {
    const mode = LIGHTING[id];
    this.mode = mode;
    applySky(this.sky.material, mode);
    this.scene.environment = this.#environment(id);
    // three.js applies fog after tone mapping, so the fog colour has to be tone mapped here to meet the sky.
    this.#expose();
    this.key.color.setRGB(...mode.sunColor);
    this.key.intensity = mode.sunIntensity;
    this.setFocus(this.focus.z, this.focus.half, true);
  }

  /** @param {number} size width of the shadow map in pixels */
  setShadowSize(size) {
    const { shadow } = this.key;
    const width = Math.min(size, this.renderer.capabilities.maxTextureSize);
    if (shadow.mapSize.width === width) return;
    shadow.mapSize.set(width, width / 2);
    shadow.map?.dispose();
    shadow.map = null;                   // made anew at the next frame
    this.renderer.shadowMap.needsUpdate = true;
  }

  /** Coming out of a door the eye gets used to the open. @param {number} open 0 = inside, 1 = outside */
  setOpenness(open) {
    if (open === this.open) return;
    this.open = open;
    this.#expose();
  }

  /** Expose for the saloon (the world outside gets brighter, as on a photograph) or for the train in the open. */
  setInside(inside) {
    this.isInside = inside;
    this.key.shadow.radius = inside ? 1.1 : 2.2;                 // what shades a wall in there is close to it
    this.#expose();
  }

  /** The eye gets used to the darker cab. @param {number} gain factor on the exposure for the saloon */
  setGain(gain) {
    if (gain === this.gain) return;
    this.gain = gain;
    this.#expose();
  }

  #expose() {
    const inside = this.isInside ? this.mode.inside.exposure * this.gain : this.mode.exposure;
    const exposure = inside + (this.mode.exposure - inside) * this.open;
    this.scene.fog.color.setRGB(...neutralToneMap(this.mode.horizon, exposure));
    this.renderer.toneMappingExposure = exposure;
  }

  /** Fit the shadow map to a stretch of the train, so close views get finer shadows. */
  setFocus(z, half, force = false) {
    if (!force && Math.abs(z - this.focus.z) < half * 0.2 && half === this.focus.half) return false;
    this.focus = { z, half };
    const { key } = this;
    key.target.position.set(0, 1.5, z);
    key.position.copy(this.mode.sun).multiplyScalar(120).add(key.target.position);
    key.updateMatrixWorld();
    key.target.updateMatrixWorld();
    // Extents of the train stretch in the frame of the shadow camera.
    const back = this.mode.sun;
    const right = new Vector3(0, 1, 0).cross(back).normalize();
    const up = new Vector3().crossVectors(back, right);
    let w = 0;
    let h = 0;
    for (const x of [-1.8, 1.8]) for (const y of [-2.2, 3.4]) for (const s of [-half, half]) {
      const p = new Vector3(x, y, s);
      w = Math.max(w, Math.abs(p.dot(right)));
      h = Math.max(h, Math.abs(p.dot(up)));
    }
    Object.assign(key.shadow.camera, { left: -w, right: w, top: h, bottom: -h, near: 20, far: 220 });
    key.shadow.camera.updateProjectionMatrix();
    this.renderer.shadowMap.needsUpdate = true;
    return true;
  }

  dispose() {
    this.group.removeFromParent();
    this.geometry.dispose();
    this.sky.material.dispose();
    this.key.dispose();
    for (const target of this.environments.values()) target.dispose();
    this.pmrem?.dispose();
  }
}
