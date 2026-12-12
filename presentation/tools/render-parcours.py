# Images fixes du parcours de l'accueil (ADR-006, point 6), rendues dans Blender sur fond blanc, mêmes réglages que render-walle.py.
# Run:  blender.exe -b --python tools/render-parcours.py -- <out.png> [samples] [width] [height]
# Variables d'environnement: VIEW = eclate | hero | decide | tete | s1 .. s6 (une image du parcours), CAM, TARGET, LENS (JSON, pour essayer un cadre), SHOW (liste d'éléments, voir plus bas).
# Sources (lecture seule): ../calibration/twin/{scene.json, cameras.json, arm_base.json}, tools/assets/tapis-nettoye.png, public/so101.glb, public/pince-v90.glb,
# src/site/gesture-real.json (angles enregistrés le 2026-12-08, recording 20261208-101835).
# MESURÉ / ENREGISTRÉ : le tapis, la zone de prise, la zone d'échange, le bac, les marqueurs, le pied du bras, les caméras (calibration du 23/10), les angles du bras (images 0, 30, 97 et 240 du geste).
# ESTIMÉ : le montage de la pince sur le SO-101, la forme des caméras (boîtes simples), la place des pièces, le trajet du trait saumon (il suit l'ordre réel, pas une mesure).
# Matières : bras blanc mat, moteurs et pince noirs mats. Rien d'ajouté sur le bras.
import re
import bpy, bmesh, json, math, sys, os
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, '..'))
TWIN = os.path.normpath(os.path.join(ROOT, '..', 'calibration', 'twin'))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0] if argv else os.path.join(HERE, '_out', 'parcours.png')
SAMPLES = int(argv[1]) if len(argv) > 1 else 128
W = int(argv[2]) if len(argv) > 2 else 2400
H = int(argv[3]) if len(argv) > 3 else 1350
ENV = os.environ.get
VIEW = ENV('VIEW', 'eclate')
EXPL = VIEW == 'eclate'

spec = json.load(open(os.path.join(TWIN, 'scene.json'), encoding='utf8'))
cams = json.load(open(os.path.join(TWIN, 'cameras.json'), encoding='utf8'))
base = json.load(open(os.path.join(TWIN, 'arm_base.json'), encoding='utf8'))
gesture = json.load(open(os.path.join(ROOT, 'src', 'site', 'gesture-real.json'), encoding='utf8'))

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
SALMON = (1.0, 0.765, 0.639)
def lin(c): return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c)

def mat(name, color, rough=0.6, emit=None, strength=0.0, bump=0.0, bump_scale=900.0, alpha=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*lin(color), 1); b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = 0.25
    if emit:
        b.inputs['Emission Color'].default_value = (*lin(emit), 1); b.inputs['Emission Strength'].default_value = strength
    if alpha is not None: b.inputs['Alpha'].default_value = alpha
    if bump:
        tc = nt.nodes.new('ShaderNodeTexCoord'); noise = nt.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = bump_scale; noise.inputs['Detail'].default_value = 6
        nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = 0.002
        nt.links.new(noise.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m

def box(name, x, y, z0, z1, m, bevel=0.0):
    me = bpy.data.meshes.new(name); ob = bpy.data.objects.new(name, me); scn.collection.objects.link(ob)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
    ob.scale = (x[1] - x[0], y[1] - y[0], z1 - z0); ob.location = ((x[0] + x[1]) / 2, (y[0] + y[1]) / 2, (z0 + z1) / 2)
    ob.data.materials.append(m)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True); bpy.ops.object.transform_apply(scale=True); ob.select_set(False)
    if bevel:
        bv = ob.modifiers.new('bevel', 'BEVEL'); bv.width = bevel; bv.segments = 3
    return ob

