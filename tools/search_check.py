"""search_check.py - ask the finished build real questions in English and Hindi and record relevance and speed.  py tools/search_check.py [--json f]"""
import json
import re
import sys
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import preview_site

EN = [("exact headline", None), ("part of a headline", "repo rate"), ("person", "Rahul Gandhi"), ("organisation", "Reserve Bank of India"), ("publication", "The Hindu"),
      ("topic", "cricket"), ("historical", "cloudburst"), ("several words", "supreme court verdict bail"), ("mixed languages", "budget बजट"), ("empty", ""),
      ("unknown", "zzqxv"), ("punctuation", "U.S. tariffs, India!"), ("number", "5.25%")]
HI = [("exact headline", None), ("part of a headline", "रेपो दर"), ("person", "राहुल गांधी"), ("organisation", "सुप्रीम कोर्ट"), ("publication", "दैनिक भास्कर"),
      ("topic", "क्रिकेट"), ("historical", "बाढ़"), ("several words", "दिल्ली हाई कोर्ट"), ("mixed languages", "RBI रेपो"), ("empty", ""),
      ("unknown", "झझझझझ"), ("punctuation", "मोदी, राहुल!"), ("number", "2026")]
srv = preview_site.server(0)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % srv.server_port
front = json.loads((preview_site.SITE / "data" / "front.json").read_text(encoding="utf-8"))["events"]
out = []
norm = lambda s: re.sub("[\u093c\u200c\u200d]", "", s or "").lower()
with sync_playwright() as p:
    b = p.chromium.launch()
    for lang, qs in (("en", EN), ("hi", HI)):
        c = b.new_context(viewport={"width": 1280, "height": 900})
        c.route("**/*", lambda r: r.continue_() if r.request.url.startswith((BASE, "data:")) else r.abort())
        pg = c.new_page()
        pg.goto(BASE + "/search?lang=" + lang, wait_until="domcontentloaded")
        box = pg.locator('input:visible').first
        box.wait_for()
        for kind, q in qs:
            q = front[3]["title" if lang == "en" else "title_hi"] if q is None else q
            box.fill("")
            pg.wait_for_timeout(400)
            t0 = time.time()
            box.fill(q)
            if q:
                pg.wait_for_function("q=>{const m=document.querySelector('main');const h=[...m.querySelectorAll('h2[role=status],p[role=status]')].map(x=>x.innerText).join(' ');return h.includes(q)||/No stories match|कोई ख़?बर/.test(m.innerText)}", arg=q, timeout=30000)
            ms = round((time.time() - t0) * 1000)
            pg.wait_for_timeout(2500 if kind in ("historical",) else 300)
            heads = pg.locator("main h3").all_inner_texts()[:10]
            words = re.findall(r"\d+(?:[.,]\d+)+|\w[\w\u0900-\u097f]*", norm(q))
            hits = sum(all(w in norm(h) for w in words) for h in heads) if words else 0
            n = re.search(r"(\d[\d,]*) (?:stor|ख़)", " ".join(pg.locator("main h2[role=status]").all_inner_texts()))
            pubs = [x for x in pg.locator('main p a[href^="/source/"]').all_inner_texts()]
            row = {"lang": lang, "kind": kind, "query": q, "results": int(n[1].replace(",", "")) if n else len(heads), "first10_with_all_words_in_headline": hits, "shown": len(heads), "ms": ms, "publications": pubs, "first": heads[0] if heads else ""}
            out.append(row)
            print("%s %-18s %-30s results=%-5s headline hits=%d/%d  %4d ms  %s" % (lang, kind, q[:30], row["results"], hits, len(heads), ms, ", ".join(pubs)))
        c.close()
    b.close()
if "--json" in sys.argv:
    json.dump(out, open(sys.argv[sys.argv.index("--json") + 1], "w", encoding="utf-8"), indent=1, ensure_ascii=False)
