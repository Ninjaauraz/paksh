"""measure_pages.py - screenshots and loading numbers for a running copy of Paksh. Reads pages like a visitor; one page at a time.

    py tools/measure_pages.py https://paksh.news OUTDIR            the live site (a handful of page views)
    py tools/measure_pages.py http://localhost:8095 OUTDIR         a preview started with preview_site.py
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE, OUT = sys.argv[1].rstrip("/"), Path(sys.argv[2])
STORY = sys.argv[3] if len(sys.argv) > 3 else "30806"
PAGES = {"home": "/", "story": "/story/" + STORY, "gaps": "/blindspot", "sources": "/sources", "search": "/search?q=budget", "topic": "/topic/Politics"}
OBS = """(()=>{window.__m={lcp:0,cls:0,long:0};
new PerformanceObserver(l=>l.getEntries().forEach(e=>__m.lcp=e.startTime)).observe({type:'largest-contentful-paint',buffered:true});
new PerformanceObserver(l=>l.getEntries().forEach(e=>{if(!e.hadRecentInput)__m.cls+=e.value})).observe({type:'layout-shift',buffered:true});
new PerformanceObserver(l=>l.getEntries().forEach(e=>__m.long+=Math.max(0,e.duration-50))).observe({type:'longtask',buffered:true});})()"""
OUT.mkdir(parents=True, exist_ok=True)
res = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    for dev, vw, mob in (("mobile", {"width": 390, "height": 844}, True), ("desktop", {"width": 1280, "height": 900}, False)):
        for name, path in PAGES.items():
            c = b.new_context(viewport=vw, is_mobile=mob, has_touch=mob, device_scale_factor=1)
            pg = c.new_page()
            pg.add_init_script(OBS)
            cdp = c.new_cdp_session(pg)
            cdp.send("Network.enable")
            if mob:   # a mid-range phone on 4G
                cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 150, "downloadThroughput": 1.6e6 / 8, "uploadThroughput": 7.5e5 / 8})
                cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
            n = {"bytes": 0, "requests": 0, "failed": []}
            cdp.on("Network.loadingFinished", lambda e, n=n: n.__setitem__("bytes", n["bytes"] + e["encodedDataLength"]))
            pg.on("request", lambda r, n=n: n.__setitem__("requests", n["requests"] + 1))
            pg.on("response", lambda r, n=n: r.status >= 400 and n["failed"].append("%d %s" % (r.status, r.url[:90])))
            pg.on("requestfailed", lambda r, n=n: n["failed"].append("fail " + r.url[:90]))
            pg.goto(BASE + path, wait_until="load", timeout=60000)
            try:
                pg.wait_for_load_state("networkidle", timeout=20000)
            except Exception:
                pass
            pg.wait_for_timeout(700)
            m = pg.evaluate("()=>({...__m,overflow:document.documentElement.scrollWidth-innerWidth,height:document.documentElement.scrollHeight,nodes:document.querySelectorAll('*').length})")
            res["%s/%s" % (dev, name)] = {"lcp_ms": round(m["lcp"]), "cls": round(m["cls"], 3), "blocking_ms": round(m["long"]), "kb": round(n["bytes"] / 1024), "requests": n["requests"],
                                          "overflow_px": m["overflow"], "page_height": m["height"], "nodes": m["nodes"], "failed": sorted(set(n["failed"]))[:6]}
            pg.screenshot(path=str(OUT / ("%s-%s.jpg" % (name, dev))), type="jpeg", quality=62)
            c.close()
    b.close()
(OUT / "numbers.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
for k, v in res.items():
    print(k, json.dumps(v))
