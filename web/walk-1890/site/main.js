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
let T, W, live, mapOnly = false, going = false, aim = null, sel = null, inPhoto = null, joy = null, imgs = {};
const fmt = n => n % 1 ? (Math.floor(n) || '') + '½' : String(n);
/* the map's abbreviations, spelled out */
const WORDS = [[/\bclo\./g, 'clothing'], [/\bd\. ?g\./g, 'dry goods'], [/\bb\. ?& s(hoes|\.)/g, 'boots and shoes'], [/\bgro\./g, 'groceries'], [/\bmilly\./g, 'millinery'], [/\bconfec\./g, 'confectionery'], [/watch m'k'r\./g, 'watchmaker'], [/\bp\.o\./g, 'post office'], [/y\.m\.c\.a\./g, 'Y.M.C.A.'], [/u\.s\. exp\. co\./g, 'U.S. Express Co.'], [/\brm\./g, 'room'], [/\bfac\./g, 'factory'], [/\bvac\./g, 'vacant'], [/\bcarr\./g, 'carriage'], [/reposit'y/g, 'repository'], [/carp(ent|')?t?'r\.?/g, 'carpenter'], [/\bin bas\./g, 'in basement'], [/\bbas\. /g, 'basement '], [/\babv\./g, 'above'], [/\bmach\./g, 'machine'], [/u\.p\. b'l'r/g, 'upright boiler'], [/eng\./g, 'engine'], [/\bco\./g, 'co.']];
const plain = u => WORDS.reduce((s, [a, b]) => s.replace(a, b), u).replace(/;/g, ',');
const cap = s => s[0].toUpperCase() + s.slice(1);
const title = b => b.n ? b.n.replace(/Bl'k/, 'Block') : b.u ? cap(plain(b.u)) : 'Building with no label';

(async () => {
  T = await (await fetch('town.json')).json(); W = await Town.build(T, scene, small, p => { $('go').style.setProperty('--p', p * 100 + '%'); }); live = Life.build(T, W, small);
  for (const s of T.sheets) { const i = new Image(); i.src = `sheet${s.l}.webp`; i.onload = mini; imgs[s.l] = i; }
  labels(); stand(PLACES[0]); size(); $('go').disabled = false; $('go').textContent = 'Start walking'; requestAnimationFrame(loop); window.ready = true;
})().catch(e => { console.error(e); fail('The town did not load. Reload the page to try again.'); });

/* ---- where to stand: x, z in metres from the middle of town ---- */
const mid = (a, b, t = .5) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
const face = (p, q) => ({ x: p[0], z: p[1], yaw: Math.atan2(-(q[0] - p[0]), -(q[1] - p[1])) });
const front = (id, d, side = 0) => () => { const b = T.buildings.find(b => b.id === id); let k = 0, m = -1; b.e.forEach((e, i) => { const L = Math.hypot(b.r[i][0] - b.r[(i + 1) % b.r.length][0], b.r[i][1] - b.r[(i + 1) % b.r.length][1]); if (e >= 0 && L > m) { m = L; k = i; } }); const F = W.frame(b.r[k], b.r[(k + 1) % b.r.length]), p = F.at(F.L / 2 + side, 0, d), q = F.at(F.L / 2, 0, 0); return face([p[0], p[2]], [q[0], q[2]]); };
const down = (a, e, back, side) => { const l = Math.hypot(e[0] - a[0], e[1] - a[1]), x = (e[0] - a[0]) / l, z = (e[1] - a[1]) / l, p = [a[0] - x * back - z * side, a[1] - z * back + x * side]; return face(p, [p[0] + x, p[1] + z]); };
const PLACES = [
  { n: 'Cookman Avenue at Main', f: () => down(T.blocks[1][4], T.blocks[1][3], 12, 11) },
  { n: 'Cookman at Bond', f: () => face(mid(T.blocks[5][3], T.blocks[6][0], .42), mid(T.blocks[5][2], T.blocks[6][1], .35)) },
  { n: 'Byram Building', f: () => { const c = T.blocks[4][2]; return face([c[0] + 19, c[1] + 23], [c[0] - 6, c[1] - 6]); } }, { n: 'Mattison Avenue', f: () => down(T.blocks[0][3], T.blocks[0][2], 8, 11) },
  { n: 'Public school', f: () => { const c = mid(T.blocks[14][3], T.blocks[14][0], .8); return face([c[0] - 12, c[1] - 3], mid(T.blocks[14][3], T.blocks[14][1], .26)); } }, { n: 'Grand Opera House', f: () => { const c = T.blocks[18][5]; return face([c[0] - 14, c[1] + 17], [c[0] + 20, c[1] - 6]); } }, { n: 'Grand Avenue Hotel', f: () => { const c = T.blocks[17][2]; return face([c[0] + 14, c[1] + 21], [c[0] - 14, c[1] - 14]); } }, { n: 'First Baptist Church', f: front('35-0019', 26, 10) },
  { n: 'Wesley Lake', f: () => { const c = T.blocks[6][2]; return face([c[0] + 6, c[1] + 25], [c[0] + 90, c[1] + 6]); } }];
function stand(p) { const v = p.f(); if (P.fly) toggleFly(); Object.assign(P, v, { pitch: .03 }); vel.x = vel.z = 0; push(); }
$('places').append(...PLACES.map(p => { const b = document.createElement('button'); b.textContent = p.n; b.onclick = () => { stand(p); $('big').hidden = true; $('view').focus(); }; return b; }));

/* ---- moving about ---- */
const RAD = .38;
function ground(x, z) { if (T.walk.some(r => W.inside(r[0], x, z) && !r.slice(1).some(h => W.inside(h, x, z)))) { const b = W.find(x, z, null, true); return b && b.p && !W.inside(b.r, x, z) ? .13 + (b.kind === 'shop' ? 0 : b.base) : .12; } return 0; }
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
  vel.x += (tx - vel.x) * k; vel.z += (tz - vel.z) * k; const ox = P.x, oz = P.z; P.x += vel.x * dt; P.z += vel.z * dt; const e = P.fly ? 60 : 25, q = T.cover.reduce((m, p) => [Math.min(m[0], p[0]), Math.min(m[1], p[1]), Math.max(m[2], p[0]), Math.max(m[3], p[1])], [1e9, 1e9, -1e9, -1e9]); P.x = Math.max(q[0] - e, Math.min(q[2] + e, P.x)); P.z = Math.max(q[1] - e, Math.min(q[3] + e, P.z));
  if (!P.fly) { push(); if (W.inside(T.lake, P.x, P.z)) { P.x = ox; P.z = oz; } }
  const y = P.fly ? 105 : ground(P.x, P.z) + 1.68 + (l && !P.fly ? Math.sin(performance.now() / 95) * .018 : 0); P.y += (y - P.y) * (1 - Math.exp(-dt * (P.fly || P.y > 4 ? 3.5 : 12)));
}
function toggleFly() { P.fly = !P.fly; P.pitch = P.fly ? -.75 : .03; $('up').textContent = P.fly ? 'Back to the street' : 'From above'; $('dot').hidden = P.fly; if (P.fly) { P.x += Math.sin(P.yaw) * 60; P.z += Math.cos(P.yaw) * 60; } }
function setMap(m) { mapOnly = m; W.town.visible = !m; W.maps.visible = true; W.maps.visible = m; dome.material.uniforms.m.value = m ? 1 : 0; R.shadowMap.needsUpdate = true; $('asTown').setAttribute('aria-pressed', !m); $('asMap').setAttribute('aria-pressed', m); document.body.classList.toggle('pale', m); }

/* ---- what am I looking at ---- */
function hit(dx, dy, dz) { for (let t = .5; t < (P.fly ? 330 : 70); t += .4) { const x = cam.position.x + dx * t, y = cam.position.y + dy * t, z = cam.position.z + dz * t; if (y < 0) return null; const b = W.find(x, z, null, true); if (b && y < b.top + .5) return b; } return null; }
const ray = new THREE.Vector3(), at = (x, y) => { ray.set(x / innerWidth * 2 - 1, 1 - y / innerHeight * 2, .5).unproject(cam).sub(cam.position).normalize(); return hit(ray.x, ray.y, ray.z); };
function caption() { const b = P.fly ? null : at(innerWidth / 2, innerHeight / 2); if (b === aim) return; aim = b; $('look').hidden = !b || !$('card').hidden || !!inPhoto; if (b) { $('lname').textContent = title(b); $('ldesc').textContent = [b.a && 'No. ' + b.a.replace(/; /g, ', '), b.m === 'brick' ? 'brick' : 'wood frame', touch ? 'tap for more' : 'click for more'].filter(Boolean).join(' · '); } }
const el = (t, s, c) => { const e = document.createElement(t); if (s) e.textContent = s; if (c) e.className = c; return e; };
function card(b) {
  sel = b; const f = $('facts'); f.replaceChildren(el('h2', title(b))); const dl = el('dl'), row = (k, v, c) => { const d = el('dd', v); if (c === 2) d.append(el('small', 'corrected against the sheet')); else if (c != null && c < .8) d.append(el('small', `hard to read: the reader was ${Math.round(c * 100)}% sure`)); dl.append(el('dt', k), d); };
  f.append(el('h3', 'What the 1890 map says')); row('Label', b.u ? (plain(b.u) === b.u.replace(/;/g, ',') ? plain(b.u) : `${plain(b.u)} (printed “${b.u}”)`) : 'none read', b.u && b.uc); if (b.n) row('Name', b.n, b.nc); row('Number', b.a ? b.a.replace(/; /g, ', ') : 'none read', b.a && b.ac); row('Height', b.guess ? 'not read' : fmt(b.st) + (b.st === 1 ? ' story' : ' stories'), b.guess ? null : b.sc); row('Walls', { brick: 'brick', frame: 'wood frame', frame_special: 'wood frame, special hazard' }[b.m]); if (b.p) row('Porch', 'drawn as a dashed line'); if (W.FRENCH.has(b.id)) row('Roof', 'French roof, printed on the sheet'); row('Sheet', b.id.slice(0, 2)); f.append(dl);
  if (W.PHOTO[b.id]) f.append(el('h3', 'From an old photograph', 'photo'), el('p', cap(W.PHOTO[b.id]) + '.'));
  f.append(el('h3', 'Made up here', 'up'), el('p', (b.guess ? `The height: no story count was read, so ${b.st === 1 ? 'one story is' : 'two stories are'} a guess. ` : '') + (W.FRENCH.has(b.id) ? 'The roof’s exact shape, ' : W.PHOTO[b.id] ? 'Remaining details, ' : 'The roof shape, ') + 'windows, doors, colors, trim' + (b.signs.length ? ', and the paint and lettering on the signs. The words are the map’s.' : '.')));
  const s = T.sheets.find(s => s.l === b.id.slice(0, 2)), im = imgs[s.l], g = $('crop').getContext('2d'); g.fillStyle = '#efe6cc'; g.fillRect(0, 0, 700, 300);
  if (im.complete) { const k = im.width / s.w, cx = ((b.bb[0] + b.bb[2]) / 2 - s.x0) * k, cy = ((b.bb[1] + b.bb[3]) / 2 - s.z0) * k, w = Math.max(b.bb[2] - b.bb[0], (b.bb[3] - b.bb[1]) * 7 / 3, 30) * 1.35 * k, h = w * 3 / 7, z = 700 / w; g.drawImage(im, cx - w / 2, cy - h / 2, w, h, 0, 0, 700, 300); g.beginPath(); (b.f || b.r).forEach(([x, y]) => g.lineTo(((x - s.x0) * k - cx + w / 2) * z, ((y - s.z0) * k - cy + h / 2) * z)); g.closePath(); g.lineWidth = 5; g.strokeStyle = '#c3262e'; g.stroke(); }
  $('card').hidden = false; $('card').scrollTop = 0; $('look').hidden = true; relock = !!document.pointerLockElement; if (relock) document.exitPointerLock();
}
let relock = false; const shut = () => { $('card').hidden = true; aim = undefined; $('view').focus(); if (relock) lock(); relock = false; }; $('cardx').onclick = shut; $('look').onclick = () => aim && card(aim);

/* ---- input ---- */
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
  if (e.code === 'KeyM') setMap(!mapOnly); if (e.code === 'KeyF') toggleFly(); if (e.code === 'KeyE' && aim) card(aim); if (e.code === 'KeyL') lock();
  if (e.code === 'Escape') { if (inPhoto) photo(null); $('big').hidden = true; shut(); }
});
addEventListener('keyup', e => { keys[e.code] = 0; }); addEventListener('blur', () => { for (const k in keys) keys[k] = 0; joy = null; $('stick').hidden = true; });
const begin = () => { going = true; $('start').hidden = true; for (const i of ['where', 'tools', 'mini', 'dot']) $(i).hidden = false; $('dot').hidden = P.fly; V.focus(); aim = undefined; };
$('go').onclick = () => { begin(); lock(); }; $('asTown').onclick = () => setMap(false); $('asMap').onclick = () => setMap(true); $('up').onclick = toggleFly;
$('help').onclick = () => { $('start').hidden = !$('start').hidden; $('mini').hidden = !$('start').hidden; $('look').hidden = true; $('go').textContent = 'Keep walking'; };