def prism(name, pts, h, m, at, yaw=0.0):
    me = bpy.data.meshes.new(name); ob = bpy.data.objects.new(name, me); scn.collection.objects.link(ob)
    bm = bmesh.new(); vs = [bm.verts.new((px, py, 0)) for px, py in pts]
    f = bm.faces.new(vs); r = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, 0, h), verts=[v for v in r['geom'] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    bev = ob.modifiers.new('bevel', 'BEVEL'); bev.width = 0.0005; bev.segments = 2
    ob.location = (at[0], at[1], 0.0); ob.rotation_euler = (0, 0, yaw); ob.data.materials.append(m)
    return ob

def tube(name, pts, radius, m, caps=True):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = radius; cu.bevel_resolution = 4; cu.use_fill_caps = caps
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for p, v in zip(sp.points, pts): p.co = (v[0], v[1], v[2], 1)
    ob = bpy.data.objects.new(name, cu); scn.collection.objects.link(ob); cu.materials.append(m)
    return ob

def catmull(P, n=24):
    out = []
    P = [P[0]] + list(P) + [P[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = (Vector(v) for v in P[i - 1:i + 3])
        for k in range(n):
            t = k / n; t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(Vector(P[-2])); return out

# --- lifts of the exploded view (metres). 0 in the other views: the cell is whole.
L_TABLE, L_BIN, L_ARM = (-0.20, 0.08, 0.21) if EXPL else (0.0, 0.0, 0.0)

# --- table, mat -------------------------------------------------------------------------------------------------------------
TABLE_X0, TABLE_X1, TABLE_Y0, TABLE_Y1 = -0.14, 0.60, -0.46, 0.09
tab_m = mat('table', (0.86, 0.80, 0.70), rough=0.7, bump=0.04)
box('table', (TABLE_X0, TABLE_X1), (TABLE_Y0, TABLE_Y1), L_TABLE - 0.022, L_TABLE - 0.002, tab_m, bevel=0.003)
MX0, MX1, MY0, MY1 = -0.049, 0.577, -0.408, 0.049
mm = bpy.data.materials.new('tapis'); mm.use_nodes = True
nt = mm.node_tree; bsdf = nt.nodes['Principled BSDF']
tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = bpy.data.images.load(os.path.join(HERE, 'assets', 'tapis-nettoye.png')); tex.image.colorspace_settings.name = 'sRGB'
hsv = nt.nodes.new('ShaderNodeHueSaturation'); hsv.inputs['Saturation'].default_value = 2.2; hsv.inputs['Value'].default_value = 0.5
nt.links.new(tex.outputs['Color'], hsv.inputs['Color'])
tint = nt.nodes.new('ShaderNodeMix'); tint.data_type = 'RGBA'; tint.blend_type = 'MULTIPLY'; tint.inputs['Factor'].default_value = 1.0; tint.inputs['B'].default_value = (0.03, 0.42, 0.28, 1)
nt.links.new(hsv.outputs['Color'], tint.inputs['A'])
bwn = nt.nodes.new('ShaderNodeRGBToBW'); nt.links.new(tex.outputs['Color'], bwn.inputs['Color'])
rng = nt.nodes.new('ShaderNodeMapRange'); rng.inputs['From Min'].default_value = 0.55; rng.inputs['From Max'].default_value = 0.78
nt.links.new(bwn.outputs['Val'], rng.inputs['Value'])
keep = nt.nodes.new('ShaderNodeMix'); keep.data_type = 'RGBA'
nt.links.new(rng.outputs['Result'], keep.inputs['Factor']); nt.links.new(tint.outputs['Result'], keep.inputs['A']); nt.links.new(hsv.outputs['Color'], keep.inputs['B'])
nt.links.new(keep.outputs['Result'], bsdf.inputs['Base Color'])
bsdf.inputs['Roughness'].default_value = 0.8; bsdf.inputs['Specular IOR Level'].default_value = 0.2
me = bpy.data.meshes.new('tapis'); mat_ob = bpy.data.objects.new('tapis', me); scn.collection.objects.link(mat_ob)
bm = bmesh.new()
vs = [bm.verts.new(p) for p in ((MX0, MY0, 0.0), (MX1, MY0, 0.0), (MX1, MY1, 0.0), (MX0, MY1, 0.0))]
bm.faces.new(vs); uv = bm.loops.layers.uv.new('UVMap')
for face in bm.faces:
    for loop, uvc in zip(face.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): loop[uv].uv = uvc
bm.to_mesh(me); bm.free(); me.materials.append(mm)
sol = mat_ob.modifiers.new('epaisseur', 'SOLIDIFY'); sol.thickness = 0.003; sol.offset = -1
mat_ob.location.z = 0.0004
sides = mat('tapis-tranche', (0.03, 0.05, 0.04), rough=0.8); me.materials.append(sides)

# --- bin (card tray), after render-cell.py --------------------------------------------------------------------------------------
before_bin = set(bpy.data.objects)
card = mat('carton', (0.80, 0.80, 0.78), rough=0.9, bump=0.18, bump_scale=900)
bx = spec['box']; w = bx['wall'] * 1.4; X0, X1 = bx['x']; Y0, Y1 = bx['y']; BH = min(bx['height'], 0.045); LEAN = math.radians(14)
floor = box('boite-fond', (X0, X1), (Y0, Y1), 0, w, card, bevel=0.0006)
cu = bpy.data.meshes.new('trou'); hole = bpy.data.objects.new('trou', cu); scn.collection.objects.link(hole)
bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=0.0115, radius2=0.0115, depth=0.05); bm.to_mesh(cu); bm.free()
hole.location = (X0 + 0.46 * (X1 - X0), (Y0 + Y1) / 2, 0.0)
bo = floor.modifiers.new('trou', 'BOOLEAN'); bo.operation = 'DIFFERENCE'; bo.object = hole
bpy.context.view_layer.objects.active = floor; floor.select_set(True)
bpy.ops.object.modifier_apply(modifier='bevel'); bpy.ops.object.modifier_apply(modifier='trou'); floor.select_set(False)
bpy.data.objects.remove(hole)
def wall(name, length, along, hinge, lean_axis, lean):
    me = bpy.data.meshes.new(name); ob = bpy.data.objects.new(name, me); scn.collection.objects.link(ob)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
    ob.scale = (length, w, BH) if along == 'x' else (w, length, BH)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True); bpy.ops.object.transform_apply(scale=True); ob.select_set(False)
    for v in me.vertices: v.co.z += BH / 2
    ob.location = (hinge[0], hinge[1], 0.0); ob.rotation_euler = (lean, 0, 0) if lean_axis == 'x' else (0, lean, 0)
    ob.data.materials.append(card); bv = ob.modifiers.new('bevel', 'BEVEL'); bv.width = 0.0006; bv.segments = 3
wall('boite-av', X1 - X0 + 0.004, 'x', ((X0 + X1) / 2, Y0 + w / 2), 'x', LEAN); wall('boite-ar', X1 - X0 + 0.004, 'x', ((X0 + X1) / 2, Y1 - w / 2), 'x', -LEAN)
wall('boite-g', Y1 - Y0, 'y', (X0 + w / 2, (Y0 + Y1) / 2), 'y', -LEAN); wall('boite-d', Y1 - Y0, 'y', (X1 - w / 2, (Y0 + Y1) / 2), 'y', LEAN)
for o in set(bpy.data.objects) - before_bin: o.location.z += L_BIN
BIN_C = Vector(((X0 + X1) / 2, (Y0 + Y1) / 2, L_BIN + 0.02))

# --- pieces ---------------------------------------------------------------------------------------------------------------------
def piece_pts(shape):
    p = spec['piece_shapes'][shape]
    if shape == 'circle': return [(p['diameter'] / 2 * math.cos(a * math.tau / 48), p['diameter'] / 2 * math.sin(a * math.tau / 48)) for a in range(48)]
    if shape == 'hexagon': return [(p['circumradius'] * math.cos(a * math.pi / 3), p['circumradius'] * math.sin(a * math.pi / 3)) for a in range(6)]
    if shape == 'triangle':
        r = p['side'] / math.sqrt(3); return [(r * math.cos(math.pi / 2 + k * math.tau / 3), r * math.sin(math.pi / 2 + k * math.tau / 3)) for k in range(3)]
    return [((p['outer_radius'] if k % 2 == 0 else p['outer_radius'] * p['inner_ratio']) * math.cos(math.pi / 2 + k * math.pi / 5),
             (p['outer_radius'] if k % 2 == 0 else p['outer_radius'] * p['inner_ratio']) * math.sin(math.pi / 2 + k * math.pi / 5)) for k in range(10)]
PLASTIC = {'star': (0.28, 0.80, 0.46), 'hexagon': (0.80, 0.66, 0.14), 'triangle': (0.58, 0.11, 0.10), 'circle': (0.82, 0.36, 0.08)}
hpiece = spec['piece_height']
layout = [('star', 0.1372, -0.1466, 0.4), ('triangle', 0.065, -0.215, 1.9), ('circle', 0.065, -0.115, 0.0), ('hexagon', 0.160, -0.115, 0.2)]
BIG = 1.0                                                           # decide view: the hexagon is out of tolerance (a little too big)
if VIEW == 'decide':
    layout = [('star', 0.070, -0.212, 0.4), ('triangle', 0.172, -0.108, 1.9), ('circle', 0.082, -0.128, 0.0), ('hexagon', 0.150, -0.198, 0.2)]; BIG = 1.35
SHOW = (ENV('SHOW') or {'eclate': 'pieces', 's1': '', 's2': 'pieces,boxes', 's3': 'pieces,ring', 's4': 'pieces,held', 's5': 'pieces,placed,measure', 's6': 'pieces,placed,romo', 'tete': '', 'decide': 'pieces', 'hero': 'pieces'}[VIEW]).split(',')
PIECES = {}
for shape, x, y, yaw in layout:
    if 'pieces' not in SHOW and shape != 'star': continue
    if 'pieces' not in SHOW: continue
    PIECES[shape] = prism(shape, [(px * (BIG if shape == 'hexagon' else 1.0), py * (BIG if shape == 'hexagon' else 1.0)) for px, py in piece_pts(shape)], hpiece, mat(shape, PLASTIC[shape], rough=0.5, bump=0.25, bump_scale=1200), (x, y), yaw)

# --- Wall-E (SO-101 + V90 gripper) ----------------------------------------------------------------------------------------------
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

# Pose = image du geste enregistré (gesture-real.json, angles déjà corrigés des décalages d'arm_base.json). Image 0: le bras attend, 30: il part, 97: la prise, 240: la dépose.
FRAME = {'eclate': 97, 's1': 0, 's2': 0, 's3': 30, 's4': 105, 's5': 215, 's6': 240, 'tete': 97, 'decide': 240, 'hero': 30}[VIEW]       # 105: the jaw has closed on the star; 215: the jaw opens, the star is put down; 240: the arm backs away
if ENV('FRAME'): FRAME = int(ENV('FRAME'))
fr = gesture['frames'][FRAME]
POSE = dict(zip(gesture['joints'], fr[:5])); JAW = fr[5]
so_root, so = import_glb('so101.glb')
so_root.location = (base['x_m'], base['y_m'], base['z_m'] + L_ARM); so_root.rotation_euler = (0, 0, math.radians(base['yaw_deg']))
J = {o.name[4:]: o for o in so if o.name.startswith('rot_')}
for j, a in POSE.items(): rotq(J[j], (0, 0, 1), a)
white = mat('plastique-blanc', (0.74, 0.74, 0.72), rough=0.7, bump=0.15)
dark = mat('moteur', (0.03, 0.03, 0.035), rough=0.6)
for o in so:
    if o.type == 'MESH':
        for s in o.material_slots: s.material = dark if 'sts3215' in (s.material.name if s.material else '') else white
for o in so:
    if o.type == 'MESH' and ('moving_jaw' in o.name or o.name == 'gripper_link_v1'): o.hide_render = True; o.hide_viewport = True
gp_root, gp = import_glb('pince-v90.glb')
for o in gp:
    if o.parent is not None and o.parent.name.endswith('-axes'): o.parent = None
bpy.data.objects.remove(gp_root)
link = next(o for o in so if o.name == 'link_gripper_link')
black = mat('pince-noire', (0.02, 0.02, 0.022), rough=0.6); steel = mat('vis', (0.12, 0.12, 0.13), rough=0.6)
E_F = Vector((0.1796, 0.0, 0.0040)); T_TOOL = Vector((-0.0079, 0.0, -0.088)); Cm = Matrix.Rotation(math.pi / 2, 4, 'X')
MOUNT_FIT = Vector((0.0014, -0.0048, -0.0077))
Mf = Matrix.Translation(MOUNT_FIT) @ Matrix.Translation(T_TOOL) @ Matrix.Rotation(math.radians(36.5), 4, 'Y') @ Matrix.Translation(-E_F)
JAW_PIVOT = Vector((0.158, 0.0, 0.078)); JAW_CAD = 0.11
Rjaw = Matrix.Translation(JAW_PIVOT) @ Matrix.Rotation(-(JAW - JAW_CAD), 4, 'Y') @ Matrix.Translation(-JAW_PIVOT)
for o in gp:
    if o.type == 'MESH':
        o.parent = link; o.matrix_parent_inverse = Matrix.Identity(4)
        o.matrix_basis = Cm @ (Mf @ Rjaw if 'mobile' in o.name else Mf) @ Cm.inverted()
        for s in o.material_slots: s.material = steel if o.name.startswith('vis') else black
bpy.context.view_layer.update()
TIP = link.matrix_world @ (Cm @ T_TOOL)
for o in gp:
    if o.type == 'MESH':
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]; print('GP', o.name, [round(sum(b[i] for b in bb) / 8, 4) for i in range(3)], 'min', [round(min(b[i] for b in bb), 4) for i in range(3)], 'max', [round(max(b[i] for b in bb), 4) for i in range(3)])
print('TIP', [round(v, 4) for v in TIP], 'FRAME', FRAME, 'JAW', round(JAW, 3))

