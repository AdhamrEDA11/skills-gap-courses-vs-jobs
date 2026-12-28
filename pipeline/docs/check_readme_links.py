"""Every link in README.md and docs/README.md resolves.

The first thing anyone sees on this repository was a 404: README line 1 wrapped the cover image in a release asset,
case-study.pdf, that the docs-pdf release has never carried, and line 51 of the same file listed case-study.pdf as a
repo file. Two halves of one page disagreeing, on a portfolio page whose whole job is to have no dead ends.

Two kinds of link, checked two ways:

  * a relative path is a file in this checkout, checked offline and always. A missing one is a hard failure.
  * a release asset is checked against the release's own asset list, which needs a token. When there is no token or the
    API cannot be reached, that half says so and is skipped: an unreachable network is not a broken link, and a check
    that reds on a hiccup gets switched off.

  python pipeline/docs/check_readme_links.py
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILES = ('README.md', 'docs/README.md')
REPO = os.environ.get('GITHUB_REPOSITORY', 'AdhamrEDA11/skills-gap-courses-vs-jobs')
# one level of nesting, because a cover image wrapped in a link is [![alt](img)](target) and a flat pattern reads only
# the image: that is how the 404 on line 1 of the README survived a check written to find it.
LINK = re.compile(r'!?\[(?:[^\[\]]|\[[^\[\]]*\])*\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
RELEASE = re.compile(r'https://github\.com/[^/]+/[^/]+/releases/download/([^/]+)/(.+)$')


def links(root=ROOT):
    """(file, line, target) for every link and image in the two READMEs."""
    out = []
    for name in FILES:
        path = Path(root) / name
        if not path.exists():
            continue
        text = path.read_text(encoding='utf-8')
        for m in LINK.finditer(text):
            out.append((name, text[:m.start()].count('\n') + 1, m.group(1)))
    return out


def missing_files(found, root=ROOT):
    """Relative targets that are not in this checkout."""
    bad = []
    for name, line, target in found:
        if target.startswith(('http://', 'https://', '#', 'mailto:')):
            continue
        path = (Path(root) / name).parent / target.split('#')[0]
        if not path.exists():
            bad.append(f'{name}:{line} links to {target}, which is not in the repository')
    return bad


def release_assets(token, found):
    """Resolve referenced tags directly, regardless of how many newer releases exist."""
    if not token:
        return None
    tags = {match.group(1) for _, _, url in found if (match := RELEASE.match(url))}
    result = {}
    for tag in sorted(tags):
        key = urllib.parse.quote(urllib.parse.unquote(tag), safe='')
        request = urllib.request.Request(f'https://api.github.com/repos/{REPO}/releases/tags/{key}',
                                         headers={'Authorization': f'token {token}', 'Accept': 'application/vnd.github+json'})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                release = json.load(response)
            result[tag] = {asset['name'] for asset in release['assets']}
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                continue  # missing_assets reports every link to the missing tag
            return None
        except (urllib.error.URLError, OSError, ValueError):
            return None
    return result


def missing_assets(found, assets):
    """Release links whose asset the release does not carry. None means the release list could not be read."""
    if assets is None:
        return []
    bad = []
    for name, line, target in found:
        m = RELEASE.match(target)
        if not m:
            continue
        tag, asset = m.group(1), m.group(2)
        if tag not in assets:
            bad.append(f'{name}:{line} links to release {tag}, which does not exist')
        elif asset not in assets[tag]:
            bad.append(f'{name}:{line} links to {asset} in release {tag}, which does not carry it '
                       f'({len(assets[tag])} asset(s) there)')
    return bad


def main():
    found = links()
    bad = missing_files(found)
    assets = release_assets(os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN'), found)
    if assets is None:
        print('the release asset list could not be read (no token or no network), so only the repo links are checked')
    else:
        print(f"Checked {sum(map(len, assets.values()))} release assets across {len(assets)} referenced tags")
        bad += missing_assets(found, assets)
    for problem in bad:
        print('::error::' + problem)
    if not bad:
        print(f'{len(found)} link(s) in {", ".join(FILES)} resolve')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
