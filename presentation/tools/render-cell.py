# Rendu Blender de la cellule (Gate 2, version 2), une image fixe, à partir du jumeau.
# Run:  blender.exe -b --python tools/render-cell.py -- <out.png> [samples] [width] [height] [export.glb]
# Environment variables (optional): CAM, TARGET, LENS, POSE, ROMO_AT, ROMO_POSE as JSON; SEQ=<n> renders an n-frame camera orbit (draft sequence).
# Sources, read only: ../calibration/twin/{scene.json, cameras.json, arm_base.json}, tools/assets/tapis-nettoye.png
# (tools/clean-mat.py), public/so101.glb, public/pince-v90.glb, public/romo.glb. Units: metres, Z up.
# ESTIMATED, not measured: Romo's base position and pose, the gripper mounting on the SO-101, piece positions, wire routes.
import bpy, bmesh, json, math, sys, os, time
from mathutils import Vector, Euler, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
TWIN = os.path.normpath(os.path.join(ROOT, '..', 'calibration', 'twin'))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0] if argv else os.path.join(ROOT, 'tools', 'cellule-rendu.png')
SAMPLES = int(argv[1]) if len(argv) > 1 else 96
W = int(argv[2]) if len(argv) > 2 else 2560
H = int(argv[3]) if len(argv) > 3 else 1080
GLB_OUT = argv[4] if len(argv) > 4 else None
ENV = os.environ.get

INK = (0.031, 0.035, 0.039)
SALMON = (1.0, 0.765, 0.639)

spec = json.load(open(os.path.join(TWIN, 'scene.json'), encoding='utf8'))
cams = json.load(open(os.path.join(TWIN, 'cameras.json'), encoding='utf8'))
base = json.load(open(os.path.join(TWIN, 'arm_base.json'), encoding='utf8'))

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene

def lin(c):
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c)

