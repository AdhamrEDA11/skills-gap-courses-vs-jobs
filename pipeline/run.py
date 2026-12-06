"""Thin entry point for the daily automation: executes the numbered notebooks in order and saves them with their outputs.
The logic lives in notebooks/; this file only runs them. Usage: python pipeline/run.py [first [last]]  (notebook numbers)."""
import sys,time,os,csv,re,datetime
from pathlib import Path
import nbformat
sys.path.insert(0,str(Path(__file__).resolve().parent))
from history import run_date
from nbclient import NotebookClient
ROOT=Path(__file__).resolve().parents[1]
NB=ROOT/'notebooks'
HISTORY=ROOT/'data'/'history'/'skill_daily.csv'
SITE=ROOT/'site'/'index.html'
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
def set_output(key,value):
    out=os.environ.get('GITHUB_OUTPUT')
    if out:
        with open(out,'a') as f:f.write(f'{key}={value}\n')
def main(first=1,last=99):
    os.environ['RUN_DATE']=run_date()   # one run date for every notebook, fixed here before any of them starts
    set_output('run_date',os.environ['RUN_DATE'])   # the later steps (job store) load that same day, not the clock's
    if first==1 and not os.environ.get('FORCE_REFRESH'):
        skip,why=needs_rerun()
        if skip:
            print(f'Skipped: {why}. Set FORCE_REFRESH=1 to run anyway.',flush=True)
            set_output('skipped','true');return
        print(f'Continuing: {why}.',flush=True)
    set_output('skipped','false')
    for p in sorted(NB.glob('[0-9][0-9]_*.ipynb')):
        n=int(p.name[:2])
        if not first<=n<=last:continue
        t=time.time();nb=nbformat.read(p,as_version=4)
        NotebookClient(nb,timeout=7200,kernel_name='python3',resources={'metadata':{'path':str(NB)}}).execute()
        nbformat.write(nb,p);print(f'{p.name} ok in {time.time()-t:.0f}s',flush=True)
if __name__=='__main__':
    a=[int(x) for x in sys.argv[1:]];main(*a)
