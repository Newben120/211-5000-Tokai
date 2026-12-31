"""Faces of the interior that a person inside would see from behind (the viewer does not draw them, which leaves holes).
Casts rays from places where the eye can be and counts the hits on back faces per object and material.
Prints and blinds are thin and count here without being faults.

    python blender/check_interior.py kuha210-5315
"""
import collections, json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, 'lib'), os.path.join(HERE, 'parts')]
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import interior
from core import reset

RAYS = 4000


def tree(root):
    points, faces, names = [], [], []
    for o in root.children_recursive:
        if o.type != 'MESH' or o.name.endswith('_glass') or o.name.startswith(('strap_', 'shade_')):
            continue
        k = len(points)
        points += [o.matrix_world @ v.co for v in o.data.vertices]
        for p in o.data.polygons:
            faces.append([k + i for i in p.vertices])
            names.append((o.name, o.data.materials[p.material_index].name))
    return BVHTree.FromPolygons(points, faces), names


def eyes(cab):
    out = [(x, y, z) for z in (-8, -6.5, -5, -3, -1, 0, 2, 4, 6.5, 8) for x in (-.5, 0, .5) for y in (1.6, 2.3, 2.7)]
    if cab:
        out += [(x, y, cab * z) for x in (-1, -.6, .6, 1) for y in (2.0, 2.62) for z in (8.55, 8.9)]
    return out


def main():
    formation = json.load(open(os.path.join(HERE, '..', 'data', 'formation.json'), encoding='utf-8'))
    random.seed(3)
    for name in sys.argv[1:]:
        reset()
        root, saloon = interior.build(next(c for c in formation['cars'] if c['id'] == name))
        bpy.context.view_layer.update()
        bvh, names = tree(root)
        hits, back = 0, collections.defaultdict(list)
        for eye in eyes(saloon.cab):
            for _ in range(RAYS):
                d = Vector([random.gauss(0, 1) for _ in range(3)]).normalized()
                at, normal, i, dist = bvh.ray_cast(Vector(eye), d)
                if i is None or dist < .03:
                    continue
                hits += 1
                if normal.dot(d) > .02:
                    back[names[i]].append(at)
        print(f'CHECK {name}: {hits} rays, {sum(map(len, back.values()))} from behind')
        for (o, m), v in sorted(back.items(), key=lambda q: -len(q[1])):
            print(f'  {len(v):5d}  {o} / {m}  ' + '  '.join(f'{a} {min(p[k] for p in v):.2f}..{max(p[k] for p in v):.2f}' for k, a in enumerate('xyz')))


main()