def mat(name, color, rough=0.6, metal=0.0, emit=None, strength=0.0, coat=0.0, bump=0.0, bump_scale=300.0, layers=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*lin(color), 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if coat: b.inputs['Coat Weight'].default_value = coat
    if emit:
        b.inputs['Emission Color'].default_value = (*lin(emit), 1); b.inputs['Emission Strength'].default_value = strength
    if bump:                                   # matte 3D-printed relief: fine grain plus faint layer lines
        tc = nt.nodes.new('ShaderNodeTexCoord'); noise = nt.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = bump_scale; noise.inputs['Detail'].default_value = 6
        nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
        out = noise.outputs['Fac']
        if layers:
            wave = nt.nodes.new('ShaderNodeTexWave'); wave.wave_type = 'BANDS'; wave.bands_direction = 'Z'
            wave.inputs['Scale'].default_value = bump_scale * 0.5; wave.inputs['Distortion'].default_value = 0.4
            nt.links.new(tc.outputs['Object'], wave.inputs['Vector'])
            mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'FLOAT'; mix.inputs['Factor'].default_value = layers
            nt.links.new(noise.outputs['Fac'], mix.inputs['A']); nt.links.new(wave.outputs['Fac'], mix.inputs['B'])
            out = mix.outputs['Result']
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = 0.002
        nt.links.new(out, bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m

def desat(c, k):
    g = sum(c) / 3
    return tuple(g + (v - g) * k for v in c)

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

# --- table (a real edge that fades into the dark) and the mat ----------------------------------------------------------------
t = spec['table']
TABLE_TOP_RGB = (0.40, 0.365, 0.29)             # cream top, darkened (same colour as the 3D scene, src/site/hero3d.js: 0x665d4a)
TABLE_LEG_RGB = (0.05, 0.11, 0.28)             # blue legs (0x0d1c47)
TABLE_X0, TABLE_Y0, TABLE_Y1 = -0.14, -0.46, 0.09          # the real table is only a little larger than the mat: ~10 cm left, ~5 cm front, ~3 cm right, the clamp at the back (said by Arnaud)
TABLE_X1 = 0.60                                    # the table ends here: Romo's cart stands next to it (photos), 50 cm from the SO-101 base
box('table', (TABLE_X0, TABLE_X1), (TABLE_Y0, TABLE_Y1), -0.04, t['top_z'], mat('table', TABLE_TOP_RGB, rough=0.5, bump=0.05, bump_scale=900), bevel=0.003)
box('sol', (-8, 8), (-8, 8), -1.1, -0.62, mat('sol', (0.006, 0.006, 0.007), rough=1.0))
# table legs: four 40 mm aluminium profiles with levelling feet (the table was floating)
_leg = mat('table-pied', TABLE_LEG_RGB, rough=0.55)
_foot = mat('table-patin', (0.05, 0.05, 0.055), rough=0.6)
for _lx in (TABLE_X0 + 0.03, TABLE_X1 - 0.07):
    for _ly in (TABLE_Y0 + 0.03, TABLE_Y1 - 0.07):
        box('table-pied', (_lx, _lx + 0.04), (_ly, _ly + 0.04), -0.60, -0.04, _leg, bevel=0.0015)
        box('table-patin', (_lx - 0.012, _lx + 0.052), (_ly - 0.012, _ly + 0.052), -0.62, -0.60, _foot, bevel=0.002)

MX0, MX1, MY0, MY1 = -0.049, 0.577, -0.408, 0.049          # printed mat = crop of mat_top_view.png (1 px = 1 mm)
mm = bpy.data.materials.new('tapis'); mm.use_nodes = True
nt = mm.node_tree; bsdf = nt.nodes['Principled BSDF']
tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = bpy.data.images.load(os.path.join(HERE, 'assets', 'tapis-nettoye.png'))
tex.image.colorspace_settings.name = 'sRGB'
hsv = nt.nodes.new('ShaderNodeHueSaturation'); hsv.inputs['Saturation'].default_value = 2.2; hsv.inputs['Value'].default_value = 0.26
hsv.inputs['Value'].default_value = 0.5
nt.links.new(tex.outputs['Color'], hsv.inputs['Color'])
# dark cutting-mat green: tint the dark pixels only, the white lines and markers keep their colour
tint = nt.nodes.new('ShaderNodeMix'); tint.data_type = 'RGBA'; tint.blend_type = 'MULTIPLY'; tint.inputs['Factor'].default_value = 1.0
tint.inputs['B'].default_value = (0.03, 0.42, 0.28, 1)
nt.links.new(hsv.outputs['Color'], tint.inputs['A'])
bw = nt.nodes.new('ShaderNodeRGBToBW'); nt.links.new(tex.outputs['Color'], bw.inputs['Color'])
rng = nt.nodes.new('ShaderNodeMapRange'); rng.inputs['From Min'].default_value = 0.55; rng.inputs['From Max'].default_value = 0.78
nt.links.new(bw.outputs['Val'], rng.inputs['Value'])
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
mat_ob.location.z = 0.0004

# --- tape, box, pieces ---------------------------------------------------------------------------------------------------------
# the tape and the grid are already in the photo texture; only the cardboard box is real geometry
bx = spec['box']
# the bin of the rejected pieces, after the photos of the cell: pale grey-white card, shallow tray with flared walls and a round hole in the floor.
# Slightly worn: bevelled edges, fibre noise, and a paler, rougher rim where the edges are (bevel normal against the geometric normal).
def carton_material():
    m = bpy.data.materials.new('carton'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    base = (*lin((0.80, 0.80, 0.78)), 1); worn = (*lin((0.90, 0.90, 0.88)), 1)
    tc = nt.nodes.new('ShaderNodeTexCoord'); n1 = nt.nodes.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 900; n1.inputs['Detail'].default_value = 8
    n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 40; n2.inputs['Detail'].default_value = 3          # blotches
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector']); nt.links.new(tc.outputs['Object'], n2.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeMix'); ramp.data_type = 'RGBA'; ramp.inputs['A'].default_value = base; ramp.inputs['B'].default_value = (*lin((0.68, 0.68, 0.67)), 1)
    nt.links.new(n2.outputs['Fac'], ramp.inputs['Factor'])
    bev = nt.nodes.new('ShaderNodeBevel'); bev.inputs['Radius'].default_value = 0.0018; bev.samples = 6
    geo = nt.nodes.new('ShaderNodeNewGeometry'); dot = nt.nodes.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'
    nt.links.new(bev.outputs['Normal'], dot.inputs[0]); nt.links.new(geo.outputs['Normal'], dot.inputs[1])
    edge = nt.nodes.new('ShaderNodeMapRange'); edge.inputs['From Min'].default_value = 0.999; edge.inputs['From Max'].default_value = 0.93
    nt.links.new(dot.outputs['Value'], edge.inputs['Value'])
    mixw = nt.nodes.new('ShaderNodeMix'); mixw.data_type = 'RGBA'; mixw.inputs['B'].default_value = worn
    nt.links.new(ramp.outputs['Result'], mixw.inputs['A']); nt.links.new(edge.outputs['Result'], mixw.inputs['Factor'])
    nt.links.new(mixw.outputs['Result'], b.inputs['Base Color'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.18; bp.inputs['Distance'].default_value = 0.001
    nt.links.new(n1.outputs['Fac'], bp.inputs['Height']); nt.links.new(bev.outputs['Normal'], bp.inputs['Normal']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.9; b.inputs['Specular IOR Level'].default_value = 0.15
    return m
cardboard = carton_material()
w = bx['wall'] * 1.4; X0, X1 = bx['x']; Y0, Y1 = bx['y']; BH = min(bx['height'], 0.045)
# the real bin (photos of the cell): a shallow tray of pale grey-white card, its four walls flaring outwards, and a round hole in the floor (the mat shows through)
LEAN = math.radians(14)
def board(name, x, y, z0, z1): return box(name, x, y, z0, z1, cardboard, bevel=0.0006)
def wall(name, length, along, hinge, lean_axis, lean):          # a wall of height BH hinged on its bottom edge at `hinge` (x, y), leaning outwards by `lean` about lean_axis
    me = bpy.data.meshes.new(name); ob = bpy.data.objects.new(name, me); scn.collection.objects.link(ob)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
    ob.scale = (length, w, BH) if along == 'x' else (w, length, BH)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True); bpy.ops.object.transform_apply(scale=True); ob.select_set(False)
    for v in me.vertices: v.co.z += BH / 2                       # origin on the bottom edge
    ob.location = (hinge[0], hinge[1], 0.0); ob.rotation_euler = (lean, 0, 0) if lean_axis == 'x' else (0, lean, 0)
    ob.data.materials.append(cardboard); bv = ob.modifiers.new('bevel', 'BEVEL'); bv.width = 0.0006; bv.segments = 3
    return ob
floor = board('boite-fond', (X0, X1), (Y0, Y1), 0, w)
hole = bpy.data.objects.new('trou', None)                        # (placeholder name only: the cutter is a cylinder built below)
cu = bpy.data.meshes.new('trou'); hole = bpy.data.objects.new('trou', cu); scn.collection.objects.link(hole)
bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=0.0115, radius2=0.0115, depth=0.05); bm.to_mesh(cu); bm.free()
hole.location = (X0 + 0.46 * (X1 - X0), (Y0 + Y1) / 2, 0.0)
bo = floor.modifiers.new('trou', 'BOOLEAN'); bo.operation = 'DIFFERENCE'; bo.object = hole
bpy.context.view_layer.objects.active = floor; floor.select_set(True)
bpy.ops.object.modifier_apply(modifier='bevel'); bpy.ops.object.modifier_apply(modifier='trou'); floor.select_set(False)
bpy.data.objects.remove(hole)
wall('boite-av', X1 - X0 + 0.004, 'x', ((X0 + X1) / 2, Y0 + w / 2), 'x', LEAN); wall('boite-ar', X1 - X0 + 0.004, 'x', ((X0 + X1) / 2, Y1 - w / 2), 'x', -LEAN)
wall('boite-g', Y1 - Y0, 'y', (X0 + w / 2, (Y0 + Y1) / 2), 'y', -LEAN); wall('boite-d', Y1 - Y0, 'y', (X1 - w / 2, (Y0 + Y1) / 2), 'y', LEAN)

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

# printed-plastic colours (unsaturated): green star, yellow hexagon, red triangle, orange circle
PLASTIC = {'star': (0.28, 0.80, 0.46), 'hexagon': (0.80, 0.66, 0.14), 'triangle': (0.58, 0.11, 0.10), 'circle': (0.82, 0.36, 0.08)}
hpiece = spec['piece_height']
layout = [('star', 0.1372, -0.1466, 0.4), ('triangle', 0.065, -0.215, 1.9), ('circle', 0.065, -0.115, 0.0), ('hexagon', 0.160, -0.115, 0.2)]   # the star: event of tick 2887 of the recording of 2026-12-08 (centre_mm 137.2, -146.6)
for shape, x, y, yaw in layout:
    prism(shape, piece_pts(shape), hpiece, mat(shape, PLASTIC[shape], rough=0.5, bump=0.25, bump_scale=1200, layers=0.5), (x, y), yaw)
CHOSEN = layout[0]            # the star: marked by light (a salmon contour and a small glow), not by colour
bpy.ops.mesh.primitive_torus_add(major_radius=0.0285, minor_radius=0.0007, major_segments=64, minor_segments=8, location=(CHOSEN[1], CHOSEN[2], 0.0012))
ring = bpy.context.object; ring.name = 'contour-saumon'; ring.data.materials.append(mat('contour', SALMON, rough=0.4, emit=SALMON, strength=14.0))
gl = bpy.data.lights.new('halo', 'POINT'); gl.energy = 2.2; gl.color = lin(SALMON); gl.shadow_soft_size = 0.02
go = bpy.data.objects.new('halo', gl); scn.collection.objects.link(go); go.location = (CHOSEN[1], CHOSEN[2], 0.035)

# --- arm helpers ---------------------------------------------------------------------------------------------------------------
def import_glb(name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, 'public', name))
    objs = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new(name + '-base', None); scn.collection.objects.link(root)
    fix = bpy.data.objects.new(name + '-axes', None); scn.collection.objects.link(fix); fix.parent = root
    fix.rotation_euler = (-math.pi / 2, 0, 0)          # the files are Z-up; the importer assumed Y-up
    for o in objs:
        if o.parent is None: o.parent = fix
    return root, objs

def rotq(o, axis, a):                                  # rotation about a file-frame axis, written in the importer's frame
    ax = Vector((axis[0], -axis[2], axis[1])); s = math.sin(a / 2)
    o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = (math.cos(a / 2), ax.x * s, ax.y * s, ax.z * s)

def world(o):
    bpy.context.view_layer.update(); return o.matrix_world.translation.copy()

# --- the real SO-101 -----------------------------------------------------------------------------------------------------------
so_root, so = import_glb('so101.glb')
so_root.location = (base['x_m'], base['y_m'], base['z_m']); so_root.rotation_euler = (0, 0, math.radians(base['yaw_deg']))
POSE = {'shoulder_pan': 0.6889, 'shoulder_lift': 0.0683, 'elbow_flex': 0.6306, 'wrist_flex': 0.8608, 'wrist_roll': 2.0831}      # the real grasp of the green star (tick 3089 of the recording of 2026-12-08)
if ENV('POSE'): POSE.update(json.loads(ENV('POSE')))
J = {o.name[4:]: o for o in so if o.name.startswith('rot_')}
for j, a in POSE.items(): rotq(J[j], (0, 0, 1), a)
white = mat('plastique-blanc', (0.80, 0.79, 0.75), rough=0.62, bump=0.35, bump_scale=900, layers=0.45)
dark = mat('moteur', (0.035, 0.035, 0.04), rough=0.5, bump=0.1, bump_scale=600)
for o in so:
    if o.type == 'MESH':
        for s in o.material_slots:
            s.material = dark if ('sts' in o.name or 'motor' in o.name and 'holder' not in o.name) else white

# estimated gripper: the black V gripper (public/pince-v90.glb, 25 mm tips) replaces the moving jaw; mounting is estimated on the photos
for o in so:
    if o.type == 'MESH' and 'moving_jaw' in o.name: o.hide_render = True; o.hide_viewport = True
gp_root, gp = import_glb('pince-v90.glb')
for o in gp:
    if o.parent is not None and o.parent.name.endswith('-axes'): o.parent = None
bpy.data.objects.remove(gp_root)
link = next(o for o in so if o.name == 'link_gripper_link')
black = mat('pince-noire', (0.02, 0.02, 0.022), rough=0.45, bump=0.12, bump_scale=800, layers=0.4)
GP_T = json.loads(ENV('GP_T', '[0.0, 0.0, 0.0]'))              # extra tuning, file frame (m)
# the assembly frame has the jaws slanted by ~36.5 degrees: turn it about y so the fixed jaw runs along the tool axis,
# then put the fixed tip (centre of EmboutFixe) on the tool point of the stock gripper (ESTIMATED mounting)
E_F = Vector((0.1796, 0.0, 0.0040)); T_TOOL = Vector((-0.0079, 0.0, -0.088)) + Vector(GP_T)
Cm = Matrix.Rotation(math.pi / 2, 4, 'X')
MOUNT_FIT = Vector((0.0014, -0.0048, -0.0077))   # was (-0.0081, -0.0170, 0.0130): that fit left the gripper motor 2 cm off its two plates; now the hub of the moving jaw sits on the axis of the stock servo. #             # shift on the tool frame, FITTED on the six grasps of the recording of 2026-12-08 (same numbers as src/site/hero3d.js)
Mf = Matrix.Translation(MOUNT_FIT) @ Matrix.Translation(T_TOOL) @ Matrix.Rotation(math.radians(float(ENV('GP_ALPHA', '36.5'))), 4, 'Y') @ Matrix.Translation(-E_F)
JAW_PIVOT = Vector((0.158, 0.0, 0.078)); JAW_CAD = 0.11; JAW = float(ENV('JAW', '0.15'))   # hub of the moving jaw (CAD frame), jaw angle of the CAD file, jaw angle of the picture (holding the star)
Rjaw = Matrix.Translation(JAW_PIVOT) @ Matrix.Rotation(-(JAW - JAW_CAD), 4, 'Y') @ Matrix.Translation(-JAW_PIVOT)
steel = mat('inox', (0.78, 0.79, 0.81), rough=0.28, metal=1.0)
for o in gp:
    if o.type == 'MESH':
        o.parent = link; o.matrix_parent_inverse = Matrix.Identity(4)
        o.matrix_basis = Cm @ (Mf @ Rjaw if 'mobile' in o.name else Mf) @ Cm.inverted()
        for s in o.material_slots: s.material = steel if o.name.startswith('vis') else black

def wire(name, pts, radius, material):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = radius; cu.bevel_resolution = 3
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts) - 1)
    for p, v in zip(sp.bezier_points, pts):
        p.co = v; p.handle_left_type = p.handle_right_type = 'AUTO'
    ob = bpy.data.objects.new(name, cu); scn.collection.objects.link(ob); cu.materials.append(material); return ob

