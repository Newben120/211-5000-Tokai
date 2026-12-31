"""Draws the instruments, name plates and labels of the cab into assets/web/interior/cab.webp + cab.json.

    python blender/cab_art.py <font directory>

Redrawn after photographs of cabs of the same series (REFERENCES.md N6, N8). Fonts: see interior_art.py.
Needles, buttons and lamps are parts of the model (parts/cab.py).
"""
import math
from interior_art import Art, items, pack, put

INK, PLATE, DARK = (34, 34, 36), (196, 194, 184, 255), (17, 16, 16, 255)
AMBER, LED, GREEN = (214, 204, 40), (255, 52, 44), (30, 150, 110)


def polar(cx, cy, r, deg):
    return cx + r * math.cos(math.radians(deg)), cy - r * math.sin(math.radians(deg))


def face(name, a0, a1, top, major, minor, unit, numbers, mid=None, inner=1.0, extra=None, tint=(236, 238, 224)):
    """Round dial, 100 units across. a0, a1: direction of the lowest and of the highest value, degrees."""
    a = Art(100, 100, 360, (20, 20, 21, 255))
    a.oval(50, 50, 49.5, fill=tint)
    at = lambda v: a0 + (a1 - a0) * v / top
    n = round(top / minor)
    for i in range(n + 1):
        v = i * minor
        big, half = abs(v / major - round(v / major)) < 1e-6, mid and abs(v / mid - round(v / mid)) < 1e-6
        a.line([polar(50, 50, 48, at(v)), polar(50, 50, 40.5 if big else 42.5 if half else 44.5, at(v))], INK, 1.0 if big else .45)
    for v in numbers:
        a.text(*polar(50, 50, 32.5 * inner, at(v)), str(v), 'b', 8.6 if top < 500 else 7.2, INK, 'mm', width=(4.4 if v < 10 else 8.6 if v < 100 else 12.6) if top < 500 else None)
    if extra:
        extra(a, at)
    put(name, a)
    return at


def dials():
    def speed(a, at):
        a.text(50, 76, 'km/h', 'b', 12, INK, 'mm', width=26)
        a.oval(20, 74, 1.7, fill=(20, 160, 84))
        a.oval(68, 82, 6.4, line=(70, 70, 72), lw=.6); a.text(68, 80, '検査', 'b', 4, (70, 70, 72), 'mm'); a.text(68, 85, '済', 'b', 3.4, (70, 70, 72), 'mm')
    face('dial_speed', 203, -23, 140, 20, 2, 'km/h', range(0, 141, 20), mid=10, extra=speed)

    def pressure(a, at):
        P = [polar(50, 50, 45.5, at(v)) for v in range(780, 901, 5)] + [polar(50, 50, 41, at(v)) for v in range(900, 779, -5)]
        a.poly(P, (214, 74, 40))
        a.text(50, 28, '圧 力 計', 'n', 5.2, INK, 'mm'); a.text(68, 83.5, 'kPa', 'n', 5.6, INK, 'mm')
        a.text(37, 78, '赤針: 元空気', 'n', 3, (200, 40, 34), 'mm'); a.text(37, 82, '黒針: ブレーキ', 'n', 3, INK, 'mm')
        a.oval(52, 82, 7, line=(60, 60, 62), lw=.6); a.text(52, 79, '検査', 'b', 4, (70, 70, 72), 'mm'); a.text(52, 84, '済', 'b', 4, (70, 70, 72), 'mm')
    face('dial_pressure', 226, -49, 1000, 100, 20, 'kPa', range(0, 1001, 200), extra=pressure)
    face('dial_volt', 210, -45, 150, 50, 5, 'V', (0, 50, 100, 150), mid=10,
         extra=lambda a, at: (a.text(50, 80, 'V', 'b', 12, INK, 'mm'), a.oval(28, 82, 1.8, fill=(20, 160, 84)), a.text(62, 86, '直流', 'n', 4, INK, 'mm')))


