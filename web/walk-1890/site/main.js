{
const $ = i => document.getElementById(i), touch = matchMedia('(pointer:coarse)').matches, small = touch || innerWidth < 700;
const fail = m => { $('fail').textContent = m; $('fail').hidden = false; $('start').hidden = true; };
$('kb').hidden = touch; $('tb').hidden = !touch;
const SKY = '#e8dfc8', cam = new THREE.PerspectiveCamera(62, 1, .12, 1400), scene = new THREE.Scene();
let R; try { R = new THREE.WebGLRenderer({ canvas: $('view'), antialias: !small, powerPreference: 'high-performance' }); } catch (e) { fail('This browser could not start 3D graphics. Try another browser, or turn hardware acceleration on.'); throw e; }
R.setPixelRatio(Math.min(devicePixelRatio, small ? 1.5 : 1.75)); R.shadowMap.enabled = true; R.shadowMap.type = THREE.PCFSoftShadowMap; R.toneMapping = THREE.AgXToneMapping; R.toneMappingExposure = 1.5;
scene.fog = new THREE.Fog(SKY, 90, 620);
const sunDir = new THREE.Vector3(-.62, .62, .5).normalize(), sun = new THREE.DirectionalLight('#ffe6bd', 3.3), hemi = new THREE.HemisphereLight('#cfe0ea', '#b39a74', 1.75);
sun.castShadow = true; sun.shadow.mapSize.setScalar(small ? 1536 : 3072); Object.assign(sun.shadow.camera, { left: -75, right: 75, top: 75, bottom: -75, near: 10, far: 330 }); sun.shadow.bias = -.0006; sun.shadow.normalBias = .06; scene.add(sun, sun.target, hemi);
const dome = new THREE.Mesh(new THREE.SphereGeometry(1200, 32, 20), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false, uniforms: { s: { value: sunDir }, t: { value: 0 }, m: { value: 0 } },
  vertexShader: 'varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader: `varying vec3 d;uniform vec3 s;uniform float t,m;float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+1.),f.x),f.y);}float b(vec2 p){float v=0.,a=.5;for(int i=0;i<5;i++){v+=a*n(p);p=p*2.03+7.;a*=.5;}return v;}
  void main(){vec3 q=normalize(d);float y=max(q.y,0.);vec3 lo=vec3(.91,.875,.785),mi=vec3(.66,.78,.83),hi=vec3(.32,.52,.68);vec3 c=mix(lo,mi,smoothstep(0.,.22,y));c=mix(c,hi,smoothstep(.15,.85,y));vec2 u=q.xz/(y+.16)*1.25+t*.004;float k=smoothstep(.5,.82,b(u))*smoothstep(.02,.22,y);float l=smoothstep(.5,.9,b(u+s.xz*.18));c=mix(c,mix(vec3(1.,.985,.94),vec3(.78,.8,.82),l),k*.85);c+=vec3(1.,.8,.5)*pow(max(dot(q,s),0.),60.)*.35;c=mix(c,vec3(.91,.875,.785),m*.75);gl_FragColor=vec4(c,1.);}` }));
dome.renderOrder = -1; scene.add(dome);
const paper = new THREE.Mesh(new THREE.PlaneGeometry(3000, 3000), new THREE.MeshBasicMaterial({ color: '#f3e8cc', toneMapped: false })); paper.rotation.x = -Math.PI / 2; paper.position.y = -.62; scene.add(paper);

const P = { x: 0, z: 0, y: 1.8, yaw: 0, pitch: 0, fly: false }, keys = {}, vel = { x: 0, z: 0 };
let year = 1890, busy = false; const towns = {}, INFO = { 1890: '21 map sheets joined', 1905: '28 map sheets joined' };
let edge, T, W, live, mapOnly = false, going = false, aim = null, sel = null, inPhoto = null, joy = null, imgs = {}, mm = null;
const fmt = n => n % 1 ? (Math.floor(n) || '') + '½' : String(n);
/* the map's abbreviations, spelled out */
const WORDS = [[/^d\.?$/, 'dwelling'], [/^d(\.;|;)/, 'dwelling;'], [/\bd\. ?ab?v\./g, 'dwelling above'], [/; d\.?$/, '; dwelling'], [/\bw\.c\./g, 'water closet'], [/\bcarp'(r|ter)\b\.?/g, 'carpenter'], [/\bpass\./g, 'passenger'], [/\br\.r\./g, 'railroad'], [/\brest\./g, 'restaurant'], [/bill'ds/g, 'billiards'], [/\bboardg\./g, 'boarding'], [/board'g\./g, 'boarding'], [/laund'y/g, 'laundry'], [/\bbl?\. sm\./g, 'blacksmith'], [/\bkitch\./g, 'kitchen'], [/\bclo\./g, 'clothing'], [/\bd\. ?g\./g, 'dry goods'], [/\bb\. ?& s(hoes|\.)/g, 'boots and shoes'], [/\bgro\./g, 'groceries'], [/\bmilly\./g, 'millinery'], [/\bconfec\./g, 'confectionery'], [/watch m'k'r\./g, 'watchmaker'], [/\bp\.o\./g, 'post office'], [/y\.m\.c\.a\./g, 'Y.M.C.A.'], [/u\.s\. exp\. co\./g, 'U.S. Express Co.'], [/\brm\./g, 'room'], [/\bfac\./g, 'factory'], [/\bvac\./g, 'vacant'], [/\bcarr\./g, 'carriage'], [/reposit'y/g, 'repository'], [/carp(ent|')?t?'r\.?/g, 'carpenter'], [/\bin bas\./g, 'in basement'], [/\bbas\. /g, 'basement '], [/\babv\./g, 'above'], [/\bmach\./g, 'machine'], [/u\.p\. b'l'r/g, 'upright boiler'], [/eng\./g, 'engine'], [/tenem'ts/g, 'tenements'], [/\bir\. cl\./g, 'iron clad'], [/\bwhol\./g, 'wholesale'], [/^w\.t\.$/, 'water tank'], [/vent'r/g, 'ventilator'], [/\bco\./g, 'co.']];
const plain = u => WORDS.reduce((s, [a, b]) => s.replace(a, b), u).replace(/;/g, ',');
const cap = s => s[0].toUpperCase() + s.slice(1);
const title = b => b.t && !b.n && !b.u ? 'Tent' : b.n ? b.n.replace(/Bl'k/, 'Block') : b.u ? cap(plain(b.u)) : 'Building with no label';

(async () => {
  use(await raise(1890, p => { $('go').style.setProperty('--p', p * 100 + '%'); }));
  cam.layers.enable(1); stand(PLACES[1890][0]); size(); $('go').disabled = $('go5').disabled = false; $('go').textContent = 'Start in 1890'; requestAnimationFrame(loop); window.ready = true;
})().catch(e => { console.error(e); fail('The town did not load. Reload the page to try again.'); });

/* ---- the two years. Each is raised the first time it is asked for, then kept, so switching back is instant ---- */
async function raise(y, tick, home) {
  if (towns[y]) return towns[y]; const pre = y === 1890 ? '' : y + '-', r = await fetch(pre + 'town.json'); if (!r.ok) throw new Error('town ' + r.status);
  const T = await r.json(), W = await Town.build(T, scene, small, tick, home), t = { y, pre, T, W, live: Life.build(T, W, small), mm: null }, i = new Image();
  t.edge = T.cover.reduce((m, p) => [Math.min(m[0], p[0]), Math.min(m[1], p[1]), Math.max(m[2], p[0]), Math.max(m[3], p[1])], [1e9, 1e9, -1e9, -1e9]);
  i.onload = () => { t.mm = { c: i, k: i.width / T.mosaic.w, x0: T.mosaic.x0, z0: T.mosaic.z0 }; if (year === y) { mm = t.mm; if (!$('big').hidden) drawBig(); } }; i.src = pre + 'town.webp'; return towns[y] = t;
}
function use(t) {
  if (W) W.town.visible = W.maps.visible = false; ({ T, W, live, edge, mm } = t); year = t.y; W.town.visible = !mapOnly; W.maps.visible = mapOnly; if (mapOnly) W.mapView(P.x, P.z);
  aim = undefined; sel = null; sx = 1e9; for (const y of [1890, 1905]) for (const b of [$('y' + y), $('p' + y)]) b.setAttribute('aria-pressed', y === year); $('view').setAttribute('aria-label', `3D view of the town in ${year}. Use W A S D to walk, drag to look around.`); places();
}
async function setYear(y) {
  if (busy || y === year) return; busy = true; const b = [$('y' + y), $('p' + y), y === 1905 ? $('go5') : $('go')], was = b.map(e => e.textContent), at0 = [P.x, P.z]; if (!towns[y]) b.forEach((e, i) => { e.textContent = i < 2 ? 'Raising' : 'Raising ' + y; });
  try {
    const t = await raise(y, () => { }, at0); use(t); $('card').hidden = true;
    if (!inPhoto && !P.fly) { if (!W.inside(T.cover, P.x, P.z)) stand(PLACES[year][0]); else { dry(); push(); } }          // same spot, unless a wall or water is there in the other year
    if (inPhoto && $('new').hidden) { $('pnote').textContent = note(inPhoto); size(); } if (!$('big').hidden) drawBig(); return true;
  } catch (e) { console.error(e); $('note').textContent = `${y} did not load. Try again.`; $('note').hidden = false; setTimeout(() => { $('note').hidden = true; }, 5000); }
  finally { b.forEach((e, i) => { e.textContent = was[i]; }); busy = false; }
}
function dry() { const wet = () => W.wet(P.x, P.z); if (wet()) for (let r = 10; r < 400 && wet(); r += 10) for (let a = 0; a < 6.2; a += .5) if (!W.wet(P.x + Math.cos(a) * r, P.z + Math.sin(a) * r)) { P.x += Math.cos(a) * r; P.z += Math.sin(a) * r; break; } }

/* ---- where to stand: x, z in metres from the middle of town ---- */
const mid = (a, b, t = .5) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
const face = (p, q) => ({ x: p[0], z: p[1], yaw: Math.atan2(-(q[0] - p[0]), -(q[1] - p[1])) });
const front = (id, d, side = 0) => () => { const b = T.buildings.find(b => b.id === id); let k = 0, m = -1; b.e.forEach((e, i) => { const L = Math.hypot(b.r[i][0] - b.r[(i + 1) % b.r.length][0], b.r[i][1] - b.r[(i + 1) % b.r.length][1]); if (e >= 0 && L > m) { m = L; k = i; } }); const F = W.frame(b.r[k], b.r[(k + 1) % b.r.length]), p = F.at(F.L / 2 + side, 0, d), q = F.at(F.L / 2, 0, 0); return face([p[0], p[2]], [q[0], q[2]]); };
const down = (a, e, back, side) => { const l = Math.hypot(e[0] - a[0], e[1] - a[1]), x = (e[0] - a[0]) / l, z = (e[1] - a[1]) / l, p = [a[0] - x * back - z * side, a[1] - z * back + x * side]; return face(p, [p[0] + x, p[1] + z]); };
const named = (n, d, side) => () => front(T.buildings.find(b => b.n === n).id, d, side)();
const PLACES = { 1890: [
  { n: 'Cookman Avenue at Main', f: () => down(T.blocks[1][4], T.blocks[1][3], 12, 11) },
  { n: 'Cookman at Bond', f: () => face(mid(T.blocks[5][3], T.blocks[6][0], .42), mid(T.blocks[5][2], T.blocks[6][1], .35)) },
  { n: 'Byram Building', f: () => { const c = T.blocks[4][2]; return face([c[0] + 19, c[1] + 23], [c[0] - 6, c[1] - 6]); } }, { n: 'Mattison Avenue', f: () => down(T.blocks[0][3], T.blocks[0][2], 8, 11) },
  { n: 'Public school', f: () => { const c = mid(T.blocks[14][3], T.blocks[14][0], .8); return face([c[0] - 12, c[1] - 3], mid(T.blocks[14][3], T.blocks[14][1], .26)); } }, { n: 'Grand Opera House', f: () => { const c = T.blocks[18][5]; return face([c[0] - 14, c[1] + 17], [c[0] + 20, c[1] - 6]); } }, { n: 'Grand Avenue Hotel', f: () => { const c = T.blocks[17][2]; return face([c[0] + 14, c[1] + 21], [c[0] - 14, c[1] - 14]); } }, { n: 'First Baptist Church', f: front('35-0019', 26, 10) },
  { n: 'Wesley Lake', f: () => { const c = T.blocks[6][2]; return face([c[0] + 6, c[1] + 25], [c[0] + 90, c[1] + 6]); } },
  { n: 'Coleman House', f: named('Coleman House', 30, -14) }, { n: 'Ocean Hotel', f: named('Ocean Hotel', 26, 10) }, { n: 'The beach', f: () => { const b = T.buildings.find(b => b.n === 'The Belvidere'), z = b.bb[1]; let x = b.bb[2]; while (!W.wet(x, z) && x < 1400) x += 2; return face([x - 22, z], [x - 60, z + 120]); } }, { n: 'Hotel Brunswick', f: named('Hotel Brunswick', 28, 12) },
  { n: 'Third Avenue hotels', f: named('Brighton Hotel', 14, 24) }, { n: 'Sunset Lake', f: () => { const w = T.waters[1], p = w.reduce((m, q) => q[0] > m[0] ? q : m), c = [p[0] + 14, p[1] + 6]; return face(c, [c[0] - 100, c[1] - 25]); } }, { n: 'Educational Hall', f: named('Educational Hall', 30, 8) }, { n: 'Public library', f: () => front(T.buildings.find(b => b.u === 'public library').id, 26, 10)() }, { n: 'First M.E. Church', f: named('First M.E. Church', 28, 10) },
  { n: 'Railroad station', f: () => { const b = T.buildings.find(b => /Passenger Station/.test(b.n || '')); return face([b.bb[2] + 16, b.bb[3] + 6], [(b.bb[0] + b.bb[2]) / 2, (b.bb[1] + b.bb[3]) / 2]); } }, { n: 'Springwood Avenue', f: named('Zion M.E. Church', 13, 13) }], 1905: [
  { n: 'Cookman Avenue at Main', f: () => down(T.blocks[1][4], T.blocks[1][3], 12, 11) }, { n: 'Steinbach’s store', f: () => { const b = T.buildings.find(b => b.n === 'The Steinbach Co.'), c = T.blocks[8][3]; return face([c[0] - 14, c[1] + 16], [(b.bb[0] + b.bb[2]) / 2, (b.bb[1] + b.bb[3]) / 2]); } }, { n: 'Central Hall', f: named('Central Hall', 15, 9) }, { n: 'High school', f: named('Asbury Park High School', 30, 12) },
  { n: 'The Palace and its Ferris wheel', f: () => { const w = T.wheel; return face([718, -128.5], [w[0], w[1]]); } }, { n: 'The Casino', f: () => { const b = T.buildings.find(b => /Casino/.test(b.n || '')), z = b.bb[1] - 40; return face(deckAt(z), [(b.bb[0] + b.bb[2]) / 2, (b.bb[1] + b.bb[3]) / 2]); } }, { n: 'The boardwalk', f: () => { const a = deckAt(-560), b = deckAt(-500); return face(a, b); } }, { n: 'Fishing pier', f: () => { const p = pier(); return face([p[0] - 26, p[1] - 7], p); } }, { n: 'Fifth Avenue Arcade', f: () => { const b = T.buildings.find(b => /Arcade/.test(b.n || '')); return face(deckAt(b.bb[1] - 24), [(b.bb[0] + b.bb[2]) / 2, (b.bb[1] + b.bb[3]) / 2]); } },
  { n: 'The Auditorium', f: named('Asbury Park Auditorium', 40, 14) }, { n: 'The Old Mill', f: named('The Old Mill', 24, 8) }, { n: 'Coleman House', f: named('Coleman House', 30, -14) }, { n: 'Hotel Brunswick', f: named('Hotel Brunswick', 28, 12) }, { n: 'Sunset Lake footbridge', f: () => { const r = [...T.deck[3][0]].sort((a, b) => a[1] - b[1]), a = mid(r[0], r[1]), b = mid(r.at(-1), r.at(-2)); return face(mid(a, b, .1), b); } },
  { n: 'Educational Hall', f: named('Educational Hall', 30, 8) }, { n: 'First M.E. Church', f: named('First M.E. Church', 28, 10) }, { n: 'Ocean Grove tents', f: () => { const r = T.blocks.at(-2); return face([r[0][0] - 12, r[0][1] + 2], [r[2][0], (r[0][1] + r[2][1]) / 2]); } }, { n: 'Springwood Avenue', f: named('Lyric Hall', 13, 10) }, { n: 'West Park School', f: named('West Park School', 26, 8) }, { n: 'Power station', f: named('Atlantic Coast Elec. Light Co.', 24, 8) }] };
function deckAt(z) { const s = T.stroll.flat().filter(p => Math.abs(p[1] - z) < 11), x = s.reduce((a, p) => a + p[0], 0) / s.length; return [x, z]; }
function pier() { const e = T.deck[0][0].filter(p => p[1] > -305 && p[1] < -245).sort((a, b) => b[0] - a[0]); return mid(e[0], e[1]); }
function stand(p) { const v = p.f(); if (P.fly) toggleFly(); Object.assign(P, v, { pitch: .03 }); vel.x = vel.z = 0; dry(); push(); }
function places() { $('places').replaceChildren(...PLACES[year].map(p => { const b = document.createElement('button'); b.textContent = p.n; b.onclick = () => { stand(p); $('big').hidden = true; $('view').focus(); }; return b; })); }

/* ---- moving about ---- */
const RAD = .38;
function ground(x, z) { if (W.paved(x, z)) { const b = W.find(x, z, null, true); return b && b.p && !W.inside(b.r, x, z) ? .13 + (b.kind === 'shop' ? 0 : b.base) : .12; } return 0; }
function push() {
  for (let n = 0; n < 3; n++) {
    const seen = new Set(); for (const dx of [-1, 1]) for (const dz of [-1, 1]) for (const b of W.grid.get(W.key(P.x + dx, P.z + dz)) || []) seen.add(b);
    for (const b of seen) { const r = b.r, ins = W.inside(r, P.x, P.z); let best = 9, bx, bz; for (let i = 0; i < r.length; i++) { const a = r[i], c = r[(i + 1) % r.length], dx = c[0] - a[0], dz = c[1] - a[1], t = Math.max(0, Math.min(1, ((P.x - a[0]) * dx + (P.z - a[1]) * dz) / (dx * dx + dz * dz || 1))), qx = a[0] + dx * t, qz = a[1] + dz * t, d = Math.hypot(P.x - qx, P.z - qz); if (d < best) { best = d; bx = qx; bz = qz; } }
      if (ins || best < RAD) { const l = best || 1e-3, s = ins ? -1 : 1; P.x = bx + (P.x - bx) / l * RAD * s; P.z = bz + (P.z - bz) / l * RAD * s; } }
  }
}
function move(dt) {
  let f = (keys.KeyW || keys.ArrowUp ? 1 : 0) - (keys.KeyS || keys.ArrowDown ? 1 : 0), s = (keys.KeyD ? 1 : 0) - (keys.KeyA ? 1 : 0); if (joy) { f -= joy.dy; s += joy.dx; }
  P.yaw += ((keys.ArrowLeft ? 1 : 0) - (keys.ArrowRight ? 1 : 0)) * dt * 1.7;
  const l = Math.hypot(f, s); if (l > 1) { f /= l; s /= l; } const v = P.fly ? 38 : keys.ShiftLeft || keys.ShiftRight ? 9 : joy && l > .95 ? 5.5 : 3.6, c = Math.cos(P.yaw), n = Math.sin(P.yaw), tx = (-n * f + c * s) * v, tz = (-c * f - n * s) * v, k = 1 - Math.exp(-dt * 10);
  vel.x += (tx - vel.x) * k; vel.z += (tz - vel.z) * k; const ox = P.x, oz = P.z; P.x += vel.x * dt; P.z += vel.z * dt; const e = P.fly ? 60 : 25, q = edge; P.x = Math.max(q[0] - e, Math.min(q[2] + e, P.x)); P.z = Math.max(q[1] - e, Math.min(q[3] + e, P.z)); if (!P.fly && !W.inside(T.cover, P.x, P.z) && T.cover.every((a, i) => W.segd(P.x, P.z, a, T.cover[(i + 1) % T.cover.length]) > 14)) { P.x = ox; P.z = oz; }
  if (!P.fly) { push(); if (W.find(P.x, P.z) && !W.find(ox, oz)) { P.x = ox; P.z = oz; } if (W.wet(P.x, P.z)) { if (!W.wet(P.x, oz)) P.z = oz; else if (!W.wet(ox, P.z)) P.x = ox; else { P.x = ox; P.z = oz; } } }
  const y = P.fly ? 105 : ground(P.x, P.z) + 1.68 + (l && !P.fly ? Math.sin(performance.now() / 95) * .018 : 0); P.y += (y - P.y) * (1 - Math.exp(-dt * (P.fly || P.y > 4 ? 3.5 : 12)));
}
function toggleFly() { P.fly = !P.fly; P.pitch = P.fly ? -.75 : .03; $('up').textContent = P.fly ? 'Back to the street' : 'From above'; $('dot').hidden = P.fly; if (P.fly) { P.x += Math.sin(P.yaw) * 60; P.z += Math.cos(P.yaw) * 60; } }
function setMap(m) { mapOnly = m; W.town.visible = !m; W.maps.visible = m; if (m) W.mapView(P.x, P.z); dome.material.uniforms.m.value = m ? 1 : 0; R.shadowMap.needsUpdate = true; $('asTown').setAttribute('aria-pressed', !m); $('asMap').setAttribute('aria-pressed', m); document.body.classList.toggle('pale', m); }

/* ---- what am I looking at ---- */
function hit(dx, dy, dz) { for (let t = .5; t < (P.fly ? 330 : 70); t += .4) { const x = cam.position.x + dx * t, y = cam.position.y + dy * t, z = cam.position.z + dz * t; if (y < 0) return null; const b = W.find(x, z, null, true); if (b && y < b.top + .5) return b; } return null; }
const ray = new THREE.Vector3(), at = (x, y) => { ray.set(x / innerWidth * 2 - 1, 1 - y / innerHeight * 2, .5).unproject(cam).sub(cam.position).normalize(); return hit(ray.x, ray.y, ray.z); };
function caption() { const b = P.fly ? null : at(innerWidth / 2, innerHeight / 2); if (b === aim) return; aim = b; $('look').hidden = !b || !$('card').hidden || !!inPhoto; if (b) { $('lname').textContent = title(b); $('ldesc').textContent = [b.a && 'No. ' + b.a.replace(/; /g, ', '), b.m === 'brick' ? 'brick' : 'wood frame', touch ? 'tap for more' : 'click for more'].filter(Boolean).join(' · '); } }
const el = (t, s, c) => { const e = document.createElement(t); if (s) e.textContent = s; if (c) e.className = c; return e; };
function card(b) {
  sel = b; const f = $('facts'); f.replaceChildren(el('h2', title(b))); const dl = el('dl'), row = (k, v, c) => { const d = el('dd', v); if (c === 2) d.append(el('small', 'corrected against the sheet')); else if (c != null && c < .8) d.append(el('small', `hard to read: the reader was ${Math.round(c * 100)}% sure`)); dl.append(el('dt', k), d); };
  f.append(el('h3', `What the ${year} map says`)); row('Label', b.u ? (plain(b.u) === b.u.replace(/;/g, ',') ? plain(b.u) : `${plain(b.u)} (printed “${b.u}”)`) : 'none read', b.u && b.uc); if (b.n) row('Name', b.n, b.nc); row('Number', b.a ? b.a.replace(/; /g, ', ') : 'none read', b.a && b.ac); row('Height', b.guess ? 'not read' : fmt(b.st) + (b.st === 1 ? ' story' : ' stories'), b.guess ? null : b.sc); row('Walls', { brick: 'brick', frame: 'wood frame', frame_special: 'wood frame, special hazard' }[b.m]); if (b.p) row('Porch', 'drawn as a dashed line'); if (W.FRENCH.has(b.id)) row('Roof', 'French roof, printed on the sheet'); if (T.wheel && /Palace/.test(b.n || '')) row('Printed', 'Ferris wheel 67 ft. diameter'); if (b.t) row('Printed', 'Ocean Grove Tenting Grounds'); if (b.l != null) row('Lot', String(b.l)); row('Sheet', b.sh); f.append(dl);
  if (!/^3[56]/.test(b.id)) f.append(el('p', b.x ? 'Marked to check: ' + b.x.split('; ').filter(t => !/^Low confidence/.test(t)).concat(/Low confidence/.test(b.x) ? ['A reading the computer was unsure of'] : []).join('. ') + '.' : b.k ? 'Read by computer, then checked against the scan by Claude. No person has checked it.' : 'Read by computer. No person has checked it.', 'chk'));
  if (W.PHOTO[b.id]) f.append(el('h3', 'From an old photograph', 'photo'), el('p', cap(W.PHOTO[b.id]) + '.'));
  f.append(el('h3', 'Made up here', 'up'), el('p', (b.guess ? `The height: no story count was read, so ${b.st === 1 ? 'one story is' : 'two stories are'} a guess. ` : '') + (W.FRENCH.has(b.id) ? 'The roof’s exact shape, ' : W.PHOTO[b.id] ? 'Remaining details, ' : 'The roof shape, ') + 'windows, doors, colors, trim' + (b.signs.length ? ', and the paint and lettering on the signs. The words are the map’s.' : '.')));
  const s = T.sheets.find(s => s.l === b.sh), g = $('crop').getContext('2d'); g.fillStyle = '#efe6cc'; g.fillRect(0, 0, 700, 300);
  const draw = (im, o) => { const k = im.width / o.w, cx = ((b.bb[0] + b.bb[2]) / 2 - o.x0) * k, cy = ((b.bb[1] + b.bb[3]) / 2 - o.z0) * k, w = Math.max(b.bb[2] - b.bb[0], (b.bb[3] - b.bb[1]) * 7 / 3, 30) * 1.35 * k, h = w * 3 / 7, z = 700 / w; g.fillRect(0, 0, 700, 300); g.drawImage(im, cx - w / 2, cy - h / 2, w, h, 0, 0, 700, 300); g.beginPath(); (b.f || b.r).forEach(([x, y]) => g.lineTo(((x - o.x0) * k - cx + w / 2) * z, ((y - o.z0) * k - cy + h / 2) * z)); g.closePath(); g.lineWidth = 5; g.strokeStyle = '#c3262e'; g.stroke(); };
  if (mm) draw(mm.c, T.mosaic); const src = `${T.pre || ''}sheet${s.l}.webp`, im = imgs[src] || (imgs[src] = Object.assign(new Image(), { src })), sharp = () => sel === b && draw(im, s); if (im.complete && im.width) sharp(); else im.addEventListener('load', sharp, { once: true });
  $('card').hidden = false; $('card').scrollTop = 0; $('look').hidden = true; relock = !!document.pointerLockElement; if (relock) document.exitPointerLock();
}
let relock = false; const shut = () => { $('card').hidden = true; aim = undefined; $('view').focus(); if (relock) lock(); relock = false; }; $('cardx').onclick = shut; $('look').onclick = () => aim && card(aim);

/* ---- input ---- */
let inView = true; new IntersectionObserver(e => { inView = e.at(-1).isIntersecting; }).observe($('view'));      // rest while scrolled out of sight on a longer page
const V = $('view'); let drag = null, moved = 0;
V.addEventListener('pointerdown', e => {
  if (!going || inPhoto) return; V.focus();
  if (e.pointerType !== 'mouse' && e.clientX < innerWidth * .42 && e.clientY > innerHeight * .35 && !joy) { joy = { id: e.pointerId, x: e.clientX, y: e.clientY, dx: 0, dy: 0, m: 0 }; $('stick').hidden = false; $('stick').style.cssText = `left:${e.clientX}px;top:${e.clientY}px`; }
  else if (!drag) { drag = { id: e.pointerId, x: e.clientX, y: e.clientY }; moved = 0; }
  try { V.setPointerCapture(e.pointerId); } catch { }
});
V.addEventListener('pointermove', e => {
  if (document.pointerLockElement === V) { turn(e.movementX * .0021, e.movementY * .0021); return; }
  if (joy && e.pointerId === joy.id) { let x = (e.clientX - joy.x) / 46, y = (e.clientY - joy.y) / 46; const l = Math.hypot(x, y); joy.m = Math.max(joy.m, l); if (l > 1) { x /= l; y /= l; } joy.dx = x; joy.dy = y; $('stick').style.setProperty('--x', x * 34 + 'px'); $('stick').style.setProperty('--y', y * 34 + 'px'); return; }
  if (drag && e.pointerId === drag.id) { const x = e.clientX - drag.x, y = e.clientY - drag.y; moved += Math.abs(x) + Math.abs(y); drag.x = e.clientX; drag.y = e.clientY; const k = e.pointerType === 'mouse' ? .003 : .0052; turn(-x * k, -y * k); }
});
const turn = (x, y) => { P.yaw -= x; P.pitch = Math.max(-1.45, Math.min(1.3, P.pitch - y)); };
const lift = e => { const tap = x => { const b = at(e.clientX, e.clientY); if (b) card(b); else if (!$('card').hidden) shut(); else if (e.pointerType === 'mouse') lock(); }; if (joy && e.pointerId === joy.id) { const m = joy.m; joy = null; $('stick').hidden = true; if (m < .15) tap(); } else if (drag && e.pointerId === drag.id) { drag = null; if (moved < 6 && e.type === 'pointerup') { if (document.pointerLockElement === V) { const b = at(innerWidth / 2, innerHeight / 2); if (b) card(b); } else tap(); } } };
V.addEventListener('pointerup', lift); V.addEventListener('pointercancel', e => { if (joy && e.pointerId === joy.id) { joy = null; $('stick').hidden = true; } drag = null; });
const lock = () => { if (touch || !V.requestPointerLock) return; try { const p = V.requestPointerLock(); p && p.catch && p.catch(() => { }); } catch { } };
addEventListener('keydown', e => {
  if (!going || e.ctrlKey || e.metaKey || e.altKey || /INPUT/.test(e.target.tagName)) return; if (/^(Arrow|Space)/.test(e.code) && e.target === V) e.preventDefault(); if (e.repeat) return; keys[e.code] = 1;
  if (e.code === 'KeyM') setMap(!mapOnly); if (e.code === 'KeyY') setYear(year === 1890 ? 1905 : 1890); if (e.code === 'KeyF') toggleFly(); if (e.code === 'KeyE' && aim) card(aim); if (e.code === 'KeyL') lock();
  if (e.code === 'Escape') { if (inPhoto) photo(null); $('big').hidden = $('pics').hidden = true; shut(); }
});
addEventListener('keyup', e => { keys[e.code] = 0; }); addEventListener('blur', () => { for (const k in keys) keys[k] = 0; joy = null; $('stick').hidden = true; });
const begin = () => { going = true; $('start').hidden = true; for (const i of ['where', 'tools', 'mini', 'dot']) $(i).hidden = false; $('dot').hidden = P.fly; V.focus(); aim = undefined; };
$('go').onclick = async () => { if (year !== 1890 && !going) await setYear(1890); begin(); lock(); }; $('go5').onclick = async () => { if (year !== 1905 && !await setYear(1905)) return; stand(PLACES[1905][0]); begin(); };
for (const y of [1890, 1905]) { $('y' + y).onclick = () => setYear(y).then(() => V.focus()); $('p' + y).onclick = () => setYear(y); } $('asTown').onclick = () => setMap(false); $('asMap').onclick = () => setMap(true); $('up').onclick = toggleFly;
$('help').onclick = () => { $('start').hidden = !$('start').hidden; $('mini').hidden = !$('start').hidden; $('look').hidden = $('near').hidden = true; $('go').textContent = 'Keep walking'; $('go5').hidden = true; };

/* ---- the photographs ---- */
// Each photo stands where it was taken: c = [x, z, eye height], yaw, fov (of the picture's height), rise (how far the horizon sits below the middle), ar (width over height). The list is in photos.js.
const PH = window.PHOTOS; let back = null, mix = 60; window.PH = PH;
PH.forEach((p, i) => { p.i = i; });
const streetView = p => { const [a, b] = p.sv || [p.c[0] - Math.sin(p.yaw) * 12, p.c[1] - Math.cos(p.yaw) * 12], la = T.origin[1] - b / 111050, lo = T.origin[0] + a / (111320 * Math.cos(T.origin[1] * Math.PI / 180)); return `https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=${la.toFixed(6)},${lo.toFixed(6)}&heading=${Math.round((360 - p.yaw * 180 / Math.PI) % 360 + 360) % 360}&pitch=5`; };
const note = p => year === 1905 && p.t5 || p.t;
function photo(i) {
  if (i == null) { inPhoto = null; cam.layers.enable(1); $('photo').hidden = $('fade').hidden = true; Object.assign(P, back); for (const k of ['tools', 'mini', 'where']) $(k).hidden = false; $('dot').hidden = P.fly; size(); return; }
  if (!inPhoto) back = { ...P }; $('card').hidden = $('look').hidden = $('near').hidden = $('pics').hidden = $('big').hidden = true; for (const k of ['tools', 'mini', 'where', 'dot']) $(k).hidden = true; if (P.fly) toggleFly(); setMap(false); if (document.pointerLockElement) document.exitPointerLock();
  const p = inPhoto = PH[(i + PH.length) % PH.length]; cam.layers.disable(1);       // the made-up trees step aside so the buildings can be compared
  Object.assign(P, { x: p.c[0], z: p.c[1], y: p.c[2] || 1.75, yaw: p.yaw, pitch: 0 });
  $('old').src = p.s; $('old').alt = p.n + ', ' + p.y; $('ptitle').textContent = p.n + ', ' + p.y; $('pnote').textContent = note(p); $('pcred').textContent = p.by + '. '; $('plink').href = p.u; $('pcount').textContent = `${p.i + 1} of ${PH.length}`; $('sv').href = streetView(p);
  $('today').hidden = !p.now; if (p.now) { $('today').textContent = 'Now: ' + p.now.y; $('new').src = p.now.s; $('new').alt = p.now.n; } today(false); $('photo').hidden = $('fade').hidden = false; $('mix').value = mix; $('mix').oninput(); size();
}
const today = on => { const n = inPhoto && inPhoto.now; $('new').hidden = !on; $('today').setAttribute('aria-pressed', on); $('mixrow').hidden = on; if (n) { $('pnote').textContent = on ? n.t : note(inPhoto); $('pcred').textContent = (on ? n.by : inPhoto.by) + '. '; $('plink').href = on ? n.u : inPhoto.u; } if (inPhoto) size(); };
window.photo = photo; window.today = today;
$('today').onclick = () => today($('new').hidden); $('prev').onclick = () => photo(inPhoto.i - 1); $('next').onclick = () => photo(inPhoto.i + 1); $('fadex').onclick = () => { photo(null); V.focus(); }; $('mix').oninput = () => { mix = +$('mix').value; $('old').style.opacity = mix / 100; };
$('here').onclick = () => { const p = inPhoto; photo(null); Object.assign(P, { x: p.c[0], z: p.c[1], yaw: p.yaw, pitch: .03 }); vel.x = vel.z = 0; push(); V.focus(); };
$('photos').onclick = () => { $('pics').hidden = false; $('look').hidden = $('near').hidden = true; if (document.pointerLockElement) document.exitPointerLock(); }; $('picsx').onclick = () => { $('pics').hidden = true; aim = undefined; V.focus(); };
$('piclist').append(...PH.map((p, i) => { const b = document.createElement('button'), im = new Image(); im.loading = 'lazy'; im.src = p.s; im.alt = ''; b.append(im, el('b', p.n), el('i', p.y + (p.now ? ' and ' + p.now.y : ''))); b.onclick = () => photo(i); return b; }));
let by = null; function nearby() { let n = null, d = 22; if (!P.fly && !mapOnly) for (const p of PH) { const q = Math.hypot(P.x - p.c[0], P.z - p.c[1]); if (q < d) { d = q; n = p; } } if (n !== by) { by = n; if (n) $('nname').textContent = `${n.n}, ${n.y}`; } $('near').hidden = !n || !$('card').hidden || !$('start').hidden || !$('big').hidden || !$('pics').hidden; }
$('near').onclick = () => by && photo(by.i);

/* ---- maps ---- */
// mm: all the sheets of the year joined, north up
const arrow = (g, x, y, r) => { g.save(); g.translate(x, y); g.rotate(-P.yaw); g.beginPath(); g.moveTo(0, -r); g.lineTo(r * .72, r * .8); g.lineTo(0, r * .42); g.lineTo(-r * .72, r * .8); g.closePath(); g.fillStyle = '#c3262e'; g.strokeStyle = '#fff'; g.lineWidth = r * .22; g.stroke(); g.fill(); g.restore(); };
function drawMini() { if (!mm) return; const g = $('minic').getContext('2d'); g.fillStyle = '#f3e8cc'; g.fillRect(0, 0, 296, 296); const w = 150 * mm.k; g.drawImage(mm.c, (P.x - mm.x0) * mm.k - w / 2, (P.z - mm.z0) * mm.k - w / 2, w, w, 0, 0, 296, 296); arrow(g, 148, 148, 17); }
let bigT; function drawBig() { const c = $('bigc'), r = c.getBoundingClientRect(), d = Math.min(2, devicePixelRatio); c.width = r.width * d; c.height = r.height * d; const g = c.getContext('2d'), k = Math.min(c.width / mm.c.naturalWidth, c.height / mm.c.naturalHeight), ox = (c.width - mm.c.naturalWidth * k) / 2, oy = (c.height - mm.c.naturalHeight * k) / 2; g.drawImage(mm.c, ox, oy, mm.c.naturalWidth * k, mm.c.naturalHeight * k); PH.forEach(p => { g.beginPath(); g.arc(ox + (p.c[0] - mm.x0) * mm.k * k, oy + (p.c[1] - mm.z0) * mm.k * k, 7 * d, 0, 7); g.fillStyle = '#efa9b4'; g.fill(); g.lineWidth = 1.8 * d; g.strokeStyle = '#231b14'; g.stroke(); }); arrow(g, ox + (P.x - mm.x0) * mm.k * k, oy + (P.z - mm.z0) * mm.k * k, 13 * d); bigT = { ox, oy, k: k * mm.k, d }; }
$('mini').onclick = () => { if (!mm) return; $('big').hidden = false; $('look').hidden = $('near').hidden = true; drawBig(); }; $('bigx').onclick = () => { $('big').hidden = true; aim = undefined; };
$('bigc').onclick = e => { const r = $('bigc').getBoundingClientRect(), hit = PH.map(p => [Math.hypot(((p.c[0] - mm.x0) * bigT.k + bigT.ox) / bigT.d - e.clientX + r.left, ((p.c[1] - mm.z0) * bigT.k + bigT.oy) / bigT.d - e.clientY + r.top), p.i]).sort((a, b) => a[0] - b[0])[0]; if (hit && hit[0] < 16) return photo(hit[1]); P.x = ((e.clientX - r.left) * bigT.d - bigT.ox) / bigT.k + mm.x0; P.z = ((e.clientY - r.top) * bigT.d - bigT.oy) / bigT.k + mm.z0; if (!P.fly) { dry(); push(); } $('big').hidden = true; aim = undefined; V.focus(); };

/* ---- frame ---- */
function size() { const w = innerWidth, h = innerHeight; cam.clearViewOffset(); R.setSize(w, h, false); cam.aspect = w / h; if (inPhoto) { const ar = inPhoto.ar, pad = $('fade').offsetHeight + 22, iw = Math.min(w, (h - pad) * ar), ih = iw / ar; $('old').style.width = iw + 'px'; $('photo').style.bottom = pad + 'px'; cam.fov = 2 * Math.atan(Math.tan(inPhoto.fov * Math.PI / 360) * h / ih) * 180 / Math.PI; cam.setViewOffset(w, h, 0, pad / 2 - inPhoto.rise * ih, w, h); } else cam.fov = w < h ? 74 : 62; cam.updateProjectionMatrix(); if (!$('big').hidden) drawBig(); } addEventListener('resize', () => T && W && size());
function street() { let best = [], bs = P.fly ? 0 : 1; if (bs) T.blocks.forEach((r, i) => r.forEach((a, k) => { const n = T.names[i][k]; if (n) best.push([W.segd(P.x, P.z, a, r[(k + 1) % r.length]), n]); })); best.sort((a, b) => a[0] - b[0]); const a = best[0], c = a && best.find(q => q[1] !== a[1] && q[0] < 20); $('street').textContent = P.fly ? 'Asbury Park, ' + year : T.deck && T.deck.some(r => W.inside(r[0], P.x, P.z)) ? (P.x > 900 && P.z > -305 && P.z < -245 && P.x > 940 ? 'The fishing pier' : P.x > 700 ? 'The boardwalk' : 'Footbridge') : a && a[0] < 32 ? a[1] : T.sand.some(r => W.inside(r[0], P.x, P.z)) ? 'The beach' : !W.inside(T.cover, P.x, P.z) ? 'Off the surveyed sheets' : ['Wesley Lake', 'Sunset Lake', 'Deal Lake'].find((_, i) => T.waters[i].some((p, k, r) => W.segd(P.x, P.z, p, r[(k + 1) % r.length]) < 45)) || 'Open ground'; $('cross').textContent = P.fly ? INFO[year] : year + (c && a[0] < 32 ? ', near ' + c[1] : ''); }
let ahead = 0, lx = 0, lz = 0, mt = 0, last = 0, tick = 0, sx = 1e9, sz = 0, slow = 0; const step = 8;
function loop(now) {
  requestAnimationFrame(loop); if (!inView) { last = 0; return; } const dt = Math.min(.05, (now - last) / 1000 || .016); if (now - last > 40 && last) slow++; else slow = Math.max(0, slow - 1); last = now; if (slow > 90 && R.getPixelRatio() > .8) { R.setPixelRatio(Math.max(.75, R.getPixelRatio() * .8)); slow = 0; size(); }
  if (going && !inPhoto && $('big').hidden && $('pics').hidden) move(dt); if (!mapOnly) { ahead = W.stream(P.x, P.z, ahead ? Math.hypot(P.x - lx, P.z - lz) > 60 ? 45 : 14 : 4); if (!ahead) { lx = P.x; lz = P.z; } } else if (++mt % 40 === 0) W.mapView(P.x, P.z); cam.position.set(P.x, P.y, P.z); cam.rotation.set(P.pitch, P.yaw, 0, 'YXZ'); dome.position.copy(cam.position); dome.material.uniforms.t.value = now / 1000; scene.fog.near = P.y > 20 ? 260 : 90; scene.fog.far = P.y > 20 ? 1300 : 620;
  W.water.material.normalMap.offset.set(now / 26000 % 1, now / 9000 % 1);
  if (!mapOnly && !window.still) live(dt, now / 1000, P.x, P.z);
  const hi = P.y > 20, r = hi ? 260 : 75, fx = hi ? P.x - Math.sin(P.yaw) * 110 : P.x - Math.sin(P.yaw) * 38, fz = hi ? P.z - Math.cos(P.yaw) * 110 : P.z - Math.cos(P.yaw) * 38; if (sun.shadow.camera.right !== r) { Object.assign(sun.shadow.camera, { left: -r, right: r, top: r, bottom: -r, far: hi ? 700 : 330 }); sun.shadow.camera.updateProjectionMatrix(); sx = 1e9; }
  if (Math.hypot(fx - sx, fz - sz) > step) { sx = Math.round(fx / 4) * 4; sz = Math.round(fz / 4) * 4; sun.target.position.set(sx, 0, sz); sun.position.copy(sun.target.position).addScaledVector(sunDir, hi ? 400 : 170); }
  R.render(scene, cam); if (going && !inPhoto && ++tick % 6 === 0) { caption(); street(); drawMini(); nearby(); }
}
window.dbg = { setYear, get year() { return year; }, get edge() { return edge; }, P, move, keys, live: (...a) => live(...a), scene, cam, R, stand, PLACES, setMap, toggleFly, begin, card, get T() { return T; }, get W() { return W; } };
}
