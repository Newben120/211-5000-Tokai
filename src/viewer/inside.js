import { CubeCamera, HalfFloatType, LinearMipmapLinearFilter, PMREMGenerator, Vector3, WebGLCubeRenderTarget } from 'three';
import { loadSaloon, saloonSpace } from '../vehicle/index.js';

const PROBES = [6.5, 0, -6.5];           // places along the car where reflections are taken: in front of the doors
const AHEAD = 7;                         // the next car is loaded when the visitor comes this close to the door that leads there
const PROBE_Y = 2.45;
const HALF = [1.5, 10];                  // half width and half length of a body, metres
const CAB = { y: 2.5, z: 8.95, near: 7 };  // place where the reflections of a cab are taken; from how far away they are needed
const NEAR = 10;                         // beyond this distance a car shows the plain interior of its body
const UNSEEN = /^(bogie_|coupler_|roof$|underfloor$)/;   // parts of a car that nobody sees from inside it
const SMALL = /^(decal_|display_|side_|window_|door_|crew_|front_|headlight|taillight|gangway_front|skirt)/;   // nor those of the next car

/** Loads saloons, shows the one the visitor is in, and keeps its reflections up to date. */
export class Inside {
  /** @param {{renderer: object, scene: object, base: string, interior: object}} options base: folder of the models; interior: data/interior.json */
  constructor({ renderer, scene, base, interior }) {
    Object.assign(this, { renderer, scene, base, interior });
    this.car = null;                     // the car the visitor is in
    this.loading = new Map();
    this.cars = [];                      // the whole set, in order from the front
    this.spaces = new Map();
    this.ready = [];                     // cars with a finished saloon
    this.lampsOn = true;
    this.cabLampOn = false;
    this.level = null;
    this.cabBoost = 1;
    this.probes = new Map();             // 'carId/index' -> filtered cube picture
    this.shown = new Map();              // carId -> index in use
  }

  space(car) {
    if (!this.spaces.has(car.id)) this.spaces.set(car.id, saloonSpace(this.interior, car.id));
    return this.spaces.get(car.id);
  }

