# Rendu Blender de test de Wall-E (SO-101 + pince V90) sur fond blanc, pour valider la lumière avant la vue éclatée.
# Run:  blender.exe -b --python tools/render-walle.py -- <out.png> [samples] [width] [height]
# Variables d'environnement (optionnelles): POSE (JSON), CAM (JSON [x,y,z]), TARGET (JSON), LENS, JAW.
# Sources: public/so101.glb, public/pince-v90.glb. Unités: mètres, Z vers le haut.
# Matières: bras blanc mat, moteurs noirs mats, pince noire mate. Rien d'ajouté: ni câbles, ni plaques. Le montage de la pince est celui de render-cell.py (estimé).
import bpy, json, math, sys, os
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, '..'))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0] if argv else os.path.join(HERE, '_out', 'walle-blanc.png')
SAMPLES = int(argv[1]) if len(argv) > 1 else 128
W = int(argv[2]) if len(argv) > 2 else 1800
H = int(argv[3]) if len(argv) > 3 else 1200
ENV = os.environ.get

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene

def lin(c): return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c)

def mat(name, color, rough=0.6, bump=0.0, bump_scale=900.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*lin(color), 1); b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = 0.25
    if bump:
        tc = nt.nodes.new('ShaderNodeTexCoord'); noise = nt.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = bump_scale; noise.inputs['Detail'].default_value = 6
        nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = 0.002
        nt.links.new(noise.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m

def import_glb(name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, 'public', name))
    objs = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new(name + '-base', None); scn.collection.objects.link(root)
    fix = bpy.data.objects.new(name + '-axes', None); scn.collection.objects.link(fix); fix.parent = root
    fix.rotation_euler = (-math.pi / 2, 0, 0)
    for o in objs:
        if o.parent is None: o.parent = fix
    return root, objs

def rotq(o, axis, a):
    ax = Vector((axis[0], -axis[2], axis[1])); s = math.sin(a / 2)
    o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = (math.cos(a / 2), ax.x * s, ax.y * s, ax.z * s)

so_root, so = import_glb('so101.glb')
POSE = {'shoulder_pan': 0.5, 'shoulder_lift': 0.2, 'elbow_flex': 0.7, 'wrist_flex': 1.0, 'wrist_roll': 0.0}
if ENV('POSE'): POSE.update(json.loads(ENV('POSE')))
J = {o.name[4:]: o for o in so if o.name.startswith('rot_')}
for j, a in POSE.items(): rotq(J[j], (0, 0, 1), a)
for o in so:
    if o.type == 'MESH': print('MATS', o.name, [m.name for m in o.data.materials])
white = mat('plastique-blanc', (0.74, 0.74, 0.72), rough=0.7, bump=0.15, bump_scale=900)
dark = mat('moteur', tuple(map(float, ENV('DARK','0.03,0.03,0.035').split(','))), rough=0.6)
for o in so:
    if o.type == 'MESH':
        for s in o.material_slots:
            s.material = dark if 'sts3215' in (s.material.name if s.material else '') else white      # motors are told by their original material, as in src/site/hero3d.js
for o in so:
    if o.type == 'MESH' and ('moving_jaw' in o.name or o.name == 'gripper_link_v1'): o.hide_render = True; o.hide_viewport = True   # stock jaws: the V90 gripper replaces both (same as render-cell.py)

gp_root, gp = import_glb('pince-v90.glb')
for o in gp:
    if o.parent is not None and o.parent.name.endswith('-axes'): o.parent = None
bpy.data.objects.remove(gp_root)
link = next(o for o in so if o.name == 'link_gripper_link')
black = mat('pince-noire', (0.02, 0.02, 0.022), rough=0.6)
steel = mat('vis', (0.12, 0.12, 0.13), rough=0.6)       # screws: dark matte, no shiny metal
E_F = Vector((0.1796, 0.0, 0.0040)); T_TOOL = Vector((-0.0079, 0.0, -0.088))
Cm = Matrix.Rotation(math.pi / 2, 4, 'X')
MOUNT_FIT = Vector((0.0014, -0.0048, -0.0077))
Mf = Matrix.Translation(MOUNT_FIT) @ Matrix.Translation(T_TOOL) @ Matrix.Rotation(math.radians(36.5), 4, 'Y') @ Matrix.Translation(-E_F)
JAW_PIVOT = Vector((0.158, 0.0, 0.078)); JAW_CAD = 0.11; JAW = float(ENV('JAW', '0.45'))
Rjaw = Matrix.Translation(JAW_PIVOT) @ Matrix.Rotation(-(JAW - JAW_CAD), 4, 'Y') @ Matrix.Translation(-JAW_PIVOT)
for o in gp:
    if o.type == 'MESH':
        o.parent = link; o.matrix_parent_inverse = Matrix.Identity(4)
        o.matrix_basis = Cm @ (Mf @ Rjaw if 'mobile' in o.name else Mf) @ Cm.inverted()
        for s in o.material_slots: s.material = steel if o.name.startswith('vis') else black

