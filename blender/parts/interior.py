"""Saloon interior of one car, written to its own model (<carId>_interior).

Every wall is authored in a local frame: x to the right as seen by somebody facing the wall, y up from the
rail, z out of the wall towards the viewer. Side walls keep the origin on the car axis, so their surface
stands at z = -1.40. Dimensions and layout come from data/interior.json; sources are listed in REFERENCES.md.

Output groups
    saloon_lit     large matt surfaces, lit by a light map (second UV set)
    saloon_seat    seat covers, lit by the same map; first UV set = picture of the cover
    saloon_fine    tubes, metal and small parts, lit per vertex (second UV set = lamp, daylight)
    cab            the driver's cab, see cab.py
    door_*_in      inner faces of the door leaves, attached to the outer leaves by the viewer
    strap_*        one strap of each kind; the places of all straps are listed on the node 'straps'
"""
import json, math, os
import bpy, bmesh
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon
from core import Build, node, finish_mesh, mat
import body
from body import rrect, rpoly, width

ROOT = os.path.join(os.path.dirname(__file__), '..', '..')
INT = json.load(open(os.path.join(ROOT, 'data', 'interior.json'), encoding='utf-8'))
V = lambda d: d['value']
SEC, DW, EW, CW = INT['section'], INT['doorway'], INT['endWall'], INT['cabWall']
DOORS = [6.5, 0.0, -6.5]
XW, FLOOR = V(SEC['liningHalf']), V(SEC['floorY'])
COVE = V(SEC['cove'])
CEIL = COVE['ceilingY']
JOINT = V(SEC['bandJointY'])
PART = V(SEC['partition']['fromDoorCentre'])
UP = Vector((0, 1, 0))


def lining(y):
    """Distance of the side lining from the car axis; it tucks in with the body below the waist."""
    return min(XW, width(y) - .062)


def frame(right, normal, origin=(0, 0, 0)):
    r, n = Vector(right), Vector(normal)
    return Matrix(((r.x, 0, n.x, origin[0]), (r.y, 1, n.y, origin[1]), (r.z, 0, n.z, origin[2]), (0, 0, 0, 1)))


def side_frame(s, z=0.0):
    """Side wall; s = 1 mountain side (+x), -1 sea side. Local x runs along s * z."""
    return frame((0, 0, s), (-s, 0, 0), (0, 0, z))


def end_frame(z, out):
    """End wall at z whose visible face looks along out * z."""
    return frame((out, 0, 0), (0, 0, out), (0, 0, z))


