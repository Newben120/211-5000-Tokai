"""Bogies C-DT56 (powered) and C-TR241 (trailer), bolsterless with conical laminated rubber.

Sources
  I1  211n / 211o   side views of C-DT56 and C-TR241: outline, spring heights, brackets, cables
  M6  PT-code, PT-cathcher, PT-truck   close-ups: axlebox covers, clips, guard, sensor (sister
      bogies; the yaw damper in PT-truck is absent on 211-5000, only its brackets are modelled)
  R1  211ll17a / 211ll17b   true side views of 5041, the same 2nd batch as Kumoha and Moha 5046:
      which axle carries which cover, the leads of the covers, the damper fork, the motor leads
Side-view numbers come from a camera solved on I1 (wheels, axle ends, door opening, body edge);
the same part measured on both photos agrees within about 0.01 m. Parts the photos do not show
(motors, gear cases, centre pin, links, discs, pipes on the cross beams) are assumptions.

Authoring frame: bogie centre at the origin, rail top y = 0, the car centre toward -z and the
car end toward +z. For the bogie at negative z the meshes are turned by 180 degrees about y, so
the levelling rod and brackets stay on the car-centre side as in all reference photos.
"""
import json, math, os, sys
import bpy, bmesh
from mathutils import Vector, Matrix
from mathutils.geometry import tessellate_polygon
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lib'))
from core import Build, node

DIM = json.load(open(os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'dimensions.json')))['values']
WB = DIM['wheelbase']['value']
WHEEL_R = DIM['wheelDiameter']['value'] / 2
AXLE_Y = WHEEL_R
BACK = 0.495                            # half of the 0.990 m wheel back-to-back distance
TOP, UNDER = 0.733, 0.610               # side frame: top edge, underside over the axlebox
FACE_IN, FACE = 0.71, 0.90              # side frame inner and outer face (x)
SPR_X, SPR_T = 0.80, 0.281              # conical spring: lateral position, distance from the axle
PIPE_Z, PIPE_Y, PIPE_R = 0.225, 0.587, 0.083     # tubular cross beams
AIR_X = 0.92
# Covers that differ from the plain round one, read axle by axle on R1. Keys: car type, end of the
# bogie (+1 = z > 0), side (+1 = mountain side, x > 0), axle within the bogie (+1 = toward +z).
# 'earth' = earthing-brush box, 'gen' = speed generator. R1 has no Saha: all plain there, unconfirmed.
COVERS = {'kumoha': {(1, 1, 1): 'gen', (-1, -1, 1): 'earth', (-1, -1, -1): 'earth'}, 'moha': {}, 'saha': {},
          'kuha': {(-1, -1, -1): 'gen', (1, -1, 1): 'earth', (1, -1, -1): 'earth'}}
PAINT, CAST, RUB, BOLT = 'mat_paint_bogie', 'mat_steel_cast', 'mat_rubber', 'mat_stainless_dull'
DUSTY, GEAR = 'mat_rubber_grey', 'mat_paint_underfloor'      # weathered bellows and leads; brake rigging


# ---- shared helpers (coupler.py uses them too) ----------------------------------------------
def arc(cx, cy, r, a0, a1, n=8):
    """Points on a circle, angles in degrees."""
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def rpoly(pts, seg=3):
    """Round polygon corners. Each point is (a, b) or (a, b, radius)."""
    out, n = [], len(pts)
    for i, p in enumerate(pts):
        r = p[2] if len(p) > 2 else 0
        o = Vector(p[:2])
        if not r:
            out.append(tuple(o))
            continue
        a, b = Vector(pts[i - 1][:2]) - o, Vector(pts[(i + 1) % n][:2]) - o
        ang = a.angle(b)
        if ang > math.pi - .02:
            out.append(tuple(o))
            continue
        k = min(r / math.tan(ang / 2), a.length * .49, b.length * .49)
        r = k * math.tan(ang / 2)
        c = o + (a.normalized() + b.normalized()).normalized() * (r / math.sin(ang / 2))
        p0, p1 = o + a.normalized() * k - c, o + b.normalized() * k - c
        w = p0.angle_signed(p1)
        for j in range(seg + 1):
            t = -w * j / seg
            out.append((c.x + p0.x * math.cos(t) - p0.y * math.sin(t), c.y + p0.x * math.sin(t) + p0.y * math.cos(t)))
    return out


def rect(ca, cb, w, h, r=0.0, seg=3):
    return rpoly([(ca - w / 2, cb - h / 2, r), (ca + w / 2, cb - h / 2, r), (ca + w / 2, cb + h / 2, r), (ca - w / 2, cb + h / 2, r)], seg)


def circle(ca, cb, r, n=24):
    return arc(ca, cb, r, 0, 360, n)[:-1]


def _clean(P, ccw):
    Q = []
    for p in P:
        if not Q or (Vector(p) - Vector(Q[-1])).length > 1e-5:
            Q.append(tuple(p[:2]))
    if (Vector(Q[0]) - Vector(Q[-1])).length < 1e-5:
        Q.pop()
    area = sum(Q[i - 1][0] * Q[i][1] - Q[i][0] * Q[i - 1][1] for i in range(len(Q)))
    return Q if (area > 0) == ccw else Q[::-1]


def _inset(P, d):
    out, n = [], len(P)
    for i in range(n):
        a, o, b = Vector(P[i - 1]), Vector(P[i]), Vector(P[(i + 1) % n])
        u, v = (o - a).normalized(), (b - o).normalized()
        n1, n2 = Vector((-u.y, u.x)), Vector((-v.y, v.x))
        m = (n1 + n2) / max(1 + n1.dot(n2), .35)
        out.append(tuple(o + m * d))
    return out


def plate(b, outer, axis, lo, hi, material, holes=(), bev=0.0, seg=1, hold=False, matrix=None):
    """Extruded outline with through holes and a chamfered (seg=1) or rounded edge.

    axis 'x': points are (z, y); 'y': (x, z); 'z': (x, y). hold adds a coplanar loop that keeps
    the shading of large faces flat next to rounded edges.
    """
    f = {'x': lambda a, c, t: (t, c, a), 'y': lambda a, c, t: (a, t, c), 'z': lambda a, c, t: (a, c, t)}[axis]
    loops = [_clean(outer, True)] + [_clean(h, False) for h in holes]
    if bev:
        half = [(bev * (1 - math.sin(math.pi / 2 * i / seg)), bev * (1 - math.cos(math.pi / 2 * i / seg))) for i in range(seg + 1)]
        prof = [(lo + t, d) for d, t in half]
        if hold:
            prof = [(lo, bev + .002)] + prof + [(lo + bev + .002, 0)]
        prof = prof + [(lo + hi - t, d) for t, d in prof[::-1]]
    else:
        prof = [(lo, 0), (hi, 0)]
    bm = bmesh.new()
    first, last = [], []
    for P in loops:
        rings = [[bm.verts.new(f(*q, t)) for q in (_inset(P, d) if d else P)] for t, d in prof]
        for A, B in zip(rings, rings[1:]):
            for i in range(len(A)):
                j = (i + 1) % len(A)
                bm.faces.new((A[i], A[j], B[j], B[i]))
        first.append(rings[0])
        last.append(rings[-1])
    for caps, t, d in ((first, *prof[0]), (last, *prof[-1])):
        if len(caps) == 1:
            bm.faces.new(caps[0])
        else:
            flat = [v for r in caps for v in r]
            for tri in tessellate_polygon([[Vector((*q, 0)) for q in _inset(P, d)] for P in loops]):
                bm.faces.new([flat[i] for i in tri])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return b.add(bm, material, matrix)


