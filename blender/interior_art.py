"""Draws everything printed inside the saloon into one picture: assets/web/interior/atlas.webp + atlas.json.

    python blender/interior_art.py <font directory>

Advertisements are invented; the map of the stops and the notices are redrawn, not copied from photographs.
Fonts (all SIL OFL): unpack the npm packages @expo-google-fonts/{noto-sans-jp,zen-maru-gothic,dela-gothic-one,
shippori-mincho,biz-udpgothic,mochiy-pop-one} into the font directory. Only the finished picture is kept here.
"""
import glob, json, math, os, random, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'web', 'interior')
SS = 2                                                          # drawn at double size
W, H = 4096, 2304
FD = sys.argv[1] if len(sys.argv) > 1 else ''
NAMES = {'n': 'NotoSansJP_500Medium', 'b': 'NotoSansJP_700Bold', 'k': 'NotoSansJP_900Black', 'l': 'NotoSansJP_300Light', 'm': 'ZenMaruGothic_700Bold',
         'M': 'ZenMaruGothic_900Black', 'd': 'DelaGothicOne_400Regular', 's': 'ShipporiMincho_500Medium', 'S': 'ShipporiMincho_800ExtraBold',
         'u': 'BIZUDPGothic_700Bold', 'p': 'MochiyPopOne_400Regular'}
PATHS = {k: next(iter(glob.glob(os.path.join(FD, '**', v + '.ttf'), recursive=True)), None) for k, v in NAMES.items()}
cache = {}


def F(k, size):
    q = (k, round(size))
    if q not in cache:
        cache[q] = ImageFont.truetype(PATHS[k], q[1])
    return cache[q]


