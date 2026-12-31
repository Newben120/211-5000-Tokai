import { LIGHTING } from '../viewer/lighting.js';
import { QUALITY } from '../viewer/quality.js';
import { CAB_VIEWS, PART_VIEWS, TARGET_VIEWS } from '../viewer/views.js';
import { choice, group, h, icon, slider, uid } from './dom.js';

const ENDS = [{ id: 'front', label: '中津川方' }, { id: 'rear', label: '名古屋方' }];
const SIDES = [{ id: 'R', label: '海側' }, { id: 'L', label: '山側' }];
const phone = window.matchMedia('(max-width: 720px)');
const small = window.matchMedia('(max-width: 720px), (max-height: 520px)');      // a phone, upright or on its side
const touch = window.matchMedia('(pointer: coarse)');
const HELP = {
  desk: {
    orbit: 'ドラッグで回転、右ドラッグで移動、ホイールで拡大縮小。3D画面を選択中は矢印キーで回転、Shift+矢印で移動、+ と - で拡大縮小。',
    fly: 'ドラッグで向きを変更。W A S D または矢印キーで移動、E と Q で上下、Shiftで速く。右下の移動ボタンも使えます。',
    walk: 'ドラッグで見回す。W A S D で歩く、Shiftで速く。矢印キーは上下で前後に歩き、左右で向きを変える。PageUp と PageDown で上下を見る。',
  },
  touch: {
    orbit: '1本指で回転、2本指で移動と拡大縮小。',
    fly: '画面をなぞると向きが変わります。移動ボタンは押している間だけ進みます。',
    walk: '画面をなぞって見回す。右下の丸を倒した方向へ歩きます。',
  },
};

const TITLE = '211系5000番台 K20編成の3D表示。';
const KEYS = {
  orbit: '矢印キーで視点を回転します。', fly: 'W A S D または矢印キーで移動します。', walk: '車内の視点。上下の矢印キーで歩き、左右の矢印キーで向きを変えます。',
};
const UNLOADED = '車内を読み込めませんでした。通信を確かめて、もう一度試してください。';

/** Handles and needles of the cab. The number of notches and what they are called is not known for certain (KNOWN_ISSUES.md). */
const CAB_PARTS = [
  { name: 'master_controller', label: '主幹制御器', max: 5, step: 1, format: (n) => (n ? `${n}段` : '切') },
  { name: 'brake_valve', label: 'ブレーキ弁', max: 9, step: 1, format: (n) => (n ? `${n}段` : '0') },
  { name: 'reverser', label: '逆転ハンドル', max: 2, step: 1, format: (n) => ['前', '切', '後'][n] },
  { name: 'gauge_speed', label: '速度計', max: 140, step: 1, format: (n) => `${n} km/h` },
  { name: 'gauge_pressure_main', label: '圧力計 (赤針)', max: 1000, step: 10, format: (n) => `${n} kPa` },
  { name: 'gauge_pressure_brake', label: '圧力計 (黒針)', max: 1000, step: 10, format: (n) => `${n} kPa` },
  { name: 'gauge_voltage', label: '電圧計', max: 150, step: 1, format: (n) => `${n} V` },
];

/** Where a visitor starts in a saloon. */
const place = (id, label, x, z, turned) => ({ id, label, place: { x, z, yaw: turned ? Math.PI : 0, pitch: -0.08 } });
const FRONT_END = place('front', '中津川方', 0, 6.3, true);
const MIDDLE = place('middle', '中央', 0, 1.2, false);
const REAR_END = place('rear', '名古屋方', 0, -6.3, false);
const DRIVER = { id: 'driver', label: '運転席', place: 'driver' };
const SALOONS = {
  'kumoha211-5046': [DRIVER, place('cab', '乗務員室側', 0.05, 4.9, true), MIDDLE, REAR_END],
  'moha210-5046': [FRONT_END, MIDDLE, REAR_END],
  'saha211-5003': [FRONT_END, MIDDLE, REAR_END],
  'kuha210-5315': [place('toilet', '便所側', -0.25, 6.4, true), MIDDLE, place('cab', '乗務員室側', 0.05, -4.9, false), DRIVER],
};

