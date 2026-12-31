import { Euler, MathUtils, Vector3 } from 'three';

const KEYS = { KeyW: [0, -1], ArrowUp: [0, -1], KeyS: [0, 1], ArrowDown: [0, 1], KeyA: [-1, 0], KeyD: [1, 0] };
const TURNS = { ArrowLeft: [1, 0], ArrowRight: [-1, 0], PageUp: [0, 1], PageDown: [0, -1] };   // to the left, upwards
const TURN = 1.5;                       // rad/s
const EYE = { stand: 1.58, sit: 1.16 };
const BODY = 0.2;                       // radius of the visitor
const PACE = 1.35;                      // m/s
const COUPLING = 10;                    // from the middle of a car to the plane where it meets the next, metres
const STRIDE = 0.08;                    // longest way between two looks at the walls: less than half the body, so that no thin door is jumped over
const SKIN = 1.475;                     // outer face of a car, metres from the axis
const SILL = [1.4, 1.62];               // from the floor of the car to the platform
const TAP = { time: 350, way: 7 };      // a touch that stays shorter and moves less is meant for what lies under it

/** Walking inside a car and on a platform beside it: drag to look, keys or a stick to move, walls and seats are solid. */
export class WalkControls {
  constructor(camera, element, onChange) {
    Object.assign(this, { camera, element, onChange, enabled: false, posture: 'stand', space: null });
    this.held = new Map();
    this.turning = new Map();
    this.out = false;                    // on the platform
    this.stick = { x: 0, y: 0 };
    this.fast = false;
    this.velocity = new Vector3();
    this.at = new Vector3();              // feet, in the frame of the car
    this.origin = new Vector3();          // the car in the scene
    this.eye = EYE.stand;
    this.euler = new Euler(0, 0, 0, 'YXZ');
    this.pointer = null;
    this.abort = new AbortController();
    const { signal } = this.abort;
    element.addEventListener('pointerdown', (e) => {
      if (!this.enabled || this.pointer) return;
      this.pointer = { id: e.pointerId, x: e.clientX, y: e.clientY, way: 0, since: performance.now(), grip: this.onGrab?.(e.clientX, e.clientY) };
      element.setPointerCapture(e.pointerId);
    }, { signal });
    element.addEventListener('pointermove', (e) => {
      if (!this.enabled || this.pointer?.id !== e.pointerId) return;
      this.pointer.way += Math.abs(e.clientX - this.pointer.x) + Math.abs(e.clientY - this.pointer.y);
      if (!this.pointer.grip) this.look(e.clientX - this.pointer.x, e.clientY - this.pointer.y);
      else if (this.pointer.way >= TAP.way) this.pointer.grip.move(e.clientX, e.clientY);
      Object.assign(this.pointer, { x: e.clientX, y: e.clientY });
    }, { signal });
    for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) {
      element.addEventListener(type, (e) => {
        if (this.pointer?.id !== e.pointerId) return;
        const { way, since, grip } = this.pointer;
        this.pointer = null;
        if (type !== 'pointerup' || way >= TAP.way || performance.now() - since >= TAP.time) return;
        if (grip) grip.tap(e.clientX, e.clientY);
        else this.onTap?.(e.clientX, e.clientY);
      }, { signal });
    }
    element.addEventListener('keydown', (e) => {
      this.fast = e.shiftKey;
      if (!this.enabled || !(KEYS[e.code] || TURNS[e.code]) || e.ctrlKey || e.metaKey || e.altKey) return;
      e.preventDefault();
      if (KEYS[e.code]) this.held.set(e.code, KEYS[e.code]);
      else this.turning.set(e.code, TURNS[e.code]);
      this.onChange();
    }, { signal });
    window.addEventListener('keyup', (e) => { this.fast = e.shiftKey; this.held.delete(e.code); this.turning.delete(e.code); }, { signal });
    window.addEventListener('blur', () => this.#letGo(), { signal });
  }

