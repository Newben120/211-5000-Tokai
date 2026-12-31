// Movement of a riding car: a speed that follows the slider the way a train does, and the shaking of the track.

const JERK = 1.2;                        // m/s³
const PULL = 0.75;                       // m/s², acceleration of the set
const BRAKE = 0.95;
const WAVES = [[0.63, 0.42], [1.07, 0.5], [1.73, 0.32], [2.71, 0.18]];    // Hz and share; car bodies sway around 1 Hz

export class Ride {
  constructor() {
    this.speed = 0;
    this.acceleration = 0;
    this.time = 0;
    this.motion = { lateral: 0, longitudinal: 0, vertical: 0 };
    this.phase = WAVES.map(() => [Math.random() * 6.28, Math.random() * 6.28]);
  }

  /** @returns {boolean} true while the set runs or its speed changes */
  update(dt, target) {
    const gap = target - this.speed;
    const limit = gap > 0 ? PULL : BRAKE;
    // Ease off early enough that the pull has gone when the speed is reached.
    const want = Math.sign(gap) * Math.min(limit, Math.sqrt(2 * JERK * Math.abs(gap)) * 0.9);
    const da = Math.max(-JERK * dt, Math.min(JERK * dt, want - this.acceleration));
    this.acceleration += da;
    this.speed = Math.max(this.speed + this.acceleration * dt, 0);
    if (Math.abs(target - this.speed) < 0.02 && Math.abs(this.acceleration) < 0.08) {
      this.speed = target;
      this.acceleration = 0;
    }
    this.time += dt;
    const force = Math.min(this.speed / 30, 1.2) ** 1.3;
    let x = 0;
    let y = 0;
    // The strength itself comes and goes with the state of the track.
    const swell = 0.65 + 0.35 * Math.sin(this.time * 0.37 + this.phase[0][0]) * Math.sin(this.time * 0.23 + this.phase[1][0]);
    WAVES.forEach(([f, k], i) => {
      x += k * Math.sin(this.time * f * 6.283 + this.phase[i][0] + Math.sin(this.time * 0.31 * (i + 1)));
      y += k * Math.sin(this.time * f * 8.1 + this.phase[i][1] + Math.sin(this.time * 0.27 * (i + 1)));
    });
    this.motion.lateral = x * 0.55 * force * swell;
    this.motion.vertical = y * 0.4 * force * swell;
    this.motion.longitudinal = this.acceleration;
    return this.speed > 0 || this.acceleration !== 0;
  }

  /** Take over a speed at once. */
  jump(speed) {
    this.speed = speed;
    this.acceleration = 0;
    this.motion.lateral = this.motion.vertical = this.motion.longitudinal = 0;
  }
}
