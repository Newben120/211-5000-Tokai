"""Light of a saloon, computed with Cycles and stored for the viewer.

    python blender/bake_interior.py kuha210-5315 [--size 2048] [--samples 48] [--part-samples 64]

Two separate lights are stored, so that lamps can be switched and daylight can follow the lighting of the scene:
    lamp   the fluorescent tubes            day   an even sky, seen through the windows of the real body shell
Large surfaces get a picture each (assets/web/interior/<carId>_lamp.webp, _day.webp; second UV set 'Light').
Small parts carry both values per vertex, measured as the mean of the faces around it, in the second UV set: u = lamp, v = day (as written to glTF).
Values are irradiance / pi, stored as square roots; 'light' on the root node gives the value of white, with 1 = the median
of all surfaces under that light.
The result is build/<carId>_interior.glb; scripts/pack.mjs compresses it.
"""
import argparse, math, os, sys, time
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
import build
from build import FORMATION, ROOT
import body, front, interior
import core
from core import node, reset, export_glb, tris

OUT = os.path.join(ROOT, 'assets', 'web', 'interior')
TMP = os.path.join(ROOT, 'build', 'interior')

BALANCE = .75


def shell(car):
    """The body around the saloon keeps the daylight out everywhere but at the windows."""
    r = node('_shell')
    cx = body.Ctx(car, r)
    body.build_shell(cx); body.build_sides(cx); body.build_doors(cx); body.build_crew_doors(cx) if car['cab'] else None
    front.build(cx)
    for o in list(r.children):
        if o.name.startswith('gangway_door_'):                    # the leaf is a part of the saloon model
            bpy.data.objects.remove(o, do_unlink=True)
    b = core.Build()
    for d in (1, -1):                                             # the next car stands before the end doors
        if car['cab'] == ('front' if d > 0 else 'rear'):
            continue
        b.box((0, 2.0, d * 10.02), (1.6, 2.4, .02), 'mat_interior_wall')
    b.obj('_next', r)
    objs = [r, *r.children_recursive]
    for o in objs:
        if o.type == 'MESH':
            for m in o.data.materials:
                if m and 'glass' in m.name:                       # panes let the light through
                    b = m.node_tree.nodes['Principled BSDF']
                    b.inputs['Alpha'].default_value = .12
    return objs


def drop_uv(objs):
    for o in objs:
        if o.type == 'MESH' and not o.name.endswith('_print') and o.data.uv_layers.get('UVMap'):
            o.data.uv_layers.remove(o.data.uv_layers['UVMap'])


def unwrap(objs):
    """One light map for several objects; big charts first, all at the same scale."""
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        lay = o.data.uv_layers.new(name='Light')
        o.data.uv_layers.active = lay
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0)
    bpy.ops.object.mode_set(mode='OBJECT')
    for o in objs:                                                # a bench in one piece: no step in the light where it bends (interior.bench)
        at = o.data.attributes.get('unrolled')
        if not at:
            continue
        run = np.empty(len(o.data.vertices) * 3, np.float32)
        at.data.foreach_get('vector', run)
        run = run.reshape(-1, 3)
        lay = o.data.uv_layers['Light'].data
        for p in o.data.polygons:
            if len(p.vertices) == 4 and all(run[v, 2] > .5 for v in p.vertices):
                for li in p.loop_indices:
                    lay[li].uv = run[o.data.loops[li].vertex_index, :2]
        o.data.attributes.remove(o.data.attributes['unrolled'])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=.0011, margin_method='FRACTION', shape_method='AABB', rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')


LAMPS = {'im_tube': 12, 'im_cab_tube': 45}                        # the lamp of the cab is small; the blinds keep the two rooms apart


def lights(kind):
    """Only the lamps, or only the sky. The lamps of the saloon and of the cab share one picture, each lights its own room."""
    for name, strength in LAMPS.items():
        if name in bpy.data.materials:
            b = bpy.data.materials[name].node_tree.nodes['Principled BSDF']
            b.inputs['Emission Color'].default_value = (1.0, .965, .87, 1)
            b.inputs['Emission Strength'].default_value = strength if kind == 'lamp' else 0
    w = bpy.context.scene.world or bpy.data.worlds.new('_w')
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    bg, out = nt.nodes.new('ShaderNodeBackground'), nt.nodes.new('ShaderNodeOutputWorld')
    g, c, r = (nt.nodes.new(k) for k in ('ShaderNodeTexCoord', 'ShaderNodeSeparateXYZ', 'ShaderNodeValToRGB'))
    nt.links.new(g.outputs['Generated'], c.inputs[0]); nt.links.new(c.outputs[1], r.inputs[0])
    e = r.color_ramp.elements                                     # y is up: light ground below the horizon, sky above
    e[0].position, e[0].color = 0, (.30, .29, .27, 1)
    e[1].position, e[1].color = .06, (.92, .96, 1.0, 1)
    nt.links.new(r.outputs[0], bg.inputs[0]); nt.links.new(bg.outputs[0], out.inputs[0])
    bg.inputs[1].default_value = 0 if kind == 'lamp' else 4