red_wire = mat('fil-rouge', (0.55, 0.05, 0.04), rough=0.35, coat=0.3)
blk_wire = mat('fil-noir', (0.02, 0.02, 0.02), rough=0.4)
def build_wires():                                     # (re)built for the current pose of the arm
    for o in [o for o in bpy.data.objects if o.name.startswith('fil-')]: bpy.data.objects.remove(o)
    chain = [world(J[n]) for n in ('shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll')]
    fwd = (chain[2] - chain[1]).normalized(); side = Vector((fwd.y, -fwd.x, 0)).normalized()   # across the arm plane
    for k, (mat_w, off) in enumerate(((red_wire, 0.017), (blk_wire, 0.011), (red_wire, -0.014))):
        pts = []
        for i, p in enumerate(chain):
            pts.append(p + side * off + Vector((0, 0, 0.012 * (1 - i / 4))))
            if i < len(chain) - 1: pts.append((p + chain[i + 1]) / 2 + side * (off * 1.8) + Vector((0, 0, 0.012)))
        wire(f'fil-{k}', pts, 0.0011, mat_w)
build_wires()

# --- Romo (estimated position and pose), on his aluminium cart ------------------------------------------------------------------------
ROMO_AT = json.loads(ENV('ROMO_AT', '[0.7613, -0.0589]'))        # 50 cm from the base of the SO-101 (arm_base.json), centre to centre, in the direction it had (estimated from photos); the direction stays to be measured
ROMO_YAW = float(ENV('ROMO_YAW', '180'))
rm_root, rm = import_glb('romo.glb')
ROMO_SCALE = float(ENV('ROMO_SCALE', '1.0'))                      # public/romo.glb is already scaled to the TX2-40 reach (515 / 670, tools/make-romo.mjs): no further scale
rm_root.location = (ROMO_AT[0], ROMO_AT[1], 0.0); rm_root.rotation_euler = (0, 0, math.radians(ROMO_YAW)); rm_root.scale = (ROMO_SCALE,) * 3
RJ = {o.name: o for o in rm if o.name.startswith('rot_joint_')}
ROMO_POSE = json.loads(ENV('ROMO_POSE', '{"joint_1":0.229,"joint_2":0.87,"joint_3":1.691,"joint_4":0.0,"joint_5":0.7035,"joint_6":0.0}'))
axes = {'joint_1': (0, 0, 1), 'joint_2': (0, 1, 0), 'joint_3': (0, 1, 0), 'joint_4': (0, 0, 1), 'joint_5': (0, 1, 0), 'joint_6': (0, 0, 1)}
for j, a in ROMO_POSE.items(): rotq(RJ['rot_' + j], axes[j], a)
yellow = mat('romo-jaune', (0.95, 0.72, 0.0), rough=0.42, coat=0.15, bump=0.05, bump_scale=500)   # Staubli signal yellow (hue about 45 deg: the lit parts of the photos, not the orange of their shadows)
grey = mat('romo-gris', (0.62, 0.63, 0.66), rough=0.3, metal=0.7)
for o in rm:
    if o.type == 'MESH':
        for s in o.material_slots:
            s.material = grey if any(k in (s.material.name if s.material else o.name) for k in ('link_4', 'link_5', 'link_6')) or 'link_4' in o.name or 'link_5' in o.name or 'link_6' in o.name else yellow
# smooth shading: weld the vertices the glTF importer split, then shade by angle so sharp edges stay sharp
bpy.ops.object.select_all(action='DESELECT')
for o in rm:
    if o.type == 'MESH':
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00005); bm.to_mesh(o.data); bm.free()
        o.select_set(True); bpy.context.view_layer.objects.active = o
bpy.ops.object.shade_smooth_by_angle(angle=math.radians(38))
bpy.ops.object.select_all(action='DESELECT')
# black corrugated sheath along the arm
sheath = mat('gaine', (0.015, 0.015, 0.016), rough=0.55, bump=0.5, bump_scale=2500, layers=1.0)
rpts = [world(RJ['rot_joint_%d' % i]) for i in (1, 2, 3, 5)]
rside = Vector((0, 0, 0))
dirv = (rpts[2] - rpts[0]); rside = Vector((dirv.y, -dirv.x, 0)).normalized() * 0.042
sp = [rpts[0] + Vector((0, 0, -0.08)) + rside, rpts[0] + Vector((0, 0, 0.09)) + rside, rpts[1] + rside * 1.3, rpts[2] + rside * 1.2, rpts[3] + rside * 0.8]
wire('gaine', sp, 0.0085, sheath)
# Romo stands 50 cm from the base of the SO-101 (said by Arnaud on 2026-12-08), on his own cart next to the mat table
cx, cy = ROMO_AT
# the aluminium cart of the photos (IMG_9349, 9351, 9353): 40 mm T-slot profiles, an aluminium top, a lower shelf, four swivel casters, and the black block Romo is bolted to.
# Sizes are ESTIMATED from the photos (about 52 x 80 cm top); the real cart is next to the mat table, its top a little below the mat.
alu = mat('alu', (0.74, 0.75, 0.77), rough=0.38, metal=1.0, bump=0.04, bump_scale=1500)
slot = mat('alu-rainure', (0.03, 0.03, 0.035), rough=0.6)
tole = mat('alu-tole', (0.82, 0.83, 0.85), rough=0.35, metal=0.9)
pneu = mat('pneu', (0.16, 0.16, 0.17), rough=0.75)
rim = mat('jante', (0.48, 0.49, 0.52), rough=0.45, metal=0.8)                  # tyre: dark grey, so that it is read against the dark floor
noir_pl = mat('socle-noir', (0.025, 0.025, 0.028), rough=0.55, bump=0.06, bump_scale=700)
CX0, CX1, CY0, CY1 = TABLE_X1 + 0.015, TABLE_X1 + 0.015 + 0.58, -0.50, 0.12       # about 58 x 62 cm (estimated from the photos)
ZT, ZB, P = -0.030, -0.530, 0.040                       # top of the cart (below the mat), bottom of the profiles, profile section
def profile(name, x, y, z):                              # a 40 x 40 profile as a box with a T-slot groove on each face
    ob = box(name, x, y, z[0], z[1], alu, bevel=0.0015)
    dx, dy, dz = x[1] - x[0], y[1] - y[0], z[1] - z[0]; g = 0.009
    if dz >= dx and dz >= dy:                            # vertical: grooves on the four sides
        mx, my = (x[0] + x[1]) / 2, (y[0] + y[1]) / 2
        for sx in (-1, 1): box(name + 'gx', (mx + sx * dx / 2 - 0.0008, mx + sx * dx / 2 + 0.0008), (my - g, my + g), z[0], z[1], slot)
        for sy in (-1, 1): box(name + 'gy', (mx - g, mx + g), (my + sy * dy / 2 - 0.0008, my + sy * dy / 2 + 0.0008), z[0], z[1], slot)
    elif dx >= dy:                                       # along x: grooves on the two vertical faces and on the top
        mz = (z[0] + z[1]) / 2; my = (y[0] + y[1]) / 2
        for sy in (-1, 1): box(name + 'gy', x, (my + sy * dy / 2 - 0.0008, my + sy * dy / 2 + 0.0008), mz - g, mz + g, slot)
        box(name + 'gz', x, (my - g, my + g), z[1] - 0.0008, z[1] + 0.0008, slot)
    else:                                                # along y
        mz = (z[0] + z[1]) / 2; mx = (x[0] + x[1]) / 2
        for sx in (-1, 1): box(name + 'gx', (mx + sx * dx / 2 - 0.0008, mx + sx * dx / 2 + 0.0008), y, mz - g, mz + g, slot)
        box(name + 'gz', (mx - g, mx + g), y, z[1] - 0.0008, z[1] + 0.0008, slot)
    return ob