if ENV('TIPSCAN'):                                                   # prints the tool point for each recorded frame (to choose the frames of the pictures), then stops
    for i in range(0, len(gesture['frames']), 5):
        for j, a in zip(gesture['joints'][:5], gesture['frames'][i][:5]): rotq(J[j], (0, 0, 1), a)
        bpy.context.view_layer.update(); t = link.matrix_world @ (Cm @ T_TOOL); print('SCAN', i, round(t.x, 3), round(t.y, 3), round(t.z - L_ARM, 3), round(gesture['frames'][i][5], 2))
    raise SystemExit
# the piece held / put down: the star follows the tool point of the recorded pose
star = PIECES.get('star')
if star and ('held' in SHOW or 'placed' in SHOW):
    BEAKS = [Vector(sum(((o.matrix_world @ Vector(c)) for c in o.bound_box), Vector()) / 8) for o in gp if o.type == 'MESH' and o.name in ('embout_fixe', 'embout_mobile')]
    MID = sum(BEAKS, Vector()) / len(BEAKS)                                      # the star sits between the two beaks, not on the fixed one
    star.location = (MID.x, MID.y, max(0.0, TIP.z - 0.012) - L_ARM) if 'held' in SHOW else (MID.x, MID.y, 0.0)
    if VIEW == 's6': star.location = (0.4827, -0.1054, 0.0)                  # the star stays where the beaks put it down (MID of s5)             # where the tool point is at frame 215 of the recording (the star is put down)