  #rooms(car) {
    const { cab, interior: { z } } = this.interior.cars[car.id];
    const front = this.interior.cabRoom.frontWallZ.value;
    return { saloon: z, ...(cab && { cab: cab === 'front' ? [z[1], front] : [-front, z[0]] }) };
  }

  /** Load the saloon of a car once. @returns {Promise<import('../vehicle/index.js').Saloon>} */
  ensure(car, onProgress) {
    if (!this.loading.has(car.id)) {
      const work = loadSaloon(car, { base: this.base, rooms: this.#rooms(car), onProgress }).then((saloon) => {
        car.setSaloon(saloon);
        this.ready.push(car);
        saloon.setLamps(this.lampsOn);
        saloon.setCabLamp(this.cabLampOn);
        saloon.setCabBoost(this.cabBoost);
        if (this.level) saloon.setLevel(this.level);
        return saloon;
      });
      work.catch(() => this.loading.delete(car.id));          // may be tried again
      this.loading.set(car.id, work);
    }
    return this.loading.get(car.id);
  }

  /** The car coupled to one end, or null. @param {'front' | 'rear'} end */
  neighbour(car, end) {
    const i = this.cars.indexOf(car);
    return this.cars[end === 'front' ? i - 1 : i + 1] ?? null;
  }

  /** The end of the car that the visitor is close to, if a door leads on from there. @param {number} z in the frame of the car */
  near(z) {
    const end = z > 0 ? 'front' : 'rear';
    return Math.abs(z) > 9.5 - AHEAD && this.space(this.car).doors[end] ? end : null;
  }

  /** The eye has got used to the cab: its light looks stronger. */
  setCabBoost(boost) {
    if (boost === this.cabBoost) return;
    this.cabBoost = boost;
    this.#each((s) => s.setCabBoost(boost));
  }

  setLevel(level) {
    this.level = level;
    this.#each((s) => s.setLevel(level));
    this.forgetProbes();
  }

  setLamps(on) {
    this.lampsOn = on;
    this.#each((s) => s.setLamps(on));
    this.forgetProbes();
  }

  /** @param {{parts: number, probe: number}} quality see quality.js */
  setQuality(quality) {
    if (this.quality && quality.probe !== this.quality.probe) {
      this.cube?.dispose();
      this.cube = this.eye = null;
      this.forgetProbes();
    }
    this.quality = quality;
  }

  /** Lamps in the ceilings of both cabs. */
  setCabLamp(on) {
    this.cabLampOn = on;
    this.#each((s) => s.setCabLamp(on));
    this.forgetProbes();
  }

  #each(act) {
    for (const work of this.loading.values()) work.then(act, () => {});
  }

  /** Go into a car, or out with null. @param {object[]} cars the whole set: of the others only the bodies are left to be seen through the end doors */
  enter(car, cars = []) {
    this.hidden?.forEach((o) => { o.visible = true; });
    this.car?.setInside(false);
    this.car = car;
    this.cars = cars;
    this.hidden = [];
    if (!car) return;
    car.setInside(true);
    for (const c of cars) {
      for (const o of c.root.children) if (o.visible && UNSEEN.test(o.name)) this.hidden.push(o);
      if (c !== car) for (const o of c.root.getObjectByName('body')?.children ?? []) if (o.visible && SMALL.test(o.name)) this.hidden.push(o);
    }
    this.hidden.forEach((o) => { o.visible = false; });
  }

  forgetProbes() {
    for (const t of this.probes.values()) t.dispose();
    this.probes.clear();
    this.shown.clear();
  }

  /** Before drawing: reflections of every furnished saloon for the place nearest to the camera, inside or outside. */
  prepare(camera) {
    for (const car of this.ready) {
      if (!car.root.visible) continue;
      const z = camera.position.z - car.root.position.z;
      const away = Math.hypot(Math.max(Math.abs(camera.position.x) - HALF[0], 0), Math.max(Math.abs(z) - HALF[1], 0));
      const far = car.saloon.cab?.isOpen ? NEAR * 3 : NEAR;     // through an open door of the cab the plain interior would show
      const near = away < (car.saloon.root.visible ? far + 1 : far);
      if (near !== car.saloon.root.visible) car.showSaloon(near);
      if (!near) continue;
      car.saloon.thin(z, this.quality?.parts);
      this.#cab(car, z);
      const now = this.shown.get(car.id);
      let best = PROBES.reduce((b, p, i) => (Math.abs(p - z) < Math.abs(PROBES[b] - z) ? i : b), 0);
      if (now !== undefined && Math.abs(PROBES[now] - z) < 3.9) best = now;      // no flicker half way between two places
      if (best === now) continue;
      this.#use(car, best);
    }
  }

  /** Reflections of the cab are taken when somebody is near enough to see them. */
  #cab(car, z) {
    const { cab, cabRoom } = car.saloon;
    if (!cab) return;
    const key = `${car.id}/cab`;
    const side = Math.sign(cabRoom.max.z);
    if (this.probes.has(key) || z * side < CAB.z - CAB.near) return;
    const at = new Vector3(0, CAB.y, side * CAB.z);
    this.probes.set(key, this.#take(car, at));
    car.saloon.setProbe(this.probes.get(key).texture, at, 'cab');
  }

  #use(car, i) {
    const key = `${car.id}/${i}`;
    const at = new Vector3(0, PROBE_Y, PROBES[i]);
    if (!this.probes.has(key)) this.probes.set(key, this.#take(car, at));
    car.saloon.setProbe(this.probes.get(key).texture, at);
    this.shown.set(car.id, i);
  }

  #take(car, at) {
    const { renderer, scene } = this;
    this.cube ??= new WebGLCubeRenderTarget(this.quality?.probe ?? 256, { type: HalfFloatType, generateMipmaps: true, minFilter: LinearMipmapLinearFilter });
    this.eye ??= new CubeCamera(0.05, 200, this.cube);
    this.pmrem ??= new PMREMGenerator(renderer);
    this.eye.position.copy(at).add(car.root.position);
    this.eye.updateMatrixWorld();
    const { needsUpdate } = renderer.shadowMap;
    car.saloon.dressForProbe(true);
    this.eye.update(renderer, scene);
    car.saloon.dressForProbe(false);
    renderer.shadowMap.needsUpdate = needsUpdate;
    return this.pmrem.fromCubemap(this.cube.texture);
  }

  dispose() {
    this.forgetProbes();
    this.cube?.dispose();
    this.pmrem?.dispose();
  }
}
