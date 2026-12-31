"""Railway map in the frames at the car ends: assets/web/interior/map.webp.

    python blender/railway_map.py <font directory>

Redrawn from the edition of October 2025 that the user supplied (REFERENCES.md, P2). The arrangement is that of the map seen in N4-05 and N14-05.
Coordinates are in units of 1/2000 of the width of the sheet. Nothing of the original picture is stored here.
"""
import math, os, sys
from PIL import Image, ImageDraw, ImageFont
from interior_art import F, OUT
import lettering

W, H = 2000, 1414
SIZE = (2048, 1448)
K = 3                                                           # pixels per unit while drawing
INK, BOX, NOTE = (35, 31, 32), (45, 41, 42), (70, 70, 72)
CA, CB, CC, CD, CE, CF, CG, CI, CJ = (245, 124, 32), (78, 122, 70), (118, 60, 150), (112, 163, 215), (143, 91, 56), (50, 114, 152), (156, 24, 19), (201, 186, 66), (27, 183, 143)
OLD, JR, BLUE, AREA, EDGE = (88, 89, 91), (130, 131, 134), (0, 79, 163), (209, 233, 240), (0, 163, 196)
STEP = 25.17

im = Image.new('RGBA', (W * K, H * K), (255, 255, 255, 255))
d = ImageDraw.Draw(im)
s_ = lambda pts: [v * K for p in pts for v in p]


def text(x, y, s, size, f='b', fill=INK, anchor='lm', squeeze=None):
    ft = F(f, size * K)
    if not squeeze:
        d.text((x * K, y * K), s, fill, ft, anchor)
        return
    w = ft.getlength(s)
    t = Image.new('L', (math.ceil(w) + 4, round(size * K * 1.5)), 0)
    ImageDraw.Draw(t).text((2, t.height / 2), s, 255, ft, 'lm')
    t = t.resize((max(1, round(t.width * squeeze)), t.height), Image.LANCZOS)
    im.paste(Image.new('RGBA', t.size, fill + (255,)), (round(x * K - {'l': 0, 'm': t.width / 2, 'r': t.width}[anchor[0]]), round(y * K - t.height / 2)), t)


LATIN = .92                                                     # Latin letters of the Gothic are wider than those on the sheet


def latin(x, y, s, size=9.2, fill=INK, anchor='lm', q=LATIN):
    text(x, y, s, size, 'n', fill, anchor, q)


def turned(x, y, s, size=9.2, fill=INK, longest=999):
    """Latin letters running downwards from y, centred on x."""
    ft = F('n', size * K)
    t = Image.new('L', (math.ceil(ft.getlength(s)) + 4, round(size * K * 1.5)), 0)
    ImageDraw.Draw(t).text((2, t.height / 2), s, 255, ft, 'lm')
    n = min(t.width * LATIN, longest * K)
    t = t.resize((round(n), t.height), Image.LANCZOS).rotate(-90, expand=True)
    im.paste(Image.new('RGBA', t.size, fill + (255,)), (round(x * K - t.width / 2), round(y * K)), t)


def down(x, y, s, size=13, fill=INK, step=1.0):
    for i, c in enumerate(s):
        text(x, y + (i + .5) * size * step, c, size, 'b', fill, 'mm')


def rounded(P, r):
    out, n = [], len(P)
    for i in range(n):
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        u, v = (math.dist(a, b), math.dist(b, c))
        k = min(r, u / 2, v / 2)
        p, q = [b[j] + (a[j] - b[j]) * k / u for j in (0, 1)], [b[j] + (c[j] - b[j]) * k / v for j in (0, 1)]
        out += [[(1 - t) ** 2 * p[j] + 2 * t * (1 - t) * b[j] + t * t * q[j] for j in (0, 1)] for t in (m / 8 for m in range(9))]
    return out


def line(P, c, w=15.5, cap=False, r=0):
    if r:
        P = [P[0], *[q for a, b, e in zip(P, P[1:], P[2:]) for q in rounded([a, b, e], r)[9:18]], P[-1]]
    d.line(s_(P), c, round(w * K), 'curve')
    for x, y in ((P[0], P[-1]) if cap else ()):
        d.ellipse(s_([(x - w / 2, y - w / 2), (x + w / 2, y + w / 2)]), c)


def dots(P):
    """Dotted leader to another railway."""
    for a, b in zip(P, P[1:]):
        n = max(1, round(math.dist(a, b) / 5.2))
        for i in range(n):
            q = [[a[j] + (b[j] - a[j]) * (i + t) / n for j in (0, 1)] for t in (.1, .68)]
            d.line(s_(q), NOTE, round(1.5 * K))


def dot(x, y, r=4.1):
    d.ellipse(s_([(x - r, y - r), (x + r, y + r)]), (255, 255, 255))


def ring(x, y):
    d.ellipse(s_([(x - 8, y - 8), (x + 8, y + 8)]), JR); dot(x, y)


def box(x0, y0, x1, y1):
    d.rectangle(s_([(x0, y0), (x1, y1)]), BOX)


WHITE = (255, 255, 255)


def number(x, y, line_, n, wide=False, bg=True):
    """Station number: one line of 25 x 14 beside upright lines, two lines on level ones."""
    if wide:
        if bg:
            box(x - 12.4, y - 7.1, x + 12.4, y + 7.1)
        text(x, y, f'{line_}{n:02d}', 10.3, 'b', WHITE, 'mm', .92)
    else:
        if bg:
            box(x - 7.2, y - 11.2, x + 7.2, y + 11.2)
        text(x, y - 5.2, line_, 10, 'b', WHITE, 'mm', .95); text(x, y + 5.2, f'{n:02d}', 10, 'b', WHITE, 'mm', .95)