# --- cameras of the cell (calibration of 23/10: the real positions), simple matte boxes ------------------------------------------
cam_m = mat('camera', (0.03, 0.03, 0.035), rough=0.55); lens_m = mat('objectif', (0.015, 0.015, 0.018), rough=0.3)
CAMPOS = {}; VIEWDIR = {}
def rodrigues(r):
    v = Vector(r); ang = v.length
    return Matrix.Rotation(ang, 3, v.normalized()) if ang > 1e-9 else Matrix.Identity(3)
for name, c in cams['cameras'].items():
    R = rodrigues(c['rvec']); t = Vector(c['tvec']); C = -(R.transposed() @ t)
    CAMPOS[name] = C; VIEWDIR[name] = (R.transposed() @ Vector((0, 0, 1))).normalized()
    print('CAMERA', name, [round(v, 3) for v in C])
    if VIEW not in ('eclate', 's1'): continue
    Rwc = R.transposed() @ Matrix.Diagonal((1, -1, -1))              # OpenCV camera axes -> Blender camera axes (looks along -Z)
    holder = bpy.data.objects.new('cam-' + name, None); scn.collection.objects.link(holder)
    zc = C.z * (0.62 if EXPL else 1.0)                                # exploded view: heights of the cameras compressed (layout, not a measure)
    holder.location = (C.x, C.y, zc); holder.rotation_euler = Rwc.to_euler()
    body = box('cam-corps-' + name, (-0.032, 0.032), (-0.0125, 0.0125), -0.0125, 0.0125, cam_m, bevel=0.002); body.parent = holder
    bpy.ops.mesh.primitive_cylinder_add(radius=0.0085, depth=0.012, location=(0, 0, -0.016)); lens = bpy.context.object; lens.parent = holder
    lens.data.materials.append(lens_m); lens.name = 'cam-objectif-' + name
    CAMPOS[name] = Vector((C.x, C.y, zc))

