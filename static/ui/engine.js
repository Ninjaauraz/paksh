/* ---- this reader's homepage (UX-005) ----
   The server's page is the editorial order, complete and the same for everybody. A reader who comes back gets the same stories in an order that
   puts unseen ones forward (feed.js). What was seen is kept in this browser and sent nowhere. */
const LS=(()=>{try{return window.localStorage}catch(e){return null}})(),F=new Feed({store:FX.rotation?LS:null}),places=new Places({store:LS}),inv=new Invite({store:LS}),floH=document.createElement('div');floH.className='flo';root.before(floH);
/* counting hooks: they do nothing unless counting is switched on and this reader allowed it */
const hit=(k,v)=>{if(FX.analytics&&window.PakshCount)window.PakshCount.hit(k,v)};
const rows=new Map(),gone=new Set();const bootAt=Date.now();let FD=null,ED=null,ED0='',group=/*ANA[*/groupOf({on:FX.experiment,consent:LSg('paksh-consent-count')==='granted',store:(()=>{try{return localStorage}catch(e){return null}})(),ends:FX.exp_ends||0})||/*]ANA*/null,asking=0,touched=Date.now(),scrolled=0;
const turns=()=>FX.rotation&&!!F.store&&F.m.on&&group!=='stable',ms=t=>t?Date.parse(/(?:Z|[+-]\d\d:\d\d)$/.test(t)?t:t+'Z')||0:0;
const toS=r=>{const z=r.z||{},p=z.pin;return{id:r.i,state:z.st,im:z.im||0,at:(z.a||0)*6e4,pub:(z.c||0)*6e4,rev:r.rv||0,sec:r.k,world:!!z.wd,line:z.ln||'',gap:r.g,pin:p&&{n:p.n,kind:p.kind,at:p.at*6e4,until:p.until*6e4}}};
/* what the marks need to know about a story that is not in the list */
const know=(id,rev)=>{if(!F.by.has(id))F.by.set(id,{id,rev:rev||0,pub:0,at:0,im:0,state:'live'})};
function feedSet(j){if(!j||j.v!==1||!Array.isArray(j.rows))throw new Error('feed');FD=j;F.edt=ms(j.t)||Infinity;j.rows=j.rows.filter(r=>r.z&&r.z.st==='live'&&!gone.has(r.i));j.rows.forEach(r=>rows.set(r.i,r));F.set(j.rows.map(toS));return j}
const loadFeed=o=>J('/data/ui/feed.json',o).then(feedSet);
function homeM(v){const pick=L=>L.map(i=>rows.get(i)).filter(r=>r&&!gone.has(r.i)),R=pick(v.ids),ln=new Set(R.map(r=>(r.z||{}).ln));return{v:'home',rows:R,gaps:pick(v.gaps),lines:FD.lines.filter(l=>!ln.has(l.i)).slice(0,3),lead:R[0]&&R[0].i===FD.ld?FD.lead:undefined,more:1,b:FD.b,s:FD.s,c:FD.c}}
/* the page as the server made it becomes this reader's page: nothing moves on a first visit */
function adopt(ids,gaps,cycle){if(!FX.rotation||!F.store||F.m.f)return;const now=Date.now();F.m.f={ids,gaps,day:dayOf(now),left:now,cycle:cycle||0};F.save()}
/* the homepage for a visit, or null when the server's own order should be shown */
function myHome(j,how){feedSet(j);if(!turns()||!F.m.f||F.pool().length<HOMEN)return null;const was=F.m.f&&F.m.f.ids||[],v=F.arrive(how);if(was.length)hit('turn',v.ids.filter(i=>!was.includes(i)).length);return v.ids.length<HOMEN?null:homeM(v)}
const HOMEN=12,onPage=()=>$$('.hm .g1 .uc,.hm .g2 .uc,.hm .g3 .uc',root).map(n=>+n.dataset.s),gapsOn=()=>$$('.hm .gp',root).map(n=>+n.dataset.s);
function paintHome(v,top){const c=cur;c.m=homeM(v);c.ui.home=0;c.ui.hm=null;if(top)draw();else hold(draw);if(top)scrollTo(0,0)}

