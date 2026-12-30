"""Car body: shell, doors, windows, cab front, end walls and provisional interior.

Everything is authored with the cab (if any) at +z. Cars whose cab faces the rear are
turned by 180 degrees about y when the meshes are written, so node axes stay contract axes.
Sources: M3 (front of Kuha 210-5315), M4 and M5 (side elevations), M6 (close-ups).
"""
import json, math, os, sys
import bpy, bmesh
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lib'))
from core import Build, node, finish_mesh, mat

ROOT = os.path.join(os.path.dirname(__file__), '..', '..')
DIM = json.load(open(os.path.join(ROOT, 'data', 'dimensions.json')))
SIDE, FRONT = DIM['side'], DIM['front']
HALF, Y0, YTOP = 1.475, SIDE['bodyBottom'], 3.67
TUMBLE_Y, HALF_BOT = SIDE['tumblehome']['startY'], SIDE['tumblehome']['bottomWidth'] / 2
GUTTER_Y = 3.30
REAR_Z, CAB_Z, MID_Z = -9.75, 9.82, 9.75
DOORS = SIDE['doorCentres']
MASK_Z = CAB_Z - 0.05 - FRONT['maskDepth']


def width(y):
    """Half width of the outer skin at height y."""
    if y < TUMBLE_Y:
        t = (TUMBLE_Y - y) / (TUMBLE_Y - Y0)
        return HALF - (HALF - HALF_BOT) * t ** 1.8
    if y <= GUTTER_Y:
        return HALF
    lo, hi = 0.0, 1.0          # shoulder Bezier, solved for y
    for _ in range(40):
        t = (lo + hi) / 2
        if _bez(t)[1] > y:
            lo = t
        else:
            hi = t
    return _bez(lo)[0] if y < 3.545 else math.sqrt(max(0, (YTOP - y) / 0.09))


def _bez(t):
    a, b, c = (1.18, 3.545), (1.44, 3.49), (HALF, GUTTER_Y)
    return tuple(a[i] * (1 - t) ** 2 + 2 * b[i] * t * (1 - t) + c[i] * t * t for i in (0, 1))


def profile(inset=0.0, bottom=Y0):
    """Right half of the section from the bottom edge to the roof centre."""
    pts = [(width(y), y) for y in [Y0 + (TUMBLE_Y - Y0) * i / 10 for i in range(11)]]
    pts += [(HALF, y) for y in (2.4, 2.95, GUTTER_Y)]
    pts += [_bez(1 - i / 8) for i in range(1, 9)]
    pts += [(1.18 * (1 - i / 8), YTOP - 0.09 * (1.18 * (1 - i / 8)) ** 2) for i in range(1, 9)]
    if inset or bottom != Y0:
        P = []
        for i, p in enumerate(pts):
            a, b = Vector(pts[max(i - 1, 0)]), Vector(pts[min(i + 1, len(pts) - 1)])
            d = (b - a).normalized()
            n = Vector((-d.y, d.x)) if i < len(pts) - 1 else Vector((0, -1))
            P.append((max(p[0] + n.x * inset, 0), max(p[1] + n.y * inset, bottom)))
        pts = P
    return pts


def zface(x, y):
    """Cab front surface: gentle plan curvature and a slight backward lean above the waist."""
    return CAB_Z - 0.05 * (x / 1.375) ** 2 - 0.085 * max(0, (y - 1.9) / 1.6) ** 1.3


