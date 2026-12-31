import { CustomBlending, HalfFloatType, LinearFilter, Mesh, OneFactor, OneMinusSrcAlphaFactor, OrthographicCamera, PlaneGeometry, Scene, ShaderMaterial, Vector2, Vector4, WebGLRenderTarget } from 'three';

// Ambient occlusion that image-based lighting cannot provide by itself:
//  - contact shading: how much of the sky the train hides from the track bed, rendered from below and blurred;
//  - under-floor shading: less sky light between the car floor and the track.
// Both only dim indirect light, so they add to the shadow map and do not double it.

const AREA = { halfWidth: 4, halfLength: 43 };

const VERTEX_DECL = '#include <common>\nvarying vec3 vShadeWorld;';
const VERTEX_MAIN = /* glsl */ `#include <project_vertex>
{
  vec4 shadeP = vec4(transformed, 1.0);
  #ifdef USE_INSTANCING
  shadeP = instanceMatrix * shadeP;
  #endif
  vShadeWorld = (modelMatrix * shadeP).xyz;
}`;

function patch(material, key, uniforms, declaration, body) {
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader.replace('#include <common>', VERTEX_DECL).replace('#include <project_vertex>', VERTEX_MAIN);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying vec3 vShadeWorld;\n${declaration}`)
      .replace('#include <aomap_fragment>', `#include <aomap_fragment>\n{\n${body}\nreflectedLight.indirectDiffuse *= shade;\nreflectedLight.indirectSpecular *= shade;\n}`);
  };
  material.customProgramCacheKey = () => key;
  material.needsUpdate = true;
}

