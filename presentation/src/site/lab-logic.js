// Pure calculations behind the things a visitor can play with. Same rules as the robot code.
const HUES = { orange: 14, jaune: 28, vert: 82, rouge: 0 };          // target/conformity.py, OpenCV hue 0-179

export function familyOfHue(hue) {
  const [name, d] = Object.entries(HUES).map(([n, ref]) => [n, Math.min(Math.abs(hue - ref), 180 - Math.abs(hue - ref))])
    .sort((a, b) => a[1] - b[1])[0];
  return d <= 9 ? name : 'inconnue';
}

// target/translator.py: degree-2 polynomial, same column order
export function translate({ centre_m, scale_m, coefficients }, x, y) {
  const u = (x - centre_m[0]) / scale_m[0], v = (y - centre_m[1]) / scale_m[1];
  const f = [1, v, u, v * v, u * v, u * u];
  return coefficients[0].map((_, j) => f.reduce((s, value, i) => s + value * coefficients[i][j], 0));
}

// LeRobot asks for the next chunk when the queue holds at most `threshold` of a chunk (times in ms)
export function queueRun(delay, chunk = 50, threshold = 0.7, hz = 30) {
  const left = Math.floor(chunk * threshold);
  const askAt = Math.round((chunk - left) * 1000 / hz);
  const wait = Math.max(0, Math.round(delay - left * 1000 / hz));
  return { askAt, left, wait };
}

// where a training step sits on the test curve [[step, loss]]
export function curveVerdict(points, step) {
  const best = points.reduce((a, b) => (b[1] < a[1] ? b : a))[0];
  return step === best ? 'meilleur' : step < best ? 'apprend' : 'coeur';
}

/** The value of a slider that plays by itself: from min to max in `period` ms, `hold` ms on the last value, then again. */
export function sweep(elapsed, { min, max, step = 1, period, hold = 0 }) {
  const k = Math.min(1, (elapsed % (period + hold)) / period);
  return Math.min(max, min + Math.round((k * (max - min)) / step) * step);
}

/** Where the piece of the translator goes by itself: [left-right, bottom-top], 0 to 100. */
export const wander = (ms) => [Math.round(50 + 42 * Math.cos(ms / 2600)), Math.round(50 + 42 * Math.sin(ms / 1700))];

export const nearest = (list, value) => list.reduce((best, v, i) => (Math.abs(v - value) < Math.abs(list[best] - value) ? i : best), 0);

export const gestureWords = (tick, grasp, release) => (tick < grasp ? 'Il s’approche' : tick < release ? 'Il tient la pièce' : 'Il l’a posée');

/** Is the arm waiting at this moment of a packet? 50 orders at 30 per second, then a hole until the model answers. */
export function stalled(ms, delay) {
  const played = 50000 / 30;
  return ms % (played + queueRun(delay).wait) > played;
}
