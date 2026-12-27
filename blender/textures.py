"""Draws the vehicle lettering used as decals. Run with any Python that has Pillow.

Numerals are drawn as strokes in the style of the lettering seen on the cars; no font of the
railway is embedded. Katakana and kanji use the IPA Gothic font.
"""
import math, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = os.path.join(os.path.dirname(__file__), '..', 'assets', 'textures')
IPA = '/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf'


def arc(cx, cy, rx, ry, a0, a1, n=24):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


# unit cell: x 0..0.6, y 0 (top)..1 (bottom)
DIGIT = {
    '0': [arc(.3, .28, .25, .23, 180, 360) + arc(.3, .72, .25, .23, 0, 180) + [(.05, .28)]],
    '1': [[(.16, .2), (.34, .05), (.34, .95)]],
    '2': [arc(.3, .3, .24, .25, 190, 385) + [(.06, .95), (.56, .95)]],
    '3': [arc(.28, .28, .22, .23, 200, 450), arc(.28, .72, .25, .23, 270, 520)],
    '4': [[(.44, .95), (.44, .05), (.04, .70), (.58, .70)]],
    '5': [[(.52, .05), (.12, .05), (.09, .46)] + arc(.29, .66, .25, .29, 225, 500)],
    '6': [[(.44, .05), (.10, .55)] + arc(.3, .70, .25, .25, 190, 550)],
    '-': [[(.08, .55), (.42, .55)]],
    'K': [[(.08, .05), (.08, .95)], [(.52, .05), (.08, .60)], [(.24, .42), (.54, .95)]],
}


def digits(d, text, x, y, h, w, col, sx=1.0):
    adv = .74 * h * sx
    for ch in text:
        for path in DIGIT[ch]:
            P = [(x + a * h * sx, y + b * h) for a, b in path]
            d.line(P, fill=col, width=w, joint='curve')
            for q in (P[0], P[-1]):
                d.ellipse((q[0] - w / 2, q[1] - w / 2, q[0] + w / 2, q[1] + w / 2), fill=col)
        adv_c = {'1': .56, '-': .52}.get(ch, .74)
        x += adv_c * h * sx
    return x


def save(im, name):
    im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
    im.save(os.path.join(OUT, name + '.png'), optimize=True)


def side_number(kana, num, name, diamond=False):
    H = 200
    im = Image.new('RGBA', (2200, 280), (20, 20, 22, 0))
    d = ImageDraw.Draw(im)
    c = (20, 20, 22, 255)
    x = 20
    if diamond:
        d.polygon([(x + 28, 112), (x + 56, 140), (x + 28, 168), (x, 140)], fill=c)
        x += 110
    f = ImageFont.truetype(IPA, 165)
    d.text((x, 55), kana, font=f, fill=c, stroke_width=6, stroke_fill=c)
    x += int(d.textlength(kana, font=f)) + 14
    x = digits(d, num, x, 45, H * .92, 27, c)
    save(im.crop((0, 0, int(x) + 10, 280)), name)


def front_number(num, name):
    im = Image.new('RGBA', (800, 320), (238, 238, 234, 0))
    x = digits(ImageDraw.Draw(im), num, 26, 26, 264, 36, (238, 238, 234, 255), .92)
    save(im.crop((0, 0, int(x), 320)), name)


def jr(name, col):
    """JR mark drawn from its construction: constant stroke, square ends, shared vertical."""
    im = Image.new('RGBA', (1000, 620), col[:3] + (0,))
    d = ImageDraw.Draw(im)
    w = 92
    d.line([(20, 400), (20 + 46, 400)], fill=col, width=0)
    d.line([(66, 390)] + arc(196, 440, 130, 126, 180, 90, 20)[0:] + [(330, 566)] + arc(330, 446, 120, 120, 90, 0, 20) + [(450, 66), (790, 66)]
           + arc(790, 176, 110, 110, 270, 450, 24) + [(560, 286)], fill=col, width=w, joint='curve')
    d.line([(660, 286), (925, 590)], fill=col, width=w + 8)
    save(im, name)


def plain(text, name, size=150, col=(20, 20, 22), stroke=3, pad=16):
    f = ImageFont.truetype(IPA, size)
    im = Image.new('RGBA', (int(f.getlength(text)) + 2 * pad, size + 2 * pad), col + (0,))
    ImageDraw.Draw(im).text((pad, pad), text, font=f, fill=col + (255,), stroke_width=stroke, stroke_fill=col + (255,))
    save(im, name)


def boxed(text, name, circle=False):
    im = Image.new('RGBA', (240, 240), (20, 20, 22, 0))
    d = ImageDraw.Draw(im)
    c = (20, 20, 22, 255)
    (d.ellipse if circle else d.rounded_rectangle)((14, 14, 226, 226), outline=c, width=12, **({} if circle else {'radius': 10}))
    f = ImageFont.truetype(IPA, 130)
    d.text((120, 122), text, font=f, fill=c, anchor='mm', stroke_width=5, stroke_fill=c)
    save(im, name)


