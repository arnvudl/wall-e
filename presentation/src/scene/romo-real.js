// Kinematics of the Stäubli arm (approximate TX2-40, see public/romo-NOTICE.txt). Pure maths, same solver as the SO-101.
import { makeChain, sceneToArm } from './chain-ik.js';
import { ROMO_CHAIN } from './romo-chain.js';

export const ROMO_TOOL = 0.08;                                    // m, simple two-finger gripper drawn at the flange
export const ROMO_ARM_JOINTS = Object.freeze(['joint_1', 'joint_2', 'joint_3', 'joint_5']);      // joints 4 and 6 stay at 0
const chain = makeChain({
  joints: ROMO_CHAIN,
  solved: ROMO_ARM_JOINTS, wristAfter: 'joint_5', tipOffset: [0, 0, ROMO_TOOL],
  panSign: 1, panOriginX: 0,
  seeds: [[0.9, 1.3, 0.8], [0.5, 1.9, 0.3], [1.3, 0.9, 1.2], [0.2, 1.2, 1.5], [1.0, 2.0, -0.2], [-0.5, 1.5, 1.8]],
  dirWeight: 0.002,
});
export const ROMO_LIMITS = chain.limits;
export const romoForward = chain.forward;
export const solveRomo = chain.solve;
export const sceneToRomo = sceneToArm;
