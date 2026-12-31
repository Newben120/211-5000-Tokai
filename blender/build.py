"""Build one car (or all, in turn) and write the raw GLB to build/ and the editable master.
scripts/pack.mjs then makes the web models in assets/web.

    python blender/build.py kumoha211-5046          # one car
    python blender/build.py                         # all four
    python blender/build.py kuha210-5315 --blend    # also save master/<id>.blend
    python blender/build.py kuha210-5315 --interior # saloon only: build/<id>_interior.glb
"""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, 'lib'), os.path.join(HERE, 'parts')]
import bpy
import core
from core import reset, node, tris, export_glb
import body, front

ROOT = os.path.dirname(HERE)
FORMATION = json.load(open(os.path.join(ROOT, 'data', 'formation.json')))


def build_car(car, only_body=False):
    root = node(car['id'])
    root['number'], root['set'], root['era'] = car['number'], FORMATION['set'], FORMATION['referenceEra']['id']
    b = node('body', root)
    cx = body.Ctx(car, b)
    body.build_shell(cx)
    body.build_sides(cx)
    body.build_doors(cx)
    if car['cab']:
        body.build_crew_doors(cx)
    front.build(cx)
    ni = body.build_interior(cx)
    ni.parent = root
    if only_body:
        return root
    import bogie, coupler, roof, underfloor
    cab = {'front': 1, 'rear': 2}.get(car['cab'])
    for i, z in ((1, 6.9), (2, -6.9)):
        bogie.build_bogie(root, car['bogie'], f'bogie_{i}', z, 'cab' if cab == i else None, car['id'].split('2')[0])
    for name, z, f in (('coupler_front', 10.0, 1), ('coupler_rear', -10.0, -1)):
        lead = (car['cab'] == 'front' and f > 0) or (car['cab'] == 'rear' and f < 0)
        (coupler.build_coupler_front if lead else coupler.build_coupler_mid)(root, name, z, f)
    roof.build_roof(root, car)
    underfloor.build_underfloor(root, car)
    return root


def build_saloon(car):
    """The saloon is a model of its own; the viewer loads it when somebody goes inside."""
    import interior
    return interior.build(car)[0]


if __name__ == '__main__':
    INSIDE = '--interior' in sys.argv
    ids = [a for a in sys.argv[1:] if not a.startswith('--')]
    for car in FORMATION['cars']:
        if ids and car['id'] not in ids:
            continue
        t = time.time()
        reset()
        root = build_saloon(car) if INSIDE else build_car(car, '--body-only' in sys.argv)
        n = tris(root.children_recursive)
        out = os.path.join(ROOT, 'build', car['id'] + ('_interior' if INSIDE else '') + '.glb')
        os.makedirs(os.path.dirname(out), exist_ok=True)
        export_glb(root, out)
        if '--blend' in sys.argv:
            os.makedirs(os.path.join(ROOT, 'master'), exist_ok=True)
            bpy.ops.file.pack_all()
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, 'master', os.path.basename(out)[:-4] + '.blend'), compress=True)
        print(f"BUILT {car['id']} {n} tris {os.path.getsize(out) / 1e6:.2f} MB {time.time() - t:.1f}s")
