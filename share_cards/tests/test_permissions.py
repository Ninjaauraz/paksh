"""Photograph permission, homepage default and withdrawal. Run: python test_permissions.py [path to chrome]"""
import copy, json, pathlib, shutil, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import paksh_cards as P
H = pathlib.Path(__file__).resolve().parent; S = json.loads((H / 'stories.example.json').read_text(encoding='utf-8')); G = json.loads((H / 'pages.example.json').read_text(encoding='utf-8'))
ch = sys.argv[1] if len(sys.argv) > 1 else None; out = pathlib.Path(tempfile.mkdtemp()); n = 0
def ok(what, cond):
    global n; n += 1
    if not cond: raise SystemExit('FAILED: ' + what)
BAD = dict(no_licence=dict(lic=''), no_photographer=dict(by=''), no_source_page=dict(page=''), blocked=dict(block=1), unknown_kind=dict(type=''), no_width=dict(w=0), too_small=dict(w=500))
with P.Cards(ch) as c:
    draw = lambda **o: c.g.evaluate('o=>{const r=Paksh.render(o);return[r.t,(r.html||"").includes("<img")]}', o)
    base = {k: S[i] for k, i in dict(A='33352', B='32951', D='32933').items()}
    for fam, s in base.items():
        ok(f'{fam} shows a permitted photograph', draw(story=s, template=fam) == [fam, True])
        for why, ch_ in BAD.items():
            b = copy.deepcopy(s); b['ph'].update(ch_)
            ok(f'{fam} automatic, {why}', draw(story=b)[1] is False)
            t, img = draw(story=b, template=fam); ok(f'{fam} forced, {why}', not img and t in 'CD')
            for f in ('sq', 'pt', 'st'): ok(f'{fam} download {f}, {why}', draw(story=b, format=f)[1] is False)
    ok('D without permission keeps its bricks', draw(story={**S['32933'], 'ph': None}) == ['D', False])
    for s in (1, 2): ok(f'sensitive {s} never has a photograph', not any(draw(story={**S['32933'], 'sens': s}, format=f)[1] for f in ('og', 'sq', 'pt', 'st')))
    nat = [p for p in G if p['k'].startswith('National')]
    ok('a page card without a source page has no photograph', nat and all(not draw(place=p)[1] for p in nat))
    home = lambda k, ph: c.g.evaluate('([k,p])=>homeCard(k,false,p).k', [k, ph])
    ok('homepage default is D', home('', P.PHOTOS) == 'd')
    full = {k: {**v, 'page': v['page'] or 'https://example.org/x'} for k, v in P.PHOTOS.items()}
    ok('B is allowed only when all eight photographs pass', home('b', full) == 'b' and home('b', P.PHOTOS) == 'd')
    for k in 'ace': ok(f'homepage {k} still available', home(k, P.PHOTOS) == k)
with P.Cards(ch) as c:
    t = out / 't.jpg'; g = lambda s, **k: c.make(dict(story=s, **k), t)
    ok('a download that is made is reported as made', all(g(S['32933'], format=f) for f in ('sq', 'pt', 'st')) and g(S['32933'], format='pt', compare=True))
    ok('a held story has no download', all(g({**S['32933'], 'state': 'held'}, format=f) is None for f in ('sq', 'pt', 'st')))
    ok('sensitive 2 has no download', g({**S['32933'], 'sens': 2}, format='pt') is None)
    gone = {**S['32951'], 'ph': {**S['32951']['ph'], 'f': 'missing'}}; ok('a photograph file that will not load gives the type card', g(gone) == 'C')
(out / "t.jpg").unlink()
two = {k: S[k] for k in ('32933', '32933h', '33352')}
P.previews(two, out, ch); (out / 'paksh-32933-pt-x.jpg').write_bytes(b'x')
two['32933'] = {**two['32933'], 'state': 'held'}; k, m = P.previews(two, out, ch)
left = sorted(p.name for p in out.glob('*.jpg')); ok('a held story leaves no file and no record in either language', list(m) == ['33352'] and len(left) == 1 and left[0].startswith('33352-'))
shutil.rmtree(out); print(n, 'permission checks passed')
