"""Underfloor equipment, authored directly in contract axes (not cab-forward like body.py).

Positions come from R1 (square-on side views of LL17, whose 5041 cars are of the same 2nd batch as
the two 5046 cars of K20), M4/M5 and camera poses solved on the oblique photos of I1 and M1; see each
device's `source`, `confidence` and `note` properties. Heights read from R1 were corrected by +0.012 m
near the car side and about +0.035 m near the middle (the camera stood below the rails).
confidence describes the device's existence and position. Fittings on a device whose close-up
is not available (note says 細部は推定) follow the style of the photographed boxes.

z ranges listed as empty in GAPS have no usable evidence and are left empty on purpose.
"""
import math, os, sys
import bpy
from mathutils import Matrix
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lib'))
from core import Build, node

FLOOR = 1.03                      # body underside between the side sills
TOP = FLOOR + .004                # parts fixed to the underside are let in by 4 mm
PAINT, LIGHT, DARK = 'mat_paint_underfloor', 'mat_paint_skirt', 'mat_mesh_dark'
CAST, ALU, STEEL = 'mat_steel_cast', 'mat_aluminium', 'mat_stainless_dull'
CP, RUB = 'mat_paint_aircon', 'mat_rubber'
OWN = {'mat_porcelain_insulator': ((.42, .35, .27), 0, .35), 'mat_label_tan': ((.36, .25, .16), .1, .6), 'mat_paint_red': ((.55, .03, .02), 0, .45),
       'mat_paint_beige': ((.215, .19, .165), .1, .62), 'mat_paint_darkgrey': ((.052, .055, .058), .1, .65)}
GRID = 'mat_paint_beige'

# The converter row is on the sea side: K1 (Moha 210-5047, M1), I1 221l and k12 show it there.
MOHA_ROW_SIDE = -1

GAPS = {
    'kumoha': ['主制御器 CS57A がどの箱かは不明', '奥まった機器の左右位置'],
    'moha': ['蓄電池箱がどの箱かは不明', '奥まった機器の左右位置'],
    'saha': ['海側 z 1.6..5.2', '山側 全体 (側面が判別できる写真なし)'],
    'kuha': ['便所用機器 (5041番台には便所がない)', '水タンクと汚物処理装置の区別'],
}


def _materials():
    for n, (col, metal, rough) in OWN.items():
        if n not in bpy.data.materials:
            m = bpy.data.materials.new(n)
            m.use_nodes = True
            p = m.node_tree.nodes['Principled BSDF']
            p.inputs['Base Color'].default_value = (*col, 1)
            p.inputs['Metallic'].default_value = metal
            p.inputs['Roughness'].default_value = rough


# ---- small fittings: s is the side (+1 / -1), x arguments are distances from the centreline ----
def text(b, s, x, y, z, h, string, material, t=.0015):
    """Raised lettering readable from side s, centred at (y, z)."""
    cu = bpy.data.curves.new('_t', 'FONT')
    cu.body, cu.size, cu.extrude, cu.resolution_u = string, h * 1.38, t, 2
    cu.align_x, cu.align_y = 'CENTER', 'CENTER'
    o = bpy.data.objects.new('_t', cu)
    bpy.context.scene.collection.objects.link(o)
    import bmesh
    bm = bmesh.new()
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    bm.from_mesh(me)
    bpy.data.objects.remove(o)
    bpy.data.curves.remove(cu)
    b.add(bm, material, Matrix(((0, 0, s, s * x), (0, 1, 0, y), (-s, 0, 0, z), (0, 0, 0, 1))))


def bolt(b, s, x, y, z, r=.009, h=.008, material=CAST):
    b.cyl((s * (x + h / 2), y, z), r, h, 'x', material, 6)


def hbolts(b, pts, r=.012, h=.012, material=CAST):
    """Bolt heads seen from below at (x, y, z)."""
    for x, y, z in pts:
        b.cyl((x, y - h / 2, z), r, h, 'y', material, 6)


def hinge(b, s, x, y, z, l=.13, material=PAINT):
    """Strap hinge: knuckle along z at y with a strap running down the door."""
    b.cyl((s * (x + .008), y, z), .011, .055, 'z', material, 10)
    b.box((s * (x + .007), y - l / 2, z), (.012, l, .034), material, .003, 1)
    bolt(b, s, x + .012, y - l * .45, z, .007, .005)
    bolt(b, s, x + .012, y - l * .8, z, .007, .005)


def latch(b, s, x, y, z, h=.115, material=PAINT):
    """Draw latch: base plate, box handle and keeper."""
    b.box((s * (x + .003), y, z), (.008, h * 1.12, .044), material, .002, 1)
    b.box((s * (x + .021), y + h * .06, z), (.030, h * .78, .030), STEEL, .006, 1)
    b.cyl((s * (x + .024), y - h * .40, z), .008, .040, 'z', CAST, 8)


def arc_latch(b, s, x, y, z, right=False):
    """Door lock along the lower edge: round flange, index plate above it, lever to one side."""
    k = -s if right else s                                      # +z is the reader's right on side -1
    b.cyl((s * (x + .003), y, z), .044, .008, 'x', PAINT, 18)
    b.cyl((s * (x + .013), y, z), .017, .022, 'x', CAST, 10)
    b.rod((s * (x + .022), y - .004, z), (s * (x + .022), y - .006, z + k * .100), .0065, STEEL, 8)
    A = [math.radians(18 + 21 * i) for i in range(6)]           # index plate over the quarter above the lever
    pts = [(z + k * .064 * math.cos(a), y + .064 * math.sin(a)) for a in A] + [(z + k * .046 * math.cos(a), y + .046 * math.sin(a)) for a in A[::-1]]
    b.prism(pts, 'x', *sorted((s * (x - .001), s * (x + .009))), ALU)
    for a in range(4):
        q = math.pi / 4 + math.pi / 2 * a
        bolt(b, s, x + .007, y + .033 * math.sin(q), z + .033 * math.cos(q), .006, .004)


def round_lock(b, s, x, y, z):
    """Bolted flange with a square key, as on the ATS-PT door."""
    b.cyl((s * (x + .004), y, z), .043, .010, 'x', STEEL, 20)
    b.cyl((s * (x + .012), y, z), .020, .012, 'x', STEEL, 14)
    b.box((s * (x + .022), y, z), (.012, .022, .022), ALU, .003, 1)
    for k in range(6):
        a = math.pi / 6 + math.pi * k / 3
        bolt(b, s, x + .008, y + .032 * math.sin(a), z + .032 * math.cos(a), .006, .005, ALU)


def plate(b, s, x, y, z, w, h, material='mat_label_tan', t=.003):
    b.box((s * (x + t / 2 - .0005), y, z), (t + .001, h, w), material)


def hanger(b, x, z, y, w=.07, d=.06):
    """Bracket between the underside and a box top at y, two bolts in the foot."""
    if FLOOR - y > .05:
        b.box((x, (TOP + y - .02) / 2, z), (.008, TOP - y + .02, w), PAINT)
        b.box((x, (TOP + y - .02) / 2, z), (d, TOP - y + .02, .008), PAINT)
    b.box((x, TOP - .005, z), (d + .03, .012, w + .05), PAINT, .002, 1)
    hbolts(b, [(x + k * (d / 2 + .002), TOP - .010, z + j * w * .42) for k, j in ((1, 1), (-1, -1))], .010, .011)


def gland(b, p, d, r=.020):
    """Cable gland on a face at p looking along d ('x', 'y', 'z')."""
    b.cyl(p, r * 1.45, .016, d, CAST, 6)
    b.cyl(p, r * 1.15, .034, d, CAST, 12)


def cable(b, p, dx, r=.014, y=TOP, material=RUB):
    """Cable leaving a gland at p horizontally by dx and rising into the floor."""
    x, y0, z = p
    gland(b, (x, y0, z), 'x', r)
    b.tube([(x, y0, z), (x + dx, y0, z), (x + dx, y, z)], r, material, 8, bend=.07)
    b.cyl((x + dx, FLOOR - .006, z), r * 1.5, .012, 'y', CAST, 10)


def cabinet(b, s, xf, xb, y0, y1, z0, z1, material=PAINT, hang=True, cables=(), rib=True):
    """Welded box: shell, drip lip, bottom frame seen from below, hangers and cables at the back."""
    xc, d, zc, w = (xf + xb) / 2, xf - xb, (z0 + z1) / 2, z1 - z0
    b.box((s * xc, (y0 + y1) / 2, zc), (d, y1 - y0, w), material, .007, 1)
    b.box((s * (xc + .005), y1 - .006, zc), (d + .022, .014, w + .012), material, .003, 1)
    if rib:
        for z in (z0 + .02, z1 - .02):                          # angle frame and stiffener under the bottom plate
            b.box((s * xc, y0 - .007, z), (d - .02, .016, .028), material)
        for x in (xf - .022, xb + .022):
            b.box((s * x, y0 - .006, zc), (.028, .014, w - .07), material)
        for i in range(max(1, int(w / .55))):
            z = z0 + w * (i + 1) / (max(1, int(w / .55)) + 1)
            b.box((s * xc, y0 - .005, z), (d - .06, .012, .022), material)
            b.cyl((s * (xc - d * .2), y0 - .006, z - .10), .014, .016, 'y', CAST, 6)
    if hang:
        n = 2 if w < 1.3 else 3
        for i in range(n):
            z = z0 + .07 + (w - .14) * i / (n - 1) if n > 1 else zc
            for x in (xf - .06, xb + .06):
                hanger(b, s * x, z, y1)
    for zz, yy in cables:
        cable(b, (s * (xb - .004), yy, zz), -s * .055)


def door(b, s, xf, y0, y1, z0, z1, hinges=(), latches=(), latch_y=None, material=PAINT, t=.012, strap=.13):
    """Raised door panel standing off the shell by a shadow joint."""
    b.box((s * (xf + .001), (y0 + y1) / 2, (z0 + z1) / 2), (.004, y1 - y0 - .014, z1 - z0 - .014), DARK)
    b.box((s * (xf + .004 + t / 2), (y0 + y1) / 2, (z0 + z1) / 2), (t, y1 - y0, z1 - z0), material, .003, 1)
    x = xf + .004 + t
    for z in hinges:
        hinge(b, s, x, y1 + .004, z, strap, material)
    for z in latches:
        latch(b, s, x, latch_y if latch_y else (y0 + y1) / 2, z, material=material)
    return x


def louvres(b, s, x, y0, y1, z, w, n, material=PAINT):
    """Pressed louvres: hood wedges with a dark slot below each."""
    p = (y1 - y0) / n
    for i in range(n):
        y = y0 + p * (i + .5)
        b.box((s * (x + .0005), y - p * .22, z), (.003, p * .32, w * .96), DARK)
        b.prism([(s * (x - .001), y + p * .36), (s * (x - .001), y - p * .12), (s * (x + .013), y - p * .12)], 'z', z - w / 2, z + w / 2, material)


def lattice(b, s, x, y0, y1, z0, z1, rows, cols, material, depth=.006):
    """Perforated field with real depth: bars and slats over a dark recess."""
    h, w = y1 - y0, z1 - z0
    for i in range(1, rows):
        b.box((s * x, y0 + h * i / rows, (z0 + z1) / 2), (depth, h / rows * .42, w), material)
    for i in range(1, cols):
        b.box((s * x, (y0 + y1) / 2, z0 + w * i / cols), (depth * .8, h, w / cols * .40), material)


def frame(b, s, x, y0, y1, z0, z1, holes, material, t=.008):
    """Flat plate split into strips around rectangular holes stacked in y: (y0, y1, z0, z1)."""
    holes = sorted(holes)
    ys = [y0] + [v for q in holes for v in q[:2]] + [y1]
    for a, c in zip(ys[::2], ys[1::2]):
        if c - a > 1e-4:
            b.box((s * x, (a + c) / 2, (z0 + z1) / 2), (t, c - a, z1 - z0), material)
    for a, c, l, r in holes:
        b.box((s * x, (a + c) / 2, (z0 + l) / 2), (t, c - a, l - z0), material)
        b.box((s * x, (a + c) / 2, (r + z1) / 2), (t, c - a, z1 - r), material)


def reservoir(b, x, y, z0, z1, r, drain=1, straps=2, material=PAINT):
    """Dished-end air reservoir along z with weld beads, strap hangers and drain cock."""
    n, l = 7, r * .45
    prof = [(r * math.sin(math.pi / 2 * i / n), -l * math.cos(math.pi / 2 * i / n)) for i in range(n + 1)]
    L = z1 - z0 - 2 * l
    prof += [(r, .012), (r + .003, .018), (r, .024), (r, L - .024), (r + .003, L - .018), (r, L - .012)]
    prof += [(p, L - h) for p, h in prof[n::-1]]
    prof = [(0 if p < 1e-6 else p, h) for p, h in prof]
    b.lathe(prof, (x, y, z0 + l), 'z', material, 28)
    for i in range(straps):
        z = z0 + l + L * (i + .5) / straps
        b.lathe([(r + .001, -.02), (r + .006, -.02), (r + .006, .02), (r + .001, .02), (r + .001, -.02)], (x, y, z), 'z', material, 28)
        for k in (1, -1):
            b.box((x + k * (r + .012), (y + TOP) / 2, z), (.010, TOP - y, .036), material)
            b.box((x + k * (r + .020), TOP - .005, z), (.055, .012, .06), material, .002, 1)
            hbolts(b, [(x + k * (r + .030), TOP - .010, z)], .010)
    zc = z0 + (z1 - z0) * .5
    b.cyl((x, y - r - .010, zc), .014, .030, 'y', CAST, 8)      # drain cock with lever
    b.cyl((x, y - r - .034, zc), .009, .022, 'y', 'mat_copper', 8)
    b.box((x + drain * .022, y - r - .030, zc), (.050, .006, .012), CAST)
    b.tube([(x, y, z1 - .004), (x, y, z1 + .05), (x, TOP, z1 + .05)], .012, CAST, 8, bend=.05)
    b.cyl((x, y, z1 + .008), .020, .022, 'z', CAST, 6)


