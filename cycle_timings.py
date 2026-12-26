"""Where the time of an update goes: durations, waits, workload counts and AI use, as numbers only (PK-001, revision 2 with the owner's five amendments).

Off unless live.py starts a cycle (its programs find PAKSH_CYCLE_ID), so tests and programs started by hand write nothing. PAKSH_TIMINGS=0 switches it off altogether.
It may never change what the pipeline does: every call catches its own errors. One value that cannot be read is counted as telemetry.unreadable; any other fault ends the measuring for the rest of the program; an exception of the measured code passes through as it is.
No titles, addresses, prompts, answers, keys or error texts are ever written.

  with program("ingest"): ...    the whole program          @timed("card_text")   something done many times: one total, not one line each
  with span("publish"): ...      one operation              with wait("net"): ... a wait that is really measured around the call
  mark("sitemap")                the next part of a long function; ends the part before it
  count("rss.inserted", 12)      workload; the value may be a function, which is then called inside the protection      ai(...)  one request to a provider

Records: cycle_timings.jsonl (git-ignored), one JSON object per line: span, counts, ai, publish, public, workload.
elapsed_s includes everything inside. exclusive_s leaves out what other records cover, as the union of their times, so parallel work is not subtracted twice.
cpu_s is the raw processor time of the whole program during the span: with several threads it can be more than elapsed_s. What cannot be told apart is null, never 0."""
import ctypes, functools, http.client, json, os, re, shutil, socket, ssl, statistics, subprocess, sys, threading, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MAX_BYTES, MAX_LINES, MIN_FREE = 5_000_000, 2000, 1_000_000_000
PART = re.compile(r"\d{8}T\d{6}Z-[0-9a-f]{4}\.\d+\.jsonl"); KEEP_DAYS, KEEP_PARTS, KEEP_BYTES, YOUNG_S = 7, 400, 20_000_000, 6 * 3600          # leftovers of cycles that were cut off
WAITS = ("net", "retry", "quota", "pace")
PRICES = {"version": "2026-12-25", "gemini-2.5-flash-lite": (0.10, 0.40)}          # US dollars per million tokens, in and out; an estimate, never a bill
PUBLIC_WAIT_S, PUBLIC_EVERY_S = 300, 15          # PAKSH_PUBLIC_WAIT_S changes the first, 0 to 900; 0 = do not ask the site
LEAST = dict(rss=0.90, gdelt=0.50, texts=0.90)          # below these shares an ordinary cycle is a degraded one and is no baseline
_now = lambda: datetime.now(timezone.utc).isoformat(timespec="milliseconds")
_folder = lambda: Path(os.environ.get("PAKSH_TIMINGS_DIR") or ROOT)


class _State:
    def __init__(self): self.on, self.cycle, self.program, self.stack, self.n, self.lines, self.counts, self.ai, self.first = False, None, None, [], 0, 0, {}, {}, True
S, _lock, _local = _State(), threading.RLock(), threading.local()


def _give_up():
    """The first error of the measuring itself ends the measuring, not the program."""
    S.on = False


def _value(x):
    """A value, or the result of a function that works it out. What cannot be read is None and is counted, no more."""
    if not callable(x): return x
    try: return x()
    except Exception:          # noqa: BLE001
        with _lock: S.counts["telemetry.unreadable"] = S.counts.get("telemetry.unreadable", 0) + 1
        return None


def _safe(default=None, soft=False):
    def deco(f):
        @functools.wraps(f)
        def g(*a, **k):
            if not S.on: return default
            try: return f(*a, **k)
            except Exception:          # noqa: BLE001
                if soft: _value(lambda: 1 / 0)          # counted as unreadable; the rest goes on
                else: _give_up()
                return default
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
        self.stage = _value(self.stage) or "unnamed"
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
        if S.on:
            try: self.t = time.perf_counter()
            except Exception: _give_up()          # noqa: BLE001
        return self
    def __exit__(self, t, e, tb):
        if self.t is not None and S.on:
            try:
                s = time.perf_counter() - self.t; L = _local.__dict__.get("loops")
                with _lock:
                    if t is not None and self.kind != "net": S.counts[f"wait.{self.kind}_given_up"] = S.counts.get(f"wait.{self.kind}_given_up", 0) + 1
                    if L: L[-1].waits[self.kind] = L[-1].waits.get(self.kind, 0.0) + s
                    elif S.stack and threading.current_thread() is threading.main_thread(): S.stack[-1].waits[self.kind] = S.stack[-1].waits.get(self.kind, 0.0) + s
                    elif S.stack: S.stack[-1].workers = True; k = f"wait.{self.kind}_in_workers_s"; S.counts[k] = round(S.counts.get(k, 0) + s, 4)
            except Exception: _give_up()          # noqa: BLE001
        return False


