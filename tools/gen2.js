// Level generator v2: random rooms with optional mechanics, verified by BFS in classic, easy and spiteful.
// usage: node gen2.js <seed> <seconds> <out.json> <mech list, comma: none,ice,oneway,blue,plate,bot2> [minC] [maxS]
const E=require('./engine2.js');
const seed0=+process.argv[2]||1,RUNTIME=+process.argv[3]||60,OUT=process.argv[4]||'g2.json';
const MECHS=(process.argv[5]||'none').split(','),MINC=+process.argv[6]||10,MAXS=+process.argv[7]||90;
let s=seed0>>>0;const r32=()=>{s=(s+0x6D2B79F5)>>>0;let t=s;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return ((t^(t>>>14))>>>0)/4294967296};const rnd=n=>Math.floor(r32()*n);

function solve(L,mode,limit){
  const G=E.parse(L);E.analyse(G);const s0=E.initState(G,mode,false);
  if(E.won(G,s0))return {len:0,states:1};
  let q=[s0],nq=[],seen=new Set([E.skey(s0)]),len=0;
  while(q.length){len++;
    for(const st of q){
      for(const d of ['U','D','L','R','W']){if(mode==='classic'&&d==='W')continue;
        const n=E.cloneS(st),mvd=[];
        if(!E.humanMove(G,n,0,d,mvd).ok)continue;E.botMove(G,n,mode,mvd);
        if(E.won(G,n))return {len,states:seen.size};
        const k=E.skey(n);if(seen.has(k))continue;seen.add(k);
        if(mvd.length&&E.deadCrates(G,n,mode).length)continue;
        nq.push(n);if(seen.size>limit)return {len:-1,states:seen.size}}}
    q=nq;nq=[]}
  return null}

