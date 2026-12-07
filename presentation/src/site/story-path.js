// "Notre histoire", the S: pure geometry (no DOM), so it can be tested. Nodes are the centres of the six steps, left then right then left...
// The line comes down to the first node and crosses to the next one in a smooth S (vertical tangent at each node), and stops on the last node.
export const NODE_X = Object.freeze([0.31, 0.69]);              // share of the width where the line meets a left step, a right step

/** Node positions from the width and the y of each step's title. */
export const nodesFor = (width, ys) => ys.map((y, i) => [width * NODE_X[i % 2], y]);

/** SVG path through the nodes, from the top of the block down to the last node. */
export function snakePath(nodes) {
  const f = (v) => Number(v.toFixed(1));
  const [x0, y0] = nodes[0];
  let d = `M ${f(x0)} 0 L ${f(x0)} ${f(y0)}`;
  for (let i = 1; i < nodes.length; i += 1) {
    const [xa, ya] = nodes[i - 1]; const [xb, yb] = nodes[i]; const k = (yb - ya) * 0.55;
    d += ` C ${f(xa)} ${f(ya + k)} ${f(xb)} ${f(yb - k)} ${f(xb)} ${f(yb)}`;
  }
  return d;                                            // the line ends on the last node (it comes from the top, it does not run on after the last step)
}

/** Length of path to draw so that its tip is at height y: the path only goes down, so a binary search on the real path is enough. */
export function lengthAtY(pointAt, total, y) {
  let [lo, hi] = [0, total];
  for (let i = 0; i < 28; i += 1) { const mid = (lo + hi) / 2; if (pointAt(mid).y < y) lo = mid; else hi = mid; }
  return (lo + hi) / 2;
}
