"""Draws the interior layout sheets (SVG) from data/interior.json and data/dimensions.json.
usage: python scripts/draw_interior.py <output directory>
Plans are seen from above, elevations from the aisle. Nakatsugawa end (+z) is always on the right,
so the elevation of the sea side is mirrored (seen through the car from outside)."""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
I = json.load(open(f'{ROOT}/data/interior.json', encoding='utf-8'))
D = json.load(open(f'{ROOT}/data/dimensions.json', encoding='utf-8'))
F = json.load(open(f'{ROOT}/data/formation.json', encoding='utf-8'))
S, SIDE = I['section'], D['side']
DOORS = SIDE['doorCentres']
FONT = "font-family='IPAPGothic, Noto Sans CJK JP, sans-serif'"
RED, PRI, FLOOR, BAND, WALL, LINE = '#b8566a', '#e08a3c', '#d9d6c3', '#c98672', '#f4f0e4', '#333'
val = lambda d: d['value']


class Sheet:
    def __init__(self, w, h):
        self.w, self.h, self.o = w, h, []

    def rect(self, x, y, w, h, fill='none', stroke=LINE, sw=1.2, r=0, dash='', op=1):
        self.o.append(f"<rect x='{min(x, x + w):.1f}' y='{min(y, y + h):.1f}' width='{abs(w):.1f}' height='{abs(h):.1f}' rx='{r}' fill='{fill}' "
                      f"stroke='{stroke}' stroke-width='{sw}' stroke-dasharray='{dash}' opacity='{op}'/>")

    def line(self, x1, y1, x2, y2, stroke=LINE, sw=1.2, dash=''):
        self.o.append(f"<line x1='{x1:.1f}' y1='{y1:.1f}' x2='{x2:.1f}' y2='{y2:.1f}' stroke='{stroke}' stroke-width='{sw}' stroke-dasharray='{dash}'/>")

    def poly(self, pts, fill='none', stroke=LINE, sw=1.2):
        self.o.append(f"<polygon points='{' '.join(f'{x:.1f},{y:.1f}' for x, y in pts)}' fill='{fill}' stroke='{stroke}' stroke-width='{sw}'/>")

    def dot(self, x, y, r, fill='#fff', stroke=LINE, sw=1.2):
        self.o.append(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{r}' fill='{fill}' stroke='{stroke}' stroke-width='{sw}'/>")

    def text(self, x, y, t, size=20, anchor='middle', fill='#111', bold=False):
        halo = "paint-order='stroke' stroke='#fff' stroke-width='4' stroke-linejoin='round'"
        self.o.append(f"<text x='{x:.1f}' y='{y:.1f}' font-size='{size}' text-anchor='{anchor}' fill='{fill}' {halo} "
                      f"font-weight='{'bold' if bold else 'normal'}' {FONT}>{t}</text>")

    def save(self, path):
        with open(path, 'w', encoding='utf-8') as f:
            f.write(f"<svg xmlns='http://www.w3.org/2000/svg' width='{self.w}' height='{self.h}' viewBox='0 0 {self.w} {self.h}'>"
                    f"<rect width='100%' height='100%' fill='#fff'/>{''.join(self.o)}</svg>")


def windows(car, side):
    """(centre z, width, y0, y1) of the side windows as cut in the body."""
    s, l, out = SIDE['smallWindow'], SIDE['largeWindow'], []
    for d in DOORS:
        for q in (-1, 1):
            z = d + q * s['offsetFromDoor']
            out.append((z, s['width'], s['yBottom'], s['yTop']))
            end = abs(z) > max(DOORS)
            if end and car['cab'] and (q > 0) == (car['cab'] == 'front'):
                continue
            if end and side == 'mountain' and any(i['id'] == 'toilet' for i in car['items']) and q > 0:
                continue
            out.append((d + q * (l['offsetFromDoorAtEnd'] if end else l['offsetFromDoor']), l['width'], l['yBottom'], l['yTop']))
    return out


def straps(car, side):
    """z of the straps in one row, with their bar height and colour."""
    r, lo, hi, out = I['strapRule'], val(S['strapBar']['lowY']), val(S['strapBar']['highY']), []
    row = lambda a, b, n, y, c: out.extend((a + (b - a) * (i + .5) / n, y, c) for i in range(n))
    for d in DOORS:
        row(d - .66, d + .66, val(r['overDoor']), hi, '#888')
    for a in (-6.5, 0):
        row(a + .74, a + 6.5 - .74, val(r['betweenDoors']), lo, '#888')
    for q in (-1, 1):
        cab = car['cab'] and (q > 0) == (car['cab'] == 'front')
        toilet = q > 0 and side == 'mountain' and any(i['id'] == 'toilet' for i in car['items'])
        n = val(r['cabEnd']) if cab else val(r['toiletEnd']) if toilet else val(r['carEnd'])
        a, b = sorted((q * 7.28, q * (8.22 if cab or toilet else 9.45)))
        row(a, b, n, lo, PRI if q < 0 else '#888')
    return out


def colour(seat):
    return PRI if seat['moquette'] == 'priority' else RED


def plan(sh, car, ox, oy, k, big, detail=True):
    X, Y = (lambda z: ox + z * k), (lambda x: oy - x * k)
    a, b = car['interior']['z']
    w, ends = val(S['wallInnerHalf']), 9.75
    sh.rect(X(-ends), Y(1.475), 2 * ends * k, 2.95 * k, WALL, LINE, 2.2, 6)
    sh.rect(X(a), Y(w), (b - a) * k, 2 * w * k, FLOOR, 'none')
    band = val(S['floorBandHalf'])
    sh.rect(X(a), Y(band), (b - a) * k, 2 * band * k, BAND, 'none')
    for d in DOORS:
        for s in (1, -1):
            sh.rect(X(d - .63), Y(s * w), 1.26 * k, s * (w - val(I['doorway']['matInnerHalf'])) * k, '#f2d13a', 'none')
            sh.rect(X(d - .65), Y(s * 1.475), 1.3 * k, s * .055 * k, '#fff', '#1769aa', 2)
            sh.line(X(d), Y(s * 1.475), X(d), Y(s * 1.42), '#1769aa', 2)
    for st in car['seats']:
        s = 1 if st['side'] == 'mountain' else -1
        z0, z1 = st['z']
        if st['kind'] == 'cross':
            x0, x1 = st['x']
            sh.rect(X(z0), Y(x1), (z1 - z0) * k, (x1 - x0) * k, colour(st), LINE, 1.5, 4)
            sh.line(X(z0), Y((x0 + x1) / 2), X(z1), Y((x0 + x1) / 2))
            sh.line(X(z1 - .13), Y(x0), X(z1 - .13), Y(x1))
            sh.text(X((z0 + z1) / 2 - .06), Y((x0 + x1) / 2) + big * .36, f"{st['seats']}人", big, bold=True)
            continue
        f = val(S['seat']['frontHalf'])
        sh.rect(X(z0), Y(s * w), (z1 - z0) * k, s * (w - f) * k, colour(st), LINE, 1.5, 4)
        sh.line(X(z0), Y(s * (w - .12)), X(z1), Y(s * (w - .12)), LINE, .8)
        p, n = (z1 - z0) / st['seats'], 0
        cuts = [sum(st['groups'][:i]) for i in range(1, len(st['groups']))]
        for i in range(1, st['seats']):
            g = st['seats'] - i in cuts
            sh.line(X(z0 + i * p), Y(s * w), X(z0 + i * p), Y(s * f), LINE, 2 if g else .7)
        sh.text(X((z0 + z1) / 2), Y(s * (w + f) / 2) + big * .36, f"{st['seats']}人", big, bold=True)
        for z in (z0, z1):                                                 # partitions stand at the doors and before the cross seat
            if min(abs(abs(z - d) - .82) for d in DOORS) < .02 or (st['seats'] in (3, 8) and z in (8.645, -4.36)):
                sh.line(X(z), Y(s * w), X(z), Y(s * val(S['partition']['aisleHalf'])), '#1a1a1a', 4)
                sh.dot(X(z), Y(s * val(S['partition']['poleHalf'])), 4, '#cfd8dc')
    for it in car['items']:
        s = 1 if it['side'] == 'mountain' else -1
        z0, z1 = it['z']
        if it['id'] == 'wheelchair':
            sh.rect(X(z0), Y(w), (z1 - z0) * k, (w - .75) * k, '#cfe6f7', '#1769aa', 1.5, 0, '5 4')
            sh.text(X((z0 + z1) / 2), Y(.98), '車椅子', big * .82, fill='#0b4a7a')
            continue
        x0, x1 = it['x']
        sh.rect(X(z0), Y(x1), (z1 - z0) * k, (x1 - x0) * k, {'toilet': '#e3e8ea', 'heater': '#cfcabb'}.get(it['id'], '#9aa3a7'), LINE, 1.8)
        if it['id'] == 'toilet':
            sh.text(X((z0 + z1) / 2), Y(.86), '便所', big, bold=True)
            sh.line(X(it['door'][0]), Y(x0), X(it['door'][1]), Y(x0), '#1769aa', 5)
    for e in car['endWalls']:
        q = 1 if e['end'] == 'front' else -1
        h = val(I['endWall']['doorHalf'])
        sh.line(X(e['z']), Y(w), X(e['z']), Y(-w), LINE, 4)
        sh.line(X(e['z']), Y(h), X(e['z']), Y(-h), '#1769aa', 6)
        ext = 'mountain' if q < 0 else 'sea' if '消火器' in e['sea'] else None
        if ext:
            sh.dot(X(e['z'] - q * .07), Y((1 if ext == 'mountain' else -1) * .61), 5, '#d32020')
    if car['cab']:
        q, c, cw = (1 if car['cab'] == 'front' else -1), car['cabRoom'], I['cabWall']
        dx = [q * v for v in val(cw['doorX'])]
        sx = 1 if c['driverSide'] == 'mountain' else -1                  # driver's side of the car
        zc = q * 8.25
        sh.rect(X(min(zc, q * 9.7)), Y(w), 1.45 * k, 2 * w * k, '#ddd5bf', 'none')
        sh.line(X(zc), Y(w), X(zc), Y(-w), LINE, 4)
        d0, d1 = (-sx * v for v in val(cw['doorX']))
        sh.line(X(zc), Y(d0), X(zc), Y(d1), '#1769aa', 6)
        for part, col in (('desk', '#39404a'), ('assistDesk', '#767d86')):
            s = 1 if c[part]['side'] == 'mountain' else -1
            z0, z1 = c[part]['z']
            x0, x1 = c[part]['x']
            sh.rect(X(z0), Y(s * x1), (z1 - z0) * k, s * (x1 - x0) * k, col, LINE, 1.2, 3)
        z0, z1 = c['driverSeat']['z']
        x0, x1 = c['driverSeat']['x']
        sh.rect(X(z0), Y(sx * x1), (z1 - z0) * k, sx * (x1 - x0) * k, '#4a5a78', LINE, 1.2, 5)
        for s in (1, -1):
            z = c['crewDoors']['centre']
            sh.rect(X(z - .34), Y(s * 1.475), .68 * k, s * .055 * k, '#fff', '#1769aa', 2)
        sh.line(X(q * 9.72), Y(.353), X(q * 9.72), Y(-.353), '#1769aa', 6)
        sh.text(X(q * 8.95), Y(0) + big * .36, '乗務員室', big * .82)


def ceiling(sh, car, ox, oy, k, big):
    X, Y = (lambda z: ox + z * k), (lambda x: oy - x * k)
    a, b = car['interior']['z']
    c, w = car['ceiling'], val(S['wallInnerHalf'])
    sh.rect(X(a), Y(w), (b - a) * k, 2 * w * k, '#fbfaf4', LINE, 2)
    for z0, z1 in c['grilles']:
        g = val(S['grille']['half'])
        sh.rect(X(z0 + .06), Y(g), (z1 - z0 - .12) * k, 2 * g * k, '#b9b3a2', LINE, 1)
        for i in range(1, 4):
            y = Y(g - 2 * g * i / 4)
            sh.line(X(z0 + .06), y, X(z1 - .06), y, '#6d6759', .7)
    toilet = any(i['id'] == 'toilet' for i in car['items'])
    for s in (1, -1):
        r = 'mountain' if s > 0 else 'sea'
        lim = 8.25 if toilet and s > 0 else b
        sh.line(X(a), Y(s * val(S['slotHalf'])[1]), X(lim), Y(s * val(S['slotHalf'])[1]), '#111', 2.5)
        for z in c['lamps']:
            if not (toilet and s > 0 and z > 7):
                sh.rect(X(z - .6), Y(s * val(S['lamp']['half']) + .035), 1.2 * k, .07 * k, '#fff4a8', '#8a7a10', 1.2)
        for l in c['shortLamps']:
            if l['side'] in ('both', r):
                sh.rect(X(l['z'][0]), Y(s * val(S['lamp']['half']) + .035), (l['z'][1] - l['z'][0]) * k, .07 * k, '#fff4a8', '#8a7a10', 1.2)
        h = val(S['strapBar']['half'])
        for z, y, col in straps(car, r):
            sh.dot(X(z), Y(s * h) , 3.6, col if col == PRI else '#fff', '#444', 1)
    h = val(S['strapBar']['half'])
    bars = sorted({round(z, 3) for z0 in (-6.5, 0) for z in (z0 + v for v in val(S['strapBar']['crossBarFromDoor']))} | {-7.35, 7.35})
    for z in bars:
        sh.line(X(z), Y(h), X(z), Y(-h), '#5a7480', 2.6)
        for s in (1, -1):
            sh.dot(X(z), Y(s * val(I['strapRule']['crossBarHalf'])), 3.6, '#fff', '#444', 1)
    for z in c['ads']:
        sh.line(X(z), Y(val(S['ad']['half'])), X(z), Y(-val(S['ad']['half'])), '#c2187a', 4)
    if toilet:
        sh.rect(X(8.25), Y(w), (9.5 - 8.25) * k, (w - .5) * k, '#e3e8ea', LINE, 1.5)


def elevation(sh, car, side, ox, oy, k, big):
    X, Y = (lambda z: ox + z * k), (lambda y: oy - (y - 1.18) * k)
    a, b = car['interior']['z']
    top = 3.49
    toilet = side == 'mountain' and any(i['id'] == 'toilet' for i in car['items'])
    sh.rect(X(a), Y(top), (b - a) * k, (top - 1.18) * k, WALL, LINE, 2)
    for z, w, y0, y1 in windows(car, side):
        if a < z < b:
            sh.rect(X(z - w / 2), Y(y1), w * k, (y1 - y0) * k, '#d3e6ef', LINE, 1.4, 5)
    for d in DOORS:
        sh.rect(X(d - .65), Y(2.99), 1.3 * k, (2.99 - 1.18) * k, '#f8f6ee', '#1769aa', 2)
        for q in (-1, 1):
            sh.rect(X(d + q * .325 - .21), Y(2.88), .42 * k, .86 * k, '#d3e6ef', LINE, 1.4, 5)
        sh.line(X(d), Y(2.99), X(d), Y(1.18), '#1769aa', 2)
        sh.rect(X(d - .55), Y(3.28), 1.1 * k, .24 * k, '#e6e2d2', LINE, 1)
        if d:
            sh.rect(X(d - .30), Y(3.36), .12 * k, .05 * k, '#ff7a2a', LINE, 1)
        for q in (-1, 1):
            r = val(I['doorway']['pillarRailY'])
            sh.line(X(d + q * .70), Y(r[0]), X(d + q * .70), Y(r[1]), '#7d8c94', 3)
    rk = val(S['rack']['frontY'])
    spans = [(st['z'][0], st['z'][1]) for st in car['seats'] if st['side'] == side and st['kind'] == 'long']
    for z0, z1 in spans:
        sh.rect(X(z0), Y(rk + .09), (z1 - z0) * k, .09 * k, '#c3ccd0', '#5a6a72', 1)
    for st in car['seats']:
        if st['side'] != side:
            continue
        z0, z1 = st['z']
        cy, by = val(S['seat']['cushionY']), val(S['seat']['backTopY'])
        if st['kind'] == 'cross':
            sh.poly([(X(z0), Y(1.18)), (X(z1), Y(1.18)), (X(z1), Y(by)), (X(z1 - .14), Y(by)), (X(z1 - .2), Y(cy)), (X(z0 - .08), Y(cy)), (X(z0 - .08), Y(1.46)), (X(z0), Y(1.46))], colour(st))
            continue
        sh.rect(X(z0), Y(by), (z1 - z0) * k, (by - 1.47) * k, colour(st), LINE, 1.4, 4)
        sh.rect(X(z0), Y(1.47), (z1 - z0) * k, (1.47 - 1.18) * k, '#a9adab', LINE, 1)
        sh.line(X(z0), Y(cy), X(z1), Y(cy))
        cuts = [sum(st['groups'][:i]) for i in range(1, len(st['groups']))]
        for i in range(1, st['seats']):
            z = z0 + i * (z1 - z0) / st['seats']
            sh.line(X(z), Y(by), X(z), Y(cy), LINE, 2.2 if st['seats'] - i in cuts else .8)
        for z in (z0, z1):
            if min(abs(abs(z - d) - .82) for d in DOORS) < .02 or (st['seats'] in (3, 8) and z in (8.645, -4.36)):
                sh.rect(X(z) - 2.5, Y(val(S['partition']['topY'])), 5, (val(S['partition']['topY']) - 1.18) * k, '#f8f6ee', LINE, 1.4)
                sh.line(X(z), Y(val(S['partition']['topY'])), X(z), Y(rk), '#5a6a72', 3)
    for it in car['items']:
        if it['side'] != side or it['id'] == 'wheelchair':
            continue
        z0, z1 = it['z']
        y1 = it.get('yTop', top)
        sh.rect(X(z0), Y(y1), (z1 - z0) * k, (y1 - 1.18) * k, '#e3e8ea' if it['id'] == 'toilet' else '#cfcabb', LINE, 1.6)
        if it['id'] == 'toilet':
            sh.rect(X(it['door'][0]), Y(3.05), (it['door'][1] - it['door'][0]) * k, (3.05 - 1.18) * k, '#f8f6ee', '#1769aa', 2)
            sh.text(X(8.58), Y(2.45), '便', big)
            sh.text(X(8.58), Y(2.12), '所', big)
        if it['id'] == 'heater':
            sh.line(X(z0), Y(1.84), X(z1), Y(1.84), '#5a6a72', 3)
    for z, y, col in straps(car, side):
        sh.line(X(z), Y(y), X(z), Y(y - .13), '#666', 1.6)
        sh.dot(X(z), Y(y - .21), .075 * k, 'none', col if col == PRI else '#8d8a80', 2.4)
    lo, hi = val(S['strapBar']['lowY']), val(S['strapBar']['highY'])
    lim = 8.25 if toilet else b
    pts = [(a, lo)] + [p for d in DOORS for p in ((d - .85, lo), (d - .80, hi), (d + .80, hi), (d + .85, lo))] + [(lim, lo)]
    for (z0, y0), (z1, y1) in zip(pts, pts[1:]):
        sh.line(X(z0), Y(y0), X(z1), Y(y1), '#5a7480', 3)
    for z in car['ceiling']['ads']:
        sh.rect(X(z) - 2, Y(3.42), 4, .36 * k, '#c2187a', 'none')


def legend(sh, x, y, size, items, step):
    for i, (col, t) in enumerate(items):
        sh.rect(x + i * step, y - size * .8, size * 1.3, size, col, LINE, 1, 2)
        sh.text(x + i * step + size * 1.65, y, t, size, 'start')


def main(out):
    os.makedirs(out, exist_ok=True)
    cars = [(c, I['cars'][c['id']]) for c in F['cars']]
    k = 74
    sh = Sheet(1560, 1580)
    sh.text(40, 52, 'K20編成 座席と設備の配置 (上から見た図)', 34, 'start', bold=True)
    sh.text(40, 92, '← 名古屋方　　　　図の上 = 山側、図の下 = 海側　　　　中津川方 →', 24, 'start')
    for n, (f, c) in enumerate(cars):
        y = 270 + n * 320
        sh.text(40, y - 128, f"{f['index']}号車　{f['number']}　座席 {c['seatTotal']}", 28, 'start', bold=True)
        plan(sh, c, 780, y, k, 23)
    y = 1450
    legend(sh, 40, y, 22, [(RED, '普通の座席'), (PRI, '優先席'), ('#f2d13a', '滑り止め'), ('#cfe6f7', '車椅子スペース')], 260)
    sh.line(1090, y - 8, 1125, y - 8, '#1769aa', 6)
    sh.text(1135, y, '扉', 22, 'start')
    sh.dot(1200, y - 8, 6, '#d32020')
    sh.text(1215, y, '消火器', 22, 'start')
    sh.text(40, y + 50, '太い区切り線は座席の布の継ぎ目 (4+3+4人など)。乗務員室の中は、おおよその位置です。', 22, 'start')
    sh.save(f'{out}/layout_plan.svg')
    for f, c in cars:
        k = 88
        sh = Sheet(1840, 1560)
        sh.text(40, 52, f"{f['index']}号車　{f['number']}", 36, 'start', bold=True)
        sh.text(1800, 52, '← 名古屋方　　中津川方 →', 26, 'end')
        for y, t in ((120, '天井 (下から見上げたものを、平面図と同じ向きで描画)'), (460, '平面 (上が山側、下が海側)'), (815, '山側の壁 (通路から見た図)'), (1125, '海側の壁 (山側と左右をそろえるため、車外から透かした向き)')):
            sh.text(40, y, t, 24, 'start', bold=True)
        ceiling(sh, c, 920, 265, k, 24)
        plan(sh, c, 920, 620, k, 26)
        elevation(sh, c, 'mountain', 920, 1045, k, 24)
        elevation(sh, c, 'sea', 920, 1355, k, 24)
        y = 1432
        sh.rect(40, y - 14, 60, 10, '#fff4a8', '#8a7a10'); sh.text(112, y, '蛍光灯', 22, 'start')
        sh.rect(230, y - 18, 60, 18, '#b9b3a2'); sh.text(302, y, '通風グリル (範囲は推定)', 22, 'start')
        sh.line(610, y - 8, 670, y - 8, '#c2187a', 5); sh.text(682, y, '中吊り広告', 22, 'start')
        sh.line(850, y - 8, 910, y - 8, '#5a7480', 4); sh.text(922, y, 'つり革の棒', 22, 'start')
        sh.dot(1090, y - 8, 6, '#fff', '#444'); sh.text(1106, y, 'つり革', 22, 'start')
        sh.rect(1210, y - 16, 20, 14, '#ff7a2a'); sh.text(1240, y, '締切灯 (両端の扉だけ)', 22, 'start')
        sh.text(40, y + 45, '寸法は実車写真から計算した値です (±3cm 前後、天井は ±8cm 前後)。', 22, 'start')
        sh.save(f"{out}/layout_car{f['index']}.svg")
    print('ok', out)


if __name__ == '__main__':
    main(sys.argv[1])