def digit(a, x, y, h, s, col):
    """Seven segments; x, y = middle."""
    w, t = h * .52, h * .13
    seg = {'a': (0, -h / 2, w, t), 'g': (0, 0, w, t), 'd': (0, h / 2, w, t), 'f': (-w / 2, -h / 4, t, h / 2), 'b': (w / 2, -h / 4, t, h / 2), 'e': (-w / 2, h / 4, t, h / 2), 'c': (w / 2, h / 4, t, h / 2)}
    on = {'1': 'bc', '2': 'abged', '3': 'abgcd', '4': 'fgbc', '8': 'abcdefg'}[s]
    for k in on:
        dx, dy, sw, sh = seg[k]
        a.rect(x + dx - sw / 2, y + dy - sh / 2, sw, sh, col)


ROWS = [21 + 13.4 * i for i in range(8)]                         # the eight boxes of the left column, 8 at the top


def monitor():
    """Door display: a box per car, and the word for open doors."""
    w, h = 100, 164
    a = Art(w, h, 330, DARK)
    a.rect(0, 0, w, h, (17, 16, 16), 0)
    dim = (62, 22, 20)
    for y in ROWS:
        a.rect(11, y - 6.2, 22, 12.4, None, 1.6, AMBER, 1.0)
        digit(a, 17.5, y, 8, '8', (38, 20, 19)); digit(a, 26, y, 8, '8', dim); a.rect(35.6, y - 4.2, 3, 8.4, dim)
    for i in range(4):
        y = 122 + 11.5 * i
        a.rect(42, y - 5.4, 22, 10.8, None, 1.6, AMBER, 1.0)
        digit(a, 48.5, y, 7, '8', dim); digit(a, 57, y, 7, '8', dim); a.rect(66.6, y - 3.8, 2.6, 7.6, dim)
    a.rect(71, 13, 23, 28, None, 1.6, (120, 30, 26), 1.0)
    a.rect(71, 43, 23, 41, None, 1.6, AMBER, 1.0); a.rect(71, 86.5, 23, 20, None, 1.6, AMBER, 1.0)
    put('monitor', a)
    for n in '1234':                                              # one box, lit: doors of this car are open
        a = Art(30, 13, 100, DARK)
        a.rect(.6, .3, 22, 12.4, None, 1.6, AMBER, 1.0); digit(a, 15.6, 6.5, 8, n, LED); a.rect(25.2, 2.3, 3.2, 8.4, (255, 96, 84))
        put('monitor_' + n, a)
    a = Art(25, 30, 84, DARK)
    a.rect(1, 1, 23, 28, None, 1.6, LED, 1.0); a.text(7, 7, '戸', 'b', 7.2, LED, 'mm'); a.text(18, 7, '開', 'b', 7.2, LED, 'mm')
    put('monitor_open', a)


def panels():
    a = Art(200, 12, 620, (24, 21, 21, 255))                    # strip of warnings above the dials, unlit
    for i, s in enumerate(('P電源', 'パターン\n接近', 'ブレーキ\n動作', 'ブレーキ\n開放', 'ATS-P', '故障', 'EB')):
        L = s.split('\n')
        for j, t in enumerate(L):
            a.text(14 + 27 * i, 6 + (j - (len(L) - 1) / 2) * 4.6, t, 'b', 6 if len(L) == 1 else 4.2, (78, 68, 66), 'mm')
    put('warnings', a)
    a = Art(100, 100, 300, DARK)                                 # brake steps
    a.rect(4, 5, 92, 90, None, 5, AMBER, 1.1); a.rect(34, 1, 32, 9, DARK); a.text(50, 5.4, 'ブレーキ', 'b', 6.6, AMBER, 'mm')
    a.rect(14, 16, 26, 11.5, None, 1.2, AMBER, 1.0); a.rect(61, 16, 26, 11.5, None, 1.2, (84, 30, 28), 1.0)
    for i in range(7):
        x, y = 16 + 11.6 * i, 83 - 5.5 * i
        a.rect(x - 4.6, y - 3, 9.2, 5.6, (116, 62, 28)); a.text(x, y + 6.8, str(i + 1), 'b', 6.4, (222, 134, 40), 'mm')
    a.line([(16, 69), (42, 56)], GREEN, .8); a.line([(58, 47), (86, 34)], GREEN, .8)
    put('brake_steps', a)