# ---- named devices ------------------------------------------------------------------------
def ats_pt(b, s, z0, z1, y0=.31, xf=1.24, xb=.62):
    """ATS-PT cabinet from the M6 close-ups: side plates cut back at the top, hinged light-grey door."""
    zc, w = (z0 + z1) / 2, z1 - z0
    for z in (z0 + .006, z1 - .006):
        b.prism([(s * xb, y0), (s * xf, y0 - .010), (s * xf, .80), (s * (xf - .055), .955), (s * (xf - .055), TOP), (s * xb, TOP)],
                'z', z - .005, z + .005, PAINT)
        for x, y in ((xf - .17, .93), (xf - .36, .93), (xf - .17, .70), (xf - .36, .70)):
            b.cyl((s * x, y, z + (.008 if z > zc else -.008)), .010, .010, 'z', CAST, 6)
    b.box((s * (xf + xb - .03) / 2, (y0 + .90) / 2 + .004, zc), (xf - xb - .05, .90 - y0 - .012, w - .026), PAINT)
    b.box((s * (xf - .075), .955, zc), (.012, .13, w - .024), PAINT)                 # recessed header
    b.box((s * (xf + xb) / 2, .985, zc), (xf - xb - .16, .05, w - .03), PAINT)
    x = xf - .022
    b.prism([(s * (x - .055), .895), (s * x, .80), (s * x, y0 + .012), (s * (x + .012), y0 + .012), (s * (x + .012), .803), (s * (x - .045), .902)],
            'z', z0 + .020, z1 - .020, LIGHT)                                        # door, cranked at the top
    b.box((s * (x + .004), y0 + .020, zc), (.022, .014, w - .045), LIGHT)
    for f in (.22, .78):
        z = z0 + w * f
        b.cyl((s * (xf - .058), .908, z), .012, .055, 'z', CAST, 10)
        b.prism([(s * (xf - .060), .900), (s * (xf - .010), .806), (s * (xf - .010), .765), (s * (xf - .003), .765), (s * (xf - .003), .810), (s * (xf - .052), .905)],
                'z', z - .018, z + .018, PAINT)
        round_lock(b, s, x + .012, y0 + .062, z)
    for f in (.10, .90):
        b.cyl((s * (xf - .064), .945, z0 + w * f), .009, .014, 'x', 'mat_copper', 6)
    plate(b, s, xf - .069, .950, z0 + w * .56, .062, .034, 'mat_label_tan')
    plate(b, s, xf - .069, .938, z0 + w * .43, .042, .008, ALU)
    yl = y0 + (.80 - y0) * .54
    plate(b, s, x + .012, yl, zc + .01, .215, .058)
    text(b, s, x + .0150, yl, zc + .01, .034, 'ATS-PT', 'mat_paint_black')
    zz = z1 + .020                                                                   # door stay on the +z plate
    b.cyl((s * (xf - .09), y0 + .20, zz), .011, .18, 'y', STEEL, 10)
    b.cyl((s * (xf - .09), y0 + .30, zz), .016, .024, 'y', STEEL, 10)
    b.rod((s * (xf - .09), y0 + .30, zz), (s * (xf - .09), y0 + .345, zz), .005, ALU, 8)
    for y in (y0 + .12, y0 + .27):
        b.box((s * (xf - .09), y, z1 + .009), (.03, .02, .024), STEEL)
    for k in (.18, .34, .50):
        cable(b, (s * (xb - .004), .84, z0 + w * k + .06), -s * .06, .013)
    for x in (xb + .08, xf - .15):
        for f in (.14, .86):
            hbolts(b, [(s * x, y0 + .002, z0 + w * f)], .011, .010)


def resistor(b, s, z0, z1, y0, y1, xf=1.16, xb=.58):
    """One hanging resistor frame: slotted front, open elements inside, porcelain hangers (M6, M4)."""
    w, zc = z1 - z0, (z0 + z1) / 2
    side, small = max(.030, w * .105), w < .25
    top = .055 if small else .100
    ym = y0 + (y1 - y0) * (.50 if small else .465)
    holes = [(y0 + .040, ym - .014, z0 + side, z1 - side), (ym + .014, y1 - top, z0 + side, z1 - side)]
    frame(b, s, xf - .004, y0, y1, z0, z1, holes, GRID)
    cols = max(6, int(round((w - 2 * side) / .0145)))
    for a, c, l, r in holes:
        lattice(b, s, xf - .005, a, c, l, r, 7 if small else 8, cols, GRID)
    for z in (z0 + .003, z1 - .003):
        b.box((s * (xf + xb) / 2, (y0 + y1) / 2, z), (xf - xb - .016, y1 - y0, .006), GRID)
    b.box((s * (xf + xb) / 2, y1 - .003, zc), (xf - xb - .016, .006, w - .012), GRID)
    b.box((s * (xb + .004), (y0 + y1) / 2, zc), (.008, y1 - y0, w - .012), GRID)
    n = max(2, int(w / .055))                                   # elements, visible through the slots and from below
    for i in range(n):
        z = z0 + .03 + (w - .06) * (i + .5) / n
        b.box((s * ((xf + xb) / 2 - .012), (y0 + y1) / 2 - .01, z), (xf - xb - .10, y1 - y0 - .09, .010), CAST)
    for x in (xf - .10, xb + .10):
        b.cyl((s * x, y0 + .05, zc), .008, w - .012, 'z', 'mat_porcelain', 8)
    for x in (xf - .03, (xf + xb) / 2, xb + .03):               # angles under the open bottom
        b.box((s * x, y0 + .004, zc), (.030, .008, w - .012), GRID)
    for y, z in ((y0 + .022, z0 + .018), (y0 + .022, z1 - .018), (y1 - .035, z0 + .018), (y1 - .035, z1 - .018)):
        bolt(b, s, xf, y, z, .009, .008)
    if not small:                                               # terminal cover with its clamp in the header
        b.box((s * (xf + .006), y1 - .048, zc), (.012, .052, .055), GRID, .003, 1)
        plate(b, s, xf + .012, y1 - .046, zc, .036, .026, ALU)
        b.box((s * (xf + .005), y1 - .086, zc), (.012, .016, .030), ALU, .003, 1)
    ins = [(.022, 0), (.032, .006), (.026, .013), (.032, .020), (.026, .027), (.031, .034), (.020, .040)]
    cap = [(.020, .040), (.043, .044), (.043, .050), (.030, .053), (.043, .056), (.043, .062), (.024, .066), (.024, .068)]
    k = (TOP - .012 - y1) / .068
    for z in (z0 + w * (.22 if small else .13), z1 - w * (.22 if small else .13)):
        for x in (xf - .055, xb + .055):
            for prof, m in ((ins, CAST), (cap, 'mat_porcelain_insulator')):
                b.lathe([(r * (1 if not small else .85), h * k) for r, h in prof], (s * x, y1, z), 'y', m, 14)
            b.box((s * x, TOP - .008, z), (.075, .014, .062), GRID)
    b.tube([(s * (xb - .004), y1 - .10, zc), (s * (xb - .05), y1 - .10, zc), (s * (xb - .05), TOP, zc)], .013, RUB, 8, bend=.05)


def converter(b, s):
    """C-SC25: three-section case, bare panel with the round emblem in the middle (I1, M2)."""
    y0, y1, xf = .295, .965, 1.19
    cabinet(b, s, xf, .28, y0, y1, -1.300, .830, cables=((-1.0, .80), (-.72, .80), (.25, .82), (.55, .82)))
    top = y1 - .045
    x = door(b, s, xf, y0 + .012, top, -1.295, -.440, (-1.155, -.590), (-1.195, -.535), .595, strap=.15)
    plate(b, s, x, .695, -.865, .115, .030, 'mat_label_tan')
    for a, c in ((-.430, .400),):
        door(b, s, xf, y0 + .012, top, a, c, (-.245, .235), strap=.10)
    door(b, s, xf, y0 + .012, top, .410, .825, (.475, .745), (.475, .760), .600, strap=.15)
    # bare panel standing on six bolts
    py0, py1, pz0, pz1 = .365, .800, -.405, .365
    pc = ((py0 + py1) / 2, (pz0 + pz1) / 2)
    b.box((s * (x + .008), pc[0], pc[1]), (.018, py1 - py0 - .05, pz1 - pz0 - .05), PAINT)
    b.box((s * (x + .021), pc[0], pc[1]), (.008, py1 - py0, pz1 - pz0), ALU, .003, 1)
    xp = x + .025
    for z in (pz0 + .025, pc[1], pz1 - .025):
        for y in (py0 + .018, py1 - .018):
            b.box((s * (xp + .002), y, z), (.006, .026, .034), CAST, .002, 1)
            bolt(b, s, xp + .004, y, z, .008, .008, STEEL)
    plate(b, s, xp, py1 - .062, pc[1], .050, .042, CAST)
    plate(b, s, xp + .003, py1 - .062, pc[1], .040, .032, ALU)
    ey, ez, r = pc[0] - .005, pc[1] + .006, .080
    b.lathe([(r, 0), (r, .006), (r - .008, .006), (r - .008, 0)], (s * xp, ey, ez), 'x', CAST, 32) if s > 0 else \
        b.lathe([(r, -.006), (r, 0), (r - .008, 0), (r - .008, -.006)], (s * xp, ey, ez), 'x', CAST, 32)
    for i in range(7):
        k = (i - 3) * .0205
        h = math.sqrt(max(0, (r - .010) ** 2 - k * k))
        b.box((s * (xp + .0015), ey, ez + k), (.004, 2 * h, .010), CAST)
    b.box((s * (xp + .003), ey, ez), (.004, .010, 2 * r - .02), ALU)
    for z in (-1.19, -.86, -.54, -.34, -.02, .30, .47, .77):                       # clamps along the lower edge
        b.box((s * (xf + .010), y0 - .004, z), (.032, .026, .026), CAST, .003, 1)
        b.cyl((s * (xf + .012), y0 - .030, z), .008, .032, 'y', CAST, 8)


def louvre_box(b, s):
    """Louvred box joined to the converter: drilled header, dark slot, louvred door, base plate."""
    xf, y0, y1, z0, z1, zc = 1.17, .285, .950, .845, 1.460, 1.1525
    b.box((s * .74, .335, zc), (.84, .100, z1 - z0), PAINT, .006, 1)
    b.box((s * .72, .635, zc), (.80, .57, z1 - z0 - .03), PAINT)
    b.box((s * (xf - .035), .635, zc), (.012, .57, z1 - z0 - .02), DARK)
    b.box((s * (xf - .010), y1 - .060, zc - .045), (.030, .100, .535), PAINT, .003, 1)
    for i in range(7):
        b.cyl((s * (xf + .006), y1 - .060, .900 + i * .069), .010, .004, 'x', DARK, 10)
    dy0, dy1 = .402, .777
    b.box((s * (xf - .010), (dy0 + dy1) / 2, zc), (.028, dy1 - dy0, z1 - z0 - .008), PAINT, .004, 1)
    for z in (zc - .170, zc, zc + .170):
        louvres(b, s, xf + .004, dy0 + .050, dy1 - .055, z, .104, 6)
    for z in (z0 + .032, z1 - .032):
        latch(b, s, xf + .004, .585, z, .125)
    b.box((s * (xf - .005), .63, z1 + .012), (.022, .69, .014), PAINT, .002, 1)     # post at the free end
    for z in (.95, 1.11, 1.22, 1.37):
        b.cyl((s * (xf - .02), y0 - .006, z), .008, .022, 'y', CAST, 8)
    for z in (.93, 1.37):
        for x in (1.10, .40):
            hanger(b, s * x, z, .91)
    for x in (.38, .56, .74, .92):
        b.box((s * x, y0 - .005, zc), (.022, .012, z1 - z0 - .05), PAINT)


