"""cycle_timings.py: right numbers, no private text, and no way to change what the pipeline does. No network, no database.   py test_cycle_timings.py"""
import ast, io, json, os, subprocess, sys, tempfile, threading, time, types
from contextlib import redirect_stdout
from pathlib import Path
R = Path(__file__).resolve().parent; sys.path.insert(0, str(R))
import cycle_timings as T
os.environ.pop("PAKSH_TIMINGS", None)          # run_tests.py switches measuring off for all the other tests

SECRET = ["Minister Rao resigns", "https://example.org/a/secret-story", "sk-ABCDEF1234567890", "You are a neutral editor"]


PROV = dict(name="gemini", model="gemini-2.5-flash-lite", billed=True)
class on:
    """A cycle that writes into a folder of its own"""
    def __init__(self, d, **env): self.env = dict(PAKSH_TIMINGS_DIR=str(d), PAKSH_CYCLE_ID="c1", **env)
    def __enter__(self): self.was = dict(os.environ); os.environ.update(self.env); first = T.S.first; T.S.__init__(); T.S.first = first; return self
    def __exit__(self, *a): os.environ.clear(); os.environ.update(self.was); T.S.__init__(); T._local.__dict__.clear(); return False
def records(d): return [r for p in sorted((Path(d) / "timings").glob("*.jsonl")) for r in T._lines(p)[0]]
def spans(d): return {r["stage"]: r for r in T.attribute(records(d)) if r["kind"] == "span"}


def test_off_outside_a_cycle(d):
    with on(d):
        del os.environ["PAKSH_CYCLE_ID"]
        with T.program("x"), T.span("y"): T.mark("z"); T.count("a", lambda: 1 / 0); T.ai(PROV, 0.0, 0.0, True); T.feed(None)
    with on(d, PAKSH_TIMINGS="0"):
        with T.program("x"): T.count("a")
        assert T.child_env() is None and T.child_env({"A": "1"}) == {"A": "1"}
    assert not (d / "timings").exists()
def test_tree_parts_and_times(d):
    with on(d):
        with T.program("p"):
            with T.span("a"):
                T.mark("a1"); time.sleep(.05); T.mark("a2"); time.sleep(.03)
            time.sleep(.04)
    s = spans(d); assert s["a1"]["parent"] == s["a2"]["parent"] == s["a"]["id"] and s["a"]["parent"] == s["p"]["id"] and all(x["status"] == "ok" for x in s.values()) and s["a2"]["t1"] <= s["a"]["t1"] <= s["p"]["t1"]
    assert abs(s["a"]["exclusive_s"] - (s["a"]["elapsed_s"] - s["a1"]["elapsed_s"] - s["a2"]["elapsed_s"])) < .002 and .03 < s["p"]["exclusive_s"] <= s["p"]["elapsed_s"] - s["a"]["elapsed_s"] + .002 and s["a1"]["elapsed_s"] >= .045
def test_overlapping_children_are_not_subtracted_twice(d):
    assert T.union([(0, 5), (1, 3), (4, 8), (10, 11)]) == 9
    mk = lambda i, p, a, b, **k: dict(dict(kind="span", id=i, parent=p, stage=i, t0=a, t1=b, elapsed_s=b - a, cpu_s=0.0, status="ok", loops=[], workers=False), **k); r = {x["id"]: x for x in T.attribute([mk("1-1", None, 0, 10), mk("2-1", "1-1", 1, 6), mk("3-1", "1-1", 2, 7)])}; assert r["1-1"]["exclusive_s"] == 4
def test_loops_nested_and_in_workers(d):
    inner = T.timed("inner")(lambda: time.sleep(.01)); T_outer = T.timed("outer")(lambda: (inner(), time.sleep(.01)))
    with on(d):
        with T.program("p"):
            with T.span("serial"): [T_outer() for _ in range(3)]
            with T.span("parallel"): ts = [threading.Thread(target=T.timed("outer")(lambda: time.sleep(.2))) for _ in range(5)]; [t.start() for t in ts]; [t.join() for t in ts]
    s = spans(d); L = {x["stage"]: x for x in s["serial"]["loops"]}; assert L["outer"]["n"] == 3 and L["inner"]["outer_s"] == 0 and L["outer"]["own_s"] < L["outer"]["elapsed_s"] and abs(s["serial"]["exclusive_s"] - (s["serial"]["elapsed_s"] - L["outer"]["outer_s"])) < .002
    q = s["parallel"]; W = {x["stage"]: x for x in q["loops"]}; assert all(x["in_workers"] for x in q["loops"]) and W["outer"]["elapsed_s"] > q["elapsed_s"] and q["exclusive_s"] == round(q["exclusive_s"], 4) > 0 and q["unclassified_s"] is None and "threads" in q["attribution"]
def test_waits_and_unknown_time(d):
    with on(d):
        with T.program("p"):
            with T.span("w"):
                with T.wait("retry"): time.sleep(.05)
                time.sleep(.06)
    w = spans(d)["w"]; assert w["retry_wait_s"] >= .045 and w["net_wait_s"] is None and .03 < w["unclassified_s"] <= w["elapsed_s"] - w["retry_wait_s"] + .002, w
