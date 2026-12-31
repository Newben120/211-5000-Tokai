/** Create an element. Props starting with "on" are listeners, `class`, `text` and `html` are shorthands. */
export function h(tag, props = {}, ...children) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'text') e.textContent = v;
    else if (k === 'html') e.innerHTML = v;
    else e.setAttribute(k, v === true ? '' : v);
  }
  e.append(...children.flat().filter((c) => c !== null && c !== undefined));
  return e;
}

let serial = 0;
export const uid = (prefix) => `${prefix}-${++serial}`;

/** Titled group of controls. */
export function group(title, ...children) {
  const id = uid('group');
  return h('div', { class: 'group', role: 'group', 'aria-labelledby': id }, h('h3', { id, text: title }), ...children);
}

/** Radio buttons shown as one row, a list or a grid of two columns. `set` changes the selection without calling onchange; an unknown id leaves none selected. */
export function choice({ label, options, value, onchange, list = false, grid = false }) {
  const name = uid('choice');
  const inputs = new Map();
  const items = options.map((o) => {
    const input = h('input', { type: 'radio', name, value: o.id, onchange: () => onchange(o.id) });
    input.checked = o.id === value;
    inputs.set(o.id, input);
    return h('label', {}, input, h('span', {}, o.label, o.note ? h('small', { text: o.note }) : null));
  });
  const root = h('div', { class: `choice${list ? ' list' : ''}${grid ? ' grid' : ''}`, role: 'radiogroup', 'aria-label': label }, items);
  return { root, set: (id) => inputs.forEach((input, key) => { input.checked = key === id; }) };
}

/** Labelled slider with its value beside it. */
export function slider({ label, min = 0, max = 100, step = 1, value = 0, format, oninput }) {
  const id = uid('slider');
  const output = h('output', { for: id, text: format(value) });
  const input = h('input', {
    id, type: 'range', min, max, step, value, 'aria-valuetext': format(value),
    oninput: () => {
      const n = Number(input.value);
      output.textContent = format(n);
      input.setAttribute('aria-valuetext', format(n));
      oninput(n);
    },
  });
  const root = h('div', { class: 'slider' }, h('label', { for: id, text: label }), output, input);
  /** Show another value without calling oninput. */
  root.set = (n) => {
    input.value = n;
    output.textContent = format(n);
    input.setAttribute('aria-valuetext', format(n));
  };
  return root;
}

const ICONS = {
  camera: '<path d="M3 7.5h4l1.5-2.5h7L17 7.5h4v11H3z"/><circle cx="12" cy="13" r="3.5"/>',
  hide: '<path d="M3 12s3.5-6 9-6 9 6 9 6-3.5 6-9 6-9-6-9-6z"/><circle cx="12" cy="12" r="2.5"/><path d="M4 20 20 4"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
};
export const icon = (name) => h('span', {
  class: `icon ${name}`, 'aria-hidden': 'true',
  html: `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round">${ICONS[name]}</svg>`,
});