def revolve(b, prof, c, axis, mats, seg=48, closed=False):
    """Lathe with one material per profile segment. prof is [(radius, along axis)]."""
    n = len(prof)
    segs = n if closed else n - 1
    mats = [mats] * segs if isinstance(mats, str) else mats
    bm = bmesh.new()
    cs = [(math.cos(2 * math.pi * k / seg), math.sin(2 * math.pi * k / seg)) for k in range(seg)]
    R = [[bm.verts.new((r * x, r * y, h)) for x, y in cs] if r > 1e-6 else [bm.verts.new((0, 0, h))] for r, h in prof]
    for i in range(segs):
        A, B, mi = R[i], R[(i + 1) % n], b._mi(mats[i])
        for k in range(seg):
            q = list(dict.fromkeys([A[k % len(A)], A[(k + 1) % len(A)], B[(k + 1) % len(B)], B[k % len(B)]]))
            if len(q) > 2:
                bm.faces.new(q).material_index = mi
    # close open ends while the normals are made consistent, so that open shells also face outward
    caps = [] if closed else [bm.faces.new(r) for r in (R[0], R[-1]) if len(r) > 1]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if caps:
        bmesh.ops.delete(bm, geom=caps, context='FACES_ONLY')
    d = Vector({'x': (1, 0, 0), '-x': (-1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1), '-z': (0, 0, -1)}[axis] if isinstance(axis, str) else axis)
    bm.transform(Matrix.Translation(c) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4())
    me = bpy.data.meshes.new('_t')
    bm.to_mesh(me)
    bm.free()
    b.bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    return b


def merge(dst, src, matrix=None):
    """Copy everything in src into dst, optionally transformed or mirrored."""
    bm = src.bm.copy()
    idx = [dst._mi(m) for m in src.mats]
    for f in bm.faces:
        f.material_index = idx[f.material_index]
    if matrix is not None:
        bm.transform(matrix)
        if matrix.determinant() < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new('_t')
    bm.to_mesh(me)
    bm.free()
    dst.bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    return dst


def spline(pts, n=5):
    """Catmull-Rom curve through the points, for cables and hoses."""
    P = [Vector(p) for p in pts]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        a, p, q, z = P[i - 1:i + 3]
        for k in range(n):
            t = k / n
            out.append(.5 * ((2 * p) + (q - a) * t + (2 * a - 5 * p + 4 * q - z) * t * t + (3 * p - a - 3 * q + z) * t ** 3))
    return out + [P[-2]]


