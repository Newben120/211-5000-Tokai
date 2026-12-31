"""Tiling surface details of the saloon, one strip of square tiles: assets/web/interior/detail.webp + detail.json.

    python blender/interior_tex.py

Red and green hold the slope of the surface (x, y; 0.5 = flat), blue mixes between the two colours of a material.
Everything is generated; nothing is taken from photographs.
"""
import json, math, os
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
OUT = os.path.join(ROOT, 'assets', 'web', 'interior')
N = 512
rng = np.random.default_rng(211)
F = np.fft.fftfreq(N) * N
FX, FY = np.meshgrid(F, F)
FR = np.hypot(FX, FY)


def noise(lo, hi, ax=1.0, ay=1.0):
    """Periodic noise with waves of lo..hi cycles per tile, unit deviation; ax, ay stretch it along x or y."""
    r = np.hypot(FX * ax, FY * ay)
    band = np.exp(-(np.maximum(lo - r, 0) / (.25 * lo + 1e-6)) ** 2 - (np.maximum(r - hi, 0) / (.25 * hi)) ** 2) * (FR > 0)
    a = np.fft.ifft2(np.fft.fft2(rng.standard_normal((N, N))) * band).real
    return a / a.std()


def blur(a, s):
    return np.fft.ifft2(np.fft.fft2(a) * np.exp(-2 * (np.pi * FR / N * s) ** 2)).real


def tile(height, tone, metres, relief):
    """height in metres over a tile of the given size -> slopes (scaled by relief) and tone."""
    px = metres / N
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * px)
    gy = (np.roll(height, 1, 0) - np.roll(height, -1, 0)) / (2 * px)
    enc = lambda g: np.clip(.5 - g * .5 / relief, 0, 1)
    return np.stack([enc(gx), enc(gy), np.clip(tone, 0, 1)], -1), {'metres': metres, 'relief': relief}


def moquette():
    """Cut pile in fine rows (N5-12); the nap lies one way or the other in patches."""
    y = np.arange(N) / N
    rows = np.repeat(np.sin(y * math.tau * 110)[:, None], N, 1)
    pile = noise(90, 200) * .45 + noise(40, 120, .6, 1) * .45 + rows * .35
    return tile(pile * .00006 + noise(8, 30) * .00004, .42 + .11 * pile + .035 * noise(4, 12), .20, .9)


def priority():
    """Orange pile covered with fans of fine curved lines, each patch in its own direction (N5-14)."""
    k = 2
    M = N * k
    y, x = np.mgrid[0:M, 0:M] / M
    pts = []
    for _ in range(6000):
        p = rng.random(2)
        if all(np.hypot(*(np.abs(p - q) - np.round(np.abs(p - q)))) > .135 for q in pts):
            pts.append(p)
    best, lines = np.full((M, M), 9.), np.zeros((M, M))
    wob = np.kron(noise(3, 9), np.ones((k, k)))
    for p in pts:                                                # nearest patch, its lines are arcs about a point beside it
        dx, dy = x - p[0], y - p[1]
        dx, dy = dx - np.round(dx), dy - np.round(dy)
        d = np.hypot(dx, dy) + .010 * wob
        a, r = rng.random() * math.tau, .10 + .16 * rng.random()
        arc = np.sin((np.hypot(dx - r * math.cos(a), dy - r * math.sin(a)) + .0016 * wob) * math.tau / .0205)
        new = d < best
        best[new], lines[new] = d[new], arc[new]
    lines = np.asarray(Image.fromarray(((lines * .5 + .5) * 255).astype(np.uint8)).resize((N, N), Image.LANCZOS)) / 255
    pile = noise(90, 200) * .5 + noise(40, 120) * .5
    line = np.clip((lines - .62) * 3, 0, 1)
    return tile(pile * .00006 - blur(line, 1) * .00018, .18 + .08 * pile + .44 * line * (.8 + .25 * noise(5, 14)) + .06 * noise(3, 8), .24, .9)


def floor():
    """Polished floor covering: fine speckle, faint scuffs, and a skin of wax that is never quite flat."""
    speck = blur((rng.random((N, N)) > .985).astype(float), .8) * 4
    im = Image.new('L', (N * 2, N * 2), 0)
    d = ImageDraw.Draw(im)
    for _ in range(150):
        x, y = rng.random(2) * N * 2
        a, L = rng.normal(math.pi / 2, .7), rng.gamma(2, 22)
        for ox in (-2 * N, 0, 2 * N):
            for oy in (-2 * N, 0, 2 * N):
                d.arc([x + ox - L * 2, y + oy - L * 2, x + ox + L * 2, y + oy + L * 2], math.degrees(a), math.degrees(a) + rng.uniform(5, 24), fill=int(rng.integers(50, 150)), width=1)
    scuff = np.asarray(im.resize((N, N), Image.BOX)) / 255
    cloud = noise(4, 12)
    return tile(noise(2, 9) * .00012 + noise(12, 40) * .000018, .42 + .05 * cloud + .04 * noise(60, 200) + .22 * speck * .3 - .55 * scuff, 1.3, .05)


