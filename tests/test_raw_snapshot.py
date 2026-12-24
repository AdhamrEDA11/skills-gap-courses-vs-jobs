"""A run's raw snapshot must be restorable, provably, or it is not an archive (pipeline/collect/raw_snapshot.py).

The check the snapshot exists for is a recompute from raw, and that check is worthless if the archived file cannot be
proved to be the store that was archived. This builds a small landing store, snapshots it, restores it, and proves the
plaintext sha256 matches, that a tampered file is refused, that a second snapshot of the same date never overwrites the
first, and that no key means no archive rather than a silent one.
"""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY = 'test-key-for-the-raw-snapshot'


def store(path):
    con = sqlite3.connect(path)
    con.executescript((ROOT / 'sql' / 'schema' / '00_raw.sql').read_text(encoding='utf-8'))
    con.execute("insert into raw values ('himalayas','p1','2026-12-11','2026-12-11T01:00:00Z','https://x/1','{\"a\":1}')")
    con.execute("insert into raw values ('greenhouse','p1','2026-12-11','2026-12-11T01:01:00Z','https://x/2','{\"b\":2}')")
    con.execute("insert into pull_log(source,run_date,started,finished,requests,records,status,note) "
                "values ('himalayas','2026-12-11','t','t',1,1,'ok','')")
    con.commit()
    con.close()


def run(args, key=KEY):
    env = dict(os.environ)
    env.pop('JOB_RAW_KEY', None)
    if key:
        env['JOB_RAW_KEY'] = key
    return subprocess.run([sys.executable, str(ROOT / 'pipeline' / 'collect/raw_snapshot.py'), *args],
                          capture_output=True, text=True, env=env)


tmp = Path(tempfile.mkdtemp())
db, out = tmp / 'raw.db', tmp / 'out'
store(db)

r = run(['--run', '2026-12-11', '--db', str(db), '--out', str(out)])
assert r.returncode == 0, r.stderr
enc = out / '2026-12-11.db.gz.enc'
assert enc.exists(), r.stdout + r.stderr
entry = json.loads((out / '2026-12-11.json').read_text())
assert entry['raw_rows'] == 2 and entry['pull_log_rows'] == 1, entry
assert entry['sources'] == {'greenhouse': 1, 'himalayas': 1}, entry
assert entry['statuses'] == {'ok': 1}, entry
assert len(entry['plain_sha256']) == 64, entry

# a restore proves it got the archived store, byte for byte
r = run(['--verify', str(enc), '--out', str(tmp / 'restored')])
assert r.returncode == 0, r.stderr
assert entry['plain_sha256'] in r.stdout, r.stdout

# a tampered file is refused, not silently accepted
bad = tmp / 'tampered.db.gz.enc'
bad.write_bytes(enc.read_bytes()[:-8] + b'00000000')
r = run(['--verify', str(bad), '--out', str(tmp / 'bad')])
assert r.returncode != 0, 'a file that does not decrypt must fail'

# a second snapshot on the same date keeps both
r = run(['--run', '2026-12-11', '--db', str(db), '--out', str(out)])
assert r.returncode == 0, r.stderr
assert (out / '2026-12-11-2.db.gz.enc').exists(), sorted(p.name for p in out.iterdir())

# no key is no archive, and the run is told so rather than left believing it kept one
r = run(['--run', '2026-12-11', '--db', str(db), '--out', str(tmp / 'nokey')], key=None)
assert r.returncode == 0, r.stderr
assert 'NOT being archived' in r.stdout, r.stdout
assert not (tmp / 'nokey').exists() or not list((tmp / 'nokey').iterdir())

print('ok: a snapshot restores to the archived sha256, a tampered file is refused, a second run on the same date keeps '
      'both, and no key means no archive')
