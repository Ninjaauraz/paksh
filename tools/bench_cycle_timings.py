"""What the measuring itself costs: the same work with and without it, in turns. No network, no production database, no paid request.   py tools/bench_cycle_timings.py [site/data/events folder]"""
import io, json, os, sqlite3, statistics, sys, tempfile, time
from contextlib import redirect_stdout
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R)); box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); D = Path(box.name)
os.environ.update(PAKSH_DATA_DIR="", PAKSH_TIMINGS_DIR=str(D)); os.environ.pop("PAKSH_CYCLE_ID", None)
import cycle_timings as T, ai_providers, cluster, database, export_static as ex, ingest, numpy as np, og_images as og
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
database.DB_PATH = str(D / "t.db"); database._db_initialized = True
events = [json.loads(p.read_text(encoding="utf8")) for p in sorted(Path(sys.argv[1] if len(sys.argv) > 1 else R / "_site/data/events").glob("*.json"))[-250:]]; shell = (R / "static/index.html").read_text(encoding="utf8"); photo = Image.effect_noise((900, 700), 60).convert("RGB"); rng = np.random.default_rng(1); vec = rng.normal(size=(900, 1024)).astype("float32"); n = [0]


def pages():
    c = sqlite3.connect(D / "a.db"); c.execute("create table if not exists article_publisher_url(original_url text primary key,publisher_url,status,domain_consistent)")
    for e in events: ex._annotate_source_urls(e.get("sources"), ex._load_recovered_urls(c, e.get("sources"))); ex.write_json(D / "out" / f"{e['id']}.json", e); (D / "out" / f"{e['id']}.html").write_text(ex._story_html(shell, e, set()), encoding="utf8")
    c.close()
def cards(): [og.render_story_card(dict(e, image_url=None), str(D / "out/card.png"), photo=photo) for e in events[:4]]
def feeds():
    n[0] += 1; xml = "<rss><channel>" + "".join(f"<item><title>Report number {i} of round {n[0]} about the city</title><link>https://example.org/{n[0]}/{i}</link><description>Some words on it</description></item>" for i in range(400)) + "</channel></rss>"
    with database.ArticleWriter() as w: ingest.ingest_feed(xml, dict(name="Example", language="en", id="x"), set(), w)
def grouping(): cluster.cached_embedder([f"text {n[0]} {i}" for i in range(900)], lambda t: [vec[i % 900] for i in range(len(t))]); cluster.cluster_vectors(cluster._normalize(vec), kw=[set()] * 900, langs=["en"] * 900); n[0] += 1
body = json.dumps(dict(choices=[dict(message=dict(content="{}"))], usage=dict(prompt_tokens=9, completion_tokens=2, total_tokens=11))).encode(); prov = dict(name="sim", base_url="https://none", model="m"); os.environ[ai_providers._key_env(prov)] = "test"
def answer(req, timeout=None): time.sleep(.02); return io.BytesIO(body)          # a provider that needs 20 ms; real ones need seconds
def requests():
    with ThreadPoolExecutor(8) as p: list(p.map(lambda i: ai_providers._chat_once(prov, "x" * 9000, True), range(80)))


ai_providers.urllib.request.urlopen = answer; database.init_db(); rounds = 12; print(f"{'work':<10}{'off, s':>9}{'on, s':>9}{'difference':>12}{'own cost':>10}")
t = time.perf_counter(); c0 = 0
os.environ["PAKSH_CYCLE_ID"] = "b"
with T.program("b"):
    f = T.timed("x")(int); g = int; k = 100_000; a = time.perf_counter(); [f() for _ in range(k)]; b = time.perf_counter(); [g() for _ in range(k)]; each = ((b - a) - (time.perf_counter() - b)) / k
    a = time.perf_counter()
    for _ in range(200):
        with T.span("s"): pass
    per_span = (time.perf_counter() - a) / 200
for name, work in dict(pages=pages, cards=cards, feeds=feeds, grouping=grouping, requests=requests).items():
    work(); t = {0: [], 1: []}; calls = [0]
    for i in range(rounds * 2):
        on = (i + i // 2) % 2; T.S.__init__(); os.environ.pop("PAKSH_CYCLE_ID", None)
        if on: os.environ["PAKSH_CYCLE_ID"] = f"b{i}"
        a = time.perf_counter()
        with redirect_stdout(io.StringIO()), T.program(name): work(); calls[0] = max(calls[0], sum(v["n"] for s in T.S.stack for v in s.loops.values()))
        t[on].append(time.perf_counter() - a)
    off, on_ = min(t[0]), min(t[1])          # the best of each: other programs on the PC only ever make a run slower
    print(f"{name:<10}{off:>9.3f}{on_:>9.3f}{100 * (on_ / off - 1):>11.1f}%{100 * (calls[0] * each + per_span + 2 * per_span) / off:>9.2f}%   median above best without measuring {100 * (statistics.median(t[0]) / off - 1):.0f}%, {calls[0]} timed calls")
print(f"one timed call {each * 1e6:.1f} microseconds; one span with its line on disk {per_span * 1000:.2f} ms")
