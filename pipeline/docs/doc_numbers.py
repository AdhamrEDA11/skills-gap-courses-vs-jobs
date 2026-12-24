"""Compares the figures the hand-written documents quote with the run's manifest, and rewrites them.

`check_assets.py` checks what the builders draw. Nothing compared the four documents that describe the run, so each run
left them further behind: on 9 Dec 2026 `docs/Dashboard-Page-Spec.md` still quoted an earlier run's current-postings
and course figures while the run held larger ones, and `docs/Page1-Build-Steps.md`'s check query carried a
placed-postings figure two runs old. The figures are typed by hand in prose, so a comparison is the only thing that
can catch them.

  python pipeline/docs/doc_numbers.py           compare every figure with the manifest; exit 1 on any that is not the run's
  python pipeline/docs/doc_numbers.py --write   rewrite the figure lines from the manifest, printing every change
  python pipeline/docs/doc_numbers.py --show    print the manifest the documents are compared against

The comparison is the point. `--write` exists so the run can keep the documents current rather than fail every day, and
it prints each line it changed, so a change is in the log and in the commit instead of being made silently.

A pattern that matches no line is a failure too: if a figure cannot be found, this cannot vouch for it, and a sentence
that was rewritten must be given a pattern here rather than quietly dropping out of the check.

Patterns are for the HAND-WRITTEN documents only, and this is the reason: a rule has to know what a figure means before
it can rewrite it, so it is written as a sentence with named parts, and coverage is therefore an enumeration. A sentence
nobody added a rule for is invisible, which is how docs/DAX-Measures.md carried "28 tables and 28 relationships" for a
model of 35 through runs that rewrote every other figure. A generated document does not need a pattern: its builder owns
its text, and doc_stamp's digest proves the built text is what landed in the commit. Add a pattern here only for prose a
person typed.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_manifest as RM

ROOT = Path(__file__).resolve().parents[2]
INT, PCT1, PCT4, TEXT, GATES, WORD = 'int', 'pct1', 'pct4', 'text', 'gates', 'word'
WORDS = {n: w for n, w in zip(range(0, 21), 'zero one two three four five six seven eight nine ten eleven twelve '
                                                     'thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split())}

# Documents that state no figures: a rule for one of them is satisfied by finding no figure at all.
FIGURE_FREE = {'README.md', 'docs/README.md'}

SPEC = [   # every figure the documents quote, with the sentence it lives in
    dict(doc='docs/Dashboard-Page-Spec.md', name='sample totals',
         pattern=(r'The sample is (?P<postings>[\d,]+) current postings against (?P<courses>[\d,]+) courses; '
                  r'(?P<skills_30plus>[\d,]+) of the (?P<skills_tracked>[\d,]+) tracked skills have 30 or more '
                  r'postings\.'),
         template=('The sample is {postings} current postings against {courses} courses; {skills_30plus} of the '
                   '{skills_tracked} tracked skills have 30 or more postings.'),
         kinds=dict(postings=INT, courses=INT, skills_30plus=INT, skills_tracked=INT)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='run label',
         pattern=r'numbers from the (?P<run_label_long>[^.]+) run\.',
         template='numbers from the {run_label_long} run.',
         kinds=dict(run_label_long=TEXT)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='coverage totals',
         pattern=(r'(?P<placed>[\d,]+) of (?P<postings>[\d,]+) postings \((?P<placed_pct>[\d.]+)%\) are placed in one '
                  r'country; (?P<unplaced>[\d,]+) \((?P<unplaced_pct>[\d.]+)%\) are not, mostly a location naming '
                  r'several countries \((?P<reason_multiple_countries>[\d,]+)\), text no country could be read from '
                  r'\((?P<reason_unrecognised>[\d,]+)\) and region-only phrases '
                  r'\((?P<reason_region_only>[\d,]+)\)\.'),
         template=('{placed} of {postings} postings ({placed_pct}%) are placed in one country; {unplaced} '
                   '({unplaced_pct}%) are not, mostly a location naming several countries '
                   '({reason_multiple_countries}), text no country could be read from ({reason_unrecognised}) and '
                   'region-only phrases ({reason_region_only}).'),
         kinds=dict(placed=INT, postings=INT, placed_pct=PCT1, unplaced=INT, unplaced_pct=PCT1,
                    reason_multiple_countries=INT, reason_unrecognised=INT, reason_region_only=INT)),
    dict(doc='docs/Power-BI-Dashboard.md', name='hardware share, prose',
         pattern=(r'hardware and research is (?P<hardware_sample_share>[\d.]+)% of the sample and '
                  r'(?P<hardware_himalayas_share>[\d.]+)% of one board, a (?P<hardware_swing>\w+) point swing'),
         template=('hardware and research is {hardware_sample_share}% of the sample and '
                   '{hardware_himalayas_share}% of one board, a {hardware_swing} point swing'),
         kinds=dict(hardware_sample_share=PCT1, hardware_himalayas_share=PCT1, hardware_swing=WORD)),
    dict(doc='docs/Power-BI-Dashboard.md', name='hardware share, KPI cell',
         pattern=(r'hardware is (?P<hardware_sample_share>[\d.]+)% of the sample and '
                  r'(?P<hardware_himalayas_share>[\d.]+)% of one board'),
         template='hardware is {hardware_sample_share}% of the sample and {hardware_himalayas_share}% of one board',
         kinds=dict(hardware_sample_share=PCT1, hardware_himalayas_share=PCT1)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='unclassified bucket',
         pattern=(r'(?P<unclassified_share>[\d.]+)% of the feed \((?P<unclassified_jobs>[\d,]+) postings\) '
                  r'fits no family'),
         template='{unclassified_share}% of the feed ({unclassified_jobs} postings) fits no family',
         kinds=dict(unclassified_share=PCT1, unclassified_jobs=INT)),
    dict(doc='docs/Model-Slicers.md', name='family total',
         pattern=(r'in all (?P<families_rows>\d+) family rows \((?P<families_named>\d+) named plus the unclassified '
                  r'bucket\), (?P<postings>[\d,]+) in total'),
         template=('in all {families_rows} family rows ({families_named} named plus the unclassified bucket), '
                   '{postings} in total'),
         kinds=dict(families_rows=INT, families_named=INT, postings=INT)),
    dict(doc='docs/Model-Slicers.md', name='three totals',
         pattern=r'All three sum to (?P<postings>[\d,]+)',
         template='All three sum to {postings}',
         kinds=dict(postings=INT)),
    dict(doc='docs/Model-Slicers.md', name='course denominator',
         pattern=r'the same (?P<courses>[\d,]+) courses in the denominator',
         template='the same {courses} courses in the denominator',
         kinds=dict(courses=INT)),
    dict(doc='docs/Model-Slicers.md', name='posting-country mentions',
         pattern=(r'only `single_jobs` sums to postings \((?P<placed>[\d,]+) of (?P<postings>[\d,]+)\)\. The listed '
                  r'mentions sum to (?P<listed_mentions>[\d,]+), which is not a posting count\.'),
         template=('only `single_jobs` sums to postings ({placed} of {postings}). The listed mentions sum to '
                   '{listed_mentions}, which is not a posting count.'),
         kinds=dict(placed=INT, postings=INT, listed_mentions=INT)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='gate result',
         pattern=r'1\. (?P<gates_passed>\d+) of (?P<gates_run>\d+) quality gates passed in the (?P<run_label_day>[^.]+) run\.',
         template='1. {gates_passed} of {gates_run} quality gates passed in the {run_label_day} run.',
         kinds=dict(gates_passed=INT, gates_run=INT, run_label_day=TEXT)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='sources and cleaning',
         pattern=(r'2\. (?P<sources_reported>\d+) sources reported \((?P<sources_phrase>[^)]+)\); '
                  r'(?P<clean_rows>[\d,]+) of (?P<raw_rows>[\d,]+) raw rows \((?P<clean_pct>[\d.]+)%\) survived '
                  r'cleaning\.'),
         template=('2. {sources_reported} sources reported ({sources_phrase}); {clean_rows} of {raw_rows} raw rows '
                   '({clean_pct}%) survived cleaning.'),
         kinds=dict(sources_reported=INT, sources_phrase=TEXT, clean_rows=INT, raw_rows=INT, clean_pct=PCT1)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='history span',
         pattern=(r'3\. The history holds (?P<dates_count>\d+) run dates \((?P<span_from>[^)]+) to '
                  r'(?P<span_to>[^)]+)\), so the trend lines show a shape forming, not a trend\.'),
         template=('3. The history holds {dates_count} run dates ({span_from} to {span_to}), so the trend lines show '
                   'a shape forming, not a trend.'),
         kinds=dict(dates_count=INT, span_from=TEXT, span_to=TEXT)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='country shares',
         pattern=(r'The United States holds (?P<us_share>[\d.]+)% of placed postings, Germany (?P<de_share>[\d.]+)%, '
                  r'the United Kingdom (?P<gb_share>[\d.]+)%; the top five hold (?P<top5_share>[\d.]+)%\.'),
         template=('The United States holds {us_share}% of placed postings, Germany {de_share}%, the United Kingdom '
                   '{gb_share}%; the top five hold {top5_share}%.'),
         kinds=dict(us_share=PCT1, de_share=PCT1, gb_share=PCT1, top5_share=PCT1)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='stated shares',
         pattern=(r'(?P<countries_only_multi>\d+) countries appear only inside postings that list several countries; '
                  r'work mode is stated for (?P<work_mode_stated>[\d.]+)% of postings and employment type for '
                  r'(?P<employment_stated>[\d.]+)%\.'),
         template=('{countries_only_multi} countries appear only inside postings that list several countries; work mode '
                   'is stated for {work_mode_stated}% of postings and employment type for {employment_stated}%.'),
         kinds=dict(countries_only_multi=INT, work_mode_stated=PCT1, employment_stated=PCT1)),
    dict(doc='docs/Model-Slicers.md', name='exports it was checked against',
         pattern=r'and the (?P<run_label_short>[^.]+) exports\.',
         template='and the {run_label_short} exports.',
         kinds=dict(run_label_short=TEXT)),
    # The sentence states the run label and how many job sources the table covers; it no longer states a row count, so
    # this rule checks the two figures that are there. Its row count is still checked, in Power-BI-Sheet-Load.md, where
    # the load page names mart_source_family_skill's rows. A rule that demands a figure the document stopped carrying can
    # only ever report that it cannot find it, which is what stopped run 48644809210 on 10 December 2026.
    dict(doc='docs/Model-Slicers.md', name='source family skill sources',
         pattern=(r'source x family x skill, one row per pair per source in the '
                  r'(?P<run_label_short>[^.]+) export, (?P<source_family_skill_sources>\d+) job sources'),
         template=('source x family x skill, one row per pair per source in the {run_label_short} export, '
                   '{source_family_skill_sources} job sources'),
         kinds=dict(run_label_short=TEXT, source_family_skill_sources=INT)),
    dict(doc='docs/Model-Slicers.md', name='family and skill pairs',
         pattern=r'for every one of the (?P<family_skill_pairs>[\d,]+) family and skill pairs',
         template='for every one of the {family_skill_pairs} family and skill pairs',
         kinds=dict(family_skill_pairs=INT)),
    dict(doc='docs/Model-Slicers.md', name='source country rows',
         pattern=(r'source x country, (?P<source_country_rows>[\d,]+) rows in the (?P<run_label_short>[^.]+) export, '
                  r'(?P<source_country_sources>\d+) job sources, (?P<source_country_countries>\d+) countries\)\. '
                  r'Its jobs sum to (?P<source_country_jobs>[\d,]+), the same as'),
         template=('source x country, {source_country_rows} rows in the {run_label_short} export, '
                   '{source_country_sources} job sources, {source_country_countries} countries). Its jobs sum to '
                   '{source_country_jobs}, the same as'),
         kinds=dict(source_country_rows=INT, run_label_short=TEXT, source_country_sources=INT,
                    source_country_countries=INT, source_country_jobs=INT)),
    dict(doc='docs/Model-Slicers.md', name='unknown member shares',
         pattern=(r'with no blanks: (?P<employment_unknown>[\d.]+)% and (?P<work_mode_unknown>[\d.]+)% are the shares '
                  r'of that member'),
         template='with no blanks: {employment_unknown}% and {work_mode_unknown}% are the shares of that member',
         kinds=dict(employment_unknown=PCT1, work_mode_unknown=PCT1)),
    dict(doc='docs/Power-BI-Dashboard.md', name='path table',
         pattern=(r'`fact_family_path` holds (?P<path_rows>\d+) rows across (?P<path_families>\d+) families on the '
                  r'(?P<path_run>[^.]+) run'),
         template='`fact_family_path` holds {path_rows} rows across {path_families} families on the {path_run} run',
         kinds=dict(path_rows=INT, path_families=INT, path_run=TEXT)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='certificate share',
         pattern=r'(?P<cert_count>[\d,]+) items \((?P<cert_pct>[\d.]+)%\) end in a certificate of completion',
         template='{cert_count} items ({cert_pct}%) end in a certificate of completion',
         kinds=dict(cert_count=INT, cert_pct=PCT1)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='salary coverage',
         pattern=(r'Only (?P<page1_salary>[\d,]+) postings state usable annual USD pay \((?P<page1_salary_pct>[\d.]+)% '
                  r'of the sample\)'),
         template='Only {page1_salary} postings state usable annual USD pay ({page1_salary_pct}% of the sample)',
         kinds=dict(page1_salary=INT, page1_salary_pct=PCT1)),
    dict(doc='docs/Power-BI-Dashboard.md', name='gate tally on page 7',
         pattern=(r'- (?P<gates_passed>\d+) of (?P<gates_run>\d+) quality gates pass and no blocking gate fails; the '
                  r'(?P<gates_failed_advisory>\w+) advisory failures are named'),
         template=('- {gates_passed} of {gates_run} quality gates pass and no blocking gate fails; the '
                   '{gates_failed_advisory} advisory failures are named'),
         kinds=dict(gates_passed=INT, gates_run=INT, gates_failed_advisory=WORD)),
    dict(doc='docs/Power-BI-Dashboard.md', name='gate tally in the reading table',
         pattern=(r'\| (?P<gates_passed>\d+) of (?P<gates_run>\d+) gates pass and no blocking gate failed \| the '
                  r'(?P<gates_failed_advisory>\w+) that fail are advisory and named, not hidden \|'),
         template=('| {gates_passed} of {gates_run} gates pass and no blocking gate failed | the '
                   '{gates_failed_advisory} that fail are advisory and named, not hidden |'),
         kinds=dict(gates_passed=INT, gates_run=INT, gates_failed_advisory=WORD)),
    # Until 11 December 2026 this sentence counted from reference/model_contract.json, which lagged the model: it said
    # 32 data tables where dashboard/model.bim holds 33, while dashboard/measures-model.dax (patched the same day) counted the
    # file. The guide now counts the same file, so the two cannot disagree.
    dict(doc='docs/Power-BI-Dashboard.md', name='model counts',
         # The sentence names five numbers, not three: the data tables, the relationships between them, the Date table's
         # own, and the two totals. It was rewritten to this shape on 11 December 2026 while the rule kept looking for
         # the old wording, so the rule found nothing, --write refused, and the documents step failed with no run stamp.
         # "32 data tables" is run_manifest's model_tables (the .bim's tables less Date, Measures and the
         # published_manifest helper), which is the count the sentence means; model_data_tables in the manifest still
         # carries published_manifest as a data table, so it is 33 and is not the number this sentence states.
         pattern=(r'The model has (?P<model_tables>\d+) data tables and (?P<model_relationships>\d+) '
                  r'relationships, plus the calculated `Date` table and its (?P<model_date_relationships>\d+): '
                  r'(?P<model_tables_total>\d+) tables and (?P<model_relationships_total>\d+) relationships in all\.'),
         template=('The model has {model_tables} data tables and {model_relationships} relationships, plus the '
                   'calculated `Date` table and its {model_date_relationships}: {model_tables_total} tables and '
                   '{model_relationships_total} relationships in all.'),
         kinds=dict(model_tables=INT, model_relationships=INT, model_date_relationships=INT,
                    model_tables_total=INT, model_relationships_total=INT)),
    dict(doc='docs/Page1-Build-Steps.md', name='model counts',
         pattern=(r'and create the (?P<model_relationships_total>\d+) relationships listed in the model section of '
                  r'`DAX-Measures`'),
         template='and create the {model_relationships_total} relationships listed in the model section of `DAX-Measures`',
         kinds=dict(model_relationships_total=INT)),
    dict(doc='docs/Model-Slicers.md', name='model counts',
         pattern=(r'Checked against the (?P<model_relationships_total>\d+) relationships \(and the Date table\'s '
                  r'(?P<model_date_relationships>\w+)\)'),
         template="Checked against the {model_relationships_total} relationships (and the Date table's "
                  '{model_date_relationships})',
         kinds=dict(model_relationships_total=INT, model_date_relationships=WORD)),
    dict(doc='docs/README.md', name='model counts in the index',
         pattern=(r'Loading all (?P<model_tables>\d+) tables from the public repository over the Web connector, one CSV '
                  r'link per table, and setting the (?P<model_relationships_total>\d+) relationships\.'),
         template=('Loading all {model_tables} tables from the public repository over the Web connector, one CSV link per '
                   'table, and setting the {model_relationships_total} relationships.'),
         kinds=dict(model_tables=INT, model_relationships_total=INT)),
    dict(doc='docs/README.md', name='slicer map model counts',
         pattern=r'checked against the (?P<model_relationships_total>\d+) relationships and the last run\'s exports',
         template="checked against the {model_relationships_total} relationships and the last run's exports",
         kinds=dict(model_relationships_total=INT)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='path gap',
         pattern=(r'The path does not close the gap: it covers (?P<path_covered_total>[\d,]+) of the '
                  r'(?P<path_required_total>[\d,]+) required skills, and the other (?P<path_uncovered_total>[\d,]+) have no '
                  r'course in the publishable pool at all'),
         template=('The path does not close the gap: it covers {path_covered_total} of the {path_required_total} required '
                   'skills, and the other {path_uncovered_total} have no course in the publishable pool at all'),
         kinds=dict(path_covered_total=INT, path_required_total=INT, path_uncovered_total=INT)),
    dict(doc='README.md', name='test count',
         pattern=(r'tests/ +(?P<tests_in_workflow>\d+) distinct plain-script tests named by the daily workflow\.'),
         template=('tests/ {tests_in_workflow} distinct plain-script tests named by the daily workflow.'),
         kinds=dict(tests_in_workflow=INT)),
    # The prose figures. Every one of these is a figure the manifest already computes; none of the sentences had a rule,
    # so each was written once by hand and then silently went stale, which is what doc_figures caught on 10 December
    # 2026 when twenty figures in the two hand-written documents were no longer the run's. A rule here means the sentence
    # is rewritten from the manifest every run instead of being remembered.
    dict(doc='docs/Dashboard-Page-Spec.md', name='largest uncovered skill',
         # typed until 11 December 2026: the count was right and the share had drifted, because a share of the sample
         # moves every time the sample does and nothing generated it. Every number here is the manifest's own.
         # `.+?`, not `[^ ]+`: a skill name can hold a space ("B2B / SaaS Sales" is the second largest uncovered
         # today), and a single-word group would find no line on the day that one ranked first, which fails the
         # documents step for a reason that has nothing to do with the figures.
         pattern=(r'(?P<uncovered_skills>\d+) skills with 30 or more postings have no course in the catalogue; the '
                  r'largest is (?P<largest_uncovered_skill>.+?) with (?P<largest_uncovered_jobs>[\d,]+) postings '
                  r'\((?P<largest_uncovered_share>[\d.]+)%\)'),
         template=('{uncovered_skills} skills with 30 or more postings have no course in the catalogue; the largest is '
                   '{largest_uncovered_skill} with {largest_uncovered_jobs} postings ({largest_uncovered_share}%)'),
         kinds=dict(uncovered_skills=INT, largest_uncovered_skill=TEXT, largest_uncovered_jobs=INT,
                    largest_uncovered_share=PCT1)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='feed family leaders',
         pattern=(r'1\. Sales and business development holds (?P<sales_share>[\d.]+)% of the unfiltered feed '
                  r'\((?P<sales_jobs>[\d,]+) postings\) and software development (?P<software_share>[\d.]+)% '
                  r'\((?P<software_jobs>[\d,]+)\)\.'),
         template=('1. Sales and business development holds {sales_share}% of the unfiltered feed ({sales_jobs} '
                   'postings) and software development {software_share}% ({software_jobs}).'),
         kinds=dict(sales_share=PCT1, sales_jobs=INT, software_share=PCT1, software_jobs=INT)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='top skill with soft skills hidden',
         pattern=(r'1\. With soft skills hidden - the page\'s default filter - the card\'s `\[Top Skill\]` is '
                  r'(?P<top_skill_name>[A-Za-z][A-Za-z /\-]+?) \((?P<top_skill_jobs>[\d,]+) postings, '
                  r'(?P<top_skill_share>[\d.]+)%\), then Generative AI \((?P<genai_jobs>[\d,]+), '
                  r'(?P<genai_share>[\d.]+)%\) and Python \((?P<python_jobs>[\d,]+) postings, '
                  r'(?P<python_share>[\d.]+)%\); SQL is at (?P<sql_share>[\d.]+)% \((?P<sql_jobs>[\d,]+)\)\.'),
         template=('1. With soft skills hidden - the page\'s default filter - the card\'s `[Top Skill]` is '
                   '{top_skill_name} ({top_skill_jobs} postings, {top_skill_share}%), then Generative AI '
                   '({genai_jobs}, {genai_share}%) and Python ({python_jobs} postings, {python_share}%); SQL is at '
                   '{sql_share}% ({sql_jobs}).'),
         kinds=dict(top_skill_name=TEXT, top_skill_jobs=INT, top_skill_share=PCT1, genai_jobs=INT, genai_share=PCT1, python_jobs=INT,
                    python_share=PCT1, sql_share=PCT1, sql_jobs=INT)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='soft skill share of mentions',
         pattern=r'2\. Soft skills are (?P<soft_mention_pct>[\d.]+)% of all skill mentions, which is why the page hides them by default\.',
         template=('2. Soft skills are {soft_mention_pct}% of all skill mentions, which is why the page hides them by '
                   'default.'),
         kinds=dict(soft_mention_pct=PCT1)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='aws against sql',
         pattern=(r'2\. AWS appears in (?P<aws_jobs>[\d,]+) postings \((?P<aws_share>[\d.]+)%\) and '
                  r'(?P<aws_courses>\d+) course(?P<aws_courses_plural>s?): a gap index of (?P<aws_gap>[\d.]+), '
                  r'against (?P<sql_gap>[\d.]+) for SQL, which has (?P<sql_courses>\d+) courses\.'),
         template=('2. AWS appears in {aws_jobs} postings ({aws_share}%) and {aws_courses} '
                   'course{aws_courses_plural}: a gap index of {aws_gap}, against {sql_gap} for SQL, which has '
                   '{sql_courses} courses.'),
         kinds=dict(aws_jobs=INT, aws_share=PCT1, aws_courses=INT, aws_courses_plural=TEXT, aws_gap=PCT1,
                    sql_gap=PCT1, sql_courses=INT)),
    dict(doc='docs/Power-BI-Dashboard.md', name='sample size',
         pattern=(r'which is the tension the rest of the report lives in: (?P<postings>[\d,]+) postings against '
                  r'(?P<courses>[\d,]+) courses\.'),
         template=('which is the tension the rest of the report lives in: {postings} postings against {courses} '
                   'courses.'),
         kinds=dict(postings=INT, courses=INT)),
    dict(doc='docs/Power-BI-Dashboard.md', name='sample size row',
         pattern=r'\| What this page says \| (?P<postings>[\d,]+) postings meet (?P<courses>[\d,]+) courses \|',
         template='| What this page says | {postings} postings meet {courses} courses |',
         kinds=dict(postings=INT, courses=INT)),
    dict(doc='docs/Power-BI-Dashboard.md', name='sample size ratio row',
         pattern=r'a share of (?P<postings>[\d,]+) is a different claim from a share of (?P<courses>[\d,]+)',
         template='a share of {postings} is a different claim from a share of {courses}',
         kinds=dict(postings=INT, courses=INT)),
    dict(doc='docs/Power-BI-Dashboard.md', name='two families hold the feed',
         pattern=(r'Two families hold (?P<family_feed_top2_pct>[\d.]+)% of the unfiltered feed: sales and business '
                  r'development (?P<sales_share>[\d.]+)% and software development (?P<software_share>[\d.]+)%\.'),
         template=('Two families hold {family_feed_top2_pct}% of the unfiltered feed: sales and business development '
                   '{sales_share}% and software development {software_share}%.'),
         kinds=dict(family_feed_top2_pct=PCT1, sales_share=PCT1, software_share=PCT1)),
    dict(doc='docs/Power-BI-Dashboard.md', name='two families hold the feed row',
         pattern=r'Two families hold (?P<family_feed_top2_pct>[\d.]+)% of the unfiltered feed \|',
         template='Two families hold {family_feed_top2_pct}% of the unfiltered feed |',
         kinds=dict(family_feed_top2_pct=PCT1)),
    dict(doc='docs/Power-BI-Dashboard.md', name='collaboration and the soft share',
         pattern=(r'Collaboration is named by (?P<collab_share>[\d.]+)% of postings, and the five most asked skills '
                  r'are all soft: (?P<soft_mention_pct>[\d.]+)% of every skill mention is a soft skill\.'),
         template=('Collaboration is named by {collab_share}% of postings, and the five most asked skills are all '
                   'soft: {soft_mention_pct}% of every skill mention is a soft skill.'),
         kinds=dict(collab_share=PCT1, soft_mention_pct=PCT1)),
    dict(doc='docs/Power-BI-Dashboard.md', name='pay is visible on the page',
         # Typed by hand once, and it went stale the way a typed figure does: on 12 December 2026 the documents step
         # stopped at doc_figures with "docs/Power-BI-Dashboard.md:388: 8.8%" and the run said 8.3%, so the day's
         # documents were never committed. The figure is page1_salary_pct, the share of postings with usable annual USD
         # pay; the panels still show each posting's own currency, which is why the sentence names both.
         pattern=(r"Pay is visible in a usable annual USD figure for (?P<page1_salary_pct>[\d.]+)% of postings, and the "
                  r"panels show each posting's own currency, so they describe a sample of a sample and say so\."),
         template=("Pay is visible in a usable annual USD figure for {page1_salary_pct}% of postings, and the panels "
                   "show each posting's own currency, so they describe a sample of a sample and say so."),
         kinds=dict(page1_salary_pct=PCT1)),
    dict(doc='docs/Power-BI-Dashboard.md', name='collaboration row',
         pattern=r'Collaboration is named by (?P<collab_share>[\d.]+)% of postings \|',
         template='Collaboration is named by {collab_share}% of postings |',
         kinds=dict(collab_share=PCT1)),
    dict(doc='docs/Power-BI-Dashboard.md', name='soft share row',
         pattern=r'\| (?P<soft_mention_pct>[\d.]+)% of all demand \|',
         template='| {soft_mention_pct}% of all demand |',
         kinds=dict(soft_mention_pct=PCT1)),
    dict(doc='docs/Power-BI-Dashboard.md', name='catalogue size and certificates',
         pattern=(r'The catalogue is (?P<courses>[\d,]+) items, (?P<cert_count>[\d,]+) of them '
                  r'\((?P<cert_pct>[\d.]+)%\) with a certificate, and it states a length only where the source does\.'),
         template=('The catalogue is {courses} items, {cert_count} of them ({cert_pct}%) with a certificate, and it '
                   'states a length only where the source does.'),
         kinds=dict(courses=INT, cert_count=INT, cert_pct=PCT1)),
    dict(doc='docs/Power-BI-Dashboard.md', name='catalogue size row',
         pattern=r'\| (?P<courses>[\d,]+) items, (?P<cert_count>[\d,]+) with a certificate \|',
         template='| {courses} items, {cert_count} with a certificate |',
         kinds=dict(courses=INT, cert_count=INT)),
    # The figures below were typed by hand and none of them had a rule. They passed because doc_figures treated every
    # number the site printed as the run's, and until 12 December 2026 that set included the coordinates inside the
    # inline SVG maps on page 8: 3,760 of the 4,201 numbers it collected were path data. So the guide carried a pair
    # count from 6 December (2,331) and another from 9 December (2,338) beside the run's own, and every run that moved
    # a figure the guide quoted turned the documents job red with nothing to say which sentence owned it.
    dict(doc='docs/Dashboard-Page-Spec.md', name='sources are not one market',
         pattern=(r"The postings are not one market: Arbeitnow's (?P<arbeitnow_europe>[\d,]+) postings are all in "
                  r"Europe, while Greenhouse's (?P<greenhouse_north_america>[\d,]+) North American postings are its "
                  r"largest block and (?P<greenhouse_other>[\d,]+) of its postings are other or mixed\."),
         template=("The postings are not one market: Arbeitnow's {arbeitnow_europe} postings are all in Europe, while "
                   "Greenhouse's {greenhouse_north_america} North American postings are its largest block and "
                   "{greenhouse_other} of its postings are other or mixed."),
         kinds=dict(arbeitnow_europe=INT, greenhouse_north_america=INT, greenhouse_other=INT)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='hardware against one board',
         pattern=(r'Hardware, research and engineering is (?P<hardware_feed_share>[\d.]+)% of the feed '
                  r'\((?P<hardware_feed_jobs>[\d,]+)\) but only (?P<hardware_himalayas_jobs>[\d,]+) postings on '
                  r'Himalayas'),
         template=('Hardware, research and engineering is {hardware_feed_share}% of the feed ({hardware_feed_jobs}) '
                   'but only {hardware_himalayas_jobs} postings on Himalayas'),
         kinds=dict(hardware_feed_share=PCT1, hardware_feed_jobs=INT, hardware_himalayas_jobs=INT)),
    dict(doc='docs/Dashboard-Page-Spec.md', name='thin pairs',
         pattern=r'(?P<thin_pairs>[\d,]+) of the (?P<family_skill_pairs>[\d,]+) family and skill pairs are thinly covered',
         template='{thin_pairs} of the {family_skill_pairs} family and skill pairs are thinly covered',
         kinds=dict(thin_pairs=INT, family_skill_pairs=INT)),
    # The certificate count is the catalogue's: every row of this run's course export, over the same row count the
    # course-items card prints (run_manifest.certificate_counts). It is not the published MIT set's share, which is
    # 17.3% on the same files and has its own keys; the two read the same today only because every certificate in the
    # catalogue is already an MIT one.
    dict(doc='docs/Dashboard-Page-Spec.md', name='certificate count, prose',
         pattern=(r'(?P<cert_count>[\d,]+) items carry a certificate of completion \((?P<cert_pct>[\d.]+)% of the '
                  r'catalogue\)'),
         template='{cert_count} items carry a certificate of completion ({cert_pct}% of the catalogue)',
         kinds=dict(cert_count=INT, cert_pct=PCT1)),
    dict(doc='docs/Power-BI-Dashboard.md', name='certificate count, row',
         pattern=r'\| (?P<cert_count>[\d,]+) items \((?P<cert_pct>[\d.]+)%\) carry a certificate \|',
         template='| {cert_count} items ({cert_pct}%) carry a certificate |',
         kinds=dict(cert_count=INT, cert_pct=PCT1)),
    # The name travels with the count: "Data & AI has the most, 68" was typed by hand and the run said 69, and no
    # number-only rule can keep that right, because the family with the most thin pairs can change.
    dict(doc='docs/Dashboard-Page-Spec.md', name='the family with the most thin pairs',
         pattern=r'; (?P<thin_family_name>[A-Za-z][^;.]{0,40}) has the most, (?P<thin_family_pairs>[\d,]+)\.',
         template='; {thin_family_name} has the most, {thin_family_pairs}.',
         kinds=dict(thin_family_name=TEXT, thin_family_pairs=INT)),
    # A board that reports 122,682 roles and is read 7,800 deep is a recency window, not a small board, and nothing on
    # the page said so. The depth and the board's own total are both the run's, from data/history/source_coverage.csv.
    dict(doc='docs/Power-BI-Dashboard.md', name='the depth read on the sampled board',
         # One phrase, not three figures: a run whose himalayas pull did not capture the board's total has no share to
         # state, and the sentence has to be ownable in that state too rather than failing the documents step. The
         # rendered clause names the depth it can prove and says the total was not captured; it never invents one.
         pattern=(r'himalayas is read at a fixed depth, (?P<himalayas_depth>.+?), so its rows are a recency window on '
                  r'that board rather than its total\.'),
         template=('himalayas is read at a fixed depth, {himalayas_depth}, so its rows are a recency window on that '
                   'board rather than its total.'),
         kinds=dict(himalayas_depth=TEXT)),
    dict(doc='docs/Power-BI-Dashboard.md', name='unclassified share, prose',
         pattern=(r'(?P<unassigned_pct>[\d.]+)% of postings fit no family, and the page shows them rather than '
                  r'hiding them'),
         template='{unassigned_pct}% of postings fit no family, and the page shows them rather than hiding them',
         kinds=dict(unassigned_pct=PCT1)),
    dict(doc='docs/Power-BI-Dashboard.md', name='unclassified share, row',
         pattern=r'\| (?P<unassigned_pct>[\d.]+)% fits no family \|',
         template='| {unassigned_pct}% fits no family |',
         kinds=dict(unassigned_pct=PCT1)),
    dict(doc='docs/Power-BI-Dashboard.md', name='unclassified card',
         pattern=r'without it the (?P<unassigned_pct>[\d.]+)% card is a number a reader has to trust',
         template='without it the {unassigned_pct}% card is a number a reader has to trust',
         kinds=dict(unassigned_pct=PCT1)),
    dict(doc='docs/Power-BI-Dashboard.md', name='recruiting is the top hard skill',
         pattern=r'Recruiting is the most asked hard skill at (?P<recruiting_share>[\d.]+)%',
         template='Recruiting is the most asked hard skill at {recruiting_share}%',
         kinds=dict(recruiting_share=PCT1)),
    # "has 3 courses behind it" was false: the site and the manifest both say Recruiting has no course. The count is a
    # key of its own, so the sentence stays true when one is added rather than going stale the other way.
    dict(doc='docs/Power-BI-Dashboard.md', name='recruiting is taught by how many courses',
         pattern=(r'Recruiting is the most asked hard skill at (?P<recruiting_share>[\d.]+)% and is taught by '
                  r'(?P<recruiting_courses>[\d,]+) of the catalogue\'s courses'),
         template=("Recruiting is the most asked hard skill at {recruiting_share}% and is taught by "
                   "{recruiting_courses} of the catalogue's courses"),
         kinds=dict(recruiting_share=PCT1, recruiting_courses=INT)),
    dict(doc='docs/Power-BI-Dashboard.md', name='recruiting demand, prose',
         pattern=r'Recruiting is asked for in (?P<recruiting_jobs>[\d,]+) postings and has no course',
         template='Recruiting is asked for in {recruiting_jobs} postings and has no course',
         kinds=dict(recruiting_jobs=INT)),
    dict(doc='docs/Power-BI-Dashboard.md', name='largest uncovered skill',
         pattern=r'the largest is Recruiting at (?P<uncovered_largest_jobs>[\d,]+) postings',
         template='the largest is Recruiting at {uncovered_largest_jobs} postings',
         kinds=dict(uncovered_largest_jobs=INT)),
    dict(doc='docs/Power-BI-Dashboard.md', name='thin pairs, bullet',
         pattern=(r'- (?P<thin_pairs>[\d,]+) of the (?P<family_skill_pairs>[\d,]+) family-skill pairs are thin, so the '
                  r'catalogue is broad and shallow exactly where the demand is deep\.'),
         template=('- {thin_pairs} of the {family_skill_pairs} family-skill pairs are thin, so the catalogue is broad '
                   'and shallow exactly where the demand is deep.'),
         kinds=dict(thin_pairs=INT, family_skill_pairs=INT)),
    dict(doc='docs/Power-BI-Dashboard.md', name='thin pairs, row',
         pattern=(r'\| (?P<thin_pairs>[\d,]+) of the (?P<family_skill_pairs>[\d,]+) family-skill pairs are thin \| '
                  r'the catalogue is broad and shallow exactly where the demand is deep \|'),
         template=('| {thin_pairs} of the {family_skill_pairs} family-skill pairs are thin | the catalogue is broad and '
                   'shallow exactly where the demand is deep |'),
         kinds=dict(thin_pairs=INT, family_skill_pairs=INT)),
    dict(doc='docs/Power-BI-Dashboard.md', name='family-skill pairs cell',
         pattern=r'of `(?P<family_skill_pairs>[\d,]+)` family-skill pairs \|',
         template='of `{family_skill_pairs}` family-skill pairs |',
         kinds=dict(family_skill_pairs=INT)),
    dict(doc='docs/Power-BI-Dashboard.md', name='communication gap',
         pattern=(r'Communication sits at (?P<comm_gap>[\d.]+), because it is named in (?P<comm_share>[\d.]+)% of '
                  r'postings and has (?P<comm_courses>\d+) courses\.'),
         template=('Communication sits at {comm_gap}, because it is named in {comm_share}% of postings and has '
                   '{comm_courses} courses.'),
         kinds=dict(comm_gap=PCT1, comm_share=PCT1, comm_courses=INT)),
    dict(doc='docs/Power-BI-Dashboard.md', name='stored days',
         pattern=(r'The history holds (?P<dates_count>[\d,]+) stored days, (?P<full_days>[\d,]+) of them full quality'),
         template='The history holds {dates_count} stored days, {full_days} of them full quality',
         kinds=dict(dates_count=INT, full_days=INT)),
    dict(doc='docs/Power-BI-Dashboard.md', name='catalogue count, prose',
         pattern=r'courses come from (?P<catalogs>\w+) catalogues with their own subjects',
         template='courses come from {catalogs} catalogues with their own subjects',
         kinds=dict(catalogs=WORD)),
    dict(doc='docs/Power-BI-Dashboard.md', name='catalogue count, panel note',
         pattern=r'the (?P<catalogs>\w+) catalogues, none folded',
         template='the {catalogs} catalogues, none folded',
         kinds=dict(catalogs=WORD)),
    dict(doc='docs/Power-BI-Dashboard.md', name='catalogue count, panel title',
         pattern=r'\| 4 \| The (?P<catalogs>\w+) catalogues \| Table \|',
         template='| 4 | The {catalogs} catalogues | Table |',
         kinds=dict(catalogs=WORD)),
    dict(doc='docs/Power-BI-Dashboard.md', name='catalogue count, slicer note',
         pattern=r'because the (?P<catalogs>\w+) catalogues behave differently',
         template='because the {catalogs} catalogues behave differently',
         kinds=dict(catalogs=WORD)),
]

# Five Power BI documents were retired on 24 December 2026 (Adham kept the measure library and dropped the
# build guide, the page spec, the slicer map, the page-one steps and the sheet load), so their rules are dropped
# with them rather than left to fail on a file that is not there.
SPEC = [r for r in SPEC if (ROOT / r['doc']).exists()]

DAX_DOC = 'docs/Page1-Build-Steps.md'
DAX = {   # the check query's comment lines: measure label -> the manifest figure that comment must carry
    'Total Jobs': ('postings', INT),
    'Courses': ('courses', INT),
    'Unassigned Share': ('page1_unassigned_pct', PCT4),
    'Skills Ranked': ('page1_ranked', INT),
    'Uncovered Skills': ('page1_uncovered', INT),
    'Over-Represented': ('page1_over', INT),
    'Placed Jobs': ('placed', INT),
    'Several Countries': ('page1_several', INT),
    'Not Placeable': ('page1_not_placeable', INT),
    'Salary Stated': ('page1_salary', INT),
    'Gates': ('gates', GATES),
}
DAX_LINE = re.compile(r'^(?P<prefix>\s*"(?P<label>[^"]+)",\s+\[[^\]]+\],?\s+-- )(?P<value>.*)$')


# Figures the manifest holds inside a table rather than at the top level. A rule names the figure by the key below and
# reads it from the manifest's own table, so the document and the manifest cannot drift apart by being written twice.
def _skill(name, field):
    # name is a skill's name, or a function of the manifest that answers which skill (the card's own top skill, which
    # depends on the page's soft-skill filter and so on the run)
    resolve = name if callable(name) else (lambda _m, _n=name: _n)
    return lambda m: m['top_skills'][resolve(m)][field]


def _top_skill_without_soft(_manifest=None):
    """The skill the page's card names: the most-asked one once soft skills are hidden.

    The card sits under the page's default soft-skill filter, so the sentence beside it has to name the skill that filter
    leaves on top - not the technical-family wording the page used to carry, which named Python while the measure returned
    Recruiting.
    """
    import json
    from pathlib import Path as _P
    m = json.loads((ROOT / 'data' / 'history' / 'run_manifest.json').read_text(encoding='utf-8'))
    hard = {k: v for k, v in m.get('top_skills', {}).items() if not v.get('is_soft_skill')}
    return max(hard, key=lambda k: hard[k].get('jobs', 0)) if hard else 'Collaboration'


def _family(name, field):
    return lambda m: m['family_feed'][name][field]


def _himalayas_depth(m):
    """The depth the sampled board was read to, in the words the record supports.

    With the board's own total it reads "the most recent 7,800 of the 122,682 records the board reports (6.4%)". A run
    whose pull did not capture that total reads "the most recent 7,800 records, with the board's total not captured this
    run": the depth is the run's, and the share it cannot compute is not stated. Only a run that recorded no depth at
    all fails, because then the sentence cannot be written.
    """
    record = (m.get('source_coverage') or {}).get('himalayas') or {}
    read = record.get('records_read')
    if read in (None, ''):
        raise SystemExit('doc_numbers: the manifest carries no records_read for himalayas, so the depth the page states '
                         'cannot be named. pipeline/collect/source_coverage.py writes that record during the collect step')
    total, share = record.get('reported_total'), record.get('share')
    if total not in (None, '') and share not in (None, ''):
        return (f'the most recent {int(read):,} of the {int(total):,} records the board reports '
                f'({100 * float(share):.1f}%)')
    return f"the most recent {int(read):,} records, with the board's total not captured this run"


def _coverage(source, field, pct=False):
    """A figure from data/history/source_coverage.csv, or a message that says why the page cannot state it."""
    def read(m):
        record = (m.get('source_coverage') or {}).get(source)
        if not record or record.get(field) in (None, ''):
            raise SystemExit(f'doc_numbers: the manifest carries no {field} for {source}, so the depth the page states '
                             'cannot be named. pipeline/collect/source_coverage.py writes that record during the collect step; '
                             'a run that did not record it cannot say how much of the board it read')
        value = record[field]
        return round(100 * float(value), 1) if pct else value
    return read


def _plural(count_key):
    return lambda m: '' if int(DERIVED[count_key](m)) == 1 else 's'


DERIVED = {
    'sales_share': _family('Sales & Business Development', 'feed_share_pct'),
    'sales_jobs': _family('Sales & Business Development', 'feed_jobs'),
    'software_share': _family('Software Development', 'feed_share_pct'),
    'software_jobs': _family('Software Development', 'feed_jobs'),
    'top_skill_name': _top_skill_without_soft,
    'top_skill_jobs': _skill(_top_skill_without_soft, 'jobs'),
    'top_skill_share': _skill(_top_skill_without_soft, 'demand_share_pct'),
    'python_jobs': _skill('Python', 'jobs'),
    'python_share': _skill('Python', 'demand_share_pct'),
    'genai_jobs': _skill('Generative AI', 'jobs'),
    'genai_share': _skill('Generative AI', 'demand_share_pct'),
    'apis_jobs': _skill('APIs', 'jobs'),
    'apis_share': _skill('APIs', 'demand_share_pct'),
    'sql_jobs': _skill('SQL', 'jobs'),
    'sql_share': _skill('SQL', 'demand_share_pct'),
    'sql_gap': _skill('SQL', 'gap_index'),
    'sql_courses': _skill('SQL', 'courses'),
    'aws_jobs': _skill('AWS', 'jobs'),
    'aws_share': _skill('AWS', 'demand_share_pct'),
    'aws_gap': _skill('AWS', 'gap_index'),
    'aws_courses': _skill('AWS', 'courses'),
    'recruiting_share': _skill('Recruiting', 'demand_share_pct'),
    'recruiting_jobs': _skill('Recruiting', 'jobs'),
    'recruiting_courses': _skill('Recruiting', 'courses'),
    'thin_family_name': lambda m: m['thin_family']['role_family'],
    'thin_family_pairs': lambda m: m['thin_family']['thin_pairs'],
    # the sample's depth on the one board that reports a total far bigger than the fixed depth we read
    'himalayas_depth': lambda m: _himalayas_depth(m),
    'uncovered_largest_jobs': lambda m: m['largest_uncovered']['jobs'],
    'unassigned_pct': lambda m: m['page1_unassigned_pct'],
    'hardware_feed_share': _family('Hardware, Research & Engineering', 'feed_share_pct'),
    'hardware_feed_jobs': _family('Hardware, Research & Engineering', 'feed_jobs'),
    'hardware_himalayas_jobs': _family('Hardware, Research & Engineering', 'himalayas_feed_jobs'),
    'arbeitnow_europe': lambda m: m['source_region']['arbeitnow']['Europe'],
    'greenhouse_north_america': lambda m: m['source_region']['greenhouse']['North America'],
    'greenhouse_other': lambda m: m['source_region']['greenhouse']['Other / mixed'],
    'collab_share': _skill('Collaboration', 'demand_share_pct'),
    'comm_share': _skill('Communication', 'demand_share_pct'),
    'comm_gap': _skill('Communication', 'gap_index'),
    'comm_courses': _skill('Communication', 'courses'),
    # The unclassified bucket is a family row like any other, and until 11 December 2026 no pattern read it, so the
    # sentence that names it kept whatever share it was written with: on 10 December it said 11.3% (2,185) while
    # the run put 11.1% (2,153) in that row.
    # Hardware's share of all postings, of the Himalayas feed, and the swing the guide states in words between them.
    # run_manifest computes the first two from mart_family_summary with the builder's arithmetic, so the sentence and
    # the KPI row on page 2 have one owner; the swing is their difference, spelled out the way the guide spells it.
    'hardware_sample_share': lambda m: m['hardware_sample_share'],
    'hardware_himalayas_share': lambda m: m['hardware_himalayas_share'],
    'hardware_swing': lambda m: round(m['hardware_sample_share'] - m['hardware_himalayas_share']),
    'unclassified_share': _family('Other / unclassified', 'feed_share_pct'),
    'unclassified_jobs': _family('Other / unclassified', 'feed_jobs'),
}
DERIVED['aws_courses_plural'] = _plural('aws_courses')
# The largest uncovered skill's own numbers: the sentence used to type them, and a typed share moves with the sample.
DERIVED['largest_uncovered_skill'] = lambda m: (m.get('largest_uncovered') or {}).get('skill', '')
DERIVED['largest_uncovered_jobs'] = lambda m: (m.get('largest_uncovered') or {}).get('jobs', 0)
DERIVED['largest_uncovered_share'] = lambda m: (m.get('largest_uncovered') or {}).get('demand_share_pct', 0.0)


def fmt(manifest, key, kind):
    value = DERIVED[key](manifest) if key in DERIVED else manifest[key]
    if kind == INT:
        return f'{int(value):,}'
    if kind == PCT1:
        return f'{float(value):.1f}'
    if kind == PCT4:      # page 1 prints a share as a percent, the DAX comment as the fraction the measure returns
        return f'{float(value) / 100:.4f}'
    if kind == GATES:
        return f'Quality gates passed ({value})'
    if kind == WORD:          # a document that spells the count out: "the four advisory failures"
        return WORDS.get(int(value), f'{int(value):,}')
    return str(value)


def same(got, want, kind):
    # A sentence left as a template ("... {postings} ...") holds no figure yet, so it is never equal to the run's: it
    # must be filled. Without this the INT comparison raised on the braces and --write could not fill the document at
    # all, which is how the guides came to be committed holding placeholders where their figures belong.
    if got.strip().startswith('{') and got.strip().endswith('}'):
        return False
    if kind == INT:
        return int(got.replace(',', '')) == int(want.replace(',', ''))
    if kind in (PCT1, PCT4):
        return abs(float(got) - float(want)) <= 0.0006     # the document may print fewer digits than the manifest holds
    return got.strip() == want.strip()


def _dax(root, manifest, write, changes):
    path = Path(root) / DAX_DOC
    if not path.exists():
        return []          # the page-one build steps were retired on 24 December 2026 with the page-one numbers table,
                           # so the query comments this reads are not in the repository. The rule set stays, the way
                           # _table_rows keeps its own: a document that comes back is checked against the manifest
                           # again on the run after it lands, with nothing to re-enable here.
    lines = path.read_text(encoding='utf-8').splitlines(True)
    problems, seen, touched = [], set(), False
    for i, line in enumerate(lines):
        hit = DAX_LINE.match(line.rstrip('\n'))
        if not hit or hit.group('label') not in DAX:
            continue
        label = hit.group('label')
        seen.add(label)
        key, kind = DAX[label]
        want = fmt(manifest, key, kind)
        if same(hit.group('value'), want, kind):
            continue
        if write:
            lines[i] = hit.group('prefix') + want + ('\n' if line.endswith('\n') else '')
            changes.append(f'{DAX_DOC}: {label} {hit.group("value")}  ->  {want}')
            touched = True
        else:
            problems.append(f'{DAX_DOC}: [{label}] says {hit.group("value")}, the run says {want}')
    if touched:
        path.write_text(''.join(lines), encoding='utf-8')
    missing = sorted(set(DAX) - seen)
    if missing:
        problems.append(f'{DAX_DOC}: the check query no longer carries a comment line for {", ".join(missing)}')
    return problems


ROW_DOC = 'docs/Power-BI-Sheet-Load.md'
ROW_LINE = re.compile(r'\*\*7\.\*\* Check the row counts in Data view:')
ROW = re.compile(r'`(?P<table>[a-z_]+)` (?P<rows>[\d,]+)')


def _table_rows(root, manifest, write, changes):
    """The load guide's checklist against the manifest's own row counts.

    Every count in that list is a table's row count, and the manifest reads those counts from the files the model loads.
    On 10 Dec 2026 two of the 29 were typed from the wrong file: stg_course 8,026 (every catalogue row in the export)
    where the model loads 3,261 (the published rows), and pipeline_run 12 (this run's export) where it loads 105 (the
    stored history). The other 27 matched, which is why the two survived."""
    path = Path(root) / ROW_DOC
    if not path.exists():
        return []          # the load guide was retired on 24 December 2026, so there is no checklist left to check
    text = path.read_text(encoding='utf-8')
    line = next((l for l in text.splitlines() if ROW_LINE.search(l)), None)
    if line is None:
        return [f'{ROW_DOC}: the row-count checklist is gone, so the counts it lists cannot be checked']
    problems, new, touched = [], line, False
    for hit in ROW.finditer(line):
        table, got = hit.group('table'), hit.group('rows')
        if table not in manifest['table_rows']:
            problems.append(f'{ROW_DOC}: the checklist counts `{table}`, which the manifest has no row count for')
            continue
        want = f"{manifest['table_rows'][table]:,}"
        if got.replace(',', '') == want.replace(',', ''):
            continue
        if write:
            new = new.replace(f'`{table}` {got}', f'`{table}` {want}', 1)
            changes.append(f'{ROW_DOC}: {table} {got}  ->  {want}')
            touched = True
        else:
            problems.append(f'{ROW_DOC}: `{table}` is {got} in the checklist and {want} in the files the model loads')
    if touched:
        path.write_text(text.replace(line, new, 1), encoding='utf-8')
    return problems


def check(root=ROOT, write=False):
    """(problems, changes). problems is what makes the run fail; changes is what --write rewrote."""
    root = Path(root)
    manifest = RM.build(root)
    problems, changes = [], []
    for entry in SPEC:
        path = root / entry['doc']
        text = path.read_text(encoding='utf-8')
        rx = re.compile(entry['pattern'])
        hits = list(rx.finditer(text))
        if not hits and entry['template'] in text:
            # The sentence is present as its own template: the guides were committed with "{postings}" where the run's
            # figure belongs, so the PDF printed the braces (57 of them in the build guide). A template is a sentence
            # waiting for this run, not a sentence that states nothing, so --write fills it here.
            want = {k: fmt(manifest, k, entry['kinds'][k]) for k in entry['kinds']}
            new = entry['template'].format(**want)
            if write:
                path.write_text(text.replace(entry['template'], new, 1), encoding='utf-8')
                changes.append(f"{entry['doc']}: {entry['template']}  ->  {new}")
            else:
                problems.append(f"{entry['doc']}: the {entry['name']} sentence still holds its template, not the "
                                f"run's figures ({manifest['run_date']})")
            continue
        if not hits and entry['doc'] in FIGURE_FREE:
            # A document that states no figures has nothing for its rule to find, and that is the point rather than a
            # fault: the README and the document index stopped quoting counts on 24 December 2026. The rule stays in
            # SPEC so that a figure typed back into either file is still caught and rewritten from the manifest.
            continue
        if len(hits) != 1:
            problems.append(f"{entry['doc']}: {len(hits)} lines match the {entry['name']} pattern, expected exactly 1; "
                            'the figure cannot be found, so it cannot be checked')
            continue
        got = hits[0].groupdict()
        want = {k: fmt(manifest, k, entry['kinds'][k]) for k in got}
        bad = {k: (got[k], want[k]) for k in got if not same(got[k], want[k], entry['kinds'][k])}
        if not bad:
            continue
        if write:
            new = entry['template'].format(**want)
            path.write_text(rx.sub(lambda _hit: new, text, count=1), encoding='utf-8')
            changes.append(f"{entry['doc']}: {hits[0].group(0).strip()}  ->  {new.strip()}")
        else:
            problems.append(f"{entry['doc']}: {entry['name']} is not the run's: " + '; '.join(
                f'{k} is {a} in the document, {b} in the manifest' for k, (a, b) in sorted(bad.items())))
    problems += _dax(root, manifest, write, changes)
    problems += _table_rows(root, manifest, write, changes)
    problems += _leftover_templates(root, manifest, write, changes)
    return problems, changes


def _leftover_templates(root, manifest, write, changes):
    """A placeholder no rule claimed, filled from the manifest.

    Two rules can describe the same sentence: the short one ("Recruiting is the most asked hard skill at 19.5%") matches
    inside the long one ("... and is taught by N of the catalogue's courses"), and filling the short one first left the
    long one unmatched with a brace still in the line. This sweeps what is left, so a guide cannot print a placeholder
    because of the order the rules happen to be listed in.
    """
    kinds = {}
    for entry in SPEC:
        for key, kind in entry['kinds'].items():
            kinds.setdefault(key, kind)
    out = []
    for doc in sorted({e['doc'] for e in SPEC}):
        path = Path(root) / doc
        if not path.exists():
            continue
        text = path.read_text(encoding='utf-8')
        for key, kind in sorted(kinds.items()):
            token = '{' + key + '}'
            if token not in text:
                continue
            if key not in manifest and key not in DERIVED:
                out.append(f'{doc}: {token} is a placeholder with no figure behind it')
                continue
            want = fmt(manifest, key, kind)
            if write:
                text = text.replace(token, want)
                changes.append(f'{doc}: {token}  ->  {want}')
            else:
                out.append(f'{doc}: {token} is still a placeholder, not the run\'s figure')
        if write:
            path.write_text(text, encoding='utf-8')
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    manifest = RM.build()
    if '--show' in argv:
        print(json.dumps(manifest, indent=1, sort_keys=True))
    write = '--write' in argv
    problems, changes = check(write=write)
    for line in changes:
        print('changed:', line)
    if write and changes:
        problems, _ = check(write=False)      # re-read from disk: the check that guards the run has to pass now
    for line in problems:
        print('STALE:', line)
    if problems:
        print(f'{len(problems)} figure(s) in the documents are not the run\'s (run {manifest["run_date"]}: '
              f'{manifest["postings"]:,} postings, {manifest["courses"]:,} courses, {manifest["placed"]:,} placed)')
        return 1
    print(f'documents match the run manifest (run {manifest["run_date"]}: {manifest["postings"]:,} postings, '
          f'{manifest["courses"]:,} courses, {manifest["placed"]:,} placed, {manifest["unplaced"]:,} unplaced)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