export class Shading {
  constructor(renderer) {
    this.renderer = renderer;
    const options = { type: HalfFloatType, minFilter: LinearFilter, magFilter: LinearFilter, generateMipmaps: false };
    this.size = new Vector2(192, 2048);
    this.targets = [0, 1].map((i) => new WebGLRenderTarget(this.size.x, this.size.y, { ...options, depthBuffer: i === 0 }));
    this.uniforms = {
      contactMap: { value: this.targets[0].texture },
      contactArea: { value: new Vector4(AREA.halfWidth, AREA.halfLength, 0, 0) },
      underStrength: { value: 0.7 },
      cabEnd: { value: 39.66 }, // skirt plates of both cab ends, |z| in the formation
    };
    this.height = new ShaderMaterial({
      name: 'contact_height',
      side: 2,
      vertexShader: 'varying float vY; void main() { vec4 p = modelMatrix * vec4(position, 1.0); vY = p.y; gl_Position = projectionMatrix * viewMatrix * p; }',
      fragmentShader: 'varying float vY; void main() { gl_FragColor = vec4(vec3(1.0 - smoothstep(-0.2, 2.2, vY)), 1.0); }',
    });
    this.blur = new ShaderMaterial({
      name: 'contact_blur',
      uniforms: { map: { value: null }, step: { value: new Vector2() } },
      vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }',
      fragmentShader: /* glsl */ `
        uniform sampler2D map; uniform vec2 step; varying vec2 vUv;
        void main() {
          float sum = 0.0, weight = 0.0;
          for (int i = -10; i <= 10; i++) {
            float w = exp(-float(i * i) / 36.0);
            sum += w * texture2D(map, vUv + step * float(i)).r;
            weight += w;
          }
          gl_FragColor = vec4(vec3(sum / weight), 1.0);
        }`,
      depthTest: false, depthWrite: false,
    });
    this.quad = new Mesh(new PlaneGeometry(2, 2), this.blur);
    this.quad.frustumCulled = false;
    this.quadScene = new Scene().add(this.quad);
    this.camera = new OrthographicCamera(-AREA.halfWidth, AREA.halfWidth, AREA.halfLength, -AREA.halfLength, 0.01, 6);
    // Looking straight up with +z as the image up vector: u follows +x and v follows +z.
    this.camera.position.set(0, -0.6, 0);
    this.camera.up.set(0, 0, 1);
    this.camera.lookAt(0, 5, 0);
    this.camera.updateMatrixWorld();
  }

  /** Track-bed materials take the contact shading. */
  applyToGround(material) {
    patch(material, 'shade-ground', this.uniforms, 'uniform sampler2D contactMap;\nuniform vec4 contactArea;\nuniform float cabEnd;', /* glsl */ `
      vec2 q = vShadeWorld.xz / contactArea.xy;
      float shade = 1.0;
      if (max(abs(q.x), abs(q.y)) < 1.0) {
        float cover = texture2D(contactMap, q * 0.5 + 0.5).r;
        shade = 1.0 - 0.86 * cover;
        // the skirt closes the space under the cab towards the front
        float depth = cabEnd - abs(vShadeWorld.z);
        shade *= 1.0 - 0.75 * smoothstep(0.0, 0.8, depth) * smoothstep(5.0, 1.5, depth) * smoothstep(1.45, 1.1, abs(vShadeWorld.x)) * smoothstep(0.15, 0.4, cover);
      }`);
  }

  /** The platform: the train stands close to its edge, and little light gets under the slabs. */
  applyToPlatform(material) {
    patch(material, 'shade-platform', {}, '', /* glsl */ `
      float off = abs(vShadeWorld.x);
      float shade = 1.0 - 0.45 * smoothstep(3.4, 1.55, off) * smoothstep(1.02, 1.08, vShadeWorld.y);
      shade *= mix(1.0, mix(0.28, 0.5, smoothstep(0.9, -0.5, vShadeWorld.y)), step(vShadeWorld.y, 0.95) * step(off, 2.2));`);
  }

  /** Vehicle materials take the under-floor shading; the interior receives little sky light. */
  applyToVehicle(material) {
    if (material.transparent && /^mat_(glass|lens)/.test(material.name)) {
      this.#glass(material);
      return;
    }
    if (/^mat_(display|decal|glass)/.test(material.name)) return;
    if (/interior|cab_lining/.test(material.name)) {
      patch(material, 'shade-interior', {}, '', 'float shade = 0.3;');
      return;
    }
    if (/skirt/.test(material.name)) return;                 // the plates of the front skirt stand in the open
    patch(material, 'shade-under', this.uniforms, 'uniform float underStrength;\nuniform float cabEnd;', /* glsl */ `
      // The overhang hides the blue upper sky, light from the ground remains; only parts far inside get dark.
      float depth = cabEnd - abs(vShadeWorld.z);                 // negative for what stands out in front of the skirt
      float below = smoothstep(1.18, 0.98, vShadeWorld.y) * smoothstep(-0.36, -0.02, depth);
      float overhang = smoothstep(1.62, 0.95, abs(vShadeWorld.x)) * below;
      float inside = smoothstep(1.25, 0.25, abs(vShadeWorld.x)) * below;
      // Behind the front skirt only the opening round the coupler lets light in: nearly black on the real cars.
      float behind = smoothstep(0.02, 0.28, depth) * smoothstep(2.0, 1.2, depth) * smoothstep(1.4, 1.25, abs(vShadeWorld.x)) * smoothstep(1.02, 0.94, vShadeWorld.y);
      vec3 shade = mix(vec3(1.0), vec3(1.08, 1.0, 0.94), overhang) * (1.0 - underStrength * inside) * (1.0 - 0.82 * behind * step(0.01, underStrength));`);
  }

  /**
   * Clear glass: reflections keep their full strength whatever the opacity, and only a little light scatters
   * in the pane. Plain alpha blending would fade the reflections and lay a grey veil over what is behind.
   */
  #glass(material) {
    material.blending = CustomBlending;
    material.blendSrc = OneFactor;
    material.blendDst = OneMinusSrcAlphaFactor;
    material.onBeforeCompile = (shader) => {
      shader.fragmentShader = shader.fragmentShader.replace('#include <opaque_fragment>', /* glsl */ `
        outgoingLight -= totalDiffuse * (1.0 - 0.12 * diffuseColor.a);
        #include <opaque_fragment>`);
    };
    material.customProgramCacheKey = () => 'shade-glass';
    material.needsUpdate = true;
  }

  /** Render the contact map again after the visible cars changed. */
  update(scene, hidden) {
    const { renderer, targets } = this;
    const visible = hidden.map((o) => o.visible);
    hidden.forEach((o) => { o.visible = false; });
    const { overrideMaterial, environment, fog } = scene;
    const autoUpdate = renderer.shadowMap.autoUpdate;
    const pending = renderer.shadowMap.needsUpdate;
    renderer.shadowMap.needsUpdate = false;
    scene.overrideMaterial = this.height;
    scene.environment = null;
    scene.fog = null;
    renderer.setRenderTarget(targets[0]);
    renderer.setClearColor(0x000000, 1);
    renderer.clear();
    renderer.render(scene, this.camera);
    Object.assign(scene, { overrideMaterial, environment, fog });
    hidden.forEach((o, i) => { o.visible = visible[i]; });

    const metre = [0.5 / AREA.halfWidth, 0.5 / AREA.halfLength];
    for (const spread of [0.05, 0.03]) {
      this.#pass(targets[0], targets[1], metre[0] * spread, 0);
      this.#pass(targets[1], targets[0], 0, metre[1] * spread);
    }
    renderer.setRenderTarget(null);
    renderer.shadowMap.autoUpdate = autoUpdate;
    renderer.shadowMap.needsUpdate = pending;
  }

  #pass(from, to, x, y) {
    this.blur.uniforms.map.value = from.texture;
    this.blur.uniforms.step.value.set(x, y);
    this.renderer.setRenderTarget(to);
    this.renderer.render(this.quadScene, this.camera);
  }

  dispose() {
    this.targets.forEach((t) => t.dispose());
    this.height.dispose();
    this.blur.dispose();
    this.quad.geometry.dispose();
  }
}
