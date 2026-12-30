import { CanvasTexture, LinearFilter, LinearMipmapLinearFilter, MeshStandardMaterial, SRGBColorSpace } from 'three';
import { GLYPHS, LATIN, LATIN_STROKE, LED_KANJI, LED_LATIN, LED_SMALL, LED_WORDS } from './glyphs.js';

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
const path = (d) => paths.get(d) ?? paths.set(d, new Path2D(d)).get(d);

/** Fill a kanji so that its ink exactly covers the box [x0, y0, x1, y1] in pixels. */
function kanji(ctx, char, [x0, y0, x1, y1], color) {
  const glyph = GLYPHS[char];
  if (!glyph) throw new RangeError(`glyphs.js has no outline for ${char}`);
  const [bx0, by0, bx1, by1] = glyph.box;
  ctx.save();
  ctx.translate(x0, y0);
  ctx.scale((x1 - x0) / (bx1 - bx0), (y1 - y0) / (by1 - by0));
  ctx.translate(-bx0, -by0);
  ctx.fillStyle = color;
  for (const d of glyph.paths) ctx.fill(path(d), 'evenodd');
  ctx.restore();
}

/** Kanji of a destination: equal cells centred on the given positions. */
function cells(ctx, text, centres, y, width, height, color) {
  [...text].forEach((c, i) => {
    const [ew, eh] = GLYPHS[c]?.em ?? [1, 1];
    kanji(ctx, c, [centres[i] - (width * ew) / 2, y - (height * eh) / 2, centres[i] + (width * ew) / 2, y + (height * eh) / 2], color);
  });
}

/** Romaji centred on x, with its baseline on y. stretch: horizontal scale of the letters. tracking: extra space between them. */
function latin(ctx, text, x, y, { capHeight, stretch, tracking }, color) {
  const gap = (i) => tracking + (text[i - 1] === 'T' ? -8 : 0);
  let end = 0;
  const pens = [...text].map((c, i) => {
    const l = LATIN[c];
    if (!l) throw new RangeError(`glyphs.js has no letter ${c}`);
    const pen = i ? end + l.left + gap(i) : 0;
    end = pen + l.width + (i < text.length - 1 ? l.right : 0);
    return pen;
  });
  ctx.save();
  ctx.translate(x, y - capHeight);
  ctx.scale((capHeight / 100) * stretch, capHeight / 100);
  ctx.translate(-end / 2, 0);
  ctx.fillStyle = color;
  ctx.strokeStyle = color;
  ctx.lineWidth = LATIN_STROKE;
  ctx.lineCap = 'butt';
  ctx.lineJoin = 'round';
  [...text].forEach((c, i) => {
    ctx.save();
    ctx.translate(pens[i], 0);
    if (LATIN[c].fill) ctx.fill(path(LATIN[c].fill));
    else ctx.stroke(path(LATIN[c].stroke));
    ctx.restore();
  });
  ctx.restore();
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
    const width = 1536;
    const height = Math.round((width * type.size[1]) / type.size[0]);
    super(width, height, createCanvas);
    this.type = type;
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
    const { color, top, bottom, side, reach } = this.type.edge;
    const fade = (x0, y0, x1, y1, alpha) => {
      const g = ctx.createLinearGradient(x0, y0, x1, y1);
      for (const t of [0, 0.25, 0.5, 0.75, 1]) g.addColorStop(t, `rgba(${color},${(alpha * (1 - t) ** 2).toFixed(3)})`);
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, width, height);
    };
    fade(0, 0, 0, height * reach[1], top);
    fade(0, height, 0, height * (1 - reach[1]), bottom);
    fade(0, 0, width * reach[0], 0, side);
    fade(width, 0, width * (1 - reach[0]), 0, side);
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
      from = 8;                                       // positions read off S3 (Kumoha 211-5001)
      to = n - 8;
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

  /** Service name: every kanji has its own measured ink box, given as fractions of the window. */
  #service(type, ctx, service, w, h, top, color) {
    const boxes = type.layout.service[service.id];
    [...service.ja].forEach((c, i) => {
      const [x0, y0, x1, y1] = boxes[i];
      kanji(ctx, c, [x0 * w, top + y0 * h, x1 * w, top + y1 * h], color);
    });
  }

  #destination(type, ctx, destination, centres, w, h, top, color) {
    const { y, cell, romaji } = type.layout.destination;
    cells(ctx, destination.ja, centres.map((x) => x * w), top + y * h, cell[0] * w, cell[1] * h, color);
    if (destination.latin) latin(ctx, destination.latin, ((centres[0] + centres.at(-1)) / 2) * w, top + romaji.baseline * h, { ...romaji, capHeight: romaji.capHeight * h }, color);
  }

  #sideFrame(type, ctx, [serviceId, destinationId], w, h, film) {
    const service = this.#find('services', serviceId);
    const destination = this.#find('destinations', destinationId);
    const l = type.layout;
    const top = (film - h) / 2;
    const { cream, ink } = this.data.colors;
    ctx.fillStyle = cream;
    ctx.fillRect(0, 0, w, film);
    if (!service.side.destinationOnly) {
      ctx.fillStyle = service.side.background;
      ctx.fillRect(0, 0, w * l.split, film);
      this.#service(type, ctx, service, w, h, top, service.side.text);
    }
    this.#destination(type, ctx, destination, service.side.destinationOnly ? l.destination.alone : l.destination.x, w, h, top, ink);
  }

  #frontFrame(type, ctx, id, w, h, film) {
    const top = (film - h) / 2;
    const service = this.data.services.find((s) => s.id === id);
    const { frontGround, frontInk } = this.data.colors;
    ctx.fillStyle = service ? service.front.background : frontGround;
    ctx.fillRect(0, 0, w, film);
    if (service) this.#service(type, ctx, service, w, h, top, service.front.text);
    else this.#destination(type, ctx, this.#find('destinations', id), type.layout.destination.x, w, h, top, frontInk);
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
