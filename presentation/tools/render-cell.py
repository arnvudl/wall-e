# Gate 2 (ADR-007): one still image of the real cell, rendered in Blender from the digital twin.
# Run:  blender.exe -b --python tools/render-cell.py -- <out.png> [samples] [width] [height] [export.glb]
# Sources (read only): ../calibration/twin/{scene.json, cameras.json, arm_base.json, mat_top_view.png}
# and public/so101.glb (the real SO-101 model, same joint tree as the twin viewer). Units: metres, Z up.
# Piece positions in the pick zone are chosen for the picture (scene.json only lists one piece).
import bpy, bmesh, json, math, sys, os, time
from mathutils import Vector, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
TWIN = os.path.normpath(os.path.join(ROOT, '..', 'calibration', 'twin'))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0] if argv else os.path.join(ROOT, 'public', 'cell', 'cellule-rendu.png')
SAMPLES = int(argv[1]) if len(argv) > 1 else 96
W = int(argv[2]) if len(argv) > 2 else 2560
H = int(argv[3]) if len(argv) > 3 else 1080
GLB_OUT = argv[4] if len(argv) > 4 else None

# colours of the site (tokens.css), in sRGB
INK = (0.031, 0.035, 0.039)
SALMON = (1.0, 0.765, 0.639)
SIGNAL = (0.937, 0.169, 0.176)

spec = json.load(open(os.path.join(TWIN, 'scene.json'), encoding='utf8'))
cams = json.load(open(os.path.join(TWIN, 'cameras.json'), encoding='utf8'))
base = json.load(open(os.path.join(TWIN, 'arm_base.json'), encoding='utf8'))

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene

def lin(c):  # sRGB 0..1 -> linear
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c)

def mat(name, color, rough=0.6, metal=0.0, emit=None, strength=0.0, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*lin(color), 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if coat: b.inputs['Coat Weight'].default_value = coat
    if emit:
        b.inputs['Emission Color'].default_value = (*lin(emit), 1); b.inputs['Emission Strength'].default_value = strength
    return m

def desat(c, k):  # pull a colour toward its grey: "peu saturé"
    g = sum(c) / 3
    return tuple(g + (v - g) * k for v in c)

def box(name, x, y, z0, z1, m):
    me = bpy.data.meshes.new(name); ob = bpy.data.objects.new(name, me); scn.collection.objects.link(ob)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
    ob.scale = (x[1] - x[0], y[1] - y[0], z1 - z0); ob.location = ((x[0] + x[1]) / 2, (y[0] + y[1]) / 2, (z0 + z1) / 2)
    ob.data.materials.append(m)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True); bpy.ops.object.transform_apply(scale=True); ob.select_set(False)
    return ob