class Art:
    """Canvas in its own units (w x h), drawn at `res` pixels per unit."""
    def __init__(self, w, h, px, bg=(255, 255, 255, 255)):
        self.k = px * SS / w
        self.w, self.h = w, h
        self.im = Image.new('RGBA', (round(w * self.k), round(h * self.k)), bg)
        self.d = ImageDraw.Draw(self.im)

    def _(self, *v):
        return [x * self.k for x in v]

    def rect(self, x, y, w, h, fill=None, r=0, line=None, lw=1):
        b = self._(x, y, x + w, y + h)
        if r:
            self.d.rounded_rectangle(b, r * self.k, fill, line, max(1, round(lw * self.k)) if line else 0)
        else:
            self.d.rectangle(b, fill, line, max(1, round(lw * self.k)) if line else 0)

    def oval(self, x, y, rx, ry=None, fill=None, line=None, lw=1):
        ry = ry or rx
        self.d.ellipse(self._(x - rx, y - ry, x + rx, y + ry), fill, line, max(1, round(lw * self.k)) if line else 0)

    def poly(self, pts, fill):
        self.d.polygon([v * self.k for p in pts for v in p], fill)

    def line(self, pts, fill, lw):
        self.d.line([v * self.k for p in pts for v in p], fill, max(1, round(lw * self.k)), 'curve')

    def text(self, x, y, s, f, size, fill=(30, 30, 30), anchor='la', track=0.0, width=None, stroke=0, sfill=None):
        """width: squeeze the line to this width; track: extra letter spacing in em."""
        ft = F(f, size * self.k)
        sw = round(stroke * self.k)
        if width or track:
            adv = [ft.getlength(c) + track * size * self.k for c in s]
            w = sum(adv) - track * size * self.k
            t = Image.new('L', (max(1, math.ceil(w) + 8 + 2 * sw), math.ceil(size * self.k * 1.5) + 2 * sw), 0)
            td = ImageDraw.Draw(t)
            cx = 4 + sw
            for c, a in zip(s, adv):
                td.text((cx, sw), c, 255, ft, stroke_width=sw)
                cx += a
            if width:
                t = t.resize((max(1, round(width * self.k)), t.height), Image.LANCZOS)
            ax = {'l': 0, 'm': t.width / 2, 'r': t.width}[anchor[0]]
            asc = ft.getmetrics()[0]
            ay = {'a': 0, 'm': size * self.k * .74, 's': asc}[anchor[1]]
            self.im.paste(Image.new('RGBA', t.size, tuple(fill)[:3] + (255,)), (round(x * self.k - ax), round(y * self.k - ay - sw)), t)
            return
        self.d.text((x * self.k, y * self.k), s, fill, ft, anchor, stroke_width=sw, stroke_fill=sfill)

    def vtext(self, x, y, s, f, size, fill=(30, 30, 30), step=1.05):
        for i, c in enumerate(s):
            if c in 'ー（）〜':
                t = Image.new('L', (round(size * self.k * 1.4),) * 2, 0)
                ImageDraw.Draw(t).text((t.width / 2, t.height / 2), c, 255, F(f, size * self.k), 'mm')
                t = t.rotate(-90)
                self.im.paste(Image.new('RGBA', t.size, tuple(fill)[:3] + (255,)), (round(x * self.k - t.width / 2), round((y + (i + .5) * size * step) * self.k - t.height / 2)), t)
            else:
                dx, dy = (size * .06, -size * .06) if c in 'ょゃゅっァィゥェォッャュョ' else (0, 0)
                self.text(x + dx, y + (i + .5) * size * step + dy, c, f, size, fill, 'mm')

    def grad(self, c0, c1, box=None, horizontal=False):
        x, y, w, h = self._(*(box or (0, 0, self.w, self.h)))
        g = Image.linear_gradient('L').resize((max(1, round(w)), max(1, round(h))))
        if horizontal:
            g = Image.linear_gradient('L').rotate(90).resize((max(1, round(w)), max(1, round(h))))
        a, b = Image.new('RGBA', g.size, c0 + (255,)), Image.new('RGBA', g.size, c1 + (255,))
        self.im.paste(Image.composite(b, a, g), (round(x), round(y)))

    def soft(self, draw, blur, op=1.0):
        """Draw on a separate layer, blur it and lay it over the picture."""
        lay = Art.__new__(Art)
        lay.k, lay.w, lay.h = self.k, self.w, self.h
        lay.im = Image.new('RGBA', self.im.size, (0, 0, 0, 0))
        lay.d = ImageDraw.Draw(lay.im)
        draw(lay)
        im = lay.im.filter(ImageFilter.GaussianBlur(blur * self.k))
        if op < 1:
            im.putalpha(im.getchannel('A').point(lambda v: int(v * op)))
        self.im.alpha_composite(im)

    def done(self):
        return self.im.resize((self.im.width // SS, self.im.height // SS), Image.LANCZOS)


items = {}


def put(name, art, alpha=False):
    items[name] = (art.done() if isinstance(art, Art) else art, alpha)


# ---- invented advertisements: 515 x 364 mm sheets -------------------------------------------
PX = 512


def sheet(bg=(255, 255, 255)):
    return Art(515, 364, PX, bg + (255,))


def hills(a, y, amp, col, seed, step=6):
    r = random.Random(seed)
    ph = [(r.uniform(.004, .02), r.uniform(0, 6.3), r.uniform(.3, 1)) for _ in range(5)]
    P = [(x, y - amp * sum(w * math.sin(x * f + p) for f, p, w in ph) / 2) for x in range(0, 516, step)]
    a.poly([(0, 364), *P, (515, P[-1][1]), (515, 364)], col)


def pines(a, y, n, col, seed, h=(30, 60)):
    r = random.Random(seed)
    for _ in range(n):
        x, k = r.uniform(-10, 525), r.uniform(*h)
        b = y + r.uniform(-4, 14)
        for i in range(4):
            a.poly([(x - k * (.10 + .07 * i), b - k * (.72 - .24 * i)), (x, b - k * (1.05 - .22 * i)), (x + k * (.10 + .07 * i), b - k * (.72 - .24 * i))], col)


def ad_autumn():
    a = sheet()
    a.grad((250, 214, 150), (238, 142, 70))
    a.soft(lambda l: l.oval(390, 92, 46, fill=(255, 246, 214, 255)), 10)
    a.oval(390, 92, 32, fill=(255, 250, 230))
    hills(a, 200, 34, (186, 92, 60), 3); hills(a, 236, 30, (150, 60, 44), 5); hills(a, 280, 22, (104, 40, 38), 8)
    pines(a, 330, 60, (58, 26, 30), 2)
    a.vtext(470, 24, '木曽路の秋', 'S', 44, (92, 24, 22), 1.02)
    a.vtext(418, 30, '色づく宿場を歩く', 'S', 19, (92, 24, 22))
    a.rect(0, 318, 515, 46, (252, 247, 236))
    a.text(16, 341, '街道さんぽ きっぷ', 'b', 20, (150, 40, 30), 'lm')
    a.text(500, 341, '10月1日 〜 11月30日', 'b', 16, (60, 40, 36), 'rm')
    return a


def ad_school():
    a = sheet((250, 226, 40))
    a.poly([(300, 0), (515, 0), (515, 364), (230, 364)], (20, 68, 160))
    a.text(18, 20, 'この冬、', 'k', 44, (20, 40, 110))
    a.text(18, 74, '伸びる。', 'k', 74, (214, 30, 40))
    a.text(20, 176, '冬期講習 受付中', 'b', 27, (20, 40, 110))
    a.text(20, 214, '小4 〜 高3 ・ 高卒生', 'b', 19, (20, 40, 110))
    a.rect(20, 254, 190, 40, (214, 30, 40), 6)
    a.text(115, 274, '無料体験 2日間', 'b', 21, (255, 255, 255), 'mm')
    a.text(402, 92, '東濃', 'k', 54, (255, 255, 255), 'mm'); a.text(396, 152, '進学ゼミ', 'k', 38, (255, 255, 255), 'mm')
    for i, s in enumerate(('多治見校', '土岐校', '瑞浪校', '恵那校')):
        a.rect(306 + 94 * (i % 2) - 6 * (i // 2), 214 + 42 * (i // 2), 86, 32, (255, 255, 255), 5)
        a.text(349 + 94 * (i % 2) - 6 * (i // 2), 230 + 42 * (i // 2), s, 'b', 15, (20, 68, 160), 'mm')
    a.text(20, 330, '※この広告は架空のものです', 'n', 10, (90, 90, 40))
    return a


def ad_pottery():
    a = sheet((243, 238, 228))
    r = random.Random(9)
    for i, (x, y, s, c) in enumerate(((118, 214, 92, (76, 104, 96)), (262, 236, 66, (176, 120, 78)), (52, 292, 40, (214, 206, 190)), (196, 300, 36, (54, 66, 84)))):
        a.soft(lambda l: l.oval(x + 8, y + s * .62, s * 1.0, s * .22, (70, 56, 44, 130)), 9)
        a.poly([(x - s * .92, y - s * .28), (x + s * .92, y - s * .28), (x + s * .40, y + s * .60), (x - s * .40, y + s * .60)], c)
        a.oval(x, y - s * .28, s * .92, s * .24, tuple(min(255, v + 34) for v in c))
        a.oval(x, y - s * .25, s * .80, s * .18, tuple(max(0, v - 26) for v in c))
        for _ in range(40):
            q = r.uniform(-.5, .5)
            a.oval(x + q * s, y + r.uniform(-.05, .5) * s, .8, fill=tuple(max(0, v - 40) for v in c))
    a.vtext(468, 22, '器の町へ', 'S', 50, (50, 40, 34), 1.04)
    a.vtext(404, 30, '美濃の窯元めぐり', 'S', 23, (90, 70, 56))
    a.vtext(368, 30, '四十二の窯がひらく二日間', 's', 14, (90, 70, 56))
    a.rect(330, 306, 168, 38, (130, 52, 36)); a.text(414, 325, '11/22（土）・23（日）', 'b', 14, (255, 255, 255), 'mm')
    return a


def ad_clinic():
    a = sheet((232, 245, 248))
    a.grad((214, 238, 244), (246, 252, 252))
    a.text(24, 26, '歯のこと、', 'm', 40, (20, 110, 130)); a.text(24, 74, '後まわしにしていませんか。', 'm', 32, (20, 110, 130))
    a.soft(lambda l: l.oval(410, 214, 70, 74, (120, 170, 180, 120)), 12)
    P = [(352, 160), (372, 138), (396, 142), (410, 148), (424, 142), (448, 138), (468, 160), (464, 200), (452, 232), (444, 268), (430, 270), (422, 236), (410, 226), (398, 236), (390, 270), (376, 268), (368, 232), (356, 200)]
    a.poly(P, (255, 255, 255)); a.line([(372, 160), (378, 152), (392, 154)], (190, 222, 228), 5)
    a.text(24, 150, '駅から歩いて3分', 'b', 20, (50, 70, 78)); a.text(24, 178, '平日は夜8時まで診療', 'b', 20, (50, 70, 78))
    a.rect(0, 296, 515, 68, (20, 110, 130)); a.text(24, 330, 'やまなみ歯科', 'k', 34, (255, 255, 255), 'lm'); a.text(492, 330, '予約は窓口・お電話で', 'n', 15, (220, 240, 244), 'rm')
    return a


def ad_magazine():
    a = sheet((255, 255, 255))
    a.rect(0, 0, 515, 84, (208, 20, 34)); a.text(16, 42, '週刊 中央高原', 'k', 48, (255, 255, 255), 'lm'); a.text(500, 26, '12月 第2週号', 'b', 15, (255, 255, 255), 'rm'); a.text(500, 56, '特別定価 480円', 'b', 15, (255, 240, 120), 'rm')
    for x, s, f, z, c in ((470, '雪の前に行く山の湯', 'k', 27, (20, 20, 20)), (424, '一泊一万円でかなう二十軒', 'b', 18, (208, 20, 34)), (372, '五平餅の味くらべ', 'k', 29, (20, 60, 130)),
                          (328, 'くるみ派か、みそ派か', 'b', 19, (20, 20, 20)), (278, '冬の星空 名所図鑑', 'k', 25, (20, 20, 20)), (236, '写真でたどる峠道', 'b', 20, (90, 90, 90)), (192, '栗きんとん 秋の決算', 'k', 24, (150, 80, 10))):
        a.vtext(x, 98, s, f, z, c, 1.03)
    a.rect(14, 98, 148, 206, (40, 70, 60)); hl = Art(515, 364, PX, (0, 0, 0, 0))
    a.poly([(14, 304), (14, 220), (56, 164), (84, 204), (112, 150), (162, 226), (162, 304)], (226, 234, 236)); a.poly([(14, 304), (14, 262), (70, 226), (120, 262), (162, 240), (162, 304)], (70, 110, 92))
    a.text(88, 122, '木曽', 'S', 30, (255, 255, 255), 'mm')
    a.text(16, 338, '好評発売中', 'k', 24, (208, 20, 34), 'lm')
    return a


def ad_bank():
    a = sheet((255, 250, 240))
    a.oval(120, 176, 98, fill=(255, 214, 90))
    for i, x in enumerate((74, 120, 166)):
        a.rect(x - 16, 236 - 34 * i, 32, 34 * i + 26, (236, 120, 60), 4)
        a.oval(x, 218 - 34 * i, 15, fill=(255, 246, 210), line=(214, 150, 30), lw=3); a.text(x, 218 - 34 * i, '円', 'b', 15, (190, 120, 20), 'mm')
    a.text(238, 44, 'ためる、を', 'M', 38, (120, 60, 20)); a.text(238, 92, 'たのしく。', 'M', 50, (222, 84, 30))
    a.text(240, 168, 'はじめての積立', 'b', 23, (90, 60, 40)); a.text(240, 200, '月々 1,000円から', 'b', 23, (90, 60, 40))
    a.rect(0, 300, 515, 64, (222, 84, 30)); a.text(20, 332, '恵那峡しんきん', 'k', 32, (255, 255, 255), 'lm'); a.text(496, 332, 'お近くの窓口へ', 'b', 17, (255, 255, 255), 'rm')
    return a


def ad_concert():
    a = sheet((16, 20, 44))
    a.grad((18, 22, 60), (70, 26, 70))
    r = random.Random(4)
    for _ in range(150):
        a.oval(r.uniform(0, 515), r.uniform(0, 230), r.uniform(.4, 1.5), fill=(255, 255, 240))
    for i in range(5):
        a.line([(0, 236 + i * 9), (130, 218 + i * 9), (300, 252 + i * 9), (515, 222 + i * 9)], (240, 200, 110), 1.2)
    for x, y in ((64, 252), (128, 236), (198, 262), (262, 244), (340, 268), (414, 238), (470, 256)):
        a.oval(x, y, 8, 6, (250, 220, 140)); a.line([(x + 7, y), (x + 7, y - 40)], (250, 220, 140), 2)
    a.text(26, 26, '星降る夜の', 'S', 34, (250, 226, 160)); a.text(26, 70, '弦楽コンサート', 'S', 52, (255, 246, 220))
    a.text(28, 146, '12月20日（土） 午後6時開演', 'b', 20, (255, 255, 255)); a.text(28, 176, '瑞浪 みどりホール', 'b', 20, (255, 255, 255))
    a.text(28, 326, '全席自由 一般 2,500円 ・ 高校生以下 1,000円', 'n', 16, (230, 220, 240))
    return a


def ad_onsen():
    a = sheet((226, 236, 238))
    a.grad((198, 216, 226), (240, 244, 242))
    hills(a, 170, 40, (150, 172, 182), 12); hills(a, 206, 30, (108, 136, 144), 14); pines(a, 250, 44, (64, 92, 92), 7)
    a.soft(lambda l: [l.oval(90 + 90 * i, 250 - 20 * (i % 2), 60, 30, (255, 255, 255, 220)) for i in range(5)], 14)
    a.rect(0, 262, 515, 102, (86, 128, 128)); a.soft(lambda l: [l.oval(x, 268, 34, 7, (150, 190, 188, 255)) for x in range(20, 515, 60)], 6)
    a.poly([(0, 364), (0, 330), (90, 300), (170, 326), (230, 364)], (74, 74, 72)); a.poly([(320, 364), (380, 316), (460, 308), (515, 324), (515, 364)], (88, 86, 82))
    a.vtext(56, 26, '湯けむりに、', 'S', 32, (40, 54, 60)); a.vtext(108, 52, 'ほどける。', 'S', 36, (40, 54, 60))
    a.text(494, 40, '木曽福島・昼神・下呂', 'S', 21, (40, 54, 60), 'rm'); a.text(494, 72, '冬の湯めぐり手形', 'S', 30, (150, 40, 40), 'rm')
    a.text(494, 104, '三湯で 1,800円', 'b', 18, (40, 54, 60), 'rm')
    return a


def ad_house():
    a = sheet((255, 255, 255))
    a.grad((172, 216, 240), (232, 246, 250), (0, 0, 515, 250)); a.rect(0, 226, 515, 24, (126, 176, 96))
    a.poly([(70, 142), (190, 72), (310, 142)], (92, 66, 54)); a.rect(88, 142, 204, 90, (246, 240, 228)); a.rect(200, 172, 46, 60, (140, 92, 60)); a.rect(108, 164, 62, 40, (170, 210, 226), line=(255, 255, 255), lw=4)
    a.poly([(286, 160), (366, 112), (446, 160)], (70, 78, 92)); a.rect(300, 160, 132, 72, (226, 230, 232)); a.rect(320, 176, 40, 34, (170, 210, 226), line=(255, 255, 255), lw=3)
    a.text(18, 268, '山の見える暮らし、はじめよう。', 'k', 27, (50, 80, 40)); a.text(18, 312, 'モデルハウス公開中　神領・坂下', 'b', 18, (70, 70, 70))
    a.rect(382, 308, 118, 38, (50, 120, 60), 5); a.text(441, 327, '中津の家工房', 'b', 16, (255, 255, 255), 'mm')
    return a


def ad_museum():
    a = sheet((240, 236, 226))
    a.rect(0, 0, 230, 364, (32, 60, 72))
    for i in range(9):
        a.oval(115, 182, 100 - 11 * i, fill=((222, 150, 70) if i % 2 else (240, 226, 190)))
    a.poly([(115, 82), (150, 182), (115, 282), (80, 182)], (32, 60, 72)); a.oval(115, 182, 18, fill=(222, 80, 50))
    a.text(256, 40, '文様の旅', 'S', 54, (32, 60, 72)); a.text(258, 112, '織と器にみる かたちの記憶', 'S', 18, (90, 80, 70))
    a.line([(258, 150), (492, 150)], (32, 60, 72), 1.4)
    a.text(258, 166, '会期', 'b', 15, (150, 90, 40)); a.text(300, 164, '10.11 [土] — 1.18 [日]', 'b', 18, (32, 60, 72))
    a.text(258, 196, '休館', 'b', 15, (150, 90, 40)); a.text(300, 194, '月曜日・年末年始', 'b', 17, (32, 60, 72)); a.text(258, 226, '観覧', 'b', 15, (150, 90, 40)); a.text(300, 224, '一般 900円', 'b', 17, (32, 60, 72))
    a.text(258, 318, '春日井 文化の森美術館', 'S', 22, (32, 60, 72))
    return a


def ad_market():
    a = sheet((255, 255, 255))
    for i in range(18):
        a.poly([(257, 170), (257 + 500 * math.cos(i * math.pi / 9), 170 + 500 * math.sin(i * math.pi / 9)), (257 + 500 * math.cos((i + .5) * math.pi / 9), 170 + 500 * math.sin((i + .5) * math.pi / 9))], (255, 232, 120))
    a.text(257, 74, '冬の大市', 'd', 84, (214, 24, 30), 'mm', stroke=5, sfill=(255, 255, 255))
    a.text(257, 146, '産地直送 とれたて市場', 'k', 27, (20, 90, 50), 'mm')
    for x, c, t in ((74, (230, 120, 30), 'みかん'), (196, (240, 240, 236), '大根'), (318, (60, 130, 60), '白菜'), (440, (180, 40, 40), 'りんご')):
        a.oval(x, 226, 42, fill=c, line=(255, 255, 255), lw=4); a.text(x, 288, t, 'k', 20, (40, 40, 40), 'mm')
    a.rect(0, 312, 515, 52, (20, 90, 50)); a.text(257, 338, '毎週土・日　朝9時から　高蔵寺ひろば', 'b', 21, (255, 255, 255), 'mm')
    return a


def ad_coffee():
    a = sheet((58, 38, 30))
    a.soft(lambda l: l.oval(140, 190, 128, 118, (110, 74, 52, 255)), 30)
    a.oval(140, 208, 104, 98, (240, 234, 224)); a.oval(140, 204, 80, 75, (250, 247, 240)); a.oval(140, 204, 70, 65, (92, 54, 34)); a.oval(132, 198, 42, 34, (190, 138, 92)); a.oval(132, 196, 24, 18, (226, 190, 146))
    a.line([(238, 176), (262, 172), (268, 204), (244, 224)], (240, 234, 224), 11)
    a.text(286, 54, '朝の一杯が、', 's', 30, (246, 234, 214)); a.text(286, 96, '一日を決める。', 's', 30, (246, 234, 214))
    a.text(288, 172, '珈琲 山鳩', 'S', 42, (230, 180, 110)); a.text(288, 240, '自家焙煎　モーニング 7:00 〜 11:00', 'n', 13, (230, 220, 206)); a.text(288, 264, '千種・大曽根・多治見', 'n', 15, (230, 220, 206))
    return a


def ad_run():
    a = sheet((0, 150, 170))
    a.poly([(0, 364), (0, 250), (515, 130), (515, 364)], (0, 96, 130)); a.poly([(0, 364), (0, 318), (515, 230), (515, 364)], (246, 246, 246))
    for i, x in enumerate((276, 348, 424)):
        y, c = 190 - 17 * i, ((250, 210, 40), (240, 90, 60), (255, 255, 255))[i]
        a.oval(x + 12, y - 62, 10, fill=(60, 40, 34)); a.line([(x + 8, y - 48), (x, y - 14)], c, 17); a.line([(x, y - 12), (x + 24, y + 8), (x + 14, y + 36)], (40, 44, 60), 9); a.line([(x, y - 12), (x - 14, y + 14), (x - 38, y + 12)], (40, 44, 60), 9)
        a.line([(x + 6, y - 44), (x + 26, y - 28), (x + 38, y - 42)], (120, 84, 66), 7); a.line([(x + 4, y - 44), (x - 16, y - 34), (x - 14, y - 16)], (120, 84, 66), 7)
    a.text(18, 24, '木曽川', 'k', 56, (255, 255, 255)); a.text(18, 92, 'リバーマラソン', 'k', 36, (255, 230, 60)); a.text(20, 150, '3月8日（日）号砲', 'b', 22, (255, 255, 255))
    a.text(18, 320, 'ランナー募集　先着 4,000名', 'k', 25, (0, 96, 130)); return a


def ad_safety():
    a = sheet((255, 244, 200))
    a.text(257, 48, '自転車も、のれば車両。', 'M', 40, (30, 80, 150), 'mm')
    for x in (150, 300):
        a.oval(x, 236, 54, line=(40, 40, 46), lw=7); a.oval(x, 236, 6, fill=(40, 40, 46))
    a.line([(150, 236), (196, 162), (270, 162), (300, 236)], (220, 60, 50), 8); a.line([(196, 162), (222, 236), (270, 162)], (220, 60, 50), 8); a.line([(222, 236), (150, 236)], (220, 60, 50), 8)
    a.line([(270, 162), (262, 134), (290, 128)], (40, 40, 46), 7); a.line([(196, 162), (190, 142)], (40, 40, 46), 7); a.line([(172, 140), (208, 140)], (40, 40, 46), 9)
    a.text(384, 128, '左側通行', 'k', 25, (30, 80, 150)); a.text(384, 166, '夜はライト', 'k', 25, (30, 80, 150)); a.text(384, 204, 'ヘルメット', 'k', 25, (30, 80, 150))
    a.rect(0, 314, 515, 50, (30, 80, 150)); a.text(257, 339, '中央線沿線 交通安全をすすめる会', 'b', 20, (255, 255, 255), 'mm'); return a


ADS = [ad_autumn, ad_school, ad_pottery, ad_clinic, ad_magazine, ad_bank, ad_concert, ad_onsen, ad_house, ad_museum, ad_market, ad_coffee, ad_run, ad_safety]

# ---- notices of the railway, redrawn in the same manner -------------------------------------
JO = (240, 118, 30)


def notice(title, lines, col, foot='東海旅客鉄道株式会社'):
    a = sheet((255, 255, 255))
    a.rect(0, 0, 515, 74, col); a.text(18, 37, title, 'k', 31, (255, 255, 255), 'lm')
    for i, (s, f, z, c) in enumerate(lines):
        a.text(20, 94 + sum(q[2] * 1.5 for q in lines[:i]), s, f, z, c)
    a.rect(0, 332, 515, 32, (244, 244, 242)); a.text(500, 348, foot, 'b', 13, (70, 70, 70), 'rm')
    return a


def notice_ic():
    a = notice('ICカードのご利用エリアについて', [('エリアをまたがるご利用はできません。', 'b', 25, (30, 30, 30)), ('エリアの外の駅では自動精算ができないため、', 'n', 17, (50, 50, 50)), ('お降りの駅で現金によりご精算ください。', 'n', 17, (50, 50, 50))], (20, 90, 160))
    a.rect(20, 208, 475, 106, (255, 236, 70), 6)
    a.text(257, 238, 'エリアの外まで乗り越された場合は、', 'k', 21, (30, 30, 30), 'mm'); a.text(257, 278, '係員にお申し出ください。', 'k', 27, (200, 20, 20), 'mm'); return a


def notice_area():
    a = notice('TOICA ご利用いただける区間', [('同じエリアの中の駅どうしでご利用になれます。', 'b', 18, (40, 40, 40))], (30, 120, 190))
    r = [(40, 260), (118, 226), (196, 238), (274, 206), (352, 218), (430, 180), (480, 172)]
    a.soft(lambda l: l.line(r, (140, 200, 236, 255), 74), 6, .8); a.line(r, (30, 100, 170), 7); a.line([(196, 238), (214, 172), (268, 140)], JO, 7); a.line([(196, 238), (182, 300)], (90, 150, 60), 7)
    for (x, y), s in zip(r, ('大垣', '岐阜', '名古屋', '大府', '岡崎', '豊橋', '')):
        a.oval(x, y, 7, fill=(255, 255, 255), line=(30, 30, 30), lw=2.5); a.text(x, y + 22, s, 'b', 15, (30, 30, 30), 'mm')
    a.text(284, 136, '中津川', 'b', 15, (30, 30, 30), 'lm'); a.text(200, 306, '桑名', 'b', 15, (30, 30, 30), 'lm'); return a


def notice_manner():
    a = notice('車内マナーにご協力ください', [], (0, 140, 110))
    for i, (s, t) in enumerate((('優先席付近では', '混雑時は電源をお切りください'), ('お荷物は', '前にかかえるか荷棚へ'), ('通話は', 'ご遠慮ください'))):
        x = 92 + 166 * i
        a.oval(x, 164, 62, fill=(226, 244, 238), line=(0, 140, 110), lw=4)
        a.text(x, 246, s, 'b', 17, (30, 30, 30), 'mm'); a.text(x, 274, t, 'n', 11.4, (60, 60, 60), 'mm')
    a.rect(76, 126, 32, 62, (60, 66, 76), 5); a.rect(80, 132, 24, 44, (190, 220, 236)); a.line([(56, 200), (130, 128)], (214, 30, 40), 8)
    a.oval(252, 134, 14, fill=(60, 66, 76)); a.rect(238, 150, 28, 50, (60, 66, 76), 8); a.rect(262, 156, 30, 36, (236, 130, 40), 6)
    a.oval(414, 146, 20, fill=(60, 66, 76)); a.poly([(438, 150), (462, 132), (462, 176), (438, 160)], (236, 130, 40)); a.line([(396, 202), (470, 122)], (214, 30, 40), 8); return a



# ---- map of the stops over the doors ---------------------------------------------------------
# "停車駅ご案内" (stops of each kind of train) in the Nagoya area, one line per kind of train. The arrangement (which line runs where, distances between
# stations, places of title, legend, line names and notes) is measured from N2 (K9 set); colours of the kinds of train and stops
# from N12, station numbers from N11. What the photograph does not show (Kansai line, small print) is a reconstruction.
KIND = {'t': ('特別快速', (244, 190, 20)), 's': ('新快速', (240, 120, 30)), 'k': ('快速', (30, 100, 190)), 'q': ('区間快速', (40, 150, 80)), 'f': ('普通', (44, 44, 48))}
TOKAIDO = ('米原 醒ケ井 近江長岡 柏原 関ケ原 垂井 大垣 穂積 西岐阜 岐阜 木曽川 尾張一宮 稲沢 清洲 枇杷島 名古屋 尾頭橋 金山 熱田 笠寺 大高 南大高 共和 大府 逢妻 刈谷 野田新町 東刈谷 三河安城 安城 西岡崎 岡崎 相見 幸田 '
           '三ケ根 三河塩津 蒲郡 三河三谷 三河大塚 愛知御津 西小坂井 豊橋 二川 新所原 鷲津 新居町 弁天島 舞阪 高塚 浜松').split()
CHUO = '鶴舞 千種 大曽根 新守山 勝川 春日井 神領 高蔵寺 定光寺 古虎渓 多治見 土岐市 瑞浪 釜戸 武並 恵那 美乃坂本 中津川'.split()
KANSAI = '八田 春田 蟹江 永和 弥富 長島 桑名 朝日 富田 富田浜 四日市 南四日市 河原田 河曲 加佐登 井田川 亀山'.split()
TAKETOYO = '尾張森岡 緒川 石浜 東浦 亀崎 乙川 半田 東成岩 武豊'.split()
EVERY_WEST, EVERY_EAST = set(TOKAIDO[:10]), set(TOKAIDO[41:])                                   # all trains call at every station west of Gifu and east of Toyohashi
CORE = {'尾張一宮', '名古屋', '金山', '刈谷', '安城', '岡崎', '蒲郡'} | EVERY_WEST | EVERY_EAST
STOPS = {'t': CORE, 's': CORE | {'大府'}, 'k': CORE | {'大府', '共和'}, 'q': CORE | {'大府', '共和'} | set(TOKAIDO[31:42]), 'f': set(TOKAIDO)}
SOME = {'t': {'幸田'}, 's': {'幸田', '三河三谷'}, 'k': {'幸田', '三河三谷', '稲沢'}, 'q': set(), 'f': set()}   # some trains call


def route_map():
    a = Art(1035, 250, 3040, (250, 250, 247, 255))
    INK_ = (36, 36, 40)
    X = {n: 33 + 18.2 * i for i, n in enumerate(TOKAIDO[:16])}                     # Maibara 33 ... Nagoya 306
    X |= {'尾頭橋': 337} | {n: 368 + 25 * i for i, n in enumerate(TOKAIDO[17:24])}        # Kanayama 368, Obu 518
    X |= {n: 518 + 18.83 * i for i, n in enumerate(TOKAIDO[23:42])}                              # Toyohashi 857, Hamamatsu 1001
    X |= {n: X['豊橋'] + 18.0 * (i + 1) for i, n in enumerate(TOKAIDO[42:])}
    WEST, EAST, W = {k: 66 + 7 * i for i, k in enumerate('tskqf')}, {k: 113 + 7 * i for i, k in enumerate('tskqf')}, 3.6
    xn = X['名古屋']
    col = lambda k: KIND[k][1]

    def dot(x, y, k, some=False):
        if some:
            a.poly([(x, y - 3), (x + 3.2, y), (x, y + 3), (x - 3.2, y)], INK_); a.poly([(x, y - 2), (x + 2.2, y), (x, y + 2), (x - 2.2, y)], (255, 255, 255))
        else:
            a.oval(x, y, 2.7, fill=INK_); a.oval(x, y, 1.9, fill=(255, 255, 255))

    def name(x, y, s, num='', big=False, up=False):
        z = 7.6 if big else 6.5
        L = len(s) * z * 1.03
        if num:
            yy = y - 6 if up else y
            a.rect(x - 6.4, yy, 12.8, 5.4, INK_, 1.2)
            a.text(x, yy + 2.8, num, 'b', 4.1, (255, 255, 255), 'mm')
        a.vtext(x, y - 8 - L if up else y + 7, s, 'b' if big else 'n', z, INK_, 1.03)
    # Kansai line: from Nagoya down and to the left
    kz = {n: 288 - 15.9 * i for i, n in enumerate(KANSAI)}
    for i, k in enumerate('kqf'):
        y = 172 + 7 * i
        a.line([(xn - 6 + 6 * i, WEST['f']), (xn - 6 + 6 * i, y - 7), (xn - 13 + 6 * i, y), (kz['亀山'], y)], col(k), W)
        for n, x in kz.items():
            if k == 'f' or n in ('桑名', '四日市') or KANSAI.index(n) > 10 or (k == 'q' and n not in ('八田', '春田', '永和', '長島')):
                dot(x, y, k)
    for i, (n, x) in enumerate(kz.items()):
        name(x, 191, n, f'CJ{i + 1:02d}', n in ('桑名', '四日市', '亀山'))
    # Chuo line: leaves Nagoya level, climbs after Kanayama
    cz = {n: 475 + 20.6 * i for i, n in enumerate(CHUO)}
    for i, k in enumerate('kf'):
        y0, y1 = 84 + 8 * i, 37 + 8 * i
        a.line([(xn, y0), (378 + 2 * i, y0), (469 + 2 * i, y1), (cz['中津川'], y1)], col(k), W + .4)
        dot(368, y0, k)
        for n, x in cz.items():
            if k == 'f' or n not in ('新守山', '神領', '定光寺', '古虎渓'):
                dot(x, y1, k)
    for i, (n, x) in enumerate(cz.items()):
        name(x, 50, n, f'CF{i + 2:02d}', n in ('千種', '高蔵寺', '多治見', '瑞浪', '中津川'))
    name(368, 78, '金山', 'CF01', True, True)
    # Taketoyo line: down to the right from Obu
    tz = {n: 590 + 17.9 * i for i, n in enumerate(TAKETOYO)}
    for i, k in enumerate('qf'):
        y = 187 + 7 * i
        a.line([(X['大府'] + 3 - 6 * i, EAST['q'] + 7 * i), (X['大府'] + 3 - 6 * i, 163 + 5 * i), (570 - 3 * i, y), (tz['武豊'], y)], col(k), W)
        for x in tz.values():
            dot(x, y, k)
    for i, (n, x) in enumerate(tz.items()):
        name(x, 199, n, f'CE{i + 1:02d}', n in ('半田', '武豊'))
    # Tokaido line; it steps down between Nagoya and Kanayama
    for i, k in enumerate('fqkst'):
        a.line([(X['米原'], WEST[k]), (xn + 6, WEST[k]), (xn + 15, WEST[k] + 8), (xn + 21, EAST[k] - 8), (xn + 30, EAST[k]), (X['浜松'], EAST[k])], col(k), W + .6)
    a.line([(X['大垣'], WEST['t'] - 1), (X['大垣'] - 10, 55), (100, 55)], col('f'), W)          # branch to Mino-Akasaka
    for n, x in (('荒尾', 121), ('美濃赤坂', 102)):
        dot(x, 55, 'f'); a.text(x, 47.5, n, 'n', 5.0 if n == '荒尾' else 4.6, INK_, 'mm')
    for n, x in X.items():
        for k in 'tskqf':
            if n in STOPS[k] or n in SOME[k]:
                dot(x, (EAST if x > xn + 10 else WEST)[k], k, n not in STOPS[k])
        if n == '名古屋':
            continue
        i = 83 - TOKAIDO.index(n)
        up = n == '大府'
        name(x, EAST['t'] - 5 if up else (EAST if x > xn else WEST)['f'] + 5, n, f'CA{i:02d}', n in ('米原', '大垣', '岐阜', '金山', '大府', '岡崎', '豊橋', '浜松', '刈谷', '蒲郡'), up)
    a.rect(xn - 5.5, 61, 11, 38, (255, 255, 255), 5, INK_, 1.5)                          # Nagoya: one sign across all lines
    a.vtext(xn, 65, '名古屋', 'b', 9.2, INK_, 1.12)
    for i, t in enumerate(('CA68', 'CF00', 'CJ00')):
        a.rect(xn - 7.4, 39.5 + 6.6 * i, 14.8, 5.9, INK_, 1.2); a.text(xn, 42.5 + 6.6 * i, t, 'b', 4.6, (255, 255, 255), 'mm')
    # title, legend, names of the lines, small print
    a.text(21, 9.5, '停車駅ご案内', 'k', 14.2, INK_, track=.10)
    a.text(22, 31, 'Stops by type of train', 'n', 6.4, INK_)
    for i, k in enumerate('tskqf'):
        y = 30 + 5.8 * i
        a.line([(155, y), (175, y)], col(k), 3.4); dot(165, y, k); a.text(180, y, KIND[k][0], 'b', 5.2, INK_, 'lm')
    a.poly([(216, 27.7), (218.5, 30), (216, 32.3), (213.5, 30)], (255, 255, 255)); a.line([(216, 27.5), (218.7, 30), (216, 32.5), (213.3, 30), (216, 27.5)], INK_, .7); a.text(222, 30, '一部の列車が停車', 'n', 4.8, INK_, 'lm')

    def label(x, y, ja, en, to, code, c, dy=12):
        a.text(x, y, ja, 'b', 9, INK_, 'lm'); a.text(x + 9 * len(ja) + 6, y + .6, en, 'n', 6, (90, 90, 92), 'lm')
        a.rect(x + .5, y + dy - 4.6, 11.6, 9.2, c, 1.4); a.text(x + 6.3, y + dy + .2, code, 'b', 6.4, (255, 255, 255), 'mm'); a.text(x + 16, y + dy, to, 'n', 5.6, INK_, 'lm')
    label(845, 31, '中央線', 'Chūō Line', '塩尻方面', 'CF', (0, 93, 133)); label(748, 206, '武豊線', 'Taketoyo Line', '東海道線へ直通の列車があります', 'CE', (146, 92, 62), -13)
    label(332, 193, '関西線', 'Kansai Line', '', 'CJ', (0, 165, 133)); label(925, 88, '東海道線', 'Tōkaidō Line', '', 'CA', (243, 129, 38))
    for i, t in enumerate(('時間帯により、停車駅や行先が異なる列車があります。', 'くわしくは駅の時刻表をご覧ください。')):
        a.text(1014, 219 + 9 * i, t, 'n', 5.0, (70, 70, 72), 'rm')
    import lettering
    m = lettering.jr_mark(1.8)
    m = m.crop(m.getbbox()); w = round(25 * a.k); m = m.resize((w, round(w * m.height / m.width)), Image.LANCZOS)
    a.im.paste(Image.new('RGBA', m.size, INK_ + (255,)), (round(986 * a.k), round(14 * a.k)), m)
    return a


def ad_frame():
    a = sheet((252, 250, 246))
    a.rect(0, 0, 515, 14, (222, 104, 60)); a.rect(0, 350, 515, 14, (222, 104, 60))
    a.text(257, 66, '毎日の電車に、', 'M', 34, (60, 56, 52), 'mm'); a.text(257, 116, '街のお知らせを。', 'M', 42, (206, 84, 44), 'mm')
    for i, (s, x, y) in enumerate((('中吊り', 92, 196), ('窓の上', 92, 262), ('車端の額', 422, 196), ('扉の横', 422, 262))):
        a.rect(x - 62, y - 18, 124, 36, (255, 238, 226), 8, (222, 104, 60), 2); a.text(x, y, s, 'b', 18, (120, 60, 36), 'mm')
    a.rect(182, 176, 150, 104, None, 14, (120, 116, 110), 4); a.rect(198, 194, 44, 40, (206, 224, 232), 4); a.rect(272, 194, 44, 40, (206, 224, 232), 4); a.rect(248, 190, 18, 88, (214, 210, 202)); a.rect(192, 250, 48, 18, (170, 60, 66), 4); a.rect(274, 250, 48, 18, (170, 60, 66), 4)
    a.text(257, 316, '車内広告のご案内   中央ひだまり企画', 'b', 17, (70, 66, 62), 'mm')
    return a


# ---- stickers -----------------------------------------------------------------------------
def clear(w, h, px):
    return Art(w, h, px, (255, 255, 255, 0))


def small():
    a = clear(94, 110, 250)                                     # opening the doors by hand (N9, N4-09, N6-14); the small print is a reconstruction
    a.rect(0, 0, 94, 110, (240, 237, 228), 7); a.rect(0, 0, 94, 20, (178, 26, 34), 7); a.rect(0, 14, 94, 20, (178, 26, 34))
    a.text(38, 13, '非常用', 'b', 15, (250, 246, 242), 'mm', track=.12); a.text(38, 27, 'EMERGENCY USE ONLY', 'b', 7.4, (250, 246, 242), 'mm', width=70)
    a.line([(83, 6), (83, 22)], (250, 246, 242), 2.6); a.line([(77.5, 18), (83, 24.5), (88.5, 18)], (250, 246, 242), 2.6)
    for i, (t, f, z, c) in enumerate((('この下のハンドルを手前に引けば', 'n', 6.0, 60), ('ドアは手で開けられます。', 'n', 6.0, 60), ('PULL THE HANDLE.', 'b', 4.0, 90), ('THE DOORS CAN THEN BE OPENED MANUALLY.', 'b', 4.0, 90),
                                      ('みだりに車外に出ることは危険です。', 'n', 6.0, 60), ('係員の指示があった場合には', 'n', 6.0, 60), ('それに従ってください。', 'n', 6.0, 60))):
        a.text(5.5, 41.5 + 10 * i, t, f, z, (c, c - 4, c - 8), 'lm', width=(82, 60, 44, 80, 82, 70, 58)[i])
    put('emergency', a, True)
    a = Art(236, 38, 620, (238, 236, 226, 255))                 # "use the centre door" (N9, N4-10)
    a.poly([(8, 15), (20, 7), (20, 23)], (214, 34, 30)); a.rect(19, 12, 8, 6, (214, 34, 30))
    a.text(34, 13, '点灯中は、中央のドアをご利用下さい。', 'b', 10.4, (40, 40, 42), 'lm', width=194); a.text(8, 30, 'PLEASE USE CENTER DOOR, WHILE SIDE LAMP IS ON.', 'b', 7.4, (40, 40, 42), 'lm', width=220)
    put('use_centre_door', a)
    for i in range(1, 25):
        a = clear(24, 24, 56); a.oval(12, 12, 11.4, fill=(250, 250, 246)); a.text(12, 12.4, str(i), 'b', 13 if i < 10 else 11.5, (40, 40, 40), 'mm'); put(f'num_{i}', a, True)
    for i in range(1, 5):
        a = clear(28, 28, 64); a.oval(14, 14, 12.6, line=(40, 40, 42), lw=1.5); a.text(14, 14.2, str(i), 'b', 17, (40, 40, 42), 'mm'); put(f'door_{i}', a, True)
    for side in 'lr':
        a = clear(86, 115, 230)                                 # "mind the doors" on the door glass: a hand pointing the way the leaf moves (N9, N4-09)
        a.rect(0, 0, 86, 115, (168, 208, 194), 8.5); a.rect(1.8, 1.8, 82.4, 111.4, (222, 235, 228), 7)
        a.text(43, 15, 'ドアにご注意!', 'k', 12.4, (188, 30, 38), 'mm', width=75); a.text(43, 25.5, 'MIND THE DOORS', 'b', 5, (188, 30, 38), 'mm')
        G, D = (92, 164, 146), (222, 235, 228)
        f = (lambda x: x) if side == 'l' else (lambda x: 86 - x)
        box = lambda x0, y0, x1, y1, c, r: a.rect(min(f(x0), f(x1)), y0, abs(x1 - x0), y1 - y0, c, r)
        a.poly([(f(3), 53), (f(17), 40), (f(17), 66)], (196, 30, 36)); a.poly([(f(11), 53), (f(17.4), 47), (f(17.4), 59)], D)
        a.poly([(f(46), 47), (f(58), 41), (f(84.2), 41), (f(84.2), 82), (f(56), 82), (f(46), 72)], G)
        box(9.5, 48.6, 56, 57.2, G, 4.2)                        # pointing finger and the folded ones
        for k in range(3):
            box(30.5 + 1.5 * k, 60 + 8.2 * k, 56, 67 + 8.2 * k, G, 3.4)
        a.line([(f(33), 58.6), (f(52), 58.6), (f(57), 54), (f(66), 54)], D, 1.1)
        a.text(43, 97, '指をはさまないように', 'b', 6.6, (70, 128, 112), 'mm', width=62); a.text(43, 105.5, 'ご注意ください', 'b', 5.4, (70, 128, 112), 'mm')
        put(f'mind_door_{side}', a, True)
    Bl, Wh = (30, 46, 78), (240, 242, 244)
    a = clear(82, 83, 180)
    a.rect(0, 0, 82, 83, Bl, 3)
    a.oval(37, 14, 6, fill=Wh); a.line([(37, 23), (38, 46), (56, 46), (62, 64), (70, 62)], Wh, 6.4); a.line([(38, 33), (54, 33)], Wh, 5)
    a.d.arc(a._(17, 33, 57, 73), 60, 262, Wh, round(5 * a.k)); put('wheelchair', a, True)
    a = clear(68, 65, 160)
    a.rect(0, 0, 68, 65, Bl, 3)
    a.oval(44, 10, 5, fill=Wh); a.poly([(40, 17), (50, 17), (51, 38), (54, 57), (48, 57), (45, 41), (41, 57), (35, 57), (39, 38)], Wh); a.line([(41, 21), (33, 32), (25, 32)], Wh, 3.6)
    a.poly([(10, 26), (15, 26), (19, 38), (30, 38), (27, 46), (13, 46)], Wh); a.oval(18, 22, 4, fill=Wh); a.line([(25, 32), (29, 40)], Wh, 2.6); a.oval(14, 53, 4, line=Wh, lw=2.4); a.oval(26, 53, 4, line=Wh, lw=2.4); put('pram', a, True)
    a = Art(142, 130, 300, (206, 230, 172, 255))                # escape ladder (N9, N4-06, N5-05)
    a.text(71, 38, '避難用', 'k', 38, (46, 62, 44), 'mm', width=120); a.text(71, 90, 'はしご', 'k', 38, (46, 62, 44), 'mm', width=112); put('ladder', a)
    a = clear(120, 120, 300)                                    # no smoking, in a dark blue frame (N6-14, N4-07, N4-12)
    a.rect(0, 0, 120, 120, (236, 234, 224), 11); a.rect(1.5, 1.5, 117, 117, None, 9.5, (30, 46, 66), 5)
    a.rect(33, 61, 41, 7.4, (34, 36, 50)); a.rect(76, 61, 3, 7.4, (34, 36, 50)); a.rect(80.4, 61, 3, 7.4, (34, 36, 50))
    for dx in (0, 5):
        a.line([(77 + dx, 57), (77 + dx, 52), (74 + dx, 48), (68 + dx, 46), (64 + dx, 42), (64 + dx, 37), (60 + dx, 34)][::1], (34, 36, 50), 2)
    a.oval(60, 60, 41, line=(178, 40, 36), lw=8); a.line([(33, 33), (87, 87)], (178, 40, 36), 7.4); put('no_smoking', a, True)
    a = clear(115, 68, 300)                                     # the seat heater (N6-14, N6-12); the small print is a reconstruction
    a.rect(0, 0, 115, 68, (240, 237, 228), 4); a.poly([(17.5, 14), (32, 45), (3, 45)], (34, 34, 34)); a.poly([(17.5, 19), (28.6, 43), (6.4, 43)], (236, 176, 30))
    a.rect(16, 26, 3, 9.4, (34, 34, 34), 1); a.oval(17.5, 39, 1.8, fill=(34, 34, 34))
    for i, t in enumerate(('暖房中は座席の下が', '熱くなる場合がありますので', 'ご注意ください。')):
        a.text(38, 13 + 9 * i, t, 'n', 6.0, (70, 68, 64), 'lm', width=(52, 72, 42)[i])
    a.text(38, 48, 'Please take care, area under seat', 'n', 4.3, (90, 88, 84), 'lm', width=70); a.text(38, 55, 'may be hot when heater running.', 'n', 4.3, (90, 88, 84), 'lm', width=68); put('warn_heater', a, True)
    # priority seats: printed on film stuck to the windows, clear between the figures (N6-14, N4-05, N5-06)
    Or, Ye, Fi = (206, 88, 22), (250, 168, 34), (250, 250, 246)
    a = clear(380, 212, 640)
    a.rect(0, 0, 380, 160, Or, 9); a.rect(4, 47, 372, 109, (232, 240, 238, 120), 5)
    a.text(10, 23, '優先席', 'k', 25, Fi, 'lm'); a.text(12, 41, 'Priority Seat', 'b', 5.6, Fi, 'lm', track=.22)
    a.text(92, 27, 'おゆずりください。みなさまのやさしい心づかいをお願いします。', 'b', 10.4, Fi, 'lm', width=280); a.text(92, 40, 'Your kindness is greatly appreciated.', 'b', 6, Fi, 'lm', width=142)
    a.rect(0, 167, 380, 45, Or, 7); a.rect(24, 173, 8, 32, Fi, 1.5); a.rect(37, 173, 12, 32, Fi, 2); a.oval(63, 189, 13, 16, fill=Fi); a.text(63, 183, '混雑時', 'b', 6.4, Or, 'mm'); a.text(63, 193, 'OFF', 'k', 10, Or, 'mm')
    a.text(86, 184, '優先席付近では、混雑時には携帯電話の電源をお切りください。', 'b', 10.6, Fi, 'lm', width=270); a.text(86, 200, 'When crowded, please turn off your mobile phone near the priority seats.', 'b', 6, Fi, 'lm', width=262)
    for k in range(5):                                          # with a stick, hurt, expecting, with a child, old
        X = lambda v, k=k: 14 + 74 * k + v
        a.oval(X(20), 66, 7.4, fill=Ye); a.rect(X(6), 126, 40, 6, Ye, 2)
        lean = (0, 0, 0, 0, 3)[k]
        a.poly([(X(12), 76), (X(27 + lean), 76), (X((31, 31, 34, 31, 42)[k]), 100), (X((30, 30, 32, 30, 40)[k]), 114), (X(50), 114), (X(50), 124), (X(11), 124)], Ye)
        a.line([(X(46), 119), (X(53), 148)], Ye, 9)
        if k < 2:
            a.line([(X(24), 84), (X(34), 98), (X(48), 98)], Ye, 5.4)
        if k == 0:
            a.line([(X(47), 98), (X(48), 94), (X(53), 94), (X(54), 100), (X(56), 148)], Ye, 2)
        if k == 1:
            a.line([(X(50), 80), (X(64), 80)], Ye, 3.4); a.line([(X(52), 82), (X(54), 112), (X(57), 148)], Ye, 2.2); a.line([(X(62), 82), (X(60), 112), (X(57), 148)], Ye, 2.2); a.line([(X(53), 100), (X(61), 100)], Ye, 2.2)
        if k == 2:
            a.oval(X(25), 94, 3.4, fill=(150, 80, 90)); a.oval(X(30.4), 94, 3.4, fill=(150, 80, 90)); a.poly([(X(21.8), 95.4), (X(33.6), 95.4), (X(27.7), 103)], (150, 80, 90))
        if k == 3:
            a.oval(X(42), 80, 5.4, fill=Ye); a.poly([(X(36), 88), (X(47), 88), (X(47), 112), (X(34), 112)], Ye); a.line([(X(26), 86), (X(34), 104), (X(44), 104)], Ye, 4.6)
    put('priority_window', a, True)
    a = clear(100, 100, 200)                                    # mother with child, as on the badge (N6-14)
    a.oval(50, 50, 49.5, fill=(178, 172, 170)); a.oval(37, 38, 19.5, fill=(226, 150, 148)); a.oval(63, 38, 19.5, fill=(226, 150, 148)); a.poly([(18, 44), (82, 44), (50, 78)], (226, 150, 148))
    a.oval(65, 45, 15.5, fill=(246, 214, 186)); a.d.pieslice(a._(48, 27, 82, 57), 185, 355, (52, 62, 108)); a.oval(65, 46, 13.6, fill=(246, 214, 186)); a.oval(79, 34, 4.4, fill=(52, 62, 108))
    a.oval(38, 58, 11, fill=(250, 226, 204)); a.d.arc(a._(30, 44, 46, 60), 200, 330, (120, 84, 60), round(1.6 * a.k))
    for x, y in ((60, 47), (70, 47), (34, 59), (42, 59)):
        a.d.arc(a._(x - 2.4, y - 2, x + 2.4, y + 2.4), 10, 170, (70, 50, 46), round(1.1 * a.k))
    for i, t in enumerate('おなかに赤ちゃんがいます'):
        q = math.radians(152 - 11.3 * i); x, y = 50 + 41.5 * math.cos(q), 50 + 41.5 * math.sin(q)
        g = Image.new('L', (round(12 * a.k),) * 2, 0); ImageDraw.Draw(g).text((g.width / 2, g.height / 2), t, 255, F('b', 8.2 * a.k), 'mm'); g = g.rotate(90 - math.degrees(q), Image.BICUBIC)
        a.im.paste(Image.new('RGBA', g.size, (60, 50, 50, 255)), (round(x * a.k - g.width / 2), round(y * a.k - g.height / 2)), g)
    put('baby_badge', a, True)
    a = clear(196, 72, 440)                                     # where to look up delays (N6-14, N2, N4-09); right half partly reconstructed
    a.rect(0, 0, 196, 72, (236, 232, 224), 5); a.rect(0, 0, 196, 14, (232, 110, 26), 5); a.rect(0, 8, 196, 12, (232, 110, 26)); a.text(98, 11, '現在の運行情報はJR東海HPをご覧ください', 'b', 9.6, (252, 248, 242), 'mm', width=182)
    a.rect(6, 25, 58, 10, (250, 249, 246), 0, (110, 108, 104), .7); a.text(35, 30, 'JR東海　運行情報', 'b', 6.4, (50, 50, 52), 'mm'); a.rect(66, 25, 18, 10, (112, 110, 108)); a.text(75, 30, '検索', 'b', 6.2, (240, 240, 238), 'mm')
    a.rect(6, 38, 58, .8, (130, 128, 124)); a.text(6, 46, 'スマートフォン等でリアルタイムで', 'b', 6, (56, 54, 54), 'lm', width=80); a.text(6, 54.5, 'ご確認いただけます。', 'b', 6, (56, 54, 54), 'lm', width=52)
    a.text(98, 30, 'JR東海公式 運行情報', 'b', 7.6, (50, 50, 52), 'lm', width=88); a.text(98, 45, '列車に遅れ等があった時に、', 'b', 6, (56, 54, 54), 'lm', width=70); a.text(98, 53, 'スマートフォン等にお知らせします。', 'b', 6, (56, 54, 54), 'lm', width=90)
    a.rect(98, 61, 84, 1.3, (150, 146, 142)); a.rect(98, 64.6, 60, 1.3, (150, 146, 142)); put('service_info', a, True)
    Rd = (190, 30, 44)
    a = Art(92, 100, 240, (246, 243, 236, 255))                 # label of the emergency call unit (N5-11); wording from context, only the layout can be read
    a.rect(0, 0, 92, 27, Rd, 3); a.rect(0, 12, 92, 15, Rd); a.text(46, 9, '非常通報装置', 'k', 11, (250, 244, 240), 'mm', track=.12); a.text(46, 20.5, 'EMERGENCY CALL', 'b', 6.2, (250, 244, 240), 'mm')
    for i, s in enumerate(('緊急のときは、下の', 'ボタンを強く押して', 'ください。', '乗務員と話すことが', 'できます。')):
        a.text(7, 37 + 13 * i, s, 'b', 8.4, Rd, 'lm')
    put('sos_label', a)

    def press(a, x, y, k):
        """Hand with a finger on a button."""
        W = (250, 246, 240)
        a.poly([(x + k * u, y + k * v) for u, v in ((-3, 12), (-13, 2), (-9.5, -1.5), (-5, 2), (-5, -13), (-.5, -13), (-.5, -4), (9, -2), (12, 2), (10, 12))], W)
        a.oval(x - 2.75 * k, y - 13 * k, 2.25 * k, fill=W); a.line([(x + k * (-2.75 + 6 * math.cos(t)), y - k * (14 + 5 * math.sin(t))) for t in (-.3, .4, 1.1, 1.7, 2.4, 3.1, 3.5)], W, 1.5 * k)
    a = Art(94, 152, 300, (222, 226, 190, 255))                 # pointer to the call unit: arrow above, SOS below (N5-11, N14-07)
    a.poly([(20, 16), (62, 16), (52, 27), (42, 27), (72, 60), (62, 69), (31, 36), (31, 47), (20, 58)], (52, 58, 56))
    a.rect(0, 79, 94, 73, Rd); a.text(47, 96, 'SOS', 'k', 27, (250, 246, 240), 'mm', track=.06); press(a, 48, 131, 1.35); put('sos_sign', a)
    a = Art(78, 77, 260, (250, 246, 240, 255))                  # the same sign inside the dark window
    a.rect(2, 2, 74, 73, Rd, 4); a.text(39, 19, 'SOS', 'k', 24, (250, 246, 240), 'mm', track=.06); press(a, 40, 53, 1.2); put('sos_inner', a)
    a = Art(191, 55, 400, (244, 246, 240, 255))                 # on the glass of the cab door; the wording is a reconstruction
    a.rect(2, 2, 187, 51, None, 3, (70, 130, 110), 1.8); a.text(95, 19, '乗務員室につき 関係者以外の', 'b', 12.4, (40, 70, 62), 'mm'); a.text(95, 37, '立入りをお断りします', 'b', 12.4, (40, 70, 62), 'mm'); put('cab_notice', a)


def ends():
    """Small signs of the car ends and the toilet (N4-05, N4-07, N14-05). Wordings that cannot be read in the photographs are reconstructions."""
    a = Art(107, 181, 240, (248, 247, 242, 255))                # record of cleaning in its holder
    a.text(53, 14, '清 掃 記 入 表', 'b', 9.5, (50, 50, 54), 'mm')
    for i in range(9):
        a.line([(8, 30 + 16 * i), (99, 30 + 16 * i)], (150, 150, 152), .8)
    for x in (8, 32, 56, 78, 99):
        a.line([(x, 30), (x, 158)], (150, 150, 152), .8)
    for i, s in enumerate(('月日', '作業', '時刻', '印')):
        a.text((20, 44, 67, 88)[i], 38, s, 'n', 6.6, (60, 60, 64), 'mm')
    r = random.Random(4)
    for i in range(5):
        for x in (20, 44, 67):
            a.line([(x - 7 + 3 * k, 54 + 16 * i + r.uniform(-3, 3)) for k in range(5)], (60, 70, 120), .9)
        a.oval(88, 54 + 16 * i, 4.6, line=(190, 50, 50), lw=.9)
    put('record_card', a)
    a = Art(71, 137, 180, (250, 248, 240, 255))                 # on the leaf of the gangway door
    a.poly([(35.5, 5), (55, 37), (16, 37)], (30, 30, 30)); a.poly([(35.5, 10), (51, 35), (20, 35)], (250, 200, 20)); a.rect(34, 18, 3, 9, (30, 30, 30)); a.oval(35.5, 31, 1.8, fill=(30, 30, 30))
    a.text(35.5, 49, '通行注意', 'k', 12.5, (206, 40, 36), 'mm'); a.text(35.5, 60, 'CAUTION', 'b', 6.4, (206, 40, 36), 'mm')
    for i, s in enumerate(('走行中の車両間の', '通行は、ゆれますの', 'でご注意ください。', '扉は必ずお閉めくだ', 'さい。')):
        a.text(6, 74 + 9 * i, s, 'n', 6.5, (50, 50, 50), 'lm')
    for i in range(3):
        a.rect(6, 117 + 5 * i, (58, 54, 34)[i], 1.6, (130, 128, 124))
    put('end_door', a)
    a = clear(120, 57, 240)                                     # pointer to the extinguisher
    a.line([(26, 8), (26, 46)], (120, 34, 40), 4.4); a.line([(12, 32), (26, 48), (40, 32)], (120, 34, 40), 4.4)
    a.rect(62, 2, 54, 53, (186, 26, 34), 2); a.rect(80, 18, 18, 31, (255, 255, 255), 5); a.rect(86, 10, 6, 9, (255, 255, 255)); a.line([(89, 12), (103, 8)], (255, 255, 255), 3); a.line([(84, 14), (74, 22), (73, 34)], (255, 255, 255), 2.4)
    put('extinguisher_sign', a, True)
    a = Art(118, 320, 150, (150, 20, 24, 255))                  # label round the extinguisher
    a.rect(34, 6, 50, 34, (236, 240, 232), 1.5); a.rect(34, 6, 50, 9, (40, 140, 90), 1.5); a.text(59, 10.6, '合格', 'b', 6, (255, 255, 255), 'mm')
    for i in range(4):
        a.rect(38, 19 + 5 * i, (42, 36, 40, 26)[i], 1.8, (90, 110, 100))
    a.oval(59, 112, 25, fill=(24, 24, 26)); a.text(59, 106, '粉末', 'k', 13, (240, 240, 240), 'mm'); a.text(59, 119, '10型', 'b', 9, (240, 240, 240), 'mm')
    a.text(59, 156, '消火器', 'k', 22, (250, 246, 240), 'mm')
    a.rect(22, 176, 74, 58, (246, 240, 234), 1.5); a.text(59, 184, '使 用 方 法', 'b', 7.4, (190, 30, 34), 'mm')
    for i in range(3):
        a.oval(35 + 24 * i, 208, 9.6, fill=(255, 255, 255), line=(190, 30, 34), lw=1.6); a.text(35 + 24 * i, 208, str(i + 1), 'b', 10, (60, 60, 60), 'mm'); a.rect(26 + 24 * i, 222, 18, 2, (130, 120, 118)); a.rect(26 + 24 * i, 227, 14, 2, (130, 120, 118))
    a.rect(22, 238, 74, 20, (246, 206, 40), 1); a.text(59, 248, '火元に向ける', 'b', 8, (40, 40, 40), 'mm')
    a.rect(22, 262, 74, 48, (246, 240, 234), 1.5)
    for i in range(8):
        a.rect(27, 267 + 5.2 * i, (62, 58, 64, 50, 60, 64, 46, 30)[i], 1.7, (140, 132, 130))
    put('extinguisher_label', a)
    a = Art(80, 85, 200, (24, 40, 84, 255))                     # toilet: man and woman in white on navy
    Wh = (240, 242, 244)
    a.oval(24, 18, 7, fill=Wh); a.rect(14, 28, 20, 26, Wh, 4); a.rect(16, 48, 7, 28, Wh); a.rect(25, 48, 7, 28, Wh)
    a.oval(57, 18, 7, fill=Wh); a.poly([(51, 28), (63, 28), (71, 58), (43, 58)], Wh); a.rect(49, 56, 6.4, 20, Wh); a.rect(58.6, 56, 6.4, 20, Wh); a.rect(39.5, 10, 1.4, 66, Wh)
    put('toilet_sign', a)
    a = Art(110, 330, 160, (250, 249, 244, 255))
    a.rect(0, 0, 110, 40, (228, 116, 50)); a.text(55, 20, 'お手洗い', 'k', 18, (255, 255, 255), 'mm')
    a.text(55, 62, 'ご使用中は', 'k', 15.5, (204, 50, 40), 'mm'); a.text(55, 84, 'かならずカギを', 'k', 13.6, (204, 50, 40), 'mm'); a.text(55, 105, 'お掛けください', 'k', 13.6, (204, 50, 40), 'mm'); a.text(55, 121, 'PLEASE LOCK THE DOOR', 'b', 6.8, (120, 60, 50), 'mm')
    a.line([(10, 134), (100, 134)], (160, 158, 150), 1)
    for i, s in enumerate(('停車中のご使用は', 'ご遠慮ください。', '非常の時は、中の', 'ボタンを押して', 'ください。')):
        a.text(12, 150 + 17 * i, s, 'n', 11.4, (50, 50, 52), 'lm')
    a.oval(55, 268, 30, fill=(255, 255, 255), line=(206, 30, 36), lw=5); a.rect(36, 264, 30, 7, (40, 40, 42)); a.line([(35, 247), (76, 289)], (206, 30, 36), 5); a.text(55, 314, '便所内も禁煙です', 'b', 11, (50, 50, 52), 'mm')
    put('toilet_notice', a)


def car_number():
    """The number over the cab wall, in the outlines of the side numbers."""
    import lettering
    for car, kana, num in (('kuha210-5315', 'クハ', '210-5315'), ('kumoha211-5046', 'クモハ', '211-5046'), ('moha210-5046', 'モハ', '210-5046'), ('saha211-5003', 'サハ', '211-5003')):
        m = lettering.side_number(kana, num, scale=.5)
        m = m.crop(m.getbbox())
        m = m.resize((round(70 * m.width / m.height), 70), Image.LANCZOS)
        im = Image.new('RGBA', (m.width + 8, 78), (28, 32, 62, 0))
        im.putalpha(Image.new('L', im.size, 0)); im.paste(Image.new('RGBA', m.size, (28, 32, 62, 255)), (4, 4), m)
        put('car_number_' + car, im, True)


def pack(name='atlas', W=W, H=H, ground=(236, 232, 220, 0)):
    im = Image.new('RGBA', (W, H), ground)
    at, sky = {}, [0] * (W // 4)                                # height already used, in columns of 4 pixels
    for key, (p, alpha) in sorted(items.items(), key=lambda q: (-q[1][0].height, -q[1][0].width, q[0])):
        n = math.ceil((p.width + 3) / 4)
        y, c = min((max(sky[i:i + n]), i) for i in range(len(sky) - n + 1))
        if y + p.height + 3 > H:
            raise SystemExit('the atlas is full: ' + key)
        sky[c:c + n] = [y + math.ceil((p.height + 3) / 4) * 4] * n
        x = 4 * c
        for dx, dy in ((0, 0), (2, 0), (0, 2), (2, 2)):        # a repeated edge keeps the mip levels clean
            im.paste(p, (x + dx, y + dy))
        im.paste(p, (x + 1, y + 1))
        at[key] = [x + 1, y + 1, p.width, p.height, int(alpha)]
    os.makedirs(OUT, exist_ok=True)
    im.save(os.path.join(OUT, name + '.webp'), quality=88, method=6)
    json.dump({'size': [W, H], 'items': dict(sorted(at.items()))}, open(os.path.join(OUT, name + '.json'), 'w'), ensure_ascii=False, indent=0)
    print('ATLAS', len(at), 'pictures, used height', max(sky), os.path.getsize(os.path.join(OUT, name + '.webp')) // 1024, 'KB')
    return im


if __name__ == '__main__':
    for i, f in enumerate(ADS):
        put(f'ad_{i + 1}', f())
    for f in (notice_ic, notice_area, notice_manner, route_map, ad_frame):
        put(f.__name__, f())
    small()
    ends()
    car_number()
    pack()
