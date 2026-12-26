"""Check the Pages staging directory in a real browser before uploading it."""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import threading

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DASHBOARD = ROOT / 'site' / 'Dashboard'


class Requests(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith('/live.json?'):
            self.server.feeds.append(self.path)
        return super().do_GET()


def totals(data, day):
    return [format(int(data['days'][day][key]), ',') for key in ('jobs', 'courses')]


def check_report(browser, server):
    page = browser.new_page(viewport={'width': 1600, 'height': 900}, timezone_id='America/Los_Angeles')
    page.set_default_timeout(12000)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    url = f'http://127.0.0.1:{server.server_port}/Skills-Gap-Interactive.html'
    data = json.loads((DASHBOARD / 'live.json').read_bytes())
    latest = data['latest']
    page.goto(url)
    page.wait_for_selector('.world')
    assert page.locator('.num').all_text_contents()[:2] == totals(data, latest)
    days = sorted(data['days'])
    assert days[int(page.locator('#scrub').input_value())] == latest
    assert page.locator('footer button, select[data-filter=date]').count() == 0
    assert page.locator('header a[aria-current=page]').count() == 1
    assert page.locator('header a svg').count() == 9
    page.locator('.series circle').last.hover()
    tip = page.locator('#reportTip')
    assert tip.is_visible() and totals(data, latest)[1] in tip.inner_text()
    page.keyboard.press('Escape')
    assert not tip.is_visible()
    for unit in ('month', 'year', 'day'):
        page.locator('[data-action=calendar]').click()
        page.locator(f'[data-grain={unit}]').click()
        page.locator('.calendarGrid button[aria-pressed=true]').click()
        assert page.locator('select[data-filter=period]').input_value() == unit
        assert page.locator('.num').all_text_contents()[:2] == totals(data, latest)
    page.select_option('select[data-filter=period]', 'month')
    assert page.locator('select[data-filter=period]').input_value() == 'month'
    page.select_option('select[data-filter=period]', 'day')
    print('Overview', latest, 'jobs and courses', totals(data, latest))
    for i in range(1, 10):
        page.locator(f'header a[href="#p{i}"]').click()
        page.locator(f'header a.on[href="#p{i}"]').wait_for()
        if i == 9:
            page.locator('object').wait_for()
            page.wait_for_function('document.querySelector("object").contentDocument?.querySelector("svg")')
        else:
            assert page.locator('.k').count() == 4 and page.locator('.box').count() == 6
            assert not any(word in page.locator('body').inner_text() for word in ('undefined', 'NaN', 'Infinity'))
    page.goto(url)
    page.wait_for_selector('.world')
    if len(days) > 1:
        page.locator('#scrub').press('ArrowLeft')
        assert page.locator('.num').all_text_contents()[:2] == totals(data, days[-2])
        page.locator('[data-action=calendar]').click()
        page.locator('#dateEntry').fill('/'.join(reversed(days[0].split('-'))))
        page.locator('#dateEntry').press('Enter')
        assert page.locator('.num').all_text_contents()[:2] == totals(data, days[0])
        page.locator('[data-action=calendar]').click()
        page.locator('#dateEntry').fill(days[-2])
        page.locator('#dateEntry').press('Enter')
        assert page.locator('.num').all_text_contents()[:2] == totals(data, days[-2])
    # A refresh after the user selected a historical date must start at the latest run.
    page.reload()
    page.wait_for_selector('.world')
    assert page.locator('.num').all_text_contents()[:2] == totals(data, latest)
    assert len(set(server.feeds)) >= 2, 'Reload did not request a fresh feed URL'
    page.route('**/live.json?*', lambda route: route.abort())
    page.reload()
    page.locator('.notice button').wait_for()
    assert page.locator('.k').count() == 0
    page.unroute('**/live.json?*')
    page.locator('.notice button').click()
    page.wait_for_selector('.world')
    assert page.locator('.num').all_text_contents()[:2] == totals(data, latest)
    assert not errors, errors
    print('Eight pages, model, date slider, typing, periods, hover, reload and failure recovery passed')


def main():
    chrome = os.environ.get('CHROME_BIN') or shutil.which('google-chrome')
    handler = functools.partial(Requests, directory=str(DASHBOARD))
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server, sync_playwright() as pw:
        server.feeds = []
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=chrome)
        try:
            check_report(browser, server)
        finally:
            browser.close()
            server.shutdown()


if __name__ == '__main__':
    main()
