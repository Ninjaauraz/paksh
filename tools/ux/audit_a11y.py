"""Accessibility rules checked by machine on a served copy: py tools/ux/audit_a11y.py URL [workers]
Contrast (WCAG 1.4.3 and 1.4.11 for icons), names, labels, headings, landmarks, duplicate ids, target size (2.5.8), language marks,
in both views, both languages and four appearances. It cannot judge reading order, wording or a real screen reader."""
import gzip
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from playwright.sync_api import sync_playwright

URL = sys.argv[1]
N = int(sys.argv[2]) if len(sys.argv) > 2 else 4
try:        # the first and the twentieth story of the copy that is served
    _r = json.loads(gzip.decompress(urllib.request.urlopen(URL + "/data/ui/feed.json").read()))["rows"]
    STORIES = ["/story/%d" % _r[0]["i"], "/story/%d" % _r[min(19, len(_r) - 1)]["i"]]
except OSError:
    STORIES = ["/story/33210", "/story/33450"]
PAGES = ["/", "/national", "/topics", "/section/economy", "/topic/Politics", *STORIES, "/instagram", "/login", "/storylines", "/blindspot", "/search?q=court",
         "/saved", "/sources", "/sources/The%20Hindu", "/about", "/method", "/corrections", "/contact", "/privacy", "/support", "/advertise", "/settings", "/nothing-here"]
JS = r"""()=>{
const out=[],say=(r,e,x)=>out.push([r,(e.tagName+(e.id?'#'+e.id:'')+(e.className&&e.className.baseVal===undefined?'.'+String(e.className).trim().split(/\s+/).join('.'):'')).slice(0,60),x||'',(e.textContent||'').trim().slice(0,40)]);
const vis=e=>{if(!e.getClientRects().length)return false;const s=getComputedStyle(e);return s.visibility!=='hidden'&&!e.closest('[inert],[aria-hidden="true"],[hidden]')&&(e.checkVisibility?e.checkVisibility({opacityProperty:true,contentVisibilityAuto:true}):true)};
const cv=document.createElement('canvas').getContext('2d',{willReadFrequently:true}),P=c=>{cv.clearRect(0,0,1,1);cv.fillStyle='#000';cv.fillStyle=c;cv.fillRect(0,0,1,1);const d=cv.getImageData(0,0,1,1).data;return[d[0],d[1],d[2],d[3]/255]};
const mix=(a,b)=>[0,1,2].map(i=>a[i]*a[3]+b[i]*(1-a[3])).concat(1),L=c=>{const f=v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4};return .2126*f(c[0])+.7152*f(c[1])+.0722*f(c[2])};
const bg=e=>{let st=[];for(let n=e;n;n=n.parentElement){const s=getComputedStyle(n);if(s.backgroundImage!=='none'&&!(n===e&&/linear-gradient/.test(s.backgroundImage)&&s.backgroundSize!=='auto'))return null;const c=P(s.backgroundColor);if(c[3]>0){st.push(c);if(c[3]>=.999)break}if(['absolute','fixed'].includes(s.position)&&n!==e&&c[3]===0&&n.parentElement&&n.parentElement.querySelector(':scope>.im img,:scope>picture,:scope>img'))return null}let r=[255,255,255,1];for(const c of st.reverse())r=mix(c,r);return r};
const T=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;const seen=new Set();
while(n=T.nextNode()){const e=n.parentElement;if(!n.data.trim()||seen.has(e)||!vis(e)||/^(SCRIPT|STYLE|NOSCRIPT|OPTION)$/.test(e.tagName))continue;seen.add(e);if(e.closest('.im,.ph,[disabled],[aria-disabled="true"]'))continue;
 const r=e.getBoundingClientRect();if(r.width<2||r.height<2)continue;const im=[...document.images].some(i=>{const q=i.getBoundingClientRect();return q.width&&q.left<r.right&&q.right>r.left&&q.top<r.bottom&&q.bottom>r.top});if(im)continue;
 const b=bg(e);if(!b)continue;const s=getComputedStyle(e),f=mix(P(s.color),b),a=L(f),c=L(b),k=(Math.max(a,c)+.05)/(Math.min(a,c)+.05),px=parseFloat(s.fontSize),big=px>=24||(px>=18.66&&+s.fontWeight>=700);if(k<(big?3:4.5)-.01)say('contrast',e,k.toFixed(2)+' '+px.toFixed(0)+'px')}
const name=e=>{const l=e.getAttribute('aria-labelledby');return(e.getAttribute('aria-label')||(l&&l.split(' ').map(i=>(document.getElementById(i)||{}).textContent||'').join(' '))||(e.labels&&[...e.labels].map(x=>x.textContent).join(' '))||(e.matches('input,select,textarea')?'':e.textContent)||[...e.querySelectorAll('img[alt]')].map(x=>x.alt).join(' ')||e.title||'').trim()};
const F=[...document.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,[role=button],[role=radio],[role=switch],[tabindex="0"]')].filter(vis);
F.forEach(e=>{if(!name(e)&&!e.matches('[tabindex="0"]:not(a,button)'))say('no name',e);if(e.matches('input,select,textarea')&&!name(e))say('no label',e);
 const r=e.getBoundingClientRect();if(r.width<24||r.height<24){const inl=getComputedStyle(e).display==='inline'&&e.closest('p,li,dd');if(!inl&&F.some(o=>{if(o===e||o.contains(e)||e.contains(o))return false;const q=o.getBoundingClientRect(),dx=Math.max(q.left-(r.left+r.width/2),(r.left+r.width/2)-q.right,0),dy=Math.max(q.top-(r.top+r.height/2),(r.top+r.height/2)-q.bottom,0);return Math.hypot(dx,dy)<12}))say('small target',e,r.width.toFixed(0)+'x'+r.height.toFixed(0))}});
document.querySelectorAll('img').forEach(e=>{if(!e.hasAttribute('alt'))say('no alt',e)});
const ids={};document.querySelectorAll('[id]').forEach(e=>{if(ids[e.id])say('double id',e);ids[e.id]=1});
document.querySelectorAll('[aria-controls],[aria-labelledby],[aria-describedby]').forEach(e=>['aria-labelledby','aria-describedby'].forEach(a=>(e.getAttribute(a)||'').split(' ').filter(Boolean).forEach(i=>{if(!document.getElementById(i))say('dangling '+a,e,i)})));
const H=[...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].filter(vis);if(H.filter(h=>h.tagName==='H1').length!==1)say('h1 count',document.body,H.filter(h=>h.tagName==='H1').length);let p=0;H.forEach(h=>{const l=+h.tagName[1];if(l>p+1&&p)say('heading jump',h,p+'>'+l);p=l});
if(document.querySelectorAll('main').length!==1)say('main count',document.body);if(!document.title)say('title',document.body);
const nav=[...document.querySelectorAll('nav')].filter(vis);if(nav.length>1)nav.forEach(e=>{if(!e.getAttribute('aria-label')&&!e.getAttribute('aria-labelledby'))say('nav name',e)});
const hl=document.documentElement.lang;const W=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);while(n=W.nextNode()){const e=n.parentElement;if(!vis(e)||n.data.trim().length<12)continue;const deva=(n.data.match(/[\u0900-\u097F]/g)||[]).length>n.data.length/2,lat=(n.data.match(/[A-Za-z]/g)||[]).length>n.data.length/2,l=(e.closest('[lang]')||{}).lang||hl;if(deva&&!l.startsWith('hi'))say('language not marked',e,l);if(lat&&l.startsWith('hi')&&n.data.trim().split(/\s+/).length>4)say('language not marked',e,l)}
document.querySelectorAll('[role=radiogroup]').forEach(g=>{if(vis(g)&&g.querySelectorAll('[aria-checked="true"]').length!==1)say('radio group',g)});
return out}"""