def let_light_through(name):
    """Lettering on clear film lies a millimetre above its ground and must not shade it. Returns a function that undoes this."""
    nt = bpy.data.materials[name].node_tree
    b, out = nt.nodes['Principled BSDF'], next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    path, clear, mix, either = (nt.nodes.new(k) for k in ('ShaderNodeLightPath', 'ShaderNodeBsdfTransparent', 'ShaderNodeMixShader', 'ShaderNodeMath'))
    either.operation = 'MAXIMUM'
    nt.links.new(path.outputs['Is Shadow Ray'], either.inputs[0]); nt.links.new(path.outputs['Is Diffuse Ray'], either.inputs[1])
    nt.links.new(either.outputs[0], mix.inputs[0]); nt.links.new(b.outputs[0], mix.inputs[1]); nt.links.new(clear.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])

    def undo():
        for n in (path, clear, mix, either):
            nt.nodes.remove(n)
        nt.links.new(b.outputs[0], out.inputs[0])
    return undo


def picture_bake(objs, size, name):
    """Irradiance of every texel. Bare metal has no diffuse light to measure, so for this time it is painted."""
    im = bpy.data.images.new(name, size, size, float_buffer=True, alpha=True)
    metal = {}
    for m in {m for o in objs for m in o.data.materials}:
        s = m.node_tree.nodes['Principled BSDF'].inputs['Metallic']
        metal[s] = s.default_value
        s.default_value = 0
    for o in objs:
        for m in o.data.materials:
            nt = m.node_tree
            t = nt.nodes.get('_bake') or nt.nodes.new('ShaderNodeTexImage')
            t.name, t.image = '_bake', im
            nt.nodes.active = t
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, target='IMAGE_TEXTURES', margin=0, use_clear=True)
    for s, v in metal.items():
        s.default_value = v
    a = np.empty(size * size * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(size, size, 4)[::-1].copy()                  # first row = top


def cells(objs):
    """Give every triangle of the small parts a texel of its own, in a picture just large enough."""
    n, first = 0, []
    for o in objs:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.to_mesh(o.data)
        bm.free()
        first.append(n)
        n += len(o.data.polygons)
    side = 2 * math.ceil(math.sqrt(n))
    around = np.array([(0, .9), (-.78, -.45), (.78, -.45)])
    for o, i in zip(objs, first):
        k = i + np.arange(len(o.data.polygons))
        at = np.stack([k % (side // 2), k // (side // 2)], -1) * 2 + .5
        lay = o.data.uv_layers.new(name='_cell')
        lay.data.foreach_set('uv', ((at[:, None] + around) / side).astype(np.float32).ravel())
        o.data.uv_layers.active = lay
    return side, first


def face_bake(objs, side, first, name):
    """Mean irradiance of every triangle, then per corner the average of the faces that meet there and look the same way.
    Metals would answer black, so the parts are plain grey while they are measured."""
    keep = [list(o.data.materials) for o in objs]
    for k in ('_grey', '_film'):
        if k not in bpy.data.materials:
            m = bpy.data.materials.new(k)
            m.use_nodes = True
            m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.4, .4, .4, 1)
            if k == '_film':
                let_light_through(k)
    for o in objs:
        for i, m in enumerate(o.data.materials):
            o.data.materials[i] = bpy.data.materials['_film' if m.name == 'im_decal' else '_grey']
    a = picture_bake(objs, side, '_f_' + name)[::-1, :, :3] @ np.array([.2126, .7152, .0722], np.float32)
    res = []
    for o, i, mats in zip(objs, first, keep):
        for j, m in enumerate(mats):
            o.data.materials[j] = m
        n = len(o.data.polygons)
        k = i + np.arange(n)
        f = a[(k // (side // 2)) * 2, (k % (side // 2)) * 2]
        res.append(corners(o.data, f))
    return res


def corners(me, f):
    n = len(me.polygons)
    vi, co, no, ar = np.empty(n * 3, np.int64), np.empty(len(me.vertices) * 3), np.empty(n * 3), np.empty(n)
    me.loops.foreach_get('vertex_index', vi); me.vertices.foreach_get('co', co); me.polygons.foreach_get('normal', no); me.polygons.foreach_get('area', ar)
    key = np.unique(np.round(co.reshape(-1, 3)[vi] * 5000).astype(np.int64), axis=0, return_inverse=True)[1].ravel()
    face = np.repeat(np.arange(n), 3)
    order = np.argsort(key, kind='stable')
    key, face, no = key[order], face[order], no.reshape(-1, 3)
    w = np.maximum(ar, 1e-9)
    total, weight = f[face] * w[face], w[face].copy()
    for d in range(1, 40):
        same = key[d:] == key[:-d]
        if not same.any():
            break
        i = np.nonzero(same)[0]
        p, q = face[i], face[i + d]
        ok = (no[p] * no[q]).sum(1) > .8
        i, p, q = i[ok], p[ok], q[ok]
        total[i] += f[q] * w[q]; weight[i] += w[q]
        total[i + d] += f[p] * w[p]; weight[i + d] += w[p]
    out = np.empty(n * 3, np.float32)
    out[order] = total / weight
    return out


def where_and_facing(objs, size):
    """Place and normal of every texel in the car."""
    keep, bpy.context.scene.cycles.samples = bpy.context.scene.cycles.samples, 1
    res = []
    for kind in ('POSITION', 'NORMAL'):
        im = bpy.data.images.new('_' + kind, size, size, float_buffer=True, alpha=True)
        for o in objs:
            for m in o.data.materials:
                m.node_tree.nodes['_bake'].image = im
        bpy.context.scene.render.bake.normal_space = 'OBJECT'
        bpy.ops.object.bake(type=kind, target='IMAGE_TEXTURES', margin=0, use_clear=True)
        a = np.empty(size * size * 4, np.float32)
        im.pixels.foreach_get(a)
        res.append(a.reshape(size, size, 4)[::-1, :, :3].copy())
    bpy.context.scene.cycles.samples = keep
    return res[0], res[1] * 2 - 1


def level(a, done, pos, nor, reach=.030, rounds=2):
    """Average over neighbours that are also neighbours in the car: takes the grain off small panels, keeps corners and joints."""
    for r in range(rounds):
        step, out, w = 1 + r, a.copy(), np.ones(a.shape[:2], np.float32)
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                if dx == dy == 0:
                    continue
                sh = lambda x: np.roll(x, (dy * step, dx * step), (0, 1))
                k = np.exp(-((sh(pos) - pos) ** 2).sum(-1) / reach ** 2) * ((sh(nor) * nor).sum(-1) > .8) * sh(done)
                out += sh(a) * k[..., None]; w += k
        a = out / w[..., None]
    return a


def spread(a, done):
    """Fill the gaps between the charts with smooth colour: averages of ever larger blocks."""
    lev = [(np.where(done[..., None], a, 0).astype(np.float32), done.astype(np.float32))]
    while lev[-1][1].shape[0] > 4:
        c, w = lev[-1]
        q = lambda x: x[0::2, 0::2] + x[1::2, 0::2] + x[0::2, 1::2] + x[1::2, 1::2]
        n = q(w)
        lev.append((q(c * w[..., None]) / np.maximum(n, 1e-6)[..., None], np.minimum(n, 1)))
    up = lev[-1][0]
    for c, w in lev[-2::-1]:
        up = up.repeat(2, 0).repeat(2, 1)
        up = up * (1 - w[..., None]) + c * w[..., None]
    return up


def denoise(a, done, size):
    """Open Image Denoise, reached by rendering the picture as a glowing sheet seen square on."""
    im = bpy.data.images.new('_dn', size, size, float_buffer=True)
    im.colorspace_settings.name = 'Non-Color'
    px = np.ones((size, size, 4), np.float32)
    px[..., :3] = spread(a, done)[::-1]
    im.pixels.foreach_set(px.ravel())
    old = bpy.context.window.scene
    sc = bpy.data.scenes.new('_dn')
    me = bpy.data.meshes.new('_dn')
    me.from_pydata([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], [], [(0, 1, 2, 3)])
    me.uv_layers.new().data.foreach_set('uv', [0, 0, 1, 0, 1, 1, 0, 1])
    m = bpy.data.materials.new('_dn')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    t, e, o = nt.nodes.new('ShaderNodeTexImage'), nt.nodes.new('ShaderNodeEmission'), nt.nodes.new('ShaderNodeOutputMaterial')
    t.image, t.interpolation = im, 'Closest'
    nt.links.new(t.outputs[0], e.inputs[0]); nt.links.new(e.outputs[0], o.inputs[0])
    me.materials.append(m)
    cam = bpy.data.objects.new('_dnc', bpy.data.cameras.new('_dnc'))
    cam.data.type, cam.data.ortho_scale, cam.location = 'ORTHO', 1, (0, 0, 1)
    sheet = bpy.data.objects.new('_dn', me)
    for x in (cam, sheet):
        sc.collection.objects.link(x)
    sc.camera = cam
    sc.render.engine = 'CYCLES'
    sc.cycles.samples, sc.cycles.pixel_filter_type, sc.cycles.use_adaptive_sampling = 1, 'BOX', False
    sc.cycles.use_denoising, sc.cycles.denoiser, sc.cycles.denoising_input_passes, sc.cycles.denoising_prefilter = True, 'OPENIMAGEDENOISE', 'RGB', 'NONE'
    sc.render.resolution_x = sc.render.resolution_y = size
    sc.view_settings.view_transform = 'Raw'
    sc.render.image_settings.file_format, sc.render.image_settings.color_depth = 'OPEN_EXR', '32'
    sc.render.filepath = os.path.join(TMP, '_dn.exr')
    bpy.ops.render.render(write_still=True, scene=sc.name)
    r = bpy.data.images.load(sc.render.filepath)
    r.colorspace_settings.name = 'Non-Color'
    b = np.empty(size * size * 4, np.float32)
    r.pixels.foreach_get(b)
    bpy.data.images.remove(r)
    for x in (cam, sheet):
        bpy.data.objects.remove(x, do_unlink=True)
    bpy.data.scenes.remove(sc)
    bpy.context.window.scene = old
    return b.reshape(size, size, 4)[::-1, :, :3].copy()


def fill(a, done, reach=24):
    """Extend the charts into the gaps, so that denoising and mip levels stay clean."""
    a, w = np.where(done[..., None], a, 0), done.astype(np.float32)
    for _ in range(reach):
        n, k = np.zeros_like(a), np.zeros_like(w)
        for ax in (0, 1):
            for d in (1, -1):
                n += np.roll(a * w[..., None], d, ax); k += np.roll(w, d, ax)
        new = (w == 0) & (k > 0)
        a[new] = n[new] / k[new][:, None]
        w[new] = 1
    a[w == 0] = a[done].mean(axis=0)
    return a


def save(a, scale, path):
    from PIL import Image
    v = np.sqrt(np.clip(a / scale, 0, 1)) * 255
    rng = np.random.default_rng(1)
    v = v + rng.random(v.shape[:2])[..., None] - .5               # hides the steps on smooth walls
    Image.fromarray(np.clip(np.round(v), 0, 255).astype(np.uint8)).save(path, quality=90, method=6)
    print('PICTURE', os.path.basename(path), os.path.getsize(path) // 1024, 'KB')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('car')
    ap.add_argument('--size', type=int, default=2048)
    ap.add_argument('--samples', type=int, default=48)
    ap.add_argument('--part-samples', type=int, default=64)
    a = ap.parse_args()
    t0 = time.time()
    tick = lambda s: print(f'{time.time() - t0:6.1f}s {s}', flush=True)
    os.makedirs(TMP, exist_ok=True)
    reset()
    car = next(c for c in FORMATION['cars'] if c['id'] == a.car)
    root, sal = interior.build(car)
    mesh = [o for o in root.children_recursive if o.type == 'MESH']
    big = [o for o in mesh if o.name in ('saloon_lit', 'saloon_seat') or (o.name.startswith(('door_', 'gangway_door_')) and o.name.endswith('_in')) or o.get('bake') == 'big']
    small = [o for o in mesh if o.name == 'saloon_fine' or o.name.endswith('_fine') or o.name.endswith('_print') or o.name.startswith(('cutout_lamp', 'cab_blind')) or o.get('bake') == 'small']
    small = list(dict.fromkeys(small))
    around = shell(car)
    drop_uv(mesh)
    unwrap(big)
    # one small cube at the ring of every strap measures the light there
    P, W = bpy.data.objects['straps']['places'], bpy.data.objects['shades']['places']
    bm = bmesh.new()
    for i in range(0, len(P), 5):
        bmesh.ops.create_cube(bm, size=.02, matrix=Matrix.Translation((P[i], P[i + 1] - .16, P[i + 2])))
    for i in range(0, len(W), 5):                                 # and one in front of every window blind
        bmesh.ops.create_cube(bm, size=.02, matrix=Matrix.Translation((W[i] * 1.32, (W[i + 3] + W[i + 4]) / 2, W[i + 1])))
    me = bpy.data.meshes.new('_probe')
    bm.to_mesh(me); bm.free()
    probe = bpy.data.objects.new('_probe', me)
    bpy.context.scene.collection.objects.link(probe)
    me.materials.append(bpy.data.materials.new('_p'))
    for o in [*bpy.data.objects['straps'].children, *bpy.data.objects['shades'].children]:
        o.hide_render = True
    # A sliding leaf stands open, right in front of the wall it slides along. It takes its light where it is shut, and shades nothing.
    slid = [(o, Vector(list(o['slide']))) for o in root.children_recursive if hasattr(o.get('slide'), '__len__')]  # an end door has a plain number
    for o, way in slid:
        o.matrix_basis = o.matrix_basis @ Matrix.Translation(way)
        for part in o.children_recursive:
            part.visible_diffuse = part.visible_glossy = part.visible_transmission = part.visible_shadow = False
    # hidden glass of the inner frames is thin enough to ignore
    for o in mesh:
        if o.name.endswith('_glass'):
            o.hide_render = True
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples, sc.cycles.use_adaptive_sampling = a.samples, False
    sc.cycles.max_bounces, sc.cycles.diffuse_bounces, sc.cycles.glossy_bounces, sc.cycles.transparent_max_bounces = 8, 6, 2, 8
    sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
    sc.cycles.sample_clamp_indirect = 4
    sc.render.threads_mode, sc.render.threads = 'FIXED', 4
    solid_again = let_light_through('im_decal')
    side, first = cells(small + [probe])
    tick('ready')
    scale, light, factor = {}, {}, {}
    for kind in ('lamp', 'day'):
        lights(kind)
        raw = picture_bake(big, a.size, kind)
        done = raw[..., 3] > .5
        tick(kind + f' picture, {done.mean():.0%} of the map used')
        if kind == 'lamp':
            pos, nor = where_and_facing(big, a.size)
        clean = level(denoise(raw[..., :3], done, a.size), done, pos, nor)
        # White balance of a camera in the saloon: the cream walls tint all light, and the eye takes most of that away.
        tint = np.median(clean[done], axis=0)
        clean *= (tint.mean() / tint) ** BALANCE
        tick(kind + ' denoised')
        sc.cycles.samples = a.part_samples
        light[kind] = face_bake(small + [probe], side, first, kind)
        sc.cycles.samples = a.samples
        tick(kind + ' small parts')
        v = clean[done].max(axis=1)
        scale[kind] = float(min(np.percentile(v, 99.5) * 1.1, 9 * np.median(v)))   # the housings around the tubes may saturate
        factor[kind] = scale[kind] / float(np.median(v))
        print('   ', kind, 'median', float(np.median(v)), 'scale', scale[kind])
        save(fill(clean, done), scale[kind], os.path.join(OUT, f'{car["id"]}_{kind}.webp'))
    enc = lambda x, k: np.sqrt(np.clip(x / scale[k], 0, 1))
    for i, o in enumerate(small):
        o.data.uv_layers.remove(o.data.uv_layers['_cell'])
        lay = o.data.uv_layers.new(name='Light')
        uv = np.stack([enc(light['lamp'][i], 'lamp'), 1 - enc(light['day'][i], 'day')], -1).astype(np.float32)
        lay.data.foreach_set('uv', uv.ravel())
    n, w = len(P) // 5, len(W) // 5
    root['light'] = [round(factor['lamp'], 4), round(factor['day'], 4)]
    at = [enc(light[k][-1].reshape(n + w, -1).mean(axis=1), k) for k in ('lamp', 'day')]
    every = [round(float(v), 3) for p in zip(*at) for v in p]
    bpy.data.objects['straps']['light'], bpy.data.objects['shades']['light'] = every[:2 * n], every[2 * n:]
    for m in bpy.data.materials:
        if m.node_tree and m.node_tree.nodes.get('_bake'):
            m.node_tree.nodes.remove(m.node_tree.nodes['_bake'])
    solid_again()
    for o, way in slid:
        o.matrix_basis = o.matrix_basis @ Matrix.Translation(-way)
    for o in around + [probe]:
        bpy.data.objects.remove(o, do_unlink=True)
    for name in LAMPS:
        if name in bpy.data.materials:
            bpy.data.materials[name].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 0
    for o in mesh:
        if 'bake' in o:
            del o['bake']
    out = os.path.join(ROOT, 'build', car['id'] + '_interior.glb')
    export_glb(root, out)
    tick(f'BUILT {tris(root.children_recursive)} tris {os.path.getsize(out) / 1e6:.2f} MB')
