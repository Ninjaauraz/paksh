/* Counting visits, only after the reader has allowed it. This file is fetched only then, and only when "analytics" is on in features.json.
   It never sends: an identifier, a name, an address, words that were searched, which side or view of politics somebody reads, or two stories in one
   message. The browser keeps its own few dates and works out the answers itself ("first visit 7 days ago"); totals are made from those.
   What the messages may contain is fixed in founder/core.js, and everything else is refused there. */
window.PakshCount=(function(){'use strict';
const KD='paksh:count',KV='paksh:count:v',KQ='paksh:count:q',DAY=864e5,num=t=>Math.floor((t+198e5)/DAY),mon=d=>d-((d+3)%7+7)%7,QUIET=18e5;
let on=false,wired=false,url='',ctx=null,S=null,st=null,tick=0,lastAct=0,cls=0,lcp=0,inp=0,perfDone=false,beatAt=0;
/* asked again before every message: another tab may have taken the permission back while this one slept */
const may=()=>{if(!on)return false;try{if(localStorage.getItem('paksh-consent-count')==='granted')return true}catch(e){}window.PakshCount.stop();return false};
const get=k=>{try{return JSON.parse(localStorage.getItem(k))}catch(e){return null}},set=(k,v)=>{try{const s=JSON.stringify(v);localStorage.setItem(k,s);return localStorage.getItem(k)===s}catch(e){return false}};
const nonce=()=>Array.from(crypto.getRandomValues(new Uint8Array(12)),b=>b.toString(16).padStart(2,'0')).join('');
/* ---- sending: kept until the collector has answered; the same number each time, so a repeat counts once ---- */
let busy=false;
function post(m){if(!may())return;let q=get(KQ)||[];if(m.e==='visit')q=q.filter(z=>z.n!==m.n);q.push(m);if(!set(KQ,q.slice(-40))){fetch(url,{method:'POST',body:JSON.stringify(m),keepalive:true,credentials:'omit',referrerPolicy:'no-referrer'}).catch(()=>{});return}flush()}
function flush(){if(busy||!navigator.onLine||!may())return;const d=num(Date.now()),q=(get(KQ)||[]).filter(m=>m&&d-m.d<=3),m=q[0];if(!m){set(KQ,[]);return}busy=true;
 fetch(url,{method:'POST',body:JSON.stringify(m),keepalive:true,credentials:'omit',referrerPolicy:'no-referrer'}).then(r=>{if(r.status>=500||r.status===429)throw 0;/* taken, or refused for good */busy=false;if(!may())return;const n=(get(KQ)||[]).filter(z=>!(z.n===m.n&&z.q===m.q));set(KQ,n);if(n.length)flush()}).catch(()=>{busy=false})}
const send=(e,f,n,q)=>{if(may())post({v:1,n:n||nonce(),q:q||0,d:num(Date.now()),e,f})};
/* ---- where a visit came from: a name from a short list, never the address ---- */
const UTM={instagram:'instagram',ig:'instagram',whatsapp:'whatsapp',wa:'whatsapp',telegram:'telegram',reddit:'reddit',newsletter:'newsletter',college:'college'};
function source(){const p=new URLSearchParams(location.search),u=(p.get('utm_source')||'').toLowerCase(),c=(p.get('utm_campaign')||'').toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'').slice(0,30);let h='';try{h=new URL(document.referrer).hostname.replace(/^www\./,'')}catch(e){}if(h===location.hostname.replace(/^www\./,''))h='';const a=navigator.userAgent,
 s=UTM[u]||(c||u?'campaign':/Instagram/i.test(a)||/(^|\.)instagram\.com$/.test(h)?'instagram':/(^|\.)(whatsapp\.com|wa\.me)$/.test(h)?'whatsapp':/(^|\.)(t\.me|telegram\.org)$/.test(h)?'telegram':/(^|\.)(reddit\.com|redd\.it)$/.test(h)?'reddit':/(^|\.)google\.[a-z.]+$/.test(h)?'google':/(^|\.)(bing|duckduckgo|yahoo|ecosia|yandex|brave)\.[a-z.]+$/.test(h)?'search-other':/(^|\.)(chatgpt\.com|openai\.com|perplexity\.ai|claude\.ai|gemini\.google\.com|copilot\.microsoft\.com)$/.test(h)?'ai':h?'other':'direct');return{s,c}}
/* ---- one visit: shared by all tabs, over after 30 quiet minutes ---- */
const LIM={opened:20,finished:20,sec:3600,changed:12,seen:200,exposed:200,back:20};
function visit(ch){if(!may())return;let v=get(KV);const now=Date.now(),d=num(now);if(!v||now-v.t>QUIET||v.d!==d){const s=source();v={n:nonce(),q:0,d,t:now,s:s.s,src:s,f:{opened:0,finished:0,secs:0},ids:[]};today(v.src);if(standalone())send('install',{what:'launch',platform:plat(),...(get(KD)&&get(KD).appBefore?{again:1}:{})})}
 v.t=now;if(ch)ch(v.f,v);v.dirty=1;set(KV,v);return v}
function close(){if(!may())return;const v=get(KV);if(!v||!v.dirty)return;v.q++;v.dirty=0;set(KV,v);const f=v.f,o={opened:f.opened,finished:f.finished,sec:Math.floor(Math.min(LIM.sec,f.secs)/15)*15,design:S.x==='A'?'focus':'wall',chose:S.c?1:0,lang:S.lang,source:v.s};for(const k of ['switched','view','home','second','compare','gaps','line','search','err'])if(f[k])o[k]=1;for(const k of ['changed','seen','exposed','back'])if(f[k])o[k]=Math.min(LIM[k],f[k]);if(ctx.group())o.g=ctx.group();if(v.d===num(Date.now()))post({v:1,n:v.n,q:v.q,d:v.d,e:'visit',f:o})}
const standalone=()=>{try{return matchMedia('(display-mode: standalone)').matches||navigator.standalone===true}catch(e){return false}};
const plat=()=>({android:'android',iphone:'iphone',ipad:'ipad',mac:'mac',chrome:'chrome',edge:'edge'}[ctx.plat().id]||(/^android/.test(ctx.plat().id)?'android-other':/^ios/.test(ctx.plat().id)?'ios-other':'other'));
/* ---- once a day: what the totals of readers and of returning need ---- */
function today(src){if(!may())return;const d=num(Date.now());let m=get(KD);if(!m||!Number.isInteger(m.first)||!Number.isInteger(m.last)||m.last>d)m={first:d,last:null,wk:null,n:0,src:src.s,camp:src.c,three:0};if(m.last===d)return;const age=d-m.first,gap=m.last===null?null:d-m.last,wk=mon(d),n=m.wk===wk?m.n+1:1,app=standalone(),f={age:age>=90?'90+':String(age),gap:gap===null?'new':gap>30?'30+':String(gap),nth:Math.min(7,n),source:m.src,design:S.x==='A'?'focus':'wall',pref:!S.c?'default':m.chose&&m.chose<d?'kept':'chose',lang:S.lang};
 if(m.camp)f.camp=m.camp;if(app)f.app=m.appBefore?'ret':'new';if(ctx.group())f.g=ctx.group();if(S.c&&!m.chose)m.chose=d;const back={...m,last:d,wk,n,...(app?{appBefore:1}:{})};/* a browser that cannot remember would be a new reader on every page: not counted */if(!set(KD,back))return;if(m.appBefore&&app)back.appBefore=1;send('day',f)}
/* ---- a story ---- */
const act=w=>{if(st&&!st.did.has(w)){st.did.add(w);st.out.push(w)}};
function out(){if(!st||!st.out.length)return;const o=st.out.splice(0,10);send('story',{id:st.id,lang:S.lang,...(st.sec?{sec:st.sec}:{}),what:o})}
function leave(){if(!st)return;if(st.secs<10&&Date.now()-st.at<2e4&&!st.did.has('finish'))act('early');out();if(st.io)st.io.disconnect();st=null}
function page(){const c=ctx.cur();leave();visit(f=>{if(c.rt.v==='home')f.home=1;if(c.rt.v==='gaps')f.gaps=1;if(c.rt.v==='line')f.line=1});if(c.rt.v!=='story'||!document.querySelector('.art'))return;const id=+c.rt.id,sec=String(c.m&&(c.m.topic||c.m.section)||'').toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'').slice(0,40);
 st={id,sec,at:Date.now(),secs:0,did:new Set(),out:[],end:0};act('view');visit((f,v)=>{if(!v.ids.includes(id)){if(v.ids.length)act('related');v.ids.push(id);v.ids=v.ids.slice(-30);f.opened=Math.min(20,f.opened+1);if(f.opened>1)f.second=1;three()}});out();
 const e=document.querySelector('[data-aft]');if(e&&'IntersectionObserver'in window){st.io=new IntersectionObserver(L=>{if(st&&L.some(z=>z.isIntersecting||z.boundingClientRect.top<innerHeight)){st.end=1;fin()}});st.io.observe(e)}}
