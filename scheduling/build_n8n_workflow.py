#!/usr/bin/env python3
"""Writes scheduling/n8n_trigger_workflow.json: one manual n8n workflow that dispatches the daily run, follows it
to the end, reads the stages and the exported numbers, and reports green or red.
Every node makes a real request or does real work. Usage: python scheduling/build_n8n_workflow.py [--out FILE] [--test-run-id ID --cred ID]"""
import json, sys, argparse
ap = argparse.ArgumentParser()
ap.add_argument('--out', default='scheduling/n8n_trigger_workflow.json')
ap.add_argument('--test-run-id', default=None, help='testing only: skip the dispatch and follow this finished run')
ap.add_argument('--cred', default=None, help='testing only: credential id to attach to the GitHub nodes')
ap.add_argument('--credname', default='GitHub token')
ap.add_argument('--ntfycred', default=None, help='testing only: credential id of the ntfy topic credential')
a = ap.parse_args()
REPO = 'AdhamrEDA11/skills-gap-courses-vs-jobs'
API = f'https://api.github.com/repos/{REPO}'
SITE = 'https://adhamreda11.github.io/skills-gap-courses-vs-jobs/'
nodes, conns = [], {}

def add(name, typ, ver, params, x, y, cred=False, note=None, ntfycred=False):
    n = {'parameters': params, 'name': name, 'type': typ, 'typeVersion': ver, 'position': [x, y]}
    if ntfycred and a.ntfycred:
        n['credentials'] = {'httpCustomAuth': {'id': a.ntfycred, 'name': 'ntfy topic'}}
    if cred and a.cred:
        n['credentials'] = {'httpBearerAuth': {'id': a.cred, 'name': a.credname}}
    if note: n['notes'] = note; n['notesInFlow'] = True
    nodes.append(n)

def link(src, dst, out=0):
    conns.setdefault(src, {'main': []})
    m = conns[src]['main']
    while len(m) <= out: m.append([])
    m[out].append({'node': dst, 'type': 'main', 'index': 0})

HDR = {'sendHeaders': True, 'headerParameters': {'parameters': [
    {'name': 'Accept', 'value': 'application/vnd.github+json'}, {'name': 'X-GitHub-Api-Version', 'value': '2022-11-28'}]}}
AUTH = {'authentication': 'genericCredentialType', 'genericAuthType': 'httpBearerAuth'}

def gh_get(name, url, x, y, query=None, raw=False, note=None):
    p = {'method': 'GET', 'url': url, **AUTH, **HDR}
    if raw:
        p['headerParameters'] = {'parameters': [{'name': 'Accept', 'value': 'application/vnd.github.raw+json'}]}
        p['options'] = {'response': {'response': {'responseFormat': 'text', 'outputPropertyName': 'csv'}}}
    if query:
        p['sendQuery'] = True
        p['queryParameters'] = {'parameters': [{'name': k, 'value': v} for k, v in query.items()]}
    add(name, 'n8n-nodes-base.httpRequest', 4.2, p, x, y, cred=True, note=note)

def code(name, js, x, y, note=None):
    add(name, 'n8n-nodes-base.code', 2, {'jsCode': js}, x, y, note=note)

def iff(name, left, right, x, y):
    add(name, 'n8n-nodes-base.if', 2.2, {'conditions': {'options': {'caseSensitive': True, 'leftValue': '', 'typeValidation': 'strict', 'version': 2},
        'conditions': [{'id': name.lower().replace(' ', '-'), 'leftValue': left, 'rightValue': right,
                        'operator': {'type': 'string', 'operation': 'equals'}}], 'combinator': 'and'}, 'options': {}}, x, y)

def wait(name, secs, x, y):
    add(name, 'n8n-nodes-base.wait', 1.1, {'amount': secs, 'unit': 'seconds'}, x, y)

def ntfy(name, x, y, title, tags, prio):
    # The topic is not in this file: the credential "ntfy topic" (type Custom Auth) adds {"topic": "..."} to the JSON body.
    body = '={\n "title": "%s",\n "message": {{ JSON.stringify($json.message) }},\n "tags": ["%s"],\n "priority": %s,\n "click": "%s"\n}' % (title, tags, prio, SITE)
    add(name, 'n8n-nodes-base.httpRequest', 4.2, {'method': 'POST', 'url': 'https://ntfy.sh', 'authentication': 'genericCredentialType', 'genericAuthType': 'httpCustomAuth',
        'sendBody': True, 'specifyBody': 'json', 'jsonBody': body}, x, y, ntfycred=True)

X = 240; DX = 230
add('Run by hand', 'n8n-nodes-base.manualTrigger', 1, {}, X, 300)
code('Note the start time', "return [{json:{started_at:new Date(Date.now()-60000).toISOString().replace(/\\.\\d+Z$/,'Z'), dispatched_at:new Date().toISOString()}}];", X+DX, 300,
     note='Remembers when the press happened, to find the run it starts.')
