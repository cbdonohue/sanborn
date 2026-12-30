/* Painted textures. All of this is invented: the 1890 sheets say brick or frame, never what it looked like. */
const Art = (() => {
  let seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const reseed = n => { seed = n % 2147483646 + 1; };
  const cv = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return [c, c.getContext('2d')]; };
  const tex = (c, rep = true) => {
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
    if (rep) t.wrapS = t.wrapT = THREE.RepeatWrapping;
    return t;
  };
  const grain = (g, w, h, n, a, s = 2) => {
    for (let i = 0; i < n; i++) { g.fillStyle = rnd() < .5 ? `rgba(0,0,0,${a * rnd()})` : `rgba(255,255,255,${a * rnd()})`; g.fillRect(rnd() * w, rnd() * h, s + rnd() * s * 3, s); }
  };
  function clap() {                       // 2 m of clapboard, 14 boards
    const [c, g] = cv(512, 512); g.fillStyle = '#f4f2ee'; g.fillRect(0, 0, 512, 512);
    const n = 14, h = 512 / n;
    for (let i = 0; i < n; i++) {
      const y = i * h, l = g.createLinearGradient(0, y, 0, y + h);
      l.addColorStop(0, '#d9d6d0'); l.addColorStop(.12, '#f6f4f0'); l.addColorStop(.86, '#eceae5'); l.addColorStop(.9, '#8d8983'); l.addColorStop(1, '#9b9790');
      g.fillStyle = l; g.fillRect(0, y, 512, h);
      g.fillStyle = 'rgba(60,50,40,.35)'; g.fillRect(rnd() * 512, y, 1.5, h);
    }
    grain(g, 512, 512, 2600, .05); return tex(c);
  }
  function batten() {
    const [c, g] = cv(256, 256); g.fillStyle = '#e9e4dc'; g.fillRect(0, 0, 256, 256);
    for (let i = 0; i < 6; i++) { const x = i * 256 / 6; g.fillStyle = `rgba(80,60,40,${.05 + rnd() * .16})`; g.fillRect(x, 0, 43, 256); g.fillStyle = '#6d655b'; g.fillRect(x, 0, 2.5, 256); g.fillStyle = '#f6f1e8'; g.fillRect(x + 3, 0, 8, 256); g.fillStyle = 'rgba(0,0,0,.3)'; g.fillRect(x + 11, 0, 2, 256); }
    grain(g, 256, 256, 900, .08); return tex(c);
  }
  function brick() {                      // 2 m x 2 m
    const [c, g] = cv(512, 512); g.fillStyle = '#b9a892'; g.fillRect(0, 0, 512, 512);
    const rows = 26, h = 512 / rows, w = 512 / 9;
    for (let r = 0; r < rows; r++) for (let k = -1; k < 10; k++) {
      const v = rnd(); g.fillStyle = `rgb(${142 + v * 40},${84 + v * 30},${70 + v * 26})`;
      g.fillRect(k * w + (r % 2) * w / 2 + 1, r * h + 1, w - 2.2, h - 2.4);
    }
    grain(g, 512, 512, 3000, .08); return tex(c);
  }
  function stone() {
    const [c, g] = cv(512, 512); g.fillStyle = '#857c6e'; g.fillRect(0, 0, 512, 512);
    for (let y = 0; y < 512; y += 64) { let x = -rnd() * 90; while (x < 512) { const w = 70 + rnd() * 90, v = 185 + rnd() * 42; g.fillStyle = `rgb(${v},${v - 9},${v - 28})`; g.fillRect(x + 2, y + 2, w - 4, 60); g.fillStyle = 'rgba(255,255,255,.25)'; g.fillRect(x + 2, y + 2, w - 4, 6); g.fillStyle = 'rgba(0,0,0,.18)'; g.fillRect(x + 2, y + 54, w - 4, 8); x += w; } }
    grain(g, 512, 512, 5000, .14, 3); return tex(c);
  }
  function shingle() {                    // 2 m
    const [c, g] = cv(512, 512); g.fillStyle = '#8f877c'; g.fillRect(0, 0, 512, 512);
    const n = 12, h = 512 / n;
    for (let r = 0; r < n; r++) { let x = -rnd() * 40; while (x < 512) { const w = 22 + rnd() * 24, v = 150 + rnd() * 70; g.fillStyle = `rgb(${v},${v - 6},${v - 14})`; g.fillRect(x, r * h, w - 1.5, h); x += w; } g.fillStyle = 'rgba(0,0,0,.42)'; g.fillRect(0, r * h + h - 5, 512, 5); }
    grain(g, 512, 512, 2400, .12); return tex(c);
  }
  function tin() {
    const [c, g] = cv(256, 256); g.fillStyle = '#d8d5cf'; g.fillRect(0, 0, 256, 256);
    for (let i = 0; i < 4; i++) { g.fillStyle = '#8a8680'; g.fillRect(i * 64, 0, 3, 256); g.fillStyle = '#f6f4ee'; g.fillRect(i * 64 + 3, 0, 3, 256); }
    grain(g, 256, 256, 1600, .09, 4); return tex(c);
  }
  function ground(base, dark, n, ruts) {  // 12 m
    const [c, g] = cv(1024, 1024); g.fillStyle = base; g.fillRect(0, 0, 1024, 1024);
    for (let i = 0; i < 90; i++) { const x = rnd() * 1024, y = rnd() * 1024, r = 60 + rnd() * 150; for (const dx of [-1024, 0, 1024]) for (const dy of [-1024, 0, 1024]) { const l = g.createRadialGradient(x + dx, y + dy, 0, x + dx, y + dy, r); l.addColorStop(0, i % 2 ? 'rgba(255,240,210,.10)' : `rgba(${dark},.10)`); l.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = l; g.fillRect(0, 0, 1024, 1024); } }
    for (let i = 0; i < n; i++) { g.fillStyle = rnd() < .55 ? `rgba(${dark},${.06 + rnd() * .22})` : `rgba(255,246,226,${rnd() * .22})`; const s = .8 + rnd() * (rnd() < .03 ? 4 : 1.6); g.fillRect(rnd() * 1024, rnd() * 1024, s * (ruts ? 1 : 1), s * (ruts ? 1 : 2.4)); }
    return tex(c);
  }
  function ripples() {                    // normal map of small waves, 6 m
    const n = 256, [c, g] = cv(n, n), d = g.createImageData(n, n), w = Array.from({ length: 14 }, () => [Math.round(rnd() * 8 - 4), Math.round(2 + rnd() * 9), rnd() * 7, .3 + rnd() * .7]);
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { let nx = 0, ny = 0; for (const [a, b, f, k] of w) { const s = Math.cos((a * x + b * y) / n * Math.PI * 2 + f) * k; nx += s * a * .02; ny += s * b * .02; } const i = (y * n + x) * 4; d.data[i] = 128 + nx * 90; d.data[i + 1] = 128 + ny * 90; d.data[i + 2] = 235; d.data[i + 3] = 255; }
    g.putImageData(d, 0, 0); const t = tex(c); t.colorSpace = THREE.NoColorSpace; t.repeat.set(1 / 6, 1 / 6); return t;
  }
  function walk() {                       // 3 m of plank and flag sidewalk
    const [c, g] = cv(512, 512); g.fillStyle = '#c9bfae'; g.fillRect(0, 0, 512, 512);
    for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) { const v = 192 + rnd() * 30; g.fillStyle = `rgb(${v},${v - 9},${v - 24})`; g.fillRect(x * 128 + 2, y * 128 + 2, 124, 124); }
    grain(g, 512, 512, 4200, .09); return tex(c);
  }
  function far() {                        // one storey, one bay of a wall seen from a distance; the lower left corner stays plain
    const [c, g] = cv(64, 96); g.fillStyle = '#fff'; g.fillRect(0, 0, 64, 96); g.fillStyle = '#f6f1e4'; g.fillRect(17, 20, 30, 50); g.fillStyle = '#5b6b70'; g.fillRect(20, 23, 24, 44); g.fillStyle = '#c9c4b4'; g.fillRect(20, 23, 24, 14); g.fillStyle = '#efe9da'; g.fillRect(20, 44, 24, 3); return tex(c);
  }
  function track() {                      // 2.4 m of ties on cinders, 3 m wide
    const [c, g] = cv(256, 320); g.fillStyle = '#8d8273'; g.fillRect(0, 0, 256, 320); grain(g, 256, 320, 5000, .35, 2); for (let i = 0; i < 4; i++) { g.fillStyle = ['#6b5744', '#75604b', '#5f4e3e', '#6f5a46'][i]; g.fillRect(i * 64 + 18, 26, 26, 268); } grain(g, 256, 320, 1500, .2, 2); return tex(c);
  }
  /* window atlas: 4 cells of 256 x 512 */
  function windows() {
    const [c, g] = cv(1024, 512);
    const glass = (x, y, w, h) => { const l = g.createLinearGradient(x, y, x + w * .6, y + h); l.addColorStop(0, '#9fb6bd'); l.addColorStop(.45, '#4c5f66'); l.addColorStop(1, '#27343a'); g.fillStyle = l; g.fillRect(x, y, w, h); };
    for (let i = 0; i < 4; i++) {
      const X = i * 256, fr = ['#f3efe4', '#f3efe4', '#39463a', '#e6dfcf'][i];
      g.fillStyle = fr; g.fillRect(X, 0, 256, 512);
      if (i == 3) { g.fillStyle = '#7d7466'; g.fillRect(X, 0, 256, 512); g.fillStyle = fr; g.beginPath(); g.moveTo(X + 14, 512); g.lineTo(X + 14, 122); g.arc(X + 128, 122, 114, Math.PI, 0); g.lineTo(X + 242, 512); g.fill(); g.save(); g.beginPath(); g.moveTo(X + 34, 492); g.lineTo(X + 34, 124); g.arc(X + 128, 124, 94, Math.PI, 0); g.lineTo(X + 222, 492); g.clip(); glass(X + 20, 20, 216, 480); }
      else { g.save(); g.beginPath(); g.rect(X + 30, 28, 196, 456); g.clip(); glass(X + 30, 28, 196, 456); }
      if (i == 0) { for (const s of [0, 1]) { g.fillStyle = 'rgba(244,238,222,.82)'; g.beginPath(); const a = s ? X + 226 : X + 30, d = s ? -1 : 1; g.moveTo(a, 20); g.lineTo(a + d * 92, 20); g.quadraticCurveTo(a + d * 70, 280, a + d * 18, 330); g.lineTo(a + d * 26, 490); g.lineTo(a, 490); g.fill(); } }
      if (i == 1) { g.fillStyle = '#d8cba4'; g.fillRect(X + 30, 20, 196, 190); g.fillStyle = 'rgba(0,0,0,.25)'; g.fillRect(X + 30, 206, 196, 6); }
      if (i == 2) { g.fillStyle = '#e8dfc4'; g.fillRect(X + 30, 20, 196, 110); }
      g.fillStyle = 'rgba(0,0,0,.35)'; g.fillRect(X + 20, 20, 216, 12); g.restore();
      g.fillStyle = fr; g.fillRect(X + 28, 250, 200, 16); g.fillRect(X + 123, 30, 10, 460); g.fillStyle = 'rgba(0,0,0,.3)'; g.fillRect(X + 28, 266, 200, 4);
      if (i == 3) { g.fillStyle = '#7d7466'; g.beginPath(); g.moveTo(X, 0); g.lineTo(X + 256, 0); g.lineTo(X + 256, 122); g.lineTo(X + 242, 122); g.arc(X + 128, 122, 114, 0, Math.PI, true); g.lineTo(X, 122); g.fill(); }
    }
    return tex(c, false);
  }
  /* shop fronts: 3 display windows, a shop door, a house door, a stable door; 6 cells of 340 x 512 */
  function shops() {
    const W = 341, [c, g] = cv(341 * 7, 512);
    const pane = (x, y, w, h, top = '#6f8288') => { const l = g.createLinearGradient(x, y, x, y + h); l.addColorStop(0, top); l.addColorStop(.35, '#39474c'); l.addColorStop(1, '#20292d'); g.fillStyle = l; g.fillRect(x, y, w, h); };
    for (let i = 0; i < 3; i++) {
      const X = i * W; g.fillStyle = '#efe9da'; g.fillRect(X, 0, W, 512);
      pane(X + 12, 12, W - 24, 84, '#a8bcc0'); g.fillStyle = '#efe9da'; for (let k = 1; k < 4; k++) g.fillRect(X + k * W / 4 - 3, 10, 6, 90);
      pane(X + 12, 108, W - 24, 296);
      g.save(); g.beginPath(); g.rect(X + 12, 108, W - 24, 296); g.clip();
      g.fillStyle = '#5b4632'; g.fillRect(X, 376, W, 30);
      const cols = ['#c99a4a', '#b0543f', '#e6dcc0', '#7e8d62', '#8c6a7c', '#d8b56a'];
      if (i == 0) for (let r = 0; r < 3; r++) for (let k = 0; k < 9; k++) { g.fillStyle = cols[(k * 5 + r * 3) % 6]; const y = 374 - r * 62; g.fillRect(X + 24 + k * 33, y - 38, 22, 38); g.fillRect(X + 30 + k * 33, y - 48, 10, 12); if (!k) { g.fillStyle = '#4a3827'; g.fillRect(X, y, W, 6); } }
      if (i == 1) for (let k = 0; k < 4; k++) { const x = X + 52 + k * 78; g.fillStyle = cols[(k * 2 + 1) % 6]; g.beginPath(); g.moveTo(x - 10, 235); g.quadraticCurveTo(x - 34, 300, x - 32, 376); g.lineTo(x + 32, 376); g.quadraticCurveTo(x + 34, 300, x + 10, 235); g.fill(); g.fillStyle = cols[(k * 2 + 2) % 6]; g.beginPath(); g.ellipse(x, 212, 26, 12, 0, 0, 7); g.fill(); }
      if (i == 2) for (let k = 0; k < 14; k++) { g.fillStyle = cols[k % 6]; g.beginPath(); g.ellipse(X + 20 + (k % 7) * 50, 360 - (k > 6 ? 40 : 0), 24, 18, 0, 0, 7); g.fill(); }
      g.fillStyle = 'rgba(190,212,216,.16)'; g.beginPath(); g.moveTo(X + 60, 108); g.lineTo(X + 150, 108); g.lineTo(X + 40, 404); g.lineTo(X - 50, 404); g.fill(); g.restore();
      g.fillStyle = '#efe9da'; g.fillRect(X + W / 2 - 3, 108, 6, 296);
      for (let k = 0; k < 2; k++) { g.fillStyle = 'rgba(0,0,0,.28)'; g.fillRect(X + 20 + k * W / 2, 424, W / 2 - 38, 72); g.fillStyle = '#e4dcc8'; g.fillRect(X + 25 + k * W / 2, 430, W / 2 - 46, 62); }
    }
    let X = 3 * W; g.fillStyle = '#e5dcc6'; g.fillRect(X, 0, W, 512); pane(X + 40, 14, W - 80, 70, '#a8bcc0'); g.fillStyle = '#c9b48e'; g.fillRect(X + 40, 100, W - 80, 412); pane(X + 76, 128, W - 152, 210); g.fillStyle = 'rgba(0,0,0,.3)'; g.fillRect(X + 80, 368, W - 160, 116); g.fillStyle = '#c3ad84'; g.fillRect(X + 88, 376, W - 176, 100); g.fillStyle = '#d8b04a'; g.beginPath(); g.arc(X + 62, 352, 9, 0, 7); g.fill();
    X = 4 * W; g.fillStyle = '#f3efe4'; g.fillRect(X, 0, W, 512); pane(X + 44, 20, W - 88, 62, '#a8bcc0'); g.fillStyle = '#8a7a62'; g.fillRect(X + 44, 98, W - 88, 414); for (const y of [122, 318]) for (const k of [0, 1]) { g.fillStyle = 'rgba(0,0,0,.35)'; g.fillRect(X + 66 + k * 108, y, 92, y == 122 ? 176 : 160); g.fillStyle = '#978769'; g.fillRect(X + 73 + k * 108, y + 8, 80, y == 122 ? 162 : 146); } g.fillStyle = '#d8b04a'; g.beginPath(); g.arc(X + 62, 312, 8, 0, 7); g.fill();
    X = 5 * W; g.fillStyle = '#e9e2d3'; g.fillRect(X, 0, W, 512); for (const k of [0, 1]) { const x = X + 14 + k * 160; g.fillStyle = '#a58f74'; g.fillRect(x, 14, 152, 498); g.strokeStyle = '#efe7d6'; g.lineWidth = 16; g.strokeRect(x + 8, 22, 136, 480); g.beginPath(); g.moveTo(x + 10, 24); g.lineTo(x + 142, 260); g.moveTo(x + 10, 260); g.lineTo(x + 142, 260); g.moveTo(x + 10, 500); g.lineTo(x + 142, 264); g.stroke(); }
    X = 6 * W; g.fillStyle = '#efe9da'; g.fillRect(X, 0, W, 512); pane(X + 12, 12, W - 24, 84, '#a8bcc0'); pane(X + 12, 108, W - 24, 296); g.fillStyle = 'rgba(236,228,206,.8)'; g.fillRect(X + 12, 262, W - 24, 142); g.fillStyle = 'rgba(0,0,0,.12)'; for (let k = 0; k < 16; k++) g.fillRect(X + 16 + k * 20, 266, 5, 138); g.fillStyle = '#efe9da'; g.fillRect(X + W / 2 - 3, 12, 6, 392); g.fillStyle = 'rgba(0,0,0,.28)'; g.fillRect(X + 20, 424, W - 40, 72); g.fillStyle = '#e4dcc8'; g.fillRect(X + 25, 430, W - 50, 62);
    return tex(c, false);
  }
  function stripes() { const [c, g] = cv(128, 64); g.fillStyle = '#fffaf0'; g.fillRect(0, 0, 128, 64); g.fillStyle = '#9c9284'; g.fillRect(0, 0, 64, 64); return tex(c); }
  function fence() {                      // 2.4 m of pickets, see-through
    const [c, g] = cv(512, 256); g.fillStyle = '#fff'; g.fillRect(0, 86, 512, 20); g.fillRect(0, 196, 512, 20);
    for (let i = 0; i < 16; i++) { const x = i * 32 + 6; g.fillStyle = i % 2 ? '#f6f4ee' : '#e9e6de'; g.beginPath(); g.moveTo(x, 256); g.lineTo(x, 34); g.lineTo(x + 10, 10); g.lineTo(x + 20, 34); g.lineTo(x + 20, 256); g.fill(); }
    return tex(c);
  }
  function rail() {                       // porch rail, 1.2 m
    const [c, g] = cv(256, 192); g.fillStyle = '#f4f1e8'; g.fillRect(0, 0, 256, 24); g.fillRect(0, 158, 256, 16); for (let i = 0; i < 8; i++) { const x = i * 32 + 9; g.fillRect(x, 0, 13, 170); g.beginPath(); g.ellipse(x + 6.5, 92, 11, 26, 0, 0, 7); g.fill(); } return tex(c);
  }
  function lace() {                       // porch trim under the eave, 1.2 m
    const [c, g] = cv(256, 96); g.fillStyle = '#f4f1e8'; g.fillRect(0, 0, 256, 14); for (let i = 0; i < 4; i++) { const x = i * 64; g.lineWidth = 9; g.strokeStyle = '#f4f1e8'; g.beginPath(); g.arc(x + 32, 12, 27, 0, Math.PI); g.stroke(); g.beginPath(); g.arc(x + 32, 26, 9, 0, 7); g.fill(); g.beginPath(); g.arc(x, 14, 13, 0, Math.PI * 2); g.fill(); } return tex(c);
  }
  function leaves() {
    const [c, g] = cv(256, 256);
    for (let i = 0; i < 330; i++) { const a = rnd() * 7, r = Math.sqrt(rnd()) * 108, v = rnd(); g.save(); g.translate(128 + Math.cos(a) * r, 128 + Math.sin(a) * r); g.rotate(rnd() * 7); g.fillStyle = `rgb(${74 + v * 62},${116 + v * 62},${52 + v * 36})`; g.beginPath(); g.ellipse(0, 0, 4 + rnd() * 4, 9 + rnd() * 6, 0, 0, 7); g.fill(); g.restore(); }
    return tex(c, false);
  }
  /* sign boards, packed into sheets. Words come from the map; paint and lettering do not. */
  const FACES = ['400 100px "Alfa Slab One"', '900 100px "Playfair Display SC"', '400 100px Rye', '700 104px Oswald', '400 104px "Abril Fatface"'];
  const PAINT = [['#1f3328', '#f0d98a'], ['#f3ead2', '#24201c'], ['#5a1f1a', '#f4e3b0'], ['#1f2b45', '#f5ecd2'], ['#2b2622', '#e9c767'], ['#efe2bd', '#7a231b']];
  function Signs(rows = 64, q = 1) {
    const H = Math.round(64 * q), W = Math.round(1024 * q), sheets = []; let y = 0, cur = null;
    return {
      add(text, no, ratio, pick) {
        if (!cur || y + H > rows * H) { cur = cv(W, rows * H); sheets.push(cur); y = 0; }
        const g = cur[1], [bg, fg] = PAINT[pick % PAINT.length], w = Math.min(W, H * ratio), sx = 1024 / (64 * ratio);
        g.save(); g.translate(0, y); g.scale(sx * q, q); const TW = 64 * ratio, HH = 64;
        g.fillStyle = bg; g.fillRect(0, 0, TW, HH); g.strokeStyle = fg; g.lineWidth = 2; g.strokeRect(5, 5, TW - 10, HH - 10);
        g.textBaseline = 'middle'; g.fillStyle = fg; let x0 = 16;
        if (no && ratio > 4) { g.font = '700 26px Oswald, sans-serif'; g.textAlign = 'left'; g.fillText(no, 15, HH / 2 + 1); x0 = 24 + g.measureText(no).width; }
        g.font = FACES[pick % FACES.length] + ', serif'; g.textAlign = 'center';
        const m = g.measureText(text).width, s = Math.min(.5, (TW - x0 - 18) / m); g.translate(x0 + (TW - x0 - 14) / 2, HH / 2 + 2); g.scale(s, s); g.fillText(text, 0, 0); g.restore();
        const v = [0, 1 - (y + H) / (rows * H), 1, 1 - y / (rows * H)]; y += H;
        return { sheet: sheets.length - 1, uv: v };
      },
      done: () => sheets.map(s => tex(s[0], false))
    };
  }
  return { rnd, seed: reseed, far, track, ripples, clap, batten, brick, stone, shingle, tin, ground, walk, windows, shops, stripes, fence, rail, lace, leaves, Signs, cv, tex };
})();