def plate(name, s, w, h, px, size, bg=PLATE, col=INK, font='b', width=None, screws=True, line=None):
    a = Art(w, h, px, bg)
    if line:
        a.rect(0, 0, w, h, None, 0, line, 1)
    L = s.split('\n')
    if screws and max(len(t) for t in L) * size > w - h * .62:
        width = w - h * .62
    for j, t in enumerate(L):
        a.text(w / 2, h / 2 + (j - (len(L) - 1) / 2) * size * 1.2, t, font, size, col, 'mm', width=width)
    if screws:
        for x in (h * .16, w - h * .16):
            a.oval(x, h / 2, h * .10, fill=(120, 118, 112), line=(70, 70, 70), lw=h * .025)
    put(name, a)


def labels():
    P = plate
    P('pl_eb', 'ＥＢ\nリセット', 42, 11, 130, 4.6, screws=False)
    P('pl_reset', 'リセット', 42, 9, 120, 5)
    P('pl_ats', 'ＡＴＳ', 44, 11, 130, 6.4)
    P('pl_panta_down', 'パンタ下', 46, 13, 130, 6.8, bg=(226, 226, 222, 255))
    P('pl_panta_up', 'パンタ上げ', 34, 20, 110, 6.2)
    P('pl_hold', '警報持続', 34, 19, 110, 6.6, bg=(120, 118, 110, 255))
    P('pl_call', '連 絡 用', 34, 19, 110, 6.6, bg=(120, 118, 110, 255))
    P('pl_driver', '運転士側', 38, 18, 130, 7.6)
    P('pl_guard', '車掌側', 38, 18, 130, 8.2)
    P('pl_te', 'ＴＥ取付車', 42, 9, 140, 6.6, bg=(222, 222, 216, 255), screws=False)
    P('pl_flare', '車両用信号炎管使用停止', 74, 11.5, 260, 6.2, bg=(226, 200, 22, 255), screws=False)
    P('pl_confirm', 'ブザー確認', 44, 9.5, 220, 8.2, bg=(226, 226, 176, 255), font='S', width=36, screws=False)       # label tape in Mincho type (N6-20)
    P('pl_stop', '停車駅接近報知装置取付車', 100, 12, 420, 7.8, bg=(228, 218, 176, 255), font='S', width=94, screws=False)
    a = Art(140, 11, 360, PLATE)
    for x, t, b in ((20, '入', '切'), (54, '明', '暗'), (88, '明', '暗'), (122, '入', '切')):
        a.text(x, 2.6, t, 'b', 3.6, INK, 'mm'); a.line([(x, 4.6), (x, 7.2)], INK, .4); a.text(x, 9, b, 'b', 3.6, INK, 'mm')
    put('pl_switch_top', a)
    a = Art(150, 11, 400, (214, 213, 206, 255))
    for x, t in ((22, '前　灯'), (58, '前灯減光'), (94, '表示灯減光'), (130, '乗務員室灯')):
        a.text(x, 5.5, t, 'b', 5, INK, 'mm')
    put('pl_switch_low', a)
    a = Art(24, 92, 80, (172, 171, 165, 255))                    # reverser
    for y, t in ((14, '前'), (46, '切'), (78, '後')):
        a.text(12, y, t, 'n', 13, (50, 50, 52), 'mm')
    put('pl_reverser', a)
    a = Art(20, 10, 60, (30, 30, 30, 255)); a.text(10, 5, '切', 'b', 8, (232, 230, 220), 'mm'); put('pl_notch', a)
    a = Art(200, 22, 640, (178, 178, 172, 255))                 # skirt of the brake valve, unrolled over 200 degrees
    for i, t in enumerate(('抜取', '運転', '', '2', '', '4', '', '6', '', '非常')):
        x = 190 - 20 * i
        a.oval(x, 18.5, 1.1, fill=INK)
        if t:
            a.text(x, 8.5, t, 'n' if len(t) > 1 else 'b', 8 if len(t) > 1 else 12, INK, 'mm')
    put('brake_scale', a)
    for name, s, bg in (('bt_up', '上', (206, 196, 158, 255)), ('bt_down', '下', (196, 24, 34, 255))):
        a = Art(20, 20, 90, bg); a.text(10, 10, s, 'l', 12, INK if name == 'bt_up' else (244, 226, 226), 'mm'); put(name, a)
    a = Art(20, 20, 100, (206, 24, 44, 255)); a.text(5.7, 10, '緊', 'b', 6, (244, 236, 236), 'mm'); a.text(14.3, 10, '急', 'b', 6, (244, 236, 236), 'mm'); put('bt_emergency', a)
    a = Art(60, 192, 200, (232, 229, 212, 255))                 # sheet on the timetable box
    a.rect(0, 0, 60, 192, None, 0, (206, 52, 34), 5)
    for i, t in enumerate(('Ａ', 'Ｔ', 'Ｓ', '入', '確', '認')):
        a.text(30, 24 + 29 * i, t, 'b', 25, (200, 48, 32), 'mm')
    put('ats_on', a)
    a = Art(70, 20, 210, (232, 230, 220, 255)); a.text(35, 6, '避難はしご搭載箇所', 'n', 6.6, INK, 'mm'); a.text(35, 14.4, "Ｔｃ'車イススペース", 'n', 6.6, INK, 'mm'); put('ladder_note', a)
    a = Art(210, 108, 480, (90, 94, 101, 255))                    # protection radio
    w = (226, 228, 230)
    a.rect(6, 12, 30, 62, None, 0, (62, 65, 70), .8); a.oval(20, 32, 10, fill=(20, 76, 190)); a.oval(13, 14, 2.4, fill=(40, 150, 226))
    a.text(47, 40, '試験', 'b', 7, w, 'mm'); a.text(100, 40, '音量', 'b', 7, w, 'mm')
    for i in range(5):
        for j in range(4):
            a.oval(63 + 6 * i, 38 + 6 * j, 2, fill=(14, 16, 20))
    a.rect(38, 60, 38, 24, (232, 230, 216)); [a.line([(38, 60 + 6 * k), (76, 60 + 6 * k)], (90, 90, 90), .4) for k in range(1, 4)]; [a.line([(x, 60), (x, 78)], (90, 90, 90), .4) for x in (47, 57, 66)]
    for k in range(3):
        a.rect(40, 62.4 + 6 * k, 5, 1.6, (120, 120, 120)); a.rect(49, 62.4 + 6 * k, 6, 1.6, (120, 120, 120)); a.rect(59, 62.4 + 6 * k, 5, 1.6, (120, 120, 120))
    a.rect(82, 70, 16, 14, (224, 222, 210)); a.text(90, 77, '無線局', 'n', 4, INK, 'mm')
    a.rect(121, 8, 66, 66, (196, 24, 32)); a.text(154, 14, '発報', 'b', 7, w, 'mm')
    a.text(164, 98, '故障', 'b', 6.4, w, 'mm'); a.text(184, 98, '電源', 'b', 6.4, w, 'mm')
    put('radio_face', a)
    a = Art(40, 64, 140, (46, 50, 56, 255))                      # keys of the radio handset
    a.rect(4, 4, 14, 9, (214, 208, 190), 2); a.text(11, 8.6, 'F', 'b', 5, INK, 'mm'); a.rect(24, 1, 11, 16, (196, 192, 178), 2); a.rect(26, 3, 7, 9, (150, 148, 138), 1)
    for j in range(5):
        for i in range(3):
            a.rect(6 + 10 * i, 21 + 8 * j, 8, 5.6, (226, 190, 40) if j == 4 else (214, 208, 190), 1.8)
            a.text(10 + 10 * i, 23.8 + 8 * j, '123456789*0#保PF'[3 * j + i], 'b', 4.2, INK, 'mm')
    put('keypad', a)
    a = Art(24, 20, 90, (214, 212, 204, 255)); a.text(12, 10, 'JR', 'b', 11, (40, 42, 46), 'mm'); put('jr_mark', a)
    a = Art(50, 18, 150, (92, 90, 84, 255)); a.text(25, 5, 'ＡＴＳ電源未投入報知装置', 'n', 3.8, (24, 24, 24), 'mm'); a.text(25, 11.5, 'C-RLB32-G', 'b', 5.6, (24, 24, 24), 'mm'); put('ats_box_plate', a)
    P('ats_box_note', 'コンデンサ取付済み', 50, 6, 140, 4.4, bg=(236, 236, 240, 255), screws=False)
    for name, wash in (('icon_driver', True), ('icon_guard', False)):       # wiper knobs
        a = Art(20, 20, 90, (18, 18, 19, 255)); w = (232, 232, 230)
        L = [polar(10, 21, 14, t) for t in range(55, 126, 7)] + [polar(10, 21, 6.4, t) for t in range(125, 54, -7)]
        a.line(L + L[:1], w, .9); a.line([polar(10, 21, 6, 108), polar(10, 21, 12.4, 108)], w, .9)
        if wash:
            for x in (6, 10, 14):
                a.line([(x, 6), (x + .1, 4)], w, .9)
        put(name, a)
    # conductor's side
    a = Art(110, 300, 260, (190, 186, 172, 255))
    a.text(55, 14, '車掌スイッチ', 'b', 12, INK, 'mm')
    a.rect(14, 28, 82, 118, (212, 40, 36), 4); a.rect(20, 34, 70, 106, (238, 236, 226), 2)
    a.text(78, 52, '開', 'k', 18, (206, 30, 32), 'mm'); a.text(78, 122, '閉', 'k', 18, INK, 'mm')
    a.text(30, 168, '再開閉', 'b', 10, INK, 'mm'); a.text(80, 168, '連 絡', 'b', 10, INK, 'mm')
    a.rect(12, 226, 86, 60, (236, 234, 224), 2, (150, 40, 34), 1.4)
    for i, t in enumerate(('扉の開閉は', 'ホームの安全を', '確認してから')):
        a.text(55, 239 + 16 * i, t, 'n', 11, INK, 'mm')
    put('conductor_switch', a)
    a = Art(60, 24, 160, (236, 234, 226, 255)); a.rect(0, 0, 60, 24, None, 0, (206, 30, 32), 1.6); a.text(30, 12, '車 掌 弁', 'k', 12, (206, 30, 32), 'mm'); put('guard_valve', a)
    a = Art(110, 26, 280, (30, 31, 34, 255))                     # setting unit under the window on the assistant's side
    for i, (t, s) in enumerate((('列車番号', '----'), ('種別', '--'), ('行先', '--'))):
        x = (8, 56, 84)[i]
        a.text(x, 6, t, 'n', 4.6, (200, 200, 196), 'lm'); a.rect(x, 10, (40, 20, 20)[i], 11, (12, 12, 12)); a.text(x + (20, 10, 10)[i], 15.5, s, 'b', 8, (190, 60, 40), 'mm')
    put('setting_unit', a)
    P('pl_heater', '乗務員室暖房', 60, 14, 150, 7); P('pl_wiper', 'ワイパー', 44, 13, 110, 7.4)
    a = Art(120, 40, 300, (214, 210, 196, 255))
    a.text(60, 10, '扉を閉める時は', 'n', 9.4, INK, 'mm'); a.text(60, 26, '確実に施錠すること', 'n', 9.4, INK, 'mm'); put('door_note', a)


if __name__ == '__main__':
    items.clear()
    dials(); monitor(); panels(); labels()
    pack('cab', 2048, 1024, (60, 62, 66, 0))
