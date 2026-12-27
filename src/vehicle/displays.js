import { CanvasTexture, LinearFilter, LinearMipmapLinearFilter, MeshStandardMaterial, SRGBColorSpace } from 'three';
import { LED_KANJI, LED_LATIN, LED_SMALL, LED_WORDS, STROKES, STROKE_WIDTH } from './glyphs.js';

// Destination signs drawn on canvas textures. One texture is kept per sign type and shared by every
// sign of that type, so the whole set always shows the same thing.
//
// UV convention (CONTRACT.md): the bottom-left corner seen by the viewer is (0, 0) in Blender, which glTF
// stores as (0, 1). With flipY = false the canvas is therefore upright.

const FILM_PITCH = 1.12; // roll film: distance between frames, in window heights
const MAX_STEP = 0.1; // longest animation step in seconds, so a sleeping tab does not make the film jump

function defaultCreateCanvas(width, height) {
  if (typeof document !== 'undefined') return Object.assign(document.createElement('canvas'), { width, height });
  return new OffscreenCanvas(width, height);
}

const paths = new Map();
function kanji(ctx, char, cx, cy, size, color, oblique) {
  const d = STROKES[char];
  if (!d) return;
  if (!paths.has(char)) paths.set(char, new Path2D(d));
  ctx.save();
  ctx.translate(cx, cy);
  if (oblique) ctx.transform(1, 0, -0.2, 1, 0, 0);
  ctx.scale(size / 100, size / 100);
  ctx.translate(-50, -50);
  ctx.lineWidth = oblique ? STROKE_WIDTH * 1.12 : STROKE_WIDTH;
  ctx.lineJoin = 'miter';
  ctx.lineCap = 'butt';
  ctx.strokeStyle = color;
  ctx.stroke(paths.get(char));
  ctx.restore();
}

function latin(ctx, text, cx, cy, size, color) {
  ctx.fillStyle = color;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = `500 ${size}px Frutiger, "Segoe UI", "Noto Sans", Roboto, "Helvetica Neue", Arial, sans-serif`;
  ctx.fillText(text, cx, cy);
}

/** Common part of both sign kinds: textures and a backlit material. */
class Sign {
  constructor(width, height, createCanvas, { separateGlow = false } = {}) {
    this.width = width;
    this.height = height;
    this.canvas = createCanvas(width, height);
    this.ctx = this.canvas.getContext('2d');
    this.map = this.#texture(this.canvas);
    this.glowCanvas = separateGlow ? createCanvas(width, height) : null;
    this.glow = this.glowCanvas?.getContext('2d') ?? null;
    this.glowMap = this.glowCanvas ? this.#texture(this.glowCanvas) : this.map;
    this.material = new MeshStandardMaterial({
      name: 'mat_display_live',
      map: this.map,
      emissiveMap: this.glowMap,
      emissive: 0xffffff,
      emissiveIntensity: 0.3,
      roughness: 0.6,
      metalness: 0,
    });
  }

  #texture(canvas) {
    const t = new CanvasTexture(canvas);
    t.colorSpace = SRGBColorSpace;
    t.flipY = false;
    t.anisotropy = 8;
    t.minFilter = LinearMipmapLinearFilter;
    t.magFilter = LinearFilter;
    return t;
  }

  changed() {
    this.map.needsUpdate = true;
    if (this.glowCanvas) this.glowMap.needsUpdate = true;
  }

  dispose() {
    this.map.dispose();
    this.glowMap.dispose();
    this.material.dispose();
  }
}

/** Roll sign: a film of frames that scrolls vertically and may rest between two frames. */
class RollSign extends Sign {
  constructor(type, frames, drawFrame, { framesPerSecond, createCanvas }) {
    const width = 1024;
    const height = Math.round((width * type.size[1]) / type.size[0]);
    super(width, height, createCanvas);
    this.createCanvas = createCanvas;
    this.frames = frames;
    this.drawFrame = drawFrame;
    this.speed = framesPerSecond;
    this.cache = [];
    this.position = 0;
    this.target = 0;
  }

  get moving() {
    return this.position !== this.target;
  }

