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


PANEL = -.012 - FRONT['numberPlate']['behindGlass'] - .008     # offset of the panel from the front skin


def build_windows(cx):
    g, t = Build(), Build()
    for s in (1, -1):
        dark = (2.47, 3.07) if s > 0 else (2.12, 3.07)         # driver's side has the deeper lower panel

        def cls(c, d=dark):
            return 'mat_glass_frit' if c.y < d[0] else 'mat_glass_window' if c.y < d[1] else 'mat_glass_clear'
        for m, bm in sheet(front_window(s, .004), -.012, classify=cls, mats=('mat_glass_window', 'mat_glass_frit', 'mat_glass_clear'), ys=dark).items():
            g.add(bm, m)
        # grey panel behind the upper part of the glass; it carries the number plate (M3)
        P = above(front_window(s, -.001), dark[1])
        for m, bm in sheet(P, PANEL, mats=('mat_paint_cab_panel',)).items():
            t.add(bm, m)
        X = [q[0] for q in P if abs(q[1] - dark[1]) < 1e-6]
        t.box(((min(X) + max(X)) / 2, dark[1] + .006, zface(s * .9, dark[1]) + PANEL - .05), (max(X) - min(X), .012, .10), 'mat_paint_cab_panel')
        a, c = front_window(s, .012), front_window(s, -.014)
        loop_strip(t, [on(a, .001), on(a, .004), on(c, .003), on(c, -.02)], 'mat_rubber')
    # destination sign glass and frame; the sign surface itself is a separate display node
    w, h = FRONT['display']['size']
    yc = FRONT['display']['yCentre']
    for m, bm in sheet(rrect(0, yc, w, h, FRONT['display']['radius']), -.010, mats=('mat_glass_display',)).items():
        g.add(bm, m)
    rad, rim = FRONT['display']['radius'], FRONT['display']['rim']      # only a thin dark edge shows on the real window (S6)
    ring = lambda o: rrect(0, yc, w + 2 * o, h + 2 * o, rad + o)
    loop_strip(t, [on(ring(.001), -.002), on(ring(.0005), .0015), on(ring(-rim + .001), .001), on(ring(-rim), -.0005), on(ring(-rim), -.05)], 'mat_rubber')
    # wipers: arm, blade and pivot (M3)
    for px, py, ex, ey, bl in ((.875, 2.33, .575, 2.68, .42), (-.90, 2.05, -.545, 2.36, .42)):
        z = lambda x, y, o: zface(x, y) + o
        t.cyl((px, py, z(px, py, .012)), .02, .035, 'z', 'mat_paint_black', 20, bevel=.004)
        for k in (-.009, .009):
            t.rod((px + k, py, z(px, py, .032)), (ex + k, ey, z(ex, ey, .022)), .0042, 'mat_paint_black', 8)
        a, c = (ex, ey - bl * .5), (ex, ey + bl * .5)           # blades park upright beside the gangway
        t.rod((*a, z(*a, .010)), (*c, z(*c, .010)), .007, 'mat_rubber', 8)
    for xa, xb, y in ((.61, 1.19, 2.25), (-.64, -1.20, 2.045)):   # grab bars below the glass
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
        loop_strip(b, [flat(a, -.002), flat(a, .007), flat(c, .010)], 'mat_paint_aircon')
        # face plate around the two wells
        wells = [(s * (lc['xCentre'] - .140), .225), (s * (lc['xCentre'] + .140), .185)]
        plate = Build()
        plate.prism(c, 'z', z0 - .012, z0 + .009, 'mat_paint_aircon')
        o = body._obj(plate.bm, '_pl')
        for v in o.data.vertices:
            v.co.z += zface(v.co.x, v.co.y) - z0
        body.cut(o, [body.prism_bm(rrect(wx, y, ww, .20, .025), 'z', z0 - .2, z0 + .2) for wx, ww in wells])
        bm = bmesh.new()
        bm.from_mesh(o.data)
        b.add(bm, 'mat_paint_aircon')
        d = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(d)
        for i, (wx, ww) in enumerate(wells):
            zf, r = zface(wx, y), (.074 if i == 0 else .056)
            circ = [(wx + r * math.cos(t), y + r * math.sin(t)) for t in (math.radians(-45 + 360 * (k + .5) / 28) for k in range(28))]
            loop_strip(b, [on(rrect(wx, y, ww, .20, .025), .008), [(*p, zf - .055) for p in rrect(wx, y, ww * .80, .165, .03)], [(*p, zf - .062) for p in circ]], 'mat_paint_aircon')
            b.lathe([(r, 0), (r, -.03), (r * .55, -.065), (0, -.08)], (wx, y, zf - .062), 'z', 'mat_reflector', 36)
            b.lathe([(r + .004, -.004), (r + .004, .008), (r - .006, .010), (r - .006, -.004)], (wx, y, zf - .062), 'z', 'mat_paint_black', 36)
            L = Build()
            dome = .034 if i else .022
            L.lathe([(r - .004, -.002)] + [((r - .004) * math.cos(a), dome * math.sin(a)) for a in (math.pi / 2 * k / 8 for k in range(9))], (0, 0, 0), 'z', 'mat_lens_tail' if i else 'mat_lens_head', 36)
            kind = 'taillight' if i else 'headlight'
            side = 'L' if s * cx.s > 0 else 'R'
            L.bm.transform(Matrix.Translation((wx, y, zf - .058)))
            cx.out(L, f'{kind}_{cab}_{side}', loc=(wx, y, zf - .058))
        for bx, by in ((-.27, .07), (-.27, -.07), (0, .118), (0, -.118), (.27, .07), (.27, -.07)):
            b.cyl((X + bx, y + by, zface(X + bx, y + by) + .010), .006, .004, 'z', 'mat_steel_cast', 10)
        # white step bar below the band
        sx, sy, sw = s * FRONT['stepBar']['xCentre'], FRONT['stepBar']['y'], FRONT['stepBar']['width']
        zz = zface(sx, sy)
        b.prism([(zz - .02, sy + .028), (zz + .055, sy + .022), (zz + .062, sy + .012), (zz + .055, sy + .002), (zz - .02, sy - .040)], 'x', sx - sw / 2, sx + sw / 2, 'mat_paint_white', .004)
    cx.out(b, 'front_lamps')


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
    b = Build()
    G = FRONT['gangway']
    zd = CAB_Z - .10
    y0, y1 = 1.03, 3.17
    # stainless lining of the recess and frame plate around the door
    o = body._obj(body.prism_bm([(-.462, y0), (.462, y0), (.462, y1), (-.462, y1)], 'z', zd - .015, zd), '_fp')
    body.cut(o, [body.prism_bm(rrect(0, 2.10, .72, 1.90, .06), 'z', zd - .2, zd + .2)])
    bm = bmesh.new()
    bm.from_mesh(o.data)
    b.add(bm, 'mat_stainless_body')
    d = o.data
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(d)
    for s in (1, -1):
        b.prism([(zd - .01, y0), (zface(.46, 1.5) - .001, y0), (zface(.46, 2.0) - .001, 2.0), (zface(.46, y1) - .001, y1), (zd - .01, y1)], 'x', *sorted((s * .452, s * .463)), 'mat_stainless_body')
    b.box((0, y1 - .004, zd + .03), (.92, .012, .09), 'mat_stainless_body')
    door_panel(b, zd - .012, .70, 1.16, 3.04, (0, 2.50, .585, .98, .05))
    for y in (1.86, 1.50):                                     # grab bars across the door (M3)
        L = .27 if y > 1.6 else .16
        b.tube([(-L, y, zd - .014), (-L, y, zd + .022), (L, y, zd + .022), (L, y, zd - .014)], .008, 'mat_stainless_body', 10, .015)
    b.box((.285, 1.97, zd + .004), (.035, .075, .02), 'mat_aluminium', .004)
    b.rod((.29, 1.97, zd + .012), (.20, 1.965, zd + .030), .008, 'mat_paint_black')
    # folded foot plate with hinges
    b.prism(rpoly([(-.30, 1.12), (.30, 1.12), (.30, 1.27), (.24, 1.36), (-.24, 1.36), (-.30, 1.27)], .05), 'z', zd + .012, zd + .024, 'mat_stainless_dull', .002)
    for x in (-.21, 0, .21):
        b.cyl((x, 1.125, zd + .024), .016, .09, 'x', 'mat_steel_cast', 14)
        b.box((x, 1.10, zd + .01), (.07, .05, .02), 'mat_steel_cast', .004)
    b.box((0, 1.065, zd + .05), (.92, .03, .12), 'mat_stainless_dull', .005)
    catches = [(s * .418, y) for s in (1, -1) for y in (2.86, 2.10, 1.34)]
    if not cx.car.get('gangwayHood'):
        for x, y in catches:                                   # slotted hood catches in the frame
            b.box((x, y, zd + .003), (.030, .075, .008), 'mat_stainless_dull', .003)
            b.box((x, y, zd + .008), (.014, .048, .006), 'mat_mesh_dark')
            b.cyl((x, y - .012, zd + .012), .006, .018, 'x', 'mat_steel_cast', 10)
        for x in (-.26, .26):
            b.cyl((x, 3.115, zd + .004), .010, .010, 'z', 'mat_steel_cast', 6)
        b.box((0, 3.068, zd + .004), (.06, .02, .015), 'mat_paint_black', .003)
    else:
        hood(b, zd, CAB_Z + .155, 7)
        for x, y in catches:                                   # hood hooks and their rods
            sx = 1 if x > 0 else -1
            b.rod((sx * .47, y, CAB_Z + .06), (sx * .33, y, CAB_Z + .10), .008, 'mat_stainless_body')
            b.box((sx * .475, y, CAB_Z + .05), (.03, .06, .06), 'mat_steel_cast', .005)
        for x in (-.20, .20):
            b.tube([(x, 3.12, CAB_Z - .04), (x, 3.21, CAB_Z - .02), (x, 3.20, CAB_Z + .10)], .012, 'mat_steel_cast', 10, .03)
    cx.out(b, 'gangway_front')


