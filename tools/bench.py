"""bench.py - compare two finished builds under identical conditions on this computer.

    py tools/bench.py NAME=http://localhost:PORT [NAME=...] --runs 5 --story 30933 --json out.json [--pages home,topic]

Same machine, browser, phone profile (4x slower processor, 1.6 Mbit/s, 150 ms) and server program for every build. Builds
take turns inside each run, so a busy moment on the computer hits all of them. Outside pictures are blocked: they come from
news sites, vary from minute to minute, and are the same for every build. Reports the median and the slowest run.
"""
import argparse
import json
import statistics
import time

from playwright.sync_api import sync_playwright

OBS = """(()=>{window.__m={lcp:0,cls:0,tbt:0,fcp:0,inp:0,el:''};
const on=(t,f,x)=>{try{new PerformanceObserver(l=>l.getEntries().forEach(f)).observe(Object.assign({type:t,buffered:true},x||{}))}catch(e){}};
on('largest-contentful-paint',e=>{__m.lcp=e.startTime;const n=e.element;__m.el=n?n.tagName+':'+(n.textContent||'').trim().slice(0,40):''});
on('paint',e=>{if(e.name==='first-contentful-paint')__m.fcp=e.startTime});
on('layout-shift',e=>{if(!e.hadRecentInput)__m.cls+=e.value});
on('longtask',e=>{__m.tbt+=Math.max(0,e.duration-50)});
on('event',e=>{__m.inp=Math.max(__m.inp,e.duration)},{durationThreshold:16});})()"""


def one(b, base, path, warm=False):
    c = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
    pg = c.new_page()
    pg.add_init_script(OBS)
    cdp = c.new_cdp_session(pg)
    cdp.send("Network.enable")
    # Not page.route(): that also switches the browser's own cache off, which would falsify --warm.
    cdp.send("Network.setBlockedURLs", {"urls": ["https://*"]})
    cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 150, "downloadThroughput": 200000, "uploadThroughput": 93750})
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    n = {"kb": 0}
    cdp.on("Network.loadingFinished", lambda e: n.__setitem__("kb", n["kb"] + e["encodedDataLength"] / 1024))
    for _ in range(2 if warm else 1):
        n["kb"] = 0
        t0 = time.time()
        pg.goto(base + path, wait_until="commit")
        pg.wait_for_function("()=>document.querySelector('#main .pk-page') && !document.querySelector('.skel') && document.querySelector('#main a[href^=\"/story/\"], #main h1')", timeout=60000)
        usable = (time.time() - t0) * 1000
        pg.wait_for_timeout(2500)
        m = pg.evaluate("()=>__m")
    m.update(usable=usable, kb=n["kb"])
    try:
        pg.locator("header button").first.click(timeout=2000)
        pg.wait_for_timeout(300)
        m["inp"] = pg.evaluate("()=>__m.inp")
    except Exception:
        m["inp"] = None
    c.close()
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("builds", nargs="+")
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--story", default="30933")
    ap.add_argument("--pages", default="home,story,gaps,topic,search")
    ap.add_argument("--warm", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args()
    P = {"home": "/", "story": "/story/" + a.story, "gaps": "/blindspot", "topic": "/topic/Politics", "search": "/search?q=budget",
         "hindi": "/?lang=hi", "sources": "/sources"}
    builds = [x.split("=", 1) for x in a.builds]
    raw = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for _ in range(a.runs):
            for pg in a.pages.split(","):
                for name, base in builds:
                    try:
                        raw.setdefault((pg, name), []).append(one(b, base, P[pg], a.warm))
                    except Exception as e:                       # noqa: BLE001 - a page that never becomes usable is a result
                        print("FAILED", name, pg, str(e).splitlines()[0][:120])
        b.close()
    out = {}
    for (pg, name), rs in raw.items():
        g = lambda k: [r[k] for r in rs if r.get(k) is not None]
        o = {k: round(statistics.median(g(k)), 3 if k == "cls" else 0) for k in ("fcp", "lcp", "usable", "tbt", "kb", "cls", "inp") if g(k)}
        o.update(lcp_slowest=round(max(g("lcp"))), runs=len(rs), lcp_element=rs[-1]["el"])
        out["%s/%s" % (pg, name)] = o
        print("%-14s %s" % ("%s/%s" % (pg, name), json.dumps(o, ensure_ascii=True)))
    if a.json:
        json.dump(out, open(a.json, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
