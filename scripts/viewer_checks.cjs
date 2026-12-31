// The checks run by test_viewer.cjs, one independent set per part.
const state = (page, fn, arg) => page.evaluate(fn, arg);

/** Cameras, car selection, doors, pantograph, wheels, screenshot, hidden panels. */
exports.desk = async ({ page, click, tab, slide, settle, shot, moved, ok }) => {
  const groupRow = (label, name) => page.getByRole('button', { name: `${label} ${name}`, exact: true }).click();
  await shot('oblique');
  for (const [l, n] of [['全景', '屋根'], ['側面', '海側'], ['側面', '山側'], ['床下', '海側'], ['床下', '山側'], ['床下', '下面'],
    ['中津川方', '正面'], ['中津川方', '斜め'], ['名古屋方', '正面'], ['名古屋方', '斜め'], ['名古屋方', '表示器']]) await moved(`view ${l} ${n}`, () => groupRow(l, n));
  await page.getByRole('radio', { name: /^モハ210-5046/ }).check();
  await settle();
  await page.getByRole('checkbox', { name: '選択車両だけを表示' }).click();
  ok('one car only', (await state(page, () => window.k20.formation.cars.filter((c) => c.root.visible).map((c) => c.id))).join() === 'moha210-5046');
  await moved('part 台車', () => groupRow('台車', '中津川方'));
  await shot('bogie');
  await moved('part 連結部', () => groupRow('連結部', '名古屋方'));
  await page.getByRole('checkbox', { name: '選択車両だけを表示' }).click();
  ok('all cars again', await state(page, () => window.k20.formation.cars.every((c) => c.root.visible)));
  await groupRow('中津川方', '斜め');
  await settle();
  const [x, y] = [620, 300];
  await moved('drag turns', async () => {
    await page.mouse.move(x, y); await page.mouse.down(); await page.mouse.move(x + 90, y - 30, { steps: 4 }); await page.mouse.up();
  });
  await moved('wheel zooms', async () => { await page.mouse.move(x, y); await page.mouse.wheel(0, -400); await page.waitForTimeout(500); });
  await moved('right drag pans', async () => {
    await page.mouse.down({ button: 'right' }); await page.mouse.move(x - 80, y, { steps: 4 }); await page.mouse.up({ button: 'right' });
  });
  await moved('arrow key turns', async () => { await page.locator('canvas').focus(); await page.keyboard.press('ArrowLeft'); });
  await page.getByRole('radio', { name: '自由移動' }).check();
  await moved('fly W', async () => {
    await page.locator('canvas').focus(); await page.keyboard.down('KeyW'); await page.waitForTimeout(700); await page.keyboard.up('KeyW');
  });
  await page.getByRole('radio', { name: '周回' }).check();
  await tab('機器');
  for (const [n, s] of [['海側', 'R'], ['山側', 'L']]) {
    await slide(n, 100);
    const d = await state(page, (q) => window.k20.formation.cars.map((c) => c.doors.filter((o) => o.side === q).map((o) => Math.abs(o.node.position.z - o.closed))), s);
    ok(`doors ${n}`, d.length === 4 && d.every((l) => l.length === 6 && l.every((t) => t > 0.55)), d.map((l) => `${l.length}×${l[0]?.toFixed(2)}`).join(' '));
  }
  const head = () => state(page, () => window.k20.formation.cars[0].bounds('panto_head')?.max.y);
  const heights = [await head()];
  for (const n of [0, 50, 100]) { await slide('上昇', n); heights.push(await head()); }
  const [start, down, half, up] = heights;
  ok('pantograph starts up, folds and rises', Math.abs(start - up) < 0.01 && Math.abs(down - 4.14) < 0.08 && half > down && up > half, heights.map((y) => y.toFixed(2)).join(' '));
  const angle = () => state(page, () => window.k20.formation.cars.map((c) => c.axles[0].node.rotation.x));
  const w0 = await angle();
  await slide('速度', 40);
  await page.waitForTimeout(700);
  const w1 = await angle();
  await slide('速度', 0);
  ok('wheels turn on all cars', w1.every((a, i) => Math.abs(a - w0[i]) > 0.01));
  await tab('視点');
  const platform = () => state(page, () => { const { platform: p } = window.k20.viewer; return [p.group.visible, p.side, +p.group.position.z.toFixed(1)]; });
  await groupRow('側面', '海側');
  await page.getByRole('radiogroup', { name: 'ホームの位置' }).getByRole('radio', { name: '海側', exact: true }).check();
  await settle();
  ok('platform on the sea side', (await platform()).join() === 'true,R,0', (await platform()).join());
  await shot('platform');
  await groupRow('床下', '海側');
  await settle();
  ok('platform does not hide the parts under the floor', !(await platform())[0]);
  await page.getByRole('radiogroup', { name: 'ホームの位置' }).getByRole('radio', { name: 'なし', exact: true }).check();
  ok('platform taken away', !(await platform())[0]);
  await tab('視点');
  await moved('back to side view', () => groupRow('側面', '海側'));
  await page.getByRole('radio', { name: /^クモハ211-5046/ }).check();
  await shot('open');
  const [file] = await Promise.all([page.waitForEvent('download', { timeout: 60000 }), click('画像を保存 (PNG)')]);
  const { size } = require('fs').statSync(await file.path());
  ok('screenshot file', /^k20_.*\.png$/.test(file.suggestedFilename()) && size > 20000, `${file.suggestedFilename()} ${size}`);
  await page.keyboard.press('KeyH');
  await settle();
  ok('panels hidden', !(await page.locator('.panel').isVisible()));
  await page.keyboard.press('KeyH');
  await settle();
  ok('panels back', await page.locator('.panel').isVisible());
};

