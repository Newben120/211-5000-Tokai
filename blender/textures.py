"""Draws the vehicle lettering used as decals. Run with any Python that has Pillow.

Car numbers and markings come from the outlines in lettering.py. IPA Gothic is used only for the
placeholder destination signs of the offline renders.
"""
import math, os, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lettering

OUT = os.path.join(os.path.dirname(__file__), '..', 'assets', 'textures')
IPA = '/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf'


def arc(cx, cy, rx, ry, a0, a1, n=24):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def save(im, name):
    im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
    im.save(os.path.join(OUT, name + '.png'), optimize=True)


INK, WHITE, PLATE = (24, 24, 26), (232, 233, 227), (24, 26, 30)


def ink(mask, name, col=INK):
    """Lettering with transparent surroundings."""
    im = Image.new('RGBA', mask.size, col + (0,))
    im.putalpha(mask)
    im.save(os.path.join(OUT, name + '.png'), optimize=True)


def plate(num, name):
    """Opaque number plate that sits on the panel behind the windscreen."""
    m = lettering.cab_plate(num)
    im = Image.new('RGB', m.size, PLATE)
    im.paste(Image.new('RGB', m.size, WHITE), (0, 0), m)
    im.save(os.path.join(OUT, name + '.png'), optimize=True)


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
    ink(lettering.side_number('クモハ', '211-5046', True, .5), 'num_kumoha')
    ink(lettering.side_number('モハ', '210-5046', scale=.5), 'num_moha')
    ink(lettering.side_number('サハ', '211-5003', scale=.5), 'num_saha')
    ink(lettering.side_number('クハ', '210-5315', scale=.5), 'num_kuha')
    plate('5046', 'front_5046')
    plate('5315', 'front_5315')
    jr('jr_white', (238, 238, 234, 255))
    jr('jr_orange', (214, 92, 30, 255))
    ink(lettering.set_mark(.6), 'set_k20', (238, 238, 234))
    ink(lettering.depot(.6), 'depot')
    ink(lettering.ats_mark(1.6), 'mark_atspt')
    ink(lettering.corner_mark(1, 1.6), 'mark_1')
    ink(lettering.corner_mark(2, 1.6), 'mark_2')
