"""UX-006C. Run with two tools/ux/serve_routes.py copies on 8865 and 8869."""
import json, os, traceback
from pathlib import Path
from playwright.sync_api import sync_playwright
out=Path(os.environ.get('NAV_RESULTS','.'))
base='http://127.0.0.1:'
def check(browser,port,width,design,lang,size=100,motion='dev',touch=False,js=True):
    ctx=browser.new_context(viewport=dict(width=width,height=840),has_touch=touch,java_script_enabled=js,
        forced_colors='active' if size==200 else 'none',reduced_motion='reduce' if motion=='red' else 'no-preference')
    p=ctx.new_page()
    p.set_default_timeout(3500)
    errors=[]
    requests=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base) else r.abort())
    p.on('request',lambda r:requests.append(r) if r.url.startswith(base) else None)
    p.add_init_script("if(!localStorage.getItem('paksh:v1'))localStorage.setItem('paksh:v1',"+json.dumps(json.dumps(dict(c=design,lang=lang,p=dict(size=size,motion=motion))))+")")
    url=base+str(port)
    if width==768:p.add_init_script("Object.defineProperty(navigator,'standalone',{value:true})")
    p.goto(url)
    p.wait_for_timeout(1400)
    name=f'{browser.browser_type.name}-{port}-{width}-{design}-{lang}-{size}-{js}'
    print(name,errors,flush=True)
    L=p.locator
    if width in (390,1366) and js:
        p.screenshot(path=out/(name+'.png'))
        print('local requests, transferred bytes incl headers, DOM',len(requests),
            p.evaluate("performance.getEntriesByType('navigation').concat(performance.getEntriesByType('resource')).reduce((s,r)=>s+r.transferSize,0)"),
            L('*').count(),flush=True)
    if port==8865:return ctx.close()
    assert L('[data-sb]').count()==1 and L('.dn').count()==0
    nav=L('#sections')
    if not js:
        nav.locator('a').nth(1).click()
        assert p.url.endswith('/national')
        return ctx.close()
    assert not errors and L('html.'+design+'.'+lang).count()
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    if design=='A' and width>=900:
        assert abs(nav.bounding_box()['y']-L('.wm').first.bounding_box()['y'])<36
    before=len(requests)
    state=lambda:nav.evaluate('e=>e.scrollLeft')
    if width==768 and browser.browser_type.name=='chromium':
        session=ctx.new_cdp_session(p)
        y=nav.bounding_box()['y']+20
        def finger(kind,x):
            session.send('Input.dispatchTouchEvent',dict(type=kind,touchPoints=[] if x is None else [dict(x=x,y=y)]))
        finger('touchStart',480)
        for x in range(460,160,-20):
            finger('touchMove',x)
            p.wait_for_timeout(15)
        p.wait_for_timeout(150)
        finger('touchEnd',None)
        p.wait_for_timeout(250)
        assert state()>0 and p.url==url+'/'
    if width==390:
        nav.hover()
        p.mouse.wheel(150,0)
        p.wait_for_timeout(400)
        assert state()>0
        nav.locator('a').first.focus()
        p.keyboard.press('ArrowRight')
        assert nav.locator('a').nth(1).evaluate('a=>a===document.activeElement')
    if touch:
        p.dispatch_event('#sections','pointerover',dict(pointerType='mouse'))
    arrow=L('[data-rail-next]')
    if nav.evaluate('e=>e.scrollWidth>e.clientWidth+2'):
        arrow.click()
        p.wait_for_timeout(350)
        assert state()>0
        nav.locator('a').last.focus()
        p.wait_for_timeout(350)
        assert state()>0
    trigger=L('[data-menu]:visible').first
    trigger.click()
    p.wait_for_timeout(300)
    assert L('#menu[open] [data-close]:focus').count()
    assert L('#menu a').count()==11 and L('#menu a[target]').get_attribute('href')=='https://www.instagram.com/paksh.news/'
    if width==768:assert L('#menu [data-a=install]').is_hidden()
    assert L('#menu .c6').is_hidden()
    assert L('#menu').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    if width in (390,1366):p.screenshot(path=out/(name+'-menu.png'))
    p.keyboard.press('Escape')
    p.wait_for_timeout(300)
    assert trigger.evaluate('e=>e===document.activeElement')
    assert not [r.url for r in requests[before:] if '/data/ui/section-' in r.url]
    print('interaction requests',[r.url for r in requests[before:]],flush=True)
    nav.evaluate("""n=>{const a=n.lastElementChild.cloneNode(true);a.textContent='Extra';n.append(a)}""")
    p.wait_for_timeout(100)
    nav.evaluate('n=>n.lastElementChild.remove()')
    if width==390:
        nav.locator('a').last.click()
        p.wait_for_timeout(700)
        assert L('#sections [aria-current=page]').count()
        p.go_back()
        p.wait_for_timeout(600)
        assert state()>0
        trigger.click()
        L('#menu a[href="/settings"]').click()
        L('[data-x=arr]').first.click()
        assert p.evaluate("JSON.parse(localStorage.getItem('paksh:v1')).p.arr")
    if width==1366:
        p.evaluate("scrollTo(0,450)")
        p.wait_for_timeout(400)
        p.locator('[data-a=lang]').first.evaluate('e=>e.click()')
        p.wait_for_selector('html.en')
        assert p.evaluate('scrollY')>0
        L('[data-tour=view]').first.evaluate('e=>e.click()')
        L('[data-a=view][data-x=D]').first.click()
        p.wait_for_selector('html.D')
        p.keyboard.press('Escape')
        p.wait_for_timeout(600)
        assert p.evaluate('scrollY')>0
        story=L('main a[href^="/story/"]').first.get_attribute('href')
        p.goto(url+story)
        p.wait_for_selector('#sections [aria-current=location]')
        assert L('main article').count()
        p.reload()
        p.wait_for_selector('#sections [aria-current=location]')
        ctx.set_offline(True)
        trigger.click()
        L('#menu [data-close]').click()
        p.wait_for_timeout(350)
        assert not L('#menu[open]').count()
        ctx.set_offline(False)
    assert not errors,errors
    ctx.close()

with sync_playwright() as pw:
    failures=0
    engines=0
    for engine in (pw.chromium,pw.firefox,pw.webkit):
        try:
            path=Path(engine.executable_path)
            if not path.exists():
                path=next(path.parent.parent.glob(engine.name+'-*/'+path.name)) if engine.name=='webkit' else next(path.parents[2].glob('firefox-*/firefox/firefox.exe'))
            b=engine.launch(executable_path=str(path))
        except Exception:
            traceback.print_exc()
            continue
        engines+=1
        cases=[(390,'D','en'),(1366,'A','hi'),(320,'A','en',200,'none',True),(768,'D','hi',100,'red',True),(5120,'A','en'),(375,'D','en',100,'dev',False,False)]
        for case in cases:
            try:
                if case[0] in (390,1366):check(b,8865,*case)
                check(b,8869,*case)
                print('PASS',case,flush=True)
            except Exception:
                failures+=1
                traceback.print_exc()
            finally:
                for ctx in b.contexts:ctx.close()
        b.close()
    assert engines>0
    print('Failures',failures)
    raise SystemExit(bool(failures))

