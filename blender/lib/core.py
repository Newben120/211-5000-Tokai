"""Shared modelling helpers.

All geometry is authored directly in contract axes (x left, y up, z toward Nakatsugawa),
in metres, and exported with export_yup=False so glTF receives the same numbers.
"""
import math, os, sys
import bpy, bmesh
from mathutils import Vector, Matrix

# name: (base colour linear RGB, metallic, roughness, extras)
MATS = {
    'mat_stainless_body':  ((0.56, 0.55, 0.53), 1.0, 0.34, {}),
    'mat_stainless_door':  ((0.465, 0.455, 0.44), 1.0, 0.20, {}),
    'mat_stainless_dull':  ((0.42, 0.41, 0.40), 1.0, 0.45, {}),
    'mat_stainless_bright':((0.66, 0.65, 0.63), 1.0, 0.24, {}),
    'mat_paint_white':     ((0.80, 0.80, 0.78), 0.0, 0.32, {'coat': 0.4}),
    'mat_paint_orange':    ((0.78, 0.22, 0.035), 0.0, 0.38, {'coat': 0.3}),
    'mat_paint_green':     ((0.004, 0.19, 0.115), 0.0, 0.38, {'coat': 0.3}),
    'mat_paint_black':     ((0.012, 0.012, 0.013), 0.0, 0.35, {}),
    'mat_paint_roof':      ((0.10, 0.11, 0.125), 0.0, 0.78, {}),
    'mat_paint_aircon':    ((0.37, 0.325, 0.27), 0.1, 0.6, {}),
    'mat_paint_case':      ((0.33, 0.33, 0.32), 0.3, 0.55, {}),          # lamp cases, compressor
    'mat_paint_underfloor':((0.185, 0.172, 0.155), 0.1, 0.68, {}),      # one dusty grey-brown over boxes, tanks and bogies (M2, I1 k20, R1, R2)
    'mat_paint_bogie':     ((0.212, 0.200, 0.184), 0.1, 0.62, {}),
    'mat_paint_skirt':     ((0.36, 0.38, 0.41), 0.0, 0.5, {}),
    'mat_paint_skirt_low': ((0.250, 0.245, 0.235), 0.0, 0.72, {}),       # lower strip, weathered (M3, M1)
    'mat_paint_roofgear':  ((0.165, 0.145, 0.118), 0.1, 0.65, {}),
    'mat_insulator':       ((0.30, 0.295, 0.275), 0.0, 0.35, {}),
    'mat_plate_tan':       ((0.42, 0.34, 0.22), 0.1, 0.6, {}),
    'mat_tread':           ((0.075, 0.068, 0.060), 0.0, 0.85, {}),
    'mat_rubber_bellows':  ((0.105, 0.108, 0.120), 0.0, 0.75, {}),
    'mat_coupler_rust':    ((0.165, 0.118, 0.098), 0.15, 0.78, {}),
    'mat_coupler_worn':    ((0.112, 0.101, 0.098), 0.2, 0.68, {}),
    'mat_steel_wheel':     ((0.20, 0.17, 0.15), 0.8, 0.55, {}),
    'mat_steel_tread':     ((0.62, 0.61, 0.60), 1.0, 0.2, {}),
    'mat_steel_cast':      ((0.13, 0.12, 0.115), 0.6, 0.62, {}),
    'mat_aluminium':       ((0.66, 0.66, 0.65), 1.0, 0.4, {}),
    'mat_copper':          ((0.50, 0.24, 0.12), 1.0, 0.45, {}),
    'mat_porcelain':       ((0.62, 0.62, 0.58), 0.0, 0.2, {}),
    'mat_rubber':          ((0.014, 0.014, 0.015), 0.0, 0.72, {}),
    'mat_carbon':          ((0.02, 0.02, 0.02), 0.2, 0.6, {}),
    'mat_mesh_dark':       ((0.03, 0.03, 0.032), 0.4, 0.7, {}),
    'mat_glass_window':    ((0.07, 0.10, 0.09), 0.0, 0.03, {'alpha': 0.30}),
    'mat_glass_display':   ((0.02, 0.02, 0.02), 0.0, 0.04, {'alpha': 0.12}),
    'mat_glass_clear':     ((0.03, 0.035, 0.035), 0.0, 0.03, {'alpha': 0.22}),
    'mat_paint_cab_panel': ((0.060, 0.064, 0.070), 0.0, 0.55, {}),
    'mat_cab_lining':      ((0.055, 0.058, 0.060), 0.0, 0.8, {}),
    'mat_paint_cream':     ((0.66, 0.64, 0.52), 0.0, 0.5, {}),
    'mat_glass_lamp':      ((0.92, 0.93, 0.92), 0.0, 0.04, {'alpha': 0.22}),
    'mat_seam':            ((0.10, 0.10, 0.10), 0.6, 0.6, {}),
    'mat_glass_frit':      ((0.026, 0.027, 0.031), 0.0, 0.05, {'coat': 1.0}),
    'mat_lens_side_red':   ((0.16, 0.022, 0.016), 0.0, 0.10, {'coat': 1.0}),
    'mat_lens_side_clear': ((0.50, 0.49, 0.47), 0.0, 0.12, {'coat': 1.0}),
    'mat_lens_head':       ((0.90, 0.90, 0.88), 0.0, 0.08, {'alpha': 0.35}),
    'mat_lens_tail':       ((0.42, 0.43, 0.42), 0.0, 0.06, {'alpha': 0.75}),
    'mat_display_blank':   ((0.05, 0.05, 0.05), 0.0, 0.5, {}),
    'mat_rubber_grey':     ((0.13, 0.14, 0.15), 0.0, 0.7, {}),
    'mat_reflector':       ((0.86, 0.86, 0.84), 1.0, 0.12, {}),
    'mat_interior_wall':   ((0.55, 0.50, 0.42), 0.0, 0.7, {}),
    'mat_interior_seat':   ((0.20, 0.05, 0.05), 0.0, 0.9, {}),
    'mat_interior_floor':  ((0.16, 0.12, 0.10), 0.0, 0.8, {}),
    # saloon (parts/interior.py); textures are given by the viewer. Colours are read from N1, N4 and N9.
    'im_wall':            ((0.690, 0.655, 0.560), 0.0, 0.34, {}),        # melamine laminate, a little aged
    'im_ceiling':         ((0.715, 0.690, 0.605), 0.0, 0.30, {}),
    'im_ceiling_mid':     ((0.700, 0.665, 0.570), 0.0, 0.36, {}),
    'im_lamp_house':      ((0.500, 0.480, 0.420), 0.0, 0.40, {}),        # less bright than the tubes, so that its steps show (N6-12, N4-12)
    'im_blind_box':       ((0.480, 0.450, 0.460), 0.35, 0.42, {}),       # aluminium with a violet cast (N6-12, N6-14)
    'im_blind_bar':       ((0.105, 0.088, 0.092), 0.2, 0.50, {}),
    'im_wall_trim':       ((0.560, 0.535, 0.450), 0.0, 0.42, {}),
    'im_door':            ((0.640, 0.590, 0.465), 0.0, 0.36, {}),        # yellower than the walls (N9)
    'im_frame':           ((0.520, 0.480, 0.360), 0.0, 0.42, {}),        # window frames, browner than the walls (N9, N4-02)
    'im_lid':             ((0.665, 0.635, 0.545), 0.0, 0.40, {}),
    'im_board':           ((0.700, 0.685, 0.620), 0.0, 0.38, {}),
    'im_heater':          ((0.560, 0.525, 0.410), 0.0, 0.45, {}),
    'im_grille':          ((0.580, 0.545, 0.450), 0.0, 0.50, {}),
    'im_cab_blind':       ((0.135, 0.150, 0.158), 0.0, 0.70, {}),        # the same cloth, side of the cab
    'im_blind':           ((0.135, 0.150, 0.158), 0.0, 0.70, {}),
    'im_cab_back':        ((0.055, 0.058, 0.060), 0.0, 0.80, {}),
    'im_floor_red':       ((0.215, 0.095, 0.068), 0.0, 0.10, {}),
    'im_floor_olive':     ((0.250, 0.202, 0.118), 0.0, 0.12, {}),
    'im_mat_yellow':      ((0.560, 0.430, 0.030), 0.0, 0.55, {}),
    'im_moquette':        ((0.185, 0.060, 0.060), 0.0, 0.92, {}),
    'im_moquette_priority':((0.480, 0.118, 0.018), 0.0, 0.92, {}),
    'im_kick':            ((0.250, 0.250, 0.240), 0.5, 0.42, {}),        # perforated steel, one sheet with the plain bands (N2, N4-03)
    'im_kick_plain':      ((0.250, 0.250, 0.240), 0.5, 0.40, {}),
    'im_steel':           ((0.610, 0.605, 0.590), 0.55, 0.46, {}),       # hairline finish: spreads light nearly like paint, so not a full metal (N4-08, N4-09)
    'im_steel_dark':      ((0.400, 0.395, 0.385), 0.6, 0.50, {}),
    'im_alu':             ((0.620, 0.615, 0.595), 0.7, 0.36, {}),
    'im_chrome':          ((0.700, 0.695, 0.680), 1.0, 0.14, {}),
    'im_cast':            ((0.560, 0.555, 0.520), 0.3, 0.38, {}),        # silver paint on castings
    'im_grey':            ((0.200, 0.200, 0.195), 0.2, 0.50, {}),
    'im_joint':           ((0.185, 0.215, 0.215), 0.0, 0.48, {}),
    'im_holder':          ((0.760, 0.750, 0.710), 0.0, 0.35, {}),
    'im_rubber':          ((0.014, 0.014, 0.015), 0.0, 0.60, {}),
    'im_dark':            ((0.012, 0.012, 0.012), 0.0, 0.80, {}),
    'im_seam':            ((0.270, 0.250, 0.200), 0.0, 0.80, {}),        # joints and gaps in the panels; darker ones turn into dashes at a distance
    'im_blackglass':      ((0.010, 0.010, 0.011), 0.0, 0.10, {}),
    'im_amber':           ((0.420, 0.170, 0.035), 0.0, 0.35, {}),        # push button of the emergency call unit (N5-11)
    'im_smoked':          ((0.050, 0.055, 0.056), 0.0, 0.12, {}),        # dark window beside it
    'im_red':             ((0.480, 0.018, 0.020), 0.0, 0.40, {}),
    'im_yellow':          ((0.620, 0.440, 0.020), 0.0, 0.40, {}),
    'im_door_end':        ((0.630, 0.592, 0.500), 0.0, 0.36, {}),        # gangway door; a name of its own, see bake_interior.py
    'im_plate':           ((0.330, 0.330, 0.320), 0.6, 0.55, {}),        # chequered steel
    'im_shade':           ((0.300, 0.275, 0.310), 0.0, 0.85, {}),        # window blind, grey with a violet cast (N10)
    'im_adband':          ((0.560, 0.550, 0.480), 0.0, 0.12, {'alpha': 0.35}),
    'im_belt':            ((0.165, 0.160, 0.143), 0.0, 0.62, {}),        # mid grey against the wall (N6-12, N4-12)
    'im_belt_plate':      ((0.500, 0.492, 0.465), 0.4, 0.36, {}),        # silver plates (N6-12, N4-11)
    'im_belt_orange_plate':((0.660, 0.180, 0.020), 0.0, 0.25, {}),
    'im_ring':            ((0.900, 0.890, 0.840), 0.0, 0.22, {}),
    'im_belt_orange':     ((0.640, 0.150, 0.012), 0.0, 0.45, {}),
    'im_ring_orange':     ((0.660, 0.165, 0.010), 0.0, 0.18, {}),
    'im_cutout_lamp':     ((0.090, 0.014, 0.010), 0.0, 0.25, {}),
    'im_tube':            ((0.900, 0.900, 0.880), 0.0, 0.40, {}),
    'im_glass':           ((0.030, 0.035, 0.035), 0.0, 0.03, {'alpha': 0.16}),
    'im_print':           ((0.800, 0.800, 0.800), 0.0, 0.32, {}),
    'im_map':             ((0.800, 0.800, 0.800), 0.0, 0.32, {}),
    'im_decal':           ((0.800, 0.800, 0.800), 0.0, 0.40, {}),
    # cab (parts/cab.py); colours read from N6 and N8
    'im_cab_wall':        ((0.600, 0.545, 0.425), 0.0, 0.45, {}),
    'im_cab_ceiling':     ((0.640, 0.605, 0.505), 0.0, 0.45, {}),
    'im_cab_cream':       ((0.620, 0.550, 0.395), 0.0, 0.42, {}),        # cases and button panel, yellower
    'im_cab_floor':       ((0.110, 0.108, 0.102), 0.0, 0.55, {}),
    'im_cab_dark':        ((0.040, 0.042, 0.045), 0.0, 0.60, {}),
    'im_console':         ((0.070, 0.071, 0.075), 0.0, 0.40, {}),        # desk, dark slate with a satin sheen
    'im_panel':           ((0.100, 0.101, 0.106), 0.0, 0.55, {}),
    'im_box':             ((0.090, 0.091, 0.096), 0.0, 0.48, {}),
    'im_radio':           ((0.100, 0.108, 0.124), 0.0, 0.48, {}),
    'im_black':           ((0.018, 0.018, 0.019), 0.0, 0.38, {}),
    'im_knob':            ((0.012, 0.012, 0.013), 0.0, 0.16, {}),        # handles, polished by use
    'im_cord':            ((0.022, 0.023, 0.025), 0.0, 0.45, {}),
    'im_white':           ((0.720, 0.725, 0.720), 0.0, 0.38, {}),
    'im_brass':           ((0.230, 0.180, 0.095), 0.8, 0.45, {}),
    'im_brakegrey':       ((0.200, 0.205, 0.205), 0.2, 0.45, {}),
    'im_green':           ((0.012, 0.120, 0.060), 0.0, 0.35, {}),
    'im_switch':          ((0.030, 0.075, 0.170), 0.0, 0.40, {}),
    'im_ink':             ((0.014, 0.014, 0.015), 0.0, 0.50, {}),
    'im_needle_red':      ((0.620, 0.090, 0.025), 0.0, 0.45, {}),
    'im_lamp_amber':      ((0.420, 0.250, 0.060), 0.0, 0.25, {}),
    'im_led_green':       ((0.050, 0.420, 0.060), 0.0, 0.30, {}),
    'im_seat_driver':     ((0.070, 0.071, 0.077), 0.0, 0.92, {}),
    'im_cab_print':       ((0.800, 0.800, 0.800), 0.0, 0.40, {}),
    'im_cab_dial':        ((0.800, 0.800, 0.800), 0.0, 0.40, {}),        # faces of the gauges, lit from within by night
    'im_cab_tube':        ((0.800, 0.800, 0.780), 0.0, 0.40, {}),
    'im_cab_lit':         ((0.800, 0.800, 0.800), 0.0, 0.18, {}),        # displays behind dark glass; they shine by themselves
}