ins = 0.012
corners = [(CX0 + ins, CY0 + ins), (CX1 - ins - P, CY0 + ins), (CX0 + ins, CY1 - ins - P), (CX1 - ins - P, CY1 - ins - P)]
for k, (px, py) in enumerate(corners):
    profile(f'chariot-montant{k}', (px, px + P), (py, py + P), (ZB, ZT - 0.012))
    box(f'chariot-roulette-plaque{k}', (px - 0.01, px + P + 0.01), (py - 0.01, py + P + 0.01), ZB - 0.008, ZB, tole, bevel=0.001)
    cyl_x, cyl_y = px + P / 2, py + P / 2
    # swivel caster: bolted plate, swivel head, fork (two cheeks + bridge), offset wheel (rubber tyre torus, grey rim, steel hub), axle bolt
    RW = 0.035; ZW = ZB - 0.008 - 0.012 - RW; WX = cyl_x + 0.026
    for bx_ in (-1, 1):
        for by_ in (-1, 1):
            bpy.ops.mesh.primitive_cylinder_add(radius=0.003, depth=0.003, location=(cyl_x + bx_ * 0.026, cyl_y + by_ * 0.026, ZB - 0.0095), vertices=12)
            bpy.context.active_object.name = f'chariot-vis{k}'; bpy.context.active_object.data.materials.append(tole)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.017, depth=0.010, location=(cyl_x, cyl_y, ZB - 0.013), vertices=32)
    hd = bpy.context.active_object; hd.name = f'chariot-tete{k}'; hd.data.materials.append(tole)
    for sy in (-1, 1):                                   # fork: two slanted straps from the swivel head to the axle, the wheel stays fully visible
        x0_, z0_, x1_, z1_ = cyl_x, ZB - 0.018, WX, ZW
        L_ = math.hypot(x1_ - x0_, z1_ - z0_) + 0.012
        st = box(f'chariot-fourche{k}{sy}', (-0.007, 0.007), (-0.0015, 0.0015), -L_ / 2, L_ / 2, tole, bevel=0.0006)
        st.location = ((x0_ + x1_) / 2, cyl_y + sy * 0.0185, (z0_ + z1_) / 2); st.rotation_euler = (0, math.atan2(x1_ - x0_, z1_ - z0_), 0)
    box(f'chariot-pont{k}', (cyl_x - 0.016, cyl_x + 0.016), (cyl_y - 0.0200, cyl_y + 0.0200), ZB - 0.021, ZB - 0.017, tole, bevel=0.0008)
    bpy.ops.mesh.primitive_torus_add(major_radius=RW - 0.010, minor_radius=0.010, location=(WX, cyl_y, ZW), rotation=(math.pi / 2, 0, 0), major_segments=40, minor_segments=14)
    ty = bpy.context.active_object; ty.name = f'chariot-pneu{k}'; ty.data.materials.append(pneu)
    for sm in ty.data.polygons: sm.use_smooth = True
    bpy.ops.mesh.primitive_cylinder_add(radius=RW - 0.010, depth=0.020, location=(WX, cyl_y, ZW), rotation=(math.pi / 2, 0, 0), vertices=32)
    rm_ = bpy.context.active_object; rm_.name = f'chariot-jante{k}'; rm_.data.materials.append(rim)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.009, depth=0.035, location=(WX, cyl_y, ZW), rotation=(math.pi / 2, 0, 0), vertices=20)
    hb = bpy.context.active_object; hb.name = f'chariot-moyeu{k}'; hb.data.materials.append(tole)
    for sy in (-1, 1):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.005, depth=0.003, location=(WX, cyl_y + sy * 0.0215, ZW), rotation=(math.pi / 2, 0, 0), vertices=6)
        bpy.context.active_object.name = f'chariot-axe{k}'; bpy.context.active_object.data.materials.append(tole)
for z0 in (ZT - 0.012 - P, ZB + 0.10):                   # two levels of rails: under the top and above the casters
    for (a, b) in ((0, 1), (2, 3)):
        profile('chariot-rail-x', (corners[a][0] + P, corners[b][0]), (corners[a][1], corners[a][1] + P), (z0, z0 + P))
    for (a, b) in ((0, 2), (1, 3)):
        profile('chariot-rail-y', (corners[a][0], corners[a][0] + P), (corners[a][1] + P, corners[b][1]), (z0, z0 + P))
box('chariot-plateau', (CX0, CX1), (CY0, CY1), ZT - 0.012, ZT - 0.004, tole, bevel=0.002)                # aluminium top, under the yellow plate
box('chariot-etagere', (CX0 + 0.03, CX1 - 0.03), (CY0 + 0.03, CY1 - 0.03), ZB + 0.10 + P, ZB + 0.10 + P + 0.008, tole, bevel=0.001)
box('chariot-profil-table', (TABLE_X1 + 0.001, CX0 - 0.001), (CY0, CY1), ZT - 0.03, ZT + 0.004, alu, bevel=0.001)       # aluminium profile between our table and the cart (photo 9355)
# the big yellow plate that covers the whole top of the cart (photos 9349, 9351, 9353): Romo is bolted on it, via his black block
jaune = mat('chariot-jaune', (0.86, 0.66, 0.06), rough=0.45, bump=0.05, bump_scale=900)
box('chariot-plaque-jaune', (CX0 - 0.004, CX1 + 0.004), (CY0 - 0.004, CY1 + 0.004), ZT - 0.004, ZT + 0.008, jaune, bevel=0.002)
ZY = ZT + 0.008                                                       # top of the yellow plate
for sx_ in (CX0 + 0.012, CX1 - 0.012):                                # four black corner brackets
    for sy_ in (CY0 + 0.012, CY1 - 0.012):
        box('chariot-equerre', (sx_ - 0.012, sx_ + 0.012), (sy_ - 0.012, sy_ + 0.012), ZY, ZY + 0.004, noir_pl, bevel=0.0008)
