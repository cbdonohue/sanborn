// SimAsbury 1890: the rules of the fire. No drawing in here, so it also runs in node for play-testing.
// Units are feet on the sheet (x right, y down) and seconds. The state S is plain JSON.
const Sim = (() => {
  const K = 0.6302; // hand-placed points below were read off a 1631 px wide copy of the sheet
  const pt = ([x, y]) => [x * K, y * K];
  // Hydrants drawn on the sheet ("D.H."), and the Corporation Yard's water tank.
  const HYDRANTS = [[222, 29], [655, 28], [1083, 37], [673, 604], [396, 1039], [1043, 1307], [1013, 1890], [348, 448]].map(pt);
  // The near bank of Wesley Lake, where the engine can also draw water.
  const LAKE = [[60, 300], [110, 380], [125, 480], [122, 600], [150, 740], [190, 880], [280, 1095], [320, 1230], [360, 1350], [440, 1440], [540, 1510], [650, 1600], [720, 1690], [790, 1790], [900, 1890], [990, 1985]].map(pt);
  // Streets, as a small graph for the engine and the ladder.
  const NODES = [[185, 48], [595, 48], [1015, 48], [1448, 48], [185, 553], [610, 550], [1020, 548], [1448, 548],
    [925, 1235], [1025, 1230], [1448, 1228], [675, 1480], [1448, 1755], [1600, 1910], [1150, 1990], [450, 1130], [775, 870]].map(pt);
  const EDGES = [[0, 1], [1, 2], [2, 3], [0, 4], [1, 5], [2, 6], [3, 7], [4, 5], [5, 6], [6, 7], [4, 15], [15, 11], [5, 16], [16, 8], [6, 9], [7, 10],
    [8, 9], [9, 10], [8, 11], [9, 12], [10, 12], [12, 13], [11, 14]];
  const WEST = [-0.268, -0.963]; // true west on the sheet: the way an ocean breeze blows
  const TREASURES = ['the piano', 'a parrot', 'the wedding cake', 'a stuffed moose', 'the tuba', 'a prize marrow', 'Grandfather’s portrait', 'the good china', 'a very calm cat', 'the bass drum', 'forty hats', 'a barrel of pickles', 'the cuckoo clock', 'a half-finished novel', 'the penny-farthing', 'a harp', 'the pudding', 'a suspicious trunk', 'the goldfish', 'an entire wheel of cheese', 'the bust of Beethoven', 'the croquet set'];
  const LEVELS = [
    { id: 'buns', name: 'Hot cross buns', tag: 'Gentle', where: 'Bakery, 717 Cookman', text: 'The baker went to see about a horse. The buns did not wait.', starts: [59], more: 1, wind: .32, gust: .2, rate: .75 },
    { id: 'press', name: 'Stop the presses', tag: 'Fair', where: 'Steam printing, 723 Cookman', text: 'A spark in the steam printing shop, and the wind is getting up off the ocean.', starts: [43], more: 2, wind: .55, gust: .35, rate: .9 },
    { id: 'cow', name: 'Somebody’s cow', tag: 'Who knows', where: 'One of the stables', text: 'There is a lantern. There is a stable. There is, against all advice, a cow.', starts: 'stable', more: 3, wind: .55, gust: .4, rate: .95 },
    { id: 'paint', name: 'Wet paint', tag: 'Hard', where: 'Paint shop, 208 Bond', text: 'The town keeps its paint right beside its hook and ladder house. Really. Look at the sheet.', starts: [129], more: 2, wind: .7, gust: .4, rate: 1 },
    { id: 'fourth', name: 'The Fourth of July', tag: 'Preposterous', where: 'Everywhere', text: 'The committee voted for more fireworks. The committee has left town.', starts: [8, 294], more: 6, wind: .7, gust: .5, rate: 1.05 }];
  const LOSE_AT = 90;
  const FAVOURS = {
    bell: { at: 12, name: 'Ring the bell', needs: [19], what: 'First Baptist Church. Bathers triple, and every crew hurries, for 25 seconds.' },
    cream: { at: 30, name: 'Ice cream', needs: [126], what: 'The ice cream factory flings its whole stock at one spot. Pick a target.', aim: true },
    sheets: { at: 22, name: 'Wet sheets', needs: [227, 122, 284], what: 'The laundries drape a neighborhood in wet linen. It won’t catch for 45 seconds. Pick a target.', aim: true },
    tenor: { at: 45, name: 'The tenor', needs: [49], what: 'The man at Central Hall holds one note until the wind turns round.' } };

  // Balance, set by running tools/bot.js over many games
  const T = { spread: 2.6, engine: .09, bathers: .032, ladder: .0225, ember: .2, head: 22 };

  let B = [], ix = {};               // buildings, and their place in the list by id
  function load(rows) { B = rows; ix = {}; B.forEach((b, i) => { ix[b.id] = i; b.st = b.s || (b.ar > 300 ? 1.5 : 1);
    b.life = 34 + Math.sqrt(b.ar) * .85 + b.st * 7; b.big = Math.min(1.5, .55 + Math.sqrt(b.ar * b.st) / 75);
    b.val = Math.max(20, Math.round(b.ar * b.st * (b.m === 1 ? 2.2 : 1.3) / 10) * 10); b.stable = /stable/.test(b.u || '') }) }

  function rnd(S) { S.seed = (S.seed + 0x6D2B79F5) | 0; let t = Math.imul(S.seed ^ S.seed >>> 15, 1 | S.seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296 }
  const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  const pick = (S, a) => a[Math.floor(rnd(S) * a.length)];

  function start(levelId, seed) {
    const L = LEVELS.find(l => l.id === levelId);
    const S = { v: 1, level: L.id, seed: seed | 0, t: 0, over: null, ev: [], fires: 0,
      // per building: f fire 0-1, h heat 0-1, d burnt share 0-1, w seconds of wet, s state: 0 fine, 1 burning, 2 put out, 3 burnt down, 4 pulled down
      b: B.map(() => ({ f: 0, h: 0, d: 0, w: 0, s: 0, tr: null })),
      wind: { a: Math.atan2(WEST[1], WEST[0]) + (rnd(S0(seed)) - .5) * .5, v: .1, turn: 0 },
      crew: { engine: unit('engine', 144), ladder: unit('ladder', 127), bathers: unit('bathers', 303) },
      used: {}, bell: 0, saved: 0, missed: 0, horses: 0, pulled: 0, rain: 0, left: L.more, next: 40, embers: [] };
    const ids = L.starts === 'stable' ? [pick(S, B.filter(b => b.stable && b.nb.length > 7)).id] : L.starts;
    ids.forEach(id => light(S, ix[id], .3, 'start'));
    // The alarm is always a little late
    for (let i = 0; i < T.head * (L.late || 1) * 10; i++) step(S, .1); S.t = 0; S.next = 40; S.left = L.more; S.ev = S.ev.filter(e => e.k !== 'idle').slice(0, 4); return S }
  const S0 = seed => ({ seed: seed | 0 });
  function unit(kind, home) { const c = B[ix[home]].c, p = kind === 'bathers' ? c.slice() : road(c).p; return { kind, p, path: [], to: -1, job: null, work: 0, idle: 0 } }

  // Streets
  function road(p) { let best = null; for (const [a, b] of EDGES) { const A = NODES[a], C = NODES[b], dx = C[0] - A[0], dy = C[1] - A[1];
      const u = Math.max(0, Math.min(1, ((p[0] - A[0]) * dx + (p[1] - A[1]) * dy) / (dx * dx + dy * dy))), q = [A[0] + dx * u, A[1] + dy * u], d = dist(p, q);
      if (!best || d < best.d) best = { d, p: q, a, b } } return best }
  function route(from, to) { const s = road(from), e = road(to), D = NODES.map(() => 1e9), prev = {}, todo = new Set(NODES.keys());
    if (s.a === e.a && s.b === e.b) return [e.p];
    D[s.a] = dist(s.p, NODES[s.a]); D[s.b] = dist(s.p, NODES[s.b]);
    while (todo.size) { let n = -1; for (const i of todo) if (n < 0 || D[i] < D[n]) n = i; todo.delete(n);
      for (const [a, b] of EDGES) { const o = a === n ? b : b === n ? a : -1; if (o < 0) continue; const d = D[n] + dist(NODES[n], NODES[o]); if (d < D[o]) { D[o] = d; prev[o] = n } } }
    let n = D[e.a] + dist(NODES[e.a], e.p) < D[e.b] + dist(NODES[e.b], e.p) ? e.a : e.b; const out = [e.p]; while (n != null) { out.unshift(NODES[n]); n = prev[n] } return out }
  function water(p) { let best = null; for (const [i, h] of HYDRANTS.entries()) { const d = dist(p, h); if (!best || d < best.d) best = { d, p: h, kind: i === 7 ? 'the water tank' : 'a hydrant' } }
    for (let i = 1; i < LAKE.length; i++) { const A = LAKE[i - 1], C = LAKE[i], dx = C[0] - A[0], dy = C[1] - A[1], u = Math.max(0, Math.min(1, ((p[0] - A[0]) * dx + (p[1] - A[1]) * dy) / (dx * dx + dy * dy))), q = [A[0] + dx * u, A[1] + dy * u], d = dist(p, q);
      if (d < best.d) best = { d, p: q, kind: 'the lake' } } return best }
  const pressure = u => Math.max(.4, Math.min(1, 1.12 - water(u.p).d / 520));

  // Orders
  function order(S, kind, i, job) { const u = S.crew[kind], b = S.b[i]; if (S.over || b.s > 2) return false;
    if (job === 'pull' && (B[i].m === 1 || b.f > .5 || b.s === 4)) return false;
    u.to = i; u.job = job || null; u.work = 0; u.idle = 0;
    u.path = kind === 'bathers' ? [B[i].c.slice()] : route(u.p, B[i].c); return true }
  const ready = (S, k) => Math.max(0, FAVOURS[k].at - S.t);
  function favour(S, k, i) { const F = FAVOURS[k]; if (ready(S, k) || S.over || S.used[k] || !hasFavour(S, k)) return false; S.used[k] = 1;
    if (k === 'bell') S.bell = 25;
    if (k === 'tenor') { S.wind.a += Math.PI; S.wind.v *= .35; S.wind.turn = 40 }
    if (F.aim) B.forEach((b, j) => { const d = dist(b.c, B[i].c) - Math.sqrt(b.ar) / 2, s = S.b[j]; if (s.s > 2) return;
      if (k === 'cream' && d < 45) { s.f = Math.max(0, s.f - .7); s.h = 0; s.w = Math.max(s.w, 14); if (s.s === 1 && s.f <= 0) out(S, j) }
      if (k === 'sheets' && d < 80) { s.w = Math.max(s.w, 45); s.h *= .3; s.f *= .85 } });
    say(S, 'favour', i == null ? -1 : i, k); return true }
  const hasFavour = (S, k) => FAVOURS[k].needs.some(id => S.b[ix[id]].s < 3);

  const say = (S, k, i, x) => S.ev.push({ k, i, x, t: S.t });
  function light(S, i, f, why, from) { const s = S.b[i]; if (s.s === 1 || s.s > 2) return; s.s = 1; s.f = f; s.h = 1; S.fires++;
    say(S, 'fire', i, { why, from });
    if (!s.had && B[i].ar > 450 && !B[i].stable && rnd(S) < .42) { s.tr = pick(S, TREASURES.filter(t => !S.b.some(o => o.tr === t || o.had === t))) || 'the piano'; s.had = s.tr }
    if (B[i].stable && !s.horse) { s.horse = 1; const n = 1 + Math.floor(rnd(S) * 3); S.horses += n; say(S, 'horses', i, n) } }
  // A fresh fire somewhere else, a few times a game
  function another(S) { const L = LEVELS.find(l => l.id === S.level), e = S.crew.engine.p;
    const ok = B.map((b, i) => i).filter(i => !S.b[i].s && B[i].m !== 1 && B[i].nb.length > 4 && S.b[i].w <= 0 && dist(B[i].c, e) > 180 && (L.starts !== 'stable' || B[i].stable));
    S.left--; S.next = S.t + 45; if (ok.length) light(S, pick(S, ok), .25, 'more') }
  function out(S, i) { S.b[i].f = 0; S.b[i].s = 2; S.b[i].h = 0; S.b[i].w = Math.max(S.b[i].w, 25); say(S, 'out', i) }

  function step(S, dt) { if (S.over) return; const L = LEVELS.find(l => l.id === S.level); S.t += dt; S.bell = Math.max(0, S.bell - dt);
    // Wind: builds up, wanders, swings back to the ocean breeze after the tenor
    const W = S.wind, goal = Math.min(1, L.wind * Math.min(1, .35 + S.t / 70) + L.gust * (.5 + .5 * Math.sin(S.t / 13 + S.seed % 7)) * .6);
    W.turn = Math.max(0, W.turn - dt); if (!W.turn) { const home = Math.atan2(WEST[1], WEST[0]) + Math.sin(S.t / 37 + S.seed % 5) * .75; W.a += Math.atan2(Math.sin(home - W.a), Math.cos(home - W.a)) * dt * .07; W.v += (goal - W.v) * dt * .2 }
    const wx = Math.cos(W.a), wy = Math.sin(W.a);
    if (!S.rain && S.t > 330) { S.rain = 1; say(S, 'rain', -1) }
    let burning = 0, lost = 0;
    for (let i = 0; i < B.length; i++) { const b = B[i], s = S.b[i]; s.w = Math.max(0, s.w - dt); if (s.s >= 3) { lost++; continue }
      if (s.s !== 1) { s.h = Math.max(0, s.h - dt * .012); continue }
      burning++;
      const wet = s.w > 0 ? .25 : 1;
      s.f = Math.min(1, s.f + dt * [.030, .014, .046][b.m] * L.rate * wet - (S.rain ? dt * .03 : 0));
      s.d = Math.min(1, s.d + dt * (.25 + s.f * .85) / b.life);
      if (s.f <= 0) { out(S, i); continue }
      if (s.d >= 1) { s.s = 3; s.f = 0; if (s.tr) { say(S, 'lostthing', i, s.tr); s.tr = null; S.missed++ } say(S, 'burnt', i); continue }
      for (const [j, gap] of b.nb) { const o = S.b[j]; if (o.s === 1 || o.s > 2 || o.w > 0) continue; const c = B[j];
        const dx = c.c[0] - b.c[0], dy = c.c[1] - b.c[1], n = Math.hypot(dx, dy) || 1, along = (dx * wx + dy * wy) / n;
        const near = gap < 1 ? 1 : ((50 - gap) / 50) ** 2 * .8, blow = Math.max(.15, 1 + along * W.v * 1.5);
        o.h += dt * s.f * near * blow * b.big * [.042, .011, .062][c.m] * (b.m === 1 ? .55 : 1) * (o.s === 2 ? .35 : 1) * L.rate * (S.rain ? .3 : 1) * T.spread;
        if (o.h >= 1) light(S, j, .08, 'next', i) }
      if (s.f > .55 && rnd(S) < dt * T.ember * W.v * b.big * (b.m === 2 ? 2 : 1) * L.rate) { const a = W.a + (rnd(S) - .5) * .8, r = 60 + rnd(S) * 200 * W.v; S.embers.push({ a: b.c.slice(), z: [b.c[0] + Math.cos(a) * r, b.c[1] + Math.sin(a) * r], u: 0, from: i }) } }
    for (const e of S.embers) { e.u += dt / 2.2; if (e.u >= 1) { let j = -1, bd = 1e9; B.forEach((b, q) => { const d = dist(b.c, e.z) - Math.sqrt(b.ar) * .5; if (d < bd) { bd = d; j = q } });
        const s = S.b[j]; if (bd < 10 && !s.s && s.w <= 0 && B[j].m !== 1 && rnd(S) < .62) light(S, j, .06, 'ember', e.from) } }
    S.embers = S.embers.filter(e => e.u < 1);
    // Crews
    for (const u of Object.values(S.crew)) { let go = dt * (u.kind === 'bathers' ? 34 : u.kind === 'ladder' ? 74 : 66) * (S.bell ? 1.6 : 1);
      while (go > 0 && u.path.length) { const q = u.path[0], d = dist(u.p, q);
        if (u.kind === 'bathers' && u.path.length === 1 && d < 26 + Math.sqrt(B[u.to].ar) * .4) { u.path = []; break }
        if (d <= go) { u.p = q.slice(); u.path.shift(); go -= d } else { u.p = [u.p[0] + (q[0] - u.p[0]) * go / d, u.p[1] + (q[1] - u.p[1]) * go / d]; go = 0 } }
      if (u.path.length) continue; if (u.to < 0) { u.idle += dt; continue }
      const s = S.b[u.to], b = B[u.to], size = .55 + Math.sqrt(b.ar) / 55; let done = s.s > 2;
      if (!done && u.kind !== 'ladder') { const power = u.kind === 'engine' ? T.engine * pressure(u) : T.bathers * (S.bell ? 3 : 1);
          s.w = Math.max(s.w, Math.min(30, s.w + dt * 5)); s.h = Math.max(0, s.h - dt * .1);
          if (s.s === 1) { s.f -= dt * power / size; if (s.f <= 0) { out(S, u.to); done = true } }
          else { u.work += dt; if (u.work > 6) { done = true; say(S, 'soaked', u.to, u.kind) } } }
      else if (!done && u.job === 'pull') { u.work += dt / (5 + b.st * 3.5 + Math.sqrt(b.ar) / 7) * (S.bell ? 1.6 : 1); if (s.f > .6) { done = true; say(S, 'toohot', u.to) } else if (u.work >= 1) { s.s = 4; s.f = 0; if (s.tr) { S.saved++; s.tr = null } S.pulled++; done = true; say(S, 'pulled', u.to) } }
      else if (!done) { if (s.tr) { u.work += dt / 4; if (u.work >= 1) { const x = s.tr, back = Object.keys(S.used).find(k => S.used[k] && hasFavour(S, k)); s.tr = null; S.saved++; u.work = 0; if (back) delete S.used[back]; say(S, 'rescued', u.to, { x, back }) } }
          else if (s.s === 1) { s.f -= dt * T.ladder / size * (S.bell ? 1.6 : 1); if (s.f <= 0) { out(S, u.to); done = true } } else done = true }
      if (done) { const was = u.to; u.to = -1; u.job = null; u.work = 0;
        // Crews carry on to a fire close by without being told
        let j = -1, bd = u.kind === 'bathers' ? 90 : 125; S.b.forEach((o, q) => { if (o.s === 1) { const d = dist(B[q].c, B[was].c) + (u.kind === 'ladder' && !o.tr ? 40 : 0); if (d < bd) { bd = d; j = q } } });
        if (j >= 0) order(S, u.kind, j); else if (s.s !== 2 || burning > 1) say(S, 'idle', was, u.kind) } }
    if (S.left && !S.over && (S.t > S.next || (!burning && !S.embers.length && (S.next = Math.min(S.next, S.t + 4)) < S.t))) { another(S); burning++ }
    S.burning = burning; S.lost = lost;
    if (lost >= LOSE_AT) { S.over = 'lost'; say(S, 'over', -1) } else if (!S.left && !burning && !S.embers.length && !S.b.some(o => o.s === 1)) { S.over = 'won'; say(S, 'over', -1) } }

  function report(S) { let burnt = 0, down = 0, singed = 0, cost = 0; S.b.forEach((s, i) => { if (s.s === 3) burnt++; else if (s.s === 4) down++; else if (s.d > 0) singed++; cost += B[i].val * (s.s > 2 ? 1 : s.d) });
    const n = burnt + down, stars = S.over !== 'won' ? 0 : n <= 1 ? 5 : n <= 6 ? 4 : n <= 20 ? 3 : n <= 45 ? 2 : 1; return { burnt, down, singed, cost: Math.round(cost / 10) * 10, lost: n, stars } }
  return { load, start, step, order, favour, hasFavour, ready, T, water, pressure, report, HYDRANTS, LAKE, NODES, EDGES, LEVELS, FAVOURS, LOSE_AT, B: () => B, at: id => ix[id] };
})();
if (typeof module !== 'undefined') module.exports = Sim;
