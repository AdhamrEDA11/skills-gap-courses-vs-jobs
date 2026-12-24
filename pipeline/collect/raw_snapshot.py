import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Archive the run's raw landing store, immutably, so a later process can recompute the run from it.

Why this exists. data/raw.db is the landing layer: every verbatim API response plus the pull log. It is git-ignored and
rebuilt by every run, so a clone has none, and the only copies of a day outside the runner were the model layer
(data/exports, data/history) and the encrypted parsed job day. Neither can catch an ingestion error, because both are
downstream of it: recomputing from them checks the warehouse against itself. On 10 December 2026 that left every run to
date unrecoverable at the landing layer, so "recompute from raw" was not a check anyone could run.

What it writes. One file per run date, content-addressed by the sha256 of its plaintext, named so the hash is visible:

  data/raw_snapshots/<run_date>.db.gz.enc   the whole landing store, gzipped then encrypted (job-level rows, so it may
                                            not be published in the clear)
  data/raw_snapshots/<run_date>.json        run date, plaintext and cipher sha256, byte sizes, per-source row counts,
                                            and the pull log's statuses for that day

The store is copied with SQLite's own backup API, not by reading the file, so a snapshot cannot catch a half-written
page. The snapshot is never overwritten: a second run on the same date writes a distinct file rather than replacing the
first, and `--verify` proves a restore byte for byte.

  python pipeline/collect/raw_snapshot.py                    snapshot today's store
  python pipeline/collect/raw_snapshot.py --run 2026-12-10   name it for the run's date
  python pipeline/collect/raw_snapshot.py --verify FILE.enc  decrypt, check the hash, print the counts

The key is JOB_RAW_KEY, the same repository secret the job day uses. Without it nothing is written and the step says so:
the day is still published, and the run's notification names the archive as off rather than leaving it silently off.
"""
import argparse
import gzip
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / 'data' / 'raw.db'
OUT = ROOT / 'data' / 'raw_snapshots'


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def counts(db):
    """What the store holds, read-only: rows per source and the pull log's statuses, for this run date and in total."""
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    try:
        have = {r[0] for r in con.execute("select name from sqlite_master where type='table'")}
        out = {'raw_rows': 0, 'pull_log_rows': 0, 'sources': {}, 'statuses': {}, 'run_date_rows': {}}
        if 'raw' in have:
            out['raw_rows'] = con.execute('select count(*) from raw').fetchone()[0]
            for src, n in con.execute('select source, count(*) from raw group by source order by source'):
                out['sources'][src] = n
            for day, n in con.execute('select run_date, count(*) from raw group by run_date order by run_date'):
                out['run_date_rows'][day] = n
        if 'pull_log' in have:
            out['pull_log_rows'] = con.execute('select count(*) from pull_log').fetchone()[0]
            for st, n in con.execute('select coalesce(status, "unknown"), count(*) from pull_log group by 1 order by 1'):
                out['statuses'][st] = n
        return out
    finally:
        con.close()


def copy_store(src, dest):
    """SQLite's backup API: a consistent copy even while the collector's connection is open."""
    source = sqlite3.connect(f'file:{src}?mode=ro', uri=True)
    target = sqlite3.connect(str(dest))
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()


def openssl(args, key):
    env = dict(os.environ, JOB_RAW_KEY=key)
    return subprocess.run(['openssl', *args], env=env, capture_output=True, text=True)