# --- the salmon route of the piece (order of the real path): pick zone, top camera, Wall-E, exchange zone, then Romo (off the picture) ------
route_m = bpy.data.materials.new('route'); route_m.use_nodes = True       # pure emission: the line shows exactly the salmon of the site (#ffc3a3)
_nt = route_m.node_tree; _nt.nodes.clear(); _e = _nt.nodes.new('ShaderNodeEmission'); _e.inputs['Color'].default_value = (*lin(SALMON), 1); _e.inputs['Strength'].default_value = 1.0
_o = _nt.nodes.new('ShaderNodeOutputMaterial'); _nt.links.new(_e.outputs['Emission'], _o.inputs['Surface'])
PICK = Vector((0.1125, -0.1635, 0.0)); EXCH = Vector((0.4875, -0.1385, 0.0))
# thin guides from the lifted parts to where they stand
guide_m = mat('guide', (0.45, 0.45, 0.45), rough=0.8)
def guide(a, b):
    a, b = Vector(a), Vector(b); n = max(2, int((b - a).length / 0.012))
    for i in range(0, n, 2): tube('guide', [a + (b - a) * (i / n), a + (b - a) * ((i + 1) / n)], 0.0006, guide_m, caps=True)
if EXPL or VIEW == 's1':
    # each camera: a dotted line down to its foot on the floor, and a dotted line along its optical axis to the point of the mat it looks at (the link with the cell)
    guide((CAMPOS['dessus'].x, CAMPOS['dessus'].y, 0.0), (CAMPOS['dessus'].x, CAMPOS['dessus'].y, CAMPOS['dessus'].z))
    for nm_, cc in CAMPOS.items():
        if nm_ == 'dessus': continue
        guide((cc.x, cc.y, L_TABLE - 0.022), (cc.x, cc.y, cc.z))
        bpy.ops.mesh.primitive_cylinder_add(radius=0.014, depth=0.002, location=(cc.x, cc.y, L_TABLE - 0.022)); bpy.context.object.data.materials.append(guide_m); bpy.context.object.name = 'guide-pied'
        v_ = VIEWDIR[nm_]; hit = Vector((cc.x, cc.y, cc.z)) + v_ * (cc.z / -v_.z)
        guide((cc.x, cc.y, cc.z), (hit.x, hit.y, 0.0))
if EXPL:
    cam_top = CAMPOS['dessus']; tip_up = Vector((TIP.x, TIP.y, TIP.z))
    pts = [PICK + Vector((0, 0, 0.006)), Vector((0.085, -0.17, 0.14)), Vector((0.115, -0.18, cam_top.z - 0.12)), cam_top + Vector((0.0, 0.0, -0.04)), Vector((0.215, -0.17, cam_top.z - 0.14)),
           Vector((0.19, -0.14, tip_up.z + 0.09)), tip_up,
           Vector((EXCH.x - 0.12, EXCH.y + 0.10, tip_up.z + 0.04)), Vector((EXCH.x, EXCH.y, tip_up.z)), EXCH + Vector((0, 0, 0.006)), EXCH + Vector((0.12, -0.01, 0.006)), EXCH + Vector((0.20, -0.02, 0.006))]
    line = catmull(pts, 20)
    tube('trajet', line, 0.0032, route_m)
    for st in (PICK + Vector((0, 0, 0.006)), cam_top + Vector((0, 0, -0.04)), tip_up, EXCH + Vector((0, 0, 0.006))):       # the stations (postes) along the route
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0085, location=st); bpy.context.object.data.materials.append(route_m); bpy.context.object.name = 'trajet-poste'
    d = (line[-1] - line[-5]).normalized()
    bpy.ops.mesh.primitive_cone_add(radius1=0.011, radius2=0.0, depth=0.03, location=line[-1] + d * 0.012)
    cone = bpy.context.object; cone.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); cone.data.materials.append(route_m); cone.name = 'trajet-pointe'
    # dashed branch to the bin of the rejected pieces, after the measure
    br = catmull([EXCH + Vector((0, 0, 0.006)), Vector((0.40, -0.25, 0.05)), Vector((BIN_C.x + 0.02, BIN_C.y + 0.03, BIN_C.z + 0.09)), BIN_C + Vector((0, 0, 0.04))], 30)
    for i in range(0, len(br) - 3, 4): tube('rejet-%d' % i, br[i:i + 3], 0.0018, route_m)
    for cx, cy in ((X0, Y0), (X1, Y0), (X0, Y1), (X1, Y1)): guide((cx, cy, 0.0), (cx, cy, L_BIN))
    guide((base['x_m'], base['y_m'], 0.0), (base['x_m'], base['y_m'], L_ARM))
    for cx, cy in ((TABLE_X0, TABLE_Y0), (TABLE_X1, TABLE_Y0), (TABLE_X0, TABLE_Y1), (TABLE_X1, TABLE_Y1)): guide((cx, cy, L_TABLE), (cx, cy, -0.003))

