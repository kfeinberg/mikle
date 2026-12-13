const fs=require('fs'); const assert=require('assert'); const path=require('path');
const html=fs.readFileSync(path.join(__dirname,'..','index.html'),'utf8');
const pick=id=>{const m=html.match(new RegExp('<script id="'+id+'"[^>]*>([\\s\\S]*?)</script>')); if(!m) throw new Error('missing script '+id); return m[1];};
global.window=globalThis;
eval(pick('game-core'));
const SF=globalThis.SF;
const DATA=JSON.parse(pick('game-data').replace(/<\\\//g,'</'));
const g=new SF.Game(DATA);
let pass=0; const ok=(c,m)=>{assert(c,m);pass++;};
// polyline round trip: first point of first line close to a GTFS shape point region (NYC bbox)
g.lines.forEach(l=>{for(let k=0;k<l.xy.length;k+=2){const ll=SF.unproject(l.xy[k],l.xy[k+1]); ok(ll[0]>40.4&&ll[0]<41&&ll[1]>-74.3&&ll[1]<-73.6,'line point in NYC '+l.route);}});
// projection round trip
const p=SF.project(40.75,-73.98), u=SF.unproject(p[0],p[1]); ok(Math.abs(u[0]-40.75)<1e-9&&Math.abs(u[1]+73.98)<1e-9,'proj roundtrip');
// haversine: Times Sq (40.75529,-73.98749) to Grand Central (40.751776,-73.976848) ~0.6 mi
const d=SF.haversineMiles(40.75529,-73.98749,40.751776,-73.976848); ok(d>0.55&&d<0.65,'haversine '+d);
// scoring
ok(SF.scoreFor(0)===1000&&SF.scoreFor(0.05)===1000,'perfect'); ok(SF.scoreFor(1)>500&&SF.scoreFor(1)<560,'1mi ~half '+SF.scoreFor(1));
ok(g.config.label==='L train'&&g.maxPts===100&&g.maxTotal===500&&g.score(0.02)===100&&g.score(0.27)>=48&&g.score(0.27)<=52,'L scoring 100 max, half at ~0.27mi '+g.score(0.27));
ok(SF.emojiFor(100,100)==='🟩'&&SF.emojiFor(55,100)==='🟨'&&SF.emojiFor(25,100)==='🟧'&&SF.emojiFor(5,100)==='🟥','emoji by fraction');
let prev=1001; for(let m=0;m<20;m+=0.1){const s=SF.scoreFor(m); ok(s<=prev&&s>=0,'monotone'); prev=s;}
ok(SF.fmtDistance(0.42,false)==='0.42 mi'&&SF.fmtDistance(0.05,false)==='260 ft'&&SF.fmtDistance(12.3,false)==='12.3 mi','fmt mi');
ok(SF.fmtDistance(1,true)==='1.61 km','fmt km'); ok(SF.fmtInt(5000)==='5,000','fmtInt');
// dates
ok(SF.dayIndex('2026-12-12')===0&&SF.dayIndex('2027-01-01')===20,'dayIndex'); ok(SF.dateFromIndex(20)==='2027-01-01','dateFromIndex');
ok(SF.nyDate(new Date('2026-12-13T04:59:00Z'))==='2026-12-12'&&SF.nyDate(new Date('2026-12-13T05:00:00Z'))==='2026-12-13','nyDate midnight ET');
ok(SF.nyDate(new Date('2027-07-04T03:59:00Z'))==='2027-07-03'&&SF.nyDate(new Date('2027-07-04T04:00:00Z'))==='2027-07-04','nyDate DST');
const ms=SF.msUntilNyMidnight(new Date('2026-12-13T04:00:00Z')); ok(Math.abs(ms-3600000)<1500,'countdown '+ms);
// daily picks: deterministic, 5 distinct, from pool, no repeats within a cycle window
const pool=new Set(g.pool); ok(g.pool.length===7,'pool size '+g.pool.length);
const LNAMES=['8 Av','6 Av','14 St-Union Sq','3 Av','1 Av','Bedford Av','Lorimer St']; ok(JSON.stringify(g.complexes.map(c=>c.name))===JSON.stringify(LNAMES),'L targets');
g.complexes.forEach(c=>{ok(c.st.length===1&&g.stations[c.st[0]].id.startsWith('L'),'L platform only '+c.name); ok(c.routes.join()==='L','L bullet');});
const counts={}; for(let i=0;i<365;i++){g.dailyPicks(SF.dateFromIndex(i)).forEach(ci=>counts[ci]=(counts[ci]||0)+1);} ok(Object.keys(counts).length===7,'all 7 used'); console.log('year usage per stop', LNAMES.map((n,i)=>n+':'+counts[i]).join(', '));
const a=g.dailyPicks('2026-12-12'), b=g.dailyPicks('2026-12-12'); ok(JSON.stringify(a)===JSON.stringify(b)&&a.length===5,'deterministic');
const seen=new Map(); let minGap=Infinity;
for(let i=0;i<730;i++){const dt=SF.dateFromIndex(i); const pk=g.dailyPicks(dt); ok(new Set(pk).size===5,'distinct '+dt); pk.forEach(ci=>{ok(pool.has(ci),'in pool'); if(seen.has(ci)) minGap=Math.min(minGap,i-seen.get(ci)); seen.set(ci,i);});}

// distance to complex uses nearest platform
const lo=g.complexes.findIndex(c=>c.name==='Lorimer St'); const dd=g.distanceTo(lo,40.714063,-73.950275); ok(dd.miles<0.001,'Lorimer exact '+dd.miles); const dg=g.distanceTo(lo,40.712,-73.9514); ok(dg.miles>0.1,'G platform not credited as L '+dg.miles);
// practice picks
// picking: transfer complexes count as one station
const usq=g.complexes.findIndex(c=>c.name==='14 St-Union Sq'); const sid=id=>g.stations.findIndex(s=>s.id===id);
const cx635=g.stationComplex[sid('635')], cxR20=g.stationComplex[sid('R20')], cxL03=g.stationComplex[sid('L03')];
ok(cx635===cxL03&&cxR20===cxL03,'Union Sq platforms share a complex');
let j=g.judge(usq,cx635); ok(j.exact&&j.pts===100,'4/5/6 platform counts for Union Sq');
const av3=g.complexes.findIndex(c=>c.name==='3 Av'); j=g.judge(av3,g.stationComplex[sid('L06')]); ok(!j.exact&&j.pts<100&&j.pts>40&&j.miles>0.2&&j.miles<0.3,'1 Av for 3 Av: '+JSON.stringify(j));
j=g.judge(av3,g.stationComplex[sid('L05')]); ok(j.exact&&j.pts===100,'exact 3 Av');
for(let a=0;a<g.complexes.length;a++)for(let b=0;b<g.complexes.length;b++){const r=g.judge(a,g.complexes[b].cx); ok(a===b?r.pts===100:r.pts<100&&r.pts>=0,'judge range');}
const lor=g.complexes.findIndex(c=>c.name==='Lorimer St'); j=g.judge(lor,g.stationComplex[sid('G29')]); ok(j.exact,'Metropolitan Av (G) counts for Lorimer St');
const usqEdges=g.connectors.filter(e=>g.stationComplex[e[0]]===cxL03); ok(usqEdges.length===2,'Union Sq marker joins 3 platforms');
ok(g.complexes.every(c=>c.cx===g.stationComplex[c.st[0]]),'targets map to complexes');
const pp=g.practicePicks(12345); ok(pp.length===5&&new Set(pp).size===5,'practice');
// complexes all have >=1 route and stations
g.complexes.forEach(c=>{ok(c.st.length>=1,'st'); ok(c.routes.length>=1,'routes '+c.name);});
console.log('PASS',pass,'| min repeat gap',minGap,'| today picks', g.dailyPicks(SF.nyDate()).map(ci=>g.complexes[ci].name+' ['+g.complexes[ci].routes.join(' ')+']').join(' | '));