# material: (normal strength, texture scale); the tile covers 0.5 m at scale 2
GRAIN = {'mat_stainless_body': (0.35, 2.0), 'mat_stainless_dull': (0.4, 2.0)}
TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'assets', 'textures')


def grain(m, bsdf, strength, scale):
    """Rolled-steel grain running along the car: roughness (G) with metallic (B), and normals."""
    nt = m.node_tree
    uv, mp = nt.nodes.new('ShaderNodeUVMap'), nt.nodes.new('ShaderNodeMapping')
    uv.uv_map = 'UVMap'
    mp.inputs['Scale'].default_value = (scale, scale, 1)
    nt.links.new(uv.outputs[0], mp.inputs[0])

    def img(f):
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = bpy.data.images.load(os.path.join(TEX, f), check_existing=True)
        t.image.colorspace_settings.name = 'Non-Color'
        nt.links.new(mp.outputs[0], t.inputs[0])
        return t
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(img('steel_orm.png').outputs[0], sep.inputs[0])
    nt.links.new(sep.outputs[1], bsdf.inputs['Roughness'])
    nt.links.new(sep.outputs[2], bsdf.inputs['Metallic'])
    nm = nt.nodes.new('ShaderNodeNormalMap')
    nm.inputs['Strength'].default_value = strength
    nt.links.new(img('steel_normal.png').outputs[0], nm.inputs['Color'])
    nt.links.new(nm.outputs[0], bsdf.inputs['Normal'])


