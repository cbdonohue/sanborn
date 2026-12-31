/* People, horses and carriages. All made up, for scale and company. */
const Life = (() => {
  function build(T, W, small) {
    const { Bucket, C } = W, scene = W.town, cv = (b, ...a) => W.cone(b, ...a), skin = ['#e2b796', '#c98f68', '#8a5a3c', '#edc7a8'];
    const lathe = (B, x, z, y, h, col, pr, n = 9) => cv(B, x, z, y, 1, h, n, C(col), pr);
    function woman(dress, top, hat, sk, par) {
      const B = new Bucket(); lathe(B, 0, 0, .02, 1, dress, [[.36, 0], [.33, .25], [.24, .65], [.13, 1]]); lathe(B, 0, .0, 1.0, .42, top, [[.13, 0], [.19, .45], [.17, .8], [.06, 1]]);
      for (const s of [-1, 1]) lathe(B, s * .2, .03, .92, .46, top, [[.035, 0], [.055, .6], [.07, 1]], 6);
      lathe(B, 0, 0, 1.4, .27, sk, [[.05, 0], [.06, .2], [.1, .5], [.09, .8], [0, 1]]); lathe(B, 0, -.03, 1.56, .16, '#4b3424', [[.1, 0], [.115, .5], [.05, 1]]); lathe(B, 0, .02, 1.62, .16, hat, [[.24, 0], [.24, .12], [.11, .2], [.1, .8], [0, 1]]);
      if (par) { lathe(B, .24, .1, 1.1, 1.1, '#6b5139', [[.012, 0], [.012, 1]], 5); lathe(B, .24, .1, 1.98, .3, par, [[.62, 0], [.46, .5], [.2, .88], [0, 1]], 10); }
      return B;
    }
    function man(coat, legs, hat, sk) {
      const B = new Bucket(); for (const s of [-1, 1]) lathe(B, s * .09, s * .08, .02, .85, legs, [[.065, 0], [.075, .5], [.1, 1]], 7);
      lathe(B, 0, 0, .72, .78, coat, [[.2, 0], [.18, .35], [.22, .75], [.17, .93], [.06, 1]]); for (const s of [-1, 1]) lathe(B, s * .24, .02, .78, .64, coat, [[.045, 0], [.055, .6], [.075, 1]], 6);
      lathe(B, 0, 0, 1.48, .27, sk, [[.055, 0], [.065, .2], [.1, .5], [.09, .8], [0, 1]]); lathe(B, 0, .02, 1.66, .18, hat, [[.17, 0], [.17, .1], [.115, .16], [.11, .7], [0, 1]]); return B;
    }
    const kinds = [woman('#5c6f7d', '#e9e2d2', '#d9c08a', skin[0], '#f3ead6'), woman('#7a3d3a', '#7a3d3a', '#3b2b26', skin[3]), woman('#d9cfb8', '#efe7d6', '#c9a35a', skin[1], '#c98f7e'), woman('#3d4a3f', '#c9bfa6', '#4a3a2c', skin[2]), man('#2f2c2b', '#4a4640', '#231f1c', skin[0]), man('#6a5a45', '#3f3a35', '#8b7350', skin[2]), man('#efe6d2', '#57636b', '#e6d39a', skin[1])];
    const per = small ? 6 : 11, walkers = [], o = new THREE.Object3D();
    const meshes = kinds.map(B => { const g = B.mesh(W.mat).geometry, m = new THREE.InstancedMesh(g, W.mat, per); m.castShadow = true; m.frustumCulled = false; scene.add(m); return m; });
    const path = r => { const s = [0]; r.forEach((p, i) => { const q = r[(i + 1) % r.length]; s.push(s[i] + Math.hypot(p[0] - q[0], p[1] - q[1])); }); return { r, s, L: s[r.length] }; };
    const along = (p, d) => { d = ((d % p.L) + p.L) % p.L; let i = 0; while (p.s[i + 1] < d) i++; const a = p.r[i], b = p.r[(i + 1) % p.r.length], t = (d - p.s[i]) / (p.s[i + 1] - p.s[i] || 1); return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, Math.atan2(b[0] - a[0], b[1] - a[1])]; };
    const loops = T.loops.map(path), busy = [1, 1, 5, 6, 2, 3, 5, 1, 0, 4, 8, 11, 7, 18, 12];
    let seed = 11; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;
    meshes.forEach((m, k) => { for (let i = 0; i < per; i++) { const p = loops[busy[(i * 3 + k * 2) % busy.length]]; walkers.push({ m, i, p, d: rnd() * p.L, v: (rnd() < .5 ? -1 : 1) * (.75 + rnd() * .55), o: (rnd() - .5) * 1.6, f: rnd() * 6, y: 0 }); } });
    /* horse and carriage */
    const rigs = []; const mk = (B, g) => { const m = B.mesh(W.mat); m.matrixAutoUpdate = true; g.add(m); return m; };
    function wheel(r) { const B = new Bucket(), c = C('#8c2f22'), t = C('#2b2420'), n = 18; for (let i = 0; i < n; i++) { const a = i / n * 6.2832, b = (i + 1) / n * 6.2832, P = (q, k, x) => [x, Math.sin(q) * k, Math.cos(q) * k]; for (const s of [1, -1]) { const x = s * .025; const v = [P(a, r - .07, x), P(b, r - .07, x), P(b, r, x), P(a, r, x)]; if (s < 0) v.reverse(); B.quad(...v, [0, 0, 1, 1], t); } B.quad(P(a, r, .025), P(b, r, .025), P(b, r, -.025), P(a, r, -.025), [0, 0, 1, 1], t); if (i % 2 === 0) for (const s of [1, -1]) { const w = .06, v = [P(a - w * 4, .06, s * .01), P(a + w * 4, .06, s * .01), P(a + w / 2.4, r - .05, s * .01), P(a - w / 2.4, r - .05, s * .01)]; if (s < 0) v.reverse(); B.quad(...v, [0, 0, 1, 1], c); } } return B; }
    const box = (B, x0, x1, y0, y1, z0, z1, c) => { const G = { at: (u, y, q = 0) => [u, y, q] }; W.bar(B, G, x0, x1, y0, y1, z0, z1, C(c)); const H = { at: (u, y, q = 0) => [-u, y, -q] }; W.bar(B, H, -x1, -x0, y0, y1, -z1, -z0, C(c)); };
    function tube(B, pts, c, n = 9) { const K = C(c), ring = pts.map(([x, y, z, r, ry], i) => { const p = pts[Math.max(0, i - 1)], q = pts[Math.min(pts.length - 1, i + 1)], dy = q[1] - p[1], dz = q[2] - p[2], l = Math.hypot(dy, dz) || 1; return Array.from({ length: n + 1 }, (_, k) => { const a = k / n * 6.2832, u = Math.cos(a) * r, v = Math.sin(a) * (ry || r); return [x + u, y + v * dz / l, z - v * dy / l]; }); }); for (let i = 0; i < ring.length - 1; i++) for (let k = 0; k < n; k++) B.quad(ring[i][k + 1], ring[i][k], ring[i + 1][k], ring[i + 1][k + 1], [0, 0, 1, 1], K); }
    function rig(coat, body, top, loop, d, v, parked) {
      const g = new THREE.Group(), H = new Bucket(), mane = '#241a14';
      tube(H, [[0, 1.22, -.86, .02], [0, 1.24, -.8, .2, .24], [0, 1.2, -.5, .29, .33], [0, 1.14, 0, .28, .32], [0, 1.18, .45, .27, .34], [0, 1.3, .7, .17, .27], [0, 1.6, .93, .11, .2], [0, 1.88, 1.05, .09, .15], [0, 1.94, 1.12, .1, .13], [0, 1.82, 1.32, .075, .1], [0, 1.68, 1.5, .06, .07], [0, 1.65, 1.54, .01]], coat, 10);
      tube(H, [[0, 1.3, .55, .03, .1], [0, 1.68, .84, .035, .1], [0, 1.99, 1, .02, .06]], mane, 6); tube(H, [[0, 1.3, -.84, .05], [0, 1.1, -1, .07], [0, .62, -1.02, .02]], mane, 6); for (const s of [-1, 1]) tube(H, [[s * .06, 1.98, 1.08, .03], [s * .07, 2.12, 1.08, .005]], coat, 5);
      for (const s of [-1, 1]) box(H, s * .42 - .025, s * .42 + .025, .92, .98, -2.1, .75, '#5b4632'); mk(H, g);
      const legs = [[-.15, .5], [.15, .5], [-.16, -.62], [.16, -.62]].map(([x, z]) => { const B = new Bucket(); tube(B, [[0, .02, 0, .1], [0, -.35, .02, .075], [0, -.55, 0, .05], [0, -.9, -.02, .04], [0, -1.02, .02, .06], [0, -1.06, .02, .06]], coat, 7); const m = mk(B, g); m.position.set(x, 1.07, z); return m; });
      const V = new Bucket(); box(V, -.55, .55, .78, 1.15, -3.5, -2.0, body); box(V, -.5, .5, 1.15, 1.3, -3.3, -2.7, '#3b2b26'); box(V, -.5, .5, 1.3, 1.75, -3.42, -3.3, '#3b2b26'); box(V, -.55, .55, .9, 1.35, -2.02, -1.95, body);
      if (top) { box(V, -.64, .64, 2.25, 2.32, -3.6, -1.95, top); for (const x of [-.6, .6]) for (const z of [-3.5, -2.05]) box(V, x - .02, x + .02, 1.1, 2.28, z - .02, z + .02, '#2b2420'); }
      box(V, -.7, .7, .5, .56, -2.36, -2.3, '#2b2420'); box(V, -.7, .7, .58, .64, -3.26, -3.2, '#2b2420'); mk(V, g);
      if (!parked) { const m = new THREE.Mesh(meshes[4].geometry, W.mat); m.position.set(-.1, .48, -2.95); m.castShadow = true; g.add(m); }
      const wh = [[-.72, .53, -2.33, .53], [.72, .53, -2.33, .53], [-.72, .61, -3.23, .61], [.72, .61, -3.23, .61]].map(([x, y, z, r]) => { const m = mk(wheel(r), g); m.position.set(x, y, z); m.userData.r = r; return m; });
      scene.add(g); rigs.push({ g, legs, wh, p: loop, d, v, parked, t: rnd() * 6 });
    }
    const drive = T.drive.map(path);
    rig('#5b3a24', '#2f3d33', '#2b2622', drive[1], 40, 2.3); rig('#8a6a4a', '#6b2a22', null, drive[5], 10, 2); if (!small) { rig('#2f2622', '#c9a35a', '#efe6d2', drive[6], 60, 2.5); rig('#a59c90', '#2b3a4a', '#2b2622', drive[7], 30, 2.2); rig('#6b4a30', '#4a3a2c', null, drive[11], 80, 2.1); }
    const kerb = T.blocks.map((_, i) => ({ ...drive[i] })); rig('#4a3020', '#3b2f28', '#2b2622', drive[1], 92, 0, true); rig('#7a5a3e', '#8f7f68', null, drive[2], 12, 0, true); rig('#3a2a20', '#2f3d33', '#2b2622', drive[6], 28, 0, true);
    rigs.filter(r => r.parked).forEach(r => { const p = along(r.p, r.d); r.g.position.set(p[0], 0, p[1]); r.g.rotation.y = p[2]; });
    /* company follows the walker: whoever falls far behind turns up on another block nearby */
    const mids = T.blocks.map((r, i) => i).filter(i => W.lite[i] && loops[i].L > 60), gap = (p, x, z) => p.r.reduce((m, q) => Math.min(m, Math.hypot(q[0] - x, q[1] - z)), 1e9);
    const shift = (w, list, px, pz, lo, hi) => { for (let k = 0; k < 12; k++) { const p = list[Math.floor(rnd() * list.length)], d = rnd() * p.L, q = along(p, d), g = Math.hypot(q[0] - px, q[1] - pz); if (g > lo && g < hi) { w.p = p; w.d = d; w.on = 0; w.x = q[0]; w.z = q[1]; return; } } };
    const stroll = (T.stroll || []).map(path);        // up and down the boardwalk
    let ox = 1e9, oz = 0, nearL = [], nearD = []; const live = i => T.names[i].filter(Boolean).length > 2;
    return (dt, t, px, pz) => {
      if (Math.hypot(px - ox, pz - oz) > 25) { const jump = Math.hypot(px - ox, pz - oz) > 120; ox = px; oz = pz; const c = mids.filter(i => live(i) && gap(loops[i], px, pz) < 130); nearL = c.map(i => loops[i]).concat(...stroll.filter(p => gap(p, px, pz) < 110).map(p => [p, p, p, p])); nearD = c.map(i => drive[i]); if (nearL.length) { walkers.forEach(w => { if (w.x === undefined || Math.hypot(w.x - px, w.z - pz) > 170) shift(w, nearL, px, pz, jump ? 6 : 60, 170); }); rigs.forEach(r => { if (!r.parked && Math.hypot(r.g.position.x - px, r.g.position.z - pz) > 230) { shift(r, nearD, px, pz, jump ? 15 : 90, 220); } }); } }
      walkers.forEach(w => { const near = Math.hypot(w.x - px, w.z - pz) < 1.1; if (!near) w.d += w.v * dt; const p = along(w.p, w.d), s = Math.sign(w.v), h = p[2] + (s < 0 ? Math.PI : 0); w.x = p[0] + Math.cos(p[2]) * w.o; w.z = p[1] - Math.sin(p[2]) * w.o; let dh = h - w.y; dh = Math.atan2(Math.sin(dh), Math.cos(dh)); w.y += dh * Math.min(1, dt * 6 + (w.on ? 0 : 1)); w.on = 1; const st = t * 6 * Math.abs(w.v) + w.f; o.position.set(w.x, .12 + Math.abs(Math.sin(st)) * .035, w.z); o.rotation.set(0, w.y, near ? 0 : Math.sin(st) * .03); o.updateMatrix(); w.m.setMatrixAt(w.i, o.matrix); });
      meshes.forEach(m => m.instanceMatrix.needsUpdate = true);
      rigs.forEach(r => { if (r.parked) return; const q = along(r.p, r.d + 2.5), close = Math.hypot(q[0] - px, q[1] - pz) < 4; if (close) return; r.d += r.v * dt; r.t += dt * r.v * 2.4; const a = along(r.p, r.d), b = along(r.p, r.d - 3); r.g.position.set(a[0], 0, a[1]); r.g.rotation.y = Math.atan2(a[0] - b[0], a[1] - b[1]); r.legs.forEach((l, i) => l.rotation.x = Math.sin(r.t + [0, 3.14, 3.14, 0][i]) * .42); r.wh.forEach(w => w.rotation.x += r.v * dt / w.userData.r); });
    };
  }
  return { build };
})();
