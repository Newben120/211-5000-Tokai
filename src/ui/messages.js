import { h } from './dom.js';

const megabytes = (n) => (n / 1048576).toFixed(1);

/** Loading progress over the canvas. */
export function createProgress() {
  const text = h('p', { text: '車両モデルを読み込んでいます' });
  const bar = h('progress', { max: 1, 'aria-label': '読み込みの進み具合' });
  const root = h('div', { class: 'notice progress', role: 'status' }, text, bar);
  return {
    root,
    update({ loaded, total, done, count }) {
      if (total) {
        bar.value = loaded / total;
        text.textContent = `車両モデルを読み込んでいます ${megabytes(loaded)} / ${megabytes(total)} MB`;
      } else {
        bar.value = done / count;
        text.textContent = `車両モデルを読み込んでいます ${done} / ${count} 両`;
      }
      if (done === count) text.textContent = '表示を準備しています';
    },
  };
}

const EXPLAIN = {
  missing: ['車両モデルのファイルが見つかりません', 'ファイルを上記の場所に置いてから、再読み込みしてください。'],
  network: ['車両モデルを受信できませんでした', '通信状態を確認してから、再読み込みしてください。'],
  invalid: ['車両モデルのファイルを読み取れませんでした', 'ファイルが壊れている可能性があります。GLBを書き出し直してから、再読み込みしてください。'],
};

/**
 * @param {{code: string, path: string}[]} errors
 * @param {{partial: boolean, placeholderLink: boolean}} context
 */
export function createLoadError(errors, { partial, placeholderLink }) {
  const sections = ['missing', 'network', 'invalid'].flatMap((code) => {
    const files = errors.filter((e) => e.code === code);
    if (!files.length) return [];
    const [title, next] = EXPLAIN[code];
    return [h('h2', { text: title }), h('ul', {}, files.map((f) => h('li', {}, h('code', { text: f.path })))), h('p', { text: next })];
  });
  const root = h('div', { class: 'notice error', role: 'alert' },
    sections,
    partial ? h('p', { text: '読み込めた車両だけを表示しています。' }) : null,
    h('div', { class: 'row' },
      h('button', { type: 'button', class: 'primary', text: '再読み込み', onclick: () => location.reload() }),
      placeholderLink ? h('a', { class: 'button', href: '?placeholder=1', text: '仮モデルで操作を試す' }) : null,
      partial ? h('button', { type: 'button', text: '閉じる', onclick: () => root.remove() }) : null));
  return root;
}

export function createFatal(title, next) {
  return h('div', { class: 'notice error', role: 'alert' }, h('h2', { text: title }), h('p', { text: next }),
    h('div', { class: 'row' }, h('button', { type: 'button', class: 'primary', text: '再読み込み', onclick: () => location.reload() })));
}
