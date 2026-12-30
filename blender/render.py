"""Offline verification renders of the assembled set with Cycles.

    python blender/render.py <preset> [--mode neutral|day|dusk|night] [--size 1280x720]
                             [--samples 48] [--threads 2] [--out docs/renders] [--panto 0..1]

One preset per process, so several can run side by side. Cars that a preset cannot see are not built.
"""
import math, os, sys, argparse
import bpy, bmesh
from mathutils import Vector, Matrix
import build
from build import FORMATION, ROOT, build_car
from core import Build, node, reset, mat

Z = [30, 10, -10, -30]
# eye, target, vertical field of view, cars needed (contract axes, metres)
PRESETS = {
    'set_front':    ((-7.5, 2.6, 58), (-.4, 1.9, 34), 24, (0, 1, 2, 3)),
    'set_rear':     ((7.5, 2.6, -58), (.4, 1.9, -34), 24, (0, 1, 2, 3)),
    'mc_front':     ((.9, 2.1, 52.5), (0, 1.95, 39.8), 21, (0,)),
    'mc_left':      ((7.5, 2.3, 49), (.4, 1.9, 36.6), 27, (0,)),
    'mc_right':     ((-7.5, 2.3, 49), (-.4, 1.9, 36.6), 27, (0,)),
    'mc_top':       ((-5, 8.5, 46), (0, 3, 35), 34, (0,)),
    'mc_low':       ((-4.2, .45, 43.5), (0, 1.1, 37.6), 38, (0,)),
    'tc_front':     ((-.9, 2.1, -52.5), (0, 1.95, -39.8), 21, (3,)),
    'tc_left':      ((-7.5, 2.3, -49), (-.4, 1.9, -36.6), 27, (3,)),
    'tc_right':     ((7.5, 2.3, -49), (.4, 1.9, -36.6), 27, (3,)),
    'tc_top':       ((5, 8.5, -46), (0, 3, -35), 34, (3,)),
    'tc_low':       ((4.2, .45, -43.5), (0, 1.1, -37.6), 38, (3,)),
    'side1_sea': ((-42, 2.1, 30), (0, 2.1, 30), 7.6, (0,)), 'side1_mtn': ((42, 2.1, 30), (0, 2.1, 30), 7.6, (0,)),
    'side2_sea': ((-42, 2.1, 10), (0, 2.1, 10), 7.6, (1,)), 'side2_mtn': ((42, 2.1, 10), (0, 2.1, 10), 7.6, (1,)),
    'side3_sea': ((-42, 2.1, -10), (0, 2.1, -10), 7.6, (2,)), 'side3_mtn': ((42, 2.1, -10), (0, 2.1, -10), 7.6, (2,)),
    'side4_sea': ((-42, 2.1, -30), (0, 2.1, -30), 7.6, (3,)), 'side4_mtn': ((42, 2.1, -30), (0, 2.1, -30), 7.6, (3,)),
    'roof1':        ((-6.5, 7.2, 22), (0, 3.7, 27.5), 40, (0,)),
    'roof3':        ((-6.5, 7.2, -14), (0, 3.7, -9), 40, (2,)),
    'under1':       ((-3.4, .5, 26.5), (-.9, .75, 30.5), 50, (0,)),
    'under2':       ((3.4, .5, 6.5), (.9, .75, 10.5), 50, (1,)),
    'under3':       ((-3.4, .5, -13.5), (-.9, .75, -9.5), 50, (2,)),
    'under4':       ((-3.4, .5, -34.5), (-.9, .75, -30.5), 50, (3,)),
    'below1':       ((0, -5.5, 30), (0, 1, 30.001), 75, (0,)),
    'bogie_m':      ((-4.6, .62, 23.1), (-.9, .55, 23.1), 36, (0,)),
    'bogie_t':      ((-4.6, .62, -16.9), (-.9, .55, -16.9), 36, (2,)),
    'coupling':     ((-4.6, 1.5, 22.2), (0, 1.5, 20), 42, (0, 1)),
    'display_narrow': ((-3.2, 3.05, 34.33), (-1.47, 3.1, 34.01), 34, (0,)),
    'display_led':  ((-3.2, 3.05, -.7), (-1.47, 3.1, -1.05), 34, (2,)),
    'display_large': ((-3.2, 3.05, -20.7), (-1.47, 3.1, -21.05), 34, (3,)),
    'lamp':         ((-1.7, 1.95, 41.6), (-1.0, 1.75, 39.75), 30, (0,)),
    'panto':        ((-5.2, 5.4, 25.8), (0, 4.2, 23.4), 34, (0,)),
}
MODES = {   # sun elevation, azimuth, sun strength, sky strength, exposure, lit interior and lamps
    'neutral': (None, None, 0, 1.0, .75, False),
    'day':   (46, 215, 3.6, .55, -.2, False),
    'dusk':  (3.5, 250, 1.1, .45, .6, True),
    'night': (None, None, .3, .05, 1.0, True),
}