def test_misleading_numbers_become_unknown_not_zero(d):
    mk = lambda **k: dict(dict(kind="span", id="1-1", parent=None, stage="x", t0=0, t1=1, elapsed_s=1, cpu_s=0.0, status="ok", loops=[], workers=False), **k)
    a = T.attribute([mk(cpu_s=3.5)])[0]; assert a["cpu_s"] == 3.5 and a["unclassified_s"] is None and a["own_cpu_s"] is None and "unreliable" in a["attribution"]          # several cores
    b = T.attribute([mk(cpu_s=.9, net_wait_s=.8)])[0]; assert b["unclassified_s"] is None and "overlap" in b["attribution"]
    c = T.attribute([mk(loops=[dict(stage="l", in_workers=False, outer_s=2, cpu_s=0)])])[0]; assert c["exclusive_s"] is None and "more than the whole" in c["attribution"]
def test_exceptions_and_exit_codes_pass_unchanged(d):
    def boom():
        with T.program("p"), T.span("a"): T.mark("b"); raise ValueError("Minister Rao resigns")
    with on(d):
        try: boom(); raise AssertionError
        except ValueError as x: assert x.args == ("Minister Rao resigns",) and x.__traceback__.tb_next.tb_frame.f_code.co_name == "boom" and x.__context__ is None
    s = spans(d); assert s["b"]["status"] == s["a"]["status"] == "failed" and s["p"]["error_class"] == "ValueError" and "Rao" not in json.dumps(records(d))
    for code in (0, 1, 3):
        r = subprocess.run([sys.executable, "-c", f"import sys,cycle_timings as T\nwith T.program('q'): sys.exit({code})"], cwd=R, env=dict(os.environ, PAKSH_CYCLE_ID=f"e{code}", PAKSH_TIMINGS_DIR=str(d))); assert r.returncode == code
        x = [r for p in (d / "timings").glob(f"e{code}.*") for r in T._lines(p)[0] if r["kind"] == "span"][0]; assert x["exit_code"] == code and x["status"] == ("failed" if code else "ok")
def test_measuring_that_fails_stops_itself_only(d):
    real = T._write; out = []
    for fault in (OSError(28, "No space left on device"), PermissionError("no"), RuntimeError("bug")):
        def bad(rec): raise fault
        with on(d):
            T._write = bad
            try:
                with T.program("p"):
                    with T.span("a"): out.append(T.timed("l")(lambda: 7)()); T.count("x")
                    assert not T.S.on; out.append(T.timed("l")(lambda: 8)()); T.mark("m"); T.ai(PROV, 0.0, 0.0, True)
                    with T.wait("net"): pass
                    assert T.child_env({"A": "1"}) == {"A": "1"}
            finally: T._write = real
    assert out == [7, 8] * 3
def test_folder_that_cannot_be_used(d):
    (d / "file").write_text("x")
    with on(d / "file"):
        with T.program("p"), T.span("a"): v = 5
    with on("Q:/none/such"):
        with T.program("p"): v += 1
    assert v == 6
def test_low_disk_writes_nothing(d):
    real = T.shutil.disk_usage; T.shutil.disk_usage = lambda p: types.SimpleNamespace(free=5)
    try:
        with on(d), T.program("p"): T.count("x")
    finally: T.shutil.disk_usage = real
    assert not (d / "timings").exists()
def test_many_writers_at_once(d):
    code = "import threading,cycle_timings as T\ndef w():\n    for i in range(500): T.count('n')\nwith T.program('p'):\n    ts=[threading.Thread(target=w) for _ in range(8)];[t.start() for t in ts];[t.join() for t in ts]\n    for i in range(40):\n        with T.span('s'): pass\n"
    P = [subprocess.Popen([sys.executable, "-c", code], cwd=R, env=dict(os.environ, PAKSH_CYCLE_ID="c1", PAKSH_TIMINGS_DIR=str(d))) for _ in range(4)]; assert [p.wait(60) for p in P] == [0] * 4
    r = records(d); assert sum(x["counts"]["n"] for x in r if x["kind"] == "counts") == 16000 and sum(x["kind"] == "span" and x["stage"] == "s" for x in r) == 160 and sum(T._lines(p)[1] for p in (d / "timings").glob("*")) == 0
def test_killed_program_is_interrupted_and_the_parent_unknown(d):
    with on(d):
        with T.program("live"):
            with T.span("refresh") as s:
                p = subprocess.Popen([sys.executable, "-c", "import time,cycle_timings as T\nwith T.program('child'):\n    print('up',flush=True);time.sleep(60)"], cwd=R, env=T.child_env(), stdout=subprocess.PIPE); p.stdout.readline(); p.kill(); s.exit(p.wait()); p.stdout.close()
    s = spans(d); assert s["child"]["status"] == "interrupted" and s["child"]["elapsed_s"] is None and s["child"]["parent"] == s["refresh"]["id"] and s["refresh"]["status"] == "failed" and s["refresh"]["exclusive_s"] is None