/** Displays, lamps and lighting. */
exports.sign = async ({ page, click, option, tab, settle, shot, ok }) => {
  const now = () => state(page, () => {
    const d = window.k20.formation.displays;
    return [d.service.id, d.destination?.id, d.frontMode, d.halted, d.pending].join();
  });
  const kinds = await state(page, () => window.k20.formation.cars.map((c) => ['L', 'R'].map((s) => {
    let m = null;
    c.root.getObjectByName(`display_side_${s}`).traverse((o) => { if (o.isMesh) m = o.material; });
    return [...window.k20.formation.displays.signs].find(([, q]) => q.material === m)?.[0];
  }).join('/')));
  ok('sign types per car', kinds.length === 4 && kinds[0] === kinds[1] && kinds[1] !== kinds[2] && kinds[2] !== kinds[3] && kinds[3] !== kinds[0] && !kinds.join().includes('undefined'), kinds.join(' | '));
  await tab('表示器');
  await option('種別', '普通'); await option('行先', '名古屋'); await settle();
  ok('service and destination', (await now()).startsWith('local,nagoya'), await now());
  await option('種別', '快速'); await option('行先', '瑞浪'); await settle();
  ok('service and destination 2', (await now()).startsWith('rapid,mizunami'), await now());
  const offered = () => page.getByRole('radiogroup', { name: '行先' }).getByRole('radio').count();
  ok('only film frames offered', await offered() === 7 && !(await page.getByRole('radio', { name: '高蔵寺', exact: true }).count()), `${await offered()}`);
  await option('前面の表示', '行先'); await settle();
  ok('front shows destination', (await now()).includes('destination'), await now());
  const front = () => state(page, () => window.k20.formation.displays.frontFrame.no);
  ok('front film frame', await front() === 19, `${await front()}`);
  await option('種別', '普通'); await option('行先', '神領'); await settle();
  ok('front without this destination shows the service', await front() === 3, `${await front()}`);
  await option('種別', '回送'); await settle();
  ok('out of service has no destination', await offered() === 0 && (await now()).startsWith('deadhead,,'), await now());
  await option('種別', '区間快速'); await settle();
  ok('section rapid destinations', await offered() === 4, `${await offered()}`);
  await shot('section_rapid');
  await option('種別', '快速');
  await state(page, () => { window.k20.viewer.reducedMotion = false; });
  await option('行先', '多治見'); await page.waitForTimeout(150);
  await click('幕を途中で止める'); await settle();
  ok('film stops midway', (await now()).endsWith('true,true'), await now());
  await tab('視点');
  await page.getByRole('radio', { name: /^クハ210-5315/ }).check();
  await page.getByRole('button', { name: '側面表示 山側', exact: true }).click();
  await shot('halted');
  await tab('表示器');
  await click('幕送りを再開');
  await page.waitForFunction(() => !window.k20.formation.displays.pending, null, { timeout: 40000 }).then(() => ok('film arrives', true), () => ok('film arrives', false));
  await tab('機器');
  const lamp = () => state(page, () => window.k20.formation.cars.map((c) => ['head', 'tail'].map((k) => (c.lamps[k] ? Number(c.lamps[k].on) : '-')).join('')).join(' '));
  ok('lamps at start', (await lamp()) === '10 -- -- 01', await lamp());
  await option('中津川方の灯火', '尾灯'); await option('名古屋方の灯火', '前照灯');
  ok('lamps swapped', (await lamp()) === '01 -- -- 10', await lamp());
  await option('中津川方の灯火', '前照灯'); await option('名古屋方の灯火', '尾灯');
  await tab('視点');
  await page.getByRole('button', { name: '中津川方 斜め', exact: true }).click();
  await tab('照明・画質');
  for (const [id, name] of [['day', '昼間'], ['dusk', '夕暮れ'], ['night', '夜間'], ['neutral', '中立検証']]) {
    await option('照明の種類', name);
    ok(`lighting ${name}`, await state(page, () => window.k20.viewer.lightingId) === id);
    await shot(`light_${id}`);
  }
  const cost = async (name) => {
    await option('画質', name);
    await settle();
    return state(page, () => { const { viewer: v } = window.k20; return [v.canvas.width / v.canvas.clientWidth, v.lighting.key.shadow.mapSize.width, v.track.stones.count]; });
  };
  const levels = [];
  for (const name of ['低', '中', '高', '最高']) levels.push(await cost(name));
  ok('quality: finer from step to step', levels.every((q, i) => !i || (q[0] >= levels[i - 1][0] && q[1] > levels[i - 1][1])) && levels[3][0] > levels[0][0] - 0.01, JSON.stringify(levels));
  await shot('quality_max');
  ok('quality is kept for the next visit', await state(page, () => localStorage.getItem('k20.quality')) === 'max');
  await option('画質', '自動');
};

/** Phone layout and touch. */
exports.phone = async ({ page, tab, settle, shot, camera, ok }) => {
  const TABS = ['視点', '車内', '照明・画質', '表示器', '機器'];
  await shot('start');
  const fit = await state(page, () => ({ w: document.documentElement.scrollWidth, i: innerWidth }));
  ok('no sideways scroll', fit.w <= fit.i, JSON.stringify(fit));
  for (const [k, n] of TABS.entries()) {
    await tab(n); await settle();
    const small = await state(page, () => [...document.querySelectorAll('.ui button, .ui label')].filter((e) => e.offsetParent && !e.closest('.slider'))
      .map((e) => [e.textContent.trim() || e.ariaLabel, e.getBoundingClientRect()])
      .filter(([, r]) => r.height < 32 || r.right > innerWidth + 1 || r.left < -1).map(([t, r]) => `${t} ${Math.round(r.width)}x${Math.round(r.height)}`));
    ok(`tab ${n} fits a finger`, !small.length, small.slice(0, 5).join(', '));
    await shot(`tab_${k}`);
  }
  await page.getByRole('button', { name: '操作パネルをたたむ' }).click();
  await settle();
  const cdp = await page.context().newCDPSession(page);
  const touch = (type, pts) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: pts.map(([x, y], id) => ({ x, y, id })) });
  const a = await camera();
  for (const p of [[200, 300], [240, 300], [290, 310]]) await touch(p[0] === 200 ? 'touchStart' : 'touchMove', [p]);
  await touch('touchEnd', []); await settle();
  const b = await camera();
  ok('one finger turns', a.join() !== b.join(), `${a} -> ${b}`);
  for (const d of [0, 30, 60]) await touch(d ? 'touchMove' : 'touchStart', [[150 - d, 300], [230 + d, 300]]);
  await touch('touchEnd', []); await settle();
  const c = await camera();
  ok('pinch zooms', b.join() !== c.join(), `${b} -> ${c}`);
  await shot('closed');
};