@_safe()
def count(name, n=1):
    v = _value(n); n = v if type(v) in (int, float) or v is None else _value(lambda: int(v))
    if n is None: return
    with _lock: S.counts[name] = S.counts.get(name, 0) + n
@_safe()
def counts(prefix, values):
    for k, v in (_value(values) if callable(values) else values).items(): count(prefix + k, v)
@_safe(0)
def value(name): return S.counts.get(name, 0)


def _causes(e):
    """The error and all that it wraps"""
    seen, todo = [], [e]
    while todo and len(seen) < 12:
        x = todo.pop(0)
        if isinstance(x, BaseException) and not any(x is y for y in seen): seen.append(x); todo += [getattr(x, "reason", None), x.__cause__, x.__context__, *x.args[:3]]
    return seen


def failure_kind(e):
    """A short class for a failed request, from the kinds of the error and of what it wraps, never from its words. What is not recognised is unknown."""
    C = _causes(e); code = next((x.code for x in C if isinstance(x, urllib.error.HTTPError)), None)
    if isinstance(code, int): return "rate_limit" if code == 429 else "server" if code >= 500 else "format" if code == 400 else "refused_by_site"
    for kind, types in (("timeout", TimeoutError), ("name_lookup", socket.gaierror), ("secure_connection", ssl.SSLError), ("connection", (ConnectionError, http.client.HTTPException)), ("unreadable_answer", (ValueError, KeyError, IndexError, TypeError))):
        if any(isinstance(x, types) for x in C): return kind
    return "unreadable_answer" if any(type(x).__name__ == "SAXParseException" for x in C) else "unknown"


@_safe(soft=True)
def clock():
    """The time for a measurement, or None. A program never reads a clock of its own for the measuring."""
    return time.monotonic()


