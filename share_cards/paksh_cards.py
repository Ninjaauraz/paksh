"""Paksh share cards. Python and Playwright, one reused browser page, one capture per card.

  python paksh_cards.py stories.json out/          link previews, only the ones that changed
  python paksh_cards.py stories.json out/ --one 32933 pt [--compare]    one download, on demand
  python paksh_cards.py pages.json out/ --pages     homepage (D, Read once), sections and other pages

A story is the dict used in data.py. Withheld cards return None: offer no button.
"""
import hashlib, json, pathlib, sys
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent
ALLOW = 'ABCD'          # all four approved; remove a letter to switch a family off
PHOTOS = json.loads((HERE / 'photos.json').read_text(encoding='utf-8'))
VERSION = hashlib.sha256(b''.join((HERE / f).read_bytes() for f in ('cards.css', 'cards.js', 'home.js'))).hexdigest()[:8]

def key(job):
    """Same inputs, same name. A changed input gets a new name, so apps fetch it again."""
    return hashlib.sha256((VERSION + ALLOW + json.dumps(job, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()[:12]

class Cards:
    def __init__(self, chrome=None, review=False): self.chrome = chrome; self.review = review   # review=True only for reference pictures
    def __enter__(self):
        self.p = sync_playwright().start()
        self.b = self.p.chromium.launch(executable_path=self.chrome, args=['--allow-file-access-from-files'])
        self.g = self.b.new_page(viewport={'width': 1200, 'height': 1920})
        if self.review: self.g.add_init_script('window.PAKSH_REVIEW=true')
        self.g.goto((HERE / 'stage.html').as_uri())
        self.g.evaluate('document.fonts.ready.then(()=>1)'); self.g.wait_for_timeout(200)
        return self
    def __exit__(self, *a): self.b.close(); self.p.stop()
    def _build(self, job):
        return self.g.evaluate('''async o=>{let hk=null;if(o.home){const h=homeCard(o.home==='default'?'':o.home,o.lang==='hi',o.photos);hk=h.k;o.html=h.html}
          if(!o.home&&!o.place&&!o.template)o.template=(o.format||'og')==='og'?Paksh.choose(o.story,o.allow):null;
          const r=Paksh.render(o),e=document.getElementById('stage');if(!r.html)return{t:r.t};
          e.innerHTML=r.html;const ok=Paksh.fit(e.firstElementChild);
          await Promise.all([...e.querySelectorAll('img')].map(i=>i.decode().catch(()=>0)));
          const broken=[...e.querySelectorAll('img')].some(i=>!i.naturalWidth);return{t:hk?'home-'+hk:r.t||'recomposed',w:r.w,h:r.h,ok,broken}}''', {'photos': PHOTOS, **job, 'allow': ALLOW})
    def make(self, job, path, quality=84):
        r = self._build(job)
        if r['t'] == 'withheld': return None
        og = job.get('format', 'og') == 'og' and 'story' in job
        if r['broken'] and 'story' in job:                    # photo missing: redraw without it
            job = {**job, 'story': {**job['story'], 'ph': None}, 'template': None}; r = self._build(job)
        if not r['ok'] and og:                                # headline too long: type card, then plain card
            r = self._build({**job, 'template': 'C'})
            if not r['ok']: r = self._build({**job, 'template': 'sealed'})
        elif not r['ok']: return None                         # never cut a headline: no download instead
        if r['broken'] and job.get('place', {}).get('ph'):    # same for a section card
            r = self._build({**job, 'place': {**job['place'], 'ph': None}})
        if r['broken'] and job.get('home'): r = self._build({**job, 'home': 'default'})
        if r['broken']: return None                           # never publish a card with a hole in it
        path = pathlib.Path(path); path.parent.mkdir(parents=True, exist_ok=True); tmp = path.with_suffix('.part')
        self.g.screenshot(path=str(tmp), type='jpeg', quality=quality, clip=dict(x=0, y=0, width=r['w'], height=r['h']))
        tmp.replace(path); return r['t']

def withdraw(ids, out):
    """Held, withdrawn or removed: delete every card and download of these stories, both languages. Then clear the CDN."""
    out = pathlib.Path(out); mf = out / 'manifest.json'; m = json.loads(mf.read_text(encoding='utf-8')) if mf.exists() else {}; n = 0
    for i in {str(i).removesuffix('h') for i in ids}:
        for lang in ('', 'h'):
            m.pop(i + lang, None)
            for f in [*out.glob(f'{i}{lang}-*.jpg'), *out.glob(f'paksh-{i}{lang}-*.jpg')]: f.unlink(); n += 1
    if out.exists(): mf.write_text(json.dumps(m, indent=1, sort_keys=True), encoding='utf-8')
    return n

def pages(items, out, chrome=None, review=False):
    """Homepage default in both languages, then every section and information page."""
    out = pathlib.Path(out); made = {}
    with Cards(chrome, review) as c:
        for lang in ('en', 'hi'):
            made['home-' + lang] = c.make(dict(home='default', lang=lang), out / f'home-{lang}.jpg')
        for i, o in enumerate(items): made[o['k']] = c.make(dict(place=o, lang=o['lang']), out / f'page-{i:02d}.jpg')
    return made

def previews(stories, out, chrome=None):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True); mf = out / 'manifest.json'
    m = json.loads(mf.read_text(encoding='utf-8')) if mf.exists() else {}
    bad = [k for k, s in stories.items() if s.get('state', 'live') != 'live']
    if bad:                                                   # no file may show that such a story exists
        withdraw(bad, out); m = json.loads(mf.read_text(encoding='utf-8')); gone = {k.removesuffix('h') for k in bad}
        stories = {k: s for k, s in stories.items() if k.removesuffix('h') not in gone}
    todo = []
    for k, s in stories.items():
        name = f"{k}-{key(dict(story=s))}.jpg"
        if m.get(k, {}).get('file') != name or not (out / name).exists(): todo.append((k, s, name))
    if todo:
        with Cards(chrome) as c:
            for k, s, name in todo:
                try: m[k] = dict(file=name, card=c.make(dict(story=s), out / name))
                except Exception as e: print('kept the previous card for', k, e)   # one failure never stops the run
    mf.write_text(json.dumps(m, indent=1, sort_keys=True), encoding='utf-8'); return len(todo), m

def run_jobs(file, out):
    """What the site build uses (share_build.py): [{"name", "job"}] in, one line of JSON out for each finished card, so that
    whatever was drawn before a crash or a time limit still counts. Names only: no text of any story is printed."""
    out = pathlib.Path(out); jobs = json.loads(pathlib.Path(file).read_text(encoding='utf-8'))
    with Cards() as c:
        for j in jobs:
            try:
                t = c.make(j['job'], out / j['name'])
                if t is None and j['job'].get('story', {}).get('sum'):      # a sentence that does not fit is left out, the headline never
                    t = c.make({**j['job'], 'story': {**j['job']['story'], 'sum': ''}}, out / j['name'])
                print(json.dumps([j['name'], t]), flush=True)
            except Exception as e: print(json.dumps([j['name'], None, type(e).__name__]), flush=True)

if __name__ == '__main__':
    if '--jobs' in sys.argv: run_jobs(*sys.argv[2:4]); sys.exit()
    a = [x for x in sys.argv[1:] if not x.startswith('--')]; st = json.loads(pathlib.Path(a[0]).read_text(encoding='utf-8'))
    if '--one' in sys.argv:
        job = dict(story=st[a[2]], format=a[3], compare='--compare' in sys.argv)
        p = pathlib.Path(a[1]) / f"paksh-{a[2]}-{a[3]}{'-comparison' if job['compare'] else ''}-{key(job)}.jpg"
        if p.exists(): print(p)
        else:
            with Cards() as c: print(p if c.make(job, p) else 'withheld')
    elif '--pages' in sys.argv: print(pages(st, a[1]))
    else: print(previews(st, a[1])[0], 'made')
