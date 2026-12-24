"""pair_benchmark.py - what would the current "same story" rule do with each hand-judged pair?  Reads a database COPY, writes nothing.

    PAKSH_DATA_DIR=<folder of a copy> py tools/pair_benchmark.py [--json f]
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if not os.environ.get("PAKSH_DATA_DIR"):
    sys.exit("Set PAKSH_DATA_DIR to the folder of a database copy first.")
import cluster
import database

pairs = json.loads((ROOT / "tests" / "data" / "story_pairs.json").read_text(encoding="utf-8"))["pairs"]


def no_new(texts):
    raise LookupError("%d texts have no stored meaning-vector" % len(texts))


def load(i):
    arts = database.get_event_articles(i)
    langs = [a["language"] for a in arts]
    out = {"n": len(arts), "keywords": cluster.merge_keywords(arts), "lang": max(set(langs), key=langs.count)}
    try:
        out["centroid"] = cluster.cluster_centroid([cluster._text_of(a) for a in arts], lambda t: cluster.cached_embedder(t, no_new))
    except LookupError as e:
        out["centroid"], out["missing"] = None, str(e)
    return out


ev = {i: load(i) for p in pairs for i in (p["a"], p["b"])}
rows = []
for p in pairs:
    a, b = ev[p["a"]], ev[p["b"]]
    if a["centroid"] is None or b["centroid"] is None:
        rows.append({**p, "verdict": "not measurable"})
        continue
    sim = float(a["centroid"] @ b["centroid"])
    shared = len(a["keywords"] & b["keywords"])
    walled = [i for i in (p["a"], p["b"]) if len(ev[i]["keywords"]) > cluster.XMERGE_MAX_EVENT_KW]
    joins = bool(cluster.find_duplicate_event_groups([{**a, "event_id": p["a"]}, {**b, "event_id": p["b"]}]))
    rows.append({**p, "sim": round(sim, 3), "shared_words": shared, "words": [len(a["keywords"]), len(b["keywords"])], "too_broad": walled,
                 "verdict": "left alone (too broad)" if walled else "would join" if joins else "kept apart"})
for r in rows:
    print("%d/%d  %-22s %-24s sim=%s shared=%s words=%s" % (r["a"], r["b"], r["label"], r["verdict"], r.get("sim"), r.get("shared_words"), r.get("words")))
if "--json" in sys.argv:
    Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