def prism(name, pts, h, m, at, yaw=0.0):
    me = bpy.data.meshes.new(name); ob = bpy.data.objects.new(name, me); scn.collection.objects.link(ob)
    bm = bmesh.new(); vs = [bm.verts.new((px, py, 0)) for px, py in pts]
    f = bm.faces.new(vs); r = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, 0, h), verts=[v for v in r['geom'] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    bev = ob.modifiers.new('bevel', 'BEVEL'); bev.width = 0.0004; bev.segments = 2
    ob.location = (at[0], at[1], 0.0); ob.rotation_euler = (0, 0, yaw); ob.data.materials.append(m)
    for p in ob.data.polygons: p.use_smooth = False
    return ob

# --- table and mat ---------------------------------------------------------------------------------------------------------
t = spec['table']
box('table', t['x'], t['y'], -0.03, t['top_z'], mat('table', (0.07, 0.07, 0.075), rough=0.5))
box('sol', (-6, 6), (-6, 6), -0.08, -0.03, mat('sol', (0.012, 0.013, 0.014), rough=0.95))
px0, px1, py0, py1 = cams['mat_extent']
mm = bpy.data.materials.new('tapis'); mm.use_nodes = True
nt = mm.node_tree; bsdf = nt.nodes['Principled BSDF']
tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = bpy.data.images.load(os.path.join(TWIN, 'mat_top_view.png'))
tex.image.colorspace_settings.name = 'sRGB'
hsv = nt.nodes.new('ShaderNodeHueSaturation'); hsv.inputs['Saturation'].default_value = 0.78; hsv.inputs['Value'].default_value = 0.55
nt.links.new(tex.outputs['Color'], hsv.inputs['Color']); nt.links.new(hsv.outputs['Color'], bsdf.inputs['Base Color'])
bsdf.inputs['Roughness'].default_value = 0.72
me = bpy.data.meshes.new('tapis'); mat_ob = bpy.data.objects.new('tapis', me); scn.collection.objects.link(mat_ob)
bm = bmesh.new()
vs = [bm.verts.new(p) for p in ((px0, py0, 0.0), (px1, py0, 0.0), (px1, py1, 0.0), (px0, py1, 0.0))]
bm.faces.new(vs); uv = bm.loops.layers.uv.new('UVMap')
for face in bm.faces:
    for loop, uvc in zip(face.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): loop[uv].uv = uvc
bm.to_mesh(me); bm.free(); me.materials.append(mm)
mat_ob.location.z = 0.0005

# --- markers, tape, box, pieces --------------------------------------------------------------------------------------------
white = mat('ruban', (0.86, 0.86, 0.85), rough=0.5)
for tp in spec['tapes']:
    box('ruban', tp['x'], tp['y'], 0.0004, 0.0011, white)
bx = spec['box']
cardboard = mat('boite', desat((bx['color'][0] / 255, bx['color'][1] / 255, bx['color'][2] / 255), 0.7), rough=0.85)
w = bx['wall']
box('boite-fond', bx['x'], bx['y'], 0, w, cardboard)
box('boite-av', bx['x'], (bx['y'][0], bx['y'][0] + w), 0, bx['height'], cardboard)
box('boite-ar', bx['x'], (bx['y'][1] - w, bx['y'][1]), 0, bx['height'], cardboard)
box('boite-g', (bx['x'][0], bx['x'][0] + w), bx['y'], 0, bx['height'], cardboard)
box('boite-d', (bx['x'][1] - w, bx['x'][1]), bx['y'], 0, bx['height'], cardboard)

def piece_pts(shape):
    p = spec['piece_shapes'][shape]
    if shape == 'circle':
        return [(p['diameter'] / 2 * math.cos(a * math.tau / 48), p['diameter'] / 2 * math.sin(a * math.tau / 48)) for a in range(48)]
    if shape == 'hexagon':
        return [(p['circumradius'] * math.cos(a * math.pi / 3), p['circumradius'] * math.sin(a * math.pi / 3)) for a in range(6)]
    if shape == 'triangle':
        r = p['side'] / math.sqrt(3); return [(r * math.cos(math.pi / 2 + k * math.tau / 3), r * math.sin(math.pi / 2 + k * math.tau / 3)) for k in range(3)]
    return [((p['outer_radius'] if k % 2 == 0 else p['outer_radius'] * p['inner_ratio']) * math.cos(math.pi / 2 + k * math.pi / 5),
             (p['outer_radius'] if k % 2 == 0 else p['outer_radius'] * p['inner_ratio']) * math.sin(math.pi / 2 + k * math.pi / 5)) for k in range(10)]

hpiece = spec['piece_height']
layout = [('star', 0.095, -0.118, 0.4), ('triangle', 0.140, -0.180, 1.9), ('circle', 0.072, -0.188, 0.0), ('hexagon', 0.150, -0.112, 0.2)]
for shape, x, y, yaw in layout:
    c = spec['piece_shapes'][shape]['color']
    prism(shape, piece_pts(shape), hpiece, mat(shape, desat(tuple(v / 255 for v in c), 0.78), rough=0.45, coat=0.25), (x, y), yaw)

# the red origin point of Romo's frame (438.8 ; -172.8 mm): the one red accent of the picture
bpy.ops.mesh.primitive_cylinder_add(radius=0.0075, depth=0.0012, location=(0.4388, -0.1728, 0.0012), vertices=48)
dot = bpy.context.object; dot.name = 'point-rouge'; dot.data.materials.append(mat('rouge', SIGNAL, rough=0.4, emit=SIGNAL, strength=6.0))

# --- the real SO-101 -------------------------------------------------------------------------------------------------------
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, 'public', 'so101.glb'))
arm_objs = [o for o in bpy.data.objects if o not in before]
root_empty = bpy.data.objects.new('so101-base', None); scn.collection.objects.link(root_empty)
# glTF importer turns Y-up into Z-up; the file is already Z-up, so undo that rotation
fix = bpy.data.objects.new('so101-axes', None); scn.collection.objects.link(fix); fix.parent = root_empty; fix.rotation_euler = (-math.pi / 2, 0, 0)
for o in arm_objs:
    if o.parent is None: o.parent = fix