SHORT = {'Minami-Yokkaichi': 61, 'Higashi-Tagonoura': 57, 'Nagashinojō': 60, 'Mikawa-Ichinomiya': 74, 'Higashi-Shimmachi': 77}


def under(x, y, ja, en, up=False):
    """Upright names hanging from a level line. up: they end at y."""
    n = 13 * len(ja)
    if up:
        down(x + 4.6, y - n, ja)
        ft = F('n', 9.2 * K)
        turned(x - 7.0, y - ft.getlength(en) * LATIN / K - 2, en)
    else:
        down(x + 4.6, y, ja); turned(x - 7.0, y, en, longest=SHORT.get(en, 80))


def side(x, y, ja, en, right=False):
    """Names on two lines beside an upright or slanting line."""
    a = 'rm' if right else 'lm'
    text(x, y - 4.4, ja, 12.6, 'b', INK, a); latin(x, y + 6.9, en, 9.4, INK, a)


def row(names, x, y, code=None, first=0, by=1, step=STEP, marked=None):
    """Stations along a level line from x rightwards (step < 0: leftwards)."""
    for i, q in enumerate(names):
        xx, n = x + step * i, first + by * i
        if not q:
            continue
        ja, en = q
        if code and (marked is None or n in marked):
            number(xx, y, code, n)
        else:
            dot(xx, y)
        under(xx, y + 14.5, ja, en)


def col(names, x, y, dx=13, code=None, first=0, by=-1, step=STEP, right=False):
    for i, q in enumerate(names):
        if q:
            yy, n = y + step * i, first + by * i
            number(x, yy, code, n, True) if code else dot(x, yy)
            side(x + (-dx if right else dx), yy, *q, right)


def slant(names, a, b, dx=5, dy=11):
    for i, (ja, en) in enumerate(names):
        t = i / (len(names) - 1)
        x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        dot(x, y); side(x + dx, y + dy + 4.4, ja, en)


def badge(x, y, code, c, ja, en):
    d.rectangle(s_([(x, y), (x + 42, y + 42)]), c)
    text(x + 21, y + 21, code, 27, 'b', WHITE, 'mm', .95)
    text(x + 45, y + 14, ja, 19, 'b'); latin(x + 45, y + 32, en, 14)


def other(x, y, ja, en, *lead):
    text(x, y - 4, ja, 9.4, 'n'); latin(x, y + 4.8, en, 7.2, q=.9)
    if lead:
        dots(lead)


P = lambda s: [tuple(q.split('/')) if q != '-' else None for q in s.split()]