/* ---- marks on a tile: a thin line and at most one word ---- */
function marks(D){if(!FX.rotation||!F.store)return;$$('.uc[data-s],.gp[data-s]',D).forEach(n=>{const id=+n.dataset.s,m=$('.mt1',n);if(!m||$('.mk',m))return;know(id,+n.dataset.rv||0);const t=F.state(id);if(!t.opened&&!t.isNew)return;
 const k=t.updated?w('fdUpd').replace('{t}',clock(ms(n.dataset.rt))):t.isNew?w('fdNew'):t.read?w('fdRead'):'';if(k){const s=document.createElement('span');s.className='mk'+(t.read?'':' b');s.textContent=k;m.append(' ',s)}
 if(t.opened&&!t.updated){const l=document.createElement('span');l.className='rs0';l.style.setProperty('--q',t.read?1:Math.max(.06,t.part));if(!t.read){const s=document.createElement('span');s.className='vh mk';s.textContent=w('fdOpened');m.append(' ',s)}n.append(l)}})}
const clock=t=>{if(!t)return'';const z=x().when(new Date(t).toISOString().slice(0,19),S.lang==='hi'),d=x().when(new Date().toISOString().slice(0,19),S.lang==='hi');return z.split(', ')[0]===d.split(', ')[0]?z.split(', ')[1]:z};
/* a tile counts as seen after half of it was on screen for a second */
let eye=null;const eyeT=new Map();
function watchHome(){if(eye)eye.disconnect();eyeT.forEach(clearTimeout);eyeT.clear();if(!FX.rotation||!F.store||cur.rt.v!=='home'||!('IntersectionObserver'in window))return;const done=new Set();
 eye=new IntersectionObserver(L=>L.forEach(e=>{const id=+e.target.dataset.s,big=e.intersectionRatio>=.5||e.rootBounds&&e.intersectionRect.height>=e.rootBounds.height*.5;
  if(big&&!done.has(id)&&!eyeT.has(id))eyeT.set(id,setTimeout(()=>{eyeT.delete(id);if(document.hidden||cur.rt.v!=='home'||sheet)return;done.add(id);const was=F.rec(id).n>0;F.seen(id);hit('place',was)},1000));else if(!big&&eyeT.has(id)){clearTimeout(eyeT.get(id));eyeT.delete(id)}}),{threshold:[0,.25,.5,.75]});
 $$('.uc[data-s],.gp[data-s]',root).forEach(n=>{know(+n.dataset.s,+n.dataset.rv||0);eye.observe(n)})}

/* ---- how far a story was read, and where the reader stopped ---- */
let prog=0,progT=0;const parasN=()=>$$('.art [data-p]',root);
function keepPlace(){if(cur.rt.v!=='story')return;clearTimeout(progT);progT=0;const id=cur.rt.id,P=parasN();if(!P.length)return;if(FX.rotation&&F.store)F.progress(id,prog);let n=0;P.forEach((p,i)=>{if(p.getBoundingClientRect().top<innerHeight*.45)n=i});places.set(id,prog>=.9||scrollY<80?0:n,P.length+1,Date.now())}
function readOn(){if(!cur)return;if(cur.rt.v!=='story')return;const t=$('[data-art]',root);if(!t)return;prog=Math.max(prog,Math.min(1,Math.max(0,scrollY/Math.max(1,t.offsetTop+t.offsetHeight-innerHeight))));if(!progT)progT=setTimeout(keepPlace,900)}
function openStory(was){const id=cur.rt.id,a=$('.art',root);prog=0;if(!a)return;know(id,+a.dataset.rv||0);const s=F.by.get(id);if(a.dataset.rv)s.rev=+a.dataset.rv;F.opened(id);const c=cur,t=$('[data-art]',root);if(t&&t.offsetTop+t.offsetHeight<=innerHeight+80)setTimeout(()=>{if(cur===c&&!document.hidden){prog=1;keepPlace()}},6000)}
function resume(){if(cur.rt.v!=='story'||location.hash||scrollY>40)return;const P=parasN(),n=places.get(cur.rt.id,P.length+1);if(n>0&&P[n]&&P[n].getBoundingClientRect().top>innerHeight)note('rsm',{t:w('rsT'),f:()=>{P[n].isConnected&&P[n].scrollIntoView({block:'center',behavior:mot()==='full'?'smooth':'auto'})}})}