def mat_ribs():
    """Yellow mat at the doors: ribs along the car, 7 mm apart (N9), dirt between them."""
    y = np.arange(N) / N * 16 % 1
    rib = np.clip(np.minimum(y, 1 - y) * 5 - .55, 0, 1)
    rib = rib * rib * (3 - 2 * rib)
    h = np.repeat(rib[:, None], N, 1)
    dirt = np.clip(.45 + .3 * noise(1, 5, 1, .5) + .12 * noise(20, 90), 0, 1)
    return tile(blur(h, 1.2) * .0011, h * (1 - .45 * dirt) + .05, .112, 1.2)


def perforated():
    """Steel sheet with long slots lying along the bench in staggered rows (N2, N4-03). The pitch is section.seat.kickPlate.slot."""
    k = 4
    im = Image.new('L', (N * k, N * k), 255)
    d = ImageDraw.Draw(im)
    px, py = N * k / 4, N * k / 12                              # 24 mm and 8 mm on a tile of 96 mm
    for j in range(-1, 14):
        for i in range(-1, 6):
            x, y = (i + (.5 if j % 2 else 0)) * px, (j + .5) * py
            d.rounded_rectangle([x - px * .42, y - py * .26, x + px * .42, y + py * .26], py * .26, fill=0)
    a = np.asarray(im.resize((N, N), Image.LANCZOS)) / 255
    return tile(blur(a, 3) * .0002, a, .096, .6)


def steel():
    """Hairline finish, grain along y."""
    line = noise(30, 220, 1, 14)
    return tile(line * .0000065 + noise(1, 4) * .00002, .5 + .13 * line + .015 * noise(3, 10) + .03 * noise(20, 60), .36, .06)


def wall():
    """Laminate printed and pressed like coarse linen (N5-14), with a trace of handling."""
    y, x = np.mgrid[0:N, 0:N] / N
    n = 150
    warp = np.sin((x + .0006 * noise(6, 30, 1, .3)) * math.tau * n) * (.7 + .3 * noise(10, 60, 1, .25))
    weft = np.sin((y + .0006 * noise(6, 30, .3, 1)) * math.tau * n) * (.7 + .3 * noise(10, 60, .25, 1))
    grain = np.maximum(warp, weft) + .25 * noise(110, 220)
    return tile(grain * .000014 + noise(2, 5) * .00004, .5 + .05 * grain + .035 * noise(3, 12) + .03 * noise(8, 24, 1, .5), .24, .09)


# ---- seat covers ---------------------------------------------------------------------------
PLACE, BACK, SEAT = .43, (1.50, 1.97), .62                       # width of a place, heights of the back, length of the cushion along its profile (m)


