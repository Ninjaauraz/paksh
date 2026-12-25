"""Where the time of an update goes: durations, waits, workload counts and AI use, as numbers only (PK-001, revision 2 with the owner's five amendments).

Off unless live.py starts a cycle (its programs find PAKSH_CYCLE_ID), so tests and programs started by hand write nothing. PAKSH_TIMINGS=0 switches it off altogether.
It may never change what the pipeline does: every call catches its own errors and then gives up for the rest of the program; an exception of the measured code passes through as it is.
No titles, addresses, prompts, answers, keys or error texts are ever written.

  with program("ingest"): ...    the whole program          @timed("card_text")   something done many times: one total, not one line each
  with span("publish"): ...      one operation              with wait("net"): ... a wait that is really measured around the call
  mark("sitemap")                the next part of a long function; ends the part before it
  count("rss.inserted", 12)      workload                   ai(...)               one request to a provider

Records: cycle_timings.jsonl (git-ignored), one JSON object per line: span, counts, ai, publish, public, workload.
elapsed_s includes everything inside. exclusive_s leaves out what other records cover, as the union of their times, so parallel work is not subtracted twice.
cpu_s is the raw processor time of the whole program during the span: with several threads it can be more than elapsed_s. What cannot be told apart is null, never 0."""
import ctypes, functools, json, os, re, shutil, statistics, subprocess, sys, threading, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MAX_BYTES, MAX_LINES, MIN_FREE, KEEP_DAYS = 5_000_000, 2000, 1_000_000_000, 14
WAITS = ("net", "retry", "quota", "pace")
PRICES = {"version": "2026-12-25", "gemini-2.5-flash-lite": (0.10, 0.40)}          # US dollars per million tokens, in and out; an estimate, never a bill
PUBLIC_WAIT_S, PUBLIC_EVERY_S = 300, 15
_now = lambda: datetime.now(timezone.utc).isoformat(timespec="milliseconds")
_folder = lambda: Path(os.environ.get("PAKSH_TIMINGS_DIR") or ROOT)


class _State:
    def __init__(self): self.on, self.cycle, self.program, self.stack, self.n, self.lines, self.counts, self.ai, self.first = False, None, None, [], 0, 0, {}, {}, True
S, _lock, _local = _State(), threading.RLock(), threading.local()


def _give_up():
    """The first error of the measuring itself ends the measuring, not the program."""
    S.on = False


def _safe(default=None):
    def deco(f):
        @functools.wraps(f)
        def g(*a, **k):
            if not S.on: return default
            try: return f(*a, **k)
            except Exception: _give_up(); return default          # noqa: BLE001
        return g
    return deco


def _write(rec):
    with _lock:
        S.lines += 1
        if S.lines > MAX_LINES: return
        d = _folder() / "timings"; d.mkdir(parents=True, exist_ok=True)
        with open(d / f"{S.cycle}.{os.getpid()}.jsonl", "a", encoding="utf-8") as f: f.write(json.dumps(dict(v=1, cycle=S.cycle, **rec), ensure_ascii=False) + "\n")


def _peak_mb():
    try:
        class M(ctypes.Structure): _fields_ = [("cb", ctypes.c_uint32), ("faults", ctypes.c_uint32)] + [(n, ctypes.c_size_t) for n in ("peak", "ws", "a", "b", "c", "d", "page", "peak_page")]
        k = ctypes.windll.kernel32; k.GetCurrentProcess.restype = ctypes.c_void_p; m = M(); m.cb = ctypes.sizeof(M)
        return round(m.peak / 1e6, 1) if k.K32GetProcessMemoryInfo(ctypes.c_void_p(k.GetCurrentProcess()), ctypes.byref(m), m.cb) else None
    except Exception: return None          # noqa: BLE001


