import { Euler, MathUtils, Vector3 } from 'three';

const KEYS = {
  KeyW: 'forward', KeyS: 'back', KeyA: 'left', KeyD: 'right', KeyE: 'up', KeyQ: 'down',
  ArrowUp: 'forward', ArrowDown: 'back', ArrowLeft: 'left', ArrowRight: 'right', PageUp: 'up', PageDown: 'down',
};
const AXES = { forward: [2, -1], back: [2, 1], left: [0, -1], right: [0, 1], up: [1, 1], down: [1, -1] };

/** Free camera: drag to look, keys or `press` to move. */
export class FlyControls {
  constructor(camera, element, onChange) {
    this.camera = camera;
    this.element = element;
    this.onChange = onChange;
    this.enabled = false;
    this.held = new Map();
    this.fast = false;
    this.velocity = new Vector3();
    this.euler = new Euler(0, 0, 0, 'YXZ');
    this.pointer = null;
    this.abort = new AbortController();
    const { signal } = this.abort;
    element.addEventListener('pointerdown', (e) => {
      if (!this.enabled || this.pointer) return;
      this.pointer = { id: e.pointerId, x: e.clientX, y: e.clientY };
      element.setPointerCapture(e.pointerId);
    }, { signal });
    element.addEventListener('pointermove', (e) => {
      if (this.pointer?.id !== e.pointerId) return;
      this.look(e.clientX - this.pointer.x, e.clientY - this.pointer.y);
      Object.assign(this.pointer, { x: e.clientX, y: e.clientY });
    }, { signal });
    for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) {
      element.addEventListener(type, (e) => { if (this.pointer?.id === e.pointerId) this.pointer = null; }, { signal });
    }
    element.addEventListener('wheel', (e) => {
      if (!this.enabled) return;
      e.preventDefault();
      this.camera.translateZ(Math.sign(e.deltaY) * 0.5);
      this.#limit();
      this.onChange();
    }, { signal, passive: false });
    element.addEventListener('keydown', (e) => {
      this.fast = e.shiftKey;
      if (!this.enabled || !KEYS[e.code] || e.ctrlKey || e.metaKey || e.altKey) return;
      e.preventDefault();
      this.press(KEYS[e.code], true, e.code);
    }, { signal });
    window.addEventListener('keyup', (e) => {
      this.fast = e.shiftKey;
      if (KEYS[e.code]) this.press(KEYS[e.code], false, e.code);
    }, { signal });
    window.addEventListener('blur', () => this.held.clear(), { signal });
  }

  setEnabled(on) {
    this.enabled = on;
    this.held.clear();
    this.velocity.set(0, 0, 0);
    this.pointer = null;
  }

  /** @param {'forward'|'back'|'left'|'right'|'up'|'down'} direction */
  press(direction, down, source = 'button') {
    if (down) this.held.set(source, direction);
    else this.held.delete(source);
    this.onChange();
  }

  look(dx, dy) {
    this.euler.setFromQuaternion(this.camera.quaternion, 'YXZ');
    this.euler.y += dx * 0.0032;
    this.euler.x = MathUtils.clamp(this.euler.x + dy * 0.0032, -1.55, 1.55);
    this.euler.z = 0;
    this.camera.quaternion.setFromEuler(this.euler);
    this.onChange();
  }

  /** @returns {boolean} true while moving */
  update(dt) {
    if (!this.enabled) return false;
    const goal = new Vector3();
    for (const d of this.held.values()) goal.setComponent(AXES[d][0], goal.getComponent(AXES[d][0]) + AXES[d][1]);
    goal.clampLength(0, 1).multiplyScalar(this.fast ? 14 : 4);
    this.velocity.lerp(goal, 1 - Math.exp(-dt * 10));
    if (this.velocity.lengthSq() < 1e-4) {
      this.velocity.set(0, 0, 0);
      return this.held.size > 0;
    }
    const step = this.velocity.clone().multiplyScalar(dt);
    const up = step.y;
    step.y = 0;
    this.camera.position.add(step.applyQuaternion(this.camera.quaternion));
    this.camera.position.y += up;
    this.#limit();
    return true;
  }

  #limit() {
    const p = this.camera.position;
    p.set(MathUtils.clamp(p.x, -120, 120), MathUtils.clamp(p.y, -6, 80), MathUtils.clamp(p.z, -160, 160));
  }

  dispose() {
    this.abort.abort();
  }
}
