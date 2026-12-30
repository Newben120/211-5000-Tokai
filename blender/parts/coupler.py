"""Couplers and the jumper hoses that hang with them.

Sources
  M3  k20tc.png, F-9   front view of the tight-lock coupler with the electric coupler below it
  M6  PT-cathcher      side view: guide cone, head outline, electric coupler, cable boot
  M4, M5               side silhouettes of the intermediate coupler and the hanging cable loops
Sizes are scaled from the skirt cut-out in M3 and the wheel in M6 (about +/-0.02 m). The coupler
height 0.88 m is PROVISIONAL (0.873 m measured on M4, no drawing seen). The pivot distance, the
intermediate head and the number of jumper cables are assumptions.

Both functions create the empty `name` at the pivot (rotates about local Y). z may be the coupling
face (10.0, as build.py passes it) or the pivot; the face always lies at |z| = 10.0.
"""
import math, os, sys
import bmesh
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lib'))
from core import Build, node
from bogie import plate, revolve, merge, rpoly, rect, circle, arc, spline, bolt, cached, place, _strap

FACE_Z = 10.0
HEIGHT = 0.88                 # provisional
PIVOT = 1.05                  # face to pivot pin, assumed
PAINT, HEAD, CAST, RUB, BOLT = 'mat_paint_bogie', 'mat_coupler_worn', 'mat_steel_cast', 'mat_rubber', 'mat_stainless_dull'
DUSTY = 'mat_rubber_grey'
K = .90                       # head and electric coupler were drawn 10 % too large (M3, M1)


def _pivot(name, parent, z, facing):
    """The pivot node at coupler height, and the distance from it to the coupling face."""
    f = 1 if facing > 0 else -1
    if abs(z) > FACE_Z - .4:
        z = f * (FACE_Z - PIVOT)
    return node(name, parent, (0, HEIGHT, z)), FACE_Z - abs(z)