def track():
    b = Build()
    poly = [(-2.6, -.62), (2.6, -.62), (1.75, -.20), (-1.75, -.20)]
    b.prism(poly, 'z', -60, 60, 'mat_ballast')
    b.box((0, -.68, 0), (6000, .1, 6000), 'mat_ground')
    for i in range(-95, 96):
        b.box((0, -.225, i * .625), (2.0, .16, .22), 'mat_sleeper', .02)
    r = [(-.0635, -.145), (.0635, -.145), (.0635, -.132), (.012, -.115), (.0085, -.04), (.0325, -.028), (.0325, -.006), (.024, 0), (-.024, 0), (-.0325, -.006), (-.0325, -.028), (-.0085, -.04), (-.012, -.115), (-.0635, -.132)]
    for s in (1, -1):
        b.prism([(s * .566 + x, y) for x, y in r], 'z', -60, 60, 'mat_rail')
    return b.obj('track')


def extra_materials():
    from core import MATS
    MATS.update({'mat_ballast': ((.16, .145, .13), 0, .95, {}), 'mat_ground': ((.17, .165, .155), 0, .95, {}),
                 'mat_sleeper': ((.30, .29, .27), 0, .85, {}), 'mat_rail': ((.20, .13, .10), .6, .6, {})})
    m = mat('mat_ballast')
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    v, r, bp, tc = (nt.nodes.new(n) for n in ('ShaderNodeTexVoronoi', 'ShaderNodeValToRGB', 'ShaderNodeBump', 'ShaderNodeTexCoord'))
    v.inputs['Scale'].default_value = 24
    r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (.07, .06, .055, 1), (.30, .27, .24, 1)
    nt.links.new(tc.outputs['Object'], v.inputs['Vector'])
    nt.links.new(v.outputs['Color'], r.inputs[0])
    nt.links.new(r.outputs[0], p.inputs['Base Color'])
    nt.links.new(v.outputs['Distance'], bp.inputs['Height'])
    bp.inputs['Strength'].default_value, bp.inputs['Distance'].default_value, bp.invert = .9, .03, True
    nt.links.new(bp.outputs[0], p.inputs['Normal'])