  #letGo() {
    this.held.clear();
    this.turning.clear();
  }

  setEnabled(on) {
    this.enabled = on;
    this.out = false;
    this.#letGo();
    this.stick = { x: 0, y: 0 };
    this.velocity.set(0, 0, 0);
    this.pointer = null;
  }

  /** @param {{space: object, origin: Vector3, x: number, z: number, yaw: number, pitch?: number, posture?: 'stand' | 'sit', seat?: object}} place seat: the one that is sat on, if not a common one */
  enter({ space, origin, x, z, yaw, pitch = 0, posture = 'stand', seat = null }) {
    this.space = space;
    this.origin.copy(origin);
    this.at.set(x, space.floor, z);
    this.posture = posture;
    this.seat = seat;
    this.eye = (posture === 'sit' && seat?.eye) || EYE[posture];
    this.euler.set(pitch, yaw, 0);
    this.#apply();
  }

  /** The visitor has stepped over into another car: same place in the scene, other walls. */
  handOver(space, origin) {
    this.at.add(this.origin).sub(origin);
    this.space = space;
    this.origin.copy(origin);
  }

  /** In the driver's cab rather than in the saloon. */
  get inCab() {
    const { cab } = this.space ?? {};
    return Boolean(cab) && !this.out && this.at.z * cab.end > cab.z * cab.end;
  }

  /** How far the eye is out in the open: 0 in the car, 1 on the platform. */
  get openness() {
    return this.out || this.#yard ? MathUtils.smoothstep(Math.abs(this.at.x), SILL[0] - 0.25, SILL[1] + 0.25) : 0;
  }

  /** The platform with the door next to the visitor, or null. */
  get #yard() {
    return this.platform?.() ?? null;
  }

  /** From the platform back into the car, through the nearest door. */
  comeIn() {
    if (!this.out) return;
    this.at.x = Math.sign(this.at.x) * 0.7;
    this.at.z = this.#exit().z;
    this.velocity.set(0, 0, 0);
    this.#apply();
    this.onChange();
  }

  #exit() {
    return this.space.exits.reduce((a, b) => (Math.abs(b.z - this.at.z) < Math.abs(a.z - this.at.z) ? b : a));
  }

  /** Sit down on the nearest seat, or get up again. @returns {boolean} seated */
  toggleSeat() {
    if (this.out) return false;
    if (this.posture === 'sit') {
      this.posture = 'stand';
      if (this.seat?.stand) Object.assign(this.at, this.seat.stand);
      else this.at.x = MathUtils.clamp(this.at.x, -0.55, 0.55);
      this.seat = null;
      this.#push();
    } else {
      const d = (s) => Math.hypot(s.x - this.at.x, s.z - this.at.z);
      const here = this.space.seats.filter((s) => (s.room === 'cab') === this.inCab);
      const seat = here.reduce((a, b) => (d(b) < d(a) ? b : a));
      this.at.set(seat.x, this.space.floor, seat.z);
      this.posture = 'sit';
      this.seat = seat;
      this.euler.set(seat.eye ? -0.2 : -0.04, seat.yaw, 0);
    }
    this.eye = this.seat?.eye ?? EYE[this.posture];
    this.velocity.set(0, 0, 0);
    this.#apply();
    this.onChange();
    return this.posture === 'sit';
  }

  /** @param {number} x right @param {number} y back, both -1..1 */
  setStick(x, y) {
    this.stick = { x, y };
    this.onChange();
  }

  look(dx, dy) {
    const k = 0.0021 * (this.camera.fov / 45);
    this.euler.y += dx * k;
    this.euler.x = MathUtils.clamp(this.euler.x + dy * k, -1.4, 1.4);
    this.#apply();
    this.onChange();
  }

  /** @returns {boolean} true while moving */
  update(dt) {
    if (!this.enabled || !this.space) return false;
    const turns = [...this.turning.values()];
    if (turns.length) {
      const [yaw, pitch] = turns.reduce(([a, b], [c, d]) => [a + c, b + d], [0, 0]);
      this.euler.y += yaw * TURN * dt;
      this.euler.x = MathUtils.clamp(this.euler.x + pitch * TURN * 0.6 * dt, -1.4, 1.4);
      this.#apply();
    }
    const goal = new Vector3(this.stick.x, 0, this.stick.y);
    for (const [x, z] of this.held.values()) goal.add(new Vector3(x, 0, z));
    const wish = goal.lengthSq() > 0.01;
    if (wish && this.posture === 'sit') {
      this.toggleSeat();
      this.onStand?.();
    }
    goal.clampLength(0, 1).multiplyScalar(PACE * (this.fast ? 1.8 : 1)).applyAxisAngle(new Vector3(0, 1, 0), this.euler.y);
    this.velocity.lerp(goal, 1 - Math.exp(-dt * 9));
    if (!wish && this.velocity.lengthSq() < 1e-4) {
      this.velocity.set(0, 0, 0);
      return turns.length > 0;
    }
    const steps = Math.ceil((this.velocity.length() * dt) / STRIDE) || 1;
    let bumped = null;
    for (let i = 0; i < steps; i++) {
      const from = this.at.x;
      this.at.addScaledVector(this.velocity, dt / steps);
      this.#push(from);
      bumped ??= this.bumped;
    }
    this.#apply();
    if (bumped && wish) this.onBump?.(bumped);
    if (Math.abs(this.at.z) > COUPLING) this.onLeave?.(this.at.z > 0 ? 'front' : 'rear');
    return true;
  }

  /** Keep the visitor out of walls and furniture. @param {number} from x before this step */
  #push(from = this.at.x) {
    const { space, at } = this;
    this.bumped = null;
    if (Math.abs(from) > space.x[1] - BODY + 1e-6) {
      this.#side(from);
      return;
    }
    const shut = Object.keys(space.doors).filter((end) => !this.isOpen?.(end));
    for (const [x0, x1, z0, z1, end] of [...space.blocks, ...shut.map((e) => [...space.doors[e], e]), ...(this.openLeaves?.() ?? [])]) {
      const cx = MathUtils.clamp(at.x, x0, x1);
      const cz = MathUtils.clamp(at.z, z0, z1);
      let dx = at.x - cx;
      let dz = at.z - cz;
      const d = Math.hypot(dx, dz);
      if (d >= BODY) continue;
      if (end) this.bumped = end;
      if (d > 1e-5) {
        at.x = cx + (dx / d) * BODY;
        at.z = cz + (dz / d) * BODY;
      } else {                                               // the centre is inside: leave by the nearest edge
        const out = [[x0 - BODY - at.x, 0], [x1 + BODY - at.x, 0], [0, z0 - BODY - at.z], [0, z1 + BODY - at.z]];
        [dx, dz] = out.reduce((a, b) => (Math.abs(b[0]) + Math.abs(b[1]) < Math.abs(a[0]) + Math.abs(a[1]) ? b : a));
        at.x += dx;
        at.z += dz;
      }
    }
    this.#side(from);
    at.z = MathUtils.clamp(at.z, space.z[0] + BODY, space.z[1] - BODY);
  }

  /** The sides of the car: solid, but for the open doors where there is a platform. @param {number} from x before this step */
  #side(from) {
    const { space, at, origin } = this;
    const [inner, outer] = [space.x[1] - BODY, SKIN + BODY];
    const yard = this.#yard;
    if (!yard) {
      if (!this.out) at.x = MathUtils.clamp(at.x, -inner, inner);
      return;
    }
    const exit = this.#exit();
    const free = this.exitOpen?.(yard.side, exit.door) ? space.exitHalf - BODY : -1;
    const [was, x] = [from * yard.side, at.x * yard.side];
    let to = x;
    if (was > inner + 1e-6 && was < outer - 1e-6) {          // in the doorway
      if (free < 0) to = was < (inner + outer) / 2 ? inner : outer;
      else if (x > inner && x < outer) at.z = MathUtils.clamp(at.z, exit.z - free, exit.z + free);
    } else if (Math.abs(at.z - exit.z) > free) to = was <= inner + 1e-6 ? Math.min(x, inner) : Math.max(x, outer);
    at.x = MathUtils.clamp(to, -inner, yard.back - BODY) * yard.side;
    if (to > inner) at.z = MathUtils.clamp(at.z + origin.z, -yard.half + BODY, yard.half - BODY) - origin.z;
  }

  #apply() {
    const yard = this.#yard;
    const x = Math.abs(this.at.x);
    const out = yard ? x > (SILL[0] + SILL[1]) / 2 : this.out && x > this.space.x[1];
    if (yard) this.at.y = MathUtils.lerp(this.space.floor, yard.top - yard.fall * Math.max(x - yard.edge, 0), MathUtils.smoothstep(x, ...SILL));
    else if (!out) this.at.y = this.space.floor;
    if (out !== this.out) {
      this.out = out;
      this.onOut?.(out);
    }
    this.camera.position.copy(this.at).add(this.origin);
    this.camera.position.y += this.eye;
    this.camera.quaternion.setFromEuler(this.euler);
  }

  dispose() {
    this.abort.abort();
  }
}
