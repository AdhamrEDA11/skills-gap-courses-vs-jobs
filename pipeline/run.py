"""Thin entry point for the daily automation: executes the numbered notebooks in order and saves them with their outputs.
The logic lives in notebooks/; this file only runs them. Usage: python pipeline/run.py [first [last]]  (notebook numbers)."""
import sys,time
from pathlib import Path
import nbformat
from nbclient import NotebookClient
ROOT=Path(__file__).resolve().parents[1]
NB=ROOT/'notebooks'
def main(first=1,last=99):
    for p in sorted(NB.glob('[0-9][0-9]_*.ipynb')):
        n=int(p.name[:2])
        if not first<=n<=last:continue
        t=time.time();nb=nbformat.read(p,as_version=4)
        NotebookClient(nb,timeout=7200,kernel_name='python3',resources={'metadata':{'path':str(NB)}}).execute()
        nbformat.write(nb,p);print(f'{p.name} ok in {time.time()-t:.0f}s',flush=True)
if __name__=='__main__':
    a=[int(x) for x in sys.argv[1:]];main(*a)
