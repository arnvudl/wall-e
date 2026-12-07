// Real SO-101 kinematics from the URDF joint table (so101-chain.js). Pure maths: no Three.js, no clock, no randomness.
// Frame: URDF (metres), x forward, y left, z up. wrist_roll stays at 0.
import { makeChain, sceneToArm } from './chain-ik.js';
import { SO101_CHAIN } from './so101-chain.js';

const by = Object.fromEntries(SO101_CHAIN.map((j) => [j.name, j]));
export const ARM_JOINTS = Object.freeze(['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex']);
const chain = makeChain({
  joints: ['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll'].map((n) => by[n]),
  solved: ARM_JOINTS, tipJoint: by.gripper_frame_joint, wristAfter: 'wrist_roll',
  panSign: -1,                                                     // the URDF pan axis points down (rpy pi about x): a positive angle turns clockwise
  panOriginX: by.shoulder_pan.xyz[0],
  seeds: [[0.2, 0.9, 0.5], [-0.6, 0.6, 1.2], [0.5, -0.2, 1.0], [-0.2, 1.4, -0.4], [0.9, -0.9, 1.2]],
  dirWeight: 0.002,                                                // position first, tool direction second
});
export const LIMITS = chain.limits;
export const forward = chain.forward;
export const solveReal = chain.solve;
export const sceneToUrdf = sceneToArm;
