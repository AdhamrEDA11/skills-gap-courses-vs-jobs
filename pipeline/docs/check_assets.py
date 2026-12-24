"""Every committed picture a script draws must be what that script draws today.

Six builders used to run only when a person ran them, so their output could sit on an old model, an old run or an old
count with nothing failing: the model diagram claimed a 25-table list, the page 1 picture was captioned with a run date
two days old, and the mock-up said 24 tables. check_diagram.py closed that for one file. This closes it for the rest.

How it works, per asset: run the builder with ASSET_OUT pointing at a temporary directory, then compare what it wrote
there with what is committed.

  * text (SVG, HTML, drawio XML, markdown) is compared byte for byte, so any drift fails
  * a PNG cannot be: headless Chrome's bytes depend on the browser build, so the same HTML gives a different file on
    another machine. Each builder therefore stamps its PNG with the sha256 of the HTML or SVG it was shot from (a tEXt
    chunk, html-sha256 or svg-sha256, written by check_diagram.stamp), and this compares that stamp with the hash of the
    source drawn now. A PNG from an older picture fails; a current one passes on any machine. Dimensions are compared too.

  python pipeline/docs/check_assets.py     exit 0 when every asset is current, 1 with what is not

A failure means the committed picture was drawn from something that has since changed. Rebuild it with the builder the
message names. Nothing here writes to the committed paths.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
pass  # the bootstrap above puts every pipeline folder on the path
import check_diagram as CD

# name, builder, the directory its output is committed in, and the files it must produce
ASSETS = [
    ('model-full', 'pipeline/model/render_model_full.py', 'docs/assets/powerbi/new',
     ['model-full.html', 'model-full.png']),
    ('model-page1', 'pipeline/model/render_model1.py', 'docs/assets/powerbi/new',
     ['model-page1.html', 'model-page1.png']),
    ('model-mock', 'pipeline/model/render_model_mock.py', 'docs/assets/powerbi/new',
     ['model-mock.html', 'model-mock.png']),
    ('page1-numbers', 'pipeline/docs/build_page1_numbers.py', 'docs', ['Page1-Numbers.md']),
    ('pipeline-canvas', 'pipeline/model/build_pipeline_canvas.py', 'docs/assets', ['pipeline-canvas.svg']),
    ('drawio-diagrams', 'pipeline/model/build_drawio.py', 'docs/analysis-design/diagrams', []),
]
# the drawio set is discovered from the builder's own output rather than listed here, so a diagram added to
# pipeline/model/build_drawio.py is checked the first run after it is committed, with no second place to update

# Directories that hold nothing but these builders' output: a committed file there that the builders no longer write is
# a failure too, so a builder that silently produces less (no headless browser, a renamed diagram) cannot pass.
EXCLUSIVE_DIRS = {'docs/assets/powerbi/new', 'docs/analysis-design/diagrams'}


def _source_of(png_name, fresh):
    """The text file the PNG was shot from: the HTML next to it, or else the SVG of the same name."""
    stem = png_name[:-4]
    for ext in ('.html', '.svg'):
        if (fresh / (stem + ext)).exists():
            return stem + ext
    return None


def check(registry=None, root=None, exclusive_dirs=None):
    """[] when every committed asset is what its builder writes now, else one line per problem."""
    root = Path(root or ROOT)
    exclusive = set(EXCLUSIVE_DIRS if exclusive_dirs is None else exclusive_dirs)
    bad, done, by_dir = [], [], {}
    for name, script, out_dir, must in (registry or ASSETS):
        out = root / out_dir
        with tempfile.TemporaryDirectory() as tmp:
            fresh = Path(tmp)
            env = dict(os.environ, ASSET_OUT=tmp)
            r = subprocess.run([sys.executable, str(root / script)], cwd=str(root), env=env,
                               capture_output=True, text=True)
            if r.returncode != 0:
                tail = (r.stderr or r.stdout or '').strip().splitlines()
                bad.append(f'{name}: {script} failed, so the committed copy cannot be shown to be current'
                           + (f' ({tail[-1]})' if tail else ''))
                continue
            written = sorted(p.name for p in fresh.iterdir() if p.is_file())
            if not written:
                bad.append(f'{name}: {script} wrote nothing into the output directory')
                continue
            for want in must:
                if want not in written:
                    bad.append(f'{name}: {script} did not write {want}')
            problems = []
            for fn in written:
                committed, now = out / fn, fresh / fn
                if not committed.exists():
                    problems.append(f'{fn} is missing (run python {script})')
                    continue
                if fn.endswith('.png'):
                    src = _source_of(fn, fresh)
                    if src is None:
                        problems.append(f'{fn} has no HTML or SVG next to it, so its stamp cannot be read')
                        continue
                    key = b'html-sha256' if src.endswith('.html') else CD.STAMP_KEY
                    want_hash = hashlib.sha256(now.with_name(src).read_bytes()).hexdigest()
                    got = CD.read_stamp(committed, key=key)
                    if got is None:
                        problems.append(f'{fn} carries no {key.decode()} stamp, so it cannot be shown to match '
                                        f'(re-render it: python {script})')
                    elif got != want_hash:
                        problems.append(f'{fn} was rendered from a different {src.rsplit(".", 1)[1]} than the one '
                                        f'drawn now (re-render it: python {script})')
                    a, b = CD.png_size(committed), CD.png_size(now)
                    if a and b and a != b:
                        problems.append(f'{fn} is {a[0]}x{a[1]} but the current picture renders at {b[0]}x{b[1]}')
                elif committed.read_bytes() != now.read_bytes():
                    problems.append(f'{fn} is not what the builder writes now (run python {script})')
            bad.extend(f'{name}: {p}' for p in problems)
            by_dir.setdefault(out_dir, set()).update(written)
            if not problems:
                done.append((name, len(written)))
    for d in sorted(exclusive & set(by_dir)):
        for f in sorted((root / d).iterdir()):
            if f.is_file() and f.name not in by_dir[d]:
                bad.append(f'{d}: {f.name} is committed but no builder writes it any more (delete it or restore the builder)')
    check.done = done
    return bad


def main(argv=None):
    bad = check()
    for name, n in getattr(check, 'done', []):
        print(f'ok {name}: {n} file(s) match')
    if bad:
        print('these committed pictures are not current:')
        for b in bad:
            print('  ' + b)
        return 1
    print(f'{len(getattr(check, "done", []))} picture set(s) match what their builders draw now')
    return 0


if __name__ == '__main__':
    sys.exit(main())
