/* The browser side of both views. The page is already complete when this runs: it adds menus, saving, settings, moving
   between pages without a reload, and the way back to the same place. Focus and Wall differ only by a root class and a
   stylesheet. If anything here fails, every link still works as an ordinary link. */
(function(){'use strict';
const PK=window.__pk,R=document.documentElement,root=document.getElementById('root');if(!PK||!root)return;
const S=PK.s,X={en:views('en'),hi:views('hi')},x=()=>X[S.lang],w=k=>x().w(k),q=R.getAttribute('data-q')||'';
const $=(s,n)=>(n||document).querySelector(s),$$=(s,n)=>Array.from((n||document).querySelectorAll(s)),mot=()=>PK.mot(S.p),on=(t,f,o)=>document.addEventListener(t,f,o);
const sess={get(k){try{return JSON.parse(sessionStorage.getItem(k))}catch(e){return null}},set(k,v){try{sessionStorage.setItem(k,JSON.stringify(v))}catch(e){}}};
const put=()=>{try{localStorage.setItem(PK.K,JSON.stringify(PK.out(S)));return true}catch(e){return false}};
const LSg=k=>{try{return localStorage.getItem(k)||''}catch(e){return ''}},/*ACC[*/signed=()=>!!LSg('paksh-auth'),/*]ACC*//*NOANA[*/anl=()=>false/* counting is off: an old yes counts for nothing */ /*]NOANA*//*ANA[*//* a new question: an earlier yes was for Vercel's page counts only */anl=()=>LSg('paksh-consent-count')==='granted'/*]ANA*/;
const toastH=document.createElement('div');toastH.className='tst';toastH.setAttribute('role','status');const sheetH=document.createElement('div'),banH=document.createElement('div');banH.setAttribute('role','status');document.body.append(sheetH,toastH);
const load=(src)=>load[src]=load[src]||new Promise((ok,no)=>{const s=document.createElement('script');s.src=src+q;s.onload=ok;s.onerror=()=>{delete load[src];s.remove();no(new Error(src))};document.head.append(s)});
/*ACC[*/const account=()=>load('/static/ui/account.js').then(()=>window.PakshAccount);/*]ACC*/

/* ---- where we are ---- */
let cur=null,gen=0,sheet=null,from=null;
const newKey=()=>Date.now().toString(36)+Math.random().toString(36).slice(2,6);
const blank=()=>({open:{},rf:'all'});
const hist={};
/* data files: kept for five minutes, so going back is instant and nothing is asked for twice */
const mem=new Map();
function J(u,o){const m=mem.get(u);if(m&&!(o&&o.fresh)&&Date.now()-m.t<3e5)return m.p;const c=new AbortController(),t=setTimeout(()=>c.abort(),12000);
 const p=fetch(u,{signal:c.signal,cache:o&&o.fresh?'no-cache':'default'}).then(r=>{if(!r.ok){const e=new Error('HTTP '+r.status),z=/^\/data\/events\/(\d+)\.json$/.exec(u);e.status=r.status;if(z&&(r.status===404||r.status===410))lost4(z[1]);throw e}return r.json()}).finally(()=>clearTimeout(t));
 if(!(o&&o.peek)){mem.set(u,{t:Date.now(),p});p.catch(()=>mem.delete(u));if(mem.size>40)mem.delete(mem.keys().next().value)}return p}
/*ENGINE*/
const get=(rt,how)=>rt.v==='home'&&turns()&&F.m.f?loadFeed().then(()=>myHome(FD,how||'home')).catch(()=>null).then(m=>m||J(rt.api).then(j=>model(rt,j))):rt.api?J(rt.api).then(j=>model(rt,j)):Promise.resolve({v:rt.v});
async function modelFor(rt,search,how){const m=await get(rt,how);if(rt.v==='corr'){const s=new URLSearchParams(search),id=s.get('article_id')||'',i=['factual','missing','headline','wrong_entity','translation','source'].indexOf(s.get('issue'));m.about=s.get('publication')||'';if(s.has('kind'))m.kind=+s.get('kind');else if(i>=0)m.kind=i;
  if(/^\d{1,12}$/.test(id))m.pre=await J('/data/events/'+id+'.json').then(rowOf,()=>({i:+id,t:'',h:''}))}
 if(rt.v==='contact')m.mail=await J('/data/freshness.json').then(f=>Object.values(f.contacts||{}).filter(z=>/^\S+@\S+$/.test(z)),()=>[]);
 return m}

/* ---- drawing a page ---- */
const uiFor=()=>{const u=cur.ui;return Object.assign(u,{p:S.p,x:S.x,recent:S.recent,vary:F.m.on,mem:!!F.store,anl:anl(),adv:LSg('paksh-consent-ads')==='granted'/*ACC[*/,auth:signed()?u.auth||(JSON.parse(LSg('paksh-auth')||'{}').user||{}).email||'…':''/*]ACC*/})};
function draw(){unmountNav();sieve(cur.m);root.innerHTML=x().page(cur.rt.v,cur.m,cur.ui.n,uiFor());PK.apply(S,cur.rt.v,(sheet?'shut ':'')+(lastY>70?'sc-on':''));document.title=title(x(),cur.rt,cur.m);dress()}
/* what the shared HTML does not know: this reader's bookmarks, open parts, banners */
function dress(n){const D=n||root;if(lost.size)$$('img',D).forEach(i=>lost.has(i.src)&&bad(i));$$('[data-a=save]',D).forEach(b=>b.setAttribute('aria-pressed',S.saved.includes(+b.dataset.x)));
 marks(D);if(!n)watchHome();$$('[data-k]',D).forEach(k=>{const o=cur.ui.open[k.dataset.k];if(o!==undefined){k.classList.toggle('op',o);k.classList.toggle('cl',!o)}});expd(D);if(n)return;
 if(cur.ui.reps){const u=$('[data-reps]');u&&u.classList.add('all')}if(cur.ui.rf!=='all')filt(cur.ui.rf);
 if(cur.ui.dm)demo(true);tabs();banner();edT();enter()}
const isOpen=k=>k.classList.contains('op')||(!k.classList.contains('cl')&&k.dataset.d===S.x);
const expd=D=>$$('[data-k]',D).forEach(k=>{const b=$('[data-a=tog]',k);b&&b.setAttribute('aria-expanded',isOpen(k))});
let rail,drawer;
function dismissMenu(){
 if(drawer&&drawer.d.open){drawer.d.close();drawer.after()}
}
function unmountNav(){
 dismissMenu();
 if(rail){rail.keep();rail.stop()}
 rail=drawer=null;
}
function tabs(){
 const box=$('[data-sb]',root);
 if(!box)return;
 if(rail&&rail.box===box){rail.tools();rail.measure();return}
 unmountNav();
 let store=null;
 try{store=sessionStorage}catch(e){}
 const path=location.pathname+location.search;
 rail=new Rail(box,{store,motion:mot,always:()=>S.p.arr,page:()=>path});
 drawer=new Drawer($('#menu',root),{motion:mot});
}
function showMenu(button,e){
 e.preventDefault();
 const d=drawer.d,count=$('.c6',d);
 count.hidden=!S.saved.length;
 count.textContent=S.saved.length||'';
 $('[data-a=install]',d).hidden=!['steps','prompt'].includes(plat().way);
 drawer.open(button);
}

/* ---- movement ---- */
let vt=null;const unname=()=>$$('[data-vt]').forEach(n=>{n.style.viewTransitionName='';n.removeAttribute('data-vt')});
function morph(fn,pre){if(vt){try{vt.skipTransition()}catch(e){}}if(mot()!=='full'||!document.startViewTransition||document.hidden){fn();return}
 pre&&pre();try{const t=vt=document.startViewTransition(fn),f=()=>{if(vt===t)vt=null;unname()};t.finished.then(f,f);t.ready.catch(()=>{});t.updateCallbackDone.catch(()=>{})}catch(e){fn()}}
function nameTile(id){const s=$$('[data-s="'+id+'"]').find(z=>{const r=z.getBoundingClientRect();return r.height>0&&r.bottom>0&&r.top<innerHeight}),i=s&&$('[data-i]',s);if(i){i.style.viewTransitionName='px-i';i.setAttribute('data-vt','1')}}
/* keep the nearest paragraph or story where it is while the layout around it changes */
let pin=0;
function hold(fn,fade){const A=scrollY>40?$$('[data-p],a[data-s]',root).find(z=>{const r=z.getBoundingClientRect();return r.height>0&&r.bottom>110}):null,k=A&&(A.dataset.p?'[data-p="'+A.dataset.p+'"]':'a[data-s="'+A.dataset.s+'"]'),t=A?A.getBoundingClientRect().top:0,tall=A?A.getBoundingClientRect().height:0,same=A&&$$(k).indexOf(A);
 const fix=()=>{if(k){const L=$$(k),B=L[same]&&L[same].getBoundingClientRect().height>0?L[same]:L.find(z=>z.getBoundingClientRect().height>0);if(B)scrollBy(0,B.getBoundingClientRect().top-(Math.abs(B.getBoundingClientRect().height-tall)<2?t:Math.max(-60,t))/* as tall as before: exactly where it was */)}tabs()};fn();fix();/* the other stylesheet or a typeface can take effect some frames later: hold the place until 0.8 s after it has, or until the reader moves */
 if(k){const g=cur,me=++pin,cap=Date.now()+6000,on=()=>getComputedStyle(R).getPropertyValue('--uf').includes(S.x==='D'?'Bricolage':'Schibsted'),off=()=>{if(me===pin)pin++},E=['wheel','touchstart','keydown','pointerdown'];E.forEach(e=>addEventListener(e,off,{passive:true,once:true}));let end=0;const f=()=>{const n=Date.now();if(!end&&(!fade||on()))end=n+800;if(me!==pin||cur!==g||n>(end||cap)){E.forEach(e=>removeEventListener(e,off));return}fix();requestAnimationFrame(f)};requestAnimationFrame(f)}
 /* a plain fade: WebKit crashes when a stylesheet is swapped inside a View Transition */if(fade&&mot()==='full'&&root.animate)root.animate([{opacity:0},{opacity:1}],200)}
/* the paragraph or story at the top of the screen and its height there: a number of pixels alone is wrong as soon as a typeface arrives late or something above has changed */
const mark=()=>{const A=scrollY>40?$$('[data-p],a[data-s]',root).find(z=>{const r=z.getBoundingClientRect();return r.height>0&&r.bottom>110}):null;return A?[A.dataset.p?'p':'s',A.dataset.p||A.dataset.s,Math.round(A.getBoundingClientRect().top)]:0};
const snap=()=>{if(!cur)return;const ae=document.activeElement,r={};$$('[data-rail]').forEach(n=>r[n.dataset.rail]=n.scrollLeft);cur.y=scrollY;cur.at=mark();cur.r=r;cur.f=ae&&root.contains(ae)?ae.getAttribute('href')||'':'';const u=cur.ui;sess.set('paksh:h:'+cur.k,{y:cur.y,at:cur.at,r,f:cur.f,ui:{open:u.open,rf:u.rf,n:u.n,reps:u.reps,q:u.q,pq:u.pq,pf:u.pf,sn:u.sn,dm:u.dm,hm:u.hm}})};
const place=s=>{for(const k in s.r||{}){const r=$('[data-rail="'+k+'"]');if(r)r.scrollLeft=s.r[k]}scrollTo(0,s.y||0);R.classList.remove('sc-hid');
 const m=s.at;if(m&&/^[ps]$/.test(m[0])&&/^[\w-]+$/.test(m[1])){const d=$$((m[0]==='p'?'[data-p="':'a[data-s="')+m[1]+'"]',root).filter(z=>z.getBoundingClientRect().height>0).map(z=>z.getBoundingClientRect().top-m[2]).sort((a,b)=>Math.abs(a)-Math.abs(b))[0];if(d&&Math.abs(d)<600)scrollBy(0,d)}};
const focusT=()=>{const h=$('[data-focus]',root);h&&h.focus({preventScroll:true})};

/* ---- going somewhere ---- */
async function go(href,o){o=o||{};const u=new URL(href,location.href),rt=route(u.pathname);/* a newer version of the site is taken with the next page */if(!rt||u.origin!==location.origin||newSite){location.assign(href);return}
 const me=++gen,ed0=edNow();R.setAttribute('aria-busy','true');let m;
 try{m=await modelFor(rt,u.search)}catch(e){if(me!==gen)return;R.removeAttribute('aria-busy');if(e.status||navigator.onLine)location.assign(href);else{banner();toast(w('offl'))}return}
 if(me!==gen)return;R.removeAttribute('aria-busy');away1();snap();hist[cur.k]=cur;const i=(history.state&&history.state.i||0)+1,k=newKey(),was=cur;
 if(u.hash===HT)u.hash='';history.pushState({k,i},'',u.pathname+u.search+u.hash);cur={k,rt,m,ui:blank(),y:0,ed:rt.v==='home'&&m.b||ed0,at:Date.now()};if(rt.v==='search')cur.ui.q=u.searchParams.get('q')||'';
 morph(()=>{closeSheet(1);draw();scrollTo(0,0);R.classList.remove('sc-hid','sc-on');focusT();if(u.hash)jump(u.hash.slice(1));seen(was)},()=>rt.v==='story'&&was&&nameTile(rt.id));if(ED&&ed0&&ed0!==ED.b)checkE('open')}
async function restore(st){const me=++gen,was=cur,ed0=edNow();let c=st&&hist[st.k];const rt=route(location.pathname);if(!rt){location.reload();return}
 if(!c){const s=st&&sess.get('paksh:h:'+st.k)||{};c={k:st&&st.k||newKey(),rt,ui:Object.assign(blank(),s.ui),y:s.y||0,r:s.r,f:s.f};if(!st)history.replaceState({k:c.k,i:0},'')}
 if(!c.m||c.m.html){try{c.m=await modelFor(rt,location.search,'back');c.ed=rt.v==='home'?'?'/* the page as it was left: still to be compared */:ed0;c.at=Date.now()}catch(e){if(me===gen)location.reload();return}if(c.ui.n)await fill(c,c.ui.n).catch(()=>{})}
 if(me!==gen)return;away1();if(was)hist[was.k]=was;/* a page kept in memory never shows a story that is known to be gone */if(c.rt.v==='story'&&gone.has(c.rt.id)){c.rt={v:'err'};c.m={code:'na'}}/* an offer the reader walked away from is made again */if(c.due){c.due=0;c.ed='?'}touched=Date.now();/* going back is something the reader does: nothing is exchanged under them */cur=c;const id=was&&was.rt.v==='story'?was.rt.id:0;
 morph(()=>{closeSheet(1);draw();place(c);if(id&&c.rt.v!=='story')nameTile(id);const vis=$$('a[href]',root).filter(z=>z.offsetParent&&(c.f?z.getAttribute('href')===c.f:id&&z.dataset.s==id)),t=vis.find(z=>{const r=z.getBoundingClientRect();return r.top>=-200&&r.top<innerHeight})||vis[0];t?t.focus({preventScroll:true}):focusT();seen(was,1)});if(FX.freshness&&ED&&c.ed!==ED.b)checkE('open')}
/* leaving a page: what was read is written down */
const away1=()=>{if(cur.rt.v==='home')leave();else keepPlace();floClear()};
function back(){const i=history.state&&history.state.i||0;if(i>0||history.length>1&&document.referrer.startsWith(location.origin+'/'))history.back();else go('/')}
const jump=id=>{const n=document.getElementById(id);if(!n)return;const k=n.closest('[data-k]');if(k&&!isOpen(k)){k.classList.add('op');cur.ui.open[k.dataset.k]=true;expd(root)}n.scrollIntoView({block:'start'})};
window.addEventListener('popstate',e=>{if(!e.state&&location.hash)return;snapOnly();restore(e.state)});
const snapOnly=()=>{if(cur){const y=lastY;snap();cur.y=y;hist[cur.k]=cur}};let lastY=0;/* read at the start, after the first drawing: asking here would lay the page out too early */

/* ---- lists: 24 more at a time, kept when the reader comes back ---- */
async function fill(c,n){const m=c.m,L=m.rows;if(!L||!m.src)return;m.at=m.at||0;const have=new Set(L.map(r=>r.i));while(L.length<n&&m.at<m.src.length){const j=await J(m.src[m.at]);m.at++;(j.rows||j).forEach(r=>{if(!have.has(r.i)&&!gone.has(r.i)){have.add(r.i);L.push(r)}})}}
async function more(k,b){const m=cur.m,V=x(),c=cur;b.disabled=true;let html='',box,done=false,n;
 try{if(!m.rows&&!m.left)Object.assign(m,await get(cur.rt));
  if(k==='home'){const s=new Set([...onPage(),...gapsOn()]),a=turns()&&FD?(shownOn(),(cur.ui.hm||F.more([...s],24).ids).map(i=>rows.get(i)).filter(Boolean)):(await J('/data/ui/home-more.json')).rows,z=a.filter(r=>!s.has(r.i)&&!gone.has(r.i)).slice(0,24);if(turns()&&FD)cur.ui.hm=z.map(r=>r.i);box=$('[data-list=home]');html=z.map((r,i)=>V.uc(r,i+1)).join('');done=true;cur.ui.home=1}
  else if(k==='gaps'||k==='lim'){n=cur.ui[k]=(cur.ui[k]||4)+8;if(!m.full){const a=await J('/data/ui/gaps-all.json');m.left=a.left;m.right=a.right;m.lim=a.lim;m.full=1;sieve(m)}
   if(k==='lim'){box=$('[data-list=lim]');html=m.lim.slice(n-8,n).map(V.lim).join('');done=n>=m.lim.length}else{[m.left,m.right].forEach((L,s)=>{const g=$('[data-list=g'+s+']');add(g,L.slice(n-8,n).map((r,i)=>V.gtile(r,n-8+i,s)).join(''),s===0)});done=n>=Math.max(m.left.length,m.right.length)}}
  else if(k==='lines'){n=cur.ui.n=(cur.ui.n||12)+12;box=$('[data-list=lines]');html=m.rows.slice(n-12,n).map((r,i)=>V.dv(r,n-12+i)).join('');done=n>=m.rows.length}
  else{const o=cur.ui.n||24;n=o+24;await fill(cur,n);box=$('[data-list=list]');html=m.rows.slice(o,n).map((r,i)=>V.tile(r,o+i)).join('');cur.ui.n=Math.min(n,m.rows.length);done=m.rows.length<=n&&(!m.src||m.at>=m.src.length)}
 }catch(e){if(c===cur){b.disabled=false;toast(w('moreF'),w('retry'),()=>more(k,b))}return}
 if(c!==cur)return;if(box){add(box,html,true);marks(box);watchHome()}const e=b.closest('[data-more]');b.disabled=false;if(done){if(k==='gaps'||k==='lim')e.remove();else e.innerHTML='<p>'+w('end')+'</p>'}}
function add(box,html,foc){const n=box.children.length;box.insertAdjacentHTML('beforeend',html);if(foc&&box.children[n])box.children[n].focus({preventScroll:true})}

/* ---- messages ---- */
let tt,tf;function toast(t,a,f){clearTimeout(tt);tf=f;toastH.innerHTML=x().V.toast(t,a);toastH.lang=S.lang;tt=setTimeout(untoast,8000)}const untoast=()=>{clearTimeout(tt);if(toastH.contains(document.activeElement))focusT();toastH.innerHTML=''};
let fresh='';/* what a quiet background check found */
function banner(){if(!cur)return;let b=null;if(!navigator.onLine&&!FX.freshness)b=[w('offl'),w('offlX')];else if(fresh==='new')b=[w('upd'),'',w('refresh'),'fresh'];else if(S.lang==='hi'&&cur.rt.v==='story'&&cur.m&&cur.m.title&&!cur.m.summary_hi)b=[w('nohi'),w('nohiX'),w('readEn'),'lang'];else if(FX.freshness?cur.rt.v==='home'&&ED&&isLate(ms(ED.c),Date.now()):fresh==='old'&&cur.rt.v==='home')b=FX.freshness?[w('ednLate').replace('{t}',clock(ms(ED.s))),'']:[w('stale2'),w('staleX')];else if(S.no&&!S.nd&&cur.rt.v==='settings')b=[w('tPrefFail'),''];
 banH.className=b?'ban':'';const h=b?x().V.ban(b[0],b[1],b[2],b[3]):'';if(banH.innerHTML!==h)banH.innerHTML=h;const t=$('.top',root);if(b&&t)t.after(banH);else banH.remove();R.classList.toggle('has-ban',!!b)}

/* ---- sheets ---- */
const wa=e=>'https://wa.me/?text='+encodeURIComponent(x().story(e).t+' https://paksh.news/story/'+e.id);
function paint(){if(!sheet)return;const m=cur.m||{},st=cur.rt.v==='story'&&m.title?x().story(m):null;if(sheet==='share'&&NEWSHARE&&!SH)shStart();sheetH.innerHTML=x().V.sheet(sheet,{plat:plat(),insDone,saved:S.saved.length,sh:sheet==='share'&&NEWSHARE?shOpts():null,v:cur.rt.v,p:S.p,x:S.x,ao:cur.ui.ao,gapPage:cur.rt.v==='gaps'||cur.rt.v==='home',gap:st&&st.g>=0,link:'https://paksh.news/story/'+cur.rt.id,wa:st?wa(m):'https://wa.me/?text='+encodeURIComponent('https://paksh.news/story/'+cur.rt.id),native:!!navigator.share})}
function openSheet(k){if(!sheet)from=document.activeElement;sheet=k;SH=null;if(k==='view'){warm().catch(()=>{});track('Selector opened')}paint();R.classList.add('shut');root.inert=true;const first=()=>{const s=$('.sheet',sheetH),f=s&&($('[data-first]',s)||$('.sx',s));f&&f.focus({preventScroll:true})};first();if((k==='share')&&!(cur.m&&cur.m.title))need().then(()=>{if(sheet!==k)return;const a=document.activeElement,h=a&&a.hasAttribute('data-first');repaint();if(h||!sheetH.contains(document.activeElement))first()}).catch(()=>{})}
function closeSheet(q){if(!sheet)return;sheet=null;SH=null;sheetH.innerHTML='';root.inert=false;R.classList.remove('shut');const f=from;from=null;if(!q&&f&&f.isConnected)f.focus({preventScroll:true})}
/* the page came as HTML; its data is fetched only when something needs it */
const need=()=>{const c=cur;return c.m&&!c.m.html?Promise.resolve(c.m):modelFor(c.rt,location.search).then(async m=>{c.m=m;if(c.ui.n)await fill(c,c.ui.n);return m})};

/* ---- reading settings, view, language ---- */
const re=()=>PK.apply(S,cur.rt.v,['sc-on','sc-hid','shut','has-ban'].filter(c=>R.classList.contains(c)).join(' '));
function repaint(sel){const a=document.activeElement,id=sel||(a&&a.dataset&&a.dataset.a?'[data-a="'+a.dataset.a+'"]'+(a.dataset.x?'[data-x="'+a.dataset.x+'"]':'')+(a.dataset.v!==undefined?'[data-v="'+a.dataset.v+'"]':''):''),b=$('.shb',sheetH),y=b?b.scrollTop:0,inS=!!sheet;if(sheet)paint();else if(cur.rt.v==='settings'){const t=document.createElement('div');t.innerHTML=x().page('settings',cur.m,0,uiFor());$('main',root).replaceWith($('main',t))}const nb=$('.shb',sheetH);if(nb)nb.scrollTop=y;if(id){const n=$(id,inS?sheetH:root);n&&!n.disabled?n.focus({preventScroll:true}):n&&$('.zn')&&$('[data-a=size]:not(:disabled)').focus({preventScroll:true})}}
function pref(k,v){S.p[k]=v;hold(()=>{re();repaint()});if(!put())toast(w('tPrefFail'))}
const sheets=()=>{const a=$('#vcss');if(a&&!a.dataset.v)a.dataset.v=S0;$$('link[data-v]').forEach(l=>l.media=l.dataset.v===S.x?'all':'not all')},S0=S.x;/* each file holds one whole view, so only one is ever in force */
const css=v=>v==='D'?'/static/ui/wall.css':'/static/ui/focus.css',ready={[S.x]:Promise.resolve()};
/* the other view's stylesheet and typeface are fetched when the chooser opens, and it is shown only once they are here */
function warm(){const o=S.x==='A'?'D':'A';return sheetOf(o)}
function sheetOf(v){return ready[v]=ready[v]||new Promise((ok,no)=>{const l=document.createElement('link');l.rel='stylesheet';l.media='not all';l.dataset.v=v;l.href=css(v)+q;l.onload=()=>{const f=v==='D'?"800 20px 'Bricolage Grotesque'":"700 20px 'Schibsted Grotesk'";Promise.race([document.fonts?document.fonts.load(f,'Paksh').catch(()=>{}):0,new Promise(r=>setTimeout(r,1500))]).then(ok)};l.onerror=()=>{delete ready[v];l.remove();no(new Error('css'))};document.head.append(l)})}
async function setX(v,undo){if(v===S.x){if(!S.c){S.c=v;put()}return}const was=S.x,slow=setTimeout(()=>toast(w('loadS')),400);/* a slow line: say that it is coming */try{await sheetOf(v);clearTimeout(slow)}catch(e){clearTimeout(slow);toast(w('refF'),w('retry'),()=>setX(v));return}
 S.x=v;S.c=v;const ok=put();hit('view');track(undo?'Previous view restored':tried===v?'Previous view restored':'Other view selected');tried=was;const vs=visit();vs.c=1;sess.set('paksh:visit',vs);if(anl())try{localStorage.setItem('paksh-vp',v)}catch(e){}
 hold(()=>{sheets();re();expd(root);repaint('[data-a=view][data-x="'+v+'"]')},true);toast(ok?w('vt'+v):w('tPrefFail'),w('undo'),()=>setX(was,1))}
let tried='';
async function setLang(l){const c=cur;l=l||(S.lang==='hi'?'en':'hi');try{await need()}catch(e){toast(w('refF'),w('retry'),()=>setLang(l));return}if(l==='hi'&&document.fonts){const f={def:'Anek Devanagari',clear:'Noto Sans Devanagari',serif:'Noto Serif Devanagari'}[S.p.font];/* its typeface first, or the page is laid out twice */await Promise.race([document.fonts.load("400 16px '"+f+"'",'अ').catch(()=>{}),new Promise(r=>setTimeout(r,1200))])}
 if(c!==cur)return;S.lang=l;hit('lang');try{localStorage.setItem('paksh-lang',l)}catch(e){}const ok=put();
 if(/[?&]lang=/.test(location.search)){const u=new URL(location.href);u.searchParams.delete('lang');history.replaceState(history.state,'',u.pathname+u.search+u.hash)}
 keepText();hold(()=>{draw();if(sheet)paint()});const b=$('[data-a=lang]',sheet?sheetH:root);b&&b.focus({preventScroll:true});if(!ok)toast(w('tPrefFail'))}

/* ---- saving ---- */
async function save(id){const had=S.saved.includes(id),prev=S.saved;const set=(l,add)=>{S.saved=l;const ok=put();S.nsave=!ok;$$('[data-a=save][data-x="'+id+'"]').forEach(b=>b.setAttribute('aria-pressed',l.includes(id)));if(cur.rt.v==='saved')savedPage();/*ACC[*/if(signed())account().then(a=>add?J('/data/events/'+id+'.json').then(a.save):a.unsave(id)).catch(()=>{});/*]ACC*/return ok};
 const ok=set(had?prev.filter(i=>i!==id):[id,...prev],!had);track(had?'Save removed':'Saved');toast(had?w('tUnsaved'):ok?w('tSaved'):w('tSaveFail'),w('undo'),()=>set(prev,had))}
/*ACC[*/let accL=null;/*]ACC*/
async function savedPage(){const c=cur,ids=S.saved.slice(),R0=[];const fetchRow=i=>J('/data/events/'+i+'.json').then(rowOf,e=>e.status===404||e.status===410?{i,gone:1}:{i,off:1,t:'paksh.news/story/'+i}).then(r=>{if(!r.gone&&!r.off){know(i,r.rv,'live');const t=F.state(i);if(t.updated)r.m=w('upd1');else if(t.read)r.m=w('fdRead');else if(t.opened&&t.part>.1){r.m=w('svPart').replace('{n}',Math.round(t.part*100));r.q5=t.part}}return r});
 const show=wait=>{if(cur!==c)return;const f=document.activeElement,y=scrollY,foc=f&&f.dataset&&f.closest('.svl')&&Array.from($$('.svl button')).indexOf(f);cur.m={v:'saved',bad:!!S.nsave||!LS,rows:R0.filter(Boolean),wait/*ACC[*/,acc:accL&&accL.filter(r=>!ids.includes(r.i))/*]ACC*/};const t=document.createElement('div');t.innerHTML=x().page('saved',cur.m);$('main',root).replaceWith($('main',t));scrollTo(0,y);if(foc>=0){const b=$$('.svl button');(b[Math.min(foc,b.length-1)]||$('[data-focus]')).focus({preventScroll:true})}};
 for(let i=0;i<ids.length;i+=12)R0.push(...await Promise.all(ids.slice(i,i+12).map(fetchRow)));show(false);
 /*ACC[*/if(signed()&&!accL)try{const a=await account(),l=await a.saved();accL=await Promise.all(l.slice(0,60).map(r=>fetchRow(+r.story_id)));show(false)}catch(e){if(e.expired){cur.ui.exp=1;toast(w('expX'),w('signin'),()=>location.assign('/login'))}else toast(w('noAcc'))}/*]ACC*/}

/* ---- sharing ---- */
/* Everything offered here is a finished file. What a story has no file for is not shown. Nothing about the story, the app or the message is measured. */
const wide900=matchMedia('(min-width:900px)');let SH=null;
const shStart=()=>{SH={tab:'link',size:'pt',ok:{},note:'',err:0,sel:0,redo:0,load:0,fail:0};J('/data/ui/share.json').then(o=>{if(SH&&!SH.home){SH.home=o.home;SH.ha=o.alt;shDraw()}}).catch(()=>{})};
function shOpts(){const m=cur.m&&cur.m.title?cur.m:{},s=m.share||{},hi=S.lang==='hi',d=(s.dl||{})[S.lang]||{},st=m.title?x().story(m):null,t=st?st.t:document.title.replace(/ \| [^|]*$/,''),u=link(),og=s.og&&s.og[0]==='/'?s.og:'';
 const img={sq:d.sq,pt:d.pt,og:hi?d.og:og},sizes=[['sq','shSq'],['pt','shPt'],['og','shOg']].filter(z=>img[z[0]]),tabs=[['link','shLink'],...(sizes.length?[['image','shImage']]:[]),...(d.st?[['status','shStatus']]:[]),...(d.cmp?[['comp','shComp']]:[])];
 if(!tabs.some(z=>z[0]===SH.tab))SH.tab='link';if(sizes.length&&!img[SH.size])SH.size=sizes[0][0];
 const src=SH.tab==='link'?og||SH.home||'/static/og-home.jpg':SH.tab==='status'?d.st:SH.tab==='comp'?d.cmp:img[SH.size],n=st?st.p:0,g=st&&st.g>=0?w(st.g===0?'left':'right'):'';
 const say=!st||s.s||n<2?'':g?(hi?`${n} में कोई ${g} प्रकाशन नहीं मिला। इससे कारण पता नहीं चलता।`:`No ${g} publication found among ${n}. This does not show why.`):hi?`पक्ष पर ${n} प्रकाशनों की कवरेज एक साथ पढ़ें।`:`Read the story across ${n} publications on Paksh.`;
 const alt=!st?w('shAlt'):SH.tab==='link'&&!og?SH.ha||w('shAlt'):`${t}${/[.?!।]$/.test(t)?'':hi?'।':'.'} ${pubsT(n)}`;
 return Object.assign({},SH,{t,link:u,img:src,alt,sizes,tabs,desk:wide900.matches,native:!!navigator.share,files:shFiles(),wa:'https://wa.me/?text='+encodeURIComponent([t,say,u].filter(Boolean).join('\n\n')),name:'paksh-'+cur.rt.id+'-'+(SH.tab==='comp'?'comparison':SH.tab==='status'?'status':SH.size==='pt'?'portrait':SH.size==='sq'?'square':'wide')+(hi?'-hi':'')+'.jpg'})}
const pubsT=n=>S.lang==='hi'?n+' प्रकाशन':n+' publication'+(n===1?'':'s');
let canF;const shFiles=()=>{if(canF===undefined)try{canF=!!(navigator.share&&navigator.canShare&&navigator.canShare({files:[new File(['x'],'x.jpg',{type:'image/jpeg'})]}))}catch(e){canF=false}return canF};
/* only the parts that changed are drawn again: the sheet does not jump, the focus stays, and a message is read out once */
function shDraw(){if(sheet!=='share'||!NEWSHARE)return;const a=document.activeElement,k=a&&sheetH.contains(a)&&a.dataset.a?'[data-a="'+a.dataset.a+'"]'+(a.dataset.x?'[data-x="'+a.dataset.x+'"]':''):'',p=x().V.shareB(shOpts());
 for(const n in p){const b=$('[data-sh='+n+']',sheetH);if(b&&b.dataset.h!==p[n]){b.innerHTML=p[n];b.dataset.h=p[n]}}if(k&&!sheetH.contains(document.activeElement)){const z=$(k,sheetH)||$('[role=radio][aria-checked=true]',sheetH);z&&z.focus({preventScroll:true})}}
const shSay=(k,o)=>{if(SH){Object.assign(SH,{note:k,err:0,sel:0,redo:0},o);shDraw()}};
/* the picture is fetched before the reader taps Share or Download, because a browser may refuse sharing after a wait */
function shGo(tab,size){if(tab)SH.tab=tab;if(size)SH.size=size;Object.assign(SH,{note:'',err:0,sel:0,redo:0,load:0,fail:0});const me=SH,o=shOpts();if(SH.tab==='link'||SH.ok[o.img]){shDraw();return}SH.load=1;shDraw();
 const c=new AbortController(),t=setTimeout(()=>c.abort(),20000),here=()=>me===SH&&shOpts().img===o.img;fetch(o.img,{signal:c.signal}).then(r=>{if(!r.ok||!/^image\//.test(r.headers.get('content-type')||''))throw 0;return r.blob()}).then(b=>{me.ok[o.img]=b;if(here()){SH.load=0;shDraw()}}).catch(()=>{if(here()){SH.load=0;SH.fail=1;shDraw()}}).finally(()=>clearTimeout(t))}
function shCopy(){const no=()=>{shSay(w('shNoCopy'),{err:1,sel:1});const n=$('.slk',sheetH);if(n)getSelection().selectAllChildren(n)};try{navigator.clipboard.writeText(link()).then(()=>{shSay(w('shCopied'));track('Shared')},no)}catch(e){no()}}
function shNative(b){const o=shOpts(),d={title:o.t,url:o.link};if(b.dataset.x==='img'){const f=SH.ok[o.img];if(!f)return;d.files=[new File([f],o.name,{type:'image/jpeg'})];delete d.url;d.text=o.link}let p;try{p=navigator.share(d)}catch(e){p=Promise.reject(e)}
 p.then(()=>{shSay(w('shPassed'));track('Shared');hit('sent')},e=>shSay(e&&e.name==='AbortError'?'':w('shNoShare'),{err:!(e&&e.name==='AbortError')}))}
function shDown(){try{const o=shOpts(),f=SH.ok[o.img];if(!f)throw 0;const a=document.createElement('a'),u=URL.createObjectURL(f);a.href=u;a.download=o.name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),9000);shSay(w('shStarted'));track('Shared')}catch(e){shSay(w('shDlF'),{err:1,redo:1})}}
wide900.addEventListener&&wide900.addEventListener('change',shDraw);
const link=()=>'https://paksh.news/story/'+cur.rt.id;
function copy(){const no=()=>{toast(w('tCopyFail'));const n=$('.shl');if(n)getSelection().selectAllChildren(n)};try{navigator.clipboard.writeText(link()).then(()=>{toast(w('tCopied'));track('Shared')},no)}catch(e){no()}}
async function card(){try{const v=x().story(await need()),A=S.x==='A',F=A?"'Schibsted Grotesk','Anek Devanagari',sans-serif":"'Bricolage Grotesque','Anek Devanagari',sans-serif",c=document.createElement('canvas');c.width=1080;c.height=1350;const g=c.getContext('2d'),fg=A?'#fff':'#14121F';if(document.fonts)await Promise.all([document.fonts.load('800 64px '+F,v.t),document.fonts.load('700 74px '+F,v.t)]).catch(()=>{});
 g.fillStyle=A?'#141B20':'#fff';g.fillRect(0,0,1080,1350);g.fillStyle=fg;g.font='800 64px '+F;g.fillText(w('paksh'),72,120);let z=74,L;do{g.font='700 '+z+'px '+F;L=[];let l='';v.t.split(' ').forEach(t=>{if(l&&g.measureText(l+t).width>930){L.push(l);l=''}l+=t+' '});L.push(l);z-=6}while(L.length*z*1.2>520&&z>36);z+=6;L.forEach((l,i)=>g.fillText(l,72,250+i*z*1.19));
 const C=A?['#9FBAC9','#F0B48F','#DDA0A0']:['#3A36B8','#B6D9F2','#FFC629'],I=A?['#101A20','#24140B','#260F12']:['#fff','#0E2233','#1D1605'];v.sides.forEach((s,i)=>{const X=72+i*318;if(!s.n){g.strokeStyle=fg;g.lineWidth=4;g.strokeRect(X,800,300,330);g.fillStyle=fg}else{g.fillStyle=C[i];g.fillRect(X,800,300,330);g.fillStyle=I[i]}g.font='800 130px '+F;g.fillText(s.n,X+24,940);g.font='700 40px '+F;g.fillText(s.name,X+24,1090,260)});
 g.fillStyle=fg;g.font='500 34px '+F;g.fillText('paksh.news/story/'+v.id,72,1240);c.toBlob(b=>{if(!b){toast(w('cardF'));return}const a=document.createElement('a'),u=URL.createObjectURL(b);a.href=u;a.download='paksh-'+v.id+'.png';a.click();setTimeout(()=>URL.revokeObjectURL(u),9000);track('Shared')})}catch(e){toast(w('cardF'))}}

/* ---- story page: what comes after the story, comparison controls ---- */
async function after(){const box=$('[data-aft]');if(!box)return;const c=cur,id=c.rt.id;try{const m=await need(),k=m.topic||'General';const[a,h]=await Promise.all([J('/data/ui/topic-'+slug(k)+'.json').catch(()=>({rows:[]})),J('/data/ui/home.json').catch(()=>({rows:[]}))]);if(cur!==c)return;
  const sl=new Set(((m.storyline||{}).events||[]).map(e=>e.id)),rel=a.rows.filter(r=>r.i!==id&&!gone.has(r.i)).sort((p,z)=>sl.has(z.i)-sl.has(p.i)).slice(0,6),R1=h.rows,i=R1.findIndex(r=>r.i===id),free=r=>r&&r.i!==id&&!gone.has(r.i)&&!rel.some(z=>z.i===r.i)&&!sl.has(r.i),own=turns()&&FD&&rows.get(F.next(id)),nx=free(own)?Object.assign({},own):R1.slice(i+1).concat(R1).find(free);if(nx)nx.nx=1;box.innerHTML=x().V.aft(rel,nx);dress(box)}catch(e){}
 /*ACC[*/if(signed())account().then(async a=>{const m=await need();if(cur!==c)return;a.read(m,SIDES.map(s=>(m.lean_counts||{})[s]||0));const f=await a.follows(id).catch(()=>null),cr=$('.cr',root);if(f===null||cur!==c||!cr||$('[data-a=follow]',cr))return;const b=document.createElement('button');b.className='og';b.dataset.a='follow';b.setAttribute('aria-pressed',f);b.textContent=w(f?'following':'follow');cr.append(' ',b)}).catch(()=>{});/*]ACC*/}
/*ACC[*//* a signed-in reader can follow a topic, as before */
function topicF(){const c=cur,k=c.rt.topic;if(!k||!signed())return;account().then(a=>a.followsT(k)).then(f=>{const h1=$('[data-focus]',root);if(cur!==c||!h1||$('[data-a=followT]',root))return;const b=document.createElement('button');b.className='og';b.dataset.a='followT';b.setAttribute('aria-pressed',f);b.textContent=w(f?'following':'followT');h1.after(b)}).catch(()=>{})}/*]ACC*/
function filt(k){cur.ui.rf=k;const u=$('[data-reps]');if(!u)return;$$('[data-a=rf]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.x===k));u.classList.toggle('flt',k!=='all');u.classList.toggle('few',k!=='all');$$('li',u).forEach(l=>l.classList.toggle('fon',l.dataset.l===k))}
function demo(on){const d=$('[data-dm]');if(!d)return;d.classList.toggle('tog',on);cur.ui.dm=on;$('[data-a=demo]',d).textContent=w(on?'apart':'together')}

/* ---- search ---- */
let sT,uT,sN=0;async function search(now){const v=cur.ui.q||'',box=$('[data-results]'),c=cur;clearTimeout(sT);clearTimeout(uT);if(!box)return;const cl=$('[data-a=clearQ]',root);if(cl)cl.hidden=!v;
 uT=setTimeout(()=>{if(cur===c)history.replaceState(history.state,'','/search'+(v.trim()?'?q='+encodeURIComponent(v.trim()):''))},500);if(!v.trim()){box.innerHTML=x().V.idle(S.recent);return}
 const me=++sN,pq=parseQ(v);let exact=null;if(pq.kind==='badurl'){box.innerHTML=x().V.hits({q:v,st:'badurl'});return}
 const t=setTimeout(()=>{if(me===sN&&cur===c)box.innerHTML=x().V.hits({q:v,st:'wait'})},250);
 if(pq.kind==='id'){let bad=0;try{exact=rowOf(await J('/data/events/'+pq.id+'.json'))}catch(e){bad=e.status===404||e.status===410?1:2}if(me!==sN||cur!==c)return;if(exact&&gone.has(exact.i)){exact=null;bad=1}if(!pq.words||bad===2){clearTimeout(t);box.innerHTML=x().V.hits(exact?{q:v,st:'exact',exact}:{q:v,st:bad===1?'noid':'down',id:pq.id});marks(box);if(bad===1)hit('nofind',pqK(pq));return}}
 try{await load('/static/ui/search.js');await PakshSearch.open()}catch(e){clearTimeout(t);if(me===sN&&cur===c){box.innerHTML=x().V.hits(exact?{q:v,st:'exact',exact}:{q:v,st:'down'});if(!exact)hit('searchdown')}return}clearTimeout(t);if(me!==sN||cur!==c)return;show();
 if(PakshSearch.state()){PakshSearch.rest().then(()=>{if(me===sN&&cur===c)show()});}
 function show(){const L=PakshSearch.find(v).filter(e=>!gone.has(e.id)&&!(exact&&exact.i===e.id)),s=v.trim().toLowerCase(),n=cur.ui.sn||12;J('/data/sources.json').then(d=>d.sources,()=>[]).then(P=>{if(me!==sN||cur!==c)return;const f=document.activeElement,hr=f&&box.contains(f)&&f.getAttribute('href');if(pq.kind==='id'&&!exact&&!L.length&&!PakshSearch.state()){box.innerHTML=x().V.hits({q:v,st:'noid',id:pq.id});hit('nofind',pqK(pq));return}if(!L.length&&!exact&&!PakshSearch.state())hit('nofind',pqK(pq));box.innerHTML=x().V.hits({q:v,exact,hits:L.slice(0,n).map(e=>({i:e.id,t:e.title,h:e.title_hi,k:e.topic,w:e.published_at})),n:L.length,shown:n,older:PakshSearch.state(),pubs:P.filter(p=>p.name.toLowerCase().includes(s)).slice(0,6),secs:Object.keys(SECS).filter(k=>SECS[k].join(' ').toLowerCase().includes(s)).map(k=>[k,x().b(SECS[k])])});if(hr){const a=$$('a',box).find(z=>z.getAttribute('href')===hr);a&&a.focus({preventScroll:true})}if(cur.sy){scrollTo(0,cur.sy);cur.sy=0}});sT=setTimeout(()=>{if(cur===c){track('Search used');hit('search',pqK(pq));remember(v)}},1200)}}
const remember=v=>{v=v.trim().slice(0,80);if(v.length>1){S.recent=[v,...S.recent.filter(r=>r.toLowerCase()!==v.toLowerCase()&&!v.toLowerCase().startsWith(r.toLowerCase()))].slice(0,5);put()}};
const setQ=v=>{cur.ui.q=v;cur.ui.sn=0;const i=$('.sq input');if(i){i.value=v;i.focus()}search()};

/* ---- forms: sent to Formspree. "Sent" is shown only when Formspree says so ---- */
const FK={corr:['about','kind','msg','link','mail'],contact:['kind','msg','name','mail'],ads:['msg','name','mail']};
function keepText(){const f=$('form.fm');if(!f)return;const u=cur.ui.f=cur.ui.f||{};FK[f.dataset.form].forEach(k=>{const n=$('#f-'+(k==='about'?'subj':k),f);if(n)u[k]=n.value})}
const reform=sel=>{const t=document.createElement('div');t.innerHTML=x().page(cur.rt.v,cur.m,0,uiFor());$('main',root).replaceWith($('main',t));const n=$(sel);n&&n.focus()};
async function send(f){keepText();const v=f.dataset.form,u=cur.ui.f,er={};if(u.st==='pend')return;if(v!=='ads'&&!u.kind)er.kind=w('eKind');if(!(u.msg||'').trim())er.msg=w(v==='corr'?'eWhat':'eMsg');if(u.link&&!/^https?:\/\/\S+\.\S+/.test(u.link))er.link=w('eLink');if(v!=='corr'&&!u.mail)er.mail=w('eMailR');else if(u.mail&&!/^\S+@\S+\.\S+$/.test(u.mail))er.mail=w('eMail');
 u.err=er;if(Object.keys(er).length){u.st='';reform('.fsum');return}
 const c=cur,b=$('button[type=submit]',f),body=new FormData(f);if(u.st==='time'){/* the page could not read an answer: let the browser itself deliver it */$('[name=_next]',f).value=location.origin+location.pathname+'?sent=1';sess.set('paksh:form',{v,u});f.submit();return}
 u.st='pend';b.disabled=true;b.textContent=w('fSending');const a=new AbortController(),t=setTimeout(()=>a.abort(),20000);let st;try{const r=await fetch(f.action,{method:'POST',body,headers:{Accept:'application/json'},signal:a.signal});st=r.ok?'ok':r.status===429?'rate':'fail'}catch(e){st=navigator.onLine?'time':'fail'}clearTimeout(t);
 u.st=st;if(st==='ok')cur.ui.f={st};if(cur===c)reform('.fres')}

const pqK=p=>p.kind!=='id'?'words':p.words?'id':'link';
/* ---- counting, only after consent ----
   One adapter: everything else calls track(). The payload is fixed here, so no words, settings or addresses can slip in. */
const visit=()=>{let v=sess.get('paksh:visit');if(!v){v={s:cur.rt.v==='home'?'home':cur.rt.v==='story'?'story':'other',n:0,l:[],o:[]};sess.set('paksh:visit',v)}return v};
/* Vercel's free plan does not record custom events, and may count them against the page-view allowance. So these
   counts are complete and tested but not sent. Nobody is assigned at random any more: 'default' means shown Wall without choosing, 'chosen' means
   the reader picked it. How many switch says what those readers did; it is not a randomised comparison of the two views. Turn this on only with a plan (or another receiver) that records them. */
const SEND_EVENTS=false;
function track(name){/*ANA[*/if(name==='Comparison used'||name==='Comparison seen')hit('compare');/*]ANA*/if(!anl()||typeof window.va!=='function')return;const v=visit(),ctx=[S.x,S.c?'chosen':'default',S.lang,cur.rt.v,'n'+Math.min(v.n,20),v.s].join('|');if(window.__pt)window.__pt.push([name,ctx]);if(SEND_EVENTS)window.va('event',{name,data:{ctx}})}
const once=n=>{const v=visit();if(v.o.includes(n))return;v.o.push(n);sess.set('paksh:visit',v);track(n)};
/*ANA[*/const counting=()=>load('/static/ui/count.js').then(()=>{if(anl())window.PakshCount.start({S,url:FX.count_url,cur:()=>cur,plat,group:()=>group})});/*]ANA*/function loadVA(){/*ANA[*/counting().catch(()=>{});return;/*]ANA*/}
function start(){if(!anl())return;/*ANA[*/cntOn=true;/*]ANA*/loadVA();const v=visit();if(!v.b){v.b=1;sess.set('paksh:visit',v);const d=new Date().toISOString().slice(0,10),l=LSg('paksh-day'),vp=LSg('paksh-vp');if(l&&l!==d)track('Return visit');if(vp){track('Voluntary preference');try{localStorage.removeItem('paksh-vp')}catch(e){}}try{localStorage.setItem('paksh-day',d)}catch(e){}if(v.s==='home')track('Homepage arrival');if(v.s==='story')track('Direct story arrival')}if(!S.c&&!v.d){v.d=1;sess.set('paksh:visit',v);track('Default view shown')}}
let obs=null;function watch(){if(obs)obs.disconnect();obs=null;if(!anl()||cur.rt.v!=='story'||!('IntersectionObserver'in window))return;const T=new Map(),done={};obs=new IntersectionObserver(L=>L.forEach(e=>{const k=e.target.dataset.p?'Summary seen':'Comparison seen';clearTimeout(T.get(e.target));if(e.intersectionRatio>=.5&&!done[k])T.set(e.target,setTimeout(()=>{if(!done[k]&&!document.hidden){done[k]=1;track(k)}},1000))}),{threshold:[0,.5]});$$('.p0,.room[data-k]',root).forEach(n=>obs.observe(n))}
/* ---- the quick tour ----
   Its two files are fetched only for a reader who may still see it, or who asks for it in Settings. By itself it is the margin note, for first-time readers;
   the button always means Spotlight. It keeps one small record on this device (paksh:tour) and sends nothing. */
const HT='#quick-tour';let tour=null,tourL=null;
const tourFile=(t,a)=>new Promise((ok,no)=>{const n=document.createElement(t);Object.assign(n,a);n.onload=()=>ok(n);n.onerror=()=>{n.remove();no(new Error('tour'))};document.head.append(n)});
const loadTour=()=>tourL=tourL||Promise.all([tourFile('link',{rel:'stylesheet',href:'/static/ui/tour.css'+q}),tourFile('script',{src:'/static/ui/tour.js'+q})]).then(()=>tour=window.PakshTour.mount({root:document.body,scroller:()=>null,
 page:()=>$('.erv,.skel',root)?'none':['home','story','gaps','settings'].find(v=>R.classList.contains('v-'+v))||'none',still:()=>mot()!=='full',quiet:()=>R.classList.contains('quiet'),showHeader:()=>R.classList.remove('sc-hid')})).catch(e=>{tourL=null;throw e});
function tourMay(){if(tourL)return;let m;try{if(location.hash===HT||sessionStorage.getItem('paksh:tour:go')){loadTour().catch(()=>{});return}}catch(e){}
 try{localStorage.setItem('paksh:tour:t','1');localStorage.removeItem('paksh:tour:t');m=JSON.parse(localStorage.getItem('paksh:tour')||'{}')||{}}catch(e){if(!(e instanceof SyntaxError))return;m={}}
 const n=m.seen||{};if(!m.end&&!(n.home&&n.story&&n.gaps))loadTour().catch(()=>{})}
on('click',e=>{if(tour||!e.target.closest||!e.target.closest('[data-tour-open]'))return;e.preventDefault();const go1=()=>loadTour().then(t=>t.start()).catch(()=>toast(w('refF'),w('retry'),go1));go1()});
/* a page has become the current one */
function seen(was,ret){const t=cur.rt.v;if(t==='story'&&$('.art',root)){openStory(was);if(!ret&&!sheet)resume()}hit('page');if(cur.sn!==1){cur.sn=1;if(t==='story'){const v=visit();if(!v.l.includes(cur.rt.id)){v.l=v.l.concat(cur.rt.id).slice(-60);v.n++;sess.set('paksh:visit',v);track('Story opened');if(v.n>1)track('Next story opened')}if(was&&was.rt.v==='gaps')track('Coverage Gaps opened')}if(['sec','topic','nat','inl'].includes(t))track('Section opened');if(t==='gaps')track('Coverage Gaps opened')}watch()}
function consent(k,v){const key=k==='a'?/*NOANA[*/'paksh-consent'/*]NOANA*//*ANA[*/'paksh-consent-count'/*]ANA*/:'paksh-consent-ads';try{localStorage.setItem(key,v?'granted':'denied')}catch(e){toast(w('tPrefFail'));return}if(k==='a'){if(v)start();else{/*ANA[*/if(window.PakshCount)window.PakshCount.stop();group=null;/*]ANA*/window.va=undefined;try{['paksh-day','paksh-vp'].forEach(z=>localStorage.removeItem(z))}catch(e){}}}const b=$('[data-a=consent][data-x='+k+']');if(b)b.setAttribute('aria-checked',v);if(b)$('.sv',b).textContent=w(v?'on':'off')}

/* ---- each page's own start ---- */
function enter(){const v=cur.rt.v;if(v==='story')after();/*ACC[*/if(v==='topic')topicF();/*]ACC*/if(v==='search')search();if(v==='saved')savedPage();if(cur.ui.home){cur.ui.home=0;const b=$('[data-a=more][data-x=home]');b&&more('home',b)}
 if(v==='gaps'&&(cur.ui.gaps||cur.ui.lim))['gaps','lim'].forEach(k=>{const n=cur.ui[k];if(n){cur.ui[k]=0;const b=$('[data-a=more][data-x='+k+']');b&&more(k,b)}})}

/* ---- quiet checks: never moves the reader, never replaces a page by itself ---- */
let last=Date.now();async function check(){if(FX.freshness||document.hidden||!navigator.onLine||Date.now()-last<3e5)return;last=Date.now();const c=cur;try{if(c.rt.v==='story'){const j=await J(c.rt.api,{fresh:1,peek:1}),m=c.m&&c.m.title?c.m:null;if(cur===c&&m&&(j.summary!==m.summary||j.title!==m.title||j.total_sources!==m.total_sources)){fresh='new';c.nm=j;banner()}}else if(c.rt.v==='home'){const f=await J('/data/freshness.json',{fresh:1,peek:1});if(cur===c&&c.bt&&f.built_at!==c.bt){fresh='new';banner()}c.bt=c.bt||f.built_at}}
 catch(e){if(cur===c&&c.rt.v==='story'&&(e.status===404||e.status===410)){mem.clear();c.rt={v:'err'};c.m={code:e.status===410?'wd':'na'};draw();scrollTo(0,0);focusT()}}}
setInterval(check,6e5);on('visibilitychange',()=>{if(document.hidden){if(cur){leave();keepPlace()}}else{check();back2()}});
async function refresh(){fresh='';const c=cur,ed0=edNow();if(newSite&&c.rt.v!=='story'){location.reload();return}mem.clear();try{const m=await modelFor(c.rt,location.search);if(c!==cur)return;c.m=m;c.ed=ed0;c.due=0;c.at=Date.now();if(c.ui.n)await fill(c,c.ui.n);hold(draw);toast(w('tRef'))}catch(e){fresh='new';banner();toast(w('refF')+'. '+w('refFX'))}}

/* ---- clicks ---- */
const A={menu:showMenu,skip(b,e){e.preventDefault();const h=$('[data-focus]',root)||$('main');h.setAttribute('tabindex','-1');h.focus()},back,install,ask:()=>ask(),flo(b){const k=b.dataset.x,o=fl[k];fl0=k;delete fl[k];floD();o&&o.f()},floX(b){delete fl[b.dataset.x];floD();focusT()},
/*ANA[*/ cntY:()=>cntAsk(true),cntN:()=>cntAsk(false),/*]ANA*/ invYes(){const n=$('.inb',root);hit('inviteyes');if(plat().way==='prompt'){hold(()=>n.remove());install()}else{inv.asked();openSheet('inst');n&&hold(()=>n.remove())}},invNo(){const n=$('.inb',root);inv.no();hit('inviteno');hold(()=>n.remove());const h=$('main',root);h.setAttribute('tabindex','-1');h.focus({preventScroll:true})},
 vary(b){const v=!F.m.on;F.rotation(v);repaint();toast(w(F.store?v?'fdOnT':'fdOffT':'fdNo'))},clrMem(){const a=F.undo(),p=places.clear();F.clear();F.m.f=null;F.save();repaint();toast(w('fdClrd'),w('undo'),()=>{F.restore(a);places.restore(p);repaint()})},
 clrSaved(){const a=S.saved;closeSheet();S.saved=[];put();savedPage();toast(w('svDone'),w('undo'),()=>{S.saved=a;put();savedPage()})},sheet:b=>openSheet(b.dataset.x),shut:()=>closeSheet(),lang:()=>setLang(),save:b=>save(+b.dataset.x),quiet:()=>{pref('quiet',false);focusT()},
 tog(b){const k=b.closest('[data-k]'),o=!isOpen(k);k.classList.toggle('op',o);k.classList.toggle('cl',!o);cur.ui.open[k.dataset.k]=o;b.setAttribute('aria-expanded',o);if(k.classList.contains('nm'))$('.nx4',k).focus();if(o&&k.closest('.room'))track('Comparison used')},
 reps(b){$('[data-reps]').classList.add('all');cur.ui.reps=1;const n=$$('[data-reps] li')[4],a=n&&$('a',n);a&&a.focus({preventScroll:true})},rf:b=>{filt(b.dataset.x);track('Comparison used')},more:b=>more(b.dataset.x,b),
 pref:b=>{const z=b.dataset.v;pref(b.dataset.x,/^\d+$/.test(z)?+z:z)},flip:b=>pref(b.dataset.x,!S.p[b.dataset.x]),size(b){const Z=[85,100,115,130,150,175,200],i=Z.indexOf(S.p.size)+ +b.dataset.x;if(Z[i])pref('size',Z[i])},
 reset(){const was=S.p;inv.reset();S.p=Object.assign({},PK.D);const ok=put();hold(()=>{re();repaint()});toast(ok?w('tReset'):w('tPrefFail'),w('undo'),()=>{S.p=was;put();hold(()=>{re();repaint()})})},ao(){cur.ui.ao=!cur.ui.ao;repaint()},view:b=>setX(b.dataset.x),
 copy,card,shTab:b=>shGo(b.dataset.x),shSize:b=>shGo('',b.dataset.x),shAgain:()=>shGo(),shCopy,shNative,shDown,shTo:b=>{shSay(w('shOpen')+b.dataset.x);track('Shared')},wa:()=>track('Shared'),native:()=>navigator.share({title:document.title.replace(/ \| [^|]*$/,''),url:link()}).then(()=>track('Shared'),e=>{if(e.name!=='AbortError')toast(w('shareFail'))}),
 consent:b=>consent(b.dataset.x,b.getAttribute('aria-checked')!=='true'),demo:()=>demo(!cur.ui.dm),clearQ:()=>setQ(''),rec:b=>setQ(b.dataset.x),clrRec(){S.recent=[];put();search();$('.sq input').focus()},moreS(){const n=cur.ui.sn||12;cur.ui.sn=n+24;search();setTimeout(()=>{const a=$$('.srl a')[n];a&&a.focus({preventScroll:true})},60)},retryS(){search();$('.sq input').focus()},
 pf(b){cur.ui.pf=b.dataset.x;pubs();$$('[data-a=pf]').forEach(z=>z.setAttribute('aria-pressed',z===b))},pclr(){cur.ui.pf='all';cur.ui.pq='';$('[data-i=pq]').value='';pubs();$$('[data-a=pf]').forEach(z=>z.setAttribute('aria-pressed',z.dataset.x==='all'));$('[data-i=pq]').focus()},al:b=>{const n=$('#al-'+b.dataset.x);n&&n.scrollIntoView({block:'start'})},
 ff(b,e){e.preventDefault();const n=$('#f-'+b.dataset.x);n&&n.focus()},fresh:refresh,reload:()=>location.reload(),tact(){const f=tf;untoast();f&&f()},tx:untoast,/*ACC[*/unacc(b){const i=+b.dataset.x;accL=(accL||[]).filter(r=>r.i!==i);savedPage();account().then(a=>a.unsave(i)).catch(()=>toast(w('noAcc')))},
 followT(b){const f=b.getAttribute('aria-pressed')!=='true';account().then(a=>f?a.followT(cur.rt.topic):a.unfollowT(cur.rt.topic)).then(()=>{b.setAttribute('aria-pressed',f);b.textContent=w(f?'following':'followT')}).catch(()=>toast(w('noAcc')))},
 follow(b){const f=b.getAttribute('aria-pressed')!=='true';account().then(async a=>{f?await a.follow(await need()):await a.unfollow(cur.rt.id);b.setAttribute('aria-pressed',f);b.textContent=w(f?'following':'follow')}).catch(()=>toast(w('noAcc')))}/*]ACC*/};
/* the number on a card, or a pasted link, opens the story itself */
async function igFind(f){const v=$('input',f).value,p=parseQ(v),b=$('#igb'),say=(k,n)=>{b.textContent=w(k).replace('{n}',n||'');$('input',f).setAttribute('aria-invalid','true');$('input',f).focus()};if(p.kind==='none'){$('input',f).focus();return}if(p.kind==='badurl')return say('srUrl');if(p.kind==='words'){go('/search?q='+encodeURIComponent(v.trim()));return}
 try{await J('/data/events/'+p.id+'.json')}catch(e){return say(e.status===404||e.status===410?'srMis':'refF',p.id)}go('/story/'+p.id)}
const pubs=()=>need().then(m=>{$('[data-publist]').innerHTML=x().V.publist(m,cur.ui.pq||'',cur.ui.pf||'all')}).catch(()=>toast(w('refF')));
on('click',e=>{if(e.defaultPrevented||e.button)return;const t=e.target.closest&&e.target.closest('[data-a],[data-go],a[href]');if(!t||t.closest('.qt')/* the quick tour's own Back and Skip */)return;const a=t.dataset.a;
 if(t.closest('#menu')){
  if(t.hasAttribute('data-close')){e.preventDefault();return}
  if(a==='install'||t.matches('a:not([target])'))dismissMenu();
 }
 if(t.dataset.go&&t.matches('button')){const r=$('[data-rail]',t.closest('.rl'));r&&r.scrollBy({left:+t.dataset.go*r.clientWidth*.8,behavior:mot()==='full'?'smooth':'auto'});return}
 if(a&&A[a]){A[a](t,e);return}const h=t.getAttribute('href');if(!h)return;if(t.hasAttribute('data-rep'))track('Original report chosen');if(t.hasAttribute('data-pub'))track('Comparison used');
 if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||t.target||t.hasAttribute('download')||h[0]==='#'||!t.href.startsWith(location.origin+'/'))return;
 if(t.hasAttribute('data-gap')&&cur.rt.v!=='gaps')track('Coverage Gaps opened');if(cur.rt.v==='search'&&t.closest('[data-results]'))remember(cur.ui.q||'');
 const u=new URL(t.href);if(u.pathname===location.pathname&&u.hash&&u.search===location.search){e.preventDefault();closeSheet(1);jump(u.hash.slice(1));return}if(!route(u.pathname))return;e.preventDefault();if(u.pathname===location.pathname&&u.search===location.search){closeSheet();if(cur.rt.v==='home'&&scrollY<40&&FX.rotation){ask();return}scrollTo({top:0,behavior:mot()==='full'?'smooth':'auto'});return}go(t.href)});
/* the story's data starts on its way as the finger goes down */
on('pointerdown',e=>{const t=e.target.closest&&e.target.closest('a[href^="/"]');if(t&&!t.target&&!t.closest('[data-sb],#menu')){const rt=route(new URL(t.href).pathname);if(rt&&rt.api)J(rt.api).catch(()=>{})}},{passive:true});
on('submit',e=>{const f=e.target;if(f.matches('.igq')){e.preventDefault();igFind(f);return}if(f.matches('.sq')){e.preventDefault();remember(cur.ui.q||'');$('.sq input').blur()}else if(f.matches('.fm')){e.preventDefault();send(f)}});
on('input',e=>{const t=e.target,i=t.dataset&&t.dataset.i;if(i==='q'){cur.ui.q=t.value;cur.ui.sn=0;clearTimeout(on.t);on.t=setTimeout(search,140)}if(i==='pq'){cur.ui.pq=t.value;pubs()}if(t.closest&&t.closest('.fm')){const p=$('#e-'+t.id.slice(2));if(p){p.hidden=true;t.removeAttribute('aria-invalid')}}});
on('keydown',e=>{if(drawer&&drawer.d.open)return;const s=$('.sheet',sheetH);if(e.key==='Tab')R.classList.remove('sc-hid');if(e.key==='Escape'){if(s){e.preventDefault();closeSheet()}else if(toastH.firstChild)untoast();else if(cur&&cur.rt.v==='search'&&!cur.ui.q)back()}
 if(/^Arrow/.test(e.key)){const r=e.target.closest&&e.target.closest('[role=radiogroup]');if(r){const b=$$('[role=radio]',r),i=b.indexOf(e.target);if(i>=0){e.preventDefault();const n=b[(i+(/Right|Down/.test(e.key)?1:-1)+b.length)%b.length];n.focus();n.click()}}}
 if(e.key==='Tab'&&s){const f=$$('button:not(:disabled),a[href],input,select,textarea,[tabindex="0"]',s).filter(z=>z.offsetParent&&z.tabIndex>=0);if(!f.length)return;const a=document.activeElement,i=f.indexOf(a);if(e.shiftKey&&i<=0){e.preventDefault();f[f.length-1].focus()}else if(!e.shiftKey&&(i<0||i===f.length-1)){e.preventDefault();f[0].focus()}}});

/* ---- scrolling: the bar steps aside, the progress line follows ---- */
let acc=0,tick=0;addEventListener('scroll',()=>{if(tick)return;tick=requestAnimationFrame(()=>{tick=0;const y=Math.max(0,scrollY),d=y-lastY;lastY=y;scrolled=Date.now();inv.act();if(fl.nab||fl.ntc)under();if(fl.rsm&&y>500){delete fl.rsm;floD()}readOn();if(R.classList.contains('shut'))return;acc=Math.sign(d)===Math.sign(acc)?acc+d:d;R.classList.toggle('sc-on',y>70);if(mot()==='full'){if(acc>40&&y>260)R.classList.add('sc-hid');else if(acc<-24||y<120)R.classList.remove('sc-hid')}else R.classList.remove('sc-hid');const b=$('[data-pr]'),t=b&&$('[data-art]');if(t)b.style.transform='scaleX('+Math.max(0,Math.min(1,y/Math.max(1,t.offsetTop+t.offsetHeight-innerHeight)))+')'})},{passive:true});
const still=e=>{const b=e.target.closest('.shb');if(!b||b.scrollHeight<=b.clientHeight)e.preventDefault()};sheetH.addEventListener('wheel',still,{passive:false});sheetH.addEventListener('touchmove',still,{passive:false});
/* a sheet follows the finger and closes past 90 px */
let dy=null;on('pointerdown',e=>{if(e.target.closest&&e.target.closest('[data-grab]')&&!e.target.closest('button')){dy=e.clientY;e.target.setPointerCapture&&e.target.setPointerCapture(e.pointerId)}});on('pointermove',e=>{if(dy===null)return;const s=$('.sheet',sheetH);if(s&&mot()!=='none')s.style.transform='translateY('+Math.max(0,e.clientY-dy)+'px)'});const up=e=>{if(dy===null)return;const d=e.clientY-dy;dy=null;const s=$('.sheet',sheetH);if(s)s.style.transform='';if(d>90&&e.type==='pointerup'&&mot()!=='none')closeSheet()};on('pointerup',up);on('pointercancel',up);
/* a photograph that will not load gives way to the plain tile */
const poor=i=>i.naturalWidth>0&&i.naturalWidth<100&&!i.src.startsWith(location.origin);/* a tracking dot, not a photograph */const lost=new Set();/* photographs that failed, so that a page drawn again has the same height at once */const bad=t=>{const i=t.closest('.im');if(!i)return;if(t.src)lost.add(t.src);i.classList.add('bad');const T=t.closest('.hp');if(T&&(i.offsetParent||t.src.startsWith('https:'))){T.classList.remove('hp','light');T.classList.add('nop')}};on('error',e=>{const t=e.target;if(t&&t.tagName==='IMG')bad(t)},true);on('load',e=>{const t=e.target;if(t&&t.tagName==='IMG'){if(poor(t))return bad(t);lost.delete(t.src);const i=t.closest('.im');if(i&&i.classList.contains('bad')){i.classList.remove('bad');const T=t.closest('.nop');T&&T.classList.replace('nop','hp')}}},true);
addEventListener('offline',()=>banner());addEventListener('online',()=>{banner();toast(w('tBack'))});
['(prefers-reduced-motion: reduce)','(prefers-color-scheme: dark)','(prefers-contrast: more)'].forEach(m=>{try{matchMedia(m).addEventListener('change',()=>re())}catch(e){}});
addEventListener('pagehide',()=>{if(!cur)return;leave();keepPlace();snap()});addEventListener('storage',e=>{if(e.key===PK.K)try{const o=JSON.parse(e.newValue);if(o&&Array.isArray(o.saved)){S.saved=o.saved;cur&&dress(root)}}catch(z){}});

/* ---- start ---- */
(async()=>{/*ACC[*//* a sign-in link from an email lands here with its one-time token: the account page finishes it */if(/access_token=/.test(location.hash)||/[?&]token_hash=/.test(location.search)){location.replace('/login'+location.search+location.hash);return}/*]ACC*/try{history.scrollRestoration='manual'}catch(e){}const st=history.state,rt=route(location.pathname)||{v:'err'},code=R.getAttribute('data-c'),old=st&&st.k&&sess.get('paksh:h:'+st.k),sp=new URLSearchParams(location.search);
 /* let the finished page appear before this script measures anything; Hindi and a return to an old place are redrawn, so they start at once */if(S.lang!=='hi'&&!old&&!document.hidden){await new Promise(r=>{requestAnimationFrame(()=>setTimeout(r));setTimeout(r,1000)});lastY=scrollY}
 cur={k:st&&st.k||newKey(),rt:code?{v:'err'}:rt,m:code?{code}:{html:1},ui:Object.assign(blank(),old&&old.ui),y:0};if(!st||!st.k)history.replaceState({k:cur.k,i:0},'');if(rt.v==='search')cur.ui.q=sp.get('q')||'';
 if(sp.get('sent')==='1'&&FK[rt.v]){cur.ui.f={st:'ok'};try{sessionStorage.removeItem('paksh:form')}catch(e){}history.replaceState(history.state,'',location.pathname)}else{const f=sess.get('paksh:form');if(f&&f.v===rt.v&&FK[rt.v]){f.u.st='';cur.ui.f=f.u}}
 const hi=S.lang==='hi',full=hi||['settings','saved','search','privacy','corr','contact','ads'].includes(rt.v)&&!code||old&&(old.ui||{}).n>24||old&&(old.ui||{}).pq||old&&(old.ui||{}).pf;
 const back0=!!old;let ok=true,mine=null;if(FX.freshness&&fromHost())born=bootAt;
 /* the homepage brings its edition along: that is an answer, nobody need ask */
 if(FX.freshness&&rt.v==='home')try{learn(JSON.parse($('.hm',root).dataset.ed||'null'),fromHost())}catch(e){}
 /* a returning reader's homepage: pre.js kept the page hidden and asked for the short list. Too slow, and the page stays as the server made it */
 if(rt.v==='home'&&!code&&turns()&&F.m.f){try{const j=await window.__pf;if(j&&(R.classList.contains('wt')||hi)){mem.set('/data/ui/feed.json',{t:Date.now(),p:Promise.resolve(j)});mine=myHome(j,back0?'back':'open')}}catch(e){}if(mine)cur.m=mine}
 if(full&&!mine){try{const p=window.__pd&&await window.__pd,sub=/^(corr|contact)$/.test(rt.v);cur.m=code?{code,v:'err'}:p&&!sub?model(rt,p):await modelFor(rt,location.search);if(p&&rt.api)mem.set(rt.api,{t:Date.now(),p:Promise.resolve(p)});if(cur.ui.n)await fill(cur,cur.ui.n)}catch(e){ok=false;}}
 clearTimeout(window.__wt);if(mine||full&&ok)draw();else{if(hi&&!ok){S.lang='en';re();toast(X.hi.w('refF'),X.hi.w('retry'),()=>setLang('hi'))}dress()}R.classList.remove('wt','nojs');
 if(old)place(old);else if(location.hash)jump(location.hash.slice(1));$$('img',root).forEach(i=>{if(i.complete&&i.src&&(!i.naturalWidth&&i.offsetParent||poor(i)))bad(i)});
 if(cur.rt.v==='err'){const k=$('[data-keep]');if(k&&/^(404|410|400|403)$/.test(code||'404'))J('/data/ui/home.json').then(h=>{k.innerHTML=x().V.keep(h.rows.slice(0,6))}).catch(()=>{})}
 if(cur.rt.v==='home'){const h=$('.hm',root);if(h){ED0=h.dataset.b||'';const e=sh().e;if(e&&e.b===ED0&&e.v)ED=e;cur.ed=back0?'?':ED0;adopt(onPage(),gapsOn(),+h.dataset.cl||0)}}
 if(FX.freshness)setTimeout(()=>checkE('open'),2500);else if(cur.rt.v==='home')J('/data/freshness.json').then(f=>{cur.bt=f.built_at;const t=Date.parse(f.newest_event_at+'Z');if(Date.now()-t>36*36e5){fresh='old';banner()}}).catch(()=>{});
 /*NOANA[*//* counting is off: anything an earlier trial left in this browser is removed, and nothing is sent */['paksh:count','paksh:count:v','paksh:count:q','paksh:count:b','paksh:group'].forEach(k=>{try{localStorage.removeItem(k)}catch(e){}});/*]NOANA*/start();seen(null,!!old);edT();tourMay()})();
})();