/* ---- one small line that floats. It covers nothing for long and moves nothing ---- */
let fl={};const RANK=['ntc','nab','rsm'];
function note(k,o){fl[k]=o;floD()}
function floD(){const k=RANK.find(z=>fl[z]),o=k&&fl[k],off=FX.freshness&&!navigator.onLine;const html=(o?k==='nab'?`<button class="nab" data-a="flo" data-x="nab">${esc(o.t)}</button>`:k==='ntc'?`<div class="ntc"><b>${esc(o.t)}</b><button class="tx" data-a="flo" data-x="ntc">${esc(w('aSee'))}</button><button class="ib" data-a="floX" data-x="ntc" aria-label="${esc(w('close'))}">×</button></div>`:`<div class="rsm"><button data-a="flo" data-x="rsm">${esc(o.t)}</button><button class="ib" data-a="floX" data-x="rsm" aria-label="${esc(w('close'))}">×</button></div>`:'')+(off?`<div class="ofc">${esc(w('oChip'))}</div>`:'');
 if(floH.dataset.h!==html){floH.innerHTML=html;floH.dataset.h=html;if(o||off){live.textContent=o?o.t:w('oChip')}}if(o)under()}
const live=document.createElement('div');live.className='vh';live.setAttribute('role','status');floH.after(live);
function under(){const b=$$('.top,.t0,.tb').map(n=>n.getBoundingClientRect()).filter(r=>r.height&&r.bottom>0&&r.top<200).map(r=>r.bottom);R.style.setProperty('--nwt',Math.round(Math.max(12,...b)+10)+'px')}
const floClear=()=>{fl={};floD()};

/* ---- is there a newer edition? One small file is asked for; the long ones only when it says so ----
   Checked when a page opens, every five minutes while it is visible, when the reader comes back to it, and when the connection returns. */
const WAIT={tick:3e5,back:6e4,online:0,open:0};let checked=Date.now(),newSite=false,checking=null,tries=0;
const edNow=()=>ED?ED.b:ED0;
const idle=()=>scrollY<40&&!sheet&&!busy()&&Date.now()-touched>3000;
const busy=()=>{const a=document.activeElement;return!!(tour&&tour.on)||!!(a&&a.matches&&a.matches('input,textarea,select'))};
function checkE(why){if(!cur||!FX.freshness||document.hidden||!navigator.onLine||checking||Date.now()-checked<Math.min(WAIT[why],tries?6e4*tries:1e9))return checking||Promise.resolve();checked=Date.now();
 return checking=look().then(()=>{tries=0;hit('ask',1)},()=>{hit('ask',0);tries=Math.min(5,tries+1);/* quiet: nothing on the page is wrong, and it is tried again */}).finally(()=>{checking=null})}
async function look(){const e=await J('/data/edition.json',{fresh:1,peek:1});if(!e||!e.b)throw new Error('edition');const had=edNow()||(Date.now()-(cur.at||bootAt)>3e4?'?':e.b);/* a page that was opened a while ago and does not know its edition is checked */ED=e;if(e.v&&q&&e.v!==q)newSite=true;edT();banner();if(e.b!==had){mem.clear();if(window.PakshSearch&&PakshSearch.reset)PakshSearch.reset();hit('edition')}if((cur.ed||had)!==e.b)await renew();cur.ed=e.b}
const edT=()=>{const n=$('[data-edt]',root),s=ms((cur.m&&cur.m.s)||($('.hm',root)||{dataset:{}}).dataset.e);if(n)n.textContent=s?w('edn').replace('{t}',clock(s)):''};
/* which of these stories are really gone? Asked one by one, so no list of withdrawn stories has to be published */
const goneOf=async L=>{const out=[];await Promise.all(L.map(async i=>{try{const r=await fetch('/data/events/'+i+'.json',{method:'HEAD',cache:'no-cache'});if(r.status===404||r.status===410){gone.add(i);out.push(i)}}catch(e){}}));return out};
async function renew(){const c=cur,v=c.rt.v;if(v==='home')return renewHome(c);if(v==='story')return renewStory(c);
 if(v==='err'||c.m&&c.m.html===undefined&&!c.m.rows)return;const ids=[...new Set($$('a[data-s]',root).map(n=>+n.dataset.s))].slice(0,60),G=await goneOf(ids);if(cur===c&&G.length)hold(()=>$$('a[data-s]',root).forEach(n=>G.includes(+n.dataset.s)&&(n.closest('li')||n).remove()))}