if a.test_run_id:
    code('Dispatch daily.yml', f"return [{{json:{{test_mode:true}}}}];", X+2*DX, 300, note='TEST COPY: dispatch skipped')
else:
    add('Dispatch daily.yml', 'n8n-nodes-base.httpRequest', 4.2, {'method': 'POST', 'url': f'{API}/actions/workflows/daily.yml/dispatches', **AUTH, **HDR,
        'sendBody': True, 'specifyBody': 'json', 'jsonBody': '{"ref":"main"}'}, X+2*DX, 300, cred=True,
        note='POST workflow_dispatch. GitHub answers 204 and no run id.')
wait('Wait for the run to appear', 20, X+3*DX, 300)
if a.test_run_id:
    code('Find the run', f"return [{{json:{{workflow_runs:[{{id:{a.test_run_id},html_url:'https://github.com/{REPO}/actions/runs/{a.test_run_id}',run_number:0,created_at:'test'}}]}}}}];", X+4*DX, 300, note='TEST COPY')
else:
    gh_get('Find the run', f'{API}/actions/workflows/daily.yml/runs', X+4*DX, 300,
           query={'event': 'workflow_dispatch', 'branch': 'main', 'per_page': '10', 'created': "=>={{ $('Note the start time').first().json.started_at }}"},
           note='Lists runs created since the press.')
code('Pick the run id', """const runs = $input.first().json.workflow_runs || [];
if (!runs.length) throw new Error('GitHub shows no run started by this press. Check the token has Actions read and write on the repo.');
runs.sort((a,b)=>b.id-a.id);
const r = runs[0];
return [{json:{run_id:r.id, run_url:r.html_url, run_number:r.run_number, created_at:r.created_at}}];""", X+5*DX, 300, note='Takes the newest run.')
wait('Wait 60 s', 60, X+6*DX, 460)
gh_get('Get run status', f"{API}/actions/runs/{{{{ $('Pick the run id').first().json.run_id }}}}", X+7*DX, 460, note='Polls the run.')
nodes[-1]['parameters']['url'] = f"={API}/actions/runs/{{{{ $('Pick the run id').first().json.run_id }}}}"
code('Read status', """const r = $input.first().json;
const polls = $runIndex + 1;
const finished = r.status === 'completed';
const timedOut = !finished && polls >= 50;
return [{json:{status:r.status, conclusion:r.conclusion, polls, done: (finished||timedOut) ? 'yes' : 'no', timedOut}}];""", X+8*DX, 460, note='Stops polling when the run is completed, or after 50 polls.')
iff('Run finished?', '={{ $json.done }}', 'yes', X+9*DX, 460)
gh_get('Get the stages', f"={API}/actions/runs/{{{{ $('Pick the run id').first().json.run_id }}}}/jobs", X+10*DX, 300, note='Reads every step of the run.')
nodes[-1]['parameters']['url'] = f"={API}/actions/runs/{{{{ $('Pick the run id').first().json.run_id }}}}/jobs"
code('Read the stages', """const jobs = $input.first().json.jobs || [];
const run = $('Pick the run id').first().json;
const st = $('Read status').first().json;
const steps = [];
for (const j of jobs) for (const s of j.steps||[]) if (!/^(Set up job|Post |Complete job|Run actions\\/)/.test(s.name)) steps.push({job:j.name, step:s.name, conclusion:s.conclusion});
const failed = steps.find(s => s.conclusion === 'failure');
const tests = steps.find(s => s.step === 'Tests');
const alreadyDone = st.conclusion === 'success' && tests && tests.conclusion === 'skipped';
const passed = steps.filter(s => s.conclusion === 'success').length;
const skipped = steps.filter(s => s.conclusion === 'skipped').length;
return [{json:{ok: st.conclusion === 'success' ? 'yes' : 'no', conclusion: st.timedOut ? 'timed_out' : st.conclusion,
  failed_stage: failed ? failed.step : (st.timedOut ? 'still running after 50 minutes' : (st.conclusion==='cancelled' ? 'run was cancelled' : '')),
  already_done_today: alreadyDone, passed, skipped, run_number: run.run_number, run_url: run.run_url, stages: steps}}];""", X+11*DX, 300,
     note='Which stages passed, failed or were skipped. Detects the same-day guard.')
