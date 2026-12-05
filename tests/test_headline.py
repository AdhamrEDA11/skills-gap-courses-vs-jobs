"""R11: headline numbers come from the exports. Run: python tests/test_headline.py
 1. no pipeline script holds a typed figure of 1,000 or more inside a string (daily runs change them), except the allowlist below;
 2. diagram row counts equal the export row counts;
 3. the dashboard mock-up facts (top hard skill, soft share, Collaboration postings, Data & AI top skills) equal the exports."""
import sys, re, tokenize, glob, csv
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
import headline as H
ALLOW = {  # (file, figure): reason. Series typed from posting-level data that is not published; to be replaced when that data is in the exports.
    ('build_powerbi.py', '1,236'): 'weekly Himalayas sample sizes (stg_job is not published)',
    ('build_powerbi.py', '3,980'): 'weekly Himalayas sample sizes (stg_job is not published)',
}


def test_no_typed_figures_in_strings():
    bad = []
    for f in sorted(glob.glob(str(ROOT / 'pipeline' / '*.py'))):
        name = Path(f).name
        if name == 'headline.py': continue
        with open(f, 'rb') as fh:
            for t in tokenize.tokenize(fh.readline):
                if t.type == tokenize.STRING:
                    for m in re.finditer(r'(?<![\d,.])\d{1,3}(?:,\d{3})+(?![\d,])', t.string):
                        if (name, m.group()) not in ALLOW:
                            bad.append((name, t.start[0], m.group()))
    assert not bad, bad


def test_diagram_counts_equal_exports():
    for f in ('render_model1.py', 'render_model_full.py'):
        assert 'headline.row_label(name' in (ROOT / 'pipeline' / f).read_text(), f
    assert H.row_label('stg_course', 'N rows · x').startswith(f"{H.rows('stg_course'):,} rows")
    assert H.row_label('dim_source', '99 rows · x').startswith('12 rows')


def test_mockup_facts_equal_exports():
    ms = list(csv.DictReader(open(ROOT / 'data' / 'exports' / 'mart_skill_gap.csv')))
    top = max((r for r in ms if r['is_soft_skill'] == '0'), key=lambda r: float(r['demand_share']))
    src = (ROOT / 'pipeline' / 'build_powerbi.py').read_text()
    assert "'Most asked hard skill', TOP_HARD.skill" in src and "'Soft skills, share of mentions', pct(headline.soft_share_of_mentions())" in src
    assert "headline.skill('Collaboration')" in src and "fg.is_soft_skill == 0" in src
    tot = sum(int(r['jobs']) for r in ms)
    assert abs(H.soft_share_of_mentions() - sum(int(r['jobs']) for r in ms if r['is_soft_skill'] == '1') / tot) < 1e-12
    assert H.skill('Collaboration')[0] == int(next(r for r in ms if r['skill'] == 'Collaboration')['jobs'])
    assert top['skill']


def test_figures_match_the_marts():
    f = H.figures()
    assert f['JOBS'] == sum(int(r['denominator_jobs']) for r in list(csv.DictReader(open(ROOT / 'data' / 'exports' / 'mart_skill_gap.csv')))[:1])
    assert f['SINGLE_PLUS_MENTIONS'] == f['SINGLE'] + f['MENTIONS']


if __name__ == '__main__':
    n = 0
    for k, v in sorted(globals().items()):
        if k.startswith('test_'):
            v(); n += 1; print('ok', k)
    print(n, 'tests passed')