def emissive(name, colour, strength, image=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Emission Strength'].default_value = strength
    if image:
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = bpy.data.images.load(os.path.join(ROOT, 'assets', 'textures', image), check_existing=True)
        nt.links.new(t.outputs[0], p.inputs['Base Color'])
        nt.links.new(t.outputs[0], p.inputs['Emission Color'])
    else:
        p.inputs['Base Color'].default_value = p.inputs['Emission Color'].default_value = (*colour, 1)
    return m


def light_up(cars, lit, night):
    k = .7 if night else 1.6 if lit else .35
    s = {'roll-narrow': emissive('sg_n', 0, k, 'sign_narrow.png'), 'roll-large': emissive('sg_l', 0, k, 'sign_large.png'),
         'led-3color': emissive('sg_d', 0, 3.0, 'sign_led.png'), 'front': emissive('sg_f', 0, k, 'sign_front.png')}
    head = emissive('lamp_on', (1, .86, .62), 12 if night else 60)
    for o in bpy.data.objects:
        if o.name.startswith('display_side'):
            o.data.materials[0] = s[o['display']]
        elif o.name.startswith('display_front_'):
            o.data.materials[0] = s['front']
        elif o.name.startswith('headlight_front'):
            o.data.materials[0] = head
        elif o.name.startswith('taillight_rear'):
            o.data.materials[0] = emissive('tail_on', (1, .03, .015), 6 if night else 14)
    if lit:
        for r in cars:
            for i in range(-2, 3):
                l = bpy.data.lights.new('cabin', 'AREA')
                l.shape, l.size, l.size_y, l.energy, l.color = 'RECTANGLE', .3, 3.2, 34, (1, .93, .80)
                o = bpy.data.objects.new('cabin', l)
                o.parent = r
                o.location = (0, 3.28, i * 3.7 - .4)
                o.rotation_euler = (-math.pi / 2, 0, 0)
                bpy.context.scene.collection.objects.link(o)


def world(mode):
    el, az, sun, sky, exp, _ = MODES[mode]
    sc = bpy.context.scene
    w = bpy.data.worlds.new('w')
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes['Background']
    bg.inputs[1].default_value = sky
    if el is None:
        tc, sep, rp = (nt.nodes.new(n) for n in ('ShaderNodeTexCoord', 'ShaderNodeSeparateXYZ', 'ShaderNodeValToRGB'))
        e = rp.color_ramp.elements
        e[0].position, e[0].color = .0, (.20, .195, .19, 1)
        e[1].position, e[1].color = .5, (.95, .97, 1, 1)
        mid = rp.color_ramp.elements.new(.04)
        mid.color = (.62, .64, .66, 1)
        nt.links.new(tc.outputs['Generated'], sep.inputs[0])
        nt.links.new(sep.outputs[2], rp.inputs[0])
        nt.links.new(rp.outputs[0], bg.inputs[0])
        if sun:                                               # night: a faint moon, so that the shape stays readable
            for q in e:
                q.color = (q.color[0] * .55, q.color[1] * .72, q.color[2], 1)
            l = bpy.data.lights.new('moon', 'SUN')
            l.energy, l.angle, l.color = sun, math.radians(3), (.72, .84, 1)
            o = bpy.data.objects.new('moon', l)
            o.rotation_euler = Vector((-.7, .55, .75)).to_track_quat('Z', 'Y').to_euler()
            sc.collection.objects.link(o)
    else:
        t = nt.nodes.new('ShaderNodeTexSky')
        t.sky_type = 'MULTIPLE_SCATTERING'
        t.sun_disc = False
        t.sun_elevation, t.sun_rotation = math.radians(el), math.radians(az)
        nt.links.new(t.outputs[0], bg.inputs[0])
        bg.inputs[1].default_value = sky * .18
        l = bpy.data.lights.new('sun', 'SUN')
        l.energy, l.angle = sun, math.radians(.6)
        l.color = (1, .62, .36) if el < 10 else (1, .95, .88)
        o = bpy.data.objects.new('sun', l)
        d = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)), math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
        o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
        sc.collection.objects.link(o)
    sc.world = w
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = exp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('preset', choices=PRESETS)
    ap.add_argument('--mode', default='neutral', choices=MODES)
    ap.add_argument('--size', default='1280x720')
    ap.add_argument('--samples', type=int, default=48)
    ap.add_argument('--threads', type=int, default=2)
    ap.add_argument('--out', default=os.path.join(ROOT, 'docs', 'renders'))
    ap.add_argument('--panto', type=float, default=1.0)
    ap.add_argument('--body-only', action='store_true')
    a = ap.parse_args()
    eye, tgt, fov, need = PRESETS[a.preset]
    reset()
    extra_materials()
    stage = node('stage')                                      # contract axes -> Blender z-up
    stage.rotation_euler = (math.pi / 2, 0, 0)
    cars = []
    for i in need:
        r = build_car(FORMATION['cars'][i], a.body_only)
        # child names repeat between cars; Blender adds .001, prefix tests above still hold
        r.parent, r.location = stage, (0, 0, Z[i])
        cars.append(r)
    if 'pantograph' in bpy.data.objects:
        import roof
        for n, x in roof.pantograph_pose(a.panto).items():
            bpy.data.objects[n].rotation_euler.x = x
    if a.preset != 'below1':
        track().parent = stage
    light_up(cars, MODES[a.mode][5], a.mode == 'night')
    world(a.mode)
    sc = bpy.context.scene
    C = lambda v: Vector((v[0], -v[2], v[1]))
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    cam.location = C(eye)
    cam.rotation_euler = (C(tgt) - C(eye)).to_track_quat('-Z', 'Y').to_euler()
    w, h = map(int, a.size.split('x'))
    cam.data.sensor_fit, cam.data.angle_y = 'VERTICAL', math.radians(fov)
    cam.data.clip_start, cam.data.clip_end = .05, 400
    sc.camera = cam
    sc.render.engine = 'CYCLES'
    sc.cycles.samples, sc.cycles.use_denoising = a.samples, True
    sc.cycles.max_bounces, sc.cycles.transparent_max_bounces = 6, 16
    sc.cycles.sample_clamp_indirect = 4
    sc.render.threads_mode, sc.render.threads = 'FIXED', a.threads
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 90
    os.makedirs(a.out, exist_ok=True)
    sc.render.filepath = os.path.join(a.out, f'{a.preset}_{a.mode}.jpg')
    bpy.ops.render.render(write_still=True)
    print('RENDERED', sc.render.filepath)


if __name__ == '__main__':
    main()
