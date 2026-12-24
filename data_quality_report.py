#!/usr/bin/env python3
"""
data_quality_report.py - read-only quality audit of the stories Paksh publishes.

    py data_quality_report.py                 # summary with example story IDs
    py data_quality_report.py --json out.json # everything, for a closer look

Reports problems for a person to judge. It never edits, merges, hides or deletes anything, uses no AI and no
network. Takes about a minute on the full database.
"""
import argparse
import collections
import json
import re
import sqlite3
import sys
from datetime import datetime, timedelta

import database
import paksh_paths

DEVA = re.compile(r"[\u0900-\u097F]")
# Letters of a third script, or Latin letters fused into a Hindi word: a sign the translation model slipped.
MIXED = re.compile(r"[\u0400-\u04FF\u0600-\u06FF\u0980-\u0DFF\u3040-\u30FF\u4E00-\u9FFF\uAC00-\uD7AF]|[\u0900-\u097F][A-Za-z]|[A-Za-z][\u0900-\u097F]")
META = re.compile(r"\b(provided (articles?|coverage|text|sources?|information|snippets?)|the (articles?|coverage) (do|does) not (provide|contain|mention|specify)|as an ai\b|no (specific )?(details|information) (is|are|was|were) (provided|available|given))", re.I)


def ro():
    c = sqlite3.connect("file:%s?mode=ro" % paksh_paths.db_path().as_posix(), uri=True)
    c.row_factory = sqlite3.Row
    return c


def audit(recent_n=1500):
    ev = [e for e in database.get_all_events(include_incomplete=True) if e.get("content_complete") is not False and e.get("evidence_status") not in ("NEEDS_REVIEW", "INSUFFICIENT_EVIDENCE")]
    out = collections.OrderedDict()

    def add(key, what, ids, of):
        out[key] = {"what": what, "count": len(ids), "of": of, "examples": list(ids)[:12]}

    n = len(ev)
    add("empty_headline", "headline says there is no news (would confuse a reader)", [e["id"] for e in ev if database.is_empty_headline(e.get("title"))], n)
    add("meta_summary", "summary talks about 'the provided articles' instead of the event", [e["id"] for e in ev if META.search(e.get("summary") or "")], n)
    add("no_summary", "no summary", [e["id"] for e in ev if not (e.get("summary") or "").strip()], n)
    add("no_hindi_title", "no Hindi headline", [e["id"] for e in ev if not (e.get("title_hi") or "").strip()], n)
    add("hindi_title_not_hindi", "Hindi headline has no Devanagari", [e["id"] for e in ev if (e.get("title_hi") or "").strip() and not DEVA.search(e["title_hi"])], n)
    add("hindi_title_mixed_script", "Hindi headline has another script inside a word", [e["id"] for e in ev if MIXED.search(e.get("title_hi") or "")], n)
    add("hindi_summary_not_hindi", "Hindi summary has no Devanagari", [e["id"] for e in ev if (e.get("summary_hi") or "").strip() and not DEVA.search(e["summary_hi"])], n)
    add("english_title_in_hindi", "English headline is in Devanagari", [e["id"] for e in ev if DEVA.search(e.get("title") or "")], n)
    add("no_publish_time", "no publish time recorded (the page falls back to when Paksh first processed it)", [e["id"] for e in ev if not e.get("published_at")], n)
    add("no_image", "no picture", [e["id"] for e in ev if not e.get("image_url")], n)
    img = collections.defaultdict(list)
    for e in ev:
        if e.get("image_url"):
            img[e["image_url"]].append(e["id"])
    add("shared_image", "same picture on 4+ stories (usually a publication's logo)", [i for v in img.values() if len(v) >= 4 for i in v], n)
    t = collections.defaultdict(list)
    for e in ev:
        t[(e.get("title") or "").strip().lower()].append(e["id"])
    add("same_headline", "two or more stories with an identical headline", [i for v in t.values() if len(v) > 1 for i in v], n)

    # bias bar: recompute one-vote-per-publisher from the stored articles and compare with what is published
    recent = ev[:recent_n]
    con = ro()
    votes = collections.defaultdict(lambda: collections.defaultdict(set))
    size, titles = collections.Counter(), collections.defaultdict(list)
    ids = [e["id"] for e in recent]
    for i in range(0, len(ids), 500):
        q = "SELECT event_id, source, title, published FROM articles WHERE event_id IN (%s)" % ",".join("?" * len(ids[i:i + 500]))
        for a in con.execute(q, ids[i:i + 500]):
            size[a["event_id"]] += 1
            titles[a["event_id"]].append(((a["source"] or ""), re.sub(r"\W+", " ", (a["title"] or "").lower()).strip()))
    con.close()
    add("repeated_article", "same publication and headline listed twice inside one story (recent stories)",
        [k for k, v in titles.items() if len(v) != len(set(v))], len(recent))
    add("very_large", "more than 100 articles in one story (check it is really one event)", [k for k, v in size.most_common() if v > 100], len(recent))

    # fragmentation: recent stories so alike they may be the same event
    try:
        import numpy as np
        import storylines
        cen = storylines._centroids(recent)
        keys = [e for e in recent if e["id"] in cen]
        M = np.stack([cen[e["id"]] for e in keys])
        S = M @ M.T
        when = [datetime.fromisoformat((e.get("published_at") or e["created_at"])[:19]) for e in keys]
        pairs = []
        for i, j in zip(*np.where(np.triu(S, 1) >= 0.90)):
            if abs(when[i] - when[j]) <= timedelta(days=2):
                pairs.append((round(float(S[i, j]), 3), keys[i]["id"], keys[j]["id"], keys[i]["title"], keys[j]["title"]))
        pairs.sort(reverse=True)
        add("possible_split_story", "pairs of recent stories that look like one event (similarity 0.90+, within 2 days)", [p[1:3] for p in pairs], len(recent))
        out["possible_split_story"]["detail"] = pairs[:60]
        out["possible_split_story"]["stories_involved"] = len({x for p in pairs for x in p[1:3]})
    except Exception as e:                                        # noqa: BLE001 - optional part
        out["possible_split_story"] = {"what": "not measured: %s: %s" % (type(e).__name__, e), "count": 0, "of": 0, "examples": []}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    a = ap.parse_args()
    rep = audit()
    for k, v in rep.items():
        print("%6d of %-6d %-26s %s\n%17s e.g. %s" % (v["count"], v["of"], k, v["what"], "", v["examples"][:6]))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