bpy.context.view_layer.update()
mn = Vector((1e9,) * 3); mx = Vector((-1e9,) * 3)
for o in bpy.data.objects:
    if o.type == 'MESH' and not o.hide_render:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c); mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
for o in bpy.data.objects:
    if o.type == 'MESH': print('OBJ', o.name)
print('BBOX', [round(v, 4) for v in mn], [round(v, 4) for v in mx])
ctr = (mn + mx) / 2; ground = min((o.matrix_world @ Vector(c)).z for o in so if o.name.startswith('base_link') for c in o.bound_box) - 0.0003
size = max((mx - mn).x, (mx - mn).y, (mx - mn).z)

# floor: a white plane that only receives the soft shadow (shadow catcher), the rest of the picture is the white world
bpy.ops.mesh.primitive_plane_add(size=4, location=(ctr.x, ctr.y, ground)); fl = bpy.context.active_object
fl.is_shadow_catcher = True
bg = bpy.data.worlds.new('w'); scn.world = bg; bg.use_nodes = True
nt = bg.node_tree; n = nt.nodes['Background']; n.inputs['Color'].default_value = (1, 1, 1, 1); n.inputs['Strength'].default_value = float(ENV('AMB', '0.08'))
# the camera sees pure white (#ffffff, same as the page); the light on the arm comes from a dimmer world plus the three lamps
bw = nt.nodes.new('ShaderNodeBackground'); bw.inputs['Color'].default_value = (1, 1, 1, 1); bw.inputs['Strength'].default_value = 1.0
lp = nt.nodes.new('ShaderNodeLightPath'); mx_ = nt.nodes.new('ShaderNodeMixShader'); out = nt.nodes['World Output']
nt.links.new(lp.outputs['Is Camera Ray'], mx_.inputs['Fac']); nt.links.new(n.outputs['Background'], mx_.inputs[1]); nt.links.new(bw.outputs['Background'], mx_.inputs[2]); nt.links.new(mx_.outputs['Shader'], out.inputs['Surface'])

def aim(ob, target): ob.rotation_euler = (target - ob.location).to_track_quat('-Z', 'Y').to_euler()
def area(name, loc, size_, energy, target=None):
    d = bpy.data.lights.new(name, 'AREA'); d.energy = energy; d.size = size_
    o = bpy.data.objects.new(name, d); scn.collection.objects.link(o); o.location = loc; aim(o, target or ctr)
area('douce', ctr + Vector((-0.25, -0.5, 0.7)), 0.6, 14)                    # large soft key from above, front left
area('rasante', ctr + Vector((0.75, 0.05, 0.12)), 0.2, 16)                  # slightly raking side light, from the right, low
area('remplissage', ctr + Vector((-0.5, 0.6, 0.35)), 1.2, 3)

cam_d = bpy.data.cameras.new('c'); cam_d.lens = float(ENV('LENS', '50'))
cam = bpy.data.objects.new('c', cam_d); scn.collection.objects.link(cam); scn.camera = cam
cam.location = Vector(json.loads(ENV('CAM', 'null'))) if ENV('CAM') else ctr + Vector(json.loads(ENV('CAMDIR', '[-0.55, -0.85, 0.25]'))).normalized() * size * float(ENV('DISTK', '3.4'))
aim(cam, Vector(json.loads(ENV('TARGET'))) if ENV('TARGET') else ctr)
cam.rotation_euler = (Vector(json.loads(ENV('TARGET'))) if ENV('TARGET') else ctr).__sub__(cam.location).to_track_quat('-Z', 'Y').to_euler()

scn.render.engine = 'CYCLES'; scn.cycles.samples = SAMPLES; scn.cycles.use_denoising = True
scn.cycles.denoiser = 'OPENIMAGEDENOISE'
scn.render.resolution_x, scn.render.resolution_y = W, H
scn.render.film_transparent = False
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
scn.render.filepath = OUT; bpy.ops.render.render(write_still=True)
print('DONE', OUT)