/* read to the end: the end of the article came on the screen, and it was in use for ten seconds or more */
function fin(){if(st&&st.end&&st.secs>=10&&!st.did.has('finish')){act('finish');visit(f=>f.finished=Math.min(20,f.finished+1))}}
function three(){const m=get(KD);if(!m||m.three===undefined||m.three>=3)return;m.three++;set(KD,m);const a=num(Date.now())-m.first;if(m.three===3&&a<=6)send('active3',{age:a})}
/* ---- time: the page is visible and something was done in the last half minute ---- */
function second(){if(!may()||document.hidden||Date.now()-lastAct>3e4)return;if(st){st.secs++;fin()}tick++;if(tick%5===0)visit(f=>f.secs=Math.min(3600,f.secs+5));const s=Math.floor(Date.now()/3e5);if(s!==beatAt){beatAt=s;if(get('paksh:count:b')!==s&&set('paksh:count:b',s))send('beat',{})}}
/* ---- speed, once for the first page ---- */
function perf(){if(perfDone||!lcp)return;perfDone=true;const b=(m,v)=>send('perf',{m,b:Math.min(60,Math.round(v))});b('lcp',lcp/250);b('cls',cls/.01);if(inp)b('inp',inp/50)}
const see=(t,f,o)=>{try{new PerformanceObserver(l=>l.getEntries().forEach(f)).observe({type:t,buffered:true,...o})}catch(e){}};
/* ---- what the rest of the site tells ---- */
const PRESS={shTo:1,wa:1,native:1,shNative:1,copy:1,shCopy:1,shDown:1},SAYS={page,gone(){send('fail',{what:'gone',page:'story'})},place(known){visit(f=>{f.exposed=(f.exposed||0)+1;if(known)f.seen=(f.seen||0)+1})},turn(n){if(n)visit(f=>f.changed=Math.min(12,(f.changed||0)+n))},
 ask(ok){send('refresh',{ok:ok?1:0})},invite(){send('install',{what:'invited',platform:plat()})},inviteyes(){send('install',{what:'pressed',platform:plat()})},inviteno(){send('install',{what:'refused',platform:plat()})},install(o){if(o==='accepted')send('install',{what:'accepted',platform:plat()})},installed(){send('install',{what:'installed',platform:plat()})},
 search(k){look={found:1,opened:0,kind:k==='id'?'number':k==='link'?'link':'words'};visit(f=>f.search=1)},nofind(k){look={found:0,opened:0,kind:k==='id'?'number':k==='link'?'link':'words'};visit(f=>f.search=1);if(k==='id')send('fail',{what:'number',page:'search'})},searchdown(){send('fail',{what:'search',page:'search'})},
 sent(){act('sent');out()},compare(){act('compare');visit(f=>f.compare=1)},lang(){visit(f=>f.switched=1)},view(){visit(f=>f.view=1);const m=get(KD);if(m&&!m.chose){m.chose=num(Date.now());set(KD,m)}},cardfail(){send('fail',{what:'card',page:'story'})},tour(w){send('tour',{what:w})}};
