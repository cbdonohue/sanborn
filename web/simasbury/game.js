{
const $ = i => document.getElementById(i), cv = $('cv'), g = cv.getContext('2d'), calm = matchMedia('(prefers-reduced-motion:reduce)').matches;
const W = 1027.9, H = 1260.4, INK = '#1c1814', { flat, svg, size } = Art, CREW = { engine: ['Steam engine', 'Engine'], ladder: ['Hook & ladder', 'Ladder'], bathers: ['The bathers', 'Bathers'] }, SHORT = { bell: 'Bell', cream: 'Ice cream', sheets: 'Sheets', tenor: 'Tenor' };
const sheet = new Image(); sheet.src = 'sheet.webp';
let B = [], S = null, demo = false, paused = true, waiting = false, fast = false, sel = 'engine', aim = null, hover = -1, loud = true;
let cam = { x: W / 2, y: H / 2, z: 1 }, cw = 1, ch = 1, dpr = 1, clock = 0, acc = 0, msgs = [], parts = [], herd = [], splash = [], tween = null, cow = null, best = {};
try { best = JSON.parse(localStorage.getItem('simasbury-best')) || {} } catch { }

// The scorched layer: whatever burns stays burnt into the paper
const char = document.createElement('canvas'), CR = 2; char.width = W * CR; char.height = H * CR; const cg = char.getContext('2d');
let paths = [], ragged = [], spots = [];
function shapes() { let r = 7; const rand = () => (r = r * 16807 % 2147483647) / 2147483647;
  paths = B.map(b => { const p = new Path2D(); for (let i = 0; i < b.g.length; i += 2) p[i ? 'lineTo' : 'moveTo'](b.g[i], b.g[i + 1]); p.closePath(); return p });
  ragged = B.map(b => { const p = new Path2D(), n = b.g.length; let first = 1;
    for (let i = 0; i < n; i += 2) { const x = b.g[i], y = b.g[i + 1], X = b.g[(i + 2) % n], Y = b.g[(i + 3) % n], d = Math.hypot(X - x, Y - y), k = Math.max(1, Math.round(d / 5));
      for (let q = 0; q < k; q++) { p[first ? 'moveTo' : 'lineTo'](x + (X - x) * q / k + (rand() - .5) * 4.5, y + (Y - y) * q / k + (rand() - .5) * 4.5); first = 0 } } p.closePath(); return p });
  g.setTransform(1, 0, 0, 1, 0, 0);
  spots = B.map((b, i) => { const xs = b.g.filter((_, k) => k % 2 === 0), ys = b.g.filter((_, k) => k % 2), a = Math.min(...xs), c = Math.max(...xs), e = Math.min(...ys), f = Math.max(...ys), n = Math.min(12, 1 + Math.round(b.ar / 330)), out = [b.c];
    for (let t = 0; out.length < n && t < 200; t++) { const p = [a + rand() * (c - a), e + rand() * (f - e)]; if (g.isPointInPath(paths[i], p[0], p[1]) && out.every(q => Math.hypot(q[0] - p[0], q[1] - p[1]) > 11)) out.push(p) }
    return out.sort((p, q) => p[1] - q[1]) }) }
function scorch(x, y, r, a) { cg.setTransform(CR, 0, 0, CR, 0, 0); const q = cg.createRadialGradient(x, y, r * .2, x, y, r); q.addColorStop(0, `rgba(96,52,18,${a})`); q.addColorStop(1, 'rgba(96,52,18,0)'); cg.fillStyle = q; cg.fillRect(x - r, y - r, 2 * r, 2 * r) }
function hole(i) { const b = B[i]; scorch(b.c[0], b.c[1], Math.sqrt(b.ar) + 16, .55); cg.setTransform(CR, 0, 0, CR, 0, 0); cg.lineJoin = 'round'; cg.strokeStyle = 'rgba(92,46,14,.8)'; cg.lineWidth = 5; cg.stroke(ragged[i]); cg.fillStyle = '#1b1310'; cg.fill(ragged[i]); cg.strokeStyle = '#0d0806'; cg.lineWidth = 1.2; cg.stroke(ragged[i]) }
function rubble(i) { const b = B[i]; cg.setTransform(CR, 0, 0, CR, 0, 0); cg.save(); cg.fillStyle = '#e6d3ac'; cg.fill(paths[i]); cg.clip(paths[i]); cg.strokeStyle = '#7a5a33'; cg.lineWidth = 2; const r = Math.sqrt(b.ar) * 1.3; for (let k = 0; k < r * 1.1; k++) { const x = b.c[0] + Math.sin(k * 12.9) * r, y = b.c[1] + Math.cos(k * 78.2) * r, a = k * 2.4; cg.beginPath(); cg.moveTo(x, y); cg.lineTo(x + Math.cos(a) * 13, y + Math.sin(a) * 13); cg.stroke() } cg.restore() }
function rechar() { cg.setTransform(1, 0, 0, 1, 0, 0); cg.clearRect(0, 0, char.width, char.height); S.b.forEach((s, i) => { if (s.s === 3) hole(i); if (s.s === 4) rubble(i) }) }

// Camera
const px = (x, y) => [(x - cam.x) * cam.z + cw / 2, (y - cam.y) * cam.z + ch / 2], ft = (x, y) => [(x - cw / 2) / cam.z + cam.x, (y - ch / 2) / cam.z + cam.y];
const least = () => Math.min(cw / W, (ch - (S && !demo ? 110 : 0)) / H) * .98;
function keep() { cam.z = Math.max(least(), Math.min(5, cam.z)); const hx = cw / 2 / cam.z, hy = ch / 2 / cam.z, top = demo ? 0 : 54 / cam.z, bot = demo ? 0 : (4 + $('wire').offsetHeight) / cam.z;
  cam.x = hx * 2 > W ? W / 2 : Math.max(hx, Math.min(W - hx, cam.x)); cam.y = hy * 2 - top - bot > H ? H / 2 + (bot - top) / 2 : Math.max(hy - top, Math.min(H - hy + bot, cam.y)) }
function zoom(k, x = cw / 2, y = ch / 2) { tween = null; const p = ft(x, y); cam.z = Math.max(least(), Math.min(5, cam.z * k)); const q = ft(x, y); cam.x += p[0] - q[0]; cam.y += p[1] - q[1]; keep() }
function look(p, z) { const to = { x: p[0], y: p[1], z: Math.max(least(), z) }; if (calm) { cam = to; keep() } else tween = { a: { ...cam }, b: to, u: 0 } }
function fit() { dpr = Math.min(2, devicePixelRatio || 1); cw = cv.clientWidth; ch = cv.clientHeight; cv.width = Math.round(cw * dpr); cv.height = Math.round(ch * dpr); $('board').style.setProperty('--foot', (demo ? 0 : $('wire').offsetHeight) + 'px'); if (demo) { cam = { x: 420, y: 330, z: Math.max(cw / W, ch / H) * 1.25 } } keep() }
new ResizeObserver(fit).observe(cv);

// Sound: everything is made here from a few oscillators and some noise
let au = null, noise = null;
function tone(f, d, type = 'sine', v = .15, to = f, wait = 0) { if (!loud || !au) return; const t = au.currentTime + wait, o = au.createOscillator(), a = au.createGain(); o.type = type; o.frequency.setValueAtTime(f, t); o.frequency.exponentialRampToValueAtTime(to, t + d); a.gain.setValueAtTime(0.0001, t); a.gain.exponentialRampToValueAtTime(v, t + .012); a.gain.exponentialRampToValueAtTime(.0001, t + d); o.connect(a).connect(au.destination); o.start(t); o.stop(t + d + .05) }
function hiss(d, f, v, wait = 0) { if (!loud || !au) return; if (!noise) { noise = au.createBuffer(1, au.sampleRate * 2, au.sampleRate); const n = noise.getChannelData(0); for (let i = 0; i < n.length; i++) n[i] = Math.random() * 2 - 1 }
  const t = au.currentTime + wait, s = au.createBufferSource(), q = au.createBiquadFilter(), a = au.createGain(); s.buffer = noise; q.type = 'bandpass'; q.frequency.value = f; q.Q.value = .8; a.gain.setValueAtTime(v, t); a.gain.exponentialRampToValueAtTime(.0001, t + d); s.connect(q).connect(a).connect(au.destination); s.start(t); s.stop(t + d) }
const clang = (w = 0, v = .16) => [1, 2.76, 5.4].forEach((k, i) => tone(620 * k, 1.1 / (i + 1), 'sine', v / (i + 1), 620 * k, w));
const SFX = { go: () => { clang(); clang(.22) }, fire: () => hiss(.5, 500, .22), out: () => hiss(.9, 4200, .13), burnt: () => { hiss(.8, 180, .5); tone(90, .5, 'triangle', .2, 40) }, horses: () => { for (let i = 0; i < 6; i++) tone(i % 2 ? 190 : 240, .05, 'square', .05, 90, i * .1) },
  rescued: () => [523, 659, 784, 1047].forEach((f, i) => tone(f, .2, 'triangle', .13, f, i * .09)), pulled: () => { for (let i = 0; i < 5; i++) hiss(.2, 300 + i * 90, .4, i * .09) },
  bell: () => { for (let i = 0; i < 6; i++) clang(i * .42, .13) }, cream: () => { tone(900, .5, 'sine', .15, 140); hiss(.5, 260, .6, .45) }, sheets: () => { hiss(.35, 900, .25); hiss(.35, 1200, .25, .25) }, tenor: () => { [440, 442, 660].forEach(f => tone(f * .98, 2.6, 'sawtooth', .05, f * 1.02)) },
  won: () => [392, 523, 659, 784, 659, 784, 1047].forEach((f, i) => tone(f, .28, 'square', .06, f, i * .15)), lost: () => [392, 370, 349, 330].forEach((f, i) => tone(f, i === 3 ? 1.2 : .34, 'sawtooth', .07, i === 3 ? 300 : f, i * .36)) };

// The town
const near = (x, y, reach) => { let bi = -1, bd = reach; B.forEach((b, i) => { if (S.b[i].s > 2) return; let d = Math.max(0, Math.hypot(b.c[0] - x, b.c[1] - y) - Math.sqrt(b.ar) * .35); if (S.b[i].s === 1) d -= reach * .35; g.setTransform(1, 0, 0, 1, 0, 0); if (g.isPointInPath(paths[i], x, y)) d = -reach; if (d < bd) { bd = d; bi = i } }); return bi };
const nearestFire = u => { let bi = -1, bd = 1e9; S.b.forEach((s, i) => { if (s.s !== 1) return; const d = Math.hypot(B[i].c[0] - u.p[0], B[i].c[1] - u.p[1]) - (u.kind === 'ladder' && s.tr ? 300 : 0) + (Object.values(S.crew).some(o => o !== u && o.to === i) ? 60 : 0); if (d < bd) { bd = d; bi = i } }); return bi };
const tell = m => { if (!m) return; msgs.push(m); msgs = msgs.slice(-2); $('wire').replaceChildren(...msgs.map(t => { const p = document.createElement('p'); p.textContent = t; return p })) };

function begin(id) { if (!au) try { au = new (window.AudioContext || window.webkitAudioContext)() } catch { } au && au.resume && au.resume();
  demo = false; S = Sim.start(id, Date.now() & 0xfffffff); enter(); waiting = true; paused = true; const L = Sim.LEVELS.find(l => l.id === id); msgs = []; $('wire').replaceChildren(); drain();
  const f = S.b.findIndex(s => s.s === 1); look(B[f].c, Math.max(cw / 640, 1.05)); SFX.go();
  $('hint').innerHTML = '<h2></h2><p></p><p>Pick a crew, then tap a building. The clock starts with your first order. Drag to look around, pinch or scroll to zoom.</p><button id="ok">Right away, Chief</button>'; $('hint').querySelector('h2').textContent = L.where; $('hint').querySelector('p').textContent = L.text; $('hint').hidden = false; $('ok').onclick = () => { $('hint').hidden = true; cv.focus() }; $('ok').focus() }
function enter() { document.body.className = 'play'; $('menu').hidden = true; $('play').hidden = false; $('hud').hidden = $('wire').hidden = false; $('paper').hidden = true; parts = []; herd = []; splash = []; cow = null; aim = null; sel = 'engine'; hover = -1; fit(); rechar();
  const L = Sim.LEVELS.find(l => l.id === S.level); $('lname').textContent = L.name; $('ltext').textContent = L.text; if (S.level === 'cow') { const f = S.b.findIndex(s => s.s === 1 || s.d > 0); if (f >= 0) cow = { p: B[f].c.slice(), to: f } } panel() }
function menu() { document.body.className = 'menu'; demo = true; paused = false; waiting = false; $('menu').hidden = false; $('play').hidden = true; for (const k of ['hud', 'wire', 'hint', 'paper', 'tip', 'bar']) $(k).hidden = true;
  S = Sim.start('press', 4242); for (let i = 0; i < 700; i++) Sim.step(S, .1); S.ev = []; parts = []; herd = []; splash = []; cow = null; rechar(); fit(); levels() }
function levels() { $('levels').replaceChildren(...Sim.LEVELS.map(L => { const b = document.createElement('button'), r = best[L.id]; b.id = 'lv-' + L.id; b.innerHTML = '<b></b><i></i><span></span>' + (r ? '<em></em>' : ''); b.children[0].textContent = L.name; b.children[1].textContent = L.tag; b.children[2].textContent = L.text; if (r) b.children[3].textContent = `Best so far: ${r.lost} lost, ${Words.GRADE[r.stars].toLowerCase()}`; b.onclick = () => begin(L.id); return b })) }
function wake() { if (waiting) { waiting = false; paused = false; $('hint').hidden = true } }
function send(kind, i, job) { if (i < 0) return; if (!Sim.order(S, kind, i, job)) { tell(job === 'pull' && B[i].m === 1 ? 'That one is brick. The ladder crew declines politely.' : job === 'pull' ? 'Too hot to pull down.' : 'There is nothing left to save there.'); return } wake();
  const b = B[i], u = S.crew[kind], n = Words.name(b); tone(kind === 'bathers' ? 700 : 480, .09, 'square', .05);
  if (kind === 'engine') { const e = { p: u.path[u.path.length - 1] }, w = Sim.water(e.p); tell(`Steam engine to ${n}. Water from ${w.kind}, ${Math.round(w.d / 10) * 10} feet away: ${Math.round(Sim.pressure(e) * 100)}% pressure.`) }
  else tell(kind === 'ladder' ? (job ? `Hook and ladder to pull down ${n}. Nobody tell the owner.` : S.b[i].tr ? `Hook and ladder to ${n}, to save ${S.b[i].tr}.` : `Hook and ladder to ${n}.`) : `The bathers jog to ${n} with buckets.`) }
function act(i) { if (demo || S.over || i < 0) return; if (aim === 'pull') { aim = null; send('ladder', i, 'pull') } else if (aim) { const k = aim; aim = null; wake(); if (Sim.favour(S, k, i)) { SFX[k](); splash.push({ k, p: B[i].c, t: 0 }) } } else send(sel, i); panel() }
function favour(k) { if (Sim.FAVOURS[k].aim) { aim = aim === k ? null : k; if (aim) tell(k === 'cream' ? 'Where would you like the ice cream?' : 'Which building’s neighbors need sheets?') } else { wake(); if (Sim.favour(S, k)) { SFX[k](); splash.push({ k, p: B[Sim.at(Sim.FAVOURS[k].needs[0])].c, t: 0 }) } } panel() }

// What has just happened
let lastFire = 0;
function drain() { for (const e of S.ev) { if (demo) continue; tell(Words.line(e, S, B)); if (e.k === 'fire') { if (clock - lastFire > .4) SFX.fire(); lastFire = clock; if (S.level === 'cow' && (e.x.why === 'start' || e.x.why === 'more')) { if (cow) cow.to = e.i; else cow = { p: B[e.i].c.slice(), to: e.i } } } else if (e.k !== 'over' && e.k !== 'favour') SFX[e.k] && SFX[e.k]();
    if (e.k === 'horses') for (let k = 0; k < e.x; k++) herd.push({ p: B[e.i].c.slice(), a: Math.random() * 6.3, v: 75 + Math.random() * 40, t: -k * .25, w: k % 2 ? 'horse2' : 'horse' });
    if (e.k === 'over') setTimeout(end, 1500) }
  for (const e of S.ev) { if (e.k === 'burnt') hole(e.i); if (e.k === 'pulled') rubble(e.i) } S.ev = [] }
function end() { if (!S || !S.over || demo) return; const r = Sim.report(S), $$ = n => '$' + n.toLocaleString('en-US'); SFX[S.over]();
  const old = best[S.level], record = S.over === 'won' && (!old || r.lost < old.lost); if (record) { best[S.level] = { lost: r.lost, stars: r.stars }; try { localStorage.setItem('simasbury-best', JSON.stringify(best)) } catch { } }
  const press = S.b[Sim.at(189)].s === 3, gone = S.b.map((s, i) => [s.s, i]).filter(([s, i]) => s === 3 && !/^(a|No\.) ?/.test(Words.name(B[i]) + ' ') ).map(([, i]) => i).sort((a, b) => B[b].val - B[a].val).slice(0, 4).map(i => Words.name(B[i]));
  const list = gone.length > 1 ? gone.slice(0, -1).join(', ') + ' and ' + gone[gone.length - 1] : gone[0];
  const t = S.over === 'lost' ? 'With ninety buildings gone, the insurers have arrived, looked at their map, looked at the town, and asked to sit down.' : r.lost === 0 ? 'Not one building was lost. The chief was seen drying his hat and accepting pie.' : `The fire is out after ${Math.floor(S.t / 60) ? Math.floor(S.t / 60) + ' min ' : ''}${Math.round(S.t % 60)} sec. ${r.burnt} ${r.burnt === 1 ? 'building' : 'buildings'} burned.`;
  const rows = [['Buildings burned', r.burnt], ['Pulled down on purpose', r.down], ['Singed but standing', r.singed], ['Horses at large', S.horses], ['Treasures saved', `${S.saved} of ${S.saved + S.missed}`], ['Invented insurance claim', $$(r.cost)]];
  $('paper').innerHTML = `<article><header><b>The Doiley Press</b><span></span></header><h2></h2><p></p>${list ? '<p style="margin-top:8px"></p>' : ''}<table>${rows.map(() => '<tr><td></td><td></td></tr>').join('')}</table><p><strong></strong></p><footer><button id="again">Play it again</button><button id="other">Pick another fire</button></footer></article>`;
  const a = $('paper').firstChild, ps = a.querySelectorAll('p'); a.querySelector('span').textContent = press ? 'Written out by hand, our building having burned' : 'Printed at 624 Mattison Avenue, 1890'; a.querySelector('h2').textContent = Words.headline(S, r); ps[0].textContent = t; if (list) ps[1].textContent = `Among the departed: ${list}.`;
  a.querySelectorAll('tr').forEach((tr, i) => { tr.children[0].textContent = rows[i][0]; tr.children[1].textContent = rows[i][1] }); a.querySelector('strong').textContent = `Awarded to the chief: ${Words.GRADE[r.stars].replace(/^[A-Z]/, c => c.toLowerCase())}.${record && old ? ' A new best.' : ''}`;
  $('paper').hidden = false; $('again').onclick = () => begin(S.level); $('other').onclick = menu; $('again').focus({ preventScroll: true }); $('paper').scrollTop = 0 }

// Panel
$('crew').innerHTML = Object.keys(CREW).map(k => `<button id="c-${k}">${svg(k)}<span><b><span class="l">${CREW[k][0].replace('&', '&amp;')}</span><span class="s">${CREW[k][1]}</span></b><small><span></span><span class="l"></span></small></span></button>`).join('');
$('near').insertAdjacentHTML('afterbegin', svg('flame0')); $('pull').insertAdjacentHTML('afterbegin', svg('axe'));
$('fav').innerHTML = Object.entries(Sim.FAVOURS).map(([k, f]) => `<button id="f-${k}" title="${f.what}">${svg(k)}<span></span></button>`).join('');
const small = matchMedia('(max-width:860px),(max-height:520px) and (orientation:landscape)');
const READY = { bell: 'The bell is ready. Ring it and every crew hurries.', cream: 'The ice cream is ready. It puts out one spot.', sheets: 'The wet sheets are ready. What they cover won’t catch.', tenor: 'The tenor is ready. He can turn the wind around.' };
const say = (e, t) => { if (e.textContent !== t) e.textContent = t };
function panel() { if (demo || !S) return;
  for (const k in CREW) { const u = S.crew[k], b = $('c-' + k), s = u.to >= 0 ? S.b[u.to] : null; b.setAttribute('aria-pressed', sel === k && !aim); const n = s && Words.name(B[u.to]);
    const [does, what] = !s ? ['Waiting', ' for orders'] : u.path.length ? ['On the way', ` to ${n}`] : u.job ? ['Pulling down', ` ${n}`] : k === 'ladder' ? s.tr ? ['Fetching', ` ${s.tr}`] : ['Chopping', ` at ${n}`] : [s.s === 1 ? 'Dousing' : 'Soaking', ` ${n}`], t = b.querySelector('small'); say(t.children[0], does); say(t.children[1], what) }
  for (const k in Sim.FAVOURS) { const f = Sim.FAVOURS[k], b = $('f-' + k), has = Sim.hasFavour(S, k), w = Math.ceil(Sim.ready(S, k)); b.disabled = !!S.over || S.used[k] || !has || w > 0; b.setAttribute('aria-pressed', aim === k); say(b.querySelector('span'), !has ? 'Burned' : S.used[k] ? 'Used' : w ? `In ${w}s` : small.matches ? SHORT[k] : f.name) }
  for (const k in READY) if (S.t > 1 && !Sim.ready(S, k) && !(S.told ||= {})[k]) { S.told[k] = 1; if (Sim.hasFavour(S, k) && !S.over) tell(READY[k]) }
  const bar = $('bar'); bar.hidden = !(aim || paused) || !!S.over || !$('hint').hidden; bar.classList.toggle('aim', !!aim); $('bmute').hidden = waiting; say(bar.firstChild, aim === 'pull' ? 'Tap a wooden building' : aim === 'cream' ? 'Tap a spot for the ice cream' : aim === 'sheets' ? 'Tap the spot to cover' : waiting ? 'Your orders, Chief?' : 'Paused')
  $('pull').setAttribute('aria-pressed', aim === 'pull'); $('near').disabled = !S.burning && !waiting;
  say($('fnote'), aim === 'pull' ? 'Tap an unburned wooden building. A gap stops a fire, but the building still counts as lost.' : aim ? Sim.FAVOURS[aim].what : 'Favors come from real buildings. If the building burns, so does the favor.');
  $('fnote').classList.toggle('on', !!aim);
  say($('nfire'), String(S.b.filter(s => s.s === 1).length)); say($('nlost'), String(S.b.filter(s => s.s > 2).length)); const v = S.wind.v; say($('windtxt'), v < .2 ? 'Calm' : v < .45 ? 'Breeze' : v < .72 ? 'Stiff' : 'Gale'); $('arrow').setAttribute('transform', `rotate(${(S.wind.a * 57.3).toFixed(0)}) scale(${(.6 + v * .45).toFixed(2)})`);
  say($('pause'), paused ? 'Go' : 'Pause'); say($('fast'), fast ? '2×' : '1×'); cv.classList.toggle('aim', !!aim) }
for (const k in CREW) $('c-' + k).onclick = () => { sel = k; aim = null; panel() };
for (const k in Sim.FAVOURS) $('f-' + k).onclick = () => favour(k);
$('near').onclick = () => { send(sel, nearestFire(S.crew[sel])); panel() };
$('pull').onclick = () => { aim = aim === 'pull' ? null : 'pull'; if (aim) sel = 'ladder'; panel() };
const pause = () => { if (S.over) return; if (waiting) wake(); else paused = !paused; panel() };
$('pause').onclick = pause; $('fast').onclick = () => { fast = !fast; $('fast').setAttribute('aria-pressed', fast); panel() }; $('mute').onclick = $('bmute').onclick = () => { loud = !loud; for (const i of ['mute', 'bmute']) say($(i), loud ? 'Sound on' : 'Sound off') };
$('bcancel').onclick = () => { aim = null; panel() };
// A phone call or another tab stops the clock
document.addEventListener('visibilitychange', () => { if (document.hidden && !demo && S && !S.over && !paused) { paused = true; panel() } });
addEventListener('pointerup', () => { if (au && au.state !== 'running') au.resume().catch(() => { }) });
$('quit').onclick = $('bquit').onclick = menu; $('zin').onclick = () => zoom(1.4); $('zout').onclick = () => zoom(1 / 1.4);
addEventListener('keydown', e => { if (demo || !S || e.ctrlKey || e.metaKey || e.altKey || !$('paper').hidden) return; const k = e.key.toLowerCase(), i = '123'.indexOf(k);
  if (i >= 0) { sel = Object.keys(CREW)[i]; aim = null; panel() } else if (k === 'f') $('near').click(); else if (k === ' ' && (e.target === cv || e.target === document.body)) { e.preventDefault(); pause() } else if (k === 'escape') { aim = null; panel() } else if (k === '+' || k === '=') zoom(1.3); else if (k === '-') zoom(1 / 1.3);
  else if (e.target === cv && k.startsWith('arrow')) { e.preventDefault(); const d = 60 / cam.z; cam.x += k === 'arrowleft' ? -d : k === 'arrowright' ? d : 0; cam.y += k === 'arrowup' ? -d : k === 'arrowdown' ? d : 0; keep() } });

// Pointer: tap to act, drag to look, two fingers or the wheel to zoom
const pts = new Map(), slack = e => e.pointerType === 'mouse' ? 7 : 13; let moved = 0, pinch = 0, tipoff = 0, far = [];
const at = e => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top] };
cv.onpointerdown = e => { cv.setPointerCapture(e.pointerId); pts.set(e.pointerId, at(e)); if (pts.size === 1) moved = 0; pinch = 0 };
cv.onpointermove = e => { const p = at(e), o = pts.get(e.pointerId); if (!o) { if (e.pointerType === 'mouse') tip(near(...ft(...p), 14 / cam.z)); return }
  if (pts.size === 1) { moved += Math.hypot(p[0] - o[0], p[1] - o[1]); if (moved > slack(e)) { tween = null; cam.x -= (p[0] - o[0]) / cam.z; cam.y -= (p[1] - o[1]) / cam.z; keep() } }
  pts.set(e.pointerId, p); if (pts.size === 2) { moved = 99; const [a, b] = [...pts.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) zoom(d / pinch, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); pinch = d } };
