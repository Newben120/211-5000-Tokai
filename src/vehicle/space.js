// Where a person can stand and sit in a saloon, worked out from data/interior.json. All numbers in the frame of the car.

const SEAT_FRONT = 0.83;                // front edge of the long seats, distance from the car axis
const WALL = 1.36;
const PASSAGE = 0.36;                   // free half width in the passage to the next car

/**
 * @param {object} interior contents of data/interior.json
 * @param {string} carId
 * @returns {{floor: number, x: [number, number], z: [number, number], blocks: number[][], seats: {x: number, z: number, yaw: number}[], doors: {front?: number[], rear?: number[]}}}
 *   blocks: [x0, x1, z0, z1]; doors: what a shut gangway door blocks, by end; yaw: direction of view of somebody sitting there, 0 = -z, positive to the left
 */
export function saloonSpace(interior, carId) {
  const car = interior.cars[carId];
  const blocks = [];
  const seats = [];
  for (const s of car.seats) {
    const side = s.side === 'mountain' ? 1 : -1;
    const [z0, z1] = s.z;
    if (s.kind === 'cross') {
      blocks.push([...s.x, z0, z1]);
      const back = s.facing === 'rear' ? 1 : -1;            // facing 名古屋方 = -z
      for (const f of [0.25, 0.75]) seats.push({ x: s.x[0] + (s.x[1] - s.x[0]) * f, z: (z0 + z1) / 2 - 0.05 * back, yaw: back > 0 ? 0 : Math.PI });
      continue;
    }
    blocks.push(side > 0 ? [SEAT_FRONT, 1.45, z0 - 0.03, z1 + 0.03] : [-1.45, -SEAT_FRONT, z0 - 0.03, z1 + 0.03]);
    for (let i = 0; i < s.seats; i++) seats.push({ x: side * 1.10, z: z0 + ((i + 0.5) * (z1 - z0)) / s.seats, yaw: side * (Math.PI / 2) });
  }
  for (const i of car.items) {
    if (i.id === 'wheelchair') continue;
    const x = i.x ?? [1.2, 1.42];
    blocks.push([...(i.side === 'sea' ? [-x[1], -x[0]] : x), ...i.z]);
  }
  // End walls with a door in the middle; behind it the passage leads on to the coupling plane, 10 m from the middle of the car.
  const z = [...car.interior.z];
  const doors = {};
  for (const [i, end, out] of [[1, 'front', 1], [0, 'rear', -1]]) {
    if (Math.abs(z[i]) < 9) continue;                       // the wall of a cab
    const [a, b] = [z[i], out * 10.8].sort((p, q) => p - q);
    blocks.push([PASSAGE, 1.6, a, b], [-1.6, -PASSAGE, a, b]);
    doors[end] = [-PASSAGE, PASSAGE, ...[z[i] + out * 0.06, z[i] + out * 0.11].sort((p, q) => p - q)];
    z[i] = out * 10.8;
  }
  return { floor: interior.section.floorY.value, x: [-WALL, WALL], z, blocks, seats, doors };
}