/* ---- the photographs ---- */
const PH = [{ s: 'cookman-1892.webp', n: 'Cookman Avenue from Main, 1892', f: () => down(T.blocks[1][4], T.blocks[1][3], 23, 10.6), o: [0, 0, 0, 0, 1.75], fov: 47, rise: .285 }, { s: 'mattison-1892.webp', n: 'Mattison Avenue from Main, 1892', f: () => down(T.blocks[0][3], T.blocks[0][2], 25, 9.9), o: [0, 0, 0, 0, 1.75], fov: 47, rise: .19 }];
let back = null; window.PH = PH;
function photo(i) {
  if (i == null) { inPhoto = null; $('photo').hidden = $('fade').hidden = true; Object.assign(P, back); for (const k of ['tools', 'mini', 'where']) $(k).hidden = false; $('dot').hidden = P.fly; size(); return; }
  if (!inPhoto) back = { ...P }; $('card').hidden = $('look').hidden = true; for (const k of ['tools', 'mini', 'where', 'dot']) $(k).hidden = true; if (P.fly) toggleFly(); setMap(false);
  inPhoto = PH[i]; inPhoto.i = i; const v = inPhoto.f(), [r, f, yaw, pitch, y] = inPhoto.o, c = Math.cos(v.yaw), s = Math.sin(v.yaw); Object.assign(P, { x: v.x + c * r - s * f, z: v.z - s * r - c * f, yaw: v.yaw + yaw, pitch, y }); $('old').src = inPhoto.s; $('ptitle').textContent = inPhoto.n; $('photo').hidden = $('fade').hidden = false; $('mix').oninput(); size();
}
window.photo = photo;
$('photos').onclick = () => photo(0); $('other').onclick = () => photo(1 - inPhoto.i); $('fadex').onclick = () => { photo(null); V.focus(); }; $('mix').oninput = () => { $('old').style.opacity = $('mix').value / 100; };