@_safe(soft=True)
def ai(provider, asked_at, sent_at, ok, error=None, answer=None, texts=("", ""), again=False):
    """One request. All arguments are handed over as they are and read here. Tokens: the provider's own numbers, and apart from them an estimate from the length."""
    now = time.monotonic(); name, model = _value(lambda: str(provider["name"])), _value(lambda: str(provider["model"])); quota_s = max(0.0, sent_at - asked_at); start = sent_at; s = max(0.0, now - start)
    def numbers():
        u = answer.get("usage")
        if u is None: return None
        i, o = u["prompt_tokens"], u["total_tokens"] - u["prompt_tokens"] if u.get("total_tokens") else u["completion_tokens"]
        if not all(type(x) is int and x >= 0 for x in (i, o)): raise ValueError
        return i, o
    reported = _value(numbers) if ok else None; guess = _value(lambda: (len(texts[0] or "") // 4, len(texts[1] or "") // 4)) if ok and not reported else None
    with _lock:
        r = S.ai.setdefault((name, model), dict(attempts=0, ok=0, failed=0, failures={}, retries={}, request_s_sum=0.0, request_s_max=0.0, times=[], quota_wait_s=0.0, reported=[0, 0, 0], estimated=[0, 0, 0], paid=False))
        r["attempts"] += 1; r["ok" if ok else "failed"] += 1; r["request_s_sum"] += s; r["request_s_max"] = max(r["request_s_max"], s); r["quota_wait_s"] += quota_s; r["paid"] = r["paid"] or bool(_value(lambda: provider.get("billed")))
        if len(r["times"]) < 5000: r["times"].append((start, now))
        for box, t in (("reported", reported), ("estimated", guess)):
            if t: r[box] = [r[box][0] + 1, r[box][1] + t[0], r[box][2] + t[1]]
        if not ok: k = _value(lambda: failure_kind(error)) or "unknown"; r["failures"][k] = r["failures"].get(k, 0) + 1
        if again: r["retries"]["after_format_refusal"] = r["retries"].get("after_format_refusal", 0) + 1


@_safe(soft=True)
def feed(parsed=None, considered=0, new=0, error=None):
    """What came of one feed"""
    status = _value(lambda: getattr(parsed, "status", None)); bad = error or _value(lambda: parsed.bozo and not parsed.entries and (getattr(parsed, "bozo_exception", None) or ValueError()))
    if not bad and isinstance(status, int) and status >= 400 and not _value(lambda: len(parsed.entries)): bad = urllib.error.HTTPError("", status, "", None, None)
    if bad: k = failure_kind(bad); count("rss.feeds_timed_out" if k == "timeout" else "rss.feeds_failed"); return count("rss.failed_because." + k)
    counts("rss.", {"feeds_ok": 1, "reports_received": lambda: len(parsed.entries), "reports_rejected": lambda: len(parsed.entries) - considered, "duplicates": lambda: considered - new, "inserted": new})
@_safe((0, 0))
def feeds(): return S.counts.get("rss.feeds_ok", 0), S.counts.get("rss.feeds_timed_out", 0)
@_safe(soft=True)
def source(before): count("rss.sources_ok" if feeds()[0] > before[0] else "rss.sources_timed_out" if feeds()[1] > before[1] else "rss.sources_failed")


@_safe(soft=True)
def rejected(e):
    """Why a story kept its plain text: a class, not the message"""
    t = str(e); count("editorial.not_accepted." + ("no_provider" if "providers" in t[:60] else "empty" if t.startswith("empty model") else "placeholder_title" if t.startswith("generic") else "not_json" if t.startswith("model/JSON") else "other"))


@_safe(soft=True)
def retry_reason(result, complete):
    """Which side's missing text made a second attempt necessary, by the pipeline's own rule. Only the side's name is kept."""
    empty = [s for s in ("left", "center", "right") if not complete({s: (result["coverage"] or {}).get(s)}, result["framing"] or {}, "llm")]
    for s in empty or ["other"]: count("editorial.retry_reason." + (f"{s}_text_missing" if empty else "other"))


@_safe()
def _flush():
    if S.counts: _write(dict(kind="counts", program=S.program, counts=S.counts))
    for (p, m), r in S.ai.items():
        price = PRICES.get(m); usd = lambda b: 0.0 if not r["paid"] else None if not price else round((b[1] * price[0] + b[2] * price[1]) / 1e6, 6); box = lambda b: dict(requests=b[0], tokens_in=b[1], tokens_out=b[2], est_usd=usd(b) if b[0] else None)
        _write(dict(kind="ai", program=S.program, provider=p, model=m, allowance="paid" if r["paid"] else "free", attempts=r["attempts"], ok=r["ok"], failed=r["failed"], failures=r["failures"], retries=r["retries"],
            request_s_sum=round(r["request_s_sum"], 3), request_s_max=round(r["request_s_max"], 3), wall_s=round(union(r["times"]), 3) if len(r["times"]) == r["attempts"] else None, quota_wait_s_sum=round(r["quota_wait_s"], 3),          # sums run over parallel workers; wall_s is the time in which at least one request was open
            tokens_reported=box(r["reported"]), tokens_estimated=box(r["estimated"]), price_version=PRICES["version"], confirmed_usd=None))          # no provider tells the price of a request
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
    def __init__(self, every_min, deploy, once): super().__init__("cycle"); self.was_first = None; self.every, self.deploy, self.once = every_min, deploy, once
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
        if os.environ.get("PAKSH_TIMINGS") != "0":
            try:
                job = threading.Thread(target=_after, args=(S.cycle if self.id and on else None, dict(every_min=self.every, first_of_process=self.was_first), self.deploy and not self.once), daemon=True); job.start(); self.job = job
                if self.once: job.join(20)
            except Exception: pass          # noqa: BLE001
        return False


@_safe()
def published(result):
    """What _deploy() reported, as yes or no, and nothing of its text"""
    _write(dict(kind="publish", at=_now(), **{k: bool(result.get(k)) for k in ("commit_ok", "push_ok", "remote_ok")}, nothing_new=result.get("detail") == "nothing new"))


def tidy(active=None):
    """Removes leftovers of cycles that were cut off: only files of this module, by their exact name, never those of the cycle at work nor any changed in the last hours. -> how many"""
    d = _folder() / "timings"; now, L, gone = time.time(), [], 0
    if not d.is_dir() or d.is_symlink(): return 0
    for p in d.iterdir():
        try:
            if PART.fullmatch(p.name) and p.is_file() and not p.is_symlink(): st = p.stat(); L.append((st.st_mtime, st.st_size, p))
        except OSError: pass
    L.sort(key=lambda x: x[0], reverse=True); size = 0
    for n, (when, b, p) in enumerate(L):
        size += b
        if p.name.split(".")[0] == active or now - when < YOUNG_S: continue
        if now - when > KEEP_DAYS * 86400 or n >= KEEP_PARTS or size > KEEP_BYTES:
            try: p.unlink(); gone += 1
            except OSError: pass          # in use; next time
    return gone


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


def _ended_well(r, up):
    """The program that started this one saw it end with code 0"""
    x = up.get(r.get("parent")) or {}; return x.get("stage") != "cycle" and x.get("exit_code") == 0


def degraded(R, C):
    """-> why an update that went through is not a healthy one"""
    P = [r for r in R if r["kind"] == "span"]; why = [f"{r['stage']} ended with code {r['exit_code']}" for r in P if r["exit_code"] and r["stage"] not in ("cycle", "refresh", "export")]
    share = lambda name, a, b: why.append(f"{name}: {a} of {b}") if b and a / b < LEAST[name] else None
    share("rss", C.get("rss.sources_ok", 0), C.get("rss.sources_planned", 0)); share("gdelt", C.get("gdelt.queries_ok", 0), C.get("gdelt.queries_planned", 0))
    share("texts", C.get("editorial.stories_processed", 0) - texts(R, C)["still_plain"], C.get("editorial.stories_processed", 0)); up = {r["id"]: r for r in P}
    if any(r["status"] == "interrupted" and not _ended_well(r, up) for r in P): why.append("a program did not finish")
    return why


def texts(R, C):
    """Texts refused at first, and those still plain at the end: the later writing (backfill, newest first) puts most of them right. What backfill itself had refused is no new story of this update."""
    first = sum(v for r in R if r["kind"] == "counts" and r.get("program") != "backfill" for k, v in r["counts"].items() if k.startswith("editorial.not_accepted.") and isinstance(v, (int, float)))
    return dict(refused_at_first=first, still_plain=max(0, first - (C.get("backfill.upgraded") or 0)))


def unmeasured(R, C):
    """-> what the measuring itself missed. That says nothing about the update: a program that ended with code 0 did its work, whether or not anybody took its time."""
    P = [r for r in R if r["kind"] == "span"]; up = {r["id"]: r for r in P}; out = [f"{r['stage']}: the measuring stopped, the program ended well" for r in P if r["status"] == "interrupted" and _ended_well(r, up)]; ran = {r["stage"].replace("start_", "").replace("gdelt_source", "gdelt") for r in P if r["exit_code"] == 0 or r["status"] == "ok"}
    for stage, key in (("ingest", "rss.sources_planned"), ("gdelt", "gdelt.queries_planned"), ("analyze", "editorial.stories_processed")):
        if (stage in ran or stage == "ingest") and C.get(key) is None: out.append(f"{stage}: no counts")
    return out


def workload(R, history, every_min, first_of_process, purpose=None):
    """The facts of this update and its class. Only 'ordinary_healthy' ones make up the baseline; every other one is kept and named."""
    C = {}; [C.__setitem__(k, C.get(k, 0) + v) for r in R if r["kind"] == "counts" for k, v in r["counts"].items() if isinstance(v, (int, float)) and k != "peak_memory_mb"]
    me = next(r for r in R if r["kind"] == "span" and r["stage"] == "cycle"); P = {r["stage"]: r for r in R if r["kind"] == "span" and r.get("parent") == me["id"]}; pub = next((r for r in R if r["kind"] == "publish"), None); see = next((r for r in R if r["kind"] == "public"), {})
    bad = [k for k in ("refresh", "export") if k in P and P[k]["status"] != "ok"]; out = "interrupted" if me["status"] == "interrupted" else f"failed: {bad[0]}" if bad else "failed: cycle" if me["status"] != "ok" else "skipped" if not P else "built" if not pub else "published" if pub["remote_ok"] else "failed: publish"
    good = [h for h in history if h.get("outcome") in ("published", "built")]; prev = good[-1]["end"] if good else None; start = datetime.fromisoformat(me["start"]); h = round((start - datetime.fromisoformat(prev)).total_seconds() / 3600, 2) if prev else None
    healthy = [x for x in history if x.get("class") == "ordinary_healthy"]; normal = [x["elapsed_s"] for x in healthy if x.get("elapsed_s")]; usual = statistics.median(normal) if normal else 3600.0; new = C.get("rss.inserted", 0) + C.get("gdelt.inserted", 0); rate = round(new / h, 1) if h else None; rates = [x["reports_per_hour"] for x in healthy if x.get("reports_per_hour")][-20:]
    before = history[-1].get("outcome") if history else None; why, blind = degraded(R, C), unmeasured(R, C)
    kind = "failed" if out.startswith(("failed", "interrupted")) else "maintenance" if purpose == "maintenance" or out in ("skipped", "built") else "recovery" if before and before.startswith(("failed", "interrupted")) else "unclassified: no earlier update" if prev is None else "catch_up" if h * 3600 > 1.5 * (every_min * 60 + usual) else "exceptional" if rate and len(rates) >= 20 and rate > 2 * statistics.median(rates) else "ordinary_degraded" if why else "ordinary_unmeasured" if blind else "ordinary_healthy"
    y = lambda k: "not reached" if not pub else "nothing new" if pub["nothing_new"] else "ok" if pub[k] else "failed"
    return dict(v=2, kind="workload", cycle=me["cycle"], **{"class": kind}, baseline=kind == "ordinary_healthy", degraded_because=why, not_measured=blind, texts=texts(R, C), unreadable_values=C.get("telemetry.unreadable", 0), outcome=out, start=me["start"], end=me["end"], elapsed_s=me["elapsed_s"], prev_success_end=prev, hours_since=h, prev_outcome=before, first_of_process=first_of_process, reports_in_window=C.get("cluster.reports_in_window"),
        backlog_left_by_previous=history[-1].get("backlog_left") if history else None, unfinished_texts_after_writing=C.get("backfill.waiting_after_analyze"), backlog_left=C.get("backfill.left"), new_reports=new, reports_per_hour=rate, new_stories=C.get("editorial.stories_created"), merged_stories=C.get("editorial.stories_merged"), backfill_done=C.get("backfill.upgraded"),
        steps=dict(local_build="ok" if "export" in P and P["export"]["status"] == "ok" else "failed" if "export" in P else "not reached", git_commit=y("commit_ok"), git_push=y("push_ok"), remote_receipt=y("remote_ok"), public_marker=see.get("marker", "not checked"), changed_story=see.get("story", "not checked"), public_check=see.get("result", "not done")), counts=C)


def _git(*a): r = subprocess.run(["git", "--no-optional-locks", *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60); return r.stdout.strip() if r.returncode == 0 else None


def _get(url):
    req = urllib.request.Request(f"{url}?check={time.time_ns()}", headers={"User-Agent": "Mozilla/5.0 (compatible; site-check)", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=20) as r: return r.read(5_000_000).decode("utf-8", "replace")


def watch_public(site, built_at, story, page, get=_get, sleep=time.sleep, clock=time.monotonic, limit=PUBLIC_WAIT_S):
    """Asks the public site until it shows this build. The marker proves that the build marker is public, no more; so one story that changed is asked too. Neither proves that every page is."""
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


def site_changes(names, in_site, reused=0):
    """names = git's own list (A, M or D and the file), in_site = how many files the site has. Every file is made anew each time, so an unchanged one is NOT reused; reused is only what a program says it skipped."""
    n = {k: 0 for k in "AMD"}; n.update({k: sum(x[:1] == k for x in names) for k in "AMD"}); images = [x for x in names if "/static/og/" in x]
    return {"site.files": in_site, "site.files_generated": in_site - reused, "site.files_reused_without_generation": reused, "site.files_added": n["A"], "site.files_modified": n["M"], "site.files_deleted": n["D"], "site.files_generated_but_unchanged": in_site - reused - n["A"] - n["M"], "site.share_images_added": sum(x[:1] == "A" for x in images), "site.share_images_modified": sum(x[:1] == "M" for x in images)}


def _limit():
    try: return min(900.0, max(0.0, float(os.environ["PAKSH_PUBLIC_WAIT_S"])))
    except (KeyError, ValueError): return PUBLIC_WAIT_S


def _after(cid, info, ask_public):
    """After the job lock is released, while live.py sleeps: what was published, whether it is public, one joined record, and the leftovers. It changes nothing of the publishing: a site that does not answer is a fact for the record, not a failed push."""
    extra = []
    try:
        if cid:
            R = [r for p in (_folder() / "timings").glob(f"{cid}.*.jsonl") for r in _lines(p)[0]]
            if any(r["kind"] == "publish" and r["remote_ok"] and not r["nothing_new"] for r in R):
                head = _git("rev-parse", "HEAD"); names, files = _git("-c", "core.quotepath=off", "diff", "--name-status", "--no-renames", f"{head}^", head, "--", "_site"), _git("ls-files", "_site")
                if names is None or files is None: raise RuntimeError          # unknown is not the same as unchanged
                names = names.splitlines()
                reused = sum(r["counts"].get("export.files_reused_without_generation", 0) for r in R if r["kind"] == "counts"); extra.append(dict(v=1, kind="counts", cycle=cid, program="git", counts=site_changes(names, len(files.splitlines()), reused)))
                if ask_public and _limit():
                    site = re.search(r"Sitemap: (https://[\w.-]+)/", (ROOT / "_site/robots.txt").read_text(encoding="utf-8")).group(1); ids = [int(m.group(1)) for x in names for m in [re.fullmatch(r"[AM]\t_site/story/(\d+)\.html", x)] if m]; s = max(ids, default=None)
                    extra.append(dict(v=1, kind="public", cycle=cid, at=_now(), commit=head, story_id=s, **watch_public(site, json.loads((ROOT / "_site/data/freshness.json").read_text(encoding="utf-8"))["built_at"], s, (ROOT / f"_site/story/{s}.html").read_text(encoding="utf-8") if s else "", limit=_limit())))
    except Exception as x: extra.append(dict(v=1, kind="public", cycle=cid, result="failed: check", error_class=type(x).__name__))          # noqa: BLE001
    for work in ((lambda: join_parts(cid, dict(info, purpose=os.environ.get("PAKSH_CYCLE_PURPOSE")), extra)) if cid else lambda: None, tidy):
        try: work()
        except Exception: pass          # noqa: BLE001


class _alone:
    """Only one program at a time writes the joined log. Waits at most 10 seconds, then gives up (the parts stay); a lock left by a program that died counts for a minute."""
    def __enter__(self):
        self.p = _folder() / "timings/joining.lock"; self.p.parent.mkdir(parents=True, exist_ok=True); end = time.monotonic() + 10
        while True:
            try: os.close(os.open(self.p, os.O_CREAT | os.O_EXCL)); return self
            except OSError:
                try:
                    if time.time() - self.p.stat().st_mtime > 60: self.p.unlink(); continue
                except OSError: pass
                if time.monotonic() > end: raise
                time.sleep(0.02)
    def __exit__(self, *a):
        for _ in range(50):
            try: self.p.unlink(); break
            except FileNotFoundError: break
            except OSError: time.sleep(0.02)
        return False


def join_parts(cid, info, extra=()):
    with _alone(): return _join(cid, info, extra)
def _join(cid, info, extra):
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
    for p in parts:
        try: p.unlink()
        except OSError: pass          # tidy() takes it later
    return w
