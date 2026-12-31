import {
  Box3, Fog, MathUtils, NeutralToneMapping, PCFShadowMap, PerspectiveCamera, Scene, Spherical, Vector3, WebGLRenderer,
} from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { FlyControls } from './fly.js';
import { Halos } from './halos.js';
import { Inside } from './inside.js';
import { Lighting, LIGHTING } from './lighting.js';
import { Platform } from './platform.js';
import { QUALITY, QualityGuide, storedQuality, storeQuality } from './quality.js';
import { Ride } from './ride.js';
import { Shading } from './shading.js';
import { Track } from './track.js';
import { Reach } from './reach.js';
import { DoorSound } from './sound.js';
import { resolveView } from './views.js';
import { WalkControls } from './walk.js';

const FOV = 28;
const FOV_INSIDE = { wide: 58, tall: 76 }; // vertical, for a landscape and for a portrait screen
const BED_Y = -0.2; // below this the camera is under the track bed and the bed is hidden

/** Scene, camera and on-demand rendering around a Formation. */
export class Viewer {
  /**
   * @param {{canvas: HTMLCanvasElement, compact: boolean, reducedMotion: boolean, models: string, interior: object, side: object}} options
   *   compact = phone-sized device: starts at a lower quality; models = folder of the car models; interior = data/interior.json;
   *   side = side of data/dimensions.json
   */
  constructor({ canvas, compact, reducedMotion, models, interior, side }) {
    this.canvas = canvas;
    this.reducedMotion = reducedMotion;
    this.guide = new QualityGuide(compact ? 'mid' : 'high');
    this.qualityId = storedQuality();
    this.quality = QUALITY[this.qualityId] ?? QUALITY[this.guide.level];
    this.renderer = new WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
    this.renderer.toneMapping = NeutralToneMapping;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = PCFShadowMap;
    this.renderer.shadowMap.autoUpdate = false;

    this.scene = new Scene();
    this.scene.fog = new Fog(0x000000, 100, 290);
    this.camera = new PerspectiveCamera(FOV, 1, 0.1, 500);
    this.camera.position.set(-40, 14, 70);

    this.lighting = new Lighting(this.renderer, this.scene, { shadowSize: this.quality.shadow });
    this.shading = new Shading(this.renderer);
    this.track = new Track({ textureSize: compact ? 512 : 1024, stones: compact ? 1100 : 2600, prepareMaterial: (m) => this.shading.applyToGround(m) });
    this.halos = new Halos();
    this.platform = new Platform({ prepareMaterial: (m) => this.shading.applyToPlatform(m) });
    this.scene.add(this.track.group, this.platform.group, this.halos.group);

    this.orbit = new OrbitControls(this.camera, canvas);
    Object.assign(this.orbit, {
      enableDamping: !reducedMotion, dampingFactor: 0.12, minDistance: 0.25, maxDistance: 230, maxPolarAngle: Math.PI - 0.01,
      minPolarAngle: 0.001, zoomToCursor: false, zoomSpeed: 1.1, rotateSpeed: 0.75,
    });
    this.orbit.addEventListener('change', () => this.invalidate());
    this.orbit.addEventListener('start', () => this.#takeOver());
    this.fly = new FlyControls(this.camera, canvas, () => this.invalidate());
    this.walk = new WalkControls(this.camera, canvas, () => this.invalidate());
    this.inside = new Inside({ renderer: this.renderer, scene: this.scene, base: models, interior, side });
    this.blindPace = interior.blind.dropSpeed;
    this.ride = new Ride();
    this.sound = new DoorSound(interior.doorway?.motion?.sound);
    this.reach = new Reach(this.camera, canvas, this.inside);
    this.moves = new Map();              // what the visitor has set in motion by hand, see #move
    this.walk.isOpen = (end) => {
      const { saloon } = this.inside.car ?? {};
      return (end === 'cab' ? saloon?.cab?.value('partition_door') : saloon?.gangways[end]?.open) > 0.85;
    };
    this.walk.openLeaves = () => {
      const { car } = this.inside;
      const { leaves = {}, shut = {} } = (car && this.inside.space(car).cab) ?? {};
      const at = (name) => car.saloon?.cab?.value(name);
      return [...Object.keys(leaves).filter((name) => at(name) > 0.95).map((name) => leaves[name]),
        ...Object.keys(shut).filter((name) => at(name) < 0.05).map((name) => shut[name])];
    };
    this.walk.platform = () => (this.speed ? null : this.platform.ground);
    this.walk.exitOpen = (side, door) => {
      const { car } = this.inside;
      return Boolean(car.saloon) && car.opening.get(`${side > 0 ? 'L' : 'R'}${door}`) > 0.85;
    };
    this.walk.onOut = (out) => {
      this.inside.step(out);
      this.lighting.setInside(!out);
      this.onReach?.();
      this.vehicleChanged();
    };
    this.walk.onBump = (end) => {        // walking up to a shut door opens it
      const { car } = this.inside;
      if (this.inside.resting(car) || (end !== 'cab' && this.inside.resting(this.inside.neighbour(car, end) ?? car))) return;
      if (end === 'cab') {
        if (!this.cabDoorOpen(car, 'partition_door')) this.#warn(this.swingCabDoor(car, 'partition_door', true));
      } else if (!this.gangwayDoorOpen(car, end)) this.#warn(this.slideGangwayDoor(car, end, true));
    };
    this.walk.onLeave = (end) => this.#stepOver(end);
    this.walk.onTap = (x, y) => this.#tap(x, y);
    this.walk.onGrab = (x, y) => this.reach.grab(x, y, (name, v) => this.turnHandle(this.inside.car, name, v));
    canvas.addEventListener('pointermove', (e) => {
      if (this.mode === 'walk' && e.pointerType === 'mouse' && !e.buttons) canvas.style.cursor = this.reach.pick(e.clientX, e.clientY) ? 'pointer' : '';
    });
    this.swayOn = !reducedMotion;
    this.motion = null;                  // acceleration given from outside, see setMotion
    this.mode = 'orbit';
    this.eyeInCab = 0;                   // 0..1, see #adaptEye
    this.visit = 0;                      // counts what the visitor asks to see, see enterSaloon

    this.formation = null;
    this.speed = 0;
    this.insets = { left: 0, right: 0, top: 0, bottom: 0 };
    this.flight = null; // camera move in progress
    this.preset = null; // last preset view, kept while the visitor has not moved the camera
    this.frame = 0;
    this.timer = 0;
    this.last = 0;
    this.scale = 1;
    this.slow = 0;
    this.box = new Box3();

    this.setLighting('neutral');
    this.#applyQuality(this.quality);
    this.resizeObserver = new ResizeObserver(() => {
      this.#refit();
      this.resize();
    });
    this.resizeObserver.observe(canvas.parentElement);
    this.resize();
  }

  // ---- Picture quality ----

  /** @param {'auto' | 'low' | 'mid' | 'high' | 'max'} id kept for later visits */
  setQuality(id) {
    this.qualityId = id;
    storeQuality(id);
    this.guide.reset();
    this.scale = 1;
    this.#applyQuality(QUALITY[id] ?? QUALITY[this.guide.level]);
    this.resize();
  }

  #applyQuality(quality) {
    this.quality = quality;
    this.lighting.setShadowSize(quality.shadow);
    this.inside.setQuality(quality);
    this.track.setStones(quality.stones);
    this.invalidate();
  }

