"""tests for pipeline/collect/job_raw_backup.py: the raw job day is encrypted, restored byte for byte, and never silently skipped.

Run: python tests/test_job_raw_backup.py
"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(ROOT / 'pipeline' / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import job_raw_backup as J

KEY = 'test-key-not-a-real-one'


def _env(key=KEY):
    old = os.environ.get('JOB_RAW_KEY')
    if key is None:
        os.environ.pop('JOB_RAW_KEY', None)
    else:
        os.environ['JOB_RAW_KEY'] = key
    return old


def _restore_env(old):
    if old is None:
        os.environ.pop('JOB_RAW_KEY', None)
    else:
        os.environ['JOB_RAW_KEY'] = old


def test_the_raw_day_survives_encryption_and_restore_byte_for_byte():
    old = _env()
    try:
        raw, out = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        payload = bytes(range(256)) * 40 + b'job-level rows, not for publication'
        (raw / '2026-12-08.parquet').write_bytes(payload)
        dest, entry = J.encrypt('2026-12-08', KEY, raw=raw, out=out)
        assert dest and dest.exists(), (dest, entry)
        assert dest.read_bytes() != payload, 'the artifact is the plaintext: job-level rows would be published'
        assert entry['plain_sha256'] == J.sha256(raw / '2026-12-08.parquet'), entry
        back = Path(tempfile.mkdtemp())
        got = J.decrypt(dest, KEY, out=back, manifest_path=out / J.MANIFEST)
        assert got.read_bytes() == payload, 'the restored day is not the day that was stored'
        manifest = json.loads((out / J.MANIFEST).read_text())
        assert manifest['2026-12-08']['file'] == dest.name, manifest
    finally:
        _restore_env(old)


def test_a_wrong_key_restores_nothing():
    old = _env()
    try:
        raw, out = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        (raw / '2026-12-08.parquet').write_bytes(b'x' * 1000)
        dest, _entry = J.encrypt('2026-12-08', KEY, raw=raw, out=out)
        back = Path(tempfile.mkdtemp())
        try:
            J.decrypt(dest, 'the-wrong-key', out=back, manifest_path=out / J.MANIFEST)
        except SystemExit:
            pass
        else:
            raise AssertionError('a wrong key produced a file instead of failing')
    finally:
        _restore_env(old)


def test_no_key_says_so_and_writes_nothing():
    old = _env(None)
    try:
        gho = Path(tempfile.mkdtemp()) / 'out'
        os.environ['GITHUB_OUTPUT'] = str(gho)
        rc = J.main()
        assert rc == 0, rc
        assert 'ready=false' in gho.read_text(), gho.read_text()
    finally:
        os.environ.pop('GITHUB_OUTPUT', None)
        _restore_env(old)


def test_a_missing_raw_day_is_reported_not_crashed():
    old = _env()
    try:
        raw, out = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        dest, reason = J.encrypt('2026-12-09', KEY, raw=raw, out=out)
        assert dest is None and 'nothing to keep' in reason, reason
        assert not (out / '2026-12-09.parquet.enc').exists()
    finally:
        _restore_env(old)


if __name__ == '__main__':
    test_the_raw_day_survives_encryption_and_restore_byte_for_byte()
    test_a_wrong_key_restores_nothing()
    test_no_key_says_so_and_writes_nothing()
    test_a_missing_raw_day_is_reported_not_crashed()
    print('4 tests passed')
