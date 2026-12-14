// ---------- rules engine v2 (shared by the page and the level generator) ----------
// Map legend:  # wall   . pad   $ crate   * crate on pad   @ player   + player on pad   2 player two
//   R robot   Q second robot   _ ice   > < ^ v one-way (enter only moving that way)
//   b blue crate   B blue pad   C blue crate on blue pad   = pressure plate (a crate on it reroutes SPITE)
// Level fields: map, patrol, alt (route while a plate is pressed), patrol2 (second robot)
const DIRS={U:[-1,0],D:[1,0],L:[0,-1],R:[0,1]};
const mv=(k,d)=>k+DIRS[d][0]*64+DIRS[d][1];
const kx=k=>k&63,ky=k=>k>>6;
const OW={'>':'R','<':'L','^':'U','v':'D'};
function parse(Lv){
  const G={walls:new Set(),targets:new Set(),blocks:new Set(),blue:new Set(),bluePads:new Set(),ice:new Set(),oneway:new Map(),plates:new Set(),
    p:0,p2:0,r:-1,r2:-1,patrol:Lv.patrol||'W',alt:Lv.alt||'',patrol2:Lv.patrol2||'',h:Lv.map.length,w:Math.max(...Lv.map.map(s=>s.length))};
  Lv.map.forEach((row,y)=>[...row].forEach((c,x)=>{const k=y*64+x;
    if(c==='#')G.walls.add(k);
    if('.*+'.includes(c))G.targets.add(k);
    if('$*'.includes(c))G.blocks.add(k);
    if('bC'.includes(c)){G.blocks.add(k);G.blue.add(k)}
    if('BC'.includes(c)){G.targets.add(k);G.bluePads.add(k)}
    if('@+'.includes(c))G.p=k;if(c==='2')G.p2=k;if(c==='R')G.r=k;if(c==='Q')G.r2=k;
    if(c==='_')G.ice.add(k);if(OW[c])G.oneway.set(k,OW[c]);if(c==='=')G.plates.add(k)}));
  G.fancy=G.ice.size>0||G.oneway.size>0;
  return G;
}
function initState(G,mode,two){
  const bot=mode!=='classic';
  return {ps:two?[G.p,G.p2]:[G.p],b:new Set(G.blocks),bc:new Set(G.blue),r:bot?G.r:-999,ri:0,r2:bot&&G.r2>=0?G.r2:-999,ri2:0,turn:0};
}
const cloneS=s=>({ps:[...s.ps],b:new Set(s.b),bc:new Set(s.bc),r:s.r,ri:s.ri,r2:s.r2,ri2:s.ri2,turn:s.turn});
const isBot=(s,k)=>k===s.r||k===s.r2;
const enterOK=(G,k,d)=>!G.oneway.has(k)||G.oneway.get(k)===d;
const plateOn=(G,s)=>{for(const k of G.plates)if(s.b.has(k))return true;return false};
const route1=(G,s)=>G.alt&&plateOn(G,s)?G.alt:G.patrol;
// where a crate pushed from t in direction d comes to rest (sliding over ice), or -1 if it can't move
function crateDest(G,s,t,d,blockedFn){
  let u=mv(t,d);if(G.walls.has(u)||s.b.has(u)||!enterOK(G,u,d)||blockedFn(u))return -1;
  while(G.ice.has(u)){const n=mv(u,d);if(G.walls.has(n)||s.b.has(n)||!enterOK(G,n,d)||blockedFn(n))break;u=n}
  return u;
}
function shiftCrate(s,t,u){s.b.delete(t);s.b.add(u);if(s.bc.has(t)){s.bc.delete(t);s.bc.add(u)}}
function humanMove(G,s,who,d,moved){
  if(d==='W')return {ok:true,ev:['wait']};
  const me=s.ps[who],t=mv(me,d),other=s.ps.filter((_,i)=>i!==who),ev=[];
  if(G.walls.has(t))return {ok:false,ev:['wall']};
  if(!enterOK(G,t,d))return {ok:false,ev:['oneway']};
  if(isBot(s,t))return {ok:false,ev:['bumpbot']};
  if(other.includes(t))return {ok:false,ev:['bumpfriend']};
  if(s.b.has(t)){
    const u=crateDest(G,s,t,d,k=>isBot(s,k)||other.includes(k));
    if(u<0)return {ok:false,ev:['stuck']};
    const wasOn=G.targets.has(t),plateBefore=plateOn(G,s);
    shiftCrate(s,t,u);moved.push([t,u]);
    ev.push(G.targets.has(u)?'ontarget':'push');
    if(wasOn&&!G.targets.has(u))ev.push('offtarget');
    if(G.ice.has(mv(t,d))&&u!==mv(t,d))ev.push('slide');
    if(plateOn(G,s)!==plateBefore)ev.push('plate');
  }
  s.ps[who]=t;ev.push('move');return {ok:true,ev};
}
function oneBot(G,s,mode,moved,which){
  const pos=which?s.r2:s.r;if(pos<0)return [];
  const pat=which?G.patrol2:route1(G,s),ri=(which?s.ri2:s.ri)%pat.length,d=pat[ri];
  const adv=()=>{if(which)s.ri2=(ri+1)%pat.length;else s.ri=(ri+1)%pat.length};
  if(d==='W'){adv();return []}
  const t=mv(pos,d),otherBot=which?s.r:s.r2;
  if(G.walls.has(t)||!enterOK(G,t,d)||t===otherBot)return ['botjam'];
  if(s.ps.includes(t))return ['botblocked'];
  const ev=[];
  if(s.b.has(t)){
    if(mode==='easy'&&G.targets.has(t))return ['botlocked'];
    const u=crateDest(G,s,t,d,k=>s.ps.includes(k)||k===otherBot);
    if(u<0)return ['botjam'];
    const plateBefore=plateOn(G,s);
    shiftCrate(s,t,u);moved.push([t,u]);
    if(G.targets.has(t)&&!G.targets.has(u))ev.push('botknock');else if(!G.targets.has(t)&&G.targets.has(u))ev.push('bothelp');else ev.push('botpush');
    if(plateOn(G,s)!==plateBefore)ev.push('plate');
  }
  if(which)s.r2=t;else s.r=t;adv();ev.push('botmove');return ev;
}
function botMove(G,s,mode,moved){
  if(mode==='classic')return [];
  const a=oneBot(G,s,mode,moved,0),b=s.r2>=0?oneBot(G,s,mode,moved,1):[];
  return [...a,...b];
}
function won(G,s){for(const t of G.targets)if(!s.b.has(t))return false;for(const t of G.bluePads)if(!s.bc.has(t))return false;return true}
const OPP={U:'D',D:'U',L:'R',R:'L'};
// squares a crate can still reach a pad from (ignoring other crates); with ice or one-way tiles every floor square counts
function analyse(G){
  const isF=k=>!G.walls.has(k)&&kx(k)>=0&&kx(k)<G.w&&ky(k)>=0&&ky(k)<G.h;
  let live;
  if(G.fancy){live=new Set();for(let y=0;y<G.h;y++)for(let x=0;x<G.w;x++)if(isF(y*64+x))live.add(y*64+x)}
  else{live=new Set(G.targets);const q=[...G.targets];
    while(q.length){const b=q.pop();for(const d of 'UDLR'){const c=mv(b,OPP[d]),pl=mv(c,OPP[d]);if(isF(c)&&isF(pl)&&!live.has(c)){live.add(c);q.push(c)}}}}
  const route=new Set();
  const walk=(start,pat)=>{if(start<0||!pat)return;let r=start;route.add(r);for(let n=0;n<2;n++)for(const d of pat){if(d==='W')continue;const t=mv(r,d);if(!G.walls.has(t))r=t;route.add(r)}};
  walk(G.r,G.patrol);walk(G.r,G.alt);walk(G.r2,G.patrol2);
  // a rerouted robot can be anywhere along either route, so count both routes from every point
  if(G.alt){for(const k of [...route])walk(k,G.alt),walk(k,G.patrol)}
  G.live=live;G.route=route;
}
function deadCrates(G,s,mode){
  const out=[],solid=k=>G.walls.has(k)||s.b.has(k),bot=mode!=='classic';
  for(const b of s.b){if(G.targets.has(b)&&(!G.bluePads.has(b)||s.bc.has(b)))continue;if(bot&&G.route.has(b))continue;
    if(!G.live.has(b)){out.push(b);continue}
    if(G.fancy&&(G.ice.has(b)))continue;
    for(const [dx,dy] of [[0,0],[-1,0],[0,-1],[-1,-1]]){const a=b+dx+dy*64,cells=[a,a+1,a+64,a+65];
      if(cells.every(solid)&&cells.some(k=>s.b.has(k)&&!G.targets.has(k))&&!(bot&&cells.some(k=>G.route.has(k)))){out.push(b);break}}}
  return out}
const skey=s=>s.ps.join(',')+'|'+[...s.b].sort((a,b)=>a-b).join(',')+'|'+(s.bc.size?[...s.bc].sort((a,b)=>a-b).join(','):'')+'|'+s.r+'|'+s.ri+'|'+s.r2+'|'+s.ri2;
if(typeof module!=='undefined')module.exports={DIRS,mv,kx,ky,parse,initState,cloneS,humanMove,botMove,won,analyse,deadCrates,skey,plateOn,route1,OPP};