  #frame(i) {
    if (!this.cache[i]) {
      const c = this.createCanvas(this.width, Math.ceil(this.height * FILM_PITCH));
      const ctx = c.getContext('2d');
      this.drawFrame(ctx, this.frames[i], this.width, this.height, c.height);
      this.cache[i] = c;
    }
    return this.cache[i];
  }

  draw() {
    const { ctx, width, height } = this;
    const pitch = height * FILM_PITCH;
    const margin = (pitch - height) / 2;
    const first = Math.floor(this.position);
    const offset = (this.position - first) * pitch;
    ctx.drawImage(this.#frame(first), 0, -margin - offset);
    if (offset > 0) ctx.drawImage(this.#frame(Math.min(first + 1, this.frames.length - 1)), 0, pitch - margin - offset);
    // The film is lit from behind and falls off slightly toward the window edge.
    const v = ctx.createLinearGradient(0, 0, 0, height);
    v.addColorStop(0, 'rgba(20,24,20,.22)');
    v.addColorStop(0.16, 'rgba(20,24,20,0)');
    v.addColorStop(0.9, 'rgba(20,24,20,0)');
    v.addColorStop(1, 'rgba(20,24,20,.12)');
    ctx.fillStyle = v;
    ctx.fillRect(0, 0, width, height);
    const h = ctx.createLinearGradient(0, 0, width, 0);
    h.addColorStop(0, 'rgba(20,24,20,.2)');
    h.addColorStop(0.07, 'rgba(20,24,20,0)');
    h.addColorStop(0.93, 'rgba(20,24,20,0)');
    h.addColorStop(1, 'rgba(20,24,20,.2)');
    ctx.fillStyle = h;
    ctx.fillRect(0, 0, width, height);
    this.changed();
  }

  goTo(index, animate) {
    this.target = index;
    if (!animate) {
      this.position = index;
      this.draw();
    }
  }

  setPosition(p) {
    this.position = Math.min(Math.max(p, 0), this.frames.length - 1);
    this.target = this.position;
    this.draw();
  }

  step(dt) {
    if (!this.moving) return;
    const d = this.target - this.position;
    const s = this.speed * Math.min(dt, MAX_STEP);
    this.position = Math.abs(d) <= s ? this.target : this.position + Math.sign(d) * s;
    this.draw();
  }
}

/** 3-colour LED dot matrix alternating between Japanese and English. */
class LedSign extends Sign {
  constructor(type, createCanvas) {
    const cell = 12;
    const width = Math.round((type.matrix.columns * cell) / type.area[0]);
    const height = Math.round((width * type.size[1]) / type.size[0]);
    super(width, height, createCanvas, { separateGlow: true });
    this.type = type;
    this.cellX = cell;
    this.cellY = (height * type.area[1]) / type.matrix.rows;
    this.x0 = (width - type.matrix.columns * cell) / 2;
    this.y0 = (height - type.matrix.rows * this.cellY) / 2;
    this.interval = type.intervalSeconds;
    this.elapsed = 0;
    this.page = 0;
    this.pages = [[]];
  }

  setContent(service, destination) {
    this.pages = [this.#japanese(service, destination)];
    if (destination.latin && (service.latin || !service.led.frame)) this.pages.push(this.#english(service, destination));
    this.page = 0;
    this.elapsed = 0;
    this.draw();
  }

  static #put(cells, rows, col, row, color) {
    rows.forEach((line, y) => [...line].forEach((c, x) => c === '#' && cells.push([col + x, row + y, color])));
  }

  static #box(cells, x0, x1, y0, y1, color) {
    for (let x = x0; x <= x1; x++) cells.push([x, y0, color], [x, y1, color]);
    for (let y = y0 + 1; y < y1; y++) cells.push([x0, y, color], [x1, y, color]);
  }

  #japanese(service, destination) {
    const cells = [];
    const n = this.type.matrix.columns;
    const chars = [...destination.ja];
    let from = 0;
    let to = n;
    if (service.led.frame) {
      LedSign.#box(cells, 2, 29, 1, 14, service.led.color);
      [...service.ja].forEach((c, i) => LedSign.#put(cells, LED_SMALL[c], 5 + i * 12, 3, service.led.color));
      from = 34;
    } else {
      from = 10;
      to = n - 10;
    }
    const gap = chars.length > 1 ? (to - from - 18 * chars.length) / (chars.length - 1) : 0;
    chars.forEach((c, i) => LedSign.#put(cells, LED_KANJI[c], Math.round(from + i * (18 + gap)), 0, service.led.destinationColor));
    return cells;
  }

  #english(service, destination) {
    const cells = [];
    const n = this.type.matrix.columns;
    const letters = [...destination.latin];
    let from = 10;
    let to = n - 10;
    if (service.led.frame) {
      LedSign.#put(cells, LED_WORDS[service.latin], 5, 4, service.led.color);
      LedSign.#box(cells, 2, 29, 1, 14, service.led.color);
      LedSign.#put(cells, LED_WORDS.for, 32, 5, service.led.color);
      from = 49;
      to = n - 1;
    }
    const pitch = (to - from - 8) / Math.max(letters.length - 1, 1);
    letters.forEach((c, i) => LedSign.#put(cells, LED_LATIN[c], Math.round(from + i * pitch), 1, service.led.destinationColor));
    return cells;
  }

  draw() {
    const { ctx, glow, width, height, cellX, cellY, x0, y0 } = this;
    const { palette, matrix } = this.type;
    const r = Math.min(cellX, cellY) * 0.4;
    const px = (c) => x0 + (c + 0.5) * cellX;
    const py = (l) => y0 + (l + 0.5) * cellY;
    ctx.fillStyle = palette.panel;
    ctx.fillRect(0, 0, width, height);
    glow.fillStyle = '#000';
    glow.fillRect(0, 0, width, height);
    ctx.fillStyle = palette.unlit;
    ctx.beginPath();
    for (let y = 0; y < matrix.rows; y++) {
      for (let x = 0; x < matrix.columns; x++) {
        ctx.moveTo(px(x) + r, py(y));
        ctx.arc(px(x), py(y), r, 0, Math.PI * 2);
      }
    }
    ctx.fill();
    for (const color of ['red', 'green', 'orange']) {
      const cells = this.pages[this.page].filter((c) => c[2] === color);
      if (!cells.length) continue;
      glow.fillStyle = palette[color];
      glow.beginPath();
      for (const [x, y] of cells) {
        glow.moveTo(px(x) + r * 1.12, py(y));
        glow.arc(px(x), py(y), r * 1.12, 0, Math.PI * 2);
      }
      glow.fill();
    }
    this.changed();
  }

  get nextIn() {
    return this.pages.length > 1 ? Math.max(this.interval - this.elapsed, 0) : Infinity;
  }

  step(dt) {
    if (this.pages.length < 2) return false;
    this.elapsed += dt;
    if (this.elapsed < this.interval - 1e-3) return false;
    this.elapsed = 0;
    this.page = (this.page + 1) % this.pages.length;
    this.draw();
    return true;
  }
}

/**
 * All signs of one train set.
 * @param {object} data contents of data/displays.json
 * @param {{createCanvas?: (w: number, h: number) => HTMLCanvasElement | OffscreenCanvas}} [options]
 */
export class DisplaySet {
  constructor(data, { createCanvas = defaultCreateCanvas } = {}) {
    this.data = data;
    this.createCanvas = createCanvas;
    this.service = this.#find('services', data.default.service);
    this.destination = this.#find('destinations', data.default.destination);
    this.frontMode = data.default.frontMode;
    this.signs = new Map();
    this.halted = false;
    this.backlight = { roll: 0.3, led: 1.6 };
  }

  #find(list, id) {
    const item = this.data[list].find((d) => d.id === id);
    if (!item) throw new RangeError(`displays.json has no ${list} entry "${id}"`);
    return item;
  }

  /** Put the live sign of the given type on a mesh. */
  attach(mesh, typeId) {
    mesh.material = this.sign(typeId).material;
  }

  sign(typeId) {
    if (!this.signs.has(typeId)) {
      const type = this.data.types[typeId];
      if (!type) throw new RangeError(`displays.json has no type "${typeId}"`);
      const options = { framesPerSecond: this.data.roll.framesPerSecond, createCanvas: this.createCanvas };
      let sign;
      if (type.kind === 'led') sign = new LedSign(type, this.createCanvas);
      else if (typeId === 'front') sign = new RollSign(type, this.data.roll.front.frames, (...a) => this.#frontFrame(type, ...a), options);
      else sign = new RollSign(type, this.data.roll.side.frames, (...a) => this.#sideFrame(type, ...a), options);
      this.signs.set(typeId, sign);
      this.#show(typeId, sign, false);
      this.#light(sign);
    }
    return this.signs.get(typeId);
  }

  #sideFrame(type, ctx, [serviceId, destinationId], w, h, film) {
    const service = this.#find('services', serviceId);
    const destination = this.#find('destinations', destinationId);
    const l = type.layout;
    const top = (film - h) / 2;
    const { cream, ink } = this.data.colors;
    ctx.fillStyle = cream;
    ctx.fillRect(0, 0, w, film);
    ctx.fillStyle = service.side.background;
    ctx.fillRect(0, 0, w * l.split, film);
    [...service.ja].forEach((c, i) => kanji(ctx, c, w * l.serviceX[i], top + h * l.serviceY, h * l.serviceSize, service.side.text, service.oblique));
    [...destination.ja].forEach((c, i) => kanji(ctx, c, w * l.destinationX[i], top + h * l.destinationY, h * l.destinationSize, ink));
    if (destination.latin) latin(ctx, destination.latin, w * l.destinationX[1], top + h * l.latinY, h * l.latinSize, ink);
  }

  #frontFrame(type, ctx, id, w, h, film) {
    const l = type.layout;
    const top = (film - h) / 2;
    const service = this.data.services.find((s) => s.id === id);
    if (service) {
      ctx.fillStyle = service.front.background;
      ctx.fillRect(0, 0, w, film);
      [...service.ja].forEach((c, i) => kanji(ctx, c, w * l.serviceX[i], top + h * l.serviceY, h * l.serviceSize, service.front.text, service.oblique));
      return;
    }
    const destination = this.#find('destinations', id);
    const { frontGround, frontInk } = this.data.colors;
    ctx.fillStyle = frontGround;
    ctx.fillRect(0, 0, w, film);
    [...destination.ja].forEach((c, i) => kanji(ctx, c, w * l.destinationX[i], top + h * l.destinationY, h * l.destinationSize, frontInk));
    if (destination.latin) latin(ctx, destination.latin, w * l.destinationX[1], top + h * l.latinY, h * l.latinSize, frontInk);
  }

  #show(typeId, sign, animate) {
    if (sign instanceof LedSign) {
      sign.setContent(this.service, this.destination);
      return;
    }
    const index = typeId === 'front'
      ? sign.frames.indexOf(this.frontMode === 'service' ? this.service.id : this.destination.id)
      : sign.frames.findIndex(([s, d]) => s === this.service.id && d === this.destination.id);
    if (index < 0) throw new RangeError(`displays.json has no ${typeId} frame for ${this.service.id}/${this.destination.id}`);
    sign.goTo(index, animate);
  }

  #showAll(animate) {
    this.halted = false;
    for (const [id, sign] of this.signs) this.#show(id, sign, animate);
  }

  setServiceType(id, { animate = true } = {}) {
    this.service = this.#find('services', id);
    this.#showAll(animate);
  }

  setDestination(id, { animate = true } = {}) {
    this.destination = this.#find('destinations', id);
    this.#showAll(animate);
  }

  /** 'service' shows the service type on the front sign, 'destination' the destination. */
  setFrontMode(mode, { animate = true } = {}) {
    if (mode !== 'service' && mode !== 'destination') throw new RangeError(`unknown front mode "${mode}"`);
    this.frontMode = mode;
    this.#showAll(animate);
  }

  /** Stop the roll films where they are, possibly between two frames. */
  halt() {
    this.halted = true;
  }

  resume() {
    this.halted = false;
  }

  /** Place one roll film by hand. Fractions rest between two frames. */
  setRollPosition(typeId, position) {
    const sign = this.sign(typeId);
    if (sign instanceof RollSign) sign.setPosition(position);
  }

  /** True while a film still has distance to travel, also when it is halted. */
  get pending() {
    return [...this.signs.values()].some((s) => s instanceof RollSign && s.moving);
  }

  /** Emissive strength of the sign lighting; the caller matches it to its own exposure. */
  setBacklight({ roll = this.backlight.roll, led = this.backlight.led }) {
    this.backlight = { roll, led };
    for (const sign of this.signs.values()) this.#light(sign);
  }

  #light(sign) {
    sign.material.emissiveIntensity = sign instanceof LedSign ? this.backlight.led : this.backlight.roll;
  }

  /** @returns {{active: boolean, changed: boolean, nextIn: number}} */
  update(dt) {
    let changed = false;
    let nextIn = Infinity;
    for (const sign of this.signs.values()) {
      if (sign instanceof LedSign) {
        changed = sign.step(dt) || changed;
        nextIn = Math.min(nextIn, sign.nextIn);
      } else if (sign.moving && !this.halted) {
        sign.step(dt);
        changed = true;
      }
    }
    return { active: this.pending && !this.halted, changed, nextIn };
  }

  dispose() {
    for (const sign of this.signs.values()) sign.dispose();
    this.signs.clear();
  }
}