def snapshot(run, key, db=DB, out=OUT):
    """(encrypted path, entry) for this run, or (None, reason)."""
    db, out = Path(db), Path(out)
    if not db.exists():
        return None, f'no landing store at {db}, so there is nothing to archive'
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        plain = Path(tmp) / f'{run}.db'
        copy_store(db, plain)
        info = counts(plain)
        plain_sha, plain_bytes = sha256(plain), plain.stat().st_size
        gz = Path(tmp) / f'{run}.db.gz'
        with open(plain, 'rb') as fin, gzip.open(gz, 'wb', compresslevel=6) as fout:
            shutil.copyfileobj(fin, fout)
        gz_bytes = gz.stat().st_size
        dest = out / f'{run}.db.gz.enc'
        n = 2
        while dest.exists():        # never overwrite: a second run on the same date keeps both
            dest = out / f'{run}-{n}.db.gz.enc'
            n += 1
        r = openssl(['enc', '-aes-256-cbc', '-pbkdf2', '-salt', '-pass', 'env:JOB_RAW_KEY',
                     '-in', str(gz), '-out', str(dest)], key)
        if r.returncode != 0:
            return None, f'openssl failed: {(r.stderr or r.stdout).strip()[:200]}'
    entry = {'run_date': run, 'file': dest.name, 'cipher': 'aes-256-cbc-pbkdf2',
             'plain_sha256': plain_sha, 'plain_bytes': plain_bytes, 'gzip_bytes': gz_bytes,
             'cipher_bytes': dest.stat().st_size, 'written_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
             **info}
    (out / (dest.name.replace('.db.gz.enc', '.json'))).write_text(
        json.dumps(entry, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    return dest, entry


def verify(src, key, out=OUT):
    """Decrypt a snapshot, prove it is the file that was archived, and print what it holds."""
    src = Path(src)
    meta = src.parent / (src.name.replace('.db.gz.enc', '.json'))
    entry = json.loads(meta.read_text(encoding='utf-8')) if meta.exists() else {}
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    db = out / (src.name.replace('.db.gz.enc', '.db'))
    gz = out / (src.name.replace('.db.gz.enc', '.db.gz'))
    r = openssl(['enc', '-d', '-aes-256-cbc', '-pbkdf2', '-pass', 'env:JOB_RAW_KEY', '-in', str(src), '-out', str(gz)], key)
    if r.returncode != 0:
        raise SystemExit(f'openssl could not decrypt {src}: {(r.stderr or r.stdout).strip()[:200]}')
    with gzip.open(gz, 'rb') as fin, open(db, 'wb') as fout:
        shutil.copyfileobj(fin, fout)
    got = sha256(db)
    want = entry.get('plain_sha256')
    if want and got != want:
        raise SystemExit(f'{db} restored to sha256 {got}, the manifest says {want}: not the store that was archived')
    print(f'{src.name}: plaintext sha256 {got} matches the manifest; {counts(db)}')
    return db


def _output(name, value):
    p = os.environ.get('GITHUB_OUTPUT')
    if p:
        with open(p, 'a', encoding='utf-8') as f:
            f.write(f'{name}={value}\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', default=None)
    ap.add_argument('--db', default=str(DB))
    ap.add_argument('--out', default=str(OUT))
    ap.add_argument('--verify', metavar='FILE')
    a = ap.parse_args()
    key = (os.environ.get('JOB_RAW_KEY') or '').strip()
    if not key:
        print('JOB_RAW_KEY is not set, so the raw snapshot is NOT being archived: this run cannot be recomputed from raw.',
              flush=True)
        print('::warning::JOB_RAW_KEY is not set: the raw snapshot is not archived this run')
        _output('ready', 'false')
        return 0
    if a.verify:
        verify(a.verify, key, a.out)
        return 0
    run = a.run or os.environ.get('RUN_DATE') or datetime.now(timezone.utc).date().isoformat()
    dest, info = snapshot(run, key, a.db, a.out)
    if dest is None:
        print(info, flush=True)
        print(f'::warning::{info}')
        _output('ready', 'false')
        return 0
    print(f'archived {dest} for {run}: {info["raw_rows"]} raw rows from {len(info["sources"])} sources, '
          f'{info["pull_log_rows"]} pull_log rows; plaintext sha256 {info["plain_sha256"]}')
    _output('ready', 'true')
    _output('file', str(dest))
    _output('sha256', info['plain_sha256'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
