"""Thin entry point for the daily automation: executes the numbered notebooks in order and saves them with their outputs.
The logic lives in notebooks/; this file only runs them. Usage: python pipeline/run.py [first [last]]  (notebook numbers)."""
import sys,time,os,csv,datetime
from pathlib import Path
import nbformat
sys.path.insert(0,str(Path(__file__).resolve().parent))
from history import run_date
from nbclient import NotebookClient
ROOT=Path(__file__).resolve().parents[1]
NB=ROOT/'notebooks'
HISTORY=ROOT/'data'/'history'/'skill_daily.csv'
def already_refreshed(today=None,history=HISTORY):
    """True when the history file already has rows for today's date (the run date the notebooks write)."""
    today=today or run_date()
    if not Path(history).exists():return False
    with open(history,newline='') as f:
        return any(r.get('run_date')==today for r in csv.DictReader(f))
def set_output(key,value):
    out=os.environ.get('GITHUB_OUTPUT')
    if out:
        with open(out,'a') as f:f.write(f'{key}={value}\n')
def main(first=1,last=99):
    os.environ['RUN_DATE']=run_date()   # one run date for every notebook, fixed here before any of them starts
    if first==1 and not os.environ.get('FORCE_REFRESH') and already_refreshed():
        print(f'Skipped: {run_date()} is already refreshed (data/history/skill_daily.csv has rows for today). Set FORCE_REFRESH=1 to run anyway.',flush=True)
        set_output('skipped','true');return
    set_output('skipped','false')
    for p in sorted(NB.glob('[0-9][0-9]_*.ipynb')):
        n=int(p.name[:2])
        if not first<=n<=last:continue
        t=time.time();nb=nbformat.read(p,as_version=4)
        NotebookClient(nb,timeout=7200,kernel_name='python3',resources={'metadata':{'path':str(NB)}}).execute()
        nbformat.write(nb,p);print(f'{p.name} ok in {time.time()-t:.0f}s',flush=True)
if __name__=='__main__':
    a=[int(x) for x in sys.argv[1:]];main(*a)
