const Sim=require('../sim.js');Sim.load(JSON.parse(require('fs').readFileSync(__dirname+'/../buildings.json')));const B=Sim.B();
const D=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
// idle: does nothing. slow: one order every 5 s, nearest fire. ok: every 3 s, sensible. 
function play(l,seed,bot){const S=Sim.start(l,seed);let next=bot==='slow'?8:3;while(!S.over&&S.t<900){Sim.step(S,.1);S.ev=[];if(bot==='idle'||S.t<next)continue;next=S.t+(bot==='slow'?6:2.5);
 const F=S.b.map((s,i)=>i).filter(i=>S.b[i].s===1);if(!F.length)continue;
 const risk=i=>{const s=S.b[i];return B[i].nb.reduce((a,[j,g])=>a+(S.b[j].s===0?(1-g/50)**2*[1,.25,1.6][B[j].m]*Math.sqrt(B[j].ar)/20:0),0)};
 for(const k of['engine','bathers','ladder']){const u=S.crew[k];if(u.to>=0&&S.b[u.to].s===1)continue;
  const taken=Object.values(S.crew).filter(o=>o!==u).map(o=>o.to);let best=-1,bs=-1e9;for(const i of F){const s=S.b[i];let v=-D(u.p,B[i].c)/(bot==='slow'?50:90)+(bot==='slow'?0:risk(i)*.4-s.d*3);if(k==='bathers')v-=s.f*6;if(k==='ladder')v+=s.tr?8:0;if(taken.includes(i)&&k!=='engine')v-=3;if(v>bs){bs=v;best=i}}Sim.order(S,k,best)}
 if(bot==='ok'){const hot=F.map(i=>[F.filter(j=>D(B[i].c,B[j].c)<75).length,i]).sort((a,b)=>b[0]-a[0])[0];
  if(hot[0]>=3&&!S.used.cream)Sim.favour(S,'cream',hot[1]);else if(F.length>=3&&!S.used.sheets)Sim.favour(S,'sheets',hot[1]);else if(F.length>=3&&!S.used.bell)Sim.favour(S,'bell');else if(F.length>=5&&!S.used.tenor)Sim.favour(S,'tenor')}}
 return{...Sim.report(S),over:S.over,t:S.t,saved:S.saved,horses:S.horses}}
module.exports=play;
if(require.main===module)for(const L of Sim.LEVELS)for(const bot of['idle','slow','ok']){const R=[];for(let s=1;s<=30;s++)R.push(play(L.id,s*977,bot));const q=k=>R.map(r=>r[k]).sort((a,b)=>a-b),m=k=>[3,15,26].map(i=>Math.round(q(k)[i])).join('/');
 console.log(L.id.padEnd(7),bot.padEnd(5),'won',R.filter(r=>r.over==='won').length,'lost',m('lost'),'t',m('t'),'saved',m('saved'),'horses',m('horses'),'stars',m('stars'))}
