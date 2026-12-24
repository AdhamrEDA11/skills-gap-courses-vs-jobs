"""Thin entry point for the daily automation: executes the numbered notebooks in order and saves them with their outputs.
The logic lives in notebooks/; this file only runs them. Usage: python pipeline/ops/run.py [first [last]]  (notebook numbers)."""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import sys,time,os,csv,re,json,urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from history import run_date
ROOT=Path(__file__).resolve().parents[2]
NB=ROOT/'notebooks'
HISTORY=ROOT/'data'/'history'/'skill_daily.csv'
SITE=ROOT/'site'/'index.html'
PUBLISHED=ROOT/'data'/'published'/'manifest.json'
PAGES_URL='https://adhamreda11.github.io/skills-gap-courses-vs-jobs/'
SITE_DATE=re.compile(r'Data collected (\d{4}-\d{2}-\d{2})')
def already_refreshed(today=None,history=HISTORY):
    """True when the history file already has rows for today's date (the run date the notebooks write)."""
    today=today or run_date()
    if not Path(history).exists():return False
    with open(history,newline='') as f:
        return any(r.get('run_date')==today for r in csv.DictReader(f))
def site_date(site=SITE):
    """The collection date the published site shows, or None when the page or its date cannot be read."""
    try:text=Path(site).read_text(encoding='utf-8')
    except OSError:return None
    m=SITE_DATE.search(text)
    return m.group(1) if m else None
def needs_rerun(today=None,history=HISTORY,site=SITE):
    """(skip, why). Skip only when today's rows are in the history AND the published site already shows today.
    History is written by notebook 05 and the site by 06, so a run that dies between them leaves rows for today with a
    site that is still behind. Skipping there would freeze the site for the rest of the day, so that case continues."""
    today=today or run_date()
    if not already_refreshed(today,history):return False,f'no rows for {today} yet'
    d=site_date(site)
    if d is None:return False,f'rows for {today} exist but the site date cannot be read: running to republish'
    if d<today:return False,f'rows for {today} exist but the site shows {d}: running to republish'
    return True,f'{today} is already refreshed and the site shows {d}'
def deployed_date(url=PAGES_URL):
    request=urllib.request.Request(f'{url}?refresh-check={time.time_ns()}', headers={'Cache-Control': 'no-cache'})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            match=SITE_DATE.search(response.read(2_000_000).decode('utf-8'))
    except (OSError, ValueError):
        return None
    return match.group(1) if match else None


def ci_preflight(today=None, history=HISTORY, published=PUBLISHED, live=deployed_date, forced=None):
    today=today or run_date()
    forced=bool(os.environ.get('FORCE_REFRESH')) if forced is None else forced
    if forced:
        return 0, f'REFRESH {today}: manual force requested; same-day check bypassed.'
    has_history=already_refreshed(today, history)
    try:
        manifest=json.loads(Path(published).read_text(encoding='utf-8'))
        manifest_day=manifest.get('run_date') if isinstance(manifest, dict) else None
    except (OSError, ValueError):
        manifest_day=None
    live_day=live()
    checked=(f'history {"has" if has_history else "has no"} rows for {today}; '
             f'published manifest date {manifest_day or "unverified"}; deployed Pages date {live_day or "unverified"}.')
    skip=has_history and manifest_day==today and live_day==today
    return (3, f'NO REFRESH: {today}; {checked} No new data was published.') if skip else (0, f'REFRESH {today}: {checked}')


def set_output(key,value):
    out=os.environ.get('GITHUB_OUTPUT')
    if out:
        with open(out,'a') as f:f.write(f'{key}={value}\n')
def main(first=1,last=99):
    os.environ['RUN_DATE']=run_date()   # one run date for every notebook, fixed here before any of them starts
    set_output('run_date',os.environ['RUN_DATE'])   # the later steps (job store) load that same day, not the clock's
    if first==1 and not (os.environ.get('FORCE_REFRESH') or os.environ.get('REFRESH_PREFLIGHT_PASSED')):
        skip,why=needs_rerun()
        if skip:
            print(f'Skipped: {why}. Set FORCE_REFRESH=1 to run anyway.',flush=True)
            set_output('skipped','true');return
        print(f'Continuing: {why}.',flush=True)
    set_output('skipped','false')
    import nbformat
    from nbclient import NotebookClient
    for p in sorted(NB.glob('[0-9][0-9]_*.ipynb')):
        n=int(p.name[:2])
        if not first<=n<=last:continue
        t=time.time();nb=nbformat.read(p,as_version=4)
        NotebookClient(nb,timeout=7200,kernel_name='python3',resources={'metadata':{'path':str(NB)}}).execute()
        nbformat.write(nb,p);print(f'{p.name} ok in {time.time()-t:.0f}s',flush=True)
if __name__=='__main__':
    if sys.argv[1:]==['--ci-preflight']:
        status,summary=ci_preflight()
        print(summary)
        # 3 means there is nothing to do, which is not a fault. The step exits 0 and publishes the outcome, so the job
        # that would have refreshed is skipped instead of failed: on 10 December 2026 run 48651351518 read as a broken
        # run when all it had done was correctly nothing. The reason travels in `why` so the run can say why.
        set_output('skipped','true' if status==3 else 'false')
        set_output('why',' '.join(summary.split()))
        if os.environ.get('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as handle:
                handle.write(summary+'\n')
        sys.exit(0)
    a=[int(x) for x in sys.argv[1:]];main(*a)