/** Saloon: going in, walking against walls, sitting, lamps, straps, doors with their side lamps, going out again. */
exports.inside = async ({ page, click, tab, settle, shot, ok }) => {
  const at = () => state(page, () => { const { viewer } = window.k20; return [...viewer.walk.at.toArray(), viewer.walk.euler.y].map((n) => +n.toFixed(2)); });
  await tab('車内');
  await page.getByRole('button', { name: 'クハ210-5315 乗務員室側に入る' }).click();
  await page.waitForFunction(() => window.k20.viewer.mode === 'walk', null, { timeout: 60000 });
  await settle();
  const seen = await state(page, () => {
    const { viewer, formation } = window.k20;
    const car = formation.car('kuha210-5315');
    return { fov: viewer.camera.fov, saloon: car.saloon?.root.name, bogie: car.root.getObjectByName('bogie_1').visible, places: car.saloon.sway?.straps.length };
  });
  ok('in the saloon', seen.fov > 40 && seen.saloon && !seen.bogie, JSON.stringify(seen));
  // Every printed thing takes its picture from its own sheet: posters, railway map, plates of the cab.
  const sheets = await state(page, () => {
    const { saloon } = window.k20.formation.car('kuha210-5315'); const at = {};
    saloon.root.traverse((o) => { const m = o.material; if (o.isMesh && m?.map) at[m.name] = Object.entries(saloon.pictures).find(([, t]) => t === m.map)?.[0]; });
    return at;
  });
  ok('printed things keep their own sheet', ['im_print', 'im_decal'].every((n) => sheets[n] === 'atlas') && sheets.im_map === 'map' && ['im_cab_print', 'im_cab_lit', 'im_cab_dial'].every((n) => sheets[n] === 'cab'), JSON.stringify(sheets));
  await shot('bay');
  // Steps of the walk are taken directly: frames are slow here.
  const walk = (x, y, s) => state(page, ([a, b, t]) => { const w = window.k20.viewer.walk; w.setStick(a, b); for (let i = 0; i < t * 30; i++) w.update(1 / 30); w.setStick(0, 0); }, [x, y, s]);
  const a = await at();
  await page.locator('canvas').focus(); await page.keyboard.down('KeyW');
  await page.waitForFunction((z) => window.k20.viewer.walk.at.z < z - 0.1, a[2], { timeout: 8000 }).catch(() => {});     // however long the frames take
  await page.keyboard.up('KeyW');
  const b = await at();
  ok('W walks forward', b[2] < a[2] - 0.05, `${a} -> ${b}`);
  await walk(0, -1, 12);
  const c = await at();
  ok('stops at the wall of the cab', c[2] > -8.15 && c[2] < -7.8, `${c}`);
  await walk(1, 0, 4);
  const d = await at();
  ok('stops at the seat', Math.abs(d[0]) < 0.7 && Math.abs(d[0]) > 0.4, `${d}`);
  await click('座席に座る');
  const e = await at();
  ok('sits down', Math.abs(e[0]) > 0.9 && await state(page, () => window.k20.viewer.walk.eye < 1.3), `${e}`);
  await click('立つ');
  const straps = () => state(page, () => { const { sway } = window.k20.formation.car('kuha210-5315').saloon; return Math.max(...sway.straps.map((s) => Math.abs(s.a))); });
  ok('straps hang still', await straps() < 0.001);
  const swing = await state(page, () => {
    const { sway } = window.k20.formation.car('kuha210-5315').saloon;
    let most = 0;
    for (let i = 0; i < 300; i++) { sway.update(1 / 60, { lateral: Math.sin(i / 9) * 0.5, longitudinal: 0.3 }); most = Math.max(most, ...sway.straps.map((s) => Math.abs(s.a))); }
    let still = 0;
    while (sway.moving && still < 6000) { sway.update(1 / 60); still += 1; }
    return { most, rest: still / 60 };
  });
  ok('straps swing and come to rest', swing.most > 0.03 && swing.most < 0.75 && swing.rest > 2 && swing.rest < 60, JSON.stringify(swing));
  const light = () => state(page, () => window.k20.formation.car('kuha210-5315').saloon.uniforms.lampLevel.value.toArray());
  const on = await light();
  await page.getByRole('tabpanel', { name: '車内' }).getByRole('checkbox', { name: '客室の蛍光灯' }).click();
  const off = await light();
  ok('lamps go out', on[0] > 0.1 && off[0] < 0.01, `${on} -> ${off}`);
  await page.getByRole('tabpanel', { name: '車内' }).getByRole('checkbox', { name: '客室の蛍光灯' }).click();

  // Doors: driven by hand, because the timing of frames here says nothing.
  const doors = await state(page, () => {
    const { formation } = window.k20;
    const events = [];
    const stop = formation.doors.listen((type, x) => events.push([type, x.carId, x.door]));
    const lamps = () => formation.cars.map((c) => +(c.sideLamps.R[0]?.emissiveIntensity > 0));
    const open = () => formation.cars.map((c) => ['R1', 'R2', 'R3'].map((k) => +c.opening.get(k).toFixed(2)));
    const run = (t) => { for (let i = 0; i < t * 60; i++) formation.update(1 / 60, { speed: 0 }); };
    const r = { before: lamps() };
    formation.openDoors('R'); run(0.6); r.half = open(); run(2.2); r.open = open(); r.lit = lamps();
    r.leaf = formation.car('kuha210-5315').saloon.root.getObjectByName('door_R2_a_in')?.position.z;
    formation.closeDoors('R'); run(0.8); r.chime = open(); run(2.5); r.closing = lamps(); run(1.2); r.closed = open(); r.out = lamps();
    formation.openDoors('R', { centreOnly: true }); run(3); r.centre = open(); r.cutout = formation.doors.cutout.R; formation.closeDoors('R'); run(4.3); r.end = open();
    stop();
    r.events = events.filter((q) => q[0] === 'door:start').length; r.all = events.filter((q) => q[0] === 'doors:allClosed').length;
    return r;
  });
  const flat = (l) => l.flat();
  ok('doors open fully', flat(doors.open).every((v) => v === 1), JSON.stringify(doors.open));
  ok('doors wait for the chime', flat(doors.chime).every((v) => v === 1), JSON.stringify(doors.chime));
  ok('no two doors quite alike', new Set(flat(doors.half)).size > 2 && Math.max(...flat(doors.half)) - Math.min(...flat(doors.half)) < 0.12, JSON.stringify(doors.half));
  ok('side lamps', !doors.before.some(Boolean) && doors.lit.every(Boolean) && doors.closing.every(Boolean) && !doors.out.some(Boolean), `${doors.before} | ${doors.lit} | ${doors.closing} | ${doors.out}`);
  ok('doors shut', flat(doors.closed).every((v) => v === 0) && flat(doors.end).every((v) => v === 0));
  ok('centre door only', doors.centre.every(([x, y, z]) => x === 0 && y === 1 && z === 0) && doors.cutout, JSON.stringify(doors.centre));
  ok('door events', doors.events === 12 + 12 + 4 + 4 && doors.all === 2, `${doors.events} ${doors.all}`);
  // Roller blinds between cab and saloon.
  const blind = () => state(page, () => { const { root } = window.k20.formation.car('kuha210-5315').saloon; return ['driver', 'door'].map((n) => +root.getObjectByName(`cab_blind_${n}`).scale.y.toFixed(2)); });
  const drawn = (v) => page.waitForFunction((x) => Math.abs(window.k20.formation.car('kuha210-5315').saloon.root.getObjectByName('cab_blind_door').scale.y - x) < 0.02, v, { timeout: 60000 });
  const down = await blind();
  await click('クハ210-5315 仕切り扉の窓の幕を上げる'); await drawn(0);
  const up = await blind();
  await shot('blind');
  await click('クハ210-5315 仕切り扉の窓の幕を下げる'); await drawn(1);
  const again = await blind();
  ok('blind goes up and down', down[1] === 1 && up[1] < 0.05 && up[0] === down[0] && again[1] === 1, `${down} -> ${up} -> ${again}`);

  await click('外から見る');
  await settle();
  const out = await state(page, () => { const { viewer, formation } = window.k20; return [viewer.mode, viewer.camera.fov, formation.car('kuha210-5315').root.getObjectByName('bogie_1').visible]; });
  ok('outside again', out[0] === 'orbit' && out[1] < 30 && out[2], out.join());
  const seenFrom = (x) => state(page, (d) => {
    const { viewer, formation } = window.k20; const car = formation.car('kuha210-5315');
    viewer.camera.position.set(-d, 2.5, car.root.position.z); viewer.inside.prepare(viewer.camera);
    return [car.saloon.root.visible, car.root.getObjectByName('interior_shell').children.some((o) => o.visible && /^mat_interior_/.test(o.material?.name))];
  }, x);
  const [near, far] = [await seenFrom(5), await seenFrom(30)];
  ok('furnished saloon only close by', near[0] && !near[1] && !far[0] && far[1], `${near} | ${far}`);
};

