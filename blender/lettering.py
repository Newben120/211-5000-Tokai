"""Vehicle lettering drawn from outlines read off photographs (M3, M6, and the photo supplied
by the project owner for the ST/PT mark). No font of the railway is embedded.

Coordinates of the side numerals: digit height = 256 units = 0.0906 m, y down.
"""
import math
from PIL import Image, ImageDraw, ImageFilter

SIDE_UNITS_PER_M = 256 / .0906


def bez(P, n=28):
    """Poly-Bezier: first point, then triples of control points."""
    out, p0 = [P[0]], P[0]
    for i in range(1, len(P), 3):
        a, b, c = P[i:i + 3]
        for k in range(1, n + 1):
            t = k / n
            u = 1 - t
            out.append(tuple(u ** 3 * p0[j] + 3 * u * u * t * a[j] + 3 * u * t * t * b[j] + t ** 3 * c[j] for j in (0, 1)))
        p0 = c
    return out


def ell(cx, cy, rx, ry, e=2.0, n=120):
    f = lambda v: math.copysign(abs(v) ** (2 / e), v)
    return [(cx + rx * f(math.cos(2 * math.pi * k / n)), cy + ry * f(math.sin(2 * math.pi * k / n))) for k in range(n)]


class Pen:
    """Draws into a supersampled mask; `rounding` softens corners like cut film lettering."""

    def __init__(self, w, h, scale, ss=3, rounding=0.0):
        self.s, self.w, self.h, self.ss, self.r = scale * ss, w, h, ss, rounding
        self.im = Image.new('L', (round(w * self.s), round(h * self.s)), 0)
        self.d, self.ox, self.oy = ImageDraw.Draw(self.im), 0, 0

    def poly(self, P, v=255):
        self.d.polygon([((x + self.ox) * self.s, (y + self.oy) * self.s) for x, y in P], fill=v)

    def rect(self, x0, y0, x1, y1, v=255):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], v)

    def dot(self, x, y, r):
        self.poly(ell(x, y, r, r), 255)

    def stroke(self, P, wv, wh=None, caps=False, taper=None):
        """Stroke whose width is wv when travelling vertically and wh when horizontal."""
        wh = wh or wv
        L, R, n = [], [], len(P)
        for i, (x, y) in enumerate(P):
            a, b = P[max(0, i - 1)], P[min(n - 1, i + 1)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            q = math.hypot(dx, dy) or 1
            w = math.hypot(wv * dy, wh * dx) / q / 2
            if taper:
                w *= taper[0] + (taper[1] - taper[0]) * i / (n - 1)
            L.append((x - dy / q * w, y + dx / q * w))
            R.append((x + dy / q * w, y - dx / q * w))
            if caps and i in (0, n - 1):
                self.dot(x, y, w)
        run = [0.0]
        for a, b in zip(P, P[1:]):
            run.append(run[-1] + math.dist(a, b))
        for i in range(n - 1):
            self.poly([L[i], L[i + 1], R[i + 1], R[i]])
            r = math.dist(L[i], R[i]) / 2 * .995               # fills the joints; ends stay flat
            if min(run[i], run[-1] - run[i]) > r or (caps and 0 < i):
                self.dot(*P[i], r)

    def ring(self, cx, cy, rx, ry, wx, wy, e=2.0):
        self.poly(ell(cx, cy, rx, ry, e))
        self.poly(ell(cx, cy, rx - wx, ry - wy, e), 0)

    def mask(self):
        im = self.im
        if self.r:                                             # blur and re-threshold: rounds convex and concave corners
            im = im.filter(ImageFilter.GaussianBlur(self.r * self.s))
            lo, k = 128 - 14, 255 / 28
            im = im.point(lambda v: max(0, min(255, int((v - lo) * k))))
        return im.resize((max(1, im.width // self.ss), max(1, im.height // self.ss)), Image.LANCZOS)


# ---- side numerals (M3: Moha 210-5042 photographed square-on; 3 and 6 from oblique views) ---
def wide(p, ch):
    """Draws one glyph at the pen origin and returns its width."""
    V, H = 57, 45
    if ch == '0':
        p.ring(117.5, 128, 117.5, 128, 57, 44, 2.08)
        return 235
    if ch == '1':
        p.rect(0, 0, 62, 256)
        return 62
    if ch == '2':
        p.stroke(bez([(27, 99), (27, 48), (58, 22.5), (103, 22.5), (150, 22.5), (176, 46), (176, 80), (176, 122), (142, 134), (102, 146), (54, 160), (27, 182), (27, 226)]) + [(27, 250)], 54, H)
        p.rect(0, 212, 218, 256)
        return 218
    if ch == '3':
        p.stroke(bez([(27, 78), (32, 40), (64, 22.5), (110, 22.5), (158, 22.5), (184, 42), (184, 72), (184, 104), (158, 122), (112, 122)]) + [(88, 122)], 54, H)
        p.stroke([(88, 122)] + bez([(112, 122), (170, 122), (204, 142), (204, 178), (204, 214), (168, 233.5), (114, 233.5), (62, 233.5), (30, 212), (25, 172)]), 56, H)
        return 232
    if ch == '4':
        p.poly([(150, 0), (214, 0), (214, 256), (152, 256), (152, 214), (0, 214), (0, 172)])
        p.poly([(152, 74), (152, 172), (66, 172)], 0)
        p.rect(200, 172, 240, 214)
        return 240
    if ch == '5':
        p.rect(20, 0, 211, 38)
        p.rect(20, 0, 77, 112)
        p.poly([(20, 100), (90, 72), (90, 116), (20, 125)])
        p.stroke(bez([(44, 106), (66, 97), (92, 94), (122, 94), (178, 94), (209.5, 120), (209.5, 162), (209.5, 208), (176, 233.5), (120, 233.5), (68, 233.5), (36, 214), (23, 174)]), V, H)
        return 238
    if ch == '6':
        p.stroke(bez([(206, 70), (194, 38), (164, 22.5), (124, 22.5), (62, 22.5), (28.5, 66), (28.5, 146)]) + [(28.5, 176)], V, H)
        p.ring(118, 170, 118, 86, 57, 44)
        return 236
    if ch == '-':
        p.rect(0, 107, 120, 151)
        return 120
    raise KeyError(ch)


def gap(a, b):
    """Spacing read off the same photograph."""
    if '-' in (a, b):
        return 44
    return 73 if '1' in (a, b) else 57 if a == '4' else 50


# ---- kana (モ and ハ square-on, ク oblique; サ has no photograph and follows their style) -----
def kana(p, ch):
    if ch == 'モ':
        p.stroke([(57, 57), (178, 57)], 36, caps=True)
        p.stroke([(18, 134), (220, 121)], 36, caps=True)
        p.stroke([(105, 60)] + bez([(105, 150), (105, 188), (120, 204), (158, 204), (184, 204), (200, 200), (203, 192)]), 43, 36, caps=True)
        return 238
    if ch == 'ハ':
        p.stroke(bez([(62, 94), (60, 132), (42, 164), (18, 186)]), 52, caps=True, taper=(1, .68))
        p.stroke(bez([(168, 92), (186, 118), (200, 152), (208, 184)]), 50, caps=True, taper=(.70, 1))
        return 233
    if ch == 'ク':
        p.stroke(bez([(112, 42), (92, 76), (60, 104), (22, 122)]), 42, caps=True, taper=(1, .72))
        p.stroke([(104, 68), (190, 68)], 38, caps=True)
        p.stroke(bez([(190, 68), (172, 136), (110, 192), (18, 222)]), 44, caps=True, taper=(1, .72))
        return 212
    if ch == 'サ':
        p.stroke([(18, 96), (218, 96)], 36, caps=True)
        p.stroke([(70, 52), (70, 146)], 42, caps=True)
        p.stroke(bez([(166, 48), (166, 92), (166, 120), (166, 128), (164, 172), (140, 198), (98, 218)]), 43, caps=True, taper=(1, .74))
        return 236
    raise KeyError(ch)


KANA_GAP = {'モ': 40, 'ハ': 57, 'ク': 58, 'サ': 46}


def side_number(kana_text, num, diamond=False, scale=1.0):
    """Mask of the whole number; image height is 300 units with the digit top at y = 22."""
    p = Pen(3200, 300, scale, rounding=3.2)
    p.ox, p.oy = 8, 22
    if diamond:
        p.poly([(54, 80), (108, 135), (54, 190), (0, 135)])
        p.ox += 108 + 150
    for ch in kana_text:
        p.ox += kana(p, ch) + KANA_GAP[ch]
    for a, b in zip(num, num[1:] + ' '):
        p.ox += wide(p, a) + (gap(a, b) if b != ' ' else 8)
    return p.mask().crop((0, 0, round(p.ox * scale), round(300 * scale)))


# ---- narrow white cab numerals (M3: 5315 of this very set; 0, 4, 6 follow 5047 and 5046) ------
def narrow(p, ch):
    W = 41
    if ch == '0':
        p.ring(62.5, 128, 62.5, 128, W, 40, 2.35)
    elif ch == '1':
        p.rect(42, 0, 83, 256)
    elif ch == '3':
        p.stroke(bez([(23, 76), (24, 42), (40, 20.5), (64, 20.5), (90, 20.5), (102, 42), (102, 70), (102, 100), (88, 118), (54, 121)]), W, caps=False)
        p.stroke(bez([(54, 121), (92, 124), (104, 150), (104, 182), (104, 216), (90, 235.5), (63, 235.5), (36, 235.5), (21, 214), (20.5, 178)]), W)
    elif ch == '4':
        p.poly([(62, 0), (105, 0), (105, 256), (65, 256), (65, 206), (0, 206), (0, 164)])
        p.poly([(65, 74), (65, 168), (32, 168)], 0)
        p.rect(100, 168, 125, 206)
    elif ch == '5':
        p.rect(16, 0, 112, 38)
        p.rect(16, 0, 56, 112)
        p.stroke(bez([(36, 108), (44, 90), (54, 84), (66, 84), (92, 84), (104, 112), (104, 160), (104, 208), (92, 235.5), (64, 235.5), (36, 235.5), (21, 214), (20.5, 176)]), W, 40)
    elif ch == '6':
        p.stroke(bez([(104, 72), (103, 38), (88, 20.5), (65, 20.5), (36, 20.5), (20.5, 58), (20.5, 130)]) + [(20.5, 180)], W, 40)
        p.ring(62.5, 176, 62.5, 80, W, 40, 2.2)
    return 125


def cab_plate(num, scale=1.0):
    """Black number plate behind the glass: digits set to the right, one blank cell at the left."""
    W, H, pitch = 733, 285, 140
    p = Pen(W, H, scale, rounding=3)
    p.oy = 16
    for i, ch in enumerate(num):
        p.ox = W - 20 - 125 - pitch * (len(num) - 1 - i)
        narrow(p, ch)
    return p.mask()


def set_mark(scale=1.0):
    """K20 sticker in the lower corner of the assistant's window (M3)."""
    p = Pen(600, 280, scale, rounding=4)
    p.ox, p.oy = 10, 12
    p.rect(0, 0, 56, 256)
    p.poly([(56, 128), (118, 0), (186, 0), (108, 122), (188, 256), (120, 256), (70, 162), (56, 178)])
    p.ox += 188 + 22
    p.stroke(bez([(29, 88), (30, 48), (54, 24), (90, 24), (126, 24), (146, 46), (146, 78), (146, 116), (114, 140), (84, 164), (50, 190), (30, 206), (28, 232)]), 56, 50)
    p.rect(0, 208, 174, 256)
    p.ox += 174 + 20
    p.ring(85, 128, 85, 128, 56, 48, 2.3)
    return p.mask().crop((0, 0, round((p.ox + 180) * scale), round(280 * scale)))


def jr_mark(scale=1.0):
    """JR mark read off the front of Kuha 210-5315 (M3). Units: height 232, width 414.

    One stroke width throughout; the J and the bowl of the R share the same two radii, the top
    left corner is square, and the leg starts at a point and ends on the base line.
    """
    p = Pen(414, 232, scale)
    ro, ri = 75.5, 19.5

    def quarter(cx, cy, r, a0, a1):
        return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / 40)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / 40))) for k in range(41)]
    cy = 232 - ro
    p.poly([(0, 91), (56, 91)] + quarter(56 + ri, cy, ri, 180, 90) + quarter(161 - ri, cy, ri, 90, 0) + [(161, 0), (217, 0)] + quarter(217 - ro, cy, ro, 0, 90) + quarter(ro, cy, ro, 90, 180))
    bx = 414 - ro
    p.poly([(161, 0)] + quarter(bx, ro, ro, -90, 90) + [(346, 2 * ro), (410, 232), (340, 232), (243, 95)] + quarter(bx, ro, ri, 90, -90) + [(161, 56)])
    return p.mask()