  // ---- Contents ----

  setFormation(formation) {
    this.formation = formation;
    this.scene.add(formation.group);
    for (const car of formation.cars) for (const m of car.materials) this.shading.applyToVehicle(m);
    formation.setEmission(LIGHTING[this.lightingId].emission);
    this.halos.setFormation(formation);
    formation.doors.listen((type, order) => this.#sound(type, order));
    if (this.sound.on) this.sound.load().catch((error) => console.warn(error));
    this.setVisibleCar(null);
  }

  /** Show only one car, or all with null. */
  setVisibleCar(id) {
    for (const car of this.formation.cars) car.root.visible = id === null || car.id === id;
    this.vehicleChanged({ contact: true });
  }

  /** Call after doors, pantograph or lamps were changed. */
  vehicleChanged({ contact = false } = {}) {
    if (contact) {
      this.scene.updateMatrixWorld();
      this.shading.update(this.scene, [this.track.group, this.platform.group, this.lighting.group, this.halos.group]);
      this.box.makeEmpty();
      for (const car of this.formation.cars) if (car.root.visible) this.box.union(car.bounds() ?? new Box3());
    }
    this.renderer.shadowMap.needsUpdate = true;
    this.invalidate();
  }

  /** A plain platform beside the train. @param {null | 'L' | 'R'} side L = 山側, R = 海側 */
  setPlatform(side) {
    if (side !== this.platform.side) this.#aboard();
    this.platform.setSide(side);
    this.#platformChanged();
  }

  #platformChanged() {
    this.inside.forgetProbes();
    this.renderer.shadowMap.needsUpdate = true;
    this.invalidate();
  }

