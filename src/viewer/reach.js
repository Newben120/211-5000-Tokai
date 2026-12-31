import { Box3, Raycaster, Vector2, Vector3 } from 'three';

const ARM = 2.7;                        // metres from the eye within which something can be worked
const DOOR = { half: 0.42, low: 1.18, high: 3.06 };
const EDGE = 0.1;                       // a tap this close to the upper or lower end of a window means the whole way
const CAB_DOORS = ['partition_door', 'driver_door', 'crew_door_L', 'crew_door_R', 'front_gangway_door'];
const HANDLES = ['master_controller', 'brake_valve', 'reverser'];
const PANE = { low: 1.98, high: 2.98 };  // window of the door to the cab, behind its blind
const MARGIN = 0.015;                   // handles are thin

/** What a visitor in a saloon or a cab can take hold of, as boxes in the frame of the car. */
export class Reach {
  /** @param {import('three').Camera} camera @param {HTMLElement} element @param {import('./inside.js').Inside} inside */
  constructor(camera, element, inside) {
    Object.assign(this, { camera, element, inside });
    this.ray = new Raycaster();
  }

  /** @returns {{kind: 'gangway' | 'blind' | 'cabBlind' | 'cabDoor' | 'handle' | 'wall', name?: string, end?: string, index?: number, box: Box3}[]} */
  #things(car) {
    const { saloon } = car;
    const list = [];
    const { doors, cab } = this.inside.space(car);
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
    if (cab && saloon.cab) {
      // Nothing can be reached through the wall between saloon and cab.
      const z = [cab.z - 0.02, cab.z - 0.01];
      for (const x of [[-1.6, cab.doorX[0]], [cab.doorX[1], 1.6]]) list.push({ kind: 'wall', box: new Box3(new Vector3(x[0], 1, z[0]), new Vector3(x[1], 4, z[1])) });
      const { parts } = saloon.cab;
      for (const name of CAB_DOORS) if (parts.has(name)) list.push({ kind: 'cabDoor', name, box: this.#box(car, parts.get(name).node) });
      for (const name of HANDLES) if (parts.has(name)) list.push({ kind: 'handle', name, box: this.#box(car, parts.get(name).node).expandByScalar(MARGIN) });
      const w = saloon.cabWindow;
      if (w) list.push({ kind: 'cabBlind', name: 'driver', box: w });
    }
    return list;
  }

  #box(car, node) {
    return new Box3().setFromObject(node).translate(car.root.position.clone().negate());
  }

  #aim(clientX, clientY) {
    const r = this.element.getBoundingClientRect();
    this.ray.setFromCamera(new Vector2(((clientX - r.left) / r.width) * 2 - 1, 1 - ((clientY - r.top) / r.height) * 2), this.camera);
  }

  /** The nearest thing under a point of the screen. `down` is where a blind would be drawn to. */
  pick(clientX, clientY) {
    const { car } = this.inside;
    if (!car?.saloon || this.inside.out) return null;
    this.#aim(clientX, clientY);
    this.ray.ray.origin.sub(car.root.position);
    const at = new Vector3();
    let best = null;
    for (const t of this.#things(car)) {
      if (!this.ray.ray.intersectBox(t.box, at)) continue;
      const away = at.distanceTo(this.ray.ray.origin);
      if (away < ARM && !(best && best.away <= away)) best = { ...t, away, y: at.y };
    }
    if (!best || best.kind === 'wall') return null;
    if (best.kind === 'blind') {
      const s = car.saloon.shades[best.index];
      const to = best.y > s.high - EDGE ? 0 : best.y < s.low + EDGE ? 1 : (s.high - best.y) / (s.high - s.low);
      best.down = to > 0 && Math.abs(to - s.down) < 0.05 ? 0 : to;       // a second tap on the bar lets it roll up
    }
    if (best.name === 'partition_door' && best.y > PANE.low && best.y < PANE.high && car.saloon.cab.value('partition_door') < 0.05) {
      const { cab } = this.inside.space(car);
      if (this.ray.ray.origin.z * cab.end > cab.z * cab.end) Object.assign(best, { kind: 'cabBlind', name: 'door' });   // it hangs on the cab's side
    }
    return best;
  }

  /**
   * Take hold of the handle under a point of the screen: it follows the pointer from notch to notch, a tap moves it by one.
   * @param {(name: string, value: number) => void} turn
   * @returns {null | {move: (x: number, y: number) => void, tap: (x: number, y: number) => void}}
   */
  grab(clientX, clientY, turn) {
    const t = this.pick(clientX, clientY);
    if (t?.kind !== 'handle') return null;
    const { cab } = this.inside.car.saloon;
    const { steps } = cab.parts.get(t.name);
    const at = new Vector3();
    const seen = (v) => {
      const r = this.element.getBoundingClientRect();
      cab.tip(t.name, v, at).project(this.camera);
      return [r.left + ((at.x + 1) / 2) * r.width, r.top + ((1 - at.y) / 2) * r.height];
    };
    const places = Array.from({ length: steps + 1 }, (_, i) => i / steps);
    const nearest = (list, x, y) => list.map((v) => [v, seen(v)]).reduce((a, b) => (Math.hypot(b[1][0] - x, b[1][1] - y) < Math.hypot(a[1][0] - x, a[1][1] - y) ? b : a))[0];
    let now = cab.notch(t.name, cab.value(t.name));
    const [x0, y0] = seen(now);
    const off = [clientX - x0, clientY - y0];
    return {
      move: (x, y) => {
        const to = nearest(places, x - off[0], y - off[1]);
        if (to === now) return;
        now = to;
        turn(t.name, to);
      },
      tap: (x, y) => turn(t.name, nearest(places.filter((v) => Math.abs(Math.abs(v - now) * steps - 1) < 0.01), x, y)),
    };
  }
}
