const E=require('./engine2.js');const D=require('../python/game_data.json');
function path(L,mode){const G=E.parse(L);E.analyse(G);const s0=E.initState(G,mode,false);const prev=new Map([[E.skey(s0),null]]);let q=[s0],nq=[];
  while(q.length){for(const st of q){for(const d of ['U','D','L','R','W']){if(mode==='classic'&&d==='W')continue;const n=E.cloneS(st),mvd=[];if(!E.humanMove(G,n,0,d,mvd).ok)continue;E.botMove(G,n,mode,mvd);
    const k=E.skey(n);if(prev.has(k))continue;prev.set(k,[E.skey(st),d]);if(E.won(G,n)){let p=[],c=k;while(prev.get(c)){p.push(prev.get(c)[1]);c=prev.get(c)[0]}return p.reverse().join('')}
    if(mvd.length&&E.deadCrates(G,n,mode).length)continue;nq.push(n)}}q=nq;nq=[]}return null}
const out={};let bad=0;
for(let i=21;i<D.LEVELS.length;i++){out[i]={};for(const m of ['classic','spiteful']){const p=path(D.LEVELS[i],m);out[i][m]=p;if(!p||p.length!==D.PAR[m][i]){bad++;console.log('PAR MISMATCH',i,m,p&&p.length,D.PAR[m][i])}}}
require('fs').writeFileSync('paths2.json',JSON.stringify(out));console.log('levels',Object.keys(out).length,'par mismatches',bad);