def control_box(b, s):
    """Compressor control box, named by its own label コンプ制御装置 (M2 close-up)."""
    xf, y0, y1, z0, z1 = 1.14, .270, .925, 1.585, 2.525
    cabinet(b, s, xf, .36, y0, y1, z0, z1, cables=((1.85, .80), (2.10, .80), (2.32, .80)))
    x = door(b, s, xf, y0 + .008, y1 - .024, z0 + .006, z1 - .006, (z0 + .108, z1 - .118), (z0 + .115, z1 - .125), .575, strap=.127)
    for z, r in ((z0 + .131, True), (z0 + .426, False), (z1 - .125, False)):
        arc_latch(b, s, x, y0 + .044, z, r)
    lz, ly = z0 + .433, y0 + .180
    plate(b, s, x, ly, lz, .164, .154, DARK)                    # sealant bead round both plates
    plate(b, s, x + .002, ly + .048, lz, .142, .042, 'mat_label_tan')
    text(b, s, x + .0055, ly + .048, lz, .0140, 'コンプ制御装置', 'mat_paint_black', .0008)
    plate(b, s, x + .002, ly - .026, lz, .138, .090, 'mat_paint_white')
    fl = [(-.012, .040), (-.052, -.006), (-.030, -.006), (-.064, -.044), (-.024, -.040), (-.018, -.004), (-.038, .004)]
    fl = [(-.004, .044), (-.054, .000), (-.032, -.004), (-.064, -.044), (-.020, -.040), (-.012, -.008), (-.034, -.002)]
    b.prism([(lz - s * v, ly - .026 + u) for v, u in fl], 'x', *sorted((s * (x + .0045), s * (x + .0060))), 'mat_paint_red')
    for k in range(3):                                          # three lines of small print, not legible in the photo
        plate(b, s, x + .0045, ly - .002 - k * .023, lz - s * .036, .050, .007, 'mat_paint_red', .0008)
    # air cock, strainer and pipe across the top of the door
    px, py = 1.206, .925
    b.tube([(s * 1.02, TOP, 1.49), (s * px, .985, 1.49), (s * px, py, 1.53), (s * px, py, z0 + .32), (s * px, TOP, z0 + .32)], .011, GRID, 10, bend=.03)
    b.cyl((s * px, py, z0 - .005), .019, .066, 'z', ALU, 14)
    b.cyl((s * px, py + .022, z0 - .005), .009, .022, 'y', ALU, 8)
    b.box((s * px, py + .034, z0 - .025), (.016, .005, .070), ALU, .002, 1)
    b.cyl((s * px, py, z0 + .172), .017, .080, 'z', GRID, 8)
    b.cyl((s * px, py - .022, z0 + .172), .014, .034, 'y', GRID, 8)
    b.cyl((s * px, py, z0 + .298), .016, .026, 'z', GRID, 6)
    b.cyl((s * px, py + .016, z0 + .32), .016, .022, 'y', GRID, 6)
    b.tube([(s * (px - .008), py - .004, z0 + .325), (s * (px - .008), py - .004, z1 + .03), (s * (px - .008), TOP, z1 + .03)], .0055, ALU, 8, bend=.02)
    b.box((s * (px - .012), .987, z0 + .41), (.012, .086, .040), PAINT, .002, 1)


def compressor(b, s):
    """MH3093-C2000ML: finned motor, suction muffler with dome, three horizontal cylinder covers,
    pulsation damper and a short joint (M2 5042 close-up, I1 211q; height from R1)."""
    def P(x, y, z):                                            # height taken from R1; the mounts stretch, the machine moves
        return (s * x, y - .055 * min(1, max(0, (FLOOR - y) / .10)), z)
    # mounting beam at the body edge with its cut-out, and the U-shaped guards below it
    b.prism([(2.64, .945), (3.24, .945), (3.24, TOP), (3.145, TOP), (3.105, .990), (2.795, .990), (2.755, TOP), (2.64, TOP)], 'x', *sorted((s * 1.209, s * 1.221)), GRID)
    b.box(P(1.10, .951, 2.94), (.218, .012, .60), GRID)
    for z in (2.665, 3.12):
        b.box(P(1.227, 1.004, z), (.012, .030, .034), GRID, .002, 1)
    for z0, z1, d in ((2.865, 3.095, .125), (3.80, 3.955, .105)):
        y = .945 if z0 < 3 else .985
        if z0 > 3:
            b.box(P(1.12, .994, (z0 + z1) / 2), (.20, .012, .26), GRID)
        pts = [(z0 - .045, y), (z0, y), (z0 + .008, y - d), (z1 - .008, y - d), (z1, y), (z1 + .045, y)]
        b.tube([P(1.165, v, u) for u, v in pts], .0105, CP, 8, bend=.028)
        for z in (z0 - .030, z1 + .030):
            b.cyl(P(1.165, y - .012, z), .012, .018, 'y', CAST, 6)
    b.box(P(1.02, .905, 2.98), (.13, .085, .125), CP, .008, 1)                      # motor mount with two recesses
    b.box(P(1.093, .925, 2.98), (.018, .018, .112), ALU, .003, 1)
    for k in (1, -1):
        b.prism([(2.98 + k * .006, .888), (2.98 + k * .050, .912), (2.98 + k * .050, .866)], 'x', *sorted((s * 1.080, s * 1.0862)), DARK)
    # motor
    my, mx, r = .715, .86, .172
    b.lathe([(0, 2.690), (.120, 2.690), (.158, 2.700), (r, 2.722), (r + .001, 2.832), (r - .012, 2.836), (0, 2.836)], P(mx, my, 0), 'z', CP, 36)
    for k in range(-5, 6):                                                          # fan grille
        h = math.sqrt(max(0, .108 ** 2 - (k * .02) ** 2))
        b.box(P(mx + k * .02, my, 2.688), (.007, 2 * h, .006), DARK)
    b.cyl(P(mx, my, 3.0), .146, .335, 'z', CP, 28)
    for k in range(36):
        a = 2 * math.pi * k / 36
        b.box((s * mx + .157 * math.cos(a), my + .157 * math.sin(a), 3.0), (.026, .0055, .320), CP, rot=Matrix.Rotation(a, 3, 'Z'))
    b.box(P(mx + .145, my + .038, 2.955), (.030, .022, .080), CP, .004, 1)
    b.lathe([(0, 3.165), (.160, 3.165), (.160, 3.195), (.135, 3.215), (.135, 3.300), (.178, 3.302), (.178, 3.330), (0, 3.330)], P(mx, my, 0), 'z', CP, 32)
    for k in range(10):
        a = 2 * math.pi * k / 10
        b.cyl(P(mx + .164 * math.cos(a), my + .164 * math.sin(a), 3.297), .009, .012, 'z', CP, 6)
    # suction muffler in front of the motor
    ty, tx, tr = .575, 1.115, .140
    b.lathe([(0, 2.948), (tr - .008, 2.948), (tr, 2.943), (tr + .004, 2.936), (tr + .004, 2.950), (tr, 2.954), (tr, 3.304), (tr + .004, 3.308), (tr + .004, 3.322),
             (tr, 3.315), (tr - .008, 3.310), (0, 3.310)], P(tx, ty, 0), 'z', CP, 36)
    b.box(P(tx + tr - .003, ty - .045, 3.135), (.016, .076, .232), CP, .004, 1)
    b.box(P(tx - .10, ty - .065, 2.912), (.10, .095, .048), CP, .004, 1)
    bolt(b, s, tx - .055, ty - .090, 2.912, .013, .012)
    dz = 3.235
    b.cyl(P(tx, ty + tr + .022, dz), .029, .060, 'y', CP, 16)
    b.lathe([(0, .108), (.030, .104), (.056, .090), (.073, .066), (.079, .040), (.080, .030), (.074, .022), (.030, .016), (0, .016)],
            P(tx, ty + tr + .030, dz), 'y', CP, 28)
    b.cyl(P(tx, ty + tr + .141, dz), .007, .012, 'y', CAST, 6)
    b.cyl(P(tx + .070, ty - .075, 3.330), .012, .034, 'z', 'mat_copper', 8)          # drain cock on the end plate
    b.cyl(P(tx + .070, ty - .075, 3.350), .017, .010, 'z', CP, 8)
    # oil gauge line and suction elbow
    b.tube([P(1.10, .655, 3.352), P(1.10, .905, 3.352), P(1.02, .905, 3.352)], .006, CP, 8, bend=.02)
    b.cyl(P(1.10, .690, 3.352), .011, .036, 'y', CP, 6)
    b.cyl(P(1.10, .655, 3.352), .022, .085, 'z', CP, 14)
    # crankcase, sump and feet
    b.box(P(.83, .665, 3.650), (.40, .236, .560), CP, .030, 2)
    b.box(P(.83, .788, 3.650), (.44, .022, .585), CP, .005, 1)
    for k in range(7):
        b.cyl(P(1.052, .788, 3.395 + k * .085), .008, .010, 'x', CAST, 6)
    for z in (3.415, 3.550, 3.590, 3.722, 3.868):                                    # pockets with nuts between the ports
        b.cyl(P(1.0305, .755, z), .022, .006, 'x', CAST, 12)
        b.cyl(P(1.034, .752, z), .010, .012, 'x', CP, 6)
    b.box(P(.86, .550, 3.660), (.50, .022, .580), CP, .004, 1)
    b.box(P(.86, .513, 3.660), (.42, .058, .530), CP, .010, 1)
    for k in range(6):
        z = 3.415 + k * .098
        b.prism([(z - .032, .541), (z + .032, .541), (z + .024, .486), (z - .024, .486)], 'x', *sorted((s * .66, s * 1.105)), CP)
        b.cyl(P(1.095, .538, z + .049), .007, .008, 'y', ALU, 6)
    b.box(P(1.034, .575, 3.525), (.008, .018, .070), 'mat_label_tan')
    # cylinder covers: one casting over the first two cylinders, a single one on the third
    hy = .655
    b.box(P(1.075, hy, 3.558), (.075, .130, .296), CP, .026, 2)
    b.box(P(1.075, hy, 3.790), (.075, .130, .142), CP, .026, 2)
    b.cyl(P(1.100, hy + .004, 3.545), .046, .255, 'z', CP, 20, bevel=.012)
    e = .057
    for c, socks in ((3.482, ((1, -1), (-1, 1))), (3.637, ((-1, -1), (1, 1))), (3.790, ((-1, -1), (1, 1)))):
        b.cyl(P(1.110, hy, c), .064, .034, 'x', CP, 26, bevel=.012)
        for dy in (1, -1):
            for dz in (1, -1):
                b.box(P(1.108, hy + dy * e * .74, c + dz * e * .74), (.026, .058, .030), CP, .006, 1, rot=Matrix.Rotation(dy * dz * math.pi / 4 - math.pi / 2, 3, 'X'))
                b.cyl(P(1.112, hy + dy * e, c + dz * e), .0175, .022, 'x', CP, 12)
                bolt(b, s, 1.123, hy + dy * e, c + dz * e, .010, .012, ALU)
        for dy, dz in socks:                                                        # deep sockets round the cover bolts
            y, z = hy + dy * .022, c + dz * .023
            b.cyl(P(1.136, y, z), .021, .024, 'x', CP, 14)
            b.cyl(P(1.1485, y, z), .0135, .002, 'x', DARK, 12)
            b.cyl(P(1.150, y, z), .006, .003, 'x', ALU, 6)
    b.cyl(P(1.085, hy, 3.372), .036, .064, 'z', CP, 16)
    b.box(P(1.085, hy, 3.396), (.085, .095, .014), CP, .003, 1)
    for c in (3.482, 3.790):                                                        # delivery ports
        b.box(P(1.075, hy + .098, c), (.072, .058, .078), CP, .005, 1)
        b.box(P(1.075, hy + .130, c), (.082, .010, .088), CP, .002, 1)
        for k in (1, -1):
            b.cyl(P(1.105, hy + .140, c + k * .034), .007, .014, 'y', ALU, 6)
        b.tube([P(1.075, hy + .130, c), P(1.075, .930, c), P(.80, .945, c), P(.80, TOP, c)], .019, ALU, 12, bend=.06)
    b.cyl(P(1.075, hy + .078, 3.637), .042, .034, 'y', CP, 18)                      # suction strainer with glass cap
    b.box(P(1.075, hy + .096, 3.637), (.070, .010, .098), CP, .004, 1)
    for k in (1, -1):
        b.cyl(P(1.075, hy + .104, 3.637 + k * .040), .006, .008, 'y', ALU, 6)
    b.cyl(P(1.075, hy + .140, 3.637), .021, .080, 'y', 'mat_copper', 16)
    for k in range(4):
        b.cyl(P(1.075, hy + .117 + k * .015, 3.637), .0218, .004, 'y', CAST, 16)
    b.cyl(P(1.075, hy + .184, 3.637), .026, .009, 'y', 'mat_copper', 16)
    b.lathe([(0, .058), (.010, .055), (.017, .046), (.020, .030), (.020, 0), (0, 0)], P(1.075, hy + .187, 3.637), 'y', STEEL, 16)
    # damper and hose
    b.box(P(1.075, hy, 3.868), (.070, .075, .024), CP, .004, 1)
    b.cyl(P(1.075, hy, 3.888), .024, .03, 'z', CP, 12)
    b.lathe([(0, 3.898), (.030, 3.900), (.070, 3.907), (.087, 3.923), (.091, 3.943), (.087, 3.963), (.070, 3.979), (.030, 3.986), (0, 3.988)], P(1.075, hy, 0), 'z', CP, 32)
    b.box(P(1.075, hy - .100, 3.962), (.010, .040, .012), CAST)
    b.tube([P(1.075, hy, 3.985), P(1.075, hy, 4.145), P(1.075, hy + .022, 4.245)], .021, CP, 12, bend=.05)
    for z, y in ((4.010, hy), (4.115, hy), (4.150, hy + .002)):
        b.cyl(P(1.075, y, z), .027, .014, 'z', CP, 12)
    b.rod(P(1.075, hy, 4.13), P(1.075, hy - .055, 4.145), .005, CP, 6)
    b.cyl(P(1.075, hy + .024, 4.255), .031, .045, (0, .2, 1), 'mat_copper', 8)      # after the joint the pipe turns inward (R1)
    b.tube([P(1.075, hy + .022, 4.24), P(1.06, hy + .030, 4.32), P(.98, hy + .030, 4.37), P(.86, hy + .030, 4.37), P(.86, TOP, 4.40)], .022, GREYPIPE, 12, bend=.05)
    # delivery pipe and union under the body edge
    b.tube([P(1.14, 1.000, 3.12), P(1.14, .996, 3.27), P(1.14, .958, 3.38), P(1.14, .955, 3.60), P(1.05, .955, 3.62), P(.93, .955, 3.62), P(.93, TOP, 3.62)], .019, GRID, 12, bend=.05)
    for z, rr in ((3.545, .026), (3.572, .034)):
        b.cyl(P(1.14, .955, z), rr, .026, 'z', GRID, 8)
    # frame carrying crankcase and motor from the floor
    for z in (3.42, 3.87):
        b.box((s * .60, .890, z), (.10, .29, .05), PAINT, .004, 1)
        b.box(P(.60, TOP - .006, z), (.18, .014, .12), PAINT, .002, 1)
        b.box(P(.66, .800, z), (.10, .05, .05), PAINT)
        hbolts(b, [(s * .53, TOP - .012, z), (s * .67, TOP - .012, z)])
    b.box((s * .92, .910, 2.80), (.05, .25, .05), PAINT, .003, 1)
    b.box(P(.92, TOP - .006, 2.80), (.14, .014, .12), PAINT, .002, 1)