class FB(Build):
    """Build whose primitives are given in the current local frame."""
    def __init__(self):
        super().__init__()
        self.M = Matrix.Identity(4)

    def at(self, M):
        self.M = M
        return self

    def add(self, bm, material, matrix=None):
        return super().add(bm, material, self.M @ matrix if matrix is not None else self.M)

    def sheet(self, outline, z, material, holes=(), depth=None):
        """Flat panel facing +z. depth: height of the panel edge behind the face, if it shows."""
        loops = [outline, *holes]
        bm = bmesh.new()
        vs = [bm.verts.new((x, y, z)) for l in loops for x, y in l]
        for t in tessellate_polygon([[Vector((x, y, 0)) for x, y in l] for l in loops]):
            if len(set(t)) == 3:
                f = bm.faces.new([vs[i] for i in t])
                f.normal_update()
                if f.normal.z < 0:
                    f.normal_flip()
        if depth:
            k = 0
            for l in loops:
                n = len(l)
                A = vs[k:k + n]
                B = [bm.verts.new((v.co.x, v.co.y, z - depth)) for v in A]
                area = sum(l[i][0] * l[(i + 1) % n][1] - l[(i + 1) % n][0] * l[i][1] for i in range(n))
                outer = (area > 0) == (k == 0)
                for i in range(n):
                    q = (A[i], B[i], B[(i + 1) % n], A[(i + 1) % n])
                    bm.faces.new(q if outer else q[::-1])
                k += n
        return self.add(bm, material)

    def sheet_x(self, x, z0, z1, y0, y1, facing, material):
        """Upright strip at x that looks along +x or -x."""
        bm = bmesh.new()
        q = [bm.verts.new(p) for p in ((x, y0, z0), (x, y0, z1), (x, y1, z1), (x, y1, z0))]
        f = bm.faces.new(q)
        f.normal_update()
        if f.normal.x * facing < 0:
            f.normal_flip()
        return self.add(bm, material)

    def loft(self, shape, prof, material, close=False):
        """Rings (grow, z) around shape = (x, y, w, h, r); used for frames, reveals and rims."""
        cx, cy, w, h, r = shape
        bm = bmesh.new()
        R = [[bm.verts.new((x, y, z)) for x, y in rrect(cx, cy, w + 2 * g, h + 2 * g, max(r + g, .002), 6)] for g, z in prof]
        n = len(R[0])
        for A, B in zip(R, R[1:]):
            for i in range(n):
                bm.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]))
        if close:
            bm.faces.new(R[-1])
        # rings run counter-clockwise, so a profile that goes inwards at rising z faces the viewer
        return self.add(bm, material)

    def curved(self, x0, x1, y0, y1, skin, material, steps=10, edge=0.0):
        """Panel that follows the side lining: skin(y) is its distance from the car axis."""
        bm = bmesh.new()
        ys = [y0 + (y1 - y0) * i / steps for i in range(steps + 1)]
        A, B = ([bm.verts.new((x, y, -skin(y))) for y in ys] for x in (x0, x1))
        for i in range(steps):
            bm.faces.new((A[i], B[i], B[i + 1], A[i + 1]))
        if edge:
            for P, q in ((A, -1), (B, 1)):
                E = [bm.verts.new((v.co.x, v.co.y, v.co.z - edge)) for v in P]
                for i in range(steps):
                    f = (P[i], P[i + 1], E[i + 1], E[i])
                    bm.faces.new(f if q < 0 else f[::-1])
        return self.add(bm, material)

    def curved_sheet(self, x0, x1, y0, join, skin, outline, material, holes=(), steps=10, edge=0.0):
        """Curved panel below, flat one above, in one piece: the light and the shading run through at the join."""
        bm = bmesh.new()
        for part in (FB().curved(x0, x1, y0, join, skin, material, steps, edge), FB().sheet(outline, -skin(join), material, holes)):
            me = bpy.data.meshes.new('_t')
            part.bm.to_mesh(me); part.bm.free()
            bm.from_mesh(me)
            bpy.data.meshes.remove(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        return self.add(bm, material)

    def screws(self, pts, z, r=.0045, material='im_chrome'):
        for x, y in pts:
            self.cyl((x, y, z), r, .003, 'z', material, 8)

    def line(self, x0, y0, x1, y1, z, w=.0016, material='im_seam'):
        """Joint between panels."""
        a, b = sorted((x0, x1)), sorted((y0, y1))
        bm = bmesh.new()
        q = [(a[0] - (w if a[0] == a[1] else 0) / 2, b[0] - (w if b[0] == b[1] else 0) / 2), (a[1] + (w if a[0] == a[1] else 0) / 2, b[1] + (w if b[0] == b[1] else 0) / 2)]
        bm.faces.new([bm.verts.new(p) for p in ((q[0][0], q[0][1], z), (q[1][0], q[0][1], z), (q[1][0], q[1][1], z), (q[0][0], q[1][1], z))])
        return self.add(bm, material)

    def rect_line(self, x0, y0, x1, y1, z, w=.0016, material='im_seam'):
        self.line(x0, y0, x1, y0, z, w, material); self.line(x0, y1, x1, y1, z, w, material)
        self.line(x0, y0, x0, y1, z, w, material); self.line(x1, y0, x1, y1, z, w, material)


class Lit(FB):
    """Large matt surfaces for the light map; dark, thin and hidden parts go to the group lit per vertex."""
    def __init__(self, fine):
        super().__init__()
        self.fine = fine

    def add(self, bm, material, matrix=None):
        if material in ('im_dark', 'im_seam', 'im_cab_back', 'im_grille', 'im_blind', 'im_cab_blind', 'im_grey'):
            return Build.add(self.fine, bm, material, self.M @ matrix if matrix is not None else self.M)
        return super().add(bm, material, matrix)


def dense(pts, step=.35):
    """Extra points along straight runs, so that light per vertex has something to hold on to."""
    P = [Vector(pts[0])]
    for q in pts[1:]:
        a, b = P[-1].copy(), Vector(q)
        n = max(1, math.ceil((b - a).length / step))
        P += [a.lerp(b, (i + 1) / n) for i in range(n)]
    return P


def bent(pts, r, k=6):
    """Polyline with rounded corners."""
    P = [Vector(p) for p in pts]
    out = [P[0]]
    for i in range(1, len(P) - 1):
        a, o, b = P[i - 1:i + 2]
        q = min(r, (a - o).length * .49, (b - o).length * .49)
        p0, p1 = o + (a - o).normalized() * q, o + (b - o).normalized() * q
        out += [p0 * (1 - t) ** 2 + o * 2 * t * (1 - t) + p1 * t * t for t in (j / k for j in range(k + 1))]
    return out + [P[-1]]


class Saloon:
    def __init__(self, car):
        self.car = car
        self.L = INT['cars'][car['id']]
        self.z0, self.z1 = self.L['interior']['z']
        self.cab = {'front': 1, 'rear': -1}.get(car['cab'], 0)
        self.T, self.G, self.E = FB(), FB(), FB()                   # lit per vertex, glass, lamps
        self.S = Lit(self.T)                                        # lit by map
        self.Q = FB()                                               # seat covers, lit by map, with UVs of their own
        self.quads = []                                             # printed matter: (frame, x0, x1, y0, y1, z, name, bend)
        self.straps = []
        self.toilet = next((i for i in self.L['items'] if i['id'] == 'toilet'), None)
        self.wheel = next((i for i in self.L['items'] if i['id'] == 'wheelchair'), None)

    def quad(self, M, x0, x1, y0, y1, z, name, back=False):
        self.quads.append((M, x0, x1, y0, y1, z, name, back))

    # ---- floor -------------------------------------------------------------------------
    def floor(self):
        S, T = self.S.at(Matrix.Identity(4)), self.T.at(Matrix.Identity(4))
        a, b, z0, z1 = V(SEC['floorBandHalf']), lining(FLOOR) + .01, self.z0 - .03, self.z1 + .03     # reaches under the recessed end doors

        def strip(x0, x1, za, zb, m, y=FLOOR):
            bm = bmesh.new()
            bm.faces.new([bm.verts.new(p) for p in ((x0, y, za), (x0, y, zb), (x1, y, zb), (x1, y, za))])
            S.add(bm, m)
        strip(-a, a, z0, z1, 'im_floor_red')
        for s in (1, -1):
            lo, hi = sorted((s * a, s * b))
            strip(lo, hi, z0, z1, 'im_floor_olive')
            strip(s * a - .0012, s * a + .0012, z0, z1, 'im_seam', FLOOR + .0004)
        mi, ml = V(DW['matInnerHalf']), V(DW['matHalfLength'])
        for s in (1, -1):
            for d in DOORS:
                lo, hi = sorted((s * mi, s * 1.292))
                S.box(((lo + hi) / 2, FLOOR + .0015, d), (hi - lo, .004, 2 * ml), 'im_mat_yellow')
                # threshold plate with the guide groove of the doors
                T.box((s * 1.330, FLOOR + .003, d), (.074, .008, 1.31), 'im_steel', .002)
                T.box((s * 1.343, FLOOR + .0076, d), (.012, .001, 1.30), 'im_dark')

    # ---- side walls --------------------------------------------------------------------
    def windows(self, s):
        """Windows of one side as (z, spec) in contract axes."""
        f = -1 if self.car['cab'] == 'rear' else 1                  # body.windows works with the cab at +z
        return [(f * z, w) for q, z, w in body.windows(self.car) if q * f == s]

    def side(self, s):
        S, T, G = (b.at(side_frame(s)) for b in (self.S, self.T, self.G))
        P1 = V(DW['pillar'])[1]
        ends = sorted((s * self.z0, s * self.z1))
        if self.toilet and s > 0:
            ends = [ends[0], self.toilet['z'][0] - .055]
        cuts = sorted(s * d for d in DOORS)
        spans = list(zip([ends[0]] + [c + P1 for c in cuts], [c - P1 for c in cuts] + [ends[1]]))
        wins = [(s * z, w) for z, w in self.windows(s)]
        small, big, cover = body.SIDE['smallWindow'], V(INT['windowUnit'])['large'], V(INT['windowUnit'])['coverY'][0]
        for a, b in spans:
            holes = []
            for u, w in wins:
                if a < u < b:
                    if w is small:
                        holes.append(rrect(u, (w['yTop'] + w['yBottom']) / 2, w['width'] + .024, w['yTop'] - w['yBottom'] + .024, w['radius'] + .012))
                    else:
                        q = big['half'] - .012
                        holes.append([(u - q, big['sillY'][0] + .010), (u + q, big['sillY'][0] + .010), (u + q, cover + .010), (u - q, cover + .010)])
            S.curved_sheet(a, b, FLOOR, 1.9, lining, [(a, 1.9), (b, 1.9), (b, JOINT), (a, JOINT)], 'im_wall', holes)
            q = [a, a + .078, *(a + .078 + (b - a - .156) * k / 12 for k in range(1, 12)), b - .078, b]      # short pieces: the light is stored per corner, and most of it is behind the seats
            for x0, x1 in zip(q, q[1:]):
                T.curved(x0, x1, FLOOR, 1.318, lambda y: lining(y) - .003, 'im_steel', 3)     # kick strip
            T.box(((a + b) / 2, JOINT, -XW + .002), (b - a, .012, .006), 'im_alu', .001)     # joint moulding between wall and frieze
            self.piers(s, a, b, sorted((u, w is small) for u, w in wins if a < u < b))
        for u, w in wins:
            (self.small_window if w is small else self.large_window)(s, u, w)
        for d in DOORS:
            self.doorway(s, d)
        # stickers on the wall beside each door (N9)
        E = V(INT['stickers'])['emergency']
        for i, d in enumerate(DOORS):
            u, h = s * d + E['fromDoor'], E['width'] / 2
            if not (s > 0 and d > 0):                            # there it is on the lid between the windows (N1)
                self.quad(side_frame(s), u - h, u + h, *E['y'], -XW + .0012, 'emergency')
            A = V(INT['stickers'])['wallAd']                     # a small advertisement at some doors (N6-12, N2)
            if (i + (s > 0)) % 2 == 0 and not (self.wheel and s > 0 and d < 0):
                u = s * d + A['fromDoor']
                if ends[0] + .1 < u < ends[1] - .1:
                    self.quad(side_frame(s), u - A['width'] / 2, u + A['width'] / 2, *A['y'], -XW + .0012, f'ad_{(4 * i + 5 * (s > 0) + 2) % 14 + 1}')

    def piers(self, s, a, b, wins):
        """Lids and stickers on the wall between two windows (N6-12, N6-14, N1)."""
        F = side_frame(s)
        S, T = self.S.at(F), self.T.at(F)
        half = lambda small: .305 if small else V(INT['windowUnit'])['large']['half']
        L, W = V(INT['wallLids']), V(INT['stickers'])['warnHeater']
        for (u0, s0), (u1, s1) in zip(wins, wins[1:]):
            c = (u0 + half(s0) + u1 - half(s1)) / 2
            both, end = not s0 and not s1, b - a < 4 and s0 != s1
            if both:                                             # lid with a black knob, hung on the edge that cannot be seen
                (x0, x1), (y0, y1), (kx, ky) = (L['betweenLarge'][k] for k in ('u', 'y', 'knob'))
                x0, x1 = c - (x1 - x0) / 2, c + (x1 - x0) / 2
                S.rect_line(x0, y0, x1, y1, -XW + .0007, .0032)
                T.cyl((x0 + kx, ky, -XW + .008), .0075, .016, 'z', 'im_dark', 14, bevel=.002); T.cyl((x0 + kx, ky, -XW + .002), .011, .003, 'z', 'im_steel_dark', 14)
            if both or end:
                self.quad(F, c - W['width'] / 2, c + W['width'] / 2, *W['y'], -XW + .0012, 'warn_heater')
        E = L['emergency']
        if s > 0 and a < E['z'][0] < b:                          # lid of the door cock (N1)
            (x0, x1), (y0, y1) = E['z'], E['y']
            S.rect_line(x0, y0, x1, y1, -XW + .0007, .0032)
            for y in (y0 + .035, y1 - .045):
                T.cyl((x0 - .001, y, -XW + .002), .0035, .030, 'y', 'im_steel_dark', 8)
            T.box((x1 - .013, (y0 + y1) / 2 + .006, -XW + .002), (.008, .034, .004), 'im_dark', .001)
            self.quad(F, x0 + .006, x0 + .100, y1 - .142, y1 - .032, -XW + .0012, 'emergency')

    def small_window(self, s, u, w):
        S, T, G = (b.at(side_frame(s)) for b in (self.S, self.T, self.G))
        U = V(INT['windowUnit'])['small']
        hw, (y0, y1), cy = U['half'], U['y'], (w['yTop'] + w['yBottom']) / 2
        gw, gh, r = w['width'] - .012, w['yTop'] - w['yBottom'] - .012, w['radius']
        shape = (u, cy, gw, gh, r)
        # cream frame plate standing 10 mm proud of the wall, rounded towards the glass
        outer = rrect(u, (y0 + y1) / 2, 2 * hw, y1 - y0, .012, 3)
        S.sheet(outer, -XW + .010, 'im_frame', [rrect(*shape[:2], gw + .016, gh + .016, r + .008, 6)], .012)
        S.loft(shape, [(.008, -XW + .010), (.004, -XW + .009), (.001, -XW + .005), (0, -XW - .001)], 'im_frame')
        T.loft(shape, [(.0005, -XW + .001), (-.008, -XW + .000), (-.010, -XW - .003)], 'im_rubber')
        G.sheet(rrect(u, cy, gw - .008, gh - .008, r - .004), -XW - .0005, 'im_glass')
        self.window_stickers(s, u, 0, -XW + .0004)
        self.pocket(s, u, w)
        T.screws([(u + a * (hw - .012), y) for a in (-1, 1) for y in (y0 + .16, y1 - .24)], -XW + .011)
        for a in (-1, 1):                                       # latches at the foot of the frame plate
            T.box((u + a * (hw - .022), y0 + .055, -XW + .013), (.010, .040, .008), 'im_steel_dark', .002)
        self.blind_box(s, u, hw + .010, w['yBottom'], 2 * hw - .024)

    def pocket(self, s, u, w):
        """Dark lining between the inner and the outer pane, where the open door leaf stands."""
        cy, h = (w['yTop'] + w['yBottom']) / 2, w['yTop'] - w['yBottom']
        self.S.at(side_frame(s)).loft((u, cy, w['width'] + .02, h + .02, w['radius']), [(.002, -XW - .003), (0, -XW - .042)], 'im_dark')

    def window_stickers(self, s, u, dx, z):
        """Film on the windows beside the priority seats (N6-14, N4-05, N5-06)."""
        if not any(q['moquette'] == 'priority' and q['side'] == ('mountain' if s > 0 else 'sea') and q['kind'] == 'long' and q['z'][0] - .1 < s * u < q['z'][1] + .1 for q in self.L['seats']):
            return
        K = V(INT['stickers'])
        (w, h), top, B = K['priorityWindow']['size'], K['priorityWindow']['top'], K['babyBadge']
        F, r, x = side_frame(s), B['diameter'] / 2, u + dx + B['fromCentre']
        self.quad(F, u + dx - w / 2, u + dx + w / 2, top - h, top, z, 'priority_window')
        self.quad(F, x - r, x + r, B['y'] - r, B['y'] + r, z, 'baby_badge')

    def large_window(self, s, u, w):
        """The pane lies in a panel set back into the wall, between two uprights that guide the blind, over a sill (N6-12, N6-14, N1)."""
        S, T, G = (b.at(side_frame(s)) for b in (self.S, self.T, self.G))
        U, cover = V(INT['windowUnit'])['large'], V(INT['windowUnit'])['coverY'][0]
        hw, up, (s0, s1), out, back, h = U['half'], U['upright'], U['sillY'], U['proud'], U['recess'], U['openingHalf']
        cy, gh, r = (w['yTop'] + w['yBottom']) / 2, w['yTop'] - w['yBottom'] - .030, w['radius'] - .004
        shape = (u, cy, 2 * h, gh, r)
        q = hw - .010
        S.sheet([(u - q, s0 + .008), (u + q, s0 + .008), (u + q, cover + .012), (u - q, cover + .012)], -XW - back, 'im_frame', [rrect(*shape, 6)])
        T.loft(shape, [(0, -XW - back), (-.002, -XW - back - .002), (-.004, -XW - back - .012), (-.010, -XW - back - .015), (-.012, -XW - back - .022)], 'im_alu')
        T.loft(shape, [(-.0115, -XW - back - .020), (-.019, -XW - back - .021), (-.020, -XW - .050)], 'im_rubber')
        G.sheet(rrect(u, cy, 2 * h - .036, gh - .036, r - .014), -XW - back - .021, 'im_glass')
        S.loft((u, cy, w['width'] + .004, w['yTop'] - w['yBottom'] + .004, w['radius']), [(0, -XW - back - .004), (0, -XW - .060)], 'im_dark')
        for a in (-1, 1):
            c = u + a * (hw - up / 2)
            S.box((c, (s1 + cover) / 2 + .004, -XW + (out - back) / 2 - .001), (up, cover - s1 + .012, out + back + .002), 'im_frame', .002)
            i = c - a * (up / 2 + .0008)                         # guide of the blind in the inner face
            T.box((i, (s1 + cover) / 2, -XW + .004), (.0016, cover - s1, .030), 'im_alu')
            T.box((i - a * .0008, (s1 + cover) / 2, -XW + .008), (.0008, cover - s1, .007), 'im_dark')
        S.box((u, (s0 + s1) / 2, -XW + (out + .006 - back) / 2), (2 * hw + .004, s1 - s0, out + .006 + back), 'im_frame', .003)
        self.window_stickers(s, u, V(INT['stickers'])['priorityWindow']['large'], -XW - back - .0195)
        self.blind_box(s, u, hw + .004, s1 - .010, 2 * (hw - up) - .008)

    def blind_box(self, s, u, hw, sill, cloth):
        """Aluminium box of the roller blind above a window (N6-12, N6-14)."""
        T = self.T.at(side_frame(s))
        U = V(INT['windowUnit'])
        (y0, y1), off = U['coverY'], U['coverOff']
        P = [(-(XW - off), y0 + .006), (-(XW - off + .003), y0), (-XW, y0), (-XW, y1), (-(XW - off + .014), y1), (-(XW - off + .003), y1 - .008), (-(XW - off + .003), y0 + .018)]
        n = max(1, round(hw / .15))
        for i in range(n):                                      # in pieces, so that the light per corner can follow the box
            T.prism(P, 'x', u - hw + 2 * hw * i / n, u - hw + 2 * hw * (i + 1) / n, 'im_blind_box')
        for a in (-1, 1):                                       # cream caps at the ends
            T.box((u + a * hw, (y0 + y1) / 2 - .001, -XW + off / 2 + .001), (.010, y1 - y0 + .006, off + .002), 'im_frame', .002)
        self.shades.append((s, s * u, cloth, sill + .010, y0 + .006))                        # the blind itself: see shade_cloth
        T.screws([(u + a * (hw - .02), (y0 + y1) / 2 + .008) for a in (-1, 1)], -XW + off - .003)

    def doorway(self, s, d):
        F = side_frame(s, d)
        S, T = self.S.at(F), self.T.at(F)
        p0, p1 = V(DW['pillar'])
        H = V(DW['header'])
        (y0, y1), (t0, t1), hs = H['panelY'], H['stripY'], H['stripHalf']
        inner = lambda y: lining(y) - .024
        for q in (-1, 1):                                       # stainless door posts, following the curve of the side
            a, b = sorted((q * p0, q * p1))
            T.curved(a, b, FLOOR, t0, inner, 'im_steel', 12, .05)
            self.post_edge(T, q, p0, y0, inner)
            T.box((q * (p1 + .006), (FLOOR + t0) / 2, -XW + .004), (.012, t0 - FLOOR, .008), 'im_alu', .002)
            T.screws([(q * (p1 - .008), y) for y in (1.55, 1.95, 2.35, 2.75, 3.15)], -(XW - .025))
            U = V(DW['handrail'])                                # flat grab rail on the post
            ry0, ry1 = U['y']
            x = q * U['u']
            T.box((x, (ry0 + ry1) / 2, -(XW - .078)), (U['width'], ry1 - ry0, .020), 'im_chrome', .006, 3)
            for y in (ry0 + .018, ry1 - .018):
                T.box((x, y, -(XW - .048)), (.030, .034, .060), 'im_chrome', .005)
        # header panel with the frame for notices; above it the strip that carries the panel
        n = -(XW - .022)
        S.sheet([(-p0, y0), (p0, y0), (p0, y1), (-p0, y1)], n, 'im_wall', depth=.05)
        T.box((0, y0 - .004, n - .006), (2 * p0, .012, .030), 'im_alu', .002)
        T.box((0, (t0 + t1) / 2, -(XW - .008)), (2 * hs, t1 - t0, .044), 'im_steel', .003)
        S.line(-.30, y1 - .004, -.16, y1 - .004, n + .001, .006, 'im_dark'); S.line(.30, y1 - .004, .44, y1 - .004, n + .001, .006, 'im_dark')
        fx0, fx1, fy0, fy1 = H['frame']
        T.loft(((fx0 + fx1) / 2, (fy0 + fy1) / 2, fx1 - fx0 - .024, fy1 - fy0 - .024, .003), [(.012, n), (.012, n + .007), (.009, n + .009), (.002, n + .009), (0, n + .005), (0, n)], 'im_alu')
        T.screws([(x, y) for x in (-p0 + .02, p0 - .02) for y in (y0 + .025, y1 - .025)], n + .001)
        R = V(DW['routeMap'])
        (u0, u1), (v0, v1) = R['u'], R['y']
        if d:                                                   # smaller where the lamp and its label need the room
            k = V(DW['mapOnLampDoor'])['scale']
            c, h = (u0 + u1) / 2, (u1 - u0) / 2 * k
            u0, u1, v1 = c - h, c + h, v0 + (v1 - v0) * k
        self.quad(F, u0, u1, v0, v1, n + .0098, 'route_map')
        if d:                                                   # "use the centre door" lamp at the end doors only (W1, N4-10, N5-10, N9)
            A = V(DW['cutoutLampAt'])
            l0, l1, ly0, ly1 = A['lamp']
            T.box(((l0 + l1) / 2, (ly0 + ly1) / 2 + .014, n + .006), (l1 - l0, .036, .014), 'im_frame', .004)
            k = FB().at(F)
            k.box(((l0 + l1) / 2, (ly0 + ly1) / 2 + .014, n + .0135), (l1 - l0 - .022, .018, .002), 'im_cutout_lamp', .001)
            self.lamps.append((f"cutout_lamp_{'L' if s > 0 else 'R'}_{1 + DOORS.index(d)}", k))
            u0, u1, v0, v1 = A['sticker']
            self.quad(F, u0, u1, v0 + .004, v1 + .004, n + .0112, 'use_centre_door')
        # poster places on the curve above the doors: clear bands with sprung clips and a numbered disc each (N9, N4-10, N5-10)
        A = V(DW['adPositions'])
        side = 0 if s < 0 else 12
        for i, u in enumerate(A['offset']):
            k = 4 * DOORS.index(d) + (i if s < 0 else 3 - i) + 1 + side
            self.quad(F @ self.on_cove(A['numberY'] + .013), u - .012, u + .012, -.012, .012, .0012, f'num_{k}')
        gap, clip = A['pairGap'], A['clipY']
        arc = [self.cove(clip - .034, i / 10, .0045) for i in range(11)]
        for u in (-.547, .0, .535, 1.06, -1.10):
            for q in ((-1, 1) if abs(u) < 1 else (1 if u < 0 else -1,)):
                x = u + q * gap / 2
                bm = bmesh.new()
                A_, B_ = ([bm.verts.new((x + e, y, -r)) for r, y in arc] for e in (-.011, .011))
                for i in range(10):
                    bm.faces.new((A_[i], B_[i], B_[i + 1], A_[i + 1]))
                T.add(bm, 'im_adband')
                T.at(F @ self.on_cove(clip - .018))              # sprung plate with two screws
                T.box((0 + x, 0, .003), (.027, .036, .006), 'im_steel', .002); T.cyl((x, -.016, .006), .0035, .024, 'x', 'im_steel_dark', 8)
                T.screws([(x + k * .007, .006) for k in (-1, 1)], .0065, .0035)
                T.at(F)
        for i, u in enumerate((-.80, -.273, .267, .797)):
            if self.printed(s, d, i):
                self.quads.append((F, u - .2575, u + .2575, 0, 1, None, self.printed(s, d, i), 'cove'))
        T.box((-.80, 3.215, -(XW - .010)), (.065, .078, .024), 'im_frame', .006)      # small cover beside the post
        self.leaf(s, d)

    @staticmethod
    def post_edge(T, q, p0, y1, inner):
        """Bright strip on the inner edge of a door post, slanting back towards the leaf, with its screws (N6-12, N4-09)."""
        n = 12
        bm = bmesh.new()
        R = [[bm.verts.new((q * x, y, -inner(y) + z)) for x, z in ((p0 + .004, .0012), (p0 + .001, .0012), (p0 - .010, -.010), (p0 - .010, -.0290))] for y in (FLOOR + (y1 - FLOOR) * i / n for i in range(n + 1))]
        for A, B in zip(R, R[1:]):
            for i in range(3):
                f = (A[i], A[i + 1], B[i + 1], B[i])
                bm.faces.new(f[::-1] if q > 0 else f)
        T.add(bm, 'im_chrome')

    def printed(self, s, d, i):
        """Posters over the doors: notices of the railway and invented advertisements in turn."""
        k = (DOORS.index(d) * 4 + i + (5 if s > 0 else 0))
        return ['notice_ic', 'ad_4', None, 'notice_area', 'ad_10', None, 'ad_14', 'notice_manner', None, 'ad_6', 'notice_ic', 'ad_12'][k % 12]

    @staticmethod
    def cove(y, t, off=0.0):
        """Point (distance from the axis, height) on the curve between side and ceiling, t = 0..1 upwards from y; off = into the room."""
        r, yc = COVE['radius'], COVE['yStart']
        a0 = math.asin(min(1, (y - yc) / r))
        a = a0 + (math.pi / 2 - a0) * min(t / .55, 1)
        return (XW - r + (r - off) * math.cos(a) - max(0, t - .55) / .45 * .155, yc + (r - off) * math.sin(a))

    @staticmethod
    def on_cove(y):
        """Frame on the curve at height y, to be used within the frame of a side: z points into the room."""
        r, yc = COVE['radius'], COVE['yStart']
        a = math.asin(min(1, max(0, (y - yc) / r)))
        return Matrix.Translation((0, y, -(XW - r + r * math.cos(a)))) @ Matrix.Rotation(a, 4, 'X')

    def leaf(self, s, d):
        """Inner faces of the two leaves of a door."""
        W = body.SIDE['doorOpening'] / 2 + .012
        yb, yt = body.SIDE['doorSill'] + .024, 3.03
        g = V(DW['leafEdge'])
        LW = V(DW['leafWindow'])
        zc, wy = .335, (LW['yBottom'] + LW['yTop']) / 2
        skin = lambda y: width(y) - .0695                       # the weather strip of the body ends 2 mm behind it
        for q in (-1, 1):
            b, t, gl = (FB().at(side_frame(s)) for _ in range(3))
            x0, x1 = sorted((q * .020, q * W))
            hole = rrect(q * zc, wy, LW['width'] + .014, LW['yTop'] - LW['yBottom'] + .014, .097)
            b.curved_sheet(x0, x1, yb, 1.9, skin, [(x0, 1.9), (x1, 1.9), (x1, yt), (x0, yt)], 'im_door', [hole], 10, .003)
            n = -skin(2.4)
            shape = (q * zc, wy, LW['width'] + .002, LW['yTop'] - LW['yBottom'] + .002, .092)
            rim = LW['frame'] + .0025                              # metal rim around the black rubber
            t.loft(shape, [(rim, n), (rim, n + .002), (rim - .003, n + .0034), (.006, n + .0034), (0, n + .0015)], 'im_alu')
            t.loft(shape, [(.0005, n + .0020), (-.010, n + .0015), (-.012, n - .012)], 'im_rubber')
            gl.sheet(rrect(q * zc, wy, shape[2] - .022, shape[3] - .022, .081), n - .0125, 'im_glass')
            su, sv = shape[2] / 2 + rim / 2 + .002, shape[3] / 2 + rim / 2 + .002
            t.screws([(q * zc + a * su, y) for a in (-1, 1) for y in (2.2, 2.45, 2.7)] + [(q * zc + a * .10, wy + k * sv) for a in (-1, 1) for k in (-1, 1)], n + .0030, .003)
            t.curved(x0, x1, yb, g['kickPlateTop'], lambda y: skin(y) - .002, 'im_steel', 3)
            t.screws([(q * u, y) for u in (.06, .24, .42, .60) for y in (yb + .02, g['kickPlateTop'] - .02)], -skin(1.25) + .0035, .004)
            e = sorted((q * .0005, q * .026))
            t.curved(*e, yb, yt, lambda y: skin(y) - .003, 'im_rubber', 14, .02)
            t.curved(*sorted((q * .024, q * .034)), yb, yt, lambda y: skin(y) - .004, 'im_alu', 14, .004)
            px, py = q * g['pull'][0], g['pull'][1]                       # recessed pull
            t.loft((px, py, .020, .080, .0095), [(.007, n + .0005), (.006, n + .003), (0, n + .003), (-.002, n - .006)], 'im_alu')
            t.sheet(rrect(px, py, .018, .078, .008), n + .0008, 'im_steel_dark')
            if q > 0:
                t.rect_line(.036, 2.89, .123, 3.014, n + .0008)
                t.screws([(.058, 2.955), (.10, 2.955), (.058, 2.91), (.10, 2.91)], n + .0015, .004)
            z = s * d
            num = {(1, -1): 'door_1', (1, 1): 'door_3', (-1, -1): 'door_4', (-1, 1): 'door_2'}[(s, q)]
            Q = [(px * 1.38 - .014, px * 1.38 + .014, g['numberY'] - .014, g['numberY'] + .014, n + .0012, num),
                 (q * .205 - .043, q * .205 + .043, 2.325, 2.44, n - .011, 'mind_door_l' if q < 0 else 'mind_door_r')]
            if q < 0 and not (self.wheel and s > 0 and d < 0):   # none on the door of the wheelchair space (N9)
                K = V(INT['stickers'])['serviceInfo']
                Q.append((*K['fromDoor'], *K['y'], n - .011, 'service_info'))
            half = 'a' if q * s > 0 else 'b'
            self.leaves.append((f"door_{'L' if s > 0 else 'R'}{1 + DOORS.index(d)}_{half}_in", d, b, t, side_frame(s), Q, gl))

    # ---- ceiling -----------------------------------------------------------------------
    def ceiling(self):
        S, T, E = (b.at(Matrix.Identity(4)) for b in (self.S, self.T, self.E))
        z0, z1 = self.z0, self.z1
        toilet = self.toilet
        a, b = V(SEC['slotHalf'])
        c, d = V(SEC['lampHousing'])
        r, yc = COVE['radius'], COVE['yStart']
        arc = [(XW - r + r * math.cos(t), yc + r * math.sin(t)) for t in (math.pi / 2 * i / 8 for i in range(9))]
        sec = [(XW, JOINT), *arc, (1.0, CEIL + .002), (d, CEIL + .004)]
        zs = [z0 + (z1 - z0) * i / 16 for i in range(17)]

        def run(sec, m, s, lo=z0, hi=z1, out=S, smooth=True):
            bm = bmesh.new()
            Z = [z for z in zs if lo + .02 < z < hi - .02]
            R = [[bm.verts.new((s * x, y, z)) for x, y in sec] for z in [lo, *Z, hi]]
            for A, B in zip(R, R[1:]):
                for i in range(len(sec) - 1):
                    f = (A[i], B[i], B[i + 1], A[i + 1])
                    bm.faces.new(f if s > 0 else f[::-1])
            out.add(bm, m)
        for s in (1, -1):
            hi = toilet['z'][0] - .055 if toilet and s > 0 else z1
            run(sec, 'im_ceiling', s, z0, hi)
            h = CEIL - .012                                     # lamp housing with stepped inner rails, then the dark air slot
            run([(d, CEIL + .004), (d, h), (d - .012, h - .004), (c + .075, h - .004), (c + .070, h - .012), (c + .040, h - .012), (c + .036, h - .004), (c + .012, h - .004), (c, h + .004), (c, CEIL + .03)], 'im_lamp_house', s, z0, hi)
            run([(c, CEIL + .03), (a, CEIL + .03)], 'im_dark', s, z0, hi)
            run([(a, CEIL + .03), (a, CEIL - .004), (a - .010, CEIL - .006), (a - .012, CEIL)], 'im_alu', s, z0, hi, T)
            z = z0 + .5
            while z < hi - .1:
                T.box((s * (a + b) / 2, CEIL + .006, z), (b - a, .02, .012), 'im_alu')
                z += 1.0833
        gh, at = V(SEC['grille']['half']) - .010, z0             # the middle panel, open where the grilles are
        for g in [*(sorted(g) for g in sorted(self.L['ceiling']['grilles'], key=min)), None]:
            lo, hi = (g[0] + .055, g[1] - .055) if g else (z1, z1)
            for q in (1, -1):
                run([(a - .010, CEIL), (0, CEIL)], 'im_ceiling_mid', q, at, lo)
                if g:
                    run([(a - .010, CEIL), (gh, CEIL)], 'im_ceiling_mid', q, lo, hi)
            at = hi
        if toilet:                                              # over the passage beside the toilet
            z = toilet['z'][0] - .055
            run([(.5, CEIL), (a - .02, CEIL)], 'im_ceiling_mid', 1, z, z1)
        for z in sorted(set([q for g in self.L['ceiling']['grilles'] for q in g] + [-3.25 - 1.083, 3.25 + 1.083])):   # joints of the middle panels
            if z0 + .1 < z < z1 - .1:
                T.box((0, CEIL - .0008, z), (2 * a - .02, .002, .004), 'im_seam')
        for g in self.L['ceiling']['grilles']:
            self.grille(*sorted(g))
        for z in DOORS:                                         # curved strips over the end of each poster range (N9, N1)
            for q in (-1, 1):
                zz = z + q * 1.18
                for s in (1, -1):
                    if toilet and s > 0 and zz > 7.3:
                        pass
                    P = [(s * (x - .0035), y - .0015, zz) for x, y in [(XW, 3.25)] + arc[1:] + [(1.0, CEIL)]]
                    T.tube(P, .0045, 'im_wall_trim', 5)
        # lamps: bare 40 W tubes between white lamp holders
        ly, lx, n = V(SEC['lamp']['y']), V(SEC['lamp']['half']), V(SEC['lamp']['length'])
        spots = []
        ce = self.L['ceiling']
        for z in ce['lamps']:
            for s in (1, -1):
                if toilet and s > 0 and z > 8:
                    continue
                spots.append((s, z - n / 2, z + n / 2))
        for q in ce.get('shortLamps', []):
            spots += [(s, *sorted(q['z'])) for s in ((1, -1) if q['side'] == 'both' else (1,) if q['side'] == 'mountain' else (-1,))]
        for s, a_, b_ in spots:
            E.cyl((s * lx, ly, (a_ + b_) / 2), .01625, b_ - a_ - .02, 'z', 'im_tube', 12)
            for q, z in ((-1, a_), (1, b_)):
                T.cyl((s * lx, ly, z + q * .006), .0175, .034, 'z', 'im_holder', 14, bevel=.003)
                T.box((s * lx, ly + .022, z + q * .012), (.034, .046, .026), 'im_holder', .007)
        self.lamp_spots = spots

    def grille(self, z0, z1):
        """Outlet grille of one circulation fan: eleven deep blades along the car, stiffeners across, black behind (N4-12, N6-12, N1)."""
        S, T = (b.at(Matrix.Identity(4)) for b in (self.S, self.T))
        h, f = V(SEC['grille']['half']) - .018, V(SEC['grille']['frameHalf'])
        a, b, deep = z0 + .055, z1 - .055, .026
        k = max(2, round((b - a) / .30))
        zs = [a + (b - a) * i / k for i in range(k + 1)]
        for lo, hi in zip(zs, zs[1:]):                           # in lengths, for the light is stored per corner
            S.box((0, CEIL + deep + .010, (lo + hi) / 2), (2 * h + .03, .002, hi - lo), 'im_dark')
            for i in range(11):
                T.box((-h + 2 * h * (i + .5) / 11, CEIL - .006 + deep / 2, (lo + hi) / 2), (.0065, deep, hi - lo), 'im_grille')
        for z in zs[1:-1]:
            T.box((0, CEIL + .001 + deep / 2, z), (2 * h, deep - .004, .005), 'im_grille')
        for s in (1, -1):
            S.box((s * (h + f) / 2, CEIL - .006, (a + b) / 2), (f - h, .014, b - a), 'im_grille', .003)
            T.sheet_x(s * (h + .001), a, b, CEIL - .004, CEIL + deep + .010, -s, 'im_grille')
        for z in (a, b):
            S.box((0, CEIL - .006, z), (2 * f, .014, .034), 'im_grille', .003)

    def hanging_ads(self):
        T = self.T.at(Matrix.Identity(4))
        h, top = V(SEC['ad']['half']), V(SEC['ad']['topY'])
        for k, z in enumerate(self.L['ceiling']['ads']):
            T.box((0, top + .012, z), (2 * h + .012, .030, .012), 'im_frame', .002)
            for x in (-.33, .33):
                T.box((x, CEIL - .012, z), (.03, .03, .02), 'im_alu', .002)
            if z in self.L['ceiling'].get('adsEmpty', ()):
                continue
            for out in (1, -1):
                F = end_frame(z, out)
                for i, x in enumerate((-h / 2, h / 2)):
                    name = f"ad_{(2 * k + i + (6 if out < 0 else 0)) % 14 + 1}"
                    self.quads.append((F, x - h / 2 + .0008, x + h / 2 - .0008, top - .364, top, .0012, name, 'paper'))
                    n = 2 * k + (i if out > 0 else 1 - i) + 1
                    self.quad(F, x - .011, x + .011, top + .003, top + .025, .0068, f'num_{n}')

    # ---- racks, straps and their bars ---------------------------------------------------
    def rack_spans(self, s):
        """Stretches with a luggage rack as (z0, z1), and whether each end stands at a doorway."""
        z0, z1 = self.z0, self.z1
        if self.toilet and s > 0:
            z1 = self.toilet['z'][0] - .055
        R = [(z0, -6.5 - PART, False, True), (-6.5 + PART, -PART, True, True), (PART, 6.5 - PART, True, True), (6.5 + PART, z1, True, False)]
        if self.wheel and s > 0:                                 # no rack over the wheelchair space (N9)
            first = min(q['z'][0] for q in self.L['seats'] if q['side'] == 'mountain' and q['z'][0] > self.wheel['z'][1])
            R[1] = (first, -PART, True, True)
        return R

    def racks(self):
        T = self.T
        tubes = V(SEC['rack']['section'])
        st = V(SEC['rack']['stationsFromDoor'])
        for s in (1, -1):
            T.at(side_frame(s))
            for z0, z1, d0, d1 in self.rack_spans(s):
                a, b = sorted((s * z0, s * z1))
                da, db = (d0, d1) if s > 0 else (d1, d0)
                for r, y, q in tubes:
                    T.tube(dense([(a + (.012 if da else .03), y, -r), (b - (.012 if db else .03), y, -r)], .5), q, 'im_chrome', 12 if q > .012 else 8, cap=False)
                near = min(DOORS, key=lambda d: min(abs(z0 - d), abs(z1 - d)))
                S_ = [u for d in DOORS for q in (-1, 1) for u in (s * d + q * x for x in st) if a + .15 < u < b - .15]
                S_ = sorted({round(u, 2) for u in S_})
                for u, full in [(a if da else a + .035, da), *((x, None) for x in S_), (b if db else b - .035, db)]:
                    self.bracket(u, bool(full), tubes)

    def bracket(self, u, end, tubes):
        """Cast arm of the rack. At a doorway it carries the head of the pole and shows the tube ends as buttons."""
        T = self.T
        P = [(.972, 2.955), (.978, 2.942), (.995, 2.936), (1.010, 2.944), (1.058, 3.004), (1.075, 3.012), (1.36, 2.988), (1.378, 2.988), (1.392, 3.0),
             (1.396, 3.02), (1.396, 3.205), (1.385, 3.205), (1.350, 3.095), (1.335, 3.068), (1.30, 3.052), (1.05, 3.062), (1.036, 3.054)]
        T.prism([(-x, y) for x, y in P], 'x', u - .0045, u + .0045, 'im_cast', .0015)
        T.box((u, 3.125, -(XW - .003)), (.034, .165, .006), 'im_cast', .002)
        if end:
            q = 1 if self.outward(u) else -1
            for r, y, w in tubes:
                dome = [(w * 1.35 * math.sin(math.radians(t)), .012 * math.cos(math.radians(t))) for t in (0, 22, 45, 68, 90)]
                T.lathe([*dome, (w * 1.35, -.002)] if q > 0 else [(w * 1.35, .002), *[(r_, -x_) for r_, x_ in dome[::-1]]], (u + q * .0045, y, -r), 'x', 'im_cast', 14)

    def outward(self, u):
        """True when the nearest doorway lies on the +x side of the local coordinate u."""
        return u < min(DOORS, key=lambda d: abs(u - d))

    def partitions(self):
        """Seat-end boards with their pole and grab bar (N1, N2)."""
        Q = SEC['partition']
        ax, top, bot, pole, gy = V(Q['aisleHalf']), V(Q['topY']), V(Q['panelBottomY']), V(Q['poleHalf']), V(Q['grabY'])
        seats = self.L['seats']
        for st in seats:
            if st['kind'] != 'long':
                continue
            s = 1 if st['side'] == 'mountain' else -1
            for k, z in enumerate(st['z']):
                near = min(abs(abs(z) - x) for x in (6.5 + PART, 6.5 - PART, PART))
                doorway = near < .03
                other = not doorway and not (abs(z - self.z0) < .06 or abs(z - self.z1) < .06 or (self.toilet and abs(z - self.toilet['z'][0] + .055) < .02))
                if not (doorway or other):
                    continue
                out = -1 if k == 0 else 1                       # side away from the seat, along z
                F = end_frame(z, out)
                S, T = self.S.at(F), self.T.at(F)
                g = s * out                                     # +1: the wall stands to the right
                X = lambda v: g * v
                board = rpoly([(X(ax), bot), (X(1.374), bot), (X(1.398), 1.62), (X(1.398), top), (X(ax), top)][::g], [.055, .02, .05, .01, .06][::g])
                S.sheet(board, .008, 'im_board'); S.at(end_frame(z, -out)).sheet([(-x, y) for x, y in board][::-1], .008, 'im_board')
                S.at(F)
                T.tube([(x, y, 0) for x, y in rpoly_open([(X(1.392), top), (X(ax), top), (X(ax), bot), (X(1.37), bot)], .06)], .0115, 'im_steel', 8)
                # stainless box under the seat end
                foot = [(X(.876), bot - .004), (X(.972), FLOOR + .006), (X(1.300), FLOOR + .006), (X(1.340), FLOOR + .055), (X(1.352), bot - .004)]
                T.prism(foot[::g], 'z', -.012, .008, 'im_steel', .002)
                T.screws([(X(1.0), FLOOR + .022), (X(1.24), FLOOR + .022)], .009, .005)
                T.tube(dense([(X(pole), top + .004, 0), (X(pole), 2.955, 0)], .28), .0155, 'im_chrome', 12, cap=False)
                T.cyl((X(pole), top + .008, 0), .021, .010, 'y', 'im_chrome', 14, bevel=.003)
                # the grab bar swings out towards the doorway and ends in the wall beside the post (N6-12, N2)
                T.tube(dense(bent([(X(pole), gy, 0), (X(pole + .085), gy, .042), (X(1.30), gy, .050), (X(1.398), gy, .050)], .04), .2), .0135, 'im_chrome', 10, cap=False)
                if s > 0 and doorway and k == 1 and abs(abs(z + PART) - 6.5) < .03:
                    # emergency door cock behind a hinged lid with a red frame, beside both end doors of the 山側 (N1, N3, N9)
                    L = V(Q['cockLid'])
                    cx, cy, w, h, b = X(L['x']), L['y'], L['width'], L['height'], L['frame']
                    T.box((cx, cy, .009), (w - 2 * b - .002, h - 2 * b - .002, .003), 'im_steel', .0005)     # clear of the frame, whose shade would darken the corners
                    T.loft((cx, cy, w, h, .008), [(0, .008), (0, .0118), (-.001, .0124), (-b, .0124), (-b, .0100)], 'im_red')
                    T.cyl((cx, cy - h / 2 + .031, .017), .0125, .015, 'z', 'im_chrome', 18, bevel=.003)
                    for q in (-1, 1):
                        hx, hy = cx + q * .061, cy + h / 2 + .005
                        T.cyl((hx, hy, .0115), .0042, .034, 'x', 'im_steel', 10)
                        T.box((hx, hy + .009, .0085), (.032, .014, .002), 'im_steel', .0005)
                        T.screws([(hx - .008, hy + .010), (hx + .008, hy + .010)], .009, .003)

    def strap_bars(self):
        T = self.T.at(Matrix.Identity(4))
        B = SEC['strapBar']
        x, lo, hi = V(B['half']), V(B['lowY']), V(B['highY'])
        cross = V(B['crossBarFromDoor'])
        r, m = .0158, 'im_chrome'
        j = cross[0]
        z0, z1 = self.z0, self.z1
        ends = {1: (z0, self.toilet['z'][0] - .055 if self.toilet else z1), -1: (z0, z1)}
        for s in (1, -1):
            e0, e1 = ends[s]
            for d in DOORS:
                T.tube(dense([(s * x, hi, d - j), (s * x, hi, d + j)]), r, m, 12, cap=False)
            runs = [(e0, -6.5 - j, True), (-6.5 + j, -j, False), (j, 6.5 - j, False), (6.5 + j, e1, True)]
            for a, b, wall in runs:
                bend = .085
                P = [(s * x, hi, a), (s * x, lo, a), (s * x, lo, b), (s * x, hi, b)]
                if wall and a == e0:
                    P = P[1:]
                    P[0] = (s * x, lo, a + .006)
                if wall and b == e1:
                    P = P[:-1]
                    P[-1] = (s * x, lo, b - .006)
                T.tube(dense(bent(P, bend), .35), r, m, 12, cap=False)
                if wall:
                    e = a if a == e0 else b
                    T.box((s * x, lo, e + (.006 if a == e0 else -.006)), (.062, .062, .012), 'im_chrome', .004)
        for d in DOORS:
            for q in (-1, 1):
                z = d + q * j
                for s in (1, -1):
                    T.box((s * x, hi, z), (.072, .078, .072), 'im_joint', .013, 3)
                    T.tube(dense([(s * x, hi, z), (s * x, CEIL + .002, z)], .2), .0135, m, 12, cap=False)
                    T.cyl((s * x, CEIL - .002, z), .033, .010, 'y', 'im_alu', 16, bevel=.003)
                T.tube(dense([(-x, hi, z), (x, hi, z)], .25), .0135, m, 12, cap=False)
        for c in (3.25 - .75, 3.25 + .75):
            for k in (1, -1):
                z = k * c
                for s in (1, -1):
                    T.tube(dense([(s * x, lo, z), (s * x, CEIL + .002, z)], .2), .0125, m, 12, cap=False)
                    T.cyl((s * x, CEIL - .002, z), .031, .010, 'y', 'im_alu', 16, bevel=.003)
                    T.box((s * x, lo + .012, z), (.036, .040, .036), 'im_chrome', .008)
                    T.box((s * x, hi, z), (.034, .034, .034), 'im_chrome', .008)
                T.tube(dense([(-x, hi, z), (x, hi, z)], .25), .0125, m, 12, cap=False)
        # places of the straps: [x, y, z, axis (0 = bar along the car, 1 = across), kind (0 = grey, 1 = orange)]
        R = INT['strapRule']
        pr = lambda z: 1 if any(st['moquette'] == 'priority' and st['kind'] == 'long' and st['z'][0] - .02 < z < st['z'][1] + .02 for st in self.L['seats']) else 0
        for s in (1, -1):
            e0, e1 = ends[s]
            for d in DOORS:
                n = V(R['overDoor'])
                self.straps += [[s * x, hi, d + .365 * (i - (n - 1) / 2), 0, 0] for i in range(n)]
            for a, b, wall in [(e0, -6.5 - j, True), (-6.5 + j, -j, False), (j, 6.5 - j, False), (6.5 + j, e1, True)]:
                L = b - a
                n = V(R['betweenDoors']) if not wall else 3 if L < 1.2 else 4 if L < 1.6 else V(R['carEnd'])
                m0, m1 = .14, .14
                for i in range(n):
                    z = a + m0 + (L - m0 - m1) * i / (n - 1)
                    self.straps.append([s * x, lo, z, 0, pr(z)])
        for d in DOORS:
            for z in (d - j, d + j):
                self.straps += [[q * V(R['crossBarHalf']), hi, z, 1, 0] for q in (-1, 1)]
        for k in (1, -1):
            for c in (2.5, 4.0):
                self.straps += [[q * V(R['crossBarHalf']), hi, k * c, 1, 0] for q in (-1, 1)]

    # ---- seats -------------------------------------------------------------------------
    def bench(self, M, n, groups, L, m, dx=0.0):
        """Bucket bench of n places along local x, centred; the wall lies towards -z as in the side frames."""
        S, T, Q = self.S.at(M), self.T.at(M), self.Q.at(M)
        p = L / n
        phase = round(M.translation.z * 7) + (1 if M.translation.x > 0 else 0)
        seams = [0]
        for g in groups:
            seams.append(seams[-1] + g)
        seams = set(seams)
        back = [(1.262, 1.520), (1.252, 1.560), (1.256, 1.610), (1.268, 1.680), (1.280, 1.745), (1.290, 1.795), (1.2955, 1.822), (1.298, 1.833), (1.2995, 1.840), (1.301, 1.847), (1.304, 1.858),
                (1.309, 1.885), (1.316, 1.918), (1.327, 1.943), (1.342, 1.958), (1.360, 1.964), (1.394, 1.962)]
        seat = [(1.275, 1.528), (1.220, 1.541), (1.165, 1.549), (1.120, 1.554), (1.105, 1.5555), (1.090, 1.557), (1.060, 1.560), (1.000, 1.566), (.945, 1.571), (.900, 1.572), (.868, 1.565),
                (.846, 1.549), (.834, 1.524), (.831, 1.495), (.838, 1.463), (.856, 1.440), (.900, 1.430), (.990, 1.430)]
        fr = [0, .012, .03, .07, .14, .22, .30, .40, .50, .60, .70, .78, .86, .93, .97, .988]
        xs = [((i + f) * p, i, f) for i in range(n) for f in fr] + [(L, n - 1, 1.0)]

        def groove(i, f):
            """Depth of the joint between places, deeper at the seams of the covers."""
            e, k = (f, i) if f < .5 else (1 - f, i + 1)
            w = e * p
            if k in seams:
                return .015 * math.exp(-(w / .0065) ** 2) + .010 * math.exp(-(w / .045) ** 2)
            return .0022 * math.exp(-(w / .007) ** 2) + .0085 * math.exp(-(w / .040) ** 2)

        def surface(prof, disp, part):
            """UV: four different covers side by side (interior_tex.seat_covers), back in the upper half, cushion in the lower."""
            bm = bmesh.new()
            uv = bm.loops.layers.uv.new('Seat')
            unrolled = bm.verts.layers.float_vector.new('unrolled')  # the surface as one flat piece, for the light map (bake_interior.unwrap)
            R, at = [], {}
            run = [0]
            for a, b in zip(prof, prof[1:]):
                run.append(run[-1] + math.dist(a, b))
            for x, i, f in xs:
                row = []
                for j, (d, y) in enumerate(prof):
                    a, b = Vector(prof[max(j - 1, 0)]), Vector(prof[min(j + 1, len(prof) - 1)])
                    t = (b - a).normalized()
                    nrm = Vector((t.y, -t.x))                   # out of the cushion
                    h = disp(i, f, d, y)
                    q = Vector((d, y)) + nrm * h
                    row.append(bm.verts.new((x - L / 2, q.y, -q.x + dx)))
                    row[-1][unrolled] = (x, run[j], 1)
                    at[row[-1]] = (i + f, (y - 1.50) / .47 if part == 0 else run[j] / run[-1])
                R.append(row)
            for A, B in zip(R, R[1:]):
                for j in range(len(prof) - 1):
                    bm.faces.new((A[j], B[j], B[j + 1], A[j + 1]))
            for row, flip in ((R[0], False), (R[-1], True)):
                bm.faces.new(row if flip else row[::-1])
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            for fc in bm.faces:
                place = math.floor(sum(at[v][0] for v in fc.verts) / len(fc.verts)) if len(fc.verts) == 4 else 0
                for lp in fc.loops:
                    u, v = at[lp.vert]
                    lp[uv].uv = (((place + phase) % 4 + min(max(u - place, 0), 1)) / 4, 1 - (part + min(max(v, .004), .996)) / 2)
            Q.add(bm, m)
        bump = lambda f, a, b, k=.06: 1 / (1 + math.exp(-(f - a) / k * 4)) * 1 / (1 + math.exp((f - b) / k * 4))

        def d_back(i, f, d, y):                                # hollow for the shoulders, stitched line at 1.84 m
            hollow = -.022 * math.cos((f - .5) * math.pi) ** 2 * math.exp(-((y - 1.74) / .12) ** 2)
            tuck = bump(f, .14, .86, .10)
            crease = -tuck * (.012 * math.exp(-((y - 1.840) / .006) ** 2) + .011 * math.exp(-((y - 1.838) / .030) ** 2)) + .005 * tuck * math.exp(-((y - 1.895) / .026) ** 2)
            k = min(1, max(0, (y - 1.53) / .05)) * min(1, max(0, (1.95 - y) / .02 + .4))
            return hollow + crease - groove(i, f) * k

        def d_seat(i, f, d, y):                                # two hollows for the legs, tuck line near the back
            fade = min(1, max(0, (y - 1.445) / .075)) if d < .92 else 1            # the front edge is one roll
            fade *= fade * (3 - 2 * fade)
            if d > 1.26 or y < 1.45:
                return 0
            hollow = -.024 * math.cos((f - .5) * math.pi) ** 1.5 * math.exp(-((d - 1.02) / .13) ** 2) if 0 < f < 1 else 0
            e = d - 1.105 - .05 * (2 * f - 1) ** 2
            crease = -bump(f, .16, .84, .09) * (.010 * math.exp(-(e / .009) ** 2) + .008 * math.exp(-(e / .034) ** 2))
            joint = i if f < .5 else i + 1                       # at the front the cushion runs on nearly straight within a cover (N6-12, N1)
            return hollow + crease - groove(i, f) * fade * (1 if joint in seams else .30 + .55 * min(1, max(0, (d - .90) / .16)))
        surface(back, d_back, 0)
        surface(seat, d_seat, 1)
        # perforated front plate in its frame, leaning inwards to the floor
        top, foot = (.872, 1.436), (.974, FLOOR + .012)
        t = (Vector(foot) - Vector(top))
        ln = t.length
        ang = math.atan2(foot[0] - top[0], top[1] - foot[1])
        K = Matrix.Translation((0, top[1], -top[0] + dx)) @ Matrix.Rotation(ang, 4, 'X')
        # one sheet of steel, perforated in two fields; plain between them, at the foot and at the joints
        q, h = V(SEC['seat']['kickPlate']), L / 2 - .006
        a1, a2 = q['upper'], q['upper'] + q['band']
        a3 = a2 + q['lower']
        k = max(1, round(L / 1.22))
        U = [-h + 2 * h * i / k for i in range(k + 1)]
        S.at(M @ K)
        for u0, u1 in zip(U, U[1:]):
            for y0, y1 in ((-a1, 0), (-a3, -a2)):
                S.sheet([(u0 + .014, y0), (u1 - .014, y0), (u1 - .014, y1), (u0 + .014, y1)], 0, 'im_kick')
            for y0, y1 in ((-a2, -a1), (-ln, -a3)):
                S.sheet([(u0 + .014, y0), (u1 - .014, y0), (u1 - .014, y1), (u0 + .014, y1)], 0, 'im_kick_plain')
            for x0, x1 in ((u0, u0 + .014), (u1 - .014, u1)):
                S.sheet([(x0, -ln), (x1, -ln), (x1, 0), (x0, 0)], 0, 'im_kick_plain')
        T.at(M @ K)
        for u in U[1:-1]:
            T.line(u, -ln, u, 0, .0006, .002, 'im_dark')
        T.box((0, -ln - .004, -.010), (2 * h, .012, .010), 'im_dark')

    def seats(self):
        for st in self.L['seats']:
            m = 'im_moquette_priority' if st['moquette'] == 'priority' else 'im_moquette'
            z0, z1 = st['z']
            if st['kind'] == 'long':
                s = 1 if st['side'] == 'mountain' else -1
                gap = .012
                a, b = z0 + gap, z1 - gap
                groups = st['groups'] if s > 0 else st['groups'][::-1]
                self.bench(side_frame(s, (a + b) / 2), st['seats'], groups, b - a, m)
            else:                                              # cross seat with its back to the end wall (N4-03, N4-07)
                x0, x1 = st['x']
                F = end_frame(z1, -1) @ Matrix.Translation((-(x0 + x1) / 2, 0, 0))
                self.bench(F, st['seats'], st['groups'], x1 - x0, m, XW)
                T = self.T.at(F)
                h = (x1 - x0) / 2
                T.prism([(.10, FLOOR + .006), (.424, FLOOR + .006), (.525, 1.43), (.05, 1.43)], 'x', -h - .012, -h, 'im_steel', .002)
                T.tube(bent([(-h - .016, 1.94, .02), (-h - .016, 1.945, .16), (-h - .016, 1.70, .50), (-h - .016, 1.52, .54), (-h - .016, 1.485, .40), (-h - .016, 1.48, .06)], .07), .0135, 'im_chrome', 12)

    # ---- wheelchair space, cab wall, end walls -------------------------------------------
    def wheelchair(self):
        L = {i['id']: i for i in self.L['items']}
        if 'heater' not in L:
            return
        S, T = self.S.at(side_frame(1)), self.T.at(side_frame(1))
        h, W = L['heater'], V(INT['stickers'])['wheelchair']
        a, b = h['z']
        x0, top, ft, kink, foot, lv = h['x'][0], h['yTop'], h['frontTopY'], h['kinkY'], h['bottomY'], h['louvre']
        back = .028                                              # the front bends inwards below the kink
        S.prism([(-XW, foot), (-(x0 + back), foot), (-x0, kink), (-x0, ft), (-XW, top)], 'x', a, b, 'im_heater', .004)
        n, py = -x0, h['panelTopY']
        S.line(a + .022, py, b - .022, py, n + .0006, .003)       # front panel, held by two screws and a slot at its foot
        for u in (a + .022, b - .022):
            S.line(u, kink, u, py, n + .0006, .003)
            S.box((u, (foot + kink) / 2 + .004, n - back / 2 + .0008), (.003, math.hypot(back, kink - foot) - .012, .001), 'im_seam', rot=Matrix.Rotation(math.atan2(back, kink - foot), 3, 'X'))
        cw = (lv['width'] - (lv['columns'] - 1) * lv['gap']) / lv['columns']
        (y0, y1), (d0, d1) = lv['y'], lv['topX']
        slope = (top - ft) / (XW - x0)
        ang = math.atan2(XW - x0, top - ft) - math.pi / 2
        for f in lv['fields']:                                   # slots in the front and in the sloping top, four columns to a field
            for i in range(lv['columns']):
                u = f + i * (cw + lv['gap'])
                for j in range(lv['rows']):
                    y = y0 + (y1 - y0) * j / (lv['rows'] - 1)
                    T.line(u, y, u + cw, y, n + .0008, .0058, 'im_dark')
                for j in range(lv['topRows']):
                    d = d0 + (d1 - d0) * j / (lv['topRows'] - 1)
                    T.box((u + cw / 2, ft + slope * (d - x0) + .0004, -d), (cw, .001, .0062), 'im_dark', rot=Matrix.Rotation(math.atan(slope), 3, 'X'))
        low = lambda y: n - back * (kink - y) / (kink - foot)
        for u in (a + .36, a + .72):
            T.cyl((u, foot + .034, low(foot + .034) + .001), .007, .004, 'z', 'im_dark', 12)
        T.loft((a + .062, foot + .030, .046, .014, .0069), [(.002, low(foot + .03) + .0016), (0, low(foot + .03) + .0018), (-.001, low(foot + .03) - .004)], 'im_steel')
        T.box((a + .062, foot + .030, low(foot + .03) + .0005), (.040, .009, .002), 'im_dark')
        # rail over the heater on flat steel arms screwed to the wall
        r = h['rail']
        u0, u1 = r['z']
        zr = -r['x']
        T.tube(dense([(u0, r['y'], zr), (u1, r['y'], zr)], .25), .0135, 'im_chrome', 12)
        py = r['y'] - .055                                        # middle of the plates on the wall
        way = Vector((0, r['y'] - .004, zr)) - Vector((0, py + .022, -XW + .006))
        for c, w in [(u0 + .024, .046)] + [(m + k * .019, .034) for m in r['brackets'] for k in (-1, 1)]:
            T.box((c, py, -XW + .002), (w, .050, .004), 'im_steel', .0015)
            T.box((c, py + .022 + way.y / 2, -XW + .006 + way.z / 2), (w, .005, way.length), 'im_steel', .0015, rot=Matrix.Rotation(-math.atan2(way.y, way.z), 3, 'X'))
            T.screws([(c + (0 if w > .04 else 0), py + k * .015) for k in (-1, 1)], -XW + .0045, .004)
        q = -6.5 + W['fromDoor']
        self.quad(side_frame(1), q - .041, q + .041, *W['y'], -XW + .0012, 'wheelchair')
        self.quad(side_frame(1), q - .034, q + .034, *W['pramY'], -XW + .0012, 'pram')
        # locker with the escape ladder, standing across the car on short feet in front of the heater
        l = L['ladder']
        (z0, z1), (x0, x1), top, foot = l['z'], l['x'], l['yTop'], FLOOR + .018
        S.at(Matrix.Identity(4)).box(((x0 + x1) / 2, (foot + top) / 2, (z0 + z1) / 2), (x1 - x0, top - foot, z1 - z0), 'im_lid', .005)
        F = end_frame(z0, -1)                                    # lid towards the wheelchair space: knob at the wall, hinges at the aisle
        X0, X1 = -x1, -x0
        T.at(F)
        for q in ((X0 + .012, foot + .014, X0 + .012, top - .018), (X1 - .010, foot + .014, X1 - .010, top - .018), (X0 + .012, foot + .014, X1 - .010, foot + .014), (X0 + .012, top - .018, X1 - .010, top - .018)):
            T.line(*q, .0008, .003)
        T.cyl((X0 + .040, 1.626, .003), .012, .008, 'z', 'im_chrome', 14, bevel=.002); T.box((X0 + .040, 1.626, .0074), (.0025, .011, .001), 'im_dark')
        for y in (foot + .12, top - .115):
            T.box((X1 - .010, y, .0022), (.007, .064, .005), 'im_steel', .001)
        for x in (x0 + .05, x1 - .05):
            for z in (z0 + .035, z1 - .035):
                T.at(Matrix.Identity(4)).cyl((x, FLOOR + .009, z), .014, .018, 'y', 'im_dark', 10)
        c = (X0 + X1) / 2 + .003
        self.quad(F, c - .071, c + .071, 1.752, 1.882, .0012, 'ladder')

    def section(self):
        """Outline of the saloon seen facing an end wall, from the frieze joint upwards."""
        r, yc = COVE['radius'], COVE['yStart']
        arc = [(XW - r + r * math.cos(t), yc + r * math.sin(t)) for t in (math.pi / 2 * i / 8 for i in range(9))]
        half = [(XW, 3.05), *arc, (1.0, CEIL + .012), (V(SEC['lampHousing'])[1], CEIL + .036)]       # ends hidden above the ceiling
        return [*half, *[(-x, y) for x, y in half[::-1]]]

    def blind(self, F, name, x0, x1, y0, y1, z, on=None):
        """Roller blind on the cab side of a window. The cloth hangs from y1, the origin of its node; its lower rail is a part of its own."""
        cloth, rail, up = FB(), FB(), Matrix.Translation((0, -y1, 0))
        nx, ny = 6, max(2, round((y1 - y0) / .12))
        for M, k in ((up @ F, z), (up @ F @ Matrix.Rotation(math.pi, 4, 'Y'), -z + .0015)):
            bm = bmesh.new()
            g = [[bm.verts.new(((x0 + (x1 - x0) * i / nx) * (1 if k == z else -1), y0 + (y1 - y0) * j / ny, k)) for i in range(nx + 1)] for j in range(ny + 1)]
            for j in range(ny):
                for i in range(nx):
                    q = (g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i])
                    bm.faces.new(q if k == z else q[::-1])
            cloth.at(M).add(bm, 'im_blind' if k == z else 'im_cab_blind')      # each side is lit by its own room
        rail.at(Matrix.Translation((0, -y0, 0)) @ F).box(((x0 + x1) / 2, y0, z), (x1 - x0, .016, .009), 'im_steel_dark', .003)
        if on is None:
            self.T.at(F).cyl(((x0 + x1) / 2, y1 + .012, z - .006), .017, x1 - x0 + .02, 'x', 'im_grey', 16)
        else:                                                    # hangs on the door: written in the frame of its leaf
            back = on.inverted()
            self.cabin.attach('partition_door').at(back @ F).cyl(((x0 + x1) / 2, y1 + .012, z - .006), .017, x1 - x0 + .02, 'x', 'im_grey', 16)
            for b in (cloth, rail):
                b.bm.transform(back)
        self.blinds.append((name, cloth, rail, y0, y1, on))

    def cab_wall(self):
        z = -8.25 if self.cab < 0 else 8.25
        F = end_frame(z, -self.cab)
        S, T, G = (b.at(F) for b in (self.S, self.T, self.G))
        d0, d1 = V(CW['doorX'])
        p0, p1 = V(CW['pillarX'])
        dy = V(CW['doorTopY'])
        kick = V(CW['kickY'])
        low = [(x, y) for y, x in ((FLOOR, lining(FLOOR)), (1.45, lining(1.45)), (1.7, lining(1.7)), (1.9, XW), (3.05, XW))]
        dw, aw = V(CW['driverWindow']), V(CW['assistWindow'])
        k0, k1 = V(CW['blackStripX'])
        W1 = ((dw['x'][0] + dw['x'][1]) / 2, (dw['y'][0] + dw['y'][1]) / 2, dw['x'][1] - dw['x'][0] - .03, dw['y'][1] - dw['y'][0] - .03, .075)
        ay0, ay1 = aw['y']
        ax1 = 1.325
        S.sheet([(p1, FLOOR), (p1, 3.05)] + [(-x, y) for x, y in low[::-1]], 0, 'im_wall', [rrect(*W1)])
        assist = [(d1, FLOOR)] + low + [(d1, 3.05), (d1, ay1), *arc_corner(ax1, ay1, .075, 1), *arc_corner(ax1, ay0, .075, 0), (d1, ay0)]
        S.sheet(assist, 0, 'im_wall')
        S.sheet(self.section(), 0, 'im_wall')
        # the cab side of the wall
        K, back = self.cabin.S.at(F @ Matrix.Rotation(math.pi, 4, 'Y')), lambda P: [(-x, y) for x, y in P][::-1]
        K.sheet(back([(p1, FLOOR), (p1, 3.05)] + [(-x, y) for x, y in low[::-1]]), .02, 'im_cab_wall', [back(rrect(*W1))])
        K.sheet(back(assist), .02, 'im_cab_wall')
        K.sheet(back(self.section()), .02, 'im_cab_wall')
        # door leaf, a little behind the wall, with its window up to the black mullion
        hinge = (d1 - .010, 0, -.024)
        D, L = Matrix.Translation(-Vector(hinge)), F @ Matrix.Translation(hinge)
        leaf, lg, lq = self.cabin.move('partition_door', L, (0, 1, 0, 0, -88), big=True)
        flip = lambda P: [(-x, y) for x, y in P][::-1]
        edge = [(d0, FLOOR + .015), (d1 - .004, FLOOR + .015), (d1 - .004, dy), (d0, dy)]
        leaf.at(D).sheet(edge, -.012, 'im_wall', [door_window(k0, ay0, ay1)], .024)
        leaf.at(D @ Matrix.Rotation(math.pi, 4, 'Y')).sheet(flip(edge), .036, 'im_cab_wall', [flip(door_window(k0, ay0, ay1))])
        small, behind = self.cabin.attach('partition_door', '_front').at(D), self.cabin.attach('partition_door').at(D)     # its fittings, lit per vertex: on the side of the saloon, and in the cab
        T.box(((d0 + d1) / 2, FLOOR + .008, 0), (d1 - d0, .014, .05), 'im_steel', .003)
        # stainless post beside the door and the frames of door and wall
        T.box(((p0 + p1) / 2, (FLOOR + 3.41) / 2, .010), (p1 - p0 - .012, 3.41 - FLOOR, .022), 'im_steel', .004)
        T.box((p1 - .001, (FLOOR + 3.08) / 2, .014), (.012, 3.08 - FLOOR, .036), 'im_alu', .003)
        T.box((d1 + .004, (FLOOR + 2.0) / 2, .006), (.012, 2.0 - FLOOR, .018), 'im_steel', .002)
        T.box(((p1 + d1) / 2, dy + .030, .008), (d1 - p1 + .02, .034, .024), 'im_alu', .004)
        T.box(((p1 + d1) / 2, dy + .006, -.004), (d1 - p1, .012, .010), 'im_rubber')
        T.box((d0 - .002, (FLOOR + dy) / 2, -.006), (.006, dy - FLOOR, .010), 'im_dark')
        T.box((d1 + .010, 3.035, .006), (.014, .12, .022), 'im_alu', .002)
        # black mullion between the windows of the door and the wall
        small.box(((k0 + d1) / 2 - .002, (ay0 + ay1) / 2, -.012), (d1 - k0 - .006, ay1 - ay0 + .01, .018), 'im_rubber', .003)
        T.box(((k1 + d1) / 2 + .002, (ay0 + ay1) / 2, .000), (k1 - d1 - .004, ay1 - ay0 + .01, .018), 'im_rubber', .003)
        # window rims
        rim = [(.018, 0), (.018, .006), (.013, .009), (.003, .009), (0, .004), (0, -.020)]
        T.loft(W1, rim, 'im_steel')
        T.loft(W1, [(.0005, -.003), (-.008, -.004), (-.010, -.016)], 'im_rubber')
        bm = bmesh.new()                                        # thickness of the wall around the assistant's window
        rows = [[bm.verts.new((x, y, z)) for z in (0, -.021)] for x, y in [(d1, ay1), *arc_corner(ax1, ay1, .075, 1), *arc_corner(ax1, ay0, .075, 0), (d1, ay0)]]
        for A, B in zip(rows, rows[1:]):
            bm.faces.new((A[0], A[1], B[1], B[0]))
        T.add(bm, 'im_steel')
        T.tube([(x, y, .004) for x, y in [(k1, ay1), *arc_corner(ax1, ay1, .075, 1), *arc_corner(ax1, ay0, .075, 0), (k1, ay0)]], .0085, 'im_steel', 8)
        small.tube([(x, y, -.008) for x, y in door_window(k0, ay0, ay1)[1:]], .0095, 'im_steel', 8)
        # panes; the blinds of the driver's window and of the door are down, as in N4-08
        G.sheet(rrect(*W1), -.010, 'im_glass'); lg.at(D).sheet(door_window(k0, ay0, ay1), -.024, 'im_glass')
        G.sheet([(k1, ay0), *arc_corner(ax1, ay0, .075, 0)[::-1], *arc_corner(ax1, ay1, .075, 1)[::-1], (k1, ay1)], -.010, 'im_glass')
        self.blind(F, 'driver', W1[0] - W1[2] / 2 - .02, W1[0] + W1[2] / 2 + .02, dw['y'][0] - .02, dw['y'][1] + .035, -.045)
        self.blind(F, 'door', d0 + .012, k0 + .02, ay0 - .02, ay1 + .025, -.056, L)
        # rail across the door window, handle, key hole
        ry = V(CW['railY'])
        small.tube(dense([(-.188, ry, .032), (.415, ry, .032)], .2), .0085, 'im_chrome', 10)
        for x in (-.182, .408):
            small.box((x, ry, .012), (.022, .026, .044), 'im_chrome', .004)
        hx, hy = V(CW['handle'])
        small.box((-.207, hy + .010, -.006), (.036, .105, .014), 'im_steel', .003); behind.box((-.207, hy + .010, -.040), (.036, .105, .010), 'im_steel', .003)
        behind.tube(bent([(-.205, hy, -.042), (-.205, hy, -.085), (-.112, hy - .004, -.085)], .012), .0085, 'im_chrome', 10)
        small.tube(bent([(-.205, hy, -.002), (-.205, hy, .040), (-.112, hy - .004, .040)], .012), .0085, 'im_chrome', 10)
        x, y = V(CW['keyhole'])
        small.cyl((x, y, -.008), .013, .008, 'z', 'im_steel', 14, bevel=.002)
        small.box((x, y - .001, -.0035), (.003, .012, .001), 'im_dark')
        # kick plates
        for t, a, b, n in ((T, -lining(1.25) + .004, p0, .002), (small, d0 + .002, d1 - .006, -.010), (T, d1 + .010, lining(1.25) - .004, .002)):
            t.box(((a + b) / 2, (FLOOR + kick) / 2, n), (b - a, kick - FLOOR, .004), 'im_steel', .001)
            t.screws([(a + .03 + (b - a - .06) * i / 3, kick - .014) for i in range(4)], n + .003, .004)
        # framed panel below the driver's window
        a0, a1, b0, b1 = V(CW['lowerPanel'])
        for q in ((a0, b0, a1, b0), (a0, b1, a1, b1), (a0, b0, a0, b1), (a1, b0, a1, b1)):
            w, h = abs(q[2] - q[0]) + .016, abs(q[3] - q[1]) + .016
            T.box(((q[0] + q[2]) / 2, (q[1] + q[3]) / 2, .002), (w, h, .007), 'im_alu', .002)
        T.screws([(x, y) for x in (a0, (a0 + a1) / 2, a1) for y in (b0, b1)] + [(x, (b0 + b1) / 2) for x in (a0, a1)], .006, .004)
        # lids in the frieze
        lid = lambda *q: self.small_lid(F, *q)
        l0, l1, m0, m1 = V(CW['lockerFrame'])
        sx = V(CW['lockerSplitX'])
        lid(l0, sx - .002, m0, m1, l0); lid(sx + .002, l1, m0, m1, l1)
        T.cyl((sx + .062, 3.285, .008), .010, .006, 'z', 'im_steel', 12, bevel=.002)
        q0, q1, r0, r1 = V(CW['switchBox'])
        S.box(((q0 + q1) / 2, (r0 + r1) / 2 - .004, .010), (q1 - q0, r1 - r0, .014), 'im_frame', .004)
        S.box(((q0 + q1) / 2, (r0 + r1) / 2 - .004, .0175), (.046, .030, .003), 'im_dark'); T.box(((q0 + q1) / 2 + .006, (r0 + r1) / 2 - .004, .021), (.014, .020, .008), 'im_frame', .002)
        x0, x1, y0, y1 = V(CW['noSmoking'])
        self.quad(F, x0, x1, y0, y1, .0072, 'no_smoking')
        x0, x1, y0, y1 = V(CW['clock'])                          # small display beside the window
        T.box(((x0 + x1) / 2, (y0 + y1) / 2, .012), (x1 - x0, y1 - y0, .024), 'im_grey', .004)
        T.box(((x0 + x1) / 2, y1 - .028, .0245), (x1 - x0 - .018, .022, .002), 'im_dark'); T.box(((x0 + x1) / 2, y1 - .058, .0245), (x1 - x0 - .018, .020, .002), 'im_board')
        y0, y1 = V(CW['doorPanelY'])
        lid(p1 + .012, k1 - .012, y0, y1)
        T.cyl((.11, y0 + .038, .007), .009, .004, 'z', 'im_steel', 12)
        self.call_unit(F, {k: V(CW[k]) for k in ('sosBox', 'displayBox', 'upperRight', 'speaker', 'numberPlate', 'sosSign')})
        lq.append((D, .030, .221, 2.048, 2.103, -.0095, 'cab_notice', False))
        T.box((0, 3.448, .012), (.98, .030, .012), 'im_frame', .002)    # hanger for a poster over the door
        self.trim_edges(F)

    def trim_edges(self, F):
        """Moulding in the corner between end wall, sides and ceiling."""
        T = self.T.at(F)
        sec = self.section()
        for g in (1, -1):
            T.tube(dense([(g * (lining(1.32) - .004), 1.32, .005), (g * (XW - .004), 1.9, .005), (g * (XW - .004), 3.04, .005)], .4), .006, 'im_alu', 6)
        T.tube([(x * .996, y - .004, .004) for x, y in sec], .0055, 'im_alu', 6)

    def picture_frame(self, F, x0, x1, y0, y1, pic):
        """Aluminium frame for a sheet of 515 x 364 mm."""
        S, T = self.S.at(F), self.T.at(F)
        w, h = x1 - x0, y1 - y0
        T.loft(((x0 + x1) / 2, (y0 + y1) / 2, w - .028, h - .028, .003), [(.014, .001), (.014, .010), (.011, .013), (.003, .013), (0, .008), (0, .001)], 'im_alu')
        S.sheet([(x0 + .012, y0 + .012), (x1 - .012, y0 + .012), (x1 - .012, y1 - .012), (x0 + .012, y1 - .012)], .003, 'im_board')
        if pic:
            self.quad(F, x0 + .015, x1 - .015, y0 + .014, y1 - .014, .0042, pic)

    def lid(self, F, x0, x1, y0, y1, hinge=None, latch=None, n=.005):
        S, T = self.S.at(F), self.T.at(F)
        S.box(((x0 + x1) / 2, (y0 + y1) / 2, n / 2), (x1 - x0, y1 - y0, n), 'im_lid', .0015)
        S.rect_line(x0 - .002, y0 - .002, x1 + .002, y1 + .002, .0006, .004)
        for y in ((y0 + .12, y1 - .12) if hinge is not None else ()):
            T.cyl((hinge, y, n), .0045, .045, 'y', 'im_steel', 8)
        if latch:
            T.lathe([(.0, .006), (.013, .005), (.015, .0)], (*latch, n), 'z', 'im_steel', 16)
            T.box((latch[0], latch[1], n + .0065), (.004, .016, .002), 'im_steel_dark')

    def call_unit(self, F, at):
        """Emergency call box with the lids beside it, above a wall (N4-08, N10)."""
        S, T = self.S.at(F), self.T.at(F)
        x0, x1, y0, y1 = at['sosBox']
        self.small_lid(F, x0 + .006, x1 - .002, y0, y1, x0 + .006)
        for i in range(5):                                      # slots, label, push button with its key hole, catch of the lid (N5-11)
            S.box((x0 + .069 + .0172 * i, 3.340, .0065), (.0062, .058, .002), 'im_dark')
        self.quad(F, x0 + .054, x0 + .146, 3.206, 3.306, .0075, 'sos_label')
        T.cyl((x0 + .092, 3.176, .010), .022, .010, 'z', 'im_dark', 22, bevel=.003); T.cyl((x0 + .092, 3.176, .0155), .0105, .003, 'z', 'im_amber', 16, bevel=.001)
        T.cyl((x0 + .126, 3.178, .0065), .0036, .001, 'z', 'im_dark', 10); T.box((x0 + .126, 3.173, .0065), (.003, .009, .001), 'im_dark')
        T.cyl((x1 - .018, 3.262, .0068), .006, .0016, 'z', 'im_steel_dark', 12)
        x0, x1, y0, y1 = at['displayBox']                       # framed window of smoked glass with a sign behind it
        for q in ((x0, y0, x1, y0), (x0, y1, x1, y1), (x0, y0, x0, y1), (x1, y0, x1, y1)):
            T.box(((q[0] + q[2]) / 2, (q[1] + q[3]) / 2, .004), (abs(q[2] - q[0]) + .010, abs(q[3] - q[1]) + .010, .008), 'im_lid', .0015)
        S.sheet([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], .0014, 'im_smoked')
        c = x0 + .075
        self.quad(F, c - .039, c + .039, y0 + .042, y0 + .119, .0022, 'sos_inner')
        x0, x1, y0, y1 = at['upperRight']
        self.small_lid(F, x0, x1, y0, y1, x1)
        x, y = at['speaker']                                    # perforated loudspeaker field
        for i in range(-3, 4):
            for j in range(-3, 4):
                if i * i + j * j < 12 and (i + j) % 2 == 0:
                    T.cyl((x + .0062 * i, y + .0062 * j, .0065), .0030, .001, 'z', 'im_dark', 6)
        self.number_plate(F, at['numberPlate'])
        self.quad(F, *at['sosSign'], .0012, 'sos_sign')

    def small_lid(self, F, x0, x1, y0, y1, hinge=None, n=.006):
        S, T = self.S.at(F), self.T.at(F)
        S.box(((x0 + x1) / 2, (y0 + y1) / 2, n / 2), (x1 - x0, y1 - y0, n), 'im_lid', .0015)
        S.rect_line(x0 - .002, y0 - .002, x1 + .002, y1 + .002, .0006, .004)
        for y in ((y0 + .045, y1 - .045) if hinge is not None else ()):
            T.cyl((hinge, y, n), .0045, .034, 'y', 'im_steel', 8)

    def number_plate(self, F, at):
        x0, x1, y0, y1 = at
        T = self.T.at(F)
        T.box(((x0 + x1) / 2, (y0 + y1) / 2, .001), (x1 - x0 + .036, y1 - y0 + .010, .0024), 'im_board', .0008)
        T.screws([(x, (y0 + y1) / 2) for x in (x0 - .009, x1 + .009)], .003, .003)
        self.quad(F, x0, x1, y0, y1, .003, 'car_number_' + self.car['id'])

    def frieze_left(self, F, toilet=False):
        """Small things over the left part of an end wall (N4-05, N4-07)."""
        S, T = self.S.at(F), self.T.at(F)
        x0, x1, y0, y1 = V(EW['switchBox'])
        S.box(((x0 + x1) / 2, (y0 + y1) / 2, .017), (x1 - x0, y1 - y0, .034), 'im_frame', .006)
        S.box(((x0 + x1) / 2 - .008, (y0 + y1) / 2 + .004, .035), (x1 - x0 - .030, y1 - y0 - .030, .003), 'im_lid', .001)
        x, y, r = V(EW['sensor'])
        T.lathe([(r * .30, .012), (r * .44, .013), (r * .50, .010), (r * .92, .008), (r, .003), (r, 0)], (x, y, 0), 'z', 'im_steel_dark', 24)
        T.cyl((x, y, .008), r * .36, .004, 'z', 'im_dark', 16)
        x0, x1, y0, y1 = V(EW['makerPlate'])
        T.box(((x0 + x1) / 2, (y0 + y1) / 2, .001), (x1 - x0, y1 - y0, .002), 'im_steel', .0008)
        for k in range(2):
            T.box(((x0 + x1) / 2, y0 + .012 + .014 * k, .0022), (x1 - x0 - .036, .005, .0006), 'im_seam')
        if toilet:
            self.quad(F, *V(EW['toiletSign']), .0012, 'toilet_sign')

    def low_right(self, F, g, extinguisher):
        """Niche of the fire extinguisher and the lid beside it, on the side g = 1 right, -1 left. The niche is a hole in the wall."""
        S, T = self.S.at(F), self.T.at(F)
        x0, x1, y0, y1 = V(EW['niche'])
        d = EW['niche']['depth'] if extinguisher else .115
        cx, cy, w, h = g * (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0
        S.box((cx, cy, -d - .001), (w, h, .002), 'im_wall')
        for q in (-1, 1):
            S.box((cx + q * (w / 2 + .001), cy, -d / 2), (.002, h, d), 'im_wall'); S.box((cx, cy + q * (h / 2 + .001), -d / 2), (w, .002, d), 'im_wall' if q > 0 else 'im_steel')
        T.loft((cx, cy, w - .016, h - .016, .003), [(.016, 0), (.016, .006), (.012, .008), (0, .008), (0, -.004)], 'im_alu')
        x0, x1, y0, y1 = V(EW['smallLid'])
        a, b = sorted((g * x0, g * x1))
        self.lid(F, a, b, y0, y1, g * x1, (g * (x0 + .025), y0 + .25))
        T.at(F).box((g * (.485 + 1.28) / 2, 2.022, .004), (1.28 - .485, .012, .008), 'im_alu', .002)
        if extinguisher:
            self.extinguisher(F, cx + .008, V(EW['niche'])[2] + .004)

    def extinguisher(self, F, x, y):
        """Powder extinguisher that fills its niche up to a finger's breadth, held by a strap (N4-05, N2)."""
        T = self.T.at(F)
        z, r, k = -.004, .060, 1.35                              # k: height of the bottle against its breadth, from N4-05
        h = lambda v: v * k                                      # heights along the bottle; the head keeps its shape
        H = h(.425)
        T.lathe([(.0, H), (.018, H), (.020, H - .022), (.032, H - .031), (.050, H - .050), (r, H - .086), (r, .012), (r - .006, .0)], (x, y, z), 'y', 'im_red', 28)
        T.lathe([(r + .002, .036), (r + .002, .002), (r - .010, .0)], (x, y, z), 'y', 'im_rubber', 28)
        T.cyl((x, y + H + .013, z), .0145, .042, 'y', 'im_steel', 14)
        T.prism([(x - .034, y + H + .037), (x + .070, y + H + .082), (x + .072, y + H + .073), (x - .012, y + H + .029)], 'z', z - .011, z + .011, 'im_rubber', .003)
        T.prism([(x - .038, y + H + .033), (x + .064, y + H + .033), (x + .068, y + H + .024), (x - .034, y + H + .019)], 'z', z - .011, z + .011, 'im_rubber', .003)
        T.lathe([(.018, .003), (.023, 0), (.018, -.003), (.013, 0), (.018, .003)], (x - .004, y + H + .062, z + .014), 'z', 'im_yellow', 16)
        T.tube(bent([(x - .012, y + H + .018, z), (x - .070, y + H + .014, z + .004), (x - .083, y + h(.33), z + .004), (x - .081, y + h(.20), z + .004), (x - .075, y + h(.16), z + .004)], .06), .009, 'im_rubber', 10)
        T.cyl((x - .075, y + h(.155), z + .004), .012, .08, 'y', 'im_red', 12, bevel=.002)
        T.lathe([(r + .0025, h(.312)), (r + .0035, h(.312) - .002), (r + .0035, h(.312) - .026), (r + .0025, h(.312) - .028)], (x, y, z), 'y', 'im_rubber', 28)
        T.box((x + .012, y + h(.312) - .014, z + r + .004), (.032, .028, .010), 'im_steel_dark', .003)
        self.quads.append((F @ Matrix.Translation((x, 0, z)), -1.05, 1.05, y + h(.045), y + h(.045) + 2.1 * r * 2.7, r + .0008, 'extinguisher_label', 'round'))

    def side_sign_cover(self, F, out):
        """Flat cover before the machine of the destination sign, in the corner between wall and ceiling (N10)."""
        q = V(EW['signCover'])
        s = -1 if out < 0 else 1                                 # the car side at the right hand of the viewer: end_frame turns x with out
        W = side_frame(s)
        z = -8.91 if out > 0 else 8.91
        zc = s * z
        near, far = zc - q['half'] if zc > 0 else zc + q['half'], s * (self.z0 if out > 0 else self.z1)
        a, b = sorted((near, far))
        r, yc, off = COVE['radius'], COVE['yStart'], q['off']
        top = yc + math.sqrt(r * r - (r - off) ** 2)
        S, T = self.S.at(W), self.T.at(W)
        S.sheet([(a, JOINT + .006), (b, JOINT + .006), (b, top), (a, top)], -(XW - off), 'im_lid')
        S.line(a, top - .001, b, top - .001, -(XW - off - .0008), .004, 'im_seam')
        arc = [(XW - r + r * math.cos(t), yc + r * math.sin(t)) for t in (math.asin((top - yc) / r) * i / 6 for i in range(6, -1, -1))]
        T.prism([(-(XW - off), JOINT + .006), (-(XW - off), top)] + [(-x, y) for x, y in arc[1:]] + [(-XW, JOINT + .006)], 'x', near - .006, near + .006, 'im_alu', .002)
        k = 1 if near < far else -1
        T.box((near + k * .009, (JOINT + top) / 2, -(XW - off - .002)), (.018, top - JOINT - .012, .005), 'im_alu', .001)
        T.cyl((near + k * .05, top - .03, -(XW - off - .003)), .010, .008, 'z', 'im_steel', 14, bevel=.002)
        T.box((far - k * .075, JOINT + .17, -(XW - off - .001)), (.010, .040, .002), 'im_dark')

    def end_wall(self, z, out):
        """Wall with the sliding gangway door (N4-01, N4-05, N4-07, N10)."""
        F = end_frame(z, out)
        S, T = self.S.at(F), self.T.at(F)
        front = out < 0
        toilet = bool(self.toilet) and front
        h, fr, dy, rc = V(EW['doorHalf']), V(EW['frameHalf']), V(EW['doorTopY']), V(EW['recess'])
        jamb = .418
        low = [(lining(FLOOR), FLOOR), (lining(1.45), 1.45), (lining(1.7), 1.7), (XW, 1.9), (XW, 3.05)]
        x0, x1, y0, y1 = V(EW['niche'])
        S.sheet([(jamb, FLOOR), *low, (jamb, 3.05)], 0, 'im_wall', [] if toilet else [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]])
        S.sheet([(-x, y) for x, y in [(jamb, FLOOR), *low, (jamb, 3.05)]][::-1], 0, 'im_wall')
        S.sheet(self.section(), 0, 'im_wall')
        # posts beside the door, up to the ceiling, and the panel over it
        for g in (1, -1):
            T.box((g * (jamb + fr) / 2, (FLOOR + 3.46) / 2, .007), (fr - jamb, 3.46 - FLOOR, .022), 'im_alu', .007, 3)
            S.box((g * (jamb + .001), (FLOOR + dy) / 2, -rc / 2 + .002), (.002, dy - FLOOR, rc - .004), 'im_steel')
            T.box((g * (fr + lining(1.25)) / 2, (FLOOR + 1.318) / 2, .002), (lining(1.25) - fr, 1.318 - FLOOR, .004), 'im_steel', .001)
        S.box((0, dy + .001, -rc / 2 + .002), (2 * jamb, .002, rc - .004), 'im_steel')
        T.box((0, dy + .009, .004), (2 * jamb, .010, .012), 'im_alu', .002)
        T.screws([(g * (jamb - .025), dy + .035) for g in (1, -1)], .001, .005)
        c0, c1, c2, c3 = V(EW['cardHolder'])
        if not toilet:
            T.box(((c0 + c1) / 2, (c2 + c3) / 2, .003), (c1 - c0, c3 - c2, .006), 'im_steel', .001)
            self.quad(F, c0 + .013, c1 - .013, c2 + .006, c3 - .012, .0066, 'record_card')
        T.box((0, 3.448, .012), (1.06, .030, .012), 'im_frame', .002)        # hanger for posters over the door (N2, N4-07)
        for x in (-.33, 0, .33):
            T.box((x, 3.452, .020), (.030, .020, .006), 'im_steel', .001)
        if toilet:                                              # two posters hang over the door of the Kuha
            for i, x in enumerate((-.2585, .2585)):
                self.quads.append((F, x - .2575, x + .2575, 3.076, 3.440, .019, ('ad_9', 'ad_13')[i], 'paper'))
        self.passage(z, out)
        self.end_door(z, out)
        # right part: frame, extinguisher and small signs; left part: lid with the map
        a, b, c, d = V(EW['frame'])
        if toilet:
            self.picture_frame(F, *V(EW['crossSeatFrame']), 'railway_map')
        else:
            self.picture_frame(F, a, b, c, d, 'ad_frame' if front else 'ad_11')
            self.low_right(F, 1, True)
            self.quad(F, *V(EW['extinguisherSign']), .0012, 'extinguisher_sign')
            m = V(EW['mapLid'])
            self.lid(F, *m, m[0], (m[1] - .038, 2.445))
            self.picture_frame(F @ Matrix.Translation((0, 0, .005)), -b, -a, c, d, 'railway_map')
            for x in (-1.33, -1.28):                             # two round key holes
                T.at(F).cyl((x, 2.83, .007), .011, .006, 'z', 'im_steel_dark', 14, bevel=.002)
            T.box((-(fr + 1.392) / 2, 2.008, .004), (1.392 - fr, .012, .008), 'im_alu', .002)
            self.frieze_left(F)
        if front and not self.toilet:
            self.call_unit(F, V(EW['callUnit']))
        else:
            self.quad(F, *V(EW['noSmoking']), .0012, 'no_smoking')
            p0, p1, p2, p3 = V(EW['plate'])
            S.at(F).box(((p0 + p1) / 2, (p2 + p3) / 2, .002), (p1 - p0, p3 - p2, .004), 'im_lid', .0015)
            T.at(F).loft(((p0 + p1) / 2, (p2 + p3) / 2, .072, .058, .006), [(.003, .004), (.002, .006), (0, .006), (-.001, .004)], 'im_wall_trim')
            self.number_plate(F, V(EW['numberPlate']))
        self.side_sign_cover(F, out)
        self.trim_edges(F)

    def passage(self, z, out):
        """Short passage behind the door, up to the coupling plane of the car."""
        F = end_frame(z, out)
        S, T = self.S.at(F), self.T.at(F)
        rc, dy, w = V(EW['recess']), V(EW['doorTopY']), .400
        a, b = -(rc + .034), -.262                                # behind the leaf; the bellows of the body begin there
        for g in (1, -1):
            S.sheet_x(g * w, a, b, FLOOR, dy - .01, -g, 'im_steel')
        S.box((0, dy - .009, (a + b) / 2), (2 * w, .002, a - b), 'im_steel')
        S.box((0, FLOOR - .004, (a + b) / 2), (2 * w, .010, a - b), 'im_plate')
        S.box((0, FLOOR - .003, -rc / 2 - .017), (2 * .418, .010, rc + .034), 'im_steel')       # sill under the leaf, with its rail
        T.box((0, FLOOR + .003, -rc - .015), (2 * .418, .006, .008), 'im_steel_dark', .001)
        # crossing plate over the coupling, resting on the one of the next car
        S.box((0, FLOOR + .003, (b - .497) / 2 + .004), (.74, .006, b + .497 + .02), 'im_plate', .001)
        T.box((0, FLOOR + .0065, b + .006), (.74, .004, .012), 'im_steel_dark', .001)
        # guide of the door over the opening
        T.box((0, dy - .012, -rc - .016), (2 * w, .030, .040), 'im_steel_dark', .002)

    def end_door(self, z, out):
        """Leaf of the gangway door. It slides to the right of somebody who faces the wall."""
        F = end_frame(z, out)
        b, t = FB().at(F), FB().at(F)
        G = FB().at(F)
        h, dy, rc = V(EW['doorHalf']), V(EW['doorTopY']), V(EW['recess'])
        wx, (w0, w1) = V(EW['windowHalf']), V(EW['windowY'])
        W = (.010, (w0 + w1) / 2, 2 * wx, w1 - w0, .072)
        x0, x1, y0, y1 = -h + .016, h, FLOOR + .008, dy - .004
        n = -rc
        out_ = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        b.sheet(out_, n, 'im_door_end', [rrect(*W)], .030)
        back = F @ Matrix.Translation((0, 0, 2 * n - .030)) @ Matrix.Rotation(math.pi, 4, 'Y')
        b.at(back).sheet([(-x1, y0), (-x0, y0), (-x0, y1), (-x1, y1)], n, 'im_door_end', [rrect(-W[0], *W[1:])])
        for M, g in ((F, 1), (back, -1)):                        # both faces look alike
            t.at(M)
            Q = (g * W[0], *W[1:])
            t.loft(Q, [(.016, n), (.016, n + .003), (.012, n + .005), (.004, n + .005), (0, n + .002)], 'im_alu')
            t.loft(Q, [(.0005, n + .002), (-.006, n + .001), (-.008, n - .015)], 'im_rubber')
            t.box((g * (x0 + x1) / 2, (y0 + 1.318) / 2, n + .001), (x1 - x0 - .004, 1.318 - y0, .004), 'im_steel', .001)
            t.box((g * -.342, 2.115, n + .0015), (.050, .060, .004), 'im_steel', .001)          # handle on its plate
            t.tube(bent([(g * -.342, 2.105, n + .002), (g * -.342, 2.105, n + .042), (g * -.342, 2.245, n + .042), (g * -.342, 2.245, n + .002)], .022), .0085, 'im_chrome', 10)
            t.screws([(g * -.342 + q, 2.095) for q in (-.015, .015)], n + .004, .004)
            t.box((g * .040, V(EW['railY']), n + .008), (.735, .014, .016), 'im_alu', .003)     # stop rail across the leaf
            t.box((g * .398, V(EW['railY']), n + .012), (.026, .046, .026), 'im_chrome', .004)
        t.at(F).box((x0 - .006, (y0 + y1) / 2, n - .014), (.016, y1 - y0, .032), 'im_rubber', .006, 3)      # buffer along the closing edge
        G.sheet(rrect(*W), n - .013, 'im_glass')
        k = 'front' if out < 0 else 'rear'
        x = V(EW['warning'])
        self.leaves_end.append((f'gangway_door_{k}_in', b, t, G, [(F, *x, n + .0012, 'end_door', False), (back, *x, n + .0012, 'end_door', False)], out))

    def toilet_box(self):
        """Outer walls of the toilet: the cabinet wall towards the saloon, the wall with the door towards the passage (N4-07)."""
        t = self.toilet
        if not t:
            return
        z0, z1 = t['z']
        x0 = t['x'][0]
        F = end_frame(z0 - .055, -1)
        S, T = self.S.at(F), self.T.at(F)
        n0, n1, n2, n3 = V(EW['niche'])
        r, yc = COVE['radius'], COVE['yStart']
        arc = [(-(XW - r + r * math.cos(q)), yc + r * math.sin(q)) for q in (math.pi / 2 * i / 8 for i in range(8, -1, -1))]
        wall = [(-lining(FLOOR), FLOOR), (-x0, FLOOR), (-x0, CEIL), *arc, (-XW, 1.9), (-lining(1.7), 1.7), (-lining(1.45), 1.45)]
        k = .035                                                 # the niche keeps clear of the corner post
        S.sheet(wall, 0, 'im_wall', [[(-n1 - k, n2), (-n0 - k, n2), (-n0 - k, n3), (-n1 - k, n3)]])
        K = F @ Matrix.Translation((-k, 0, 0))
        self.low_right(K, -1, False)
        m = V(EW['mapLid'])
        self.lid(F, m[0] + .02, -x0 - .040, 2.034, m[3], m[0] + .02, (-x0 - .068, 2.445))
        e0, e1, f0, f1 = m[0] + .013, -x0 - .033, 2.024, m[3] + .008      # bright moulding round it (N4-07)
        for cx, cy, w, h in ((e0, (f0 + f1) / 2, .012, f1 - f0 + .012), (e1, (f0 + f1) / 2, .012, f1 - f0 + .012), ((e0 + e1) / 2, f0, e1 - e0, .016), ((e0 + e1) / 2, f1, e1 - e0, .012)):
            T.box((cx, cy, .004), (w, h, .009), 'im_alu', .002)
        a, b, c, d = V(EW['frame'])
        self.picture_frame(F @ Matrix.Translation((0, 0, .005)), -b - .01, -a - .01, c, d, 'ad_3')
        S, T = self.S.at(F), self.T.at(F)
        for x in (-1.32, -1.27):
            T.cyl((x, 2.83, .007), .011, .006, 'z', 'im_steel_dark', 14, bevel=.002)
        self.frieze_left(F, True)
        S, T = self.S.at(F), self.T.at(F)
        T.box((-(x0 + lining(1.25)) / 2, (FLOOR + 1.318) / 2 - .02, .002), (lining(1.25) - x0, 1.278 - FLOOR, .004), 'im_steel', .001)
        T.box((-x0 - .010, (FLOOR + CEIL) / 2, .004), (.026, CEIL - FLOOR, .014), 'im_alu', .005, 3)          # corner post
        # side towards the passage
        F = frame((0, 0, 1), (-1, 0, 0), (x0, 0, 0))
        S, T = self.S.at(F), self.T.at(F)
        a, b = t['door']
        top, rc = 3.03, .045
        S.sheet([(z0 - .055, FLOOR), (a, FLOOR), (a, CEIL), (z0 - .055, CEIL)], 0, 'im_wall')
        S.sheet([(b, FLOOR), (z1 + .002, FLOOR), (z1 + .002, CEIL), (b, CEIL)], 0, 'im_wall')
        S.sheet([(a, top), (b, top), (b, CEIL), (a, CEIL)], 0, 'im_wall')
        for u, q in ((a, 1), (b, -1)):                           # frame, reveal
            T.box((u - q * .010, (FLOOR + CEIL) / 2, .004), (.028, CEIL - FLOOR, .014), 'im_alu', .005, 3)
            S.box((u + q * .001, (FLOOR + top) / 2, -rc / 2), (.002, top - FLOOR, rc), 'im_steel')
        T.box(((a + b) / 2, top + .008, .003), (b - a, .018, .012), 'im_alu', .003)
        S.box(((a + b) / 2, top + .001, -rc / 2), (b - a, .002, rc), 'im_steel')
        S.sheet([(a + .004, FLOOR + .022), (b - .004, FLOOR + .022), (b - .004, top - .004), (a + .004, top - .004)], -rc + .004, 'im_door')
        T.box(((a + b) / 2, FLOOR + .010, -.020), (b - a, .020, .056), 'im_steel', .003)
        T.box((a + .012, (FLOOR + top) / 2, -rc + .008), (.014, top - FLOOR - .03, .010), 'im_rubber', .003)
        hx = b - .070                                            # handle at the far edge, vacancy lamp and notice above it
        T.box((hx, 2.13, -rc + .006), (.034, .130, .006), 'im_steel', .001)
        T.tube(bent([(hx, 2.075, -rc + .006), (hx, 2.075, .004), (hx, 2.19, .004), (hx, 2.19, -rc + .006)], .02), .0080, 'im_chrome', 10)
        T.loft((hx, 2.255, .030, .014, .003), [(.004, -rc + .004), (.004, -rc + .008), (0, -rc + .008)], 'im_steel')
        T.box((hx, 2.255, -rc + .005), (.030, .014, .002), 'im_blackglass')
        c = (a + b) / 2 - .03
        self.quad(F, c - .055, c + .055, 2.42, 2.75, -rc + .0052, 'toilet_notice')
        self.quad(F, c - .030, c + .030, 2.80, 2.88, -rc + .0052, 'toilet_sign')
        kick = ((z0 - .053, a - .024), (b + .024, z1))
        for u0, u1 in kick:
            T.box(((u0 + u1) / 2, (FLOOR + 1.318) / 2 - .02, .002), (u1 - u0, 1.278 - FLOOR, .004), 'im_steel', .001)

    # ---- assembly ----------------------------------------------------------------------
    def build(self, parent):
        self.lamps, self.leaves, self.blinds, self.leaves_end, self.shades = [], [], [], [], []
        self.floor()
        for s in (1, -1):
            self.side(s)
        self.ceiling()
        self.hanging_ads()
        self.racks()
        self.partitions()
        self.strap_bars()
        self.seats()
        self.wheelchair()
        if self.cab:
            import cab
            self.cabin = cab.Cab(self)
            self.cab_wall()
        for z, out in ((self.z1, -1), (self.z0, 1)):
            if not (self.cab and z * self.cab > 0):
                self.end_wall(z, out)
        self.toilet_box()
        self.S.obj('saloon_lit', parent, smooth=40)
        self.Q.obj('saloon_seat', parent, smooth=40)
        self.T.obj('saloon_fine', parent, smooth=40)
        self.G.obj('saloon_glass', parent)
        self.E.obj('saloon_lamp', parent)
        for name, k in self.lamps:
            k.obj(name, parent)
        if self.cab:
            self.cabin.build(parent)
        for name, cloth, rail, y0, y1, on in self.blinds:
            to = parent if on is None else bpy.data.objects['partition_door']
            cloth.obj(f'cab_blind_{name}', to, (0, y1, 0))
            rail.obj(f'cab_blind_{name}_rail', to, (0, y0, 0))
        printed(self.quads, 'saloon_print', parent)
        for name, d, b, t, F, Q, g in self.leaves:
            o = b.obj(name, parent, (0, 0, d))
            t.obj(name + '_fine', o); g.obj(name + '_glass', o)
            printed([(F, *q, False) for q in Q], name + '_print', o)
        for name, b, t, g, Q, out in self.leaves_end:
            o = b.obj(name, parent)
            o['slide'] = round(out * V(EW['slide']), 4)
            t.obj(name + '_fine', o); g.obj(name + '_glass', o)
            printed(Q, name + '_print', o)
        n = node('shades', parent)                              # roller blinds of the windows: one cloth and one bar for all
        n['places'] = [round(v, 4) for q in self.shades for v in q]
        shade_cloth().obj('shade_cloth', n)
        shade_bar().obj('shade_bar', n, smooth=30)
        n = node('straps', parent)
        n['places'] = [round(v, 4) for q in self.straps for v in q]
        for kind, belt, ring in (('strap_grey', 'im_belt', 'im_ring'), ('strap_orange', 'im_belt_orange', 'im_ring_orange')):
            strap(belt, ring).obj(kind, n, smooth=60)
        return self