/**
 * Controls for the viewer.
 * @param {{viewer: import('../viewer/viewer.js').Viewer, formation: import('../vehicle/index.js').Formation, stage: HTMLElement,
 *   placeholder: boolean}} options
 */
export function createUi({ viewer, formation, stage, placeholder }) {
  const status = h('div', { class: 'toast', role: 'status', hidden: true });
  let toastTimer = 0;
  const toast = (text, ms = 2600) => {
    status.textContent = text;
    status.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { status.hidden = true; }, ms);
  };

  const has = formation.capabilities;
  const soundBoxes = [];
  const watchers = [];                   // to be told when the visitor is in another car or has moved something
  viewer.onCarChange = viewer.onReach = () => watchers.forEach((w) => w());
  const failed = (error) => {
    console.warn(error);
    toast(UNLOADED, 6000);
  };
  viewer.onProblem = failed;
  const tabs = [
    { id: 'view', label: '視点', content: viewTab() },
    placeholder ? null : { id: 'saloon', label: '車内', content: saloonTab() },
    { id: 'light', label: '照明・画質', content: lightTab() },
    has.displaySide || has.displayFront ? { id: 'display', label: '表示器', content: displayTab() } : null,
    { id: 'device', label: '機器', content: deviceTab() },
  ].filter((t) => t?.content);

  // ---- 視点 ----

  function viewTab() {
    let car = null;
    const show = (v) => () => viewer.applyView(v.id, car);
    const row = ({ label, views }, act) => (views.length ? h('div', { class: 'field' }, h('span', { text: label }), h('div', { class: 'cells' },
      views.map((v) => h('button', { type: 'button', text: v.label, 'aria-label': `${label} ${v.label}`, onclick: act(v) })))) : null);
    const parts = h('div');
    const partsGroup = group('選択車両の部分', parts);
    const onlyBox = h('input', { type: 'checkbox', onchange: () => viewer.setVisibleCar(onlyBox.checked && car ? car.id : null) });
    const only = h('label', { class: 'check' }, onlyBox, '選択車両だけを表示');
    viewer.onShowAll = () => { onlyBox.checked = false; };

    const refresh = () => {
      partsGroup.hidden = !car;
      only.hidden = !car;
      if (!car) return;
      const present = (v) => !v.needs || car.root.getObjectByName(v.needs);
      parts.replaceChildren(...PART_VIEWS.map((p) => row({ label: p.label, views: p.views.filter(present) }, show)).filter(Boolean));
    };
    const cars = choice({
      label: '車両の選択', list: true, value: 'all',
      options: [
        { id: 'all', label: '編成全体' },
        ...formation.cars.map((c) => ({ id: c.id, label: c.def.number, note: `${c.def.index}号車` })),
      ],
      onchange: (id) => {
        car = id === 'all' ? null : formation.car(id);
        if (!car) onlyBox.checked = false;
        viewer.setVisibleCar(onlyBox.checked ? car.id : null);
        refresh();
        viewer.applyView('oblique', car);
      },
    });
    refresh();

    const cabs = CAB_VIEWS.filter((v) => formation.cars.some((c) => c.def.cab === v.end));
    const mode = choice({
      label: 'カメラの動かし方', value: 'orbit',
      options: [{ id: 'orbit', label: '周回' }, { id: 'fly', label: '自由移動' }],
      onchange: (id) => {
        if (id === 'orbit' && viewer.mode === 'walk') viewer.applyView('oblique', viewer.inside.car);
        else viewer.setCameraMode(id);
        showMode(id);
        if (id === 'fly' && !phone.matches) viewer.canvas.focus({ preventScroll: true });
      },
    });
    const help = h('p', { class: 'hint' });
    const showMode = (id) => {
      stage.dataset.camera = id;
      help.textContent = HELP[touch.matches ? 'touch' : 'desk'][id];
      viewer.canvas.setAttribute('aria-label', TITLE + KEYS[id]);
      onlyBox.disabled = id === 'walk';
    };
    viewer.onModeChange = (id) => {
      mode.set(id);                      // neither of the two in a saloon
      showMode(id);
    };
    showMode('orbit');
    const platform = choice({
      label: 'ホームの位置', value: 'none',
      options: [{ id: 'none', label: 'なし' }, ...SIDES],
      onchange: (id) => viewer.setPlatform(id === 'none' ? null : id),
    });

    return [
      group('車両', cars.root, only),
      group('視点', TARGET_VIEWS.map((v) => row(v, show))),
      partsGroup,
      cabs.length ? group('先頭部', cabs.map((c) => row(c, (v) => () => viewer.applyView(v.id, null)))) : null,
      group('カメラ', mode.root, help),
      group('ホーム', platform.root, h('p', { class: 'hint', text: '4両分の簡単なホームです。実在の駅ではありません。この側の扉を開けると、車内から歩いて降りられます。走行を始めると後ろへ流れ、停車すると戻ります。' })),
    ];
  }

  // ---- 車内 ----

  function saloonTab() {
    const cars = formation.cars.filter((c) => SALOONS[c.id]);
    if (!cars.length) return null;
    const busy = h('p', { class: 'hint', role: 'status' });
    const buttons = [];
    const go = (car, place) => async () => {
      buttons.forEach((b) => { b.disabled = true; });
      busy.textContent = car.saloon ? '' : '車内を読み込んでいます。';
      try {
        const there = await viewer.enterSaloon(car, place);
        busy.textContent = '';
        if (!there) return;
        showSeat();
        if (small.matches) setOpen(false);
        else viewer.canvas.focus({ preventScroll: true });
      } catch (error) {
        console.warn(error);
        busy.textContent = UNLOADED;
      } finally {
        buttons.forEach((b) => { b.disabled = false; });
      }
    };
    const rows = cars.map((car) => h('div', { class: 'field' }, h('span', { text: car.def.number }), h('div', { class: 'cells' },
      SALOONS[car.id].map((p) => {
        const b = h('button', { type: 'button', text: p.label, 'aria-label': `${car.def.number} ${p.label}に入る`, onclick: go(car, p.place) });
        buttons.push(b);
        return b;
      }))));
    const seat = h('button', { type: 'button', text: '座席に座る', onclick: () => { viewer.walk.toggleSeat(); showSeat(); } });
    const showSeat = () => {
      const { posture, out } = viewer.walk;
      seat.textContent = posture === 'sit' ? '立つ' : '座席に座る';
      seat.disabled = out;
      stage.dataset.posture = posture;
    };
    viewer.walk.onStand = showSeat;
    watchers.push(showSeat);
    const leave = h('button', { type: 'button', text: '外から見る', onclick: () => viewer.applyView('oblique', viewer.inside.car) });
    const inside = h('div', { class: 'cells inside-only' }, seat, leave);
    const here = hereGroup();
    const check = (label, checked, act) => {
      const box = h('input', { type: 'checkbox', onchange: () => act(box.checked) });
      box.checked = checked;
      return h('label', { class: 'check' }, box, label);
    };
    return [
      group('入る場所', rows, busy, inside, h('p', { class: 'hint inside-only', text: HELP[touch.matches ? 'touch' : 'desk'].walk })),
      group('客室', check('客室の蛍光灯', true, (on) => viewer.setSaloonLamps(on)), check('走行中につり革を揺らす', viewer.swayOn, (on) => viewer.setSway(on))),
      here,
      cabGroup(),
      blindGroup(cars),
      doorGroup(),
      speedGroup(),
    ];
  }

  /** Doors, handles and needles of the cab, while the visitor is in an end car. */
  function cabGroup() {
    if (!formation.cars.some((c) => c.def.cab)) return null;
    const at = () => viewer.inside.car;
    const doors = [
      ['partition_door', '仕切り扉'], ['driver_door', '運転台の引き戸'], ['crew_door_R', '乗務員室扉 海側'], ['crew_door_L', '乗務員室扉 山側'], ['front_gangway_door', '前面貫通扉'],
    ].map(([name, label]) => {
      const b = h('button', { type: 'button', onclick: () => viewer.swingCabDoor(at(), name, !viewer.cabDoorOpen(at(), name)).then(refresh, failed) });
      return { name, label, b };
    });
    const levers = CAB_PARTS.map(({ name, label, max, step, format }) => ({
      name, max, row: slider({ label, max, step, format, oninput: (n) => viewer.turnHandle(at(), name, n / max) }),
    }));
    const lamp = h('input', { type: 'checkbox', onchange: () => viewer.setCabLamp(lamp.checked) });
    const root = h('div', { class: 'inside-only' }, group('乗務員室',
      h('label', { class: 'check' }, lamp, '乗務員室の灯'),
      h('div', { class: 'cells many' }, doors.map((d) => d.b)),
      levers.map((l) => l.row),
      h('p', { class: 'hint', text: 'ハンドルは画面の中でつかんでも動かせます。扉は押すと開きます。ハンドルと計器は手で動かすだけで、走行とは連動しません。' })));
    const refresh = () => {
      const car = at();
      root.hidden = !car?.def.cab;
      if (root.hidden || !car.saloon?.cab) return;
      for (const { name, label, b } of doors) b.textContent = `${label}を${viewer.cabDoorOpen(car, name) ? '閉める' : '開ける'}`;
      for (const { name, max, row } of levers) row.set(Math.round(car.saloon.cab.value(name) * max));
    };
    watchers.push(refresh);
    return root;
  }

  /** Doors to the next cars and window blinds of the car the visitor is in. The same things answer to a tap in the picture. */
  function hereGroup() {
    const number = h('p', { class: 'where' });
    const doors = ENDS.map((end) => {
      const b = h('button', { type: 'button', onclick: () => viewer.slideGangwayDoor(viewer.inside.car, end.id, !viewer.gangwayDoorOpen(viewer.inside.car, end.id)).then(refresh, failed) });
      return { end, b };
    });
    const doorRow = h('div', { class: 'field' }, h('span', { text: '貫通扉' }), h('div', { class: 'cells' }, doors.map((d) => d.b)));
    const blind = (text, down) => h('button', { type: 'button', text, onclick: () => viewer.drawWindowBlinds(viewer.inside.car, down) });
    const refresh = () => {
      const { car } = viewer.inside;
      if (!car) return;
      number.textContent = viewer.walk.out ? `現在地: ホーム (${car.def.number} の横)` : `現在地: ${car.def.number}`;
      for (const { end, b } of doors) {
        b.hidden = !viewer.inside.neighbour(car, end.id);
        const open = viewer.gangwayDoorOpen(car, end.id);
        b.textContent = `${end.label}を${open ? '閉める' : '開ける'}`;
      }
    };
    watchers.push(refresh);
    return h('div', { class: 'inside-only' }, group('この車両', number, doorRow,
      h('div', { class: 'field' }, h('span', { text: '窓の日よけ' }), h('div', { class: 'cells' }, blind('すべて上げる', 0), blind('半分', 0.5), blind('すべて下げる', 1))),
      h('p', { class: 'hint', text: '画面の中の貫通扉や窓を押しても動きます。日よけは押した高さで止まります。貫通扉を開ければ、隣の車両へ歩いて移れます。' })));
  }

  /** Blinds on the windows between saloon and cab. */
  function blindGroup(cars) {
    const cab = cars.filter((c) => c.def.cab);
    if (!cab.length) return null;
    return group('乗務員室の遮光幕', cab.flatMap((car) => [['driver', '運転席の後ろの窓'], ['door', '仕切り扉の窓']].map(([name, label]) => {
      const pull = (down) => () => viewer.drawBlind(car, name, down).catch(failed);
      const q = cab.length > 1 ? `${car.def.number} ` : '';
      return h('div', { class: 'field' }, h('span', { text: q + label }), h('div', { class: 'cells' },
        h('button', { type: 'button', text: '上げる', 'aria-label': `${q}${label}の幕を上げる`, onclick: pull(false) }),
        h('button', { type: 'button', text: '下げる', 'aria-label': `${q}${label}の幕を下げる`, onclick: pull(true) })));
    })));
  }

  /** The same switch stands on two tabs. */
  function soundSwitch() {
    if (!viewer.sound.available) return null;
    const box = h('input', {
      type: 'checkbox',
      onchange: () => {
        viewer.setSound(box.checked);
        for (const b of soundBoxes) b.checked = box.checked;
      },
    });
    box.checked = viewer.sound.on;
    soundBoxes.push(box);
    return h('label', { class: 'check' }, box, '扉の音を鳴らす');
  }

  /** Buttons that work the doors like the conductor's switch. */
  function doorGroup() {
    const only = h('input', { type: 'checkbox' });
    const rows = SIDES.filter((s) => has.doors[s.id]).map((s) => h('div', { class: 'field' }, h('span', { text: s.label }), h('div', { class: 'cells' },
      h('button', {
        type: 'button', text: '開ける', 'aria-label': `${s.label}の扉を開ける`,
        onclick: () => {
          for (const c of formation.cars) if (SALOONS[c.id]) viewer.loadSaloon(c).catch(failed);
          formation.openDoors(s.id, { centreOnly: only.checked });
          viewer.invalidate();
        },
      }),
      h('button', { type: 'button', text: '閉める', 'aria-label': `${s.label}の扉を閉める`, onclick: () => { formation.closeDoors(s.id); viewer.invalidate(); } }))));
    return rows.length ? group('扉の開閉', rows, h('label', { class: 'check' }, only, '中央の扉だけを開ける (締切)'), soundSwitch()) : null;
  }

  /** The same slider stands on two tabs. */
  function speedGroup() {
    if (!has.wheels) return null;
    const speeds = (speedGroup.all ??= []);
    const root = slider({
      label: '速度', max: 110, step: 5, format: (n) => `${n} km/h`,
      oninput: (n) => {
        viewer.setSpeed(n / 3.6);
        for (const other of speeds) if (other !== root) other.set(n);
      },
    });
    speeds.push(root);
    return group('走行', root, h('p', { class: 'hint', text: '車輪が回転し、線路が車両の下を流れます。車両とカメラは動きません。' }));
  }

  // ---- 照明 ----

  function lightTab() {
    const modes = choice({
      label: '照明の種類', list: true, value: viewer.lightingId,
      options: Object.entries(LIGHTING).map(([id, m]) => ({ id, label: m.label })),
      onchange: (id) => viewer.setLighting(id),
    });
    const quality = choice({
      label: '画質', value: viewer.qualityId,
      options: [{ id: 'auto', label: '自動' }, ...Object.entries(QUALITY).map(([id, q]) => ({ id, label: q.label }))],
      onchange: (id) => viewer.setQuality(id),
    });
    return [
      group('照明', modes.root, h('p', { class: 'hint', text: '中立検証は色のない均一な照明です。塗色と形状の確認に使います。' })),
      group('画質', quality.root, h('p', { class: 'hint', text: '「自動」は端末の速さに合わせます。動きが重いときは低い方を選んでください。' })),
    ];
  }

  // ---- 表示器 ----

  function displayTab() {
    const { displays } = formation;
    const { data } = displays;
    const animate = () => ({ animate: !viewer.reducedMotion });
    const stop = h('button', {
      type: 'button',
      onclick: () => {
        if (displays.halted) displays.resume();
        else displays.halt();
        changed();
      },
    });
    // Which film frames are on show, and whether that very frame was checked against a photo.
    const basis = () => {
      const { sideFrame, frontFrame, frontMode, service: { led }, destination } = displays;
      const known = (photo) => (photo.length ? '同じコマの実車写真で文字と間隔を確認' : '文字と間隔は他のコマの実測から構成');
      const lines = [`側面 ${sideFrame.no}番: ${known(sideFrame.photo)}。`, `前面 ${frontFrame.no}番: ${known(frontFrame.photo)}。`];
      if (frontMode === 'destination' && destination && !frontFrame.destination) lines.push(`前面幕に「${destination.ja}」のコマはないため、種別を表示しています。`);
      if (led === null) lines.push('区間快速のLED表示は資料がなく未確認のため、LED式の車両は行先だけを表示しています。');
      return lines.join('\n');
    };
    let watch = 0;
    const changed = () => {
      viewer.invalidate();
      source.textContent = basis();
      stop.textContent = displays.halted ? '幕送りを再開' : '幕を途中で止める';
      stop.disabled = !displays.pending;
      clearTimeout(watch);
      if (displays.pending && !displays.halted) watch = setTimeout(changed, 120);
    };
    const item = (d) => ({ id: d.id, label: d.ja });
    const service = choice({
      label: '種別', options: data.services.map(item), value: displays.service.id, grid: true,
      onchange: (id) => { formation.setServiceType(id, animate()); listDestinations(); changed(); },
    });
    const destinations = h('div');
    const listDestinations = () => {
      const offered = displays.destinationsFor(displays.service.id);
      destinations.replaceChildren(offered.length
        ? choice({
          label: '行先', options: offered.map(item), value: displays.destination.id, grid: true,
          onchange: (id) => { formation.setDestination(id, animate()); changed(); },
        }).root
        : h('p', { class: 'hint', text: '行先を出さない表示です。' }));
    };
    const front = choice({
      label: '前面の表示', value: displays.frontMode,
      options: [{ id: 'service', label: '種別' }, { id: 'destination', label: '行先' }],
      onchange: (id) => { formation.setFrontMode(id, animate()); changed(); },
    });
    const source = h('p', { class: 'hint lines', 'aria-live': 'polite' });
    listDestinations();
    changed();
    return [
      group('種別', service.root),
      group('行先', destinations),
      has.displayFront ? group('前面の表示', front.root) : null,
      group('幕の動き', stop),
      group('表示の根拠', source),
      h('p', { class: 'hint', text: '選べるのは、神領車両区の211系5000番台の設定表にあるコマだけです。「普通」の側面は、実車と同じく行先だけを表示します。収録していないコマは、幕送りのときに飛ばします。' }),
    ];
  }

  // ---- 機器 ----

  function deviceTab() {
    const lamps = ENDS.map((end) => {
      const own = (kind) => formation.cars.some((c) => c.lamps[kind]?.end === end.id);
      if (!own('head') && !own('tail')) return null;
      const initial = end.id === 'front' ? 'head' : 'tail';
      const set = (id) => {
        formation.setHeadlights({ [end.id]: id === 'head' });
        formation.setTaillights({ [end.id]: id === 'tail' });
        viewer.invalidate();
      };
      set(initial);
      const control = choice({
        label: `${end.label}の灯火`, value: initial, onchange: set,
        options: [{ id: 'off', label: '消灯' }, { id: 'head', label: '前照灯' }, { id: 'tail', label: '尾灯' }],
      });
      return h('div', { class: 'field' }, h('span', { text: end.label }), control.root);
    }).filter(Boolean);
    const percent = (n) => `${n}%`;
    const doors = SIDES.filter((s) => has.doors[s.id]).map((s) => slider({
      label: s.label, format: percent,
      oninput: (n) => { formation.setDoors(s.id, n / 100); viewer.vehicleChanged(); },
    }));
    const sides = SIDES.filter((s) => has.doors[s.id]);
    formation.doors.listen((type) => {   // moved by the buttons: the sliders show where the doors are now
      if (type === 'door:end') sides.forEach((s, i) => doors[i].set(Math.round(formation.doors.widest(s.id) * 100)));
    });
    const groups = [
      lamps.length ? group('灯火', lamps) : null,
      placeholder ? null : doorGroup(),
      doors.length ? group('扉の開き (途中で止める)', doors) : null,
      has.pantograph ? group('パンタグラフ', slider({
        label: '上昇', format: percent, value: 100,          // the models are exported with the pantograph up
        oninput: (n) => { formation.setPantograph(n / 100); viewer.vehicleChanged(); },
      })) : null,
      speedGroup(),
    ].filter(Boolean);
    return groups.length ? groups : null;
  }

  // ---- Panel ----

  const bodyId = uid('panel');
  const panels = tabs.map((t) => h('div', { id: `tabpanel-${t.id}`, role: 'tabpanel', 'aria-labelledby': `tab-${t.id}`, tabindex: -1 }, t.content));
  const tabButtons = tabs.map((t, i) => h('button', {
    type: 'button', role: 'tab', id: `tab-${t.id}`, 'aria-controls': `tabpanel-${t.id}`, text: t.label,
    onclick: () => { select(i); setOpen(true); },
  }));
  const body = h('div', { class: 'body', id: bodyId }, panels);
  const select = (index) => {
    tabButtons.forEach((b, i) => {
      b.setAttribute('aria-selected', String(i === index));
      b.tabIndex = i === index ? 0 : -1;
      panels[i].hidden = i !== index;
    });
    body.scrollTop = 0;
  };
  const tablist = h('div', {
    role: 'tablist', 'aria-label': '操作の種類',
    onkeydown: (e) => {
      const at = tabButtons.indexOf(document.activeElement);
      const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: tabs.length - 1 }[e.key];
      if (to === undefined || at < 0) return;
      e.preventDefault();
      const i = (to + tabs.length) % tabs.length;
      select(i);
      tabButtons[i].focus();
    },
  }, tabButtons);
  const fold = h('button', { type: 'button', class: 'fold', 'aria-controls': bodyId, onclick: () => setOpen(panel.dataset.open !== 'true') }, icon('chevron'));
  const panel = h('section', { class: 'panel', 'aria-label': '操作パネル' }, h('div', { class: 'tabs' }, tablist, fold), body);
  const setOpen = (open) => {
    panel.dataset.open = String(open);
    body.hidden = !open;
    fold.setAttribute('aria-expanded', String(open));
    fold.setAttribute('aria-label', open ? '操作パネルをたたむ' : '操作パネルを開く');
    fold.title = open ? 'たたむ' : '開く';
  };

  // ---- Header ----

  const capture = h('button', {
    type: 'button', 'aria-label': '画像を保存 (PNG)', title: '画像を保存 (PNG)',
    onclick: async () => {
      capture.disabled = true;
      try {
        const blob = await viewer.screenshot({ label: placeholder ? '仮モデル' : undefined });
        const url = URL.createObjectURL(blob);
        const name = `k20_${new Date().toLocaleString('sv-SE').replace(/[-:]/g, '').replace(' ', '-')}.png`;
        h('a', { href: url, download: name }).click();
        setTimeout(() => URL.revokeObjectURL(url), 10000);
        toast(`${name} を保存しました`);
      } catch (error) {
        console.warn(error);
        toast('画像を保存できませんでした。ウィンドウを小さくしてから、もう一度試してください。', 6000);
      } finally {
        capture.disabled = false;
      }
    },
  }, icon('camera'));
  const hide = h('button', {
    type: 'button', 'aria-label': '操作パネルをすべて隠す (H)', title: 'すべて隠す (H)', onclick: () => setHidden(true),
  }, icon('hide'));
  const header = h('header', {},
    h('div', { class: 'title' }, h('h1', { text: '211系5000番台 K20編成' }), h('p', { text: '非公式の再現モデル' })),
    capture, hide);
  const banner = placeholder ? h('p', { class: 'banner', text: '仮モデルを表示中。形と色は実車と異なります。' }) : null;

  // ---- Movement buttons for touch ----

  const pad = h('div', { class: 'pad', role: 'group', 'aria-label': 'カメラの移動' }, [
    ['forward', '前'], ['back', '後'], ['left', '左'], ['right', '右'], ['up', '上'], ['down', '下'],
  ].map(([dir, label]) => {
    const release = () => viewer.fly.press(dir, false, `pad-${dir}`);
    return h('button', {
      type: 'button', class: dir, text: label, 'aria-label': `${label}へ移動 (押している間)`,
      onpointerdown: (e) => { e.currentTarget.setPointerCapture(e.pointerId); viewer.fly.press(dir, true, `pad-${dir}`); },
      onpointerup: release, onpointercancel: release, onlostpointercapture: release, onblur: release,
      oncontextmenu: (e) => e.preventDefault(),
      onkeydown: (e) => { if (e.key === ' ' || e.key === 'Enter') viewer.fly.press(dir, true, `pad-${dir}`); },
      onkeyup: release,
    });
  }));

  // ---- Stick for walking ----

  const knob = h('div', { class: 'knob' });
  const stick = h('div', { class: 'stick', role: 'group', 'aria-label': '歩く方向' }, knob);
  const push = (e) => {
    const r = stick.getBoundingClientRect();
    let x = ((e.clientX - r.left) / r.width) * 2 - 1;
    let y = ((e.clientY - r.top) / r.height) * 2 - 1;
    const d = Math.max(Math.hypot(x, y), 1);
    x /= d;
    y /= d;
    knob.style.transform = `translate(${x * 34}px, ${y * 34}px)`;
    viewer.walk.setStick(x, y);
  };
  const letGo = () => {
    knob.style.transform = '';
    viewer.walk.setStick(0, 0);
  };
  stick.addEventListener('pointerdown', (e) => { stick.setPointerCapture(e.pointerId); push(e); });
  stick.addEventListener('pointermove', (e) => { if (stick.hasPointerCapture(e.pointerId)) push(e); });
  for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) stick.addEventListener(type, letGo);

  const stand = h('button', { type: 'button', class: 'stand', text: '立つ', 'aria-label': '席を立つ', onclick: () => { viewer.walk.toggleSeat(); viewer.onReach(); } });

  const root = h('div', { class: 'ui' }, h('div', { class: 'dock' }, header, banner, panel), pad, stick, stand);
  stage.append(root, status);
  select(0);
  setOpen(!small.matches);

  // ---- Free canvas area ----

  const measure = () => {
    if (root.hidden) return viewer.setInsets({ left: 0, right: 0, top: 0, bottom: 0 });
    const p = panel.getBoundingClientRect();
    const t = (banner ?? header).getBoundingClientRect();
    if (phone.matches) return viewer.setInsets({ left: 0, right: 0, top: t.bottom, bottom: Math.max(innerHeight - p.top, 0) });
    return viewer.setInsets({ left: panel.dataset.open === 'true' ? p.right : 0, right: 0, top: 0, bottom: 0 });
  };
  const observer = new ResizeObserver(measure);
  [panel, header].forEach((e) => observer.observe(e));
  phone.addEventListener('change', measure);

  // ---- Hide and keyboard ----

  const setHidden = (hidden) => {
    root.hidden = hidden;
    measure();
    if (hidden) {
      viewer.canvas.focus({ preventScroll: true });
      toast('Hキーまたは画面のタップで操作パネルを戻します');
    } else status.hidden = true;
  };
  let down = null;
  viewer.canvas.addEventListener('pointerdown', (e) => { down = { x: e.clientX, y: e.clientY, t: e.timeStamp }; });
  viewer.canvas.addEventListener('pointerup', (e) => {
    const tap = down && Math.hypot(e.clientX - down.x, e.clientY - down.y) < 6 && e.timeStamp - down.t < 400;
    if (tap && root.hidden) setHidden(false);
    down = null;
  });
  window.addEventListener('keydown', (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
    if (e.code === 'KeyH' || (e.key === 'Escape' && root.hidden)) {
      e.preventDefault();
      setHidden(!root.hidden);
    }
  });
  const TURN = 0.09;
  viewer.canvas.addEventListener('keydown', (e) => {
    if (viewer.mode !== 'orbit' || e.ctrlKey || e.metaKey || e.altKey) return;
    const move = {
      ArrowLeft: e.shiftKey ? { panX: -0.05 } : { azimuth: -TURN },
      ArrowRight: e.shiftKey ? { panX: 0.05 } : { azimuth: TURN },
      ArrowUp: e.shiftKey ? { panY: 0.05 } : { polar: -TURN },
      ArrowDown: e.shiftKey ? { panY: -0.05 } : { polar: TURN },
      '+': { zoom: 0.88 }, '=': { zoom: 0.88 }, ';': { zoom: 0.88 }, '-': { zoom: 1.14 },
    }[e.key];
    if (!move) return;
    e.preventDefault();
    viewer.nudge(move);
  });

  return { root, toast, setHidden };
}