def mat(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    col, metal, rough, ex = MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if 'coat' in ex:
        b.inputs['Coat Weight'].default_value = ex['coat']
        b.inputs['Coat Roughness'].default_value = 0.15
    if name in GRAIN:
        grain(m, b, *GRAIN[name])
    if 'alpha' in ex:
        b.inputs['Alpha'].default_value = ex['alpha']
        m.surface_render_method = 'BLENDED'
    return m


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def node(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = 0.15
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    if parent:
        o.parent = parent
    return o


class Build:
    """Accumulates primitives with per-part materials, then makes one object."""

    def __init__(self):
        self.bm = bmesh.new()
        self.mats = []

    def _mi(self, name):
        if name not in self.mats:
            self.mats.append(name)
        return self.mats.index(name)

    def add(self, bm, material, matrix=None):
        """Merge a temporary bmesh (consumed)."""
        mi = self._mi(material)
        for f in bm.faces:
            f.material_index = mi
        if matrix is not None:
            bm.transform(matrix)
            if matrix.determinant() < 0:
                bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new('_t')
        bm.to_mesh(me)
        bm.free()
        self.bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        return self

    def box(self, c, s, material, bevel=0.0, seg=2, rot=None):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=s, verts=bm.verts)
        if bevel:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, min(s) * 0.49), segments=seg, profile=0.5, affect='EDGES')
        m = Matrix.Translation(c)
        if rot is not None:
            m = m @ rot.to_4x4()
        return self.add(bm, material, m)

    def cyl(self, c, r, length, axis, material, seg=32, r2=None, bevel=0.0):
        """Solid cylinder or cone centred at c along 'x', 'y', 'z' or a vector."""
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=length)
        if bevel:
            es = [e for e in bm.edges if len(e.link_faces) == 2 and any(len(f.verts) > 4 for f in e.link_faces)]
            bmesh.ops.bevel(bm, geom=es, offset=bevel, segments=2, profile=0.5, affect='EDGES')
        d = Vector({'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}[axis] if isinstance(axis, str) else axis).normalized()
        return self.add(bm, material, Matrix.Translation(c) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4())

    def rod(self, a, b, r, material, seg=12):
        a, b = Vector(a), Vector(b)
        return self.cyl((a + b) / 2, r, (b - a).length, b - a, material, seg)

    def tube(self, pts, r, material, seg=10, bend=0.0, cap=True):
        """Pipe or cable along points; bend > 0 rounds the corners with that radius."""
        P = [Vector(p) for p in pts]
        if bend and len(P) > 2:
            Q = [P[0]]
            for i in range(1, len(P) - 1):
                a, o, b = P[i - 1], P[i], P[i + 1]
                k = min(bend, (a - o).length * .49, (b - o).length * .49)
                p0, p1 = o + (a - o).normalized() * k, o + (b - o).normalized() * k
                for t in range(7):
                    t /= 6
                    Q.append(p0 * (1 - t) ** 2 + o * 2 * t * (1 - t) + p1 * t * t)
            P = Q + [P[-1]]
        bm = bmesh.new()
        rings, up = [], None
        for i, p in enumerate(P):
            t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
            if up is None:
                up = t.orthogonal().normalized()
            up = (up - t * up.dot(t)).normalized()
            s = t.cross(up)
            rings.append([bm.verts.new(p + (up * math.cos(a) + s * math.sin(a)) * r)
                          for a in (2 * math.pi * k / seg for k in range(seg))])
        for A, B in zip(rings, rings[1:]):
            for k in range(seg):
                bm.faces.new((A[k], A[(k + 1) % seg], B[(k + 1) % seg], B[k]))
        if cap:
            bm.faces.new(rings[0][::-1])
            bm.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return self.add(bm, material)

    def prism(self, poly, axis, lo, hi, material, bevel=0.0):
        """Extrude a 2D polygon. axis 'x': poly is (z, y); 'y': (x, z); 'z': (x, y)."""
        f = {'x': lambda a, b, t: (t, b, a), 'y': lambda a, b, t: (a, t, b), 'z': lambda a, b, t: (a, b, t)}[axis]
        bm = bmesh.new()
        A = [bm.verts.new(f(a, b, lo)) for a, b in poly]
        B = [bm.verts.new(f(a, b, hi)) for a, b in poly]
        n = len(poly)
        bm.faces.new(A)
        bm.faces.new(B[::-1])
        for i in range(n):
            bm.faces.new((A[i], B[i], B[(i + 1) % n], A[(i + 1) % n]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bevel:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, profile=0.5, affect='EDGES')
        return self.add(bm, material)

    def lathe(self, prof, c, axis, material, seg=48):
        """Revolve (radius, along-axis) points about an axis through c."""
        bm = bmesh.new()
        rings = [[bm.verts.new((r * math.cos(a), r * math.sin(a), h)) for a in (2 * math.pi * k / seg for k in range(seg))]
                 if r > 1e-6 else [bm.verts.new((0, 0, h))] for r, h in prof]
        for A, B in zip(rings, rings[1:]):
            for k in range(seg):
                q = [A[k % len(A)], A[(k + 1) % len(A)], B[(k + 1) % len(B)], B[k % len(B)]]
                q = list(dict.fromkeys(q))
                if len(q) > 2:
                    bm.faces.new(q)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        d = Vector({'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}[axis])
        return self.add(bm, material, Matrix.Translation(c) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4())

    def bolts(self, pts, axis, material='mat_steel_cast', r=0.011, h=0.01):
        for p in pts:
            self.cyl(p, r, h, axis, material, seg=6)
        return self

    def louvre(self, c, w, h, n, axis, material, depth=0.012):
        """Horizontal slats on a face whose outward normal is axis ('x', '-x', 'z', '-z')."""
        s = -1 if axis[0] == '-' else 1
        for i in range(n):
            y = c[1] - h / 2 + h * (i + .5) / n
            size = (depth, h / n * .55, w) if axis[-1] == 'x' else (w, h / n * .55, depth)
            ang = Matrix.Rotation(-0.5 * s, 3, 'Z') if axis[-1] == 'x' else Matrix.Rotation(0.5 * s, 3, 'X')
            self.box((c[0], y, c[2]), size, material, rot=ang)
        return self

    def obj(self, name, parent=None, loc=(0, 0, 0), smooth=35):
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(mat(m))
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        o.location = loc
        if parent:
            o.parent = parent
        finish_mesh(me, smooth)
        return o


def finish_mesh(me, smooth=35):
    """Angle-based smoothing and box-projected UVs (1 UV unit = 1 m, u along z on sides)."""
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(smooth))
    uv = me.uv_layers.get('UVMap') or me.uv_layers.new(name='UVMap')
    for p in me.polygons:
        n = p.normal
        a = max(range(3), key=lambda i: abs(n[i]))
        for li in p.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (v.z, v.y) if a == 0 else ((v.x, v.z) if a == 1 else (v.x, v.y))


def tris(objs=None):
    n = 0
    for o in objs or bpy.data.objects:
        if o.type == 'MESH':
            o.data.calc_loop_triangles()
            n += len(o.data.loop_triangles)
    return n


def export_glb(root, path):
    bpy.ops.object.select_all(action='DESELECT')
    for o in [root, *root.children_recursive]:
        o.select_set(True)
    bpy.context.view_layer.objects.active = root
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=False,
                              export_apply=True, export_animations=False, export_extras=True)


def preview(path, eye, target, fov=30, size=(960, 600), samples=24, threads=2, sun=(0.5, 0.9, 0.6), ground=None):
    """Neutral-light Cycles render. eye and target are in contract axes (y up)."""
    sc = bpy.context.scene
    cam = bpy.data.objects.get('_cam') or bpy.data.objects.new('_cam', bpy.data.cameras.new('_cam'))
    if cam.name not in sc.collection.objects:
        sc.collection.objects.link(cam)
    e, t = Vector(eye), Vector(target)
    f = (t - e).normalized()
    r = f.cross(Vector((0, 1, 0))).normalized()
    u = r.cross(f)
    cam.matrix_world = Matrix(((r.x, u.x, -f.x, e.x), (r.y, u.y, -f.y, e.y), (r.z, u.z, -f.z, e.z), (0, 0, 0, 1)))
    cam.data.angle = math.radians(fov)
    cam.data.clip_start = 0.02
    sc.camera = cam
    if '_sun' not in bpy.data.objects:
        s = bpy.data.objects.new('_sun', bpy.data.lights.new('_sun', 'SUN'))
        s.data.energy = 3.0
        s.data.angle = 0.15
        s.rotation_mode = 'QUATERNION'
        s.rotation_quaternion = Vector(sun).to_track_quat('Z', 'Y')
        sc.collection.objects.link(s)
        w = bpy.data.worlds.new('_w')
        w.use_nodes = True
        nt = w.node_tree
        g = nt.nodes.new('ShaderNodeTexGradient')
        c = nt.nodes.new('ShaderNodeTexCoord')
        mp = nt.nodes.new('ShaderNodeMapping')
        rp = nt.nodes.new('ShaderNodeValToRGB')
        mp.inputs['Rotation'].default_value = (0, 0, -math.pi / 2)
        mp.inputs['Location'].default_value = (0.5, 0, 0)
        mp.inputs['Scale'].default_value = (0.5, 0.5, 0.5)
        rp.color_ramp.elements[0].color = (0.16, 0.15, 0.14, 1)
        rp.color_ramp.elements[0].position = 0.46
        rp.color_ramp.elements[1].color = (0.75, 0.80, 0.88, 1)
        rp.color_ramp.elements[1].position = 0.56
        nt.links.new(c.outputs['Generated'], mp.inputs['Vector'])
        nt.links.new(mp.outputs[0], g.inputs[0])
        nt.links.new(g.outputs[0], rp.inputs[0])
        nt.links.new(rp.outputs[0], nt.nodes['Background'].inputs[0])
        sc.world = w
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.threads_mode = 'FIXED'
    sc.render.threads = threads
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'AgX'
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