def rpoly_open(P, r):
    """Rounded corners on an open polyline of 2D points."""
    return [(v.x, v.y) for v in bent([(x, y, 0) for x, y in P], r, 6)]


def arc_corner(x, y, r, top):
    """Quarter circle at the right-hand corner (x, y) of a window, running clockwise from the top or into the bottom."""
    t0, t1, cy = (90, 0, y - r) if top else (0, -90, y + r)
    return [(x - r + r * math.cos(math.radians(t0 + (t1 - t0) * i / 6)), cy + r * math.sin(math.radians(t0 + (t1 - t0) * i / 6))) for i in range(7)]


def door_window(k0, y0, y1):
    """Window of the cab door: rounded on the left, square at the black mullion. Starts at the mullion, bottom."""
    x0, r = V(CW['doorWindow'])['x'][0], .075
    L = [(x0 + r - r * math.cos(t), y1 - r + r * math.sin(t)) for t in (math.pi / 2 * i / 6 for i in range(6, -1, -1))]
    B = [(x0 + r - r * math.cos(t), y0 + r - r * math.sin(t)) for t in (math.pi / 2 * i / 6 for i in range(7))]
    return [(k0, y0), (k0, y1), *L, *B]


def shade_cloth():
    """Cloth of a window blind: 1 wide, hanging from y = 0 to y = -1, seen from both sides. Scaled in place by the viewer."""
    b = Build()
    for q in (1, -1):
        bm = bmesh.new()
        g = [[bm.verts.new((q * (x - .5), -y / 6, q * .0004)) for x in (0, .5, 1)] for y in range(7)]
        for A, B in zip(g, g[1:]):
            for i in range(2):
                bm.faces.new((B[i], B[i + 1], A[i + 1], A[i]))
        b.add(bm, 'im_shade')
    return b