class span:
    """One operation. Usable even when measuring is off; it then does nothing."""
    def __init__(self, stage, _mark=False): self.stage, self.is_mark, self.id, self.code, self.count, self.count_kind = stage, _mark, None, None, None, None
    def __enter__(self):
        if S.on:
            try: self._open()
            except Exception: _give_up()          # noqa: BLE001
        return self
    def __exit__(self, t, e, tb):
        if self.id and S.on:
            try: self._close(t, e)
            except Exception: _give_up()          # noqa: BLE001
        return False
    def _open(self):
        self.main = threading.current_thread() is threading.main_thread()
        with _lock: S.n += 1; self.id = f"{os.getpid():x}-{S.n}"
        self.parent = S.stack[-1].id if S.stack else os.environ.get("PAKSH_SPAN_PARENT") or None
        self.waits, self.loops, self.workers, self.start, self.cpu0 = {}, {}, False, _now(), time.process_time()
        if self.main: S.stack.append(self)
        self.t0 = time.monotonic()
    def _close(self, t=None, e=None):
        while self.main and S.stack and S.stack[-1] is not self: S.stack[-1]._close(t, e)          # parts that were still open: they end before the whole does
        t1 = time.monotonic(); cpu = time.process_time() - self.cpu0
        if self.main and S.stack: S.stack.pop()
        status, name = "ok", None
        if t is not None:
            if issubclass(t, SystemExit): self.code = e.code if isinstance(getattr(e, "code", None), int) else 0 if getattr(e, "code", None) is None else 1
            else: name = t.__name__
            status = "interrupted" if issubclass(t, KeyboardInterrupt) else "failed" if name or self.code else "ok"
        elif self.code: status = "failed"
        _write(dict(kind="span", id=self.id, parent=self.parent, program=S.program, stage=self.stage, start=self.start, end=_now(), t0=round(self.t0, 4), t1=round(t1, 4), elapsed_s=round(t1 - self.t0, 4), status=status, exit_code=self.code, error_class=name,
            count=self.count, count_kind=self.count_kind, cpu_s=round(cpu, 4) if self.main else None, workers=self.workers, **{f"{w}_wait_s": round(self.waits[w], 4) if w in self.waits else None for w in WAITS}, loops=[_tidy(k, v) for k, v in self.loops.items()]))
    def exit(self, code):
        """the exit code of the program that was started here; read only"""
        self.code = code
    def counted(self, n, kind): self.count, self.count_kind = n, kind


def _tidy(k, v): return dict(stage=k[0], in_workers=k[1], n=v["n"], failed=v["failed"], elapsed_s=round(v["s"], 4), own_s=round(v["own"], 4), outer_s=round(v["outer"], 4), cpu_s=None if k[1] else round(v["cpu"], 4), **{f"{w}_wait_s": round(v[w], 4) for w in WAITS if w in v})


@_safe()
def mark(stage):
    """Starts the next part of a long function and ends the part before it. None only ends."""
    if threading.current_thread() is not threading.main_thread(): return
    if S.stack and S.stack[-1].is_mark: S.stack[-1]._close()
    if stage and S.stack: span(stage, _mark=True)._open()


class loop:
    """Something done many times: only its total is written."""
    def __init__(self, stage): self.stage, self.up = stage, None
    def __enter__(self):
        if S.on:
            try:
                self.L = _local.__dict__.setdefault("loops", []); self.inner, self.waits = 0.0, {}; self.main = threading.current_thread() is threading.main_thread()
                self.cpu0 = time.process_time() if self.main and not self.L else 0.0; self.L.append(self); self.up = time.perf_counter()
            except Exception: _give_up()          # noqa: BLE001
        return self
    def __exit__(self, t, e, tb):
        if self.up is not None:
            try:
                s = time.perf_counter() - self.up; self.up = None; self.L.pop(); outer = not self.L
                if not outer: self.L[-1].inner += s
                if S.on and S.stack:
                    with _lock:
                        top = S.stack[-1]; k = (self.stage, not self.main); top.workers = top.workers or not self.main
                        v = top.loops.get(k) or top.loops.setdefault(k, dict(n=0, failed=0, s=0.0, own=0.0, outer=0.0, cpu=0.0)); v["n"] += 1; v["s"] += s; v["own"] += s - self.inner; v["failed"] += t is not None
                        if outer: v["outer"] += s; v["cpu"] += time.process_time() - self.cpu0 if self.main else 0.0
                        for w, x in self.waits.items(): v[w] = v.get(w, 0.0) + x
            except Exception: _give_up()          # noqa: BLE001
        return False


def timed(stage):
    def deco(f):
        @functools.wraps(f)
        def g(*a, **k):
            if not S.on: return f(*a, **k)
            with loop(stage): return f(*a, **k)
        return g
    return deco


