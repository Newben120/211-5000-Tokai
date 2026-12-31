import formationData from '../data/formation.json';
import dimensions from '../data/dimensions.json';
import displays from '../data/displays.json';
import interior from '../data/interior.json';
import { loadFormation } from './vehicle/index.js';
import { Viewer } from './viewer/viewer.js';
import { createFatal, createLoadError, createProgress } from './ui/messages.js';
import { createUi } from './ui/ui.js';
import { h } from './ui/dom.js';
import './ui/style.css';

const placeholder = new URLSearchParams(location.search).get('placeholder') === '1';
const folder = placeholder ? 'placeholder/' : '';
const models = `${import.meta.env.BASE_URL}${folder}`;

const canvas = h('canvas', {
  tabindex: 0, role: 'application', 'aria-label': '211系5000番台 K20編成の3D表示。矢印キーで視点を回転します。',
});
const stage = h('main', { class: 'stage' }, canvas);
document.body.append(stage);

function start() {
  try {
    return new Viewer({
      canvas,
      compact: Math.min(screen.width, screen.height) < 600,
      reducedMotion: window.matchMedia('(prefers-reduced-motion: reduce)').matches,
      models,
      interior,
    });
  } catch (error) {
    console.warn(error);
    stage.append(createFatal('3D表示を開始できませんでした', 'このブラウザでWebGL 2が使えません。ブラウザを更新するか、ハードウェアアクセラレーションを有効にしてから再読み込みしてください。'));
    return null;
  }
}

async function main() {
  const viewer = start();
  if (!viewer) return;
  canvas.addEventListener('webglcontextlost', (e) => {
    e.preventDefault();
    stage.append(createFatal('3D表示が停止しました', '端末のメモリが不足した可能性があります。他のタブを閉じてから再読み込みしてください。'));
  });

  const progress = createProgress();
  stage.append(progress.root);
  const { formation, errors } = await loadFormation({
    formation: formationData,
    dimensions,
    displays,
    interior,
    resolveUrl: (car) => `${models}${car.id}.glb`,
    onProgress: progress.update,
  });
  progress.root.remove();

  if (errors.length) {
    const list = errors.map((e) => ({ code: e.code, path: `assets/web/${folder}${e.carId}.glb` }));
    stage.append(createLoadError(list, { partial: formation.cars.length > 0, placeholderLink: !placeholder }));
    for (const e of errors) console.warn(e.message);
  }
  if (!formation.cars.length) {
    formation.dispose();
    return;
  }
  viewer.setFormation(formation);
  const ui = createUi({ viewer, formation, stage, placeholder });
  viewer.applyView('oblique', null, { animate: false });
  if (import.meta.env.DEV || new URLSearchParams(location.search).has('debug')) window.k20 = { viewer, formation, ui };
}

main();
