// The signature of the site: "La Création d'Adam" (Michelangelo, public domain) drawn as a dot matrix, hands and a good part of the two bodies.
// Left = Adam, the robot side (cold grey), right = God and his angels, the person side (warm). Between the fingertips, one terracotta dot: the relay.
// The map (public/art/adam-map.png, tools/make-adam.py) is a brightness grid cut out of a photo of the fresco; the gap between the
// fingertips is its middle column, so the picture stays 50/50 left and right.
// Plain canvas, one pass per frame, 30 images/s, stopped when off screen, one still frame with reduced motion.
const GAP_ROW = 72.7;                // row of the gap between the fingertips in the map (printed by tools/make-adam.py); its column is the middle one
const FRAME_MS = 1000 / 30;

export function mountAdam(canvas) {
  const hero = canvas.parentElement;
  const g = canvas.getContext('2d');
  const css = getComputedStyle(document.documentElement);
  const col = (n) => css.getPropertyValue(n).trim();           // colours come from tokens.css
  const accent = col('--accent-big'), ink = col('--accent-ink');             // halo: terracotta, bright one; dot and ring: the text terracotta
  const accentOff = `rgba(${[1, 3, 5].map((i) => parseInt(accent.slice(i, i + 2), 16)).join(',')},0)`;     // the same colour, fully transparent: no grey fringe in the gradient
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let cols = 0, rows = 0, gapCol = 0, map = null, w = 0, h = 0, pitch = 8, running = false, visible = true, t0 = 0, last = 0, raf = 0;

  const img = new Image();
  img.decoding = 'async';
  img.src = new URL('art/adam-map.png', document.baseURI).href;
  const ready = img.decode().then(() => {
    cols = img.naturalWidth; gapCol = cols / 2; rows = img.naturalHeight;
    const c = document.createElement('canvas'); c.width = cols; c.height = rows;
    const x = c.getContext('2d', { willReadFrequently: true });
    x.drawImage(img, 0, 0);
    const px = x.getImageData(0, 0, cols, rows).data;
    map = new Float32Array(cols * rows);
    for (let i = 0; i < map.length; i++) map[i] = px[i * 4] / 255;
  });

  function size() {
    const dpr = Math.min(devicePixelRatio || 1, 1.5);
    w = hero.clientWidth; h = hero.clientHeight;
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    pitch = Math.max(3, Math.min(w / (cols + 6 || 286), h / (rows + 2 || 156), 12));   // the drawing must fit the box it lives in
  }

  const ease = (k) => 1 - (1 - k) ** 3;

  function draw(now) {
    if (!map) return;
    const t = (now - t0) / 1000;
    const k = reduced ? 1 : Math.min(1, t / 2.6);
    const open = (1 - ease(k)) * 16 + (reduced ? 0 : Math.sin(t * 0.9) * 0.45);   // columns the hands are still apart; a small breath after
    const gx = w / 2, gy = h - (rows - GAP_ROW) * pitch;                         // the picture sits on the bottom of its box, the fingertips on the middle line
    const scan = reduced ? -9999 : (((t * 0.16) % 1.5) - 0.25) * w;                // a detection line crosses the picture
    g.clearRect(0, 0, w, h);

    const halo = g.createRadialGradient(gx, gy, 0, gx, gy, pitch * 16);
    const pulse = reduced ? 0.8 : 0.65 + 0.35 * Math.sin(t * 2.2);
    halo.addColorStop(0, accent); halo.addColorStop(1, accentOff);      // the colour is solid and fades by the global alpha, whatever its notation in tokens.css
    g.globalAlpha = 0.4 * pulse * (0.4 + 0.6 * k);
    g.fillStyle = halo; g.fillRect(gx - pitch * 16, gy - pitch * 16, pitch * 32, pitch * 32);
    g.globalAlpha = 1;

    const robot = new Path2D(), human = new Path2D(), hot = new Path2D();
    for (let j = 0; j < rows; j++) {
      const y = gy + (j - GAP_ROW) * pitch;
      if (y < -pitch || y > h + pitch) continue;
      for (let i = 0; i < cols; i++) {
        const v = map[j * cols + i];
        if (v < 0.05) continue;
        const left = i < gapCol;
        const x = gx + (i - gapCol + (left ? -open : open)) * pitch;
        if (x < -pitch || x > w + pitch) continue;
        let r = pitch * 0.5 * Math.pow(v, 0.85) * Math.min(1, i / (cols * 0.07), (cols - 1 - i) / (cols * 0.07), (rows - 1 - j) / (rows * 0.1));      // the edges fade out; the bottom is the waist
        if (!reduced) r *= 0.9 + 0.1 * Math.sin(t * 1.7 + i * 0.37 + j * 0.61);
        const near = Math.abs(x - scan);
        const path = near < pitch * 3 ? hot : left ? robot : human;
        if (near < pitch * 3) r *= 1.25;
        if (r < 0.4) continue;
        path.moveTo(x + r, y); path.arc(x, y, r, 0, 6.2832);
      }
    }
    g.fillStyle = col('--robot'); g.fill(robot);
    g.fillStyle = col('--human-art'); g.fill(human);
    g.fillStyle = ink; g.fill(hot);                                          // the scan line lights the dots in terracotta: white would vanish on the white page

    g.beginPath(); g.arc(gx, gy, pitch * (0.5 + 0.18 * pulse), 0, 6.2832); g.fillStyle = ink; g.fill();
    g.beginPath(); g.arc(gx, gy, pitch * (1.4 + 0.5 * pulse), 0, 6.2832); g.globalAlpha = 0.7 * pulse; g.strokeStyle = ink; g.lineWidth = 1; g.stroke(); g.globalAlpha = 1;
  }

  function loop(now) {
    raf = 0;
    if (!running || !visible) return;
    if (now - last >= FRAME_MS) { last = now; draw(now); }
    raf = requestAnimationFrame(loop);
  }
  function start() { if (reduced || running) return; running = true; if (!raf) raf = requestAnimationFrame(loop); }

  size();
  ready.then(() => { size(); t0 = performance.now(); draw(t0); start(); });
  new ResizeObserver(() => { size(); draw(performance.now()); }).observe(hero);
  new IntersectionObserver((e) => { visible = e[0].isIntersecting; if (visible && running && !raf) raf = requestAnimationFrame(loop); }, { threshold: 0 }).observe(hero);
  document.addEventListener('visibilitychange', () => { visible = !document.hidden; if (visible && running && !raf) raf = requestAnimationFrame(loop); });
}
