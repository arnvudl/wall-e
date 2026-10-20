"""Approximate tabletop cell around the upstream SO-101 CAD model."""

import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

from robot_control import config
from robot_control.simulation.assets import ASSET_DIR, verify_assets
from robot_control.simulation.core import JOINTS, JointMapping


def _numbers(values) -> str:
    return ' '.join(f'{v:.8g}' for v in values)


def _camera(world, name, position, target, fovy=48):
    z = np.array(position) - np.array(target)
    z /= np.linalg.norm(z)
    x = np.cross([0, 0, 1], z)
    if np.linalg.norm(x) < 1e-6:
        x = np.array([1., 0, 0])
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    ET.SubElement(world, 'camera', name=name, pos=_numbers(position), xyaxes=_numbers([*x, *y]), fovy=str(fovy))


def _prism(asset, name, points, half_height=.007):
    n = len(points)
    vertices = [(x, y, z) for z in (-half_height, half_height) for x, y in points]
    faces = []
    for i in range(1, n - 1):
        faces += [(0, i + 1, i), (n, n + i, n + i + 1)]
    for i in range(n):
        j = (i + 1) % n
        faces += [(i, j, n + i), (j, n + j, n + i)]
    ET.SubElement(asset, 'mesh', name=name, vertex=_numbers(np.ravel(vertices)), face=_numbers(np.ravel(faces)))


def scene_xml(folder: Path = ASSET_DIR) -> str:
    verify_assets(folder)
    root = ET.parse(Path(folder) / 'so101_new_calib.xml').getroot()
    root.find('compiler').set('meshdir', (Path(folder).resolve() / 'assets').as_posix())
    ET.SubElement(root, 'option', timestep='0.002', integrator='implicitfast',
                  cone='elliptic', impratio='10', noslip_iterations='5')
    visual = ET.SubElement(root, 'visual')
    ET.SubElement(visual, 'global', offwidth='960', offheight='720')
    ET.SubElement(visual, 'headlight', ambient='.45 .45 .45', diffuse='.65 .65 .65')
    asset, world = root.find('asset'), root.find('worldbody')
    ET.SubElement(asset, 'texture', type='skybox', builtin='gradient', rgb1='.12 .17 .20', rgb2='.26 .32 .34', width='256', height='1536')
    world.find("body[@name='base']").set('pos', '0 .16 .006')
    # Rotate the CAD frame into the table frame; recorded pickup is in front-left.
    world.find("body[@name='base']").set('quat', '.70710678 0 0 -.70710678')

    # LeRobot 0.6.1 defines body zero at (range_min + range_max)/2, in 4095 intervals per turn.
    calibration = json.loads((config.CALIBRATION_REPO_DIR / 'robots/so_follower/mon_bras_follower.json').read_text())
    for name in JOINTS[:5]:
        cal = calibration[name]
        bound = (cal['range_max'] - cal['range_min']) / 4095 * math.pi
        limits = _numbers([-bound, bound])
        root.find(f".//joint[@name='{name}']").set('range', limits)
        root.find(f"./actuator/position[@name='{name}']").set('ctrlrange', limits)
    for material in asset.findall('material'):
        rgba = material.get('rgba', '')
        if rgba.startswith('1 0.82'):
            material.set('rgba', '.88 .9 .92 1')
    # Whole CAD jaw meshes have convex collision hulls that bridge their concavities.
    # Use explicit distal finger boxes, fitted to the CAD vertices, for pinch contacts.
    for body_name, mesh, position, size in [
        ('gripper', 'wrist_roll_follower_so101_v1', '-.0157 -.0002 -.09', '.0078 .0077 .0145'),
        ('moving_jaw_so101_v1', 'moving_jaw_so101_v1', '-.004 -.0685 .0189', '.0083 .0135 .0075'),
    ]:
        body = root.find(f".//body[@name='{body_name}']")
        geom = body.find(f"geom[@class='collision'][@mesh='{mesh}']")
        geom.set('contype', '0')
        geom.set('conaffinity', '0')
        ET.SubElement(body, 'geom', name=body_name + '_finger_contact', type='box',
                      pos=position, size=size, group='3', friction='2 .01 .001', condim='4',
                      solref='.008 1', contype='1', conaffinity='1', mass='0')
    ET.SubElement(asset, 'texture', name='mat_grid', type='2d', builtin='checker', width='512', height='512',
                  rgb1='.08 .25 .19', rgb2='.09 .28 .21', mark='edge', markrgb='.5 .55 .25')
    ET.SubElement(asset, 'material', name='mat', texture='mat_grid', texrepeat='30 20', texuniform='true')
    ET.SubElement(world, 'light', pos='0 -.2 1.4', dir='0 0 -1', directional='true')
    ET.SubElement(world, 'geom', name='table', type='plane', size='.6 .5 .02', rgba='.78 .78 .74 1')
    ET.SubElement(world, 'geom', name='mat', type='box', pos='0 0 .002', size='.35 .25 .002', material='mat')

    # Dimensions and camera poses are editable approximations, not a measured calibration of the real cell.
    for name, x, y, sx, sy in [('alimentation', -.09, 0, .07, .07), ('echange', .24, .06, .055, .055)]:
        for dx, dy, bx, by in [(sx, 0, .002, sy), (-sx, 0, .002, sy), (0, sy, sx, .002), (0, -sy, sx, .002)]:
            ET.SubElement(world, 'geom', type='box', pos=_numbers([x + dx, y + dy, .005]),
                          size=_numbers([bx, by, .0005]), rgba='.93 .93 .88 1', contype='0', conaffinity='0')
    for x, y, sx, sy in [(.10, -.225, .045, .002), (.10, -.135, .045, .002), (.055, -.18, .002, .045), (.145, -.18, .002, .045)]:
        ET.SubElement(world, 'geom', name=f'bin_wall_{x}_{y}', type='box', pos=_numbers([x, y, .028]),
                      size=_numbers([sx, sy, .025]), rgba='.7 .7 .66 1')
    points = [(math.cos(2 * math.pi * i / 6) * .018, math.sin(2 * math.pi * i / 6) * .018) for i in range(6)]
    _prism(asset, 'hexagon_mesh', points)
    _prism(asset, 'triangle_mesh', [(math.cos(2 * math.pi * i / 3) * .023, math.sin(2 * math.pi * i / 3) * .023) for i in range(3)])
    star = [(math.cos(math.pi * i / 5) * (.022 if i % 2 == 0 else .010),
             math.sin(math.pi * i / 5) * (.022 if i % 2 == 0 else .010)) for i in range(10)]
    for i in range(10):
        _prism(asset, f'star_{i}', [(0, 0), star[i], star[(i + 1) % 10]])
    for name, x, y, color in [('circle', -.074, .014, '1 .36 .03 1'), ('hexagon', -.135, .045, '1 .8 .05 1'),
                              ('triangle', -.04, .045, '.85 .06 .05 1'), ('star', -.135, -.045, '.10 .65 .19 1')]:
        body = ET.SubElement(world, 'body', name='piece_' + name, pos=_numbers([x, y, .014]))
        ET.SubElement(body, 'freejoint', name='piece_' + name)
        attrs = {'rgba': color, 'friction': '1 .01 .001', 'condim': '4'}
        if name == 'circle':
            ET.SubElement(body, 'geom', type='cylinder', size='.018 .007', mass='.015', **attrs)
        elif name == 'star':
            for i in range(10):
                ET.SubElement(body, 'geom', type='mesh', mesh=f'star_{i}', mass='.0015', **attrs)
        else:
            ET.SubElement(body, 'geom', type='mesh', mesh=name + '_mesh', mass='.015', **attrs)
    _camera(world, 'ensemble', [.48, -.50, .40], [-.03, .0, .10], 48)
    _camera(world, 'dessus', [0, 0, .95], [0, 0, 0], 48)
    _camera(world, 'pc', [-.5, -.32, .32], [-.1, -.03, .06], 54)
    _camera(world, 'paysage', [-.5, .22, .20], [-.1, -.02, .06], 54)
    return ET.tostring(root, encoding='unicode')