def crew_step(b, s, zc):
    """Step loop hanging under the crew door (M6)."""
    x = 1.325
    for k in (1, -1):
        z = zc + k * .102
        b.box((s * x, .955, z), (.045, .150, .010), LIGHT, .002, 1)
        b.box((s * (x - .040), TOP - .008, z), (.12, .012, .050), LIGHT, .002, 1)
        for y in (.985, .915):
            b.cyl((s * x, y, z), .015, .050, 'z', ALU, 6)
            b.cyl((s * x, y, z), .009, .074, 'z', ALU, 8)
    b.tube([(s * x, .96, zc - .090), (s * x, .46, zc - .090), (s * x, .46, zc + .090), (s * x, .96, zc + .090)], .010, LIGHT, 10, bend=.022)
    b.box((s * x, .845, zc), (.022, .014, .176), LIGHT, .003, 1)


def ats_receiver(b, s, d):
    """ATS receiver behind the skirt: welded frame, slotted hanger, housing and pick-up plate (M6)."""
    x, zc = s * .42, d * 8.80
    for k in (1, -1):                                           # frame of angles
        b.box((x + k * .16, .895, zc), (.030, .035, .44), PAINT, .003, 1)
        b.box((x + k * .16, .775, zc), (.030, .035, .44), PAINT, .003, 1)
        for j in (1, -1):
            b.box((x + k * .16, .882, zc + j * .205), (.030, .30, .030), PAINT, .003, 1)
            b.box((x + k * .16, TOP - .005, zc + j * .205), (.08, .012, .08), PAINT, .002, 1)
            hbolts(b, [(x + k * .16, TOP - .010, zc + j * .235)], .009)
    for j in (1, -1):
        b.box((x, .775, zc + j * .205), (.29, .035, .030), PAINT, .003, 1)
    b.box((x, .752, zc), (.32, .012, .23), PAINT, .002, 1)
    b.box((x, .520, zc), (.010, .465, .055), PAINT)             # T hanger, height adjustable
    b.box((x + s * .010, .600, zc - .035), (.012, .30, .045), PAINT, .002, 1)
    for y in (.52, .57):
        for k in (.018, -.022):
            b.cyl((x + s * .019, y, zc + k), .009, .012, 'x', 'mat_copper', 6)
    hbolts(b, [(x + i * .12, .746, zc + j * .085) for i in (1, -1) for j in (1, -1)], .009, .010, 'mat_copper')
    for k in (1, -1):                                           # guard plates and housing
        b.prism([(zc - .190, .195), (zc - .190, .290), (zc - .060, .385), (zc + .060, .385), (zc + .190, .290), (zc + .190, .195)], 'x', x + k * .125 - .004, x + k * .125 + .004, PAINT)
    b.box((x, .275, zc), (.243, .022, .30), PAINT)
    b.box((x, .225, zc), (.22, .070, .25), LIGHT, .008, 1)
    b.box((x, .172, zc), (.30, .036, .385), 'mat_paint_white', .008, 1)
    b.tube([(x, .245, zc - d * .12), (x, .245, zc - d * .165), (x, .62, zc - d * .165), (x + s * .05, .99, zc - d * .165), (x + s * .05, TOP, zc - d * .165)], .012, RUB, 8, bend=.06)


def door_cylinder(b, s, zc):
    """Bronze-coloured cylinder lying behind the crew step (M6; purpose not stated)."""
    x, y = 1.02, .982
    b.cyl((s * x, y, zc + .085), .024, .15, 'z', 'mat_copper', 16, bevel=.004)
    b.cyl((s * x, y, zc - .150), .027, .26, 'z', 'mat_copper', 16, bevel=.004)
    b.box((s * x, y + .008, zc - .005), (.06, .080, .040), CAST, .004, 1)
    for z in (zc + .175, zc - .295):
        b.cyl((s * x, y, z), .009, .040, 'z', 'mat_copper', 8)


def end_sill(b, d):
    """Deep framing under the coupling end with hoses along its lower edge (M4: solid dark band to y about 0.75)."""
    z0, z1 = 8.62, 9.70
    for s in (1, -1):
        b.box((s * .40, .895, d * (z0 + z1) / 2), (.035, .275, z1 - z0), PAINT, .004, 1)
        b.box((s * .40, .765, d * (z0 + z1) / 2), (.090, .014, z1 - z0), PAINT, .003, 1)
        for z in (z0 + .03, 9.16, z1 - .03):
            b.box((s * .80, .905, d * z), (.80, .235, .018), PAINT, .003, 1)
            b.box((s * .80, .794, d * z), (.80, .014, .070), PAINT, .003, 1)
        for x, y, r in ((.60, .765, .017), (.68, .772, .012), (.92, .768, .015)):
            b.tube([(s * x, TOP, d * (z0 - .06)), (s * x, y, d * (z0 - .06)), (s * x, y, d * (z1 - .10)), (s * x, TOP, d * (z1 - .10))], r, CAST, 8, bend=.05)
            for z in (8.80, 9.02, 9.34, 9.52):
                b.box((s * x, y + .012, d * z), (r * 2 + .014, r * 2 + .018, .022), CAST)
    s = -1                                                     # hanging box with its lever, seen from the sea side only
    b.box((s * .98, .660, d * 9.655), (.12, .290, .105), PAINT, .006, 1)
    b.tube([(s * .98, .590, d * 9.60), (s * .98, .590, d * 9.44), (s * .98, .700, d * 9.345), (s * .98, .790, d * 9.32)], .010, CAST, 8, bend=.04)
    b.cyl((s * .98, .690, d * 9.352), .026, .040, 'x', CAST, 12)


def cab_piping(b, recv):
    """Pipes, cocks and a hose loop between the skirt and the leading bogie (M6 PT-cathcher, M7, M4)."""
    for s in (1, -1):
        b.box((s * .66, .905, 8.99), (.035, .24, .84), PAINT, .004, 1)               # deep longitudinal behind the step
        b.box((s * .66, .792, 8.99), (.080, .014, .84), PAINT, .003, 1)
        for z in (8.66, 9.38):
            b.box((s * .80, .925, z), (.30, .190, .018), PAINT, .003, 1)
        x = s * 1.00                                                                   # riser with elbow and union
        b.tube([(x, TOP, 9.22), (x, .755, 9.22), (x - s * .16, .755, 9.22)], .017, GREYPIPE, 10, bend=.05)
        for y in (.90, .815):
            b.cyl((x, y, 9.22), .026, .034, 'y', CAST, 6)
        b.box((x - s * .02, .690, 9.25), (.10, .11, .10), CAST, .012, 1)              # cock body, then the hanging hose
        b.cyl((x - s * .02, .690, 9.185), .024, .05, 'z', CAST, 8)
        b.tube([(x - s * .02, .690, 9.18), (x - s * .02, .60, 9.165), (x - s * .02, .525, 9.09), (x - s * .02, .545, 8.99), (x - s * .02, .66, 8.965), (x - s * .02, .70, 8.95)], .021, RUB, 10, bend=.06)
        x = s * .82                                                                    # main pipe along the car with a branch cock
        b.tube([(x, .700, 9.12), (x, .700, 8.67), (x, TOP, 8.62)], .022, CAST, 10, bend=.06)
        for z in (9.04, 8.90, 8.76):
            b.cyl((x, .700, z), .031, .040, 'z', CAST, 8)
        b.cyl((x, .755, 8.93), .015, .10, 'y', CAST, 8)
        b.box((x + s * .02, .812, 8.93), (.075, .014, .020), 'mat_paint_red', .003, 1)
        b.tube([(x, .77, 8.93), (x, .87, 8.93), (x, .87, 9.10), (x, TOP, 9.14)], .010, 'mat_copper', 8, bend=.04)
        b.box((x, .985, 8.74), (.16, .10, .20), PAINT, .006, 1)


def motor_duct(b, zc):
    """Cooling-air duct from the body side intake to the two motors of a bogie (M4: no daylight above the wheels)."""
    for d in (1, -1):
        z0, z1 = zc + d * .67, zc + d * 1.46
        b.box((d * .17, .945, (z0 + z1) / 2), (.44, .175, abs(z1 - z0)), PAINT, .010, 1)
        b.box((d * .17, .858, (z0 + z1) / 2), (.47, .012, abs(z1 - z0) + .03), PAINT, .003, 1)
        for i in range(5):                                      # bellows down to the motor frame
            b.cyl((d * .075, .845 - .027 * i, zc + d * .800), .112 if i % 2 else .096, .028, 'y', RUB, 20)


GREYPIPE = 'mat_paint_aircon'


def cradle(b, s, z0, z1, bars, y0=.22, x=.36, inner=0):
    """Hanging double frame next to the leading bogie, seen as a silhouette in R1, M4 and M5.
    K1 and k17 show no frame near the car side, so it is set inboard, between the two air reservoirs."""
    for xx in (x, x - .08):
        b.tube([(s * xx, TOP, z0 + .055), (s * xx, .66, z0 + .055), (s * xx, .60, z0 + .012), (s * xx, y0 + .012, z0 + .012), (s * xx, y0 + .012, z1 - .012),
                (s * xx, .60, z1 - .012), (s * xx, .66, z1 - .055), (s * xx, TOP, z1 - .055)], .012, PAINT, 8, bend=.03)
        for z in (z0 + .055, z1 - .055):
            b.box((s * xx, TOP - .005, z), (.07, .012, .07), PAINT, .002, 1)
        for y in bars:
            a = .012 if y < .60 else .055
            b.box((s * xx, y, (z0 + z1) / 2), (.014, .022, z1 - z0 - 2 * a), PAINT)
    for z in (z0 + .03, z1 - .03):
        b.box((s * (x - .04), y0 + .014, z), (.10, .030, .034), PAINT, .004, 1)
    if inner:                                                   # single post beside the step-like frame
        b.box((s * (x - .04), (y0 + .77) / 2, inner), (.020, .77 - y0, .022), PAINT, .003, 1)


def conduit(b, s, z0, z1):
    """ATS-PT wiring conduit clamped along the lower body edge (M6, M4)."""
    x, y, r = 1.352, .985, .024
    b.tube([(s * 1.02, .945, z0 + .02), (s * 1.18, .955, z0 - .02), (s * x, y, z0 + .06), (s * x, y, z1 - .10), (s * (x - .04), .955, z1), (s * 1.12, .940, z1 + .05), (s * 1.12, TOP, z1 + .05)],
           r, ALU, 14, bend=.09)
    b.tube([(s * 1.03, .945, z0 + .018), (s * .985, .940, z0 + .045), (s * .975, .925, z0 + .150)], .017, RUB, 8, bend=.03)
    b.cyl((s * .975, .926, z0 + .134), .026, .016, 'z', CAST, 8)
    b.cyl((s * 1.12, .985, z1 + .05), .030, .03, 'y', CAST, 8)
    for z in [3.70] + [3.14 - .98 * i for i in range(7)] + [-3.62, -4.43]:
        b.box((s * (x - .034), 1.004, z), (.012, .056, .026), STEEL)                 # hook clamp
        b.lathe([(r + .001, -.011), (r + .005, -.011), (r + .005, .011), (r + .001, .011), (r + .001, -.011)], (s * x, y, z), 'z', STEEL, 14)
        b.box((s * (x - .020), TOP - .010, z), (.05, .008, .026), STEEL)
    for z in (-3.80, -.12, 3.56):                                                   # unions, one pipe length apart
        b.lathe([(r, -.034), (r + .010, -.032), (r + .010, .032), (r, .034)], (s * x, y, z), 'z', ALU, 14)
        for k in (1, -1):
            b.lathe([(r + .010, -.006), (r + .015, -.006), (r + .015, .006), (r + .010, .006), (r + .010, -.006)], (s * x, y, z + k * .028), 'z', STEEL, 14)


def plain_box(b, s, z0, z1, y0, y1, xf, xb, doors=1, latches=2, tag=True, cables=1, material=PAINT):
    """Box known only by outline: doors, hinges, latches in the photographed style."""
    cabinet(b, s, xf, xb, y0, y1, z0, z1, material, cables=[(z0 + (z1 - z0) * (i + 1) / (cables + 1), y1 - .14) for i in range(cables)])
    w = (z1 - z0 - .016) / doors
    for i in range(doors):
        a = z0 + .008 + w * i
        c = a + w - .008
        off = min(.10, w * .2)
        x = door(b, s, xf, y0 + .010, y1 - .035, a, c, (a + off, c - off), strap=min(.12, (y1 - y0) * .2), material=material)
        for k in range(latches):
            z = a + off + (c - a - 2 * off) * (k / (latches - 1) if latches > 1 else .5)
            arc_latch(b, s, x, y0 + .055, z)
        if tag:
            plate(b, s, x, y0 + (y1 - y0) * .56, (a + c) / 2, min(.12, w * .3), .032)
    return x


