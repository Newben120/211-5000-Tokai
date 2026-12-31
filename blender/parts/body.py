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
TUMBLE_Y, HALF_BOT, TUMBLE_REF = SIDE['tumblehome']['startY'], SIDE['tumblehome']['bottomWidth'] / 2, SIDE['tumblehome']['bottomY']
GUTTER_Y = 3.30
REAR_Z, CAB_Z, MID_Z = -9.75, 9.82, 9.75
DOORS = SIDE['doorCentres']
MASK_Z = CAB_Z - FRONT['maskDepth']
FLAT, SWEEP = FRONT['plan']['flatHalf'], FRONT['plan']['sweep']


def width(y):
    """Half width of the outer skin at height y."""
    if y < TUMBLE_Y:
        t = (TUMBLE_Y - y) / (TUMBLE_Y - TUMBLE_REF)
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
    """Cab front surface: upright, flat across the gangway, side panels swept back from a crease (M1, M7, I1)."""
    a, k = abs(x) - FLAT, .012                                 # k: half width of the rounded crease
    return CAB_Z - SWEEP * (0 if a < -k else a if a > k else (a + k) ** 2 / (4 * k))


def cols(w):
    """Column positions across half of the front, with extra ones at the crease."""
    fix = [0, .16, .32, FLAT - .012, FLAT, FLAT + .012]
    if w < FLAT + .12:
        return [f * w / (FLAT + .12) for f in fix] + [w * (.82 + .05 * i) for i in range(1, 4)]
    return fix + [fix[-1] + (w - fix[-1]) * i / 4 for i in range(1, 4)]


def shell_bm(front, inset=0.0, bottom=Y0, rear=REAR_Z, r=0.10):
    """Closed body solid; `front` is a flat z or 'cab' for the modelled nose."""
    bm = bmesh.new()

    def ring(pts, zf):
        half = [(x, pts[0][1]) for x in cols(pts[0][0])] + pts      # bottom centre, up one side, roof centre
        R = [bm.verts.new((x, y, zf(x, y))) for x, y in half]
        L = [bm.verts.new((-x, y, zf(-x, y))) for x, y in half[1:-1]]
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
        F, m, K = rings[-1], len(last), len(cols(1.0))
        rows = [[F[j % n] for j in range(K, -K - 1, -1)]]            # the bottom edge is the first row
        for i in range(1, m - 1):
            a, b = F[K + i], F[n - K - i]
            X = cols(a.co.x)
            row = [bm.verts.new((x, a.co.y, zface(x, a.co.y) - inset)) for x in X[::-1] + [-x for x in X[1:]]]
            rows.append([a, *row, b])
        for A, B in zip(rows, rows[1:]):
            for c in range(len(A) - 1):
                bm.faces.new((A[c], B[c], B[c + 1], A[c + 1]))
        bm.faces.new([*rows[-1], F[K + m - 1]])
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
                # The toilet stands at the coupling end of the mountain side; only the small window is left there (I1 k18).
                if car.get('toilet') and d == DOORS[0] and q == -1 and side == TOILET_SIDE:
                    continue
                end = d == DOORS[0] and q == -1 or d == DOORS[-1] and q == 1       # the window at a coupling end stands nearer the door (R1)
                out.append((side, d + q * l['offsetFromDoorAtEnd' if end else 'offsetFromDoor'], l))
    return out


TOILET_SIDE = -1    # cab-forward axes: the mountain side of the Kuha (I1 k17, k18)
CREW_Z = DOORS[-1] + SIDE['crewDoor']['offsetFromDoor']
CREW = (2.0525, 0.60, 1.825)                      # crew door opening: centre height, width, height
SIGN_Y = SIDE['display']['yCentre']               # signs, intake grilles and the upper band share one centre line


def display_slots(car):
    """(side, z, width, height, corner radius) of the side destination displays, cab-forward frame.

    data/dimensions.json gives contract z per side; the layout has two-fold rotational symmetry over the set."""
    window = SIDE['display']['large' if car['sideDisplay'] == 'roll-large' else 'narrow']
    shape = (*window['size'], window['radius'])
    Z, s = SIDE['display']['z'][car['id'].split('2')[0]], -1 if car['cab'] == 'rear' else 1
    return [(-s, s * Z['sea'], *shape), (s, s * Z['mountain'], *shape)]