box('socle-romo', (cx - 0.14, cx + 0.14), (cy - 0.14, cy + 0.14), ZY, ZT + 0.03, noir_pl, bevel=0.003)      # the black block under the robot
# the puzzle plate (photos 9350, 9351): a yellow plate with four recessed pockets, in the shapes of our pieces, the pieces sitting in them
PZ = 1.7                                                              # the real shapes are bigger than our 3 cm pieces (ESTIMATED): scale of the pockets and the pieces
PX0, PX1, PY0, PY1 = CX0 + 0.025, CX0 + 0.025 + 0.285, CY0 + 0.025, CY0 + 0.025 + 0.27
PH = 0.012
pl = box('chariot-plaque-puzzle', (PX0, PX1), (PY0, PY1), ZY, ZY + PH, mat('chariot-jaune-clair', (0.92, 0.72, 0.08), rough=0.4, bump=0.05, bump_scale=900), bevel=0.0015)
for md in list(pl.modifiers): pl.modifiers.remove(md)                  # no bevel before the boolean cuts
bpy.context.view_layer.objects.active = pl
tall = [(-0.016, -0.016), (0.016, -0.016), (0.016, 0.016), (-0.016, 0.016)]
wells = [('circle', piece_pts('circle'), 0.0, 'chariot-p-cercle', (0.82, 0.36, 0.08), hpiece * 1.2),
         ('triangle', piece_pts('triangle'), 0.0, 'chariot-p-triangle', (0.58, 0.11, 0.10), hpiece * 1.2),
         ('star', piece_pts('star'), 0.0, 'chariot-p-etoile', (0.10, 0.42, 0.27), hpiece * 1.2),
         ('tall', [(x / PZ, y / PZ) for x, y in tall], 0.0, 'chariot-p-haute', (0.12, 0.46, 0.30), hpiece * 3.4)]
WY = PY0 + 0.058
for k, (nm, pts, yaw, oname, col, hh) in enumerate(wells):
    wx = PX0 + 0.045 + k * 0.065
    big = [(x * PZ, y * PZ) for x, y in pts]
    grown = [(x * PZ * 1.12, y * PZ * 1.12) for x, y in pts]
    cut = prism('cut', grown, 0.02, pl.data.materials[0], (wx, WY), yaw); cut.location.z = ZY + PH - 0.007
    for md in list(cut.modifiers): cut.modifiers.remove(md)
    bo = pl.modifiers.new('cut%d' % k, 'BOOLEAN'); bo.object = cut; bo.operation = 'DIFFERENCE'; bo.solver = 'EXACT'
    bpy.context.view_layer.objects.active = pl; bpy.ops.object.modifier_apply(modifier=bo.name)
    bpy.data.objects.remove(cut, do_unlink=True)
    pc = prism(oname, big, hh, mat(oname, col, rough=0.5, bump=0.25, bump_scale=1200, layers=0.5), (wx, WY), yaw); pc.location.z = ZY + PH - 0.007 + 0.0005
# black supports with a slot, and the black pendant (Staubli tablet) lying on them
supp = mat('chariot-support', (0.02, 0.02, 0.022), rough=0.5)
for sx_ in (PX0 + 0.05, PX1 - 0.05):
    sp_ = box('chariot-support', (sx_ - 0.012, sx_ + 0.012), (PY0 + 0.105, PY1 - 0.02), ZY + PH, ZY + PH + 0.022, supp, bevel=0.002)
    box('chariot-support-fente', (sx_ - 0.004, sx_ + 0.004), (PY0 + 0.13, PY1 - 0.045), ZY + PH + 0.0215, ZY + PH + 0.0225, slot)
TZ = ZY + PH + 0.022
box('chariot-tablette', (PX0 + 0.025, PX1 - 0.025), (PY0 + 0.115, PY1 - 0.025), TZ, TZ + 0.022, supp, bevel=0.004)
box('chariot-ecran', (PX0 + 0.04, PX1 - 0.04), (PY0 + 0.13, PY1 - 0.05), TZ + 0.0215, TZ + 0.0225, mat('chariot-ecran', (0.03, 0.06, 0.12), rough=0.15, emit=(0.10, 0.25, 0.50), strength=0.25))
bpy.ops.mesh.primitive_cylinder_add(radius=0.012, depth=0.014, location=(PX1 - 0.034, PY1 - 0.036, TZ + 0.029), vertices=24)
es = bpy.context.active_object; es.name = 'chariot-arret'; es.data.materials.append(mat('chariot-rouge', (0.62, 0.05, 0.04), rough=0.35))
# a stack of black trays with blue handles, on the right of the cart (photos 9349, 9353)
bleu = mat('chariot-poignee', (0.05, 0.22, 0.72), rough=0.45)
bac = mat('chariot-bac', (0.035, 0.035, 0.04), rough=0.6, bump=0.05, bump_scale=700)
for k, yaw_ in enumerate((0.0, 0.05, -0.04)):
    z0_ = ZY + k * 0.034
    tx, ty_ = CX1 - 0.115, CY0 + 0.13
    tr = box('chariot-bac', (-0.095, 0.095), (-0.125, 0.125), z0_, z0_ + 0.032, bac, bevel=0.003)
    tr.location = (tx, ty_, (z0_ + z0_ + 0.032) / 2); tr.rotation_euler = (0, 0, yaw_)
    hd_ = box('chariot-poignee', (-0.035, 0.035), (-0.130, -0.122), z0_ + 0.018, z0_ + 0.028, bleu, bevel=0.002)
    hd_.location = (tx, ty_, (2 * z0_ + 0.046) / 2); hd_.rotation_euler = (0, 0, yaw_)
# the signal tower, red / orange / green / blue, next to Romo
LX, LY = CX1 - 0.07, CY1 - 0.07
bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=0.02, location=(LX, LY, ZY + 0.010), vertices=32)
lb = bpy.context.active_object; lb.name = 'chariot-colonne-pied'; lb.data.materials.append(supp)
for k, (nm, col) in enumerate((('bleu', (0.04, 0.20, 0.85)), ('vert', (0.05, 0.62, 0.20)), ('orange', (0.90, 0.38, 0.04)), ('rouge', (0.85, 0.06, 0.05)))):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.026, depth=0.04, location=(LX, LY, ZY + 0.02 + 0.020 + k * 0.04), vertices=32)
    seg = bpy.context.active_object; seg.name = 'chariot-colonne-' + nm; seg.data.materials.append(mat('chariot-lampe-' + nm, col, rough=0.3, emit=col, strength=0.8))
bpy.ops.mesh.primitive_cylinder_add(radius=0.028, depth=0.012, location=(LX, LY, ZY + 0.02 + 0.16 + 0.006), vertices=32)
lc = bpy.context.active_object; lc.name = 'chariot-colonne-tete'; lc.data.materials.append(supp)
ROMO_Z = ZT + 0.03
rm_root.location = (cx, cy, ROMO_Z)

# CART_GLB=<file>: export only the cart (profiles, top, shelf, casters, black block) as a light GLB, in a frame centred on the base of Romo (x, y as the twin, z up from the base), and stop.
# The site (src/site/hero3d.js) loads it next to public/romo.glb, which is the very arm of this picture.
if ENV('CART_GLB'):
    keep = [o for o in bpy.data.objects if o.name.startswith('chariot') or o.name == 'socle-romo']
    for o in keep:                                                  # light version: no bevel (many small triangles), the grooves stay
        for md in [m for m in o.modifiers if m.type == 'BEVEL']: o.modifiers.remove(md)
    for o in keep: o.location = (o.location.x - cx, o.location.y - cy, o.location.z - ROMO_Z)
    bpy.ops.object.select_all(action='DESELECT')
    for o in keep: o.select_set(True)
    bpy.context.view_layer.objects.active = keep[0]
    bpy.ops.export_scene.gltf(filepath=ENV('CART_GLB'), export_format='GLB', use_selection=True, export_apply=True, export_yup=True, export_cameras=False, export_lights=False)
    print('CART_GLB written', ENV('CART_GLB'), len(keep), 'objects')
    raise SystemExit

# --- light, world, camera ------------------------------------------------------------------------------------------------------
wd = bpy.data.worlds.new('w'); scn.world = wd; wd.use_nodes = True
bg = wd.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (*lin(INK), 1); bg.inputs['Strength'].default_value = 0.15

def aim(ob, target):
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat('-Z', 'Y').to_euler()

def spot(name, loc, target, energy, color, size, blend=0.9):
    d = bpy.data.lights.new(name, 'SPOT'); d.energy = energy; d.color = lin(color); d.spot_size = size; d.spot_blend = blend; d.shadow_soft_size = 0.12
    ob = bpy.data.objects.new(name, d); scn.collection.objects.link(ob); ob.location = loc; aim(ob, target); return ob

def area(name, loc, target, size, energy, color):
    d = bpy.data.lights.new(name, 'AREA'); d.size = size; d.energy = energy; d.color = lin(color)
    ob = bpy.data.objects.new(name, d); scn.collection.objects.link(ob); ob.location = loc; aim(ob, target); return ob

