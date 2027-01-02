"""No sideways scrolling and no cut-off words at any width: py tools/ux/sweep_widths.py URL [workers]. Both views, both languages, 320 to 1920."""
import gzip
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from playwright.sync_api import sync_playwright

URL, N = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 4
try:        # the first and the twentieth story of the copy that is served
    _r = json.loads(gzip.decompress(urllib.request.urlopen(URL + "/data/ui/feed.json").read()))["rows"]
    STORIES = ["/story/%d" % _r[0]["i"], "/story/%d" % _r[min(19, len(_r) - 1)]["i"]]
except OSError:
    STORIES = ["/story/33210", "/story/33450"]
PAGES = ["/", "/national", "/topics", "/section/economy", "/topic/Politics", *STORIES, "/instagram", "/login", "/storylines", "/blindspot", "/search?q=court", "/saved",
         "/sources", "/sources/The%20Hindu", "/about", "/method", "/corrections", "/contact", "/privacy", "/support", "/advertise", "/settings", "/nothing-here", "/all-topics"]
JS = r"""()=>{const d=document.documentElement,W=d.clientWidth,o=[];if(d.scrollWidth>W+1)o.push('page wider by '+(d.scrollWidth-W));
const rail=e=>{for(let n=e;n&&n!==document.body;n=n.parentElement){const s=getComputedStyle(n);if(/auto|scroll/.test(s.overflowX))return true}return false};
document.querySelectorAll('h1,h2,h3,p,a,button,span,li,b,label').forEach(e=>{if(!e.getClientRects().length||e.closest('[inert],[aria-hidden="true"],.wm,.blg'))return;const r=e.getBoundingClientRect(),s=getComputedStyle(e);if(s.visibility==='hidden'||r.width<2||/rect|inset/.test(s.clip+s.clipPath))return;
if((r.right>W+1||r.left<-1)&&!rail(e))o.push('outside: '+e.tagName+'.'+e.className+' '+e.textContent.trim().slice(0,30));
else if(/hidden|clip/.test(s.overflowX)&&s.textOverflow!=='ellipsis'&&e.scrollWidth>e.clientWidth+2&&e.clientWidth>0&&!e.querySelector('img'))o.push('cut: '+e.tagName+'.'+e.className+' '+e.textContent.trim().slice(0,30))});return[...new Set(o)].slice(0,6)}"""


def job(part):
    bad, n = [], 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        for v, lang in part:
            c = b.new_context(viewport={"width": 390, "height": 900}, reduced_motion="reduce")
            c.add_init_script("localStorage.setItem('paksh:v1',%s)" % json.dumps(json.dumps({"x": v, "c": v, "lang": lang})))
            g = c.new_page()
            for u in PAGES:
                g.goto(URL + u, wait_until="load")
                g.wait_for_timeout(600 if "search" in u else 80)
                for w in (320, 360, 390, 430, 700, 768, 899, 1024, 1280, 1440, 1920):
                    g.set_viewport_size({"width": w, "height": 900})
                    g.wait_for_timeout(25)
                    n += 1
                    for x in g.evaluate(JS):
                        bad.append((u, v, lang, w, x))
    return n, bad


todo = [(v, l) for v in "AD" for l in ("en", "hi")]
with ThreadPoolExecutor(N) as ex:
    res = list(ex.map(job, [t for t in (todo[i::N] for i in range(N)) if t]))
bad = [x for _, b in res for x in b]
print(sum(n for n, _ in res), "page widths checked;", len(bad), "problems")
seen = {}
for u, v, l, w, x in bad:
    seen.setdefault((v, l, x), []).append((u, w))
for k, y in list(seen.items())[:50]:
    print(*k, "x%d" % len(y), y[:4])
sys.exit(bool(bad))