def shell_bm(front, inset=0.0, bottom=Y0, rear=REAR_Z, r=0.10):
    """Closed body solid; `front` is a flat z or 'cab' for the modelled nose."""
    bm = bmesh.new()

    def ring(pts, zf):
        R = [bm.verts.new((x, y, zf(x, y))) for x, y in pts]
        L = [bm.verts.new((-x, y, zf(-x, y))) for x, y in pts[:-1]]
        return R + L[::-1]
    rings = [ring(profile(inset, bottom), lambda x, y: rear)]
    if front == 'cab':
        rings.append(ring(profile(inset, bottom), lambda x, y: min(zface(x, y) - r, MASK_Z - 0.02)))
        for k in range(7):
            a = math.pi / 2 * k / 6
            e, d = r * (1 - math.cos(a)), r * (1 - math.sin(a))
            last = profile(inset + e, bottom)
            rings.append(ring(last, lambda x, y, d=d: zface(x, y) - d - inset))
    else:
        rings.append(ring(profile(inset, bottom), lambda x, y: front))
    n = len(rings[0])
    for A, B in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]))
    bm.faces.new(rings[0])
    if front == 'cab':
        F, m, C = rings[-1], len(last), 24
        rows = []
        for i in range(m - 1):
            a, b = F[i], F[n - 1 - i]
            row = [a]
            for c in range(1, C):
                x = a.co.x + (b.co.x - a.co.x) * c / C
                row.append(bm.verts.new((x, a.co.y, zface(x, a.co.y) - inset)))
            rows.append(row + [b])
        for A, B in zip(rows, rows[1:]):
            for c in range(C):
                bm.faces.new((A[c], B[c], B[c + 1], A[c + 1]))
        bm.faces.new([*rows[-1], F[m - 1]])
    else:
        bm.faces.new(rings[-1][::-1])
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def rrect(cx, cy, w, h, r, seg=6):
    """Rounded rectangle, counter-clockwise."""
    P = []
    for sx, sy, a0 in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            P.append((cx + sx * (w / 2 - r) + r * math.cos(a), cy + sy * (h / 2 - r) + r * math.sin(a)))
    return P


def rpoly(pts, r, seg=6):
    """Round the corners of a convex polygon."""
    P, n = [], len(pts)
    for i in range(n):
        a, o, b = (Vector(pts[j % n]) for j in (i - 1, i, i + 1))
        u, v = (a - o).normalized(), (b - o).normalized()
        half = math.acos(max(-1, min(1, u.dot(v)))) / 2
        rr = r[i] if isinstance(r, (list, tuple)) else r
        d = min(rr / math.tan(half), (a - o).length * .49, (b - o).length * .49)
        p0, p1 = o + u * d, o + v * d
        for k in range(seg + 1):
            t = k / seg
            w = 0.9
            q = (p0 * (1 - t) ** 2 + o * 2 * w * t * (1 - t) + p1 * t * t) / ((1 - t) ** 2 + 2 * w * t * (1 - t) + t * t)
            P.append((q.x, q.y))
    return P


# ---- layout -------------------------------------------------------------------------------
def windows(car):
    """Passenger windows as (side, z, width, yb, yt, radius) in the cab-forward frame."""
    s, l = SIDE['smallWindow'], SIDE['largeWindow']
    out, cab = [], bool(car['cab'])
    for side in (1, -1):
        for d in DOORS:
            for q in (-1, 1):
                out.append((side, d + q * s['offsetFromDoor'], s))
                if cab and d == DOORS[-1] and q == 1:
                    continue                                   # cab side door sits here
                # The toilet sits at the coupling end on one side, without a window there (W1).
                if car.get('toilet') and d == DOORS[0] and q == -1 and side == TOILET_SIDE:
                    out.pop()
                    continue
                out.append((side, d + q * l['offsetFromDoor'], l))
    return out


TOILET_SIDE = 1     # position 3 in cab-forward axes; see KNOWN_ISSUES
CREW_Z = DOORS[-1] + SIDE['crewDoor']['offsetFromDoor']
SIGN_Y = SIDE['display']['yCentre']               # signs, intake grilles and the upper band share one centre line


def display_slots(car):
    """(side, z, width, height) of the side destination displays, cab-forward frame."""
    w, h = SIDE['display']['large' if car['sideDisplay'] == 'roll-large' else 'narrow']
    z = {'kumoha': 3.98, 'moha': 8.95, 'saha': 8.95, 'kuha': -8.95}[car['id'].split('2')[0]]
    return [(-1, z, w, h), (1, -z if car['id'].startswith('kumoha') else z, w, h)]


def intakes(car):
    """Traction motor air intakes in the upper band: motor cars only."""
    if car['bogie'] != 'C-DT56':
        return []
    return [(-1, 5.11), (-1, -7.87), (1, -5.11), (1, 7.87)]


FRONT_WIN = {      # viewer-independent: +x is the driver's side when the cab is at +z
    1: [(0.45, 1.985), (1.345, 1.985), (1.37, 2.7), (1.36, 3.375), (0.45, 3.55)],
    -1: [(-0.45, 3.55), (-1.36, 3.375), (-1.37, 2.7), (-1.345, 1.985), (-0.45, 1.985)],
}
FW_R = [0.07, 0.07, 0.5, 0.17, 0.05]


