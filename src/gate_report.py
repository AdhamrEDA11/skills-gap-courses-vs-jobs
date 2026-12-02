import sqlite3,os
R=(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))+'');w=sqlite3.connect(R+'/data/warehouse.db')
o=['# Quality gate results (v2)\n','| Gate | Scope | Result | Detail |','|---|---|---|---|']
for g,s,p,d in w.execute("select gate,scope,passed,detail from gate_results order by gate,scope"):o.append(f"| {g} | {s} | {'pass' if p else 'FAIL'} | {d or ''} |")
o+=['','## Rows per source','| Source | Requests | Raw records | Clean rows | Status |','|---|---|---|---|---|']
for r in w.execute("select * from pipeline_run"):o.append(f"| {r[1]} | {r[2]} | {r[3]} | {r[4]} | {r[5]} |")
open(R+'/02-build-phases/quality_gate_results_v2.md','w').write('\n'.join(o)+'\n')
