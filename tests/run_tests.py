"""Regression tests for the portfolio.

Run from the project folder:
    pip install playwright && playwright install chromium
    python3 tests/run_tests.py            # all tests
    python3 tests/run_tests.py --static   # file checks only, no browser

Static tests read index.html directly. Browser tests start a local server
and drive Chromium through the real page. Each test prints PASS or FAIL;
the exit code is the number of failures.
"""
import functools, http.server, json, os, re, shutil, subprocess, sys, tempfile, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = open(os.path.join(ROOT, 'index.html'), encoding='utf8').read()
RESULTS = []

def test(fn):
    def run(*a):
        try:
            fn(*a); RESULTS.append((fn.__name__, True, '')); print('PASS', fn.__name__)
        except Exception as e:
            RESULTS.append((fn.__name__, False, str(e))); print('FAIL', fn.__name__, '-', str(e)[:300])
    run.__name__ = fn.__name__
    return run

def inline_scripts():
    return [m.group(2) for m in re.finditer(r'<script([^>]*)>(.*?)</script>', HTML, re.S)
            if 'src=' not in m.group(1) and m.group(2).strip()]

def de_dict():
    return json.loads(re.search(r'const DE=(\{.*?\});', HTML, re.S).group(1))

# ---------------------------------------------------------------- static tests
@test
def inline_js_parses():
    """Every inline <script> block is valid JavaScript (needs Node.js)."""
    node = shutil.which('node')
    if not node: raise AssertionError('node not installed; cannot check syntax')
    for i, js in enumerate(inline_scripts()):
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as f: f.write(js)
        r = subprocess.run([node, '--check', f.name], capture_output=True, text=True); os.unlink(f.name)
        assert r.returncode == 0, f'script #{i+1}: {r.stderr.strip()[:200]}'

@test
def no_analytics_left():
    """GoatCounter is fully removed: no script, endpoint, attribute or privacy text."""
    for t in ['goatcounter', 'GoatCounter', 'zgo.at', 'GC_CODE', 'data-gc', 'Visitor statistics', 'Besucherstatistik']:
        assert t not in HTML, f'found "{t}"'

@test
def local_assets_exist():
    """Every local src/href/srcset file referenced by the page exists."""
    refs = set(re.findall(r'(?:src|href|poster)="([^"#:?]+)"', HTML))
    for ss in re.findall(r'srcset="([^"]+)"', HTML): refs |= {p.strip().split(' ')[0] for p in ss.split(',')}
    refs |= set(re.findall(r"""['"]((?:shots|fonts|js)/[\w./-]+|[\w-]+\.(?:webp|png|jpg|pdf|woff2))['"]""", HTML))
    refs |= set(re.findall(r"url\(([\w./-]+\.(?:woff2|webp|png|jpg))\)", HTML))
    refs = {r for r in refs if r and '${' not in r and not r.startswith(('http', 'mailto', 'tel', 'data'))}  # skip template placeholders
    missing = sorted(r for r in refs if not os.path.exists(os.path.join(ROOT, r)))
    assert not missing, f'missing files: {missing}'

@test
def german_dictionary_valid():
    """DE dictionary parses, has no duplicate translations, and the CV file name is shared by both buttons."""
    d = de_dict(); vals = list(d.values())
    dup = {v for v in vals if vals.count(v) > 1}
    assert not dup, f'duplicate German values: {list(dup)[:5]}'
    assert HTML.count('href="Siddharth_Ahir_Resume.pdf"') == 2, 'expected two CV links'

@test
def shared_helpers_defined_once():
    for name in ['window.NARROW=', 'window.REDUCED_MOTION=', 'window.clamp01=', 'window.easeInOutCubic=']:
        assert HTML.count(name) == 1, name
    assert HTML.count("prefers-reduced-motion: reduce)').matches") == 1, 'reduced-motion check duplicated'

# ---------------------------------------------------------------- browser tests
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

def serve():
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://127.0.0.1:{srv.server_address[1]}/index.html'

def page_errors(pg):
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    # ignore network failures to outside hosts (live-demo wake pings), they depend on the network, not the code
    pg.on('console', lambda m: m.type == 'error' and 'Failed to load resource' not in m.text and errs.append(m.text[:200]))
    return errs

