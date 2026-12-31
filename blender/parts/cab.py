"""Driver's cab of the two end cars, a part of the interior model (<carId>_interior, node 'cab').

Everything is written in the frame of a car whose cab points to +z: x = +1 is then the driver's side in both cars.
Places come from the photographs N6 and N8 (REFERENCES.md), measured against the windscreen and the desk; what they
do not show (depth of the assistant's side, foot rest, conductor's panel) is estimated, see data/interior.json.

Parts that move are nodes of their own. Their custom property 'turn' = [axis x, y, z, first angle, last angle] is given
in the frame of the node, 'steps' = number of notches between the two (0 = stops anywhere). A part that slides has
'slide' = [x, y, z] instead, its way from where it stands to the other end.
"""
import math
import bpy, bmesh
from mathutils import Matrix, Vector
from core import node
import body
from body import rrect, front_window, FRONT, CAB_Z, CREW, CREW_Z, CREW_WIN, HALF
import interior as I
from interior import FB, Lit, V, INT, FLOOR, CEIL, XW, lining, frame, side_frame, bent, dense, printed

R = INT['cabRoom']
WX = XW - .002                                                   # side wall
ZW, ZF = 8.27, V(R['frontWallZ'])                                # partition, inner face of the front wall
PX = V(R['photo'])['scale']                                      # N6-20: pixels per metre at unit distance
# The driver's side is drawn in the frame of the photograph N6-20 with its camera at EYE. drawn() sets that drawing into
# the car: grown about the camera, which leaves the picture as it is. Size and place of the camera come from N4-08, N5-11 and M3.
EYE, CAMERA, GROW = (.957, 2.53, 8.60), V(R['photo'])['eye'], V(R['photo'])['grow']
draw = lambda v, i: (v - CAMERA[i]) / GROW + EYE[i]              # a coordinate of the car in the frame of the drawing
DESK = {k: v if k == 'slant' else v / GROW if k == 'roll' else draw(v, {'y': 1, 'bottom': 1, 'front': 2}.get(k, 0)) if k != 'x' else [draw(q, 0) for q in v] for k, v in V(R['desk']).items()}
YD, ZL, DESK_Z = DESK['y'], DESK['front'], V(R['desk'])['front']  # top and front lip of the desk; the lip in the car
DESK_BELOW = V(R['desk'])['bottom']
CONTROLLER = (2.120, 2.112)                                      # lower ends of the slot and of the cover of the master controller, in the drawing (N6-20)
R_HEAD = V(R['header'])                                          # panel above the windscreens
AX, X0, TILT = 440, 1176, math.radians(6.7)                      # optical axis of that picture (its verticals were straightened) and tilt of the camera
HZ = 240                                                         # its horizon


def on_desk(px, py):
    """Cab x and z of something that stands on the desk, from its place in N6-20."""
    h = EYE[1] - YD
    d = h / math.tan(TILT + math.atan((py - AX) / PX))
    return EYE[0] - (px - X0) / PX * (d * math.cos(TILT) + h * math.sin(TILT)), EYE[2] + d


def spin(axis, deg):
    return Matrix.Rotation(math.radians(deg), 4, axis)


def round_knob(r, h, n=14):
    """Outline of a ball (or a flattened one) for lathe(): radius r, half height h."""
    return [(r * math.sin(math.pi * i / n) if 0 < i < n else 0, -h * math.cos(math.pi * i / n)) for i in range(n + 1)]