def front_window(side, grow=0.0):
    p = rpoly(FRONT_WIN[side], FW_R if side > 0 else FW_R[::-1])
    if grow:
        c = Vector((sum(a for a, _ in p) / len(p), sum(b for _, b in p) / len(p)))
        p = [(x + math.copysign(grow, x - c.x) * min(1, abs(x - c.x) / .3), y + math.copysign(grow, y - c.y) * min(1, abs(y - c.y) / .5)) for x, y in p]
    return p


# ---- boolean helper -----------------------------------------------------------------------
def _obj(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def cut(target, cutters):
    """Subtract closed bmeshes from an object, applied at once."""
    col = bpy.data.collections.new('_cut')
    bpy.context.scene.collection.children.link(col)
    obs = []
    for bm in cutters:
        o = _obj(bm, '_c')
        bpy.context.scene.collection.objects.unlink(o)
        col.objects.link(o)
        obs.append(o)
    m = target.modifiers.new('cut', 'BOOLEAN')
    m.operation, m.operand_type, m.collection, m.solver = 'DIFFERENCE', 'COLLECTION', col, 'EXACT'
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(target.evaluated_get(dg))
    target.modifiers.clear()
    old = target.data
    target.data = me
    bpy.data.meshes.remove(old)
    for o in obs:
        d = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(d)
    bpy.data.collections.remove(col)
    return target


def prism_bm(poly, axis, lo, hi):
    b = Build()
    b.prism(poly, axis, lo, hi, 'mat_rubber')
    return b.bm


def side_prism(side, poly, a=1.2, b=1.7):
    return prism_bm(poly, 'x', *(sorted((side * a, side * b))))


def cutters_for(car, lining=False):
    cs = []
    g = 0.02 if lining else 0.0
    for side, z, w in windows(car):
        h = w['yTop'] - w['yBottom']
        cs.append(side_prism(side, rrect(z, (w['yTop'] + w['yBottom']) / 2, w['width'] - 2 * g, h - 2 * g, w['radius'])))
    for side in (1, -1):
        for d in DOORS:
            yb, yt = SIDE['doorSill'], SIDE['doorTop']
            cs.append(side_prism(side, rrect(d, (yb + yt) / 2, SIDE['doorOpening'], yt - yb, 0.05)))
        if car['cab']:
            cs.append(side_prism(side, rrect(CREW_Z, 2.07, 0.60, 1.86, 0.03)))
    if not lining:
        for side, z, w, h in display_slots(car):
            cs.append(side_prism(side, rrect(z, SIGN_Y, w, h, SIDE['display']['radius'])))
        for side, z in intakes(car):
            cs.append(side_prism(side, rrect(z, SIGN_Y, SIDE['speakerGrille']['width'], SIDE['speakerGrille']['height'], .008)))
    if car['cab']:
        if not lining:
            for s in (1, -1):
                cs.append(prism_bm(front_window(s), 'z', 9.5, 10.1))
            cs.append(prism_bm(rrect(0, FRONT['display']['yCentre'], *FRONT['display']['size'], FRONT['display']['radius']), 'z', 9.5, 10.1))
            cs.append(prism_bm([(-.46, .9), (.46, .9), (.46, 3.17), (-.46, 3.17)], 'z', 9.5, 10.1))
            for s in (1, -1):
                lc = FRONT['lampCase']
                cs.append(prism_bm(rrect(s * lc['xCentre'], lc['yCentre'], lc['size'][0] - .03, lc['size'][1] - .03, .03), 'z', 9.5, 10.1))
        else:
            cs.append(prism_bm([(-1.6, .5), (1.6, .5), (1.6, 4), (-1.6, 4)], 'z', 9.0, 10.5))
    ends = [REAR_Z] + ([] if car['cab'] else [MID_Z])
    for z in ends:
        cs.append(prism_bm(rrect(0, 2.115, 0.80, 1.87, 0.06), 'z', z - .2, z + .2))
    return cs


# ---- output with cab orientation ----------------------------------------------------------
class Ctx:
    def __init__(self, car, parent):
        self.car, self.parent = car, parent
        self.s = -1 if car['cab'] == 'rear' else 1
        self.R = Matrix.Diagonal((self.s, 1, self.s, 1))

    def p(self, x, y, z):
        return (self.s * x, y, self.s * z)

    def out(self, b, name, parent=None, loc=(0, 0, 0), smooth=35):
        """Write a Build made in car coordinates; loc is the pivot in the same coordinates."""
        b.bm.transform(self.R @ Matrix.Translation(-Vector(loc)))
        return b.obj(name, parent or self.parent, self.p(*loc), smooth)


# ---- shell --------------------------------------------------------------------------------
def upper_band_gaps(car):
    g = [(s, z - w / 2 - SIDE['display']['gapToBand'], z + w / 2 + SIDE['display']['gapToBand']) for s, z, w, _ in display_slots(car)]
    return g + [(s, z - .2, z + .2) for s, z in intakes(car)]


def build_shell(cx):
    car = cx.car
    cab = bool(car['cab'])
    front = 'cab' if cab else MID_Z
    o = _obj(shell_bm(front), 'shell')
    inner = shell_bm(9.6 if cab else MID_Z - .035, inset=.032, bottom=1.10, rear=REAR_Z + .035)
    cut(o, [inner])
    cut(o, cutters_for(car))
    bm = bmesh.new()
    bm.from_mesh(o.data)
    ob, gb = SIDE['bandLower']['orange'], SIDE['bandLower']['green']
    ub = SIDE['bandUpper']['orange']
    fo, fg = FRONT['orange'], FRONT['green']
    ys = [gb[0], ob[0], ob[1], ub[0], ub[1], GUTTER_Y + .05, 1.16] + ([fo[0], fo[1], fg[0]] if cab else [])
    end = MASK_Z if cab else MID_Z - .06
    zs = [REAR_Z + .06, end - (0.02 if cab else 0)]
    if cab:
        zs += [MASK_Z, CREW_Z - .36, CREW_Z + .36]
    gaps = upper_band_gaps(car)
    for _, a, b in gaps:
        zs += [a, b]
    for d in DOORS:
        zs += [d - .72, d + .72]
    for y in ys:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, y, 0), plane_no=(0, 1, 0), dist=1e-5)
    for z in zs:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, z), plane_no=(0, 0, 1), dist=1e-5)
    names = ['mat_stainless_body', 'mat_paint_orange', 'mat_paint_green', 'mat_paint_white', 'mat_paint_roof', 'mat_stainless_dull']
    for f in bm.faces:
        c, n = f.calc_center_median(), f.normal
        side = 1 if c.x > 0 else -1
        outer = abs(abs(c.x) - width(max(Y0, min(c.y, YTOP)))) < .012 if c.y < 3.5 else n.y > .2
        m = 0
        if cab and c.z > MASK_Z and (outer or n.z > .3 or c.z > 9.70):
            m = 3
            if fg[0] < c.y < fo[1] and abs(c.x) > .47:
                m = 1 if c.y > fo[0] else 2
        elif outer:
            on = REAR_Z + .06 < c.z < zs[1]
            if c.y > GUTTER_Y + .05 and n.y > .02:
                m = 4
            elif on and ub[0] < c.y < ub[1] and not any(s == side and a < c.z < b for s, a, b in gaps):
                m = 1
            elif on and gb[0] < c.y < ob[1] and not any(abs(c.z - d) < .72 for d in DOORS) and not (cab and c.z > CREW_Z - .36):
                m = 1 if c.y > ob[0] else 2
        elif abs(n.z) < .5 and n.x * side < -.3:
            m = 5
        f.material_index = m
    b = Build()
    b.bm.free()
    b.bm, b.mats = bm, names
    d = o.data
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(d)
    return cx.out(b, 'shell', smooth=30)