class wait:
    """A wait measured around the waiting call itself: net, retry, quota or pace."""
    def __init__(self, kind): self.kind, self.t = kind, None
    def __enter__(self):
        if S.on: self.t = time.perf_counter()
        return self
    def __exit__(self, t, e, tb):
        if self.t is not None and S.on:
            try:
                s = time.perf_counter() - self.t; L = _local.__dict__.get("loops")
                with _lock:
                    if L: L[-1].waits[self.kind] = L[-1].waits.get(self.kind, 0.0) + s
                    elif S.stack and threading.current_thread() is threading.main_thread(): S.stack[-1].waits[self.kind] = S.stack[-1].waits.get(self.kind, 0.0) + s
                    elif S.stack: S.stack[-1].workers = True; k = f"wait.{self.kind}_in_workers_s"; S.counts[k] = round(S.counts.get(k, 0) + s, 4)
            except Exception: _give_up()          # noqa: BLE001
        return False


@_safe()
def count(name, n=1):
    with _lock: S.counts[name] = S.counts.get(name, 0) + n
@_safe()
def counts(prefix, values):
    for k, v in dict(values).items(): count(prefix + k, v)
@_safe(0)
def value(name): return S.counts.get(name, 0)


@_safe()
def ai(provider, model, ok, reason=None, usage=None, texts=("", ""), allowance="free", quota_s=0.0):
    """One request. usage = the provider's own numbers; without them tokens are estimated from the length, on a line of their own."""
    u = usage if isinstance(usage, dict) and isinstance(usage.get("prompt_tokens"), int) else None; src = "reported" if u else "estimated" if ok else "none"
    i, o = (u["prompt_tokens"], int(u.get("total_tokens") or 0) - u["prompt_tokens"] if u.get("total_tokens") else int(u.get("completion_tokens") or 0)) if u else (len(texts[0] or "") // 4, len(texts[1] or "") // 4) if ok else (0, 0)
    with _lock:
        r = S.ai.setdefault((provider, model, src), dict(requests=0, ok=0, failed=0, tokens_in=0, tokens_out=0, quota_wait_s=0.0, failures={}, allowance=allowance)); r["requests"] += 1; r["ok" if ok else "failed"] += 1; r["tokens_in"] += i; r["tokens_out"] += o; r["quota_wait_s"] += quota_s
        if not ok: r["failures"][reason or "other"] = r["failures"].get(reason or "other", 0) + 1


def failure_reason(e):
    """A short class for a failed request; the text itself is not kept."""
    t = str(e)[:12]; return "rate_limit" if "429" in t else "server" if re.match(r"HTTP 5", t) else "format" if "HTTP 400" in t else "timeout" if isinstance(e, TimeoutError) or "timed out" in str(e)[:200] else "other"


@_safe()
def rejected(e):
    """Why a story kept its plain text: a class, not the message"""
    t = str(e); count("editorial.not_accepted." + ("no_provider" if "providers" in t[:60] else "empty" if t.startswith("empty model") else "placeholder_title" if t.startswith("generic") else "not_json" if t.startswith("model/JSON") else "other"))


@_safe()
def retry_reason(result, complete):
    """Which side's missing text made a second attempt necessary, by the pipeline's own rule. Only the side's name is kept."""
    empty = [s for s in ("left", "center", "right") if not complete({s: (result["coverage"] or {}).get(s)}, result["framing"] or {}, "llm")]
    for s in empty or ["other"]: count("editorial.retry_reason." + (f"{s}_text_missing" if empty else "other"))


@_safe()
def _flush():
    if S.counts: _write(dict(kind="counts", program=S.program, counts=S.counts))
    for (p, m, src), r in S.ai.items():
        price = PRICES.get(m); est = None if src == "none" else 0.0 if r["allowance"] == "free" else round((r["tokens_in"] * price[0] + r["tokens_out"] * price[1]) / 1e6, 6) if price else None
        _write(dict(kind="ai", program=S.program, provider=p, model=m, tokens_source=src, price_version=PRICES["version"], est_usd=est, billed_usd=None, **dict(r, quota_wait_s=round(r["quota_wait_s"], 3))))
    S.counts, S.ai = {}, {}


class program(span):
    """The whole of one program started by a cycle. Outside a cycle it does nothing."""
    def __init__(self, name): super().__init__(name)
    def __enter__(self):
        try:
            c = os.environ.get("PAKSH_CYCLE_ID")
            if c and re.fullmatch(r"[\w-]{1,40}", c) and os.environ.get("PAKSH_TIMINGS") != "0" and not S.on and shutil.disk_usage(_folder()).free > MIN_FREE: S.__init__(); S.on, S.cycle, S.program = True, c, self.stage
        except Exception: _give_up()          # noqa: BLE001
        super().__enter__()
        if self.id: _begin(self)
        return self
    def __exit__(self, t, e, tb):
        if self.id: _peak(); _flush()
        return super().__exit__(t, e, tb)
@_safe()
def _begin(s): _write(dict(kind="begin", id=s.id, parent=s.parent, program=S.program, stage=s.stage, start=s.start, t0=round(s.t0, 4)))
@_safe()
def _peak(): S.counts["peak_memory_mb"] = _peak_mb()


def child_env(base=None):
    """The environment for a program started inside the present span. Without measuring: what was given, unchanged (None = inherit)."""
    if not S.on or not S.stack: return base
    try: return dict(os.environ if base is None else base, PAKSH_CYCLE_ID=S.cycle, PAKSH_SPAN_PARENT=S.stack[-1].id)
    except Exception: _give_up(); return base          # noqa: BLE001


# ---------------- only for live.py ----------------
class cycle(span):
    """One update. Afterwards the parts are joined in the background, while live.py sleeps."""
    def __init__(self, every_min, deploy, once): super().__init__("cycle"); self.every, self.deploy, self.once = every_min, deploy, once
    def __enter__(self):
        try:
            first = S.first; S.__init__(); S.first = False; self.was_first = first
            if os.environ.get("PAKSH_TIMINGS") != "0" and shutil.disk_usage(_folder()).free > MIN_FREE: S.on, S.cycle, S.program = True, datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + os.urandom(2).hex(), "live"
        except Exception: _give_up()          # noqa: BLE001
        super().__enter__()
        if self.id: _begin(self)
        return self
    def __exit__(self, t, e, tb):
        if self.id: _flush()
        super().__exit__(t, e, tb); on, S.on = S.on, False
        if self.id and on:
            try:
                job = threading.Thread(target=_after, args=(S.cycle, dict(every_min=self.every, first_of_process=self.was_first), self.deploy and not self.once), daemon=True); job.start(); self.job = job
                if self.once: job.join(20)
            except Exception: pass          # noqa: BLE001
        return False


@_safe()
def published(result):
    """What _deploy() reported, as yes or no, and nothing of its text"""
    _write(dict(kind="publish", at=_now(), **{k: bool(result.get(k)) for k in ("commit_ok", "push_ok", "remote_ok")}, nothing_new=result.get("detail") == "nothing new"))


def _lines(p):
    good, bad = [], 0
    for x in Path(p).read_text(encoding="utf-8", errors="replace").splitlines():
        try: r = json.loads(x); assert isinstance(r, dict) and "kind" in r; good.append(r)
        except (ValueError, AssertionError): bad += 1
    return good, bad


def union(parts):
    total, end = 0.0, None
    for a, b in sorted(parts):
        if end is None or a > end: total += b - a; end = b
        elif b > end: total += b - end; end = b
    return total


def attribute(R):
    """Adds exclusive_s, own_cpu_s and unclassified_s. Null and a reason when they cannot be known."""
    done = {r["id"]: r for r in R if r["kind"] == "span"}; kids = {}
    for r in R:
        if r["kind"] == "begin" and r["id"] not in done: done[r["id"]] = x = dict({k: v for k, v in r.items() if k != "kind"}, kind="span", end=None, t1=None, elapsed_s=None, status="interrupted", loops=[]); R.append(x)
    for r in done.values(): kids.setdefault(r.get("parent"), []).append(r)
    for r in done.values():
        K = kids.get(r["id"], []); r.update(exclusive_s=None, own_cpu_s=None, unclassified_s=None, attribution="complete")
        if r["elapsed_s"] is None or any(k["t1"] is None for k in K): r["attribution"] = "unavailable: a program did not finish"; continue
        L = [l for l in r["loops"] if not l["in_workers"]]; x = r["elapsed_s"] - union((max(k["t0"], r["t0"]), min(k["t1"], r["t1"])) for k in K) - sum(l["outer_s"] for l in L)
        if x < -0.05: r["attribution"] = "unreliable: the parts add up to more than the whole"; continue
        r["exclusive_s"] = round(x, 4)
        if r.get("workers"): r["attribution"] = "unavailable: several threads worked at once"; continue
        if r.get("cpu_s") is None: r["attribution"] = "unavailable: no processor time"; continue
        cpu = r["cpu_s"] - sum(k["cpu_s"] or 0 for k in K if k["id"].split("-")[0] == r["id"].split("-")[0]) - sum(l["cpu_s"] or 0 for l in L); u = x - cpu - sum(r.get(f"{w}_wait_s") or 0 for w in WAITS)
        if cpu < -0.05 or u < -0.05: r["attribution"] = "unreliable: processor time and waits overlap"; continue
        r["own_cpu_s"], r["unclassified_s"] = round(cpu, 4), round(u, 4)
    return R


def workload(R, history, every_min, first_of_process):
    """The facts of this update and its class. Only 'ordinary' ones may be used as a baseline."""
    C = {}; [C.__setitem__(k, C.get(k, 0) + v) for r in R if r["kind"] == "counts" for k, v in r["counts"].items() if isinstance(v, (int, float)) and k != "peak_memory_mb"]
    me = next(r for r in R if r["kind"] == "span" and r["stage"] == "cycle"); P = {r["stage"]: r for r in R if r["kind"] == "span" and r.get("parent") == me["id"]}; pub = next((r for r in R if r["kind"] == "publish"), None)
    bad = [k for k in ("refresh", "export") if k in P and P[k]["status"] != "ok"]; out = "interrupted" if me["status"] == "interrupted" else f"failed: {bad[0]}" if bad else "failed: cycle" if me["status"] != "ok" else "skipped" if not P else "built" if not pub else "published" if pub["remote_ok"] else "failed: publish"
    good = [h for h in history if h.get("outcome") in ("published", "built")]; prev = good[-1]["end"] if good else None; start = datetime.fromisoformat(me["start"]); h = round((start - datetime.fromisoformat(prev)).total_seconds() / 3600, 2) if prev else None
    normal = [x["elapsed_s"] for x in history if x.get("class") == "ordinary" and x.get("elapsed_s")]; usual = statistics.median(normal) if normal else 3600.0; new = C.get("rss.inserted", 0) + C.get("gdelt.inserted", 0); rate = round(new / h, 1) if h else None; rates = [x["reports_per_hour"] for x in history if x.get("class") == "ordinary" and x.get("reports_per_hour")][-20:]
    before = history[-1].get("outcome") if history else None
    kind = "recovery" if before and before not in ("published", "built", "skipped") else "catch_up" if h is not None and h * 3600 > 1.5 * (every_min * 60 + usual) else "startup" if first_of_process or prev is None else "breaking" if rate and len(rates) >= 20 and rate > 2 * statistics.median(rates) else "ordinary"
    return dict(v=1, kind="workload", cycle=me["cycle"], **{"class": kind}, outcome=out, start=me["start"], end=me["end"], elapsed_s=me["elapsed_s"], prev_success_end=prev, hours_since=h, prev_outcome=before, first_of_process=first_of_process, reports_in_window=C.get("cluster.reports_in_window"), waiting_at_start=C.get("backfill.waiting"), new_reports=new, reports_per_hour=rate,
        new_stories=C.get("editorial.stories_created"), merged_stories=C.get("editorial.stories_merged"), backfill_done=C.get("backfill.upgraded"), counts=C)


def _git(*a): r = subprocess.run(["git", "--no-optional-locks", *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60); return r.stdout.strip() if r.returncode == 0 else None


def _get(url):
    req = urllib.request.Request(f"{url}?check={time.time_ns()}", headers={"User-Agent": "Mozilla/5.0 (compatible; site-check)", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=20) as r: return r.read(5_000_000).decode("utf-8", "replace")


def watch_public(site, built_at, story, page, get=_get, sleep=time.sleep, clock=time.monotonic, limit=PUBLIC_WAIT_S):
    """Asks the public site until it shows this build. The marker proves the build is public, not that every page of it is; so one story that changed is asked too."""
    t0 = clock(); r = dict(marker="not seen", marker_after_s=None, story="not checked" if not story else "not seen", story_after_s=None, asked=0, errors=0, result="timeout"); same = lambda a, b: a.replace("\r\n", "\n") == b.replace("\r\n", "\n")
    while True:
        r["asked"] += 1
        try:
            if r["marker"] != "seen":
                b = json.loads(get(site + "/data/freshness.json")).get("built_at") or ""
                if b == built_at: r.update(marker="seen", marker_after_s=round(clock() - t0, 1))
                elif b > built_at: r.update(marker="a newer build", result="superseded"); return r
            if r["marker"] == "seen" and story and same(get(f"{site}/story/{story}"), page): r.update(story="seen", story_after_s=round(clock() - t0, 1))
        except Exception: r["errors"] += 1          # noqa: BLE001
        if r["marker"] == "seen" and r["story"] != "not seen": r["result"] = "seen"; return r
        if clock() - t0 + PUBLIC_EVERY_S > limit: r["result"] = "failed: no answer" if r["errors"] == r["asked"] else "timeout"; return r
        sleep(PUBLIC_EVERY_S)


def _after(cid, info, ask_public):
    """After the job lock is released: what was published, whether it is public, then one joined record."""
    extra = []
    try:
        parts = list((_folder() / "timings").glob(f"{cid}.*.jsonl")); pub = any(r["kind"] == "publish" and r["remote_ok"] and not r["nothing_new"] for p in parts for r in _lines(p)[0])
        if pub:
            head = _git("rev-parse", "HEAD"); changed = (_git("-c", "core.quotepath=off", "diff", "--name-only", "HEAD^", "HEAD", "--", "_site") or "").splitlines(); n = len((_git("ls-files", "_site") or "").splitlines()); og = sum("/static/og/" in x for x in changed)
            extra.append(dict(v=1, kind="counts", cycle=cid, program="git", counts={"export.files_published": n, "export.files_changed": len(changed), "export.files_reused": n - len(changed), "export.share_images_changed": og}))
            if ask_public:
                site = re.search(r"Sitemap: (https://[\w.-]+)/", (ROOT / "_site/robots.txt").read_text(encoding="utf-8")).group(1); ids = [int(m.group(1)) for x in changed for m in [re.fullmatch(r"_site/story/(\d+)\.html", x)] if m and (ROOT / x).exists()]; s = max(ids, default=None)
                extra.append(dict(v=1, kind="public", cycle=cid, at=_now(), commit=head, story_id=s, **watch_public(site, json.loads((ROOT / "_site/data/freshness.json").read_text(encoding="utf-8"))["built_at"], s, (ROOT / f"_site/story/{s}.html").read_text(encoding="utf-8") if s else "")))
    except Exception as x: extra.append(dict(v=1, kind="public", cycle=cid, result="failed: check", error_class=type(x).__name__))          # noqa: BLE001
    try: join_parts(cid, info, extra)
    except Exception: pass          # noqa: BLE001


def join_parts(cid, info, extra=()):
    d = _folder(); log = d / "cycle_timings.jsonl"; parts = sorted((d / "timings").glob(f"{cid}.*.jsonl")); R, bad = [], 0
    for p in parts: g, b = _lines(p); R += g; bad += b
    R = attribute(R); code = (_git("log", "-1", "--format=%h", "--", "*.py", "static") or None, bool(_git("status", "--porcelain", "--untracked-files=no", "--", "*.py", "static"))); history = []
    if log.exists():
        with open(log, "rb") as f: f.seek(max(0, log.stat().st_size - 1_500_000)); tail = f.read().decode("utf-8", "replace")
        for x in tail.splitlines():
            if '"kind": "workload"' in x:
                try: history.append(json.loads(x))
                except ValueError: pass
    w = dict(workload(R + list(extra), history, **info), code=code[0], code_changed_files=code[1], broken_lines=bad); out = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in [*(r for r in R if r["kind"] != "begin"), *extra, w])
    if shutil.disk_usage(d).free < MIN_FREE: return None
    if log.exists() and log.stat().st_size + len(out) > MAX_BYTES: os.replace(log, d / "cycle_timings.1.jsonl")
    with open(log, "a", encoding="utf-8") as f: f.write(out)
    for p in (d / "timings").glob("*.jsonl"):
        if p in parts or time.time() - p.stat().st_mtime > KEEP_DAYS * 86400: p.unlink()
    return w
