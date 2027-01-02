/* Small helpers without any page in them (UX-005), so they can be tested in Node: installing, resuming, reading a pasted number or link. */
const INVITE={after:30,idle:20,still:2,quietDays:14,most:2,key:'paksh:install'};
/* which way this browser offers. prompt: it gave a beforeinstallprompt event */
function platform(o){const{ua:u='',touch=0,standalone=false,prompt=false,installed=false}=o||{},ios=/iPhone|iPod/.test(u),ipad=/iPad/.test(u)||/Macintosh/.test(u)&&touch>1,and=/Android/.test(u),P=(id,way,invite=way!=='none')=>({id,way,invite:invite&&!installed});
 if(standalone)return P('standalone','none');if(installed)return P('installed','none');
 if(/Instagram/.test(u))return P('instagram','leave',false);/* opening another browser is a detour: only on request */
 if(/FBAN|FBAV|FB_IAB|Line\/|Twitter|LinkedInApp|Snapchat|MicroMessenger|; wv\)|GSA\/|WhatsApp/.test(u)||(ios||ipad)&&!/Safari\//.test(u))return P('restricted','leave',false);
 if(ios)return P(/CriOS|FxiOS|EdgiOS/.test(u)?'ios-other':'iphone','steps');if(ipad)return P('ipad','steps');
 if(and){const other=/SamsungBrowser|EdgA|OPR|Firefox/.test(u)||!/Chrome\//.test(u);return other?P('android-other','steps'):P('android',prompt?'prompt':'steps',prompt)}/* Chrome and Edge say when they can install. When they do not, Paksh may be installed already: nothing is asked */
 if(/Edg\//.test(u))return P('edge',prompt?'prompt':'steps',prompt);if(/Firefox\//.test(u))return P('unsupported','none');if(/Chrome\//.test(u))return P('chrome',prompt?'prompt':'steps',prompt);
 const m=/Macintosh/.test(u)&&/Version\/(\d+)/.exec(u);return m&&+m[1]>=17?P('mac','steps'):P('unsupported','none')}
/* counts seconds of real use, and remembers how often the invitation was turned down */
class Invite{
 constructor({store=null,now=Date.now,rules={},secs=0}={}){this.R=Object.assign({},INVITE,rules);this.store=store;this.now=now;this.secs=secs;this.touched=0;this.m={n:0,at:0,done:false};this.blind=!store;
  try{const k=this.R.key+':t';store.setItem(k,'1');store.removeItem(k);const m=JSON.parse(store.getItem(this.R.key));if(m&&Number.isFinite(m.n))this.m={n:m.n,at:+m.at||0,done:m.done===true}}catch(e){if(!(e instanceof SyntaxError))this.blind=true}}
 save(){try{this.store.setItem(this.R.key,JSON.stringify(this.m));return true}catch(e){return false}}
 act(){this.touched=this.now()}
 second(visible=true){if(visible&&this.touched&&this.now()-this.touched<=this.R.idle*1e3)this.secs++;return this.secs}
 /* with storage blocked a "Not now" could not be kept, so nothing is asked */
 get allowed(){const m=this.m;return!this.blind&&!m.done&&m.n<this.R.most&&(!m.at||this.now()-m.at>=this.R.quietDays*864e5)}
 ready({plat,free=true,still=99}){return!!plat.invite&&this.allowed&&this.secs>=this.R.after&&free&&still>=this.R.still&&this.now()-this.touched<=this.R.idle*1e3}
 no(){this.m.n++;this.m.at=this.now();this.save()}asked(){this.m.at=this.now();this.save()}yes(){this.m.done=true;this.save()}gone(){this.m.done=false;this.save()}reset(){this.m={n:0,at:0,done:false};this.save()}}
/* where the reader stopped: the paragraph, not a pixel, so it survives another text size, language or design */
class Places{
 constructor({store=null,key='paksh:places',max=60}={}){this.store=store;this.key=key;this.max=max;this.m={};try{const m=JSON.parse(store.getItem(key));if(m&&typeof m==='object'&&!Array.isArray(m))this.m=m}catch(e){}}
 set(id,para,of,at){if(para<1||para>=of-1)delete this.m[id];else this.m[id]=[para,of,at];const k=Object.keys(this.m);if(k.length>this.max)k.sort((a,b)=>this.m[a][2]-this.m[b][2]).slice(0,k.length-this.max).forEach(x=>delete this.m[x]);try{this.store.setItem(this.key,JSON.stringify(this.m))}catch(e){}}
 get(id,of){const p=this.m[id];return Array.isArray(p)&&p[0]>0&&p[0]<of?p[0]:0}
 clear(){const was=this.m;this.m={};try{this.store.removeItem(this.key)}catch(e){}return was}restore(m){this.m=m;try{this.store.setItem(this.key,JSON.stringify(m))}catch(e){}}}
/* what a reader copies off a share card or the address bar: {kind:'none'|'id'|'badurl'|'words'} */
const digits=s=>String(s).replace(/[०-९]/g,c=>'०१२३४५६७८९'.indexOf(c));
function parseQ(q){const raw=digits(String(q||'')).trim();if(!raw)return{kind:'none'};
 if(/^(?:https?:)?\/\//i.test(raw)||/^[\w-]+(?:\.[\w-]+)*\.(?:news|com|in|org|net|app|co)(?:[\/?#:]|$)/i.test(raw)){
  const m=raw.replace(/^https?:/i,'').replace(/^\/\//,'').match(/^([^\/?#\s]+)([^?#\s]*)/)||[],host=(m[1]||'').toLowerCase().replace(/^www\./,'').replace(/:\d+$/,''),id=(m[2]||'').match(/^\/(?:hi\/|en\/)?story\/0*([1-9]\d{0,8})(?=$|[\/).,;!]|-)/);
  return host!=='paksh.news'?{kind:'badurl',why:'other'}:id?{kind:'id',id:+id[1],url:true}:{kind:'badurl',why:'notstory'}}
 /* the first stories have numbers of one and two digits. A bare number, or "No 1", may also be a word of a headline: then both are looked up */
 const n=raw.match(/^((?:story|article|paksh|खबर|ख़बर|पक्ष)\s*(?:no\.?|number|id|नंबर|संख्या)?\s*[:#]?\s*|no\.?\s*|#\s*)?0*([1-9]\d{0,8})[.,]?$/i);
 return n?{kind:'id',id:+n[2],words:!n[1]||/^no/i.test(n[1])}:{kind:'words',q:raw}}
/* An edition is late after three times the usual gap. Updates start every 180 minutes */
const GAP_MIN=180,isLate=(collected,now)=>collected>0&&now-collected>GAP_MIN*3*6e4;
/* The comparison group of the homepage experiment. null: not taking part */
function groupOf({on=false,consent=false,store=null,rand=Math.random,ends=0,now=Date.now(),key='paksh:group'}={}){if(!on||!consent||ends&&now>ends)return null;try{let g=store.getItem(key);if(g!=='stable'&&g!=='adaptive'){g=rand()<.1?'stable':'adaptive';store.setItem(key,g);if(store.getItem(key)!==g)return null}return g}catch(e){return null}}