def valve_unit(b, x, y, z, k=1.0):
    """Magnet or relay valve on a pipe bracket."""
    b.box((x, y + .055 * k, z), (.11 * k, .035 * k, .13 * k), CAST, .004, 1)
    b.cyl((x, y - .010 * k, z), .046 * k, .105 * k, 'y', PAINT, 16, bevel=.006)
    b.cyl((x, y - .078 * k, z), .030 * k, .036 * k, 'y', CAST, 6)
    b.cyl((x, y + .010 * k, z + .070 * k), .024 * k, .07 * k, 'z', CAST, 12)
    for j in (1, -1):
        b.cyl((x + j * .042 * k, y + .034 * k, z + .050 * k), .008 * k, .014 * k, 'y', ALU, 6)


# ---- common underframe --------------------------------------------------------------------
def underframe(b, duct_side):
    """Shallow cross beams and longitudinal rails; the depth is limited because the silhouettes
    of M4 and M5 show nothing hanging below the body edge between the devices."""
    for i in range(12):
        z = -4.95 + i * .90
        b.box((0, TOP - .020, z), (2.50, .040, .009), PAINT)
        b.box((0, TOP - .037, z + .024), (2.50, .006, .056), PAINT)
        for x in (1.22, .78, -.78, -1.22):
            b.box((x, TOP - .018, z - .016), (.06, .032, .026), PAINT)
    for x in (1.265, -1.265):
        b.box((x, TOP - .013, 0), (.045, .026, 10.2), PAINT, .003, 1)
    for x in (.46, -.46):
        b.box((x, TOP - .009, 0), (.07, .018, 10.2), PAINT)


def floor_pipes(b, pipes, duct=None):
    """Runs between the bogies, clamped under the beams, both ends turned up into the floor."""
    for x, r, z0, z1, m in pipes:
        y = .992 - r
        b.tube([(x, TOP, z0), (x, y, z0), (x, y, z1), (x, TOP, z1)], r, m, 8, bend=.05)
        n = max(2, int((z1 - z0) / 1.75))
        for i in range(n):
            z = z0 + (z1 - z0) * (i + .5) / n
            b.box((x, y - r * .5, z), (r * 2 + .012, r + .010, .022), CAST)
            b.box((x, TOP - .010, z), (r * 2 + .06, .020, .022), CAST)
        zz = z0 + (z1 - z0) * .37
        b.cyl((x, y, zz), r * 1.5, .05, 'z', CAST, 6)
    if duct:
        x, w, z0, z1 = duct
        b.box((x, .975, (z0 + z1) / 2), (w, .034, z1 - z0), PAINT, .003, 1)
        n = int((z1 - z0) / 1.2)
        for i in range(n + 1):
            z = z0 + .10 + (z1 - z0 - .20) * i / n
            b.box((x, .974, z), (w + .012, .042, .024), CAST)
            b.box((x, 1.006, z), (w + .05, .052, .020), PAINT)
        for z in (z0 + .06, z1 - .06):
            b.box((x, 1.006, z), (w - .03, .056, .09), PAINT)


# ---- per car ------------------------------------------------------------------------------
class Maker:
    def __init__(self, root):
        self.root = root

    def __call__(self, name, label, model, source, conf, fn, *a, note='', dz=0, **k):
        b = Build()
        fn(b, *a, **k)
        o = b.obj('uf_' + name, self.root)
        if dz:
            o.data.transform(Matrix.Translation((0, 0, dz)))
        o['label'], o['model'], o['source'], o['confidence'] = label, model, source, conf
        if note:
            o['note'] = note
        return o


UNK = '名称未確認の機器箱'
DET = '細部は推定'
CRADLE = 'シルエットのみ。左右位置は推定。先頭側台車の直後にあり ATS 車上子の吊り枠の可能性'


def _ends(D, ends, src, conf):
    for d in ends:
        D(f"end_loops_{'F' if d > 0 else 'B'}", '連結面側の斜めの配管と保護枠', '', src, conf, end_loops, d, note='左右位置は推定')
        D(f"end_sill_{'F' if d > 0 else 'B'}", '連結面側の台枠と配管', '', src, conf, end_sill, d, note='下端の高さはシルエット。内部の構成は推定')


def _ducts(D, src, conf):
    for i, z in ((1, 6.9), (2, -6.9)):
        D(f'motor_duct_{i}', '主電動機冷却風道 (推定)', '', src, conf, motor_duct, z, note='車輪の上に光が抜けない事 (M4) と車体側面の吸気口からの推定')


def _cab_end(D, d, src_l, src_r, recv):
    for s, n, (src, conf) in ((1, 'L', src_l), (-1, 'R', src_r)):
        D(f'crew_step_{n}', '乗務員用ステップ', '', src, conf, crew_step, s, d * 8.86)
    s, src, conf = recv
    D(f"ats_receiver_{'L' if s > 0 else 'R'}", 'ATS-PT 車上子', 'ATS-PT', src, conf, ats_receiver, s, d, note='左右方向の位置は推定')
    o = D('cab_piping_C', '運転台床下の配管・コック類', '', 'M6 (PT-cathcher), M7, M4', 'photo', cab_piping, s * d, note='配管がある事と概形は写真。経路と左右差は推定')
    if d < 0:
        o.data.transform(Matrix.Rotation(math.pi, 4, 'Y'))
    D(f"step_cylinder_{'L' if s > 0 else 'R'}", '銅色の円筒形機器 (用途未確認)', '', src, conf, door_cylinder, s, d * 8.86)


R1K = 'R1 (同じ2次車の5041番台編成 LL17 の真横)'


def inscription(b, s, x, y, z, w, h=.034):
    """Pale lettering that is visible in the photos but too small to read."""
    plate(b, s, x, y, z, w, h, GREYPIPE, .0012)


def loop(b, s, x, pts, r=.012, material=RUB):
    """Cable hanging in a bight between two devices; pts are (z, y)."""
    b.tube([(s * x, y, z) for z, y in pts], r, material, 8, bend=.05)


def ring(b, s, x, y, z, r, t=.012, material=RUB, a0=0, a1=360):
    n = 18
    b.tube([(s * x, y + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)), z + r * math.cos(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)], t, material, 8)


def upright(b, s, x, z, y0, y1, w=.135, d=.10, tip=0):
    """Slim upright casting with a pipe at its head, found on every side view beside the leading bogie."""
    b.box((s * x, (y0 + y1) / 2, z), (d, y1 - y0, w), GRID, .018, 2)
    b.box((s * (x + d / 2 + .004), (y0 + y1) / 2 + .02, z), (.010, (y1 - y0) * .55, w * .62), GRID, .003, 1)
    for k in (1, -1):
        bolt(b, s, x + d / 2, y1 - .035, z + k * w * .34, .009, .008)
        bolt(b, s, x + d / 2, y0 + .035, z + k * w * .34, .009, .008)
    if tip:
        b.prism([(z - w * .42, y0 + .004), (z + w * .42, y0 + .004), (z + w * .12, y0 - tip), (z - w * .12, y0 - tip)], 'x', *sorted((s * (x - d * .3), s * (x + d * .3))), CAST)
    b.cyl((s * x, (y1 + TOP) / 2, z), .020, TOP - y1 + .004, 'y', CAST, 10)
    b.box((s * x, TOP - .006, z), (.10, .014, w), PAINT, .002, 1)


def tall_box(b, s, z0, y0=.300, xf=1.07, xb=.56, w=.58, label=0):
    """Plain full-height box, the same 0.58 m width on the Moha, the Kuha and (K1, K9, K17) the Saha."""
    z1 = z0 + w
    cabinet(b, s, xf, xb, y0, .985, z0, z1, GRID, cables=((z0 + .18, .80), (z0 + .40, .80)))
    x = door(b, s, xf, y0 + .008, .985 - .045, z0 + .006, z1 - .006, (z0 + .10, z1 - .10), strap=.07, material=GRID)
    for z in (z0 + .085, z1 - .085):
        arc_latch(b, s, x, y0 + .255, z)
    inscription(b, s, x, .855, z0 + .19, .085, .026)


def mesh_panel(b, s):
    """Framed fine-mesh panel hung from a wide bracket (R1; the same frame stands there on K6 5604)."""
    z0, z1, y0, y1, xf = -2.645, -2.10, .335, .845, 1.13
    cabinet(b, s, xf - .035, .50, y0, y1, z0 + .01, z1 - .01, GRID, hang=False, cables=((-2.50, .70), (-2.25, .70)))
    frame(b, s, xf - .006, y0, y1, z0, z1, [(y0 + .055, y1 - .055, z0 + .060, z1 - .060)], GRID, .012)
    b.box((s * (xf - .032), (y0 + y1) / 2, (z0 + z1) / 2), (.010, y1 - y0 - .08, z1 - z0 - .09), DARK)
    lattice(b, s, xf - .012, y0 + .055, y1 - .055, z0 + .060, z1 - .060, 22, 26, GRID)
    b.box((s * (xf - .10), y1 + .022, (z0 + z1) / 2), (.20, .044, .66), GRID, .004, 1)
    for z in (z0 + .02, z1 - .02):
        for x in (xf - .06, .60):
            b.box((s * x, (y1 + TOP) / 2, z), (.05, TOP - y1, .012), GRID)
            b.box((s * x, TOP - .006, z), (.09, .014, .07), PAINT, .002, 1)
            hbolts(b, [(s * x + .028, TOP - .011, z + .022)])


def louvre_case(b, s):
    """Case with six columns of ventilation slots toward the cab and a plain door with a round disc (R1).
    I1 k20 shows K20 itself with the same columns."""
    z0, z1, y0, y1, xf = 1.595, 3.065, .290, .880, 1.06
    cabinet(b, s, xf - .012, .28, y0, y1, z0, z1, GRID, cables=((1.8, .75), (2.2, .75), (2.8, .75)))
    b.box((s * (xf - .010), (y0 + y1 - .04) / 2, (1.88 + z1) / 2), (.012, y1 - y0 - .05, z1 - 1.88 - .012), GRID, .002, 1)
    x = xf - .004
    for c in (2.90, 2.73, 2.57, 2.33, 2.175, 2.02):
        louvres(b, s, x, .365, .768, c, .086, 8, GRID)
        for k in (1, -1):                                       # pressed border of each column
            b.box((s * (x + .004), .566, c + k * .058), (.010, .47, .014), GRID, .002, 1)
        for y in (.332, .800):
            b.box((s * (x + .004), y, c), (.010, .014, .130), GRID, .002, 1)
    for z in (1.905, 2.450, 3.030):                             # posts between and beside the two groups
        b.box((s * (x + .005), .570, z), (.014, .53, .030), GRID, .003, 1)
        for y in (.335, .805):
            bolt(b, s, x + .012, y, z, .008, .007)
    x = door(b, s, xf - .012, y0 + .012, y1 - .015, z0 + .008, 1.868, material=GRID)
    b.cyl((s * (x + .003), .697, 1.730), .070, .008, 'x', 'mat_label_tan', 28)
    b.cyl((s * (x + .006), .697, 1.730), .060, .008, 'x', GREYPIPE, 28)
    for z in (1.770, 1.700):
        b.cyl((s * (x + .006), .342, z), .015, .016, 'x', CAST, 10)
    for z in (2.89, 2.55, 2.19, 1.90):                          # studs under the rain cover
        b.cyl((s * (xf - .07), y1 + .025, z), .012, .05, 'y', CAST, 8)
    b.box((s * (xf - .10), .945, (z0 + z1) / 2), (.20, .012, z1 - z0 + .04), PAINT, .003, 1)


def dryer(b, s):
    """Post, two upright cylinders and their pipework at the Nakatsugawa end of the Moha (R1). Purpose not stated."""
    x = .90
    b.box((s * x, .62, 5.045), (.10, .82, .075), PAINT, .004, 1)
    b.box((s * x, .240, 5.045), (.16, .030, .13), PAINT, .003, 1)
    b.box((s * x, .925, 4.60), (.16, .07, 1.02), PAINT, .004, 1)
    b.box((s * x, .335, 4.55), (.14, .030, 1.02), PAINT, .003, 1)
    b.box((s * (x - .16), .62, 4.56), (.010, .58, .92), PAINT)
    for z, r, y0, y1, bands in ((4.750, .112, .385, .885, (.46, .55, .72, .80)), (4.315, .118, .350, .820, (.42, .74))):
        b.lathe([(0, 0), (r * .55, 0), (r * .92, .020), (r, .060), (r, y1 - y0 - .05), (r * .92, y1 - y0 - .015), (r * .55, y1 - y0), (0, y1 - y0)], (s * x, y0, z), 'y', GRID, 24)
        for y in bands:
            b.lathe([(r - .001, -.013), (r + .006, -.013), (r + .006, .013), (r - .001, .013), (r - .001, -.013)], (s * x, y, z), 'y', GRID, 24)
        b.cyl((s * x, (y1 + .90) / 2, z), .024, .90 - y1 + .02, 'y', CAST, 10)
        b.cyl((s * x, y0 - .030, z - .05), .012, .08, 'y', CAST, 8)
        b.cyl((s * x, y0 - .075, z - .05), .020, .030, 'y', 'mat_copper', 8)
    inscription(b, s, x + .118, .660, 4.315, .10, .040)
    b.tube([(s * (x + .15), .665, 4.55), (s * (x + .15), .665, 4.085), (s * (x + .15), .74, 4.085), (s * (x + .02), .90, 4.085), (s * (x + .02), TOP, 4.085)], .016, GREYPIPE, 10, bend=.05)
    b.tube([(s * (x + .15), .665, 4.55), (s * (x + .02), .665, 4.55), (s * (x + .02), TOP, 4.55)], .016, GREYPIPE, 10, bend=.04)
    b.cyl((s * (x + .15), .665, 4.20), .026, .05, 'z', CAST, 8)
    b.cyl((s * (x + .15), .700, 4.20), .012, .06, 'y', CAST, 8)
    for z in (4.10, 5.04):
        b.box((s * x, TOP - .006, z), (.24, .014, .12), PAINT, .002, 1)
        hbolts(b, [(s * x + .09, TOP - .012, z), (s * x - .09, TOP - .012, z)])


