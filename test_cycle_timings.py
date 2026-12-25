"""cycle_timings.py: right numbers, no private text, and no way to change what the pipeline does. No network, no database.   py test_cycle_timings.py"""
import ast, io, json, os, subprocess, sys, tempfile, threading, time, types
from contextlib import redirect_stdout
from pathlib import Path
R = Path(__file__).resolve().parent; sys.path.insert(0, str(R))
import cycle_timings as T
os.environ.pop("PAKSH_TIMINGS", None)          # run_tests.py switches measuring off for all the other tests

SECRET = ["Minister Rao resigns", "https://example.org/a/secret-story", "sk-ABCDEF1234567890", "You are a neutral editor"]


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
        with T.program("x"), T.span("y"): T.mark("z"); T.count("a"); T.ai("p", "m", True)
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
                    assert not T.S.on; out.append(T.timed("l")(lambda: 8)()); T.mark("m"); T.ai("p", "m", True)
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
def test_ai_reported_and_estimated_apart_and_no_text(d):
    with on(d):
        with T.program("analyze"):
            T.ai("gemini", "gemini-2.5-flash-lite", True, usage=dict(prompt_tokens=1_000_000, completion_tokens=5, total_tokens=1_500_000), texts=(SECRET[3], SECRET[0]), allowance="paid"); T.ai("gemini", "gemini-2.5-flash-lite", True, texts=("x" * 400, "y" * 40), allowance="paid")
            T.ai("groq", "g", False, T.failure_reason(RuntimeError("HTTP 429 " + SECRET[2])), quota_s=2.5); T.ai("other", "new-model", True, usage=dict(prompt_tokens=5, completion_tokens=5), allowance="paid"); T.rejected(ValueError("model/JSON failure: " + SECRET[0])); T.rejected(ValueError("model/JSON failure: all providers failed -> x"))
    r = records(d); a = {(x["provider"], x["tokens_source"]): x for x in r if x["kind"] == "ai"}; g = a["gemini", "reported"]; assert g["tokens_out"] == 500_000 and g["est_usd"] == .3 and g["billed_usd"] is None and a["gemini", "estimated"]["tokens_in"] == 100
    assert a["groq", "none"]["failures"] == {"rate_limit": 1} and a["groq", "none"]["est_usd"] is None and a["other", "reported"]["est_usd"] is None and not any(s in json.dumps(r) for s in SECRET)
    c = [x for x in r if x["kind"] == "counts"][0]["counts"]; assert c["editorial.not_accepted.not_json"] == c["editorial.not_accepted.no_provider"] == 1


START = "2026-12-26T10:00:00+00:00"
def flow(kind_counts=None, **pub):
    s = lambda i, p, st, **k: dict(dict(kind="span", id=i, parent=p, stage=st, start=START, end="2026-12-26T10:30:00+00:00", elapsed_s=1800, status="ok", cycle="c"), **k)
    return [s("1", None, "cycle"), s("2", "1", "refresh"), s("3", "1", "export"), dict(kind="counts", counts=kind_counts or {"rss.inserted": 100})] + ([dict(kind="publish", **dict(dict(commit_ok=True, push_ok=True, remote_ok=True, nothing_new=False), **pub))])
def old(end, **k): return dict(dict(outcome="published", end=end, **{"class": "ordinary"}, elapsed_s=1800, reports_per_hour=30.0), **k)
def test_workload_classes(d):
    W = lambda h, first=False, **k: T.workload(flow(**k), h, 180, first); a = W([old("2026-12-26T07:00:00+00:00")]); assert a["class"] == "ordinary" and a["hours_since"] == 3 and a["new_reports"] == 100 and a["outcome"] == "published"
    assert W([old("2026-12-26T02:00:00+00:00")])["class"] == "catch_up" and W([old("2026-12-26T07:00:00+00:00", outcome="failed: refresh")])["class"] == "recovery" and W([], True)["class"] == "startup" and W([old("2026-12-26T07:00:00+00:00")], True)["class"] == "startup"
    assert W([old("2026-12-26T07:00:00+00:00")] * 20, kind_counts={"rss.inserted": 900})["class"] == "breaking" and W([old("2026-12-26T07:00:00+00:00")] * 19, kind_counts={"rss.inserted": 900})["class"] == "ordinary" and W([], remote_ok=False)["outcome"] == "failed: publish"
def test_join_broken_line_size_and_leftovers(d):
    with on(d):
        with T.program("live"): T.count("n")
        p = next((d / "timings").glob("c1.*")); t = p.read_text(encoding="utf8").replace('"stage": "live"', '"stage": "cycle"'); p.write_text(t + '{"kind": "span", "id\n', encoding="utf8"); o = d / "timings/old.1.jsonl"; o.write_text("x"); os.utime(o, (1, 1)); n = d / "timings/other.1.jsonl"; n.write_text("x")
        (d / "cycle_timings.jsonl").write_text("not a record\n" + "x" * T.MAX_BYTES); w = T.join_parts("c1", dict(every_min=180, first_of_process=True)); assert w["broken_lines"] == 1 and w["outcome"] == "skipped" and w["class"] == "startup"
        assert not p.exists() and not o.exists() and n.exists() and (d / "cycle_timings.1.jsonl").exists() and (d / "cycle_timings.jsonl").stat().st_size < 20_000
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
def test_share_card_is_the_same_file(d):
    import og_images as og
    from PIL import Image
    ev = dict(id=1, title="A neutral headline that needs more than one line on the card", topic="Politics", region="India", lean_counts=dict(left=2, center=3, right=1)); photo = Image.effect_noise((900, 700), 60).convert("RGB")
    for ph in (None, photo):
        og.render_story_card(ev, str(d / "a.png"), photo=ph)
        with on(d), T.program("export"): og.render_story_card(ev, str(d / "b.png"), photo=ph)
        img = Image.open(d / "a.png"); img.load(); img.save(d / "c.png", "PNG", optimize=True); assert (d / "a.png").read_bytes() == (d / "b.png").read_bytes() == (d / "c.png").read_bytes()          # c: saved straight to a file, as before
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
def test_feed_timeouts_are_told_apart(d):
    import ingest as I
    keep = I.feedparser.parse; src = dict(name="n", id="x", language="en"); got = []
    def late(*a, **k): raise OSError("timed out")
    I.feedparser.parse = late
    try:
        with on(d), T.program("ingest"), redirect_stdout(io.StringIO()):
            got.append(I.ingest_feed("https://x", src, set())); I.feedparser.parse = lambda *a, **k: (_ for _ in ()).throw(OSError("refused")); got.append(I.ingest_feed("https://x", src, set()))
    finally: I.feedparser.parse = keep
    c = next(x for x in records(d) if x["kind"] == "counts")["counts"]; assert got == [(0, 0)] * 2 and c["rss.feeds_timed_out"] == 1 and c["rss.feeds_failed"] == 1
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