if 'ring' in SHOW:
    bpy.ops.mesh.primitive_torus_add(major_radius=0.0285, minor_radius=0.0009, major_segments=64, minor_segments=8, location=(layout[0][1], layout[0][2], 0.0014))
    ring = bpy.context.object; ring.name = 'contour-saumon'; ring.data.materials.append(route_m)


def flat_frame(cx, cy, half, th=0.0012, z=0.0016):                 # a thin salmon square outline lying on the mat (detection box)
    for (x0, x1, y0, y1) in ((cx - half, cx + half, cy + half - th, cy + half), (cx - half, cx + half, cy - half, cy - half + th), (cx - half, cx - half + th, cy - half, cy + half), (cx + half - th, cx + half, cy - half, cy + half)):
        box('cadre', (x0, x1), (y0, y1), z, z + 0.0008, route_m)
if 'boxes' in SHOW:
    for shape, x, y, yaw in layout: flat_frame(x, y, 0.0215)
if 'measure' in SHOW and star:                                     # a thin salmon gauge beside the piece: two ticks and a line, the size that is measured
    sx, sy = star.location.x, star.location.y; hw = 0.0165
    box('mesure', (sx - hw, sx + hw), (sy - 0.0285 - 0.0006, sy - 0.0285 + 0.0006), 0.0016, 0.0024, route_m)
    for d in (-hw, hw): box('mesure-t', (sx + d - 0.0006, sx + d + 0.0006), (sy - 0.0285 - 0.006, sy - 0.0285 + 0.006), 0.0016, 0.0024, route_m)
if 'romo' in SHOW:                                                  # ESTIMÉ : place et pose de Romo (photos), voir render-cell.py
    ROMO_AT = (0.7613, -0.0589)
    rm_root, rm = import_glb('romo.glb'); rm_root.location = (ROMO_AT[0], ROMO_AT[1], 0.0); rm_root.rotation_euler = (0, 0, math.radians(180))
    RJ = {o.name: o for o in rm if o.name.startswith('rot_joint_')}
    RP = {'joint_1': 0.229, 'joint_2': 0.87, 'joint_3': 1.691, 'joint_4': 0.0, 'joint_5': 0.7035, 'joint_6': 0.0}
    axes = {'joint_1': (0, 0, 1), 'joint_2': (0, 1, 0), 'joint_3': (0, 1, 0), 'joint_4': (0, 0, 1), 'joint_5': (0, 1, 0), 'joint_6': (0, 0, 1)}
    for j, a in RP.items(): rotq(RJ['rot_' + j], axes[j], a)
    yellow = mat('romo-jaune', (0.95, 0.72, 0.0), rough=0.5); grey = mat('romo-gris', (0.55, 0.56, 0.58), rough=0.45)
    for o in rm:
        if o.type == 'MESH':
            for sl in o.material_slots:
                sl.material = grey if any(k in (sl.material.name if sl.material else o.name) for k in ('link_4', 'link_5', 'link_6')) or any(k in o.name for k in ('link_4', 'link_5', 'link_6')) else yellow
    _before = set(bpy.data.objects)                                    # the cart file was exported from Blender (already Z up): plain import, no axis fix
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, 'public', 'romo-chariot.glb'))
    ct = [o for o in bpy.data.objects if o not in _before]
    DROP = ('arret', 'bac', 'colonne', 'ecran', 'p-', 'plaque-puzzle', 'poignee', 'support', 'equerre')   # the other objects of Romo's cell (lamp column, screen, pieces, bin): not shown, only the cart
    for o in list(ct):
        if o.type == 'MESH' and any(k in o.name.replace('chariot-', '', 1)[:14] for k in DROP):
            o.hide_render = True; o.hide_viewport = True
        elif o.parent is None:
            o.location = (o.location.x + ROMO_AT[0], o.location.y + ROMO_AT[1], o.location.z)       # the cart file is relative to the foot of Romo (as hero3d.js places it)
    print('CART', [(o.name, [round(v, 3) for v in o.location]) for o in ct if o.parent is None][:3])

