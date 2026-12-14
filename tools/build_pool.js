// Build the daily/endless pool and pick new campaign levels from generator output.
const fs=require('fs');
const files=process.argv.slice(2);let all=[];
for(const f of files){try{all=all.concat(JSON.parse(fs.readFileSync(f)))}catch(e){}}
const seen=new Set();all=all.filter(l=>{const k=l.map.join('|')+l.patrol+(l.alt||'')+(l.patrol2||'');if(seen.has(k))return false;seen.add(k);return true});
// difficulty: solution length weighted by how big the search was
for(const l of all)l.score=l.s*Math.log10(10+l.sS)+l.c*.5*Math.log10(10+l.cS);
const MECHS=['ice','oneway','blue','plate','bot2'],camp={};
for(const m of MECHS){const c=all.filter(l=>l.mech===m&&l.c>=10).sort((a,b)=>a.score-b.score);
  if(c.length<4){camp[m]=c;continue}
  camp[m]=[.12,.4,.68,.95].map(q=>c[Math.min(c.length-1,Math.floor(q*(c.length-1)))]).filter((v,i,a)=>a.indexOf(v)===i)}
const used=new Set(Object.values(camp).flat());
const pool=all.filter(l=>!used.has(l)).sort((a,b)=>a.score-b.score);
pool.forEach((l,i)=>{let t=1+Math.floor(10*i/pool.length);if(l.mech==='bot2')t=Math.max(t,6);else if(l.mech!=='none')t=Math.max(t,3);l.t=Math.min(10,t)});
const slim=l=>{const o={map:l.map,patrol:l.patrol,mech:l.mech,c:l.c,e:l.e,s:l.s,t:l.t};if(l.alt)o.alt=l.alt;if(l.patrol2)o.patrol2=l.patrol2;return o};
const byT={};pool.forEach(l=>byT[l.t]=(byT[l.t]||0)+1);const byM={};pool.forEach(l=>byM[l.mech]=(byM[l.mech]||0)+1);
fs.writeFileSync('pool.json',JSON.stringify(pool.map(slim)));
fs.writeFileSync('camp.json',JSON.stringify(Object.fromEntries(Object.entries(camp).map(([m,a])=>[m,a.map(l=>({...slim(l),score:Math.round(l.score)}))]))));
console.log('levels',all.length,'pool',pool.length,'tiers',JSON.stringify(byT),'mechs',JSON.stringify(byM),'campaign',Object.entries(camp).map(([m,a])=>m+':'+a.length).join(' '));
