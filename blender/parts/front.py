"""Cab front, couplings ends and lettering. Same cab-forward frame as body.py.

Measured from M3 (Kuha 210-5315 of set K20) and M1; the Kumoha keeps its gangway hood,
the Kuha has none and shows the bare stainless frame with its hood catches.
"""
import math, os
import bpy, bmesh
from mathutils import Vector, Matrix
from core import Build, node, mat
import body
from body import zface, rrect, rpoly, width, front_window, FRONT, SIDE, HALF, CAB_Z, MID_Z, REAR_Z, CREW_Z, MASK_Z, ROOT

TEX = os.path.join(ROOT, 'assets', 'textures')


def sheet(poly, off, step=.07, classify=None, mats=('mat_glass_window',), ys=()):
    """Polygon laid on the cab front, `off` metres proud of it, split into the given materials."""
    bm = bmesh.new()
    bm.faces.new([bm.verts.new((x, y, 0)) for x, y in poly])
    X, Y = [p[0] for p in poly], [p[1] for p in poly]
    cuts = [((x, 0, 0), (1, 0, 0)) for x in _range(min(X), max(X), step)] + [((0, y, 0), (0, 1, 0)) for y in [*_range(min(Y), max(Y), .12), *ys]]
    for co, no in cuts:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no)
    for v in bm.verts:
        v.co.z = zface(v.co.x, v.co.y) + off
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if sum(f.normal.z for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    out = {}
    for m in mats:
        out[m] = bm.copy()
        kill = [f for f in out[m].faces if (classify(f.calc_center_median()) if classify else mats[0]) != m]
        bmesh.ops.delete(out[m], geom=kill, context='FACES')
    bm.free()
    return out


def _range(a, b, s):
    n = max(1, int((b - a) / s))
    return [a + (b - a) * i / n for i in range(1, n)]


def loop_strip(b, polys, material, close=False):
    """Skin between successive closed outlines given as 3D points."""
    bm = bmesh.new()
    R = [[bm.verts.new(p) for p in P] for P in polys]
    n = len(R[0])
    for A, B in zip(R, R[1:]):
        for i in range(n):
            bm.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]))
    if close:
        bm.faces.new(R[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    b.add(bm, material)


def on(poly, off):
    return [(x, y, zface(x, y) + off) for x, y in poly]


def above(poly, y0):
    """Part of a polygon at or above y0."""
    out = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        if a[1] >= y0:
            out.append(a)
        if (a[1] >= y0) != (b[1] >= y0):
            t = (y0 - a[1]) / (b[1] - a[1])
            out.append((a[0] + (b[0] - a[0]) * t, y0))
    return out


GLASS = -.012                                                  # glass behind the front skin
PANEL = GLASS - FRONT['numberPlate']['behindGlass'] - .008     # offset of the panel from the front skin


def build_windows(cx):
    g, t = Build(), Build()
    for s in (1, -1):
        dark = (FRONT['darkBelow']['jrSide' if s > 0 else 'numberSide'], FRONT['panelBottomY'])   # driver's side has the deeper lower panel

        def cls(c, d=dark):
            return 'mat_glass_frit' if c.y < d[0] else 'mat_glass_window' if c.y < d[1] else 'mat_glass_clear'
        for m, bm in sheet(front_window(s, -.012), GLASS, classify=cls, mats=('mat_glass_window', 'mat_glass_frit', 'mat_glass_clear'), ys=dark).items():
            g.add(bm, m)
        # grey panel behind the upper part of the glass; it carries the number plate (M3)
        P = above(front_window(s, -.016), dark[1])
        for m, bm in sheet(P, PANEL, mats=('mat_paint_cab_panel',)).items():
            t.add(bm, m)
        X = [q[0] for q in P if abs(q[1] - dark[1]) < 1e-6]
        t.box(((min(X) + max(X)) / 2, dark[1] + .006, zface(s * .9, dark[1]) + PANEL - .05), (max(X) - min(X), .012, .10), 'mat_paint_cab_panel')
        G = lambda g, o: on(front_window(s, g), o)             # one thick black rubber straight around the glass (M3, M1, I1 k20)
        loop_strip(t, [G(.001, -.004), G(.001, .003), G(-.004, .0055), G(-.010, .0045), G(-.013, .001), G(-.024, -.0075), G(-.027, GLASS), G(-.027, -.03)], 'mat_rubber')
        O = front_window(s, -.0275)                            # dark reveal of the opening behind the rubber
        loop_strip(t, [on(O, -.028), [(x, y, 9.585) for x, y in O]], 'mat_cab_lining')
    # destination sign glass and frame; the sign surface itself is a separate display node
    w, h = FRONT['display']['size']
    yc = FRONT['display']['yCentre']
    for m, bm in sheet(rrect(0, yc, w, h, FRONT['display']['radius'], 12), -.010, mats=('mat_glass_display',)).items():
        g.add(bm, m)
    rad, rim = FRONT['display']['radius'], FRONT['display']['rim']      # only a thin dark edge shows on the real window (S6)
    ring = lambda o: rrect(0, yc, w + 2 * o, h + 2 * o, rad + o, 12)
    loop_strip(t, [on(ring(.001), -.002), on(ring(.0005), .0015), on(ring(-rim + .001), .001), on(ring(-rim), -.0005), on(ring(-rim), -.05)], 'mat_rubber')
    # wipers: arm, blade and pivot (M3)
    for px, py, ex, ey, bl in ((.875, 2.33, .575, 2.68, .42), (-.90, 2.05, -.545, 2.36, .42)):
        z = lambda x, y, o: zface(x, y) + o
        t.cyl((px, py, z(px, py, .012)), .02, .05, 'z', 'mat_paint_black', 20, bevel=.004)
        d = Vector((ex - px, ey - py, 0)).normalized()
        n = Vector((-d.y, d.x, 0)) * .017                       # two parallel arms, joined by a solid root and a short link at the blade
        for k in (-1, 1):
            p, q = Vector((px, py, 0)) + n * k, Vector((ex, ey, 0)) + n * k - d * (.03 if k * n.y > 0 else 0)
            t.rod((p.x, p.y, z(p.x, p.y, .045)), (q.x, q.y, z(q.x, q.y, .036)), .0062, 'mat_paint_black', 8)
        q = Vector((ex, ey, 0)) + n * (1 if n.y > 0 else -1) - d * .03
        t.rod((q.x, q.y, z(q.x, q.y, .036)), (ex, ey, z(ex, ey, .032)), .0062, 'mat_paint_black', 8)
        root = [Vector((px, py, 0)) + d * u + n * w for u, w in ((-.03, -1.3), (.02, -1.55), (.17, -.75), (.17, .75), (.02, 1.55), (-.03, 1.3))]
        t.prism([(v.x, v.y) for v in root], 'z', z(px, py, .034), z(px, py, .052), 'mat_paint_black')
        t.cyl((px, py, z(px, py, .054)), .008, .008, 'z', 'mat_aluminium', 12)
        a, c = (ex, ey - bl * .5), (ex, ey + bl * .5)           # blades park upright beside the gangway
        t.rod((*a, z(*a, .010)), (*c, z(*c, .010)), .007, 'mat_rubber', 8)
        for u in (-.42, -.21, 0, .21, .42):                     # clips of the blade holder
            y = ey + bl * u
            t.box((ex, y, z(ex, y, .020)), (.016, .045, .016), 'mat_paint_black', .003)
        t.rod((ex, ey - bl * .42, z(ex, ey - bl * .42, .028)), (ex, ey + bl * .42, z(ex, ey + bl * .42, .028)), .0045, 'mat_paint_black', 8)
    t.box((1.10, 2.31, zface(1.10, 2.31) + .002), (.030, .030, .012), 'mat_paint_black', .003)      # small latch beside the bar (M3, M1)
    t.rod((1.10, 2.305, zface(1.10, 2.31) + .010), (1.10, 2.335, zface(1.10, 2.31) + .030), .006, 'mat_paint_black', 10)
    for xa, xb, y in ((.61, 1.19, 2.25), (-.64, -1.20, 2.00)):   # grab bars below the glass
        t.tube([(xa, y, zface(xa, y) - .004), (xa, y, zface(xa, y) + .03), (xb, y, zface(xb, y) + .03), (xb, y, zface(xb, y) - .004)], .008, 'mat_paint_black', 10, .015)
    cx.out(g, 'front_glass')
    cx.out(t, 'front_trim')


def build_lamps(cx):
    """Lamp housings with separate headlight and taillight lens nodes on each side."""
    lc, b = FRONT['lampCase'], Build()
    y, (W, H) = lc['yCentre'], lc['size']
    cab = 'front' if cx.s > 0 else 'rear'
    for s in (1, -1):
        X = s * lc['xCentre']
        a, c = rrect(X, y, W, H, .045), rrect(X, y, W - .012, H - .012, .04)
        z0 = zface(X, y)
        flat = lambda P, o: [(p[0], p[1], z0 + (zface(p[0], p[1]) - z0) + o) for p in P]
        loop_strip(b, [flat(rrect(X, y, W + .012, H + .012, .05), .0008), flat(rrect(X, y, W + .010, H + .010, .049), .004), flat(a, .003)], 'mat_rubber')
        loop_strip(b, [flat(a, -.002), flat(a, .007), flat(c, .010)], 'mat_paint_case')
        # face plate around the two wells
        LW = FRONT['lampWells']
        hw = LW['height']
        wells = [(s * LW['head']['x'], LW['head']['width'], LW['head']['lens']), (s * LW['tail']['x'], LW['tail']['width'], LW['tail']['lens'])]
        plate = Build()
        plate.prism(c, 'z', z0 - .012, z0 + .009, 'mat_paint_case')
        o = body._obj(plate.bm, '_pl')
        for v in o.data.vertices:
            v.co.z += zface(v.co.x, v.co.y) - z0
        body.cut(o, [body.prism_bm(rrect(wx, y, ww, hw, .032), 'z', z0 - .2, z0 + .2) for wx, ww, _ in wells])
        bm = bmesh.new()
        bm.from_mesh(o.data)
        b.add(bm, 'mat_paint_case')
        d = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(d)
        for i, (wx, ww, r) in enumerate(wells):
            zf = zface(wx, y)
            circ = [(wx + r * math.cos(t), y + r * math.sin(t)) for t in (math.radians(-45 + 360 * (k + .5) / 28) for k in range(28))]
            loop_strip(b, [on(rrect(wx, y, ww, hw, .032), .008), on(rrect(wx, y, ww - .010, hw - .010, .030), .002), [(*p, zf - .055) for p in rrect(wx, y - .004, max(ww * .74, 2 * r + .012), .165, .05)], [(*p, zf - .062) for p in circ]], 'mat_paint_case')
            b.lathe([(r, 0), (r, -.03), (r * .55, -.065), (0, -.08)], (wx, y, zf - .062), 'z', 'mat_reflector', 36)
            b.lathe([(r + .004, -.004), (r + .004, .008), (r - .006, .010), (r - .006, -.004)], (wx, y, zf - .062), 'z', 'mat_paint_black', 36)
            L = Build()
            dome = .034 if i else .022
            L.lathe([(r - .004, -.002)] + [((r - .004) * math.cos(a), dome * math.sin(a)) for a in (math.pi / 2 * k / 8 for k in range(9))], (0, 0, 0), 'z', 'mat_lens_tail' if i else 'mat_lens_head', 36)
            kind = 'taillight' if i else 'headlight'
            side = 'L' if s * cx.s > 0 else 'R'
            L.bm.transform(Matrix.Translation((wx, y, zf - .058)))
            cx.out(L, f'{kind}_{cab}_{side}', loc=(wx, y, zf - .058))
        for bx, by in ((-.283, .064), (-.283, -.064), (s * .033, .122), (s * .033, -.122), (.283, .064), (.283, -.064)):
            b.cyl((X + bx, y + by, zface(X + bx, y + by) + .010), .0055, .004, 'z', 'mat_steel_cast', 10)
        step_bar(b, s)
    cx.out(b, 'front_lamps')


def step_bar(b, s):
    """Foot step on the mask: white box, both ends cut off obliquely, closed, with a dark tread let into the top (M1 F-9, M6, M7)."""
    S = FRONT['stepBar']
    lo, hi = S['xCentre'] - S['width'] / 2, S['xCentre'] + S['width'] / 2
    c, e = S['endCut']
    z = lambda x, o: zface(s * x, 1) + o

    def plan(g, d):
        out = min(d, e)
        pts = [(hi - g, -.010), (hi - g, out), (hi - c, d), (lo + c, d), (lo + g, out), (lo + g, -.010)]
        return [(s * x, z(x, o)) for x, o in pts]
    n, bm, D = 6, bmesh.new(), S['depth']
    rings = [(.003, D - .006, S['yTop']), (0, D - .001, S['yTop'] - .001), (0, D, S['yTop'] - .004), (0, D - .002, S['yBottom'] + .008),
             (.003, D - .010, S['yBottom']), (.012, .012, S['yBottom'] - .026)]
    V = [[bm.verts.new((x, y, zz)) for x, zz in plan(g, d)] for g, d, y in rings]
    for A, B in zip(V, V[1:]):
        for i in range(n):
            bm.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]))
    bm.faces.new(V[0])
    bm.faces.new(V[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    b.add(bm, 'mat_paint_white')
    b.prism(plan(.014, D - .012), 'y', S['yTop'] - .002, S['yTop'] + .0012, 'mat_tread')
    for i in range(1, 5):                                      # ribs of the tread
        d, g = (D - .014) * i / 5, .020 + max(0, (D - .014) * i / 5 - e) * c / (D - e)
        b.rod((s * (hi - g), S['yTop'] + .001, z(hi - g, d)), (s * (lo + g), S['yTop'] + .001, z(lo + g, d)), .0016, 'mat_tread', 6)


def door_panel(b, z, w, y0, y1, win, material='mat_stainless_door'):
    """Gangway door facing +z with a rounded glazed opening."""
    o = body._obj(body.prism_bm(rrect(0, (y0 + y1) / 2, w, y1 - y0, .05), 'z', z - .03, z), '_gd')
    body.cut(o, [body.prism_bm(rrect(*win), 'z', z - .2, z + .2)])
    bm = bmesh.new()
    bm.from_mesh(o.data)
    b.add(bm, material)
    d = o.data
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(d)
    x, y, ww, h, r = win
    P = lambda g, zz: [(*p, zz) for p in rrect(x, y, ww + g, h + g, max(r + g / 2, .01))]
    loop_strip(b, [P(.022, z - .002), P(.018, z + .003), P(-.018, z + .003), P(-.018, z - .02)], 'mat_rubber')
    b.prism(rrect(x, y, ww, h, r), 'z', z - .018, z - .012, 'mat_glass_window')


def build_gangway_front(cx):
    """Stainless frame flush with the front, door a little behind it, open space under the sill (M3, M1, I1 k20)."""
    b = Build()
    G = FRONT['gangway']
    H, y0, y1, ys, xs = G['half'], G['yBottom'], G['yTop'], G['sillBottom'], G['sillHalf']
    zf = CAB_Z + .002                                          # face of the frame
    zd = zf - .018                                             # face of the door leaf
    o = body._obj(body.prism_bm([(-H, y0), (-xs, y0), (-xs, ys), (xs, ys), (xs, y0), (H, y0), (H, y1), (-H, y1)], 'z', zf - .030, zf), '_fp')
    body.cut(o, [body.prism_bm(rrect(0, 2.115, .716, 1.866, .085), 'z', zf - .2, zf + .2)])
    bm = bmesh.new()
    bm.from_mesh(o.data)
    b.add(bm, 'mat_stainless_body')
    d = o.data
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(d)
    outer, inner = rrect(0, 2.115, .716, 1.866, .085), rrect(0, 2.115, .690, 1.840, .072)
    loop_strip(b, [[(*q, zd - .004) for q in P] for P in (outer, inner)], 'mat_rubber')            # dark gap around the door
    door_panel(b, zd, .692, 1.19, 3.038, (0, 2.50, .585, .98, .05))
    b.box((0, 1.065, zf - .16), (2 * H, .16, .012), 'mat_paint_black')                             # dark space under the sill
    b.box((0, 1.137, zf - .09), (2 * xs, .012, .14), 'mat_paint_black')
    for s in (1, -1):
        b.box((s * (xs + .004), 1.065, zf - .09), (.008, .13, .14), 'mat_paint_black')
    for y in (1.82, 1.50):                                     # grab bars across the door (M3)
        L = .27 if y > 1.6 else .16
        b.tube([(-L, y, zd - .002), (-L, y, zd + .034), (L, y, zd + .034), (L, y, zd - .002)], .008, 'mat_stainless_body', 10, .015)
        for k in (-1, 1):
            b.cyl((k * L, y, zd + .002), .016, .005, 'z', 'mat_stainless_dull', 14)
    b.box((.330, 1.925, zd + .004), (.032, .092, .012), 'mat_paint_white', .004)
    b.rod((.324, 1.918, zd + .010), (.324, 1.918, zd + .030), .010, 'mat_paint_black', 12)
    b.rod((.330, 1.918, zd + .028), (.235, 1.914, zd + .030), .009, 'mat_paint_black', 12)
    # foot plate folded up against the door, on two hinges with a catch between them
    P = [(-.298, 1.175), (.298, 1.175), (.298, 1.265)] + [(.175 + .123 * math.cos(math.radians(a)), 1.265 + .098 * math.sin(math.radians(a))) for a in range(15, 91, 15)]
    P += [(-x, y) for x, y in P[:1:-1]]
    zp = zf + .010
    b.prism(P, 'z', zp, zp + .010, 'mat_stainless_dull', .002)
    b.rod((-.175, 1.366, zp + .003), (.175, 1.366, zp + .003), .005, 'mat_paint_black', 8)
    for x in (-.198, .198):
        b.box((x, 1.168, zf + .012), (.105, .032, .024), 'mat_paint_black', .008)
        b.cyl((x, 1.180, zp + .018), .011, .10, 'x', 'mat_steel_cast', 14)
        for k in (-.030, .030):
            b.box((x + k, 1.202, zp + .012), (.024, .046, .008), 'mat_steel_cast', .003)
            b.cyl((x + k, 1.212, zp + .017), .006, .006, 'z', 'mat_aluminium', 8)
    b.box((0, 1.200, zp + .013), (.034, .050, .010), 'mat_steel_cast', .003)
    b.box((0, 1.247, zp + .013), (.020, .050, .008), 'mat_aluminium', .003)
    b.rod((-.016, 1.196, zp + .020), (.020, 1.182, zp + .020), .005, 'mat_aluminium', 8)
    catches = [(s * .394, y) for s in (1, -1) for y in (2.86, 2.10, 1.34)]
    if not cx.car.get('gangwayHood'):
        for x, y in catches:                                   # slotted hood catches in the frame
            b.box((x, y, zf + .0005), (.026, .068, .003), 'mat_mesh_dark')
            b.box((x + .004, y - .006, zf + .002), (.014, .044, .006), 'mat_stainless_dull', .002)
            b.cyl((x + .003, y + .020, zf + .002), .005, .020, 'x', 'mat_steel_cast', 10)
        for x in (-.26, .26):
            b.cyl((x, 3.098, zf + .003), .010, .008, 'z', 'mat_steel_cast', 6)
        b.box((0, 3.046, zf + .004), (.06, .018, .012), 'mat_paint_black', .003)
    else:
        z1 = CAB_Z + .21
        hood(b, zf - .004, z1, 4, 1.115, 3.12)
        for x, y in catches:                                   # hooks from the frame to the hood, seen inside it
            sx = 1 if x > 0 else -1
            b.rod((sx * .405, y, zf + .010), (sx * .372, y, z1 - .045), .007, 'mat_stainless_body')
            b.box((sx * .388, y, z1 - .040), (.040, .040, .018), 'mat_aluminium', .004)
            b.box((x, y, zf + .004), (.034, .060, .010), 'mat_steel_cast', .003)
        b.box((0, 3.150, CAB_Z + .035), (.47, .050, .075), 'mat_paint_bogie', .006)     # plate and brackets between the sign and the hood (M1, I1 k20)
        for x in (-.225, .225):
            b.box((x, 3.165, CAB_Z + .055), (.095, .080, .115), 'mat_paint_bogie', .012)
            b.box((x, 3.205, CAB_Z + .030), (.040, .050, .050), 'mat_paint_bogie', .008)
            b.cyl((x, 3.170, CAB_Z + .118), .013, .012, 'z', 'mat_steel_cast', 6)
    cx.out(b, 'gangway_front')


def hood(b, z0, z1, n, y0=1.10, y1=3.09, w=.92, t=.07):
    """Folded rubber gangway bellows with a steel face frame at z1."""
    d = 1 if z1 > z0 else -1
    P = lambda g, z: [(*p, z) for p in rrect(0, (y0 + y1) / 2, w + 2 * g, y1 - y0 + 2 * g, .11 + g)]
    prof = []
    for i in range(n):
        a = z0 + (z1 - z0 - d * .04) * i / n
        m = (z1 - z0 - d * .04) / n
        prof += [(-.012, a + m * .08), (0, a + m * .3), (0, a + m * .7), (-.012, a + m * .92)]
    f = z1 - d * .04
    ring = [(prof[-1][0], prof[-1][1]), (.006, f), (.012, f + d * .006), (.012, z1 - d * .006), (.006, z1), (-t + .006, z1), (-t, z1 - d * .006), (-t, f)]
    back = [(-t, f)] + [(-t + .010 * (k % 2), f + (z0 - f) * k / (2 * n)) for k in range(1, 2 * n + 1)]
    loop_strip(b, [P(g, z) for g, z in prof], 'mat_rubber_bellows')       # grey folds, black face ring (I1 k20, M1)
    loop_strip(b, [P(g, z) for g, z in ring], 'mat_rubber')
    loop_strip(b, [P(g, z) for g, z in back], 'mat_rubber_bellows')


def build_skirt(cx):
    """Front skirt: flat centre, swept wings, side returns that taper downward, and the separate lower strip
    (M3, M1, I1 k20, M7 from the front; M6 PT-cathcher from the side)."""
    K, b = FRONT['skirt'], Build()
    P, E, H = K['plan'], K['rearEdge'], K['socketHole']
    hole = H['x'] * (1 if K['socketHoleSide'][cx.car['id'].split('2')[0]] == '+x' else -1)
    top, bot, flat, r = K['topY'], K['mainBottomY'], P['flatHalf'], P['cornerRadius']
    t1, t2 = math.radians(P['sweepDeg']), math.radians(87)
    z0 = CAB_Z - K['faceSetback']                               # centre of the plate at its top edge
    wing = (P['halfWidth'] - .006 - flat - r * (math.sin(t2) - math.sin(t1))) / math.cos(t1)
    ua, ub = flat + wing, flat + wing + r * (t2 - t1)           # developed lengths where the corner bend starts and ends
    back_b = wing * math.sin(t1) + r * (math.cos(t1) - math.cos(t2))
    lean = lambda y: K['lean'] * (top - y)

    def plan(u):
        """Half width and setback of the developed length u >= 0, with the direction of the plate there."""
        if u <= flat:
            return u, 0, 0
        if u <= ua:
            return flat + (u - flat) * math.cos(t1), (u - flat) * math.sin(t1), t1
        if u <= ub:
            t = t1 + (u - ua) / r
            return flat + wing * math.cos(t1) + r * (math.sin(t) - math.sin(t1)), wing * math.sin(t1) + r * (math.cos(t1) - math.cos(t)), t
        return P['halfWidth'] - .006 + (u - ub) * math.cos(t2), back_b + (u - ub) * math.sin(t2), t2
    rear = lambda y: ub + (E['setbackTop'] - E['slope'] * (top - y) - K['faceSetback'] + lean(y) - back_b) / math.sin(t2)

    def face(x, y):                                             # front of the plate at x on the centre or a wing
        return z0 + lean(y) - max(0, abs(x) - flat) * math.tan(t1)
    c, cb = E['cornerRadius'], K['cutoutY']
    low = [(rear(bot + c - c * math.cos(math.radians(a))) - c + c * math.sin(math.radians(a)), bot + c - c * math.cos(math.radians(a))) for a in range(0, 91, 10)]
    main = [(-x, y) for x, y in low[::-1]] + low + [(rear(top), top), (-rear(top), top)]
    W = K['cutoutHalf']
    cut_ = [(-W, 1.2), (-W, cb + .02), (-W + .02, cb), (W - .02, cb), (W, cb + .02), (W, 1.2)]
    N = K['notchHalf']
    notch = rpoly([(-N, .7), (-N, K['notchY']), (N, K['notchY']), (N, .7)], [.001, .05, .05, .001])
    sb, st = K['stripHalf']
    strip = [(-st, bot + .03), (-sb, K['bottomY']), (sb, K['bottomY']), (st, bot + .03)]
    S = K['splicePlate']
    splice = [(-S['half'], S['yBottom']), (S['half'], S['yBottom']), (S['half'], S['yTop']), (-S['half'], S['yTop'])]
    marks = [flat, *[ua + (ub - ua) * i / 7 for i in range(8)]]
    for poly, holes, zoff, m in ((main, [cut_, notch, rrect(hole, H['y'], *H['size'], .012)], 0, 'mat_paint_skirt'),
                                 (strip, [notch], -K['stripSetback'], 'mat_paint_skirt_low'),
                                 (splice, [], -K['stripSetback'] + .007, 'mat_paint_skirt_low')):
        t = .007 if m == 'mat_paint_skirt' else .008
        o = body._obj(body.prism_bm(poly, 'z', zoff - t, zoff), '_sk')
        if holes:
            body.cut(o, [body.prism_bm(h, 'z', -.5, .5) for h in holes])
        bm = bmesh.new()
        bm.from_mesh(o.data)
        d = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(d)
        for u in marks:
            for k in (u, -u):
                bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5, plane_co=(k, 0, 0), plane_no=(1, 0, 0))
        for v in bm.verts:
            side = 1 if v.co.x > 0 else -1
            x, back, t = plan(abs(v.co.x))
            off = v.co.z
            x += P['taper'] * (v.co.y - P['halfWidthAtY']) * min(1, max(0, (abs(v.co.x) - flat) / wing))
            v.co = Vector((side * (x + off * math.sin(t)), v.co.y, z0 + lean(v.co.y) - back + off * math.cos(t)))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        b.add(bm, m)
    for x in (-.70, -.40, .40, .70):                            # bolts of the lower strip, along its upper edge
        b.cyl((x, bot - .030, face(x, bot) - K['stripSetback'] + .002), .011, .008, 'z', 'mat_paint_skirt_low', 6)
    # behind the opening: plain black on the Kuha (M3, K20 itself); two plugs well back on the Kumoha (I1 k15, M1)
    zh = face(hole, H['y'])
    b.box((hole, H['y'] + H['size'][1] / 2 + .030, zh - .085), (.26, .035, .05), 'mat_paint_underfloor', .004)
    b.box((hole, H['y'], zh - .150), (.30, .25, .006), 'mat_rubber')
    for k in (-.052, .052):
        b.box((hole + k, H['y'] + .010, zh - .095), (.062, .125, .07), 'mat_paint_black', .008)
        if cx.car['id'].startswith('kumoha'):
            b.box((hole + k, H['y'] - .012, zh - .057), (.044, .060, .012), 'mat_stainless_dull', .005)
        b.tube([(hole + k, H['y'] + .06, zh - .09), (hole + k, 1.02, zh - .10), (hole + k, 1.05, zh - .30)], .014, 'mat_rubber', 8, bend=.04)
    LIGHT = 'mat_paint_aircon'                                  # weathered warm grey on K20 (M3)
    for s in (1, -1):                                           # boxes over the air horns, their bars, stays
        zz = face(.5, .8) - .075
        bx = body._obj(body.prism_bm(rrect(s * .505, .825, .110, .165, .010), 'z', zz - .09, zz), '_hb')
        U = [(s * .505 + x, y) for x, y in [(-.031, .905), *[(.031 * math.cos(a), .812 + .031 * math.sin(a)) for a in [math.pi + math.pi * i / 10 for i in range(11)]], (.031, .905)]]
        body.cut(bx, [body.prism_bm(U, 'z', zz - .035, zz + .05)])
        bm = bmesh.new()
        bm.from_mesh(bx.data)
        d = bx.data
        bpy.data.objects.remove(bx)
        bpy.data.meshes.remove(d)
        b.add(bm, LIGHT)
        b.box((s * .505, .842, zz - .034), (.058, .118, .004), 'mat_mesh_dark')
        for i in range(6):
            b.box((s * .505, .802 + .017 * i, zz - .022), (.058 if i else .050, .005, .020), LIGHT)
        b.box((s * .40, .682, zz + .015), (.33, .068, .05), LIGHT, .008)
        b.box((s * .505, .945, zz - .045), (.050, .090, .060), LIGHT, .004)            # hangers of the box and of the bar
        b.box((s * .295, .835, zz - .010), (.050, .260, .012), LIGHT, .003)
        b.box((s * .295, .970, zz - .050), (.050, .012, .090), LIGHT, .003)
        b.box((s * .505, .725, zz - .012), (.050, .060, .012), LIGHT, .003)
        b.box((s * 1.02, .86, zz - .19), (.05, .27, .05), 'mat_paint_underfloor')
        b.box((s * .86, .965, zz - .19), (.38, .05, .16), 'mat_paint_underfloor')
        for x in (.72, 1.13):                                   # stays from the underframe to the plate
            b.rod((s * x, .955, zz - .22), (s * x, .60, face(x, .60) - .016), .013, 'mat_paint_underfloor', 10)
    cx.out(b, 'skirt')


def build_end(cx, z, d):
    """Coupling end wall facing direction d (+1/-1): bellows, door, safety flaps, hoses, steps."""
    b = Build()
    zw = z
    o = body._obj(body.prism_bm(rrect(0, 2.115, .795, 1.865, .06), 'z', *sorted((zw - d * .06, zw - d * .03))), '_e')
    bpy.data.meshes.remove(o.data)
    x0 = Build()
    door_panel(x0, 0, .76, 1.19, 3.03, (0, 2.36, .50, .98, .05))
    x0.bm.transform(Matrix.Translation((0, 0, zw - d * .06)) @ Matrix.Rotation(0 if d > 0 else math.pi, 4, 'Y'))
    tmp = x0.obj('_x0')
    bm = bmesh.new()
    bm.from_mesh(tmp.data)
    names = [m.name for m in tmp.data.materials]
    for i, m in enumerate(names):
        c = bm.copy()
        bmesh.ops.delete(c, geom=[f for f in c.faces if f.material_index != i], context='FACES')
        b.add(c, m)
    bm.free()
    dd = tmp.data
    bpy.data.objects.remove(tmp)
    bpy.data.meshes.remove(dd)
    hood(b, zw - d * .005, zw + d * .235, 6)
    b.box((0, 1.075, zw + d * .13), (.78, .02, .26), 'mat_stainless_dull', .004)
    for s in (1, -1):                                          # anti-fall flaps at the corners (M3, since 2000)
        x = s * 1.335
        b.box((x, 1.85, zw + d * .010), (.10, 1.26, .02), 'mat_stainless_dull', .004)
        b.box((x, 1.845, zw + d * .105), (.045, 1.13, .19), 'mat_rubber_grey', .016)
        for y in (1.40, 1.845, 2.29):
            b.box((x + s * .03, y, zw + d * .02), (.05, .05, .03), 'mat_steel_cast', .004)
        b.tube([(s * .93, 3.30, zw + d * .012), (s * .93, 1.06, zw + d * .012)], .018, 'mat_stainless_dull', 12)
        for y in (1.45, 2.1, 2.75):
            b.box((s * .93, y, zw + d * .008), (.075, .028, .02), 'mat_stainless_dull', .003)
        for y in (1.62, 1.80, 1.98):                           # raised ribs of the end sheet
            b.box((s * .68, y, zw + d * .001), (.34, .022, .006), 'mat_stainless_body', .002)
        b.box((s * .80, .955, zw - d * .10), (.78, .13, .10), 'mat_paint_underfloor', .01)
    cx.out(b, f"end_{'front' if d * cx.s > 0 else 'rear'}")


# ---- lettering ----------------------------------------------------------------------------
def tex_mat(name):
    m = bpy.data.materials.get('mat_decal_' + name)
    if m:
        return m
    m = bpy.data.materials.new('mat_decal_' + name)
    m.use_nodes = True
    nt = m.node_tree
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = bpy.data.images.load(os.path.join(TEX, name + '.png'), check_existing=True)
    t.extension = 'EXTEND'                                       # no colour from the opposite edge
    p = nt.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value = .45
    nt.links.new(t.outputs['Color'], p.inputs['Base Color'])
    if t.image.channels == 4 and not name.startswith('front_'):   # the number plate is opaque
        nt.links.new(t.outputs['Alpha'], p.inputs['Alpha'])
        m.surface_render_method = 'BLENDED'
    return m


def decals(cx):
    """Lettering patches sampled over the skin so they follow its curvature.

    `left` below means the left end of a side as seen by someone standing beside the car.
    """
    L, cab = SIDE['lettering'], bool(cx.car['cab'])
    items, num = [], {'kumoha': 'num_kumoha', 'moha': 'num_moha', 'saha': 'num_saha', 'kuha': 'num_kuha'}[cx.car['id'].split('2')[0]]

    def aspect(n):
        i = bpy.data.images.load(os.path.join(TEX, n + '.png'), check_existing=True)
        return i.size[0] / i.size[1]

    def side(n, s, zc, yc, h, anchor='c'):
        w = h * aspect(n)
        r = -s                                                 # reading direction along z
        if anchor == 'l':
            zc += r * w / 2
        items.append((n, lambda u, v: Vector((s * (width(yc + (v - .5) * h) + .0022), yc + (v - .5) * h, zc + r * (u - .5) * w))))

    def frontal(n, x, y, h, off=-.0085):
        w = h * aspect(n)
        items.append((n, lambda u, v: Vector((x + (u - .5) * w, y + (v - .5) * h, zface(x + (u - .5) * w, y + (v - .5) * h) + off))))
    hn, hd = 300 / 256 * L['digitHeight'], 350 * .065 / 310
    for s in (1, -1):
        r, y = -s, L['numberCentreY'] + (128 + 22 - 150) / 256 * L['digitHeight']
        side(num, s, L['numberCentreFromMidDoor'], y, hn)      # towards the cab, on intermediate cars towards Nakatsugawa (R1, R2-402)
        # depot letters stand at the left end; the crew door moves them inward when the cab is on the left
        left = REAR_Z if s < 0 else (CREW_Z - .345 if cab else MID_Z)
        side('depot', s, left + r * ((L['depotCentreFromCrewDoorFrame'] if cab and s > 0 else L['depotCentreFromEnd']) - .039), L['depotY'], hd, 'l')
        # JR mark: only at the coupling end of the two cab cars, on the side where that end is at the left
        if cab and s < 0:
            side('jr_orange', s, REAR_Z + L['jrMarkFromEnd'], L['jrMarkY'], L['jrMarkHeight'])
        if num == 'num_kuha':
            A = L['accessMarks']
            side('mark_access', s, A['fromCentreTowardCab'], A['accessY'], A['size'])
            side('mark_pram', s, A['fromCentreTowardCab'], A['pramY'], A['size'])
        if cab:
            a, c = L['atsMark'], L['cornerMark']
            side('mark_atspt', s, MASK_Z - a['centreFromMaskEdge'], a['y'], a['height'])
            side('mark_1' if s < 0 else 'mark_2', s, MASK_Z - c['centreFromMaskEdge'], c['y'], c['height'])
    if cab:
        P = FRONT['numberPlate'][cx.car['id'].split('2')[0]]
        frontal('front_' + cx.car['number'][-4:], P['xCentre'], P['yCentre'], P['size'][1], GLASS - FRONT['numberPlate']['behindGlass'])
        J = FRONT['jrMark']
        frontal('jr_white', J['xCentre'], J['yCentre'], J['height'])
        frontal('set_k20', -1.157, 2.24, .083)
    for i, (n, f) in enumerate(items):
        bm = bmesh.new()
        N, M = 10, 4
        uv = bm.loops.layers.uv.new('UVMap')
        G = [[bm.verts.new(cx.R.to_3x3() @ f(a / N, c / M)) for a in range(N + 1)] for c in range(M + 1)]
        for c in range(M):
            for a in range(N):
                fc = bm.faces.new((G[c][a], G[c][a + 1], G[c + 1][a + 1], G[c + 1][a]))
                for l, (uu, vv) in zip(fc.loops, ((a, c), (a + 1, c), (a + 1, c + 1), (a, c + 1))):
                    l[uv].uv = (uu / N, vv / M)
                fc.smooth = True
        me = bpy.data.meshes.new(f'decal_{n}_{i}')
        bm.to_mesh(me)
        bm.free()
        me.materials.append(tex_mat(n))
        o = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(o)
        o.parent = cx.parent


# ---- display carriers ---------------------------------------------------------------------
def display_plane(cx, name, corners):
    """Quad with 0..1 UVs; the viewer draws the sign on it. Corners: BL, BR, TR, TL as seen."""
    c = sum((Vector(p) for p in corners), Vector()) / 4
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new('UVMap')
    f = bm.faces.new([bm.verts.new(cx.R.to_3x3() @ (Vector(p) - c)) for p in corners])
    for l, t in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l[uv].uv = t
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat('mat_display_blank'))
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.parent, o.location = cx.parent, cx.p(*c)
    return o