# --- the head alone, taken apart (VIEW=tete, EX = 0..1): the seven parts of the old film, on white; every part leaves along the tool axis and across the arm plane ---
if VIEW == 'tete':
    GROUPS = {'wrist_link_v0': (-0.075, 0.085, ['wrist_link_v0']), 'wrist_link_v1': (-0.085, -0.02, ['wrist_link_v1']), 'gripper_link_v0': (-0.02, -0.085, ['gripper_link_v0']),
              'support_fixe': (0.075, 0.075, ['support_fixe']), 'embout_fixe': (0.12, 0.07, ['embout_fixe', 'vis_embout_fixe']),
              'support_mobile': (0.075, -0.075, ['support_mobile', 'vis_support_mobile']), 'embout_mobile': (0.12, -0.07, ['embout_mobile', 'vis_embout_mobile'])}
    head_obj = {o.name: o for o in so if o.name in ('wrist_link_v0', 'wrist_link_v1', 'gripper_link_v0')}; head_obj.update({o.name: o for o in gp if o.type == 'MESH'})
    bpy.context.view_layer.update()
    EX = float(ENV('EX', '0'))
    wr_ = J['wrist_roll'].matrix_world.translation.copy(); ax_ = (TIP - wr_).normalized()
    def ctr_(nms):
        pts = [head_obj[n].matrix_world @ Vector(c) for n in nms for c in head_obj[n].bound_box]; return sum(pts, Vector()) / len(pts)
    RANK = {'wrist_link_v1': 0, 'wrist_link_v0': 1, 'gripper_link_v0': 2, 'support_fixe': 3, 'support_mobile': 3, 'embout_fixe': 4, 'embout_mobile': 4}
    C0 = {g: ctr_(v[2]) for g, v in GROUPS.items()}; cm_ = sum(C0.values(), Vector()) / len(C0); K_ = float(ENV('KX', '1.6'))
    print('ORDER', sorted(((round((c - cm_).dot(ax_), 3), g) for g, c in C0.items())))
    head_obj['gripper_link_v0'].data.materials[0] = head_obj['wrist_link_v0'].data.materials[0]   # ADR-006: the motors are matte black
    for g, (ga, gs, names) in GROUPS.items():
        T_ = Matrix.Translation(ax_ * ((RANK[g] - 2) * K_ * 0.045 - (C0[g] - cm_).dot(ax_)) * EX)
        for nm_ in names:
            head_obj[nm_].matrix_world = T_ @ head_obj[nm_].matrix_world
            print('MAT', nm_, [m.name for m in head_obj[nm_].data.materials])
    for o in bpy.data.objects:
        if o.type in ('MESH', 'CURVE') and o not in head_obj.values(): o.hide_render = True; o.hide_viewport = True
    bpy.context.view_layer.update()

# --- light, world, camera: the settings of render-walle.py ----------------------------------------------------------------------
bpy.context.view_layer.update()
mn = Vector((1e9,) * 3); mx = Vector((-1e9,) * 3)
for o in bpy.data.objects:
    if o.type == 'MESH' and not o.hide_render and not o.name.startswith(('trajet', 'rejet', 'guide')):
        for c in o.bound_box:
            wv = o.matrix_world @ Vector(c); mn = Vector(map(min, mn, wv)); mx = Vector(map(max, mx, wv))
ctr = (mn + mx) / 2; size = max((mx - mn).x, (mx - mn).y, (mx - mn).z)
print('BBOX', [round(v, 3) for v in mn], [round(v, 3) for v in mx])
ground = mn.z - (0.0005 if VIEW != 'tete' else 0.09)
bpy.ops.mesh.primitive_plane_add(size=6, location=(ctr.x, ctr.y, ground)); fl = bpy.context.active_object; fl.is_shadow_catcher = True; fl.hide_render = (VIEW == "tete")
bg = bpy.data.worlds.new('w'); scn.world = bg; bg.use_nodes = True
nt = bg.node_tree; n = nt.nodes['Background']; n.inputs['Color'].default_value = (1, 1, 1, 1); n.inputs['Strength'].default_value = float(ENV('AMB', '0.08'))
bwb = nt.nodes.new('ShaderNodeBackground'); bwb.inputs['Color'].default_value = (1, 1, 1, 1); bwb.inputs['Strength'].default_value = 1.0
lp = nt.nodes.new('ShaderNodeLightPath'); mxs = nt.nodes.new('ShaderNodeMixShader'); out = nt.nodes['World Output']
nt.links.new(lp.outputs['Is Camera Ray'], mxs.inputs['Fac']); nt.links.new(n.outputs['Background'], mxs.inputs[1]); nt.links.new(bwb.outputs['Background'], mxs.inputs[2]); nt.links.new(mxs.outputs['Shader'], out.inputs['Surface'])
def aim(ob, target): ob.rotation_euler = (target - ob.location).to_track_quat('-Z', 'Y').to_euler()
def area(name, loc, size_, energy, target=None):
    d = bpy.data.lights.new(name, 'AREA'); d.energy = energy; d.size = size_
    o = bpy.data.objects.new(name, d); scn.collection.objects.link(o); o.location = loc; aim(o, target or ctr)
