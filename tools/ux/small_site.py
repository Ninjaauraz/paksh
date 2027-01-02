"""A small, complete copy of the site for tests, made from an edition that is committed in Git. Never reads or opens the _site folder.

    py tools/ux/small_site.py OUT [STORIES] [COMMIT]        (default 120 stories, HEAD)

Takes the newest stories and those on the homepage out of Git, leaves every other story out of the lists, and builds the pages with this
worktree's own programs (build_light.py --fast). Some 40 MB; 15 seconds without the share pictures."""
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def take(commit, dst, paths):
    """These files of _site as they are in that commit."""
    for i in range(0, len(paths), 200):
        r = subprocess.run(["git", "-C", str(ROOT), "-c", "core.autocrlf=false", "archive", commit, "--", *("_site/" + p for p in paths[i:i + 200])], capture_output=True)
        if r.returncode:
            raise SystemExit(r.stderr.decode("utf-8", "replace")[:400])
        with tarfile.open(fileobj=io.BytesIO(r.stdout)) as t:
            for m in t.getmembers():
                if m.isfile():
                    f = dst / m.name[len("_site/"):]
                    f.parent.mkdir(parents=True, exist_ok=True)
                    f.write_bytes(t.extractfile(m).read())


def source(commit, dst, count):
    """The data of `count` stories; returns their numbers."""
    take(commit, dst, ["data/" + n for n in ("events.json", "events-archive.json", "blindspots-all.json", "homepage.json", "sections.json", "sources.json", "freshness.json", "search-index.json", "search-index-older.json", "storylines", "ui/home.json")])
    J = lambda n: json.loads((dst / "data" / n).read_text(encoding="utf-8"))
    W = lambda n, o: (dst / "data" / n).write_text(json.dumps(o, ensure_ascii=False), encoding="utf-8")
    ev, ar, gaps, home = J("events.json"), J("events-archive.json"), J("blindspots-all.json"), J("ui/home.json")
    keep = {e["id"] for e in ev["events"][:count]} | {r["i"] for r in home["rows"] + home["gaps"]}
    for k in ("left_heavier", "right_heavier"):
        gaps[k] = gaps[k][:12]
        keep |= {e["id"] for e in gaps[k]}
    own = json.loads((ROOT / "story_visuals.json").read_text(encoding="utf-8"))
    keep |= {int(i) for k in ("stories", "numbers") for i in own.get(k) or {}}      # the stories with a picture of our own
    have = {e["id"] for e in ev["events"] + ar["events"]}
    keep &= have
    ev["events"], ar["events"] = ([e for e in x["events"] if e["id"] in keep] for x in (ev, ar))
    for n in ("search-index.json", "search-index-older.json"):
        s = J(n)
        W(n, {k: [r for r in v if r[0] in keep] if isinstance(v, list) and v and isinstance(v[0], list) else v for k, v in s.items()})      # a row begins with the story's number
    W("events.json", ev), W("events-archive.json", ar), W("blindspots-all.json", gaps)
    for f in (dst / "data" / "storylines").glob("*.json"):
        s = json.loads(f.read_text(encoding="utf-8"))
        s["events"] = [v for v in s["events"] if v["id"] in keep]
        f.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8") if s["events"] else f.unlink()
    take(commit, dst, ["data/events/%d.json" % i for i in sorted(keep)])
    return sorted(keep)


def program(name):
    """The browser to start. Where Playwright's own build is missing, the newest one that is installed."""
    exe = {"firefox": "firefox/firefox.exe", "webkit": "Playwright.exe", "chromium": "chrome-win64/chrome.exe"}[name]
    home = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "ms-playwright"))
    L = sorted(home.glob(name + "-*/" + exe), key=lambda f: int(f.relative_to(f.parents[len(Path(exe).parts)]).parts[0].split("-")[1]), reverse=True)
    return str(L[0]) if L else None


def start(kind, **k):
    try:
        return kind.launch(**k)
    except Exception as e:
        f = program(kind.name)
        if "Executable doesn't exist" not in str(e) or not f:
            raise
        return kind.launch(executable_path=f, **k)


def main(out, count=120, commit="HEAD", cards=True):
    if not (ROOT / "vendor" / "babel.min.js").exists() and "PAKSH_VENDOR" not in os.environ:
        other = Path(subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True).stdout.strip()).parent / "vendor"
        os.environ["PAKSH_VENDOR"] = str(other)
    with tempfile.TemporaryDirectory(prefix="pk-src-") as t:
        source(commit, Path(t), count)
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "ux" / "build_light.py"), t, str(out), str(count), "--fast", *(() if cards else ("--no-cards",))], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit("the small site could not be built:\n" + (r.stdout + r.stderr)[-1500:])
    return r.stdout.strip().splitlines()[-1]


if __name__ == "__main__":
    print(main(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 120, sys.argv[3] if len(sys.argv) > 3 else "HEAD"))
