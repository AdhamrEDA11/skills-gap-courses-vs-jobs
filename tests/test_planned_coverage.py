"""Run the planned coverage checks against real collector code and isolated fixtures."""
import csv
import io
from contextlib import redirect_stdout
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from test_skill_aliases import matcher

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline' / 'ops'))


def cell(book, token):
    cells = json.loads((ROOT / 'notebooks' / book).read_text(encoding='utf-8'))['cells']
    return next(''.join(c['source']) for c in cells if c['cell_type'] == 'code' and token in ''.join(c['source']))


class Planning(unittest.TestCase):
    def test_reviewed_terms_and_queue(self):
        reviews = list(csv.DictReader((ROOT / 'reference/mined_skill_review.csv').read_text().splitlines()))
        by_term = {r['term']: r for r in reviews}
        for term in ('catered meals', 'any', 'excel', 'payments', 'financial services',
                     'persistent compute', 'consulting', 'distributed data systems'):
            self.assertIn(term, by_term)
            self.assertTrue(by_term[term]['note'])
            expected = 'alias added' if term == 'distributed data systems' else 'rejected'
            self.assertEqual(by_term[term]['decision'], expected)
        skills, first = matcher()
        design = next(s for s in skills if s[1] == 'System Design')
        for text in ('Distributed data systems', 'distributed data system', 'distributed systems'):
            self.assertTrue(first(design, text, text.lower()))
        self.assertFalse(first(design, 'data systems', 'data systems'))
        # Reviewed or already covered terms must never crowd out the next candidates.
        import pandas as pd
        code = cell('03_skills.ipynb', 'mined_skill_review.csv')
        counts = {f'known{i}': 100 for i in range(805)}
        counts.update({'payments': 58, 'zz': 15, 'bb': 15, 'rare': 11, 'alpha': 20})
        ns = dict(ROOT=ROOT, cnt=counts, covered=lambda t: t.startswith('known'), pd=pd)
        exec(code[code.index('rev=pd.read_csv'):], ns)
        self.assertEqual(ns['cand']['term'].tolist(), ['alpha', 'bb', 'zz'])

    def test_consecutive_family_shares(self):
        from family_coverage import compare, report
        def row(day, name, n):
            return dict(run_date=day, role_family=name, jobs_unfiltered_feed=str(n),
                        jobs_all_sources='999', share_of_unfiltered_feed='0.5')
        a, b, c = '2026-12-20', '2026-12-22', '2026-12-26'
        rows = [row(c, 'A', 3), row(b, 'A', 1), row(a, 'A', 100),
                row(c, 'Other / unclassified', 7), row(b, 'Other / unclassified', 3)]
        dates = [c, a, b, c, '2026-12-27']
        old, new, shares = compare(rows, dates, c)
        self.assertEqual((old, new), (b, c))
        self.assertEqual(shares['A'], (25, 30))
        self.assertIn('+5.00 pp', report(rows, dates, c))
        self.assertIn('-5.00 pp', report(rows, dates, c))
        self.assertIn('unavailable', report(rows, [c], c))
        self.assertIn('unavailable', report(rows, [a, '2026-12-23', c], c))
        self.assertIn('unavailable', report(rows + [rows[0]], dates, c))
        self.assertIn('unavailable', report([row(c, 'A', 0), rows[1]], dates, c))
        self.assertIn('unavailable', report(rows + [row(c, 'New', 1)], dates, c))

    def test_repeated_source_failure(self):
        import notify
        import last_attempt
        with tempfile.TemporaryDirectory() as tmp, patch.object(notify, 'ROOT', Path(tmp)), \
                patch.object(last_attempt, 'RECORD', Path(tmp) / 'record.json'), \
                patch.dict(os.environ, {'GITHUB_RUN_ATTEMPT': '1'}, clear=True):
            def record(run, pulls, skip=False):
                os.environ.update(GITHUB_RUN_ID=str(run), PULL_OUTCOMES=json.dumps(pulls))
                notify.record_attempt('failure', skip)
                return last_attempt.read()['source_failures']
            folder = Path(tmp) / 'reference'
            folder.mkdir()
            (folder / 'employers.csv').write_bytes((ROOT / 'reference/employers.csv').read_bytes())
            fail = {'freecodecamp': ['error', 0]}
            self.assertFalse(record(1, fail)['repeated'])
            self.assertFalse(record(1, fail)['repeated'])
            record(2, {}, True)
            record(3, {})
            both = dict(fail, lever=['error', 0], unknown=['error', 0])
            state = record(4, both)
            self.assertEqual(state['repeated'], ['freecodecamp'])
            self.assertNotIn('unknown', str(state))
            self.assertEqual(record(4, both), state)
            message = notify.build({'status': 'failure', 'skipped': False, 'repeated_sources': state['repeated']})
            self.assertIn('consecutive', message['message'].lower())
            self.assertIn('freecodecamp', message['message'])
            os.environ.update(REFRESH_RESULT='failure', NTFY_TOPIC='local-test')
            with patch.object(notify, 'post', return_value=('fixture', 1)) as send, \
                    patch.object(notify, 'landed'), patch.object(notify, 'repo_size_mb', return_value=0), \
                    patch.object(notify, 'page_day', return_value=''), redirect_stdout(io.StringIO()) as log:
                self.assertEqual(notify.main(['--send-only']), 0)
                send.assert_called_once()
                self.assertIn('Consecutive pull failures: freecodecamp', send.call_args.args[0]['message'])
                self.assertIn('::warning::Consecutive pull failures: freecodecamp', log.getvalue())
            record(5, {'freecodecamp': ['ok', 12], 'lever': ['ok', 4]})
            self.assertFalse(record(6, both)['repeated'])
            os.environ['GITHUB_RUN_ATTEMPT'] = '2'
            self.assertEqual(record(6, fail)['repeated'], ['freecodecamp'])

    def test_board_failure_under_healthy_provider(self):
        import notify
        def observe(state, attempt, board_status):
            pulls = {'lever': ['ok', 1], 'lever/pyka': board_status}
            with patch.dict(os.environ, GITHUB_RUN_ID=attempt, PULL_OUTCOMES=json.dumps(pulls)):
                return notify.source_failures({'source_failures': state}, False)
        first = observe({}, '1', ['error', 0])
        second = observe(first, '2', ['error', 0])
        self.assertEqual(second['repeated'], ['lever/pyka'])
        answered = observe(second, '3', ['ok', 0])
        self.assertFalse(observe(answered, '4', ['error', 0])['repeated'])

    def test_onsite_employer_feeds(self):
        code = cell('01_collect.ipynb', 'def board(')
        called, saved = [], []
        def get(url):
            called.append(url)
            return [{'workplaceType': 'on-site', 'id': str(len(called))}]
        ns = dict(ROOT=ROOT, csv=csv, urllib=urllib, get=get,
                  save=lambda source, key, url, rows: saved.append((source, key)))
        exec(code, ns)
        targets = {'pyka', 'felix-construction', 'clevelandconstruction'}
        keys = [r['board_token'] for r in ns['EMP'] if r['ats'] == 'lever']
        self.assertFalse(targets.difference(keys))
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(ns['lev']()[:2], (len(keys), len(keys)))
        self.assertEqual(called, [f'https://api.lever.co/v0/postings/{k}?mode=json' for k in keys])
        self.assertEqual(saved, [('lever', k) for k in keys])
        self.assertEqual(ns['lev'].outcomes, {f'lever/{k}': ('ok', 1) for k in keys})
        for status in (403, 429):
            def refuse(url):
                raise urllib.error.HTTPError(url, status, 'stop', {}, None)
            ns['get'] = refuse
            self.assertIn(f'stopped on HTTP {status}', ns['lev']()[2])
            self.assertEqual(ns['lev'].outcomes, {f'lever/{keys[0]}': ('error', 0)})


if __name__ == '__main__':
    unittest.main(verbosity=2)
