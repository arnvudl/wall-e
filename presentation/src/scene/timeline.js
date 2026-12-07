// The cell is a loop of CYCLE seconds, one piece per loop. Everything below is derived from `t`, never accumulated.
import { along, alongValue } from './kinematics.js';

export const CYCLE = 14;                     // s per piece
export const SPACING = 2.4;                  // distance between pieces on the belt (scene units; 1 unit is about 10 cm)
export const BELT_SPEED = SPACING / 6;       // the belt runs 6 s per loop, so exactly one spacing
export const BELT_RUN = Object.freeze([[0, 3], [11, 14]]);
export const PICK_X = 0;                     // where the camera and SO-101 take the piece
export const BELT_START = -5.4;
export const BELT_END = 3.4;
export const PIECE_Y = 0.06;

export const SO101 = Object.freeze({ base: Object.freeze([0, 2.0]), shoulderH: 0.62, l1: 1.14, l2: 1.35, toolLen: 0.85 });
export const ROMO = Object.freeze({ base: Object.freeze([4.4, 3.6]), shoulderH: 0.9, l1: 1.75, l2: 2.05, toolLen: 0.95 });
export const CELL = Object.freeze([1.5, 0, 3.2]);          // exchange square
export const TRASH = Object.freeze([-1.7, 0, 3.1]);
export const TRAY = Object.freeze([3.4, 0, 5.9]);          // where Romo puts the piece

export const KINDS = Object.freeze(['star', 'triangle', 'hexagon', 'circle']);
export const KIND_LABEL = Object.freeze({ star: 'Étoile', triangle: 'Triangle', hexagon: 'Hexagone', circle: 'Cercle' });
export const KIND_COLOR = Object.freeze({ star: '#3ddc7a', triangle: '#ffb020', hexagon: '#4aa3ff', circle: '#ff4d3d' });
export const kindOf = (n) => KINDS[n % 4];
export const conformOf = (n) => n % 5 !== 4;                 // one piece in five is out of tolerance

const pt = (t, p) => ({ t, p });
const val = (t, v) => ({ t, v });

export const SO101_REST = Object.freeze([1.0, 0.65, 1.35]);
export const ROMO_REST = Object.freeze([4.9, 1.7, 4.9]);

/** SO-101 gripper-tip path, in seconds since the piece reached the pick point's loop start. */
export function so101Path(conform) {
  const dest = conform ? CELL : TRASH;
  const low = conform ? 0.34 : 0.9;
  return [
    pt(3.0, SO101_REST), pt(4.4, [PICK_X, 0.65, 0]), pt(5.0, [PICK_X, 0.07, 0]), pt(5.4, [PICK_X, 0.07, 0]),
    pt(6.0, [PICK_X, 0.65, 0]), pt(7.6, [dest[0], 0.65, dest[2]]), pt(8.2, [dest[0], low, dest[2]]), pt(8.5, [dest[0], low, dest[2]]),
    pt(9.1, [dest[0], 0.65, dest[2]]), pt(10.5, SO101_REST),
  ];
}
export const so101Grip = [val(0, 1), val(5.0, 1), val(5.4, 0.35), val(8.2, 0.35), val(8.5, 1)];

/** Romo path, `u` seconds after it starts (9.6 s into the loop of the piece it takes). */
export const ROMO_START = 9.6;
export const romoPath = [
  pt(0, ROMO_REST), pt(1.2, [CELL[0], 1.25, CELL[2]]), pt(1.8, [CELL[0], 0.07, CELL[2]]), pt(2.1, [CELL[0], 0.07, CELL[2]]),
  pt(2.7, [CELL[0], 1.3, CELL[2]]), pt(4.0, [TRAY[0], 1.3, TRAY[2]]), pt(4.6, [TRAY[0], 0.3, TRAY[2]]), pt(4.9, [TRAY[0], 0.3, TRAY[2]]),
  pt(5.5, [TRAY[0], 1.3, TRAY[2]]), pt(8.0, ROMO_REST),
];
export const romoGrip = [val(0, 1), val(1.8, 1), val(2.1, 0.35), val(4.6, 0.35), val(4.9, 1)];

export const so101Tip = (tn, conform) => along(so101Path(conform), tn);
export const romoTip = (u) => along(romoPath, u);
export const so101Opening = (tn) => alongValue(so101Grip, tn);
export const romoOpening = (u) => alongValue(romoGrip, u);

/** Belt travel inside one loop (in distance units): runs, stops, runs again. */
export function beltInLoop(phase) {
  let d = 0;
  for (const [a, b] of BELT_RUN) d += BELT_SPEED * Math.max(0, Math.min(phase, b) - a);
  return d;
}

export const CHAPTERS = Object.freeze([
  Object.freeze({ id: 'arrive', from: 0, to: 3, title: 'Les pièces arrivent', text: 'Le tapis amène les pièces, une par une.' }),
  Object.freeze({ id: 'see', from: 3, to: 4.6, title: 'La caméra cherche', text: 'Elle repère la pièce, sa forme et si elle est conforme.' }),
  Object.freeze({ id: 'take', from: 4.6, to: 6.2, title: 'SO-101 la prend', text: 'Le bras descend, serre la pièce et la soulève, sans aide.' }),
  Object.freeze({ id: 'place', from: 6.2, to: 9.6, title: 'Il la dépose', text: 'Pièce conforme : zone d’échange. Sinon : poubelle.' }),
  Object.freeze({ id: 'romo', from: 9.6, to: 14, title: 'Romo la reprend', text: 'Le bras Stäubli prend la pièce dans la zone d’échange.' }),
]);