def frame_unit(b, s):
    """Open frame with an upright cylinder and a rack of flat fins one can see through (R1)."""
    xf, xb, y0, y1 = 1.04, .56, .240, .900
    for z in (1.535, .955):
        for x in (xf - .03, xb + .03):
            b.box((s * x, (y0 + TOP) / 2, z), (.05, TOP - y0, .040), PAINT, .003, 1)
            b.box((s * x, TOP - .006, z), (.10, .014, .10), PAINT, .002, 1)
        for y in (y0 + .018, y1):
            b.box((s * (xf + xb) / 2, y, z), (xf - xb, .036, .030), PAINT)
    for x in (xf - .03, xb + .03):
        for y in (y0 + .018, y1):
            b.box((s * x, y, 1.245), (.040, .036, .60), PAINT, .003, 1)
    x = xf - .085
    b.lathe([(0, 0), (.050, 0), (.074, .018), (.076, .04), (.076, .345), (.070, .365), (.040, .380), (0, .380)], (s * x, .495, 1.395), 'y', GREYPIPE, 24)
    for y in (.560, .800):
        b.lathe([(.075, -.012), (.082, -.012), (.082, .012), (.075, .012), (.075, -.012)], (s * x, y, 1.395), 'y', CAST, 24)
    b.box((s * x, .380, 1.395), (.15, .185, .155), 'mat_label_tan', .010, 1)
    b.cyl((s * (x + .078), .380, 1.395), .022, .012, 'x', CAST, 10)
    b.box((s * (xf - .05), .570, 1.265), (.06, .60, .035), PAINT, .003, 1)
    b.tube([(s * (x + .02), .875, 1.395), (s * (x + .02), .93, 1.395), (s * (x + .02), .93, 1.30), (s * (x + .02), TOP, 1.30)], .012, CAST, 8, bend=.02)
    z0, z1 = 1.020, 1.180
    for z in (z0, z1):
        b.box((s * (xf + xb) / 2, .515, z), (xf - xb - .06, .50, .014), PAINT)
    for i in range(12):
        b.box((s * (xf + xb) / 2, .285 + i * .0415, (z0 + z1) / 2), (xf - xb - .06, .014, z1 - z0), GRID)
    b.box((s * (xf + xb) / 2, .800, (z0 + z1) / 2), (xf - xb - .06, .075, z1 - z0 + .02), PAINT, .004, 1)


def lettered_case(b, z0, z1):
    """Low box hung on brackets, lettered on both sides and visible from both, so it reaches across the middle (R1)."""
    y0, y1, xf = .330, .755, .66
    b.box((0, (y0 + y1) / 2, (z0 + z1) / 2), (2 * xf, y1 - y0, z1 - z0 - .03), PAINT, .008, 1)
    b.box((0, y1 - .004, (z0 + z1) / 2), (2 * xf + .02, .014, z1 - z0 - .01), PAINT, .003, 1)
    b.box((0, y0 - .006, (z0 + z1) / 2), (2 * xf - .04, .024, z1 - z0), PAINT, .003, 1)
    for s in (1, -1):
        x = door(b, s, xf, y0 + .012, y1 - .055, z0 + .030, z1 - .030, (z0 + .13, z1 - .13), strap=.08)
        inscription(b, s, x, .640, (z0 + z1) / 2, .30, .030)
        for z in (z0 + .13, z1 - .13):
            arc_latch(b, s, x, y0 + .060, z)
            b.box((s * (xf - .05), y1 + .020, z), (.05, .044, .045), CAST, .006, 1)
        for z in (z0 + .018, z1 - .018):
            b.box((s * (xf - .06), (y1 + TOP - .10) / 2, z), (.050, TOP - y1 + .10, .030), PAINT, .003, 1)
            b.box((s * (xf - .06), TOP - .006, z), (.11, .014, .09), PAINT, .002, 1)
            hbolts(b, [(s * (xf - .06) + .03, TOP - .012, z), (s * (xf - .06) - .03, TOP - .012, z)])


def end_loops(b, d):
    """Slanting pipe and the guard loop hanging below the coupling end (R1, both ends of every car)."""
    x = .99                                                     # the slanting pipe is lit on the mountain side
    b.tube([(x, TOP, d * 8.84), (x, .955, d * 8.86), (x, .690, d * 9.075), (x, .672, d * 9.12), (x, .672, d * 9.34)], .015, GREYPIPE, 10, bend=.04)
    x = .46
    b.tube([(x, .78, d * 9.02), (x, .600, d * 9.045), (x, .592, d * 9.31), (x, .78, d * 9.34)], .014, CAST, 8, bend=.03)
    for z in (9.02, 9.34):
        b.box((x, .80, d * z), (.05, .06, .035), CAST, .004, 1)
    for i in range(5):                                          # studs along the lower edge
        for k in (1, -1):
            b.cyl((k * .92, .745, d * (8.66 + i * .072)), .009, .050, 'y', CAST, 6)


def cab_box(b, s, d):
    """Round-cornered box behind the crew step, on the side without the ATS receiver (R1, M7)."""
    b.box((s * 1.115, .555, d * 8.975), (.18, .325, .260), GRID, .030, 2)
    b.box((s * 1.207, .575, d * 8.975), (.010, .20, .17), GRID, .004, 1)
    b.box((s * 1.10, .84, d * 8.975), (.05, .30, .035), PAINT, .004, 1)
    b.box((s * 1.10, TOP - .006, d * 8.975), (.12, .014, .12), PAINT, .002, 1)
    gland(b, (s * 1.04, .388, d * 8.93), 'y', .015)


def kumoha(D):
    S, M = -1, 1
    D('underframe_C', '床下横梁', '', 'M4', 'assumed', underframe, 1, note='梁の間隔と寸法は推定')
    D('floor_pipes_C', '床下配管・電線ダクト', '', '-', 'assumed', floor_pipes,
      [(-.30, .017, -5.10, 5.10, PAINT), (-.235, .014, -5.05, 5.05, PAINT), (.255, .012, -4.9, 3.3, 'mat_copper')], (.02, .20, -5.05, 5.05), note='経路は推定')
    _ends(D, (-1,), 'M4 (K10), ' + R1K, 'photo')
    _ducts(D, 'M4 (K10)', 'photo')
    D('ats_pt_R', 'ATS-PT 装置箱', 'ATS-PT', 'M6 (形状), R1・M4 (位置)', 'photo', ats_pt, S, -4.645, -4.045, .212)

    def rhek(b):
        z0, z1, y0, y1, xf = -3.905, -3.495, .478, .820, 1.14
        cabinet(b, S, xf, .72, y0, y1, z0, z1, GRID, cables=((-3.78, .72), (-3.62, .72)))
        b.box((S * (xf + .004), (y0 + y1 - .06) / 2, (z0 + z1) / 2), (.010, y1 - y0 - .062, z1 - z0 - .006), GRID, .002, 1)
        for z in (z0 + .080, z1 - .090):                       # pressed straps over the cover
            b.box((S * (xf + .014), (y0 + y1 - .05) / 2, z), (.014, y1 - y0 - .055, .034), GRID, .005, 1)
            b.cyl((S * (xf + .010), y1 - .035, z), .013, .040, 'z', GRID, 10)
        b.cyl((S * (xf + .003), y1 - .032, (z0 + z1) / 2), .019, .006, 'x', ALU, 16)
        b.box((S * (xf - .02), y0 + .105, z0 - .016), (.030, .070, .014), GRID, .003, 1)
        b.cyl((S * (xf - .002), y0 + .110, z0 - .022), .008, .060, 'x', ALU, 8)
        text(b, S, xf + .009, y0 + .190, (z0 + z1) / 2 - .004, .033, 'RHeK CTT', 'mat_paint_white')
    D('rhek_ctt_R', '「RHeK CTT」表記の箱', 'RHeK CTT', 'M6 (形状), R1・M4 (位置)', 'photo', rhek)
    D('box_a_R', '細かい網の付いた枠付きの箱 (名称未確認)', '', R1K + ', R2-401 (K6 の5604番台)', 'photo', mesh_panel, S, note='網の目の寸法と奥行きは推定')
    for i, (a, c) in enumerate(((-1.690, -1.295), (-1.230, -.835), (-.800, -.390), (.045, .465), (.505, .912), (.935, 1.440), (1.525, 1.770)), 1):
        D(f'resistor_{i}_R', '主抵抗器', '', 'R1・M4 (位置), M6 (形状)', 'photo', resistor, S, a, c, .280 if i < 7 else .412, .768)

    def plain(b):                                              # M6 lower photo: smooth cover with grab handle, latch on the end face
        z0, z1, y0, y1, xf = 2.380, 3.255, .292, .945, 1.02
        cabinet(b, S, xf, .40, y0, y1, z0, z1, GRID, cables=((2.62, .80), (2.95, .80)))
        x = door(b, S, xf, y0 + .006, y1 - .10, z0 + .006, z1 - .006, material=GRID)
        b.box((S * (xf + .004), y1 - .052, (z0 + z1) / 2), (.010, .082, z1 - z0 - .012), GRID, .002, 1)
        plate(b, S, xf + .009, y1 - .100, z0 + .16, .060, .030)
        for z in (z0 + .10, z1 - .10):
            b.tube([(S * (x - .002), .64, z), (S * (x + .030), .64, z), (S * (x + .030), .52, z), (S * (x - .002), .52, z)], .006, CAST, 8, bend=.012)
        for z, k in ((z0, -1), (z1, 1)):
            b.box((S * (xf - .11), .425, z + k * .008), (.060, .055, .018), CAST, .004, 1)
            b.cyl((S * (xf - .11), .425, z + k * .024), .010, .085, 'x', ALU, 8)
    D('box_b_R', UNK, '', 'R1・M4・M1 (K1) (位置), M6 (形状)', 'photo', plain)

    def tanks(b):
        reservoir(b, S * .50, .658, 3.590, 4.825, .205)
        inscription(b, S, .704, .672, 4.170, .150, .040)
        reservoir(b, .120, .640, 3.530, 4.830, .230, -1)
    D('air_reservoirs_R', '空気だめ', '', R1K + ', M4 (K10)', 'photo', tanks,
      note='外側の1本は円筒の外形と白い表記が写る。奥の1本は輪郭だけ。左右位置は、K1 の斜め写真で箱の端面が隠れない事からの推定')

    def coupling(b):                                            # signal cable joint between bogie bracket and ATS-PT cabinet
        x = S * 1.045
        b.box((x, .925, -5.245), (.050, .218, .008), LIGHT, .002, 1)
        b.box((x, TOP - .006, -5.245), (.10, .014, .07), LIGHT, .002, 1)
        b.tube([(x, .985, -5.241), (x, .982, -5.17), (x, .962, -5.10), (x, .960, -4.93), (S * 1.06, .925, -4.77), (S * 1.08, .905, -4.640)], .010, RUB, 8, bend=.03)
        b.cyl((x, .960, -5.00), .019, .150, 'z', CAST, 14, bevel=.004)
        b.cyl((x, .960, -5.045), .023, .018, 'z', ALU, 6)
        b.cyl((S * 1.082, .907, -4.657), .018, .018, 'z', CAST, 8)
    D('cable_joint_R', '車上信号ケーブルの中継部 (推定)', '', 'M6 (PT-code)', 'photo', coupling)
    D('cradle_R', '吊り枠 (用途未確認)', '', 'R1, M4', 'photo', cradle, S, 4.605, 5.060, (.285, .600), .180, .245, 4.725, note=CRADLE)
    D('ats_conduit_R', 'ATS-PT 配線管', 'ATS-PT', 'M6, R1, M4, M1 (K1)', 'photo', conduit, S, -4.79, 3.90)

    k20 = 'I1 (K20 本人の山側), ' + R1K
    D('box_d_L', UNK, '', k20, 'photo', _box_d_kumoha, M, note=DET)

    def ups(b):
        upright(b, M, 1.02, 5.180, .570, .910)
        upright(b, M, 1.02, 4.905, .510, .862)
        b.cyl((M * 1.076, .800, 4.905), .024, .010, 'x', CAST, 14)
    D('uprights_L', '縦長の部品2点 (名称未確認)', '', k20, 'photo', ups, note='外形と位置は写真。何の部品かは不明')
    D('mesh_box_L', '通風口が6列ある機器箱 (名称未確認)', '', k20, 'photo', louvre_case, M, note='通風口の列の位置と数は写真。奥行きは推定')
    D('box_e_L', UNK, '', k20, 'photo', _box_e_kumoha, M, note=DET)
    D('box_f_L', UNK, '', k20, 'photo', _box_f_kumoha, M, note=DET)

    def small(b):
        cabinet(b, M, .74, .36, .530, .850, -4.330, -3.905, cables=((-4.15, .75),))
        door(b, M, .74, .540, .825, -4.322, -3.913, (-4.24, -4.00), strap=.05)
        inscription(b, M, .756, .565, -4.140, .20, .036)
        ring(b, M, .93, .752, -4.435, .108, .014, GREYPIPE)
        b.box((M * .93, .940, -4.435), (.04, .19, .05), PAINT, .003, 1)
        loop(b, M, .95, [(-3.200, .90), (-3.300, .80), (-3.370, .57), (-3.420, .66), (-3.520, .72), (-3.600, .90)], .010)
    D('small_box_L', UNK + 'と電線の輪', '', R1K, 'photo', small, note='影の中にあり輪郭と白い表記だけが見える。左右位置は推定')

    def box_h(b):
        z0, z1, y0, y1 = -5.115, -4.575, .562, .850
        cabinet(b, M, 1.05, .52, y0, y1, z0, z1, GRID, cables=((-4.80, .75),))
        x = door(b, M, 1.05, y0 + .010, y1 - .025, z0 + .008, z1 - .008, material=GRID)
        for y in (.755, .665):                                  # two groups of white lettering, illegible
            for z in (-4.80, -4.925):
                inscription(b, M, x, y, z, .075, .040)
        for z in (z0 + .05, z1 - .05):
            bolt(b, M, x, y0 + .040, z, .010, .010)
        b.box((M * .10, .630, -4.920), (.42, .345, .250), PAINT, .008, 1)
        for z in (-5.045, -4.795):
            b.box((M * .10, .545, z), (.10, .035, .030), CAST, .004, 1)
        for xx in (-.05, .25):
            hanger(b, xx, -4.920, .800)
    D('box_h_L', '白い表記のある小箱と、その下の接続箱 (名称未確認)', '', R1K + ', M4', 'photo', box_h, note='下の箱は両側から影で見えるので車体中央寄り。' + DET)

    def pipe(b):                                                # thin pipe along the lower body edge
        for x, y, r, z0, z1, dy in ((1.335, .972, .0135, -3.23, 3.12, -.09), (1.255, .925, .012, -4.90, -.55, .05)):
            b.tube([(M * (x - .14), y + dy, z0 - .16), (M * x, y, z0), (M * x, y, z1), (M * (x - .14), y + dy, z1 + .20)], r, GREYPIPE, 10, bend=.10)
            n = int((z1 - z0) / .95) + 1
            for i in range(n):
                z = z0 + .12 + (z1 - z0 - .24) * i / (n - 1)
                b.box((M * x, y, z), (r * 2 + .012, r * 2 + .012, .024), CAST, .002, 1)
                b.box((M * (x - .012), (y + TOP) / 2, z), (.008, TOP - y, .024), CAST)
    D('edge_pipe_L', '車体下縁に沿う細い配管', '', k20, 'photo', pipe, note='K20 本人の写真では下縁の明るい線として見える')
    _cab_end(D, 1, ('I1 (K20 本人の山側)', 'photo'), ('I1 (221l)', 'photo'), (1, 'M6', 'assumed'))
    D('cab_box_L', '乗務員ステップの後ろの角の丸い箱 (名称未確認)', '', R1K + ', M7', 'photo', cab_box, M, 1, note='奥行きは推定')


