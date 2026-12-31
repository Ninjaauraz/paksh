/* Paksh share cards. One pass: build, fit, capture. No dependencies. */
(function(g){
const PX=(x,y,w,h)=>`left:${x}px;top:${y}px;width:${w}px;height:${h}px`;
const esc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;');
const D=(c,x,y,w,h,i='',s='')=>`<div class="${c}" style="${PX(x,y,w,h)};${s}">${i}</div>`;
// text that is fitted: max size, min size, max lines
const HD=(x,y,w,h,t,max,min,lines,s='',c='hd')=>`<div class="${c}" data-fit="${max},${min},${lines}" style="${PX(x,y,w,h)};display:flex;${s}"><span style="display:block">${esc(t)}</span></div>`;
const M=(x,y,t,sz,s='')=>`<div class="m" style="left:${x}px;top:${y}px;font-size:${sz}px;${s}">${esc(t)}</div>`;
const IM=(x,y,w,h,p,root)=>D('im',x,y,w,h,`<img src="${root||''}${p.src||'photos/'+p.f+'.jpg'}" alt="${esc(p.alt||'')}" style="object-position:${p.fx??50}% ${p.fy??50}%">`);
const WM=(hi,sz)=>`<span class="wm${hi?' dv':''}" style="font-size:${hi?Math.round(sz*.86):sz}px;${hi?`transform:translateY(${Math.round(sz*.05)}px);display:block`:`transform:translateY(${-Math.round(sz*.045)}px);display:block`}">${hi?'पक्ष':'Paksh'}</span>`;
const TAB=(x,y,w,h,hi,sz,c='')=>`<div class="tab ${c}" style="${PX(x,y,w,h)}">${WM(hi,sz)}</div>`;
const W={en:{pub:n=>n===1?'1 publication':n+' publications',L:'Left',C:'Centre',R:'Right',file:'File photo',rep:'Representative photo',dev:'Developing',none:s=>`No ${s} publication found`,of:(a,b)=>`${a} of ${b} counted by side`,how:'How sides covered it, from headlines and excerpts',one:'How sources covered it, from headlines and excerpts',gap:'Coverage Gap',more:n=>`and ${n} more`,upd:'as of '},
hi:{pub:n=>n+' प्रकाशन',L:'वामपंथी',C:'मध्यमार्गी',R:'दक्षिणपंथी',file:'फ़ाइल फ़ोटो',rep:'प्रतीकात्मक फ़ोटो',dev:'जारी घटनाक्रम',none:s=>`कोई ${s} प्रकाशन नहीं मिला`,of:(a,b)=>`${b} में से ${a} पक्षों में गिने गए`,how:'पक्षों ने इसे कैसे कवर किया, सुर्खियों और अंशों से',one:'स्रोतों ने इसे कैसे कवर किया, सुर्खियों और अंशों से',gap:'कवरेज का अंतर',more:n=>`और ${n} अन्य`,upd:''}};
// ---- photograph permission: the ONE gate, used by every family, download and page card ----
// A photograph is drawn only when photographer, licence, source page, kind and width are all on record and it is not blocked.
// PAKSH_REVIEW lets the review material show a photograph whose source page is still being looked for. Production never sets it.
const permitted=p=>!!(p&&p.f&&p.by&&p.lic&&(p.page||g.PAKSH_REVIEW===true)&&/^(event|file|rep)$/.test(p.type||'')&&!p.block);
const usable=(p,min)=>permitted(p)&&(p.w||0)>=min;
const MINW={A:900,B:900,D:600,down:900,place:900};
// ---- selection rules -------------------------------------------------
const NEUTRAL=['ink','sky','mist'],ALL=['ver','sky','leaf','sun','ink','ind'];
const POL=/politic|crime|international|india-world|defence|religio/i;
function colour(s,side){if(s.sens)return s.sens>1?'mist':'ink';const p=POL.test(s.topic||s.sec||'')?NEUTRAL:ALL;let c=p[s.id%p.length];if(side&&/sky|sun|ind/.test(c))c='ink';return c}
function choose(s,allow='ABCD'){const r=pick(s);if(r.length>1||allow.includes(r))return r;const ok=usable(s.ph,MINW.A);return(ok?['B','A','D','C']:['C','D']).find(x=>allow.includes(x))||'C'}
function pick(s){
 if(s.state&&s.state!=='live')return'sealed';          // held, withdrawn, removed, private
 if(s.sens>=2)return'sealed';                           // name nobody, show nothing
 if(s.sens===1)return'quiet';                           // deaths, war, accidents, abuse
 const ok=usable(s.ph,MINW.A),sum=(s.l||[]).reduce((a,b)=>a+b,0),sides=(s.l||[]).filter(Boolean).length;
 if(sides>=2&&sum>=8&&s.t.length<=(s.lang==='hi'?84:78))return'D';
 if(!ok)return'C';
 return s.t.length<=52&&s.ph.wide&&s.ph.calm?'A':'B'}
// ---- landscape 1200 x 630 --------------------------------------------
const J=(s)=>({hi:s.lang==='hi',w:W[s.lang==='hi'?'hi':'en']});
const tag=s=>s.dev?J(s).w.dev:s.sec||'';
const PHN=s=>s.ph?(s.ph.type==='rep'?J(s).w.rep:s.ph.type==='file'?J(s).w.file:''):'';
const bricks=(s,x,y,w,h,fg,o={})=>{ // one brick is one publication
 const {hi,w:T}=J(s),mx=Math.max(...s.l),per=mx>24?4:mx>14?3:mx>8?2:1,rows=Math.max(4,Math.ceil(mx/per)),g=o.g||6,cw=(w-2*(o.cg||22))/3,bw=(cw-(per-1)*g)/per,bh=Math.min(o.mh||46,(h-(o.top||96)-(o.lab||50)-(rows-1)*g)/rows),base=y+h-(o.lab||50);let r='';
 ['L','C','R'].forEach((k,i)=>{const n=s.l[i],X=x+i*(cw+(o.cg||22)),rr=Math.ceil(n/per)||1;
  if(!n)r+=`<div class="hol" style="${PX(X,base-bh-8,cw,bh+8)};color:${fg}"></div>`;
  for(let j=0;j<n;j++){const row=Math.floor(j/per),c=j%per;r+=`<div class="b c-${[o.li||'indl','sky','sun'][i]}" style="${PX(+(X+c*(bw+g)).toFixed(1),+(base-(row+1)*bh-row*g).toFixed(1),+bw.toFixed(1),+bh.toFixed(1))}"></div>`}
  const topY=n?base-rr*bh-(rr-1)*g:base-bh-8;
  r+=`<div class="hd" style="left:${X}px;top:${(topY-(o.num||80)*1.02).toFixed(1)}px;width:${cw}px;font-size:${o.num||80}px;line-height:1;letter-spacing:-.04em;color:${fg}">${n}</div>`;
  r+=`<div class="m" style="left:${X}px;top:${base+(o.lg||12)}px;font-size:${o.ls||28}px;color:${fg}">${T[k]}</div>`});return r};
const T={
A(s,c,R){const{hi,w}=J(s);return IM(0,0,1200,630,s.ph,R)+D('',0,250,1200,380,'','background:linear-gradient(rgba(12,10,28,0),rgba(12,10,28,.62) 48%,rgba(12,10,28,.86))')+TAB(684,0,232,106,hi,76)
 +HD(48,330,1030,212,s.t,hi?66:84,hi?46:54,3,'color:#fff;align-items:flex-end')+M(48,560,w.pub(s.n),30,'color:#fff')+(PHN(s)?M(0,563,PHN(s),25,'color:#fff;left:auto;right:48px'):'')},
B(s,c,R){const{hi,w}=J(s);return D('c-'+c,0,0,560,630)+IM(566,0,634,630,s.ph,R)+M(44,38,tag(s),30,IC(c))
 +HD(44,92,482,410,s.t,hi?74:98,hi?44:56,hi?6:6,IC(c)+'align-items:flex-start')+M(44,552,w.pub(s.n),30,IC(c))+TAB(566,524,232,106,hi,76)+(PHN(s)?`<div class="m c-ink" style="right:0;top:0;padding:9px 16px 10px;font-size:24px">${PHN(s)}</div>`:'')},
C(s,c){const{hi,w}=J(s);return D('c-'+c,0,0,1200,630)+M(48,42,tag(s),32,IC(c))+HD(48,100,1104,400,s.t,hi?112:148,hi?56:66,hi?4:4,IC(c)+'align-items:flex-start')+M(48,552,w.pub(s.n),32,IC(c))+TAB(684,524,232,106,hi,76)},
D(s,c,R){const{hi,w}=J(s),sum=s.l.reduce((a,b)=>a+b,0),ok=usable(s.ph,MINW.D);return (ok?IM(0,0,594,268,s.ph,R):'')+D('c-white',0,ok?268:0,594,ok?362:630)+D('c-ink',600,0,600,630)
 +(ok&&PHN(s)?`<div class="m c-ink" style="left:0;top:0;padding:8px 14px 9px;font-size:24px">${PHN(s)}</div>`:'')+(ok?'':M(44,42,tag(s),30))
 +HD(44,ok?292:100,516,ok?232:380,s.t,ok?(hi?56:68):(hi?72:96),hi?36:44,ok?(hi?3:4):6,'align-items:flex-start')+M(44,564,w.pub(s.n),28)
 +bricks(s,640,34,520,sum<s.n?488:510,'#fff')+(sum<s.n?M(640,570,w.of(sum,s.n),24,'color:#fff;opacity:.86'):'')+(s.dev?M(640,40,w.dev,28,'color:#fff'):'')+TAB(368,524,232,106,hi,76)},
quiet(s,c){const{hi,w}=J(s);return D('c-ink',0,0,1200,630)+HD(48,48,1040,410,s.t,hi?82:98,hi?52:60,4,'color:#fff;align-items:flex-start')+M(48,552,w.pub(s.n),32,'color:#fff')+TAB(684,524,232,106,hi,76)},
sealed(s){const hi=s.lang==='hi';return D('c-mist',0,0,1200,630)+`<div style="${PX(0,0,1200,630)};display:flex;align-items:center;justify-content:center;color:#171433">${WM(hi,250)}</div>`}
};
const IC=c=>({ink:'color:#fff;',ver:'color:#fff;',leaf:'color:#fff;',ind:'color:#fff;',sky:'color:#0E2233;',sun:'color:#1D1605;',mist:'color:#14121F;',white:'color:#14121F;'})[c]||'';
// ---- recomposed downloads --------------------------------------------
function down(s,f,c,R){const{hi,w}=J(s),ok=usable(s.ph,MINW.down)&&!s.sens,u='paksh.news/story/'+s.id,ic=IC(c);
 const S={sq:[1080,1080],pt:[1080,1350],st:[1080,1920]}[f],[Wd,H]=S;
 if(f==='sq')return ok?IM(0,0,1080,500,s.ph,R)+D('c-'+c,0,506,1080,470)+M(52,540,tag(s),32,ic)+HD(52,592,976,316,s.t,hi?84:112,hi?50:62,hi?3:3,ic+'align-items:flex-start')+M(52,912,w.pub(s.n),32,ic)+foot(0,982,1080,98,hi,u)+note(s,1080)
  :D('c-'+c,0,0,1080,976)+M(52,52,tag(s),34,ic)+HD(52,116,976,700,s.t,hi?128:176,hi?70:84,5,ic+'align-items:flex-start')+M(52,896,w.pub(s.n),34,ic)+foot(0,982,1080,98,hi,u);
 if(f==='pt')return ok?IM(0,0,1080,610,s.ph,R)+D('c-'+c,0,616,1080,622)+M(56,652,tag(s),34,ic)+HD(56,706,968,300,s.t,hi?84:112,hi?50:64,3,ic+'align-items:flex-start')+HD(56,1022,968,150,s.sum||'',32,28,4,ic+'align-items:flex-start','w')+M(56,1182,w.pub(s.n),32,ic)+foot(0,1244,1080,106,hi,u)+note(s,1080)
  :D('c-'+c,0,0,1080,1238)+M(56,56,tag(s),34,ic)+HD(56,120,968,800,s.t,hi?140:188,hi?74:88,6,ic+'align-items:flex-start')+HD(56,944,968,190,s.sum||'',34,28,4,ic+'align-items:flex-end','w')+M(56,1168,w.pub(s.n),34,ic)+foot(0,1244,1080,106,hi,u);
 // story and status: nothing essential in the top 250 or bottom 340
 return ok?IM(0,0,1080,930,s.ph,R)+D('c-'+c,0,936,1080,984)+TAB(0,250,290,118,hi,84)+M(56,984,tag(s),38,ic)+HD(56,1046,968,310,s.t,hi?96:126,hi?56:72,4,ic+'align-items:flex-start')+HD(56,1372,968,130,s.sum||'',34,28,3,ic+'align-items:flex-start','w')+M(56,1516,w.pub(s.n),36,ic)+M(0,1516,u,36,ic+'left:auto;right:56px')+(PHN(s)?`<div class="m c-ink" style="right:0;top:874px;padding:12px 18px;font-size:28px">${PHN(s)}</div>`:'')
  :D('c-'+c,0,0,1080,1920)+TAB(0,250,290,118,hi,84)+M(56,430,tag(s),38,ic)+HD(56,496,968,740,s.t,hi?148:200,hi?80:92,6,ic+'align-items:flex-start')+HD(56,1290,968,200,s.sum||'',38,32,4,ic+'align-items:flex-end','w')+M(56,1516,w.pub(s.n),36,ic)+M(0,1516,u,36,ic+'left:auto;right:56px')}
const note=(s,W)=>PHN(s)?`<div class="m c-ink" style="right:0;top:0;padding:11px 18px 12px;font-size:26px">${PHN(s)}</div>`:'';
const foot=(x,y,w,h,hi,u)=>`<div class="c-white" style="${PX(x,y,w,h)}"></div><div style="left:${x+52}px;top:${y}px;height:${h}px;display:flex;align-items:center;color:#171433">${WM(hi,72)}</div>`+`<div class="m" style="right:52px;top:${y+(h-40)/2}px;font-size:32px;color:#14121F">${u}</div>`;
// ---- comparison cards -------------------------------------------------
function canCompare(s){const n=['L','C','R'].filter((k,i)=>s.l[i]&&s.v&&s.v[k]);if(s.evidence==='LIMITED'||s.sens>1||!n.length)return 0;if(s.same)return 0;return n.length}
function comp(s,f,R){const{hi,w}=J(s),H={sq:1080,pt:1350,st:1920}[f],top=f==='st'?250:0,bot=f==='st'?1580:H-106,K=['L','C','R'],one=s.l.filter(Boolean).length===1,gapI=s.gap?K.indexOf(s.gap):-1;
 let show=K.map((k,i)=>({k,i,n:s.l[i],v:s.v[k],p:(s.p||{})[k]||[]})).filter(a=>a.n||a.i===gapI);
 const hh=f==='sq'?230:f==='st'?300:300;let r=D('c-white',0,0,1080,H);
 if(f==='st')r=D('c-ink',0,0,1080,1920);const hc=f==='st'?'color:#fff;':'';
 r+=M(56,top+44,one?w.one:s.gap?w.gap+', '+w.how.split(', ')[1]:w.how,34,hc)+HD(56,top+98,968,hh-60,s.t,hi?66:86,hi?42:52,3,hc+'align-items:flex-start');
 let y=top+hh+70;const avail=bot-y-(f==='st'?0:0);
 if(one){const a=show[0],pts=a.v.split('|').slice(0,3),h=(avail-6*pts.length)/pts.length,cl=['ind','sky','sun'][a.i];
  pts.forEach((p,j)=>{r+=D('c-'+(cl),0,y+j*(h+6),1080,h)+HD(56,y+j*(h+6)+26,968,h-(j===pts.length-1?92:52),p,40,30,5,IC(cl)+'align-items:flex-start','w')});
  r+=M(56,y+avail-6-56,w[a.k]+' '+a.n+': '+names(a,w),27,IC(cl))}
 else{const g=6,wt=show.map(a=>a.n?1:.55),tot=wt.reduce((x,b)=>x+b,0);show.forEach((a,j)=>{const h=(avail-g*show.length)*wt[j]/tot,cl=['ind','sky','sun'][a.i],ic=a.n?IC(cl):f==='st'?'color:#fff;':'color:#14121F;';
  r+=a.n?D('c-'+cl,0,y,1080,h):`<div class="hol" style="${PX(12,y+4,1056,h-12)};${ic}"></div>`;
  r+=`<div class="hd" style="left:56px;top:${y+22}px;width:200px;font-size:${Math.min(112,h*.42)}px;line-height:.95;letter-spacing:-.04em;${ic}">${a.n}</div>`+M(56,y+26+Math.min(112,h*.42),w[a.k],32,ic);
  if(a.n){r+=HD(290,y+28,734,h-92,a.v.split('|')[0],38,28,5,ic+'align-items:flex-start','w')+`<div class="m" style="left:290px;top:${y+h-54}px;width:734px;font-size:26px;${ic}">${esc(names(a,w))}</div>`}
  else r+=HD(290,y+20,734,h-46,w.none(w[a.k]),46,32,2,ic+'align-items:center');y+=h+g})}
 r+=f==='st'?TAB(56,1604,0,0,hi,1).replace(/<div.*<\/div>/,'')+`<div style="left:56px;top:1586px;height:90px;display:flex;align-items:center;color:#fff">${WM(hi,72)}</div>`+M(0,1612,'paksh.news/story/'+s.id,32,'color:#fff;left:auto;right:56px'):foot(0,H-106,1080,106,hi,'paksh.news/story/'+s.id);return r}
const names=(a,w)=>{const p=a.p;let q=p.slice(0,3),t=q.join(', ');while(t.length>(w===W.hi?54:50)&&q.length>1){q.pop();t=q.join(', ')}const m=a.n-q.length;return t+(m>0?' '+w.more(m):'')};
// ---- evergreen pages ---------------------------------------------------
function place(o,R){if(o.kind==='photo'&&!usable(o.ph,MINW.place))o={...o,kind:''};const hi=o.lang==='hi',c=o.c||'ink',ic=IC(c);let r=D('c-'+c,0,0,1200,630);
 if(o.kind==='gap')r+=`<div class="hd" style="left:716px;top:-34px;width:480px;font-size:590px;line-height:1;letter-spacing:-.05em;color:transparent;-webkit-text-stroke:7px ${c==='ink'?'#fff':'#171433'}">0</div>`;
 if(o.kind==='photo')r=D('c-'+c,0,0,560,630)+IM(566,0,634,630,o.ph,R);
 if(o.kind==='steps')[0,1,2,3].forEach(i=>r+=D('c-'+['sky','sun','mist','white'][i],760+i*74,54+i*118,440-i*74,112));
 if(o.kind==='names'){r+=o.names.map((n,i)=>`<div class="hd" style="left:${690+(i%2)*46}px;top:${-14+i*84}px;white-space:nowrap;font-size:84px;line-height:1;${ic}opacity:.94">${esc(n)}</div>`).join('');r+=''}
 const wd=o.kind==='photo'?482:o.kind==='gap'?650:o.kind==='names'?610:o.kind==='steps'?690:1104;
 r+=HD(44,44,wd,400,o.t,o.max||(o.kind?(hi?150:190):(hi?250:320)),hi?70:84,3,ic+'align-items:flex-start;')+(o.s?HD(44,452,Math.min(wd,620),110,o.s,34,30,2,ic+'align-items:flex-end','w'):'');
 r+=TAB(o.kind==='photo'?566:684,524,232,106,hi,76);return r}
// ---- fitting ------------------------------------------------------------
function fit(root){let ok=true;root.querySelectorAll('[data-fit]').forEach(e=>{const[mx,mn,ln]=e.dataset.fit.split(',').map(Number),sp=e.firstElementChild,H=e.clientHeight,Wd=e.clientWidth;let z=mx,good=false;
 for(;z>=mn;z-=2){e.style.fontSize=z+'px';const r=sp.getBoundingClientRect(),k=root.getBoundingClientRect().width/root.offsetWidth,lh=parseFloat(getComputedStyle(e).lineHeight),L=Math.round(r.height/k/lh);if(L<=ln&&r.height/k<=H+1&&sp.scrollWidth<=Wd+1&&r.width/k<=Wd+1){good=true;break}}
 if(!good){ok=false;e.dataset.over='1'}e.removeAttribute('data-fit')});return ok}
const SZ={og:[1200,630],sq:[1080,1080],pt:[1080,1350],st:[1080,1920]};
function render(o,R=''){const f=o.format||'og',[w,h]=SZ[f],s=o.story||{},hi=(o.lang||s.lang)==='hi';let t=o.template,b;
 if(!o.html&&!o.place&&f!=='og'&&((s.state&&s.state!=='live')||s.sens>=2))return{t:'withheld',html:null,w,h}; // no download exists for these
 if(!o.html&&!o.place&&o.compare&&!canCompare(s))return{t:'withheld',html:null,w,h};
 if(o.html)b=o.html;else if(o.place)b=place(o.place,R);else if(o.compare)b=comp(s,f,R);else if(f!=='og')b=down(s,f,s.sens?'ink':o.colour||colour(s),R);else{t=t||choose(s,o.allow);if((t==='A'||t==='B')&&!usable(s.ph,MINW[t]))t=choose({...s,ph:null},o.allow);b=T[t](s,o.colour||colour(s),R)}
 return{t,html:`<div class="k ${hi||(o.place||{}).lang==='hi'?'hi':'en'}" lang="${hi||(o.place||{}).lang==='hi'?'hi':'en'}" style="width:${w}px;height:${h}px">${b}</div>`,w,h}}
g.Paksh={render,fit,choose,permitted,usable,MINW,colour,canCompare,h:{D,HD,M,IM,TAB,WM,PX,IC}};
})(typeof window!=='undefined'?window:globalThis);
