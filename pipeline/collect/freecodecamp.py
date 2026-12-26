"""Collect a single revision of the official freeCodeCamp course catalogue."""
import base64
import hashlib
import json
import re
from datetime import datetime, timezone

API = 'https://api.github.com/repos/freeCodeCamp/freeCodeCamp'
RAW = 'https://raw.githubusercontent.com/freeCodeCamp/freeCodeCamp'
STRUCTURE = 'curriculum/structure'
DIRECTORY = STRUCTURE + '/superblocks'
INDEX = STRUCTURE + '/curriculum.json'


class CatalogMismatch(ValueError):
    """The course manifest and the downloaded files do not form a complete set."""


def _check(condition):
    if not condition:
        raise CatalogMismatch('freeCodeCamp snapshot did not pass validation')


def _check_course(course):
    _check(isinstance(course, dict))
    if 'blocks' in course:
        _check(isinstance(course['blocks'], list))
    if 'chapters' in course:
        _check(isinstance(course['chapters'], list))
        for chapter in course['chapters']:
            _check(isinstance(chapter, dict) and isinstance(chapter.get('modules'), list))
            for module in chapter['modules']:
                _check(isinstance(module, dict) and isinstance(module.get('blocks'), list))
    _check('blocks' in course or 'chapters' in course)


def collect(get, db, day, authenticated):
    """Use authenticated GitHub contents in Actions and pinned raw files for local runs."""
    revision = get(API + '/git/ref/heads/main')['object']['sha']
    _check(re.fullmatch('[0-9a-f]{40}', revision))
    query = '?ref=' + revision
    files = get(API + '/contents/' + DIRECTORY + query)
    _check(isinstance(files, list) and 0 < len(files) < 1000)
    entries = {}
    for item in files:
        name = item['name']
        if not name.endswith('.json'):
            continue
        _check(item['type'] == 'file' and name not in entries and re.fullmatch(r'[\w-]+\.json', name))
        entries[name] = item['sha']

    rows = []

    def read(path, key, expected=None):
        if authenticated:
            url = API + '/contents/' + path + query
            obj = get(url)
            _check(obj['encoding'] == 'base64' and obj['path'] == path)
            body = base64.b64decode(''.join(obj['content'].split()), validate=True)
            _check(len(body) == obj['size'] and (expected is None or obj['sha'] == expected))
            expected = obj['sha']
        else:
            url = f'{RAW}/{revision}/{path}'
            body = get(url, raw=True)
        if expected is not None:
            header = f'blob {len(body)}\0'.encode()
            _check(hashlib.sha1(header + body, usedforsecurity=False).hexdigest() == expected)
        doc = json.loads(body)
        timestamp = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
        rows.append(('freecodecamp', key, day, timestamp, url, body.decode('utf-8')))
        return doc

    declared = read(INDEX, 'curriculum')['superblocks']
    _check(isinstance(declared, list) and declared and len(set(declared)) == len(declared))
    _check({name + '.json' for name in declared} == set(entries))
    # Retain the historical pull_log unit. Staging counts courses, including chapter-based ones.
    blocks = 0
    for name, sha in sorted(entries.items()):
        course = read(DIRECTORY + '/' + name, 'sb_' + name, sha)
        _check_course(course)
        blocks += len(course.get('blocks', []))

    # Never leave a partial course set for staging or for the independent archive rebuild.
    # A savepoint also preserves the caller's pull_log entry on a storage error.
    db.execute('SAVEPOINT fcc_snapshot')
    try:
        db.execute("DELETE FROM raw WHERE source='freecodecamp' AND run_date=?", (day,))
        db.executemany('INSERT INTO raw VALUES (?,?,?,?,?,?)', rows)
    except Exception:
        db.execute('ROLLBACK TO fcc_snapshot')
        raise
    finally:
        db.execute('RELEASE fcc_snapshot')
    return len(rows) + 2, blocks, f'{len(entries)} superblocks verified at {revision}'
