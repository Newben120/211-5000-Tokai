import { MathUtils, Vector3 } from 'three';

// Sound of the passenger doors: recordings of the real set, played at every door in time with its movement.
// The recordings may be missing (see RECOVERY.md); the doors are then silent and the switch is not offered.
const FILES = import.meta.glob('/assets/sound/door_*.mp3', { eager: true, query: '?url', import: 'default' });
const file = (name) => FILES[`/assets/sound/${name}.mp3`];

const KEY = 'k20.sound';
const LEVEL = 0.85;
const NEAR = { refDistance: 3, rolloffFactor: 0.7 };   // falls off slower than in the open, or the doors could not be heard in a view of the whole train
const WALL = { gain: 0.35, tone: 700 };  // what comes through a wall: how much of it, and up to which frequency
const CLEAR = 20000;
const AIR = 343;                         // speed of sound; far doors are held back by this, but never so long that it shows
const LAG = 0.06;
const FADE = 0.05;

/** Plays the sound of each door. Knows nothing of the scene: the viewer tells where the doors and the ears are. */
export class DoorSound {
  /** @param {{open: {lead: number}, close: {lead: number}}} timing seconds from the start of a recording to the first movement of the door */
  constructor(timing) {
    this.timing = timing;
    this.available = Boolean(timing && file('door_open') && file('door_close'));
    this.on = this.available && this.#stored();
    this.voices = new Map();             // 'carId/L1' -> what it plays now
    this.bytes = null;
    this.buffers = null;
    this.context = null;
    // Browsers let a page sound only after a touch or a key. Made ready at the first of them, the first door is heard from its beginning.
    const wake = () => {
      for (const type of ['pointerup', 'keydown']) removeEventListener(type, wake);
      if (this.on) this.#ready().catch((error) => console.warn(error));
    };
    if (this.available) for (const type of ['pointerup', 'keydown']) addEventListener(type, wake);
  }

