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

    print("reader accounts ended: 410 with a page, nothing of the old program")
    (mini / "account.html").unlink()
    (mini / "retired.html").write_text("ended")
    (mini / "vercel.json").write_text(json.dumps({"routes": [{"src": "/(.*)", "headers": {"X-Frame-Options": "DENY"}, "continue": True}, {"handle": "filesystem"}, {"src": "/(login|account|lens)/?$", "status": 410, "dest": "/retired.html"}]}))
    G("add", "-A"), G("commit", "-q", "-m", "x")
    B.main(mini, made)
    (tmp / "ask.mjs").write_text("""import w from './w.mjs';const env={ASSETS:{fetch:async r=>new URL(r.url).pathname==='/retired'?new Response('ended',{status:200,headers:{ETag:'"x"'}}):new Response('404',{status:404})}};
const o={};for(const p of ['/login','/login/','/account','/lens','/loginx'])for(const m of ['GET','HEAD']){const r=await w.fetch(new Request('https://paksh.news'+p,{method:m}),env);o[m+p]=[r.status,await r.text(),r.headers.get('etag')]}console.log(JSON.stringify(o))""")
    shutil.copy(made / "_worker.js", tmp / "w.mjs")
    got = json.loads(subprocess.run(["node", str(tmp / "ask.mjs")], capture_output=True, text=True, check=True).stdout)
    check("the old account addresses answer 410 with the page", all(got["GET" + p] == [410, "ended", None] and got["HEAD" + p][:2] == [410, ""] for p in ("/login", "/login/", "/account", "/lens")))
    check("another address is still not found", got["GET/loginx"][0] == 404)
    inc = json.loads((made / "_routes.json").read_text())["include"]
    check("these addresses reach the script", all(a in inc for a in ("/login", "/login/", "/account", "/lens")))
    check("no page of the account program is there", not any((made / n).exists() for n in ("account.html", "login.html", "lens.html")))

    shutil.rmtree(tmp, ignore_errors=True)
    print("FAILED: " + "; ".join(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":      # build.py's helper programs read this file again
    raise SystemExit(main())