let look=null;const looked=()=>{if(look){send('search',look);look=null}};
function click(e){const t=e.target.closest&&e.target.closest('a,button');if(!t)return;const a=t.dataset.a||'',v=ctx.cur().rt.v;if(t.hasAttribute('data-rep')){act('source');let h='';try{h=new URL(t.href).hostname.replace(/^www\./,'').replace(/[^a-z0-9]+/g,'-').slice(0,60)}catch(z){}if(h)send('pub',{p:h})}
 if(a==='save'&&t.getAttribute('aria-pressed')==='true'&&+t.dataset.x===(st&&st.id))act('save');if(v==='saved'&&t.dataset.s)send('saved',{what:'open'});if(PRESS[a])act('press');if(a==='copy'||a==='shCopy')act('copy');if(a==='shDown')act('card');if(v==='search'&&t.dataset.s&&look){look.opened=1;looked()}}
const hide=()=>{if(!on||!document.hidden)return;looked();perf();if(st&&!st.did.has('finish')&&st.secs<10&&Date.now()-st.at<2e4){/* only if they do not come back: decided when the story is left */}out();close();flush()};
return{hit(k,v){if(may()&&Object.hasOwn(SAYS,k))try{SAYS[k](v)}catch(e){}},
 start(o){if(on||navigator.webdriver&&!window.__pakshCountTest)return;on=true;ctx=o;S=o.S;url=o.url;lastAct=Date.now();o.timer=this.t=setInterval(()=>on&&second(),1000);if(wired){page();flush();return}wired=true;['pointerdown','keydown','scroll','touchstart','wheel'].forEach(e=>addEventListener(e,()=>{lastAct=Date.now()},{passive:true}));document.addEventListener('click',e=>on&&click(e));document.addEventListener('visibilitychange',hide);addEventListener('pagehide',()=>{if(on){leave();looked();perf();close()}});addEventListener('online',flush);
  addEventListener('popstate',()=>on&&visit(f=>f.back=(f.back||0)+1));addEventListener('error',e=>{if(!on||!e.error)return;visit(f=>{if(!f.err){f.err=1;const v=ctx.cur().rt.v;send('fail',{what:'script',page:['home','story','search'].includes(v)?v:'other'})}})});see('largest-contentful-paint',e=>lcp=e.startTime);see('layout-shift',e=>{if(!e.hadRecentInput)cls+=e.value});see('event',e=>{if(e.interactionId)inp=Math.max(inp,e.duration)},{durationThreshold:40});page();flush()},
 /* permission withdrawn: nothing more is sent, and what this browser remembered for counting is removed */
 stop(){on=false;if(st&&st.io)st.io.disconnect();st=null;look=null;clearInterval(this.t);[KD,KV,KQ,'paksh:count:b','paksh:group'].forEach(k=>{try{localStorage.removeItem(k)}catch(e){}})}}})();
