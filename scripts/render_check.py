"""Open every page in a headless browser and make sure it actually draws.

Run from the repo root:  python scripts/render_check.py
Needs Playwright:        pip install playwright && python -m playwright install chromium

Fails if a page throws a script error, leaves a chart loading, or shows a
blank number. Takes screenshots into render-check/ so a person can look.
If the d3 CDN can't be reached, set D3_PATH to a local copy of d3.min.js.
"""
import asyncio
import functools
import http.server
import os
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, 'site')
OUT = os.path.join(ROOT, 'render-check')
PAGES = ['index', 'inside', 'trade', 'us', 'china', 'play']


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=SITE)
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


async def run(port):
    from playwright.async_api import async_playwright
    d3 = os.environ.get('D3_PATH') or next((p for p in [os.path.join(ROOT, 'node_modules/d3/dist/d3.min.js')] if os.path.exists(p)), None)
    failures = []
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        exe = os.environ.get('CHROME_PATH')
        browser = await p.chromium.launch(**({'executable_path': exe} if exe else {}), args=['--no-sandbox'])
        for width in (1100, 400):
            ctx = await browser.new_context(viewport={'width': width, 'height': 900})
            if d3:
                await ctx.route('https://cdn.jsdelivr.net/**', lambda r: r.fulfill(path=d3, content_type='application/javascript'))
            for name in PAGES:
                page = await ctx.new_page()
                errs = []
                page.on('pageerror', lambda e, errs=errs: errs.append(str(e)))
                page.on('console', lambda m, errs=errs: errs.append(m.text) if m.type == 'error' else None)
                await page.goto('http://127.0.0.1:%d/%s.html' % (port, name))
                await page.wait_for_timeout(2000)
                info = await page.evaluate("""() => ({
                    loading: [...document.querySelectorAll('.dash-skeleton')].map(e => e.id || e.dataset.draw || e.tagName),
                    blank: [...document.querySelectorAll('[data-draw=cell],[data-draw=qcell],[data-draw=stat]')].filter(e => e.textContent === '—').map(e => (e.dataset.source || '') + '.' + (e.dataset.field || '') + ' ' + (e.dataset.where || e.dataset.row || '')),
                    emptyCharts: [...document.querySelectorAll('[data-draw]')].filter(e => e.classList.contains('tw-chart') || e.classList.contains('uj-chart')).filter(e => !e.querySelector('svg')).map(e => e.id || e.dataset.draw)
                })""")
                problems = errs + ['still loading: %s' % ', '.join(info['loading'])] * bool(info['loading']) \
                    + ['blank number: %s' % b for b in info['blank']] + ['empty chart: %s' % c for c in info['emptyCharts']]
                status = 'ok  ' if not problems else 'FAIL'
                print(status, '%4d' % width, name, '; '.join(problems)[:300])
                if problems:
                    failures.append((width, name, problems))
                await page.screenshot(path=os.path.join(OUT, '%s-%d.png' % (name, width)), full_page=True)
                await page.close()
            await ctx.close()
        await browser.close()
    return failures


def main():
    try:
        import playwright  # noqa: F401
    except ImportError:
        print('Playwright is not installed; skipping the render check.')
        return 0
    srv = serve()
    try:
        failures = asyncio.run(run(srv.server_address[1]))
    finally:
        srv.shutdown()
    print('\n%d problem page views' % len(failures) if failures else '\nAll pages drew cleanly.')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
