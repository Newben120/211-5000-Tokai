// Picture quality. A fixed level keeps what it promises; 'auto' starts from the device and follows how fast it draws.

/**
 * pixels: canvas pixels per CSS pixel at most; shadow: width of the shadow map; parts: distance at which small parts inside
 * are left out, as a multiple of the usual one; probe: size of the pictures behind reflections inside; stones: tiles of loose stones
 */
export const QUALITY = {
  low: { label: '低', pixels: 1, shadow: 1024, parts: 0.45, probe: 128, stones: 3 },
  mid: { label: '中', pixels: 1.5, shadow: 2048, parts: 0.7, probe: 256, stones: 5 },
  high: { label: '高', pixels: 2, shadow: 4096, parts: 1, probe: 256, stones: 7 },
  max: { label: '最高', pixels: 3, shadow: 8192, parts: 2, probe: 512, stones: 7 },
};
const ORDER = Object.keys(QUALITY);
const KEY = 'k20.quality';
const SLOW = 0.045;                      // seconds for a frame
const SMOOTH = 0.021;

/** The visitor's choice of an earlier visit, or 'auto'. */
export function storedQuality() {
  try {
    const id = localStorage.getItem(KEY);
    return QUALITY[id] ? id : 'auto';
  } catch {
    return 'auto';                       // storage is not allowed here
  }
}

export function storeQuality(id) {
  try {
    localStorage.setItem(KEY, id);
  } catch { /* the choice then holds for this visit */ }
}

/** Picks the level for 'auto' from the times between frames while something moves. */
export class QualityGuide {
  /** @param {string} start level for this kind of device @param {string} [top] highest level to try */
  constructor(start, top = 'high') {
    this.level = start;
    this.top = ORDER.indexOf(top);
    this.trial = false;                  // a higher level is being tried
    this.reset();
  }

  reset() {
    this.slow = 0;
    this.smooth = 0;
  }

  /**
   * @param {number} dt seconds since the last frame
   * @param {boolean} lowest the resolution is already as low as it goes while moving
   * @returns {boolean} whether the level has changed
   */
  frame(dt, lowest) {
    const at = ORDER.indexOf(this.level);
    this.slow = dt > SLOW ? this.slow + 1 : Math.max(this.slow - 0.25, 0);
    this.smooth = dt < SMOOTH ? this.smooth + 1 : Math.max(this.smooth - 4, 0);
    if (this.slow > (this.trial ? 8 : 24) && (lowest || this.trial) && at > 0) {
      if (this.trial) this.top = at - 1;                       // this device cannot keep it up: do not try again
      return this.#to(at - 1, false);
    }
    if (this.smooth > 240 && at < this.top) return this.#to(at + 1, true);
    if (this.trial && this.smooth > 400) this.trial = false;
    return false;
  }

  #to(i, trial) {
    this.level = ORDER[i];
    this.trial = trial;
    this.reset();
    return true;
  }
}