def draw():
    # ---- area of the IC card
    A = rounded([(367, 135), (461, 135), (461, 77), (556, 77), (556, 135), (672, 135), (712, 92), (911, 92), (911, 170), (938, 198), (1130, 198), (1260, 310), (1260, 440), (883, 815), (883, 958), (1215, 958), (1215, 1075),
                 (883, 1075), (927, 1130), (1374, 1130), (1374, 988), (1455, 988), (1583, 871), (1722, 871), (1826, 975), (1826, 1147), (1794, 1178), (1755, 1178), (1755, 1277), (1700, 1277), (1700, 1178), (1642, 1178), (1642, 1277),
                 (727, 1277), (668, 1219), (668, 607), (580, 607), (580, 747), (469, 747), (469, 397), (303, 397), (303, 382), (174, 382), (174, 299), (667, 299), (667, 240), (641, 212), (483, 212), (467, 226), (367, 226)], 9)
    B = rounded([(1813, 296), (1877, 296), (1877, 738), (1824, 738), (1824, 632), (1764, 632), (1764, 379), (1813, 330)], 8)
    for q in (A, B):
        d.polygon(s_(q), AREA); d.line(s_(q + q[:2]), EDGE, round(1.7 * K), 'curve')
    d.rectangle(s_([(32, 32), (1968, 1386)]), None, INK, round(1.7 * K))
    # ---- other lines of the JR group
    for q in ([(94, 155), (388, 155)], [(94, 319), (190, 319)], [(190, 106), (190, 150)], [(290, 106), (290, 150)], [(388, 106), (388, 150)], [(94, 1272), (149, 1272)], [(1600, 117), (1648, 117)], [(1752, 70), (1752, 115)],
              [(1752, 116), (1794, 116), (1814, 143)], [(1737, 256), (1762, 281), (1796, 281)], [(1835, 290), (1860, 313), (1893, 313)], [(1612, 1203), (1915, 1203)], [(1612, 1300), (1612, 1339)], [(1785, 1300), (1785, 1339)],
              [(1851, 1300), (1851, 1339)], [(1915, 1300), (1915, 1339)]):
        line(q, JR, 5.4, True)
    line([(971, 380), (971, 449), (796, 625), (796, 697), (771, 722), (740, 722)], (105, 128, 142), 3)
    # ---- Shinkansen
    S = [(92, 237), (610, 237), (635, 262), (635, 1240), (685, 1290.5), (1922, 1290.5)]
    line(S, BLUE, 7.6, True)
    for a, b, k in ((S[0], S[1], -1), (S[2], S[3], 1), (S[4], S[5], -1)):
        L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        n = int(L / 28.3)
        for i in range(n):
            q = [((i + .5) * L / n + v, w) for v, w in ((-8, 0), (-4.4, 2.5), (8, 2.5), (4.4, 0), (8, -2.5), (-4.4, -2.5))]
            d.polygon(s_([(a[0] + u[0] * v - u[1] * w, a[1] + u[1] * v + u[0] * w) for v, w in q]), WHITE)
    # ---- lines
    line([(544, 93), (544, 155)], CA, 15.5, True)
    line([(388, 155), (628, 155), (695, 222), (695, 1178), (720, 1203), (1612, 1203)], CA)
    line([(691, 155), (691, 142), (716, 117), (1600, 117)], CG)
    line([(895, 195), (1047, 317), (1047, 350)], CI)
    line([(770, 317), (770, 369), (1244, 369), (1370, 243), (1626, 243), (1752, 116)], CF, r=6)
    line([(716, 975), (1218, 975), (1370, 824)], CD, cap=True); line([(1372, 824), (970, 824), (1122, 672), (1528, 672), (1680, 521), (1272, 521), (1422, 369), (1674, 369), (1762, 281)], CD, cap=True)
    line([(192, 317), (650, 317)], CJ)
    line([(672, 521), (520, 521), (494, 547), (494, 723)], CE, cap=True)
    line([(192, 370), (192, 849), (293, 950), (293, 1228), (249, 1272), (149, 1272)], OLD, cap=True)
    line([(192, 546), (118, 546), (92, 572), (92, 925)], OLD, cap=True); line([(192, 597), (300, 597), (326, 623), (326, 799)], OLD, cap=True)
    line([(1399, 1190), (1399, 923), (1549, 774), (1609, 774), (1735, 647), (1835, 647), (1860, 622), (1860, 313)], CC)
    line([(1524, 1190), (1524, 976), (1550, 950), (1702, 950), (1727, 975), (1727, 1200)], CB)
    # ---- connections
    other(215, 106, '地下鉄', 'Subway', (198, 143), (198, 122), (211, 108)); other(312, 86, '近鉄線', 'Kintetsu Line'); other(312, 106, '地下鉄', 'Subway', (296, 143), (296, 122), (309, 109))
    other(583, 96, '養老鉄道', 'Yōrō Tetsudō Line'); other(583, 116, '樽見鉄道', 'Tarumi Tetsudō Line', (556, 141), (571, 125), (580, 125))
    other(318, 261, '近江鉄道', 'Ōmi Tetsudō Line', (379, 252), (379, 260), (372, 268)); other(397, 261, '養老鉄道', 'Yōrō Tetsudō Line'); other(397, 281, '近鉄線', 'Kintetsu Line', (447, 306), (447, 292), (435, 280))
    other(586, 218, '名鉄線', 'Meitetsu Line', (652, 199), (638, 199), (621, 220)); other(522, 261, '名鉄線', 'Meitetsu Line', (584, 255), (563, 255), (554, 264)); other(508, 281, '名鉄線', 'Meitetsu Line', (493, 306), (493, 294), (507, 281))
    other(571, 273, '近鉄線', 'Kintetsu Line'); other(571, 287, '地下鉄', 'Subway', (594, 306), (594, 294), (608, 280))
    other(783, 292, '近鉄線', 'Kintetsu Line'); other(828, 292, '地下鉄', 'Subway'); other(783, 312, '名鉄線', 'Meitetsu Line'); other(828, 312, 'あおなみ線', 'Aonami Line'); dots([(750, 304), (768, 285), (831, 285)])
    other(796, 344, '地下鉄', 'Subway', (789, 358), (789, 344), (804, 331)); other(834, 344, '地下鉄', 'Subway', (827, 358), (827, 344), (841, 331))
    other(899, 292, '城北線', 'Jōhoku Line', (750, 267), (872, 267), (896, 290), (896, 357)); other(840, 202, '名鉄線', 'Meitetsu Line', (845, 160), (845, 180), (859, 193)); other(913, 76, '長良川鉄道', 'Nagaragawa Tetsudō Line', (896, 104), (896, 90), (910, 78))
    other(871, 248, '名鉄線', 'Meitetsu Line', (932, 238), (917, 238), (902, 252)); other(782, 456, '名鉄線', 'Meitetsu Line', (752, 383), (778, 408), (778, 458)); other(782, 477, '地下鉄', 'Subway')
    other(844, 456, '名鉄線', 'Meitetsu Line', (846, 418), (846, 446), (833, 459)); other(844, 477, '地下鉄', 'Subway'); other(1118, 456, '明知鉄道', 'Akechi Tetsudō Line', (1171, 407), (1171, 448), (1160, 459))
    other(800, 646, '愛知環状鉄道', 'Aichi Loop Line'); other(781, 547, '名鉄線', 'Meitetsu Line', (738, 572), (758, 572), (778, 551)); other(781, 825, '名鉄線', 'Meitetsu Line', (738, 849), (758, 849), (778, 829)); other(887, 923, '名鉄線', 'Meitetsu Line', (871, 961), (871, 943), (885, 928))
    other(557, 1001, '名鉄線', 'Meitetsu Line', (616, 989), (616, 1000), (606, 1010)); other(557, 1021, '豊橋鉄道', 'Toyohashi Tetsudō Line')
    other(802, 1154, '天竜浜名湖鉄道', 'Tenryū-Hamanako Tetsudō Line', (752, 1028), (775, 1028), (921, 1173), (921, 1190)); other(987, 1154, '大井川鐵道', 'Oigawa Tetsudō Line', (971, 1191), (971, 1171), (984, 1158))
    other(1430, 1175, '岳南電車', 'Gakunan Electric Train', (1424, 1191), (1424, 1180), (1429, 1176)); other(1467, 1329, '伊豆箱根鉄道', 'Izu-Hakone Tetsudō Line', (1553, 1306), (1553, 1338))
    other(1675, 1320, '小田急線', 'Odakyū Line', (1670, 1306), (1670, 1316)); other(1675, 1340, '箱根登山鉄道', 'Hakone-Tozan Tetsudō Line'); other(1675, 1360, '大雄山線', 'Daiyūzan Line')
    other(1860, 1053, '小田急線', 'Odakyū Line', (1772, 1080), (1832, 1080), (1857, 1055)); other(1795, 1319, '地下鉄', 'Subway', (1791, 1306), (1791, 1316)); other(1795, 1339, '相鉄線', 'Sōtetsu Line'); other(1795, 1360, '東急線', 'Tōkyū Line')
    other(1860, 1329, '京急線', 'Keikyū Line', (1857, 1306), (1857, 1326)); other(1925, 1329, '地下鉄', 'Subway', (1920, 1306), (1920, 1326))
    other(272, 424, '伊勢鉄道', 'Ise Tetsudō Line', (222, 445), (243, 445), (293, 395), (293, 366)); other(121, 455, '近鉄線', 'Kintetsu Line', (184, 445), (166, 445), (154, 457)); other(291, 522, '近鉄線', 'Kintetsu Line', (260, 546), (276, 546), (290, 532))
    other(415, 689, '近鉄線', 'Kintetsu Line', (378, 698), (399, 698), (412, 689)); other(342, 827, '近鉄線', 'Kintetsu Line', (326, 809), (326, 816), (339, 829))
    # ---- interchange stations in black
    for x0, x1, x, y, y1, ja, en in ((180, 205, 192, 144, 251, '新大阪', 'Shin-Ōsaka'), (278, 303, 290, 144, 251, '京都', 'Kyōto'), (376, 401, 388, 168, 251, '米原', 'Maibara'), (532, 557, 544, 142, 206, '大垣', 'Ōgaki'), (180, 205, 192, 304, 379, '亀山', 'Kameyama'),
                                     (884, 909, 896, 103, 183, '美濃太田', 'Mino-Ōta'), (1035, 1060, 1047, 356, 435, '多治見', 'Tajimi'), (732, 758, 745, 1190, 1304, '浜松', 'Hamamatsu'), (908, 934, 921, 1190, 1304, '掛川', 'Kakegawa'),
                                     (1159, 1185, 1172, 1190, 1304, '静岡', 'Shizuoka'), (1386, 1412, 1399, 1190, 1257, '富士', 'Fuji'), (1386, 1412, 1399, 1280, 1330, '新富士', 'Shin-Fuji'), (1511, 1537, 1524, 1190, 1267, '沼津', 'Numazu'),
                                     (1541, 1567, 1553, 1190, 1304, '三島', 'Mishima'), (1600, 1626, 1612, 1190, 1304, '熱海', 'Atami'), (1658, 1684, 1670, 1190, 1304, '小田原', 'Odawara'), (1773, 1799, 1785, 1190, 1304, '新横浜', 'Shin-Yokohama'),
                                     (1838, 1864, 1851, 1190, 1304, '品川', 'Shinagawa'), (1902, 1928, 1915, 1190, 1304, '東京', 'Tōkyō')):
        box(x0, y, x1, y1)
        plain = not {'米原': 1, '大垣': 1, '亀山': 1, '美濃太田': 1, '多治見': 1, '浜松': 1, '掛川': 1, '静岡': 1, '富士': 1, '沼津': 1, '三島': 1, '熱海': 1}.get(ja)
        t = {'米原': 176, '大垣': 170, '亀山': 332, '美濃太田': 131, '多治見': 384, '新富士': 1284, '新大阪': 176, '京都': 176}.get(ja, 1219)
        down(x + 5, t, ja, 12.2, WHITE); turned(x - 6.8, t, en, 9, WHITE, y1 - t - 1.5)
    box(376, 144, 401, 166)
    for x, y, c, n in ((388, 155, 'CA', 83), (544, 155, 'CA', 77), (192, 317, 'CJ', 17), (896, 117, 'CG', 7), (1047, 369, 'CF', 12)):
        number(x, y, c, n, bg=False)
    box(612, 142, 682, 167); text(626, 155, 'CA74', 10.3, 'b', WHITE, 'mm', .92); text(660, 150, '岐阜', 12.6, 'b', WHITE, 'mm'); latin(660, 161, 'Gifu', 9.2, WHITE, 'mm'); number(691, 155, 'CG', 0)
    box(584, 242, 659, 268); text(621, 250, '岐阜羽島', 12.6, 'b', WHITE, 'mm'); latin(621, 261.5, 'Gifu-Hashima', 9.4, WHITE, 'mm')
    box(628, 304, 681, 330); text(654.5, 317, '名古屋', 16.8, 'b', WHITE, 'mm'); number(620, 317, 'CJ', 0); box(682, 304, 763, 330); text(695, 317, 'CA68', 10.3, 'b', WHITE, 'mm', .92); latin(735, 317, 'Nagoya', 14, WHITE, 'mm'); number(770, 317, 'CF', 0)
    for y, n, ja, en in ((369, 66, '金山', 'Kanayama'), (521, 60, '大府', 'Ōbu')):
        box(682, y - 13, 762, y + 13); text(695, y, f'CA{n}', 10.3, 'b', WHITE, 'mm', .92); text(709, y - 4.6, ja, 12.6, 'b', WHITE); latin(709, y + 6.8, en, 9.4, WHITE)
    number(770, 369, 'CF', 1); number(672, 521, 'CE', 0)
    for y, n, ja, en in ((647, 55, '三河安城', 'Mikawa-Anjō'), (975, 42, '豊橋', 'Toyohashi')):
        box(602, y - 13, 681, y + 13); box(682, y - 13, 708, y + 13); text(695, y, f'CA{n}', 10.3, 'b', WHITE, 'mm', .92); text(673, y - 4.6, ja, 12.6, 'b', WHITE, 'rm'); latin(673, y + 6.8, en, 9.4, WHITE, 'rm')
    number(716, 975, 'CD', 0)
    for y, ja, en in ((546, '松阪', 'Matsusaka'), (597, '多気', 'Taki')):
        box(180, y - 13, 258, y + 13); dot(192, y); text(206, y - 4.6, ja, 12.6, 'b', WHITE); latin(206, y + 6.8, en, 9.4, WHITE)
    # ---- Tokaido line
    row(P('醒ケ井/Samegai 近江長岡/Ōmi-Nagaoka 柏原/Kashiwabara 関ケ原/Sekigahara 垂井/Tarui - 穂積/Hozumi 西岐阜/Nishi-Gifu'), 418.3, 155, 'CA', 82, -1)
    for y, q in ((93, ('美濃赤坂', 'Mino-Akasaka')), (118, ('荒尾', 'Arao'))):
        dot(544, y); side(530, y, *q, True)
    for x, y, n, ja, en in ((645, 180.5, 73, '木曽川', 'Kisogawa'), (664, 199, 72, '尾張一宮', 'Owari-Ichinomiya'), (683, 218, 71, '稲沢', 'Inazawa'), (695, 239, 70, '清洲', 'Kiyosu'), (695, 260, 69, '枇杷島', 'Biwajima')):
        number(x, y, 'CA', n, True); text(x + 15, y, ja, 12.6); latin(x + 18 + 12.6 * len(ja), y + 1, en, 9.4)
    col(P('尾頭橋/Otōbashi'), 695, 343.5, 14, 'CA', 67)
    col(P('熱田/Atsuta 笠寺/Kasadera 大高/Ōdaka 南大高/Minami-Ōdaka 共和/Kyōwa - 逢妻/Aizuma 刈谷/Kariya 野田新町/Noda-Shimmachi 東刈谷/Higashi-Kariya - 安城/Anjō 西岡崎/Nishi-Okazaki 岡崎/Okazaki 相見/Aimi 幸田/Kōda 三ケ根/Sangane 三河塩津/Mikawa-Shiotsu '
          '蒲郡/Gamagōri 三河三谷/Mikawa-Miya 三河大塚/Mikawa-Ōtsuka 愛知御津/Aichi-Mito 西小坂井/Nishi-Kozakai - 二川/Futagawa 新所原/Shinjohara 鷲津/Washizu 新居町/Araimachi 弁天島/Bentenjima 舞阪/Maisaka 高塚/Takatsuka'), 695, 394.5, 14, 'CA', 65)
    row(P('天竜川/Tenryūgawa 豊田町/Toyodachō 磐田/Iwata 御厨/Mikuriya 袋井/Fukuroi 愛野/Aino - 菊川/Kikugawa 金谷/Kanaya 島田/Shimada 六合/Rokugō 藤枝/Fujieda 西焼津/Nishi-Yaizu 焼津/Yaizu 用宗/Mochimune 安倍川/Abekawa - 東静岡/Higashi-Shizuoka 草薙/Kusanagi 清水/Shimizu 興津/Okitsu '
          '由比/Yui 蒲原/Kanbara 新蒲原/Shin-Kanbara 富士川/Fujikawa - 吉原/Yoshiwara 東田子の浦/Higashi-Tagonoura 原/Hara 片浜/Katahama'), 770.2, 1203, 'CA', 33, -1, 25.15)
    row(P('函南/Kannami'), 1582.5, 1203, 'CA', 1)
    for x, n in ((745, 34), (921, 27), (1172, 17), (1399, 8), (1524, 3), (1553, 2), (1612, 0)):
        number(x, 1203, 'CA', n, bg=False)
    # ---- lines to the north
    row(P('長森/Nagamori 那加/Naka 蘇原/Sohara 各務ケ原/Kagamigahara 鵜沼/Unuma 坂祝/Sakahogi - 古井/Kobi 中川辺/Naka-Kawabe 下麻生/Shimo-Asō 上麻生/Kami-Asō 白川口/Shirakawaguchi 下油井/Shimo-Yui 飛騨金山/Hida-Kanayama 焼石/Yakeishi 下呂/Gero 禅昌寺/Zenshōji 飛騨萩原/Hida-Hagiwara 上呂/Jōro '
          '飛騨宮田/Hida-Miyada 飛騨小坂/Hida-Osaka 渚/Nagisa 久々野/Kuguno 飛騨一ノ宮/Hida-Ichinomiya 高山/Takayama 上枝/Hozue 飛騨国府/Hida-Kokufu 飛騨古川/Hida-Furukawa 杉崎/Sugisaki 飛騨細江/Hida-Hosoe 角川/Tsunogawa 坂上/Sakakami 打保/Utsubo 杉原/Sugihara'), 745.3, 117, 'CG', 1, 1, 25.13, {1, 2, 3, 4, 5, 6, 16, 25, 28})
    ring(1600, 117); under(1600, 131.5, '猪谷', 'Inotani')
    number(895, 195, 'CI', 0); number(1047, 345, 'CI', 7)
    for i, (ja, en) in enumerate(P('美濃川合/Mino-Kawai 可児/Kani 下切/Shimogiri 姫/Hime 根本/Nemoto 小泉/Koizumi')):
        x, y = 919 + 23.55 * i, 215 + 19.8 * i
        number(x, y, 'CI', i + 1); text(x + 13, y - 4, ja, 12.6); latin(x + 17 + 12.6 * len(ja), y - 3, en, 9.4)
    row(P('鶴舞/Tsurumai 千種/Chikusa 大曽根/Ōzone 新守山/Shin-Moriyama 勝川/Kachigawa 春日井/Kasugai 神領/Jinryō 高蔵寺/Kōzōji 定光寺/Jōkōji 古虎渓/Kokokei - 土岐市/Tokishi 瑞浪/Mizunami 釜戸/Kamado 武並/Takenami 恵那/Ena 美乃坂本/Mino-Sakamoto 中津川/Nakatsugawa'), 795.4, 369, 'CF', 2)
    for x, y, ja, en in ((1270, 347, '落合川', 'Ochiaigawa'), (1292, 325, '坂下', 'Sakashita'), (1314, 303, '田立', 'Tadachi'), (1358, 258, '十二兼', 'Jūnikane')):
        dot(x, y); side(x + 5, y + 15.5, ja, en)
    number(1327, 281, 'CF', 23, True); side(1341, 296, '南木曽', 'Nagiso')
    row(P('野尻/Nojiri 大桑/Ōkuwa 須原/Suhara 倉本/Kuramoto 上松/Agematsu 木曽福島/Kiso-Fukushima 原野/Harano 宮ノ越/Miyanokoshi 藪原/Yabuhara'), 1421, 243, 'CF', 25, 1, STEP, {29, 30})
    slant(P('奈良井/Narai 木曽平沢/Kiso-Hirasawa 贄川/Niekawa 日出塩/Hideshio 洗馬/Seba'), (1640.5, 227.5), (1729.5, 138.5)); ring(1752, 116); side(1757, 131, '塩尻', 'Shiojiri')
    # ---- Iida line
    row(P('船町/Funamachi 下地/Shimoji 小坂井/Kozakai 牛久保/Ushikubo 豊川/Toyokawa 三河一宮/Mikawa-Ichinomiya 長山/Nagayama 江島/Ejima 東上/Tōjō 野田城/Nodajō 新城/Shinshiro 東新町/Higashi-Shimmachi 茶臼山/Chausuyama 三河東郷/Mikawa-Tōgō 大海/Ōmi 鳥居/Torii 長篠城/Nagashinojō 本長篠/Hon-Nagashino'), 770.2, 975, 'CD', 1, 1, STEP, {1, 2, 3, 4, 5})
    slant(P('三河大野/Mikawa-Ōno 湯谷温泉/Yuya-Onsen 三河槇原/Mikawa-Makihara 柿平/Kakidaira 三河川合/Mikawa-Kawai 池場/Ikeba 東栄/Tōei'), (1231, 965), (1365, 832))
    row(P('大嵐/Ōzore 水窪/Misakubo 向市場/Mukaichiba 城西/Shironishi 相月/Aizuki 佐久間/Sakuma 中部天竜/Chūbu-Tenryū 下川合/Shimo-Kawai 早瀬/Hayase 浦川/Urakawa 上市場/Kamiichiba 出馬/Izumma'), 1021.5, 824)
    slant(P('小和田/Kowada 中井侍/Nakaisamurai 伊那小沢/Ina-Kozawa 鶯巣/Ugusu 平岡/Hiraoka'), (1006, 788), (1096, 698.5))
    row(P('為栗/Shiteguri 温田/Nukuta 田本/Tamoto 門島/Kadoshima 唐笠/Karakasa 金野/Kinno 千代/Chiyo 天竜峡/Tenryūkyō 川路/Kawaji 時又/Tokimata 駄科/Dashina 毛賀/Kega 伊那八幡/Ina-Yawata 下山村/Shimoyamamura 鼎/Kanae'), 1147.5, 672)
    slant(P('切石/Kiriishi 飯田/Iida 桜町/Sakuramachi 伊那上郷/Ina-Kamisato 元善光寺/Moto-Zenkōji 下市田/Shimo-Ichida 市田/Ichida'), (1533, 662), (1668, 530))
    row(P('小町屋/Komachiya 伊那福岡/Ina-Fukuoka 田切/Tagiri 飯島/Iijima 伊那本郷/Ina-Hongō 七久保/Nanakubo 高遠原/Takatōbara 伊那田島/Ina-Tajima 上片桐/Kami-Katagiri 伊那大島/Ina-Ōshima 山吹/Yamabuki 下平/Shimodaira'), 1323.5, 521)
    slant(P('駒ケ根/Komagane 大田切/Ōtagiri 宮田/Miyada 赤木/Akagi 沢渡/Sawando'), (1313, 482.5), (1405.5, 390))
    row(P('下島/Shimojima 伊那市/Inashi 伊那北/Inakita 田畑/Tabata 北殿/Kitatono 木ノ下/Kinoshita 伊那松島/Ina-Matsushima 沢/Sawa'), 1474, 369)
    slant(P('羽場/Haba 伊那新町/Ina-Shimmachi 宮木/Miyaki'), (1696, 348), (1740.5, 303.5)); ring(1762, 281); side(1768, 296, '辰野', 'Tatsuno')
    # ---- lines to the west
    row(P('井田川/Idagawa 加佐登/Kasado 河曲/Kawano 河原田/Kawarada 南四日市/Minami-Yokkaichi 四日市/Yokkaichi 富田浜/Tomidahama 富田/Tomida 朝日/Asahi 桑名/Kuwana 長島/Nagashima 弥富/Yatomi 永和/Eiwa 蟹江/Kanie 春田/Haruta 八田/Hatta'), 217.2, 317, 'CJ', 16, -1, 25.13)
    row(P('石浜/Ishihama 緒川/Ogawa 尾張森岡/Owari-Morioka'), 544, 521, 'CE', 3, -1); col(P('東浦/Higashiura 亀崎/Kamezaki 乙川/Okkawa 半田/Handa 東成岩/Higashi-Narawa 武豊/Taketoyo'), 494, 597, 14, 'CE', 4, 1)
    col(P('下庄/Shimonoshō 一身田/Ishinden 津/Tsu 阿漕/Akogi 高茶屋/Takachaya 六軒/Rokken - 徳和/Tokuwa - 相可/Ōka 佐奈/Sana 栃原/Tochihara 川添/Kawazoe 三瀬谷/Misedani 滝原/Takihara 阿曽/Aso 伊勢柏崎/Ise-Kashiwazaki 大内山/Ōuchiyama 梅ケ谷/Umegadani'), 192, 395, 14)
    for x, y, ja, en in ((217, 874, '紀伊長島', 'Kii-Nagashima'), (242.5, 900, '三野瀬', 'Minose'), (267.5, 925, '船津', 'Funatsu'), (272, 1250, '神志山', 'Kōshiyama')):
        dot(x, y); side(x + (4 if y < 1000 else 5), y - (4.5 if y < 1000 else -14), ja, en) if y > 1000 else side(x + 14, y, ja, en)
    col(P('相賀/Aiga 尾鷲/Owase 大曽根浦/Ōsoneura 九鬼/Kuki 三木里/Mikisato 賀田/Kata 二木島/Nigishima 新鹿/Atashika 波田須/Hadasu 大泊/Ōdomari 熊野市/Kumanoshi 有井/Arii'), 293, 950, 14)
    row(P('鵜殿/Udono 紀伊井田/Kii-Ida 阿田和/Atawa 紀伊市木/Kii-Ichigi'), 174, 1272); ring(149, 1272); under(149, 1286.5, '新宮', 'Shingū')
    row(P('権現前/Gongemmae 上ノ庄/Kaminoshō'), 142.5, 546); row(P('外城田/Tokida 田丸/Tamaru'), 267.5, 597)
    col(P('伊勢八太/Ise-Hata 一志/Ichishi 井関/Isegi 伊勢大井/Ise-Ōi 伊勢川口/Ise-Kawaguchi 関ノ宮/Sekinomiya 家城/Ieki 伊勢竹原/Ise-Takehara 伊勢鎌倉/Ise-Kamakura 伊勢八知/Ise-Yachi 比津/Hitsu 伊勢奥津/Ise-Okitsu'), 92, 647, 14)
    col(P('宮川/Miyagawa 山田上口/Yamada-Kamiguchi 伊勢市/Iseshi 五十鈴ケ丘/Isuzugaoka 二見浦/Futaminoura 松下/Matsushita 鳥羽/Toba'), 326, 647, 14)
    # ---- Minobu and Gotemba lines
    number(1399, 1181, 'CC', 0, True)
    col(P('西富士宮/Nishi-Fujinomiya 富士宮/Fujinomiya 源道寺/Gendōji 富士根/Fujine 入山瀬/Iriyamase 竪堀/Tatebori 柚木/Yunoki'), 1399, 1001, 14, 'CC', 7); col(P('芝川/Shibakawa 沼久保/Numakubo'), 1399, 947, 14)
    slant(P('稲子/Inako 十島/Tōshima 井出/Ide 寄畑/Yorihata 内船/Utsubuna'), (1421, 902), (1509, 814), 5, 10)
    row(P('甲斐大島/Kai-Ōshima 身延/Minobu 塩之沢/Shionosawa'), 1559, 774); slant(P('波高島/Hadakajima 下部温泉/Shimobe-Onsen 甲斐常葉/Kai-Tokiwa 市ノ瀬/Ichinose 久那土/Kunado'), (1632, 751), (1726, 656.5), 5, 9)
    row(P('甲斐岩間/Kai-Iwama 落居/Ochii 鰍沢口/Kajikazawaguchi'), 1784, 647)
    col(P('金手/Kanente 善光寺/Zenkōji 南甲府/Minami-Kōfu 甲斐住吉/Kai-Sumiyoshi 国母/Kokubo 常永/Jōei 小井川/Koikawa 東花輪/Higashi-Hanawa 甲斐上野/Kai-Ueno 芦川/Ashigawa 市川本町/Ichikawahommachi 市川大門/Ichikawadaimon'), 1860, 338, 12, right=True); ring(1860, 313); side(1847, 313, '甲府', 'Kōfu', True)
    number(1524, 1181, 'CB', 18, True); col(P('岩波/Iwanami 裾野/Susono 長泉なめり/Nagaizumi-Nameri 下土狩/Shimo-Togari 大岡/Ōoka'), 1524, 1054.5, 14, 'CB', 13, 1)
    for i, (ja, en) in enumerate(P('富士岡/Fujioka 南御殿場/Minami-Gotemba 御殿場/Gotemba 足柄/Ashigara 駿河小山/Suruga-Oyama')):
        number(1576 + STEP * i, 950, 'CB', 12 - i); under(1576 + STEP * i, 937, ja, en, True)
    col(P('谷峨/Yaga 山北/Yamakita 東山北/Higashi-Yamakita 松田/Matsuda 相模金子/Sagami-Kaneko 上大井/Kami-Ōi 下曽我/Shimosoga'), 1727, 1004.5, 14, 'CB', 7)
    number(1727, 1203, 'CB', 0); under(1727, 1217.5, '国府津', 'Kōzu')
    # ---- headings
    for q in ((1133, 60, 'CG', CG, '高山本線', 'Takayama Line'), (1061, 223, 'CI', CI, '太多線', 'Taita Line'), (1133, 308, 'CF', CF, '中央本線', 'Chūō Line'), (485, 376, 'CJ', CJ, '関西本線', 'Kansai Line'), (485, 462, 'CE', CE, '武豊線', 'Taketoyo Line'),
              (1133, 612, 'CD', CD, '飯田線', 'Iida Line'), (1635, 792, 'CC', CC, '身延線', 'Minobu Line'), (1556, 981, 'CB', CB, '御殿場線', 'Gotemba Line'), (1133, 1142, 'CA', CA, '東海道本線', 'Tōkaidō Line')):
        badge(*q)
    for x, y, ja, en, an in ((612, 1158, '東海道新幹線', 'Tōkaidō Shinkansen', 'rm'), (274, 1009, '紀勢本線', 'Kisei Line', 'rm'), (95, 511, '名松線', 'Meishō Line', 'lm'), (340, 598, '参宮線', 'Sangū Line', 'lm')):
        text(x, y, ja, 19, 'b', INK, an); latin(x, y + 18, en, 14, INK, an)
    d.rounded_rectangle(s_([(615, 1143), (654, 1182)]), 5 * K, BLUE); d.rounded_rectangle(s_([(618, 1146), (651, 1179)]), 4 * K, (92, 178, 224))       # front of a train
    d.polygon(s_(rounded([(623, 1172), (626, 1155), (634.5, 1149), (643, 1155), (646, 1172), (634.5, 1176)], 6)), WHITE); d.polygon(s_([(629, 1157), (634.5, 1154), (640, 1157), (638, 1161), (631, 1161)]), BLUE); d.line(s_([(624, 1168), (645, 1168)]), BLUE, 2 * K)
    for x, y, c, z in ((912, 586, 't', 78), (942, 592, 'o', 66), (972, 583, 'I', 74), (1001, 583, 'C', 74), (1042, 590, 'a', 74)):        # plain letters in the manner of the card's name
        ImageDraw.Draw(im).text((x * K, y * K), c, WHITE if c in 'IC' else (0, 168, 206), F('M', z * K), 'mm', stroke_width=round((3.4 if c in 'IC' else 1.6) * K), stroke_fill=(0, 168, 206))
    # ---- title and legend
    a = lettering.jr_mark().resize((64 * K, 36 * K), Image.LANCZOS)
    im.paste(Image.new('RGBA', a.size, CA + (255,)), (38 * K, 37 * K), a)
    text(70, 76.5, 'JR東海', 9.6, 'k', CA, 'mm', .95)
    text(108, 50, '鉄道路線図', 25.5, 'b'); latin(109, 72.5, 'Railway Map', 20.5); latin(240, 73.5, '2025. 10', 13.5)
    d.rectangle(s_([(343, 1323), (617, 1375)]), WHITE, INK, K)
    d.rectangle(s_([(350, 1333), (381, 1348)]), AREA, EDGE, 2 * K); text(385, 1341, 'TOICAエリア(', 12.4); line([(466, 1341), (491, 1341)], (105, 128, 142), 3); text(495, 1341, '愛知環状鉄道を含む)', 12.4)
    text(385, 1360, '※ただし、', 12.4); dots([(441, 1360), (464, 1360)]); text(467, 1360, '他社線は除く', 12.4)
    text(627, 1360, '※一部の分岐駅では、ホーム上の駅名サインと車内テロップによる駅ナンバリングのご案内が異なる場合がありますので、ご注意ください。', 12.2, squeeze=.955)


if __name__ == '__main__':
    draw()
    p = os.path.join(OUT, 'map.webp')
    im.convert('RGB').resize(SIZE, Image.LANCZOS).save(p, quality=82, method=6)
    print('MAP', SIZE, os.path.getsize(p) // 1024, 'KB')