spot('cle', (0.05, 0.40, 1.15), (0.28, -0.15, 0.0), 330, (1, 0.97, 0.93), 0.80)        # key light: the table fades out around it
area('rim-saumon', (0.20, 0.70, 0.45), (0.30, -0.1, 0.1), 0.6, 45, SALMON)
area('fill', (0.0, -0.9, 0.5), (0.3, -0.12, 0.05), 1.2, 30, (0.8, 0.86, 1.0))
spot('romo', (ROMO_AT[0] + 0.02, ROMO_AT[1] - 0.78, 0.8), (ROMO_AT[0] - 0.08, ROMO_AT[1] + 0.02, 0.2), 75, (1, 1, 1), 0.7)        # neutral light for Romo
area('chariot', (ROMO_AT[0] - 0.30, ROMO_AT[1] - 1.0, -0.30), (ROMO_AT[0] + 0.1, ROMO_AT[1], -0.62), 0.8, 70, (0.85, 0.88, 1.0))   # lets the aluminium cart and its casters be read in the dark

cam_d = bpy.data.cameras.new('cam'); cam_d.lens = float(ENV('LENS', '29')); cam_d.sensor_width = 36
cam_d.dof.use_dof = True; cam_d.dof.aperture_fstop = float(ENV('FSTOP', '2.2'))
cam = bpy.data.objects.new('cam', cam_d); scn.collection.objects.link(cam); scn.camera = cam
focus = bpy.data.objects.new('focus', None); scn.collection.objects.link(focus)
focus.location = tuple(json.loads(ENV('FOCUS', '[0.10, -0.12, 0.03]')))
cam_d.dof.focus_object = focus
def place_camera(k=None):
    if k is not None:                                    # draft sequence: the camera orbits the cell (k from 0 to 1)
        ang = math.radians(-112 + 60 * k)
        c = Vector((0.55, -0.10, 0.0)); cam.location = c + Vector((math.cos(ang) * 1.25, math.sin(ang) * 1.25, 0.50 - 0.12 * k))
        tgt = Vector((0.58, -0.10, 0.20)); focus.location = (0.10 + 0.5 * k, -0.12, 0.03)
    else:
        tgt = Vector(json.loads(ENV('TARGET', '[0.62, -0.05, -0.15]')))
        cam.location = tuple(json.loads(ENV('CAM', '[0.62, -2.47, 1.04]')))
    cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()

place_camera()

scn.render.engine = 'CYCLES'
scn.render.resolution_x, scn.render.resolution_y, scn.render.resolution_percentage = W, H, 100
scn.cycles.samples = SAMPLES; scn.cycles.use_denoising = True; scn.cycles.max_bounces = 6
for k_, v_ in (('denoiser', 'OPENIMAGEDENOISE'), ('denoising_use_gpu', True), ('denoising_input_passes', 'RGB_ALBEDO_NORMAL'), ('denoising_prefilter', 'ACCURATE')):
    try: setattr(scn.cycles, k_, v_)
    except Exception as e_: print('DENOISE option', k_, 'not set:', e_)
scn.view_settings.view_transform = 'AgX'
for look in ('Punchy', 'AgX - Punchy'):
    try:
        scn.view_settings.look = look; break
    except TypeError:
        pass
scn.view_settings.exposure = float(ENV('EXPOSURE', '0.0'))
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

def tip():                                             # tool point of the gripper, world frame
    bpy.context.view_layer.update(); return link.matrix_world @ (Cm @ T_TOOL)

def set_pose(pan, lift, elb, wr):
    for n, a in (('shoulder_pan', pan), ('shoulder_lift', lift), ('elbow_flex', elb), ('wrist_flex', wr)): rotq(J[n], (0, 0, 1), a)

def solve(target, pan):                                # lift and elbow reaching the target height/distance, tool kept pointing down
    best = None
    for li in range(-30, 12):
        for ei in range(-4, 30):
            lift, elb = li / 10 * 0.5, ei / 10 * 0.5
            set_pose(pan, lift, elb, 1.3004 - lift - elb)
            d = (tip() - Vector(target)).length
            if best is None or d < best[0]: best = (d, lift, elb)
    return best

# FILM=1 (with MOVE=<n> frames): the scroll-driven film of the site. The camera starts on the still picture, travels slowly round the cell (left of the SO-101,
# then along the front of the table) and ends facing the exchange zone, between the two robots, while the SO-101 picks the star and hands it over.
# Output: PNG (FILM_PNG=1) so that tools/make-film.py encodes the frames; the camera is a Catmull-Rom curve through these poses (position, target, focal length).
FILM_KEYS = [((0.62, -2.47, 1.04), (0.62, -0.05, -0.15), 29), ((0.20, -1.95, 0.92), (0.30, -0.10, -0.05), 31),
             ((0.62, -1.45, 0.62), (0.50, -0.12, 0.02), 35), ((0.74, -1.40, 0.50), (0.50, -0.10, 0.17), 32)]
def film_camera(k):
    u = k * k * k * (k * (k * 6 - 15) + 10)                # smootherstep: leaves and arrives slowly
    P = FILM_KEYS; segs = len(P) - 1; f = min(u * segs, segs - 1e-6); a = int(f); t = f - a
    def cr(vals):
        p0, p1, p2, p3 = [Vector(vals[j]) for j in (max(a - 1, 0), a, a + 1, min(a + 2, segs))]
        return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t * t * t)
    pos = cr([q[0] for q in P]); tgt = cr([q[1] for q in P]); lens = cr([(q[2], 0, 0) for q in P])[0]
    cam.location = pos; cam_d.lens = lens; focus.location = tgt
    cam.rotation_euler = (tgt - pos).to_track_quat('-Z', 'Y').to_euler()

