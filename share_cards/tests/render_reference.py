"""Draws every approved card again and compares it with ../reference/cards. Run: py share_cards/tests/render_reference.py OUT_FOLDER FOLDER_WITH_THE_APPROVED_CARDS [only]
Exit code 1 if a size differs or a card looks different from the approved picture.
Pictures are compared at one sixth of their size, because computers smooth the edges of letters differently.
Two different cards score 10 or more. The same card on another computer scores under 0.1."""
import json, pathlib, re, sys
from PIL import Image, ImageChops
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import paksh_cards as P
REF = pathlib.Path(sys.argv[2]); out = pathlib.Path(sys.argv[1]); only = sys.argv[3] if len(sys.argv) > 3 else ''
S = json.loads((pathlib.Path(__file__).with_name('stories.example.json')).read_text(encoding='utf-8')); G = json.loads((pathlib.Path(__file__).with_name('pages.example.json')).read_text(encoding='utf-8'))
def job(n):
    a = n.split('-')
    if a[0] == 'home': return dict(home=a[1], lang=a[2])
    if a[0] == 'page': return dict(place=G[int(a[1])], lang=G[int(a[1])]['lang'])
    if a[0] == 'sealed': return dict(story=dict(id=0, t='', state='held', lang='hi' if n.endswith('hi') else 'en'))
    if a[0] == 'fam': return dict(story=S[a[2]], template=a[1])
    if a[0] == 'og': return dict(story=S[a[1]])
    return dict(story=S[a[2]], format=a[1], compare=a[0] == 'cmp')
LIMIT, KNOWN = 1.0, {'page-10': 7.0}   # 'Corrections' fills its line, so it can land one 2 px type step up or down
small = lambda i: i.resize((i.width // 6, i.height // 6), Image.BOX)
bad, rep = 0, {}
with P.Cards(review=True) as c:
    for f in sorted(REF.glob('*.jpg')):
        if not f.stem.startswith(only): continue
        t = c.make(job(f.stem), out / f.name); a, b = Image.open(f).convert('L'), Image.open(out / f.name).convert('L') if t else None
        if not t or a.size != b.size: bad += 1; rep[f.stem] = 'missing or wrong size'; continue
        h = ImageChops.difference(small(a), small(b)).histogram(); share = 100 * sum(h[40:]) / sum(h)
        rep[f.stem] = dict(card=t, size=list(a.size), kb=round((out / f.name).stat().st_size / 1024), difference=round(share, 2))
        if share > KNOWN.get(f.stem, LIMIT): bad += 1; print('LOOKS DIFFERENT', f.stem, round(share, 2))
(out / 'report.json').write_text(json.dumps(rep, indent=1), encoding='utf-8')
v = [r['difference'] for r in rep.values() if isinstance(r, dict)]
print(len(rep), 'cards drawn,', bad, 'different, worst', max(v, default=0)); sys.exit(1 if bad else 0)
