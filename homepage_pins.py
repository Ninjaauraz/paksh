"""Pins and boosts for the homepage. Only the founder sets them.

    py homepage_pins.py list
    py homepage_pins.py pin 33950 national --hours 4 --by "Ambuj"
    py homepage_pins.py boost 33950 national 0.05 --hours 4 --by "Ambuj"
    py homepage_pins.py remove 33950

Kinds and their longest time: breaking 2 h, national 6 h, international 6 h, advisory 12 h, exceptional 24 h. At most two pins
at once. The list is kept beside the database, never in the public code; only the story number, the kind and the times reach the
site. It takes effect with the next ordinary update. A hold always outranks a pin."""
import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import reader_feed as F


def pins_file():
    if os.environ.get("PAKSH_PINS_FILE"):
        return Path(os.environ["PAKSH_PINS_FILE"])
    import paksh_paths
    d = paksh_paths.configured_data_dir()
    return Path(d) / "editorial" / "homepage_pins.json" if d else None


def main(argv=None, now=None):
    now = now or datetime.now(timezone.utc)
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("list", "pin", "boost", "remove"))
    ap.add_argument("id", nargs="?", type=int)
    ap.add_argument("kind", nargs="?")
    ap.add_argument("v", nargs="?", type=float)
    ap.add_argument("--hours", type=float)
    ap.add_argument("--by", default="")
    a = ap.parse_args(argv)
    f = pins_file()
    if f is None:
        sys.exit("The data folder is not set up on this computer.")
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    live = F.load_pins(f, now)
    if a.what != "list":
        if not a.id:
            sys.exit("Give the story number.")
        d = {k: [p for p in d.get(k) or [] if p["id"] != a.id] for k in ("pins", "boosts")}
    if a.what in ("pin", "boost"):
        p = {"id": a.id, "kind": a.kind, "by": a.by, "at": now.isoformat(timespec="minutes"),
             "until": (now + timedelta(hours=a.hours or 0)).isoformat(timespec="minutes")}
        if a.what == "boost":
            if not a.v or not 0 < a.v <= F.BOOST:
                sys.exit("A boost is more than 0 and at most %s." % F.BOOST)
            p["v"] = a.v
        elif len([x for x in live["pins"] if x["id"] != a.id]) >= F.PINS:
            sys.exit("Two stories are pinned already. Remove one first.")
        try:
            F.check_pin(p)
        except ValueError as e:
            sys.exit("Refused: %s." % e)
        d[a.what + "s"].append(p)
    if a.what != "list":
        f.parent.mkdir(parents=True, exist_ok=True)
        t = f.with_suffix(".tmp")
        t.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        t.replace(f)
        live = F.load_pins(f, now)
    for k in ("pins", "boosts"):
        for p in live[k]:
            print("%s  %s  %s  until %s  by %s%s" % (k[:-1], p["id"], p["kind"], p["until"], p["by"], "  +%s" % p["v"] if "v" in p else ""))
    if not live["pins"] and not live["boosts"]:
        print("Nothing is pinned.")


if __name__ == "__main__":
    main()