def ai_records(d): return {(x["provider"], x["model"]): x for x in records(d) if x["kind"] == "ai"}
def http(code): return T.urllib.error.HTTPError("u", code, SECRET[2], {}, None)
def test_ai_reported_and_estimated_apart_and_no_text(d):
    with on(d):
        with T.program("analyze"):
            now = time.monotonic(); T.ai(PROV, now - 5, now - 3, True, answer=dict(usage=dict(prompt_tokens=1_000_000, completion_tokens=5, total_tokens=1_500_000)), texts=(SECRET[3], SECRET[0])); T.ai(PROV, now - 1, now - 1, True, answer={}, texts=("x" * 400, "y" * 40), again=True)
            T.ai(dict(name="groq", model="g"), now, now, False, error=RuntimeError(SECRET[2])); T.ai(dict(name="groq", model="g"), now - 2.5, now, False, error=http(429)); T.ai(dict(name="new", model="n", billed=True), now, now, True, answer=dict(usage=dict(prompt_tokens=5, completion_tokens=5)))
            T.rejected(ValueError("model/JSON failure: " + SECRET[0])); T.rejected(ValueError("model/JSON failure: all providers failed -> x"))
    a = ai_records(d); g = a["gemini", "gemini-2.5-flash-lite"]; assert g["tokens_reported"] == dict(requests=1, tokens_in=1_000_000, tokens_out=500_000, est_usd=.3) and g["tokens_estimated"]["tokens_in"] == 100 and g["confirmed_usd"] is None and g["retries"] == {"after_format_refusal": 1}
    assert g["attempts"] == g["ok"] == 2 and 3.9 < g["request_s_sum"] < 4.6 and 2.9 < g["request_s_max"] < 3.4 and 2.9 < g["wall_s"] < g["request_s_sum"] and g["quota_wait_s_sum"] == 2          # two at once: the sum is more than the time that passed
    q = a["groq", "g"]; assert q["failures"] == {"unknown": 1, "rate_limit": 1} and q["failed"] == 2 and q["allowance"] == "free" and q["tokens_reported"]["est_usd"] is None and a["new", "n"]["tokens_reported"]["est_usd"] is None and not any(s in json.dumps(records(d)) for s in SECRET)
    c = [x for x in records(d) if x["kind"] == "counts"][0]["counts"]; assert c["editorial.not_accepted.not_json"] == c["editorial.not_accepted.no_provider"] == 1
class Awful:
    """Whatever is asked of it goes wrong"""
    def __getattr__(self, k): raise RuntimeError("awful")
    def __getitem__(self, k): raise RuntimeError("awful")
    def __bool__(self): raise RuntimeError("awful")
    def __len__(self): raise RuntimeError("awful")
def test_malformed_values_are_counted_and_the_rest_goes_on(d):
    with on(d):
        with T.program("x"):
            for u in (5, "x", [], dict(prompt_tokens="many"), dict(prompt_tokens=3), dict(prompt_tokens=3, total_tokens=1), dict(prompt_tokens=True, completion_tokens=1), Awful()): T.ai(PROV, time.monotonic(), time.monotonic(), True, answer=dict(usage=u), texts=("a" * 40, "b" * 8))
            T.ai(Awful(), 0.0, 0.0, True, answer=Awful(), texts=Awful()); T.ai(PROV, None, None, True); T.ai(PROV, 0.0, 0.0, False, error=Awful()); T.feed(Awful()); T.retry_reason(Awful(), None); T.rejected(Awful()); T.count("a", lambda: Awful().x); T.count("a", "three"); T.counts("b.", dict(x=lambda: 1 / 0, y=4)); T.count("good", 2)
            with T.span(lambda: 1 / 0): pass
            assert T.S.on
    c = next(x for x in records(d) if x["kind"] == "counts")["counts"]; assert c["good"] == 2 and c["b.y"] == 4 and "a" not in c and "b.x" not in c and c["telemetry.unreadable"] >= 12, c
    g = ai_records(d)["gemini", "gemini-2.5-flash-lite"]; assert g["ok"] == 8 and g["tokens_estimated"]["requests"] == 8 and g["tokens_reported"]["requests"] == 0
def test_failures_are_told_apart_by_kind_not_by_words(d):
    import socket, ssl
    E = T.urllib.error; k = T.failure_kind
    def wrapped():
        try:
            try: raise TimeoutError()
            except TimeoutError as x: raise RuntimeError("no words about it") from x
        except RuntimeError as x: return x
    assert [k(x) for x in (TimeoutError(), socket.timeout(), E.URLError(TimeoutError()), wrapped(), E.URLError(E.URLError(TimeoutError())))] == ["timeout"] * 5
    assert k(E.URLError(socket.gaierror())) == "name_lookup" and k(E.URLError(ConnectionResetError())) == "connection" and k(E.URLError(ssl.SSLCertVerificationError())) == "secure_connection" and k(ValueError()) == "unreadable_answer" and [k(http(c)) for c in (429, 503, 400, 403)] == ["rate_limit", "server", "format", "refused_by_site"]
    assert k(RuntimeError("the request timed out")) == k(E.URLError("timed out")) == k(OSError(5, "x")) == "unknown"; loop = ValueError(); loop.__context__ = RuntimeError(); loop.__context__.__context__ = loop; assert k(loop.__context__) == "unreadable_answer"


START = "2026-12-26T10:00:00+00:00"
def flow(kind_counts=None, spans=(), **pub):
    s = lambda i, p, st, **k: dict(dict(kind="span", id=i, parent=p, stage=st, start=START, end="2026-12-26T10:30:00+00:00", elapsed_s=1800, status="ok", exit_code=0, cycle="c"), **k)
    C = {"rss.inserted": 100, "rss.sources_planned": 100, "rss.sources_ok": 98, "gdelt.queries_planned": 16, "gdelt.queries_ok": 9, "editorial.stories_processed": 100, "editorial.not_accepted.not_json": 3}; C.update(kind_counts or {})
    return [s("1", None, "cycle"), s("2", "1", "refresh"), s("3", "1", "export"), s("4", "2", "ingest"), *[s(f"x{n}", "1", st, **k) for n, (st, k) in enumerate(spans)], dict(kind="counts", counts=C)] + ([dict(kind="publish", **dict(dict(commit_ok=True, push_ok=True, remote_ok=True, nothing_new=False), **pub))] if pub.get("commit_ok", True) is not None else [])