def hood(b, z0, z1, n, y0=1.10, y1=3.16, w=.92, t=.07):
    """Folded rubber gangway bellows with a steel face frame at z1."""
    d = 1 if z1 > z0 else -1
    P = lambda g, z: [(*p, z) for p in rrect(0, (y0 + y1) / 2, w + 2 * g, y1 - y0 + 2 * g, .11 + g)]
    prof = []
    for i in range(n):
        a = z0 + (z1 - z0 - d * .04) * i / n
        m = (z1 - z0 - d * .04) / n
        prof += [(-.012, a + m * .08), (0, a + m * .3), (0, a + m * .7), (-.012, a + m * .92)]
    f = z1 - d * .04
    prof += [(.006, f), (.012, f + d * .006), (.012, z1 - d * .006), (.006, z1), (-t + .006, z1), (-t, z1 - d * .006), (-t, z0)]
    loop_strip(b, [P(g, z) for g, z in prof], 'mat_rubber')


def build_skirt(cx):
    K, b = FRONT['skirt'], Build()
    hole = 1 if K['socketHoleSide'][cx.car['id'].split('2')[0]] == '+x' else -1
    U = 1.52                                                   # developed half width: face, bend, side return
    flat = 1.06
    main = [(-U, K['topY']), (-U, .60), (-U + .10, K['mainBottomY']), (U - .10, K['mainBottomY']), (U, .60), (U, K['topY'])]
    cutters = [[(-K['cutoutHalf'], 1.2), (-K['cutoutHalf'], K['cutoutY'] + .02), (-K['cutoutHalf'] + .02, K['cutoutY']), (K['cutoutHalf'] - .02, K['cutoutY']), (K['cutoutHalf'], K['cutoutY'] + .02), (K['cutoutHalf'], 1.2)],
               rpoly([(-K['notchHalf'], .7), (-K['notchHalf'], K['notchY']), (K['notchHalf'], K['notchY']), (K['notchHalf'], .7)], [.001, .05, .05, .001])]
    plow = [(-1.12, K['mainBottomY'] + .02), (-.90, K['bottomY']), (.90, K['bottomY']), (1.12, K['mainBottomY'] + .02)]

    def bend(v, lean):
        u, back = v.x, 0
        a = abs(u) - flat
        r, side = .20, 1 if u > 0 else -1
        if a > 0:
            th = min(a / r, math.radians(78))
            x, back = flat + r * math.sin(th), r * (1 - math.cos(th))
            rest = a - th * r
            if rest > 0:
                x, back = x + rest * math.cos(th), back + rest * math.sin(th)
            off = v.z
            v.x = side * (x + off * math.sin(th))
            v.z = CAB_Z - .10 - back + off * math.cos(th)
        else:
            v.z += CAB_Z - .10
        v.z -= .10 * u * u / 1.6 + lean * max(0, .43 - v.y) + .06 * max(0, .99 - v.y)
    for poly, lean, holes, zoff in ((main, 0, cutters + [rrect(hole * .99, .885, .23, .165, .012)], 0), (plow, .35, [cutters[1]], -.012)):
        o = body._obj(body.prism_bm(poly, 'z', zoff - .008, zoff), '_sk')
        body.cut(o, [body.prism_bm(h, 'z', -.5, .5) for h in holes])
        bm = bmesh.new()
        bm.from_mesh(o.data)
        d = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(d)
        for i in range(-14, 15):
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(i * .107 + .003, 0, 0), plane_no=(1, 0, 0))
        for v in bm.verts:
            bend(v.co, lean)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        b.add(bm, 'mat_paint_skirt')
    zz = CAB_Z - .16
    b.box((hole * .99, .885, zz - .07), (.25, .19, .10), 'mat_paint_black', .008)      # socket box behind the opening
    for k in (-.06, .05):
        b.box((hole * .99 + k, .87, zz - .012), (.05, .07, .02), 'mat_aluminium', .005)
    for s in (1, -1):                                          # brackets behind the cut-out carrying the air horns
        b.box((s * .52, .82, zz - .02), (.12, .17, .10), 'mat_paint_skirt', .01)
        b.louvre((s * .52, .82, zz + .032), .06, .08, 5, 'z', 'mat_mesh_dark', .006)
        b.box((s * .47, .66, zz + .03), (.36, .055, .05), 'mat_steel_cast', .008)
        b.box((s * 1.0, .72, zz - .22), (.05, .55, .05), 'mat_paint_underfloor')
        b.box((s * .98, 1.0, zz - .12), (.40, .06, .26), 'mat_paint_underfloor')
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
        b.box((x, 1.78, zw + d * .010), (.10, 1.30, .02), 'mat_stainless_dull', .004)
        b.box((x, 1.70, zw + d * .105), (.045, 1.12, .19), 'mat_rubber_grey', .016)
        for y in (1.25, 1.70, 2.15):
            b.box((x + s * .03, y, zw + d * .02), (.05, .05, .03), 'mat_steel_cast', .004)
        b.tube([(s * .93, 3.30, zw + d * .012), (s * .93, 1.10, zw + d * .012)], .018, 'mat_stainless_dull', 12)
        for y in (1.45, 2.1, 2.75):
            b.box((s * .93, y, zw + d * .008), (.075, .028, .02), 'mat_stainless_dull', .003)
        for y in (1.62, 1.80, 1.98):                           # raised ribs of the end sheet
            b.box((s * .68, y, zw + d * .001), (.34, .022, .006), 'mat_stainless_body', .002)
        b.box((s * .74, .96, zw - d * .10), (.9, .10, .16), 'mat_paint_underfloor', .01)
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
        if cab:
            side(num, s, L['numberCentreFromMidDoor'], y, hn)
        else:
            side(num, s, r * L['numberFromMidDoorMidCar'], y, hn, 'l')
        # depot letters stand at the left end; the crew door moves them inward when the cab is on the left
        left = REAR_Z if s < 0 else (CREW_Z - .345 if cab else MID_Z)
        side('depot', s, left + r * ((L['depotCentreFromCrewDoorFrame'] if cab and s > 0 else L['depotCentreFromEnd']) - .039), L['depotY'], hd, 'l')
        side('jr_orange', s, REAR_Z + L['jrMarkFromEnd'] if cab or s < 0 else MID_Z - L['jrMarkFromEnd'], L['jrMarkY'], L['jrMarkHeight'])
        if cab:
            a, c = L['atsMark'], L['cornerMark']
            side('mark_atspt', s, MASK_Z - a['centreFromMaskEdge'], a['y'], a['height'])
            side('mark_1' if s < 0 else 'mark_2', s, MASK_Z - c['centreFromMaskEdge'], c['y'], c['height'])
    if cab:
        P = FRONT['numberPlate']
        frontal('front_' + cx.car['number'][-4:], P['xCentre'], P['yCentre'], P['size'][1], -.012 - P['behindGlass'])
        J = FRONT['jrMark']
        frontal('jr_white', J['xCentre'], J['yCentre'], J['height'])
        frontal('set_k20', -1.145, 2.27, .092)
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
    for s, z, w, h in body.display_slots(cx.car):
        x, r = s * (HALF - .024), -s
        y = body.SIGN_Y
        o = display_plane(cx, f"display_side_{'L' if s * cx.s > 0 else 'R'}", [(x, y - h / 2, z - r * w / 2), (x, y - h / 2, z + r * w / 2), (x, y + h / 2, z + r * w / 2), (x, y + h / 2, z - r * w / 2)])
        o['display'] = cx.car['sideDisplay']
        rad = body.SIDE['display']['radius']            # a plain opening with a thin dark edge, no raised frame (S4, I1)
        body.ring_frame(b, s, z, y, w, h, rad, .003, .0012, 'mat_stainless_body', .001)
        body.ring_frame(b, s, z, y, w - .002, h - .002, rad, .001, -.003, 'mat_rubber', .003)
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