class Cab:
    def __init__(self, sal):
        self.sal, self.car = sal, sal.car
        self.C = Matrix.Identity(4) if sal.cab > 0 else Matrix.Rotation(math.pi, 4, 'Y')
        self.T, self.G, self.L = FB(), FB(), FB()                   # small parts, glass, lamp
        self.S = Lit(self.T)
        self.quads, self.moving, self.fittings = [], [], {}
        self.base = self.C

    # ---- frames ------------------------------------------------------------------------
    def drawn(self, k=GROW):
        """Frame of the drawing after N6-20, grown k times about the camera: a part with a smaller k stands nearer to it."""
        return self.C @ Matrix.Translation(CAMERA) @ Matrix.Scale(k, 4) @ Matrix.Translation(-Vector(EYE))

    def ahead(self, z, x=0, y=0):
        """Faces the driver: local x to his right, y up, z towards him."""
        return self.base @ frame((-1, 0, 0), (0, 0, -1), (x, y, z))

    def flat(self, x, z, y=YD):
        """Lies on the desk: local x to the driver's right, y away from him, z up."""
        return self.base @ Matrix(((-1, 0, 0, x), (0, 0, 1, y), (0, 1, 0, z), (0, 0, 0, 1)))

    def side(self, s, z=0.0, n=None):
        """Side wall; s = 1 driver's side. Local x runs along s * z."""
        return self.base @ side_frame(s, z)

    def at(self, M):
        return self.S.at(M), self.T.at(M), self.G.at(M)

    def quad(self, M, x, y, w, h, z, name, mode=False):
        self.quads.append((M, x - w / 2, x + w / 2, y - h / 2, y + h / 2, z, 'cab:' + name, mode))

    def move(self, name, M, turn, steps=0, **extra):
        """A part with a node of its own at M. Returns its builder, which works in the frame of the node, and its list of prints."""
        b, g, q = FB(), FB(), []
        self.moving.append((name, M, turn, steps, b, g, q, extra))
        return b, g, q

    def attach(self, name, side=''):
        """Builder for small parts on one of the moving parts that has a light map. '_front' = on the side of the saloon, lit by its lamps."""
        return self.fittings.setdefault((name, side), FB())

    def label(self, M, x, y, w, name, z=.0016, ratio=None):
        """Name plate, w wide, a millimetre thick."""
        at = I.pictures('cab')['items'][name]
        h = w * at[3] / at[2]
        self.T.at(M).box((x, y, z / 2), (w + .001, h + .001, z), 'im_alu', .0003, 1)
        self.quad(M, x, y, w, h, z + .0003, name)

    # ---- room ----------------------------------------------------------------------------
    def shell(self):
        S, T, G = self.at(self.C)
        c0, c1 = CREW_Z - .315, CREW_Z + .315
        top = 2.985
        skin = lambda y: min(WX, lining(y) - .002)
        # floor
        bm = bmesh.new()
        n = [bm.verts.new(p) for p in ((-1.40, FLOOR, ZW - .05), (-1.40, FLOOR, ZF), (1.40, FLOOR, ZF), (1.40, FLOOR, ZW - .05))]
        bm.faces.new(n)
        S.add(bm, 'im_cab_floor')
        for s in (1, -1):
            F = self.side(s)
            S, T, G = self.at(F)
            for a, b in ((ZW, c0), (c1, ZF + .01)):
                a, b = sorted((s * a, s * b))
                S.curved(a, b, FLOOR, 1.9, skin, 'im_cab_wall', 8)
                S.sheet([(a, 1.9), (b, 1.9), (b, CEIL), (a, CEIL)], -skin(2), 'im_cab_wall')
                T.box(((a + b) / 2, FLOOR + .05, -skin(FLOOR) + .004), (b - a, .10, .006), 'im_steel', .001)
            a, b = sorted((s * c0, s * c1))
            S.sheet([(a, top), (b, top), (b, CEIL), (a, CEIL)], -skin(2), 'im_cab_wall')
            for u, q in ((a, 1), (b, -1)):                        # reveal beside the crew door, steel post, black buffer
                T.curved(*sorted((u - q * .004, u + q * .044)), FLOOR, top + .02, lambda y: body.width(y) - .1145, 'im_steel', 12, .040)
                T.curved(*sorted((u + q * .043, u + q * .088)), FLOOR, top, lambda y: body.width(y) - .1132, 'im_steel_dark', 12, .03)
                T.screws([(u + q * .026, y) for y in (1.5, 1.9, 2.3, 2.7)], -(body.width(2.5) - .1155), .004)
            T.box(((a + b) / 2, top + .006, -skin(2) + .012), (b - a + .05, .050, .040), 'im_steel', .004)
            T.box(((a + b) / 2, FLOOR + .008, -skin(FLOOR) - .005), (b - a, .016, .075), 'im_steel', .003)
        # ceiling and cove, with a lamp, an air outlet over each seat and the box of the front sign ahead
        S, T, G = self.at(self.C)
        arc = [(WX - .20 + .20 * math.cos(t), CEIL - .20 + .20 * math.sin(t)) for t in (math.pi / 2 * i / 8 for i in range(9))]
        P = [(-arc[-1][0], CEIL), (arc[-1][0], CEIL)]
        bm = bmesh.new()
        A, B = ([bm.verts.new((x, y - .004, z)) for x, y in [(-x, y) for x, y in arc] + arc[::-1]] for z in (ZW, ZF + .01))
        for i in range(len(A) - 1):
            bm.faces.new((A[i], A[i + 1], B[i + 1], B[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if sum(f.normal.y for f in bm.faces) > 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        S.add(bm, 'im_cab_ceiling')
        T.box((.0, CEIL - .022, 8.72), (.62, .036, .13), 'im_frame', .008)
        self.L.at(self.C).box((.0, CEIL - .042, 8.72), (.56, .008, .095), 'im_cab_tube', .003)
        for s in (1, -1):
            c = (s * .86, CEIL - .010, 8.78)
            T.lathe([(.090, .006), (.088, -.004), (.074, -.010), (.066, -.002)], c, 'y', 'im_frame', 32)
            T.cyl((c[0], c[1] + .003, c[2]), .068, .004, 'y', 'im_dark', 32)
            for r in (.018, .036, .054):
                T.lathe([(r - .004, .002), (r, -.008), (r + .004, .002)], c, 'y', 'im_frame', 28)
        # panel with lids over the windscreens; the sign and its lamp are behind the middle one
        yb, d = R_HEAD['bottom'], R_HEAD['depth']
        H = self.ahead(ZF - d)
        S, T, G = self.at(H)
        S.sheet([(-1.395, yb), (1.395, yb), (1.395, CEIL), (-1.395, CEIL)], 0, 'im_cab_wall', depth=d + .02)
        for x0, x1 in ((-1.28, -.50), (-.46, .46), (.50, 1.28)):
            S.box(((x0 + x1) / 2, (yb + CEIL) / 2 - .02, .003), (x1 - x0, CEIL - yb - .10, .006), 'im_lid', .002)
            S.rect_line(x0 - .002, yb + .028, x1 + .002, CEIL - .068, .0008, .004)
            T.screws([(x, y) for x in (x0 + .03, x1 - .03) for y in (yb + .055, CEIL - .095)], .007, .005)
            T.cyl(((x0 + x1) / 2, yb + .06, .008), .012, .008, 'z', 'im_steel', 14, bevel=.002)

    def front_wall(self):
        F = self.ahead(ZF)
        S, T, G = self.at(F)
        yb = R_HEAD['bottom']
        holes = []
        for s in (1, -1):                                        # windscreens, up to the panel above them
            P = [(-x, y) for x, y in front_window(s, -.0275)]
            if s > 0:                                            # the post beside the front door covers a strip of the driver's windscreen (N6-20)
                P = [(min(x, -.55), y) for x, y in P]
            holes.append([(x, min(y, yb + .01)) for x, y in P])
        g, (g0, g1) = .358, (1.182, 3.048)
        gate = rrect(0, (g0 + g1) / 2, 2 * g, g1 - g0, .085)
        gate = [(x, min(y, yb + .01)) for x, y in gate]
        k = lining(1.5) - .002
        S.sheet([(-lining(FLOOR), FLOOR), (lining(FLOOR), FLOOR), (k, 1.6), (WX, 1.95), (WX, yb + .02), (-(WX), yb + .02), (-(WX), 1.95), (-k, 1.6)], 0, 'im_cab_wall', [gate, *holes])
        # way to the front door: steel all round, rubber at its edge
        zi = CAB_Z - .020
        for q in (1, -1):
            S.sheet_x(q * g, -(zi - ZF), .002, g0, g1, -q, 'im_steel')
        S.box((0, g0 + .001, -(zi - ZF) / 2), (2 * g, .006, zi - ZF), 'im_plate')
        S.box((0, g1 - .001, -(zi - ZF) / 2), (2 * g, .004, zi - ZF), 'im_steel')
        T.loft((0, (g0 + g1) / 2, 2 * g, g1 - g0, .085), [(.016, .001), (.014, .009), (.002, .010), (-.004, .002), (-.004, -.02)], 'im_rubber')
        zs = ZF - CAB_Z + .0205                                   # strip that the door shuts against
        T.loft((0, 2.115, .716, 1.866, .085), [(.002, zs), (-.020, zs + .0004)], 'im_rubber')
        for q in (1, -1):                                        # sills of the windscreens
            x0, x1 = (.50, 1.36)
            y = 2.40 if q > 0 else 1.965
            T.box((-q * (x0 + x1) / 2, y, .004), (x1 - x0, .020, .020), 'im_cab_dark', .004)

    # ---- driver's side ---------------------------------------------------------------------
    def desk(self):
        S, T, G = self.at(self.base)
        x0, x1 = DESK['x']                                        # right and left end
        xm, r0, r1, yb = DESK['rollTo'], DESK['roll'], .010, DESK['bottom']
        k = .055

        def profile(x, r):
            t = min(x1 - x, k)
            z = ZL + k - math.sqrt(max(k * k - (k - t) ** 2, 0)) if t < k else ZL
            low = yb if x > .80 else yb - .024
            P = [(ZF + .01, YD), (9.50, YD), (9.42, YD)]
            P += [(z + r - r * math.sin(a), YD - r + r * math.cos(a)) for a in (math.pi / 2 * i / 8 for i in range(9))]
            P += [(z + .010 - .010 * math.cos(a), low + .010 - .010 * math.sin(a)) for a in (math.pi / 2 * i / 3 for i in range(4))]
            return P + [(9.47, low), (ZF + .01, low)]
        q = V(R['desk'])['slant']                                 # plan of the right end: x at the front edge, x and z where it meets the front wall
        qa, (qb, qz) = draw(q[0], 0), (draw(q[1], 0), draw(q[2], 2))
        st = [(x0, r1), (.798, r1), (.802, r1), (xm, r1), (xm + .0002, r0)] + [(x, r0) for x in (1.16, x1 - k)] + [(x1 - k * (1 - math.sin(math.pi / 2 * i / 6)), r0) for i in range(1, 7)]
        bm = bmesh.new()
        rings = [[bm.verts.new((x, y, z)) for z, y in profile(x, r)] for x, r in st]
        n = len(rings[0])
        for A, B in zip(rings, rings[1:]):
            for i in range(n):
                bm.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]))
        bm.faces.new(rings[0]); bm.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        o = body._obj(bm, '_desk')
        ax, _ = on_desk(1335, 1170)
        px = on_desk(1143, 1165)[0]
        notch = body.prism_bm([(ax - .036, YD - .027), (ax + .036, YD - .027), (ax + .028, YD + .02), (ax - .028, YD + .02)], 'z', ZL - .05, ZL + .046)
        well = body.prism_bm(rrect(px, YD - .033, .048, .049, .004), 'z', ZL - .05, ZL + .018)
        end = [(qa, ZL - .02), (qa - .30, ZL - .02), (qa - .30, qz + .05), (qb, qz + .05), (qb, qz)]
        slant = body.prism_bm([(x, -z) for x, z in end], 'z', yb - .10, YD + .10)      # drawn flat, then turned so that its height runs along y
        slant.transform(Matrix.Rotation(-math.pi / 2, 4, 'X'))
        bmesh.ops.recalc_face_normals(slant, faces=slant.faces)
        kx, c0 = on_desk(757, 1100)[0], ZL + r1                   # slot of the master controller
        slot = body.prism_bm([(kx - .0108, CONTROLLER[0]), (kx + .0108, CONTROLLER[0]), (kx + .0108, YD + .02), (kx - .0108, YD + .02)], 'z', ZL - .05, c0 + .021)
        body.cut(o, [notch, well, slant, slot])
        bm = bmesh.new()
        bm.from_mesh(o.data)
        S.add(bm, 'im_console')
        d = o.data
        bpy.data.objects.remove(o); bpy.data.meshes.remove(d)
        # joints between the covers and their large screws
        for x, z1 in ((.832, 9.50), (.767, 9.50), (.677, 9.40)):
            T.box((x, YD + .0002, (ZL + z1) / 2 + .006), (.0016, .001, z1 - ZL - .012), 'im_dark')
            T.box((x, (YD + yb) / 2 - .008, ZL - .0002), (.0016, YD - yb - .004, .001), 'im_dark')
        T.box((.722, 2.111, ZL - .0002), (.090, .0016, .001), 'im_dark')
        F = self.ahead(ZL)
        T.at(F)
        for x, y in ((-1.235, yb + .026), (-.858, yb + .017), (-.825, yb + .017)):
            T.cyl((x, y, .001), .0075, .004, 'z', 'im_steel_dark', 14, bevel=.001); T.box((x, y, .0032), (.012, .002, .001), 'im_dark')
        T.screws([(-.662, 2.114), (-.782, 2.114)], .001, .004, 'im_steel_dark')
        # red button that lowers the pantographs, white button of the ATS
        self.label(self.flat(on_desk(1140, 1143)[0], ZL + .021), 0, 0, .038, 'pl_panta_down')
        T.at(F).cyl((-px, YD - .0265, -.010), .0155, .018, 'z', 'im_black', 24, bevel=.002)
        T.cyl((-px, YD - .0265, .001), .0125, .010, 'z', 'im_red', 24, bevel=.002)
        self.quad(F, -px, YD - .0265, .013, .013, .0064, 'bt_down')
        N = self.base @ Matrix.Translation((ax, YD - .027, ZL + .022))
        T.at(N).cyl((0, .010, 0), .0135, .020, 'y', 'im_holder', 24, bevel=.003)
        T.cyl((0, .002, 0), .016, .004, 'y', 'im_black', 24)
        self.label(self.flat(*on_desk(1333, 1087)), 0, 0, .034, 'pl_ats')
        # small things on the top
        x, z = on_desk(985, 925)
        T.at(self.base).cyl((x, YD + .010, z), .0135, .020, 'y', 'im_chrome', 24)
        T.cyl((x, YD + .024, z), .0215, .012, 'y', 'im_yellow', 28, bevel=.004)
        self.label(self.flat(*on_desk(978, 968)), 0, 0, .034, 'pl_eb')
        x, z = on_desk(1105, 972)
        T.at(self.base).lathe([(.0205, .0005), (.0195, .003), (.0165, .003), (.0155, .0008)], (x, YD, z), 'y', 'im_black', 28)
        T.cyl((x, YD + .006, z), .0115, .012, 'y', 'im_holder', 22, bevel=.003)
        self.label(self.flat(*on_desk(1108, 927)), 0, 0, .034, 'pl_reset')
        x, z = on_desk(830, 955)                                  # key switch
        T.at(self.base).lathe([(.0185, .0), (.0175, .004), (.012, .005), (.010, .002), (0, .002)], (x, YD, z), 'y', 'im_chrome', 28)
        T.cyl((x, YD + .004, z), .0065, .006, 'y', 'im_steel', 18); T.box((x, YD + .0075, z), (.0018, .001, .009), 'im_dark')
        a, z = on_desk(1165, 970); b, _ = on_desk(1400, 970)       # bank of four switches
        M = self.flat((a + b) / 2, z)
        w = a - b
        T.at(M).box((0, 0, .001), (w, .034, .003), 'im_black', .001)
        for i in range(4):
            u = w * (-.375 + .25 * i)
            T.at(M).box((u, 0, .002), (w * .20, .030, .0015), 'im_dark')
            up = i > 1
            T.box((u, .009 if up else -.006, .009), (.0075, .013, .016), 'im_switch' if up else 'im_black', .0015, 2, Matrix.Rotation(-.35 if up else .35, 3, 'X'))
        self.label(M, 0, .0245, w * 1.04, 'pl_switch_top'); self.label(M, 0, -.0250, w * 1.10, 'pl_switch_low')

    def panel(self):
        """Instruments under their hood."""
        lean = V(R['panel'])['lean']
        P = self.ahead(9.53, EYE[0], YD) @ spin('X', -lean)
        k = PX / (9.53 - EYE[2])
        u, v = lambda px: (px - X0) / k, lambda py: (882 - py) / k
        S, T, G = self.at(P)
        h = v(430)
        W0, W1 = u(590), u(1885)

        def arch(a, b, top, r, n=6):
            """From the foot on the left over the top to the foot on the right."""
            L = [(a, 0)] + [(a + r - r * math.cos(t), top - r + r * math.sin(t)) for t in (math.pi / 2 * i / n for i in range(n + 1))]
            return L + [(b + a - x, y) for x, y in L[::-1]]
        O, N = arch(W0, W1, h, .036), arch(W0 + .017, W1 - .017, h - .026, .026)
        rim = lambda y: .010 + .050 * max(y, 0) / h
        bm = bmesh.new()
        rows = [[(x, y, -.10) for x, y in O], [(x, y, rim(y) - .004) for x, y in O], [(x * .997 + (W0 + W1) / 2 * .003, y * .994, rim(y)) for x, y in O],
                [(x, y, rim(y)) for x, y in N], [(x, y, 0) for x, y in N]]
        vs = [[bm.verts.new(p) for p in r] for r in rows]
        for A, B in zip(vs, vs[1:]):
            for i in range(len(A) - 1):
                bm.faces.new((A[i], B[i], B[i + 1], A[i + 1]))
        S.add(bm, 'im_console')
        S.sheet(N, 0, 'im_panel')
        S.box(((W0 + W1) / 2, .001, .003), (W1 - W0, .004, .008), 'im_console', .001)
        T.at(P).screws([(u(x), v(y)) for x, y in ((668, 590), (655, 797), (1812, 590), (1818, 803))], .002, .0055)

        # door display on the left
        def cover(x0, x1, y0, y1, n, screws=True):
            S.at(P).box((u((x0 + x1) / 2), v((y0 + y1) / 2), n / 2), ((x1 - x0) / k, (y1 - y0) / k, n), 'im_panel', .0025)
            if screws:
                T.at(P).screws([(u(x), v(y)) for x in (x0 + 16, x1 - 16) for y in (y0 + 18, y1 - 18)], n + .001, .0038)
        cover(675, 990, 505, 872, .006, False); cover(697, 966, 537, 862, .013)
        m = (u(829), v(700), 172 / k, 278 / k)
        T.at(P).loft((*m, .006), [(.0025, .013), (.0015, .0145), (0, .0145), (0, .0138)], 'im_black')
        self.quad(P, *m, .0138, 'monitor', 'lit')
        cell = lambda name, x, y, w, hh: (P, m[0] + (x - 50) / 100 * m[2], m[1] + (82 - y) / 164 * m[3], w / 100 * m[2], hh / 164 * m[3], name)
        for i in range(4):                                       # box of each car, shown while its doors are open; number 1 is the lowest that is used
            self.lit(f'cab_monitor_{i + 1}', *cell(f'monitor_{i + 1}', 25.4, 21 + 13.4 * (7 - i) + .1, 30, 13), .0142)
        self.lit('cab_monitor_open', *cell('monitor_open', 82.5, 27, 25, 30), .0142)
        # strip of warnings
        cx, cy, w, hh = u(1272), v(518), 555 / k, 90 / k             # its front stands nearer to the eye, so it is set higher than it looks
        S.at(P).loft((cx, cy, w, hh, .002), [(0, 0), (0, .034), (-.004, .034), (-.0045, .012)], 'im_panel')
        S.sheet(rrect(cx, cy, w - .009, hh - .009, .002, 2), .012, 'im_black')
        self.quads.append((P, cx - w * .455, cx + w * .455, cy - .009, cy + .011, .0125, 'cab:warnings', 'lit'))
        T.at(P).screws([(cx + q * (w / 2 - .012), cy) for q in (1, -1)], .013, .004)
        # dials
        self.dial(P, u(1097), v(693), 196 / k, 'dial_speed', [('gauge_speed', 203, -23, 'im_ink', .040, 0)], cross=True)
        self.dial(P, u(1440), v(693), 196 / k, 'dial_pressure', [('gauge_pressure_main', 226, -49, 'im_needle_red', .041, .80), ('gauge_pressure_brake', 226, -49, 'im_ink', .036, .30)])
        # pilot lamp for shut doors under its hood, and the holder of the driver's watch below
        S.at(P).box((u(1269), v(724), .004), (132 / k, 288 / k, .008), 'im_panel', .003)
        x, y = u(1268), v(645)
        T.at(P).lathe([(.021, .008), (.020, .012), (.014, .012), (.013, .009)], (x, y, 0), 'z', 'im_black', 28)
        b = FB()
        for i in range(11):                                       # half a tube over the lamp
            a0, a1 = (math.pi * (i + d) / 11 for d in (0, 1))
            q = [(x + r * math.cos(a), y + .004 + r * math.sin(a), n) for a, r, n in ((a0, .020, .008), (a1, .020, .008), (a1, .020, .032 - .010 * abs(math.cos(a1))), (a0, .020, .032 - .010 * abs(math.cos(a0))))]
            for r in (q, q[::-1]):
                bm = bmesh.new(); bm.faces.new([bm.verts.new(p) for p in r]); T.at(P).add(bm, 'im_black')
        b, g, q = self.move('lamp_doors_closed', P @ Matrix.Translation((x, y, .010)), None)
        b.lathe([(.0125, 0), (.0115, .004), (.006, .007), (0, .0075)], (0, 0, 0), 'z', 'im_lamp_amber', 24)
        T.at(P).cyl((u(1240), v(588), .013), .0065, .012, 'z', 'im_black', 16, bevel=.003)
        T.box((x, v(705), .011), (.040, .010, .006), 'im_steel_dark', .002)
        T.lathe([(.031, .008), (.030, .013), (.0265, .013), (.0255, .010), (.0245, .0085), (0, .0085)], (u(1267), v(792), 0), 'z', 'im_brass', 36)
        T.cyl((u(1293), v(855), .010), .0065, .005, 'z', 'im_steel_dark', 14, bevel=.001)
        # brake steps
        cover(1550, 1800, 505, 845, .010)
        m = (u(1671), v(680), 162 / k, 162 / k)
        T.at(P).loft((*m, .005), [(.0025, .010), (.0015, .0115), (0, .0115), (0, .0108)], 'im_black')
        self.quads.append((P, m[0] - m[2] / 2, m[0] + m[2] / 2, m[1] - m[3] / 2, m[1] + m[3] / 2, .0108, 'cab:brake_steps', 'lit'))
        self.label(P, u(1099), v(580), .042, 'pl_confirm', .0030)  # as in N6-20, which is younger than N8
        self.label(P, u(1662), v(862), .084, 'pl_stop', .0030)

    def lit(self, name, P, x, y, w, h, pic, z):
        _, _, q = self.move(name, P @ Matrix.Translation((x, y, z)), None)
        q.append((Matrix.Identity(4), -w / 2, w / 2, -h / 2, h / 2, 0, 'cab:' + pic, 'lit'))

    def dial(self, P, x, y, size, face, needles, cross=False, depth=.020):
        T, G = self.T.at(P), self.G.at(P)
        r = size * .455
        T.box((x, y, depth / 2), (size, size, depth), 'im_black', .005, 3)
        T.lathe([(r + .002, depth - .001), (r + .001, depth + .007), (r - .002, depth + .008), (r - .004, depth + .001)], (x, y, 0), 'z', 'im_black', 48)
        T.screws([(x + a * size * .42, y + b * size * .42) for a in (1, -1) for b in (1, -1)], depth + .001, .0036)
        self.quad(P, x, y, 2 * r / .99, 2 * r / .99, depth + .0006, face, 'dial')
        for i, (name, a0, a1, m, length, start) in enumerate(needles):
            M = P @ Matrix.Translation((x, y, depth + .0022 + .0012 * i))
            b, _, _ = self.move(name, M, (0, 0, 1, a0, a1), start=start)
            b.prism([(-.012, -.0016), (.012, -.0018), (length * r / .045, -.0004), (length * r / .045, .0004), (.012, .0018), (-.012, .0016)], 'z', 0, .0007, m)
            b.cyl((0, 0, .0006), .0052, .0018, 'z', m, 18)
        if cross:                                                # the maker's bright cross over the hub
            for a in (0, 90):
                T.box((x, y, depth + .0052), (.024, .0085, .0010) if a else (.0085, .024, .0010), 'im_white', .0004, 1)
        else:
            T.cyl((x, y, depth + .0054), .0038, .0012, 'z', 'im_alu', 16)
        bm = bmesh.new()
        G.at(P).sheet([(x + (r - .003) * math.cos(t), y + (r - .003) * math.sin(t)) for t in (2 * math.pi * i / 32 for i in range(32))], depth + .0072, 'im_glass')

    def handles(self):
        T = self.T
        # reverser
        x, z = on_desk(575, 1020)
        M = self.flat(x, z)
        S, T, G = self.at(M)
        T.box((0, 0, .001), (.054, .092, .003), 'im_steel', .001)
        T.box((-.010, 0, .0028), (.011, .062, .001), 'im_dark')
        T.screws([(a * .0225, b * .040) for a in (1, -1) for b in (1, -1)], .003, .003)
        self.quad(M, .013, .000, .015, .058, .0028, 'pl_reverser')
        b, _, _ = self.move('reverser', M @ Matrix.Translation((-.010, 0, -.020)), (1, 0, 0, 32, -32), 2, start=.5)
        b.box((0, 0, .032), (.024, .034, .024), 'im_steel', .005)
        b.rod((0, 0, .036), (-.004, .004, .084), .0052, 'im_chrome', 14)
        b.lathe(round_knob(.0212, .0213), (-.005, .005, .098), 'z', 'im_knob', 36)

        # master controller: one steel cover that follows the round edge of the desk, a bright drum in its slot (N6-20)
        x, _ = on_desk(757, 1100)
        r, c = DESK['roll'], (ZL + DESK['roll'], YD - DESK['roll'])    # axis of the drum
        n0 = .0045
        reach = lambda y, o=0: math.acos(max(-1, min(1, (y - c[1]) / (r + o))))      # angle from the top at which the roll has come down to y
        w, g, (top, slot_top), (slot_low, low) = V(R['controller'])['width'] / 2 / GROW, .0108, (.036, .021), CONTROLLER

        def band(xa, xb, ends, o1, m, o0=0):
            """Part of the cover between two places: z behind the axis on the flat top, or an angle on the roll."""
            (k0, v0), (k1, v1) = ends
            line = lambda o: ([(c[0] + v0, c[1] + r + o)] if k0 == 'z' else []) + ([(c[0] + v1, c[1] + r + o)] if k1 == 'z' else [
                (c[0] - (r + o) * math.sin(a), c[1] + (r + o) * math.cos(a)) for a in ((0 if k0 == 'z' else v0) + (v1 - (0 if k0 == 'z' else v0)) * i / 14 for i in range(15))])
            bm = bmesh.new()
            q = [[bm.verts.new((xx, y, zz)) for zz, y in line(o)] for xx, o in ((xa, o0), (xa, o1), (xb, o1), (xb, o0))]
            for A, B in zip(q, q[1:]):
                for i in range(len(A) - 1):
                    bm.faces.new((A[i], A[i + 1], B[i + 1], B[i]))
            for i in (0, -1):
                bm.faces.new([A[i] for A in q])
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            self.T.at(self.base).add(bm, m)
        foot = ('a', reach(low, n0))
        band(x - w, x - g, (('z', top), foot), n0, 'im_steel'); band(x + g, x + w, (('z', top), foot), n0, 'im_steel')
        band(x - g, x + g, (('z', top), ('z', slot_top)), n0, 'im_steel'); band(x - g, x + g, (('a', reach(slot_low, n0)), foot), n0, 'im_steel')
        T.at(self.base)
        for q in (1, -1):
            T.cyl((x + q * (w - .008), c[1] + r + n0, c[0] + top - .006), .0036, .003, 'y', 'im_chrome', 10)
            for a in (.72, reach(low + .008, n0)):
                d = Vector((0, math.cos(a), -math.sin(a)))
                T.cyl((x + q * (w - .008), c[1] + (r + n0) * d.y, c[0] + (r + n0) * d.z), .0036, .003, d, 'im_chrome', 10)
        for a in (.62, .80):                                      # two raised marks on the left
            T.tube([(x + w - .012, c[1] + (r + .006) * math.cos(a), c[0] - (r + .006) * math.sin(a)), (x + w - .026, c[1] + (r + .006) * math.cos(a), c[0] - (r + .006) * math.sin(a))], .0032, 'im_steel', 8)
        self.quad(self.flat(x - .030, c[0] + .012, YD + n0 + .0004), 0, 0, .014, .007, .0003, 'pl_notch')
        rd = r - .0008                                            # polished drum in the slot; even all round, so it need not turn
        for i in range(14):
            a0, a1 = (math.radians(-17 + 104 * (i + d) / 14) for d in (0, 1))
            bm = bmesh.new()
            f = bm.faces.new([bm.verts.new((x + xx, c[1] + rd * math.cos(a), c[0] - rd * math.sin(a))) for xx, a in ((.0104, a0), (.0104, a1), (-.0104, a1), (-.0104, a0))])
            f.normal_update()
            if f.normal.dot(Vector((0, math.cos(a0), -math.sin(a0)))) < 0:
                f.normal_flip()
            T.add(bm, 'im_chrome')
        b, _, _ = self.move('master_controller', self.base @ Matrix.Translation((x, c[1], c[0])), (1, 0, 0, 0, -75), 5)
        b.tube(bent([(0, r - .002, -.004), (-.002, r + .030, -.006), (-.006, r + .074, .012)], .03), .0090, 'im_chrome', 16)
        b.cyl((-.006, r + .068, .010), .0105, .008, Vector((-.004, .05, .02)), 'im_chrome', 18)
        b.lathe(round_knob(.0255, .0168), (-.0075, r + .086, .017), 'y', 'im_knob', 40)

        # brake valve
        x, z = on_desk(1775, 1050)
        self.at(self.base)
        S = self.S.at(self.base)
        y0 = YD
        T.at(self.base).lathe([(.0370, 0), (.0370, .012), (.0358, .014), (.031, .014)], (x, y0, z), 'y', 'im_brakegrey', 40)
        T.lathe([(.0352, .014), (.0288, .026), (.023, .026)], (x, y0, z), 'y', 'im_steel', 40)
        self.quads.append((self.base @ Matrix.Translation((x, y0 + .0142, z)), .0356, .0292, math.radians(370), math.radians(170), .0118, 'cab:brake_scale', 'cone'))
        T.box((x + .043, y0 + .007, z - .002), (.013, .022, .022), 'im_black', .003)
        T.box((x - .040, y0 + .006, z - .020), (.014, .018, .016), 'im_black', .003)
        b, _, _ = self.move('brake_valve', self.base @ Matrix.Translation((x, y0 + .026, z)), (0, 1, 0, 8, -78), 9)
        b.lathe([(.0268, 0), (.0260, .006), (.0215, .009), (.0205, .024), (.0190, .029), (.013, .032), (0, .0325)], (0, 0, 0), 'y', 'im_cast', 32)
        d = Vector((-1, 0, .10)).normalized()
        b.box((-.047, .0200, .0045), (.072, .020, .027), 'im_cast', .007, 3, Matrix.Rotation(.10, 3, 'Y'))
        b.box((-.044, .008, .004), (.034, .024, .018), 'im_cast', .005, 3)
        q = [Vector((-.081, .0205, .0080)) + d * t for t in (0, .012, .05, .102, .132, .140)]
        for (p0, r0_), (p1, r1_) in zip(zip(q, (.0110, .0130, .0138, .0160, .0155, .007)), zip(q[1:], (.0130, .0138, .0160, .0155, .007, .0))):
            b.cyl((p0 + p1) / 2, r0_, (p1 - p0).length, p1 - p0, 'im_knob', 20, r2=r1_)
        # tube for the flags beside the desk

    def upright(self, M, w, h, d, m='im_box', bevel=.006):
        self.S.at(M).box((0, 0, -d / 2), (w, h, d), m, bevel, 3)

    def cord(self, a, b, c, d, turns, r=.008, wire=.0022):
        """Coiled cord along a Bezier curve."""
        a, b, c, d = (Vector(p) for p in (a, b, c, d))
        f = lambda t: a * (1 - t) ** 3 + b * 3 * t * (1 - t) ** 2 + c * 3 * t * t * (1 - t) + d * t ** 3
        n = turns * 8
        P = []
        for i in range(n + 1):
            t = i / n
            q = (f(min(t + .01, 1)) - f(max(t - .01, 0))).normalized()
            s = q.cross(Vector((.3, .1, 1))).normalized()
            k = 2 * math.pi * turns * t
            P.append(f(t) + (s * math.cos(k) + q.cross(s) * math.sin(k)) * r * min(1, 12 * t, 12 * (1 - t)))
        self.T.at(self.base).tube(P, wire, 'im_cord', 6)

    def around_desk(self):
        T = self.T
        # panel with three buttons on the side wall, between the crew door and the desk
        self.base = self.drawn(.9126)                             # it stands on the post of the door
        w0 = 1.4085                                               # side wall in the frame of the drawing
        F = self.side(1)
        S, T, G = self.at(F)
        u, (y0, y1) = 9.392, (2.196, 2.458)
        n = -w0 + .034
        S.box((u, (y0 + y1) / 2, -w0 + .017), (.121, y1 - y0, .036), 'im_cab_cream', .010, 3)
        yy = lambda t: y1 - (y1 - y0) * t
        T.screws([(u + a * .047, yy(t)) for a, t in ((1, .17), (-1, .19), (1, .75), (-1, .83))], n + .002, .0045)
        M = F @ Matrix.Translation((0, 0, n + .001))
        for t, pic in ((.055, 'pl_panta_up'), (.315, 'pl_hold'), (.585, 'pl_call')):
            self.label(M, u, yy(t), .031, pic)
        T.at(F)
        T.lathe([(.022, 0), (.020, .003), (.0135, -.001)], (u, yy(.19), n), 'z', 'im_cab_cream', 28)
        T.cyl((u, yy(.19), n + .004), .0125, .010, 'z', 'im_cab_cream', 24, bevel=.003); self.quad(F, u, yy(.19), .013, .013, n + .0094, 'bt_up')
        T.lathe([(.0165, 0), (.0165, .009), (.0135, .012), (.0125, .010)], (u, yy(.445), n), 'z', 'im_chrome', 28)
        T.cyl((u, yy(.445), n + .005), .0125, .010, 'z', 'im_holder', 24)
        T.lathe([(.020, 0), (.018, .004), (.013, .002)], (u, yy(.735), n), 'z', 'im_cab_cream', 28)
        T.cyl((u, yy(.735), n + .005), .0135, .010, 'z', 'im_green', 24, bevel=.002); T.cyl((u, yy(.735), n + .013), .0095, .010, 'z', 'im_green', 24, bevel=.003)
        # handset of the train radio above it, with keys on its face
        S.box((9.372, 2.660, -w0 + .004), (.135, .270, .012), 'im_cab_cream', .003)
        M = F @ Matrix.Translation((9.306, 2.618, -w0 + .028)) @ spin('Y', 15)
        S, T, G = self.at(M)
        S.box((-.012, .010, .019), (.080, .190, .088), 'im_box', .006)
        H = M @ Matrix.Translation((.004, .000, .080)) @ spin('Y', -20) @ spin('Z', -5)        # its keys look across the cab (N6-20)
        T.at(H)
        T.box((0, 0, 0), (.054, .235, .030), 'im_box', .008, 4); T.box((0, .088, -.004), (.058, .052, .040), 'im_box', .012, 4); T.box((0, -.092, -.006), (.054, .046, .038), 'im_box', .008, 4)
        self.quad(H, .002, -.008, .042, .0672, .0156, 'keypad')
        for i in range(6):
            for j in range(5):
                T.cyl((-.010 + .004 * i, -.082 + .0042 * j, .0152), .0013, .001, 'z', 'im_dark', 6)
        self.quad(H, 0, -.099, .012, .010, .0156, 'jr_mark')
        p = lambda q: self.base.inverted() @ (H @ Vector(q))
        self.cord(p((0, -.118, 0)), p((.004, -.24, .03)), p((-.045, -.20, .05)), p((-.048, .07, -.016)), 30, .0085, .0026)
        # telephone between the side wall and the windscreen
        self.base = self.drawn(.962)
        M = self.ahead(9.515, 1.290, 2.355) @ spin('Y', 16)
        S, T, G = self.at(M)
        S.box((0, 0, -.02), (.118, .290, .040), 'im_console', .004)
        T.screws([(a * .050, b * .133) for a in (1, -1) for b in (1, -1)], .001, .0045)
        H = M @ Matrix.Translation((-.014, .040, .036)) @ spin('Z', -4)
        T.at(H)
        T.box((0, 0, .010), (.040, .200, .022), 'im_box', .009, 4)
        for y, l in ((.082, .050), (-.082, .046)):
            T.box((0, y, -.002), (.050, l, .036), 'im_box', .012, 4)
        T.at(M).box((.030, -.050, .012), (.014, .030, .026), 'im_steel_dark', .003); T.box((.028, .105, .014), (.020, .026, .030), 'im_steel_dark', .004)
        p = lambda q: self.base.inverted() @ (M @ Vector(q))
        self.cord(p((-.006, -.068, .034)), p((.010, -.20, .055)), p((-.075, -.235, .05)), p((-.047, -.108, .006)), 24, .0085, .0024)
        T.at(M).lathe([(.012, 0), (.011, .010), (.006, .014), (0, .014)], (-.047, -.108, 0), 'z', 'im_brass', 18)
        # conduit in the corner, joined to a fitting on top of the plate (N6-20)
        T.at(M).tube(bent([(-.078, -.300, .010), (-.080, .060, .014), (-.076, .100, .014), (-.040, .148, .010), (-.018, .158, .006)], .03), .0050, 'im_cab_wall', 10)
        T.box((-.082, .094, .012), (.014, .020, .012), 'im_black', .002)
        T.cyl((-.024, .1575, .004), .0085, .016, 'x', 'im_cab_wall', 12)
        T.box((.004, .159, .000), (.044, .026, .024), 'im_cab_wall', .004); T.box((.030, .158, -.002), (.030, .022, .020), 'im_cab_wall', .005)

        self.base = self.drawn(.877)
        # voltmeter and the small case below it in front of the outer edge of the windscreen
        M = self.ahead(9.44, 1.292, 2.780)
        self.upright(M @ Matrix.Translation((0, .042, 0)), .102, .350, .140, 'im_cab_cream', .006)
        self.dial(M, -.012, -.050, .098, 'dial_volt', [('gauge_voltage', 210, -45, 'im_ink', .036, .667)])
        K = M @ Matrix.Translation((-.006, -.176, .046))
        S, T, G = self.at(K)
        S.box((-.0015, 0, -.092), (.089, .095, .186), 'im_cab_cream', .008, 3)
        for a in (-.014, .008):
            T.box((a, .010, .0008), (.011, .031, .002), 'im_dark', .001)
        T.screws([(.034, .012)], .001, .003)

        self.base = self.drawn(1.06)
        # box for the timetable before the inner edge of the windscreen
        M = self.ahead(9.470, .684, 2.697)
        w, h = .154, .506
        S, T, G = self.at(M)
        S.box((0, 0, -.030), (w, h, .010), 'im_console', .001)
        for a in (-1, 1):
            S.box((a * (w / 2 - .003), 0, -.012), (.006, h, .045), 'im_console' if a < 0 else 'im_cab_cream', .001)
        S.box((0, -h / 2 + .003, -.012), (w, .006, .045), 'im_console', .001)
        self.quad(M, .028, -.037, .072, .230, -.0246, 'ats_on'); self.quad(M, .006, -.085, .070, .020, -.0236, 'ladder_note')
        T.at(M).box((-.022, -.183, -.018), (.046, .008, .0012), 'im_steel_dark', 0, 1, Matrix.Rotation(.12, 3, 'Z')); T.box((-.002, -.185, -.0165), (.010, .062, .0012), 'im_steel_dark')     # spring that holds the sheet
        self.base = self.drawn(1.052)
        # stand for the tablet
        M = self.ahead(9.400, .570, 2.674) @ spin('X', -6)
        S, T, G = self.at(M)
        S.sheet(rrect(0, 0, .125, .215, .012), 0, 'im_black', [rrect(x, y, a, b, .004, 3) for x, y, a, b in ((-.040, .050, .010, .062), (0, .072, .050, .010), (.040, .050, .010, .062), (-.040, -.055, .010, .070), (0, -.030, .046, .010), (0, -.075, .010, .044), (.040, -.055, .010, .070))], .006)
        T.rod((0, 0, -.006), (.010, -.02, -.080), .012, 'im_black', 14); T.rod((.010, .32, -.085), (.010, -.13, -.085), .010, 'im_steel_dark', 14)

        # emergency button behind its cover, protection radio, wiper knobs
        M = self.ahead(9.450, .476, 2.500) @ spin('Y', -10)
        self.upright(M, .150, .086, .075, 'im_box', .005)
        S, T, G = self.at(M)
        T.lathe([(.037, 0), (.037, .006), (.0335, .006), (.0335, .001)], (.012, 0, 0), 'z', 'im_black', 36)
        T.cyl((.012, 0, .002), .0205, .010, 'z', 'im_red', 32, bevel=.003); self.quad(M, .012, 0, .026, .026, .0074, 'bt_emergency')
        T.screws([(a * .064, b * .033) for a in (1, -1) for b in (1, -1)], .001, .004)
        G.sheet(rrect(.012, 0, .110, .080, .004), .013, 'im_glass')
        M = self.ahead(9.450, .468, 2.388) @ spin('Y', -10)
        self.upright(M, .205, .1054, .080, 'im_radio', .007)
        self.quad(M, 0, 0, .192, .0987, .0006, 'radio_face')
        at = lambda a, b: ((a - 105) / 210 * .192, (54 - b) / 108 * .0987)
        T.at(M)
        for a in (47, 100):
            T.cyl((*at(a, 26), .005), .0068, .010, 'z', 'im_black', 20, bevel=.002)
        c = at(154, 42)
        T.lathe([(.0232, 0), (.0225, .006), (.0165, .007), (.0155, .003)], (*c, 0), 'z', 'im_box', 36); T.cyl((*c, .002), .0155, .004, 'z', 'im_box', 28)
        for i in range(6):
            t = math.radians(60 * i + 30)
            T.box((c[0] + .012 * math.cos(t), c[1] + .012 * math.sin(t), .0046), (.013, .0022, .002), 'im_black', 0, 1, Matrix.Rotation(t, 3, 'Z'))
        T.cyl((*c, .005), .0068, .004, 'z', 'im_red', 20, bevel=.001)
        T.cyl((*at(164, 88), .001), .0025, .004, 'z', 'im_red', 12); T.cyl((*at(184, 88), .001), .0025, .004, 'z', 'im_led_green', 12)
        T.screws([at(a, b) for a, b in ((126, 13), (182, 13), (126, 69), (182, 69), (20, 66))], .001, .0026)
        T.box((0, .062, -.012), (.120, .022, .010), 'im_black', .005); T.screws([(-.03, .062), (.03, .062)], -.006, .006)
        M = self.ahead(9.525, .4925, 2.2327)
        S, T, G = self.at(M)
        S.box((.0186, .0125, -.030), (.185, .131, .060), 'im_console', .004); S.box((.004, -.002, .002), (.135, .112, .006), 'im_panel', .003)
        T.screws([(.004 + a * .058, -.002 + b * .047) for a in (1, -1) for b in (1, -1)], .006, .0036)
        for y, pic in ((.028, 'pl_driver'), (-.030, 'pl_guard')):
            T.at(M).cyl((-.030, y, .009), .0155, .008, 'z', 'im_black', 26, bevel=.002); T.lathe([(.0135, .012), (.0125, .024), (.009, .026), (0, .026)], (-.030, y, 0), 'z', 'im_black', 14)
            self.label(M @ Matrix.Translation((0, 0, .005)), .026, y + .003, .036, pic); self.quad(M, -.030, y, .017, .017, .0264, 'icon_' + pic[3:])
        self.booth()

    def booth(self):
        """What parts the driver's place from the way through: a post beside the desk, a sliding door that stands back towards the saloon, a low board ahead of the post."""
        q = V(R['booth'])
        (a, b), (za, zb) = q['post']['x'], q['post']['z']
        (da, db), zd, y1 = q['door']['x'], q['door']['front'], q['door']['top']
        l = q['door']['length']
        S, T, G = self.at(self.C)
        S.box(((a + b) / 2, (FLOOR + CEIL) / 2, (za + zb) / 2), (b - a, CEIL - FLOOR, zb - za), 'im_cab_wall', .004, 2)
        T.box(((da - .006 + a) / 2, (FLOOR + y1) / 2, za + .017), (a - da + .006, y1 - FLOOR, .034), 'im_rubber', .006)       # the door shuts against it
        M = self.C @ frame((-1, 0, 0), (0, 0, -1), ((a + b) / 2, 0, za))                                                     # its face towards the saloon
        y = q['strike']
        T.at(M).box((0, y, .001), (.026, .115, .003), 'im_steel', .001)
        T.box((-.002, y, .0026), (.010, .062, .002), 'im_dark', 0); T.screws([(0, y + k * .047) for k in (1, -1)], .0026, .0028)
        # low board on to the front wall, black towards the desk
        top = q['boardTop']
        S, T, G = self.at(self.C)
        for x, m in ((b - .006, 'im_console'), (b - .018, 'im_cab_wall')):
            S.box((x, (FLOOR + top) / 2, (zb + ZF) / 2), (.012, top - FLOOR, ZF - zb), m, .001, 1)
        T.box((b - .012, top, (zb + ZF) / 2), (.028, .006, ZF - zb), 'im_black', .002)
        # tube for the flags between the post and the desk
        x, z, y0, yt = q['tube']
        T.cyl((x, (y0 + yt) / 2, z), .0140, yt - y0, 'y', 'im_cab_wall', 22)
        T.lathe([(0, .026), (.010, .025), (.0160, .018), (.0160, .004), (.0140, 0)], (x, yt, z), 'y', 'im_black', 22)
        for y in (yt - .030, y0 + .030):
            T.box((x - .012, y, z - .012), (.024, .018, .004), 'im_cab_wall', .001); T.box((b + .0015, y, z - .012), (.003, .034, .030), 'im_cab_wall', .001)
            T.at(self.C @ frame((0, 0, -1), (1, 0, 0), (b + .003, y, 0))).screws([(-(z - .012), 0)], .001, .0032); T.at(self.C)
        # rail over the door and the fixed panel behind which it stands
        S.box(((da - .012 + b) / 2, y1 + .040, (ZW + zb) / 2), (b - da + .012, .070, zb - ZW), 'im_steel', .003, 2)
        zf = q['door']['panel']
        S.box((db + .016, (FLOOR + y1) / 2, (ZW + zf) / 2), (.016, y1 - FLOOR + .02, zf - ZW), 'im_cab_wall', .002, 2)
        T.box((db + .016, (FLOOR + y1) / 2, zf), (.022, y1 - FLOOR, .012), 'im_steel', .002)
        T.box(((da + db) / 2, FLOOR + .003, (ZW + za) / 2), (.040, .006, za - ZW), 'im_steel', .001)
        # the leaf, bare steel with a curved handle on both faces; its catch and lower plate are on the driver's side
        c, w = (da + db) / 2, db - da
        B, g, _ = self.move('driver_door', self.C @ Matrix.Translation((c, 0, zd)), None, big=True, slide=[0, 0, q['door']['stroke']])
        for k in (1, -1):
            F = frame((0, 0, -k), (k, 0, 0), (k * w / 2, 0, 0))
            u = lambda d: k * d                                 # d: distance from the front edge
            lo, hi = sorted((u(.001), u(l - .001)))
            B.at(F).sheet([(lo, FLOOR + .012), (hi, FLOOR + .012), (hi, y1), (lo, y1)], 0, 'im_steel')
            f = self.attach('driver_door').at(F)
            h, x = q['door']['handleY'], u(.060)
            f.box((x, h - .045, .003), (.040, .105, .006), 'im_cast', .003); f.screws([(x, h - .045 + t * .040) for t in (1, -1)], .006, .004)
            f.tube(bent([(x, h - .052, .004), (x - k * .004, h - .052, .042), (x - k * .004, h + .030, .052), (x + k * .004, h + .080, .030)], .032), .0095, 'im_chrome', 14)
            for y in (FLOOR + .25, 1.75, 2.60, y1 - .10):
                f.screws([(u(.016), y), (u(l - .03), y)], .0008, .0034)
            if k > 0:
                f.box((x, q['strike'] - .010, .010), (.050, .080, .020), 'im_cast', .004); f.cyl((x - .030, q['strike'] - .012, .016), .0065, .036, 'x', 'im_chrome', 14)
                f.box((u(.150), 1.905, .006), (.034, .070, .012), 'im_steel_dark', .003)
        f = self.attach('driver_door').at(Matrix.Identity(4))
        for z in (0, -l):
            f.box((0, (FLOOR + .012 + y1) / 2, z), (w, y1 - FLOOR - .012, .003), 'im_steel', .001, 1)

    def under_desk(self):
        self.base = self.drawn()
        yb, floor = DESK['bottom'], draw(FLOOR, 1)
        zk = 9.360
        F = self.ahead(zk)
        S, T, G = self.at(F)
        S.sheet([(-1.31, floor), (-.50, floor), (-.50, yb + .02), (-1.31, yb + .02)], 0, 'im_steel_dark')
        for x in (-1.08, -.72):
            S.line(x, 1.44, x, yb, .001, .003)
        S.line(-1.31, yb - .080, -.50, yb - .080, .001, .003)
        T.screws([(x, yb - .060) for x in (-1.26, -1.14, -1.00, -.62, -.54)], .001, .006, 'im_steel')
        # white case of the device that reports ATS left switched off
        M = self.ahead(9.300, .855, 1.968)
        self.upright(M, .172, .110, .060, 'im_white', .002)
        S, T, G = self.at(M)
        S.box((.006, -.026, .001), (.145, .056, .003), 'im_white', .0005)
        T.cyl((0, .034, .0006), .0205, .0012, 'z', 'im_steel_dark', 32)
        for x in (-.038, .036):
            T.box((x, .004, .003), (.022, .012, .004), 'im_steel', .001); T.cyl((x, .004, .006), .0022, .022, 'x', 'im_steel', 8)
        T.box((-.076, .002, .004), (.018, .050, .010), 'im_dark', .002); T.box((-.076, -.014, .009), (.014, .012, .004), 'im_holder', .001)
        T.screws([(a * .075, b) for a in (1, -1) for b in (.045, -.045)], .001, .004)
        self.label(M @ Matrix.Translation((0, 0, .0025)), 0, -.022, .038, 'ats_box_plate', .0006); self.label(M @ Matrix.Translation((0, 0, .0025)), 0, -.034, .038, 'ats_box_note', .0004)
        T.at(M).box((.054, -.030, .003), (.013, .018, .003), 'im_steel_dark', .001)
        # right of the driver's feet: a pale wall and a box with a steel edge (N8, N6-20)
        b, zb = V(R['booth'])['post']['x'][1], 9.50
        S, T, G = self.at(self.C)
        S.box(((b + .60) / 2, (FLOOR + DESK_BELOW) / 2, zb + .006), (.60 - b, DESK_BELOW - FLOOR, .012), 'im_cab_wall', .001)
        S.box(((b + .575) / 2 + .004, (FLOOR + 1.90) / 2, 9.405), (.575 - b - .008, 1.90 - FLOOR, .180), 'im_steel_dark', .004)
        T.box(((b + .575) / 2 + .004, 1.904, 9.405), (.585 - b - .008, .010, .190), 'im_steel', .002)
        # step for the driver's feet with the heater behind its grille
        self.base = self.C
        S, T, G = self.at(self.C)
        zk = CAMERA[2] + GROW * (zk - EYE[2])
        t, z0 = V(R['footRest'])['top'], V(R['footRest'])['z']
        S.box((.930, (FLOOR + t) / 2, (z0 + zk) / 2), (.800, t - FLOOR, zk - z0), 'im_steel_dark', .006)
        S.box((.930, t + .002, (z0 + zk) / 2), (.790, .005, zk - .005 - z0), 'im_plate', .001)
        T.at(self.ahead(z0 - .001))
        for i in range(9):
            T.box((-.930, FLOOR + .05 + .020 * i, 0), (.52, .008, .003), 'im_dark')

    def seat(self):
        """Seat on a pedestal. Its cushions are plain dark cloth; shape from N5-11/12, which show the back of it only."""
        q = V(R['seat'])
        x, z, y = q['x'], q['z'], q['cushionTop']
        S, T, G = self.at(self.C @ Matrix.Translation((x, 0, z)))
        T.cyl((0, FLOOR + .010, 0), .150, .020, 'y', 'im_steel_dark', 36, bevel=.004)
        T.cyl((0, (FLOOR + y - .10) / 2, 0), .048, y - .10 - FLOOR, 'y', 'im_steel_dark', 28); T.cyl((0, y - .22, 0), .060, .16, 'y', 'im_black', 28, bevel=.004)
        T.box((0, y - .115, 0), (.300, .030, .300), 'im_black', .008)
        S.box((0, y - .050, .015), (.430, .100, .390), 'im_seat_driver', .040, 5)
        B = self.C @ Matrix.Translation((x, y - .03, z - .165)) @ spin('X', -7)
        S.at(B).box((0, .255, -.018), (.430, .440, .075), 'im_seat_driver', .034, 5)
        T.at(B).box((0, .240, -.062), (.400, .400, .014), 'im_box', .006)
        for a in (-1, 1):
            T.box((a * .120, .050, -.060), (.040, .150, .012), 'im_black', .003)
        T.at(self.C @ Matrix.Translation((x, 0, z))).rod((-.17, y - .10, .08), (-.26, y - .115, .10), .006, 'im_steel', 10)
        T.cyl((-.265, y - .116, .101), .010, .04, Vector((-.09, -.015, .02)), 'im_black', 12)

    # ---- assistant's side ------------------------------------------------------------------
    def assistant(self):
        """From N4-08 and N5-11, which look through the window of the partition: the places of the corners come from both together."""
        q = V(R['assist'])
        x0, x1 = q['x']
        zf, top = q['front'], q['top']
        S, T, G = self.at(self.C)
        S.box((-(x0 + x1) / 2, (FLOOR + top) / 2, (zf + ZF) / 2), (x1 - x0, top - FLOOR, ZF - zf), 'im_cab_cream', .006)
        M = self.ahead(zf)
        S, T, G = self.at(M)
        xm = (x0 + x1) / 2 + .06
        for a, b in ((x0 + .025, xm - .008), (xm + .008, x1 - .025)):
            S.box(((a + b) / 2, (FLOOR + top) / 2 + .03, .003), (b - a, top - FLOOR - .16, .006), 'im_lid', .002)
            S.rect_line(a - .002, FLOOR + .107, b + .002, top - .047, .0008, .004)
            T.cyl((a + .035, top - .12, .010), .013, .010, 'z', 'im_steel', 16, bevel=.003)
            for y in (FLOOR + .22, top - .16):
                T.cyl((b + .003, y, .006), .005, .060, 'y', 'im_steel', 10)
        T.box(((x0 + x1) / 2, FLOOR + .05, .002), (x1 - x0, .10, .004), 'im_steel', .001)
        # dark desk above it up to the windscreen, cut off towards the side wall; the setting unit of the train number at its end by the way through
        d = V(R['assistDesk'])
        zd, yd, xe = d['front'], d['top'], d['end']
        S, T, G = self.at(self.ahead(zd))
        P = [(x0, top), (xe[1], top), (xe[1] - .004, top + .10), (xe[0], yd), (x0, yd)]
        S.sheet(P, 0, 'im_console', depth=ZF - zd + .01)
        T.tube([(x0, yd - .003, -.002), (xe[0], yd - .003, -.002), (xe[1] - .004, top + .10, -.002)], .005, 'im_console', 8)
        T.box(((x0 + xe[1]) / 2, top, .001), (xe[1] - x0, .004, .003), 'im_dark')
        S.line(x0, yd - .205, xe[1], yd - .205, .001, .003)
        cx, cy = d['unit']
        S.box((cx, cy - .026, .002), (.190, .126, .006), 'im_panel', .002)
        self.quads.append((self.ahead(zd), cx - .085, cx + .085, cy - .020, cy + .020, .0056, 'cab:setting_unit', 'lit'))
        for i in range(6):
            T.box((cx - .060 + .024 * i, cy - .052, .008), (.014, .014, .008), 'im_holder' if i < 5 else 'im_green', .002)
        T.screws([(cx + a * .086, cy - .026 + b * .054) for a in (1, -1) for b in (1, -1)], .006, .004)
        # case on it beside the front door, with a pilot lamp and two knobs
        x, y, z, w, h = d['case']
        M = self.ahead(z, -x, y)
        self.upright(M, w, h, .140, 'im_box', .014)
        T.at(M).screws([(a_ * (w / 2 - .014), b * (h / 2 - .014)) for a_ in (1, -1) for b in (1, -1)], .001, .004)
        T.cyl((-.036, .030, .003), .0045, .006, 'z', 'im_red', 14, bevel=.001)
        self.label(M, .004, .030, .036, 'pl_wiper')
        for a in (-.040, .002):
            T.cyl((a, -.008, .006), .009, .012, 'z', 'im_black', 20, bevel=.002)
        # shallow locker with a lid on the back of the partition
        k = V(R['locker'])
        (a, b), (za, zb), yt, ys = k['x'], k['z'], k['top'], k['seam']
        S, T, G = self.at(self.C)
        for y0, y1 in ((FLOOR, ys - .003), (ys + .003, yt)):
            S.box((-(a + b) / 2, (y0 + y1) / 2, (za + zb) / 2), (b - a, y1 - y0, zb - za), 'im_lid', .006)
        S.box((-(a + b) / 2, ys, (za + zb) / 2), (b - a - .012, .010, zb - za - .012), 'im_dark')
        for y in (ys, ys - .13):
            T.box((-a + .003, y, (za + zb) / 2 + .02), (.008, .050, .022), 'im_chrome', .002)
        # case before the outer edge of the windscreen with its cables; its height is that of M3
        x, y, z, w, h = d['hanging']
        M = self.ahead(z, -x, y)
        self.upright(M, w, h, .140, 'im_cab_cream', .006)
        T.at(M).screws([(a_ * (w / 2 - .014), b * (h / 2 - .014)) for a_ in (1, -1) for b in (1, -1)], .001, .004)
        for t in (.05, -.03):
            T.box((0, t, .002), (.070, .040, .004), 'im_frame', .001)
        S.at(M).box((.030, h / 2 + .045, -.060), (.075, .086, .070), 'im_cab_cream', .004)
        for i, o in enumerate((-.055, -.035, -.012)):
            T.tube(bent([(o, h / 2 - .005, -.05 - .012 * i), (o - .006, h / 2 + .09, -.05 - .012 * i), (o + .02, h / 2 + .19, -.10), (o + .02, h / 2 + .26, -.10)], .03), .010, 'im_cord', 10)
        T.at(self.C).tube(bent([(-x - .030, y - h / 2 + .01, z + .10), (-x - .036, yd + .10, z + .16), (-x - .020, yd - .01, z + .17)], .05), .009, 'im_cord', 10)
        # catch of the partition door on the floor of the saloon
        T.lathe([(.020, 0), (.020, .004), (.010, .008), (.009, .030), (.015, .036), (.015, .046), (.009, .050), (0, .050)], (-.43, FLOOR, 8.057), 'y', 'im_chrome', 24)
        # telephone on the side wall
        w0 = WX
        M = self.side(-1) @ Matrix.Translation((-9.36, 2.36, -w0))
        S, T, G = self.at(M)
        S.box((0, 0, .018), (.110, .250, .036), 'im_box', .005)
        H = M @ Matrix.Translation((0, .015, .056))
        T.at(H).box((0, 0, .010), (.036, .190, .022), 'im_black', .009, 4)
        for y in (.078, -.078):
            T.box((0, y, -.002), (.044, .046, .036), 'im_black', .012, 4)
        p = lambda q_: self.C.inverted() @ (M @ Vector(q_))
        self.cord(p((0, -.085, .056)), p((.01, -.22, .07)), p((-.05, -.25, .05)), p((-.035, -.115, .034)), 22, .0085, .0024)

    def conductor(self):
        """Door switch and buzzer behind each crew door, valve of the emergency brake. Their form is estimated (N5-12 shows them small)."""
        w0 = WX
        for s in (1, -1):
            F = self.side(s)
            S, T, G = self.at(F)
            u, y, w, h = s * 8.425, 2.600, .150, .4091
            n = -w0 + .055
            S.box((u, y, -w0 + .027), (w + .012, h + .012, .055), 'im_cab_cream', .006)
            self.quad(F, u, y, w, h, n + .0006, 'conductor_switch')
            q = lambda a, b: (u + (a - 55) / 110 * w, y + (150 - b) / 300 * h)
            T.at(F)
            x, yy = q(40, 88)
            T.box((x, yy, n + .002), (.018, .100, .003), 'im_dark', .001); T.box((x, yy - .034, n + .016), (.030, .022, .030), 'im_red', .005, 3)
            for a, m in ((30, 'im_holder'), (80, 'im_black')):
                x, yy = q(a, 196)
                T.lathe([(.0145, 0), (.0145, .006), (.0115, .008), (.0105, .005)], (x, yy, n), 'z', 'im_steel', 24); T.cyl((x, yy, n + .005), .0105, .010, 'z', m, 22, bevel=.002)
            T.screws([q(a, b) for a in (7, 103) for b in (7, 293)], n + .002, .004)
            T.box((u, y + h / 2 + .10, -w0 + .012), (.10, .11, .024), 'im_frame', .004); T.cyl((u, y + h / 2 + .10, -w0 + .025), .030, .004, 'z', 'im_dark', 28)      # small loudspeaker
            # grab rail beside the door
            z = s * (CREW_Z + .315 + .045)
            if s < 0:
                T.tube(bent([(z, 1.95, -w0 + .002), (z, 1.95, -w0 + .050), (z, 2.55, -w0 + .050), (z, 2.55, -w0 + .002)], .02), .012, 'im_chrome', 12)
        F = self.side(-1)
        T = self.T.at(F)
        T.box((-9.36, 2.86, -w0 + .020), (.060, .080, .040), 'im_steel', .006)
        T.cyl((-9.36, 2.80, -w0 + .022), .008, .060, 'y', 'im_steel', 14); T.tube([(-9.36 + .024 * math.cos(t), 2.746 + .024 * math.sin(t), -w0 + .022) for t in (2 * math.pi * i / 20 for i in range(21))], .0042, 'im_red', 8, cap=False)
        self.quad(F, -9.36, 2.925, .060, .024, -w0 + .0012, 'guard_valve')

    # ---- doors ---------------------------------------------------------------------------
    def crew_doors(self):
        """Inner face of the crew doors; the viewer hangs them on the leaves of the body."""
        wy, ww, wh = CREW_WIN
        y0, y1 = CREW[0] - CREW[2] / 2 + .005, CREW[0] + CREW[2] / 2 - .005
        skin = lambda y: body.width(y) - .088
        for s in (1, -1):
            side = 'L' if s * (1 if self.sal.cab > 0 else -1) > 0 else 'R'
            hinge = (s * (HALF - .065), 0, CREW_Z + .228)
            b, g, q = self.move(f'crew_door_{side}_in', self.C @ Matrix.Translation(hinge), (0, 1, 0, 0, s * 84), big=True)
            M = Matrix.Translation((-hinge[0], 0, -hinge[2])) @ side_frame(s)
            u, W = s * CREW_Z, (s * (CREW_Z + .02), wy, ww - .02, wh - .02, .040)
            t = b.at(M)
            for a, c in ((y0, wy - wh / 2 - .03), ):
                b.curved(u - .226, u + .226, a, c, skin, 'im_steel', 8, .012)
            zc = -skin(2.5)
            b.sheet([(u - .226, wy - wh / 2 - .03), (u + .226, wy - wh / 2 - .03), (u + .226, y1), (u - .226, y1)], zc, 'im_steel', [rrect(*W)], .012)
            b.loft(W, [(.020, zc + .0005), (.018, zc + .005), (.004, zc + .005), (0, zc), (0, zc - .02)], 'im_alu')
            b.loft(W, [(.0005, zc - .004), (-.010, zc - .005), (-.012, zc - .018)], 'im_rubber')
            for y in (2.44, 2.20):                               # catches of the drop window
                for q_ in (-1, 1):
                    x = W[0] + q_ * (W[2] / 2 + .006)
                    b.box((x, y, zc + .008), (.016, .046, .010), 'im_cast', .003); b.box((x, y + .006, zc + .016), (.010, .016, .010), 'im_cast', .003)
            x = u - s * .185                                     # lever at the edge that opens, bolt above it
            b.box((x, 1.985, zc + .003), (.044, .130, .005), 'im_steel_dark', .002); b.cyl((x, 2.010, zc + .012), .012, .020, 'z', 'im_chrome', 18)
            b.tube(bent([(x, 2.010, zc + .018), (x, 2.010, zc + .040), (x + s * .110, 2.002, zc + .040)], .014), .0085, 'im_chrome', 12)
            b.box((x, 2.170, zc + .008), (.036, .030, .012), 'im_chrome', .003)
            b.tube(bent([(u - s * .10, 1.60, -skin(1.60)), (u - s * .10, 1.60, -skin(1.6) + .045), (u + s * .12, 1.60, -skin(1.6) + .045), (u + s * .12, 1.60, -skin(1.6))], .02), .009, 'im_chrome', 12)
            q.append((M, u - .060, u + .060, 1.80, 1.84, -skin(1.81) + .0040, 'cab:door_note', False))

    def front_door(self):
        """Inner face of the door in the cab front; it opens into the cab, towards the assistant's side."""
        zd = CAB_Z + .002 - .018
        hinge = (-.346, 0, zd - .030)
        b, g, q = self.move('front_gangway_door_in', self.C @ Matrix.Translation(hinge), (0, 1, 0, 0, 88), big=True)
        M = Matrix.Translation((-hinge[0], 0, -hinge[2])) @ frame((-1, 0, 0), (0, 0, -1), (0, 0, zd - .046))
        W = (0, 2.50, .585, .98, .05)
        b.at(M).sheet(rrect(0, (1.19 + 3.038) / 2, .690, 3.038 - 1.19, .05), 0, 'im_steel', [rrect(*W)], .016)
        b.loft(W, [(.024, .0005), (.022, .006), (.006, .006), (0, .001), (0, -.020)], 'im_alu'); b.loft(W, [(.0005, -.003), (-.012, -.004), (-.014, -.020)], 'im_rubber')
        for y in (1.42, 2.02, 2.78):                              # hinges on the assistant's side
            b.cyl((.338, y, .006), .009, .095, 'y', 'im_steel_dark', 14)
        x = -.318                                                # lever and hook as seen through the partition (N5-11, N5-12)
        b.box((x, 1.835, .005), (.050, .044, .010), 'im_cast', .004); b.cyl((x, 1.835, .020), .011, .030, 'z', 'im_chrome', 16, bevel=.002)
        b.tube(bent([(x - .012, 1.835, .036), (x + .030, 1.835, .038), (x + .085, 1.826, .034)], .02), .0070, 'im_chrome', 12)
        b.box((x + .004, 2.012, .003), (.058, .016, .006), 'im_cast', .002); b.tube([(x + .012, 2.006, .010), (x + .066, 1.948, .012)], .0042, 'im_chrome', 10)
        b.box((0, 1.985, .004), (.600, .020, .008), 'im_steel_dark', .002)
        for a in (-.20, .20):
            b.screws([(a, 1.30), (a, 1.92)], .001, .004)

    # ---- put together ------------------------------------------------------------------------
    def build(self, parent):
        self.shell(); self.front_wall()
        self.base = self.drawn()
        self.desk(); self.panel(); self.handles(); self.around_desk(); self.under_desk(); self.seat()
        self.assistant(); self.conductor(); self.crew_doors(); self.front_door()
        n = node('cab', parent)
        o = self.S.obj('cab_lit', n, smooth=40); o['bake'] = 'big'
        o = self.T.obj('cab_fine', n, smooth=40); o['bake'] = 'small'
        self.G.obj('cab_glass', n)
        self.L.obj('cab_lamp', n)
        printed(self.quads, 'cab_print', n)
        for name, M, turn, steps, b, g, q, extra in self.moving:
            k = 'big' if extra.pop('big', False) else 'small'
            place, turned, size = M.decompose()
            if abs(size.x - 1) > 1e-6:                              # grown parts keep a plain node
                F, M = Matrix.Scale(size.x, 4), Matrix.LocRotScale(place, turned, None)
                b.bm.transform(F); g.bm.transform(F)
                q = [(F @ m, *rest) for m, *rest in q]
            if b.bm.faces:
                o = b.obj(name, n, smooth=40)
                o['bake'] = k
            else:
                o = node(name, n)
            o.matrix_local = M
            if turn:
                o['turn'] = [float(v) for v in turn]
                o['steps'] = steps
            for a, v in extra.items():
                o[a] = v
            for (part, side), b in self.fittings.items():
                if part == name:
                    f = b.obj(name + side + '_fine', o, smooth=40)
                    f['bake'] = 'small'
            if g.bm.faces:
                g.obj(name + '_glass', o)
            if q:
                printed(q, name + '_print', o)