async function renewHome(c){const shown=onPage(),gs=gapsOn(),rvs=new Map($$('.hm [data-s]',root).map(n=>[+n.dataset.s,[n.dataset.rv||'',($('.hd',n)||n).textContent]])),j=await loadFeed({fresh:1});if(cur!==c)return;
 const miss=[...shown,...gs].filter(i=>!FD.rows.some(r=>r.i===i)),G=await goneOf(miss);if(cur!==c)return;miss.forEach(i=>{if(!G.includes(i))know(i,0)});
 if(!turns()||!F.m.f){/* the editorial order for everybody */const m=await J('/data/ui/home.json',{fresh:1});if(cur!==c)return;if(G.length||idle()){c.m=Object.assign({v:'home'},m);if(idle())draw();else{const keep=shown.filter(i=>!G.includes(i)),by=new Map(m.rows.map(r=>[r.i,r])),more=m.rows.filter(r=>!shown.includes(r.i));c.m.rows=shown.map(i=>G.includes(i)?more.shift():by.get(i)||rows.get(i)).filter(Boolean);if(c.m.rows.length>=keep.length)hold(draw)}}else if(m.rows.some(r=>!shown.includes(r.i)))note('nab',{t:w('upd'),f:()=>{refresh().then(()=>scrollTo(0,0))}});return}
 F.m.f.ids=shown.length?shown:F.m.f.ids;F.m.f.gaps=gs;let ids=shown,gaps=gs;if(G.length){gaps=gs.some(i=>G.includes(i))?F.gaps(gs.filter(i=>!G.includes(i)),true):gs;ids=F.repair([...shown],gaps)}
 if(idle()&&(F.waiting()||{}).kind==='new'){const r=F.refresh('ok');if(r.changed.length||G.length){paintHome(r,true);return}}
 const changed=G.length||FD.rows.some(r=>{const o=rvs.get(r.i);return o&&(String(r.rv||'')!==o[0])});
 if(changed){const v=F.done(ids,gaps,'same','',F.m.f,shown);ids.forEach(i=>{if(!rows.has(i)){const r=(c.m.rows||[]).find(z=>z.i===i);if(r)rows.set(i,r)}});if(ids.every(i=>rows.has(i)))paintHome(v,false)}
 const nw=F.waiting();if(nw&&nw.kind==='new')note('nab',{t:nW(nw.n),f:()=>ask()})}
const nW=n=>n===1?w('offerNew1'):w('offerNew').replace('{n}',n);
async function renewStory(c){const a=$('.art',root);if(!a)return;let j;try{j=await J(c.rt.api,{fresh:1,peek:1})}catch(e){if(cur===c&&(e.status===404||e.status===410)){gone.add(c.rt.id);withdraw(c)}return}
 if(cur!==c)return;const d=a.dataset,see=()=>refresh().then(()=>{const n=$('.cmn',root);if(n&&fl0==='ntc')n.scrollIntoView({block:'center'});prog=0;openStory()}),n=(j.sources||[]).length-(+d.rn||0);
 if(j.correction&&j.correction.at!==(d.ct||''))note('ntc',{t:w('aCor').replace('{t}',clock(ms(j.correction.at))),f:see});else if((j.rev||0)>(+d.rv||0))note('nab',{t:w('aUpd').replace('{t}',clock(ms(j.rev_at))),f:see});else if(n>0)note('nab',{t:n===1?w('aRep1'):w('aRep').replace('{n}',n),f:see})}
