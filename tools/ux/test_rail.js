/* The bar's decisions, over thousands of made-up bars: node test_rail.js */
const fs=require('fs'),path=require('path'),f=['../../static/ui/rail.js','../ship/rail.js'].map(x=>path.join(__dirname,x)).find(x=>fs.existsSync(x)),{RAIL,reveal,edges,step,peek}=new Function(fs.readFileSync(f,'utf8').replace(/^export /gm,'')+';return{RAIL,reveal,edges,step,peek}')();
let n=0;const bad={};const ok=(t,v,x='')=>{n++;if(!v)(bad[t]=bad[t]||[]).push(x)};let s=5;const r=(a,b)=>(s=s*48271%2147483647,a+s%(b-a)),Z=RAIL.zone;let far=0,tight=0,cut=0,all=0;
for(let k=0;k<6000;k++){
 const w=r(300,5200),top=Math.min(330,w-2*Z-8),L=Array.from({length:r(2,70)},()=>r(40,top)),gap=r(14,30);let x=12;const items=L.map(z=>{const i={left:x,size:z};x+=z+gap;return i}),full=Math.max(w,x-gap+12),m=full-w,R=at=>({at,width:w,full}),see=(at,i)=>i.left>=at+(at>RAIL.slack?Z-24:0)-.5&&i.left+i.size<=at+w-(at<m-RAIL.slack?Z-24:0)+.5;
 // readable: clear of both arrows. At most its edge is in the 24 px fade
 // which arrows
 for(const at of[0,Math.floor(m/2),m]){const e=edges(R(at));ok('arrows',m<=2?e==='none':at===0?e==='right':at===m?e==='left':m>6?e==='both':true,[m,at,e])}
 // bringing one section into view
 const i=items[r(0,items.length)],at=r(0,m+1);for(const pad of[RAIL.fade,Z]){const to=reveal(R(at),i,pad);ok('reveal inside the ends',to>=0&&to<=m);ok('reveal whole',i.left>=to+(to>RAIL.slack?Math.min(pad,Z):0)-1&&i.left+i.size<=to+w-(to<m-RAIL.slack?pad:0)+1,[w,to,i,m]);ok('reveal settles',reveal(R(to),i,pad)===to)}
 // pressing an arrow until the end, then back
 for(const d of[1,-1]){let p=d>0?0:m,c=0;const seen=new Set();items.forEach((i,j)=>see(p,i)&&seen.add(j));while((d>0?m-p:p)>RAIL.slack&&c<400){const q=step(R(p),items,d);ok('always moves',(q-p)*d>0,[p,q,w,full]);if((q-p)*d<=0)break;ok('inside the ends',q>=0&&q<=m);ok('lands on a section',q===0||q===m||items.some(i=>Math.round(i.left-Z)===q),[p,q,w]);if(q>0&&q<m){all++;const z=Math.abs(q-p)/(w-2*Z);if(z>=.5&&z<=1.01)tight++}p=q;c++;items.forEach((i,j)=>see(p,i)&&seen.add(j))}ok('reaches the end',(d>0?m-p:p)<=RAIL.slack);ok('no section is skipped',seen.size===items.length,[w,m,d,items.length-seen.size]);far=Math.max(far,c)}
 // touch: something is visibly cut
 const g=peek(w,L,gap,12);ok('space stays close',Math.abs(g-gap)<=6);if(m>40){cut++;let y=12,v=true;for(const z of L){if(y+z>w){v=y<w-20&&y+z>w+10;break}y+=z+g}if(!v)bad.near=(bad.near||0)+1}}
const near=bad.near||0;delete bad.near;console.log(`steps between half and one view: ${(100*tight/all).toFixed(1)}%; touch bars with a partly visible name: ${(100-100*near/cut).toFixed(1)}%; most presses: ${far}`);
const b=Object.values(bad).reduce((a,l)=>a+l.length,0);for(const k in bad)console.log('FAIL',k,bad[k].length,JSON.stringify(bad[k].slice(0,2)));console.log(n-b,'of',n);process.exit(b?1:0);
