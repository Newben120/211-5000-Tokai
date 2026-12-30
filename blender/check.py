"""Mechanical checks of one car: broken faces, inside-out shells, clearance to the rails and
interference between running gear and underfloor devices. Prints what it finds, gives no score.

    python blender/check.py kumoha211-5046
"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, 'lib'), os.path.join(HERE, 'parts')]
import numpy as np
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import build
from core import reset


def islands(nv, edges):
    lab = np.arange(nv)
    while True:
        m = np.minimum(lab[edges[:, 0]], lab[edges[:, 1]])
        new = lab.copy()
        np.minimum.at(new, edges[:, 0], m)
        np.minimum.at(new, edges[:, 1], m)
        new = new[new]
        if (new == lab).all():
            return lab
        lab = new


def shells(o):
    me = o.data
    me.calc_loop_triangles()
    nv = len(me.vertices)
    co = np.empty(nv * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    if not np.isfinite(co).all():
        return dict(nonfinite=True)
    tri = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get('vertices', tri); tri = tri.reshape(-1, 3)
    if not len(tri):
        return dict(empty=True)
    key = np.round(co, 6)
    _, weld = np.unique(key, axis=0, return_inverse=True)       # weld split vertices for the topology only
    weld = weld.ravel(); t = weld[tri]
    pts = np.zeros((weld.max() + 1, 3)); pts[weld] = co
    a, b, c = pts[t[:, 0]], pts[t[:, 1]], pts[t[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    good = area > 1e-10
    e = np.concatenate([t[good][:, [0, 1]], t[good][:, [1, 2]], t[good][:, [2, 0]]])
    lab = islands(len(pts), e)
    und = np.sort(e, axis=1)
    uq, inv, cnt = np.unique(und, axis=0, return_inverse=True, return_counts=True)
    open_lab = set(lab[uq[cnt == 1][:, 0]].tolist())
    vol = np.einsum('ij,ij->i', a, np.cross(b, c)) / 6
    v = np.zeros(len(pts)); np.add.at(v, lab[t[:, 0]], np.where(good, vol, 0))
    roots = np.unique(lab[t[good][:, 0]])
    flipped = [int(r) for r in roots if r not in open_lab and v[r] < -1e-9]
    where = [tuple(round(float(q), 2) for q in pts[lab == r].mean(0)) for r in flipped[:4]]
    return dict(thin=int((~good).sum()), shells=len(roots), open=sum(int(r) in open_lab for r in roots), flipped=len(flipped), where=where)


def box(o):
    p = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return [min(q[i] for q in p) for i in range(3)], [max(q[i] for q in p) for i in range(3)]


def tree(objs, m=None):
    vs, fs = [], []
    for o in objs:
        w = (m @ o.matrix_world) if m else o.matrix_world
        k = len(vs)
        vs += [w @ v.co for v in o.data.vertices]
        fs += [[k + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(vs, fs)


def where(o, pairs):
    """Range of the touching faces of o as x, y, z."""
    c = [o.matrix_world @ o.data.polygons[j].center for _, j in pairs]
    return ' '.join(f"{a} {min(p[i] for p in c):.2f}..{max(p[i] for p in c):.2f}" for i, a in enumerate('xyz'))


if __name__ == '__main__':
    car = next(c for c in build.FORMATION['cars'] if c['id'] == sys.argv[1])
    reset()
    root = build.build_car(car)
    bpy.context.view_layer.update()
    objs = [o for o in root.children_recursive if o.type == 'MESH']
    tot = dict(shells=0, open=0, thin=0, flipped=0)
    for o in objs:
        r = shells(o)
        if 'flipped' not in r:
            print('BAD MESH', o.name, r); continue
        for k in tot: tot[k] += r[k]
        if r['flipped']: print(f"FLIPPED {o.name}: {r['flipped']} of {r['shells']} closed shells, e.g. {r['where']}")
        if not all(o.material_slots[i].material for i in range(len(o.material_slots))) or not o.material_slots: print('NO MATERIAL', o.name)
        if o.matrix_world.determinant() < 0: print('MIRRORED TRANSFORM', o.name)
    print('TOTAL', len(objs), 'meshes', tot)

    def under(n):
        return [o for o in bpy.data.objects[n].children_recursive if o.type == 'MESH'] if n in bpy.data.objects else []
    b = [(o, *box(o)) for o in objs]
    print('WIDTH', max((max(-lo[0], hi[0]), o.name) for o, lo, hi in b), 'HEIGHT', max((hi[1], o.name) for o, lo, hi in b), 'LENGTH', min(lo[2] for _, lo, _ in b), max(hi[2] for *_, hi in b))
    print('LOWEST', sorted((round(lo[1], 3), o.name) for o, lo, hi in b)[:8])
    uf = [o for o in objs if o.name.startswith('uf_')]
    for n, z in (('bogie_1', 6.9), ('bogie_2', -6.9)):
        for deg in (0, 3, -3):                 # 3 deg is about a 130 m curve
            m = Matrix.Translation((0, 0, z)) @ Matrix.Rotation(math.radians(deg), 4, 'Y') @ Matrix.Translation((0, 0, -z))
            t = tree(under(n), m)
            for o in uf + under('coupler_front') + under('coupler_rear'):
                lo, hi = box(o)
                if hi[2] < z - 2.2 or lo[2] > z + 2.2: continue
                k = t.overlap(tree([o]))
                if k: print(f'TOUCH {n} at {deg} deg / {o.name}: {len(k)} face pairs', where(o, k))
    ut = [(o, *box(o), tree([o])) for o in uf if 'underframe' not in o.name and 'pipes' not in o.name]
    for i, (o, lo, hi, t) in enumerate(ut):
        for q, l2, h2, t2 in ut[i + 1:]:
            if all(lo[j] < h2[j] and l2[j] < hi[j] for j in range(3)):
                k = len(t.overlap(t2))
                if k: print(f'TOUCH {o.name} / {q.name}: {k} face pairs')