def strip(b, side, y, z0, z1, h, d, material):
    """Rolled bead following the skin."""
    x = width(y)
    poly = [(side * (x - .002), y - h / 2), (side * (x + d * .8), y - h * .3), (side * (x + d), y), (side * (x + d * .8), y + h * .3), (side * (x - .002), y + h / 2)]
    b.prism(poly, 'z', z0, z1, material)


def dense(P, Q, step=.08):
    """Add matching points on the long edges of two outlines so they can follow the tumblehome."""
    A, B, n = [], [], len(P)
    for i in range(n):
        a, b, c, d = P[i], P[(i + 1) % n], Q[i], Q[(i + 1) % n]
        k = max(1, int(abs(b[1] - a[1]) / step))
        for j in range(k):
            t = j / k
            A.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            B.append((c[0] + (d[0] - c[0]) * t, c[1] + (d[1] - c[1]) * t))
    return A, B


def ring_frame(b, side, cz, cy, w, h, r, t, out, material, inner=0.0):
    """Raised frame around an opening on the side; t = face width, out = height above the skin."""
    A, B = rrect(cz, cy, w + 2 * t, h + 2 * t, r + t), rrect(cz, cy, w - 2 * inner, h - 2 * inner, max(r - inner, .005))
    if cy - h / 2 < TUMBLE_Y:
        A, B = dense(A, B)
    bm = bmesh.new()

    def v(p, off):
        return bm.verts.new((side * (width(p[1]) + off), p[1], p[0]))
    a0, a1 = [v(p, -.004) for p in A], [v(p, out) for p in A]
    b1, b0 = [v(p, out) for p in B], [v(p, -.03) for p in B]
    n = len(A)
    for P, Q in ((a0, a1), (a1, b1), (b1, b0)):
        for i in range(n):
            bm.faces.new((P[i], P[(i + 1) % n], Q[(i + 1) % n], Q[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    b.add(bm, material)


def pane(b, side, cz, cy, w, h, r, off, t, material):
    """Flat sheet with thickness set back from the skin."""
    x = HALF - off
    b.prism(rrect(cz, cy, w, h, r), 'x', *sorted((side * x, side * (x - t))), material)


def hatch_z(car, side):
    """Door-cock hatch, always beside the middle door; its distance differs by side (M3, M6)."""
    if car['cab']:
        return 1.43 if side > 0 else 1.74
    return -side * 1.74


def build_sides(cx):
    car, cab = cx.car, bool(cx.car['cab'])
    fr, gl, tr = Build(), Build(), Build()
    for side, z, w in windows(car):
        cy, h = (w['yTop'] + w['yBottom']) / 2, w['yTop'] - w['yBottom']
        ring_frame(fr, side, z, cy, w['width'], h, w['radius'], .024, .005, 'mat_stainless_body', .004)
        ring_frame(fr, side, z, cy, w['width'] - .008, h - .008, w['radius'], .001, -.006, 'mat_rubber', .016)
        pane(gl, side, z, cy, w['width'] + .004, h + .004, w['radius'], .018, .005, 'mat_glass_window')
    end = MASK_Z - .005 if cab else MID_Z - .012
    for side in (1, -1):
        g0, g1 = REAR_Z + .012, (CAB_Z - .30 if cab else MID_Z - .012)
        tr.prism([(side * (HALF - .01), 3.278), (side * (HALF + .008), 3.284), (side * (HALF + .008), 3.302), (side * (HALF + .003), 3.302), (side * (HALF - .01), 3.292)], 'z', g0, g1, 'mat_stainless_dull')
        tr.box((side * (HALF + .002), 3.012, (REAR_Z + end) / 2), (.006, .008, end - REAR_Z - .1), 'mat_stainless_body')
        ub, bead, z = SIDE['bandUpper']['orange'], SIDE['bandUpper']['bead'], REAR_Z + .06
        for a, c in sorted((a, c) for s, a, c in upper_band_gaps(car) if s == side) + [(end - .06, 99)]:   # beads edging the band
            for y in (ub[0] - bead['height'] / 2, ub[1] + bead['height'] / 2):
                if a - z > .05:
                    strip(tr, side, y, z, a, bead['height'], bead['depth'], 'mat_stainless_body')
            z = c
        breaks = [(d - .715, d + .715) for d in DOORS] + ([(CREW_Z - .36, 99)] if cab else [])
        spans, z = [], REAR_Z + .05
        for a, c in sorted(breaks):
            spans.append((z, a))
            z = c
        if z < end:
            spans.append((z, end - .05))
        zc = hatch_z(car, side)
        for a, c in spans:
            for y in SIDE['beads']:                          # the two lower beads stop either side of the hatch (M3, M6)
                cutout = y < 1.5 and a < zc < c
                for p, q in ([(a + .03, zc - .135), (zc + .135, c - .03)] if cutout else [(a + .03, c - .03)]):
                    strip(tr, side, y, p, q, .016, .0055, 'mat_stainless_body')
            strip(tr, side, SIDE['bandLower']['orange'][1] + .012, a, c, .010, .003, 'mat_stainless_body')
            strip(tr, side, 1.165, a, c, .006, .0015, 'mat_stainless_dull')
        # door surrounds, sill and rain strip
        for d in DOORS:
            yb, yt = SIDE['doorSill'], SIDE['doorTop']
            ring_frame(tr, side, d, (yb + yt) / 2, SIDE['doorOpening'], yt - yb, .05, .055, .007, 'mat_stainless_dull', .003)
            tr.box((side * (width(yb) + .002), yb - .012, d), (.05, .022, 1.34), 'mat_stainless_body', .004)
            tr.box((side * (HALF - .055), yt + .03, d), (.045, .05, 1.3), 'mat_stainless_dull')
            for q in (-1, 1):
                tr.prism(leaf_section(yb, yt, .006, .062, side), 'z', *sorted((d + q * .637, d + q * .652)), 'mat_rubber')
        for z in (-3.25, 3.25):                              # side door lamps
            tr.cyl((side * (HALF + .006), 2.83, z), .024, .03, 'x', 'mat_paint_black', 20, bevel=.004)
        for d, q in ((DOORS[0], -1), (DOORS[-1], 1)):        # door cut-out indicators beside the end doors
            tr.box((side * HALF, 2.82, d + q * .80), (.012, .10, .10), 'mat_stainless_dull', .004)
        for z in (-4.74, 4.74):                              # external speakers in the window piers (W1)
            tr.box((side * (HALF + .003), 2.80, z), (.01, .20, .115), 'mat_stainless_dull', .003)
            tr.louvre((side * (HALF + .009), 2.80, z), .095, .18, 13, 'x' if side > 0 else '-x', 'mat_aluminium', .006)
        ring_frame(tr, side, zc, 1.315, .105, .125, .015, .008, .003, 'mat_stainless_dull')
        tr.prism(leaf_section(1.256, 1.374, -.0025, .006, side), 'z', zc - .05, zc + .05, 'mat_stainless_body')
        x = side * (width(1.35) + .0040)                      # latch mark on the hatch
        tr.prism([(zc - .018, 1.350), (zc + .018, 1.350), (zc, 1.318)], 'x', *sorted((x - side * .004, x + side * .0006)), 'mat_paint_black')
        for d in DOORS:                                       # outer sheet joints either side of each doorway
            for q in (-1, 1):
                tr.prism(leaf_section(Y0 + .004, 3.045, -.0007, .003, side), 'z', d + q * .712 - .0022, d + q * .712 + .0022, 'mat_seam')
            tr.prism(leaf_section(Y0 + .003, yb - .024, -.003, .005, side), 'z', d - .705, d + .705, 'mat_stainless_body')
    for side, z in intakes(car):
        w, h = SIDE['speakerGrille']['width'], SIDE['speakerGrille']['height']
        ring_frame(tr, side, z, SIGN_Y, w, h, .008, .015, .004, 'mat_stainless_dull')
        tr.box((side * (HALF - .055), SIGN_Y, z), (.01, h, w), 'mat_mesh_dark')
        tr.louvre((side * (HALF - .008), SIGN_Y, z), w, h, 7, 'x' if side > 0 else '-x', 'mat_stainless_dull', .022)
    cx.out(fr, 'window_frames')
    cx.out(gl, 'window_glass')
    cx.out(tr, 'side_trim')


def leaf_section(y0, y1, off, t, side):
    ys = [y0 + (y1 - y0) * i / 14 for i in range(15)]
    P = [(side * (width(y) - off), y) for y in ys]
    return P + [(side * (width(y) - off - t), y) for y in reversed(ys)]


def build_doors(cx):
    yb, yt, W = SIDE['doorSill'] + .006, SIDE['doorTop'] + .01, SIDE['doorOpening'] / 2
    for side in (1, -1):
        for d in DOORS:
            for q in (1, -1):
                b = Build()
                b.prism(leaf_section(yb, yt, .034, .028, side), 'z', *sorted((d + q * .008, d + q * (W + .012))), 'mat_stainless_door')
                zc, wy, ww, wh = d + q * .325, 2.415, .44, .86
                me = _obj(b.bm, '_leaf')
                cut(me, [side_prism(side, rrect(zc, wy, ww, wh, .09))])
                l = Build()
                l.bm.from_mesh(me.data)
                l.mats = ['mat_stainless_door']
                dd = me.data
                bpy.data.objects.remove(me)
                bpy.data.meshes.remove(dd)
                xo = HALF - .034
                A, B = rrect(zc, wy, ww + .02, wh + .02, .10), rrect(zc, wy, ww - .02, wh - .02, .08)
                bm = bmesh.new()
                ra, rb = ([bm.verts.new((side * (xo + .002), p[1], p[0])) for p in P] for P in (A, B))
                rc = [bm.verts.new((side * (xo - .012), p[1], p[0])) for p in B]
                rd = [bm.verts.new((side * (xo - .002), p[1], p[0])) for p in A]
                n = len(A)
                for P, Q in ((rd, ra), (ra, rb), (rb, rc)):
                    for i in range(n):
                        bm.faces.new((P[i], P[(i + 1) % n], Q[(i + 1) % n], Q[i]))
                bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
                l.add(bm, 'mat_rubber')
                l.prism(rrect(zc, wy, ww, wh, .09), 'x', *sorted((side * (xo - .010), side * (xo - .015))), 'mat_glass_window')
                l.prism(leaf_section(yb, yt, .037, .022, side), 'z', *sorted((d + q * .0005, d + q * .016)), 'mat_rubber')
                y = 1.42                                      # recessed finger pull beside the meeting edge
                x = width(y) - .034
                l.prism(rrect(d + q * .062, y, .026, .115, .012), 'x', *sorted((side * (x - .004), side * (x + .0015))), 'mat_stainless_dull')
                l.prism(rrect(d + q * .062, y, .014, .098, .006), 'x', *sorted((side * x, side * (x + .002))), 'mat_mesh_dark')
                num = 1 + [6.5, 0, -6.5].index(d * cx.s)
                L = 'L' if side * cx.s > 0 else 'R'
                cx.out(l, f"door_{L}{num}_{'a' if q * cx.s > 0 else 'b'}", loc=(0, 0, d))


def build_crew_doors(cx):
    b, gl = Build(), Build()
    for side in (1, -1):
        z = CREW_Z
        ring_frame(b, side, z, 2.07, .60, 1.86, .03, .045, .008, 'mat_stainless_dull', .002)
        o = _obj(prism_bm(leaf_section(1.145, 2.995, .050, .03, side), 'z', z - .31, z + .31), '_cd')
        cut(o, [side_prism(side, rrect(z + .01, 2.45, .36, .84, .045))])
        d = Build()
        d.bm.from_mesh(o.data)
        d.mats = ['mat_stainless_door']
        dd = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(dd)
        d.obj('_x')
        x = bpy.data.objects['_x']
        bm = bmesh.new()
        bm.from_mesh(x.data)
        b.add(bm, 'mat_stainless_door')
        dd = x.data
        bpy.data.objects.remove(x)
        bpy.data.meshes.remove(dd)
        xo = HALF - .050
        gl.prism(rrect(z + .01, 2.45, .37, .85, .045), 'x', *sorted((side * (xo - .012), side * (xo - .017))), 'mat_glass_window')
        bm = bmesh.new()
        ring_frame(b, side, z + .01, 2.45, .362, .842, .045, .020, -.046, 'mat_stainless_body')
        A, B = rrect(z + .01, 2.45, .362, .842, .046), rrect(z + .01, 2.45, .342, .822, .036)
        ra, rb = ([bm.verts.new((side * (xo + o_), p[1], p[0])) for p in P] for P, o_ in ((A, .002), (B, .002)))
        rc, rd = [bm.verts.new((side * (xo - .014), p[1], p[0])) for p in B], [bm.verts.new((side * (xo - .003), p[1], p[0])) for p in A]
        n = len(A)
        for P, Q in ((rd, ra), (ra, rb), (rb, rc)):
            for i in range(n):
                bm.faces.new((P[i], P[(i + 1) % n], Q[(i + 1) % n], Q[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        b.add(bm, 'mat_rubber')
        for y in (1.92, 1.62):                                # two-stage handles (M3: since 2001)
            xx = width(y) - .050
            pts = [(z - .222, y - .085)] + [(z - .222 + .12 * math.sin(math.pi * k / 12), y - .085 * math.cos(math.pi * k / 12)) for k in range(13)]
            b.prism(pts[1:], 'x', *sorted((side * (xx - .006), side * (xx + .003))), 'mat_stainless_dull')
            b.prism([(z - .207 + (a - z + .222) * .8, y + (c - y) * .78) for a, c in pts[1:]], 'x', *sorted((side * xx, side * (xx + .004))), 'mat_mesh_dark')
            b.box((side * (xx + .008), y, z - .152), (.014, .022, .11), 'mat_stainless_body', .004)
        for q in (-1, 1):                                     # jambs, and grab rails standing inside the frame (M6)
            b.prism(leaf_section(1.145, 2.995, .040, .02, side), 'z', *sorted((z + q * .228, z + q * .302)), 'mat_stainless_dull')
            zz, X = z + q * .262, lambda y: side * (width(y) - .004)
            b.tube([(X(2.44) - side * .036, 2.44, zz), (X(2.44), 2.44, zz), (X(1.9), 1.9, zz), (X(1.26), 1.26, zz), (X(1.26) - side * .036, 1.26, zz)], .0165, 'mat_stainless_body', 12, .02)
            for y in (2.44, 1.26):
                b.box((X(y) - side * .034, y, zz), (.008, .055, .045), 'mat_stainless_body', .003)
        b.box((side * (width(1.12) + .008), 1.125, z), (.05, .02, .62), 'mat_stainless_body', .004)
    cx.out(b, 'crew_doors')
    cx.out(gl, 'crew_door_glass')


# ---- provisional interior (Phase 2 replaces this node) ------------------------------------
def build_interior(cx):
    car, cab = cx.car, bool(cx.car['cab'])
    n = node('interior_provisional', cx.parent)
    n['provisional'] = True
    zf = 8.15 if cab else MID_Z - .05
    o = _obj(shell_bm(zf, inset=.085, bottom=1.14, rear=REAR_Z + .05), '_lin')
    cut(o, [shell_bm(zf - .02, inset=.10, bottom=1.18, rear=REAR_Z + .07)])
    cut(o, [c for c in cutters_for(car, lining=True)])
    b = Build()
    b.bm.from_mesh(o.data)
    b.mats = ['mat_interior_wall', 'mat_interior_floor', 'mat_paint_cab_panel']
    for f in b.bm.faces:                                          # the cab side of the partition stays dark when the saloon is lit
        c = f.calc_center_median()
        f.material_index = 2 if cab and c.z > zf - .005 else 1 if c.y < 1.19 else 0
    d = o.data
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(d)
    b.box((0, 3.33, (REAR_Z + zf) / 2), (2.3, .02, zf - REAR_Z - .2), 'mat_interior_wall')
    edges = [REAR_Z + .1] + [v for d_ in DOORS for v in (d_ - .75, d_ + .75)] + [zf - .1]
    for side in (1, -1):
        for a, c in zip(edges[::2], edges[1::2]):
            if c - a < .4 or (car.get('toilet') and side == TOILET_SIDE and a < -9):
                continue
            b.box((side * 1.12, 1.50, (a + c) / 2), (.46, .14, c - a - .05), 'mat_interior_seat', .04)
            b.box((side * 1.31, 1.80, (a + c) / 2), (.10, .46, c - a - .05), 'mat_interior_seat', .03)
    if car.get('toilet'):
        b.box((TOILET_SIDE * .82, 2.25, -8.75), (1.1, 2.1, 1.85), 'mat_interior_wall', .01)
    if cab:
        b.box((0, 1.16, 8.9), (2.6, .04, 1.4), 'mat_paint_black')
        b.box((.86, 1.78, 9.30), (.98, .95, .5), 'mat_paint_black', .05)
        b.box((-.92, 1.62, 9.42), (.85, .7, .28), 'mat_paint_black', .04)
        b.box((.78, 1.62, 8.62), (.46, .1, .42), 'mat_paint_black', .04)
        b.box((.78, 1.98, 8.42), (.44, .62, .09), 'mat_paint_black', .04)
    cx.out(b, 'interior_shell', n)
    return n