def bolt(b, p, axis='x', r=.011, h=.009, washer=True, material=BOLT):
    """Hexagon head standing proud of p along the signed axis."""
    s = -1 if axis[0] == '-' else 1
    d = Vector({'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}[axis[-1]]) * s
    p = Vector(p)
    q = d.to_track_quat('Z', 'Y')
    bm = bmesh.new()
    for n, R, z0, z1 in ([(8, r * 1.5, -.002, .003)] if washer else []) + [(6, r, 0, h + .003)]:
        lo, hi = [[bm.verts.new(p + q @ Vector((R * math.cos(2 * math.pi * k / n), R * math.sin(2 * math.pi * k / n), z))) for k in range(n)] for z in (z0, z1)]
        for k in range(n):
            bm.faces.new((lo[k], lo[(k + 1) % n], hi[(k + 1) % n], hi[k]))
        bm.faces.new(hi)
    b.add(bm, material)


def cached(name, make):
    """Mesh shared by identical assemblies in the current scene."""
    me = bpy.data.meshes.get(name)
    if me is None:
        o = make().obj(name)
        me = o.data
        bpy.data.objects.remove(o)
        me.name = name
    return me


def place(name, me, parent, turn=False):
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    if turn:
        o.rotation_euler = (0, math.pi, 0)
    return o


# ---- wheelset --------------------------------------------------------------------------------
def wheel(b, s):
    """Rolled wheel, 0.86 m on the tread circle, JIS-like flange and tread. s = side."""
    R = WHEEL_R
    W, T = 'mat_steel_wheel', 'mat_steel_tread'
    P = [(R - .067, .000, W), (R + .019, .000, W), (R + .0265, .008, T), (R + .0265, .017, T), (R + .018, .0265, T),
         (R + .006, .034, T), (R + .0012, .048, T), (R - .0018, .100, T), (R - .0055, .119, W), (R - .012, .125, W), (R - .064, .125, W),
         (R - .080, .090, W), (R - .105, .078, W), (R - .285, .063, W), (R - .303, .130, W),
         (R - .310, .142, W), (.088, .142, W),
         (.088, -.008, W), (R - .306, -.008, W), (R - .275, .034, W), (R - .105, .050, W), (R - .080, .040, W)]
    revolve(b, [(r, BACK + w) for r, w, m in P], (0, AXLE_Y, 0), 'x' if s > 0 else '-x', [m for r, w, m in P], 40, True)


def wheelset(kind, covered=()):
    """covered = sides (x sign) whose cover hides the turning bearing cap."""
    b = Build()
    for s in (1, -1):
        wheel(b, s)
        ax = 'x' if s > 0 else '-x'
        # wheel seat, collar and journal; the journal ends inside the axlebox
        revolve(b, [(.0825, 0), (.0825, .455), (.090, .475), (.0905, .640), (.084, .645), (.080, .690), (.066, .70), (.066, .87)],
                (0, AXLE_Y, 0), ax, 'mat_steel_wheel', 16)
        if s not in covered:
            # bearing end cap seen in the open cover (211o, R1); it turns with the axle
            revolve(b, [(.091, .845), (.091, .898), (.084, .907), (.060, .909), (.057, .922), (.042, .925), (.039, .918), (0, .918)],
                    (0, AXLE_Y, 0), ax, CAST, 28)
            for k in range(3):
                a = math.radians(38 + 120 * k)
                bolt(b, (s * .908, AXLE_Y + .072 * math.sin(a), .072 * math.cos(a)), ax, .009, .007, False, CAST)
    if kind == 'C-TR241':
        # axle-mounted disc: tread and disc brakes are documented for the parent type TR235; position assumed
        revolve(b, [(.0825, -.075), (.125, -.075), (.130, -.045), (.300, -.045), (.300, -.022), (.150, -.022), (.150, .022), (.300, .022),
                    (.300, .045), (.130, .045), (.125, .075), (.0825, .075)], (0, AXLE_Y, 0), 'x', 'mat_steel_wheel', 36)
        for k in range(16):
            a = math.radians(22.5 * k)
            c, s = math.cos(a), math.sin(a)
            b.box((0, AXLE_Y + .222 * s, .222 * c), (.044, .012, .145), CAST, rot=Matrix.Rotation(-a, 3, 'X'))
    return b


# ---- one side of the frame (x > 0) -------------------------------------------------------------
def side_frame(b):
    za, zt, ze = WB / 2, WB / 2 + .360, WB / 2 + .432
    hole = .620 * WB / 2.1
    half = [(ze, UNDER, .012), (zt, TOP, .016)]
    low = [(.235, .468, .16), (za - .110, UNDER, .16)]
    P = rpoly([(-z, y, r) for z, y, r in half] + half[::-1] + low[::-1] + [(-z, y, r) for z, y, r in low], 4)
    plate(b, P, 'x', FACE_IN, FACE, PAINT, [circle(s * hole, .646, .030, 16) for s in (1, -1)], .009)
    for s in (1, -1):
        # welded collar round the through hole
        revolve(b, [(.030, FACE - .02), (.030, FACE + .005), (.033, FACE + .007), (.055, FACE + .007), (.059, FACE - .002)],
                (0, .646, s * hole), 'x', PAINT, 20)
        # collar where the cross-beam tube passes the frame
        revolve(b, [(PIPE_R, FACE + .012), (.108, FACE + .009), (.122, FACE - .002)], (0, PIPE_Y, s * PIPE_Z), 'x', PAINT, 28)
        b.cyl((FACE + .003, .686, s * .392), .013, .008, 'x', PAINT, 12)       # plug seen on both types
        # conical gusset over the outer spring and the spring seat ring under the frame
        zs = s * (za + SPR_T)
        revolve(b, [(0, TOP - .030), (.012, TOP - .034), (.022, UNDER + .055), (.032, UNDER + .026), (.050, UNDER + .006), (.052, UNDER - .004)], (FACE - .004, 0, zs), 'y', PAINT, 14)
        b.box((FACE - .095, UNDER - .004, zs), (.18, .010, .235), PAINT, .004, 1)
        # stop block that passes through the axlebox yoke
        b.box((FACE + .010, .660, s * za), (.024, .082, .074), CAST, .006, 1)
        b.box((FACE + .026, .661, s * za), (.034, .036, .030), BOLT, .003, 1)
    # riveted type plate on the outer half
    zc = .798 + (WB - 2.1) / 2
    b.box((FACE + .002, .681, zc), (.004, .050, .126), 'mat_plate_tan', .001, 1)
    for k in range(3):
        b.box((FACE + .0045, .695 - .013 * k, zc + (.012 if k else 0)), (.0014, .0045, .100 - .024 * bool(k)), CAST)


def spring(b, z, inner, hand):
    """Conical laminated rubber spring: painted cup above, bare rubber, seat on the axlebox arm."""
    top = .585 if inner else UNDER - .008
    base, seat = (.394, .338) if inner else (.463, .407)
    R = .128
    h = top - base
    y1, y2 = base + h * .70, base + h * .52              # two joints between the stacked rings
    P = [(.112, top), (.1235, top - .005), (.1235, y1 + .004), (.119, y1), (.119, y1 - .004), (.1265, y1 - .008), (.1265, y2 + .003), (.122, y2),
         (.129, y2 - .006), (.1285, base + .016), (.121, base + .001), (.098, base + .004)]
    revolve(b, P, (SPR_X, 0, z), 'y', PAINT, 24)
    revolve(b, [(.103, base + .006), (.100, base - .010), (.095, base - .022), (.083, base - .030), (.076, seat - .002)], (SPR_X, 0, z), 'y', RUB, 18)
    # clip and bolt holding the cup: on the viewer's right on every photo, whichever side is seen
    t = hand
    y = base + h * .80
    b.box((SPR_X + .104, y, z + t * .066), (.034, .030, .034), PAINT, .004, 1)
    b.cyl((SPR_X + .112, y - .008, z + t * .066), .0075, .062, 'y', BOLT, 6)


def axlebox(b, kind, s, cover='plain'):
    """Axlebox at s*WB/2; t runs outward from the axle, away from the bogie centre."""
    za, powered = s * WB / 2, kind == 'C-DT56'
    Z = lambda P: [(za + s * p[0], *p[1:]) for p in P]
    o, i = (.273, .203) if powered else (.302, .234)          # underside of the outer and inner spring cups
    d = .018 if powered else -.001
    top = [(SPR_T, .392), (.205, .390, .035), (.152, .425, .07), (.098, .553, .02), (-.098, .553, .02), (-.146, .440, .09), (-.156, .338, .035), (-.205, .324, .02), (-SPR_T, .324)]
    low = [(-SPR_T, i + d), (-.190, .216), (-.125, .209), (-.065, .204), (.020, .204), (.060, .212), (.092, .225), (.180, .264), (.235, .291), (SPR_T, o + d)]
    plate(b, rpoly(Z(top + low), 3), 'x', .745, .8665, PAINT, (), .008)
    for t, seat, foot in ((SPR_T, .407, o), (-SPR_T, .338, i)):
        zc = za + s * t
        # spring seat ring and the cup below it
        revolve(b, [(.074, seat), (.079, seat + .006), (.0905, seat + .001), (.0905, seat - .024), (.068, seat - .031),
                    (.0675, foot + .007), (.060, foot), (0, foot)], (SPR_X, 0, zc), 'y', PAINT, 18)
        b.cyl((SPR_X + .0625, (seat + foot) / 2 - .010, zc - s * math.copysign(.030, t)), .006, .05, 'y', PAINT, 6)
    # bearing housing
    c = (0, AXLE_Y, za)
    if cover == 'earth':
        revolve(b, [(.100, .700), (.150, .708), (.150, .905), (.144, .913), (.110, .914)], c, 'x', PAINT, 28)
        powered_cover(b, s, za, Z)
    else:
        revolve(b, [(.100, .700), (.137, .710), (.137, .931), (.132, .939), (.1285, .939), (.1275, .936), (.1265, .939), (.118, .940),
                    (.115, .936), (.1135, .852), (.099, .850)], c, 'x', PAINT, 40)
        b.cyl((.850, AXLE_Y, za), .1135, .004, 'x', 'mat_mesh_dark', 24)
        yoke = rpoly([(-.087, .556), (.087, .556), (.087, .722, .030), (-.087, .722, .030)], 4)
        window = rpoly([(-.049, .612, .004), (.049, .612, .004), (.049, .706, .034), (-.049, .706, .034)], 4)
        plate(b, Z(yoke), 'x', FACE + .006, FACE + .028, PAINT, [Z(window), circle(za, .588, .0115, 12)], .003)
        b.cyl((FACE + .008, .588, za), .0125, .004, 'x', 'mat_mesh_dark', 12)
        for t in (-.063, .063):
            bolt(b, (FACE + .028, .575, za + t), 'x', .0125, .010)
        if cover == 'gen':
            sensor_cover(b, s, za)


def powered_cover(b, s, za, Z):
    """Earthing-brush housing (211n, PT-code, R1): stepped cover, yoke straps, cable lugs."""
    def shape(w, y0, y1, r, fl=.012):
        a1, a0 = math.degrees(math.asin((y1 - AXLE_Y) / r)), math.degrees(math.asin((y0 - AXLE_Y) / r))
        return rpoly([(w, y0, .013), (w, y1, .013)] + [(r * math.cos(math.radians(a)) + fl * (j == 0), AXLE_Y + r * math.sin(math.radians(a))) for j, a in enumerate([a1 + (180 - 2 * a1) * k / 10 for k in range(11)])]
                     + [(-w, y1, .013), (-w, y0, .013)] + [(r * math.cos(math.radians(a)), AXLE_Y + r * math.sin(math.radians(a))) for a in [180 - a0 + (2 * a0 + 180) * k / 10 for k in range(11)]], 3)
    # scalloped flange with its four bolts, then the box itself
    fl = [(-.166, .335, .02), (.166, .335, .02), (.170, .500, .02), (.138, .512, .01), (.128, .548, .016), (.094, .552, .012), (.060, .566, .02), (-.060, .566, .02),
          (-.094, .552, .012), (-.128, .548, .016), (-.138, .512, .01), (-.170, .500, .02)]
    plate(b, Z(rpoly(fl, 2)), 'x', .912, .936, PAINT, (), .004)
    plate(b, Z(shape(.156, .360, .488, .119)), 'x', .930, .952, PAINT)
    plate(b, Z(shape(.162, .354, .492, .122)), 'x', .950, .998, PAINT, (), .006)
    for t in (-.106, .106):
        bolt(b, (.936, .532, za + t), 'x', .012, .012)
    for t in (-.171, .171):
        for y in (.372, .474):
            b.cyl((.965, y, za + t), .0085, .020, 'z', BOLT, 6)
    # yoke straps either side of the stop block, joined by the bolt pad
    pad = rpoly([(-.090, .552), (.090, .552), (.090, .606, .012), (-.090, .606, .012)], 4)
    plate(b, Z(pad), 'x', .912, .930, PAINT, [circle(za, .588, .012, 12)], .003)
    b.cyl((.914, .588, za), .013, .004, 'x', 'mat_mesh_dark', 12)
    for t in (-.0665, .0665):
        strap = rpoly([(t - .0175, .560, .016), (t + .0175, .560, .016), (t + .0175, .686, .010), (t - .0175, .686, .010)], 5)
        plate(b, Z(strap), 'x', .929, .943, PAINT, (), .003)
        b.box((FACE + .018, .676, za + t), (.040, .022, .034), PAINT, .003, 1)
        bolt(b, (.943, .577, za + t), 'x', .013, .011)
    # cable gland box on the outward edge, ribbed cap below the cover
    b.box((.930, .418, za + s * .196), (.066, .082, .056), PAINT, .006, 1)
    b.cyl((.930, .369, za + s * .196), .015, .022, 'y', BOLT, 8)
    # lower lugs: a drilled strap outward, a clip inward
    plate(b, Z(_strap((.126, .318), (.236, .274), .019)), 'x', .938, .950, PAINT, (), .003)
    plate(b, Z(_strap((-.120, .318), (-.150, .284), .021)), 'x', .938, .950, PAINT, (), .003)
    b.box((.915, .312, za + s * .124), (.050, .034, .030), PAINT, .004, 1)
    b.box((.915, .312, za - s * .122), (.050, .034, .030), PAINT, .004, 1)
    for t, y in ((.140, .312), (.222, .280), (-.142, .292)):
        bolt(b, (.950, y, za + s * t), 'x', .0095, .008)


def _strap(p, q, w, n=4):
    """Round-ended bar outline between two 2D points."""
    p, q = Vector(p), Vector(q)
    a = math.degrees(math.atan2(q.y - p.y, q.x - p.x))
    return arc(q.x, q.y, w, a - 90, a + 90, n) + arc(p.x, p.y, w, a + 90, a + 270, n)


def sensor_cover(b, s, za):
    """Speed-generator cover on the axle nearest the cab (PT-cathcher); its lead runs as on R1."""
    c = (0, AXLE_Y, za)
    ears = []
    for a in (45, 135, 225, 315):
        ears += arc(za + .105 * math.copysign(1, math.cos(math.radians(a))), AXLE_Y + .105 * math.copysign(1, math.sin(math.radians(a))), .026, a - 70, a + 70, 6)
        ears += arc(za, AXLE_Y, .137, a + 25, a + 65, 5)
    plate(b, ears, 'x', .916, .934, PAINT, (), .004)
    revolve(b, [(.131, .930), (.131, .950), (.127, .955), (.112, .956), (.110, .968), (.106, .972), (.086, .974), (.0835, .980)], c, 'x', PAINT, 36)
    revolve(b, [(.0835, .978), (.0825, 1.036), (.079, 1.041), (0, 1.041)], c, 'x', 'mat_paint_skirt', 36)
    for a in (45, 135, 225, 315):
        bolt(b, (.934, AXLE_Y + .105 * math.copysign(1, math.sin(math.radians(a))), za + .105 * math.copysign(1, math.cos(math.radians(a)))), 'x', .0125, .012)
    # three-pointed locking plate on the cap, small screws on the ring
    star = []
    for k in range(3):
        a = math.radians(90 + 120 * k)
        star += [(za + r * math.cos(a + q), AXLE_Y + r * math.sin(a + q)) for r, q in ((.068, -.07), (.068, .07), (.029, math.pi / 3))]
        b.cyl((1.0425, AXLE_Y + .060 * math.sin(a), za + .060 * math.cos(a)), .005, .005, 'x', 'mat_copper', 6)
        bolt(b, (.973, AXLE_Y + .097 * math.sin(a), za + .097 * math.cos(a)), 'x', .008, .007, False, 'mat_copper')
    plate(b, star, 'x', 1.0400, 1.0424, 'mat_paint_skirt')
    # pickup on the upper car-end side; the lead drops beside the cover, crosses the guard and rises to the body
    d = Vector((0, .60, s * .80))
    p = Vector((.985, AXLE_Y, za)) + d * .100
    b.cyl(p + d * .012, .021, .030, d, PAINT, 14)
    b.cyl(p + d * .034, .014, .022, d, BOLT, 6)
    Z = lambda P: [(x, y, za + s * t) for x, y, t in P]
    b.tube(spline(Z([(.985, .515, .116), (.985, .535, .142), (.985, .505, .163), (.982, .420, .176), (.978, .340, .206), (.972, .302, .262), (.968, .308, .330),
                     (.968, .345, .400), (.968, .392, .470), (.972, .420, .555), (.985, .452, .635), (.995, .530, .680), (1.00, .640, .682), (1.00, .760, .640),
                     (1.00, .880, .575), (1.00, .985, .530), (1.00, 1.028, .528)]), 2), .0100, DUSTY, 8)
    clip(b, (.972, .306, za + s * .296), 'z')
    clip(b, (.948, .404, za + s * .515), 'z')


def clip(b, p, run='z'):
    """Cable clip: band around the cable, foot and bolt."""
    x, y, z = p
    if run == 'z':
        b.box((x, y, z), (.034, .032, .016), BOLT, .003, 1)
        b.box((x - .010, y - .026, z), (.012, .034, .018), PAINT, .002, 1)
        b.cyl((x + .002, y - .030, z), .007, .014, 'x', BOLT, 6)
    else:
        b.box((x, y, z), (.032, .016, .034), BOLT, .003, 1)
        b.box((x - .010, y, z - .026), (.012, .018, .034), PAINT, .002, 1)
        b.cyl((x + .002, y, z - .030), .007, .014, 'x', BOLT, 6)


def earth_cables(b, kind):
    """Leads of the earthing brushes with their slack. C-DT56 (211n, R1): under the cover, over the
    frame, to the body. C-TR241 (R1): a narrow upright loop on the bogie-centre side, over the frame."""
    h = WB / 2
    for s in (1, -1):
        Z = lambda t: s * (h + t)
        if kind == 'C-TR241':
            path = [(.945, .272, -.160), (.955, .236, -.192), (.965, .210, -.238), (.970, .212, -.290), (.970, .245, -.335), (.965, .320, -.358), (.960, .430, -.364), (.955, .540, -.354),
                    (.935, .620, -.325), (.925, .672, -.262), (.922, .697, -.150), (.922, .708, .000), (.922, .702, .130), (.925, .682, .225), (.930, .645, .325)]
            path += ([(.945, .600, .420), (.960, .568, .500), (.975, .566, .580), (.980, .620, .645), (.975, .740, .668), (.965, .880, .672), (.960, 1.028, .672)] if s < 0 else
                     [(.945, .625, .420), (.960, .630, .520), (1.12, .648, .585), (1.215, .665, .640), (1.228, .780, .676), (1.225, .900, .690), (1.225, 1.028, .692)])
            clips = [((.930, .612, -.330), 'y'), ((.924, .703, .115), 'z')]
        elif s > 0:     # car-end axle, 211n left
            path = [(.945, .283, .205), (.950, .235, .190), (.955, .186, .110), (.958, .173, .035), (.958, .184, -.055), (.957, .235, -.130), (.955, .300, -.195), (.955, .395, -.272), (.955, .505, -.325),
                    (.950, .590, -.318), (.935, .640, -.290), (.925, .672, -.215), (.922, .697, -.120), (.922, .714, .000), (.922, .722, .110), (.925, .720, .175), (.935, .690, .240), (.955, .630, .320),
                    (.985, .570, .400), (1.02, .553, .490), (1.07, .592, .555), (1.12, .690, .582), (1.15, .830, .572), (1.15, .960, .555), (1.15, 1.028, .552)]
            clips = [((.924, .721, .165), 'z'), ((.930, .625, -.300), 'y')]
        else:           # car-centre axle, 211n right and PT-code
            path = [(.945, .283, .205), (.950, .235, .185), (.955, .190, .110), (.958, .173, .035), (.958, .180, -.040), (.957, .225, -.110), (.955, .290, -.185), (.955, .380, -.262), (.955, .470, -.310),
                    (.950, .560, -.325), (.940, .640, -.306), (.925, .697, -.255), (.922, .716, -.170), (.922, .720, .000), (.922, .718, .110), (.925, .710, .190), (.935, .675, .310), (.960, .600, .385),
                    (1.00, .565, .470), (1.06, .585, .540), (1.12, .665, .605), (1.16, .760, .640), (1.17, .800, .648)]
            clips = [((.924, .717, -.165), 'z'), ((.924, .711, .188), 'z')]
        b.tube(spline([(x, y, Z(t)) for x, y, t in path], 2), .0115, DUSTY, 6)
        for (x, y, t), run in clips:
            clip(b, (x, y, Z(t)), run)
        if kind == 'C-TR241':
            continue
        bx = Vector((.945, .300, Z(.196)))
        b.cyl(bx, .015, .030, 'y', BOLT, 8)
        b.box((.957, .262, Z(-.158)), (.030, .040, .022), BOLT, .003, 1)
    if kind == 'C-TR241':
        return
    # hanger under the body edge that takes the car-centre lead (211n right, PT-code)
    z = -(h + .648)
    b.box((1.17, .915, z), (.008, .225, .046), 'mat_stainless_dull', .002, 1)
    b.box((1.150, .806, z), (.046, .008, .046), 'mat_stainless_dull', .002, 1)
    b.box((1.140, 1.022, z), (.066, .010, .046), 'mat_stainless_dull', .002, 1)


def centre_bracket(b, fork):
    """Box outside the frame that joins the tube ends and carries air spring and damper mount."""
    half = [(.245, .467, .010), (.302, .552, .050), (.306, .610, .050), (.222, .735, .010)]
    P = rpoly(half + [(-z, y, r) for z, y, r in half[::-1]], 4)
    plate(b, P, 'x', 1.062, 1.080, PAINT, (), .004)
    box = rpoly([(.232, .474), (.236, .560), (.206, .728), (-.206, .728), (-.236, .560), (-.232, .474)])
    plate(b, box, 'x', FACE - .01, 1.064, PAINT, (), .004)
    for s in (1, -1):
        revolve(b, [(PIPE_R, 1.078), (PIPE_R - .002, 1.084), (.074, 1.0855), (.0725, 1.081), (.060, 1.081), (.0575, 1.090), (0, 1.090)],
                (0, PIPE_Y, s * PIPE_Z), 'x', PAINT, 32)
    # damper mounting flange, offset toward the car centre on both photos
    z0 = -.036
    plate(b, rect(z0, .580, .180, .130, .014), 'x', 1.076, 1.106, PAINT, [circle(z0, .584, .036, 24)], .005)
    revolve(b, [(.038, 1.086), (.024, 1.090), (.020, 1.094), (0, 1.094)], (0, .584, z0), 'x', PAINT, 24)
    for a in (-1, 1):
        for c in (-1, 1):
            b.cyl((1.106, .580 + c * .046, z0 + a * .070), .0085, .006, 'x', CAST, 8)
    # lift stop strap with two bolts
    plate(b, rpoly([(-.0155, .650), (.0155, .650), (.0155, .784, .004), (-.0155, .784, .004)]), 'x', 1.079, 1.093, PAINT, (), .002)
    for y in (.672, .716):
        bolt(b, (1.093, y, 0), 'x', .010, .009)
    if fork:
        # fork for the damper rod end beside the flange (211o; R1: one side of every bogie, motor bogies too)
        zf = .134
        b.box((1.106, .656, zf), (.058, .012, .152), BOLT, .003, 1)
        b.box((1.094, .640, zf), (.030, .024, .120), PAINT, .004, 1)
        for t in (-.047, .047):
            b.box((1.106, .598, zf + t), (.056, .072, .016), PAINT, .003, 1, Matrix.Rotation(-.16 * (1 if t > 0 else -1), 3, 'X'))
        b.cyl((1.112, .600, zf), .019, .078, 'z', CAST, 12)
        b.box((1.104, .568, zf), (.050, .026, .060), BOLT, .006, 1)


def air_spring(b):
    c = (AIR_X, 0, 0)
    revolve(b, [(.150, .733), (.190, .735), (.190, .752), (.160, .757), (.158, .772)], c, 'y', PAINT, 32)
    revolve(b, [(.176, .768), (.186, .777), (.183, .792), (.196, .806), (.236, .822), (.285, .832), (.322, .848), (.343, .870), (.350, .895), (.344, .920),
                (.324, .942), (.292, .956), (.256, .966)], c, 'y', DUSTY, 40)
    revolve(b, [(.230, .966), (.268, .970), (.268, .994), (.140, .998), (.138, 1.026), (0, 1.026)], c, 'y', 'mat_paint_underfloor', 28)


def levelling_rod(b):
    """Levelling-valve rod in its channel bracket, car-centre side of the frame (all photos)."""
    z = -.496
    back = rpoly([(z - .056, .398), (z + .062, .398), (z + .062, .545, .006), (z + .044, .575, .006), (z + .040, .664, .008), (z + .010, .664, .008), (z + .006, .600, .01), (z - .056, .600, .006)])
    plate(b, back, 'x', FACE + .002, FACE + .012, PAINT, [rect(z + .024, .470, .030, .022, .003)], .002)
    for zz, top, w in ((z - .055, .638, .074), (z + .063, .566, .068)):
        prof = rpoly([(FACE + .004, .394), (FACE + w, .394, .006), (FACE + w, top - .055, .02), (FACE + .024, top, .006), (FACE + .004, top)], 4)
        plate(b, prof, 'z', zz - .0045, zz + .0045, PAINT, (), .0015)
    b.box((FACE + .036, .404, z + .004), (.062, .010, .110), PAINT, .002, 1)
    for y in (.612, .646):
        bolt(b, (FACE + .012, y, z + .025), 'x', .0095, .008)
    b.cyl((FACE + .050, .430, z), .0125, .036, 'y', BOLT, 10)
    b.cyl((FACE + .050, .456, z), .009, .022, 'y', BOLT, 6)
    b.rod((FACE + .050, .440, z), (FACE + .050, .985, z), .0055, 'mat_stainless_dull', 8)
    b.cyl((FACE + .050, .975, z), .011, .034, 'y', BOLT, 8)


def shoe(b, s, x0, x1):
    """Brake shoe and head against the tread, on the side facing the bogie centre."""
    za, r = WB / 2, WHEEL_R + .004
    cw = lambda r0, r1, a0, a1: [(s * (za - p[0]), AXLE_Y + p[1]) for p in arc(0, 0, r0, a0, a1, 6) + arc(0, 0, r1, a1, a0, 6)]
    plate(b, cw(r, r + .042, -36, 14), 'x', x0, x1, CAST, (), .004)
    plate(b, cw(r + .040, r + .062, -26, 6), 'x', x0 + .012, x1 - .012, PAINT, (), .003)


def tread_brake(b, kind):
    """Rigging inboard of the frame. C-DT56 follows 211n and PT-code; C-TR241 shows only a dark unit and shoes."""
    x = .575
    zs = WB / 2 - .455
    for s in (1, -1):
        shoe(b, s, x - .040, x + .040)
        # hanger from the frame down to the shoe head
        b.rod((x + .052, .300, s * (zs - .038)), (x + .052, .590, s * (zs - .060)), .011, GEAR, 6)
        b.box((x + .085, .590, s * (zs - .060)), (.110, .050, .050), PAINT, .006, 1)
        b.cyl((x + .02, .300, s * (zs - .038)), .014, .11, 'x', BOLT, 8)
        if kind == 'C-DT56':
            # lever from the shoe head rising to its upper eye, with the clevis below
            e = zs + .010
            for dx in (-.018, .018):
                plate(b, [(s * p, q) for p, q in _strap((e, .222), (.322, .318), .019)], 'x', x + dx - .005, x + dx + .005, GEAR)
            b.box((x, .245, s * (e - .065)), (.062, .048, .110), GEAR, .008, 1, Matrix.Rotation(s * .35, 3, 'X'))
            b.cyl((x, .318, s * .322), .011, .062, 'x', BOLT, 8)
            b.box((x, .188, s * .390), (.070, .084, .096), GEAR, .010, 1)
            b.cyl((x, .205, s * .432), .025, .084, 'x', GEAR, 14)
            for y, z in ((.205, .432), (.165, .368)):
                bolt(b, (x + .035 + .007 * (z > .4), y, s * z), 'x', .009, .009, False)
            b.box((x, .262, s * .418), (.024, .080, .030), GEAR, .004, 1)
            b.rod((x, .200, s * .255), (x, .200, s * .350), .012, CAST, 8)
            # end plate of the central cylinder and its hanger to the cross beam
            b.box((x, .231, s * .260), (.100, .118, .012), GEAR, .003, 1)
            b.box((x, .286, s * .212), (.100, .010, .092), GEAR, .003, 1)
            b.box((x, .390, s * .196), (.080, .220, .014), GEAR, .003, 1)
        else:
            # brake unit under the cross beam: the round-bottomed outline with its pin and pipe loop is read
            # on the silhouettes of R1 (both sides alike); which part is which is not known
            low = [(.470, .318, .02), (.400, .296), (.320, .284), (.240, .281), (.160, .284), (.085, .296), (.035, .312, .02)]
            plate(b, [(s * p, q) for p, q in rpoly([(.050, .500, .02), (.455, .500, .02)] + low, 3)], 'x', x - .090, x + .030, GEAR, (), .008)
            b.cyl((x - .030, .372, s * .478), .050, .050, 'z', GEAR, 16)
            b.rod((x - .020, .350, s * .490), (x - .020, .322, s * (zs - .02)), .017, CAST, 8)
            b.cyl((x - .030, .250, s * .285), .010, .085, 'y', CAST, 8)
            b.cyl((x - .030, .212, s * .285), .016, .014, 'y', BOLT, 6)
            b.tube([(x + .050, .345, s * .070), (x + .050, .268, s * .090), (x + .050, .262, s * .270), (x + .050, .330, s * .300)], .009, CAST, 8, .03)
            for z in (.120, .400):
                bolt(b, (x + .030, .420, s * z), 'x', .011, .009)
            # brake head reaching down beside the wheel
            plate(b, [(s * p, q) for p, q in rpoly([(.520, .345, .01), (.640, .345, .01), (.690, .222, .01), (.600, .218, .02), (.545, .262, .02)], 3)], 'x', x - .030, x + .030, GEAR, (), .005)
    if kind == 'C-DT56':
        revolve(b, [(0, -.256), (.029, -.252), (.029, .252), (0, .256)], (x, .200, 0), 'z', GEAR, 16)
        for z in (-.12, .12):
            b.cyl((x, .200, z), .0315, .018, 'z', GEAR, 16)


def guard(b):
    """Rail guard on the end of the frame next to the cab (PT-cathcher, 5044)."""
    ze = WB / 2 + .432
    b.box((FACE + .002, .690, WB / 2 + .150), (.004, .036, .118), 'mat_plate_tan', .001, 1)      # maker's plate, PT-cathcher
    b.box((.800, .670, ze - .018), (.150, .115, .050), PAINT, .004, 1)
    b.box((.800, .505, ze + .016), (.150, .470, .012), PAINT, .003, 1)
    b.box((.872, .505, ze + .053), (.012, .470, .080), PAINT, .003, 1)
    b.box((.728, .505, ze + .053), (.012, .470, .080), PAINT, .003, 1)
    for y in (.560, .700):
        bolt(b, (.878, y, ze + .070), 'x', .011, .009)
        bolt(b, (.840, y, ze + .022), 'z', .011, .009)
    # foot leading down and inward to the rail head
    foot = [(.866, .330), (.866, .215), (.612, .118), (.612, .092), (.520, .092), (.520, .150), (.735, .238), (.735, .330)]
    plate(b, rpoly([(*p, .012) for p in foot], 4), 'z', ze + .040, ze + .060, PAINT, (), .003)
    b.box((.566, .110, ze + .050), (.090, .055, .050), RUB, .006, 1)
    for x, y in ((.770, .300), (.830, .270)):
        bolt(b, (x, y, ze + .060), 'z', .010, .009)


def side(kind, hand, covers, cab=False):
    """Everything outside the wheels for x > 0; hand -1 = left side, +1 = to be mirrored to the right.
    covers = {+1: car-end axle, -1: car-centre axle}. The mirrored side carries the damper fork."""
    b = Build()
    side_frame(b)
    for s in (1, -1):
        spring(b, s * (WB / 2 + SPR_T), False, hand)
        spring(b, s * (WB / 2 - SPR_T), True, hand)
        axlebox(b, kind, s, covers[s])
    centre_bracket(b, hand > 0)
    air_spring(b)
    levelling_rod(b)
    tread_brake(b, kind)
    if covers[1] == covers[-1] == 'earth':
        earth_cables(b, kind)
    if kind == 'C-TR241':
        # brake hose from the body down to the frame beside the bracket, car-centre side (R1, both sides)
        b.tube(spline([(.86, 1.028, -.985), (.86, .960, -.950), (.86, .880, -.880), (.86, .815, -.760), (.86, .792, -.620), (.86, .790, -.500), (.86, .768, -.400), (.86, .735, -.350)], 3), .0145, RUB, 8)
        b.cyl((.86, .737, -.349), .021, .030, 'y', BOLT, 6)
    if cab:
        guard(b)
    return b


# ---- between the frames ------------------------------------------------------------------------
def middle(kind):
    """Cross beams, traction linkage, drive or disc callipers, pipes. Hidden in the photos: assumed."""
    b = Build()
    for s in (1, -1):
        b.cyl((0, PIPE_Y, s * PIPE_Z), PIPE_R, 2.13, 'x', PAINT, 26)
        b.box((s * .42, PIPE_Y, 0), (.10, .13, .30), PAINT, .008, 1)
    # centre pin on the body side, balance lever and two links (Z-link traction, W1)
    revolve(b, [(0, 1.026), (.150, 1.026), (.150, 1.004), (.095, .990), (.088, .500), (.070, .470), (.064, .270), (.050, .255), (0, .255)], (0, 0, 0), 'y', PAINT, 16)
    b.cyl((0, .245, 0), .036, .030, 'y', BOLT, 6)
    plate(b, rpoly([(-.27, -.035, .03), (-.09, -.085, .04), (.09, -.085, .04), (.27, -.035, .03), (.27, .035, .03), (.09, .085, .04), (-.09, .085, .04), (-.27, .035, .03)]), 'y', .335, .405, PAINT, (), .006)
    for s in (1, -1):
        for y in (.322, .418):
            b.box((s * .235, y, s * .030), (.070, .022, .110), PAINT, .004, 1)
        b.cyl((s * .235, .370, s * .012), .020, .135, 'y', BOLT, 10)
        b.rod((s * .235, .370, s * .060), (s * .235, .370, s * .330), .026, PAINT, 16)
        for z in (.075, .330):
            b.cyl((s * .235, .370, s * z), .042, .060, 'y', RUB, 18)
            b.cyl((s * .235, .370, s * z), .018, .076, 'y', BOLT, 8)
        for y in (.330, .410):
            b.box((s * .235, y, s * .320), (.090, .016, .110), PAINT, .004, 1)
        b.box((s * .235, .430, s * .285), (.090, .180, .030), PAINT, .004, 1)
        b.box((s * .16, .640, s * .085), (.060, .050, .110), RUB, .006, 1)           # lateral bump stop
        b.box((s * .16, .640, s * .150), (.080, .080, .030), PAINT, .004, 1)
    b.cyl((.36, .650, -.030), .030, .30, 'x', PAINT, 18)                                # lateral damper
    b.cyl((.17, .650, -.030), .014, .16, 'x', 'mat_stainless_dull', 12)
    b.box((.55, .650, -.030), (.09, .07, .06), PAINT, .006, 1)
    b.box((.62, .650, -.030), (.20, .05, .04), PAINT, .004, 1)
    # brake air pipes along the cross beams and inside the frames, hoses up to the body
    for s in (1, -1):
        b.tube([(s * .69, .690, s * (WB / 2 - .30)), (s * .69, .690, s * .10), (-s * .45, .690, s * .10)], .010, PAINT, 6, .05)
        for z in (.30, .55):
            b.box((s * .695, .690, s * z), (.034, .030, .020), BOLT, .003, 1)
        b.tube(spline([(s * .47, 1.02, s * .02), (s * .47, .93, s * .04), (s * .49, .80, s * .085), (s * .50, .705, s * .10)], 3), .014, DUSTY, 8)
        b.cyl((s * .47, 1.005, s * .02), .019, .03, 'y', BOLT, 6)
    if kind == 'C-TR241':
        drive = Build()
        disc_calliper(drive)
        merge(b, drive)
        merge(b, drive, Matrix.Rotation(math.pi, 4, 'Y'))
        return b
    end, centre = Build(), Build()
    motor(end)
    motor(centre, False)
    merge(b, end)
    merge(b, centre, Matrix.Rotation(math.pi, 4, 'Y'))
    # leads of the car-centre motor hang in two depths between the axle and the body (R1); x assumed
    zm = -(WB / 2 - .325)
    for x, low, out in ((.265, .400, 0), (.205, .405, .030), (.140, .495, -.040), (.085, .500, -.075)):
        b.tube(spline([(x, .650, zm), (x, .715, zm - .02), (x, .728, zm - .14), (x, .690, zm - .32), (x, .600, zm - .50), (x, low + .045, zm - .64), (x, low, zm - .735), (x, low + .035, zm - .825 - out / 2),
                       (x, low + .150, zm - .890 - out), (x, .760, zm - .935 - out), (x, .900, zm - .950 - out), (x, 1.022, zm - .955 - out)], 2), .0135, DUSTY, 6)
        b.cyl((x, .690, zm - .006), .018, .030, 'y', BOLT, 8)
        b.cyl((x, 1.006, zm - .955 - out), .019, .032, 'y', BOLT, 8)
    return b


def motor(b, leads=True):
    """C-MT61A and gear case for the axle at +z: parallel Cardan drive, 16:83 (W1); outlines assumed."""
    za = WB / 2
    d = .325                                   # shaft distance, about 99 teeth of module 6 over two
    zm, y = za - d, .455
    out = [(p[0], p[1]) for p in arc(zm, y, .240, 40, 320, 20)] + [(zm + .184, y - .16), (zm + .222, y - .08), (zm + .222, y + .08), (zm + .184, y + .16)]
    plate(b, out, 'x', -.360, .215, PAINT, (), .012)
    for x, r in ((-.385, .205), (.240, .215)):
        b.cyl((x, y, zm), r, .055, 'x', PAINT, 24)
    b.cyl((-.418, y, zm), .070, .02, 'x', CAST, 20)
    for k in range(6):
        a = math.radians(60 * k)
        b.cyl((-.413, y + .145 * math.sin(a), zm + .145 * math.cos(a)), .026, .004, 'x', 'mat_mesh_dark', 8)
    b.box((-.10, y - .010, zm - .235), (.30, .20, .030), PAINT, .010, 1)               # commutator inspection cover
    b.louvre((-.10, y - .010, zm - .252), .24, .15, 5, '-z', PAINT, .010)
    b.cyl((.292, y, zm), .072, .055, 'x', CAST, 24)                                      # flexible coupling
    # gear case: large lobe on the axle, small lobe on the pinion
    R0, R1 = .278, .108
    a = math.degrees(math.acos((R0 - R1) / d))
    P = [(za - c, AXLE_Y + e) for c, e in arc(0, 0, R0, a, 360 - a, 18) + arc(d, .025, R1, -a, a, 8)]
    plate(b, P, 'x', .325, .455, PAINT, (), .014)
    rim = [(za - c, AXLE_Y + e) for c, e in arc(0, 0, R0 + .018, a, 360 - a, 18) + arc(d, .025, R1 + .018, -a, a, 8)]
    plate(b, rim, 'x', .380, .400, PAINT)
    for k in range(7):
        t = math.radians(a + 12 + (336 - 2 * a) * k / 6)
        b.cyl((.390, AXLE_Y + (R0 + .009) * math.sin(t), za - (R0 + .009) * math.cos(t)), .008, .040, 'x', BOLT, 6)
    for x in (.318, .462):
        b.cyl((x, AXLE_Y, za), .125, .020, 'x', PAINT, 20)
    b.cyl((.465, AXLE_Y - .20, za - .06), .018, .02, 'x', 'mat_copper', 6)              # oil level plug
    b.rod((.390, .560, zm - .100), (.390, .610, PIPE_Z + PIPE_R - .02), .020, PAINT, 10)  # torque rod
    # motor feet on the cross beam
    for x in (-.29, .13):
        b.box((x, .600, (zm - .19 + PIPE_Z + .05) / 2), (.070, .120, zm - .19 - PIPE_Z), PAINT, .010, 1)
        b.box((x, .420, zm - .245), (.090, .100, .060), PAINT, .008, 1)
    # motor leads to the body
    for k in range(3 if leads else 0):
        x = -.27 + .055 * k
        b.tube(spline([(x, .640, zm + .02), (x, .735, zm + .02), (x - .01, .80, zm - .03), (x - .015, .880, zm - .13), (x - .010, .960, zm - .17), (x, 1.022, zm - .17)], 2), .0135, DUSTY, 5)
        b.cyl((x, .690, zm + .02), .018, .030, 'y', BOLT, 8)


def disc_calliper(b):
    """Calliper for the axle disc, hung from the cross beam. Layout assumed."""
    za = WB / 2
    zc = za - .235
    for s in (1, -1):
        b.box((s * .063, AXLE_Y + .02, zc), (.034, .190, .110), CAST, .012, 1)
        arm = [(zc + .02, AXLE_Y - .055, .02), (zc + .02, AXLE_Y + .075, .02), (zc - .30, AXLE_Y + .065, .02), (zc - .30, AXLE_Y - .005, .02)]
        plate(b, rpoly(arm, 4), 'x', *sorted((s * .080, s * .108)), PAINT, (), .004)
        b.cyl((s * .094, AXLE_Y + .03, zc - .14), .022, .19, 'y', BOLT, 12)
    b.cyl((0, AXLE_Y + .03, zc - .275), .075, .19, 'x', PAINT, 24, bevel=.010)
    b.box((0, AXLE_Y + .110, zc - .20), (.300, .050, .22), PAINT, .010, 1)
    b.box((0, AXLE_Y + .130, zc - .32), (.260, .110, .10), PAINT, .008, 1)


# ---- public -------------------------------------------------------------------------------------
def build_bogie(parent, kind, name, z, end=None, car=''):
    """kind 'C-DT56' or 'C-TR241'; pivot `name` at (0, 0, z); end='cab' next to the cab; car = car type."""
    assert kind in ('C-DT56', 'C-TR241'), kind
    cab, turn = end == 'cab', z < 0
    root = node(name, parent, (0, 0, z))
    root['bogieType'] = kind
    f = -1 if turn else 1                       # the authoring frame is turned for the bogie at negative z
    cover = {(x, s): COVERS[car].get((f, f * x, f * s), 'plain') for x in (1, -1) for s in (1, -1)}

    def frame():
        b = middle(kind)
        merge(b, side(kind, -1, {s: cover[1, s] for s in (1, -1)}, cab))
        merge(b, side(kind, 1, {s: cover[-1, s] for s in (1, -1)}, cab), Matrix.Scale(-1, 4, (1, 0, 0)))
        return b
    tag = f"{kind}{'_cab' if cab else ''}_" + ''.join(v[0] for v in cover.values())
    place(name + '_frame', cached('bogie_' + tag, frame), root, turn)
    for i, s in ((1, 1), (2, -1)):
        ax = node(f'axle_{i}', root, (0, AXLE_Y, s * WB / 2))
        ax['role'] = f'axle_{i}'                 # Blender adds a suffix to the second bogie's names
        hid = tuple(x for x in (1, -1) if cover[x, f * s] != 'plain')
        me = cached(f"wheelset_{kind}_{len(hid)}{sum(hid)}", lambda: _at_axle(wheelset(kind, hid)))
        place(f'{name}_wheelset_{i}', me, ax, turn)
    return root


def _at_axle(b):
    b.bm.transform(Matrix.Translation((0, -AXLE_Y, 0)))
    return b