def signs():
    """Sign images for the offline renders only; the web viewer draws its own."""
    f = lambda z: ImageFont.truetype(IPA, z)
    W = {'narrow': (1440, 310), 'large': (1600, 450)}
    for k, (w, h) in W.items():
        im = Image.new('RGB', (w, h), (232, 230, 205))
        d = ImageDraw.Draw(im)
        q = int(w * .40)
        d.rectangle((0, 0, q, h), fill=(20, 70, 140))
        big = int(h * (.62 if k == 'narrow' else .56))
        for i, c in enumerate('快速'):
            d.text((q * (.36 + .32 * i), h * .5), c, font=f(int(big * .92)), fill=(245, 245, 240), anchor='mm', stroke_width=5, stroke_fill=(245, 245, 240))
        for i, c in enumerate('多治見'):
            d.text((q + (w - q) * (.22 + .27 * i), h * .42), c, font=f(big), fill=(25, 25, 28), anchor='mm', stroke_width=5, stroke_fill=(25, 25, 28))
        d.text((q + (w - q) * .5, h * .86), 'Tajimi', font=f(int(h * .17)), fill=(25, 25, 28), anchor='mm', stroke_width=1)
        im.save(os.path.join(OUT, f'sign_{k}.png'), optimize=True)
    # LED: text sampled on a 16-row dot grid
    cols, rows, px = 80, 16, 18
    t = Image.new('L', (cols, rows), 0)
    d = ImageDraw.Draw(t)
    d.fontmode = '1'
    d.text((1, 0), '快速', font=f(15), fill=255)
    d.text((35, 0), '多治見', font=f(15), fill=255)
    im = Image.new('RGB', (cols * px, rows * px), (9, 9, 10))
    d = ImageDraw.Draw(im)
    for y in range(rows):
        for x in range(cols):
            on = t.getpixel((x, y)) > 128
            d.ellipse((x * px + 3, y * px + 3, x * px + px - 4, y * px + px - 4), fill=((255, 60, 22) if x < 33 else (255, 130, 25)) if on else (30, 26, 24))
    im.save(os.path.join(OUT, 'sign_led.png'), optimize=True)
    im = Image.new('RGB', (1240, 530), (28, 92, 170))
    d = ImageDraw.Draw(im)
    for i, c in enumerate('快速'):
        d.text((1240 * (.29 + .42 * i), 265), c, font=f(300), fill=(238, 240, 240), anchor='mm', stroke_width=9, stroke_fill=(238, 240, 240))
    im.save(os.path.join(OUT, 'sign_front.png'), optimize=True)


def steel(n=512):
    """Tileable grain: long streaks along u, faint mottling, no visible repeat marks."""
    import numpy as np
    rng = np.random.default_rng(211)

    def noise(su, sv):
        f = np.fft.fft2(rng.standard_normal((n, n)))
        u, v = np.fft.fftfreq(n)[None, :], np.fft.fftfreq(n)[:, None]
        a = np.fft.ifft2(f * np.exp(-2 * (math.pi ** 2) * ((u * su) ** 2 + (v * sv) ** 2))).real
        return (a - a.mean()) / a.std()
    streak, mottle = noise(60, .7) * .7 + noise(18, .5) * .3, noise(40, 26)
    rough = np.clip(.35 + .022 * streak + .008 * mottle, .2, .6)
    im = np.stack([np.ones((n, n)), rough, np.ones((n, n))], -1)
    Image.fromarray((im * 255).round().astype('uint8')).save(os.path.join(OUT, 'steel_orm.png'), optimize=True)
    h = streak * .32 + mottle * .10
    dx, dy = np.roll(h, -1, 1) - np.roll(h, 1, 1), np.roll(h, -1, 0) - np.roll(h, 1, 0)
    v = np.stack([-dx * .10, dy * .10, np.ones((n, n))], -1)
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    Image.fromarray(((v * .5 + .5) * 255).round().astype('uint8')).save(os.path.join(OUT, 'steel_normal.png'), optimize=True)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    steel()
    signs()
    side_number('クモハ', '211-5046', 'num_kumoha', True)
    side_number('モハ', '210-5046', 'num_moha')
    side_number('サハ', '211-5003', 'num_saha')
    side_number('クハ', '210-5315', 'num_kuha')
    front_number('5046', 'front_5046')
    front_number('5315', 'front_5315')
    jr('jr_white', (238, 238, 234, 255))
    jr('jr_orange', (214, 92, 30, 255))
    front_number('K20', 'set_k20')
    plain('海', 'depot_kai', 150)
    plain('シン', 'depot_shin', 90)
    boxed('ST', 'mark_st')
    boxed('1', 'mark_1', True)
    boxed('2', 'mark_2', True)