def cover(kind, seed):
    """Cover of one place seen square on, H x W pixels: height in metres and tone (0 dark new pile, 1 rubbed pale). N1, N5-12, N5-14."""
    W = H = 512
    r = np.random.default_rng(seed)
    f, t = np.meshgrid((np.arange(W) + .5) / W, (np.arange(H) + .5) / H)          # across the place; t = 0 at the bottom of the back / rear edge of the cushion
    x = f * PLACE
    soft = lambda a, b, k: 1 / (1 + np.exp(-(a - b) / k * 4))
    if kind == 'back':
        y = t * (BACK[1] - BACK[0]) + BACK[0]
        line = np.full(W, 1.840) + .0012 * np.sin(np.arange(W) / W * 9 + seed)    # stitched tuck
        reach = soft(f, .21, .05) * soft(.79, f, .05)
        dy = y - line
    else:
        y = t * SEAT
        line = .175 + .050 * (2 * f[0] - 1) ** 2                                  # tuck, bending forward towards the sides
        reach = soft(f, .20, .05) * soft(.80, f, .05)
        dy = y - line
    h = -.0032 * reach * np.exp(-(dy / .0032) ** 2)
    # puckers run away from the tuck, close together at the stitches and fading out
    n = 26 if kind == 'back' else 15
    for q in range(n):
        for sgn in (1, -1):
            f0 = .20 + .60 * (q + r.uniform(-.35, .35)) / (n - 1)
            lean = (f0 - .5) * r.uniform(.05, .30) * sgn * (1 if kind == 'back' else -1)
            length, w, amp = r.uniform(.012, .070) * (1.1 if sgn > 0 else .8), r.uniform(.0022, .0050), r.uniform(.0002, .0011)
            d = np.maximum(sgn * dy, 0)
            xc = f0 * PLACE + lean * d + .004 * np.sin(d * r.uniform(20, 60) + r.uniform(0, 6))
            h += amp * r.choice((1, -1), p=(.65, .35)) * np.exp(-((x - xc) / (w * (1 + 9 * d))) ** 2) * np.exp(-(d / length) ** 1.6) * (sgn * dy > 0) * reach
    # short puckers along the seams at either side
    for side in (0, 1):
        d = x if side == 0 else PLACE - x
        for _ in range(int(20 if kind == 'back' else 16)):
            y0, L = r.uniform(y.min(), y.max()), r.uniform(.008, .030)
            h += r.uniform(.0001, .0006) * np.exp(-((y - y0 - r.uniform(-.25, .25) * d) / r.uniform(.003, .006)) ** 2) * np.exp(-(d / L) ** 1.5)
        h += -.0010 * np.exp(-((d - .0085) / .0012) ** 2)                         # stitches beside the seam
    if kind == 'seat':                                                            # cloth pushed forward by sitting
        for _ in range(9):
            f0, y0, L = r.uniform(.15, .85), r.uniform(.22, .42), r.uniform(.05, .13)
            a = r.normal(0, .35)
            u, v = (f - f0) * PLACE * math.cos(a) + (y - y0) * math.sin(a), -(f - f0) * PLACE * math.sin(a) + (y - y0) * math.cos(a)
            h += r.uniform(.0003, .0010) * np.exp(-(v / .009) ** 2) * np.exp(-(u / L) ** 2)
    cloud = np.asarray(Image.fromarray((r.random((9, 9)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)) / 255 - .5
    if kind == 'back':
        worn = soft(f, .15, .20) * soft(.85, f, .20) * soft(y, 1.61, .16) * soft(1.915, y, .08)
        tone = .20 + .55 * worn * (1 + .5 * cloud)
    else:
        legs = np.exp(-((f - .30) / .17) ** 2) + np.exp(-((f - .70) / .17) ** 2)
        worn = legs * soft(y, .12, .10) * soft(.50, y, .10)
        tone = .24 + .30 * worn * (1 + .4 * cloud) + .05 * cloud
    pad = 16
    P = np.pad(h, pad, mode='edge')
    G = np.exp(-2 * (np.pi * np.hypot(*np.meshgrid(np.fft.fftfreq(W + 2 * pad), np.fft.fftfreq(H + 2 * pad))) * 6) ** 2)
    around = np.fft.ifft2(np.fft.fft2(P) * G).real[pad:-pad, pad:-pad]
    hollow = np.clip((around - h) / .0011, -.6, 1.6)                            # little light at the bottom of a fold
    return h, np.clip(tone - .34 * hollow - .16 * np.exp(-(np.minimum(x, PLACE - x) / .006) ** 2), 0, 1)


def seat_covers(variants=4):
    rows = []
    for kind, size in (('back', BACK[1] - BACK[0]), ('seat', SEAT)):
        cols = []
        for v in range(variants):
            h, tone = cover(kind, 10 * v + (3 if kind == 'seat' else 1))
            gx, gy = np.gradient(h, PLACE / 512, axis=1), np.gradient(h, size / 512, axis=0)
            enc = lambda g: np.clip(.5 - g * .5 / .8, 0, 1)
            cols.append(np.stack([enc(gx), enc(gy), tone], -1))
        rows.append(np.concatenate(cols, 1))
    a = np.concatenate(rows, 0)
    path = os.path.join(OUT, 'seat.webp')
    Image.fromarray((a * 255).round().astype(np.uint8)).save(path, quality=88, method=6)
    print('PICTURE seat.webp', a.shape, os.path.getsize(path) // 1024, 'KB')


if __name__ == '__main__':
    tiles = [('moquette', moquette), ('priority', priority), ('floor', floor), ('mat', mat_ribs), ('perforated', perforated), ('steel', steel), ('wall', wall)]
    made = [(n, *f()) for n, f in tiles]
    strip = np.concatenate([t for _, t, _ in made])
    Image.fromarray(np.round(strip * 255).astype(np.uint8)).save(os.path.join(OUT, 'detail.webp'), quality=88, method=6)
    json.dump({'size': N, 'tiles': {n: {'row': i, **m} for i, (n, _, m) in enumerate(made)}}, open(os.path.join(OUT, 'detail.json'), 'w'), indent=1)
    print('DETAIL', len(made), os.path.getsize(os.path.join(OUT, 'detail.webp')) // 1024, 'KB', [(n, round(float(t[..., 2].mean()), 3)) for n, t, _ in made])
    seat_covers()