def old(end="2026-12-26T07:00:00+00:00", **k): return dict(dict(outcome="published", end=end, **{"class": "ordinary_healthy"}, elapsed_s=1800, reports_per_hour=30.0, backlog_left=7), **k)
def W(h, first=False, purpose=None, **k): return T.workload(flow(**k), h, 180, first, purpose)
def test_workload_classes(d):
    a = W([old()], True); assert a["class"] == "ordinary_healthy" and a["baseline"] and a["hours_since"] == 3 and a["new_reports"] == 100 and a["outcome"] == "published" and a["first_of_process"] and a["backlog_left_by_previous"] == 7 and a["steps"]["remote_receipt"] == "ok" and a["steps"]["public_marker"] == "not checked"
    assert W([old("2026-12-26T02:00:00+00:00")])["class"] == "catch_up" and W([old(), old(outcome="failed: refresh")])["class"] == "recovery" and W([])["class"].startswith("unclassified") and W([old()], purpose="maintenance")["class"] == "maintenance" and W([old()], commit_ok=None)["class"] == "maintenance"
    many = dict(kind_counts={"rss.inserted": 900}); assert W([old()] * 20, **many)["class"] == "exceptional" and W([old()] * 19, **many)["class"] == "ordinary_healthy" and W([old(**{"class": "ordinary_degraded"})] * 20, **many)["class"] == "ordinary_healthy"          # degraded ones set no standard
def test_failed_or_poor_updates_are_no_baseline_but_are_kept(d):
    f = W([old()], push_ok=False, remote_ok=False); assert f["class"] == "failed" and f["outcome"] == "failed: publish" and not f["baseline"] and f["steps"]["git_commit"] == "ok" and f["steps"]["git_push"] == "failed" and f["elapsed_s"] == 1800
    for c, word in (({"rss.sources_ok": 80}, "rss: 80 of 100"), ({"gdelt.queries_ok": 7}, "gdelt: 7 of 16"), ({"editorial.not_accepted.no_provider": 30}, "texts: 67 of 100")):
        a = W([old()], kind_counts=c); assert a["class"] == "ordinary_degraded" and not a["baseline"] and a["degraded_because"] == [word], a["degraded_because"]
    assert W([old()], spans=[("backfill", dict(exit_code=1, status="failed"))])["degraded_because"] == ["backfill ended with code 1"] and "did not finish" in W([old()], spans=[("start_x", dict(status="interrupted", exit_code=None))])["degraded_because"][0]
    r = flow(); r[1]["status"] = "failed"; assert T.workload(r, [old()], 180, False)["class"] == "failed"
def test_a_text_that_was_written_at_the_second_try_is_no_fault(d):
    R = flow({"editorial.not_accepted.no_provider": 30, "backfill.upgraded": 33, "backfill.left": 0}); a = T.workload(R, [old()], 180, False); assert a["class"] == "ordinary_healthy" and a["texts"] == dict(refused_at_first=33, still_plain=0), a["texts"]
    R = flow({"editorial.not_accepted.no_provider": 30, "backfill.upgraded": 20}); a = T.workload(R, [old()], 180, False); assert a["class"] == "ordinary_degraded" and a["degraded_because"] == ["texts: 87 of 100"], a["degraded_because"]
    R = flow() + [dict(kind="counts", program="backfill", counts={"editorial.not_accepted.not_json": 40, "backfill.upgraded": 0})]; assert T.workload(R, [old()], 180, False)["class"] == "ordinary_healthy"          # old stories that failed again are no fault of this update
    assert T.workload(flow({"gdelt.queries_ok": 16, "gdelt.refusals": 40}), [old()], 180, False)["class"] == "ordinary_healthy"          # refused first, answered later
def test_missing_measurements_are_no_fault_of_the_update(d):
    a = W([old()], kind_counts={"rss.sources_planned": None}); assert a["class"] == "ordinary_unmeasured" and not a["baseline"] and a["degraded_because"] == [] and a["not_measured"] == ["ingest: no counts"], a
    s = lambda code: flow(spans=[("start_analyze", dict(id="p", exit_code=code, status="ok" if code == 0 else "failed")), ("analyze", dict(id="q", parent="p", exit_code=None, status="interrupted", elapsed_s=None))])
    a = T.workload(s(0), [old()], 180, False); assert a["class"] == "ordinary_unmeasured" and "ended well" in a["not_measured"][0], a["not_measured"]
    a = T.workload(s(1), [old()], 180, False); assert a["class"] == "ordinary_degraded" and any("did not finish" in x for x in a["degraded_because"]), a["degraded_because"]
    a = W([old()], kind_counts={"rss.sources_planned": None, "gdelt.queries_ok": 2}); assert a["class"] == "ordinary_degraded" and a["not_measured"]          # both are told; the real fault gives the name
    assert T.workload(flow(), [old(**{"class": "ordinary_unmeasured"})], 180, False)["class"] == "ordinary_healthy"
def test_no_clock_of_the_measuring_can_stop_a_program(d):
    import types, io as _io, ai_providers as P
    def broken(*a): raise OSError("no clock")
    real, opened = T.time, P.urllib.request.urlopen; provider = dict(name="gemini", model="m", base_url="http://x", billed=True); os.environ["GEMINI_API_KEY"] = "test"; answer = json.dumps(dict(choices=[dict(message=dict(content="hello"))])).encode()
    fake = types.SimpleNamespace(monotonic=broken, perf_counter=broken, process_time=broken, time=broken, time_ns=broken, sleep=real.sleep)
    class R(_io.BytesIO): pass
    P.urllib.request.urlopen = lambda *a, **k: R(answer)
    try:
        for clocks_break_after_the_start in (False, True):
            with on(d):
                if not clocks_break_after_the_start: T.time = fake
                with T.program("analyze"):
                    T.time = fake; assert P._chat_once(provider, "x", True) == "hello"
                    with T.span("a"), T.loop("b"), T.wait("net"): T.mark("c"); T.count("d"); done = T.timed("e")(lambda: 5)()
                    assert done == 5
                T.time = real
    finally: T.time, P.urllib.request.urlopen = real, opened; os.environ.pop("GEMINI_API_KEY", None)
