"""Roof equipment of the K20 set: air conditioners, ventilators, cab-end devices, pantograph.

Axes as in CONTRACT.md: x left, y up from the rail, z toward Nakatsugawa, metres.

Evidence tags used in the comments
  [M4]  side view of a Kumoha 211-5000 (single-arm pantograph)    [M5] side view of a Kuha
  [M2]  air-conditioner close-up, also shows the arrester can     [K20] front view of Kuha 210-5315
  [F9] [K5] [C13] oblique front views of other sets
  ASSUMED = not visible in any photo that was available

Positions along z. The two side views are taken 5 to 12 degrees off square, from the -x side.
Scaling them against the doors (x = -1.475) therefore displaces everything on the centre line by
about -0.2 m, which is the offset contained in the raw `roof` values of data/dimensions.json.
With that parallax removed, the Kumoha and Kuha photos agree with each other: ventilators sit over
the door centres, air conditioners midway between doors. Z below holds the corrected values.
"""
import json, math, os, sys
import bpy, bmesh
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'lib'))
import core                                                                   # noqa: E402
from core import Build                                                        # noqa: E402

Z = {
    'aircon': (3.235, -3.265),                                # [M4][M5], +-0.05
    'antenna': 8.40,                                          # |z|, [M4] 8.41 and [M5] 8.41
    'whistle': 9.38,                                          # |z|, [M4] 9.39 and [M5] 9.36
    'panto': -6.665,                                          # lower arm bearing, [M4]
    'post_rear': -7.605, 'post_front': -6.295,                # [M4], confirmed by [K5]
    'arrester': -5.09,                                        # [M4]
}
# (z, x) of the ventilators. x = -0.12 was measured at the front of the Kumoha [F9] and of the Moha
# behind it [K5][C13]; the Kuha is turned round and shows +0.12 [K20].
# ASSUMED: the other ventilators of each car, and all of the Saha, keep the same offset.
VENTS = {
    'kumoha': ((6.5, -0.12), (0.0, -0.12), (-8.985, -0.12)),
    'moha': ((6.5, -0.12), (0.0, -0.12), (-6.5, -0.12)),
    'saha': ((6.5, -0.12), (0.0, -0.12), (-6.5, -0.12)),
    'kuha': ((-6.5, 0.12), (0.0, 0.12), (6.5, 0.12)),
}

AIRCON = 'mat_paint_aircon'
DARK = 'mat_mesh_dark'
GREY = 'mat_paint_roofgear'                                 # dark warm grey on K20 and K1 (M3, M1)
FRAME = 'mat_paint_roofgear'
CAST = 'mat_steel_cast'
RUST = 'mat_steel_wheel'
STEEL = 'mat_stainless_dull'
WHITE = 'mat_insulator'


def roof_y(x):
    return 3.67 - 0.09 * x * x


# ---------------------------------------------------------------- small geometry helpers

def fillet(pts, n=4):
    """Open 2D path of (a, b, radius) -> points with rounded corners."""
    out = []
    for i, (a, b, r) in enumerate(pts):
        o = Vector((a, b))
        if not r or i in (0, len(pts) - 1):
            out.append((a, b))
            continue
        u = (Vector(pts[i - 1][:2]) - o)
        v = (Vector(pts[i + 1][:2]) - o)
        u.normalize()
        v.normalize()
        half = u.angle(v) / 2
        k = r / math.tan(half)
        c = o + (u + v).normalized() * (r / math.sin(half))
        p, q = o + u * k - c, o + v * k - c
        sweep = p.angle_signed(q)
        a0 = math.atan2(p.y, p.x)
        for j in range(n + 1):
            t = a0 - sweep * j / n
            out.append((c.x + r * math.cos(t), c.y + r * math.sin(t)))
    return out