/** The driver's cab, blinds of the windows, and walking from car to car. */
exports.cab = async ({ page, click, tab, slide, settle, shot, ok }) => {
  const now = () => state(page, () => {
    const { viewer } = window.k20;
    const { saloon, id } = viewer.inside.car;
    return {
      car: id, at: viewer.walk.at.toArray().map((n) => +n.toFixed(2)), eye: viewer.walk.eye, posture: viewer.walk.posture, inCab: viewer.walk.inCab,
      parts: Object.fromEntries([...(saloon.cab?.parts ?? [])].map(([n, p]) => [n, +p.value.toFixed(2)])),
      shades: saloon.shades.map((s) => +s.down.toFixed(2)), gangways: Object.fromEntries(Object.entries(saloon.gangways).map(([e, g]) => [e, +g.open.toFixed(2)])),
    };
  });
  // What a hand has set in motion is finished at once: frames are slow here.
  const finish = () => state(page, () => { const v = window.k20.viewer; for (const m of v.moves.values()) { m.at = m.to; m.apply(m.at); } v.onReach(); });
  const walk = (x, y, s) => state(page, ([a, b, t]) => { const w = window.k20.viewer.walk; w.setStick(a, b); for (let i = 0; i < t * 30; i++) w.update(1 / 30); w.setStick(0, 0); w.velocity.set(0, 0, 0); }, [x, y, s]);
  const look = (yaw, pitch = 0) => state(page, ([a, b]) => { const w = window.k20.viewer.walk; w.euler.set(b, a, 0); w.look(0, 0); }, [yaw, pitch]);
  await tab('車内');
  await page.getByRole('button', { name: 'クハ210-5315 運転席に入る' }).click();
  await page.waitForFunction(() => window.k20.viewer.mode === 'walk', null, { timeout: 60000 });
  await settle();
  const seat = await now();
  ok('on the driver\'s seat', seat.inCab && seat.posture === 'sit' && seat.eye > 1.5 && seat.at[0] < -0.8, JSON.stringify(seat.at));
  await shot('desk');

  // Handles: a drag takes them from notch to notch, a tap moves them by one, the sliders do the same.
  await look(0, -0.5); await settle();
  const tip = (name) => state(page, (n) => {
    const v = window.k20.viewer; const { cab } = v.inside.car.saloon;
    const p = cab.tip(n, cab.value(n), v.camera.position.clone()).project(v.camera); const r = v.canvas.getBoundingClientRect();
    return [r.left + ((p.x + 1) / 2) * r.width, r.top + ((1 - p.y) / 2) * r.height];
  }, name);
  const [x, y] = await tip('master_controller');
  await page.mouse.move(x, y); await page.mouse.down(); await page.mouse.move(x, y + 70, { steps: 5 }); await page.mouse.up(); await finish();
  const pulled = (await now()).parts.master_controller;
  ok('handle follows the pointer', pulled >= 0.6 && Math.abs(pulled * 5 - Math.round(pulled * 5)) < 1e-6 && Math.abs((await now()).at[0] - seat.at[0]) < 0.01, `${pulled}`);
  await slide('ブレーキ弁', 4); await slide('速度計', 70); await finish();
  const set = (await now()).parts;
  ok('sliders turn handle and needle', Math.abs(set.brake_valve - 4 / 9) < 0.01 && set.gauge_speed === 0.5, `${set.brake_valve} ${set.gauge_speed}`);

  // Pilot lamp and door display.
  const lamps = () => state(page, () => window.k20.formation.cars.filter((c) => c.saloon?.cab).map(({ saloon: { cab } }) => [cab.closedLamp[0].material.emissiveIntensity > 0, cab.monitors.filter((m) => m.node.visible).map((m) => m.car)]).flat());
  const run = (act) => state(page, (a) => { const { formation } = window.k20; formation[a]('R'); for (let i = 0; i < 270; i++) formation.update(1 / 60, { speed: 0 }); }, act);
  const shut = await lamps(); await run('openDoors'); const open = await lamps(); await run('closeDoors'); const again = await lamps();
  ok('pilot lamp and door display', shut[0] && !shut[1].length && !open[0] && [1, 2, 3, 4].every((n) => open[1].includes(n)) && again[0], JSON.stringify([shut, open, again]));

  // The lamp of the cab lights the cab alone.
  const lit = () => state(page, () => { const { saloon } = window.k20.viewer.inside.car; return [saloon.zones.cab, saloon.uniforms].map((u) => +u.lampLevel.value.r.toFixed(3)); });
  const lampBox = page.getByRole('checkbox', { name: '乗務員室の灯' });
  const hangs = await state(page, () => window.k20.formation.cars.filter((c) => c.saloon?.cab).map((c) => {
    const lamp = c.saloon.root.getObjectByName('cab_lamp'); lamp.updateWorldMatrix(true, true);
    const at = lamp.position.clone().set(0, 0, 0); let n = 0;
    lamp.traverse((o) => { if (!o.isMesh) return; o.geometry.computeBoundingBox(); at.add(o.geometry.boundingBox.getCenter(o.position.clone()).applyMatrix4(o.matrixWorld)); n += 1; });
    return [c.id, +c.root.worldToLocal(at.divideScalar(n)).z.toFixed(2)];
  }));
  ok('lamp hangs in the cab', hangs.length > 0 && hangs.every(([id, z]) => (id.startsWith('kuha') ? -z : z) > 8.4), JSON.stringify(hangs));
  // Each face of the door between saloon and cab is lit by the lamps of its own room.
  const faces = await state(page, () => {
    const { saloon } = window.k20.viewer.inside.car;
    const found = {};
    for (const name of ['partition_door', 'partition_door_front_fine', 'cab_blind_door', 'cab_blind_driver']) {
      saloon.root.getObjectByName(name).traverse((o) => { if (o.isMesh && (o.name.startsWith(name) || o.parent.name === name)) (found[name] ??= []).push(`${o.material.name}:${o.material.userData.zone}`); });
    }
    return found;
  });
  const has = (name, ...want) => want.every((w) => faces[name]?.includes(w));
  ok('door to the cab lit from both rooms', has('partition_door', 'im_wall:saloon', 'im_cab_wall:cab') && faces.partition_door_front_fine.every((f) => f.endsWith(':saloon'))
    && has('cab_blind_door', 'im_blind:saloon', 'im_cab_blind:cab') && has('cab_blind_driver', 'im_blind:saloon', 'im_cab_blind:cab'), JSON.stringify(faces));
  const dark = await lit(); await lampBox.click(); const bright = await lit(); await lampBox.click(); const after = await lit();
  ok('lamp of the cab', bright[0] > dark[0] * 5 && bright[1] === dark[1] && after[0] === dark[0], `${dark} -> ${bright} -> ${after}`);
  const eye = () => state(page, () => { const { viewer: v } = window.k20; return [v.eyeInCab, +v.renderer.toneMappingExposure.toFixed(3), v.inside.cabBoost]; });
  const inCab = await eye();

  // Doors of the cab; the outer face turns with the inner one.
  await click('乗務員室扉 海側を開ける'); await finish(); await click('前面貫通扉を開ける'); await finish();
  const leaves = await state(page, () => { const { car } = window.k20.viewer.inside; return ['crew_door_R', 'front_gangway_door', 'crew_door_L'].map((n) => +car.root.getObjectByName(n).rotation.y.toFixed(2)); });
  ok('doors of the cab open', Math.abs(leaves[0]) > 1.4 && Math.abs(leaves[1]) > 1.4 && leaves[2] === 0, leaves.join());
  await shot('doors');
  await click('乗務員室扉 海側を閉める'); await click('前面貫通扉を閉める'); await finish();
  await click('立つ');
  const up = await now();
  ok('gets up beside the seat', up.inCab && up.at[0] < -0.4 && up.at[0] > -0.7, `${up.at}`);
  await walk(0, -1, 4);
  ok('stops at the front', (await now()).at[2] > -9.6, `${(await now()).at}`);
  // The sliding door between the driver's place and the way through.
  await click('運転台の引き戸を閉める'); await finish(); await look(-Math.PI / 2); await walk(0, -1, 2);
  const kept = await now();
  await click('運転台の引き戸を開ける'); await finish(); await walk(0, -1, 2);
  const out = await now();
  ok('sliding door beside the driver', kept.at[0] < -0.4 && out.at[0] > 0, `${kept.at} -> ${out.at}`);
  await look(-Math.PI / 2);
  for (let i = 0; i < 30 && (await now()).at[0] > 0; i++) await walk(0, 1, 0.1);     // back to the door of the saloon
  await look(Math.PI); await walk(0, -1, 3);
  const wall = await now();
  await finish(); await walk(0, -1, 3);
  const through = await now();
  await page.waitForFunction(() => window.k20.viewer.eyeInCab === 0, null, { timeout: 30000 });
  const inSaloon = await eye();
  ok('eye gets used to the saloon', inCab[0] === 1 && inCab[2] > 1 && inSaloon[0] === 0 && inSaloon[2] === 1, `${inCab} -> ${inSaloon}`);
  ok('door to the saloon opens and lets through', wall.at[2] < -8.3 && wall.inCab && through.at[2] > -7 && !through.inCab, `${wall.at} -> ${through.at}`);

  // Window blinds.
  await click('半分'); await finish();
  const half = (await now()).shades;
  await click('すべて上げる'); await finish();
  ok('window blinds', half.length > 5 && half.every((v) => v === 0.5) && (await now()).shades.every((v) => v === 0), `${half.length}`);
  const box = await state(page, () => {
    const v = window.k20.viewer; const { car } = v.inside; const s = car.saloon.shades.find((q) => q.side > 0 && Math.abs(q.z) < 5);
    v.walk.at.set(0, 1.18, s.z); v.walk.euler.set(0.1, -Math.PI / 2, 0); v.walk.look(0, 0); v.camera.updateMatrixWorld();
    const p = v.camera.position.clone().set(1.37, (s.low + s.high) / 2, s.z).add(car.root.position).project(v.camera); const r = v.canvas.getBoundingClientRect();
    return [r.left + ((p.x + 1) / 2) * r.width, r.top + ((1 - p.y) / 2) * r.height, car.saloon.shades.indexOf(s)];
  });
  await page.mouse.click(box[0], box[1]); await finish();
  const tapped = (await now()).shades[box[2]];
  ok('a tap draws one blind', Math.abs(tapped - 0.5) < 0.06, `${tapped}`);

  // Into the next car.
  await state(page, () => { const v = window.k20.viewer; v.walk.at.set(0, 1.18, 8.9); v.walk.euler.set(0, Math.PI, 0); v.walk.look(0, 0); });
  await walk(0, -1, 2);
  const door = await now();
  await page.waitForFunction(() => window.k20.viewer.gangwayDoorOpen(window.k20.viewer.inside.car, 'front'), null, { timeout: 90000 });
  await finish(); await walk(0, -1, 1.2);
  const next = await now();
  ok('walks into the next car', door.car === 'kuha210-5315' && door.at[2] < 9.6 && next.car === 'saha211-5003' && next.at[2] < -8, `${door.at} -> ${next.car} ${next.at}`);
  await finish(); await walk(0, -1, 2); await finish(); await walk(0, -1, 2);
  await settle(); await shot('next');
  ok('its own door opens as well', (await now()).at[2] > -9, `${(await now()).at}`);
};