root_empty.location = (base['x_m'], base['y_m'], base['z_m']); root_empty.rotation_euler = (0, 0, math.radians(base['yaw_deg']))
# joint angles in radians (model frame, from src/scene/so101-real.js solveReal: gripper 2 cm above the star)
POSE = {'shoulder_pan': 0.8655, 'shoulder_lift': -0.0927, 'elbow_flex': 0.5567, 'wrist_flex': 0.8364, 'wrist_roll': 0.0, 'gripper': 0.9}
if os.environ.get('POSE'): POSE.update(json.loads(os.environ['POSE']))
for o in arm_objs:
    if o.name.startswith('rot_') and o.name[4:] in POSE:
        a = POSE[o.name[4:]]                   # glTF rotation about file z = Blender rotation about -Y after import
        o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = (math.cos(a / 2), 0.0, -math.sin(a / 2), 0.0)
for o in arm_objs:
    if o.type == 'MESH':
        for s in o.material_slots:
            s.material = mat('so101-' + o.name, (0.62, 0.62, 0.64) if 'motor' not in o.name and 'sts' not in o.name else (0.09, 0.09, 0.10), rough=0.38, metal=0.15, coat=0.2)

# --- light, world, camera --------------------------------------------------------------------------------------------------
wd = bpy.data.worlds.new('w'); scn.world = wd; wd.use_nodes = True
bg = wd.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (*lin(INK), 1); bg.inputs['Strength'].default_value = 0.6

def area(name, loc, target, size, energy, color, shape='RECTANGLE', sy=None):
    d = bpy.data.lights.new(name, 'AREA'); d.shape = shape; d.size = size; d.size_y = sy or size; d.energy = energy; d.color = lin(color)
    ob = bpy.data.objects.new(name, d); scn.collection.objects.link(ob); ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return ob

area('softbox', (0.1, 0.45, 0.95), (0.28, -0.17, 0.0), 0.8, 90, (1, 0.98, 0.96), sy=0.5)
area('rim-saumon', (0.95, 0.35, 0.35), (0.3, -0.15, 0.05), 0.5, 48, SALMON)
area('fill', (-0.4, -0.7, 0.6), (0.28, -0.17, 0.0), 0.9, 25, (0.8, 0.86, 1.0))

cam_d = bpy.data.cameras.new('cam'); cam_d.lens = float(os.environ.get('LENS', '32')); cam_d.sensor_width = 36
cam_d.dof.use_dof = True; cam_d.dof.aperture_fstop = 5.6
cam = bpy.data.objects.new('cam', cam_d); scn.collection.objects.link(cam); scn.camera = cam
cam.location = tuple(json.loads(os.environ.get('CAM', '[-0.25, -0.82, 0.46]')))
focus = bpy.data.objects.new('focus', None); scn.collection.objects.link(focus); focus.location = tuple(json.loads(os.environ.get('TARGET', '[0.21, -0.10, 0.11]')))
cam_d.dof.focus_object = focus
cam.rotation_euler = (focus.location - cam.location).to_track_quat('-Z', 'Y').to_euler()

scn.render.engine = 'CYCLES'
scn.render.resolution_x, scn.render.resolution_y, scn.render.resolution_percentage = W, H, 100
scn.cycles.samples = SAMPLES; scn.cycles.use_denoising = True
scn.cycles.max_bounces = 6
scn.view_settings.view_transform = 'AgX'; scn.view_settings.look = 'AgX - Medium Low Contrast' if False else 'None'
scn.view_settings.exposure = float(os.environ.get('EXPOSURE', '0.0'))
scn.render.film_transparent = False
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = kind; prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == kind]
            if gpus:
                for d in prefs.devices: d.use = d.type == kind
                scn.cycles.device = 'GPU'; print('device', kind, [d.name for d in gpus]); break
        except Exception as e:
            print('no', kind, e)
except Exception as e:
    print('cycles prefs', e)

scn.render.filepath = OUT
t0 = time.time()
bpy.ops.render.render(write_still=True)
print('RENDER_SECONDS', round(time.time() - t0, 1))
if GLB_OUT:
    bpy.ops.export_scene.gltf(filepath=GLB_OUT, export_format='GLB', export_apply=True)
    print('GLB', GLB_OUT)
