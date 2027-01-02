"""publish_guard.py - last check before anything of Paksh becomes public.

    py publish_guard.py [HOST]          check the finished website, the program and the commits waiting to go public
    py publish_guard.py approve [HOST]  the owner's word: exactly the program as it stands on main may go public, once, within 24 hours
                                        HOST: cloudflare (when nothing is said), vercel, or both

live.py (every update, and `live.py --publish` by hand) publishes only what passes here:
  baseline()          what is public now at that host, asked this minute: GitHub's main for Vercel, the edition on show for Cloudflare.
                      No answer, or one that does not fit this history: nothing is published there
  source_problems()   program files that differ from what is public and were not approved, committed or not
  receipt_problems()  the website in _site is the one the last export finished, from this same program, and nothing was changed since
  make_tree()         the exact contents of the coming commit, prepared beside Git's own staging area, which is never touched
  tree_problems()     held stories, private files and keys, searched in that prepared commit itself, not in the folder
  rollback()          what an earlier edition would bring back: held stories, blocked pictures, stories that left, texts changed since

Both ways out (live.py to GitHub, tools/cloudflare/publish.py to Cloudflare) ask the same functions; only baseline() differs.

It never prints why a story is held. When in doubt it refuses; the website then simply stays as it was.
"""
import hashlib
import html
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APPROVAL = ".release-approved"                  # local, never in Git: what the owner approved
HISTORY = ".release-history.jsonl"              # local: approvals that were used
RECEIPT = ".site-receipt.json"                  # local: written by export_static.py when a build is finished and in place
KNOWN_HOLDS = ".holds-known.json"               # local: numbers of every story that was on hold at a publication from here, without reasons
HOSTS = ("cloudflare", "vercel")
APPROVAL_HOURS = 24
# Lists an editor changes between updates. They only ever protect readers or record a person's look at a picture, so a new line needs
# no release; a line taken away does. The hold list has its own, stricter rule (hold_list_problems).
LISTS = ("photos_blocked.txt", "quiet_stories.txt", "photos_checked.txt", "editorial_corrections_log.txt")
EDITORIAL = ("editorial_holds.json", "autopush_log.txt") + LISTS
MAX_FILE = 50 * 1024 * 1024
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
# Ordinary in the program, but never in the website.
SITE_ONLY = {
    "Resend key": rb"\bre_[0-9A-Za-z]{8,}_[0-9A-Za-z]{16,}", "Supabase server role": rb"service_role",
    "path on this computer": rb"(?i)c:[\\/]+(?:users|paksh_project)|paksh_data[\\/]",
    "editorial record": rb"editorial_holds|hold_reason|held_by_editor|photos_blocked", "key file": rb"ai_keys|\.env\b",
}
_SITE_ONLY = {n: re.compile(p) for n, p in SITE_ONLY.items()}
_SITE_FIRST = (
    (b"re_",), (b"service_role",), (b":\\", b":/", b"aksh_", b"AKSH_"), (b"editorial_holds", b"hold_reason", b"held_by_editor", b"photos_blocked"), (b"ai_keys", b".env"))


def key_kinds(data: bytes) -> list:
    """Which kinds of key are in this text. Never returns the text itself."""
    return [n for (n, rx), signs in zip(_KEYS.items(), _FIRST) if any(x in data for x in signs) and rx.search(data)]


def private_kinds(data: bytes) -> list:
    """The same for a file of the website: keys, paths of this computer, traces of editorial records."""
    return key_kinds(data) + [n for (n, rx), signs in zip(_SITE_ONLY.items(), _SITE_FIRST) if any(x in data for x in signs) and rx.search(data)]


def _git(root, *args, index=None, text=None, raw=False, ok=(0,)):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", LC_ALL="C")
    if index:
        env["GIT_INDEX_FILE"] = str(index)
    r = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=str(root), capture_output=True, input=text, timeout=900, env=env)
    if r.returncode not in ok:
        raise RuntimeError("git %s: %s" % (args[0], r.stderr.decode("utf-8", "replace").strip()[:160]))
    return r.stdout if raw else r.stdout.decode("utf-8", "replace")