def intakes(car):
    """Traction motor air intakes in the upper band: motor cars only."""
    if car['bogie'] != 'C-DT56':
        return []
    o = SIDE['smallWindow']['offsetFromDoor']                  # centred over a small window (I1 k20, R1)
    return [(-1, DOORS[-1] - o), (-1, DOORS[0] - o), (1, DOORS[0] + o), (1, DOORS[-1] + o)]


FRONT_WIN = FRONT['windowOutline']      # outer edge of the black rubber on the +x side, cab at +z
FW_R = [0.07, 0.07, 0.5, 0.17, 0.05]


def front_window(side, grow=0.0):
    """Windscreen outline, moved outward by `grow` along its normals."""
    P = FRONT_WIN if side > 0 else [(-x, y) for x, y in FRONT_WIN[::-1]]
    p = rpoly(P, FW_R if side > 0 else FW_R[::-1])
    if grow:
        n, q = len(p), []
        for i in range(n):
            d = (Vector(p[(i + 1) % n]) - Vector(p[i - 1])).normalized()
            q.append((p[i][0] + d.y * grow, p[i][1] - d.x * grow))
        p = q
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


def sill_spans(car):
    """Stretches of the side where the outer sheet ends above the sill, as (z0, z1, top of the sill)."""
    top, door = SIDE['sill']['sheetBottom'], SIDE['sill']['doorSheetBottom']
    z1 = CREW_Z + .355 if car['cab'] else MID_Z - .05
    out, z = [], REAR_Z + .05
    for d in DOORS:
        out += [(z, d - .712, top), (d - .712, d + .712, door)]
        z = d + .712
    return out + [(z, z1, top)]


def sill_cutters(car):
    cs = []
    for side in (1, -1):
        for a, c, y in sill_spans(car):
            ys = [Y0 - .03, Y0 + .02, (Y0 + y) / 2, y]
            sec = [(side * (width(q) - SIDE['sill']['depth']), q) for q in ys] + [(side * 1.7, y), (side * 1.7, Y0 - .03)]
            cs.append(prism_bm(sec, 'z', a, c))
    return cs