def build_displays(cx):
    b, g = Build(), Build()
    for s, z, w, h, rad in body.display_slots(cx.car):
        x, r = s * (HALF - .024), -s
        y = body.SIGN_Y
        o = display_plane(cx, f"display_side_{'L' if s * cx.s > 0 else 'R'}", [(x, y - h / 2, z - r * w / 2), (x, y - h / 2, z + r * w / 2), (x, y + h / 2, z + r * w / 2), (x, y + h / 2, z - r * w / 2)])
        o['display'] = cx.car['sideDisplay']
        # a plain opening with a black rubber rim inside it, no raised frame (H2)
        body.ring_frame(b, s, z, y, w, h, rad, .003, .0012, 'mat_stainless_body', .001)
        body.ring_frame(b, s, z, y, w - .002, h - .002, rad, .001, -.003, 'mat_rubber', body.SIDE['display']['rim'])
        g.prism(rrect(z, y, w, h, rad), 'x', *sorted((s * (HALF - .010), s * (HALF - .014))), 'mat_glass_display')
    if cx.car['cab']:
        w, h = FRONT['display']['size']
        y = FRONT['display']['yCentre']
        z = zface(0, y) - .045
        display_plane(cx, 'display_front_' + ('front' if cx.s > 0 else 'rear'), [(-w / 2, y - h / 2, z), (w / 2, y - h / 2, z), (w / 2, y + h / 2, z), (-w / 2, y + h / 2, z)])
    cx.out(b, 'display_frames')
    cx.out(g, 'display_glass')


def build(cx):
    build_displays(cx)
    decals(cx)
    build_end(cx, REAR_Z, -1)
    if cx.car['cab']:
        build_windows(cx)
        build_lamps(cx)
        build_gangway_front(cx)
        build_skirt(cx)
    else:
        build_end(cx, MID_Z, 1)
