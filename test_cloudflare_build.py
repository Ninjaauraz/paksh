"""The Cloudflare folder from a small pretended site, built three times. No network, no real site.    py test_cloudflare_build.py"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools/cloudflare"))
import build as B           # noqa: E402

FAILS = []


def check(label, ok):
    print("  %s %s" % ("PASS" if ok else "FAIL", label))
    if not ok:
        FAILS.append(label)


def main():
    tmp = Path(tempfile.mkdtemp(prefix="paksh-cf-build-"))
    print("building twice: only what changed is packed")
    mini, made = tmp / "mini/_site", tmp / "mini-out"
    for d in ("story", "data/events", "static/og/v3", "static/fonts"):
        (mini / d).mkdir(parents=True)
    for i in (5, 40, 12001, 12002, 30001):
        (mini / "story" / ("%d.html" % i)).write_text("page %d" % i)
        (mini / "data/events" / ("%d.json" % i)).write_text("{}")
    for f in ("index.html", "404.html", "account.html", "robots.txt", "static/og/v3/home-1.jpg"):
        (mini / f).write_text(f)
    (mini / "vercel.json").write_text(json.dumps({"routes": [{"src": "/(.*)", "headers": {"X-Frame-Options": "DENY"}, "continue": True}, {"handle": "filesystem"}]}))
    G = lambda *a: subprocess.run(["git", "-C", str(mini.parent), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.autocrlf=false", *a], capture_output=True, check=True)


    def build_again(text=None):
        if text:
            (mini / "story/12001.html").write_text(text)
        for p in mini.rglob("*"):
            os.utime(p)                                  # an update writes every file anew
        G("add", "-A"), G("commit", "-q", "--allow-empty", "-m", "x")
        was = {p.relative_to(made).as_posix(): p.stat().st_ino for p in made.rglob("*") if p.is_file()}
        B.main(mini, made)
        return sorted(k for k, v in was.items() if (made / k).stat().st_ino != v and not k.startswith("_") or k.startswith("_b/") and (made / k).stat().st_ino != v)


    G("init", "-q")
    build_again()
    check("nothing changed: every file is the one from before", build_again() == [])
    check("one story changed: one bundle and that page", build_again("new text") == ["_b/375.bin", "story/12001.html"] and (made / "story/12001.html").read_text() == "new text")
    memo = json.loads((tmp / "mini-out.bundles.json").read_text())
    check("the notes for the next build are complete", len(memo["files"]) == 16 and len(memo["bundles"]) == 4)

    shutil.rmtree(tmp, ignore_errors=True)
    print("FAILED: " + "; ".join(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":      # build.py's helper programs read this file again
    raise SystemExit(main())
