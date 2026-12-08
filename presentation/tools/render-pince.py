# Rendu Blender de la pince seule (public/pince-v90.glb) sous les angles des photos du 08/12, pour comparer avec le vrai objet.
# Run:  blender.exe -b --python tools/render-pince.py -- <dossier-de-sortie> [front|side|three]...
# The assembly frame: fingers run along +x, jaws slanted 36.5 degrees (see make-pince.mjs). Units: metres.
import bpy, math, sys, os, json
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, '..'))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0] if argv else os.path.join(ROOT, 'tools')
VIEWS = argv[1:] or ['front', 'side', 'three']
ENV = os.environ.get

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, 'public', 'pince-v90.glb'))
objs = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
ONLY = [n for n in ENV('ONLY', '').split(',') if n]
for o in objs:
    if ONLY and o.name not in ONLY: o.hide_render = True
objs = [o for o in objs if not ONLY or o.name in ONLY]
mat = bpy.data.materials.new('noir'); mat.use_nodes = True
b = mat.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (0.02, 0.02, 0.022, 1); b.inputs['Roughness'].default_value = 0.5
steel = bpy.data.materials.new('inox'); steel.use_nodes = True
sb = steel.node_tree.nodes['Principled BSDF']; sb.inputs['Base Color'].default_value = (0.75, 0.76, 0.78, 1)
sb.inputs['Metallic'].default_value = 1.0; sb.inputs['Roughness'].default_value = 0.28
for o in objs:
    o.data.materials.clear(); o.data.materials.append(steel if o.name.startswith('vis') else mat)
    bpy.context.view_layer.objects.active = o
mn = Vector((1e9,) * 3); mx = Vector((-1e9,) * 3)
for o in objs:
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c); mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
    print('PART', o.name, [round(v, 4) for v in (o.matrix_world @ Vector(o.bound_box[0]))], [round(v, 4) for v in (o.matrix_world @ Vector(o.bound_box[6]))])
print('BBOX', [round(v, 4) for v in mn], [round(v, 4) for v in mx])
ctr = (mn + mx) / 2

world = bpy.data.worlds.new('w'); scn.world = world; world.use_nodes = True
bg = world.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (0.8, 0.8, 0.78, 1); bg.inputs['Strength'].default_value = 1.0
def area(loc, energy, size=0.6):
    d = bpy.data.lights.new('l', 'AREA'); d.energy = energy; d.size = size
    o = bpy.data.objects.new('l', d); scn.collection.objects.link(o); o.location = loc
    o.rotation_euler = (ctr - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
area(ctr + Vector((0.2, -0.5, 0.4)), 60); area(ctr + Vector((-0.2, 0.4, 0.5)), 30)
cam_d = bpy.data.cameras.new('c'); cam_d.lens = 70; cam = bpy.data.objects.new('c', cam_d); scn.collection.objects.link(cam); scn.camera = cam
scn.render.engine = 'CYCLES'; scn.cycles.samples = int(ENV('SAMPLES', '24')); scn.cycles.use_denoising = True
scn.render.resolution_x, scn.render.resolution_y = int(ENV('W', '1100')), int(ENV('H', '1100'))
scn.view_settings.view_transform = 'Standard'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA'):
        prefs.compute_device_type = kind; prefs.get_devices()
        if [d for d in prefs.devices if d.type == kind]:
            for d in prefs.devices: d.use = d.type == kind
            scn.cycles.device = 'GPU'; break
except Exception as e:
    print('gpu', e)
DIRS = {k: [v[0], -v[2], v[1]] for k, v in json.loads(ENV('DIRS', '{}')).items()}      # directions given in the assembly frame (x forward, y thickness, z jaw opening); Blender: (x, -z, y)
default = {'front': [1, 0, 0], 'side': [0, -1, 0], 'three': [0.7, -0.45, 0.55]}
for v in VIEWS:
    d = Vector(DIRS.get(v) or default[v]).normalized()
    cam.location = ctr + d * float(ENV('DIST', '0.9')); cam.rotation_euler = (ctr - cam.location).to_track_quat('-Z', 'Z' if abs(d.z) < 0.9 else 'Y').to_euler()
    scn.render.filepath = os.path.join(OUT, f'pince-{v}.png'); bpy.ops.render.render(write_still=True)


