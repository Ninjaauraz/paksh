"""The published site, arranged for a free Cloudflare Pages project. Reads the built site, never changes it, contacts nobody.

    py tools/cloudflare/build.py C:/paksh_project/paksh/_site OUT

Free limits (developers.cloudflare.com/pages/platform/limits): 20,000 files, 25 MiB a file. Stories and their data go into
bundles of 32 (_b/), which worker.js opens at the same addresses as today. The older picture cards (og/v2) are left out; their
addresses lead to the branded card. Stops without a result when a story on hold is found or a limit is passed."""
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
MAX_FILES, MAX_BYTES = 19000, 25 * 1024 * 1024
ROOM = 17000      # the stories' plain files may fill the folder only up to here
PACKS = 5000      # more bundles than this, and each bundle takes twice as many numbers
# Programs that read whole sites to train AI. Off until the owner says so (INF-001). Search engines, link previews and a reader's own
# question to an assistant (Claude-User, ChatGPT-User, Perplexity-User) have other names and stay welcome. A request, not a lock.
AI_RULES = False
AI_TRAINING = ("ClaudeBot", "GPTBot", "CCBot", "Google-Extended", "Applebot-Extended", "Bytespider", "meta-externalagent")
MIB24 = 24 * 1024 * 1024
RECENT = 3        # how many of the newest thousands of stories are plain files (two files each; the host allows 20,000 in all)