def cutters_for(car, lining=False):
    cs = []
    if not lining:                                             # the floor lies above the lower edge of the side sills
        cs.append(prism_bm([(-1.31, .9), (1.31, .9), (1.31, 1.03), (-1.31, 1.03)], 'z', REAR_Z + .03, 9.46 if car['cab'] else MID_Z - .03))
    g = 0.02 if lining else 0.0
    for side, z, w in windows(car):
        h = w['yTop'] - w['yBottom']
        cs.append(side_prism(side, rrect(z, (w['yTop'] + w['yBottom']) / 2, w['width'] - 2 * g, h - 2 * g, w['radius'])))
    for side in (1, -1):
        for d in DOORS:
            yb, yt = SIDE['doorSill'], SIDE['doorTop']
            cs.append(side_prism(side, rrect(d, (yb + yt) / 2, SIDE['doorOpening'], yt - yb, 0.05)))
        if car['cab']:
            cs.append(side_prism(side, rrect(CREW_Z, *CREW, 0.03)))
    if not lining:
        for side, z, w, h, rad in display_slots(car):
            cs.append(side_prism(side, rrect(z, SIGN_Y, w, h, rad)))
        cs += sill_cutters(car)
        for side, z in intakes(car):
            cs.append(side_prism(side, rrect(z, SIGN_Y, SIDE['speakerGrille']['width'], SIDE['speakerGrille']['height'], .008)))
    if car['cab']:
        if not lining:
            for s in (1, -1):
                cs.append(prism_bm(front_window(s), 'z', 9.5, 10.1))
            cs.append(prism_bm(rrect(0, FRONT['display']['yCentre'], *FRONT['display']['size'], FRONT['display']['radius'], 12), 'z', 9.5, 10.1))
            g = FRONT['gangway']
            cs.append(prism_bm([(-g['half'] + .006, .9), (g['half'] - .006, .9), (g['half'] - .006, g['yTop'] - .006), (-g['half'] + .006, g['yTop'] - .006)], 'z', 9.5, 10.1))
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
    g = [(s, z - w / 2 - SIDE['display']['gapToBand'], z + w / 2 + SIDE['display']['gapToBand']) for s, z, w, *_ in display_slots(car)]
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
    zs = [REAR_Z + .06, end - (SIDE['bandUpper']['gapToMask'] if cab else 0)]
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
    slant = None
    if cab:                                                    # the roof paint ends in a slanted cut before the mask (M1, M7)
        (za, ya), (zb, yb) = (MASK_Z - .24, GUTTER_Y + .05), (MASK_Z, GUTTER_Y + .165)
        k = (yb - ya) / (zb - za)
        slant = lambda y, z: z > za and y < ya + k * (z - za)
        g = [f for f in bm.faces if all(v.co.z > za - .01 and v.co.y > ya - .01 for v in f.verts)]
        bmesh.ops.bisect_plane(bm, geom=list({v for f in g for v in f.verts}) + list({e for f in g for e in f.edges}) + g, plane_co=(0, ya, za), plane_no=(0, 1, -k), dist=1e-5)
    names = ['mat_stainless_body', 'mat_paint_orange', 'mat_paint_green', 'mat_paint_white', 'mat_paint_roof', 'mat_stainless_dull']
    for f in bm.faces:
        c, n = f.calc_center_median(), f.normal
        side = 1 if c.x > 0 else -1
        outer = abs(abs(c.x) - width(max(Y0, min(c.y, YTOP)))) < .012 if c.y < 3.5 else n.y > .2
        m = 0
        if n.y < -.8 and c.y < 1.05:                         # underside, also below the mask
            m = 5
        elif cab and c.z > MASK_Z and (outer or n.z > .3 or c.z > 9.70):
            m = 3
            if fg[0] < c.y < fo[1] and abs(c.x) > .44:
                m = 1 if c.y > fo[0] else 2
        elif outer:
            on = REAR_Z + .06 < c.z < zs[1]
            if c.y > GUTTER_Y + .05 and n.y > .02:
                m = 0 if slant and slant(c.y, c.z) else 4
            elif on and ub[0] < c.y < ub[1] and not any(s == side and a < c.z < b for s, a, b in gaps):
                m = 1
            elif on and gb[0] < c.y < ob[1] and not any(abs(c.z - d) < .72 for d in DOORS) and not (cab and c.z > CREW_Z - .36):
                m = 1 if c.y > ob[0] else 2
        elif abs(n.z) < .5 and n.x * side < -.3 or c.y < SIDE['sill']['sheetBottom'] + .002 and abs(c.x) > 1.3 or n.y < -.5 and c.y < 1.05:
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