class Cell:
    def __init__(self, folder: Path = ASSET_DIR):
        import mujoco

        self.mj = mujoco
        self.model = mujoco.MjModel.from_xml_string(scene_xml(folder))
        self.data = mujoco.MjData(self.model)
        self.joint_ids = np.array([self.model.joint(n).id for n in JOINTS])
        self.qadr = self.model.jnt_qposadr[self.joint_ids]
        self.dadr = self.model.jnt_dofadr[self.joint_ids]
        self.actuators = np.array([self.model.actuator(n).id for n in JOINTS])
        self.mapping = JointMapping(self.model.jnt_range[self.joint_ids])
        self.renderer = None
        self.option = mujoco.MjvOption()
        self.option.geomgroup[3] = 0
        self.initial_qpos = self.model.qpos0.copy()
        self.reset()

    def reset(self):
        self.mj.mj_resetData(self.model, self.data)
        self.data.qpos[:] = self.initial_qpos
        self.circle_max_height = .014
        self.set_pose(np.array([0, -95, 90, 55, 0, 20]))

    def set_pose(self, state):
        q = self.mapping.to_sim(state)
        self.data.qpos[self.qadr] = q
        self.data.qvel[self.dadr] = 0
        self.data.ctrl[self.actuators] = q
        self.mj.mj_forward(self.model, self.data)

    def step(self, state, seconds=1 / 30):
        self.data.ctrl[self.actuators] = self.mapping.to_sim(state)
        self.mj.mj_step(self.model, self.data, nstep=max(1, round(seconds / self.model.opt.timestep)))
        self.circle_max_height = max(self.circle_max_height, self.data.body('piece_circle').xpos[2])
        if not np.isfinite(self.data.qpos).all():
            raise RuntimeError('La simulation physique est devenue instable : réinitialisez la scène.')

    def state(self):
        return self.mapping.to_robot(self.data.qpos[self.qadr])

    def circle_status(self):
        position = self.data.body('piece_circle').xpos
        lifted = self.circle_max_height > .05
        deposited = lifted and np.all(np.abs(position[:2] - [.24, .06]) < .055) and position[2] < .025
        return {'position': position.tolist(), 'max_height': self.circle_max_height,
                'lifted': bool(lifted), 'deposited': bool(deposited)}

    def render(self, camera='ensemble'):
        if self.renderer is None:
            self.renderer = self.mj.Renderer(self.model, width=640, height=360)
        self.renderer.update_scene(self.data, camera=camera, scene_option=self.option)
        return self.renderer.render().copy()

    def close(self):
        if self.renderer is not None:
            self.renderer.close()