const enter = async (page, name) => {
  await page.getByRole('button', { name: `${name}に入る` }).click();
  await page.waitForFunction(() => window.k20.viewer.mode === 'walk', null, { timeout: 60000 });
};

/** Out of an open door on the platform, along the train, in again through the next car. */
exports.platform = async ({ page, option, tab, settle, shot, ok }) => {
  const now = () => state(page, () => {
    const { viewer: { walk, inside, renderer }, formation } = window.k20;
    const car = inside.car;
    return { car: car.id, at: walk.at.toArray().map((n) => +n.toFixed(2)), out: walk.out, bogie: car.root.getObjectByName('bogie_1').visible, others: formation.cars.every((c) => c.root.getObjectByName('roof').visible && c.root.getObjectByName('body').children.every((o) => o.visible || !/^(decal_|display_|side_|window_|crew_)/.test(o.name))), light: +renderer.toneMappingExposure.toFixed(2) };
  });
  const walk = (yaw, s) => state(page, ([a, t]) => { const w = window.k20.viewer.walk; w.euler.set(0, a, 0); w.setStick(0, -1); for (let i = 0; i < t * 30; i++) w.update(1 / 30); w.setStick(0, 0); w.velocity.set(0, 0, 0); }, [yaw, s]);
  const stand = (x, z) => state(page, ([a, b]) => { const { walk: w } = window.k20.viewer; w.at.x = a; w.at.z = b; w.look(0, 0); }, [x, z]);
  const doors = (act, o) => state(page, ([a, b]) => { const { formation } = window.k20; formation[a]('R', b); for (let i = 0; i < 270; i++) formation.update(1 / 60, { speed: 0 }); }, [act, o]);
  const [SEA, MOUNTAIN, FRONT] = [Math.PI / 2, -Math.PI / 2, Math.PI];
  await tab('照明・画質'); await option('照明の種類', '昼間');
  await tab('車内');
  await enter(page, 'モハ210-5046 中央');
  await doors('openDoors');
  await stand(0, 0); await walk(SEA, 3);
  const held = await now();
  ok('no way out without a platform', held.at[0] > -1.2 && !held.out, JSON.stringify(held));
  await tab('視点'); await option('ホームの位置', '海側');
  await stand(0, 0); await walk(MOUNTAIN, 3);
  ok('the other side stays shut', (await now()).at[0] < 1.2);
  await stand(0, 0); await walk(SEA, 3);
  const out = await now();
  await settle();
  ok('steps out on the platform', out.out && out.at[0] < -2 && Math.abs(out.at[1] - 1.09) < 0.03 && out.bogie && out.others, JSON.stringify(out));
  const light = (await now()).light;
  ok('exposure of the open air', light < held.light - 0.3, `${held.light} -> ${light}`);
  await shot('out');
  await stand(-2.4, 3); await walk(MOUNTAIN, 2);
  const wall = await now();
  ok('the side of the car is solid', wall.out && Math.abs(wall.at[0] + 1.68) < 0.02, `${wall.at}`);
  await stand(-2.4, 6); await walk(FRONT, 8);
  const along = await now();
  ok('along the train to the next car', along.car === 'kumoha211-5046' && along.out && along.at[2] > -5.5, JSON.stringify(along));
  await page.waitForFunction(() => window.k20.formation.car('kumoha211-5046').saloon, null, { timeout: 60000 });
  await stand(-2.4, 0); await walk(MOUNTAIN, 2);
  const back = await now();
  ok('gets in there', !back.out && back.at[0] > -1.2 && back.at[1] === 1.18 && !back.bogie, JSON.stringify(back));
  await stand(0, 0); await walk(SEA, 3);
  await doors('closeDoors'); await walk(MOUNTAIN, 3);
  const shut = await now();
  ok('a shut door keeps him out', shut.out && shut.at[0] < -1.6, `${shut.at}`);
  await tab('車内');
  ok('no seat on the platform', await page.getByRole('button', { name: '座席に座る' }).isDisabled());
  await stand(-2.4, 40); await walk(FRONT, 4);
  const edge = await state(page, () => window.k20.viewer.walk.at.z + window.k20.viewer.inside.car.root.position.z);
  ok('the platform ends', edge < 42.5, `${edge}`);
  await stand(-2.4, 1);
  await page.getByRole('slider', { name: '速度', exact: true }).first().fill('40');
  const gone = await now();
  ok('back in the car before it starts', !gone.out && Math.abs(gone.at[0]) < 1.2, JSON.stringify(gone));
};