# FILM_DATA=tools/film-data.json: the film of the six steps of the site (src/site/steps-film.js). One picture per entry of the file, made by tools/make-film-data.mjs from the very camera keys
# and arm poses of src/site/hero3d.js / hero-motion.js: the camera, the SO-101 (angles, jaw), the star (on the mat, carried, put down), the build of the cell (the mat, the bin and the
# pieces drop in as in the 3D scene), Romo coming down with his cart and holding out his tool, and the light that dims as the steps go by.
# What the site still draws on top, in Three.js (beams of the cameras, scan, boxes round the pieces, measure, exchange square, salmon contour), is not in the picture.
# Output: <OUT>-NNN.png (then tools/make-film.py). FRAME_FROM / FRAME_TO select a few pictures for a test.
if ENV('FILM_DATA'):
    data = json.load(open(ENV('FILM_DATA'), encoding='utf8'))['frames']
    scn.render.image_settings.file_format = 'PNG'
    ring.hide_render = True; go.hide_render = True; gl.energy = 0
    cam_d.sensor_fit = 'VERTICAL'; cam_d.sensor_height = 24.0; cam_d.clip_start = 0.05; cam_d.dof.aperture_fstop = float(ENV('FSTOP', '5.6'))
    ease = lambda k: 1 - (1 - k) ** 3
    lights = {o.name: o.data.energy for o in bpy.data.objects if o.type == 'LIGHT' and o.name != 'halo'}
    board = [o for o in bpy.data.objects if o.name.startswith('boite-')]; board0 = {o.name: o.location.z for o in board}
    cart = [o for o in bpy.data.objects if o.name.startswith('chariot') or o.name == 'socle-romo']; cart0 = {o.name: o.location.z for o in cart}
    shape_obj = {n: bpy.data.objects[n] for n in ('circle', 'hexagon', 'triangle', 'star')}
    shape0 = {n: (o.location.x, o.location.y, o.rotation_euler.z) for n, o in shape_obj.items()}
    gp_mobile = [o for o in gp if o.type == 'MESH' and 'mobile' in o.name]
    ROMO_AXES = {'joint_1': (0, 0, 1), 'joint_2': (0, 1, 0), 'joint_3': (0, 1, 0), 'joint_5': (0, 1, 0)}
    def build_sheath():
        for o in [o for o in bpy.data.objects if o.name.startswith('gaine')]: bpy.data.objects.remove(o)
        rp = [world(RJ['rot_joint_%d' % i]) for i in (1, 2, 3, 5)]
        dv = rp[2] - rp[0]; rs = Vector((dv.y, -dv.x, 0)).normalized() * 0.042
        wire('gaine', [rp[0] + Vector((0, 0, -0.08)) + rs, rp[0] + Vector((0, 0, 0.09)) + rs, rp[1] + rs * 1.3, rp[2] + rs * 1.2, rp[3] + rs * 0.8], 0.0085, sheath)
    # FILM_ONLY="o:0-7,s:175-179,e:0-55": which pictures of which part (o opening, s the six steps, e the head approached and taken apart); default: all
    only = {}
    for part in ENV('FILM_ONLY', 'o:0-9999,s:0-9999,e:0-9999').split(','):
        tg, rg = part.split(':'); a_, b_ = rg.split('-'); only.setdefault(tg, []).append((int(a_), int(b_)))
    # the head: the three SO-101 meshes of the wrist and the gripper, and the V gripper with its screws (the same seven parts as the labels of src/site/hero3d.js, EXPLODE)
    GROUPS = {'wrist_link_v0': ('Moteur du poignet', -0.075, 0.085, ['wrist_link_v0']), 'wrist_link_v1': ('Support du poignet', -0.085, -0.02, ['wrist_link_v1']),
              'gripper_link_v0': ('Moteur de la pince', -0.02, -0.085, ['gripper_link_v0']), 'support_fixe': ('', 0.075, 0.075, ['support_fixe']),
              'embout_fixe': ('', 0.12, 0.07, ['embout_fixe', 'vis_embout_fixe']), 'support_mobile': ('', 0.075, -0.075, ['support_mobile', 'vis_support_mobile']),
              'embout_mobile': ('', 0.12, -0.07, ['embout_mobile', 'vis_embout_mobile'])}
    EXPLODE_SCALE = 0.85
    head_obj = {o.name: o for o in so if o.name in ('wrist_link_v0', 'wrist_link_v1', 'gripper_link_v0')}; head_obj.update({o.name: o for o in gp if o.type == 'MESH'})
    head_set = set(head_obj.values()); mb0 = {n: o.matrix_basis.copy() for n, o in head_obj.items()}
    for o in so:
        if o.name == 'gripper_link_v1': o.hide_render = True            # the stock fixed jaw: the V gripper replaces it (both overlap), as in the 3D scene
    others = [o for o in bpy.data.objects if o.type in ('MESH', 'CURVE') and o not in head_set and not o.hide_render]
    need_fade = any(d['arm'] < 0.999 for d in data if d['tag'] in only and any(a_ <= d['idx'] <= b_ for a_, b_ in only[d['tag']]))
    if need_fade:
        # the arm, the table and Romo fade out by the alpha of the object colour: every material mixes its surface with a transparent one (the head keeps alpha 1)
        for m_ in bpy.data.materials:
            if not m_.use_nodes: continue
            nt = m_.node_tree; out_ = next((nd for nd in nt.nodes if nd.type == 'OUTPUT_MATERIAL' and nd.is_active_output), None)
            if out_ is None or not out_.inputs['Surface'].links: continue
            src_ = out_.inputs['Surface'].links[0].from_socket
            tr_ = nt.nodes.new('ShaderNodeBsdfTransparent'); mx_ = nt.nodes.new('ShaderNodeMixShader'); oi_ = nt.nodes.new('ShaderNodeObjectInfo')
            nt.links.new(oi_.outputs['Alpha'], mx_.inputs['Fac']); nt.links.new(tr_.outputs['BSDF'], mx_.inputs[1]); nt.links.new(src_, mx_.inputs[2]); nt.links.new(mx_.outputs['Shader'], out_.inputs['Surface'])
    HEAD_KEY = float(ENV('HEAD_KEY', '70')); HEAD_RIM = float(ENV('HEAD_RIM', '110'))
    hl_key = area('tete-cle', (0, 0, 1), (0, 0, 0), 0.35, 0, (1, 0.97, 0.93)); hl_rim = area('tete-contour', (0, 0, 1), (0, 0, 0), 0.35, 0, (0.78, 0.86, 1.0))
    bg_strength = bg.inputs['Strength'].default_value
    # where the star is held: the middle of the two beaks (their bounding-box centres), as jawPose() of the 3D scene. The star lies where the beaks close on it, is carried between the beaks
    # and is put down where they let go (the arm is posed from the first and the last picture of the carry once, before the pictures).
    def set_arm(dd):
        for n_, a_ in dd['q'].items(): rotq(J[n_], (0, 0, 1), a_)
        Rj_ = Matrix.Translation(JAW_PIVOT) @ Matrix.Rotation(-(dd['jaw'] - JAW_CAD), 4, 'Y') @ Matrix.Translation(-JAW_PIVOT)
        for o_ in gp_mobile: o_.matrix_basis = Cm @ (Mf @ Rj_) @ Cm.inverted()
    def beaks_mid():
        bpy.context.view_layer.update(); cs_ = []
        for nm_ in ('embout_fixe', 'embout_mobile'):
            ob_ = head_obj[nm_]; cs_.append(sum((ob_.matrix_world @ Vector(c_) for c_ in ob_.bound_box), Vector()) / 8)
        return (cs_[0] + cs_[1]) / 2
    carry_ = [d_ for d_ in data if d_['star']['mode'] == 'carry']; grasp_at = drop_at = None
    if carry_:
        set_arm(carry_[0]); grasp_at = beaks_mid(); set_arm(carry_[-1]); drop_at = beaks_mid()
        print('BEAKS grasp', tuple(round(v, 4) for v in grasp_at), 'release', tuple(round(v, 4) for v in drop_at), 'star on the mat', carry_[0]['star']['pos'], flush=True)
    t0 = time.time(); done = 0
    for d in data:
        i = d['idx']
        if d['tag'] not in only or not any(a_ <= i <= b_ for a_, b_ in only[d['tag']]): continue
        done += 1
        # camera: the very keys of the 3D scene (vertical field of view)
        pos, tgt = Vector(d['cam']['pos']), Vector(d['cam']['target'])
        cam.location = pos; cam_d.lens = 12.0 / math.tan(math.radians(d['cam']['fov']) / 2); focus.location = tgt
        cam.rotation_euler = (tgt - pos).to_track_quat('-Z', 'Y').to_euler()
        # light: the steps play in the half dark (the picture of the cell is the darkest look; before it is brighter, like the 3D scene)
        b = (1 - 0.38 * d['dim']) / 0.62 * d['headDim']
        for n, e in lights.items(): bpy.data.objects[n].data.energy = e * b
        bg.inputs['Strength'].default_value = bg_strength * d['headDim']
        # the head alone (the end of the film): a key light and a rim light follow it, so that the black parts of the gripper are read against the dark background (the background is not touched); they come in as the arm goes out
        hk = max(0.0, 1.0 - d['arm']) ** 2 / max(1.0, b)
        if hk > 0.001:
            hp_ = tip(); vc_ = (cam.location - hp_).normalized(); up_ = Vector((0, 0, 1)); sd2_ = vc_.cross(up_).normalized()
            hl_key.location = hp_ + vc_ * 0.55 + up_ * 0.30 - sd2_ * 0.25; aim(hl_key, hp_); hl_key.data.energy = HEAD_KEY * hk
            hl_rim.location = hp_ - vc_ * 0.45 + up_ * 0.25 + sd2_ * 0.30; aim(hl_rim, hp_); hl_rim.data.energy = HEAD_RIM * hk
        else: hl_key.data.energy = 0; hl_rim.data.energy = 0
        # SO-101
        for n, a in d['q'].items(): rotq(J[n], (0, 0, 1), a)
        Rj = Matrix.Translation(JAW_PIVOT) @ Matrix.Rotation(-(d['jaw'] - JAW_CAD), 4, 'Y') @ Matrix.Translation(-JAW_PIVOT)
        for o in gp_mobile: o.matrix_basis = Cm @ (Mf @ Rj) @ Cm.inverted()
        build_wires()
        # the head taken apart (end of the film): every part leaves the head along the tool axis and across the arm plane, as in the 3D scene (offsets in metres at full explosion)
        for n, o in head_obj.items():
            if 'mobile' not in n: o.matrix_basis = mb0[n]
        ex = d['explode']
        if ex > 0.001:
            wr_ = world(J['wrist_roll']); ax_ = (tip() - wr_).normalized(); sd_ = (Vector((0, 0, 1)) - ax_ * ax_.z).normalized()
            for gid, (_, ga, gs, names) in GROUPS.items():
                T_ = Matrix.Translation(ax_ * (ga * ex * EXPLODE_SCALE) + sd_ * (gs * ex * EXPLODE_SCALE))
                for nm_ in names: head_obj[nm_].matrix_world = T_ @ head_obj[nm_].matrix_world
            bpy.context.view_layer.update()
        # the cell is built like Lego: the mat, the bin, then the pieces fall one after the other
        k = d['stage']['mat']; mat_ob.hide_render = k <= 0.001; mat_ob.location.z = 0.0004 + (1 - ease(k)) * 0.14
        k = d['stage']['bin']
        for o in board: o.hide_render = k <= 0.001; o.location.z = board0[o.name] + (1 - ease(k)) * 0.16
        for j, n in enumerate(('circle', 'hexagon', 'triangle')):
            k = d['stage']['pieces'][j]; o = shape_obj[n]; x, y, yaw = shape0[n]
            o.hide_render = k <= 0.001; o.location = (x, y, (1 - ease(k)) * 0.22); o.rotation_euler.z = yaw + (1 - k) * 4
        k = d['stage']['pieces'][3]; st_ob = shape_obj['star']; st_ob.hide_render = k <= 0.001; sp_ = d['star']['pos']
        if d['star']['mode'] == 'carry': mp_ = beaks_mid(); st_ob.location = (mp_.x, mp_.y, max(0.0, mp_.z - hpiece * 0.5 + 0.002))
        elif d['star']['mode'] == 'placed': st_ob.location = (drop_at.x, drop_at.y, 0.0) if drop_at else (sp_[0], sp_[1], 0.0)
        else: st_ob.location = (grasp_at.x, grasp_at.y, (1 - ease(k)) * 0.22) if grasp_at else (sp_[0], sp_[1], (1 - ease(k)) * 0.22)
        st_ob.rotation_euler.z = d['star']['yaw']
        # Romo comes down from above with his cart, then holds his tool over the exchange zone
        r = d['romo']; dz = r['dz']
        for o in cart: o.hide_render = not r['visible']; o.location.z = cart0[o.name] + dz
        rm_root.hide_render = not r['visible']; rm_root.location.z = dz
        for o in rm: o.hide_render = not r['visible']
        for n, a in r['joints'].items(): rotq(RJ['rot_' + n], ROMO_AXES[n], a)
        build_sheath()
        for o in bpy.data.objects:
            if o.name.startswith('gaine'): o.hide_render = not r['visible']
        # the arm, the table, Romo fade out (alpha of the object colour), then are gone: only the head is left
        for o in [o for o in bpy.data.objects if o.type in ('MESH', 'CURVE') and o not in head_set]:
            o.color = (1, 1, 1, d['arm'])
            if d['arm'] <= 0.01: o.hide_render = True
        scn.render.filepath = os.path.join(os.path.dirname(OUT), '%s-%03d.png' % (d['tag'], i)); bpy.ops.render.render(write_still=True)
        print('FILM_FRAME', d['tag'], i, round(time.time() - t0, 1), flush=True)
    print('FILM_SECONDS', round(time.time() - t0, 1), 'frames', done)
    sys.exit(0)

