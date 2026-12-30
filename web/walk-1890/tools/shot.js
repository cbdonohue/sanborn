// Needs: npm install playwright three@0.160.0
// usage: node shot.js jobs.json, a list of {n: picture name, js: code to run first, w, h, touch, wait}. Pictures go to the temp folder
const {chromium}=require('playwright');const http=require('http'),fs=require('fs'),path=require('path'),os=require('os');
const LIB=path.dirname(path.dirname(require.resolve('three')));
(async()=>{const srv=http.createServer((q,r)=>{const f=path.join(__dirname,'../site')+decodeURI(q.url.split('?')[0]).replace(/\/$/,'/index.html');if(!fs.existsSync(f)){r.writeHead(404);return r.end()}r.writeHead(200,{'content-type':f.endsWith('html')?'text/html':f.endsWith('js')?'text/javascript':f.endsWith('json')?'application/json':'image/webp'});r.end(fs.readFileSync(f))}).listen(0);
const port=srv.address().port,b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const jobs=JSON.parse(fs.readFileSync(process.argv[2]));
const p=await b.newPage({viewport:{width:jobs[0].w||1280,height:jobs[0].h||760},hasTouch:!!jobs[0].touch,isMobile:!!jobs[0].touch,ignoreHTTPSErrors:true});
p.on('console',m=>['error','warning'].includes(m.type())&&!/GPU stall|GL Driver/.test(m.text())&&console.log(m.type(),m.text().slice(0,300)));p.on('pageerror',e=>console.log('ERR',e.message,e.stack.slice(0,400)));
await p.route('**/three.min.js',r=>r.fulfill({path:LIB+'/build/three.min.js',contentType:'text/javascript'}));
let t=Date.now();await p.goto(`http://localhost:${port}/`,{waitUntil:'domcontentloaded'});await p.waitForFunction('window.ready',null,{timeout:90000});console.log('ready',Date.now()-t);
for(const j of jobs){if(j.js){const r=await p.evaluate(j.js);if(r!==undefined)console.log(j.n,JSON.stringify(r))}await p.waitForTimeout(j.wait||1500);if(j.n)await p.screenshot({path:path.join(os.tmpdir(),j.n+'.png'),timeout:60000})}
console.log(JSON.stringify(await p.evaluate('dbg.R.info.render')));await b.close();srv.close()})().catch(e=>{console.error(e);process.exit(1)});