/** Lamps and sliders of the doors when the saloons are loaded after the doors were opened. */
exports.doors = async ({ page, tab, slide, ok }) => {
  const ready = (id) => page.waitForFunction((i) => window.k20.formation.car(i).saloon, id, { timeout: 60000 });
  // Door lamps of a saloon that is loaded after the doors were opened; sliders follow the buttons.
  await tab('機器');
  await page.getByRole('tabpanel', { name: '機器' }).getByRole('checkbox', { name: '中央の扉だけを開ける (締切)' }).click();
  await page.getByRole('tabpanel', { name: '機器' }).getByRole('button', { name: '海側の扉を開ける' }).click();
  for (const id of ['kuha210-5315', 'saha211-5003', 'moha210-5046', 'kumoha211-5046']) await ready(id);
  await page.waitForFunction(() => window.k20.formation.doors.moves.size === 0, null, { timeout: 60000 });
  const lamps = () => state(page, () => window.k20.formation.cars.map((c) => c.saloon.cutoutLamps.filter((l) => l.side === 'R').every((l) => l.material.emissiveIntensity > 0)));
  const lit = await lamps();
  ok('lamps of doors cut out', lit.every(Boolean), `${lit}`);
  const slider = page.getByRole('slider', { name: '海側' });
  ok('slider follows the button', await slider.inputValue() === '100');
  await slide('海側', 0);
  ok('lamps go out with the slider', (await lamps()).every((v) => !v) && await state(page, () => window.k20.formation.doors.closed('R')));
};