  #stored() {
    try {
      return localStorage.getItem(KEY) !== 'off';
    } catch {
      return true;                       // storage is not allowed here
    }
  }

  setOn(on) {
    this.on = on && this.available;
    try {
      localStorage.setItem(KEY, on ? 'on' : 'off');
    } catch { /* the choice then holds for this visit */ }
    if (!on) for (const id of [...this.voices.keys()]) this.stop(id);
  }

  /** Fetch the recordings ahead, so that the first door is not silent. */
  load() {
    this.bytes ??= Promise.all(['open', 'close', 'chime'].map(async (name) => {
      const url = file(`door_${name}`);
      if (!url) return [name, null];
      const answer = await fetch(url);
      if (!answer.ok) throw new Error(`${url}: ${answer.status}`);
      return [name, await answer.arrayBuffer()];
    })).catch((error) => {
      this.bytes = null;                 // may be tried again
      throw error;
    });
    return this.bytes;
  }

  async #ready() {
    this.context ??= this.#open();
    const running = this.context.state === 'running' ? null : this.context.resume();
    this.buffers ??= this.load().then((all) => Promise.all(all.map(async ([name, data]) => [name, data && await this.context.decodeAudioData(data.slice(0))]))).then(Object.fromEntries)
      .catch((error) => {
        this.buffers = null;
        throw error;
      });
    await running;
    return this.buffers;
  }

  #open() {
    const context = new (window.AudioContext ?? window.webkitAudioContext)();
    this.master = context.createGain();
    this.master.gain.value = LEVEL;
    const limit = context.createDynamicsCompressor();      // twelve doors at once
    limit.threshold.value = -10;
    limit.ratio.value = 8;
    this.master.connect(limit).connect(context.destination);
    return context;
  }

  /**
   * A door has been told to move.
   * @param {string} id @param {{action: 'open' | 'close', wait: number, at: number}} order see DoorDriver, 'door:signal'
   * @param {() => {position: Vector3, clear: number}} where place of the door; clear: 1 = heard freely, 0 = through a wall
   */
  async play(id, { action, wait, at }, where) {
    this.stop(id);
    if (!this.on) return;
    const asked = performance.now();
    const voice = { where, nodes: null };
    this.voices.set(id, voice);
    let buffers;
    try {
      buffers = await this.#ready();
    } catch (error) {
      console.warn(error);
    }
    if (this.voices.get(id) !== voice) return;             // told otherwise in the meantime
    // Place in the recording that belongs to this moment; before its beginning the sound still has to wait.
    const now = this.timing[action].lead + at - wait + (performance.now() - asked) / 1000;
    if (!buffers || now > buffers[action].duration) {
      this.voices.delete(id);
      return;
    }
    const { context } = this;
    const out = new PannerNode(context, { panningModel: 'equalpower', distanceModel: 'inverse', ...NEAR });
    const tone = new BiquadFilterNode(context, { type: 'lowpass', frequency: CLEAR, Q: 0.5 });
    const gain = new GainNode(context, { gain: 1 });
    gain.connect(tone).connect(out).connect(this.master);
    voice.nodes = { out, tone, gain };
    this.#place(voice, true);
    const lag = this.ears ? Math.min(this.ears.distanceTo(voice.where().position) / AIR, LAG) : 0;
    const start = (buffer, from) => {
      const source = new AudioBufferSourceNode(context, { buffer });
      source.connect(gain);
      source.start(context.currentTime + lag + Math.max(-from, 0), Math.max(from, 0));
      return source;
    };
    const source = start(buffers[action], now);
    voice.sources = [source];
    // A door that turns back half way starts in the middle of the recording, past its chime.
    if (at > 0 && buffers.chime) voice.sources.push(start(buffers.chime, 0));
    let left = voice.sources.length;
    for (const s of voice.sources) s.onended = () => {
      left -= 1;
      if (left) return;
      out.disconnect();
      if (this.voices.get(id) === voice) this.voices.delete(id);
    };
  }

  stop(id) {
    const voice = this.voices.get(id);
    if (!voice) return;
    this.voices.delete(id);
    if (!voice.nodes) return;
    const t = this.context.currentTime;
    voice.nodes.gain.gain.setTargetAtTime(0, t, FADE / 3);
    for (const s of voice.sources) s.stop(t + FADE * 2);
  }

  /** Follow the camera while something sounds. @param {import('three').Camera} camera */
  follow(camera) {
    this.ears = (this.ears ?? new Vector3()).setFromMatrixPosition(camera.matrixWorld);
    if (!this.voices.size || !this.context) return;
    const { listener, currentTime: t } = this.context;
    const { x, y, z } = this.ears;
    const ahead = camera.getWorldDirection(new Vector3());
    const up = new Vector3(0, 1, 0).applyQuaternion(camera.quaternion);
    if (listener.positionX) {
      const values = { positionX: x, positionY: y, positionZ: z, forwardX: ahead.x, forwardY: ahead.y, forwardZ: ahead.z, upX: up.x, upY: up.y, upZ: up.z };
      for (const [k, v] of Object.entries(values)) listener[k].setTargetAtTime(v, t, 0.02);
    } else {
      listener.setPosition(x, y, z);
      listener.setOrientation(ahead.x, ahead.y, ahead.z, up.x, up.y, up.z);
    }
    for (const voice of this.voices.values()) if (voice.nodes) this.#place(voice, false);
  }

  #place(voice, first) {
    const { position, clear } = voice.where();
    const { out, tone, gain } = voice.nodes;
    const t = this.context.currentTime;
    out.positionX.value = position.x;
    out.positionY.value = position.y;
    out.positionZ.value = position.z;
    const frequency = WALL.tone * (CLEAR / WALL.tone) ** clear;
    const loud = MathUtils.lerp(WALL.gain, 1, clear);
    if (first) {
      tone.frequency.value = frequency;
      gain.gain.value = loud;
    } else {
      tone.frequency.setTargetAtTime(frequency, t, 0.08);
      gain.gain.setTargetAtTime(loud, t, 0.08);
    }
  }
}