# ---- small marks ---------------------------------------------------------------------------
def _S(p, x, y, w, h, t):
    P = lambda a, b: (x + a * w, y + b * h)
    p.stroke(bez([P(.93, .25), P(.88, .10), P(.72, .06), P(.50, .06), P(.24, .06), P(.09, .14), P(.09, .28), P(.09, .43), P(.26, .46), P(.50, .50),
                  P(.76, .545), P(.93, .60), P(.93, .74), P(.93, .87), P(.76, .94), P(.50, .94), P(.24, .94), P(.08, .88), P(.05, .70)]), t)


def ats_mark(scale=1.0):
    """One frame holding ST and PT side by side, small-cap T (owner's photo)."""
    p = Pen(200, 104, scale, rounding=.8)
    p.ox = p.oy = 2
    p.rect(0, 0, 196, 100)
    p.rect(8, 8, 94, 92, 0)
    p.rect(102, 8, 188, 92, 0)
    _S(p, 16, 20, 38, 62, 9.5)
    for x in (59, 151):
        p.rect(x, 40, x + 27, 48)
        p.rect(x + 9.5, 40, x + 17.5, 82)
    p.rect(111, 20, 120.5, 82)
    p.stroke(bez([(112, 23.6), (128, 23.6), (130, 23.6), (131, 23.6), (142, 23.6), (146, 29), (146, 37.5), (146, 46), (142, 51.8), (131, 51.8), (130, 51.8), (128, 51.8), (112, 51.8)]), 9.5, 8.5)
    return p.mask()