def _box_d_kumoha(b, s):
    z0, z1, y0, y1, xf = 3.940, 4.690, .322, .895, 1.06
    cabinet(b, s, xf, .46, y0, y1, z0, z1, GRID, cables=((4.12, .75), (4.28, .75)))
    x = door(b, s, xf, y0 + .008, y1 - .030, z0 + .008, z1 - .008, (z0 + .12, z1 - .12), strap=.08, material=GRID)
    inscription(b, s, x, .465, 4.350, .180, .036)
    for z in (z0 + .10, z1 - .10):
        round_lock(b, s, x, y0 + .060, z)
    b.cyl((s * .85, y0 - .040, 4.245), .012, .05, 'y', CAST, 8)


def _hinged_doors(b, s, xf, y0, y1, doors, handle):
    """Doors under a hinge rail; doors are (z0, z1), each with a hinge and a handle near both edges."""
    out = []
    for a, c in doors:
        off = min(.13, (c - a) * .2)
        x = door(b, s, xf, y0, y1, a, c, (a + off, c - off), strap=.06, material=GRID)
        for z in (a + .055, c - .055):
            latch(b, s, x, handle, z, .125, GRID)
        out.append(x)
    return out[0]


def _box_e_kumoha(b, s):
    z0, z1, y0, y1, xf = -.892, 1.094, .240, .885, 1.06
    cabinet(b, s, xf, .28, y0, y1, z0, z1, GRID, cables=((-.55, .75), (.20, .75), (.80, .75)))
    x = _hinged_doors(b, s, xf, y0 + .010, .805, ((-.884, -.312), (-.292, .562), (.578, 1.086)), .548)
    b.box((s * (xf + .006), .838, (z0 + z1) / 2), (.014, .046, z1 - z0 - .02), GRID, .003, 1)
    for z in (.735, -.690):
        inscription(b, s, x, .372, z, .165, .036)
    for z in (-.300, .570):
        b.box((s * (xf + .006), (y0 + .805) / 2, z), (.012, .555, .010), GRID)


def _box_f_kumoha(b, s):
    z0, z1, y0, y1, xf = -3.190, -1.592, .247, .860, 1.06
    cabinet(b, s, xf, .28, y0, y1, z0, z1, GRID, cables=((-2.80, .75), (-2.10, .75)))
    x = door(b, s, xf, y0 + .010, y1 - .025, -3.182, -2.300, material=GRID)
    for z in (-3.060, -2.430):                                  # long strap hinges ending in a lock
        b.cyl((s * (x + .008), y1 - .030, z), .011, .055, 'z', CAST, 10)
        b.box((s * (x + .006), .665, z), (.010, .33, .030), GRID, .003, 1)
        b.box((s * (x + .016), .505, z), (.026, .030, .050), CAST, .004, 1)
    x = door(b, s, xf, y0 + .010, y1 - .025, -2.286, z1 - .008, material=GRID)
    a, c, p, q = -2.255, -1.640, .292, .790
    b.box((s * (x + .008), (p + q) / 2, (a + c) / 2), (.018, q - p, c - a), GRID, .006, 1)
    frame(b, s, x + .018, p, q, a, c, [(p + .030, q - .030, a + .030, c - .030)], GRID, .008)
    for z in (a + .015, c - .015):
        for y in (p + .015, (p + q) / 2, q - .015):
            bolt(b, s, x + .020, y, z, .007, .007)


def moha(D):
    s = MOHA_ROW_SIDE
    R, L = ('R', 'L') if s < 0 else ('L', 'R')
    row = R1K + ', R2-405 (モハ210-5067 の海側), I1 (211s), M2 (形状), M1 (K1 の海側)'
    far = R1K
    D('underframe_C', '床下横梁', '', 'M4', 'assumed', underframe, 1, note='梁の間隔と寸法は推定')
    D('floor_pipes_C', '床下配管・電線ダクト', '', '-', 'assumed', floor_pipes,
      [(-.30, .019, -5.10, 5.10, PAINT), (-.235, .015, -5.05, 5.05, PAINT), (-.36, .012, -4.4, 4.6, 'mat_copper')], (-.05, .16, -5.05, 5.05), note='経路は推定')
    _ends(D, (1, -1), R1K, 'photo')
    _ducts(D, 'クモハの M4 からの類推 (同じ C-DT56)', 'assumed')
    D(f'converter_{R}', '補助電源装置 (DC-DCコンバータ)', 'C-SC25', row, 'photo', converter, s)
    D(f'louvre_box_{R}', 'ルーバー付き機器箱 (名称未確認)', '', row, 'photo', louvre_box, s)
    D(f'compressor_box_{R}', 'コンプ制御装置 (空気圧縮機の制御箱)', '', row, 'photo', control_box, s, dz=.21)

    def loops(b):
        loop(b, s, .98, [(-1.330, .84), (-1.390, .80), (-1.470, .70), (-1.560, .655), (-1.660, .70), (-1.735, .76)], .013)
        loop(b, s, .92, [(-1.330, .78), (-1.440, .82), (-1.500, .74), (-1.560, .705), (-1.620, .76), (-1.690, .90)], .010)
        b.tube([(s * .95, TOP, -1.50), (s * .95, .815, -1.50), (s * .95, .800, -1.56), (s * .95, .815, -1.62), (s * .95, TOP, -1.62)], .014, CP, 10, bend=.03)
        for z in (-1.50, -1.62):
            b.cyl((s * .95, FLOOR - .008, z), .024, .016, 'y', CAST, 6)
    D(f'hose_loop_{R}', '機器箱の間に垂れる電線と配管', '', R1K + ', I1 (211s), M2 (SCV)', 'photo', loops, note='垂れ方は写真。左右位置は推定')
    D(f'compressor_{R}', '電動空気圧縮機', 'C-MH3093-C2000ML', 'M2 (5042), I1 (211q), R1 (高さ), W1', 'photo', compressor, s, dz=.21)
    D(f'tall_box_{R}', UNK, '', row, 'photo', tall_box, s, -4.940, note='クハとサハの箱と同じ幅。ブレーキ制御装置の可能性。' + DET)

    def tanks(b):
        reservoir(b, s * .79, .765, -3.615, -2.415, .188)
        inscription(b, s, .977, .790, -3.020, .170, .044)
        b.cyl((s * .79, .765, -3.68), .012, .16, 'z', CAST, 8)
        reservoir(b, .10, .690, -3.820, -2.330, .252, -1)
        for z in (-2.62, -3.52):
            inscription(b, -s, .352, .600, z, .20, .044)
        b.box((-s * .43, .800, -3.335), (.10, .165, .165), GRID, .008, 1)
        b.box((-s * .43, .960, -3.335), (.05, .16, .05), PAINT, .003, 1)
        b.cyl((-s * .43, .665, -3.335), .022, .11, 'y', CAST, 10)
        for z in (-2.485, -3.640):
            b.cyl((.10, .395, z), .011, .09, 'y', CAST, 8)
            b.box((.10, .345, z), (.055, .008, .014), CAST)
        reservoir(b, .10, .720, -4.900, -4.130, .186)
        for z in (-4.30, -4.65):
            inscription(b, -s, .286, .665, z, .15, .034)
    D('air_reservoirs_C', '空気だめ 3本', '', R1K + ', R2-405', 'photo', tanks, note='外側の1本は海側から、大小の2本は両側から写る。径と左右位置は両側の見え方から決めた')

    def small(b):
        cabinet(b, s, 1.07, .60, .472, .815, -2.130, -1.720, GRID, cables=((-1.92, .70),))
        x = door(b, s, 1.07, .480, .790, -2.122, -1.728, (-2.05, -1.80), strap=.05, material=GRID)
        inscription(b, s, x, .645, -1.925, .185, .044)
    D(f'small_box_{R}', UNK, '', R1K + ', R2-405', 'photo', small, note=DET)
    D(f'air_unit_{L}', '縦の円筒2本と配管の一群 (除湿装置の可能性)', '', far, 'photo', dryer, -s, note='名称は未確認。奥行きと裏側は推定')

    def box_a(b):
        z0, z1 = 3.470, 4.000
        cabinet(b, -s, 1.06, .50, .422, .815, z0, z1, GRID, cables=((3.72, .70),))
        x = door(b, -s, 1.06, .430, .790, z0 + .008, z1 - .008, (z0 + .10, z1 - .10), strap=.05, material=GRID)
        inscription(b, -s, x, .582, 3.755, .22, .062)
        b.box((-s * .78, .345, 3.655), (.36, .030, .70), PAINT, .003, 1)
        for z in (3.40, 4.018):
            b.box((-s * .74, .62, z), (.05, .56, .030), PAINT, .003, 1)
    D(f'box_a_{L}', UNK, '', far, 'photo', box_a, note=DET)

    def box_b(b):
        z0, z1, y0, y1, xf = 1.805, 3.250, .315, .905, 1.06
        cabinet(b, -s, xf, .40, y0, y1, z0, z1, GRID, cables=((2.1, .75), (2.6, .75), (3.0, .75)))
        x = door(b, -s, xf, y0 + .008, y1 - .012, z0 + .008, z1 - .008, material=GRID)
        inscription(b, -s, x, .602, 2.515, .040, .100)
        for z, k in ((3.105, 1), (1.955, -1)):                  # lifting shackles at the upper corners
            b.tube([(-s * (x + .004), .770, z + k * .050), (-s * (x + .020), .800, z + k * .040), (-s * (x + .022), .855, z - k * .020), (-s * (x + .004), .872, z - k * .060)], .012, GREYPIPE, 8, bend=.02)
        for xx in (xf - .10, .55):
            b.box((-s * xx, .280, (z0 + z1) / 2), (.060, .060, z1 - z0), PAINT, .003, 1)
        for z in (z0 + .05, 2.53, z1 - .05):
            b.box((-s * .80, .262, z), (.52, .030, .060), PAINT, .003, 1)
    D(f'box_b_{L}', UNK, '', far + ', I1 (K20 編成の山側、遠景)', 'photo', box_b, note='上の両角の金具は吊り上げ用と推定。' + DET)
    D(f'frame_unit_{L}', '円筒と、向こうが透ける薄板の段がある枠 (名称未確認)', '', far, 'photo', frame_unit, -s, note='奥行きと裏側は推定')

    def box_c(b):
        z0, z1, y0, y1, xf = -1.310, .235, .228, .885, 1.06
        cabinet(b, -s, xf, .34, y0, y1, z0, z1, GRID, cables=((-.95, .75), (-.20, .75)))
        x = door(b, -s, xf, y0 + .008, .840, -.532, z1 - .008, material=GRID)
        door(b, -s, xf, y0 + .008, .840, z0 + .008, -.546, material=GRID)
        b.box((-s * (xf + .006), .862, (z0 + z1) / 2), (.014, .040, z1 - z0 - .02), GRID, .003, 1)
        inscription(b, -s, x, .450, -.160, .190, .026)
        for a, c in ((z0 + .008, -.546), (-.532, z1 - .008)):
            for z in (a + .035, c - .035):
                for y in (.300, .535, .770):
                    bolt(b, -s, x, y, z, .008, .008)
    D(f'box_c_{L}', UNK, '', far + ', I1 (K20 編成の山側、遠景)', 'photo', box_c, note=DET)


