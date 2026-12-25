"""Takes every measuring call out of the changed programs and compares the rest with main, statement by statement. Prints what is really different.   py tools/compare_without_timing.py [commit of main]"""
import ast, difflib, subprocess, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; BASE = (sys.argv[1:] or ["f74da6947b"])[0]
ours = lambda n: isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "timings"
call = lambda n, *names: isinstance(n, ast.Call) and ours(n.func) and (not names or n.func.attr in names)


class Strip(ast.NodeTransformer):
    def body(self, L): return [y for x in L for z in [self.visit(x)] if z is not None for y in (z if isinstance(z, list) else [z])]
    def visit_Import(self, n): n.names = [a for a in n.names if a.name != "cycle_timings"]; return n if n.names else None
    def visit_Expr(self, n): return None if call(n.value) else self.generic_visit(n)
    def visit_Call(self, n): n = self.generic_visit(n); return n.args[0] if call(n.func, "timed") else n          # timed("x")(f) is f
    def visit_FunctionDef(self, n): n.decorator_list = [d for d in n.decorator_list if not call(d, "timed")]; return self.generic_visit(n)
    def visit_With(self, n): n = self.generic_visit(n); n.items = [i for i in n.items if not call(i.context_expr)]; return n if n.items else n.body


def text(src): t = Strip().visit(ast.parse(src)); ast.fix_missing_locations(t); return ast.unparse(t).splitlines()
for f in "live refresh ingest gdelt_source cluster analyze backfill ai_providers export_static og_images".split():
    old = ast.unparse(ast.parse(subprocess.run(["git", "show", f"{BASE}:{f}.py"], cwd=R, capture_output=True, check=True).stdout.decode("utf8"))).splitlines(); new = text((R / f"{f}.py").read_text(encoding="utf8"))
    D = [l for l in difflib.unified_diff(old, new, lineterm="", n=0) if l[:3] not in ("---", "+++") and l[:2] != "@@"]; print(f"== {f}.py: {'the same without the measuring' if not D else f'{len(D)} lines differ'}"); print("\n".join("   " + l[:170] for l in D[:60]))