  setLighting(id) {
    this.lightingId = id;
    this.lighting.set(id);
    this.formation?.setEmission(LIGHTING[id].emission);
    this.inside.setLevel(LIGHTING[id].inside);
    this.#expose();
    this.halos.strength = LIGHTING[id].emission.halo;
    this.invalidate();
  }

  /** @param {number} speed m/s */
  setSpeed(speed) {
    this.speed = speed;
    if (speed) this.#aboard();
    this.invalidate();
  }

  /** Somebody on the platform gets back into the car, because the platform is about to go. */
  #aboard() {
    if (this.mode !== 'walk' || !this.walk.out) return;
    const { car } = this.inside;
    if (car.saloon) this.walk.comeIn();
    else this.applyView('oblique', car);
  }

  // ---- Sound of the doors ----

  setSound(on) {
    this.sound.setOn(on);
  }

  #sound(type, order) {
    const id = `${order.carId}/${order.side}${order.door}`;
    if (type === 'door:cancel') this.sound.stop(id);
    if (type !== 'door:signal') return;
    const car = this.formation.car(order.carId);
    if (!car.root.visible) return;
    const place = car.doorway(order.side, order.door);
    this.sound.play(id, order, () => ({ position: place, clear: this.#hears(car, order.side) }));
  }

  /** The long lens of the views from outside brings the train nearer than the camera stands; the ears go along. */
  #ears() {
    const p = this.camera.position.clone();
    if (this.mode !== 'orbit') return p;
    const lens = Math.tan(MathUtils.degToRad(FOV / 2)) / Math.tan(MathUtils.degToRad(FOV_INSIDE.wide / 2));
    return p.sub(this.orbit.target).multiplyScalar(lens).add(this.orbit.target);
  }

  /** How freely a door is heard: 1 in the same room or on its side of the train, 0 through a wall. */
  #hears(car, side) {
    const { walk, inside } = this;
    if (this.mode !== 'walk' || walk.out) return MathUtils.smoothstep(this.camera.position.x * (side === 'L' ? 1 : -1), -1.5, 1.5);
    if (car === inside.car) return walk.inCab && !this.cabDoorOpen(car, 'partition_door') ? 0.2 : 1;
    const end = ['front', 'rear'].find((e) => inside.neighbour(inside.car, e) === car);
    return end && !walk.inCab && this.gangwayDoorOpen(inside.car, end) ? 0.5 : 0;
  }

  // ---- Saloon ----

  /**
   * Stand in a saloon; it is loaded on the first visit.
   * @param {import('../vehicle/index.js').Car} car
   * @param {{x: number, z: number, yaw: number, pitch?: number, posture?: 'stand' | 'sit'} | 'driver'} where in the frame of the car, or on the driver's seat
   * @returns {Promise<boolean>} false when the visitor has chosen another view while it was loading
   */
  async enterSaloon(car, where, onProgress) {
    const visit = ++this.visit;
    await this.loadSaloon(car, onProgress);
    if (visit !== this.visit) return false;
    if (this.formation.cars.some((c) => !c.root.visible)) {     // the next cars are seen through the doors
      this.setVisibleCar(null);
      this.onShowAll?.();
    }
    let place = where;
    if (where === 'driver') {
      const seat = this.inside.space(car).seats.find((s) => s.room === 'cab');
      place = { x: seat.x, z: seat.z, yaw: seat.yaw, pitch: -0.2, posture: 'sit', seat };
    }
    this.setCameraMode('walk');
    this.onModeChange?.('walk');
    if (this.inside.car !== car) this.inside.enter(car, this.formation.cars);
    this.onCarChange?.(car);
    this.lighting.setInside(true);
    this.inside.step(false);
    this.walk.enter({ space: this.inside.space(car), origin: car.root.position, ...place });
    this.eyeInCab = this.walk.inCab ? 1 : 0;
    this.#expose();
    this.ride.jump(this.speed);
    this.#updateLens();
    this.vehicleChanged();
    return true;
  }

  /** Load the furnished saloon of a car, so that it is there when a door opens. */
  async loadSaloon(car, onProgress) {
    const had = Boolean(car.saloon);
    await this.inside.ensure(car, onProgress);
    if (had) return;
    this.formation.showDoorState();
    this.vehicleChanged();
  }

  setSaloonLamps(on) {
    this.inside.setLamps(on);
    this.invalidate();
  }

  setCabLamp(on) {
    this.inside.setCabLamp(on);
    this.invalidate();
  }

  /** Draw a blind between cab and saloon up or down, at the pace of a hand. @param {'driver' | 'door'} name @param {boolean} down */
  async drawBlind(car, name, down) {
    await this.loadSaloon(car);
    this.#move(`${car.id}/cab/${name}`, { from: car.saloon.blinds[name], to: down ? 1 : 0, rate: down ? 0.77 : 1, apply: (v) => car.setCabBlind(name, v) });
  }

  /** Draw the blind of a window. @param {number} index see Saloon.shades @param {number} down 0 = rolled up, 1 = lowered; it stops anywhere */
  drawWindowBlind(car, index, down) {
    const s = car.saloon?.shades[index];
    if (!s) return;
    this.#move(`${car.id}/window/${index}`, { from: s.down, to: down, rate: this.blindPace / (s.high - s.low), apply: (v) => car.setWindowBlind(index, v) });
  }

  /** All window blinds of a car, one shortly after the other. */
  drawWindowBlinds(car, down) {
    car.saloon?.shades.forEach((_, i) => this.drawWindowBlind(car, i, down));
  }

  /** Slide the door to the next car open or shut. The next car is loaded first, so that there is something to walk into. @param {'front' | 'rear'} end */
  async slideGangwayDoor(car, end, open) {
    const next = this.inside.neighbour(car, end);
    if (!next) return;
    await Promise.all([this.loadSaloon(car), this.loadSaloon(next)]);
    const g = car.saloon.gangways[end];
    if (g) this.#move(`${car.id}/gangway/${end}`, { from: g.open, to: open ? 1 : 0, rate: 1.1, ease: true, apply: (v) => car.setGangwayDoor(end, v) });
  }

  /** @returns {boolean} open, or being opened */
  gangwayDoorOpen(car, end) {
    const m = this.moves.get(`${car.id}/gangway/${end}`);
    return m ? m.to === 1 : (car.saloon?.gangways[end]?.open ?? 0) > 0.5;
  }

  /** Door of the cab. @param {'partition_door' | 'driver_door' | 'crew_door_L' | 'crew_door_R' | 'front_gangway_door'} name @param {boolean} open */
  async swingCabDoor(car, name, open) {
    await this.loadSaloon(car);
    const { cab } = car.saloon;
    if (cab) this.#move(`${car.id}/part/${name}`, { from: cab.value(name), to: open ? 1 : 0, rate: 0.85, ease: true, apply: (v) => car.setCabPart(name, v) });
  }

  /** @returns {boolean} open, or being opened */
  cabDoorOpen(car, name) {
    return (this.moves.get(`${car.id}/part/${name}`)?.to ?? car.saloon?.cab?.value(name) ?? 0) > 0.5;
  }

  /** A handle or a needle in the cab; a handle stops at the nearest notch. @param {number} value 0..1 */
  turnHandle(car, name, value) {
    const cab = car.saloon?.cab;
    if (!cab) return;
    this.#move(`${car.id}/part/${name}`, { from: cab.value(name), to: cab.notch(name, value), rate: 2.2, small: true, apply: (v) => car.setCabPart(name, v) });
  }

  /** Something that a hand moves from where it is to another place. `small` things do not show in reflections or shadows. */
  #move(key, { from, to, rate, apply, ease = false, small = false }) {
    const at = this.moves.get(key)?.at ?? from;
    this.moves.set(key, { at, start: at, to, rate, apply, ease, small });
    this.invalidate();
  }

  /** Going into the cab or out of it, the eye takes a moment to get used to the light there. */
  #adaptEye(dt) {
    const goal = this.mode === 'walk' && this.walk.inCab ? 1 : 0;
    if (this.eyeInCab === goal) return false;
    const next = MathUtils.damp(this.eyeInCab, goal, 5, dt);
    this.eyeInCab = Math.abs(next - goal) < 0.02 || this.mode !== 'walk' ? goal : next;
    this.#expose();
    return true;
  }

  #expose() {
    const [gain, boost] = LIGHTING[this.lightingId].inside.cab;
    this.lighting.setGain(MathUtils.lerp(1, gain, this.eyeInCab));
    this.inside.setCabBoost(MathUtils.lerp(1, boost, this.eyeInCab));
  }

  #stepMoves(dt) {
    let moving = false;
    for (const [key, m] of [...this.moves]) {
      if (m.at === m.to) {
        this.moves.delete(key);
        continue;
      }
      const k = m.ease ? 0.25 + 1.5 * Math.sqrt(Math.max(1 - Math.abs((2 * (m.at - m.start)) / (m.to - m.start) - 1), 0)) : 1;      // a heavy leaf starts and stops gently
      const step = dt * m.rate * k;
      m.at = m.at < m.to ? Math.min(m.at + step, m.to) : Math.max(m.at - step, m.to);
      m.apply(m.at);
      moving = true;
      if (m.at !== m.to) continue;
      if (!m.small) {
        this.inside.forgetProbes();
        this.vehicleChanged();
      }
      this.onReach?.();
    }
    return moving;
  }

  // ---- Walking from car to car ----

  /** Work what lies under a point of the screen. */
  #tap(x, y) {
    const { car } = this.inside;
    const t = this.reach.pick(x, y);
    if (!t) return;
    if (t.kind === 'blind') this.drawWindowBlind(car, t.index, t.down);
    if (t.kind === 'cabBlind') this.#warn(this.drawBlind(car, t.name, car.saloon.blinds[t.name] < 0.5));
    if (t.kind === 'cabDoor') this.#warn(this.swingCabDoor(car, t.name, !this.cabDoorOpen(car, t.name)));
    if (t.kind === 'gangway') this.#warn(this.slideGangwayDoor(car, t.end, !this.gangwayDoorOpen(car, t.end)));
  }

  #warn(work, quiet = false) {
    work.catch((error) => {
      console.warn(error);
      if (!quiet) this.onProblem?.(error);
    });
  }

  /** The next car is made ready while the visitor walks up to the door, and the one he stands beside on a platform. */
  #lookAhead() {
    const { inside, walk } = this;
    const end = inside.near(walk.at.z);
    const next = end && inside.neighbour(inside.car, end);
    for (const car of [inside.car, next]) if (car && !car.saloon && !inside.resting(car)) this.#warn(this.loadSaloon(car), true);
  }

  /** Over the coupling plane into the next car. */
  #stepOver(end) {
    const { inside, walk } = this;
    const next = inside.neighbour(inside.car, end);
    if (walk.out && !next) return;                             // along the platform beyond the end of the train
    if (!next?.saloon && !walk.out) {                          // still on its way
      walk.at.z = end === 'front' ? 9.99 : -9.99;
      return;
    }
    walk.handOver(inside.space(next), next.root.position);
    inside.enter(next, this.formation.cars);
    this.onCarChange?.(next);
    this.vehicleChanged();
  }

  /** Straps swing with the ride, or hang still. */
  setSway(on) {
    this.swayOn = on;
    this.invalidate();
  }

  /** Acceleration of the cars from a driving simulator in m/s² (+x, +z, +y); null returns to the viewer's own ride. */
  setMotion(motion) {
    this.motion = motion;
    this.invalidate();
  }

  // ---- Camera ----

  /** Part of the canvas covered by controls, in CSS pixels. Views are centred in the rest. */
  setInsets(insets) {
    if (Object.keys(insets).every((k) => Math.abs(insets[k] - this.insets[k]) < 1)) return;
    Object.assign(this.insets, insets);
    this.#updateProjection();
    this.#refit();
    this.invalidate();
  }

  /** The visitor moved the camera: stop any automatic framing. */
  #takeOver() {
    this.flight = null;
    this.preset = null;
  }

  /** Frame the current preset again after the free area changed. */
  #refit() {
    if (this.preset) this.applyView(this.preset.id, this.preset.car, { animate: Boolean(this.flight), again: true });
  }

  setCameraMode(mode) {
    if (mode !== 'walk') this.visit += 1;
    if (mode === this.mode) return;
    const wasInside = this.mode === 'walk';
    this.mode = mode;
    this.#takeOver();
    if (wasInside) {
      this.inside.enter(null);
      this.canvas.style.cursor = '';
      this.lighting.setInside(false);
      this.#updateLens();
      this.vehicleChanged();
    }
    if (mode === 'orbit') {
      // Continue around the point the camera is looking at.
      const ahead = this.camera.getWorldDirection(new Vector3());
      const distance = MathUtils.clamp(this.orbit.target.distanceTo(this.camera.position), 1.5, 40);
      this.orbit.target.copy(this.camera.position).addScaledVector(ahead, distance);
    }
    this.orbit.enabled = mode === 'orbit';
    this.fly.setEnabled(mode === 'fly');
    this.walk.setEnabled(mode === 'walk');
    if (mode === 'orbit') this.orbit.update();
    this.invalidate();
  }

  #free() {
    const { clientWidth: w, clientHeight: h } = this.canvas;
    const i = this.insets;
    return { w: Math.max(w - i.left - i.right, 80), h: Math.max(h - i.top - i.bottom, 80) };
  }

  /** @returns {boolean} false when the model has no such part */
  applyView(id, car, { animate = true, again = false } = {}) {
    const free = this.#free();
    const view = this.formation && resolveView(id, this.formation, car, { portrait: free.w < free.h });
    if (!view) return false;
    if (!again) this.visit += 1;
    if (this.mode !== 'orbit') this.#leaveFlyForView();
    this.preset = { id, car };
    const target = view.box.getCenter(new Vector3());
    const right = new Vector3(0, 1, 0).cross(view.dir).normalize();
    const up = new Vector3().crossVectors(view.dir, right);
    const tanV = Math.tan(MathUtils.degToRad(FOV / 2)) * (free.h / this.canvas.clientHeight);
    const tanH = tanV * (free.w / free.h);
    const corners = Array.from({ length: 8 }, (_, i) => new Vector3(
      i & 1 ? view.box.max.x : view.box.min.x,
      i & 2 ? view.box.max.y : view.box.min.y,
      i & 4 ? view.box.max.z : view.box.min.z,
    ));
    let distance = 0;
    // A long train seen at an angle is not symmetric on screen: move the target until its outline is centred.
    for (let pass = 0; pass < 6; pass++) {
      const local = corners.map((c) => {
        const p = c.clone().sub(target);
        return { x: p.dot(right), y: p.dot(up), z: p.dot(view.dir) };
      });
      distance = Math.max(...local.map((p) => Math.max(Math.abs(p.x) / tanH, Math.abs(p.y) / tanV) + p.z));
      const xs = local.map((p) => p.x / (distance - p.z));
      const ys = local.map((p) => p.y / (distance - p.z));
      target.addScaledVector(right, ((Math.max(...xs) + Math.min(...xs)) / 2) * distance);
      target.addScaledVector(up, ((Math.max(...ys) + Math.min(...ys)) / 2) * distance);
    }
    distance = MathUtils.clamp(distance * (view.pad ?? 1.08), 0.4, 220);
    const position = target.clone().addScaledVector(view.dir, distance);
    this.#moveTo(position, this.#pivot(view, position, distance), animate && !this.reducedMotion);
    return true;
  }

  /** Point on the line of sight to orbit around: where it passes the axis of the train, within the framed region. */
  #pivot({ box, dir }, position, distance) {
    const centre = box.getCenter(new Vector3());
    const across = dir.x * dir.x + dir.y * dir.y;
    let reach = across > 0.002 ? ((position.x - centre.x) * dir.x + (position.y - centre.y) * dir.y) / across : distance;
    if (Math.abs(dir.z) > 0.05) {
      const ends = [(position.z - box.min.z) / dir.z, (position.z - box.max.z) / dir.z];
      reach = MathUtils.clamp(reach, Math.max(Math.min(...ends), 0.3), Math.max(...ends));
    }
    return position.clone().addScaledVector(dir, -Math.max(reach, 0.3));
  }

  #leaveFlyForView() {
    this.setCameraMode('orbit');
    this.onModeChange?.('orbit');
  }

  #moveTo(position, target, animate) {
    const to = new Spherical().setFromVector3(position.clone().sub(target));
    if (!animate) {
      this.flight = null;
      this.orbit.target.copy(target);
      this.camera.position.copy(position);
      this.#settle();
      return;
    }
    const from = new Spherical().setFromVector3(this.camera.position.clone().sub(this.orbit.target));
    // Turn the short way round.
    to.theta = from.theta + MathUtils.euclideanModulo(to.theta - from.theta + Math.PI, Math.PI * 2) - Math.PI;
    this.flight = { t: 0, from, to, fromTarget: this.orbit.target.clone(), toTarget: target.clone() };
    this.invalidate();
  }

  #stepFlight(dt) {
    const f = this.flight;
    f.t = Math.min(f.t + dt / 0.75, 1);
    const k = f.t * f.t * (3 - 2 * f.t);
    const s = new Spherical(
      Math.exp(MathUtils.lerp(Math.log(f.from.radius), Math.log(f.to.radius), k)),
      MathUtils.lerp(f.from.phi, f.to.phi, k),
      MathUtils.lerp(f.from.theta, f.to.theta, k),
    );
    this.orbit.target.lerpVectors(f.fromTarget, f.toTarget, k);
    this.camera.position.setFromSpherical(s).add(this.orbit.target);
    if (f.t >= 1) this.flight = null;
    this.#settle();
  }

  /** Apply a camera position without leftover damping. */
  #settle() {
    const damping = this.orbit.enableDamping;
    this.orbit.enableDamping = false;
    this.orbit.update();
    this.orbit.enableDamping = damping;
    this.invalidate();
  }

  /** Keyboard control in orbit mode. Angles in radians, zoom as a distance factor, pan in fractions of the distance. */
  nudge({ azimuth = 0, polar = 0, zoom = 1, panX = 0, panY = 0 }) {
    if (this.mode !== 'orbit') return;
    this.#takeOver();
    const { target } = this.orbit;
    const s = new Spherical().setFromVector3(this.camera.position.clone().sub(target));
    s.theta += azimuth;
    s.phi = MathUtils.clamp(s.phi + polar, 0.002, Math.PI - 0.012);
    s.radius = MathUtils.clamp(s.radius * zoom, this.orbit.minDistance, this.orbit.maxDistance);
    if (panX || panY) {
      const e = this.camera.matrixWorld.elements;
      target.add(new Vector3(e[0], e[1], e[2]).multiplyScalar(panX * s.radius)).add(new Vector3(e[4], e[5], e[6]).multiplyScalar(panY * s.radius));
    }
    this.camera.position.setFromSpherical(s).add(target);
    this.#settle();
  }

  // ---- Rendering ----

  resize() {
    const { clientWidth: w, clientHeight: h } = this.canvas.parentElement;
    if (!w || !h) return;
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, this.quality.pixels) * this.scale);
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.#updateLens();
    // A resized canvas is blank until the next frame, so draw at once.
    this.#render();
  }

  #updateLens() {
    this.camera.fov = this.mode !== 'walk' ? FOV : this.camera.aspect < 1 ? FOV_INSIDE.tall : FOV_INSIDE.wide;
    this.#updateProjection();
  }

  #updateProjection() {
    const { clientWidth: w, clientHeight: h } = this.canvas.parentElement;
    const { left, right, top, bottom } = this.insets;
    if (!w || !h) return;
    this.camera.setViewOffset(w, h, (right - left) / 2, (bottom - top) / 2, w, h);
  }

  /** Draw one frame soon. */
  invalidate() {
    this.dirty = true;
    if (!this.frame) this.frame = requestAnimationFrame((t) => this.#tick(t));
  }

  #tick(now) {
    this.frame = 0;
    clearTimeout(this.timer);
    const dt = this.last ? Math.max((now - this.last) / 1000, 0) : 0;
    this.last = now;
    const step = Math.min(dt, this.resting ? 1 / 60 : 0.1);      // what starts now has not been moving since the last frame
    let active = false;
    if (this.flight) {
      this.#stepFlight(step);
      active = true;
    } else if (this.mode === 'orbit' && this.orbit.enableDamping) this.orbit.update();
    active = this.fly.update(step) || this.walk.update(step) || active;
    active = this.#stepMoves(step) || active;
    active = this.#adaptEye(step) || active;
    if (this.mode === 'walk') this.#lookAhead();

    let nextIn = Infinity;
    if (this.formation) {
      // The signs keep real time; the wheels follow the shortened step, like the track, when frames are far apart.
      // Inside, the set gathers and loses speed like a train, because the straps show it.
      const riding = this.mode === 'walk' && this.ride.update(step, this.speed);
      if (this.mode !== 'walk') this.ride.jump(this.speed);
      const { speed } = this.ride;
      const motion = this.swayOn ? this.motion ?? this.ride.motion : undefined;
      const r = this.formation.update(dt, { speed: dt > 0 ? speed * (step / dt) : 0, motion, step });
      if (r.doors) this.renderer.shadowMap.needsUpdate = true;
      else if (this.doorsMoved && this.mode === 'walk') {       // the open doorway shows in the reflections
        this.inside.forgetProbes();
        this.dirty = true;
      }
      this.doorsMoved = r.doors;
      active ||= riding;
      if (speed) {
        if (!this.reducedMotion) this.track.scroll(speed * step);
        this.platform.scroll(this.reducedMotion ? 1000 : speed * step);
        active = true;
      } else if (this.platform.arrive()) this.#platformChanged();
      active ||= r.active;
      this.dirty ||= r.changed;
      nextIn = r.nextIn;
    }
    this.#adapt(dt, active || this.dirty);
    if (this.dirty || active) this.#render();
    this.sound.follow(this.camera, this.#ears());
    this.resting = !active;
    if (active && !this.frame) this.frame = requestAnimationFrame((t) => this.#tick(t));
    else if (!this.frame && nextIn < Infinity) this.timer = setTimeout(() => { this.frame ||= requestAnimationFrame((t) => this.#tick(t)); }, nextIn * 1000 + 20);
  }

  /** Lower the resolution while a slow device is moving, and restore it for the still image. A chosen quality stays as it is. */
  #adapt(dt, moving) {
    clearTimeout(this.sharpen);
    if (this.qualityId === 'auto' && moving && dt > 0 && dt < 0.5) {
      if (this.guide.frame(dt, this.scale <= 0.5)) {
        this.#applyQuality(QUALITY[this.guide.level]);
        this.resize();
      }
      this.slow = dt > 0.045 ? this.slow + 1 : 0;
      if (this.slow > 5 && this.scale > 0.5) {
        this.slow = 0;
        this.#setScale(this.scale > 0.8 ? 0.7 : 0.5);
      }
    }
    if (this.scale < 1) this.sharpen = setTimeout(() => this.#setScale(1), 600);
  }

  #setScale(scale) {
    if (this.scale === scale) return;
    this.scale = scale;
    this.resize();
  }

  #render() {
    this.dirty = false;
    const { camera, lighting, track } = this;
    if (this.mode === 'orbit') camera.lookAt(this.orbit.target);
    camera.updateMatrixWorld();
    const p = camera.position;
    // Near plane from the distance to the nearest surface, so depth precision follows the viewing distance.
    const gap = this.box.isEmpty() ? 10 : this.box.distanceToPoint(p);
    const walking = this.mode === 'walk';
    camera.near = walking ? 0.04 : MathUtils.clamp(Math.min(gap, Math.abs(p.y)) * 0.4, 0.02, 4);
    camera.far = 420 + camera.near;
    camera.updateProjectionMatrix();
    // From below the track there is nothing to shade the floor, and the ground's light is brought up for inspection.
    const below = p.y < BED_Y;
    track.group.visible = !below;
    this.platform.prepare(p, this.mode === 'orbit' ? this.orbit.target : null);
    this.shading.uniforms.underStrength.value = below ? 0 : lighting.mode.under;
    this.scene.environmentIntensity = lighting.mode.env * (below ? 1.7 : 1);
    lighting.sky.position.copy(p);
    this.halos.update(camera);
    const reach = this.mode === 'orbit' ? p.distanceTo(this.orbit.target) : gap;
    const focus = this.mode === 'orbit' ? this.orbit.target.z : p.z;
    lighting.setOpenness(walking ? this.walk.openness : 0);
    if (walking && !this.walk.out) lighting.setFocus(this.inside.car.root.position.z, 10.5);
    else if (reach < 22) lighting.setFocus(MathUtils.clamp(focus, -40, 40), 13);
    else lighting.setFocus(0, 42);
    track.setDetail(reach < 22 ? focus : null);
    this.inside.prepare(camera);
    this.renderer.render(this.scene, camera);
  }

  /** The current view as PNG, without the offset that makes room for the controls. */
  async screenshot({ label } = {}) {
    const insets = { ...this.insets };
    const { scale } = this;
    this.insets = { left: 0, right: 0, top: 0, bottom: 0 };
    this.scale = 1;
    this.resize();
    const out = document.createElement('canvas');
    out.width = this.canvas.width;
    out.height = this.canvas.height;
    const ctx = out.getContext('2d');
    ctx.drawImage(this.canvas, 0, 0);
    this.insets = insets;
    this.scale = scale;
    this.resize();
    if (label) {
      const size = Math.max(Math.round(out.width / 60), 16);
      ctx.font = `600 ${size}px sans-serif`;
      ctx.textBaseline = 'top';
      ctx.fillStyle = '#111';
      ctx.fillRect(0, 0, ctx.measureText(label).width + size * 1.4, size * 2);
      ctx.fillStyle = '#fff';
      ctx.fillText(label, size * 0.7, size * 0.5);
    }
    return new Promise((resolve, reject) => {
      out.toBlob((b) => (b ? resolve(b) : reject(new Error('toBlob returned null'))), 'image/png');
    });
  }

  dispose() {
    cancelAnimationFrame(this.frame);
    clearTimeout(this.timer);
    clearTimeout(this.sharpen);
    this.resizeObserver.disconnect();
    this.orbit.dispose();
    this.fly.dispose();
    this.walk.dispose();
    this.inside.dispose();
    this.formation?.dispose();
    this.halos.dispose();
    this.track.dispose();
    this.platform.dispose();
    this.shading.dispose();
    this.lighting.dispose();
    this.renderer.dispose();
  }
}
