import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
#!/usr/bin/env python3
"""Keep a replayable copy of the raw job day outside the runner, without publishing job-level rows.

data/job_store/raw/<run_date>.parquet is the replay input the store's change log is rebuilt from: every run replays the
stored raw days in date order, so losing those files loses the only way to rebuild the store. They hold job-level rows,
so they can neither be committed to a public repository nor uploaded in the clear.

  python pipeline/collect/job_raw_backup.py --encrypt                      the run date's raw day -> data/job_raw_backup/
  python pipeline/collect/job_raw_backup.py --restore FILE --out DIR        an artifact file -> a raw day again

The key is JOB_RAW_KEY, a repository secret. openssl does the cipher work (AES-256-CBC, PBKDF2, a salt per file) because
the Python standard library has none. Without a key nothing is written and the step exits 0 with ready=false: the day is
still published, and the run's notification says the raw backup is off rather than leaving it silently off.

Restoring by hand, with the same key:
  openssl enc -d -aes-256-cbc -pbkdf2 -pass env:JOB_RAW_KEY -in 2026-12-08.parquet.enc -out 2026-12-08.parquet
  python pipeline/collect/job_store_load.py        # rebuilds the change log from every raw day now in data/job_store/raw

Every encrypted file is written beside a manifest entry holding the plaintext sha256 and byte size, so a restore can prove
it got the file back byte for byte instead of hoping.
"""
import argparse, hashlib, json, os, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'data' / 'job_store' / 'raw'
OUT = ROOT / 'data' / 'job_raw_backup'
MANIFEST = 'manifest.json'


def run_date(env=None):
    return (env if env is not None else os.environ).get('RUN_DATE') or \
        datetime.now(timezone.utc).date().isoformat()


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def openssl(args, key):
    """Run openssl with the key in the environment, never on the command line where the process list would show it."""
    env = dict(os.environ, JOB_RAW_KEY=key)
    return subprocess.run(['openssl', *args], env=env, capture_output=True, text=True)


def encrypt(run, key, raw=RAW, out=OUT):
    """(encrypted path, manifest entry) for one run date, or (None, reason) when there is nothing to encrypt."""
    src = Path(raw) / f'{run}.parquet'
    if not src.exists():
        return None, f'no raw day at {src}, so there is nothing to keep'
    Path(out).mkdir(parents=True, exist_ok=True)
    dest = Path(out) / f'{run}.parquet.enc'
    r = openssl(['enc', '-aes-256-cbc', '-pbkdf2', '-salt', '-pass', 'env:JOB_RAW_KEY',
                 '-in', str(src), '-out', str(dest)], key)
    if r.returncode != 0:
        return None, f'openssl failed: {(r.stderr or r.stdout).strip()[:200]}'
    entry = {'run_date': run, 'file': dest.name, 'bytes': dest.stat().st_size, 'plain_sha256': sha256(src),
             'plain_bytes': src.stat().st_size, 'cipher': 'aes-256-cbc-pbkdf2'}
    mpath = Path(out) / MANIFEST
    manifest = json.loads(mpath.read_text(encoding='utf-8')) if mpath.exists() else {}
    manifest[run] = entry
    mpath.write_text(json.dumps(manifest, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    return dest, entry


def decrypt(src, key, out=RAW, manifest_path=None):
    """Restore one encrypted file, proving the plaintext hash and size when the manifest entry is there."""
    src = Path(src)
    run = src.name.split('.parquet')[0]
    Path(out).mkdir(parents=True, exist_ok=True)
    dest = Path(out) / f'{run}.parquet'
    r = openssl(['enc', '-d', '-aes-256-cbc', '-pbkdf2', '-pass', 'env:JOB_RAW_KEY',
                 '-in', str(src), '-out', str(dest)], key)
    if r.returncode != 0:
        raise SystemExit(f'openssl could not decrypt {src}: {(r.stderr or r.stdout).strip()[:200]}')
    mpath = Path(manifest_path) if manifest_path else src.parent / MANIFEST
    if mpath.exists():
        entry = json.loads(mpath.read_text(encoding='utf-8')).get(run)
        if entry:
            got, want = sha256(dest), entry.get('plain_sha256')
            if want and got != want:
                raise SystemExit(f'{dest} restored to sha256 {got}, manifest says {want}: not the file that was stored')
    return dest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--encrypt', action='store_true')
    ap.add_argument('--restore', metavar='FILE')
    ap.add_argument('--out', default=str(RAW))
    ap.add_argument('--run', default=None)
    a = ap.parse_args()
    key = (os.environ.get('JOB_RAW_KEY') or '').strip()
    if not key:
        print('JOB_RAW_KEY is not set, so the raw job day is NOT being kept: losing the store would lose the replay input.',
              flush=True)
        print('::warning::JOB_RAW_KEY is not set: the raw job day is not backed up this run')
        _output('ready', 'false')
        return 0
    if a.restore:
        dest = decrypt(a.restore, key, a.out)
        print(f'restored {dest}')
        return 0
    run = a.run or run_date()
    dest, info = encrypt(run, key)
    if dest is None:
        print(info, flush=True)
        print(f'::warning::{info}')
        _output('ready', 'false')
        return 0
    print(f'kept {dest} ({info["bytes"]} bytes) for {run}; plaintext sha256 {info["plain_sha256"]}')
    _output('ready', 'true')
    _output('file', str(dest))
    return 0


def _output(name, value):
    p = os.environ.get('GITHUB_OUTPUT')
    if p:
        with open(p, 'a', encoding='utf-8') as f:
            f.write(f'{name}={value}\n')


if __name__ == '__main__':
    sys.exit(main())
