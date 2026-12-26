"""How much memory the share images need when they are encoded in memory first (cycle-timings) and when they are saved straight to the file (main). No network.   py tools/bench_card_memory.py [images]"""
import io, os, sys, tempfile, time, tracemalloc
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image
import cycle_timings as T
n = int(sys.argv[1]) if len(sys.argv) > 1 else 60; d = tempfile.mkdtemp(prefix="cards-"); noise = Image.frombytes("RGB", (1200, 630), os.urandom(1200 * 630 * 3)); soft = Image.effect_noise((1200, 630), 40).convert("RGB")          # noise cannot be compressed: the largest file there can be
for name, img in (("largest possible", noise), ("like a photo", soft)):
    out = {}
    for way in ("file", "memory", "file", "memory"):
        tracemalloc.start(); t = time.perf_counter()
        for k in range(n // 10):
            p = os.path.join(d, f"{way}{k}.png")
            if way == "file": img.save(p, "PNG", optimize=True)
            else:
                b = io.BytesIO(); img.save(b, "PNG", optimize=True)
                with open(p, "wb") as f: f.write(b.getbuffer())
        now, peak = tracemalloc.get_traced_memory(); tracemalloc.stop(); out[way] = (peak / 1e6, now / 1e6, (time.perf_counter() - t) / (n // 10))
    same = open(os.path.join(d, "file0.png"), "rb").read() == open(os.path.join(d, "memory0.png"), "rb").read()
    print(f"{name}: file size {os.path.getsize(os.path.join(d, 'file0.png')) / 1e6:.2f} MB | peak extra memory: to file {out['file'][0]:.2f} MB, in memory {out['memory'][0]:.2f} MB | left afterwards {out['memory'][1]:.3f} MB | per image {out['file'][2]:.3f} s and {out['memory'][2]:.3f} s | same bytes: {same}")
print(f"most memory of this program: {T._peak_mb()} MB"); import shutil; shutil.rmtree(d, ignore_errors=True)