def saha(D):
    sil = 'M1 (10cars の遠景シルエット)'
    D('underframe_C', '床下横梁', '', 'M4', 'assumed', underframe, 1, note='梁の間隔と寸法は推定')
    D('floor_pipes_C', '床下配管', '', '-', 'assumed', floor_pipes,
      [(.12, .019, -5.10, 5.10, PAINT), (.05, .015, -5.05, 5.05, PAINT), (-.03, .015, -5.0, 5.0, CAST)], note='経路は推定')
    _ends(D, (1, -1), '他の3両の R1 からの類推', 'assumed')
    D('brake_box_R', '機器箱 (ブレーキ制御装置と推定)', '', 'I1 (k17), R2-401 (K9), M1 (K1)', 'photo', tall_box, -1, .20, xb=.64,
      note='3編成の斜め写真のカメラを逆算して z 0.2〜0.8 (誤差 ±0.5 m)。形は同じ幅のモハ・クハの箱に合わせた')

    def tanks(b):
        reservoir(b, -.42, .665, -1.78, -.24, .165)
        reservoir(b, .10, .740, -1.55, -.30, .125, -1)
    D('air_reservoirs_C', '空気だめ', '', sil + ', I1 (k17)', 'assumed', tanks, note='シルエットの塊をクハと同種の空気だめと解釈。本数と径は推定')

    def small(b):
        plain_box(b, -1, 1.07, 1.54, .33, .930, .62, .22, 1, 2, tag=False)
    D('small_box_C', UNK, '', sil, 'assumed', small, note='シルエットのみ。' + DET)

    def stub(b):
        b.box((-.55, .90, -4.40), (.26, .19, .32), PAINT, .006, 1)
        b.box((-.55, .803, -4.40), (.20, .010, .26), PAINT, .002, 1)
        hbolts(b, [(-.55 + i * .08, .800, -4.40 + j * .10) for i in (1, -1) for j in (1, -1)], .009)
        for z in (-4.50, -4.30):
            hanger(b, -.55, z, .97)
        cable(b, (-.418, .90, -4.40), .05)
    D('junction_box_C', '小形の接続箱 (推定)', '', sil, 'assumed', stub, note='シルエットのみ')


def kuha(D):
    S, M = -1, 1
    sil = R1K + ', M5 (シルエット)'
    D('underframe_C', '床下横梁', '', 'M5', 'assumed', underframe, 1, note='梁の間隔と寸法は推定')
    D('floor_pipes_C', '床下配管', '', '-', 'assumed', floor_pipes,
      [(-.16, .019, -5.10, 5.10, PAINT), (-.09, .015, -5.05, 5.05, PAINT), (.02, .012, -5.0, 3.0, 'mat_copper')], note='経路は推定')
    _ends(D, (1,), sil, 'photo')
    D('cradle_R', '吊り枠 (用途未確認)', '', sil, 'photo', cradle, S, -5.180, -4.725, (.285, .600), .165, .245, -4.830, note=CRADLE)
    D('box_a_C', '両側に表記のある低い箱 (名称未確認)', '', sil + ', M1 (10cars)', 'photo', lettered_case, -4.390, -3.710, note='両側から同じ高さに見えるので車体の中央をまたぐ箱と判断。幅は推定。' + DET)

    def ups(b):
        upright(b, M, 1.00, -4.720, .520, .880, .120, .10, .075)
        upright(b, M, 1.00, -3.675, .565, .880, .115)
        upright(b, M, 1.00, -3.290, .520, .870, .120, .10)
        b.cyl((M * 1.00, .760, -3.190), .012, .24, 'y', CAST, 8)
        b.cyl((M * 1.00, .640, -3.190), .018, .030, 'y', 'mat_copper', 8)
        b.box((M * 1.00, .94, -3.190), (.06, .19, .030), PAINT, .003, 1)
    D('uprights_L', '縦長の部品3点 (名称未確認)', '', sil, 'photo', ups, note='外形と位置は写真。何の部品かは不明')

    def box_b(b):
        z0, z1, y0, y1, xf = -2.620, -2.170, .442, .830, 1.06
        cabinet(b, M, xf, .62, y0, y1, z0, z1, GRID, cables=((-2.32, .72),))
        x = door(b, M, xf, y0 + .008, y1 - .025, z0 + .008, z1 - .008, (z0 + .09, z1 - .09), strap=.06, material=GRID)
        inscription(b, M, x, .582, -2.390, .165, .040)
        loop(b, M, .90, [(-2.640, .72), (-2.720, .80), (-2.780, .92), (-2.830, .87), (-2.930, .765), (-3.030, .80), (-3.120, .90)], .011)
        loop(b, M, .84, [(-2.660, .74), (-2.760, .84), (-2.860, .86), (-2.950, .82), (-3.080, .84), (-3.150, .92)], .010)
        b.cyl((M * .92, .760, -2.070), .030, .13, 'y', CAST, 10)
        b.cyl((M * .92, .650, -2.070), .012, .12, 'y', 'mat_copper', 8)
        b.box((M * .92, .92, -2.070), (.06, .22, .05), PAINT, .004, 1)
    D('box_b_L', UNK, '', sil, 'photo', box_b, note=DET)

    def tanks(b):
        reservoir(b, M * .79, .738, -2.005, -.800, .187)
        inscription(b, M, .977, .770, -1.405, .165, .040)
        reservoir(b, S * .30, .690, -1.740, -.860, .222, -1)
        for z in (-1.500, -1.400, -1.310):
            b.cyl((S * .30, .395, z), .011, .15, 'y', CAST, 8)
            b.cyl((S * .30, .310, z), .018, .022, 'y', 'mat_copper', 8)
    D('air_reservoirs_C', '空気だめ 2本', '', sil, 'photo', tanks, note='山側の1本は円筒の外形と表記が写る。もう1本は両側から下半分が見える')
    D('brake_box_R', '機器箱 (ブレーキ制御装置と推定)', '', sil + ', I1 (k17 = 5312、同じ3次車)', 'photo', tall_box, S, -1.080, note='5312 の斜め写真のカメラを逆算し、同じ位置と確認。' + DET)

    def valves(b):
        x = M * .55
        b.tube([(x, TOP, -.42), (x, .855, -.42), (x, .855, .72), (x, TOP, .72)], .012, CAST, 8, bend=.03)
        valve_unit(b, x, .735, -.360, .85)
        b.cyl((x, .620, -.360), .010, .12, 'y', CAST, 8)
        valve_unit(b, x, .800, -.020, 1.45)
        for z in (-.085, .045):
            b.cyl((x, .800, z), .042, .12, 'y', PAINT, 14, bevel=.006)
        b.lathe([(.055, 0), (.030, -.05), (.012, -.06), (.010, -.14), (0, -.14)], (x, .715, -.020), 'y', CAST, 14)
        valve_unit(b, x, .795, .110, .70)
        b.box((x, .925, .490), (.09, .15, .10), CAST, .006, 1)
        b.tube([(x, .860, .460), (x, .615, .460), (x, .615, .530), (x, .860, .530)], .009, CAST, 8, bend=.02)
        b.tube([(S * .50, .72, -.500), (S * .70, .70, -.42), (S * .80, .60, -.385), (S * .80, .50, -.43), (S * .72, .455, -.500)], .011, RUB, 8, bend=.05)
        for z in (-.42, .15, .72):
            b.box((x, .945, z), (.05, .17, .030), PAINT, .003, 1)
    D('valves_L', '電磁弁・締切コック類 (推定)', '', sil, 'photo', valves, note='輪郭と位置は写真。種類と左右位置は推定')
    D('ats_pt_R', 'ATS-PT 装置箱', 'ATS-PT', 'M6 (形状), R1・M5 (位置), I1 (k17 = 5312)', 'photo', ats_pt, S, 3.225, 3.825, .212)

    def side_box(b):
        z0, z1, y0, y1, xf = 3.945, 4.325, .475, .815, 1.05
        cabinet(b, M, xf, .62, y0, y1, z0, z1, GRID, cables=((4.13, .72),))
        x = door(b, M, xf, y0 + .008, y1 - .025, z0 + .008, z1 - .008, material=GRID)
        inscription(b, M, x, .650, 4.140, .180, .036)
        for z in (z0 - .008, z1 + .008):
            b.box((M * .85, y0 + .060, z), (.10, .060, .026), CAST, .004, 1)
        loop(b, M, .84, [(3.945, .72), (3.900, .74), (3.860, .66), (3.835, .64)], .010)
        loop(b, M, .84, [(2.880, .93), (2.960, .84), (3.050, .715), (3.130, .80), (3.180, .92)], .010)
    D('side_box_L', UNK, '', sil, 'photo', side_box, note=DET)

    def hose(b):
        x = S * 1.13
        b.tube([(x, TOP, 4.60), (x, .985, 4.60), (x, .985, 4.98)], .012, GRID, 8, bend=.03)
        b.cyl((x, .975, 4.86), .024, .06, 'y', 'mat_porcelain', 12)
        b.box((S * 1.165, .975, 4.86), (.07, .012, .016), ALU, .003, 1)
        b.box((x, .925, 5.05), (.010, .22, .085), LIGHT, .003, 1)
        b.box((x, .945, 5.155), (.010, .17, .075), LIGHT, .003, 1)
        b.box((x, TOP - .006, 5.10), (.08, .014, .22), PAINT, .002, 1)
        for z in (5.045, 5.155):
            b.cyl((x, .870, z), .016, .045, 'y', CAST, 6)
    D('hose_bracket_R', '空気配管取出し・ホース受け', '', 'M6 (PT-211-Tc), R1, M5', 'photo', hose, note='台車へのホース本体は台車側で扱う')

    def tank(b):
        z0, z1, xc, w, y0, y1 = .87, 2.78, .10, 1.10, .29, .925
        b.box((xc, (y0 + y1) / 2, (z0 + z1) / 2), (w, y1 - y0, z1 - z0), STEEL, .045, 2)
        for i in range(4):                                     # stiffening bands and hangers
            z = z0 + .16 + (z1 - z0 - .32) * i / 3
            b.box((xc, (y0 + y1) / 2, z), (w + .018, y1 - y0 + .014, .040), PAINT, .006, 1)
            for k in (1, -1):
                b.box((xc + k * (w / 2 + .022), .965, z), (.034, .14, .05), PAINT, .003, 1)
                b.box((xc + k * (w / 2 + .030), TOP - .006, z), (.10, .014, .09), PAINT, .002, 1)
                hbolts(b, [(xc + k * (w / 2 + .052), TOP - .012, z)], .011)
        b.cyl((xc + .25, y0 - .010, z1 - .35), .060, .030, 'y', CAST, 16)          # drain and inspection covers
        b.cyl((xc + .25, y0 - .035, z1 - .35), .038, .030, 'y', CAST, 6)
        b.cyl((xc - .20, y0 + .002, z0 + .50), .110, .022, 'y', STEEL, 24)
        hbolts(b, [(xc - .20 + .093 * math.cos(a), y0 - .008, z0 + .50 + .093 * math.sin(a)) for a in [math.pi * k / 4 for k in range(8)]], .008, .008)
        b.tube([(xc + .30, .84, z1 - .01), (xc + .30, .84, z1 + .14), (xc + .30, TOP, z1 + .14)], .030, STEEL, 12, bend=.07)
        b.cyl((xc + .30, .84, z1 + .012), .044, .024, 'z', CAST, 12)
    D('toilet_tank_C', '便所用タンク (水タンクまたは汚物処理装置)', '', 'M1 (10cars のシルエット), I1 (k17)', 'assumed', tank,
      note='便所なしの M5 には無く、便所付き編成の遠景にだけある塊。幅、左右位置、細部は推定')
    _cab_end(D, -1, ('M6 (反対側から類推), R1', 'photo'), ('M6', 'photo'), (-1, 'M6', 'photo'))
    D('cab_box_L', '乗務員ステップの後ろの角の丸い箱 (名称未確認)', '', R1K, 'photo', cab_box, M, -1, note='奥行きは推定')


def build_underfloor(car_root, car):
    """Create `underfloor` under car_root for one entry of data/formation.json `cars`."""
    _materials()
    n = node('underfloor', car_root)
    kind = car['id'].split('2')[0]
    n['unmodelled'] = ' / '.join(GAPS[kind])
    {'kumoha': kumoha, 'moha': moha, 'saha': saha, 'kuha': kuha}[kind](Maker(n))
    return n