cv.onpointerup = e => { const p = at(e); pts.delete(e.pointerId); if (pts.size || moved > slack(e) || demo || S.over) return; const [x, y] = ft(...p), finger = e.pointerType !== 'mouse';
  const f = far.find(f => Math.hypot(f[0] - p[0], f[1] - 8 - p[1]) < 24); if (f && !aim) { look(B[f[2]].c, cam.z); return }
  if (!aim) for (const u of Object.values(S.crew)) { const q = px(...u.p); if (u.kind !== sel && Math.hypot(q[0] - p[0], q[1] - 14 - p[1]) < 26 && near(x, y, 1) < 0) { sel = u.kind; panel(); return } }
  let i = near(x, y, (finger ? 26 : 14) / cam.z);
  // A fingertip that just misses a fire meant the fire. Zoom in to soak the building next door.
  if (finger && !aim && i >= 0 && S.b[i].s !== 1) { g.setTransform(1, 0, 0, 1, 0, 0); let r = 12 / cam.z, hit = -1; for (let k = 0; k < 16 && hit < 0; k++) { const a = k * .7854, q = r * (k < 8 ? .5 : 1), X = x + Math.cos(a) * q, Y = y + Math.sin(a) * q; hit = B.findIndex((b, j) => S.b[j].s === 1 && Math.abs(b.c[0] - X) < 150 && Math.abs(b.c[1] - Y) < 150 && g.isPointInPath(paths[j], X, Y)) } if (hit >= 0) i = hit }
  tip(i); act(i); if (finger) { clearTimeout(tipoff); tipoff = setTimeout(() => tip(-1), 2600) } };
