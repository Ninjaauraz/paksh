"""publish_guard.py - last check before anything of Paksh becomes public. It only reads; it never changes Git or the site.

    py publish_guard.py                 check the finished website and the commits waiting to be pushed
    py publish_guard.py approve         the owner's word: the code commits waiting on main may go public

live.py asks it twice in every update:
  site_problems()    before the commit: held stories, a damaged or shortened hold list, private files, keys
  commit_problems()  before the push: commits that change something other than _site and were not approved
When in doubt it refuses. The website then simply stays as it was.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APPROVAL = ".release-approved"                  # local, never in Git: one commit number
MAX_FILE = 50 * 1024 * 1024
TEXT = {".html", ".json", ".js", ".xml", ".txt", ".css", ".webmanifest", ".svg", ".map"}
PRIVATE_NAME = re.compile(r"(\.db($|[.-])|\.sqlite|\.bak|\.env($|\.)|\.pem$|\.key$|\.pfx$|\.p12$|\.log$|_log\.txt$|(^|/)ai_keys|editorial_holds|\.sql$|\.py$|\.bat$|\.ps1$)", re.I)
# Shapes of real keys. A Supabase browser key (role "anon") is public by design and is not matched.
KEYS = {
    "Google key": rb"AIza[0-9A-Za-z_\-]{35}", "Groq key": rb"(?<![0-9A-Za-z])gsk_[0-9A-Za-z]{40,}", "Cerebras key": rb"(?<![0-9A-Za-z])csk-[0-9a-z]{40,}",
    "OpenAI/Anthropic key": rb"(?<![0-9A-Za-z_\-])sk-(?=[0-9A-Za-z_\-]*[A-Z])(?=[0-9A-Za-z_\-]*[0-9])[0-9A-Za-z_\-]{32,}", "GitHub token": rb"(?:gh[pousr]_[0-9A-Za-z]{36,}|github_pat_[0-9A-Za-z_]{40,})",
    "Amazon key": rb"(?<![A-Z0-9])AKIA(?!IOSFODNN7EXAMPLE)[0-9A-Z]{16}(?![A-Z0-9])", "private key": rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    "Supabase secret key": rb"sb_secret_[0-9A-Za-z_\-]{20,}", "Telegram token": rb"(?<![0-9A-Za-z])\d{9,10}:AA[0-9A-Za-z_\-]{33}(?![0-9A-Za-z_\-])",
}
_KEYS = {n: re.compile(p) for n, p in KEYS.items()}
_FIRST = (              # a plain search for these comes first: far faster than the patterns
    (b"AIza",), (b"gsk_",), (b"csk-",), (b"sk-",), (b"ghp_", b"gho_", b"ghu_", b"ghs_", b"ghr_", b"github_pat_"), (b"AKIA",), (b"-----BEGIN",), (b"sb_secret_",), (b":AA",))


def key_kinds(data: bytes) -> list:
    """Which kinds of key are in this text. Never returns the text itself."""
    return [n for (n, rx), signs in zip(_KEYS.items(), _FIRST) if any(x in data for x in signs) and rx.search(data)]


def _git(root, *args):
    r = subprocess.run(["git", *args], cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    if r.returncode:
        raise RuntimeError("git %s: %s" % (args[0], (r.stderr or "").strip()[:160]))
    return r.stdout


def _holds(text):
    d = json.loads(text)
    if not isinstance(d.get("holds"), list) or any(not isinstance(h.get("id"), int) for h in d["holds"]):
        raise ValueError("the hold list is damaged")
    return {h["id"] for h in d["holds"]}, {h.get("id") for h in d.get("released") or []}


def hold_list_problems(root=ROOT, published="origin/main"):
    """(held ids, problems). Without a list nothing may be published: 'no list' must never mean 'nothing is held'."""
    p = Path(root) / "editorial_holds.json"
    if not p.exists():
        return set(), ["editorial_holds.json is missing, so nobody can tell which stories are held"]
    try:
        held, released = _holds(p.read_text(encoding="utf-8"))
    except (ValueError, AttributeError, TypeError) as e:
        return set(), ["editorial_holds.json cannot be read (%s)" % type(e).__name__]
    try:
        before, _ = _holds(_git(root, "show", published + ":editorial_holds.json"))
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError):
        return held, []                          # first use, or no copy of the remote yet
    gone = sorted(before - held - released)
    return held, ["holds vanished without a release entry: %s" % gone] if gone else []


def held_in_site(site, held):
    """Held stories that are in the finished website: own pages and files, lists, feeds, sitemap, share cards."""
    site, found = Path(site), {}
    if not held:
        return []
    ids = "|".join(str(i) for i in sorted(held))
    for i in held:
        for p in ("story/%d.html" % i, "data/events/%d.json" % i):
            if (site / p).exists():
                found.setdefault(i, p)
    card = re.compile(r"(%s)(?![0-9])" % ids)
    og = site / "static" / "og"
    for p in (og.rglob("*") if og.is_dir() else ()):
        m = card.match(p.name)
        if m and p.is_file():
            found.setdefault(int(m.group(1)), p.relative_to(site).as_posix())
    mention = re.compile((r'(?:/story/|/events/|"(?:i|id|story_id|event_id)": ?"?)(%s)(?![0-9])' % ids).encode())
    lists = [p for pat in ("*.html", "*.xml", "data/*.json", "data/ui/*.json", "data/topics/*.json", "data/storylines/*.json", "rss/*.xml", "topic/*.html", "section/*.html",
                           "storyline/*.html") for p in site.glob(pat)]
    for p in lists:
        for m in mention.finditer(p.read_bytes()):
            found.setdefault(int(m.group(1)), p.relative_to(site).as_posix())
    return ["held story %d is still in the website (%s)" % kv for kv in sorted(found.items())]


def file_problems(root, paths):
    """Private files, oversized files and keys among the files about to be published."""
    out = []
    for rel in paths:
        p = Path(root) / rel
        if not rel.startswith("_site/"):
            out.append("outside the website folder: %s" % rel)
        elif PRIVATE_NAME.search(rel):
            out.append("private kind of file: %s" % rel)
        elif p.is_file():
            if p.stat().st_size > MAX_FILE:
                out.append("larger than 50 MB: %s" % rel)
            elif p.suffix.lower() in TEXT:
                for kind in key_kinds(p.read_bytes()):
                    out.append("looks like a %s in %s" % (kind, rel))
    return out


def site_problems(root=ROOT, staged=None):
    held, out = hold_list_problems(root)
    if staged is None:
        staged = [p for p in _git(root, "diff", "--name-only", "-z", "HEAD", "--", "_site").split("\0") if p]
    return out + held_in_site(Path(root) / "_site", held) + file_problems(root, staged)


def _is_ancestor(root, a, b):
    return subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=str(root), capture_output=True, timeout=60).returncode == 0


def commit_problems(root=ROOT, remote="origin/main"):
    """Code commits that would become public with this push and that nobody approved."""
    base = remote
    f = Path(root) / APPROVAL
    if f.exists():
        ok = f.read_text(encoding="ascii", errors="replace").strip()
        if re.fullmatch(r"[0-9a-f]{40}", ok) and _is_ancestor(root, ok, "HEAD"):
            base = ok
    args = ["log", "-m", "--first-parent", "--name-only", "--format=%x01%h %s", "HEAD", "^" + remote] + (["^" + base] if base != remote else [])
    out = []
    for block in _git(root, *args).split("\x01")[1:]:
        head, *names = [x for x in block.splitlines() if x.strip()]
        other = [n for n in names if not n.strip('"').startswith("_site/")]
        if other:
            out.append("commit %s changes %d file(s) that are not the website, e.g. %s" % (head[:70], len(other), other[0]))
    return out


def approve(root=ROOT):
    head = _git(root, "rev-parse", "HEAD").strip()
    (Path(root) / APPROVAL).write_text(head, encoding="ascii")
    return head


def main(argv=None):
    a = argv if argv is not None else sys.argv[1:]
    if a and a[0] == "approve":
        waiting = commit_problems()
        for w in waiting:
            print("  " + w)
        if not waiting:
            print("No code commit is waiting.")
            return 0
        if input("Type PUBLISH to let these go public with the next update: ").strip() != "PUBLISH":
            print("Nothing was approved.")
            return 1
        print("Approved up to %s." % approve()[:10])
        return 0
    bad = site_problems() + commit_problems()
    for b in bad[:40]:
        print("  STOP  " + b)
    print("%d problem(s)." % len(bad) if bad else "Nothing stands against publishing.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