def browser_tests(url):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        def open_page(w=1440, h=900, mobile=False, reduced=False, hash=''):
            ctx = b.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                                reduced_motion='reduce' if reduced else 'no-preference')
            pg = ctx.new_page(); errs = page_errors(pg)
            pg.goto(f'{url}?t={time.time()}{hash}'); pg.wait_for_timeout(3500)
            return ctx, pg, errs

        @test
        def loads_without_errors_at_all_sizes():
            for w, h, m in [(1440, 900, False), (390, 844, True), (2560, 1440, False), (800, 700, False)]:
                ctx, pg, errs = open_page(w, h, m)
                pg.evaluate('scrollTo(0,document.body.scrollHeight)'); pg.wait_for_timeout(800)
                over = pg.evaluate('document.documentElement.scrollWidth>innerWidth+1')
                ctx.close()
                assert not errs, f'{w}px: {errs[:3]}'
                assert not over, f'{w}px: horizontal overflow'
        loads_without_errors_at_all_sizes()

        @test
        def language_roundtrip():
            ctx, pg, errs = open_page(); pg.wait_for_timeout(1500)
            en = pg.evaluate('document.body.innerText'); pg.click('#langSw'); pg.wait_for_timeout(500)
            de = pg.evaluate('document.body.innerText'); pg.click('#langSw'); pg.wait_for_timeout(500)
            en2 = pg.evaluate('document.body.innerText'); ctx.close()
            assert en != de, 'German did not change the page'
            norm = lambda t: [l for l in re.sub(r'\d\d:\d\d', '', t).split('\n') if l.strip()]  # clocks tick, loader fades
            assert norm(en) == norm(en2), 'EN->DE->EN changed the text'
            assert not errs, errs
        language_roundtrip()

        @test
        def case_studies_open_in_both_languages():
            ctx, pg, errs = open_page()
            ids = pg.evaluate("[...new Set([...document.querySelectorAll('.plinks a[data-cs]')].map(a=>a.dataset.cs))]")
            assert ids == ['madhav', 'pulse', 'moviewise'], ids
            for lang in ['en', 'de']:
                if lang == 'de': pg.click('#langSw'); pg.wait_for_timeout(400)
                for i in ids:
                    pg.evaluate(f"document.querySelector('.plinks a[data-cs={i}]').click()"); pg.wait_for_timeout(700)
                    assert pg.evaluate("document.getElementById('cs').classList.contains('open')"), f'{i} did not open'
                    txt = pg.evaluate("document.getElementById('cs').innerText")
                    assert len(txt) > 800, f'{i} case study looks empty'
                    if lang == 'de': assert 'Wichtige Entscheidungen' in txt or 'Entscheidung' in txt, f'{i} not translated'
                    pg.keyboard.press('Escape'); pg.wait_for_timeout(400)
            ctx.close(); assert not errs, errs
        case_studies_open_in_both_languages()

        @test
        def reopen_during_close_animation():
            """Regression: opening another study while the previous one slides out used to close it again."""
            ctx, pg, errs = open_page()
            pg.evaluate("document.querySelector('.plinks a[data-cs=madhav]').click()"); pg.wait_for_timeout(700)
            pg.keyboard.press('Escape'); pg.wait_for_timeout(150)
            pg.evaluate("document.querySelector('.plinks a[data-cs=pulse]').click()"); pg.wait_for_timeout(1200)
            assert pg.evaluate("document.getElementById('cs').classList.contains('open')"), 'second case study closed itself'
            assert 'Pulse' in pg.evaluate("document.getElementById('csName').textContent")
            ctx.close(); assert not errs, errs
        reopen_during_close_animation()

        @test
        def deep_links():
            ctx, pg, errs = open_page(hash='#cs-pulse')
            assert pg.evaluate("document.getElementById('cs').classList.contains('open')"), '#cs-pulse did not open'
            ctx.close()
            for h in ['#cs-nope', '#doesnotexist']:
                ctx, pg, errs = open_page(hash=h)
                assert not errs, f'{h}: {errs}'
                assert not pg.evaluate("getComputedStyle(document.getElementById('loader')).pointerEvents!=='none'&&getComputedStyle(document.getElementById('loader')).display!=='none'&&getComputedStyle(document.getElementById('loader')).visibility!=='hidden'"), f'{h}: loader still blocks the page'
                ctx.close()
        deep_links()

        @test
        def mobile_menu_opens_and_closes():
            ctx, pg, errs = open_page(390, 844, True)
            pg.click('#menuB'); pg.wait_for_timeout(500)
            assert pg.evaluate("document.querySelector('#mnav').classList.contains('open')"), 'menu did not open'
            pg.click('#mnav a[href="#work"]'); pg.wait_for_timeout(1500)
            assert not pg.evaluate("document.querySelector('#mnav').classList.contains('open')"), 'menu stayed open'
            ctx.close(); assert not errs, errs
        mobile_menu_opens_and_closes()

        @test
        def chat_answers_and_escapes_html():
            ctx, pg, errs = open_page()
            pg.evaluate("document.getElementById('desk').scrollIntoView()"); pg.wait_for_timeout(2500)
            pg.click('#clickBtn'); pg.wait_for_timeout(2500)
            pg.click('#chips button'); pg.wait_for_timeout(3000)
            assert len(pg.evaluate("document.getElementById('chatLog').innerText")) > 40, 'starter question got no answer'
            for q in ['<img src=x onerror=alert(1)>', '', 'What did you build at Firmway?']:
                pg.fill('#chatIn', q); pg.press('#chatIn', 'Enter'); pg.wait_for_timeout(900)
            assert not pg.evaluate("[...document.querySelectorAll('#chatLog img')].some(i=>i.getAttribute('src')==='x')"), 'HTML from the visitor was rendered'
            pg.click('#chatX'); pg.wait_for_timeout(600)
            ctx.close(); assert not errs, errs
        chat_answers_and_escapes_html()

        @test
        def keyboard_scrolling_uses_smooth_scroller():
            ctx, pg, errs = open_page()
            assert pg.evaluate('typeof window.__lenis') == 'object', 'smooth scroller not shared'
            pg.mouse.click(700, 450); pg.keyboard.press('PageDown'); pg.wait_for_timeout(1500)
            assert pg.evaluate('scrollY') > 300, 'PageDown did not scroll'
            pg.keyboard.press('Home'); pg.wait_for_timeout(2000)
            assert pg.evaluate('scrollY') < 5, 'Home did not return to top'
            ctx.close(); assert not errs, errs
        keyboard_scrolling_uses_smooth_scroller()

        @test
        def legal_dialogs():
            ctx, pg, errs = open_page()
            for k in ['imp', 'ds']:
                pg.evaluate(f"document.querySelector('[data-legal={k}]').click()"); pg.wait_for_timeout(400)
                assert pg.evaluate("document.getElementById('legal').open"), f'{k} dialog did not open'
                pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
            ctx.close(); assert not errs, errs
        legal_dialogs()

        @test
        def reduced_motion_mode():
            ctx, pg, errs = open_page(reduced=True)
            assert pg.evaluate('window.REDUCED_MOTION') is True
            pg.evaluate('scrollTo(0,document.body.scrollHeight)'); pg.wait_for_timeout(1000)
            ctx.close(); assert not errs, errs
        reduced_motion_mode()

        @test
        def cv_download_served():
            ctx, pg, errs = open_page()
            r = pg.request.get(url.replace('index.html', 'Siddharth_Ahir_Resume.pdf'))
            assert r.status == 200 and r.body()[:4] == b'%PDF', 'CV not served as a PDF'
            ctx.close()
        cv_download_served()
        b.close()

if __name__ == '__main__':
    for t in [inline_js_parses, no_analytics_left, local_assets_exist, german_dictionary_valid, shared_helpers_defined_once]: t()
    if '--static' not in sys.argv:
        srv, url = serve()
        try: browser_tests(url)
        finally: srv.shutdown()
    failed = [r for r in RESULTS if not r[1]]
    print(f'\n{len(RESULTS)-len(failed)}/{len(RESULTS)} passed')
    sys.exit(len(failed))
