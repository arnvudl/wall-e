/* Start-up screen: a robot hand and a human hand, drawn in ASCII characters, reach toward each other around a glowing
   core. The gap closes as the cell loads (the hands touch at 100 %). /api/status says what is still loading.
   Light on purpose: one small mask canvas, 24 images/s, destroyed as soon as the cell is ready, so the arm's CPU is
   never shared with it for long. */
(function () {
  'use strict';
  const FRAME_MS = 1000 / 24, MIN_SHOWN_MS = 1800, SKIP_AFTER_MS = 60000, HOLD_MS = 1100;
  const RAMP = ' .·:-=+*xX#%@';
  const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const root = document.getElementById('loader'), canvas = document.getElementById('loaderCanvas');
  if (!root || !canvas) return;
  const g = canvas.getContext('2d');
  const mask = document.createElement('canvas'), m = mask.getContext('2d', {willReadFrequently: true});
  let w = 0, h = 0, cw = 7, ch = 12, cols = 0, rows = 0, fs = 12;

  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    w = window.innerWidth; h = window.innerHeight;
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);   // (this resets the context: set it up after)
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    fs = Math.max(8, Math.min(12, Math.round(w / 125)));
    g.font = `${fs}px ui-monospace,"Cascadia Mono",Consolas,monospace`; g.textBaseline = 'top';
    cw = g.measureText('M').width; ch = fs;
    cols = Math.ceil(w / cw); rows = Math.ceil(h / ch);
    mask.width = cols; mask.height = rows;
  }
  resize(); window.addEventListener('resize', resize);

  // Colours by density bucket: robot (cold grey), human (warm), core (violet to orange).
  const ROBOT = Array.from({length: 8}, (_, i) => { const l = 90 + i * 24; return `rgb(${l},${l},${l + 6})`; });
  const HUMAN = Array.from({length: 8}, (_, i) => `rgb(${150 + i * 14},${95 + i * 12},${70 + i * 9})`);
  const CORE = Array.from({length: 12}, (_, i) => `rgb(${Math.round(150 + i * 9)},${Math.round(90 + i * 4)},${Math.round(255 - i * 17)})`);

  // --- the hands, in unit coordinates (1 = S, wrist at the origin, fingers toward +x) -----------------------------------
  const FINGERS = [   // base, length, first angle, bends of the next two joints: index points at the other hand, the rest curl
    {x: 0.50, y: -0.15, len: 0.62, a: -0.06, b: [0.04, 0.04]},
    {x: 0.52, y: -0.05, len: 0.64, a: 0.05, b: [0.30, 0.45]},
    {x: 0.50, y: 0.05, len: 0.58, a: 0.16, b: [0.45, 0.55]},
    {x: 0.46, y: 0.15, len: 0.46, a: 0.28, b: [0.50, 0.60]}];
  const HUMAN_CURL = [[-0.04, 0.03, 0.03], [0.05, 0.16, 0.20], [0.14, 0.24, 0.26], [0.24, 0.30, 0.30]];   // a hand that relaxes more
  const SPLIT = [0.45, 0.30, 0.25];

  function chain(ctx, base, len, a0, bends, width, robot) {
    let [x, y] = base, a = a0;
    ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    for (let i = 0; i < 3; i++) {
      const l = len * SPLIT[i], nx = x + Math.cos(a) * l, ny = y + Math.sin(a) * l;
      ctx.lineWidth = width * (1 - i * 0.12);
      ctx.beginPath();
      if (robot) { const gap = 0.018; ctx.moveTo(x + Math.cos(a) * gap, y + Math.sin(a) * gap); ctx.lineTo(nx - Math.cos(a) * gap, ny - Math.sin(a) * gap); }   // a gap at each joint: it looks jointed
      else { ctx.moveTo(x, y); ctx.lineTo(nx, ny); }
      ctx.stroke();
      x = nx; y = ny; a += bends[i] ?? 0;
    }
  }

  function hand(color, ox, oy, dir, flip, rot, S, t, robot) {
    m.save();
    m.translate(ox, oy); m.rotate(rot); m.scale(dir * S, flip * S);
    const grad = m.createLinearGradient(-0.9, 0, 1.1, 0);                       // dark at the wrist, bright at the fingertips
    for (const [at, level] of [[0, 55], [0.5, 150], [1, 255]]) grad.addColorStop(at, `rgb(${color === 'r' ? level : 0},${color === 'g' ? level : 0},0)`);
    m.strokeStyle = m.fillStyle = grad;
    const wob = Math.sin(t * 1.7 + (robot ? 0 : 2)) * 0.03, w1 = robot ? 0.058 : 0.066;
    // forearm and palm
    m.lineCap = 'round'; m.lineWidth = robot ? 0.2 : 0.23; m.beginPath(); m.moveTo(-0.9, 0); m.lineTo(-0.02, 0); m.stroke();
    m.beginPath(); m.moveTo(0, -0.16); m.lineTo(0.5, -0.19); m.lineTo(0.5, 0.17); m.lineTo(0.05, 0.18); m.closePath(); m.fill();
    if (robot) { m.lineWidth = 0.012; m.strokeStyle = '#000'; m.beginPath(); m.moveTo(0.05, -0.04); m.lineTo(0.5, -0.05); m.moveTo(0.06, 0.07); m.lineTo(0.5, 0.06); m.stroke(); m.strokeStyle = grad; }
    FINGERS.forEach((f, i) => {
      const curl = robot ? [f.a, f.b[0], f.b[1]] : HUMAN_CURL[i];
      chain(m, [f.x, f.y], f.len, curl[0] + (i ? wob * (i + 1) : wob * 0.4), [curl[1], curl[2]], w1, robot);
    });
    chain(m, [0.16, 0.16], 0.36, 0.95 + wob, [-0.35, -0.2], w1 * 1.1, robot);   // thumb
    m.restore();
  }

  function core(cx, cy, r, t, burst) {
    const spin = t * 0.9, tilt = 0.6 + Math.sin(t * 0.5) * 0.25;
    const V = []; for (const x of [-1, 1]) for (const y of [-1, 1]) for (const z of [-1, 1]) {
      let a = x * Math.cos(spin) + z * Math.sin(spin), b = -x * Math.sin(spin) + z * Math.cos(spin);
      V.push([cx + a * r, cy + (y * Math.cos(tilt) - b * Math.sin(tilt)) * r]);
    }
    m.save(); m.strokeStyle = '#00f'; m.fillStyle = '#00f'; m.lineCap = 'round'; m.lineWidth = Math.max(1.5, r * 0.09);
    m.beginPath();
    for (let i = 0; i < 8; i++) for (const bit of [1, 2, 4]) if (!(i & bit)) { m.moveTo(V[i][0], V[i][1]); m.lineTo(V[i | bit][0], V[i | bit][1]); }
    m.stroke();
    m.beginPath(); m.arc(cx, cy, r * (0.2 + 0.07 * Math.sin(t * 5)), 0, 6.2832); m.fill();              // the pulsing heart
    if (burst > 0) { m.lineWidth = Math.max(2, r * 0.2) * (1 - burst * 0.6); m.beginPath(); m.arc(cx, cy, r * (1.2 + burst * 4), 0, 6.2832); m.stroke(); }
    m.restore();
  }

  const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map(v => (v + 0.5) / 16);
  let seed = 11; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;

  function frame(t, progress, burst) {
    const S = Math.min(w * 0.36, h * 0.34), cx = w / 2, cy = h * 0.5;
    const ease = 1 - Math.pow(1 - Math.min(1, progress), 2), gap = S * (0.95 - 0.81 * ease);        // half-gap between the two fingertips
    const tip = 1.18 * S;                                                                          // wrist to fingertip
    m.setTransform(1, 0, 0, 1, 0, 0); m.clearRect(0, 0, cols, rows);
    m.setTransform(1 / cw, 0, 0, 1 / ch, 0, 0); m.globalCompositeOperation = 'lighter';
    hand('r', cx - gap - tip, cy - 0.10 * S + Math.sin(t) * 0.01 * S, 1, 1, 0.10, S, t, true);
    hand('g', cx + gap + tip, cy + 0.10 * S + Math.sin(t + 1) * 0.01 * S, -1, -1, 0.10, S, t, false);
    core(cx, cy, S * 0.17 * (0.75 + 0.25 * ease), t, burst);
    m.globalCompositeOperation = 'source-over';
    const data = m.getImageData(0, 0, cols, rows).data;

    g.clearRect(0, 0, w, h);
    const glow = g.createRadialGradient(cx, cy, 0, cx, cy, S * (0.5 + 0.9 * burst));
    glow.addColorStop(0, `rgba(190,110,255,${0.16 + 0.28 * ease + 0.4 * burst})`); glow.addColorStop(0.5, `rgba(255,106,26,${0.05 + 0.1 * ease + 0.2 * burst})`); glow.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = glow; g.fillRect(0, 0, w, h);
    let last = '';
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
      const k = (j * cols + i) * 4, r = data[k], gr = data[k + 1], b = data[k + 2], d = Math.max(r, gr, b);
      if (d < 24) continue;
      let idx = Math.min(RAMP.length - 1, Math.max(1, Math.floor(d / 256 * RAMP.length + BAYER[(i & 3) + ((j & 3) << 2)] - 0.5)));   // ordered dither: the gradient reads as halftone
      if (rnd() < 0.012) idx = Math.max(1, Math.min(RAMP.length - 1, idx + (rnd() < 0.5 ? -2 : 2)));     // shimmer: some characters flicker
      let colour;
      if (b >= r && b >= gr) colour = CORE[Math.min(11, Math.floor(((i / cols) * 6 + (j / rows) * 6 + t * 2) % 12))];
      else if (r >= gr) colour = ROBOT[Math.min(7, Math.floor(d / 33))];
      else colour = HUMAN[Math.min(7, Math.floor(d / 33))];
      if (colour !== last) { g.fillStyle = colour; last = colour; }
      g.fillText(RAMP[idx], i * cw, j * ch);
    }
  }

  // --- progress ----------------------------------------------------------------------------------------------------
  const list = document.getElementById('loaderSteps'), bar = document.getElementById('loaderBar'), pct = document.getElementById('loaderPct'), cap = document.getElementById('loaderCaption');
  const skip = document.getElementById('loaderSkip');
  const started = performance.now();
  let shown = 0, target = 0, raf = 0, last = 0, finished = false, timer = 0, touchAt = 0;
  function paintSteps(steps) {
    if (!steps.length) return;
    const firstOpen = steps.findIndex(s => !s.done);
    list.replaceChildren(...steps.map((s, i) => {
      const li = document.createElement('li'); li.textContent = s.label;
      li.className = s.done ? 'done' : i === firstOpen ? 'current' : ''; return li;
    }));
    target = Math.round(100 * steps.filter(s => s.done).length / steps.length);
    cap.textContent = firstOpen < 0 ? 'Prêt' : 'Chargement : ' + steps[firstOpen].label.toLowerCase();
    if (reduced) { shown = target; paintPct(); frame(1.5, shown / 100, 0); }
  }
  function paintPct() { bar.style.width = shown + '%'; pct.textContent = Math.round(shown) + '%'; }
  function loop(now) {
    raf = requestAnimationFrame(loop);
    if (now - last < FRAME_MS) return;
    last = now; shown += (target - shown) * 0.1; if (finished) shown = 100; paintPct();
    const burst = touchAt ? Math.min(1, (now - touchAt) / HOLD_MS) : 0;
    frame(Math.max(0, (now - started) / 1000), shown / 100, burst);
  }
  function finish() {
    if (finished) return; finished = true; clearTimeout(timer);
    target = shown = 100; paintPct(); cap.textContent = 'Prêt'; touchAt = performance.now();
    if (reduced) frame(1.5, 1, 0.5);
    setTimeout(() => root.classList.add('done'), HOLD_MS * 0.7);
    setTimeout(() => { cancelAnimationFrame(raf); window.removeEventListener('resize', resize); root.remove(); document.body.classList.add('ready'); }, HOLD_MS * 0.7 + 700);
  }
  if (skip) { skip.onclick = finish; setTimeout(() => { if (!finished) { skip.hidden = false; cap.textContent = 'Le chargement est long : le modèle ne démarre peut-être pas.'; } }, SKIP_AFTER_MS); }
  async function poll() {
    let status = null;
    try { const r = await fetch('/api/status', {cache: 'no-store'}); if (r.ok) status = await r.json(); } catch (error) { /* server not up yet */ }
    if (status) {
      paintSteps(status.steps || []);
      if (status.ready) return setTimeout(finish, Math.max(0, MIN_SHOWN_MS - (performance.now() - started)));
    } else cap.textContent = 'En attente du serveur…';
    timer = setTimeout(poll, 600);
  }
  document.body.classList.add('loading');
  if (reduced) frame(1.5, 0.3, 0); else raf = requestAnimationFrame(loop);
  poll();
  window.WallELoader = Object.freeze({finish});
})();