let fl0='';
function withdraw(c){mem.clear();floClear();closeSheet(1);delete places.m[c.rt.id];c.rt={v:'err'};c.m={code:'wd'};draw();scrollTo(0,0);focusT();hit('gone')}
/* the reader asked: the button at the end, the Home link at the top of the page, or pulling down. Resolves to what was found */
async function ask(quiet){if(asking)return{kind:'busy'};asking=1;const c=cur;let st=navigator.onLine?'ok':'offline';fl.nab=0;floD();try{if(st==='ok')try{const e=await J('/data/edition.json',{fresh:1,peek:1});ED=e;checked=Date.now();if(e.v&&q&&e.v!==q)newSite=true;await loadFeed({fresh:1})}catch(e){st=navigator.onLine?'fail':'offline'}
  if(cur!==c)return{kind:'none'};if(st!=='ok'){if(!quiet)toast(w(st));return{kind:st}}
  if(!turns()||!F.m.f){const was=onPage().join(),m=await J('/data/ui/home.json',{fresh:1});if(cur!==c)return{kind:'none'};c.m=Object.assign({v:'home'},m);c.ed=ED&&ED.b;const ch=m.rows.map(r=>r.i).join()!==was;if(ch){draw();scrollTo(0,0)}if(!quiet)toast(ch?w('tRef'):w('none').replace('{t}',clock(Date.now())));return{kind:ch?'updated':'none'}}
  const miss=[...onPage(),...gapsOn()].filter(i=>!FD.rows.some(r=>r.i===i));if(miss.length){const G=await goneOf(miss);miss.forEach(i=>{if(!G.includes(i))know(i,0)})}if(cur!==c)return{kind:'none'};
  const r=F.refresh('ok');c.ed=ED&&ED.b;if(r.changed.length||r.kind!=='none'){paintHome(r,true);if(!quiet)focusT()}edT();const say=r.kind==='none'?w('none').replace('{t}',clock(Date.now())):r.kind==='new'?nW(r.n):w(r.kind);if(!quiet)toast(say);hit('ask',r.kind);return{kind:r.kind,n:r.n,say}}finally{asking=0}}
/* the tab was away and is back */
async function back2(){if(!cur||!FX.freshness&&!FX.rotation)return;const c=cur,f=F.m.f,away=f?(Date.now()-f.left)/6e4:0;await checkE('back');if(cur!==c||c.rt.v!=='home'||!turns()||!f||away<15||sheet||busy())return;
 try{if(!FD)await loadFeed()}catch(e){return}if(cur!==c)return;shownOn();const r=F.arrive('resume',{reading:scrollY>40});if(r.mode!=='same'){if(r.ids.length>=Math.min(HOMEN,onPage().length))paintHome(r,true)}else if(r.offer&&r.offer.kind==='new')note('nab',{t:nW(r.offer.n),f:()=>ask()})}
/* stories on the page that have left the short list are still good: they keep their places until something better is due */
const shownOn=()=>{(cur.m.rows||[]).forEach(r=>{if(!rows.has(r.i))rows.set(r.i,r)});[...onPage(),...gapsOn()].forEach(i=>!gone.has(i)&&know(i,0))};
const leave=()=>{if(FX.rotation&&F.store&&cur&&cur.rt.v==='home')F.leave()};
['pointerdown','keydown','wheel','touchstart'].forEach(t=>addEventListener(t,()=>{touched=Date.now();inv.act()},{passive:true}));
if(FX.freshness){setInterval(()=>checkE('tick'),6e4);addEventListener('online',()=>{floD();checkE('online')});addEventListener('offline',floD)}
addEventListener('storage',e=>{if(e.key==='paksh:feed')F.m=F.load();if(e.key===INVITE.key)Object.assign(inv.m,new Invite({store:LS}).m)});
addEventListener('pageshow',e=>{if(e.persisted){F.m=F.load();checkE('back')}});

/* ---- pulling down at the top of the homepage, for a finger ---- */
if(FX.rotation&&'ontouchstart'in window){let st=null,y=0,run=0;const strip=document.createElement('div');strip.className='pl0';strip.setAttribute('aria-hidden','true');strip.innerHTML='<span class="pl1"></span><i class="pl2"></i>';document.body.append(strip);
 const size=(h,k,p)=>{y=h;const n=mot()==='none'&&h?56:h;strip.style.height=n+'px';root.style.transform=n?'translateY('+n+'px)':'';strip.classList.toggle('on',!!h);if(k){$('span',strip).textContent=k;$('i',strip).style.transform='scaleX('+Math.min(1,p)+')'}},
 move=e=>{if(!st||run)return;const t=e.touches[0],dy=t.clientY-st.y,dx=Math.abs(t.clientX-st.x);if(!y&&(dy<8||dx>dy||scrollY>0)){if(dy<-4||dx>12)end();return}e.cancelable&&e.preventDefault();const h=Math.max(0,Math.min(104,(dy-8)*.5));size(h,w(h>=56?'release':'pull'),h/56)},
 end=()=>{removeEventListener('touchmove',move);st=null;if(run)return;if(y>=56)go5();else size(0)},
 go5=async()=>{run=1;strip.classList.add('go');size(56,w('busy'),1);const r=await ask(1).catch(()=>({kind:'fail'}));size(56,r.say||w(r.kind==='busy'?'busy':r.kind==='none'?'none':r.kind).replace('{t}',clock(Date.now())),1);live.textContent=$('span',strip).textContent;await new Promise(k=>setTimeout(k,1400));size(0);strip.classList.remove('go');run=0};
 addEventListener('touchstart',e=>{if(cur&&cur.rt.v==='home'&&scrollY<=0&&!sheet&&!run&&e.touches.length===1&&!(e.target.closest&&e.target.closest('[data-rail],.qt'))){st={y:e.touches[0].clientY,x:e.touches[0].clientX};addEventListener('touchmove',move,{passive:false})}},{passive:true});addEventListener('touchend',end);addEventListener('touchcancel',()=>{y=0;end();size(0)})}