# the lamps are placed around the ARM, at the distances of render-walle.py (same light on the white plastic in every picture), not around the whole cell
amn = Vector((1e9,) * 3); amx = Vector((-1e9,) * 3)
for o in [so_root] + list(so_root.children_recursive):
    if o.type == 'MESH' and not o.hide_render:
        for c in o.bound_box:
            wv = o.matrix_world @ Vector(c); amn = Vector(map(min, amn, wv)); amx = Vector(map(max, amx, wv))
actr = (amn + amx) / 2
print('ARM bbox', [round(v, 3) for v in amn], [round(v, 3) for v in amx])
area('douce', actr + Vector((-0.25, -0.5, 0.7)), 0.6, 14, actr)
area('rasante', actr + Vector((0.75, 0.05, 0.12)), 0.2, 16 * float(ENV('RASK', '1')), actr)   # RASK: lowers the raking lamp where it would burn the yellow table of Romo (s6)
area('remplissage', actr + Vector((-0.5, 0.6, 0.35)), 1.2, 3, actr)

cam_d = bpy.data.cameras.new('c'); cam_d.lens = float(ENV('LENS', {'s6': '40', 'decide': '34'}.get(VIEW, '54'))); cam_d.clip_end = 20
cam = bpy.data.objects.new('c', cam_d); scn.collection.objects.link(cam); scn.camera = cam
CAMS = {'eclate': ([1.05, -1.75, 1.85], [0.29, -0.10, 0.22]),
        's1': ([1.05, -1.30, 0.80], [0.27, -0.12, 0.22]), 's2': ([0.50, -0.80, 0.55], [0.13, -0.15, 0.03]), 's3': ([0.62, -0.78, 0.50], [0.17, -0.10, 0.08]),
        's4': ([0.20, -0.62, 0.30], [0.154, -0.134, 0.0]), 's5': ([0.80, -0.75, 0.45], [0.46, -0.10, 0.06]), 's6': ([0.28, -1.55, 0.85], [0.55, -0.06, 0.14]), 'decide': ([0.28, -0.72, 1.0], [0.27, -0.14, 0.0]), 'hero': ([0.98, -1.12, 0.62], [0.27, -0.16, 0.09]), 'tete': ([TIP.x + 0.0, TIP.y - 1.0, TIP.z + 0.12], [TIP.x, TIP.y, TIP.z + 0.02])}
cp, tg = CAMS[VIEW]
if ENV('CAM'): cp = json.loads(ENV('CAM'))
if ENV('TARGET'): tg = json.loads(ENV('TARGET'))
cam.location = Vector(cp); cam.rotation_euler = (Vector(tg) - cam.location).to_track_quat('-Z', 'Y').to_euler()

scn.render.engine = 'CYCLES'; scn.cycles.samples = SAMPLES; scn.cycles.use_denoising = True; scn.cycles.denoiser = 'OPENIMAGEDENOISE'
scn.render.resolution_x, scn.render.resolution_y = W, H
scn.render.film_transparent = ENV('BG') == 'transparent'; scn.view_settings.view_transform = 'Standard'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA'):
        prefs.compute_device_type = kind; prefs.get_devices()
        if [d for d in prefs.devices if d.type == kind]:
            for d in prefs.devices: d.use = d.type == kind
            scn.cycles.device = 'GPU'; break
except Exception as e:
    print('gpu', e)
if VIEW == 'decide':                                                 # anchors of the SVG marks (fractions of the picture): pieces, bin, exchange zone, ring of the nearest distance
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    def px_(v):
        q = world_to_camera_view(scn, cam, Vector(v)); return [round(q.x, 4), round(1 - q.y, 4)]
    B0 = Vector((base['x_m'], base['y_m'], 0.0)); anc = {k: px_((x, y, 0.007)) for k, x, y, _ in layout}
    dn = min((Vector((x, y, 0)) - B0).length for k, x, y, _ in layout if k != 'star')
    anc['bin'] = px_((BIN_C.x, BIN_C.y, 0.03)); anc['exch'] = px_((EXCH.x, EXCH.y, 0.004)); anc['base'] = px_((B0.x, B0.y, 0.0)); anc['dn'] = round(dn, 4)
    anc['ring'] = [px_((B0.x + dn * math.cos(a * math.tau / 72), B0.y + dn * math.sin(a * math.tau / 72), 0.0015)) for a in range(73)]
    json.dump(anc, open(OUT + '.json', 'w'))
if VIEW == 'tete':
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    anc = {}
    for g, v in GROUPS.items():
        c_ = ctr_(v[2]); q = world_to_camera_view(scn, cam, c_); anc[g] = [round(q.x, 4), round(1 - q.y, 4)]
    json.dump(anc, open(OUT + '.json', 'w'))
scn.render.filepath = OUT; bpy.ops.render.render(write_still=True)
print('DONE', OUT)
