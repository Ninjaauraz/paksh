"""Run: python test_cards.py [path to chrome]"""
import copy, shutil, sys, tempfile, pathlib
from data import S; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import paksh_cards as P
ch = sys.argv[1] if len(sys.argv) > 1 else None; out = pathlib.Path(tempfile.mkdtemp())
st = {k: v for k, v in copy.deepcopy(S).items()}
n, m = P.previews(st, out, ch); assert n == len(st); print('all made', n)
n, _ = P.previews(st, out, ch); assert n == 0; print('nothing changed, nothing made')
old = m['32933']['file']; st['32933']['n'] += 1; n, m = P.previews(st, out, ch); assert n == 1 and m['32933']['file'] != old and (out / old).exists(); print('one count changed, one made, old file kept')
A = lambda d, **k: {**copy.deepcopy(d), **k}
with P.Cards(ch) as c:
    f = out / 't.jpg'; g = lambda s, **k: c.make(dict(story=s, **k), f)
    b = S['32933']
    assert g(A(b, state='held')) == 'sealed' and g(A(b, state='withdrawn'), format='pt') is None
    assert g(A(b, sens=2)) == 'sealed' and g(A(b, sens=2), format='sq') is None and g(A(b, sens=1)) == 'quiet'
    assert g(A(b, ph=None)) == 'D' and g(A(S['33352'], ph=None)) == 'C'
    ph = {**S['33352']['ph'], 'f': 'missing'}; assert g(A(S['33352'], ph=ph)) == 'C'
    long = 'Government announces review of rules after committee report on state finances ' * 3
    r = g(A(S['33352'], t=long.strip())); assert r in ('C', 'sealed'); print('225 character headline uses', r)
    assert g(A(b, t=long * 3)) == 'sealed'
    assert g(S['32967'], format='pt', compare=1) is None
print('held, withdrawn, sensitive, missing photo, long headline and no comparison all correct'); shutil.rmtree(out)
