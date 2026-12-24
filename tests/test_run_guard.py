"""The same-day guard must skip only when the published site already shows today. Run: python tests/test_run_guard.py"""
import sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
from run import already_refreshed,needs_rerun,site_date,ci_preflight

HIST='run_date,skill,jobs\n2026-12-02,SQL,5\n2026-12-05,SQL,7\n'
TODAY="<div>Data collected 2026-12-05. Every row keeps its source.</div>"
OLD="<div>Data collected 2026-12-04. Every row keeps its source.</div>"


def files(site):
    """A temp history file and site page, so the guard can be tested without the real repository state."""
    d=Path(tempfile.mkdtemp());h=d/'skill_daily.csv';h.write_text(HIST)
    s=d/'index.html'
    if site is not None:s.write_text(site)
    return h,s


def test_site_date_reads_the_page():
    _h,s=files(TODAY);assert site_date(s)=='2026-12-05'
    _h,s=files(None);assert site_date(s) is None                  # no page at all
    s.write_text('<p>no date on this page</p>');assert site_date(s) is None


def test_skip_only_when_the_site_shows_today():
    h,s=files(TODAY)
    assert needs_rerun('2026-12-05',h,s)==(True,'2026-12-05 is already refreshed and the site shows 2026-12-05')


def test_a_site_behind_today_continues_instead_of_skipping():
    """The case this guard exists for: notebook 05 wrote today's history, notebook 06 never published."""
    h,s=files(OLD)
    skip,why=needs_rerun('2026-12-05',h,s)
    assert skip is False and '2026-12-04' in why and 'republish' in why,why


def test_an_unreadable_site_date_continues():
    h,s=files('<p>nothing to read</p>')
    skip,why=needs_rerun('2026-12-05',h,s)
    assert skip is False and 'cannot be read' in why,why
    h,s=files(None)
    assert needs_rerun('2026-12-05',h,s)[0] is False               # missing page: publish it


def test_a_new_day_runs():
    h,s=files(TODAY)
    skip,why=needs_rerun('2026-12-06',h,s)
    assert skip is False and 'no rows' in why,why
    assert already_refreshed('2026-12-05',h) is True and already_refreshed('2026-12-06',h) is False


def test_ci_skip_requires_history_manifest_and_deployed_day():
    h,s=files(TODAY)
    m=h.parent/'manifest.json'
    m.write_text('{"run_date":"2026-12-05"}')
    status,msg=ci_preflight('2026-12-05',h,m,lambda:'2026-12-05',forced=False)
    assert status==3 and msg.startswith('NO REFRESH: 2026-12-05') and 'No new data was published' in msg
    for live in (None,'2026-12-04'):
        assert ci_preflight('2026-12-05',h,m,lambda:live,forced=False)[0]==0
    m.write_text('{"run_date":"2026-12-04"}')
    assert ci_preflight('2026-12-05',h,m,lambda:'2026-12-05',forced=False)[0]==0
    assert ci_preflight('2026-12-05',h,m,lambda:None,forced=True)[0]==0


if __name__=='__main__':
    for k,v in list(globals().items()):
        if k.startswith('test_'):v();print('ok',k)