def job(part):
    bad, n = {}, 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        for v, lang, look, width in part:
            c = b.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce")
            hc = look == "hc"
            c.add_init_script("localStorage.setItem('paksh:v1',%s)" % json.dumps(json.dumps({"x": v, "c": v, "lang": lang, "p": {"theme": "def" if hc else look, **({"hc": True} if hc else {})}})))
            g = c.new_page()
            for u in PAGES:
                g.goto(URL + u, wait_until="load")
                g.wait_for_timeout(700 if "search" in u else 120)
                n += 1
                for r in g.evaluate(JS):
                    bad.setdefault((r[0], r[1]), []).append((u, v, lang, look, width, r[2], r[3]))
                if u in ("/", "/story/33210"):          # the open panels
                    for k in ("read", "view", "menu"):
                        q = g.locator('[data-a="sheet"][data-v="%s"]' % k)
                        q = [e for e in q.all() if e.is_visible()][:1]
                        if q:
                            q[0].click()
                            g.wait_for_timeout(120)
                            for r in g.evaluate(JS):
                                bad.setdefault((r[0], r[1]), []).append((u + " panel " + k, v, lang, look, width, r[2], r[3]))
                            g.keyboard.press("Escape")
                            g.wait_for_timeout(80)
            c.close()
    return n, bad


todo = [(v, "en", look, 390) for v in "AD" for look in ("def", "light", "dark", "soft", "hc")] + [(v, "hi", "def", w) for v in "AD" for w in (390, 1280)] + [(v, "en", "def", 1280) for v in "AD"]
with ThreadPoolExecutor(N) as ex:
    res = list(ex.map(job, [todo[i::N] for i in range(N)]))
allbad = {}
for n, bad in res:
    for k, x in bad.items():
        allbad.setdefault(k, []).extend(x)
print(sum(n for n, _ in res), "pages checked;", len(allbad), "different findings")
for k, x in sorted(allbad.items(), key=lambda z: (z[0][0], -len(z[1]))):
    print(k[0], "|", k[1], "| x%d" % len(x), "|", *x[0], "|", sorted({"%s%s-%s" % (y[1], y[2], y[3]) for y in x})[:8])
sys.exit(bool(allbad))