/** Recordings of the doors: which are played, in time with the doors, called back, through a wall, switched off. */
exports.sound = async ({ page, tab, ok }) => {
  if (!await state(page, () => window.k20.viewer.sound.available)) return ok('no recordings in this build, no switch', await page.getByText('扉の音を鳴らす').count() === 0);
  await page.mouse.click(300, 300);
  await page.waitForFunction(() => window.k20.viewer.sound.context?.state === 'running', null, { timeout: 30000 });
  await page.waitForTimeout(1500);
  const r = await state(page, async () => {
    const { viewer, formation } = window.k20;
    const { sound } = viewer;
    viewer.renderer.render = () => {};                         // drawing in software is too slow to keep time
    const now = () => performance.now() / 1000;
    const wait = (s) => new Promise((done) => { setTimeout(done, s * 1000); });
    const played = []; const moved = [];
    const real = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function start(when, from) {
      played.push({ length: this.buffer.duration, zero: now() + when - this.context.currentTime - from });
      return real.call(this, when, from);
    };
    formation.doors.listen((type) => { if (type === 'door:start') moved.push(now()); });
    const order = (act, side = 'R') => { played.length = 0; moved.length = 0; formation[act](side); viewer.invalidate(); };
    const mean = (l) => l.reduce((a, b) => a + b, 0) / l.length;
    const take = () => ({ count: played.length, length: Math.max(...played.map((p) => p.length)), lead: mean(moved) - mean(played.map((p) => p.zero)), moved: moved.length });
    const out = {};
    order('openDoors'); await wait(2.6); out.open = take();
    order('closeDoors'); await wait(0.4); order('openDoors'); await wait(0.6); out.back = { voices: sound.voices.size, moved: moved.length, open: formation.doors.widest('R') };
    order('closeDoors'); await wait(1.5); out.close = take(); out.levels = [...sound.voices.values()].map((v) => v.nodes.tone.frequency.value);
    await wait(4); out.left = sound.voices.size;
    order('openDoors', viewer.camera.position.x > 0 ? 'R' : 'L'); await wait(0.5); out.far = [...sound.voices.values()].map((v) => v.nodes.tone.frequency.value);
    formation.setDoors('both', 0); await wait(0.2); out.set = sound.voices.size;
    return out;
  });
  ok('opening is heard at every door', r.open.count === 12 && r.open.moved === 12 && Math.abs(r.open.length - 2.12) < 0.08, JSON.stringify(r.open));
  ok('recording and doors go together', Math.abs(r.open.lead - 0.105) < 0.12 && Math.abs(r.close.lead - 0.9) < 0.12, `${r.open.lead.toFixed(3)} ${r.close.lead.toFixed(3)}`);
  ok('closing is heard at every door', r.close.count === 12 && Math.abs(r.close.length - 4.525) < 0.08 && r.left === 0, JSON.stringify(r.close));
  ok('called back before the doors move', r.back.voices === 0 && r.back.moved === 0 && r.back.open === 1, JSON.stringify(r.back));
  ok('muffled on the far side of the train', r.far.length === 12 && Math.max(...r.far) < 2000, `${Math.max(...r.far)}`);
  ok('silent when the doors are set by hand', r.set === 0);
  await tab('機器');
  const box = (name) => page.getByRole('tabpanel', { name }).getByRole('checkbox', { name: '扉の音を鳴らす' });
  await box('機器').click();
  const off = await state(page, async () => { const { viewer, formation } = window.k20; formation.openDoors('R'); viewer.invalidate(); await new Promise((d) => { setTimeout(d, 300); }); return viewer.sound.voices.size; });
  await tab('車内');
  ok('switch turns it off on both tabs', off === 0 && !await box('車内').isChecked());
};