def test_a_site_that_does_not_answer_is_no_failed_push(d):
    r = flow() + [dict(kind="public", marker="not seen", story="not seen", result="timeout")]; a = T.workload(r, [old()], 180, False); assert a["outcome"] == "published" and a["class"] == "ordinary_healthy" and a["steps"]["git_push"] == "ok" and a["steps"]["public_check"] == "timeout" and T.workload(flow() + [], [a], 180, False)["class"] != "recovery"
def test_site_changes_from_a_real_repository(d):
    g = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false", *a], cwd=d, capture_output=True, text=True, check=True).stdout
    g("init", "-q"); s = d / "_site/story"; s.mkdir(parents=True); w = lambda n, x: (s / f"{n}.html").write_text(x); [w(n, f"page {n}") for n in range(5)]; g("add", "."); g("commit", "-qm", "1"); w(0, "page 0"); w(1, "changed"); w(9, "page 3"); (s / "3.html").unlink(); (s / "4.html").unlink(); g("add", "-A"); g("commit", "-qm", "2")          # 9 has the text of 3: added and deleted, not renamed
    root, T.ROOT = T.ROOT, d
    try: names = T._git("diff", "--name-status", "--no-renames", "HEAD^", "HEAD", "--", "_site").splitlines(); n = len(T._git("ls-files", "_site").splitlines()); wrong = T._git("no-such-command")
    finally: T.ROOT = root
    c = T.site_changes(names, n); assert [c[f"site.files_{k}"] for k in ("added", "modified", "deleted", "generated", "generated_but_unchanged", "reused_without_generation")] == [1, 1, 2, 4, 2, 0] and wrong is None, c
    c = T.site_changes(names, n, reused=1); assert c["site.files_reused_without_generation"] == 1 and c["site.files_generated"] == 3 and c["site.files_generated_but_unchanged"] == 1
def test_leftovers_are_bounded_and_nothing_else_is_touched(d):
    p = d / "timings"; p.mkdir(); (d / "cycle_timings.jsonl").write_text("x"); now = time.time(); mk = lambda n, age_h: ((p / n).write_text("x" * 100), os.utime(p / n, (now - age_h * 3600,) * 2))
    other = ["live.jsonl", "gdelt_metrics.jsonl", "20261226T010101Z-ab12.5.jsonl.bak", "x20261226T010101Z-ab12.5.jsonl"]; [mk(n, 9000) for n in other]; mk("20261201T010101Z-ab12.5.jsonl", 9000); mk("20261201T010101Z-aaaa.6.jsonl", 9000); mk("20261226T010101Z-bbbb.7.jsonl", 24); mk("20261226T010101Z-cccc.8.jsonl", 1); (p / "20261201T010101Z-dddd.9.jsonl").mkdir()
    with on(d):
        assert T.tidy("20261201T010101Z-aaaa") == 1 and all((p / n).exists() for n in [*other, "20261201T010101Z-aaaa.6.jsonl", "20261226T010101Z-bbbb.7.jsonl", "20261226T010101Z-cccc.8.jsonl", "20261201T010101Z-dddd.9.jsonl"])
        keep = T.KEEP_PARTS, T.KEEP_BYTES
        try: T.KEEP_PARTS = 2; assert T.tidy() == 1 and (p / "20261226T010101Z-cccc.8.jsonl").exists() and (p / "20261226T010101Z-bbbb.7.jsonl").exists(); T.KEEP_PARTS, T.KEEP_BYTES = 400, 150; assert T.tidy() == 1 and (p / "20261226T010101Z-cccc.8.jsonl").exists()
        finally: T.KEEP_PARTS, T.KEEP_BYTES = keep
    with on(d / "no such folder"): assert T.tidy() == 0
def test_joining_that_is_cut_off_leaves_the_parts_and_raises_nothing(d):
    real = T.workload, T.os.replace
    with on(d):
        with T.program("live"): T.count("n")
        def bad(*a, **k): raise OSError(28, "No space left on device")
        try: T.workload = bad; T._after("c1", dict(every_min=1, first_of_process=True), True)
        finally: T.workload = real[0]
        assert list((d / "timings").glob("c1.*")) and not (d / "cycle_timings.jsonl").exists()
def test_two_joins_at_once(d):
    code = "import sys,cycle_timings as T\nfor i in range(15):\n    c=f'20261226T0101{i:02}Z-{sys.argv[1]}'\n    T.S.on,T.S.cycle,T.S.program=True,c,'live'\n    with T.span('cycle'): pass\n    T.join_parts(c,dict(every_min=1,first_of_process=False))\n    T.tidy(c)"
    P = [subprocess.Popen([sys.executable, "-c", code, f"aaa{n}"], cwd=R, env=dict(os.environ, PAKSH_TIMINGS_DIR=str(d))) for n in range(3)]; assert [p.wait(90) for p in P] == [0] * 3
    good, bad = T._lines(d / "cycle_timings.jsonl"); assert bad == 0 and sum(r["kind"] == "workload" for r in good) == 45 and not list((d / "timings").glob("*"))