/* ---- maps ---- */
let mm = null; function mini() {                    // both sheets on one small canvas, north up
  const [a, b] = T.sheets, x0 = Math.min(a.x0, b.x0), z0 = Math.min(a.z0, b.z0), x1 = Math.max(a.x0 + a.w, b.x0 + b.w), z1 = Math.max(a.z0 + a.h, b.z0 + b.h), k = 2.6, c = mm && mm.c || document.createElement('canvas'); c.width = (x1 - x0) * k; c.height = (z1 - z0) * k; const g = c.getContext('2d'); for (const s of T.sheets) if (imgs[s.l] && imgs[s.l].complete) g.drawImage(imgs[s.l], (s.x0 - x0) * k, (s.z0 - z0) * k, s.w * k, s.h * k); mm = { c, k, x0, z0 };
}
const arrow = (g, x, y, r) => { g.save(); g.translate(x, y); g.rotate(-P.yaw); g.beginPath(); g.moveTo(0, -r); g.lineTo(r * .72, r * .8); g.lineTo(0, r * .42); g.lineTo(-r * .72, r * .8); g.closePath(); g.fillStyle = '#c3262e'; g.strokeStyle = '#fff'; g.lineWidth = r * .22; g.stroke(); g.fill(); g.restore(); };
function drawMini() { if (!mm) return; const g = $('minic').getContext('2d'); g.fillStyle = '#e9dfc6'; g.fillRect(0, 0, 296, 296); const w = 150 * mm.k; g.drawImage(mm.c, (P.x - mm.x0) * mm.k - w / 2, (P.z - mm.z0) * mm.k - w / 2, w, w, 0, 0, 296, 296); arrow(g, 148, 148, 17); }
let bigT; function drawBig() { const c = $('bigc'), r = c.getBoundingClientRect(), d = Math.min(2, devicePixelRatio); c.width = r.width * d; c.height = r.height * d; const g = c.getContext('2d'), k = Math.min(c.width / mm.c.width, c.height / mm.c.height), ox = (c.width - mm.c.width * k) / 2, oy = (c.height - mm.c.height * k) / 2; g.drawImage(mm.c, ox, oy, mm.c.width * k, mm.c.height * k); arrow(g, ox + (P.x - mm.x0) * mm.k * k, oy + (P.z - mm.z0) * mm.k * k, 13 * d); bigT = { ox, oy, k: k * mm.k, d }; }
$('mini').onclick = () => { if (!mm) return; $('big').hidden = false; $('look').hidden = true; drawBig(); }; $('bigx').onclick = () => { $('big').hidden = true; aim = undefined; };
$('bigc').onclick = e => { const r = $('bigc').getBoundingClientRect(); P.x = ((e.clientX - r.left) * bigT.d - bigT.ox) / bigT.k + mm.x0; P.z = ((e.clientY - r.top) * bigT.d - bigT.oy) / bigT.k + mm.z0; if (!P.fly) { push(); if (W.inside(T.lake, P.x, P.z)) P.z -= 40; } $('big').hidden = true; aim = undefined; V.focus(); };