cv.onpointercancel = e => pts.delete(e.pointerId); cv.onpointerleave = e => { if (e.pointerType === 'mouse') tip(-1) };
for (const n of ['gesturestart', 'dblclick']) document.addEventListener(n, e => e.preventDefault());
cv.addEventListener('wheel', e => { e.preventDefault(); zoom(Math.exp(-e.deltaY * (e.ctrlKey ? .01 : .0016)), ...at(e)) }, { passive: false });
function tip(i) { if (demo) i = -1; hover = i; const t = $('tip'); t.hidden = i < 0; if (i < 0) return; const b = B[i], s = S.b[i]; t.className = ['', 'brick', 'hazard'][b.m]; t.innerHTML = '<b></b><br><span></span>'; t.children[0].textContent = Words.cap(Words.name(b)); t.children[2].textContent = [['Wood', 'Brick', 'Special hazard'][b.m], b.s ? `${b.s} ${b.s === 1 ? 'story' : 'stories'}` : '', b.u ? `marked “${b.u}”` : 'no label'].filter(Boolean).join(', ') + (s.s === 1 ? `. ${Math.round(s.d * 100)}% burned.` : s.w > 0 ? '. Wet.' : '.') }

// Drawing
function sprite(k, x, y, w, flip) { const [a, b] = size(k), h = w * b / a, i = flat[k]; if (!i) return; g.save(); g.translate(x, y); if (flip) g.scale(-1, 1); g.drawImage(i, -w / 2, -h, w, h); g.restore() }
function world() { g.setTransform(dpr * cam.z, 0, 0, dpr * cam.z, dpr * (cw / 2 - cam.x * cam.z), dpr * (ch / 2 - cam.y * cam.z)) }
function screen() { g.setTransform(dpr, 0, 0, dpr, 0, 0) }
let said = [];
function bubble(x, y, t) { y = Math.max(108, y); g.font = '600 14px "Libre Franklin",sans-serif'; const w = g.measureText(t).width + 16; x = Math.max(w / 2 + 4, Math.min(cw - w / 2 - 4, x)); if (said.some(s => Math.abs(s[0] - x) < (s[2] + w) / 2 + 4 && Math.abs(s[1] - y) < 34)) return; said.push([x, y, w]); g.fillStyle = '#fff'; g.strokeStyle = INK; g.lineWidth = 2; g.beginPath(); g.roundRect(x - w / 2, y - 38, w, 25, 4); g.fill(); g.stroke(); g.beginPath(); g.moveTo(x - 5, y - 13.5); g.lineTo(x, y - 5); g.lineTo(x + 5, y - 13.5); g.fill(); g.stroke(); g.fillStyle = INK; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(t, x, y - 25) }
function draw() { const T = clock, z = cam.z, on = (p, m = 60) => { const q = px(...p); return q[0] > -m && q[1] > -m && q[0] < cw + m && q[1] < ch + m };
  screen(); g.fillStyle = '#fcf1d9'; g.fillRect(0, 0, cw, ch); world(); g.imageSmoothingQuality = 'high'; if (sheet.complete && sheet.naturalWidth) g.drawImage(sheet, 0, 0, W, H); g.drawImage(char, 0, 0, W, H);
  const lit = [];
  S.b.forEach((s, i) => { if (s.s > 2) return; const b = B[i];
    if (s.d > 0) { g.fillStyle = `rgba(38,20,10,${Math.min(.8, s.d * .85)})`; g.fill(paths[i]) }
    if (s.w > 0) { g.fillStyle = `rgba(60,165,200,${Math.min(.42, s.w * .03)})`; g.fill(paths[i]) }
    if (s.s === 1) { lit.push(i); g.strokeStyle = '#d8401f'; g.lineWidth = 2.2; g.stroke(paths[i]) }
    else if (s.h > .3 && s.w <= 0) { g.strokeStyle = `rgba(216,64,31,${(s.h - .2) * (calm ? 1 : .7 + .3 * Math.sin(T * 7 + i))})`; g.lineWidth = 2.4; g.setLineDash([4, 3]); g.stroke(paths[i]); g.setLineDash([]) } });
  if (hover >= 0) { g.strokeStyle = INK; g.lineWidth = 3 / z; g.stroke(paths[hover]) }
  // The wind, on the printed compass
  { const w = S.wind, L = 26 + w.v * 26; g.save(); g.translate(147, 661.5); g.rotate(w.a); g.fillStyle = '#d8401f'; g.strokeStyle = INK; g.lineWidth = 1.3; g.beginPath(); g.moveTo(-L, -3.5); g.lineTo(L - 15, -3.5); g.lineTo(L - 15, -10); g.lineTo(L, 0); g.lineTo(L - 15, 10); g.lineTo(L - 15, 3.500); g.lineTo(-L, 3.5); g.closePath(); g.fill(); g.stroke(); g.restore() }
  // Hoses and water
  for (const u of Object.values(S.crew)) { if (u.to < 0) continue; const c = B[u.to].c;
    if (u.path.length) { g.strokeStyle = u.kind === sel && !demo ? '#a3271b' : 'rgba(28,24,20,.4)'; g.lineWidth = 2 / z; g.setLineDash([7 / z, 5 / z]); g.beginPath(); g.moveTo(...u.p); u.path.forEach(p => g.lineTo(...p)); if (u.kind !== 'bathers') g.lineTo(...c); g.stroke(); g.setLineDash([]) }
    else if (u.kind !== 'ladder') { if (u.kind === 'engine') { const w = Sim.water(u.p), mx = (w.p[0] + u.p[0]) / 2, my = (w.p[1] + u.p[1]) / 2; g.lineCap = 'round'; for (const [col, wd] of [[INK, 4.4], ['#c98a3c', 2.6]]) { g.strokeStyle = col; g.lineWidth = Math.max(wd, wd * 1.1 / z); g.beginPath(); g.moveTo(...w.p); g.quadraticCurveTo(mx + 14, my - 10, ...u.p); g.stroke() } g.lineCap = 'butt' }
      const d = Math.hypot(c[0] - u.p[0], c[1] - u.p[1]), up = 12 + d * .28, n = u.kind === 'engine' ? 22 : 8; g.strokeStyle = 'rgba(47,140,170,.45)'; if (u.kind === 'engine') { g.lineWidth = 3.5; g.beginPath(); g.moveTo(u.p[0], u.p[1] - 9); g.quadraticCurveTo((u.p[0] + c[0]) / 2, (u.p[1] + c[1]) / 2 - up * 1.6, ...c); g.stroke() }
      for (let k = 0; k < n; k++) { const q = (k / n + (paused ? 0 : T * 1.3)) % 1, x = u.p[0] + (c[0] - u.p[0]) * q + Math.sin(k * 9) * 4 * q, y = u.p[1] - 9 * (1 - q) + (c[1] - u.p[1]) * q - Math.sin(q * 3.14) * up * .8 + Math.cos(k * 7) * 4 * q; g.fillStyle = '#4fb0cc'; g.strokeStyle = '#1d5668'; g.lineWidth = .6; g.beginPath(); g.arc(x, y, u.kind === 'engine' ? 2.4 : 3, 0, 7); g.fill(); g.stroke() } } }
  // Everything that stands up, back to front
  const things = [];
  for (const i of lit) { const s = S.b[i]; if (!on(B[i].c, 120)) continue; const n = Math.max(1, Math.ceil(spots[i].length * Math.min(1, .25 + s.f))); for (let k = 0; k < n; k++) { const p = spots[i][(k * 5) % spots[i].length] || spots[i][0]; things.push([p[1], () => { const fr = calm ? k % 4 : Math.floor(T * 7 + k * 1.7 + i) % 4, w = Math.max(9 / z, (8 + 15 * s.f) * (.85 + .15 * Math.sin(T * 5 + k * 2 + i))) * z, q = px(...p); sprite('flame' + fr, q[0] + S.wind.v * Math.cos(S.wind.a) * 4, q[1] + 3 * z, w, k % 2) }]) } }
  const cs = Math.max(small.matches ? 54 : 46, Math.min(92, 40 * z));
  for (const u of Object.values(S.crew)) things.push([u.p[1] + 4, () => { const [x, y] = px(...u.p), go = u.path.length, left = (go ? u.path[0][0] : u.to >= 0 ? B[u.to].c[0] : u.p[0] + (u.left ? -1 : 1)) < u.p[0], hop = go && !paused && !calm ? Math.abs(Math.sin(T * 11)) * 3 : 0; u.left = left;
    if (u.kind === sel && !demo) { g.fillStyle = 'rgba(247,220,85,.75)'; g.strokeStyle = INK; g.lineWidth = 2; g.beginPath(); g.ellipse(x, y + 5, cs * .62, cs * .17, 0, 0, 7); g.fill(); g.stroke() } sprite(u.kind, x, y + 9 - hop, u.kind === 'bathers' ? cs * .82 : u.kind === 'ladder' ? cs * 1.12 : cs, left);
    if (u.kind === 'engine' && !calm && Math.random() < .12 && !paused) parts.push({ x: u.p[0] + (left ? 12 : -12), y: u.p[1] - 20, r: 2, t: 0, l: 1.4, a: .35 });
    if (u.work > 0 && u.work < 1 && u.kind === 'ladder') { g.fillStyle = INK; g.fillRect(x - 22, y + 13, 44, 7); g.fillStyle = '#f7dc55'; g.fillRect(x - 20, y + 15, 40 * u.work, 3) } }]);
  for (const h of herd) if (h.t > 0) things.push([h.p[1], () => { const [x, y] = px(...h.p); sprite(h.w, x, y - (calm ? 0 : Math.abs(Math.sin(h.t * 13)) * 5), Math.max(24, 17 * z), Math.cos(h.a) < 0) }]);
  if (cow && !demo) things.push([cow.p[1] + 14, () => { const [x, y] = px(cow.p[0] + 24, cow.p[1] + 14); sprite('cow', x, y, Math.max(34, 24 * z), B[cow.to].c[0] < cow.p[0] - 2) }]);
  screen(); things.sort((a, b) => a[0] - b[0]).forEach(t => t[1]());
  // Smoke, embers, splashes
  if (flat.puff) for (const p of parts) { const [x, y] = px(p.x, p.y), r = p.r * z; g.globalAlpha = p.a * (1 - p.t / p.l); g.drawImage(flat.puff, x - r, y - r, 2 * r, 2 * r) } g.globalAlpha = 1;
  for (const e of S.embers) { const x = e.a[0] + (e.z[0] - e.a[0]) * e.u, y = e.a[1] + (e.z[1] - e.a[1]) * e.u - Math.sin(e.u * 3.14) * 34, [X, Y] = px(x, y); g.fillStyle = '#ffd34d'; g.strokeStyle = '#d8401f'; g.lineWidth = 2.5; g.beginPath(); g.arc(X, Y, 4, 0, 7); g.fill(); g.stroke() }
  for (const s of splash) { const [x, y] = px(...s.p), u = Math.min(1, s.t / 1.2); if (s.k === 'cream') { if (s.t < .5) sprite('cream', x, y - (1 - s.t / .5) * 260, 90); else { g.fillStyle = `rgba(255,248,232,${1.1 - u})`; g.strokeStyle = `rgba(28,24,20,${1 - u})`; g.lineWidth = 2; g.beginPath(); for (let k = 0; k <= 40; k++) { const a = k / 40 * 6.283, r = 48 * z * (.8 + .2 * Math.sin(k * 2.4)) * Math.min(1, u * 1.6); g.lineTo(x + Math.cos(a) * r, y + Math.sin(a) * r) } g.fill(); g.stroke() } }
    else if (s.k === 'sheets') { for (let k = 0; k < 7; k++) { const a = k * .9, r = 62 * z * Math.min(1, u * 1.5); g.globalAlpha = Math.max(0, 1 - Math.max(0, s.t - 1) / .8); sprite('sheets', x + Math.cos(a) * r, y + Math.sin(a) * r + 14, 40); g.globalAlpha = 1 } }
    else { const yy = Math.max(110, Math.min(ch - 90, y)), xx = Math.max(60, Math.min(cw - 60, x)); g.strokeStyle = '#a3271b'; g.lineWidth = 4; for (let k = 0; k < 3; k++) { const r = 30 + ((s.t * 80 + k * 34) % 102); g.globalAlpha = Math.max(0, 1 - r / 135) * Math.max(0, 1 - s.t / 2.4); g.beginPath(); g.arc(xx, yy - 22, r, 0, 7); g.stroke() } g.globalAlpha = Math.max(0, Math.min(1, (2.4 - s.t) * 2)); sprite(s.k, xx, yy + 14, 74); g.globalAlpha = 1 } }
  if (S.rain) { g.strokeStyle = 'rgba(40,110,140,.35)'; g.lineWidth = 1.5; g.beginPath(); for (let k = 0; k < 90; k++) { const x = (k * 137.5 + T * 60) % cw, y = (k * 71.3 + T * 620) % ch; g.moveTo(x, y); g.lineTo(x - 3, y + 13) } g.stroke() }
  if (demo) return;
  said = []; const foot = $('wire').offsetHeight;
  for (const i of lit) if (S.b[i].tr && on(B[i].c, 0)) { const [x, y] = px(...B[i].c); bubble(x, y - 14 * z, S.b[i].tr.replace(/^(a|an) /, 'my ') + '!') }
  // Fires out of view
  far = []; for (const i of lit) { const [x, y] = px(...B[i].c); if (x > 0 && y > 50 && x < cw && y < ch - foot) continue; const Y = Math.max(100, Math.min(ch - foot - 26, y)), zb = $('zoom'), X = Math.max(24, Math.min(cw - 24 - (Y > ch - foot - zb.offsetHeight - 40 ? zb.offsetWidth + 14 : 0), x)); if (far.some(f => Math.hypot(f[0] - X, f[1] - Y) < 38)) continue; far.push([X, Y, i]); g.fillStyle = '#fcf1d9'; g.strokeStyle = INK; g.lineWidth = 2; g.beginPath(); g.arc(X, Y - 8, 17, 0, 7); g.fill(); g.stroke(); sprite('flame' + (i % 4), X, Y + 5, 17) } }