iff('Run succeeded?', '={{ $json.ok }}', 'yes', X+12*DX, 300)
CSV = f"{API}/contents/data/exports"
gh_get('Read exported totals', f"{CSV}/mart_skill_gap.csv", X+13*DX, 160, raw=True, note='First data row of mart_skill_gap.csv holds denominator_jobs and denominator_courses.')
gh_get('Read model checks', f"{CSV}/model_verification.csv", X+14*DX, 160, raw=True, note='model_verification.csv, one row per check.')
gh_get('Read source status', f"{CSV}/pipeline_run.csv", X+15*DX, 160, raw=True, note='pipeline_run.csv, one row per source.')
code('Build the green message', """const stg = $('Read the stages').first().json;
const first = $('Read exported totals').first().json.csv.trim().split('\\n')[1].split(',');
const jobs = Number(first[5]), courses = Number(first[8]);
const checks = $('Read model checks').first().json.csv.trim().split('\\n').slice(1);
const passed = checks.filter(l => /,pass,/.test(l)).length;
const src = $('Read source status').first().json.csv.trim().split('\\n').slice(1);
const status = l => l.split(',').slice(5).join(',').replace(/"/g,'').split(',').map(x => x.trim());
const bad = src.filter(l => status(l).some(x => x !== 'ok')).map(l => l.split(',')[1]);
const fmt = n => n.toLocaleString('en-US');
let m = 'GREEN. ' + fmt(jobs) + ' current postings after dedup, ' + fmt(courses) + ' courses. Model checks ' + passed + '/' + checks.length + '. ';
m += bad.length ? ('Sources not ok today: ' + bad.join(', ') + '. ') : 'All sources ok. ';
m += stg.already_done_today ? 'Today was already refreshed, so this run stopped at the same-day guard and the numbers are from the earlier run.' : 'New data collected and published (' + stg.passed + ' steps passed).';
m += ' Run ' + stg.run_number + ': ' + stg.run_url;
return [{json:{message:m, jobs, courses, checks_passed:passed, checks_total:checks.length, sources_not_ok:bad}}];""", X+16*DX, 160,
     note='Totals come from the exports of the run itself.')
ntfy('Send green message', X+17*DX, 160, 'Skills gap: run green', 'white_check_mark', '3')
code('Build the red message', """const s = $('Read the stages').first().json;
const lines = s.stages.map(x => x.conclusion + '  ' + x.step).join('\\n');
const m = 'RED. Run ' + s.run_number + ' ended ' + s.conclusion + '. Failed stage: ' + (s.failed_stage || 'unknown') + '.\\n' + lines + '\\n' + s.run_url;
return [{json:{message:m, failed_stage:s.failed_stage}}];""", X+13*DX, 460, note='Names the failed stage and lists every step.')
ntfy('Send red message', X+14*DX, 460, 'Skills gap: run FAILED', 'rotating_light', '5')
add('Stop: run failed', 'n8n-nodes-base.stopAndError', 1, {'errorMessage': '={{ "Run failed at stage: " + $("Build the red message").first().json.failed_stage }}'}, X+15*DX, 460)

for s, d, o in [('Run by hand','Note the start time',0),('Note the start time','Dispatch daily.yml',0),('Dispatch daily.yml','Wait for the run to appear',0),
    ('Wait for the run to appear','Find the run',0),('Find the run','Pick the run id',0),('Pick the run id','Wait 60 s',0),
    ('Wait 60 s','Get run status',0),('Get run status','Read status',0),('Read status','Run finished?',0),
    ('Run finished?','Get the stages',0),('Run finished?','Wait 60 s',1),
    ('Get the stages','Read the stages',0),('Read the stages','Run succeeded?',0),
    ('Run succeeded?','Read exported totals',0),('Run succeeded?','Build the red message',1),
    ('Read exported totals','Read model checks',0),('Read model checks','Read source status',0),('Read source status','Build the green message',0),
    ('Build the green message','Send green message',0),('Build the red message','Send red message',0),('Send red message','Stop: run failed',0)]:
    link(s, d, o)

LAYOUT = {'Run by hand':(0,0),'Note the start time':(1,0),'Dispatch daily.yml':(2,0),'Wait for the run to appear':(3,0),'Find the run':(4,0),'Pick the run id':(5,0),
 'Wait 60 s':(0,1),'Get run status':(1,1),'Read status':(2,1),'Run finished?':(3,1),'Get the stages':(4,1),'Read the stages':(5,1),'Run succeeded?':(6,1),
 'Read exported totals':(3,2),'Read model checks':(4,2),'Read source status':(5,2),'Build the green message':(6,2),'Send green message':(7,2),
 'Build the red message':(3,3),'Send red message':(4,3),'Stop: run failed':(5,3)}
for n in nodes:
    c, r = LAYOUT[n['name']]
    n['position'] = [240 + c*260, 200 + r*230]
wf = {'name': 'Skills gap pipeline: run, follow, report', 'nodes': nodes, 'connections': conns, 'settings': {'executionOrder': 'v1'}, 'pinData': {}}
json.dump(wf, open(a.out, 'w'), ensure_ascii=False, indent=1)
print('nodes', len(nodes), '->', a.out)