def bevel_frame(b, side, cz, cy, w, h, r, t):
    """Bright bevelled frame of the large windows with the dark joint around it (I1 221f, 221h)."""
    P = lambda g, o: [(side * (width(y) + o), y, z) for z, y in rrect(cz, cy, w + 2 * g, h + 2 * g, r + g, 8)]
    bm = bmesh.new()
    R = [[bm.verts.new(p) for p in P(g, o)] for g, o in ((t + .003, -.002), (t + .003, .0008), (t, .0008))]
    S = [[bm.verts.new(p) for p in P(g, o)] for g, o in ((t, .0005), (t - .003, .0045), (.004, -.002), (0, -.005), (0, -.034))]
    n, k = len(R[0]), len(R) - 1
    for A in (R, S):
        for p, q in zip(A, A[1:]):
            for i in range(n):
                bm.faces.new((p[i], p[(i + 1) % n], q[(i + 1) % n], q[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    c = bm.copy()
    bmesh.ops.delete(bm, geom=bm.faces[k * n:], context='FACES')
    c.faces.ensure_lookup_table()
    bmesh.ops.delete(c, geom=c.faces[:k * n], context='FACES')
    b.add(bm, 'mat_seam')
    b.add(c, 'mat_stainless_bright')


def pane(b, side, cz, cy, w, h, r, off, t, material):
    """Flat sheet with thickness set back from the skin."""
    x = HALF - off
    b.prism(rrect(cz, cy, w, h, r), 'x', *sorted((side * x, side * (x - t))), material)


def hatch_z(car, side):
    """Door-cock hatch beside the middle door, towards Nakatsugawa on both sides of every car (R1, R2-402, M6)."""
    return SIDE['hatch']['fromMidDoorTowardNakatsugawa'] * (-1 if car['cab'] == 'rear' else 1)


def build_sides(cx):
    car, cab = cx.car, bool(cx.car['cab'])
    fr, gl, tr = Build(), Build(), Build()
    for side, z, w in windows(car):
        cy, h = (w['yTop'] + w['yBottom']) / 2, w['yTop'] - w['yBottom']
        if w is SIDE['largeWindow']:
            bevel_frame(fr, side, z, cy, w['width'], h, w['radius'], w['frame'])
        else:
            ring_frame(fr, side, z, cy, w['width'], h, w['radius'], .006, .0015, 'mat_stainless_body', .002)
        ring_frame(fr, side, z, cy, w['width'] - .008, h - .008, w['radius'], .001, -.012, 'mat_rubber', .014)
        pane(gl, side, z, cy, w['width'] + .004, h + .004, w['radius'], .018, .005, 'mat_glass_window')
    end = MASK_Z - .005 if cab else MID_Z - .012
    for side in (1, -1):
        g0, g1 = REAR_Z + .012, (CAB_Z - .30 if cab else MID_Z - .012)
        tr.prism([(side * (HALF - .01), 3.278), (side * (HALF + .008), 3.284), (side * (HALF + .008), 3.302), (side * (HALF + .003), 3.302), (side * (HALF - .01), 3.292)], 'z', g0, g1, 'mat_stainless_dull')
        j0, j1 = SIDE['jointStrip']                           # spot-welded joint strip under the band (I1 221f, 221h)
        L = end - REAR_Z - .012
        tr.box((side * (HALF + .0002), (j0 + j1) / 2, (REAR_Z + end) / 2), (.0036, j1 - j0, L), 'mat_stainless_body')
        for y in (j0, j1):
            tr.box((side * (HALF + .0004), y, (REAR_Z + end) / 2), (.0040, .0028, L), 'mat_seam')
        ub, bead, z = SIDE['bandUpper']['orange'], SIDE['bandUpper']['bead'], REAR_Z + .06
        for a, c in sorted((a, c) for s, a, c in upper_band_gaps(car) if s == side) + [(end - (SIDE['bandUpper']['gapToMask'] + .005 if cab else .06), 99)]:   # beads edging the band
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
                    strip(tr, side, y, p, q, .018, .0085, 'mat_stainless_body')
            strip(tr, side, SIDE['bandLower']['orange'][1] + .012, a, c, .010, .003, 'mat_stainless_body')
        # door surrounds, sill and rain strip
        for d in DOORS:
            yb, yt = SIDE['doorSill'], SIDE['doorTop']
            ring_frame(tr, side, d, (yb + yt) / 2, SIDE['doorOpening'], yt - yb, .05, .055, .007, 'mat_stainless_dull', .003)
            tr.box((side * (width(yb) + .002), yb - .012, d), (.05, .022, 1.34), 'mat_stainless_body', .004)
            tr.box((side * (HALF - .055), yt + .03, d), (.045, .05, 1.3), 'mat_stainless_dull')
            for q in (-1, 1):
                tr.prism(leaf_section(yb, yt, .006, .062, side), 'z', *sorted((d + q * .637, d + q * .652)), 'mat_rubber')
        Q = SIDE['sideLamps']                                 # round lamps between the large windows and in the upper band (R1, I1 k20)
        for z, y in ((Q['fromCentre'], Q['yPierLeadingEnd']), (-Q['fromCentre'], Q['yPierOtherEnd'])):
            tr.cyl((side * (HALF + .004), y, z), Q['radius'], .03, 'x', 'mat_paint_black', 24, bevel=.006)
            if z > 0 or car['id'].startswith('kumoha'):
                y = Q['yInBand']
                if car['id'].startswith('saha'):              # first series: upright lens that reaches below the band (V1)
                    w, h, y = *Q['capsule']['size'], Q['capsule']['yCentre']
                    pts = lambda g: rrect(z, y, w + 2 * g, h + 2 * g, w / 2 + g, 10)
                    X = sorted((side * (HALF - .004), side * (HALF + .008)))
                    tr.prism(pts(0), 'x', *X, 'mat_stainless_dull', .003)
                    lens = lambda b: b.prism(pts(-.006), 'x', *sorted((side * HALF, side * (HALF + .030))), 'mat_lens_side_clear', .012)
                else:
                    tr.cyl((side * (HALF + .002), y, z), Q['radius'] + .004, .012, 'x', 'mat_stainless_dull', 24, bevel=.002)
                    lens = lambda b: b.cyl((side * (HALF + .006), y, z), Q['radius'], .03, 'x', 'mat_lens_side_red', 24, bevel=.010)
                b = Build()
                lens(b)
                # the lamp towards the cab (or Nakatsugawa) is lit while a door of its side is open
                cx.out(b, ('side_lamp_' if z > 0 else 'side_lamp_other_') + ('L' if side * cx.s > 0 else 'R'), loc=(side * HALF, y, z))
        for d, q in ((DOORS[0], -1), (DOORS[-1], 1)):        # door cut-out indicators beside the end doors
            P = SIDE['cutoutPlate']
            zz, X = d + q * (.65 + .055 + P['size'][0] / 2 + .003), side * HALF
            tr.box((X, P['yCentre'], zz), (.0030, P['size'][1], P['size'][0]), 'mat_seam')
            tr.box((X, P['yCentre'], zz), (.0060, P['size'][1] - .008, P['size'][0] - .008), 'mat_stainless_body', .0010)
            for yy, zc_ in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                tr.cyl((X + side * .003, P['yCentre'] + yy * (P['size'][1] / 2 - .016), zz + zc_ * (P['size'][0] / 2 - .016)), .004, .002, 'x', 'mat_stainless_dull', 8)
        for z in (-4.74, 4.74):                              # external speakers in the window piers (W1)
            tr.box((side * (HALF + .003), 2.80, z), (.01, .20, .115), 'mat_stainless_dull', .003)
            tr.louvre((side * (HALF + .009), 2.80, z), .095, .18, 13, 'x' if side > 0 else '-x', 'mat_aluminium', .006)
        ring_frame(tr, side, zc, 1.315, .105, .125, .015, .008, .003, 'mat_stainless_dull')
        tr.prism(leaf_section(1.256, 1.374, -.0025, .006, side), 'z', zc - .05, zc + .05, 'mat_stainless_body')
        x = side * (width(1.35) + .0040)                      # latch mark on the hatch
        tr.prism([(zc - .018, 1.350), (zc + .018, 1.350), (zc, 1.318)], 'x', *sorted((x - side * .004, x + side * .0006)), 'mat_paint_black')
        for d in DOORS:                                       # outer sheet joints either side of each doorway
            for q in (-1, 1):
                tr.prism(leaf_section(SIDE['sill']['doorSheetBottom'] + .002, 2.985, -.0007, .003, side), 'z', d + q * .712 - .0022, d + q * .712 + .0022, 'mat_seam')
            tr.prism(leaf_section(SIDE['sill']['doorSheetBottom'], yb - .024, -.003, .005, side), 'z', d - .705, d + .705, 'mat_stainless_body')
    for side, z in intakes(car):
        w, h = SIDE['speakerGrille']['width'], SIDE['speakerGrille']['height']
        ring_frame(tr, side, z, SIGN_Y, w, h, .008, .020, .004, 'mat_stainless_body')
        tr.box((side * (HALF - .055), SIGN_Y, z), (.01, h, w), 'mat_mesh_dark')
        for i in range(1, 5):                                 # four level slats leave five dark slots, no uprights (I1 k20, R1)
            tr.box((side * (HALF - .012), SIGN_Y - h / 2 + h * i / 5, z), (.026, .012, w), 'mat_stainless_body')
    if cab:                                                    # joint between the painted mask and the steel side
        P = [(width(y), y) for y in [Y0 + .004 + (YTOP - .05 - Y0) * i / 40 for i in range(41)]]
        for side in (1, -1):
            bm = bmesh.new()
            V = [[bm.verts.new((side * (x + .0009 * (1 if y < 3.4 else .5)), y + (.0009 if y > 3.4 else 0), MASK_Z + dz)) for x, y in P] for dz in (-.003, .003)]
            for i in range(len(P) - 1):
                f = bm.faces.new((V[0][i], V[0][i + 1], V[1][i + 1], V[1][i]))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            if sum(f.normal.x for f in bm.faces) * side < 0:
                bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
            tr.add(bm, 'mat_seam')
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
                b.prism(leaf_section(yb, yt, .034, .028, side), 'z', *sorted((d + q * .013, d + q * (W + .012))), 'mat_stainless_door')
                zc, wy, ww, wh = d + q * .335, 2.455, .467, .85           # level with the small windows (R1)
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
                l.prism(leaf_section(yb, yt, .0325, .026, side), 'z', *sorted((d + q * .0005, d + q * .015)), 'mat_rubber')     # black edges, 3 cm across the pair (I1 k20, R1)
                y = 1.42                                      # recessed finger pull beside the meeting edge
                x = width(y) - .034
                l.prism(rrect(d + q * .066, y, .026, .115, .012), 'x', *sorted((side * (x - .004), side * (x + .0015))), 'mat_stainless_dull')
                l.prism(rrect(d + q * .066, y, .014, .098, .006), 'x', *sorted((side * x, side * (x + .002))), 'mat_mesh_dark')
                num = 1 + [6.5, 0, -6.5].index(d * cx.s)
                L = 'L' if side * cx.s > 0 else 'R'
                cx.out(l, f"door_{L}{num}_{'a' if q * cx.s > 0 else 'b'}", loc=(0, 0, d))


CREW_WIN = (2.51, .36, .76)                       # crew door window: centre height, width, height (I1 k20, M7)
RECESS = ((1.76, 2.05, .140, .050), (1.43, 1.63, .146, .094))    # handle recesses: bottom, top, width, corner radius


def recess_outline(z, y0, y1, w, r, g=0.0):
    """D-shaped recess; its straight edge lies on the door edge away from the cab."""
    a, c = z - .228 + g, z - .228 + w - g
    P, r = [(a, y0 + g), (c - r, y0 + g)], max(r - g, .004)
    P = [(a, y0 + g)]
    for cy, t0 in ((y0 + g + r, -90), (y1 - g - r, 0)):
        P += [(c - r + r * math.cos(math.radians(t0 + 15 * k)), cy + r * math.sin(math.radians(t0 + 15 * k))) for k in range(7)]
    return P + [(a, y1 - g)]


def build_crew_doors(cx):
    """Frames ('crew_doors') and, for each side, the leaf as a node of its own with its pivot at the front edge."""
    f, wy, ww, wh = Build(), *CREW_WIN
    for side in (1, -1):
        z = CREW_Z
        b, gl = Build(), Build()
        ring_frame(f, side, z, *CREW, .03, .045, .008, 'mat_stainless_dull', .002)
        y0, y1 = CREW[0] - CREW[2] / 2 + .005, CREW[0] + CREW[2] / 2 - .005
        X = lambda y, o=0.0: side * (width(y) - .050 + o)         # skin of the leaf
        o = _obj(prism_bm(leaf_section(y0, y1, .050, .03, side), 'z', z - .228, z + .228), '_cd')
        cut(o, [side_prism(side, rrect(z + .02, wy, ww, wh, .045))] + [side_prism(side, recess_outline(z, *R)) for R in RECESS])
        bm = bmesh.new()
        bm.from_mesh(o.data)
        b.add(bm, 'mat_stainless_door')
        dd = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(dd)
        xo = HALF - .050
        gl.prism(rrect(z + .02, wy, ww + .01, wh + .01, .045), 'x', *sorted((side * (xo - .022), side * (xo - .027))), 'mat_glass_window')
        # bright surround with a deep lip below, dark joint at the glass
        for mats, rings in (('mat_stainless_bright', ((.018, -.002), (.018, .003), (.002, .004), (-.004, -.004), (-.006, -.020))), ('mat_rubber', ((-.005, -.019), (-.014, -.019), (-.014, -.024)))):
            bm = bmesh.new()
            V = [[bm.verts.new((side * (xo + off), p[1], p[0])) for p in rrect(z + .02, wy, ww + 2 * g, wh + 2 * g, max(.045 + g, .01))] for g, off in rings]
            n = len(V[0])
            for P, Q in zip(V, V[1:]):
                for i in range(n):
                    bm.faces.new((P[i], P[(i + 1) % n], Q[(i + 1) % n], Q[i]))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            b.add(bm, mats)
        b.box((side * (xo + .004), wy - wh / 2 - .012, z + .02), (.014, .014, ww - .02), 'mat_stainless_bright', .004)
        for R in RECESS:                                      # two-stage handles in dished recesses (M3: since 2001; M6, M7)
            bm = bmesh.new()
            V = [[bm.verts.new((X(y, off), y, zz)) for zz, y in recess_outline(z, *R, g)] for g, off in ((-.004, .0005), (0, .0015), (.003, -.002), (.012, -.026))]
            n = len(V[0])
            for P, Q in zip(V, V[1:]):
                for i in range(n):
                    bm.faces.new((P[i], P[(i + 1) % n], Q[(i + 1) % n], Q[i]))
            bm.faces.new(V[-1])
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            if sum(f.normal.x * f.calc_area() for f in bm.faces) * side < 0:
                bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
            b.add(bm, 'mat_stainless_bright')
            yp, hp = (R[1] - .015 - .095, .185) if R[1] > 1.9 else (R[1] - .02 - .075, .15)
            yl = R[1] - (.075 if R[1] > 1.9 else .065)
            b.box((X(yp, -.010), yp, z - .228 + .026), (.026, hp, .044), 'mat_aluminium', .003)
            b.cyl((X(yp, .004), yp - hp * .18, z - .228 + .026), .008, .003, 'x', 'mat_mesh_dark', 12)
            for k in (-1, 1):
                b.cyl((X(yp, .004), yp + k * (hp / 2 - .014), z - .228 + .026), .004, .003, 'x', 'mat_stainless_dull', 8)
            b.cyl((X(yl, .006), yl, z - .228 + .030), .011, .020, 'x', 'mat_aluminium', 16)
            b.box((X(yl, .016), yl, z - .228 + .075), (.010, .015, .110), 'mat_stainless_bright', .004)
        for q in (-1, 1):                                     # deep dark channels beside the leaf, with the grab rails in them (R1, M6, M7)
            f.prism(leaf_section(y0, y1, .092, .02, side), 'z', *sorted((z + q * .229, z + q * .306)), 'mat_seam')
            zz, Xr = z + q * .262, lambda y: side * (width(y) - .004)
            t, u = 2.485, 1.24
            f.tube([(Xr(t) - side * .036, t, zz), (Xr(t), t, zz), (Xr(1.9), 1.9, zz), (Xr(1.55), 1.55, zz), (Xr(u), u, zz), (Xr(u) - side * .036, u, zz)], .0165, 'mat_stainless_bright', 12, .02)
            for y in (t, u):
                f.box((Xr(y) - side * .034, y, zz), (.008, .055, .045), 'mat_stainless_body', .003)
        yl = y0 - .018                                        # threshold and the sheet below it
        f.box((side * (width(yl) + .008), yl, z), (.05, .02, .62), 'mat_stainless_bright', .004)
        f.prism(leaf_section(SIDE['sill']['sheetBottom'], yl - .012, -.003, .005, side), 'z', z - .345, z + .345, 'mat_stainless_body')
        name = 'crew_door_' + ('L' if side * cx.s > 0 else 'R')
        hinge = (side * (HALF - .065), 0, z + .228)
        gl.bm.transform(cx.R @ Matrix.Translation(-Vector(hinge)))
        gl.obj(name + '_glass', cx.out(b, name, loc=hinge))
    cx.out(f, 'crew_doors')


# ---- provisional interior (Phase 2 replaces this node) ------------------------------------
def build_interior(cx):
    car, cab = cx.car, bool(cx.car['cab'])
    n = node('interior_provisional', cx.parent)
    n['provisional'] = True
    zf = 8.26 if cab else MID_Z - .05                             # just behind the partition of the finished saloon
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
    if cab:                                                       # dark side walls and ceiling of the cab (M3, M1)
        o = _obj(shell_bm('cab', inset=.083, bottom=1.14, rear=zf), '_cab')
        cut(o, [shell_bm(9.95, inset=.160, bottom=1.18, rear=zf - .1)])     # open to the front, its edge follows the nose; as thick as a wall, so no daylight slips past the crew door window
        cut(o, [side_prism(side, rrect(CREW_Z + .02, CREW_WIN[0], CREW_WIN[1] - .03, CREW_WIN[2] - .03, .04)) for side in (1, -1)])
        c = bmesh.new()
        c.from_mesh(o.data)
        b.add(c, 'mat_cab_lining')
        d = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(d)
        for s, y, h, w in ((-1, 2.695, .27, .135), (1, 2.82, .37, .125)):    # pale boxes behind the outer edge of each windscreen; purpose unknown (M3, M1)
            x = s * 1.262
            b.box((x, y, zface(x, y) - .085), (w, h, .07), 'mat_paint_cream', .006)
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
