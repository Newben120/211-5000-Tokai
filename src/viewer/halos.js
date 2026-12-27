import { AdditiveBlending, DataTexture, Group, LinearFilter, RGBAFormat, Sprite, SpriteMaterial, Vector3 } from 'three';

// Soft glare around lit lamps, as the eye or a camera sees it. Strength follows the lighting mode.

const SIZE = 64;
const LOOK = { head: { color: 0xffd9a0, scale: 1.1, strength: 0.85 }, tail: { color: 0xff2a1c, scale: 0.5, strength: 0.6 } };

function glareTexture() {
  const data = new Uint8Array(SIZE * SIZE * 4);
  for (let y = 0; y < SIZE; y++) {
    for (let x = 0; x < SIZE; x++) {
      const r = Math.hypot(x - SIZE / 2 + 0.5, y - SIZE / 2 + 0.5) / (SIZE / 2);
      const a = r < 1 ? (1 - r) ** 2 * (0.25 + 0.75 * Math.exp(-r * r * 18)) : 0;
      data.set([255, 255, 255, Math.round(a * 255)], (y * SIZE + x) * 4);
    }
  }
  const t = new DataTexture(data, SIZE, SIZE, RGBAFormat);
  t.minFilter = t.magFilter = LinearFilter;
  t.needsUpdate = true;
  return t;
}

export class Halos {
  constructor() {
    this.group = new Group();
    this.texture = glareTexture();
    this.items = [];
    this.strength = 0;
  }

  setFormation(formation) {
    this.clear();
    for (const car of formation.cars) {
      for (const kind of ['head', 'tail']) {
        const lamp = car.lamps[kind];
        for (const node of lamp?.nodes ?? []) {
          const material = new SpriteMaterial({
            map: this.texture, color: LOOK[kind].color, blending: AdditiveBlending, transparent: true, depthWrite: false, fog: false,
          });
          const sprite = new Sprite(material);
          sprite.scale.setScalar(LOOK[kind].scale);
          const facing = new Vector3(0, 0, lamp.end === 'front' ? 1 : -1);
          node.getWorldPosition(sprite.position).addScaledVector(facing, 0.12);
          this.group.add(sprite);
          this.items.push({ sprite, lamp, car, facing, look: LOOK[kind] });
        }
      }
    }
  }

  /** Call before each frame: the glare is strongest when looking straight into the lamp. */
  update(camera) {
    const toCamera = new Vector3();
    for (const { sprite, lamp, car, facing, look } of this.items) {
      const angle = Math.max(toCamera.copy(camera.position).sub(sprite.position).normalize().dot(facing), 0);
      sprite.material.opacity = this.strength * look.strength * angle;
      sprite.visible = lamp.on && car.root.visible && sprite.material.opacity > 0.01;
    }
  }

  clear() {
    for (const { sprite } of this.items) {
      sprite.removeFromParent();
      sprite.material.dispose();
    }
    this.items = [];
  }

  dispose() {
    this.clear();
    this.group.removeFromParent();
    this.texture.dispose();
  }
}