def corner_mark(n, scale=1.0):
    p = Pen(104, 104, scale, rounding=.6)
    p.ox = p.oy = 2
    p.ring(50, 50, 48, 48, 6, 6)
    if n == 1:
        p.rect(45.5, 24, 54.5, 76)
    else:
        p.ox, p.oy = 2 + 31, 2 + 24
        p.stroke(bez([(4, 18), (5, 8), (10, 4), (19, 4), (28, 4), (33.5, 9), (33.5, 16), (33.5, 26), (24, 31), (16, 36), (8, 41), (4.5, 44), (4, 49)]), 8)
        p.rect(0, 44, 38, 52)
    return p.mask()


def access_mark(scale=1.0):
    """Wheelchair user facing right (the international symbol), drawn from its general shape. 100 units square."""
    p = Pen(100, 100, scale, rounding=.6)
    p.dot(41, 15.5, 6.6)
    p.stroke([(41.5, 24), (44.5, 55.5)], 9.4)
    p.stroke([(42.5, 37), (64, 37)], 6.4)
    p.stroke([(41, 55), (65, 55), (74, 78)], 8.6)
    p.stroke([(71.5, 78.5), (81.5, 74.5)], 6.6)
    p.stroke([(48 + 22.5 * math.cos(math.radians(a)), 64.5 + 22.5 * math.sin(math.radians(a))) for a in range(28, 239, 5)], 6.4)
    return p.mask()


