/* Start-up screen: a canvas that cycles three short scenes (particle ring, arm schematic, detection scan) over a dotted
   terrain, while /api/status says what is still loading. Light on purpose: one 2D canvas, 30 images/s, and it is
   destroyed as soon as the cell is ready, so the arm's CPU is never shared with it for long. */
(function () {
  'use strict';
  const ACCENT = '255,106,26', SCENE_S = 3.6, FRAME_MS = 1000 / 30, MIN_SHOWN_MS = 1800, SKIP_AFTER_MS = 60000;
  const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const root = document.getElementById('loader'), canvas = document.getElementById('loaderCanvas');
  if (!root || !canvas) return;
  const g = canvas.getContext('2d');
  let w = 0, h = 0, dpr = 1;
  function resize() {
    dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    w = window.innerWidth; h = window.innerHeight;
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  resize(); window.addEventListener('resize', resize);

  // Deterministic pseudo-random numbers: the same picture every start, no per-frame allocation.
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const RING = Array.from({length: 2200}, () => ({a: rnd() * 6.2832, r: (rnd() + rnd() + rnd() - 1.5) * 0.09, s: 0.5 + rnd(), k: rnd()}));
  const dot = (x, y, s, a, c) => { g.fillStyle = `rgba(${c},${a})`; g.fillRect(x - s / 2, y - s / 2, s, s); };

  function terrain(t) {                       // orange dotted landscape, perspective, bottom third
    const rows = 22, cols = 70, horizon = h * 0.66;
    for (let j = 0; j < rows; j++) {
      const z = (j + (t * 0.6) % 1) / rows, y = horizon + (h - horizon) * z * z;
      for (let i = 0; i < cols; i++) {
        const x = w * 0.5 + (i / cols - 0.5) * w * (0.35 + 2.1 * z);
        const lift = Math.sin(i * 0.55 + t * 0.9 + j * 0.3) * 14 * z + Math.sin(i * 0.17 - t * 0.5) * 22 * z;
        dot(x, y - lift, 1 + 1.6 * z, 0.15 + 0.55 * z, ACCENT);
      }
    }
  }
  function ring(t, a) {
    const cx = w / 2, cy = h * 0.42, R = Math.min(w, h) * 0.22;
    for (const p of RING) {
      const ang = p.a + t * 0.25 * p.s, rad = R * (1 + p.r * 2.4 * (0.6 + 0.4 * Math.sin(t + p.k * 9)));
      dot(cx + Math.cos(ang) * rad, cy + Math.sin(ang) * rad * 0.96, 1.5 + p.k * 1.6, a * (0.45 + 0.55 * p.k), '255,255,255');
    }
  }
  function arm(t, a) {                        // planar 3-link arm drawn as a technical schematic with leader labels
    const cx = w / 2 - Math.min(w, h) * 0.05, cy = h * 0.58, L = Math.min(w, h) * 0.2;
    const a1 = -1.15 + Math.sin(t * 0.9) * 0.35, a2 = 1.3 + Math.sin(t * 1.3) * 0.4, a3 = 0.4 + Math.sin(t * 1.7) * 0.5;
    const p1 = [cx + Math.cos(a1) * L, cy + Math.sin(a1) * L], p2 = [p1[0] + Math.cos(a1 + a2) * L * 0.9, p1[1] + Math.sin(a1 + a2) * L * 0.9];
    const p3 = [p2[0] + Math.cos(a1 + a2 + a3) * L * 0.45, p2[1] + Math.sin(a1 + a2 + a3) * L * 0.45];
    g.lineCap = 'round'; g.strokeStyle = `rgba(255,255,255,${a * 0.9})`; g.lineWidth = 2;
    g.strokeRect(cx - L * 0.4, cy, L * 0.8, 10); g.strokeRect(cx - L * 0.18, cy - 14, L * 0.36, 14);
    g.beginPath(); g.moveTo(cx, cy - 14); g.lineTo(...p1); g.lineTo(...p2); g.lineTo(...p3); g.stroke();
    g.lineWidth = 1;
    for (const [i, [x, y]] of [[0, [cx, cy - 14]], [1, p1], [2, p2], [3, p3]]) { g.beginPath(); g.arc(x, y, 7 - i, 0, 6.2832); g.stroke(); }
    const tag = (p, dx, dy, text) => {
      g.strokeStyle = `rgba(${ACCENT},${a})`; g.beginPath(); g.moveTo(p[0], p[1]); g.lineTo(p[0] + dx, p[1] + dy); g.lineTo(p[0] + dx + Math.sign(dx) * 28, p[1] + dy); g.stroke();
      g.fillStyle = `rgba(255,255,255,${a})`; g.font = '11px ui-monospace,Consolas,monospace'; g.textAlign = dx > 0 ? 'left' : 'right';
      g.fillText(text, p[0] + dx + Math.sign(dx) * 34, p[1] + dy + 4);
    };
    tag(p1, -60, -34, 'SHOULDER'); tag(p2, 70, -50, 'ELBOW'); tag(p3, 80, 30, 'GRIPPER');
  }
  function scan(t, a) {                       // dot grid, a hidden star, a bracket that closes on it: "the film looking for the piece"
    const cols = 34, rows = 20, gap = Math.min(w / 56, h / 34), gw = (cols - 1) * gap, gh = (rows - 1) * gap, ox = w / 2 - gw / 2, oy = h * 0.42 - gh / 2;
    const star = (x, y) => { const dx = x - 0.5, dy = y - 0.5, r = Math.hypot(dx, dy), th = Math.atan2(dy, dx); return r < 0.2 + 0.1 * Math.cos(5 * (th + 1.5708)); };
    const sweep = (t % SCENE_S) / SCENE_S, close = Math.min(1, Math.max(0, (sweep - 0.25) / 0.45));
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
      const u = i / (cols - 1), v = j / (rows - 1), lit = star(u, v) && close > 0.5, near = Math.abs(u - sweep * 1.3 + 0.1) < 0.04;
      dot(ox + i * gap, oy + j * gap, lit ? 4 : 2, a * (lit ? 0.95 : near ? 0.8 : 0.3), lit || near ? ACCENT : '255,255,255');
    }
    const e = 1 - close, bx = ox + gw * 0.3 - e * gw * 0.3, by = oy + gh * 0.28 - e * gh * 0.28, bw = gw * 0.4 + e * gw * 0.6, bh = gh * 0.44 + e * gh * 0.56, c = 14;
    g.strokeStyle = `rgba(${ACCENT},${a})`; g.lineWidth = 2; g.beginPath();
    for (const [x, y, sx, sy] of [[bx, by, 1, 1], [bx + bw, by, -1, 1], [bx, by + bh, 1, -1], [bx + bw, by + bh, -1, -1]]) { g.moveTo(x + sx * c, y); g.lineTo(x, y); g.lineTo(x, y + sy * c); }
    g.stroke();
    g.fillStyle = `rgba(${ACCENT},${a})`; g.font = '12px ui-monospace,Consolas,monospace'; g.textAlign = 'left';
    g.fillText(close > 0.9 ? 'DETECTED · ÉTOILE · 98 %' : 'SCANNING…', bx, by - 8);
  }
  const SCENES = [ring, arm, scan];

  function frame(t) {
    g.clearRect(0, 0, w, h);
    t = Math.max(0, t);                          // the first animation frame can be stamped just before `started`
    const k = Math.floor(t / SCENE_S) % SCENES.length, local = t % SCENE_S;
    const alpha = Math.max(0, Math.min(1, local / 0.5, (SCENE_S - local) / 0.5));
    terrain(t); SCENES[k](t, alpha);
  }

  // --- progress ----------------------------------------------------------------------------------------------------
  const list = document.getElementById('loaderSteps'), bar = document.getElementById('loaderBar'), pct = document.getElementById('loaderPct'), cap = document.getElementById('loaderCaption');
  const started = performance.now();
  let shown = 0, target = 0, raf = 0, last = 0, finished = false, timer = 0;
  function paintSteps(steps) {
    if (!steps.length) return;
    const firstOpen = steps.findIndex(s => !s.done);
    list.replaceChildren(...steps.map((s, i) => {
      const li = document.createElement('li'); li.textContent = s.label;
      li.className = s.done ? 'done' : i === firstOpen ? 'current' : ''; return li;
    }));
    target = Math.round(100 * steps.filter(s => s.done).length / steps.length);
    cap.textContent = firstOpen < 0 ? 'Prêt' : 'Chargement : ' + steps[firstOpen].label.toLowerCase();
  }
  function paintPct() { bar.style.width = shown + '%'; pct.textContent = Math.round(shown) + '%'; }
  function loop(now) {
    raf = requestAnimationFrame(loop);
    if (now - last < FRAME_MS) return;
    last = now; shown += (target - shown) * 0.12; paintPct(); frame((now - started) / 1000);
  }
  function finish() {
    if (finished) return; finished = true; clearTimeout(timer);
    shown = 100; paintPct(); cap.textContent = 'Prêt';
    root.classList.add('done');
    setTimeout(() => { cancelAnimationFrame(raf); window.removeEventListener('resize', resize); root.remove(); document.body.classList.add('ready'); }, 700);
  }
  const skip = document.getElementById('loaderSkip');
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
  if (reduced) { frame(1.5); paintPct(); } else raf = requestAnimationFrame(loop);
  poll();
  window.WallELoader = Object.freeze({finish});
})();