def test_join_broken_line_size_and_leftovers(d):
    with on(d):
        with T.program("live"): T.count("n")
        p = next((d / "timings").glob("c1.*")); t = p.read_text(encoding="utf8").replace('"stage": "live"', '"stage": "cycle"'); p.write_text(t + '{"kind": "span", "id\n', encoding="utf8"); o = d / "timings/old.1.jsonl"; o.write_text("x"); os.utime(o, (1, 1)); n = d / "timings/other.1.jsonl"; n.write_text("x")
        (d / "cycle_timings.jsonl").write_text("not a record\n" + "x" * T.MAX_BYTES); w = T.join_parts("c1", dict(every_min=180, first_of_process=True)); assert w["broken_lines"] == 1 and w["outcome"] == "skipped" and w["class"] == "maintenance"
        assert not p.exists() and o.exists() and n.exists() and (d / "cycle_timings.1.jsonl").exists() and (d / "cycle_timings.jsonl").stat().st_size < 20_000
def test_lines_are_limited(d):
    with on(d), T.program("p"):
        for _ in range(T.MAX_LINES + 50):
            with T.span("s"): pass
    assert len(records(d)) == T.MAX_LINES
def test_public_check_names_what_it_saw(d):
    def run(answers, story=5, limit=100):
        clock = [0.0]; A = iter(answers)
        def get(url): v = next(A); return (_ for _ in ()).throw(OSError("x")) if v is None else v
        return T.watch_public("https://s", "2026-B", story, "page\r\n", get, lambda s: clock.__setitem__(0, clock[0] + s), lambda: clock[0], limit)
    m = lambda b: json.dumps(dict(built_at=b)); r = run([m("2026-A"), m("2026-B"), "earlier page", "page\n"]); assert r["result"] == "seen" and r["marker_after_s"] == 15 and r["story_after_s"] == 30
    r = run([m("2026-B")] + ["earlier page"] * 9); assert r["marker"] == "seen" and r["story"] == "not seen" and r["result"] == "timeout"
    assert run([m("2026-A")] * 9)["marker"] == "not seen" and run([None] * 9)["result"] == "failed: no answer" and run([m("2026-C")])["result"] == "superseded" and run([m("2026-B")], None)["story"] == "not checked"
def test_background_job_never_raises(d):
    with on(d): T._after("no-such-cycle", dict(every_min=1, first_of_process=True), True)


def test_live_cycle_same_result_with_and_without(d):
    import live
    seen = {}; keep = (live._run_program, live._deploy, live.runlocked.acquire, live.runlocked.release, live._verify_production_db_identity, live._log, T._after)
    for flag in ("0", "1"):
        calls = []
        live._run_program = lambda a: (calls.append(tuple(a)), 3 if a[0] == "backfill.py" else 0)[1]; live._deploy = lambda: (calls.append("deploy"), dict(commit_ok=True, push_ok=True, remote_ok=True, detail="remote abc verified"))[1]
        live.runlocked.acquire = lambda n: calls.append("lock") or True; live.runlocked.release = lambda: calls.append("free"); live._verify_production_db_identity = lambda: None; live._log = lambda m: None; T._after = lambda *a: calls.append("after") if flag == "1" else None
        try:
            with on(d, PAKSH_TIMINGS=flag):
                with T.cycle(180, True, False) as c: live.cycle(True, 100)
                getattr(c, "job", threading.Thread()).join(5) if flag == "1" else None
        finally: pass
        seen[flag] = calls
    live._run_program, live._deploy, live.runlocked.acquire, live.runlocked.release, live._verify_production_db_identity, live._log, T._after = keep
    assert seen["1"] == seen["0"] + ["after"] and seen["0"][0] == "lock" and seen["0"][-1] == "free", seen
    s = spans(d); assert {"cycle", "refresh", "backfill", "export", "publish"} <= set(s) and s["backfill"]["exit_code"] == 3
def test_refresh_stops_and_goes_on_as_before(d):
    import refresh
    keep = refresh.subprocess.run; got = {}
    for flag in ("0", "1"):
        E = []
        refresh.subprocess = types.SimpleNamespace(run=lambda cmd, **k: (E.append((Path(cmd[1]).name, k.get("env") is None)), types.SimpleNamespace(returncode=3 if "cluster" in cmd[1] else 0))[1])
        with on(d, PAKSH_TIMINGS=flag), redirect_stdout(io.StringIO()):
            with T.program("refresh"):
                refresh.run("a", "ingest.py"); refresh.run_optional("b", "cluster.py")
                try: refresh.run("c", "cluster.py"); code = 0
                except SystemExit as x: code = x.code
        got[flag] = ([e[0] for e in E], code, E[0][1])
    refresh.subprocess = subprocess; assert got["0"][:2] == got["1"][:2] == (["ingest.py", "cluster.py", "cluster.py"], 3) and got["0"][2] and not got["1"][2]
CARDS = [("english", "A neutral headline about the budget"), ("hindi", "संसद में बजट पर चर्चा, विपक्ष ने उठाए सवाल"), ("long", "A very long headline that goes on and on about a decision of the court " * 4), ("mixed", "Delhi दिल्ली “quotes” – ₹5,000 crore")]
def plain_save(og, ev, path, photo):
    """The card as it was saved before the change: straight into the file"""
    from PIL import Image
    real = Image.Image.save; box = {}
    def keep(self, fp, *a, **k): box["img"] = self.copy(); return real(self, fp, *a, **k)
    try: Image.Image.save = keep; og.render_story_card(ev, str(path) + ".x", photo=photo)
    finally: Image.Image.save = real
    real(box["img"], str(path), "PNG", optimize=True)
