// node tune.js jobs.json : each job {n,c,yaw,fov,rise,ar} -> /tmp/w/ph/t_<n>.png
const {chromium}=require('/opt/node22/lib/node_modules/playwright');const http=require('http'),fs=require('fs');
(async()=>{const srv=http.createServer((q,r)=>{const f='/tmp/w/site'+decodeURI(q.url.split('?')[0]).replace(/\/$/,'/index.html');if(!fs.existsSync(f)){r.writeHead(404);return r.end()}r.writeHead(200,{'content-type':f.endsWith('html')?'text/html':f.endsWith('js')?'text/javascript':f.endsWith('json')?'application/json':'image/webp'});r.end(fs.readFileSync(f))}).listen(0);
const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const J=JSON.parse(fs.readFileSync(process.argv[2]));const p=await b.newPage({viewport:{width:1000,height:600}});p.on('pageerror',e=>console.log('ERR',e.message));
await p.route('**/three.min.js',r=>r.fulfill({path:'/tmp/w/three.min.js',contentType:'text/javascript'}));
await p.goto(`http://localhost:${srv.address().port}/`,{waitUntil:'domcontentloaded'});await p.waitForFunction('window.ready',null,{timeout:90000});
await p.evaluate('dbg.begin();window.still=1;photo(0)');
for(const j of J){await p.setViewportSize({width:1000,height:Math.round(1000/j.ar)});
await p.evaluate(j=>{const q=PH[0];Object.assign(q,j);photo(0);for(let i=0;i<60;i++)if(!dbg.W.stream(dbg.P.x,dbg.P.z,80))break;document.getElementById('photo').hidden=document.getElementById('fade').hidden=true},j);await p.waitForTimeout(700);await p.screenshot({path:`/tmp/w/ph/t_${j.n}.png`,timeout:60000})}
await b.close();srv.close()})().catch(e=>{console.error(e.message);process.exit(1)});
