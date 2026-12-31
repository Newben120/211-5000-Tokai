import { Box3, Raycaster, Vector2, Vector3 } from 'three';

const ARM = 2.7;                        // metres from the eye within which something can be worked
const DOOR = { half: 0.42, low: 1.18, high: 3.06 };
const EDGE = 0.1;                       // a tap this close to the upper or lower end of a window means the whole way

/** What a visitor in a saloon can take hold of, as boxes in the frame of the car. */
export class Reach {
  /** @param {import('three').Camera} camera @param {HTMLElement} element @param {import('./inside.js').Inside} inside */
  constructor(camera, element, inside) {
    Object.assign(this, { camera, element, inside });
    this.ray = new Raycaster();
  }

  /** @returns {{kind: 'gangway' | 'blind', end?: string, index?: number, box: Box3}[]} */
  #things(car) {
    const { saloon } = car;
    const list = [];
    const { doors } = this.inside.space(car);
    for (const [end, d] of Object.entries(doors)) {
      const g = saloon.gangways[end];
      if (!g || !this.inside.neighbour(car, end)) continue;
      // Of an open door the edge with the handle is still in the doorway.
      const x = [-DOOR.half + Math.max(g.slide, 0) * g.open, DOOR.half + Math.min(g.slide, 0) * g.open];
      list.push({ kind: 'gangway', end, box: new Box3(new Vector3(x[0] - 0.04 * g.open, DOOR.low, d[2]), new Vector3(x[1] + 0.04 * g.open, DOOR.high, d[3])) });
    }
    saloon.shades.forEach((s, index) => {
      const x = [s.side * 1.35, s.side * 1.4].sort((a, b) => a - b);
      list.push({ kind: 'blind', index, box: new Box3(new Vector3(x[0], s.low - 0.02, s.z - s.width / 2), new Vector3(x[1], s.high + 0.08, s.z + s.width / 2)) });
    });
    return list;
  }

  /** The nearest thing under a point of the screen. `down` is where a blind would be drawn to. */
  pick(clientX, clientY) {
    const { car } = this.inside;
    if (!car?.saloon) return null;
    const r = this.element.getBoundingClientRect();
    this.ray.setFromCamera(new Vector2(((clientX - r.left) / r.width) * 2 - 1, 1 - ((clientY - r.top) / r.height) * 2), this.camera);
    this.ray.ray.origin.sub(car.root.position);
    const at = new Vector3();
    let best = null;
    for (const t of this.#things(car)) {
      if (!this.ray.ray.intersectBox(t.box, at)) continue;
      const away = at.distanceTo(this.ray.ray.origin);
      if (away < ARM && !(best && best.away <= away)) best = { ...t, away, y: at.y };
    }
    if (best?.kind === 'blind') {
      const s = car.saloon.shades[best.index];
      const to = best.y > s.high - EDGE ? 0 : best.y < s.low + EDGE ? 1 : (s.high - best.y) / (s.high - s.low);
      best.down = to > 0 && Math.abs(to - s.down) < 0.05 ? 0 : to;       // a second tap on the bar lets it roll up
    }
    return best;
  }
}