if ENV('MOVE'):                                        # draft: the SO-101 picks the star and carries it to the exchange zone
    n = int(ENV('MOVE')); scn.render.image_settings.file_format = 'WEBP'; scn.render.image_settings.quality = int(ENV('WEBP', '60'))
    if ENV('FILM_PNG'): scn.render.image_settings.file_format = 'PNG'
    star = next(o for o in bpy.data.objects if o.name == 'star')
    base_xy = Vector((base['x_m'], base['y_m'], 0)); az = lambda v: math.atan2(v[1] - base_xy.y, v[0] - base_xy.x)
    set_pose(0.8655, -0.0927, 0.5567, 0.8364); t_star = tip(); d_pan = float(ENV('PAN_SIGN', '1'))
    exch = Vector((0.4875, -0.1385, 0.0))
    dpan = (az(exch) - az(t_star)) * d_pan
    def wp(x, y, z, pan, scan=False):
        r = min((solve((x, y, z), pan + dp / 20 * 0.7) + (pan + dp / 20 * 0.7,) for dp in range(-10, 11)), key=lambda q: q[0]) if scan else solve((x, y, z), pan) + (pan,); pan = r[3]; print('wp', round(x, 3), round(y, 3), z, 'err', round(r[0], 4)); return (pan, r[1], r[2], 1.3004 - r[1] - r[2])
    pan_s = 0.8655; pan_e = pan_s + dpan
    rest = (0.45, -1.75, 1.65, 1.40)
    keys = [(0, rest), (0.22, wp(star.location.x, star.location.y, 0.10, pan_s)), (0.36, wp(star.location.x, star.location.y, 0.018, pan_s)),
            (0.44, wp(star.location.x, star.location.y, 0.018, pan_s)), (0.56, wp(star.location.x, star.location.y, 0.11, pan_s)),
            (0.80, wp(exch.x, exch.y, 0.11, pan_e, True))]
    if ENV('FREE'):                                    # the exchange is out of reach with the tool kept vertical: free wrist (tool tilted forward), the pan found above
        def wp_free(x, y, z, pan):
            best = None
            for li in range(-24, 12):
                for ei in range(-8, 36):
                    for wi in range(-20, 26):
                        lift, elb, wr = li / 10 * 0.5 * 1.0, ei / 10 * 0.5, wi / 10 * 0.5
                        set_pose(pan, lift, elb, wr); d = (tip() - Vector((x, y, z))).length
                        if best is None or d < best[0]: best = (d, lift, elb, wr)
            print('wp_free', round(x, 3), round(y, 3), z, 'err', round(best[0], 4)); return (pan, best[1], best[2], best[3])
        keys = keys[:-1] + [(0.80, wp_free(exch.x, exch.y, 0.11, keys[-1][1][0]))]
        keys += [(0.92, wp_free(exch.x, exch.y, 0.05, keys[-1][1][0])), (1.0, keys[-1][1])]
    else:
        keys += [(0.92, wp(exch.x, exch.y, 0.05, keys[-1][1][0], True)), (1.0, wp(exch.x, exch.y, 0.05, keys[-1][1][0], True))]
    ease = lambda u: u * u * (3 - 2 * u)
    t0 = time.time(); star_home = star.location.copy()
    for i in range(n):
        k = i / max(1, n - 1)
        for a in range(len(keys) - 1):
            if keys[a][0] <= k <= keys[a + 1][0]:
                u = ease((k - keys[a][0]) / (keys[a + 1][0] - keys[a][0])); pa, pb = keys[a][1], keys[a + 1][1]
                set_pose(*[x + (y - x) * u for x, y in zip(pa, pb)]); break
        if k >= 0.44: tp = tip(); star.location = (tp.x, tp.y, max(0.0, tp.z - 0.012)); star.rotation_euler = (0, 0, 0.4 + 6.0 * 0)
        else: star.location = star_home
        ring.hide_render = k >= 0.40; go.hide_render = k >= 0.40
        build_wires()
        if ENV('FILM'): film_camera(k)
        else: cam.location = tuple(Vector(json.loads(ENV('CAM', '[0.62, -2.47, 1.04]'))) + Vector((0.10 * k, 0.10 * k, -0.04 * k)))
        if i < int(ENV('FRAME_FROM', '0')) or i > int(ENV('FRAME_TO', str(n))): continue
        scn.render.filepath = '%s-%03d.%s' % (OUT, i, 'png' if ENV('FILM_PNG') else 'webp'); bpy.ops.render.render(write_still=True)
    print('MOVE_SECONDS', round(time.time() - t0, 1), 'frames', n)
    sys.exit(0)

if ENV('SEQ'):                                           # draft sequence: SEQ frames written as <OUT>-000.webp ...
    n = int(ENV('SEQ')); scn.render.image_settings.file_format = 'WEBP'; scn.render.image_settings.quality = int(ENV('WEBP', '60'))
    t0 = time.time()
    for i in range(n):
        place_camera(i / max(1, n - 1)); scn.render.filepath = '%s-%03d.webp' % (OUT, i)
        bpy.ops.render.render(write_still=True)
    print('SEQ_SECONDS', round(time.time() - t0, 1), 'frames', n)
    sys.exit(0)
scn.render.filepath = OUT
if ENV('WEBP'):
    scn.render.image_settings.file_format = 'WEBP'; scn.render.image_settings.quality = int(ENV('WEBP'))
t0 = time.time()
bpy.ops.render.render(write_still=True)
print('RENDER_SECONDS', round(time.time() - t0, 1))
if GLB_OUT:
    bpy.ops.export_scene.gltf(filepath=GLB_OUT, export_format='GLB', export_apply=True)
    print('GLB', GLB_OUT)