def shade_bar():
    """Bar along the lower edge with its finger grip, 1 wide."""
    b = Build()
    h = V(INT['windowUnit'])['bar']
    b.box((0, .001 - h / 2, 0), (1, h, .011), 'im_blind_bar', 0)
    b.box((0, -h - .002, .001), (1, .006, .006), 'im_blind_bar', 0)
    return b


def strap(belt, ring):
    """Hanging strap, pivot on the axis of the bar, bar along x (N4-11, N9)."""
    b = FB()
    R, drop, tube, out = .0172, V(SEC['strap'])['drop'], V(SEC['strap'])['ringTube'] / 2, V(SEC['strap'])['ringOuter'] / 2
    cy = -drop + out
    top = cy + out - tube                                       # axis of the ring at its highest point
    th = .0022
    loop = [(R * math.sin(a), R * math.cos(a)) for a in (math.radians(d) for d in range(-150, 151, 25))]
    side = [(.0062, -.034), (.0032, -.050), (.0030, -.088), (.0068, -.098), (tube + .0025, top + .001), (tube * .75, top - tube * .8), (0, top - tube - .0024)]
    path = [(-z, y) for z, y in side[::-1]] + loop + side[:-1]
    n = len(path)
    w = lambda y: V(SEC['strap'])['beltWidth'] / 2 * (1 if y > -.06 else 1 - .22 * min(1, (-.06 - y) / .035))
    bm = bmesh.new()
    rings = []
    for i, (z, y) in enumerate(path):
        a, c = Vector(path[(i - 1) % n]), Vector(path[(i + 1) % n])
        t = (c - a).normalized()
        nx = Vector((-t.y, t.x)) * th / 2
        h = w(y)
        rings.append([bm.verts.new((x, y + q * nx.y, z + q * nx.x)) for x, q in ((-h, -1), (h, -1), (h, 1), (-h, 1))])
    for i in range(n):
        A, B = rings[i], rings[(i + 1) % n]
        for k in range(4):
            bm.faces.new((A[k], A[(k + 1) % 4], B[(k + 1) % 4], B[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    b.add(bm, belt)
    for s in (1, -1):                                           # riveted plate
        b.at(Matrix.Rotation(math.pi * (s < 0), 4, 'Y')).sheet(rrect(0, -.069, .0125, .031, .006, 5), .0058, belt + '_plate', (), .0018)
        b.at(Matrix.Identity(4))
        for y in (-.059, -.079):
            b.cyl((0, y, s * .0062), .0030, .002, 'z', 'im_chrome', 8)
    b.box((0, R + .0030, 0), (.050, .0030, .017), 'im_grey', .001)       # saddle that holds the belt in its place on the bar (N9, N4-12)
    bm = bmesh.new()
    P = [[bm.verts.new(((out - tube + tube * math.cos(v)) * math.sin(u), cy + (out - tube + tube * math.cos(v)) * math.cos(u), tube * math.sin(v)))
          for v in (2 * math.pi * j / 9 for j in range(9))] for u in (2 * math.pi * i / 32 for i in range(32))]
    for i in range(32):
        for j in range(9):
            bm.faces.new((P[i][j], P[(i + 1) % 32][j], P[(i + 1) % 32][(j + 1) % 9], P[i][(j + 1) % 9]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    b.add(bm, ring)
    return b


def pictures(name):
    """Places in one of the pictures with printed matter: 'atlas' (saloon) or 'cab'."""
    if name not in PICTURES:
        PICTURES[name] = json.load(open(os.path.join(ROOT, 'assets', 'web', 'interior', name + '.json'), encoding='utf-8'))
    return PICTURES[name]


PICTURES = {}
PRINT_MATERIALS = ('im_print', 'im_decal', 'im_map', 'im_cab_print', 'im_cab_lit', 'im_cab_dial')


def printed(quads, name, parent):
    """Stickers, posters and signs as one mesh with its picture coordinates in the first UV set."""
    vs, fs, uvs, clear = [], [], [], []
    for M, x0, x1, y0, y1, z, pic, mode in quads:
        if pic == 'railway_map':                                # a sheet of its own: assets/web/interior/map.webp
            alpha, U = 2, lambda s, t: (s, t)
        else:
            at = pictures('cab' if pic.startswith('cab:') else 'atlas')
            size = at['size']
            px, py, pw, ph, alpha = at['items'][pic.removeprefix('cab:')]
            if pic.startswith('cab:'):
                alpha = {'lit': 4, 'dial': 5}.get(mode, 3)
            e = .5
            U = lambda s, t, px=px, py=py, pw=pw, ph=ph, size=size: ((px + e + (pw - 2 * e) * s) / size[0], 1 - (py + ph - e - (ph - 2 * e) * t) / size[1])
        nx, ny = {'cove': (4, 8), 'paper': (4, 3), 'round': (12, 1), 'cone': (24, 1)}.get(mode, (1, 1))
        k = len(vs)
        for j in range(ny + 1):
            for i in range(nx + 1):
                s, t = i / nx, j / ny
                if mode == 'cove':
                    r, y = Saloon.cove(V(DW['adPositions'])['clipY'] + .004, t, .0032)
                    p = (x0 + (x1 - x0) * s, y, -r)
                elif mode == 'round':                           # around a cylinder of radius z; x0..x1 = angle
                    p = (z * math.sin(x0 + (x1 - x0) * s), y0 + (y1 - y0) * t, z * math.cos(x0 + (x1 - x0) * s))
                elif mode == 'cone':                            # around a sloping edge: x0, x1 = radius below and above, y0..y1 = angle, z = height
                    r, q = x0 + (x1 - x0) * t, y0 + (y1 - y0) * s
                    p = (r * math.cos(q), z * t, r * math.sin(q))
                else:                                           # hanging paper is never quite flat
                    p = (x0 + (x1 - x0) * s, y0 + (y1 - y0) * t, z + (.004 * math.sin(math.pi * s) * (1 - t) if mode == 'paper' else 0))
                vs.append(M @ Vector(p))
                uvs.append(U(s, t))
        for j in range(ny):
            for i in range(nx):
                a = k + j * (nx + 1) + i
                fs.append((a, a + 1, a + nx + 2, a + nx + 1))
                clear.append(alpha)
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    lay = me.uv_layers.new(name='UVMap')
    for l in me.loops:
        lay.data[l.index].uv = uvs[l.vertex_index]
    used = [m for k, m in enumerate(PRINT_MATERIALS) if k in clear]
    for m in used:
        me.materials.append(mat(m))
    for p, k in zip(me.polygons, clear):
        p.material_index = used.index(PRINT_MATERIALS[k])
    me.shade_smooth()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    return o


def build(car):
    root = node(car['id'] + '_interior')
    return root, Saloon(car).build(root)