def loft(b, prof, zs, material, skip=(), depth=0.02):
    """Closed (x, y) profile through z stations. skip: {(edge, station)} becomes a pocket."""
    bm = bmesh.new()
    n = len(prof)
    R = [[bm.verts.new((x, y, z)) for x, y in prof] for z in zs]
    for j in range(len(zs) - 1):
        for i in range(n):
            q = [R[j][i], R[j][(i + 1) % n], R[j + 1][(i + 1) % n], R[j + 1][i]]
            if (i, j) in skip:
                s = -math.copysign(depth, q[0].co.x)
                p = [bm.verts.new(v.co + Vector((s, 0, 0))) for v in q]
                bm.faces.new(p)
                for k in range(4):
                    bm.faces.new((q[k], q[(k + 1) % 4], p[(k + 1) % 4], p[k]))
            else:
                bm.faces.new(q)
    bm.faces.new(R[0])
    bm.faces.new(R[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return b.add(bm, material)


def shell(b, outer, inner, z0, z1, material):
    """Open channel section: paths outer / inner of equal length, extruded along z."""
    bm = bmesh.new()
    O = [[bm.verts.new((x, y, z)) for x, y in outer] for z in (z0, z1)]
    I = [[bm.verts.new((x, y, z)) for x, y in inner] for z in (z0, z1)]
    n = len(outer)
    for i in range(n - 1):
        for S in (O, I):
            bm.faces.new((S[0][i], S[0][i + 1], S[1][i + 1], S[1][i]))
        for k in (0, 1):
            bm.faces.new((O[k][i], O[k][i + 1], I[k][i + 1], I[k][i]))
    for i in (0, n - 1):
        bm.faces.new((O[0][i], O[1][i], I[1][i], I[0][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return b.add(bm, material)


def ring(b, c, R, r, axis, material, seg=32, sides=4):
    """Torus of major radius R about c."""
    bm = bmesh.new()
    rows = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        rows.append([bm.verts.new(((R + r * math.cos(t)) * math.cos(a), (R + r * math.cos(t)) * math.sin(a), r * math.sin(t)))
                     for t in (2 * math.pi * (k + .5) / sides for k in range(sides))])
    for i in range(seg):
        A, B = rows[i], rows[(i + 1) % seg]
        for k in range(sides):
            bm.faces.new((A[k], B[k], B[(k + 1) % sides], A[(k + 1) % sides]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    d = Vector({'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}[axis])
    return b.add(bm, material, Matrix.Translation(c) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4())


def end_frame(b, outer, inner, z0, z1, r, material):
    """Portal-shaped frame from z0 to its face at z1; the outer edge of the face is rounded by r."""
    n = len(outer)
    P = [Vector(p) for p in outer]
    N = []
    for i in range(n):
        d = [(P[k + 1] - P[k]).normalized() for k in (max(i - 1, 0), min(i, n - 2))]
        m = [Vector((-v.y, v.x)) for v in d]
        q = (m[0] + m[1]).normalized()
        q = q / max(0.5, q.dot(m[0]))
        if P[i].y < min(p.y for p in P) + 0.05:               # lower edge stays sharp
            q = Vector((-math.copysign(1, P[i].x), 0)) if abs(P[i].x) > max(p.x for p in P) - 1e-4 else Vector((0, 0))
        N.append(q)
    s = 1 if z1 > z0 else -1
    bm = bmesh.new()
    rows, I = [], []
    for back, off in [(abs(z1 - z0), 0.0)] + [(r * (1 - math.sin(a)), r * (1 - math.cos(a))) for a in (0, math.pi / 6, math.pi / 3, math.pi / 2)]:
        rows.append([bm.verts.new((p.x + v.x * off, p.y + v.y * off, z1 - s * back)) for p, v in zip(P, N)])
        I.append([rows[-1][-1]] + [bm.verts.new((x, y, z1 - s * back)) for x, y in inner[1:-1]] + [rows[-1][0]])   # shared ends
    for W in (rows, I):
        for A, B in zip(W, W[1:]):
            for i in range(len(A) - 1):
                bm.faces.new((A[i], A[i + 1], B[i + 1], B[i]))
    for k in (0, -1):
        bm.faces.new(rows[k] + I[k][1:-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return b.add(bm, material)


def bolt(b, c, r=0.011, h=0.012, axis='y', material=CAST):
    """Hexagon head on a washer; c is the seating point, the head stands along +axis."""
    s = -1 if axis[0] == '-' else 1
    d = Vector({'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}[axis[-1]]) * s
    c = Vector(c)
    b.cyl(c + d * 0.0012, r * 1.55, 0.0024, axis[-1], material, seg=12)
    b.cyl(c + d * (0.0024 + h / 2), r, h, axis[-1], material, seg=6)


def instance(name, key, make, parent, loc=(0, 0, 0), ry=0.0):
    """Object sharing the mesh `key`; make() fills the Build on first use."""
    me = bpy.data.meshes.get(key)
    if me is None:
        b = Build()
        make(b)
        o = b.obj(key, parent, loc)
        o.name = name
    else:
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        o.location = loc
        o.parent = parent
    o.rotation_euler = (0, ry, 0)
    return o


# ---------------------------------------------------------------- C-AU711 air conditioner

AC_L, AC_W, AC_TOP = 2.24, 1.57, 3.97        # length and width net of parallax: [M4][M5], [K5][F9][K20]


def make_aircon(b):
    """Origin on the car centre line at the unit centre; the side grilles are at the -z end."""
    hw, hl, gap = AC_W / 2, AC_L / 2, 0.030
    gr_y, gr_z = (3.812, 3.878), (-1.037, -0.009)      # grille opening, same on both sides [M2][M4]
    low = lambda x: roof_y(x) + gap
    # half section, from the bottom notch round to the top centre
    notch = 0.38                                       # opening under the end panel [M4]
    half = [(notch, roof_y(notch) + 0.068), (notch, low(notch)), (0.55, low(0.55)), (0.67, low(0.67)), (hw, low(hw)),
            (hw, gr_y[0]), (hw, gr_y[1])]
    corner = fillet([(hw, gr_y[1], 0), (hw, 3.888, 0.017), (0.665, AC_TOP, 0.03), (0.3, AC_TOP, 0)], 5)[1:-1]
    half += corner
    prof = [(-x, y) for x, y in half[::-1]] + half
    n = len(half)
    e = 0.024                                          # end frame thickness
    i_r = n + 5                                        # profile edge between the two grille lines, right
    i_l = n - 7
    loft(b, prof, [-hl + e, gr_z[0], gr_z[1], hl - e], AIRCON, skip={(i_r, 1), (i_l, 1)}, depth=0.022)
    # end frames: flush corners and top lip around a recessed end panel [M2]
    outer = [p for p in half if p[0] >= 0.55]
    outer = outer + [(-x, y) for x, y in outer[::-1]]
    inner = [(-0.55, low(0.55)), (-0.55, 3.950), (0.55, 3.950), (0.55, low(0.55))]
    for s in (-1, 1):
        end_frame(b, outer, inner, s * (hl - e), s * hl, 0.012, AIRCON)
        for x in (-0.45, 0.45):                        # one end fastener seen, mirrored
            bolt(b, (x, 3.722, s * (hl - e)), 0.010, 0.010, 'z' if s > 0 else '-z', STEEL)
        # dark space behind the notch
        b.box((0, 3.70, s * (hl - 0.16)), (0.74, 0.075, 0.004), DARK)
        for sx in (-1, 1):                             # end feet of the base frame
            xs = [0.385, 0.50, 0.62, 0.765]
            pl = [(sx * x, roof_y(x) + 0.001) for x in xs] + [(sx * x, roof_y(x) + 0.045) for x in xs[::-1]]
            b.prism(pl, 'z', min(s * (hl - 0.07), s * (hl - 0.022)), max(s * (hl - 0.07), s * (hl - 0.022)), GREY)
    for sx in (-1, 1):
        # base rail along the side, set back so that it reads as the dark line in [M4]
        pl = [(sx * 0.715, roof_y(0.715) + 0.001), (sx * 0.768, roof_y(0.768) + 0.001), (sx * 0.768, 3.655), (sx * 0.715, 3.66)]
        b.prism(pl, 'z', -hl + 0.022, hl - 0.022, GREY)
        # grille: five rows of square openings [M2]
        x0 = sx * (hw - 0.0215)
        zc, zl = sum(gr_z) / 2, gr_z[1] - gr_z[0]
        yc, yl = sum(gr_y) / 2, gr_y[1] - gr_y[0]
        b.box((x0, yc, zc), (0.0008, yl - 0.001, zl - 0.001), DARK)
        xb = sx * (hw - 0.004)
        for i in range(1, 5):
            b.box((xb, gr_y[0] + yl * i / 5, zc), (0.0035, 0.0032, zl), GREY)
        k = 36
        for i in range(1, k):
            b.box((xb - sx * 0.002, yc, gr_z[0] + zl * i / k), (0.003, yl, 0.0032), GREY)
        # four cover fasteners along the side [M2]
        for f in (0.012, 0.345, 0.66, 0.97):
            z = -hl + f * AC_L
            b.cyl((sx * (hw + 0.001), 3.722, z), 0.017, 0.003, 'x', AIRCON, seg=16)
            b.cyl((sx * (hw + 0.007), 3.722, z), 0.010, 0.012, 'x', STEEL, seg=12)
    # ASSUMED: twin condenser fan outlets in the top above the side intakes. The side views only
    # show that nothing stands above y = 3.97, so the guards are kept flush.
    for sx in (-1, 1):
        c = (sx * 0.33, AC_TOP, -0.56)
        b.cyl((c[0], c[1] + 0.0003, c[2]), 0.262, 0.0010, 'y', DARK, seg=48)
        ring(b, (c[0], c[1] + 0.0005, c[2]), 0.266, 0.0045, 'y', AIRCON, seg=48, sides=6)
        for R in (0.05, 0.095, 0.14, 0.185, 0.228):
            ring(b, (c[0], c[1] + 0.0015, c[2]), R, 0.0022, 'y', GREY, seg=32, sides=3)
        for i in range(3):
            a = math.pi * i / 3
            d = Vector((math.cos(a), 0, math.sin(a))) * 0.264
            b.rod(Vector(c) + d + Vector((0, 0.0030, 0)), Vector(c) - d + Vector((0, 0.0030, 0)), 0.0024, GREY, seg=5)
        b.cyl((c[0], c[1] + 0.002, c[2]), 0.05, 0.004, 'y', GREY, seg=24)
    # ASSUMED: seam between condenser and evaporator covers
    b.box((0, AC_TOP + 0.0004, 0.06), (1.32, 0.0012, 0.006), GREY)


# ---------------------------------------------------------------- box ventilator

V_L, V_W, V_Y0, V_Y1 = 0.68, 0.46, 3.713, 3.913        # length net of parallax [M4], width [F9]


def make_vent(x_car):
    """Origin at the box centre; feet follow the roof at car position x_car."""
    def make(b):
        hw, hl = V_W / 2, V_L / 2

        def path(o, r):
            return fillet([(-hw - o, V_Y0, 0), (-hw - o, V_Y1 + o, r), (hw + o, V_Y1 + o, r), (hw + o, V_Y0, 0)], 6)
        shell(b, path(0, 0.055), path(-0.008, 0.047), -hl + 0.012, hl - 0.012, GREY)
        for s in (-1, 1):                               # folded rim round each end [K20][K5]
            z = sorted((s * (hl - 0.012), s * hl))
            shell(b, path(0.003, 0.058), path(-0.016, 0.039), z[0], z[1], GREY)
        # floor and dark core behind the blades
        b.box((0, V_Y0 + 0.004, 0), (V_W - 0.018, 0.007, V_L - 0.03), GREY)
        core_p = fillet([(-hw + 0.010, V_Y0 + 0.008, 0), (-hw + 0.010, V_Y1 - 0.010, 0.045), (hw - 0.010, V_Y1 - 0.010, 0.045), (hw - 0.010, V_Y0 + 0.008, 0)], 4)
        b.prism(core_p, 'z', -hl + 0.085, hl - 0.085, DARK)
        # vertical folded blades at 65 mm pitch, set back under the hood edge [K20]
        for s in (-1, 1):
            for i in range(7):
                x = (i - 3) * 0.065
                z0, z1, z2 = s * (hl - 0.080), s * (hl - 0.052), s * (hl - 0.028)
                pl = [(x - 0.014, z0), (x + 0.014, z1), (x + 0.004, z2), (x + 0.001, z2), (x + 0.0105, z1), (x - 0.017, z0)]
                b.prism(pl, 'y', V_Y0 + 0.007, V_Y1 - (0.026 if abs(i - 3) == 3 else 0.0085), GREY)
        # three cross channels on pads; daylight shows under the box between them [M4]
        for z in (-0.285, 0.015, 0.285):
            b.box((0, V_Y0 - 0.004, z), (V_W + 0.05, 0.008, 0.036), GREY)
            for sx in (-1, 1):
                x = sx * (hw - 0.03)
                ya = [roof_y(x_car + x + d) + 0.002 for d in (-0.02, 0.02)]
                b.prism([(x - 0.02, ya[0]), (x + 0.02, ya[1]), (x + 0.02, V_Y0 - 0.008), (x - 0.02, V_Y0 - 0.008)], 'z', z - 0.014, z + 0.014, GREY)
                yp = [roof_y(x_car + x + d) for d in (-0.035, 0.035)]
                b.prism([(x - 0.035, yp[0] - 0.001), (x + 0.035, yp[1] - 0.001), (x + 0.035, yp[1] + 0.005), (x - 0.035, yp[0] + 0.005)], 'z', z - 0.026, z + 0.026, GREY)
                bolt(b, (sx * (hw + 0.013), V_Y0, z), 0.008, 0.007)
        for sx in (-1, 1):                              # ASSUMED: rivet line at the lower edge
            for i in range(6):
                b.cyl((sx * (hw + 0.001), V_Y0 + 0.018, -0.2375 + 0.095 * i), 0.006, 0.004, 'x', GREY, seg=8)
    return make


# ---------------------------------------------------------------- cab end: antenna and whistle

def make_antenna(b):
    """Radio antenna: slightly tapered pot on a flared foot [K20][M4]. Origin on the roof."""
    b.lathe([(0, 0.0), (0.098, 0.0), (0.098, 0.006), (0.088, 0.010), (0.070, 0.030), (0.060, 0.052), (0.0565, 0.075),
             (0.0530, 0.236), (0.0505, 0.248), (0.044, 0.2545), (0.030, 0.2575), (0, 0.2585)], (0, 0, 0), 'y', GREY, seg=48)
    for i in range(6):
        a = math.pi * (i + .5) / 3
        bolt(b, (0.086 * math.cos(a), 0.0095, 0.086 * math.sin(a)), 0.0065, 0.006, 'y', STEEL)


def make_whistle(b):
    """Roof whistle with cover [K20]: dark pedestal, lugged flange, drum and cap. Origin on the roof."""
    b.cyl((0, 0.0005, 0), 0.050, 0.013, 'y', GREY, seg=32)       # reaches down to the falling roof
    b.lathe([(0.040, 0.005), (0.036, 0.010), (0.036, 0.034)], (0, 0, 0), 'y', 'mat_rubber', seg=32)
    b.lathe([(0, 0.030), (0.060, 0.030), (0.069, 0.036), (0.070, 0.074), (0.066, 0.080), (0.036, 0.081), (0.034, 0.086),
             (0.034, 0.106), (0.039, 0.111), (0.040, 0.138), (0.036, 0.143), (0, 0.144)], (0, 0, 0), 'y', GREY, seg=48)
    for i in range(6):
        a = math.pi * (i + .5) / 3
        d = Vector((math.cos(a), 0, math.sin(a)))
        b.box(d * 0.054 + Vector((0, 0.092, 0)), (0.024, 0.028, 0.026), GREY, bevel=0.003, rot=Matrix.Rotation(-a, 3, 'Y'))
    ring(b, (0, 0.151, 0), 0.0095, 0.0025, 'z', GREY, seg=16, sides=6)


# ---------------------------------------------------------------- pantograph C-PS27A

# Link geometry fitted to [M4]: bearing, knee, tail of the upper arm and head were read off the
# photo; the control rod bearing then follows from closing the linkage in both end positions and
# lands within 0.08 m of the rod line seen in the photo.
ARM = {
    'L1': 1.056,                # lower arm, bearing A to knee K
    'L2': 1.319,                # upper arm, K to head bearing H
    'crank': 0.163,             # K to rod pin T on the tail of the upper arm
    'crank_deg': 152.5,         # angle at K from KH to KT, positive from +z toward +y
    'rod': 0.6653,              # T to B
    'A': (3.86, 0.0),           # y, z relative to Z['panto']
    'B': (3.85, 0.5271),
    'strip': 0.080,             # contact face above H
    'alpha0_deg': 4.0,          # lower arm elevation, folded: contact face at y = 4.106
    'alpha1_deg': 34.62,        # raised: contact face at y = 5.00 (provisional wire height)
}
ALPHA_PHOTO = 37.1              # elevation in [M4]; contact face there at y = 5.12


def _solve(alpha):
    """Elevation of upper arm and rod (radians) and H, for a lower arm elevation alpha."""
    p = ARM
    K = Vector((p['A'][1] + p['L1'] * math.cos(alpha), p['A'][0] + p['L1'] * math.sin(alpha)))
    B = Vector((p['B'][1], p['B'][0]))
    d = B - K
    a = (d.length_squared + p['crank'] ** 2 - p['rod'] ** 2) / (2 * d.length)
    h = math.sqrt(max(0.0, p['crank'] ** 2 - a * a))
    u = d.normalized()
    T = K + u * a + Vector((-u.y, u.x)) * h
    t = math.atan2(T.y - K.y, T.x - K.x)
    beta = math.pi - (t - math.radians(p['crank_deg']))
    beta = (beta + math.pi) % (2 * math.pi) - math.pi
    H = K + Vector((-math.cos(beta), math.sin(beta))) * p['L2']
    return beta, math.atan2(T.y - B.y, T.x - B.x), H


def pantograph_pose(t):
    """Local X rotations (radians) for t = 0 folded .. 1 raised; t is linear in lower arm elevation."""
    al = math.radians(ARM['alpha0_deg'] + (ARM['alpha1_deg'] - ARM['alpha0_deg']) * t)
    beta, gamma, _ = _solve(al)
    return {'panto_lower': -al, 'panto_upper': al + beta, 'panto_rod': -gamma, 'panto_head': -beta}


def set_pantograph(node, t):
    pose = pantograph_pose(t)
    for o in node.children_recursive:
        k = o.name.split('.')[0]
        if k in pose:
            o.rotation_euler = (pose[k], 0, 0)


def make_post(b):
    """Support insulator, origin on the roof at x = +-0.58. Steel pedestal, porcelain, cap bolt [M4][K5]."""
    b.lathe([(0, 0.0), (0.082, 0.0), (0.082, 0.010), (0.066, 0.016), (0.052, 0.060), (0.046, 0.120), (0.052, 0.140),
             (0.052, 0.156), (0, 0.156)], (0, 0, 0), 'y', GREY, seg=20)
    b.lathe([(0.030, 0.154), (0.044, 0.157), (0.062, 0.166), (0.064, 0.172), (0.060, 0.177), (0.043, 0.184), (0.042, 0.192),
             (0.060, 0.202), (0.063, 0.208), (0.059, 0.213), (0.042, 0.221), (0.041, 0.229), (0.055, 0.239), (0.058, 0.246),
             (0.053, 0.253), (0.036, 0.262), (0.028, 0.264)], (0, 0, 0), 'y', WHITE, seg=24)
    b.lathe([(0.0, 0.262), (0.034, 0.262), (0.034, 0.273), (0, 0.273)], (0, 0, 0), 'y', CAST, seg=24)
    b.cyl((0, 0.2895, 0), 0.026, 0.004, 'y', STEEL, seg=20)
    b.cyl((0, 0.300, 0), 0.019, 0.017, 'y', CAST, seg=6)
    b.cyl((0, 0.313, 0), 0.0105, 0.018, 'y', CAST, seg=12)
    for i in range(4):
        a = math.pi * (i + .5) / 2
        bolt(b, (0.067 * math.cos(a), 0.0105, 0.067 * math.sin(a)), 0.0085, 0.008)


def channel(b, a, c, w, h, material, up=(0, 1, 0)):
    """Rounded rectangular bar between two points."""
    a, c = Vector(a), Vector(c)
    d = (c - a)
    zax = d.normalized()
    xax = Vector(up).cross(zax).normalized()
    yax = zax.cross(xax)
    rot = Matrix((xax, yax, zax)).transposed()
    return b.box((a + c) / 2, (w, h, d.length), material, bevel=0.004, seg=1, rot=rot)


def make_panto_base(b):
    """Fixed base. Built with y from the rail and z from the lower arm bearing."""
    Ay, By, Bz = ARM['A'][0], ARM['B'][0], ARM['B'][1]
    zr, zf = Z['post_rear'] - Z['panto'], Z['post_front'] - Z['panto']
    ze = 0.86                                              # frame end, carries the arm rest [M4]
    yb = 3.798                                             # frame centre height [M4]
    for sx in (-1, 1):
        channel(b, (sx * 0.44, yb, zr - 0.045), (sx * 0.44, yb, ze + 0.02), 0.045, 0.048, FRAME)
        for z in (zr, zf):                                 # ear from the frame up to the insulator cap
            b.box((sx * 0.470, 3.858, z), (0.012, 0.130, 0.055), FRAME, bevel=0.002, seg=1)
            b.box((sx * 0.5485, 3.9185, z), (0.169, 0.012, 0.060), FRAME, bevel=0.003, seg=1)
            b.prism([(sx * 0.476, 3.850), (sx * 0.476, 3.9125), (sx * 0.512, 3.9125)], 'z', z - 0.005, z + 0.005, FRAME)
            for dy in (-0.012, 0.012):
                b.cyl((sx * 0.4795, 3.800 + dy, z + dy), 0.008, 0.008, 'x', CAST, seg=6)
    for z in (zr, 0.0, zf):
        channel(b, (-0.42, yb - 0.004, z), (0.42, yb - 0.004, z), 0.055, 0.040, FRAME)
    channel(b, (-0.42, yb - 0.008, ze), (0.42, yb - 0.008, ze), 0.045, 0.034, FRAME)
    # main shaft in two bearing blocks [M4: block 0.18 m long, top at y = 3.945]
    b.cyl((0, Ay, 0), 0.036, 0.55, 'x', CAST, seg=28)
    for sx in (-1, 1):
        x = sx * 0.250
        pl = [(-0.09, 3.814), (0.09, 3.814), (0.09, 3.918), (0.076, 3.932), (-0.070, 3.944), (-0.09, 3.930)]
        b.prism(pl, 'x', x - 0.028, x + 0.028, FRAME, bevel=0.003)
        b.box((x - sx * 0.050, 3.934, 0), (0.060, 0.008, 0.15), FRAME, bevel=0.002, seg=1)
        b.cyl((x + sx * 0.034, Ay, 0), 0.046, 0.014, 'x', CAST, seg=24)
        b.cyl((x + sx * 0.044, Ay, 0), 0.018, 0.010, 'x', STEEL, seg=6)
        for z in (-0.072, 0.072):
            bolt(b, (x + sx * 0.028, 3.832, z), 0.008, 0.008, 'x' if sx > 0 else '-x')
    # raising cylinder under its cover on the -x side [M4: 0.43 m long, rising toward +z]
    zc0, zc1 = 0.365, 0.785
    x0, x1 = -0.265, -0.125
    cover = [(zc0, 3.826), (zc1, 3.826), (zc1, 3.972), (zc1 - 0.018, 3.980), (zc0 + 0.02, 3.936), (zc0, 3.920)]
    b.prism(cover, 'x', x0, x1, GREY, bevel=0.005)
    b.box((-0.195, 3.900, zc1 + 0.006), (0.150, 0.158, 0.014), CAST, bevel=0.004, seg=1)      # dark end plate
    for x in (-0.250, -0.140):
        for y in (3.842, 3.955):
            bolt(b, (x, y, zc1 + 0.013), 0.007, 0.006, 'z')
    b.cyl((-0.195, 3.878, 0.270), 0.036, 0.22, 'z', GREY, seg=28, bevel=0.004)
    for z in (0.170, 0.352):
        b.cyl((-0.195, 3.878, z), 0.041, 0.018, 'z', CAST, seg=28)
    b.rod((-0.195, 3.880, 0.17), (-0.195, 3.882, 0.050), 0.013, STEEL, seg=16)
    b.cyl((-0.195, 3.881, 0.095), 0.022, 0.03, 'z', CAST, seg=6)
    b.box((-0.195, 3.878, 0.020), (0.026, 0.085, 0.080), CAST, bevel=0.006, seg=1)            # lever on the shaft
    # ASSUMED: raising spring on the +x side, same envelope as the cover
    helix, N, turns = [], 160, 16
    for i in range(N + 1):
        a = 2 * math.pi * turns * i / N
        s = i / N
        helix.append((0.195 + 0.040 * math.cos(a), 3.878 + 0.018 * s + 0.040 * math.sin(a), 0.30 + 0.42 * s))
    b.tube(helix, 0.0075, CAST, seg=6)
    b.rod((0.195, 3.879, 0.020), (0.195, 3.880, 0.32), 0.012, STEEL, seg=12)
    b.rod((0.195, 3.895, 0.70), (0.195, 3.898, 0.842), 0.012, STEEL, seg=12)
    for z in (0.303, 0.718):
        b.cyl((0.195, 3.878 + 0.018 * (z - 0.3) / 0.42, z), 0.050, 0.010, 'z', CAST, seg=20)
    b.box((0.195, 3.855, 0.852), (0.050, 0.115, 0.020), FRAME, bevel=0.003, seg=1)
    b.cyl((0.195, 3.898, 0.868), 0.017, 0.014, 'z', CAST, seg=6)
    b.box((0.195, 3.878, 0.020), (0.026, 0.085, 0.080), CAST, bevel=0.006, seg=1)
    for z in (0.385, Bz):                                                                    # saddles under the cover
        b.box((-0.195, 3.820, z), (0.120, 0.020, 0.034), FRAME)
    # control rod bearing at B
    channel(b, (-0.42, yb - 0.004, Bz + 0.0), (0.42, yb - 0.004, Bz + 0.0), 0.040, 0.036, FRAME)
    for x in (-0.088, -0.042):
        b.prism([(Bz - 0.028, 3.810), (Bz + 0.028, 3.810), (Bz + 0.016, 3.862), (Bz - 0.016, 3.862)], 'x', x - 0.005, x + 0.005, FRAME)
    b.cyl((-0.065, By, Bz), 0.008, 0.070, 'x', STEEL, seg=12)
    # rest for the folded arm at the +z end [M4: upright to y = 3.93 with a short outward tip]
    b.box((0.042, 3.870, ze), (0.010, 0.125, 0.050), FRAME, bevel=0.002, seg=1)
    b.box((0.042, 3.930, ze + 0.030), (0.010, 0.012, 0.070), FRAME, bevel=0.002, seg=1)
    b.box((0.012, 3.842, ze), (0.084, 0.072, 0.044), FRAME, bevel=0.002, seg=1)
    b.box((-0.002, 3.884, ze), (0.068, 0.016, 0.050), 'mat_rubber', bevel=0.003, seg=1)
    # hold-down hook and head rests of the folded head [M4: thin hook to y = 3.97, lumps beside it]
    channel(b, (-0.42, yb - 0.004, -0.265), (0.42, yb - 0.004, -0.265), 0.045, 0.036, FRAME)
    b.box((0.085, 3.832, -0.265), (0.05, 0.05, 0.07), CAST, bevel=0.004, seg=1)
    b.tube([(0.085, 3.850, -0.275), (0.085, 3.950, -0.330), (0.085, 3.968, -0.300), (0.085, 3.962, -0.272)], 0.007, CAST, seg=8, bend=0.02)
    for sx in (-1, 1):
        b.box((sx * 0.30, 3.850, -0.265), (0.030, 0.090, 0.030), FRAME, bevel=0.002, seg=1)
        b.box((sx * 0.30, 3.902, -0.265), (0.050, 0.018, 0.060), 'mat_rubber', bevel=0.004, seg=1)
    # flexible leads arching over the rear half of the frame [M4][F9]; what they connect is ASSUMED
    for x in (-0.31, -0.255, -0.20):
        b.tube([(x, 3.812, -0.84), (x, 3.858, -0.82), (x, 3.905, -0.745), (x, 3.900, -0.690), (x, 3.850, -0.635), (x, 3.812, -0.620)], 0.0075, GREY, seg=8, bend=0.035)
    for x in (-0.285, -0.225):
        b.tube([(x, 3.812, -0.555), (x, 3.862, -0.535), (x, 3.892, -0.480), (x, 3.880, -0.430), (x, 3.812, -0.395)], 0.0070, GREY, seg=8, bend=0.03)
    for z, w in ((-0.84, 0.05), (-0.62, 0.05), (-0.555, 0.045), (-0.395, 0.045)):
        channel(b, (-0.42, 3.802, z), (-0.17, 3.802, z), w, 0.022, STEEL)
    b.box((-0.30, 3.752, -0.64), (0.16, 0.052, 0.16), CAST, bevel=0.006, seg=1)               # underslung box [M4]
    b.box((-0.30, 3.783, -0.64), (0.10, 0.030, 0.18), FRAME)
    b.box((-0.30, 3.768, -0.505), (0.13, 0.036, 0.045), CAST, bevel=0.004, seg=1)
    b.box((-0.30, 3.766, -0.425), (0.13, 0.040, 0.07), CAST, bevel=0.004, seg=1)
    for x in (-0.36, -0.24):                                                                  # carrier rails
        channel(b, (x, 3.790, -0.95), (x, 3.790, -0.27), 0.018, 0.022, FRAME)
    # high-voltage lead from the rear of the frame down to the roof [M4: thin vertical line]
    b.tube([(-0.40, 3.812, -0.84), (-0.40, 3.832, -0.81), (-0.40, 3.800, -0.775), (-0.40, 3.700, -0.775)], 0.011, 'mat_rubber', seg=10, bend=0.03)


def make_panto_lower(b):
    """Lower arm along local +z from the bearing at the origin."""
    L = ARM['L1']
    b.cyl((0, 0, 0), 0.056, 0.150, 'x', CAST, seg=28, bevel=0.004)
    for x in (-0.052, 0.052):
        b.cyl((x, 0, 0), 0.062, 0.022, 'x', CAST, seg=28, bevel=0.003)
    b.lathe([(0.0, 0.030), (0.0275, 0.030), (0.0265, 0.20), (0.0210, L - 0.10), (0.0210, L - 0.045), (0, L - 0.045)], (0, 0, 0), 'z', CAST, seg=20)
    b.lathe([(0.040, 0.045), (0.040, 0.085), (0.031, 0.110)], (0, 0, 0), 'z', CAST, seg=20)
    # fork head at the knee
    b.box((0, 0, L - 0.045), (0.074, 0.054, 0.085), CAST, bevel=0.010)
    b.cyl((0, 0, L), 0.036, 0.058, 'x', CAST, seg=24)
    b.cyl((0, 0, L), 0.015, 0.205, 'x', STEEL, seg=16)
    for z in (0.075, L - 0.12):                                                               # cable clips, ASSUMED
        b.cyl((0, 0, z), 0.0425 if z < 0.5 else 0.0245, 0.016, 'z', STEEL, seg=20)
    b.tube([(0.0, 0.0340, 0.080), (0.0, 0.0330, 0.14), (0.0, 0.0315, 0.30), (0.0, 0.0262, L - 0.125)], 0.0055, 'mat_rubber', seg=6)


def make_panto_upper(b):
    """Upper arm along local -z from the knee pin at the origin, tail crank toward +z."""
    L, r, a = ARM['L2'], ARM['crank'], math.radians(ARM['crank_deg'])
    # KH points along -z here (angle pi), so the tail lies at angle pi + crank_deg
    tz, ty = r * math.cos(math.pi + a), r * math.sin(math.pi + a)
    b.lathe([(0, 0.050), (0.0255, 0.050), (0.0250, 0.20), (0.0195, L - 0.060), (0.0195, L - 0.02), (0, L - 0.02)], (0, 0, 0), 'z', RUST, seg=20)
    # turn the lathe toward -z and set the knee end 42 mm above the pin, as in [M4], which also
    # keeps it clear of the lower arm when folded
    lift = 0.042
    b.bm.transform(Matrix.Translation((0, lift, 0)) @ Matrix.Rotation(-math.atan(lift / L), 4, 'X') @ Matrix.Rotation(math.pi, 4, 'Y'))
    b.bm.normal_update()
    # knee block: two cheeks round the lower arm fork, joined ahead of it
    ck = [(-0.120, 0.012), (-0.120, 0.066), (-0.030, 0.066), (0.030, 0.050), (tz + 0.012, ty + 0.026), (tz + 0.030, ty + 0.004),
          (tz + 0.018, ty - 0.020), (tz - 0.012, ty - 0.022), (-0.010, -0.040)]
    for x in (-0.049, 0.049):
        pl = ck if x < 0 else [(-0.120, 0.012), (-0.120, 0.066), (-0.030, 0.066), (0.030, 0.050), (0.046, 0.0), (0.030, -0.036), (-0.010, -0.042)]
        b.prism(pl, 'x', x - 0.009, x + 0.009, CAST, bevel=0.002)
        b.cyl((x * 1.24, 0, 0), 0.034, 0.010, 'x', CAST, seg=24)
        b.cyl((x * 1.24 + math.copysign(0.012, x), 0, 0), 0.021, 0.014, 'x', STEEL, seg=6)
    b.box((0, 0.048, -0.088), (0.084, 0.038, 0.056), CAST, bevel=0.006)
    b.cyl((-0.066, ty, tz), 0.0085, 0.052, 'x', STEEL, seg=12)                                # rod pin
    # head bearing
    b.cyl((0, 0, -L), 0.030, 0.110, 'x', CAST, seg=24, bevel=0.003)
    b.box((0, 0, -L + 0.045), (0.056, 0.052, 0.070), CAST, bevel=0.008)
    # two thin rods under the arm from the knee to about its middle [M4 K10]. Fixed to the arm here:
    # their small movement relative to the arm is not modelled.
    ze = -0.47 * L
    for x in (-0.030, 0.030):
        b.tube([(x, -0.036, -0.050), (x, -0.040, -0.100), (x, 0.004, ze)], 0.0050, RUST, seg=8, bend=0.02)
        b.cyl((x, 0.004, ze), 0.0085, 0.012, 'x', STEEL, seg=12)
    b.box((0, 0.012, ze), (0.052, 0.034, 0.030), CAST, bevel=0.003, seg=1)


def make_panto_rod(b):
    """Control rod along local +z from its base bearing."""
    L = ARM['rod']
    b.rod((0, 0, 0.040), (0, 0, L - 0.040), 0.0068, RUST, seg=12)
    for z in (0.0, L):
        b.cyl((0, 0, z), 0.0165, 0.018, 'x', CAST, seg=20)
        s = 1 if z == 0 else -1
        b.cyl((0, 0, z + s * 0.034), 0.012, 0.040, 'z', CAST, seg=6)


def make_panto_head(b):
    """Collector head, origin on the head bearing, contact face at +0.08."""
    top = ARM['strip']
    # cross tube and end arms [F9: dark bar about 0.65 m wide below the strips]
    b.cyl((0, 0, 0), 0.0165, 0.66, 'x', CAST, seg=20)
    for sx in (-1, 1):
        x = sx * 0.325
        b.cyl((x, 0, 0), 0.026, 0.030, 'x', CAST, seg=20)
        b.box((x, 0.004, 0), (0.018, 0.026, 0.235), CAST, bevel=0.004, seg=1)
        # hanging hook at each end of the tube [F9]
        b.tube([(sx * 0.350, 0.0, 0), (sx * 0.350, -0.060, 0.004), (sx * 0.350, -0.072, 0.022), (sx * 0.350, -0.058, 0.036)], 0.0065, CAST, seg=8, bend=0.012)
        b.cyl((sx * 0.343, 0, 0), 0.013, 0.03, 'x', CAST, seg=12)
    for sz in (-1, 1):
        z = sz * 0.120                                     # strips 0.24 m apart, from horn spacing in [M4]
        # contact strip in three lengths on a channel [F9: copper-brown band about 0.90 m]
        for i in (-1, 0, 1):
            b.box((i * 0.301, top - 0.0125, z), (0.2985, 0.025, 0.050), 'mat_copper', bevel=0.004, seg=2)
        b.box((0, top - 0.031, z), (1.02, 0.012, 0.056), CAST, bevel=0.003, seg=1)
        for sx in (-1, 1):
            # auxiliary strip, sloping down to the horn
            pl = [(sx * 0.4525, top - 0.0005), (sx * 0.520, top - 0.006), (sx * 0.600, top - 0.024), (sx * 0.600, top - 0.042), (sx * 0.4525, top - 0.026)]
            b.prism(pl, 'z', z - 0.0245, z + 0.0245, 'mat_carbon', bevel=0.002)
            # horn: falls 0.22 m to the tip at x = 0.94 [F9][M4]
            horn = [(sx * 0.575, top - 0.032, z), (sx * 0.640, top - 0.040, z), (sx * 0.720, top - 0.070, z), (sx * 0.940, top - 0.225, z)]
            b.tube(horn, 0.0115, CAST, seg=10, bend=0.05)
            # spring box between end arm and strip channel
            b.box((sx * 0.440, 0.018, z), (0.120, 0.034, 0.046), CAST, bevel=0.005)
            b.box((sx * 0.360, 0.008, z), (0.075, 0.018, 0.030), CAST, bevel=0.003, seg=1)
            for dx in (-0.035, 0.035):
                b.cyl((sx * 0.440 + dx, 0.0395, z), 0.009, 0.013, 'y', STEEL, seg=10)


# ---------------------------------------------------------------- Kumoha: arrester and roof fittings

def make_arrester(b):
    """Arrester can and cable head. Origin on the centre line, y from the rail, z from the can axis."""
    # galvanised can, 0.285 m across, y = 3.77 .. 4.075 [M2][M4]
    b.lathe([(0, 3.770), (0.130, 3.770), (0.1425, 3.775), (0.1425, 4.058), (0.139, 4.069), (0.128, 4.0740), (0, 4.0750)],
            (0, 0, 0), 'y', STEEL, seg=48)
    b.lathe([(0.1425, 3.785), (0.1455, 3.785), (0.1455, 3.803), (0.1425, 3.803)], (0, 0, 0), 'y', STEEL, seg=48)
    for a in (45, 135, 225, 315):                          # dark legs under the can [M2][M4]
        x, z = math.copysign(0.055, 180 - a), math.copysign(0.098, math.cos(math.radians(a)))
        y = roof_y(x)
        b.cyl((x, y + 0.006, z), 0.036, 0.014, 'y', CAST, seg=20)
        b.cyl((x, (y + 0.012 + 3.772) / 2, z), 0.024, 3.772 - y - 0.012, 'y', 'mat_rubber', seg=16)
        for k in range(3):
            b.cyl((x, y + 0.031 + 0.022 * k, z), 0.031, 0.007, 'y', 'mat_rubber', seg=16)
    # earth lead to a stud ahead of the can [M4]
    b.tube([(0.0, 3.775, 0.115), (0.0, 3.754, 0.125), (0.0, 3.722, 0.185), (0.0, 3.712, 0.212)], 0.009, 'mat_rubber', seg=8, bend=0.02)
    b.cyl((0, 3.691, 0.215), 0.024, 0.044, 'y', CAST, seg=20)
    b.cyl((0, 3.719, 0.215), 0.010, 0.014, 'y', STEEL, seg=6)
    # leaning cable head and the light-coloured cable looping over beside it [M2][M4]. Its x position
    # follows from [M2]; its function is ASSUMED.
    foot, tip = Vector((-0.10, roof_y(0.1), -0.170)), Vector((-0.10, 3.965, -0.262))
    b.cyl(foot + Vector((0, 0.008, 0)), 0.052, 0.018, 'y', CAST, seg=24)
    d = tip - foot
    b.cyl(foot + d * 0.12, 0.034, d.length * 0.18, d, CAST, seg=24, r2=0.024)
    b.rod(foot + d * 0.18, tip, 0.0165, 'mat_rubber', seg=16)
    for f in (0.34, 0.46, 0.58, 0.70, 0.82):
        b.cyl(foot + d * f, 0.030, 0.012, d, 'mat_rubber', seg=20, r2=0.018)
    b.cyl(tip + d.normalized() * 0.010, 0.019, 0.030, d, STEEL, seg=16)
    b.tube([tip + Vector((0, 0.015, 0)), (-0.095, 4.000, -0.270), (-0.040, 4.018, -0.270), (0.150, 4.016, -0.268), (0.232, 3.985, -0.264),
            (0.232, 3.930, -0.262), (0.168, 3.720, -0.215), (0.160, 3.690, -0.210)], 0.010, 'mat_paint_white', seg=10, bend=0.05)
    b.cyl((0.160, roof_y(0.16) + 0.012, -0.208), 0.030, 0.028, 'y', CAST, seg=20)


def make_kumoha_fittings(b):
    """Small parts on the roof line of [M4]. Their z and height are read from the photo; x is ASSUMED."""
    x = -0.45
    yr = roof_y(x)
    # air pipe from the rear ventilator area to the pantograph, with cock, clamps and union
    b.tube([(x, yr + 0.004, -8.66), (x, yr + 0.020, -8.60), (x, yr + 0.020, -8.10), (x, yr + 0.020, -7.76), (x + 0.10, yr + 0.022, -7.70), (x + 0.10, yr + 0.022, -7.52),
            (x + 0.10, 3.735, -7.45), (x + 0.10, 3.755, -7.34)], 0.0105, GREY, seg=10, bend=0.04)
    for z in (-8.33, -8.15, -7.95, -7.80):
        b.box((x, yr + 0.0035, z), (0.075, 0.009, 0.032), GREY, bevel=0.002, seg=1)
        b.box((x, yr + 0.020, z), (0.030, 0.030, 0.022), GREY, bevel=0.005, seg=1)
    # low duct along the first part of the run, 0.03 above the crown [M4]
    b.box((x - 0.07, yr + 0.016, -8.44), (0.075, 0.056, 0.52), GREY, bevel=0.006, seg=1)
    b.cyl((x, 3.720, -8.435), 0.021, 0.100, 'y', CAST, seg=20)                                # post, top 0.10 above the crown
    b.cyl((x, 3.775, -8.435), 0.027, 0.014, 'y', CAST, seg=6)
    b.cyl((x, 3.700, -8.245), 0.024, 0.075, 'y', CAST, seg=20)                                # cock with handle toward +z
    b.cyl((x, 3.745, -8.245), 0.024, 0.030, 'y', CAST, seg=20)
    b.box((x, 3.766, -8.215), (0.022, 0.012, 0.100), CAST, bevel=0.004, seg=1)
    for z in (-8.075, -7.995):                                                               # bridge clip on two thin legs
        b.cyl((x, 3.705, z), 0.0055, 0.090, 'y', STEEL, seg=8)
    b.box((x, 3.752, -8.035), (0.040, 0.022, 0.115), CAST, bevel=0.005, seg=1)
    b.cyl((x, 3.695, -7.905), 0.022, 0.060, 'y', CAST, seg=6)
    # roof bushing under the high-voltage lead
    x2 = -0.40
    b.cyl((x2, roof_y(x2) + 0.012, -7.440), 0.036, 0.026, 'y', CAST, seg=24)
    b.cyl((x2, roof_y(x2) + 0.036, -7.440), 0.020, 0.030, 'y', 'mat_rubber', seg=16)
    # conduit from the front of the pantograph to the cable head, two clamps visible in [M4]
    xc = -0.35
    yc = roof_y(xc)
    b.tube([(xc, yc + 0.004, -6.10), (xc, yc + 0.018, -6.05), (xc, yc + 0.018, -5.40), (xc + 0.10, yc + 0.022, -5.30), (-0.155, roof_y(0.155) + 0.020, -5.262)], 0.011, GREY, seg=10, bend=0.05)
    b.box((xc, yc + 0.026, -6.03), (0.060, 0.056, 0.055), CAST, bevel=0.008)
    for z in (-5.78, -5.54):
        b.box((xc, yc + 0.004, z), (0.080, 0.010, 0.035), GREY, bevel=0.002, seg=1)
        b.box((xc, yc + 0.018, z), (0.032, 0.030, 0.026), GREY, bevel=0.005, seg=1)
    # stud at the gangway end, 0.11 m high [M4]
    b.cyl((0, 3.676, -9.70), 0.040, 0.014, 'y', CAST, seg=20)
    b.cyl((0, 3.722, -9.70), 0.021, 0.082, 'y', CAST, seg=16)
    b.cyl((0, 3.770, -9.70), 0.027, 0.016, 'y', CAST, seg=6)


def make_end_stud(b):
    """Low stud near the gangway end of a Kuha [M5: 0.03 m high]. Origin on the roof."""
    b.cyl((0, 0.004, 0), 0.040, 0.010, 'y', GREY, seg=20)
    b.cyl((0, 0.019, 0), 0.020, 0.022, 'y', GREY, seg=16, bevel=0.003)


def build_pantograph(parent, t=1.0):
    p = core.node('pantograph', parent, (0, 0, Z['panto']))
    b = Build()
    make_panto_base(b)
    b.obj('panto_base', p)
    n = 0
    for z in (Z['post_rear'], Z['post_front']):
        for sx in (-1, 1):
            n += 1
            instance(f'panto_insulator_{n}', 'roof_mesh_post', make_post, p, (sx * 0.58, roof_y(0.58), z - Z['panto']))
    A, B, L1, L2 = ARM['A'], ARM['B'], ARM['L1'], ARM['L2']
    lower = core.node('panto_lower', p, (0, A[0], A[1]))
    upper = core.node('panto_upper', lower, (0, 0, L1))
    head = core.node('panto_head', upper, (0, 0, -L2))
    rod = core.node('panto_rod', p, (-0.065, B[0], B[1]))
    for nd, name, make in ((lower, 'panto_lower_mesh', make_panto_lower), (upper, 'panto_upper_mesh', make_panto_upper),
                           (head, 'panto_head_mesh', make_panto_head), (rod, 'panto_rod_mesh', make_panto_rod)):
        b = Build()
        make(b)
        b.obj(name, nd)
    props = {
        'panto_L1': L1, 'panto_L2': L2, 'panto_crank': ARM['crank'], 'panto_crank_angle': math.radians(ARM['crank_deg']),
        'panto_rod_length': ARM['rod'], 'panto_A_y': A[0], 'panto_A_z': A[1], 'panto_B_y': B[0], 'panto_B_z': B[1],
        'panto_strip_offset': ARM['strip'], 'panto_alpha_folded': math.radians(ARM['alpha0_deg']),
        'panto_alpha_raised': math.radians(ARM['alpha1_deg']), 'panto_pose': t,
        'panto_type': 'C-PS27A',
        'panto_formula': 'al=lerp(alpha_folded,alpha_raised,t); K=A+L1*(cos al,sin al) in (z,y); T=circle(K,crank)&circle(B,rod_length), '
                         'side left of K->B; be=pi-(atan2(T-K)-crank_angle) wrapped; ga=atan2(T-B); '
                         'rotation.x: lower=-al, upper=al+be, rod=-ga, head=-be',
    }
    for k, v in props.items():
        p[k] = v
    set_pantograph(p, t)
    return p


# ---------------------------------------------------------------- entry point

def build_roof(car_root, car, panto=1.0):
    """Create node `roof` under car_root. car is an entry of formation.json `cars`."""
    kind = next(k for k in VENTS if car['id'].startswith(k))
    roof = core.node('roof', car_root)
    for i, z in enumerate(Z['aircon'], 1):
        # the grille end always faces the middle of the car, on both sides [M2][M4][M5]
        instance(f'roof_aircon_{i}', 'roof_mesh_aircon', make_aircon, roof, (0, 0, z), 0.0 if z > 0 else math.pi)
    for i, (z, x) in enumerate(VENTS[kind], 1):
        instance(f'roof_ventilator_{i}', f'roof_mesh_vent_{round(x * 100):+d}', make_vent(x), roof, (x, 0, z))
    if car.get('cab'):
        s = 1 if car['cab'] == 'front' else -1
        instance('roof_antenna', 'roof_mesh_antenna', make_antenna, roof, (0, roof_y(0) - 0.001, s * Z['antenna']))
        xw = s * 0.575                                     # right-hand side as seen from the front [K20][F9]
        instance('roof_whistle', 'roof_mesh_whistle', make_whistle, roof, (xw, roof_y(xw), s * Z['whistle']))    # upright [K20]
    if kind == 'kuha':
        instance('roof_end_stud', 'roof_mesh_stud', make_end_stud, roof, (0, roof_y(0), 9.25))
    if car.get('pantographs'):
        instance('roof_arrester', 'roof_mesh_arrester', make_arrester, roof, (0, 0, Z['arrester']))
        instance('roof_fittings', 'roof_mesh_fittings', make_kumoha_fittings, roof)
        build_pantograph(roof, panto)
    return roof