function flood(g,sx,sy){const v=new Set([sy*64+sx]),st=[[sx,sy]];while(st.length){const [x,y]=st.pop();for(const [dx,dy] of [[1,0],[-1,0],[0,1],[0,-1]]){const nx=x+dx,ny=y+dy,k=ny*64+nx;if(g[ny][nx]!=='#'&&!v.has(k)){v.add(k);st.push([nx,ny])}}}return v}
function linePatrol(g,W,H,near,horiz){
  const okc=(x,y)=>x>0&&y>0&&x<W-1&&y<H-1&&!'#$bC'.includes(g[y][x]);
  const [tx,ty]=near,len=2+rnd(5),off=rnd(len+1),x=horiz?tx-off:tx,y=horiz?ty:ty-off;
  for(let j=0;j<=len;j++)if(!okc(x+(horiz?j:0),y+(horiz?0:j)))return null;
  return {start:[x,y],pat:(horiz?'R':'D').repeat(len)+(horiz?'L':'U').repeat(len)};
}
function loopPatrol(g,W,H,near){
  const okc=(x,y)=>x>0&&y>0&&x<W-1&&y<H-1&&!'#$bC'.includes(g[y][x]);
  const [tx,ty]=near,w=2+rnd(4),h=2+rnd(3),x=tx-rnd(w+1),y=rnd(2)?ty:ty-h;
  for(let j=0;j<=w;j++)for(const cy of [y,y+h])if(!okc(x+j,cy))return null;
  for(let j=0;j<=h;j++)for(const cx of [x,x+w])if(!okc(cx,y+j))return null;
  return {start:[x,y],pat:'R'.repeat(w)+'D'.repeat(h)+'L'.repeat(w)+'U'.repeat(h)};
}
function gen(W,H,k,nw,mech){
  const g=Array.from({length:H},(_,y)=>Array.from({length:W},(_,x)=>(x==0||y==0||x==W-1||y==H-1)?'#':' '));
  const floors=()=>{const f=[];for(let y=1;y<H-1;y++)for(let x=1;x<W-1;x++)if(g[y][x]===' ')f.push([x,y]);return f};
  for(let i=0;i<nw;i++){const f=floors();const [x,y]=f[rnd(f.length)];g[y][x]='#';const f2=floors();
    if(f2.length===0||flood(g,f2[0][0],f2[0][1]).size!==f2.length)g[y][x]=' '}
  const wall=(x,y)=>g[y][x]==='#';
  const dead=(x,y)=>(wall(x-1,y)||wall(x+1,y))&&(wall(x,y-1)||wall(x,y+1));
  const take=(ok)=>{const f=floors();for(let t=0;t<300;t++){const c=f[rnd(f.length)];if(c&&ok(c))return c}return null};
  const extra={};
  // mechanics that shape the floor go in first
  if(mech==='ice'){let c=take(()=>true);if(!c)return null;const n=4+rnd(6);
    for(let i=0;i<n&&c;i++){g[c[1]][c[0]]='_';const opts=[[1,0],[-1,0],[0,1],[0,-1]].map(([dx,dy])=>[c[0]+dx,c[1]+dy]).filter(([x,y])=>g[y][x]===' ');c=opts.length?opts[rnd(opts.length)]:null}}
  if(mech==='oneway'){const n=1+rnd(3);let placed=0;
    for(let t=0;t<60&&placed<n;t++){const c=take(()=>true);if(!c)break;const [x,y]=c;
      const vert=wall(x-1,y)&&wall(x+1,y)&&!wall(x,y-1)&&!wall(x,y+1),hor=wall(x,y-1)&&wall(x,y+1)&&!wall(x-1,y)&&!wall(x+1,y);
      if(vert){g[y][x]=rnd(2)?'^':'v';placed++}else if(hor){g[y][x]=rnd(2)?'>':'<';placed++}}
    if(!placed){const c=take(()=>true);if(!c)return null;g[c[1]][c[0]]='><^v'[rnd(4)]}}
  const tg=[];for(let i=0;i<k;i++){const c=take(()=>true);if(!c)return null;tg.push(c);g[c[1]][c[0]]='.'}
  const cr=[];for(let i=0;i<k;i++){const c=take(([x,y])=>!dead(x,y));if(!c)return null;cr.push(c);g[c[1]][c[0]]='$'}
  if(mech==='blue'){if(k<2)return null;const n=k>=3&&rnd(2)?2:1;for(let i=0;i<n;i++){g[tg[i][1]][tg[i][0]]='B';g[cr[i][1]][cr[i][0]]='b'}}
  let P=null;
  for(let t=0;t<120&&!P;t++){const near=tg[rnd(tg.length)];P=rnd(3)?linePatrol(g,W,H,near,rnd(2)):loopPatrol(g,W,H,near);if(P&&g[P.start[1]][P.start[0]]!==' ')P=null}
  if(!P)return null;
  g[P.start[1]][P.start[0]]='R';
  if(mech==='plate'){const c=take(([x,y])=>!dead(x,y));if(!c)return null;g[c[1]][c[0]]='=';
    const horiz=/[RL]/.test(P.pat[0]);const len=2+rnd(3);extra.alt=(horiz?'D':'R').repeat(len)+(horiz?'U':'L').repeat(len)}
  if(mech==='bot2'){let Q=null;for(let t=0;t<120&&!Q;t++){const near=tg[rnd(tg.length)];Q=linePatrol(g,W,H,near,rnd(2));if(Q&&g[Q.start[1]][Q.start[0]]!==' ')Q=null}
    if(!Q)return null;g[Q.start[1]][Q.start[0]]='Q';extra.patrol2=Q.pat}
  const p=take(([x,y])=>g[y][x]===' ');if(!p)return null;g[p[1]][p[0]]='@';
  return {patrol:P.pat,...extra,map:g.map(r=>r.join(''))};
}
// the same level with its mechanic switched off, to prove the mechanic matters
function plain(L,mech){
  const m=L.map.map(r=>r.replace(/[_]/g,' ').replace(/[<>^v]/g,' ').replace(/=/g,' ').replace(/b/g,'$').replace(/B/g,'.').replace(/C/g,'*').replace(/Q/g,' '));
  const o={patrol:L.patrol,map:m};return o}
const out=[];const t0=Date.now();let tried=0;
while(Date.now()-t0<RUNTIME*1000){
  tried++;const mech=MECHS[rnd(MECHS.length)];
  const W=7+rnd(5),H=6+rnd(3),k=2+rnd(3),nw=3+rnd(10);
  const L=gen(W,H,k,nw,mech);if(!L)continue;
  const c=solve(L,'classic',250000);if(!c||c.len<0||c.len<MINC)continue;
  const sp=solve(L,'spiteful',800000);if(!sp||sp.len<0||sp.len>MAXS)continue;
  const ez=solve(L,'easy',800000);if(!ez||ez.len<0)continue;
  if(mech!=='none'){const pl=plain(L,mech),a=solve(pl,'spiteful',800000),b=mech==='bot2'||mech==='plate'?null:solve(pl,'classic',250000);
    const differs=(!a||a.len!==sp.len)||(b&&(b.len!==c.len));if(!differs)continue}
  out.push({...L,mech,c:c.len,e:ez.len,s:sp.len,cS:c.states,sS:sp.states,k});
  require('fs').writeFileSync(OUT,JSON.stringify(out));
}
console.log('seed',seed0,MECHS.join('+'),'tried',tried,'kept',out.length);