def plan(ids, other):
    """How many numbers a bundle holds (as a power of two), and which newest thousands are plain files too. Rolls on by itself: the
    newest thousands replace the oldest of them, and there are never more files than fit."""
    top, shift = max(ids), 5
    while top >> shift > PACKS:
        shift += 1
    files, near = other + len({i >> shift for i in ids}), []
    for n in sorted({i // 1000 for i in ids if i >= 10000}, reverse=True)[:RECENT]:
        more = 2 * sum(str(i).startswith(str(n)) for i in ids)
        if files + more > ROOM:
            break
        files, near = files + more, near + [n]
    return shift, near[::-1], files


def held_now(site):
    """The list beside the site (the production folder's own, also when this program runs from another folder) and the one here."""
    out = set()
    for f in {site.parent / "editorial_holds.json", ROOT / "editorial_holds.json"}:
        if f.is_file():
            out |= {str(h["id"]) for h in json.loads(f.read_text(encoding="utf-8"))["holds"]}
    return out


def prints(site):
    """A fingerprint for every file. Git's own where the edition is committed: an update writes every file anew, and only the content
    says what changed. Otherwise size and time."""
    def git(*a):
        r = subprocess.run(["git", "--no-optional-locks", "-C", str(site), *a], capture_output=True)
        return None if r.returncode else r.stdout
    L = git("ls-tree", "-r", "-z", "HEAD", ".") if git("status", "--porcelain", "--", ".") == b"" else None
    if L:
        return {n.decode(): h.split()[2].decode() for h, n in (x.split(b"\t", 1) for x in L.split(b"\0") if x)}
    out = {}
    for d, _, names in os.walk(site):
        for n in names:
            x = os.stat(os.path.join(d, n))
            out[Path(d, n).relative_to(site).as_posix()] = "%d %d" % (x.st_size, x.st_mtime_ns)
    return out


def name(rel):          # names with spaces or signs get a plain one; worker.js knows the way
    return "_t/%s.html" % re.sub(r"[^a-z0-9]+", "-", unquote(Path(rel).stem).lower()).strip("-") if rel.startswith("topic/") else rel


def stop(why):
    raise SystemExit("STOPPED, nothing to upload: " + why)


def pack(data):
    return gzip.compress(data, 9, mtime=0)


def bundle(g):
    n, ids, site, tmp = g[0], g[1], Path(g[2]), Path(g[3])
    index, body, at = {}, [], 0
    for k in sorted(ids, key=int):
        e = []
        for f in (site / "story" / (k + ".html"), site / "data" / "events" / (k + ".json")):
            raw = f.read_bytes()
            z = pack(raw)
            e += [at, len(z), hashlib.sha256(raw).hexdigest()[:12]]
            at += len(z)
            body.append(z)
        index[k] = e
    head = json.dumps(index, separators=(",", ":")).encode()
    (tmp / "_b" / ("%d.bin" % n)).write_bytes(len(head).to_bytes(4, "big") + head + b"".join(body))


def main(site, out):
    t0 = time.time()
    if not (site / "index.html").is_file() or not (site / "vercel.json").is_file():
        stop("%s is not a finished site" % site)
    if out.exists() and not (out / "_worker.js").is_file():
        stop("%s exists and was not made by this program" % out)
    held = held_now(site)
    routes = json.loads((site / "vercel.json").read_text(encoding="utf-8"))["routes"]
    tmp = out.with_name(out.name + ".building")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)

    # 1) stories and their data
    html = {p.stem: p for p in (site / "story").glob("*.html")}
    data = {p.stem: p for p in (site / "data" / "events").glob("*.json")}
    if set(html) != set(data) or not all(k.isdigit() for k in html):
        stop("%d pages and %d data files do not belong together" % (len(html), len(data)))
    if held & set(html):
        stop("on hold but still in the site: %s. Make a new edition first (an update, or: paksh.bat export)" % sorted(held & set(html)))
    other = sum(len(names) for d, _, names in os.walk(site) if not (Path(d).relative_to(site).as_posix() + "/").startswith(("story/", "data/events/", "static/og/v2/")))
    shift, near, _ = plan([int(k) for k in html], other)
    groups = {}
    for k in html:
        groups.setdefault(int(k) >> shift, []).append(k)
    (tmp / "_b").mkdir()
    # what has not changed since the last build is taken over as a second name for the same bytes: no time, no room on the disk
    # (check.py compares everything again)
    memo = out.with_name(out.name + ".bundles.json")
    old = json.loads(memo.read_text(encoding="utf-8")) if memo.is_file() and out.exists() else {}
    if not isinstance(old, dict) or not all(isinstance(old.get(k), dict) for k in ("bundles", "files")):
        old = {"bundles": {}, "files": {}}
    mark, now, todo = prints(site), {}, []

    def take(rel, dst, last):
        if mark.get(rel) and old["files"].get(rel) == mark[rel] and last.is_file():
            os.link(last, dst)
        else:
            shutil.copyfile(site / rel, dst)
    for n, ids in groups.items():
        now[str(n)] = hashlib.sha256(repr([shift] + [(k, mark.get("story/%s.html" % k), mark.get("data/events/%s.json" % k)) for k in sorted(ids)]).encode()).hexdigest()
        f = out / "_b" / ("%d.bin" % n)
        if old["bundles"].get(str(n)) == now[str(n)] and f.is_file():
            os.link(f, tmp / "_b" / f.name)
        else:
            todo.append((n, ids, str(site), str(tmp)))

    with ProcessPoolExecutor(min(8, os.cpu_count() or 4)) as ex:
        list(ex.map(bundle, todo, chunksize=8))
    print("bundles: %d made, %d taken over, %.0f s" % (len(todo), len(groups) - len(todo), time.time() - t0), flush=True)

    # 1b) the newest thousands lie there as plain files too: they never use the day's script allowance, and go on when it is used up.
    # The host's rule is a beginning of the address, so /story/34* also covers 34, 340 and 3400: those get plain files as well.
    fresh = [k for k in html if k.startswith(tuple(map(str, near)))] if near else []
    (tmp / "story").mkdir()
    (tmp / "data" / "events").mkdir(parents=True)

    def own(k):
        take("story/%s.html" % k, tmp / "story" / (k + ".html"), out / "story" / (k + ".html"))
        take("data/events/%s.json" % k, tmp / "data" / "events" / (k + ".json"), out / "data" / "events" / (k + ".json"))
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(own, fresh))

    # 2) the plain files
    skip, big, left = ("story/", "data/events/", "static/og/v2/"), {}, Counter()
    plain = []
    for d, _, names in os.walk(site):
        rel = Path(d).relative_to(site).as_posix()
        rel = "" if rel == "." else rel + "/"
        if (rel + "x").startswith(skip):
            left[rel] += len(names)
            continue
        plain += [rel + n for n in names if rel + n != "vercel.json"]

    def put(rel):
        src, dst = site / rel, tmp / name(rel)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.stat().st_size > MIB24:
            big["/" + rel] = "/_b/%s.gz.bin" % src.stem
            (tmp / "_b" / (src.stem + ".gz.bin")).write_bytes(pack(src.read_bytes()))
        else:
            take(rel, dst, out / name(rel))
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(put, plain))

    print("files %.0f s" % (time.time() - t0), flush=True)

    # 3) addresses: what the host's rules say, for the few that are not plain files
    sec = next(r["headers"] for r in routes if r["src"] == "/(.*)" and r.get("continue"))
    cache = [(r["src"], r["headers"]) for r in routes if r.get("continue") and r["src"].startswith("/static/") and not r.get("has")]
    table, ended = [], []
    for r in routes[next(i for i, r in enumerate(routes) if r.get("handle") == "filesystem") + 1:]:
        s = r["src"]
        if s.startswith("/topic/"):
            d = "/" + name(unquote(r["dest"]).lstrip("/"))[:-5]
            quoted = s[:-3]
            loose = re.escape(unquote(quoted.replace("\\", "")))      # the same name written with or without %20
            table += [[s, d, 200, ""], [loose + "/?$", d, 200, ""]]
        elif s.startswith("/sources/"):
            table.append([s, r["dest"][:-5], 200, ""])
        elif s.startswith("/source/"):
            table.append([s, "", r["status"], r["headers"]["Location"]])
        elif r.get("status") == 410:          # reader accounts ended: one short page that says so, never the old account program
            if not (site / r["dest"].lstrip("/")).is_file():
                stop("the page for ended addresses is missing: " + r["dest"])
            table.append([s, r["dest"][:-5], 410, ""])
            ended = re.search(r"\(([^)]*)\)", s)[1].split("|")
        elif s.startswith("/(login"):
            for a in re.search(r"\(([^)]*)\)", s)[1].split("|"):
                if a != "account":
                    shutil.copyfile(site / "account.html", tmp / (a + ".html"))
    w = (Path(__file__).parent / "worker.js").read_text(encoding="utf-8", newline="\n")
    for slot, v, empty in (("HEADERS", sec, "{}"), ("ROUTES", table, "[]"), ("BIG", big, "{}"), ("SHIFT", shift, "5"), ("AI", "".join("\nUser-agent: %s\nDisallow: /\n" % n for n in AI_TRAINING) if AI_RULES else "", "''")):
        a = "/*%s*/%s" % (slot, empty)
        if w.count(a) != 1:
            stop("worker.js changed: " + slot)
        w = w.replace(a, json.dumps(v, ensure_ascii=False))
    (tmp / "_worker.js").write_text(w, encoding="utf-8", newline="\n")
    (tmp / "_routes.json").write_text(json.dumps({"version": 1, "exclude": [a + str(n) + "*" for n in near for a in ("/story/", "/data/events/")], "include": ["/story/*", "/data/events/*", "/topic/*", "/sources/*", "/source/*", "/robots.txt"] + [a for e in ended for a in ("/" + e, "/" + e + "/")] + sorted(big)}), encoding="utf-8", newline="\n")
    home = sorted((site / "static/og/v3").glob("home-*.jpg"))
    if len(home) != 1:
        stop("the branded card was not found")
    (tmp / "_redirects").write_text("/static/og/v2/* /static/og/v3/%s 302\n" % home[0].name, encoding="utf-8", newline="\n")
    H = ["/*"] + ["  %s: %s" % kv for kv in sec.items()]
    for s, h in cache:
        H += [re.sub(r"\(\.\*\)$", "*", s)] + ["  ! Cache-Control"] + ["  %s: %s" % kv for kv in h.items()]
    H += ["https://:project.pages.dev/*", "  X-Robots-Tag: noindex", "https://:version.:project.pages.dev/*", "  X-Robots-Tag: noindex"]
    if max(map(len, H)) > 1900:
        stop("a header line is too long")
    (tmp / "_headers").write_text("\n".join(H) + "\n", encoding="utf-8", newline="\n")

    # 4) limits and safety, on what was written
    sizes = {p.relative_to(tmp).as_posix(): p.stat().st_size for p in tmp.rglob("*") if p.is_file()}
    top = max(sizes, key=sizes.get)
    if len(sizes) > MAX_FILES or sizes[top] > MAX_BYTES:
        stop("%d files, largest %s with %d bytes" % (len(sizes), top, sizes[top]))
    memo.unlink(missing_ok=True)
    if out.exists():
        shutil.rmtree(out)          # made by this program, see above; the next one is complete
    tmp.rename(out)
    memo.write_text(json.dumps({"bundles": now, "files": mark}), encoding="utf-8")
    rep = {"stories": len(html), "bundles": len(groups), "numbers_in_a_bundle": 1 << shift, "newest_as_plain_files": [len(fresh), near], "files": len(sizes), "bytes": sum(sizes.values()), "largest": [top, sizes[top]], "largest_bundle": max(v for k, v in sizes.items() if k.startswith("_b/")),
           "left_out": dict(left), "split": big, "seconds": round(time.time() - t0)}
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