# Local frame of the meshes: origin at the coupling face centre, +z outward. Seen from the front
# the guide cone is on the viewer's left, which is x < 0; head_front() is drawn with the cone at
# x > 0 and mirrored when the mesh is written.
def head_front():
    b = Build()
    # face plate outline measured on k20tc.png and F-9: raised centre at the top, chin at the bottom
    face = [(-.183, -.152, .012), (-.140, -.176, .02), (-.110, -.194, .012), (.060, -.194, .012), (.104, -.176, .01), (.112, -.150, .01), (.046, -.112, .012), (.046, -.084, .008), (.150, -.080, .012), (.183, -.060, .012),
            (.183, .152, .012), (.128, .160, .01), (.100, .186, .012), (-.100, .186, .012), (-.128, .160, .01), (-.183, .152, .012)]
    pocket = rpoly([(-.128, -.072, .008), (.002, -.072, .008), (.002, .096, .008), (-.128, .096, .008)])
    holes = [pocket, circle(.098, .137, .0245, 16), circle(-.098, .137, .0245, 16)]
    plate(b, rpoly(face), 'z', -.030, 0, HEAD, holes, .004)
    hull = [(-.172, -.146, .02), (-.104, -.184, .02), (.060, -.184, .02), (.056, -.090, .02), (.140, -.086, .02), (.172, -.056, .02), (.172, .146, .02), (.096, .177, .02), (-.096, .177, .02), (-.172, .146, .02)]
    plate(b, rpoly(hull), 'z', -.300, -.030, PAINT, [pocket], .008)
    # rust shows along the upper rim only; the rest is worn to a grey brown (M3)
    mi = b._mi('mat_coupler_rust')
    for y in (.118,):
        bmesh.ops.bisect_plane(b.bm, geom=[*b.bm.verts, *b.bm.edges, *b.bm.faces], dist=1e-5, plane_co=(0, y, 0), plane_no=(0, 1, 0))
    for f in b.bm.faces:
        c = f.calc_center_median()
        if c.y > .118 and c.z > -.031:
            f.material_index = mi
    b.box((-.063, .012, -.262), (.150, .190, .020), CAST)                                   # pocket floor
    for x in (.098, -.098):
        b.cyl((x, .137, -.026), .0245, .006, 'z', CAST, 16)
    # guide cone: straight root, then a four-sided point (front and side views)
    bm = bmesh.new()
    rings = []
    for x0, x1, y0, y1, z in ((.004, .134, -.072, .096, -.004), (.007, .131, -.066, .090, .060), (.054, .086, -.008, .030, .160), (.060, .080, -.002, .024, .166)):
        rings.append([bm.verts.new((x, y, z)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
    for A, B in zip(rings, rings[1:]):
        for i in range(4):
            bm.faces.new((A[i], A[(i + 1) % 4], B[(i + 1) % 4], B[i]))
    bm.faces.new(rings[-1])
    bm.faces.new(rings[0][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.bevel(bm, geom=[e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > .03], offset=.006, segments=1, affect='EDGES')
    b.add(bm, HEAD)
    for x in (.005, .1335):                                                                   # window through the root
        b.box((x, .012, .034), (.004, .078, .042), 'mat_mesh_dark')
    for c, d, rx, ry in (((.069, .0600, .1100), (0, .100, .060), .019, .024), ((.1085, .012, .1100), (.100, 0, .045), .030, .028)):   # openings in the upper and outer flanks (M3)
        q = Vector((0, 0, 1)).rotation_difference(Vector(d)).to_matrix().to_4x4()
        plate(b, [(rx * math.cos(math.pi * i / 10), ry * math.sin(math.pi * i / 10)) for i in range(20)], 'z', -.004, .0012, 'mat_mesh_dark', (), 0, matrix=Matrix.Translation(c) @ q)
    # rotating lock seen in the pocket, round the vertical pin
    b.cyl((-.004, .012, -.090), .056, .160, 'y', CAST, 20)
    b.box((-.034, .012, -.040), (.030, .150, .060), HEAD, .004, 1)
    # air pipe faces: main reservoir above, brake pipe below
    for x, y in ((0, .142), (.012, -.142)):
        revolve(b, [(.0275, -.002), (.0275, .004), (.0235, .006), (.019, .006), (.018, .002), (.0145, .002), (.013, .005), (.0105, .005), (.010, -.012), (0, -.012)], (x, y, 0), 'z', BOLT, 18)
    b.box((-.100, -.125, .004), (.130, .070, .010), HEAD, .004, 1)                            # lower wear block, right in F-9
    # side gear: lock lever housing on the cone side, release cylinder on the other
    b.box((.205, -.030, -.060), (.044, .170, .080), HEAD, .008, 1)
    b.box((.200, .010, -.150), (.050, .100, .110), PAINT, .010, 1)
    b.box((-.192, .015, -.052), (.018, .230, .034), BOLT, .004, 1)
    b.cyl((-.196, -.030, -.082), .026, .030, 'x', PAINT, 12)
    b.cyl((-.212, -.030, -.082), .014, .018, 'x', BOLT, 6)
    for x in (.183, -.183):
        for y in ((-.105, .125) if x < 0 else (.125,)):
            b.cyl((x * 1.02, y, -.105), .015, .020, 'x', BOLT, 6)
    # lug under the head from which the electric coupler hangs
    b.box((0, -.196, -.085), (.300, .024, .130), PAINT, .006, 1)
    b.bm.transform(Matrix.Diagonal((K, K, .95, 1)))
    return b


def electric():
    """Electric coupler with its roller cover closed (front view F-9, side view PT-cathcher)."""
    b = Build()
    yc = -.337
    for s in (1, -1):
        # side plate with inspection window; its front edge carries a forward-facing flange
        P = rpoly([(q[0], yc + q[1], *q[2:]) for q in ((-.155, -.124, .006), (-.030, -.124, .006), (-.026, -.050, .01), (-.008, -.036, .008), (-.008, .066, .01), (-.062, .100, .01), (-.212, .100, .01), (-.180, -.020, .01))])
        plate(b, P, 'x', *sorted((s * .190, s * .204)), HEAD, [rect(-.110, yc - .003, .056, .046, .008)], .003)
        b.box((s * .188, yc - .003, -.110), (.006, .066, .076), 'mat_mesh_dark')
        ax = 'x' if s > 0 else '-x'
        for z, y in ((-.140, yc - .066), (-.084, yc - .066), (-.124, yc - .096), (-.066, yc - .096)):
            bolt(b, (s * .204, y, z), ax, .008, .007, False)
        b.box((s * .220, yc + .022, -.013), (.048, .078, .010), HEAD, .002, 1)
        b.box((s * .218, yc - .094, -.040), (.044, .054, .024), HEAD, .004, 1)
        # spring and hanging bolt to the lug above
        b.box((s * .170, yc + .112, -.085), (.080, .018, .110), PAINT, .004, 1)
        for z in (-.112, -.058):
            b.cyl((s * .170, yc + .094, z), .016, .034, 'y', CAST, 10)
            b.cyl((s * .170, yc + .146, z), .010, .044, 'y', BOLT, 6)
    # roller cover, slightly drum shaped
    drum = [(-.080, yc - .096), (-.030, yc - .094)] + [(-.050 + .060 * math.cos(math.radians(a)), yc - .002 + .096 * math.sin(math.radians(a))) for a in range(-75, 76, 15)] + [(-.030, yc + .090), (-.080, yc + .092)]
    plate(b, drum, 'x', -.178, .178, 'mat_aluminium')
    b.box((0, yc - .004, -.100), (.360, .180, .070), PAINT, .006, 1)
    # tapering cable boot at the back, gland and two leads that rise to the car body
    bm = bmesh.new()
    d = Vector((0, -.60, -1)).normalized()
    A = [bm.verts.new(p) for p in ((-.160, yc - .072, -.130), (.160, yc - .072, -.130), (.160, yc + .080, -.130), (-.160, yc + .080, -.130))]
    B = [bm.verts.new(p) for p in ((-.095, yc - .098, -.325), (.095, yc - .098, -.325), (.095, yc - .012, -.345), (-.095, yc - .012, -.345))]
    for i in range(4):
        bm.faces.new((A[i], A[(i + 1) % 4], B[(i + 1) % 4], B[i]))
    bm.faces.new(A[::-1])
    bm.faces.new(B)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=.008, segments=1, affect='EDGES')
    b.add(bm, 'mat_paint_underfloor')
    for x in (-.045, .045):
        c = Vector((x, yc - .055, -.333))
        b.cyl(c + d * .020, .036, .050, d, CAST, 14)
        b.cyl(c + d * .052, .030, .024, d, BOLT, 6)
        b.tube(spline([c + d * .055, c + d * .110, (x * 1.2, yc - .165, -.500), (x * 1.6, yc - .175, -.600), (x * 2.4, yc - .090, -.705), (x * 3.0, yc + .120, -.775), (x * 3.2, yc + .400, -.800)], 3), .021, RUB, 8)
    # frame that ties the box to the shank
    for s in (1, -1):
        plate(b, _strap((-.085, yc + .125), (-.300, yc + .235), .018), 'x', *sorted((s * .118, s * .130)), PAINT, (), .002)
    b.bm.transform(Matrix.Diagonal((K, K, .95, 1)))
    return b


def shank(b, L, front):
    """Coupler shank from behind the head back to the pivot, with the joint and its pin."""
    z0 = -.295 if front else -.150
    revolve(b, [(0, z0 + .02), (.088, z0 + .02), (.092, z0), (.092, z0 - .035), (.070, z0 - .060), (.064, z0 - .080), (.064, -L + .110), (.072, -L + .080), (0, -L + .080)], (0, 0, 0), 'z', PAINT, 20)
    plate(b, _strap((-L, 0), (-L + .130, 0), .072, 5), 'x', -.032, .032, PAINT, (), .006)
    b.cyl((0, 0, -L), .034, .260, 'y', BOLT, 14)
    for s in (1, -1):
        b.box((0, s * .094, -L - .030), (.150, .030, .220), PAINT, .006, 1)
        b.cyl((0, s * .118, -L), .050, .018, 'y', CAST, 14)


def build_coupler_front(parent, name, z, facing):
    """Tight-lock coupler with electric coupler, face at |z| = 10.0. Returns the pivot empty."""
    root, L = _pivot(name, parent, z, facing)
    turn = facing < 0

    def mechanical():
        b = head_front()
        shank(b, L, True)
        # main reservoir and brake pipe hoses along the shank
        for s, y in ((1, .100), (-1, -.100)):
            b.tube(spline([(s * .040, y * 1.1, -.300), (s * .070, y * 1.12, -.370), (s * .115, y * .9 - .02, -.500), (s * .150, y * .5 - .05, -.650), (s * .185, y * .15 - .02, -.810), (s * .200, .110, -.900)], 3), .019, DUSTY, 8)
            b.cyl((s * .040, y * 1.1, -.300), .024, .045, 'z', BOLT, 6)
            b.cyl((s * .200, .118, -.903), .025, .040, 'y', BOLT, 6)
        o = Build()
        return merge(o, b, Matrix.Translation((0, 0, L)) @ Matrix.Scale(-1, 4, (1, 0, 0)))

    def electrical():
        b = electric()
        b.bm.transform(Matrix.Translation((0, 0, L)))
        return b
    tag = f'{L:.3f}'
    place(name + '_head', cached('coupler_front_' + tag, mechanical), root, turn)
    place(name + '_electric', cached('coupler_electric_' + tag, electrical), root, turn)
    return root


def mid_head(L):
    """Half of the joined intermediate coupler. M4 shows only a lens about 0.18 m high and 0.36 m long."""
    b = Build()
    revolve(b, [(0, 0), (.080, 0), (.090, -.006), (.092, -.040), (.088, -.046), (.088, -.090), (.078, -.140), (.066, -.170), (0, -.170)], (0, 0, 0), 'z', HEAD, 24)
    for s in (1, -1):
        plate(b, rpoly([(-.036, -.060, .01), (.036, -.060, .01), (.036, .060, .01), (-.036, .060, .01)]), 'z', -.046, 0, HEAD, (), .004,
              matrix=Matrix.Translation((s * .098, 0, 0)))
        for y in (.032, -.032):
            b.cyl((s * .106, y, -.022), .013, .060, 'z', BOLT, 6)
    b.box((0, .096, -.080), (.070, .030, .100), PAINT, .006, 1)
    shank(b, L, False)
    # air pipes under the shank with half unions at the coupling plane
    for x, y in ((.075, -.125), (-.075, -.125)):
        b.cyl((x, y, -.018), .032, .036, 'z', BOLT, 10)
        b.cyl((x, y, -.050), .024, .030, 'z', CAST, 8)
        b.tube(spline([(x, y, -.060), (x, y - .010, -.130), (x * 1.3, y - .045, -.250), (x * 1.8, y - .040, -.370), (x * 2.2, y + .060, -.450), (x * 2.3, y + .190, -.480)], 4), .018, DUSTY, 8)
        b.box((x * .75, y + .042, -.075), (.024, .070, .020), PAINT, .003, 1)
    return b


def jumpers(L):
    """Hanging cables of one car: halves of the loops across the gap and a loop under the car end (M4, M5)."""
    b = Build()
    base = .960 - HEIGHT
    b.box((0, base + .022, -.310), (1.400, .044, .050), 'mat_paint_underfloor', .006, 1)     # carrier under the end sill
    # halves meet their neighbour at the coupling plane, so the layout is symmetric in x
    for s in (1, -1):
        for x, low, r in ((.36, .235, .024), (.47, .275, .024), (.60, .330, .017)):
            y = low - HEIGHT
            b.cyl((s * x, base - .012, -.250), r * 1.55, .070, 'y', CAST, 12)
            b.cyl((s * x, base - .052, -.250), r * 1.25, .022, 'y', BOLT, 8)
            b.tube(spline([(s * x, base - .060, -.250), (s * x, base - .170, -.246), (s * x, base - .330, -.226), (s * x, y + .170, -.196), (s * x, y + .070, -.135), (s * x, y + .017, -.068), (s * x, y + .002, -.020)], 3) + [(s * x, y, -.008), (s * x, y, 0)], r, DUSTY, 8, cap=False)
    b.bm.transform(Matrix.Translation((0, 0, L)))
    return b


def build_coupler_mid(parent, name, z, facing):
    """Coupler between intermediate cars with air hoses and jumper cables. Returns the pivot empty.

    The jumper cables hang from the car body, not from the coupler, so their mesh is a child of
    `parent` and does not turn with the pivot.
    """
    root, L = _pivot(name, parent, z, facing)
    turn = facing < 0

    def head():
        b = mid_head(L)
        b.bm.transform(Matrix.Translation((0, 0, L)))
        return b
    tag = f'{L:.3f}'
    place(name + '_head', cached('coupler_mid_' + tag, head), root, turn)
    o = place(name + '_jumpers', cached('coupler_jumpers_' + tag, lambda: jumpers(L)), parent, turn)
    o.location = root.location
    return root