def pram_mark(scale=1.0):
    """Person pushing a pram toward the left (Japanese pram mark), simplified. 100 units square."""
    p = Pen(100, 100, scale, rounding=.6)
    p.dot(66, 17, 7)
    p.poly([(60, 26), (72, 26), (79, 40), (80, 64), (75, 64), (77, 88), (69, 88), (66, 66), (61, 88), (53, 88), (59, 60)])
    p.stroke([(63, 32), (56, 47), (43, 50)], 5.4, caps=True)
    p.dot(29, 38, 5.4)
    p.stroke([(45, 48), (41, 66), (24, 66)], 4.6, caps=True)
    p.poly([(16, 50), (37, 50), (37, 65), (25, 65)])
    p.stroke([(38, 66), (24, 80)], 3.6)
    p.stroke([(25, 66), (39, 80)], 3.6)
    for x in (22, 41):
        p.dot(x, 83, 5.2)
    return p.mask()


def depot(scale=1.0):
    """海シン, 310 units = 0.065 m high, read off the enlarged photograph (M6)."""
    p = Pen(860, 350, scale, rounding=1.5)
    p.ox, p.oy = -140, -95
    w = 31
    for a, b in (((186, 128), (236, 162)), ((172, 206), (216, 240)), ((226, 306), (170, 402)), ((322, 122), (256, 200)), ((302, 160), (472, 160)),
                 ((252, 294), (478, 294)), ((278, 361), (478, 361)), ((372, 222), (366, 356))):
        p.stroke([a, b], w, caps=True)
    p.stroke([(308, 222), (446, 222)], w, caps=True)
    p.stroke([(306, 222), (296, 310), (286, 380)], w, caps=True)
    p.stroke([(446, 222), (444, 330)] + bez([(441, 380), (438, 406), (430, 410), (392, 406)]), w, caps=True)
    for a, b in (((604, 218), (622, 234)), ((588, 262), (606, 276)), ((844, 230), (862, 244))):
        p.stroke([a, b], 17, caps=True)
    p.stroke(bez([(584, 324), (640, 312), (690, 284), (724, 256)]), 19, caps=True, taper=(1, .55))
    p.stroke(bez([(822, 318), (880, 310), (926, 290), (958, 264)]), 19, caps=True, taper=(1, .55))
    return p.mask()
