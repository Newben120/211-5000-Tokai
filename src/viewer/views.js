import { Box3, Vector3 } from 'three';

// Preset views. A view names the region to show and the direction to look from;
// the viewer works out the distance from the free canvas area.

const v = (x, y, z) => new Vector3(x, y, z).normalize();
const FALLBACK_BODY = { half: 9.8, top: 4.2 };

/** Views of the whole set or of one car, one row per kind. */
export const TARGET_VIEWS = [
  { label: '全景', views: [{ id: 'oblique', label: '斜め' }, { id: 'roof', label: '屋根' }] },
  { label: '側面', views: [{ id: 'side-r', label: '海側' }, { id: 'side-l', label: '山側' }] },
  { label: '床下', views: [{ id: 'under-r', label: '海側' }, { id: 'under-l', label: '山側' }, { id: 'under-below', label: '下面' }] },
];

/** Views of parts of the selected car. `needs` is the node that must exist. */
export const PART_VIEWS = [
  { label: '台車', views: [
    { id: 'bogie-front', label: '中津川方', needs: 'bogie_1' },
    { id: 'bogie-rear', label: '名古屋方', needs: 'bogie_2' },
  ] },
  { label: '連結部', views: [{ id: 'coupler-front', label: '中津川方' }, { id: 'coupler-rear', label: '名古屋方' }] },
  { label: '側面表示', views: [
    { id: 'display-side-r', label: '海側', needs: 'display_side_R' },
    { id: 'display-side-l', label: '山側', needs: 'display_side_L' },
  ] },
];

export const CAB_VIEWS = [
  { label: '中津川方', end: 'front', views: [
    { id: 'cab-front-face', label: '正面' }, { id: 'cab-front-oblique', label: '斜め' }, { id: 'cab-front-display', label: '表示器' },
  ] },
  { label: '名古屋方', end: 'rear', views: [
    { id: 'cab-rear-face', label: '正面' }, { id: 'cab-rear-oblique', label: '斜め' }, { id: 'cab-rear-display', label: '表示器' },
  ] },
];

const box = (x0, y0, z0, x1, y1, z1) => new Box3(new Vector3(x0, y0, z0), new Vector3(x1, y1, z1));

/**
 * @param {string} id
 * @param {import('../vehicle/index.js').Formation} formation
 * @param {import('../vehicle/index.js').Car | null} car selected car, null for the whole set
 * @param {{portrait: boolean}} layout
 * @returns {{box: Box3, dir: Vector3, pad?: number} | null}
 */
export function resolveView(id, formation, car, { portrait }) {
  const cars = car ? [car] : formation.cars;
  if (!cars.length) return null;
  const zs = cars.map((c) => c.root.position.z);
  const z0 = Math.min(...zs) - FALLBACK_BODY.half;
  const z1 = Math.max(...zs) + FALLBACK_BODY.half;
  const { top } = FALLBACK_BODY;
  const body = box(-1.5, 0, z0, 1.5, top, z1);

  switch (id) {
    case 'oblique':
      if (!car) return { box: body, dir: portrait ? v(-0.24, 0.2, 1) : v(-0.52, 0.15, 1), pad: 1.05 };
      return { box: body, dir: car.def.cab === 'rear' ? v(-1, 0.3, -0.95) : v(-1, 0.3, 0.95) };
    case 'side-r': return { box: body, dir: v(-1, 0.02, 0) };
    case 'side-l': return { box: body, dir: v(1, 0.02, 0) };
    // Just off the vertical, so that the camera's up direction stays defined and the train runs across the screen.
    case 'roof': return { box: body, dir: portrait ? v(-0.0002, 1, -0.02) : v(-0.02, 1, 0) };
    // One car: close on the equipment between the bogies.
    case 'under-r':
    case 'under-l': {
      const cut = car ? 4.2 : 0;
      return { box: box(-1.4, -0.1, z0 + cut, 1.4, 1.25, z1 - cut), dir: v(id === 'under-l' ? 1 : -1, 0.03, 0) };
    }
    case 'under-below': return { box: box(-1.4, 0, z0, 1.4, 1.1, z1), dir: portrait ? v(-0.0002, -1, -0.02) : v(-0.02, -1, 0) };
    default:
  }

  const cab = /^cab-(front|rear)-(face|oblique|display)$/.exec(id);
  if (cab) {
    const sign = cab[1] === 'front' ? 1 : -1;
    const owner = formation.cars.find((c) => c.def.cab === cab[1]);
    if (!owner) return null;
    if (cab[2] === 'display') {
      const b = owner.bounds(`display_front_${cab[1]}`);
      return b && { box: b.expandByScalar(0.08), dir: v(-0.12 * sign, -0.08, sign) };
    }
    const end = owner.root.position.z + sign * 9.8;
    const near = end - sign * (cab[2] === 'face' ? 0.4 : 3.2);
    return {
      box: box(-1.5, 0, Math.min(end, near), 1.5, 4.1, Math.max(end, near)),
      dir: cab[2] === 'face' ? v(0, 0.015, sign) : v(-0.68, 0.1, sign),
    };
  }

  if (!car) return null;
  const { z } = car.root.position;
  const part = /^(bogie|coupler)-(front|rear)$/.exec(id);
  if (part) {
    const sign = part[2] === 'front' ? 1 : -1;
    if (part[1] === 'bogie') {
      const b = car.bounds(`bogie_${sign > 0 ? 1 : 2}`);
      return b && { box: b, dir: v(-1, 0.06, 0.32 * sign) };
    }
    const c = z + sign * 9.85;
    return { box: box(-0.8, 0.45, c - 0.4, 0.8, 1.35, c + 0.4), dir: car.def.cab === part[2] ? v(-0.62, 0.1, sign) : v(-1, 0.16, 0.12 * sign) };
  }
  const side = /^display-side-([lr])$/.exec(id);
  if (side) {
    const b = car.bounds(`display_side_${side[1].toUpperCase()}`);
    return b && { box: b.expandByScalar(0.1), dir: v(side[1] === 'l' ? 1 : -1, -0.06, 0) };
  }
  return null;
}