/* ---- the edge of the survey, lettered like the sheets ---- */
function labels() {
  const txt = (s, x, z, rot) => { const [c, g] = Art.cv(1024, 160); g.fillStyle = '#3a2c20'; g.font = '800 110px Archivo, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(s, 512, 84); const m = new THREE.Mesh(new THREE.PlaneGeometry(62, 9.7), new THREE.MeshBasicMaterial({ map: Art.tex(c, false), toneMapped: false, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 })); m.rotation.set(-Math.PI / 2, 0, rot); m.position.set(x, -.55, z); scene.add(m); };
  const mainA = T.blocks[2][3], mainB = T.blocks[9][0], th = Math.atan2(-(mainB[1] - mainA[1]), mainB[0] - mainA[0]), nx = Math.sin(th), nz = Math.cos(th);
  [['SEE SHEET No. 51', .2], ['SEE SHEET No. 50', .7]].forEach(([s, t]) => { const p = mid(mainA, mainB, t); txt(s, p[0] - nx * 48, p[1] - nz * 48, th); });
  { const a = T.blocks[9][0], b = T.blocks[16][1], q = mid(a, b), h = Math.atan2(-(b[1] - a[1]), b[0] - a[0]); txt('SEE SHEET No. 37', q[0] - Math.sin(h) * 62, q[1] - Math.cos(h) * 62, h); } { const a = T.blocks[16][1], b = T.blocks[18][1], q = mid(a, b), h = Math.atan2(-(b[1] - a[1]), b[0] - a[0]); txt('SEE SHEET No. 39', q[0] - Math.sin(h) * 48, q[1] - Math.cos(h) * 48, h); }
}
/* ---- frame ---- */
function size() { const w = innerWidth, h = innerHeight; cam.clearViewOffset(); R.setSize(w, h, false); cam.aspect = w / h; if (inPhoto) { const ar = 889 / 545, iw = Math.min(w, h * ar), ih = iw / ar; $('old').style.width = iw + 'px'; cam.fov = 2 * Math.atan(Math.tan(inPhoto.fov * Math.PI / 360) * h / ih) * 180 / Math.PI; cam.setViewOffset(w, h, 0, -inPhoto.rise * ih, w, h); } else cam.fov = w < h ? 74 : 62; cam.updateProjectionMatrix(); if (!$('big').hidden) drawBig(); } addEventListener('resize', () => T && W && size());
function street() { let best = [], bs = P.fly ? 0 : 1; if (bs) T.blocks.forEach((r, i) => r.forEach((a, k) => { const n = T.names[i][k]; if (n) best.push([W.segd(P.x, P.z, a, r[(k + 1) % r.length]), n]); })); best.sort((a, b) => a[0] - b[0]); const a = best[0], c = a && best.find(q => q[1] !== a[1] && q[0] < 20); $('street').textContent = P.fly ? 'Asbury Park, 1890' : a && a[0] < 32 ? a[1] : 'Off the surveyed sheets'; $('cross').textContent = c && a[0] < 32 ? 'near ' + c[1] : P.fly ? 'Sheets 35 and 36' : ''; }
let last = 0, tick = 0, sx = 1e9, sz = 0, slow = 0; const step = 8;
function loop(now) {
  requestAnimationFrame(loop); const dt = Math.min(.05, (now - last) / 1000 || .016); if (now - last > 40 && last) slow++; else slow = Math.max(0, slow - 1); last = now; if (slow > 90 && R.getPixelRatio() > .8) { R.setPixelRatio(Math.max(.75, R.getPixelRatio() * .8)); slow = 0; size(); }
  if (going && !inPhoto && $('big').hidden) move(dt); cam.position.set(P.x, P.y, P.z); cam.rotation.set(P.pitch, P.yaw, 0, 'YXZ'); dome.position.copy(cam.position); dome.material.uniforms.t.value = now / 1000; scene.fog.near = P.y > 20 ? 260 : 90; scene.fog.far = P.y > 20 ? 1300 : 620;
  W.water.material.normalMap.offset.set(now / 26000 % 1, now / 9000 % 1);
  if (!mapOnly && !window.still) live(dt, now / 1000, P.x, P.z);
  const hi = P.y > 20, r = hi ? 260 : 75, fx = hi ? 60 : P.x - Math.sin(P.yaw) * 38, fz = hi ? -90 : P.z - Math.cos(P.yaw) * 38; if (sun.shadow.camera.right !== r) { Object.assign(sun.shadow.camera, { left: -r, right: r, top: r, bottom: -r, far: hi ? 700 : 330 }); sun.shadow.camera.updateProjectionMatrix(); sx = 1e9; }
  if (Math.hypot(fx - sx, fz - sz) > step) { sx = Math.round(fx / 4) * 4; sz = Math.round(fz / 4) * 4; sun.target.position.set(sx, 0, sz); sun.position.copy(sun.target.position).addScaledVector(sunDir, hi ? 400 : 170); }
  R.render(scene, cam); if (going && !inPhoto && ++tick % 6 === 0) { caption(); street(); drawMini(); }
}
window.dbg = { P, move, keys, live: (...a) => live(...a), scene, cam, R, stand, PLACES, setMap, toggleFly, begin, card, get T() { return T; }, get W() { return W; } };
}