def test_share_cards_are_the_same_files(d):
    import og_images as og
    from PIL import Image
    big = Image.effect_noise((1600, 1100), 60).convert("RGB"); same = 0
    for name, title in CARDS:
        for ph in (None, big):
            ev = dict(id=1, title=title, topic="Politics", region="India", lean_counts=dict(left=2, center=3, right=1)); plain_save(og, ev, d / "a.png", ph)
            with on(d), T.program("export"): og.render_story_card(ev, str(d / "b.png"), photo=ph)
            a, b = (d / "a.png").read_bytes(), (d / "b.png").read_bytes(); assert a == b and len(b) < 4_000_000, name; same += 1
    assert same == 8
def test_share_cards_when_something_fails(d):
    """No photo, a photo that cannot be fetched, a card that cannot be encoded, one that cannot be written: the other cards are made and the build goes on, as before; nothing is kept in memory"""
    import gc, weakref, og_images as og
    from PIL import Image
    ev = lambda n, **k: dict(dict(id=n, title=f"Story {n}", topic="Politics", region="India", lean_counts=dict(left=1, center=1, right=0)), **k); fetch, save = og._fetch_image, Image.Image.save; o = d / "og"; o.mkdir(); (o / "4.png").mkdir(); held = []          # 4: a folder is in the way, so writing fails
    def ask(url):
        if "error" in url: raise OSError("no")
        return None
    def enc(self, fp, *a, **k):
        if isinstance(fp, io.BytesIO): held.append(weakref.ref(self))
        if len(held) == 3: raise OSError("encoder error")
        return save(self, fp, *a, **k)
    try:
        og._fetch_image, Image.Image.save = ask, enc
        with on(d), T.program("export"): made = og.render_story_cards_batch([ev(1), ev(2, image_url="https://none/x.jpg"), ev(3, image_url="https://error/x.jpg"), ev(4), ev(5)], str(o))
    finally: og._fetch_image, Image.Image.save = fetch, save
    assert made == {1, 2, 5} and not (o / "3.png").exists() and all(Image.open(o / f"{n}.png").size == (1200, 630) for n in made); gc.collect(); assert not [r for r in held if r() is not None]
    c = next(x for x in records(d) if x["kind"] == "counts")["counts"]; assert c["export.images_written"] == 3 and c["export.images_requested"] == 2 and c["export.images_usable"] == 0
def test_ai_request_same_with_and_without(d):
    import ai_providers as A
    body = json.dumps(dict(choices=[dict(message=dict(content="{\"title\": \"x\"}"))], usage=dict(prompt_tokens=10, completion_tokens=4, total_tokens=14))).encode(); prov = dict(name="gemini", base_url="https://none", model="gemini-2.5-flash-lite", billed=True); os.environ[A._key_env(prov)] = "test"; real = A.urllib.request.urlopen; asked = []
    class Resp(io.BytesIO): pass
    def fake(req, timeout=None): asked.append((req.full_url, req.data)); return Resp(body)
    A.urllib.request.urlopen = fake
    try:
        a = A._chat_once(prov, "p", True)
        with on(d), T.program("analyze"): b = A._chat_once(prov, "p", True)
        def refuse(req, timeout=None): raise A.urllib.error.HTTPError("u", 429, "no", {}, io.BytesIO(b"limit"))
        A.urllib.request.urlopen = refuse; errs = []
        for x in (None, 1):
            try:
                if x:
                    with on(d), T.program("analyze"): A._chat_once(prov, "p", True)
                else: A._chat_once(prov, "p", True)
            except RuntimeError as e: errs.append(str(e))
    finally: A.urllib.request.urlopen = real
    assert a == b and asked[0] == asked[1] and len(asked) == 2 and errs == ["HTTP 429 limit"] * 2
def test_retry_reason_uses_the_pipelines_rule(d):
    import analyze as A
    cov = {s: dict(count=5) for s in ("left", "center", "right")}
    with on(d), T.program("analyze"): T.retry_reason(dict(coverage=cov, framing=dict(left="", center="A full sentence about what this side wrote on it.", right="")), A.compute_content_complete); T.retry_reason(dict(coverage=cov, framing=dict(left="x" * 80, center="x" * 80, right="x" * 80)), lambda *a: True)
    c = next(x for x in records(d) if x["kind"] == "counts")["counts"]; assert {k: v for k, v in c.items() if "retry" in k} == {"editorial.retry_reason.left_text_missing": 1, "editorial.retry_reason.right_text_missing": 1, "editorial.retry_reason.other": 1}, c
def test_feed_timeouts_and_failures(d):
    import ingest as I
    from feedparser.util import FeedParserDict as F
    keep = I.feedparser.parse; src = dict(name="n", id="x", language="en"); E = T.urllib.error; got = {}
    def thrown(x):
        def f(*a, **k): raise x
        return f
    cases = [thrown(TimeoutError()), lambda *a, **k: F(bozo=True, entries=[], bozo_exception=E.URLError(TimeoutError())), thrown(OSError("timed out")), lambda *a, **k: F(bozo=False, entries=[], status=403), lambda *a, **k: F(bozo=False, entries=[], status=200), lambda *a, **k: F(entries=[])]
    try:
        for flag in ("0", "1"):
            with on(d, PAKSH_TIMINGS=flag), T.program("ingest"), redirect_stdout(io.StringIO()) as o:
                got[flag] = []
                for f in cases:
                    I.feedparser.parse = f
                    try: got[flag].append(I.ingest_feed("https://x", src, set()))
                    except Exception as x: got[flag].append(type(x).__name__)          # the last case: as before, measuring or not
                got[flag].append(o.getvalue())
    finally: I.feedparser.parse = keep
    c = next(x for x in records(d) if x["kind"] == "counts")["counts"]; assert got["0"] == got["1"] and c["rss.feeds_timed_out"] == 2 and c["rss.failed_because.unknown"] == 1 and c["rss.failed_because.refused_by_site"] == 1 and c["rss.feeds_ok"] == 1, (got, c)
