/* Runs in <head> before anything is drawn, so the right view, colours, size and language are there from the first frame.
   Inlined by the build (its hash goes into the security header). It only reads this browser's own storage, checks every
   value, and falls back to the plain default page. __pk is reused by client.js so the rules exist once. */
(function(w,d){var ONLY='',/* emergency: 'A' or 'D' shows only that view to everybody, hides the chooser and leaves each reader's own choice stored; then export and publish */
r=d.documentElement,L,K='paksh:v1',D={size:100,font:'def',line:0,width:1,theme:'def',motion:'dev',hc:false,calm:false,quiet:false,space:false,arr:false},
O={size:[85,100,115,130,150,175,200],font:['def','clear','serif'],line:[0,1,2],width:[0,1,2],theme:['def','sys','light','dark','soft'],motion:['dev','red','none']};
function get(k){try{return w.localStorage.getItem(k)}catch(e){return null}}
function mq(q){try{return w.matchMedia(q).matches}catch(e){return false}}
function load(){var o={},s={p:{},saved:[],recent:[]},k,v;try{o=JSON.parse(get(K))||{}}catch(e){}if(typeof o!=='object')o={};var p=o.p&&typeof o.p==='object'?o.p:null;
if(!p){p={};try{var a=JSON.parse(get('paksh-a11y'))||{};p.size=a.textSize==='large'?115:a.textSize==='classic'?130:100;p.hc=!!a.highContrast;if(a.dyslexiaFont)p.font='clear'}catch(e){}}
for(k in D){v=p[k];s.p[k]=typeof v===typeof D[k]&&(!O[k]||O[k].indexOf(v)>=0)?v:D[k]}
if(Array.isArray(o.saved))s.saved=o.saved.filter(function(n){return n>0&&n%1===0}).slice(0,500);if(Array.isArray(o.recent))s.recent=o.recent.filter(function(n){return typeof n==='string'}).slice(0,5);
v=/[?&]lang=(hi|en)\b/.exec(w.location.search);s.lang=v?v[1]:o.lang==='hi'||o.lang==='en'?o.lang:get('paksh-lang')==='hi'||(get('paksh-lang')==null&&/^hi\b/i.test(w.navigator.language||''))?'hi':'en';
/* Wall for everybody who has not chosen (owner, 1 Jan 2027). c: the view this reader chose, and only that decides. a: what the random halves of 31 Dec 2026 gave; kept as it was, never given again, never obeyed */
s.a=o.a==='A'||o.a==='D'?o.a:'';s.c=o.c==='A'||o.c==='D'?o.c:'';s.x=s.c||'D';s.ar=o.ar===1?1:0;if(ONLY){s.wx=s.x;s.x=ONLY}return s}
function out(s){return{p:s.p,saved:s.saved,lang:s.lang,x:s.wx||s.x,a:s.a,c:s.c,ar:s.ar,recent:s.recent}}
function mot(p){return p.motion==='none'?'none':p.motion==='red'||mq('(prefers-reduced-motion: reduce)')?'red':'full'}
function apply(s,v,x){var p=s.p,z=p.size/100,t=p.theme==='sys'?(mq('(prefers-color-scheme: dark)')?'dark':'light'):p.theme,c=['pk',s.x,'v2',s.lang,'v-'+v,'th-'+t,'m-'+mot(p),'ft-'+p.font,'ln'+p.line,'wd'+p.width];
if(/^(about|how|privacy|support)$/.test(v))c.push('v-inst');if(p.hc||mq('(prefers-contrast: more)'))c.push('hc');if(ONLY)c.push('one');if(p.calm)c.push('calm');if(p.quiet)c.push('quiet');if(p.space)c.push('spc');if(p.size>=130)c.push('big');if(p.size>=175)c.push('huge');
r.className=c.join(' ')+(x?' '+x:'');r.lang=s.lang;var y=r.style;y.setProperty('--rs',z);y.setProperty('--hs',(1+(z-1)*(z>1?.3:.6)).toFixed(3));y.setProperty('--us',(1+(z-1)*(z>1?.55:.5)).toFixed(3))}
var s=load(),v=r.getAttribute('data-v')||'home',j=r.getAttribute('data-j'),q=r.getAttribute('data-q')||'';
w.__pk={s:s,apply:apply,out:out,mot:mot,D:D,K:K};
/* a returning reader's homepage is put in order before it is shown (client.js). Only when this browser remembers an earlier visit; never for longer than 1.2 s */
var fd=0;if(v==='home'&&!r.getAttribute('data-c')&&r.getAttribute('data-f'))try{var m=JSON.parse(get('paksh:feed'));fd=m&&m.v===1&&m.on!==false&&m.f&&m.f.ids?1:0}catch(e){}if(get('paksh:group')==='stable')fd=0;
apply(s,v,s.lang==='hi'||fd?'wt':'');
var f=s.lang==='hi'?(s.x==='D'?'hindi':'hindi-normal'):s.x==='D'?'wall':'focus';if(s.p.font==='def')d.write('<link rel="preload" as="font" type="font/woff2" crossorigin href="/static/fonts/pk-'+f+'-1.woff2">');
var i=(r.getAttribute('data-i')||'').split('|');/* the lead photograph: Focus takes the upright one on a phone */i=i[s.x==='A'&&!mq('(min-width:900px)')?1:0]||'';if(/^(\/static\/photos\/[a-z0-9-]+\.webp|https:\/\/[\w.-]+\/[\w.\/%~:,;=@?&+()*!-]+)$/.test(i))d.write('<link rel="preload" as="image" fetchpriority="high"'+(i[0]==='h'?' referrerpolicy="no-referrer"':'')+' href="'+i.replace(/&/g,'&amp;')+'">');
d.write('<link rel="stylesheet" id="vcss" href="/static/ui/'+(s.x==='D'?'wall':'focus')+'.css'+q+'">');
if(s.lang==='hi'){if(j&&w.fetch)w.__pd=w.fetch(j).then(function(a){return a.ok?a.json():null}).catch(function(){return null});w.__wt=w.setTimeout(function(){r.classList.remove('wt')},2500)}
if(fd&&w.fetch){w.__pf=w.fetch('/data/ui/feed.json').then(function(a){return a.ok?a.json():null}).catch(function(){return null});if(s.lang!=='hi')w.__wt=w.setTimeout(function(){r.classList.remove('wt')},1200)}
})(window,document);
