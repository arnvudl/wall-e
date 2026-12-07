// frame(t): everything the scene shows at time t (seconds), as frozen data. Pure: same t, same answer, in any order.
import { clamp, ease, solveArm } from './kinematics.js';
import { cameraAt } from './director.js';
import {
  BELT_END, BELT_SPEED, BELT_START, CELL, CHAPTERS, CYCLE, KIND_COLOR, KIND_LABEL, PICK_X, PIECE_Y, ROMO, ROMO_START, SO101, SPACING, TRASH, TRAY,
  beltInLoop, conformOf, kindOf, romoOpening, romoTip, so101Opening, so101Tip,
} from './timeline.js';

export const DURATION = CYCLE;            // one loop; the page repeats it. A longer film would just call frame(t) for larger t.
const freeze = Object.freeze;
const ramp = (t, a, b) => clamp((t - a) / (b - a), 0, 1);

function pieceAt(n, t, beltTravel) {
  const kind = kindOf(n);
  const conform = conformOf(n);
  const tn = t - n * CYCLE;                                   // time since the loop of piece n started
  const u = tn - ROMO_START;                                  // time since Romo started on piece n
  const base = { id: n, kind, color: KIND_COLOR[kind], conform, rotY: 0, scale: 1 };
  if (tn < 5.4) {
    const x = PICK_X - 3 * BELT_SPEED + beltTravel - n * SPACING;
    return { ...base, pos: [x, PIECE_Y, 0], scale: clamp((x - BELT_START) / 0.7, 0, 1), rotY: n * 0.9 };
  }
  if (tn < 8.2) {
    const tip = so101Tip(tn, conform);
    return { ...base, pos: [tip[0], tip[1] - 0.01, tip[2]], rotY: n * 0.9 };
  }
  const tip = so101Tip(8.2, conform);
  if (!conform) {                                             // dropped into the bin
    const k = ramp(tn, 8.2, 8.7);
    if (tn > 8.8) return null;
    return { ...base, pos: [TRASH[0], tip[1] - k * (tip[1] + 0.5), TRASH[2]], rotY: n * 0.9 };
  }
  if (u < 2.1) {
    const k = ramp(tn, 8.2, 8.5);
    return { ...base, pos: [CELL[0], tip[1] - k * (tip[1] - PIECE_Y), CELL[2]], rotY: n * 0.9 };
  }
  if (u < 4.6) {
    const r = romoTip(u);
    return { ...base, pos: [r[0], r[1] - 0.01, r[2]], rotY: n * 0.9 };
  }
  if (u > 7.4) return null;
  const k = ramp(u, 4.6, 4.9);
  const r = romoTip(4.6);
  return { ...base, pos: [TRAY[0], r[1] - k * (r[1] - PIECE_Y), TRAY[2]], scale: 1 - ramp(u, 6.6, 7.4), rotY: n * 0.9 };
}

function armPose(arm, tip, opening) {
  const s = solveArm(arm, tip);
  return freeze({ pan: s.pan, a1: s.a1, a2: s.a2, grip: opening, tip: freeze([...tip]), reach: s.reach, clamped: s.clamped });
}

function scanAt(c, ph) {
  const kind = kindOf(c);
  const opacity = ramp(ph, 2.7, 3.2) * (1 - ramp(ph, 5.0, 5.6));
  const k = ease(ramp(ph, 3.0, 4.4));
  return freeze({
    opacity, size: 1.55 - 1.13 * k, sweep: ramp(ph, 3.0, 4.1), locked: ph >= 4.4, x: PICK_X,
    label: ph >= 4.1 ? `${KIND_LABEL[kind].toUpperCase()} · ${conformOf(c) ? 'CONFORME' : 'NON CONFORME'}` : (ph >= 3.0 ? 'RECHERCHE…' : ''),
  });
}

/** @param {number} t seconds  @param {{camera?: 'wide'|'cinematic'}} [options] */
export function frame(t, options = {}) {
  if (typeof t !== 'number' || !Number.isFinite(t)) throw new RangeError('frame(t): t doit être un nombre fini (secondes).');
  const time = Math.max(0, t);
  const c = Math.floor(time / CYCLE);
  const ph = time - c * CYCLE;
  const beltTravel = c * SPACING + beltInLoop(ph);

  const pieces = [];
  for (let n = Math.max(0, c - 1); n <= c + 4; n += 1) {
    const p = pieceAt(n, time, beltTravel);
    if (p && p.scale > 0 && (p.pos[0] <= BELT_END + 6)) pieces.push(freeze({ ...p, pos: freeze(p.pos) }));
  }

  const cc = conformOf(c);
  const so101 = armPose(SO101, so101Tip(ph, cc), so101Opening(ph));

  // Romo works on the piece of this loop after 9.6 s, and finishes the previous piece during the first seconds.
  const romoPiece = ph >= ROMO_START ? c : c - 1;
  const romoU = time - (romoPiece * CYCLE + ROMO_START);
  const romoActive = romoPiece >= 0 && conformOf(romoPiece);
  const romo = armPose(ROMO, romoActive ? romoTip(romoU) : romoTip(0), romoActive ? romoOpening(romoU) : 1);

  const chapter = CHAPTERS.find((x) => ph >= x.from && ph < x.to) ?? CHAPTERS[0];
  const sway = Math.sin(time * 0.11);
  return freeze({
    t: time, cycle: c, phase: ph,
    belt: freeze({ travel: beltTravel }),
    pieces: freeze(pieces),
    so101, romo,
    scan: scanAt(c, ph),
    chapter,
    camera: options.camera === 'cinematic' ? cameraAt(ph) : freeze({ pos: freeze([6.2 + sway * 1.2, 9.6, 14.6 + Math.cos(time * 0.07) * 0.5]), target: freeze([1.1, 0.2, 2.6]), shot: 'Plan large' }),
  });
}
