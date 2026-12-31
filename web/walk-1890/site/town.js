/* Raises a town from town.json (1890, 21 sheets) or 1905-town.json (28 sheets). Footprints, porches, storeys, brick or frame, shop words,
   street lines, shoreline, boardwalk and hydrants come from the sheets of that year. Everything else is made up here. */
const Town = (() => {
  const C = h => new THREE.Color(h), Y0 = .13, { rnd } = Art;
  const lerp = (a, b, t) => a + (b - a) * t, pick = (a, r) => a[Math.floor(r * a.length) % a.length];
  const hash = s => { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return (h >>> 0) / 4294967296; };
  const inside = (r, x, z) => { let k = false; for (let i = 0, j = r.length - 1; i < r.length; j = i++) { const [a, b] = r[i], [c, d] = r[j]; if (b > z !== d > z && x < (c - a) * (z - b) / (d - b) + a) k = !k; } return k; };
  const segd = (x, z, a, b) => { const dx = b[0] - a[0], dz = b[1] - a[1], t = Math.max(0, Math.min(1, ((x - a[0]) * dx + (z - a[1]) * dz) / (dx * dx + dz * dz || 1))); return Math.hypot(x - a[0] - dx * t, z - a[1] - dz * t); };
  const FULL = [0, 0, 1, 1];

  /* ---- geometry buckets, one mesh per block and material ---- */
  class Bucket {
    constructor() { this.p = []; this.n = []; this.t = []; this.c = []; this.x = []; }
    quad(a, b, c, d, uv, col, col2 = col) {       // a b c d = bottom left, bottom right, top right, top left, seen from the front
      const ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2], vx = d[0] - a[0], vy = d[1] - a[1], vz = d[2] - a[2];
      let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx; const l = Math.hypot(nx, ny, nz) || 1, k = this.p.length / 3; nx /= l; ny /= l; nz /= l;
      this.p.push(a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2], d[0], d[1], d[2]); this.n.push(nx, ny, nz, nx, ny, nz, nx, ny, nz, nx, ny, nz); this.t.push(uv[0], uv[1], uv[2], uv[1], uv[2], uv[3], uv[0], uv[3]);
      this.c.push(col.r, col.g, col.b, col.r, col.g, col.b, col2.r, col2.g, col2.b, col2.r, col2.g, col2.b); this.x.push(k, k + 1, k + 2, k, k + 2, k + 3);
    }
    tri(a, b, c, ua, ub, uc, col) {
      const ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2], vx = c[0] - a[0], vy = c[1] - a[1], vz = c[2] - a[2], k = this.p.length / 3;
      let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx; const l = Math.hypot(nx, ny, nz) || 1;
      for (const [q, u] of [[a, ua], [b, ub], [c, uc]]) { this.p.push(q[0], q[1], q[2]); this.n.push(nx / l, ny / l, nz / l); this.t.push(u[0], u[1]); this.c.push(col.r, col.g, col.b); } this.x.push(k, k + 1, k + 2);
    }
    mesh(mat) {
      const g = new THREE.BufferGeometry(), f = (a, n) => new THREE.Float32BufferAttribute(a, n);
      g.setAttribute('position', f(this.p, 3)); g.setAttribute('normal', f(this.n, 3)); g.setAttribute('uv', f(this.t, 2)); g.setAttribute('color', f(this.c, 3)); g.setIndex(this.p.length > 196600 ? new THREE.Uint32BufferAttribute(this.x, 1) : new THREE.Uint16BufferAttribute(this.x, 1));
      const m = new THREE.Mesh(g, mat); m.castShadow = m.receiveShadow = true; m.matrixAutoUpdate = false; return m;
    }
  }
  /* a wall seen from outside: u runs left to right, o runs outward */
  function frame(a, b) {
    const L = Math.hypot(b[0] - a[0], b[1] - a[1]), tx = (a[0] - b[0]) / L, tz = (a[1] - b[1]) / L, nx = -tz, nz = tx;
    return { L, tx, tz, nx, nz, at: (u, y, o = 0) => [b[0] + tx * u + nx * o, y, b[1] + tz * u + nz * o] };
  }
  const rect = (B, F, u0, y0, u1, y1, o, uv, c, c2) => B.quad(F.at(u0, y0, o), F.at(u1, y0, o), F.at(u1, y1, o), F.at(u0, y1, o), uv, c, c2);
  function bar(B, F, u0, u1, y0, y1, o0, o1, c) {
    const q = F.at, z = FULL;
    B.quad(q(u0, y0, o1), q(u1, y0, o1), q(u1, y1, o1), q(u0, y1, o1), z, c);
    B.quad(q(u0, y1, o1), q(u1, y1, o1), q(u1, y1, o0), q(u0, y1, o0), z, c);
    B.quad(q(u0, y0, o0), q(u1, y0, o0), q(u1, y0, o1), q(u0, y0, o1), z, c);
    B.quad(q(u0, y0, o0), q(u0, y0, o1), q(u0, y1, o1), q(u0, y1, o0), z, c);
    B.quad(q(u1, y0, o1), q(u1, y0, o0), q(u1, y1, o0), q(u1, y1, o1), z, c);
  }
  function flat(B, ring, y, s, c, up = true) {
    const v = ring.map(p => new THREE.Vector2(p[0], p[1]));
    for (let t of THREE.ShapeUtils.triangulateShape(v, [])) {
      let [a, b, d] = t.map(i => ring[i]); const cr = (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0]);
      if ((cr > 0) === up) [b, d] = [d, b];
      B.tri([a[0], y, a[1]], [b[0], y, b[1]], [d[0], y, d[1]], [a[0] / s, a[1] / s], [b[0] / s, b[1] / s], [d[0] / s, d[1] / s], c);
    }
  }
  function inset(r, d) {
    const n = r.length, o = [];
    for (let i = 0; i < n; i++) {
      const a = r[(i + n - 1) % n], b = r[i], c = r[(i + 1) % n], f = frame(a, b), g = frame(b, c), k = 1 + f.nx * g.nx + f.nz * g.nz, m = d / Math.max(k, .5);
      o.push([b[0] - (f.nx + g.nx) * m, b[1] - (f.nz + g.nz) * m]);
    }
    return o;
  }

  /* ---- what is known, and what each kind of building gets ---- */
  const PHOTO = {
    '35-0009': 'corner dome, arched upstairs windows, striped awnings and the name H. Steinbach: photograph of 1892',
    '35-0016': 'cut-off corner with a low dome and flagpole: photograph of 1892',
    '35-0258': 'rough stone walls, cone roof over the corner and tall chimneys: photograph of 1896',
    '36-0094': 'open bell tower over the middle: photograph of 1892',
    '35-0021': 'pointed tower roof: photograph of 1892', '35-0007': 'mansard shape: photograph of 1892'
  };
  const FRENCH = new Set(['35-0007', '35-0004', '35-0010', '36-0300', '36-0289']);     // the sheet prints "Fr. rf." on these
  const HOUSE = ['#efe9da', '#efe9da', '#e2d3a4', '#c9b27a', '#a9b79a', '#8fa3a6', '#b98d62', '#96604f', '#7d8b73', '#d9c7b0', '#c7cfc6', '#8a5a44'];
  const SHOPC = ['#d9c9a3', '#b7a98a', '#8f9a86', '#9c6a56', '#c4a56a', '#7f8d92', '#e4dbc6', '#6f5a48', '#9a8a6a'];
  const TRIM = ['#f4efe2', '#f4efe2', '#3f4a3c', '#5b2f27', '#e2cf9c'], ROOF = ['#7d7468', '#6d6a68', '#8b7a66', '#5f6467', '#7c5a4c'];
  const BRICK = ['#ffffff', '#f2d9cc', '#e6c4b8', '#ffeadd'];
  const isBarn = /stable|shed|carr|wagon|livery|ice|lamp|buggy|platform|shop|kitchen|oven|b'l'r|laundry$/i;
  const isInn = /house$|^the |villa$|kensington|berwin|elberon|normandie|albemarle/i;
  const isShop = /store|drug|gro|meat|barber|shoe|b\. & s|bak|office|bank|print|paint|hardware|cigar|candy|restaurant|millin|milly|tin ware|insur|music|clo\.|d\.g|d\. g|repos|tailor|stoves|feed|hall|p\.o|laundry|piano|butter|fish|furniture|photo|confec|ice cream|bill'ds|b\. & s/i;

  const tex = {}, once = (k, f) => tex[k] || (tex[k] = f());     // the painted textures are shared by both years
  async function build(T, scene, small, tick, home) {
    const Y5 = T.year === 1905, PRE = T.pre || '';
    const bs = T.buildings, cell = 12, grid = new Map(), key = (x, z) => Math.floor(x / cell) + ',' + Math.floor(z / cell);
    const signsOf = bs.map(() => []); T.signs.forEach(s => { if (bs[s.b].id === '35-0009' && s.n) s.t = 'DRY GOODS · H. STEINBACH'; signsOf[s.b].push(s); });
    bs.forEach((b, i) => {
      b.i = i; b.sh = b.id.split('-').at(-2); const s = b.s, u = b.u || '', h = hash(b.id); b.h1 = h; b.signs = signsOf[i];
      let A = 0; b.r.forEach((p, k) => { const q = b.r[(k + 1) % b.r.length]; A += p[0] * q[1] - q[0] * p[1]; }); b.area = Math.abs(A) / 2;
      const front = Math.min(99, ...b.e.filter(e => e >= 0));
      b.front = front;
      b.kind = /church/.test(u) ? 'church' : /school/.test(u) ? 'school' : /hotel/.test(u) || /hotel/i.test(b.n || '') || (isInn.test(b.n || '') && b.area > 210 && !/stable|livery|hall/.test(u) && !(Y5 && /store$|merry|school|church/.test(u))) ? 'hotel' : /opera|^stage$/.test(u) && !b.signs.length && !/opera/.test(u) ? 'hall'
        : b.t ? 'barn' : Y5 && b.area < 600 && !/\bco\.?$|press|block|palace/i.test(b.n || '') && /^the | ho\.$|house$|cottage|villa$|inn$/i.test(b.n || '') && !isShop.test(u) ? 'house' : Y5 && /casino|auditorium|arcade|pavilion|merry|toboggan|flood|elec\.|power|works$|coal/i.test((b.n || '') + u) ? 'hall' : Y5 && b.m === 'brick' && /dwelling/.test(u) ? 'house'
        : b.signs.length || (isShop.test(u) && front < 5) || (b.m === 'brick' && front < 3 && b.area > 40) ? 'shop' : /fire|hook/.test(u) ? 'shop' : /dwelling|house$|^d\.?$|^d[.;]/.test(u) && !/(ice|coal|hot|wood|tool|lime|car|ware|w\.|power) house/.test(u) || /cottage|dell|utica|freehold/i.test(b.n || '') ? 'house'
          : isBarn.test(u) || b.area < 46 || front > 30 ? 'barn' : b.m === 'brick' ? 'hall' : b.area > 230 ? 'hall' : 'house';
      if (b.id === '36-0209') b.kind = 'hall';
      b.guess = s == null; b.st = s ?? (b.area < 50 ? 1 : 2);
      const full = Math.floor(b.st), half = b.st % 1 ? 1.1 : 0, g = b.kind;
      b.base = g === 'house' || g === 'hotel' ? .55 : g === 'school' || g === 'church' ? .9 : .05;
      b.fh = g === 'shop' ? [4.25, 3.9] : g === 'barn' ? [2.9, 2.7] : g === 'church' || g === 'hall' ? [4.6, 3.8] : g === 'school' ? [4.1, 3.9] : [3.05, 2.95];
      b.H = Y0 + b.base + b.fh[0] + (full - 1) * b.fh[1] + half;
      b.pitch = !(g === 'shop' || (b.m === 'brick' && g !== 'barn') || g === 'hotel') && !FRENCH.has(b.id);
      if (g === 'hotel' && (b.id === '36-0011' || (b.area < 420 && !/hotel/i.test(u + b.n) && h > .4))) b.pitch = true;
      b.top = b.H + (FRENCH.has(b.id) ? 2.5 : b.pitch ? 2.5 : g === 'shop' ? .55 : .4);
      b.bb = [1e9, 1e9, -1e9, -1e9]; for (const [x, z] of b.f || b.r) { b.bb[0] = Math.min(b.bb[0], x); b.bb[1] = Math.min(b.bb[1], z); b.bb[2] = Math.max(b.bb[2], x); b.bb[3] = Math.max(b.bb[3], z); }
      for (let x = Math.floor(b.bb[0] / cell); x <= Math.floor(b.bb[2] / cell); x++) for (let z = Math.floor(b.bb[1] / cell); z <= Math.floor(b.bb[3] / cell); z++) { const k = x + ',' + z; (grid.get(k) || grid.set(k, []).get(k)).push(b); }
    });
    const find = (x, z, skip, whole) => { for (const b of grid.get(key(x, z)) || []) if (b !== skip && inside(whole && b.f || b.r, x, z)) return b; return null; };

    const X = once('X', () => ({ clap: Art.clap(), batten: Art.batten(), brick: Art.brick(), stone: Art.stone(), shingle: Art.shingle(), tin: Art.tin(), win: Art.windows(), shop: Art.shops(), stripe: Art.stripes(), fence: Art.fence(), rail: Art.rail(), lace: Art.lace() }));
    const M = {}; for (const k in X) M[k] = new THREE.MeshLambertMaterial({ map: X[k], vertexColors: true });
    M.trim = new THREE.MeshLambertMaterial({ vertexColors: true });
    for (const k of ['fence', 'rail', 'lace']) { M[k].alphaTest = .5; M[k].side = THREE.DoubleSide; }
    M.stripe.side = M.shingle.side = THREE.DoubleSide;
    const town = new THREE.Group(), maps = new THREE.Group(); town.visible = maps.visible = false; scene.add(town, maps);
    let bk = {}; const B = k => bk[k] || (bk[k] = new Bucket());
    const flush = g => { for (const k in bk) { const m = bk[k].mesh(M[k] || SM[k]); m.name = k; if (k === 'win' || k === 'shop' || k.startsWith('sign')) m.castShadow = false; g.add(m); } bk = {}; };
    await Promise.all(['400 20px "Alfa Slab One"', '900 20px "Playfair Display SC"', '400 20px Rye', '700 20px Oswald', '400 20px "Abril Fatface"'].map(f => document.fonts.load(f).catch(() => 0)));
    let S, SM = {}, mv = null; const board = (F, u0, u1, y0, y1, o, text, no, pk) => {
      const s = S.add(text, no, (u1 - u0) / (y1 - y0), pk), k = 'sign' + s.sheet;
      bar(B('trim'), F, u0 - .05, u1 + .05, y0 - .05, y1 + .05, 0, o - .02, C('#4a3d30')); rect(B(k), F, u0, y0, u1, y1, o, s.uv, C('#fff'));
    };

    /* ---- walls ---- */
    const cellUV = (i, n) => [i / n + .002, .002, (i + 1) / n - .002, .998];
    function wall(b, F, y0, y1, mat, col) {
      const s = mat === 'brick' || mat === 'clap' ? 2 : mat === 'stone' ? 3 : 1.6;
      rect(B(mat), F, 0, y0, F.L, y1, 0, [0, y0 / s, F.L / s, y1 / s], col.clone().multiplyScalar(.82), col);
    }
    const blocked = (b, F, u, y, reach = .8) => { const p = F.at(u, 0, reach), q = find(p[0], p[2], b); return q && q.H > y - .4; };
    function window_(b, F, u, y, w, h, v, trim, shutters) {
      rect(B('win'), F, u - w / 2, y, u + w / 2, y + h, .05, cellUV(v, 4), C('#fff'));
      const t = B('trim'), q = F.at, c = trim, o = .17, x0 = u - w / 2 - .07, x1 = u + w / 2 + .07;
      for (const [a, d] of [[y - .1, y], [y + h, y + h + (b.m === 'brick' ? .2 : .13)]]) {
        t.quad(q(x0, a, o), q(x1, a, o), q(x1, d, o), q(x0, d, o), FULL, c); t.quad(q(x0, d, o), q(x1, d, o), q(x1, d, 0), q(x0, d, 0), FULL, c); t.quad(q(x0, a, 0), q(x1, a, 0), q(x1, a, o), q(x0, a, o), FULL, c);
      }
      if (shutters) for (const s of [-1, 1]) { const m = u + s * (w / 2 + .26); rect(B('batten'), F, m - .2, y, m + .2, y + h, .07, [0, 0, .16, 1], shutters); }
    }
    /* ---- one shop front between u0 and u1 ---- */
    function shopfront(b, F, u0, u1, sign, porch, trim, k) {
      const w = u1 - u0, y0 = Y0 + b.base, top = y0 + 3.05, h = hash(b.id + k), t = B('trim'), sh = B('shop'), dk = trim.clone().multiplyScalar(.8);
      const dw = 1.25, mid = (u0 + u1) / 2 + (w > 5 ? 0 : (h - .5) * Math.max(0, w - 3.6)), what = sign && sign.t || b.u || '', g = cellUV(/BANK|OFFICE|TRUST|EXPRESS|HOTEL|HALL|LAUNDRY|BARBER|ENGINE|LADDER|LIVERY|PRINT|office|bank|hotel|laundry|barber|hall/.test(what) ? 6 : /DRY|CLOTH|SHOE|MILLIN|shoe|d\.g/.test(what) ? 1 : /GROC|MEAT|VEGET|CANDY|CONFEC|BAK|gro|meat/.test(what) ? 2 : Math.floor(h * 3), 7), white = C('#fff');
      const pane = (a, c) => { if (c - a < .4) return; const n = Math.max(1, Math.round((c - a) / 2.6)); for (let i = 0; i < n; i++) { const p = lerp(a, c, i / n) + .05, q = lerp(a, c, (i + 1) / n) - .05; rect(sh, F, p, y0, q, top, .06, g, white); bar(t, F, q, q + .1, y0, top, 0, .14, trim); } };
      pane(u0 + .1, mid - dw / 2); pane(mid + dw / 2, u1 - .1); rect(sh, F, mid - dw / 2, y0, mid + dw / 2, top, .04, cellUV(3, 7), white);
      bar(t, F, u0, u0 + .22, y0, top + .9, 0, .2, trim); bar(t, F, u1 - .22, u1, y0, top + .9, 0, .2, trim);
      bar(t, F, u0, u1, top, top + .9, 0, .12, dk); bar(t, F, u0 - .03, u1 + .03, top + .9, top + 1.05, 0, .34, trim);
      const pk = Math.floor(h * 997);
      let d = 0; if (porch) { for (let q = .4; q < 5; q += .2) { const p = F.at(mid, 0, q); if (porch.some(r => inside(r, p[0], p[2]))) d = q; } }
      if (sign && sign.t) { const c = (u0 + u1) / 2, hw = Math.min(w / 2 - .3, Math.max(2, sign.t.length * .27)); board(F, c - hw, c + hw, d ? Y0 + 3.32 : top + .08, d ? Y0 + 4.05 : top + .86, d ? d + .42 : .2, sign.t, sign.n, pk); }
      else if (sign && sign.n) board(F, mid - .45, mid + .45, top + .16, top + .6, .2, sign.n, '', 1);
      if (!d && w > 2.4 && h > .3 && !/^HOOK|^STEAM FIRE|CENTRAL|OPERA|LIVERY|BANK/.test(sign && sign.t || '')) {
        const c = C(pick(['#ffffff', '#f3d9b0', '#d98f7e', '#a9bda4', '#b9c6cf'], h * 7 % 1)), S_ = B('stripe'), n = w / .9, y1 = top - .02, yb = top - .85, o = 1.75;
        S_.quad(F.at(u0 + .15, yb, o), F.at(u1 - .15, yb, o), F.at(u1 - .15, y1, .16), F.at(u0 + .15, y1, .16), [0, 0, n, 1], c);
        S_.quad(F.at(u0 + .15, yb - .24, o), F.at(u1 - .15, yb - .24, o), F.at(u1 - .15, yb, o), F.at(u0 + .15, yb, o), [0, 0, n, 1], c);
      }
    }
    /* ---- porches, from the dashed lines ---- */
    function porch(b, ring, trim, shop) {
      const y = shop ? Y0 + .04 : Y0 + b.base - .05, top = shop ? Y0 + 3.3 : y + 2.75, t = B('trim'), n = ring.length, near = p => b.r.some((a, i) => segd(p[0], p[1], a, b.r[(i + 1) % b.r.length]) < .45);
      flat(B('walk'), ring, y, 3, C('#a08d72')); flat(t, inset(ring, -.3), top, 1, trim.clone().multiplyScalar(.75), false); flat(B('tin'), inset(ring, -.35), top + .3, 2, C(shop ? '#9a938a' : '#80786e'));
      ring.forEach((a, i) => {
        const c = ring[(i + 1) % n], F = frame(a, c); if (F.L < .5) return; const m = F.at(F.L / 2, 0); const open = !near([m[0], m[2]]);
        bar(t, F, -.3, F.L + .3, top, top + .32, -.02, .32, trim); if (!open) return;
        rect(t, F, 0, 0, F.L, y, 0, FULL, C(shop ? '#8d8373' : '#6e6456'));
        const k = Math.max(1, Math.round(F.L / (shop ? 3.2 : 2.3)));
        for (let j = 0; j <= k; j++) bar(t, F, Math.max(0, j * F.L / k - .07), Math.min(F.L, j * F.L / k + .07), y, top, -.16, -.02, trim);
        if (shop) return;
        const st = b.e.findIndex(e => e >= 0); let gap = -1;
        if (st >= 0) { const G = frame(b.r[st], b.r[(st + 1) % b.r.length]); if (G.nx * F.nx + G.nz * F.nz > .9 && F.L > 2) gap = Math.floor(k / 2); }
        for (let j = 0; j < k; j++) {
          const p = j * F.L / k, q = (j + 1) * F.L / k; rect(B('lace'), F, p, top - .42, q, top, -.09, [0, 0, (q - p) / 1.2, 1], trim);
          if (j === gap && b.base > .3) { for (let s = 0; s < 3; s++) bar(t, F, p + .15, q - .15, 0, y - .02 - s * y / 3, s * .3, (s + 1) * .3, C('#9c8d76')); b.path = F.at((p + q) / 2, 0, .9); }
          else rect(B('rail'), F, p, y + .02, q, y + .85, -.09, [0, 0, (q - p) / 1.2, 1], trim);
        }
      });
    }
    /* ---- roofs ---- */
    function gable(b, q, H, wallMat, col, roofC, trim, first) {
      let [cx, cz, w, d, a] = q; if (d > w) { [w, d] = [d, w]; a += Math.PI / 2; }
      const barn = b.kind === 'barn', rise = Math.min(d * (barn ? .3 : b.kind === 'church' ? .62 : .42), b.kind === 'church' ? 8 : 4.6), ov = barn ? .2 : .42, ca = Math.cos(a), sa = Math.sin(a);
      const P = (u, v, y) => [cx + ca * u - sa * v, y, cz + sa * u + ca * v], k = rise / (d / 2), y0 = H - ov * k, len = Math.hypot(d / 2 + ov, rise + ov * k), W = w / 2, D = d / 2, R = B('shingle'), T_ = B('trim');
      for (const s of [1, -1]) {
        const e0 = P(-s * -1 * -(W + ov), s * (D + ov), y0), e1 = P(s * (W + ov), s * (D + ov), y0), r0 = P(-s * (W + ov), 0, H + rise), r1 = P(s * (W + ov), 0, H + rise);
        R.quad(e0, e1, r1, r0, [0, 0, (w + 2 * ov) / 2, len / 2], roofC);
        const f = P(-s * (W + ov), s * (D + ov), y0 - .16), g = P(s * (W + ov), s * (D + ov), y0 - .16); T_.quad(f, g, e1, e0, FULL, trim);
        for (const e of [1, -1]) {                // boards up the gable
          const x = e * (W + ov), lo = P(x, s * (D + ov), y0), hi = P(x, 0, H + rise), l2 = P(x, s * (D + ov), y0 - .24), h2 = P(x, 0, H + rise - .24);
          if (e * s > 0) T_.quad(l2, h2, hi, lo, FULL, trim); else T_.quad(h2, l2, lo, hi, FULL, trim);
        }
      }
      for (const e of [1, -1]) {
        const x = e * W, l = P(x, e * D, H - .01), r = P(x, -e * D, H - .01), t = P(x, 0, H + rise); B(wallMat).tri(l, r, t, [0, H / 2], [d / 2, H / 2], [d / 4, (H + rise) / 2], col);
        const o = P(x + e * .7, 0, 0); if (d > 4.2 && rise > 1.7 && !(find(o[0], o[2], b)?.H > H) && !inside(b.r, o[0], o[2])) window_(b, frame([r[0], r[2]], [l[0], l[2]]), d / 2, H + rise * .18, .75, 1.15, barn ? 2 : 0, trim);
      }
      if (first && !barn && b.kind !== 'church') { const s = P(W * .35, D * .25, 0), c = C('#b5705a'), F = frame([s[0], s[2]], [s[0] + .01, s[2]]); const G = { ...F, tx: 1, tz: 0, nx: 0, nz: 1, at: (u, y, o = 0) => [s[0] + u, y, s[2] + o] }; bar(B('brick'), G, -.3, .3, H, H + rise + .9, -.3, .3, C('#fff')); bar(B('trim'), G, -.38, .38, H + rise + .8, H + rise + 1, -.38, .38, c); }
    }
    function cone(kind, x, z, y, r, h, n, col, prof) {            // turned shapes: domes, spires, turrets
      const pr = prof || [[1, 0], [0, 1]], k = B(kind), at = (i, j) => { const a = (i + .5) / n * Math.PI * 2; return [x + Math.cos(a) * r * pr[j][0], y + h * pr[j][1], z + Math.sin(a) * r * pr[j][0]]; };
      for (let i = 0; i < n; i++) for (let j = 0; j < pr.length - 1; j++) k.quad(at(i + 1, j), at(i, j), at(i, j + 1), at(i + 1, j + 1), [i * 2 * r / n, pr[j][1] * h / 2, (i + 1) * 2 * r / n, pr[j + 1][1] * h / 2], col);
    }
    const pole = (x, z, y, h) => { cone('trim', x, z, y, .09, h, 6, C('#e9e2d2'), [[1, 0], [.5, 1]]); cone('trim', x, z, y + h, .16, .3, 6, C('#d8b04a'), [[0, 0], [1, .5], [0, 1]]); };
    function mansard(b, H, trim, roofC) {
      const r = b.r, i = inset(r, 1.15), h = 2.5;
      r.forEach((a, k) => {
        const c = r[(k + 1) % r.length], a2 = i[k], c2 = i[(k + 1) % r.length], F = frame(a, c); if (F.L < .05) return;
        B('shingle').quad([c[0], H, c[1]], [a[0], H, a[1]], [a2[0], H + h, a2[1]], [c2[0], H + h, c2[1]], [0, 0, F.L / 2, 1.4], roofC); bar(B('trim'), F, -.3, F.L + .3, H - .25, H + .08, 0, .38, trim);
        const n = Math.floor((F.L - 1) / 2.7); for (let j = 0; j < n; j++) { const u = (j + .5) * F.L / n; if (blocked(b, F, u, H + 1)) continue; bar(B('trim'), F, u - .62, u + .62, H + .2, H + 2, -1.1, -.12, trim); bar(B('trim'), F, u - .75, u + .75, H + 2, H + 2.18, -1.1, .02, trim); rect(B('win'), F, u - .42, H + .35, u + .42, H + 1.85, -.1, cellUV(0, 4), C('#fff')); }
      });
      flat(B('tin'), i, H + h, 2, C('#8c857c'));
    }

    /* ---- one building ---- */
    function raise(b) {
      const h = b.h1, h2 = hash(b.id + 'x'), shop = b.kind === 'shop', barn = b.kind === 'barn', stone = b.id === '35-0258', brick = b.m === 'brick';
      const mat = b.t ? 'trim' : stone ? 'stone' : brick ? 'brick' : barn ? 'batten' : 'clap';
      const col = b.t ? C('#efe8d6') : stone ? C('#fff') : brick ? C(pick(BRICK, h)) : barn ? C(pick(['#8a5546', '#8f7f68', '#9a9184', '#b7a88c', '#7d6a55', '#c9bda4'], h)) : b.kind === 'church' || b.kind === 'school' ? C('#f1ead8') : C(pick(shop || b.kind === 'hall' ? SHOPC : HOUSE, h));
      const trim = brick ? C(pick(['#d9ccb0', '#5b2f27', '#c9b995'], h2)) : barn ? C('#e4dac4') : C(pick(TRIM, h2)), roofC = b.t ? C('#ffffff') : C(pick(ROOF, h2 * 7 % 1)), shutter = b.kind === 'house' && h2 > .55 ? C(pick(['#4c5f4a', '#35514f', '#6b3a2f'], h)) : null;
      const H = b.H, para = b.pitch || FRENCH.has(b.id) ? 0 : shop ? .55 : .4, full = Math.max(1, Math.floor(b.st)), n = b.r.length;
      let door = -1; if (!shop) { let bl = 0; b.e.forEach((e, i) => { const L = Math.hypot(b.r[i][0] - b.r[(i + 1) % n][0], b.r[i][1] - b.r[(i + 1) % n][1]); const v = (e >= 0 ? 100 : 0) + L; if (L > 1.7 && v > bl) { bl = v; door = i; } }); }
      b.r.forEach((a, i) => {
        const c = b.r[(i + 1) % n], F = frame(a, c); if (F.L < .05) return; wall(b, F, 0, H + para, mat, col);
        const street = b.e[i] >= 0, sf = shop && street && b.e[i] < 6.5 && F.L > 1.8 && !stone;
        if (b.base > .3 && !barn) rect(B('brick'), F, 0, 0, F.L, Y0 + b.base, .04, [0, 0, F.L / 2, .35], C('#c9b8ac'));
        if (!brick && F.L > 1.2) for (const u of [0, F.L - .16]) rect(B('trim'), F, u, 0, u + .16, H, .03, FULL, trim);
        if (sf) {
          const s = b.signs.filter(x => x.e === i).map(x => ({ ...x, u: F.L - x.o })).sort((p, q) => p.u - q.u), cut = [0];
          for (let k = 1; k < s.length; k++) cut.push(Math.min(F.L - 1.5 * (s.length - k), Math.max(cut[k - 1] + 1.5, (s[k - 1].u + s[k].u) / 2))); cut.push(F.L);
          if (s.length > 0) s.forEach((x, k) => cut[k + 1] - cut[k] > 1 && shopfront(b, F, cut[k], cut[k + 1], x, b.p, trim, i + '.' + k));
          else { const lots = b.signs.length && F.L > 5 ? 0 : Math.max(1, Math.round(F.L / 6)); for (let k = 0; k < lots; k++) shopfront(b, F, k * F.L / lots, (k + 1) * F.L / lots, null, b.p, trim, i + '.' + k); b['bare' + i] = !lots; }
        } else if (!shop || stone) b.signs.filter(x => x.e === i && x.t).forEach(x => { const small_ = b.kind === 'house', w = Math.min(F.L - .4, Math.max(small_ ? 2 : 3, x.t.length * (small_ ? .24 : .42))), bh = small_ ? .42 : .75, u = Math.max(w / 2 + .2, Math.min(F.L - w / 2 - .2, F.L - x.o)); let d = .12, y = Y0 + b.base + b.fh[0] - .55; if (b.p) for (let q = .4; q < 5; q += .2) { const p = F.at(u, 0, q); if (b.p.some(r => inside(r, p[0], p[2]))) { d = q + .42; y = Y0 + b.base + 2.75; } } board(F, u - w / 2, u + w / 2, y, y + bh, d, x.t, '', Math.floor(h * 99)); });
        /* windows */
        const sp = barn ? 3.4 : b.kind === 'church' ? 3 : shop || brick ? 2.05 : 2.35, k = b.t ? 0 : Math.floor((F.L - .7) / sp + .35), ww = barn ? .7 : b.kind === 'church' ? 1.1 : .92, big = b.id === '35-0009' || b.kind === 'church' || (stone && true) || (brick && h > .6);
        for (let f = 0; f < full; f++) {
          if (f === 0 && sf && !b['bare' + i]) continue; if (b.kind === 'church' && f) continue;
          const y = Y0 + b.base + (f ? b.fh[0] + (f - 1) * b.fh[1] : 0) + (barn ? 1.1 : .72), wh = barn ? .9 : b.kind === 'church' ? 3 : Math.min(b.fh[f ? 1 : 0] - 1.15, 1.95);
          for (let j = 0; j < k; j++) {
            const u = (j + .5) * F.L / k; if (blocked(b, F, u, y)) continue;
            if (f === 0 && i === door && j === Math.floor(k / 2)) { const w = barn ? 2.4 : 1.1, t = barn ? 2.5 : 2.45; if (F.L > w + .3) { rect(B('shop'), F, u - w / 2, Y0 + b.base, u + w / 2, Y0 + b.base + t, .06, cellUV(barn ? 5 : 4, 7), barn ? trim : C('#fff')); if (!b.path) b.path = F.at(u, 0, 1); if (!b.p && b.base > .3) for (let s = 0; s < 3; s++) bar(B('trim'), F, u - .8, u + .8, 0, Y0 + b.base - s * .2, s * .3, (s + 1) * .3, C('#9c8d76')); continue; } }
            if (barn && (hash(b.id + i + j + f) > .55)) continue;
            window_(b, F, u, y, ww, wh, big && f === full - 1 || b.kind === 'church' ? 3 : barn ? 2 : Math.floor(hash(b.id + i + '/' + j + f) * 2), trim, shutter);
          }
        }
        if (!b.pitch && !FRENCH.has(b.id) && !(barn || blocked(b, F, F.L / 2, H + 1))) {       // cornice
          const T_ = B('trim'), big_ = street ? 1 : .5; if (street) { bar(T_, F, -.05, F.L + .05, H - .42, H + .1, 0, .12, trim); for (let u = .3; u < F.L; u += 1.05) bar(T_, F, u - .07, u + .07, H - .34, H + .12, .1, .36, trim); }
          bar(T_, F, -.12 * big_, F.L + .12 * big_, H + .1, H + para + (street ? .1 : .02), -.12, .48 * big_, trim);
        }
      });
      const top = b.kind === 'church' ? '#6d6a68' : null;
      if (FRENCH.has(b.id)) mansard(b, H, trim, C('#6b6660'));
      else if (b.pitch && b.q.length) { b.q.forEach((q, i) => gable(b, q, H, mat, col, top ? C(top) : roofC, trim, !i)); flat(B('tin'), b.r, H, 2, C('#8c857c')); }
      else flat(B('tin'), b.r, H, 2, C('#a39c92'));
      if (b.p) { b.p.forEach(r => porch(b, r, trim, shop || b.id === '36-0001')); }
      special(b, H, trim);
    }
    const nearest = (b, x, z) => b.r.reduce((m, p) => Math.hypot(p[0] - x, p[1] - z) < Math.hypot(m[0] - x, m[1] - z) ? p : m);
    function special(b, H, trim) {
      const cx = (b.bb[0] + b.bb[2]) / 2, cz = (b.bb[1] + b.bb[3]) / 2, toC = (p, d) => { const l = Math.hypot(cx - p[0], cz - p[1]); return [p[0] + (cx - p[0]) / l * d, p[1] + (cz - p[1]) / l * d]; }, slate = C('#77726b');
      if (b.id === '35-0009') {                    // north-west corner, Main and Cookman
        const [x, z] = toC(nearest(b, b.bb[0] + 4, b.bb[1]), 3.7), P = [[1, 0], [1.02, .18], [.96, .45], [.82, .72], [.62, .92], [.5, 1]];
        const save = [x, z]; cone('shingle', ...save, H + .5, 3.3, 5.2, 12, C('#a29c92'), P); cone('trim', x, z, H + 5.7, 1.6, .75, 4, C('#5a5048'), [[1, 0], [1.5, .8], [1.5, 1]]); cone('tin', x, z, H + 6.45, 2.4, .1, 4, slate, [[1, 0], [0, 1]]); pole(x, z, H + 6.5, 6);
      }
      if (b.id === '35-0016') { const [x, z] = toC(nearest(b, b.bb[0] + 2, b.bb[3] - 3), 2.6); cone('shingle', x, z, H + .6, 3, 1.5, 12, slate, [[1, 0], [.92, .4], [.7, .75], [.35, .96], [0, 1]]); pole(x, z, H + 2, 8); }
      if (b.id === '35-0258') { const q = b.q[0]; hip(q, H, 4.2, C('#6f655c')); const [x, z] = toC(nearest(b, b.bb[2], b.bb[3]), 3); cone('stone', x, z, 0, 3.1, H + .6, 16, C('#fff'), [[1, 0], [1, 1]]); cone('shingle', x, z, H + .5, 3.6, 5.4, 16, C('#6f655c')); pole(x, z, H + 5.7, 2.5); for (const t of [.25, .8]) { const p = [lerp(b.bb[0], b.bb[2], t), lerp(b.bb[1], b.bb[3], .35)]; stack(p[0], p[1], H, 6.4, .6, 'stone'); } }
      if (b.id === '35-0021') { const [x, z] = toC(nearest(b, b.bb[0], b.bb[3]), 2.6); cone('brick', x, z, H, 2.8, 2, 4, C('#fff'), [[1, 0], [1, 1]]); cone('shingle', x, z, H + 2, 3.3, 4.4, 4, slate); pole(x, z, H + 6.2, 1.6); }
      if (b.id === '36-0094') { const q = b.q[0], x = cx, z = cz, y = H + 1.5; cone('clap', x, z, y, 2.2, 3.4, 4, C('#f1ead8'), [[1, 0], [1, 1]]); for (let i = 0; i < 8; i++) { const a = i / 8 * Math.PI * 2; stack(x + Math.cos(a) * 1.35, z + Math.sin(a) * 1.35, y + 3.4, 2.4, .1, 'trim', C('#f4efe2')); } cone('trim', x, z, y + 5.8, 1.9, .3, 8, C('#f4efe2'), [[0, 0], [1, .01], [1, 1]]); cone('shingle', x, z, y + 6.1, 1.9, 2.4, 8, slate, [[1, 0], [.8, .4], [.3, .7], [0, 1]]); pole(x, z, y + 8.4, 1.4); }
      if (b.id === '35-0019') { const [x, z] = toC(nearest(b, b.bb[0], b.bb[1]), 2.4); cone('clap', x, z, 0, 2.7, H + 4, 4, C('#f1ead8'), [[1, 0], [1, 1]]); cone('shingle', x, z, H + 4, 3.1, 9, 4, slate); }
    }
    function stack(x, z, y, h, r, mat, c = C('#fff')) { const G = { at: (u, yy, o = 0) => [x + u, yy, z + o] }; bar(B(mat), G, -r, r, y, y + h, -r, r, c); }
    function hip(q, H, rise, c) {
      let [cx, cz, w, d, a] = q; if (d > w) { [w, d] = [d, w]; a += Math.PI / 2; } const ca = Math.cos(a), sa = Math.sin(a), P = (u, v, y) => [cx + ca * u - sa * v, y, cz + sa * u + ca * v], W = w / 2 + .4, D = d / 2 + .4, r = W - D, R = B('shingle');
      R.quad(P(-W, D, H + .5), P(W, D, H + .5), P(r, 0, H + rise), P(-r, 0, H + rise), [0, 0, w / 2, 3], c); R.quad(P(W, -D, H + .5), P(-W, -D, H + .5), P(-r, 0, H + rise), P(r, 0, H + rise), [0, 0, w / 2, 3], c);
      R.tri(P(W, D, H + .5), P(W, -D, H + .5), P(r, 0, H + rise), [0, 0], [d / 2, 0], [d / 4, 3], c); R.tri(P(-W, -D, H + .5), P(-W, D, H + .5), P(-r, 0, H + rise), [0, 0], [d / 2, 0], [d / 4, 3], c);
    }

    /* ---- ground ---- */
    const TX = once('TX', () => ({ road: Art.ground('#b9a27f', '90,66,40', 30000, true), walk: Art.walk(), dirt: Art.ground('#a99674', '80,66,40', 26000), yard: Art.ground('#93a064', '50,70,24', 16000), land: Art.ground('#a3a871', '70,80,34', 16000), lake: Art.ground('#6f9ba0', '40,74,84', 0), sand: Art.ground('#e6d6ad', '150,120,70', 20000), deck: Art.batten(), wood: Art.batten(), ripples: Art.ripples(), track: Art.track(), leaves: Art.leaves(), far: Art.far() }));
    for (const x of [TX.lake]) x.repeat.set(1 / 40, 1 / 40); const shape = (rs) => { const s = new THREE.Shape(rs[0].map(p => new THREE.Vector2(p[0], -p[1]))); s.holes = rs.slice(1).map(h => new THREE.Path(h.map(p => new THREE.Vector2(p[0], -p[1])))); return s; };
    const slab = (list, y, t, rep, h) => { t.repeat.set(1 / rep, 1 / rep); const g = h ? new THREE.ExtrudeGeometry(list.map(shape), { depth: h, bevelEnabled: false }) : new THREE.ShapeGeometry(list.map(shape)); const m = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ map: t })); m.rotation.x = -Math.PI / 2; m.position.y = y; m.receiveShadow = true; town.add(m); return m; };
    slab(T.land, -.03, TX.land, 12); slab(T.road, 0, TX.road, 9); slab(T.walk, 0, TX.walk, 3, .12); slab(T.sand, -.02, TX.sand, 9);
    if (T.deck) { TX.deck.rotation = Math.PI / 2 - .26; slab(T.deck, -.03, TX.deck, .8, .18); slab(T.isles, -.6, TX.yard, 9, .57); }
    const trade = new Set([0, 1, 2, 3, 5]), dusty = i => trade.has(i) || i > 18 && (() => { let a = 0, s = 0; for (const b of bs) if (b.b === i) { a += b.area; if (b.kind === 'shop' || b.kind === 'barn') s += b.area; } return a > 900 && s > a * .6; })(), dust = T.yard.map((_, i) => dusty(i)); slab(T.yard.filter((_, i) => !dust[i]).flat(), .13, TX.yard, 9); slab(T.yard.filter((_, i) => dust[i]).flat(), .13, TX.dirt, 9);
    M.walk = new THREE.MeshLambertMaterial({ map: TX.wood, vertexColors: true });
    const water = new THREE.Mesh(new THREE.ShapeGeometry(T.waters.map(w => shape([w]))), new THREE.MeshPhongMaterial({ map: TX.lake, normalMap: TX.ripples, normalScale: new THREE.Vector2(.5, .5), specular: '#c9c4b0', shininess: 160 })); water.rotation.x = -Math.PI / 2; water.position.y = -.5; town.add(water);
    T.waters.forEach((r, k) => { const n = r.length, sea = k === 3; r.forEach((a, i) => { const c = r[(i + 1) % n]; if (sea && a[0] > 1300 && c[0] > 1300) return; for (const f of [frame(c, a), frame(a, c)]) if (f.L > .01) rect(B('trim'), f, 0, -.6, f.L, -.02, 0, FULL, C(sea ? '#e6d6ad' : '#8a7a5a')); if (sea) { const G = frame(a, c), k = Math.max(1, Math.round(G.L / 5)), w = (u, j) => Math.sin((a[1] + G.tz * u) * .13 + j) * 1.1 + Math.sin((a[1] + G.tz * u) * .041 + j * 2) * 2; for (const [d, h, y] of [[1.2, 1.5, -.44], [9, .5, -.45]]) for (let j = 0; j < k; j++) { const u0 = j * G.L / k, u1 = (j + 1) * G.L / k, p = [G.at(u0, y, d + w(u0, d)), G.at(u1, y, d + w(u1, d)), G.at(u1, y, d + h + w(u1, d)), G.at(u0, y, d + h + w(u0, d))]; for (const q of [p, [...p].reverse()]) B('trim').quad(...q, FULL, C('#e9ece6')); } } }); });
    /* the railroad: two tracks as drawn, ties and rails made up */
    M.track = new THREE.MeshLambertMaterial({ map: TX.track, vertexColors: true });
    { const g = B('track'), t = B('trim'), n = T.rail.length; let run = 0; for (let i = 0; i < n - 1; i++) { const F = frame(T.rail[i + 1], T.rail[i]), v = F.L / 2.4; for (const o of [-2.1, 2.1]) { g.quad(F.at(0, .02, o + 1.5), F.at(F.L, .02, o + 1.5), F.at(F.L, .02, o - 1.5), F.at(0, .02, o - 1.5), [run, 0, run + v, 1], C('#fff')); for (const q of [-.72, .72]) bar(t, F, 0, F.L, .02, .15, o + q - .04, o + q + .04, C('#6a5548')); } run += v; } }
    for (const br of T.brooks || [T.brook]) { const n = br.length; for (let i = 0; i < n - 1; i++) { const F = frame(br[i + 1], br[i]); B('trim').quad(F.at(-.6, .16, 1.2), F.at(F.L + .6, .16, 1.2), F.at(F.L + .6, .16, -1.2), F.at(-.6, .16, -1.2), FULL, C('#6f9ba0')); } }
    if (T.deck) {                                 // piles under the boardwalk and piers where they stand in water
      const inW = (x, z) => T.waters.some(w => inside(w, x, z)), pile = C('#6b5a45');
      for (const [r] of T.deck) r.forEach((a, i) => { const F = frame(a, r[(i + 1) % r.length]); for (let u = 1; u < F.L; u += 4.5) { const q = F.at(u, 0, 0); if (inW(q[0], q[2])) cone('trim', q[0], q[2], -.7, .16, .72, 6, pile, [[1, 0], [1, 1]]); } });
    }
    if (T.wheel) ferris(...T.wheel);
    /* the wheel at the Palace: place and 67 foot width printed on sheet 24, the look made up */
    function ferris(x, z, a, r) {
      const K = B('trim'), ca = Math.cos(a), sa = Math.sin(a), y = r + 1.5, red = C('#a8372c'), pale = C('#efe6d2'), P = (t, q, o) => [x + ca * Math.cos(t) * q - sa * o, y + Math.sin(t) * q, z + sa * Math.cos(t) * q + ca * o];
      const beam = (p, q, w, c) => { const d = new THREE.Vector3(q[0] - p[0], q[1] - p[1], q[2] - p[2]).normalize(), s = new THREE.Vector3(-sa, 0, ca).multiplyScalar(w), v = new THREE.Vector3().crossVectors(d, s).setLength(w), at = (m, i, j) => [m[0] + s.x * i + v.x * j, m[1] + s.y * i + v.y * j, m[2] + s.z * i + v.z * j], k = [[1, 1], [-1, 1], [-1, -1], [1, -1]]; k.forEach((e, i) => { const f = k[(i + 1) % 4]; K.quad(at(p, ...e), at(p, ...f), at(q, ...f), at(q, ...e), FULL, c); K.quad(at(p, ...f), at(p, ...e), at(q, ...e), at(q, ...f), FULL, c); }); };
      const n = 24; for (const o of [-1, 1]) { for (let i = 0; i < n; i++) { const t = i / n * Math.PI * 2, u = (i + 1) / n * Math.PI * 2; beam(P(t, r, o), P(u, r, o), .09, red); beam(P(t, r * .72, o), P(u, r * .72, o), .05, pale); if (i % 2 === 0) beam(P(t, .4, o), P(t, r, o), .06, pale); } for (const s of [-1, 1]) beam([x + ca * s * 4.5 - sa * o * 1.7, 0, z + sa * s * 4.5 + ca * o * 1.7], [x - sa * o * 1.4, y, z + ca * o * 1.4], .16, C('#5b4632')); }
      beam(P(0, 0, -1.9), P(0, 0, 1.9), .2, C('#3b2b26'));
      for (let i = 0; i < 12; i++) { const p = P(i / 12 * Math.PI * 2, r, 0), G = { at: (u, yy, o = 0) => [p[0] + ca * u - sa * o, yy, p[2] + sa * u + ca * o] }; beam(P(i / 12 * Math.PI * 2, r, -1), P(i / 12 * Math.PI * 2, r, 1), .05, pale); for (const m of [1, -1]) bar(K, { at: (u, yy, o = 0) => G.at(u * m, yy, o * m) }, -.75, .75, p[1] - 1.5, p[1] - .8, -.6, .6, C(['#2f3d33', '#6b2a22', '#c9a35a'][i % 3])); }
    }
    flush(town);

    /* ---- raise every block, letting the page breathe ---- */
    const by = T.blocks.map(() => []); bs.forEach(b => by[b.b].push(b));
    const box = T.blocks.map((r, i) => { const o = [1e9, 1e9, -1e9, -1e9]; for (const [x, z] of r) { o[0] = Math.min(o[0], x); o[1] = Math.min(o[1], z); o[2] = Math.max(o[2], x); o[3] = Math.max(o[3], z); } for (const b of by[i]) { o[0] = Math.min(o[0], b.bb[0]); o[1] = Math.min(o[1], b.bb[1]); o[2] = Math.max(o[2], b.bb[2]); o[3] = Math.max(o[3], b.bb[3]); } return o; });
    const away = (i, x, z) => { const b = box[i]; return Math.hypot(Math.max(b[0] - x, 0, x - b[2]), Math.max(b[1] - z, 0, z - b[3])); };
    const spots = T.blocks.map(() => []), wires = []; T.blocks.forEach((_, i) => plant(i)); trunks();
    /* far off, every block is one plain mesh; near the walker it is raised in full and the plain one hides */
    M.far = new THREE.MeshLambertMaterial({ map: TX.far, vertexColors: true });
    const lite = T.blocks.map((_, i) => { const m = plainBlock(i); if (m) town.add(m); return m; });
    const full = T.blocks.map(() => null), REACH = small ? 170 : 300; let job = null;
    function* raiseBlock(i) {
      const g = new THREE.Group(), b0 = by[i]; g.name = 'block-' + i; const mine = {}, old = () => { bk = mine; SM = mats; S = signs; }, mats = {}, signs = Art.Signs(Math.max(1, Math.min(64, b0.reduce((s, b) => s + b.signs.length, 0) + 1)), small ? .6 : 1);
      for (let k = 0; k < b0.length; k++) { old(); raise(b0[k]); if (k % 2) yield; }
      old(); streetside(i); signs.done().forEach((t, k) => { mats['sign' + k] = new THREE.MeshLambertMaterial({ vertexColors: true, map: t }); }); yield;
      old(); flush(g); bk = {}; g.traverse(o => { if (o.isMesh) o.geometry.computeBoundingSphere(); }); if (spots[i].length) trees(spots[i], g); g.userData.mats = mats; return g;
    }
    const drop = i => { const g = full[i]; full[i] = null; if (lite[i]) lite[i].visible = true; town.remove(g); g.traverse(o => { if (o.isInstancedMesh) o.dispose(); else if (o.isMesh) o.geometry.dispose(); }); for (const k in g.userData.mats) { g.userData.mats[k].map.dispose(); g.userData.mats[k].dispose(); } };
    /* called every frame with a few milliseconds to spend; returns how many near blocks are still to come */
    function stream(x, z, ms, reach = REACH) {
      const t = performance.now(); let left = 0;
      for (;;) {
        if (!job) { let best = reach, i = -1; left = 0; T.blocks.forEach((_, k) => { if (full[k]) return; const d = away(k, x, z); if (d < reach) { left++; if (d < best) { best = d; i = k; } } }); if (i < 0) break; job = { i, g: raiseBlock(i) }; }
        const r = job.g.next(); if (r.done) { const i = job.i; full[i] = r.value; town.add(r.value); if (lite[i]) lite[i].visible = false; job = null; } if (performance.now() - t > ms) { left = Math.max(left, 1); break; }
      }
      full.forEach((g, i) => g && away(i, x, z) > REACH + 60 && drop(i)); return left;
    }

    function plainBlock(i) {
      const K = new Bucket(), flat1 = [.02, .02, .02, .02], w0 = [.02, .02];
      for (const b of by[i]) {
        const h = b.h1, h2 = hash(b.id + 'x'), barn = b.kind === 'barn', brick = b.m === 'brick', col = b.t ? C('#efe8d6') : brick ? C('#b98672') : barn ? C(pick(['#8a5546', '#8f7f68', '#9a9184', '#b7a88c', '#7d6a55', '#c9bda4'], h)) : b.kind === 'church' || b.kind === 'school' ? C('#f1ead8') : C(pick(b.kind === 'shop' || b.kind === 'hall' ? SHOPC : HOUSE, h)), roof = b.t ? C('#f3eee0') : C(pick(ROOF, h2 * 7 % 1)), fl = Math.max(1, Math.floor(b.st)), n = b.r.length;
        col.multiplyScalar(.93);
        for (let k = 0; k < n; k++) { const F = frame(b.r[k], b.r[(k + 1) % n]); if (F.L < .3) continue; const u = barn ? 0 : Math.floor((F.L - .7) / 2.35 + .35); K.quad(F.at(0, 0), F.at(F.L, 0), F.at(F.L, b.H), F.at(0, b.H), u ? [0, -b.base / 3.2, u, fl] : flat1, col); }
        flat(K, b.r, b.H, 1e9, C(b.pitch ? '#8c857c' : '#a39c92'));
        if (b.pitch) for (const q of b.q) { let [cx, cz, w, d, a] = q; if (d > w) { [w, d] = [d, w]; a += Math.PI / 2; } const rise = Math.min(d * (barn ? .3 : b.kind === 'church' ? .62 : .42), b.kind === 'church' ? 8 : 4.6), ca = Math.cos(a), sa = Math.sin(a), P = (u, v, y) => [cx + ca * u - sa * v, y, cz + sa * u + ca * v], W = w / 2 + .3, D = d / 2 + .35, y = b.H - .15, t = b.H + rise; K.quad(P(-W, D, y), P(W, D, y), P(W, 0, t), P(-W, 0, t), flat1, roof); K.quad(P(W, -D, y), P(-W, -D, y), P(-W, 0, t), P(W, 0, t), flat1, roof); for (const e of [1, -1]) K.tri(P(e * w / 2, e * d / 2, b.H), P(e * w / 2, -e * d / 2, b.H), P(e * w / 2, 0, t), w0, w0, w0, col); }
        if (b.p) for (const r of b.p) { flat(K, r, b.kind === 'shop' ? 3.6 : b.base + 3.1, 1e9, C('#8d857a')); r.forEach((a, k) => { const F = frame(a, r[(k + 1) % r.length]); if (F.L > .5) K.quad(F.at(0, b.base + 2.75), F.at(F.L, b.base + 2.75), F.at(F.L, b.base + 3.1), F.at(0, b.base + 3.1), flat1, C('#efe8d8')); }); }
      }
      for (const [x, z, s, a] of spots[i]) { const g0 = C('#5f7a45').multiplyScalar(.85 + (a % 1) * .3), g1 = g0.clone().multiplyScalar(.72), at = (k, r, y) => [x + Math.cos(a + k * 1.2566) * r * s, y * s, z + Math.sin(a + k * 1.2566) * r * s]; for (let k = 0; k < 5; k++) { K.quad(at(k + 1, 1.3, 3.4), at(k, 1.3, 3.4), at(k, 2.3, 5.2), at(k + 1, 2.3, 5.2), flat1, g1, g0); K.quad(at(k + 1, 2.3, 5.2), at(k, 2.3, 5.2), at(k, 1.1, 7.3), at(k + 1, 1.1, 7.3), flat1, g0); K.tri(at(k + 1, 1.1, 7.3), at(k, 1.1, 7.3), [x, 7.7 * s, z], w0, w0, w0, g0); } for (let k = 0; k < 3; k++) { const p = (j, y) => [x + Math.cos(j * 2.094) * .17 * s, y * s, z + Math.sin(j * 2.094) * .17 * s]; K.quad(p(k + 1, 0), p(k, 0), p(k, 3.8), p(k + 1, 3.8), flat1, C('#6f5d49')); } }
      if (!K.p.length) return null; const m = K.mesh(M.far); m.name = 'plain-' + i; return m;
    }

    /* ---- fences, trees and poles along each block side ---- */
    function sides(i, f) {
      const r = T.blocks[i], n = r.length; let A = 0; r.forEach((p, k) => { const q = r[(k + 1) % n]; A += p[0] * q[1] - q[0] * p[1]; });
      r.forEach((p, k) => {
        let a = p, c = r[(k + 1) % n]; if (A < 0) [a, c] = [c, a]; const F = frame(a, c), name = T.names[i][k]; if (!name) return;
        f(F, name, (u, o, d) => { const q = F.at(u, 0, o); for (const b of by[i]) { const R = b.f || b.r; if (q[0] < b.bb[0] - d || q[0] > b.bb[2] + d || q[2] < b.bb[1] - d || q[2] > b.bb[3] + d) continue; if (inside(R, q[0], q[2])) return b; for (let j = 0; j < R.length; j++) if (segd(q[0], q[2], R[j], R[(j + 1) % R.length]) < d) return b; } return null; });
      });
    }
    function plant(i) {
      Art.seed(i * 7919 + 13);
      sides(i, (F, name, near) => {
        const busy = /Main|Cookman/.test(name) && i < 19;
        for (let u = i === 14 && name === 'Bond Street' ? 1e9 : 5 + rnd() * 3; u < F.L - 4; u += (by[i].length > 3 ? 8.5 : 15) + rnd() * 3) { const b = near(u, 0, busy ? 6 : 3); if (busy && Math.abs((u - 6 + 17) % 34 - 17) < 4 || b && b.kind === 'shop' || (busy && rnd() < .5)) continue; const q = F.at(u, 0, 2.9); if (find(q[0], q[2]) || T.deck && T.deck.some(r => inside(r[0], q[0], q[2]))) continue; spots[i].push([q[0], q[2], .75 + rnd() * .55, rnd() * 6]); }
      });
    }
    function trunks() { T.blocks.forEach((_, i) => sides(i, (F, name) => { if (/Main|Cookman/.test(name)) for (let u = 6; u < F.L; u += 34) { const q = F.at(u, 0, 3.15), W = B('trim'), c = C('#6d5a45'), G = frame([q[0], q[2]], [q[0] - F.nx, q[2] - F.nz]); if (find(q[0], q[2])) continue; cone('trim', q[0], q[2], 0, .15, 10.5, 7, c, [[1, 0], [.65, 1]]); for (const y of [9.9, 9.2, 8.5]) bar(W, G, .05, 1.95, y, y + .1, -.06, .06, c); wires.push([q, F]); } })); flush(town); }
    function streetside(i) {
      sides(i, (F, name, near) => {
        const o0 = F.at(0, 0), paths = by[i].filter(b => b.path && b.kind !== 'barn').map(b => (b.path[0] - o0[0]) * F.tx + (b.path[2] - o0[2]) * F.tz), m = by[i].length < 3 ? 0 : Math.floor((F.L - 1) / 2.4);
        for (let j = 0; j < m; j++) { const u = .5 + j * 2.4; if (near(u + 1.2, 0, 1.9) || near(u + 1.2, 0, 11)?.kind === 'shop' || (i > 18 && !near(u + 1.2, -12, 13)) || paths.some(x => Math.abs(x - u - 1.2) < 1.3)) continue; rect(B('fence'), F, u, Y0, u + 2.4, Y0 + 1.05, 0, [0, 0, 1, 1], C('#f6f1e4')); }
      });
    }
    let leafM, leafG, trunkG; { const K = small ? 60 : 110; leafs(K); }
    function leafs(K) {
      leafM = new THREE.MeshLambertMaterial({ map: TX.leaves, alphaTest: .45, side: THREE.DoubleSide, vertexColors: true });
      const Lf = new Bucket(), Tr = new Bucket(); bk = { trim: Tr };
      for (let i = 0; i < K; i++) { const a = i * 2.4, y = 1 - 2 * (i + .5) / K, m = .72 + rnd() * .42, r = Math.sqrt(1 - y * y) * m, c = [Math.cos(a) * r * 2.2, 5.3 + y * 2.3 * m, Math.sin(a) * r * 2.2], s = .62 + rnd() * .3, e = new THREE.Euler(rnd() * 6, rnd() * 6, rnd() * 6), q = [[-s, -s, 0], [s, -s, 0], [s, s, 0], [-s, s, 0]].map(v => { const w = new THREE.Vector3(...v).applyEuler(e); return [c[0] + w.x, c[1] + w.y, c[2] + w.z]; }); const v = .62 + .38 * (y + 1) / 2; Lf.quad(...q, FULL, new THREE.Color(v, v, v * .9)); }
      for (let i = 0; i < Lf.p.length; i += 3) { const x = Lf.p[i], y = Lf.p[i + 1] - 4.6, z = Lf.p[i + 2], l = Math.hypot(x, y, z); Lf.n[i] = x / l; Lf.n[i + 1] = y / l * .8 + .35; Lf.n[i + 2] = z / l; }
      cone('trim', 0, 0, 0, .19, 4.6, 7, C('#6f5d49'), [[1, 0], [.7, .5], [.4, 1]]);
      bk = {}; leafG = Lf.mesh(leafM).geometry; trunkG = Tr.mesh(M.trim).geometry;
    }
    function trees(list, g) { for (const [G, mat] of [[leafG, leafM], [trunkG, M.trim]]) { const m = new THREE.InstancedMesh(G, mat, list.length), o = new THREE.Object3D(); m.layers.set(1); list.forEach((t, i) => { o.position.set(t[0], .05, t[1]); o.scale.set(t[2], t[2] * 1.05, t[2]); o.rotation.y = t[3]; o.updateMatrix(); m.setMatrixAt(i, o.matrix); }); m.castShadow = true; m.computeBoundingSphere(); m.name = mat === leafM ? 'leaves' : 'trunks'; g.add(m); } }
    home = home || T.blocks[1][4]; for (let k = 0, n = 0; ; k++) { const left = stream(home[0], home[1], 60, 95); n = Math.max(n, left); tick(1 - left / (n + 1)); if (!left) break; await new Promise(r => setTimeout(r)); }
    return finish();

    /* the map itself: flat sheets, plain blocks in the map's own colours. Built the first time it is asked for */
    function mapView(x, z) {
      if (!mv) {
        const Q = T.mosaic, mt = new THREE.TextureLoader().load(PRE + 'town.webp'); mt.colorSpace = THREE.SRGBColorSpace; mt.anisotropy = 8; mv = [];
        const base = new THREE.Mesh(new THREE.PlaneGeometry(Q.w, Q.h), new THREE.MeshBasicMaterial({ map: mt, toneMapped: false })); base.rotation.x = -Math.PI / 2; base.position.set(Q.x0 + Q.w / 2, -.1, Q.z0 + Q.h / 2); maps.add(base);
        const TINT = { brick: '#efa9b4', frame: '#f7dc5e', frame_special: '#7fb287' }, sides_ = new Bucket(), ghost = new Bucket(), top = new Bucket(), tops = {}, ink = [], white = C('#fff');
        const basic = o => new THREE.MeshBasicMaterial({ toneMapped: false, vertexColors: true, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1, ...o }), add = m => { m.castShadow = m.receiveShadow = false; maps.add(m); return m; };
        T.sheets.forEach(s => { tops[s.l] = new Bucket(); });
        bs.forEach(b => { const r = b.f || b.r, H = b.H, c = C(TINT[b.m] || TINT.frame), sh = T.sheets.find(s => s.l === b.sh); r.forEach((a, i) => { const q = r[(i + 1) % r.length], F = frame(a, q); if (F.L < .03) return; const sd = c.clone().multiplyScalar(.8 + .2 * Math.abs(F.nz)); (b.guess ? ghost : sides_).quad(F.at(0, 0), F.at(F.L, 0), F.at(F.L, H), F.at(0, H), FULL, sd); ink.push(a[0], H, a[1], q[0], H, q[1], a[0], 0, a[1], a[0], H, a[1]); });
          for (const [Bt, e] of [[top, Q], [tops[sh.l], sh]]) { const k = Bt.t.length; flat(Bt, r, H, 1, white); for (let i = k, p = k / 2 * 3; i < Bt.t.length; i += 2, p += 3) { Bt.t[i] = (Bt.p[p] - e.x0) / e.w; Bt.t[i + 1] = 1 - (Bt.p[p + 2] - e.z0) / e.h; } } });
        add(sides_.mesh(basic())); add(ghost.mesh(basic({ transparent: true, opacity: .38, depthWrite: false }))); add(top.mesh(basic({ map: mt })));
        const lg = new THREE.BufferGeometry(); lg.setAttribute('position', new THREE.Float32BufferAttribute(ink, 3)); maps.add(new THREE.LineSegments(lg, new THREE.LineBasicMaterial({ color: '#3a2c20' })));
        T.sheets.forEach((s, i) => mv.push({ s, i, tops: tops[s.l], g: null })); mv.basic = basic; mv.add = add;
      }
      /* the sharp scans of the nearest sheets only */
      const near = mv.map(m => [Math.hypot(Math.max(m.s.x0 + m.s.w * .15 - x, 0, x - m.s.x0 - m.s.w * .85), Math.max(m.s.z0 + m.s.h * .15 - z, 0, z - m.s.z0 - m.s.h * .85)), m]).sort((a, b) => a[0] - b[0]).slice(0, small ? 2 : 4).map(q => q[1]);
      for (const m of mv) {
        const want = maps.visible && near.includes(m); if (want && !m.g) {
          m.g = new THREE.Group(); maps.add(m.g); const g = m.g, img = new Image(); img.onload = () => { if (m.g !== g) return; let src = img; if (small) { const [c, x2] = Art.cv(2048, Math.round(2048 * img.height / img.width)); x2.drawImage(img, 0, 0, c.width, c.height); src = c; }
            const t = new THREE.Texture(src); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; t.needsUpdate = true; m.t = t; const p = new THREE.Mesh(new THREE.PlaneGeometry(m.s.w, m.s.h), new THREE.MeshBasicMaterial({ map: t, transparent: true, alphaTest: .5, toneMapped: false })); p.rotation.x = -Math.PI / 2; p.position.set(m.s.x0 + m.s.w / 2, .01 + m.i * .002, m.s.z0 + m.s.h / 2); g.add(p);
            if (m.tops.p.length) { const q = m.tops.mesh(mv.basic({ map: t, polygonOffsetFactor: 0, polygonOffsetUnits: 0 })); q.castShadow = q.receiveShadow = false; g.add(q); } }; img.src = `${PRE}sheet${m.s.l}.webp`;
        } else if (!want && m.g) { maps.remove(m.g); m.g.traverse(o => { if (o.isMesh) { o.geometry.dispose(); o.material.dispose(); } }); if (m.t) m.t.dispose(); m.g = m.t = null; }
      }
    }
    function finish() {
      maps.visible = false; const bounds = r => r.reduce((m, p) => [Math.min(m[0], p[0]), Math.min(m[1], p[1]), Math.max(m[2], p[0]), Math.max(m[3], p[1])], [1e9, 1e9, -1e9, -1e9]);
      /* hydrants, where the sheets mark D.H. */
      T.hydrants.forEach(([x, z]) => { cone('trim', x, z, 0, .17, .75, 8, C('#8c2f22'), [[1.25, 0], [1.25, .1], [1, .1], [1, .8], [1.2, .82], [.8, .95], [0, 1]]); for (const s of [-1, 1]) cone('trim', x + s * .2, z, .42, .1, .16, 6, C('#8c2f22'), [[0, 0], [1, .1], [1, .9], [0, 1]]); }); flush(town);
      /* wires */
      const w = []; wires.forEach(([q, F], i) => { const n = wires[i + 1]; if (!n || Math.hypot(n[0][0] - q[0], n[0][2] - q[2]) > 45) return; for (const y of [9.98, 9.28]) for (const o of [-.8, .8]) for (let k = 0; k < 8; k++) for (const t of [k / 8, (k + 1) / 8]) w.push(lerp(q[0], n[0][0], t) + F.nx * o, y + .08 - Math.sin(t * Math.PI) * .7, lerp(q[2], n[0][2], t) + F.nz * o); });
      const wg = new THREE.BufferGeometry(); wg.setAttribute('position', new THREE.Float32BufferAttribute(w, 3)); town.add(new THREE.LineSegments(wg, new THREE.LineBasicMaterial({ color: '#4a443c' })));
      const dk = (T.deck || []).map(p => [bounds(p[0]), p]), decked = (x, z) => dk.some(([b, r]) => inb(b, x, z) && inside(r[0], x, z) && !r.slice(1).some(h => inside(h, x, z))), wb = T.waters.map(bounds), kb = T.walk.map(p => bounds(p[0])), inb = (b, x, z) => x >= b[0] && x <= b[2] && z >= b[1] && z <= b[3], wet = (x, z) => T.waters.some((w, i) => inb(wb[i], x, z) && inside(w, x, z)) && !decked(x, z), paved = (x, z) => decked(x, z) || T.walk.some((r, i) => inb(kb[i], x, z) && inside(r[0], x, z) && !r.slice(1).some(h => inside(h, x, z)));
      return { stream, mapView, full, lite, REACH, away, wet, paved, town, maps, find, grid, key, inside, segd, frame, PHOTO, FRENCH, Bucket, bar, C, cone: (B2, ...a) => { const s = bk; bk = { trim: B2 }; cone('trim', ...a); bk = s; }, mat: M.trim, water };
    }
  }
  return { build };
})();