def _names(out):
    return [x for x in out.split("\0") if x]


def _is_ancestor(root, a, b):
    return subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=str(root), capture_output=True, timeout=60).returncode == 0


# ---------------------------------------------------------------- what is public now

def _cloudflare_says():
    """What the host shows about its edition: {"edition", "made", "built_at"}, or {} when it gives no readable answer."""
    spec = importlib.util.spec_from_file_location("paksh_cloudflare", ROOT / "tools" / "cloudflare" / "publish.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.shown()


def cloudflare_baseline(root, says):
    """The commit whose website Cloudflare shows. Not what this computer remembers having sent, and not GitHub, which may be far behind."""
    e = says.get("edition") if isinstance(says, dict) else None
    if not isinstance(e, str) or not re.fullmatch(r"[0-9a-f]{40}", e):
        raise RuntimeError("Cloudflare did not say which edition is public now")
    if not _git(root, "rev-parse", "--verify", "-q", e + "^{commit}", ok=(0, 1, 128)).strip() or not _is_ancestor(root, e, "HEAD"):
        raise RuntimeError("Cloudflare shows an edition (%s) that does not belong to the history here" % e[:10])
    try:
        built = json.loads(_git(root, "show", e + ":_site/data/freshness.json")).get("built_at")
    except (ValueError, AttributeError):
        built = None
    if not built or built != says.get("built_at"):
        raise RuntimeError("Cloudflare's edition %s is not the one built here under that number" % e[:10])
    return e


def baseline(root=ROOT, branch="main", host="vercel"):
    """The commit that is public now at this host, asked this minute. Raises when that cannot be established."""
    if host == "cloudflare":
        return cloudflare_baseline(root, _cloudflare_says())
    if host != "vercel":
        raise RuntimeError("unknown host: %s" % host)
    out = _git(root, "ls-remote", "origin", "refs/heads/" + branch).split()
    if not out or not re.fullmatch(r"[0-9a-f]{40}", out[0]):
        raise RuntimeError("GitHub did not say which version is public now")
    known = _git(root, "rev-parse", "--verify", "-q", "refs/remotes/origin/" + branch, ok=(0, 1)).strip()
    if known != out[0]:
        raise RuntimeError("the public version (%s) is not the one known here (%s); fetch first" % (out[0][:10], known[:10] or "none"))
    return out[0]


# ---------------------------------------------------------------- holds

def _holds(text):
    d = json.loads(text)
    if not isinstance(d.get("holds"), list) or any(not isinstance(h.get("id"), int) for h in d["holds"]):
        raise ValueError("the hold list is damaged")
    return {h["id"] for h in d["holds"]}, {h.get("id") for h in d.get("released") or []}


def hold_list_problems(root=ROOT, base="origin/main"):
    """(held ids, problems). 'No list' and 'cannot compare with the public list' never mean 'nothing is held'.
    Only a repository whose public history has never contained a hold list counts as first use."""
    p = Path(root) / "editorial_holds.json"
    if not p.exists():
        return set(), ["editorial_holds.json is missing, so nobody can tell which stories are held"]
    try:
        held, released = _holds(p.read_text(encoding="utf-8"))
    except (ValueError, AttributeError, TypeError) as e:
        return set(), ["editorial_holds.json cannot be read (%s)" % type(e).__name__]
    try:
        _git(root, "rev-parse", "--verify", "-q", base + "^{commit}")
        if not _git(root, "ls-tree", "--name-only", base, "--", "editorial_holds.json").strip():
            if _git(root, "rev-parse", "--is-shallow-repository").strip() != "false":
                return held, ["the public version has no hold list and the history here is cut short, so first use cannot be proved"]
            if _git(root, "log", "-1", "--format=%h", base, "--", "editorial_holds.json").strip():
                return held, ["the hold list is missing in the public version although there was one before"]
            return held, []                      # really the first time
        before, gone_before = _holds(_git(root, "show", base + ":editorial_holds.json"))
    except (ValueError, AttributeError, TypeError) as e:
        return held, ["the public hold list cannot be read (%s), so the list here cannot be compared with it" % type(e).__name__]
    except (RuntimeError, OSError, subprocess.SubprocessError) as e:
        return held, ["the public hold list could not be looked up (%s)" % (str(e)[:120] or type(e).__name__)]
    # Every list committed since then, and every hold that was in force at a publication from here: after going back to an earlier
    # edition, the public list alone would not know the newer holds.
    try:
        for c in _git(root, "log", "--format=%H", base + "..HEAD", "--", "editorial_holds.json").split():
            if _git(root, "ls-tree", "--name-only", c, "--", "editorial_holds.json").strip():
                before |= _holds(_git(root, "show", c + ":editorial_holds.json"))[0]
        known = Path(root) / KNOWN_HOLDS
        if known.exists():
            before |= {int(i) for i in json.loads(known.read_text(encoding="utf-8"))["ids"]}
    except (ValueError, AttributeError, TypeError, KeyError, RuntimeError, OSError, subprocess.SubprocessError) as e:
        return held, ["earlier hold lists cannot be read (%s), so the list here cannot be compared with them" % type(e).__name__]
    gone = sorted(before - held - released)
    return held | (before - released), ["holds vanished without a release entry: %s" % gone] if gone else []


def remember_holds(root, held):
    """After a publication. Only numbers, only on this computer."""
    p = Path(root) / KNOWN_HOLDS
    old = json.loads(p.read_text(encoding="utf-8"))["ids"] if p.exists() else []
    new = p.with_name(p.name + ".new")
    new.write_text(json.dumps({"ids": sorted({*old, *held})}), encoding="utf-8")
    new.replace(p)


# ---------------------------------------------------------------- the program

def _is_source(name):
    return not name.startswith("_site/") and name not in EDITORIAL


def source_state(root=ROOT, commit="HEAD"):
    """One number for the whole program in a commit, without the website and the editors' lists."""
    rows = [r for r in _names(_git(root, "ls-tree", "-r", "-z", commit)) if _is_source(r.split("\t", 1)[1])]
    return hashlib.sha256("\n".join(rows).encode()).hexdigest()


def working_problems(root=ROOT):
    """Program files changed on disk but not committed: the next export would publish them unseen."""
    changed = [n for n in _names(_git(root, "diff", "--name-only", "--no-renames", "-z", "HEAD", "--", ".", ":(exclude)_site")) if _is_source(n)]
    extra = [n for n in _names(_git(root, "ls-files", "--others", "--exclude-standard", "-z", "--", ".", ":(exclude)_site"))
             if n.startswith(("static/", "share_cards/", "vendor/")) or ("/" not in n and n.endswith((".py", ".json", ".js")))]
    return (["%d program file(s) were changed and not committed, e.g. %s" % (len(changed), changed[0])] if changed else []) + (
        ["%d new program file(s) are not in Git, e.g. %s" % (len(extra), extra[0])] if extra else [])


def list_problems(root=ROOT, base="origin/main"):
    """Lines may be added to an editors' list at any time. Taking one away can bring back a blocked picture, so it needs a release."""
    out = []
    lines = lambda t: {x.strip() for x in t.splitlines() if x.strip() and not x.lstrip().startswith("#")}
    for n in LISTS:
        if not _git(root, "ls-tree", "--name-only", base, "--", n).strip():
            continue
        p = Path(root) / n
        gone = lines(_git(root, "show", "%s:%s" % (base, n))) - lines(p.read_text(encoding="utf-8-sig") if p.exists() else "")
        if gone:
            out.append("%d line(s) were taken out of %s" % (len(gone), n))
    return out


def waiting(root=ROOT, base="origin/main"):
    """[(commit, title, files)] that would become public for the first time and are more than a website update.
    The whole history counts: side branches, and a change together with its undo. A merge is never an ordinary update."""
    out = []
    for c in _git(root, "rev-list", "--reverse", "HEAD", "^" + base).split():
        parents = _git(root, "rev-list", "--parents", "-n", "1", c).split()[1:]
        names = sorted(set(_names(_git(root, "diff-tree", "-r", "-m", "--root", "--no-commit-id", "--name-only", "--no-renames", "-z", c))))
        other = [n for n in names if not n.startswith("_site/") and n not in EDITORIAL]
        if other or len(parents) != 1:
            out.append((c, _git(root, "log", "-1", "--format=%s", c).strip()[:60], other))
    return out


def approval(root=ROOT, base="origin/main", now=None):
    """(approved commit or None, why not)."""
    f = Path(root) / APPROVAL
    if not f.exists():
        return None, "nothing was approved"
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        rev, was, until, state = d["revision"], d["baseline"], datetime.fromisoformat(d["until"]), d["source"]
        also = d.get("also") or {}
        if not all(re.fullmatch(r"[0-9a-f]{40}", x) for x in (rev, was, *also.values())):
            raise ValueError
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        return None, "the approval cannot be read"
    if (now or datetime.now(timezone.utc)) > until:
        return None, "the approval ran out"
    if _git(root, "rev-parse", base).strip() not in (was, *also.values()):
        return None, "the approval was given for another public version"
    if not _is_ancestor(root, rev, "HEAD") or source_state(root, rev) != state:
        return None, "the approved version is not part of what would be published"
    return rev, ""


def commit_problems(root=ROOT, base="origin/main", now=None):
    """Commits that would become public and that the owner's approval does not cover."""
    todo = waiting(root, base)
    if not todo:
        return [] if source_state(root, base) == source_state(root) else ["the program differs from the public one although no commit says so"]
    rev, why = approval(root, base, now)
    covered = set(_git(root, "rev-list", rev, "^" + base).split()) if rev else set()
    out = ["commit %s %s: %s (%s)" % (c[:10], t, "changes %d file(s) that are not the website, e.g. %s" % (len(o), o[0]) if o else "is a merge", why or "came after the approval")
           for c, t, o in todo if c not in covered]
    return out if out or source_state(root, rev) == source_state(root) else ["the program is not the approved one"]


def source_problems(root=ROOT, base="origin/main", now=None):
    return working_problems(root) + list_problems(root, base) + commit_problems(root, base, now)


def approve(root=ROOT, branch="main", now=None, hosts=("vercel",)):
    """Writes the approval: this version, on top of what is public at these hosts, for a day. Refuses an unclean program."""
    bases = {h: baseline(root, branch, h) for h in hosts}
    base = bases[hosts[0]]
    bad = working_problems(root) + [x for b in bases.values() for x in hold_list_problems(root, b)[1]]
    if bad:
        raise RuntimeError("; ".join(bad))
    d = {"revision": _git(root, "rev-parse", "HEAD").strip(), "baseline": base, "host": hosts[0], "also": {h: b for h, b in bases.items() if h != hosts[0]}, "source": source_state(root),
         "until": ((now or datetime.now(timezone.utc)) + timedelta(hours=APPROVAL_HOURS)).isoformat(timespec="seconds"), "commits": [c for c, _t, _o in waiting(root, base)]}
    (Path(root) / APPROVAL).write_text(json.dumps(d, indent=1), encoding="utf-8")
    return d["revision"]


def consume(root=ROOT, public="origin/main", host="vercel"):
    """After a publication: an approval whose version is public at every host it was given for is used up. It moves into the history file."""
    f = Path(root) / APPROVAL
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        also = dict(d.get("also") or {})
        if not _is_ancestor(root, d["revision"], public) or (host != d.get("host", "vercel") and host not in also):
            return False
        if also:                                 # still to be published at another host
            if host in also:
                del also[host]
            else:
                d["host"], d["baseline"] = also.popitem()
            f.write_text(json.dumps(dict(d, also=also), indent=1), encoding="utf-8")
            return False
        with open(Path(root) / HISTORY, "a", encoding="utf-8") as h:
            h.write(json.dumps(dict(d, public=_git(root, "rev-parse", public).strip(), used=datetime.now(timezone.utc).isoformat(timespec="seconds"))) + "\n")
        f.unlink()
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False


# ---------------------------------------------------------------- the finished website

def site_state(site):
    """Names, sizes and times of every file of the website: any later change shows."""
    h, n, todo = hashlib.sha256(), 0, [str(site)]
    rows = []
    while todo:
        with os.scandir(todo.pop()) as it:
            for e in it:
                if e.is_dir(follow_symlinks=False):
                    todo.append(e.path)
                else:
                    st = e.stat(follow_symlinks=False)
                    rows.append("%s %d %d" % (os.path.relpath(e.path, site).replace(os.sep, "/"), st.st_size, st.st_mtime_ns))
    for r in sorted(rows):
        h.update(r.encode("utf-8", "surrogatepass") + b"\n")
        n += 1
    return {"files": n, "digest": h.hexdigest()}


def lists_state(root=ROOT):
    """The editors' lists that change what readers see. Line ends do not count."""
    h = hashlib.sha256()
    for n in ("editorial_holds.json", "photos_blocked.txt", "photos_checked.txt", "quiet_stories.txt"):
        p = Path(root) / n
        h.update(n.encode() + b"\0" + (p.read_bytes().replace(b"\r\n", b"\n") if p.exists() else b"none") + b"\0")
    return h.hexdigest()


def write_receipt(root=ROOT, source=None, site="_site", lists=None):
    """The last thing a finished export does. `source` is what source_state() said when the export began, `lists` what lists_state() said then."""
    d = dict(site_state(Path(root) / site), source=source, lists=lists or lists_state(root), at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    t = Path(root) / (RECEIPT + ".new")
    t.write_text(json.dumps(d), encoding="utf-8")
    t.replace(Path(root) / RECEIPT)


def receipt_problems(root=ROOT):
    root = Path(root)
    if (root / "_site.publishing").exists():
        return ["the website folder is only partly replaced; the next export puts it right"]
    try:
        d = json.loads((root / RECEIPT).read_text(encoding="utf-8"))
        files, digest, source, lists = d["files"], d["digest"], d["source"], d["lists"]
    except (OSError, ValueError, KeyError, TypeError):
        return ["there is no record of a finished export of this website; export again"]
    if not (root / "_site").is_dir() or site_state(root / "_site") != {"files": files, "digest": digest}:
        return ["the website folder was changed after the export that finished it; export again"]
    if source != source_state(root):
        return ["the website was built from another version of the program; export again"]
    if lists != lists_state(root):
        return ["a hold, a blocked picture or another editor's list was changed after the website was built; export again"]
    return []


def make_tree(root=ROOT):
    """Git's number for exactly this: the last commit with the present website in it. Nothing already staged by somebody is used or changed."""
    root = Path(root)
    left_out = _names(_git(root, "ls-files", "--others", "--ignored", "--exclude-standard", "-z", "--", "_site"))
    if left_out:
        raise RuntimeError("%d file(s) of the website would be left out by .gitignore, e.g. %s" % (len(left_out), left_out[0]))
    real = Path(root / _git(root, "rev-parse", "--git-path", "index").strip())
    tmp = real.with_name("index.paksh-%d" % os.getpid())
    try:
        if real.exists():
            shutil.copy2(real, tmp)             # its file times spare reading 41,000 unchanged files again
            _git(root, "read-tree", "-m", "HEAD", index=tmp)
        else:
            _git(root, "read-tree", "HEAD", index=tmp)
        _git(root, "add", "-A", "--", "_site", index=tmp)
        return _git(root, "write-tree", index=tmp).strip()
    finally:
        for x in (tmp, tmp.with_name(tmp.name + ".lock")):
            x.unlink(missing_ok=True)


def _id_patterns(held):
    """(for git grep, for confirming). A story's number in an address, a picture name, an id field, a list of ids or as the key of a record."""
    ids = "|".join(str(i) for i in sorted(held))
    parts = (r"(/story/|/stories/|/events/|/og/(v[0-9]+/)?(dl/)?|data-s=[\"']?|data-id=[\"']?|[\"'](i|id|ids|[a-z_]*_ids?|[a-z]+Ids?)[\"'] ?: ?[\"']?)(%s)([^0-9]|$)" % ids,
             r"[\"'](%s)[\"']" % ids, r"[[,][[:space:]]*(%s)[[:space:]]*([],]|$)" % ids, r"^[[:space:]]*(%s)[[:space:]]*([],]|$)" % ids)
    return "|".join(parts)


def _held_in_text(data, held):
    ids = "|".join(str(i) for i in sorted(held))
    found = {int(m) for m in re.findall((r"(?:/story/|/stories/|/events/|/og/(?:v\d+/)?(?:dl/)?|data-s=[\"']?|data-id=[\"']?|[\"'](?:i|id|ids|[a-z_]*_ids?|[a-z]+Ids?)[\"'] ?: ?[\"']?)(%s)(?!\d)" % ids).encode(), data)}
    found |= {int(m) for m in re.findall((r"[\"'](%s)[\"']" % ids).encode(), data) if int(m) >= 1000}
    for m in re.finditer(rb"\[\s*\d+(?:\s*,\s*\d+)*\s*\]", data):      # [34078, 33950]; a short number only among longer ones, so that counts like [3, 5, 2] are left alone
        nums = {int(x) for x in re.findall(rb"\d+", m[0])}
        if nums & held and max(nums) >= 1000:
            found |= nums & held
    return found


def _cat(root, tree, names):
    """{name: bytes} straight from the prepared commit."""
    out, data = {}, _git(root, "cat-file", "--batch", raw=True, text="".join("%s:%s\n" % (tree, n) for n in names).encode()) if names else b""
    at = 0
    for n in names:
        end = data.index(b"\n", at)
        size = int(data[at:end].split()[2])
        out[n] = data[end + 1:end + 1 + size]
        at = end + 2 + size
    return out


def _grep(root, tree, pattern):
    out = _git(root, "grep", "-I", "-l", "-z", "-E", "-e", pattern, tree, "--", "_site", ok=(0, 1))
    return [x.split(":", 1)[1] for x in _names(out)]


def held_in_tree(root, tree, names, held):
    """Held stories anywhere in the website of this commit: pages, lists, feeds, search, related stories, share cards, addresses."""
    found = {}
    if not held:
        return []
    for n in names:
        m = re.match(r"(\d+)(?![0-9])", n.rsplit("/", 1)[1])
        if m and int(m[1]) in held and not n.startswith("_site/static/ui/"):
            found.setdefault(int(m[1]), n)
    hits = _grep(root, tree, _id_patterns(held))
    for i in range(0, len(hits), 400):
        for n, data in _cat(root, tree, hits[i:i + 400]).items():
            for s in _held_in_text(data, held):
                found.setdefault(s, n)
    return ["held story %d is still in the website (%s)" % kv for kv in sorted(found.items())]


def held_in_site(root, held):
    """The same search for the website as it lies in the folder now."""
    tree = make_tree(root)
    return held_in_tree(root, tree, _names(_git(root, "ls-tree", "-r", "--name-only", "-z", tree, "--", "_site")), held)


# a rough form of KEYS that git can search for; private_kinds() then decides
_KEY_GREP = (r"AIza[0-9A-Za-z_-]{35}|gsk_[0-9A-Za-z]{40}|csk-[0-9a-z]{40}|sk-[0-9A-Za-z_-]{32}|gh[pousr]_[0-9A-Za-z]{36}|github_pat_[0-9A-Za-z_]{40}|AKIA[0-9A-Z]{16}"
             r"|BEGIN [A-Z ]*PRIVATE KEY|sb_secret_[0-9A-Za-z_-]{20}|[0-9]{9}:AA[0-9A-Za-z_-]{33}"
             r"|re_[0-9A-Za-z]{8,}_[0-9A-Za-z]{16}|service_role|[cC]:[\\/]+([uU]sers|[pP]aksh_project)|[pP]aksh_[dD]ata[\\/]|editorial_holds|hold_reason|held_by_editor|photos_blocked|ai_keys|\.env")


def tree_problems(root, tree, held, base="origin/main"):
    """Everything about the website in a prepared commit. `held` comes from hold_list_problems()."""
    rows = [r.split("\t", 1) for r in _names(_git(root, "ls-tree", "-r", "-l", "-z", tree, "--", "_site"))]
    size = {n: int(m.split()[3]) for m, n in rows if m.split()[1] == "blob"}
    out = ["not an ordinary file: %s" % n for m, n in rows if m.split()[0] not in ("100644", "100755")]
    need = [n for n in ("_site/index.html", "_site/vercel.json", "_site/404.html", "_site/data/events.json", "_site/data/freshness.json", "_site/sitemap.xml") if not size.get(n)]
    if need:
        return out + ["the website is not complete: %s is missing or empty" % ", ".join(need)]
    try:
        told = json.loads(_cat(root, tree, ["_site/data/freshness.json"])["_site/data/freshness.json"]).get("event_count")
    except (ValueError, AttributeError):
        told = None
    pages, data = ({n[len(a):-len(z)] for n in size if n.startswith(a) and n.endswith(z)} for a, z in (("_site/story/", ".html"), ("_site/data/events/", ".json")))
    if pages != data or told != len(pages):
        out.append("the website is not complete: %d story pages, %d story files, %s stories announced" % (len(pages), len(data), told))
    out += ["private kind of file: %s" % n for n in size if PRIVATE_NAME.search(n)]
    out += ["larger than 50 MB: %s" % n for n, b in size.items() if b > MAX_FILE]
    for n, text in _cat(root, tree, _grep(root, tree, _KEY_GREP)).items():
        out += ["looks like a %s in %s" % (k, n) for k in private_kinds(text)]
    return out + held_in_tree(root, tree, size, held)


# ---------------------------------------------------------------- going back, and uploads that are still readable

_TEXTS = ("title", "title_hi", "summary", "summary_hi", "summary_points", "summary_points_hi", "framing", "framing_hi", "divergence", "omissions")


def since(root, old, new):
    """(stories of edition `old` that are no longer in `new`, stories whose words were changed since)."""
    def files(c):
        return {int(r.split("\t")[1].rsplit("/", 1)[1][:-5]): r.split()[2] for r in _names(_git(root, "ls-tree", "-r", "-z", c, "--", "_site/data/events/"))}
    a, b = files(old), files(new)
    moved = [i for i in a if i in b and a[i] != b[i]]
    words = lambda c: {n: [json.loads(t).get(k) for k in _TEXTS] for n, t in _cat(root, c, ["_site/data/events/%d.json" % i for i in moved]).items()}
    x, y = words(old), words(new)
    return set(a) - set(b), {i for i in moved if x["_site/data/events/%d.json" % i] != y["_site/data/events/%d.json" % i]}


def own_file(name, ids):
    """A file that belongs to one of these stories alone: its page, its data, its share cards."""
    m = re.match(r"(?:_site/)?(?:story/|data/events/|static/og/(?:v\d+/)?(?:dl/)?)(\d+)(?![0-9])[^/]*$", name)
    return bool(m) and int(m[1]) in ids


def rollback(root, old, new, held):
    """What showing edition `old` again would bring back, seen from today's edition `new`.
    never: reasons that forbid it. out: stories that must be taken out of it first. named: those of them that its other pages still name."""
    if not _is_ancestor(root, old, new):
        return {"never": ["the earlier edition does not belong to the history here"], "out": set(), "named": set()}
    names = _names(_git(root, "ls-tree", "-r", "--name-only", "-z", old, "--", "_site"))
    never = held_in_tree(root, old, names, held)
    addresses = lambda t: {x.split()[0] for x in t.splitlines() if x.strip().startswith("http")}
    blocked = Path(root) / "photos_blocked.txt"
    then = _git(root, "ls-tree", "--name-only", old, "--", "photos_blocked.txt").strip()
    # only what was blocked after that edition: its own build already kept the others from being shown
    urls = (addresses(blocked.read_text(encoding="utf-8-sig")) if blocked.exists() else set()) - (addresses(_git(root, "show", old + ":photos_blocked.txt")) if then else set())
    if urls:
        want = sorted({*urls, *(html.escape(u) for u in urls)})
        hit = _names(_git(root, "grep", "-I", "-l", "-z", "-F", "-f", "-", old, "--", "_site", text="\n".join(want).encode(), ok=(0, 1)))
        if hit:
            never.append("a picture that was blocked since is in %d file(s), e.g. %s" % (len(hit), hit[0].split(":", 1)[1]))
    left, changed = since(root, old, new)
    out, named = left | changed, set()
    if out:
        hits = [n for n in _grep(root, old, _id_patterns(out)) if not own_file(n, out)]
        for i in range(0, len(hits), 400):
            for data in _cat(root, old, hits[i:i + 400]).values():
                named |= _held_in_text(data, out)
    return {"never": never, "out": out, "named": named}


def check_all(root=ROOT, branch="main", host="vercel"):
    """Everything live.py asks, for the command line and security_check.py. It writes nothing but unused Git objects."""
    base = baseline(root, branch, host)
    held, out = hold_list_problems(root, base)
    return out + source_problems(root, base) + receipt_problems(root) + tree_problems(root, make_tree(root), held, base)


def main(argv=None):
    a = list(argv if argv is not None else sys.argv[1:])
    word = a.pop(0) if a and a[0] == "approve" else ""
    hosts = {"": HOSTS[:1], "cloudflare": ("cloudflare",), "vercel": ("vercel",), "both": HOSTS}.get(a[0] if a else "")
    if len(a) > 1 or hosts is None:
        print(__doc__)
        return 2
    try:
        if word:
            bases, todo = {h: baseline(host=h) for h in hosts}, {}
            for b in bases.values():
                todo.update({c: (t, o) for c, t, o in waiting(base=b)})
            for c, (t, o) in todo.items():
                print("  %s %s  (%d program file(s)%s)" % (c[:10], t, len(o), ", a merge" if not o else ""))
            if not todo:
                print("No change of the program is waiting.")
                return 0
            print("\nPublic now: %s. To be approved: %s, for %d hours, once." % (", ".join("%s %s" % (h, b[:10]) for h, b in bases.items()), _git(ROOT, "rev-parse", "HEAD")[:10], APPROVAL_HOURS))
            if input("Type PUBLISH to let exactly these go public: ").strip() != "PUBLISH":
                print("Nothing was approved.")
                return 1
            print("Approved: %s. Any later change of the program needs a new approval." % approve(hosts=hosts)[:10])
            return 0
        bad = ["%s: %s" % (h, x) for h in hosts for x in check_all(host=h)]
    except (RuntimeError, OSError, subprocess.SubprocessError) as e:
        print("  STOP  %s" % e)
        return 1
    for b in bad[:40]:
        print("  STOP  " + b)
    print("%d problem(s)." % len(bad) if bad else "Nothing stands against publishing.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