/* ---- installing ---- */
const standalone=()=>{try{return matchMedia('(display-mode: standalone)').matches||navigator.standalone===true}catch(e){return false}};
const plat=()=>platform({ua:navigator.userAgent,touch:navigator.maxTouchPoints,standalone:standalone(),prompt:!!inst,installed:inv.m.done});
let inst=null,insDone=false;addEventListener('beforeinstallprompt',e=>{e.preventDefault();inst=e;if(inv.m.done)inv.gone()});
addEventListener('appinstalled',()=>{inst=null;insDone=true;inv.yes();hit('installed');const n=$('.inb',root);if(n)hold(()=>n.remove());if(sheet==='inst')paint();else toast(w('apDone'))});
async function install(){const e=inst;if(!e){openSheet('inst');return}inst=null;try{await e.prompt();const c=await e.userChoice;hit('install',c&&c.outcome);if(c&&c.outcome==='accepted')inv.yes();else inv.no();if(sheet==='inst')paint()}catch(z){openSheet('inst')}}
/*ANA[*//* one question, once, after a second story was opened, below what is being read. Closing the page without an answer is a no for now */
setInterval(()=>{if(!cur||document.hidden||LSg('paksh-consent-count')||sess.get('paksh:cnt')||!['home','story'].includes(cur.rt.v)||visit().n<2||$('.inb',root)||sheet||busy()||Date.now()-scrolled<2000)return;const n=cur.rt.v==='home'?$$('.hm>.gs,.hm>.dev,.hm>.g3',root).find(n=>n.getBoundingClientRect().bottom>innerHeight+8):$('.art[data-sens]',root)?null:$('[data-aft]',root);if(!n||cur.rt.v==='story'&&n.getBoundingClientRect().top<innerHeight+8)return;n.insertAdjacentHTML(cur.rt.v==='home'?'afterend':'beforebegin',x().V.cnt());sess.set('paksh:cnt',1)},1000);
const cntAsk=y=>{const n=$('[data-consent]',root);consent('a',y);n&&hold(()=>n.remove());toast(w('cnOk'))};/*]ANA*/
/* the invitation: after half a minute of real reading, in a pause, and only where the reader has not yet been */
if(FX.install_invitation)setInterval(()=>{if(!cur||document.hidden)return;inv.second(document.hasFocus());if(inv.secs<INVITE.after||$('.inb',root)||!inv.allowed||!['home','story'].includes(cur.rt.v))return;const p=plat();
 const free=!sheet&&!busy()&&!RANK.some(k=>fl[k])&&!toastH.firstChild&&!R.classList.contains('has-ban')&&!R.classList.contains('quiet')&&!$('[data-consent]');if(!inv.ready({plat:p,free,still:(Date.now()-scrolled)/1e3}))return;
 const at=cur.rt.v==='home'?$$('.hm>.gs,.hm>.dev,.hm>.g3',root).map(n=>[n,'afterend',n.getBoundingClientRect().bottom]):$('.art[data-sens]',root)?[]:[$('[data-aft]',root)].filter(Boolean).map(n=>[n,'beforebegin',n.getBoundingClientRect().top]),z=at.find(a=>a[2]>innerHeight+8);if(!z)return;
 z[0].insertAdjacentHTML(z[1],x().V.inb(!/^(android|iphone|ipad|ios)/.test(p.id)));const n=$('.inb',root);if('IntersectionObserver'in window){const o=new IntersectionObserver(L=>{if(L.some(e=>e.isIntersecting)){o.disconnect();hit('invite')}},{threshold:.5});o.observe(n)}},1000);
