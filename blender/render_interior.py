"""Offline renders of a saloon with Cycles, for comparison with photographs.

    python blender/render_interior.py <view> [--size 960] [--samples 32] [--day .6] [--out file.png] [--car kuha210-5315]

The views photo_* stand where the photographer of N1, N4-08 and N9 stood (solved from the pictures).
"""
import argparse, math, os, sys
import bpy
from mathutils import Matrix, Vector
import build
from build import FORMATION, ROOT
from core import node, reset
import interior

# photo cameras: focal length / width, position and angles in the frame of the fit, aspect, map to contract axes
PHOTO = {
    'photo_n1': (.809, (.019, 2.328, -1.745), (-.67, -3.0, -.25), 4 / 3, lambda x, y, s: Vector((x, y, 6.5 - s))),
    'photo_n4': (1.159, (.095, 2.560, -3.279), (-1.90, -1.63, .02), 640 / 427, lambda x, y, s: Vector((x, y, -6.5 - s))),
    'photo_n9': (.839, (.685, 2.671, -1.312), (-3.42, -7.46, .12), 4 / 3, lambda x, y, s: Vector((s, y, -6.5 + x))),
}
# free views: eye, target, horizontal field of view, aspect
FREE = {
    'bay': ((-.35, 2.66, -4.6), (.12, 2.2, -8.25), 74, 1.5),
    'bay_sea': ((.55, 2.75, -5.4), (-1.3, 2.05, -7.6), 74, 1.5),
    'seat': ((-.1, 2.35, -6.55), (-1.2, 1.7, -7.9), 60, 1.5),
    'strap': ((-.05, 2.9, -6.9), (.61, 3.0, -7.9), 40, 1.5),
    'ceiling': ((0, 2.3, -5.2), (.25, 3.45, -7.4), 80, 1.5),
    'rack': ((.1, 2.7, -4.9), (1.3, 3.1, -6.0), 60, 1.5),
    'floor': ((0, 2.4, -3.2), (0, 1.2, -6.2), 74, 1.5),
    'long': ((0, 2.75, -7.9), (0, 2.35, 9), 74, 1.5),
    'toilet': ((-.3, 2.7, 4.6), (.35, 2.3, 9.5), 70, 1.5),
}


def camera(view):
    sc = bpy.context.scene
    cam = bpy.data.objects.new('_cam', bpy.data.cameras.new('_cam'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.clip_start = .02
    if view in PHOTO:
        f, p, (yaw, pitch, roll), aspect, world = PHOTO[view]
        a, b, r = (math.radians(v) for v in (yaw, pitch, roll))
        e = world(*p)
        d = lambda *v: (world(*[p[i] + v[i] for i in range(3)]) - e).normalized()
        fw, rt, up = d(math.sin(a) * math.cos(b), math.sin(b), math.cos(a) * math.cos(b)), d(math.cos(a), 0, -math.sin(a)), d(-math.sin(b) * math.sin(a), math.cos(b), -math.sin(b) * math.cos(a))
        rt, up = rt * math.cos(r) + up * math.sin(r), up * math.cos(r) - rt * math.sin(r)
        cam.data.sensor_width, cam.data.lens = 36, 36 * f
    else:
        e, t, fov, aspect = Vector(FREE[view][0]), Vector(FREE[view][1]), FREE[view][2], FREE[view][3]
        fw = (t - e).normalized()
        rt = fw.cross(Vector((0, 1, 0))).normalized()
        up = rt.cross(fw)
        cam.data.angle = math.radians(fov)
    cam.matrix_world = Matrix(((rt.x, up.x, -fw.x, e.x), (rt.y, up.y, -fw.y, e.y), (rt.z, up.z, -fw.z, e.z), (0, 0, 0, 1)))
    return aspect


def dress():
    """Pictures and lamps, as the viewer adds them."""
    at = bpy.data.images.load(os.path.join(ROOT, 'assets', 'web', 'interior', 'atlas.webp'))
    for name in ('im_print', 'im_decal'):
        m = bpy.data.materials.get(name)
        if not m:
            continue
        nt, b = m.node_tree, m.node_tree.nodes['Principled BSDF']
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = at
        nt.links.new(t.outputs[0], b.inputs['Base Color'])
        if name == 'im_decal':
            nt.links.new(t.outputs[1], b.inputs['Alpha'])


def lights(lamp, day):
    m = bpy.data.materials.get('im_tube')
    if m:
        b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Emission Color'].default_value = (1.0, .96, .84, 1)
        b.inputs['Emission Strength'].default_value = lamp
    w = bpy.data.worlds.new('_w')
    w.use_nodes = True
    nt = w.node_tree
    g, c, r = (nt.nodes.new(k) for k in ('ShaderNodeTexCoord', 'ShaderNodeSeparateXYZ', 'ShaderNodeValToRGB'))
    nt.links.new(g.outputs['Generated'], c.inputs[0])
    nt.links.new(c.outputs[1], r.inputs[0])
    e = r.color_ramp.elements
    e[0].position, e[0].color = .0, (.24, .23, .21, 1)
    e[1].position, e[1].color = .08, (.86, .94, 1.05, 1)
    nt.links.new(r.outputs[0], nt.nodes['Background'].inputs[0])
    nt.nodes['Background'].inputs[1].default_value = day
    bpy.context.scene.world = w


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('view', nargs='+')
    ap.add_argument('--car', default='kuha210-5315')
    ap.add_argument('--size', type=int, default=960)
    ap.add_argument('--samples', type=int, default=32)
    ap.add_argument('--lamp', type=float, default=9)
    ap.add_argument('--day', type=float, default=1.2)
    ap.add_argument('--exposure', type=float, default=0)
    ap.add_argument('--out', default=os.path.join(ROOT, 'build', 'interior'))
    a = ap.parse_args()
    reset()
    car = next(c for c in FORMATION['cars'] if c['id'] == a.car)
    root, sal = interior.build(car)
    P = bpy.data.objects['straps']['places']                    # put the straps in their places
    kinds = [bpy.data.objects['strap_grey'], bpy.data.objects['strap_orange']]
    for i in range(0, len(P), 5):
        x, y, z, ax, k = P[i:i + 5]
        o = bpy.data.objects.new('_strap', kinds[int(k)].data)
        bpy.context.scene.collection.objects.link(o)
        o.matrix_world = Matrix.Translation((x, y, z)) @ (Matrix.Identity(4) if ax else Matrix.Rotation(math.pi / 2, 4, 'Y'))
    for k in kinds:
        k.hide_render = True
    dress()
    lights(a.lamp, a.day)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples, sc.cycles.use_denoising = a.samples, True
    sc.cycles.max_bounces, sc.cycles.diffuse_bounces = 8, 6
    sc.render.threads_mode, sc.render.threads = 'FIXED', 4
    sc.view_settings.view_transform, sc.view_settings.exposure = 'AgX', a.exposure
    sc.view_settings.look = 'AgX - Medium High Contrast'
    os.makedirs(a.out, exist_ok=True)
    for v in a.view:
        asp = camera(v)
        sc.render.resolution_x, sc.render.resolution_y = a.size, round(a.size / asp)
        sc.render.filepath = os.path.join(a.out, v + '.png')
        bpy.ops.render.render(write_still=True)
        print('RENDERED', v)