def test_malformed_ai_answer_does_not_change_the_request(d):
    """An answer with a broken 'usage', and a fault inside the measuring during a provider's error: same result, same error, one request, the place in the queue given back"""
    import ai_providers as A
    prov = dict(name="gemini", base_url="https://none", model="m", billed=True); os.environ[A._key_env(prov)] = "test"; real = A.urllib.request.urlopen, A._limiter_for, T.failure_kind, T.S.__class__; res = {}
    class Lim:
        def __init__(self): self.log = []
        def acquire(self, n): self.log.append("take")
        def release(self): self.log.append("give")
        def note_error(self, x): self.log.append("error")
    def boom(e): raise RuntimeError("fault in the measuring")
    answers = [json.dumps(dict(choices=[dict(message=dict(content="hi"))], usage=u)).encode() for u in ("x", 5, dict(prompt_tokens="a"), [1])] + [json.dumps(dict(nothing=1)).encode(), http, TimeoutError("late"), 400]
    try:
        for flag in ("0", "1"):
            res[flag] = []; T.failure_kind = boom if flag == "1" else real[2]
            with on(d, PAKSH_TIMINGS=flag), T.program("analyze"):
                for a in answers:
                    lim = Lim(); n = []; A._limiter_for = lambda p: lim
                    def ask(req, timeout=None):
                        n.append(1)
                        if a is http: raise A.urllib.error.HTTPError("u", 503, "no", {}, io.BytesIO(b"busy"))
                        if a == 400 and len(n) == 1: raise A.urllib.error.HTTPError("u", 400, "no", {}, io.BytesIO(b"no json mode"))
                        if isinstance(a, Exception): raise a
                        return io.BytesIO(answers[0] if a == 400 else a)
                    A.urllib.request.urlopen = ask
                    try: r = A._chat_once(prov, "p", True)
                    except Exception as x: r = (type(x).__name__, str(x), type(x.__cause__).__name__)
                    res[flag].append((r, len(n), lim.log))
                assert flag == "0" or T.S.on
    finally: A.urllib.request.urlopen, A._limiter_for, T.failure_kind, _ = real
    assert res["0"] == res["1"] and [x[0] for x in res["1"][:4]] == ["hi"] * 4 and res["1"][5][0] == ("RuntimeError", "HTTP 503 busy", "HTTPError") and res["1"][5][2] == ["take", "error"] and res["1"][6][2] == ["take", "give"] and res["1"][7][1] == 2, res
def test_gdelt_run_with_broken_metrics_returns_the_same(d):
    import gdelt_source as G
    class Wr:
        def __init__(self, *a): self.n = 0
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def insert(self, *a, **k): self.n += 1; return self.n
        def flush(self): pass
        close = flush
    names = ("_fetch", "_build_stage_metrics", "_emit_stage_metrics", "ArticleWriter"); keep = {k: getattr(G, k) for k in names}; got = {}
    def fetch(q, *a, metrics=None, **k):
        if metrics is not None: metrics.update(articles="many", classifications=None, attempts_exhausted=Awful())
        return []
    try:
        G._fetch, G._build_stage_metrics, G._emit_stage_metrics, G.ArticleWriter = fetch, (lambda *a, **k: {}), (lambda m: None), Wr
        for flag in ("0", "1"):
            with on(d, PAKSH_TIMINGS=flag), T.program("gdelt"), redirect_stdout(io.StringIO()) as o: got[flag] = (G.run(queries=["a", "b"], timespan="1d"), o.getvalue()); assert flag == "0" or T.S.on
    finally: [setattr(G, k, v) for k, v in keep.items()]
    c = next(x for x in records(d) if x["kind"] == "counts")["counts"]; assert got["0"] == got["1"] and c["gdelt.queries_planned"] == 2 and "gdelt.refusals" not in c and "gdelt.queries_refused" not in c and c["telemetry.unreadable"] >= 3, (got, c)
def test_only_known_words_in_the_pipeline(d):
    """Stage and counter names are fixed text in the source: nothing of a story can get into them."""
    for f in ("live", "refresh", "ingest", "gdelt_source", "cluster", "analyze", "backfill", "export_static", "og_images", "ai_providers"):
        for n in ast.walk(ast.parse((R / f"{f}.py").read_text(encoding="utf8"))):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and n.func.value.id == "timings" and n.func.attr in ("mark", "timed", "count", "wait", "loop", "program", "counts"):
                a = n.args[0]; assert isinstance(a, ast.Constant) or isinstance(a, ast.IfExp) and all(isinstance(x, (ast.Constant, ast.IfExp)) for x in (a.body, a.orelse)), (f, n.lineno)


if __name__ == "__main__":
    bad = 0
    for name, f in list(globals().items()):
        if not name.startswith("test_"): continue
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as x:
            try: f(Path(x)); print("ok  ", name)
            except (Exception, SystemExit) as e: import traceback; bad += 1; print("FAIL", name, type(e).__name__, str(e)[:300], "line", traceback.extract_tb(e.__traceback__)[-1].lineno)
    print("failed:", bad); sys.exit(bool(bad))