let was = 0, ptimer = 0, stamp = 0;
function frame(now) { requestAnimationFrame(frame); if (!S || !B.length) return; const dt = Math.min(.1, (now - was) / 1000 || 0); was = now; clock += dt;
  if (tween) { tween.u = Math.min(1, tween.u + dt / .7); const e = 1 - (1 - tween.u) ** 3; for (const k of 'xyz') cam[k] = tween.a[k] + (tween.b[k] - tween.a[k]) * e; keep(); if (tween.u >= 1) tween = null }
  if (!paused) { acc += dt * (fast && !demo ? 2 : 1); while (acc >= .1) { acc -= .1; Sim.step(S, .1); if (demo && (S.over || S.t > 280)) { menu(); return } } drain();
    if ((stamp += dt) > .3) { stamp = 0; const burning = S.b.map((s, i) => i).filter(i => S.b[i].s === 1); for (const i of burning) { const s = S.b[i], b = B[i]; scorch(b.c[0], b.c[1], Math.sqrt(b.ar) * .8 + 14, .02 + s.f * .02);
        if (!calm && parts.length < 170 && Math.random() < .25 + s.f * .5) { const p = spots[i][Math.floor(Math.random() * spots[i].length)]; parts.push({ x: p[0], y: p[1] - 14, r: 5 + s.f * 5, t: 0, l: 3.2, a: .3 }) } } }
    for (const p of parts) { p.t += dt; p.r += dt * 4.5; p.x += Math.cos(S.wind.a) * S.wind.v * 34 * dt; p.y += Math.sin(S.wind.a) * S.wind.v * 34 * dt - 5 * dt } parts = parts.filter(p => p.t < p.l);
    for (const h of herd) { h.t += dt; if (h.t > 0) { h.a += (Math.random() - .5) * 2.4 * dt; h.p[0] += Math.cos(h.a) * h.v * dt; h.p[1] += Math.sin(h.a) * h.v * dt * .8 } } herd = herd.filter(h => h.p[0] > -40 && h.p[0] < W + 40 && h.p[1] > -40 && h.p[1] < H + 40);
    if (cow) { const c = B[cow.to].c, d = Math.hypot(c[0] - cow.p[0], c[1] - cow.p[1]); if (d > 2) { const m = Math.min(d, 90 * dt); cow.p[0] += (c[0] - cow.p[0]) * m / d; cow.p[1] += (c[1] - cow.p[1]) * m / d } } }
  for (const s of splash) s.t += dt; splash = splash.filter(s => s.t < 2.4);
  if ((ptimer += dt) > .2) { ptimer = 0; panel(); if (hover >= 0) S.b[hover].s > 2 ? tip(-1) : tip(hover) } draw() }

async function start(saved) { try { const r = await fetch('buildings.json'); if (!r.ok) throw Error(r.status); B = await r.json() } catch (e) { console.error(e); $('levels').textContent = 'The buildings didn’t load. Reload the page to try again.'; return }
  Sim.load(B); shapes(); menu(); if (saved && saved.S && saved.S.v === 1 && saved.S.b.length === B.length && !saved.S.over) { S = saved.S; demo = false; enter(); waiting = false; paused = true; cam = saved.cam || cam; keep(); tell('The town held its breath while the page was updated. Press Go.') } requestAnimationFrame(frame) }
const hot = window.claude?.hot; hot?.snapshot?.(() => demo || !S ? {} : { S, cam });
if (hot?.ready) hot.ready(start); else start(hot?.data ?? {});
window.__sim = { get S() { return S }, get cam() { return cam }, px };
}