/** What the visitor does while something is still on its way, and files that do not arrive. */
exports.late = async ({ page, click, option, tab, settle, ok }) => {
  const asked = [];
  const slow = { 'saha211-5003': 1500, 'moha210-5046': 'never' };
  await page.route('**/*_interior.glb', async (route) => {
    const id = /([a-z0-9-]+)_interior/.exec(route.request().url())[1];
    asked.push(id);
    if (slow[id] === 'never') return route.abort();
    if (slow[id]) await new Promise((done) => { setTimeout(done, slow[id]); });
    return route.continue();
  });
  const mode = () => state(page, () => window.k20.viewer.mode);
  const cameraMode = () => page.getByRole('radiogroup', { name: 'カメラの動かし方' }).getByRole('radio').evaluateAll((l) => l.map((e) => e.checked).join());

  // Another view chosen while the saloon is on its way.
  await tab('車内');
  await page.getByRole('button', { name: 'サハ211-5003 中央に入る' }).click();
  await tab('視点'); await click('全景 屋根');
  await page.waitForFunction(() => window.k20.formation.car('saha211-5003').saloon, null, { timeout: 60000 });
  await settle();
  ok('a later choice of view holds', await mode() === 'orbit');

  // A file that does not come.
  await tab('車内');
  await page.getByRole('button', { name: 'モハ210-5046 中央に入る' }).click();
  await page.getByText('車内を読み込めませんでした').first().waitFor();
  ok('says that it could not be loaded', await mode() === 'orbit');
  const before = asked.length;

  // One car on show, then into another; its door to the car that is missing.
  await tab('視点');
  await page.getByRole('radio', { name: /^クハ210-5315/ }).check();
  await page.getByRole('checkbox', { name: '選択車両だけを表示' }).click();
  await tab('車内');
  await enter(page, 'サハ211-5003 中津川方');
  ok('all cars are back', await state(page, () => window.k20.formation.cars.every((c) => c.root.visible)) && !(await page.getByRole('checkbox', { name: '選択車両だけを表示', includeHidden: true }).isChecked()));
  await page.waitForTimeout(3000);
  ok('does not ask for it again and again', asked.slice(before).filter((i) => i === 'moha210-5046').length <= 1, asked.join());
  await state(page, () => { document.querySelector('.toast').hidden = true; });
  await click('中津川方を開ける');
  await page.locator('.toast').getByText('車内を読み込めませんでした').waitFor();
  ok('a door that cannot open says why', true);
  const alone = await state(page, () => {
    const { inside } = window.k20.viewer;
    const all = inside.cars;
    inside.cars = all.filter((c) => c.id !== 'moha210-5046');
    const r = [inside.neighbour(inside.car, 'front'), inside.neighbour(inside.car, 'rear')?.id];
    inside.cars = all;
    return r;
  });
  ok('no way across a gap in the train', alone[0] === null && alone[1] === 'kuha210-5315', `${alone}`);

  // Keys, and the way out by the choice of camera.
  const look = () => state(page, () => window.k20.viewer.walk.euler.toArray().slice(0, 2).map((n) => +n.toFixed(2)));
  const a = await look();
  await page.locator('canvas').focus();
  for (const key of ['ArrowRight', 'PageUp']) { await page.keyboard.down(key); await page.waitForTimeout(500); await page.keyboard.up(key); }
  const b = await look();
  ok('keys turn the head', b[1] < a[1] && b[0] > a[0], `${a} -> ${b}`);
  ok('says what the keys do', (await page.locator('canvas').getAttribute('aria-label')).includes('左右の矢印キーで向き'));
  // One long step must not carry anybody through a shut door.
  const kept = await state(page, () => { const w = window.k20.viewer.walk; w.at.set(0, 1.18, -9.3); w.euler.set(0, 0, 0); w.fast = true; w.setStick(0, -1); w.velocity.set(0, 0, -2.4); w.update(0.1); w.setStick(0, 0); w.fast = false; return w.at.z; });
  ok('a long step stops at the door', kept > -9.6, `${kept}`);
  await tab('視点');
  const inside = await cameraMode();
  await option('カメラの動かし方', '周回');
  ok('camera: neither inside, then outside', inside === 'false,false' && await mode() === 'orbit' && await cameraMode() === 'true,false', `${inside}`);

  // A blind pulled up before the saloon is there.
  await tab('車内');
  await click('クモハ211-5046 運転席の後ろの窓の幕を上げる');
  await page.waitForFunction(() => window.k20.formation.car('kumoha211-5046').saloon?.blinds.driver === 0, null, { timeout: 90000 });
  await click('クモハ211-5046 運転席の後ろの窓の幕を下げる');
  await page.waitForFunction(() => window.k20.formation.car('kumoha211-5046').saloon.blinds.driver === 1, null, { timeout: 60000 });
  await click('クモハ211-5046 運転席の後ろの窓の幕を上げる');
  await page.waitForFunction(() => window.k20.formation.car('kumoha211-5046').saloon.blinds.driver === 0, null, { timeout: 60000 });
  ok('blind drawn before and after loading', true);
};

exports.late.expected = /ERR_FAILED|VehicleLoadError: moha210-5046/;      // the file that does not come

/** A phone on its side, with the camera of the phone at the left. */
exports.tilt = async ({ page, tab, settle, shot, ok }) => {
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Emulation.setSafeAreaInsetsOverride', { insets: { left: 62, right: 62, bottom: 20 } });
  await settle();
  const edges = () => state(page, () => [...document.querySelectorAll('.ui button, .ui h1, .ui input')].filter((e) => e.offsetParent).map((e) => [e.textContent.trim() || e.ariaLabel || e.type, e.getBoundingClientRect()])
    .filter(([, r]) => r.left < 62 || r.right > innerWidth - 62).map(([t, r]) => `${t} ${Math.round(r.left)}..${Math.round(r.right)}`));
  if (await page.getByRole('button', { name: '操作パネルを開く' }).count()) await page.getByRole('button', { name: '操作パネルを開く' }).click();
  for (const n of ['視点', '車内', '機器']) {
    await tab(n); await settle();
    const over = await edges();
    ok(`tab ${n} keeps clear of the camera`, !over.length, over.slice(0, 4).join(', '));
  }
  const low = await state(page, () => [...document.querySelectorAll('.ui button')].filter((e) => e.offsetParent && e.getBoundingClientRect().height < 40).map((e) => e.textContent));
  ok('buttons fit a finger', !low.length, low.join());
  await shot('panel');
  await tab('車内');
  await enter(page, 'クハ210-5315 運転席');
  await settle();
  const seen = await state(page, () => ['.stick', '.stand', '.body'].map((q) => Boolean(document.querySelector(q).offsetParent)));
  ok('on the seat: no stick, a way to get up, panel folded', seen.join() === 'false,true,false', seen.join());
  await shot('driver');
  await page.getByRole('button', { name: '席を立つ' }).click();
  ok('gets up', await state(page, () => window.k20.viewer.walk.posture === 'stand' && Boolean(document.querySelector('.stick').offsetParent) && !document.querySelector('.stand').offsetParent));
  const over = await edges();
  ok('stick keeps clear of the edge', !over.length, over.join());
};
