"""The measure library: every measure in the report, in one place.

Each entry is (name, folder, purpose, format string, DAX). build_powerbi.py turns this list into
docs/DAX-Measures.md (the document), docs/pdf/DAX-Measures.pdf and dashboard/measures.dax.

Rules this list follows:
  * no literal figures inside a measure: every number comes from a column or a parameter
  * one home table for every measure, `Measures`, so the model has one obvious place to look
  * every measure has a format string, so a card never guesses
  * the purpose line says what the number answers, not how it is computed
"""

import sys as _sys
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parent))
import headline as _hl
import model_rels as _mr
_H = _hl.figures()   # figures quoted in purpose lines come from the exports, never typed
HISTORY_TABLES = _mr.HISTORY_TABLES   # the tables the model reads from data/history, one block of rows per run date

MEASURES = [
    # ---------------------------------------------------------------- model
    ('Total Jobs', '0 Model', 'Current postings, duplicates removed: the one authoritative total. Follows the role family and job source slicers (mart_source_family). With a country selected it is that country\'s placed postings, and blank if a family or source is also selected, because no table holds those combinations. Equals mart_family_summary[jobs_all_sources] in every family (checked)', '#,##0',
     'IF(ISCROSSFILTERED(dim_country), IF(ISCROSSFILTERED(dim_role_family) || ISCROSSFILTERED(dim_source), BLANK(), SUM(mart_country_summary[jobs])), SUM(mart_source_family[jobs]))'),
    ('Market Jobs', '0 Model', 'Total Jobs with every slicer removed (family, source, country, region): the denominator of every market-wide share', '#,##0',
     'CALCULATE(SUM(mart_source_family[jobs]), REMOVEFILTERS(mart_source_family), REMOVEFILTERS(mart_family_summary), REMOVEFILTERS(dim_role_family), REMOVEFILTERS(dim_source), REMOVEFILTERS(dim_country), REMOVEFILTERS(dim_country_region), REMOVEFILTERS(dim_source_region), REMOVEFILTERS(mart_country_summary))'),
    ('Scope Note', '0 Model', 'Says why a skill or total measure is blank: the slicer combination has no table behind it', '',
     'SWITCH(TRUE(), ISCROSSFILTERED(dim_source) && ISCROSSFILTERED(dim_country), "No source by country table is published", ISCROSSFILTERED(dim_source), "Skill counts do not follow the job source slicer: no source by skill table is published", ISCROSSFILTERED(dim_country) && ISCROSSFILTERED(dim_role_family), "No role family by country table is published", ISCROSSFILTERED(dim_country), "Country skill counts cover only the countries with 30 or more placed postings", BLANK())'),
    ('Gap Index Basis', '0 Model', 'Says which gap index is in context. The market index divides market demand by market supply. A family or country index divides LOCAL demand (that family or country) by the SAME market-wide supply, so a family or country index is not comparable with the market one. Supply is floored at Gap Floor (0.5% of courses) in all of them', '',
     'SWITCH(TRUE(), ISCROSSFILTERED(dim_country) && ISCROSSFILTERED(dim_role_family), "Not available: no family by country table", ISCROSSFILTERED(dim_country), "Country demand over market supply, floor " & FORMAT([Gap Floor], "0.0%"), ISCROSSFILTERED(dim_role_family), "Family demand over market supply, floor " & FORMAT([Gap Floor], "0.0%"), "Market demand over market supply, floor " & FORMAT([Gap Floor], "0.0%"))'),
    ('Job Mix Scope', '8 Countries', 'Label for job mix visuals: mart_job_mix holds source kind, employment type and work mode only, so family, country, region and single-source slicers do not change it. Shows a warning when one is applied', '',
     'IF(ISCROSSFILTERED(dim_role_family) || ISCROSSFILTERED(dim_country) || ISCROSSFILTERED(dim_source), "Job mix is market-wide: it has no source, country or family column, so those slicers do not apply", BLANK())'),
    ('Gap Floor', '0 Model', 'Lowest supply share the gap index divides by, so a skill with no course still gets a finite index', '0.0%',
     '0.005'),
    ('Published Run Date', '0 Model', 'The run date manifest.json declares: the day Power BI is actually reading, which is not always the day the warehouse holds', 'dd mmm yyyy',
     'MAX(published_manifest[run_date])'),
    ('Published Tables', '0 Model', 'Tables the manifest lists, one row per published file: fewer than the model expects means a file never arrived', '#,##0',
     'COUNTROWS(published_manifest)'),
    ('Published Rows', '0 Model', 'Rows the manifest declares across every published table', '#,##0',
     'SUM(published_manifest[rows])'),
    ('Empty Published Tables', '0 Model', 'Published tables the manifest declares with no rows: a half-written day, which would otherwise load as a smaller report instead of an error', '#,##0',
     'COUNTROWS(FILTER(published_manifest, published_manifest[rows] = 0))'),
    ('Stale Days', '0 Model', 'Days between the run date the published files declare and the newest run the model holds: above zero means Power BI is reading an older day than the warehouse', '#,##0',
     'DATEDIFF([Published Run Date], [Run Date], DAY)'),
    ('Job Rows', '0 Model', 'Rows of stg_job that are current. Needs stg_job, which is never published; it must equal Total Jobs', '#,##0',
     'CALCULATE(COUNTROWS(stg_job), stg_job[is_duplicate] = 0, stg_job[is_active] = 1)'),
    ('Duplicate Postings', '0 Model', 'Rows that repeat a posting already counted', '#,##0',
     'CALCULATE(COUNTROWS(stg_job), stg_job[is_duplicate] = 1)'),
    ('Courses', '0 Model', 'Every course in the market: the provider summary\'s course counts added up, every source included. Not stg_course, which holds the MIT rows only, so a market total read from it would silently be an MIT total', '#,##0',
     'SUM(mart_course_provider[courses])'),
    ('Free Courses', '0 Model', 'Courses with no price: each provider\'s free share applied to its own course count and then added up, because the summary carries a share rather than a count', '#,##0',
     'ROUND(SUMX(mart_course_provider, mart_course_provider[courses] * mart_course_provider[free_share]), 0)'),
    ('Free Share', '0 Model', 'How much of the catalogue is free', '0.0%',
     'DIVIDE([Free Courses], [Courses])'),
    ('Skills Tracked', '0 Model', 'Distinct skills the dictionary holds', '#,##0',
     'DISTINCTCOUNT(dim_skill[skill])'),
    ('Skill Families', '0 Model', 'Skill groupings in the dictionary', '#,##0',
     'DISTINCTCOUNT(dim_skill[family])'),
    ('Soft Skills', '0 Model', 'Skills flagged as behavioural rather than technical', '#,##0',
     'CALCULATE(DISTINCTCOUNT(dim_skill[skill]), dim_skill[is_soft_skill] = 1)'),
    ('Role Families', '0 Model', 'Named role families with any posting; the unclassified bucket is counted by [Unassigned Share]', '#,##0',
     'COUNTROWS(FILTER(mart_family_summary, mart_family_summary[jobs_all_sources] > 0 && mart_family_summary[role_family] <> "Other / unclassified"))'),
    ('Role Families Ranked', '0 Model', 'Families with enough postings to compare', '#,##0',
     'COUNTROWS(FILTER(mart_family_summary, mart_family_summary[jobs_unfiltered_feed] >= 30))'),
    ('Sources', '0 Model', 'Sources in the register', '#,##0',
     'DISTINCTCOUNT(dim_source[source])'),
    ('Job Sources', '0 Model', 'Sources that supply postings', '#,##0',
     'CALCULATE(DISTINCTCOUNT(dim_source[source]), dim_source[kind] = "job")'),
    ('Course Sources', '0 Model', 'Sources that supply catalogue items', '#,##0',
     'CALCULATE(DISTINCTCOUNT(dim_source[source]), dim_source[kind] = "course")'),
    ('Duplicate Share', '0 Model', 'How much of the loaded postings repeat one already kept', '0.0%',
     'DIVIDE([Duplicate Postings], COUNTROWS(stg_job))'),
    ('Dedup Keys', '0 Model', 'Distinct company, title and country keys among current postings', '#,##0',
     'CALCULATE(DISTINCTCOUNT(stg_job[dedup_key]), stg_job[is_duplicate] = 0, stg_job[is_active] = 1)'),
    ('Dedup Check', '0 Model', 'Current postings minus distinct keys, zero when gate G12 holds', '#,##0',
     '[Job Rows] - [Dedup Keys]'),
    ('Measures In Model', '0 Model', 'Rows in this library, a check that it loaded whole', '#,##0',
     'COUNTROWS(Measures)'),

    # ---------------------------------------------------------------- page 1
    ('Feed Jobs', '1 Market', 'Postings that arrived through the unfiltered feed', '#,##0',
     'SUM(mart_family_summary[jobs_unfiltered_feed])'),
    ('Unclassified Share of Feed', '1 Market', 'Unclassified postings as a share of the unfiltered feed only (denominator: Feed Jobs)', '0.0%',
     'DIVIDE(CALCULATE(SUM(mart_family_summary[jobs_unfiltered_feed]), mart_family_summary[role_family] = "Other / unclassified"), [Feed Jobs])'),
    ('Unassigned Share', '1 Market', 'Postings no role family claimed, as a share of all current postings (denominator: Market Jobs)', '0.0%',
     'DIVIDE(CALCULATE([Total Jobs], dim_role_family[is_unclassified] = 1), [Market Jobs])'),
    ('Salary Stated Jobs', '1 Market', 'Postings that state annual pay in USD', '#,##0',
     'SUM(mart_family_summary[usd_salary_jobs])'),
    ('Salary Coverage %', '1 Market', 'How much of the sample can speak about pay', '0.0%',
     'DIVIDE([Salary Stated Jobs], [Total Jobs])'),
    ('Skills per Posting', '1 Market', 'Skill mentions per posting (a mention is one skill named by one posting)', '0.0',
     'DIVIDE([Skill Mentions], [Total Jobs])'),
    ('Course-Skill Links', '1 Market', 'Course and skill pairs the catalogue records', '#,##0',
     'COUNTROWS(fact_course_skill)'),
    ('Catalogue Depth', '1 Market', 'Average skills one course teaches', '0.0',
     'DIVIDE([Course-Skill Links], [Courses])'),
    ('Postings per Skill', '1 Market', 'Skill mentions behind the average tracked skill', '#,##0',
     'DIVIDE([Skill Mentions], [Skills Tracked])'),
    ('Run Date', '0 Model', 'Most recent complete snapshot inside the selection', 'dd mmm yyyy', "CALCULATE(MAX('Date'[Date]), KEEPFILTERS('Date'[Is Available] = TRUE()))"),
    ('Snapshot Status', '0 Model', 'Show the selected snapshot or a missing-date warning', '', 'IF(ISBLANK([Run Date]), "No complete snapshot for this selection", "Snapshot " & FORMAT([Run Date], "yyyy-MM-dd"))'),
    ('Free Gap Base', '5 Gap', 'Free items on this day after reconciling paid keys with provider totals', '#,##0', "VAR _day = [Run Date] VAR _n = CALCULATE([Free Courses], REMOVEFILTERS(mart_course_provider), REMOVEFILTERS(dim_source), 'Date'[Date] = _day) VAR _total = CALCULATE(MAX(course_day[courses]), 'Date'[Date] = _day) VAR _paid = COUNTROWS(FILTER(ALL(stg_course), stg_course[run_date] = _day && stg_course[is_free] == 0)) RETURN IF(_n > 0 && _n + _paid = _total, _n)"),
    ('Free Gap Items', '5 Gap', 'Distinct matched course keys excluding paid items on this day', '#,##0', 'VAR _day = [Run Date] VAR _paid = SELECTCOLUMNS(FILTER(ALL(stg_course), stg_course[run_date] = _day && stg_course[is_free] == 0), "K", stg_course[course_key]) VAR _links = CALCULATETABLE(DISTINCT(fact_course_skill[course_key]), \'Date\'[Date] = _day) RETURN IF([Free Gap Base] > 0 && HASONEVALUE(dim_skill[skill_id]), COALESCE(COUNTROWS(EXCEPT(_links, _paid)), 0))'),
    ('Free Gap Supply', '5 Gap', 'Share of free items mentioning one skill', '0.00%', 'DIVIDE([Free Gap Items], [Free Gap Base])'),
    ('Free Gap Index', '5 Gap', 'Demand divided by free supply with the gap floor for eligible skills', '0.00', 'VAR _s = [Free Gap Supply] VAR _d = [Demand Share] RETURN IF(NOT ISBLANK(_s) && NOT ISBLANK(_d) && [Skill Job Count] >= 30 && SELECTEDVALUE(dim_skill[is_soft_skill]) == 0, DIVIDE(_d, MAX(_s, [Gap Floor])))'),
    ('Stored Day Demand Share', '1 Market', 'Demand share of one skill on the day in context, read from the stored daily series (skill_daily) rather than from the mart snapshot. The one measure to use when the Date table is set to an earlier day or a range', '0.00%',
     'AVERAGE(skill_daily[demand_share])'),
    ('Last Run Date', '1 Market', 'The run date the report is answering for: the selected date, or the newest stored run (same as Run Date). Named for the header chip', 'dd mmm yyyy',
     '[Run Date]'),
    ('Gates Passed Text', '7 Health', 'Header chip text for the quality gates', '',
     '"Quality gates passed (" & [Gates Passed] & "/" & [Gates Run] & ")"'),
    ('Run Label', '7 Health', 'Header chip text for the run date', '',
     '"RUN · " & UPPER(FORMAT([Last Run Date], "DD MMM YYYY"))'),
    ('Catalogs Collected', '1 Market', 'Course catalogs that supplied items: the distinct sources in the provider summary', '#,##0',
     'DISTINCTCOUNT(mart_course_provider[source])'),
    ('Catalog Share', '1 Market', 'Share of all courses one catalog holds (denominator: Courses)', '0.0%',
     'DIVIDE([Courses], CALCULATE([Courses], REMOVEFILTERS(mart_course_provider[source]), REMOVEFILTERS(dim_source)))'),
    ('Source Share of Jobs', '1 Market', 'Share of all current postings one source supplies (denominator: Market Jobs)', '0.0%',
     'DIVIDE([Source Region Jobs], [Market Jobs])'),
    ('Top Two Sources Share', '1 Market', 'Share of all current postings the two largest sources supply together', '0.0%',
     'SUMX(TOPN(2, VALUES(dim_source[source]), [Source Region Jobs], DESC), [Source Share of Jobs])'),
    ('Top Source Share', '1 Market', 'Share of all current postings the largest source supplies (denominator: Market Jobs)', '0.0%',
     'DIVIDE(MAXX(VALUES(dim_source[source]), [Source Region Jobs]), [Market Jobs])'),
    ('Top Catalog Share', '1 Market', 'Share of all courses the largest catalog holds (denominator: Courses)', '0.0%',
     'DIVIDE(MAXX(VALUES(mart_course_provider[source]), [Courses]), CALCULATE([Courses], REMOVEFILTERS(mart_course_provider[source]), REMOVEFILTERS(dim_source)))'),
    ('Salary Not Stated Jobs', '1 Market', 'Postings with no annual USD pay stated', '#,##0',
     '[Total Jobs] - [Salary Stated Jobs]'),
    ('Salary Not Stated Share', '1 Market', 'Postings with no annual USD pay stated, as a share of all current postings', '0.0%',
     '1 - [Salary Coverage %]'),

    # ---------------------------------------------------------------- page 2
    ('Family Feed Jobs', '2 Families', 'Postings in the selected family, unfiltered feed', '#,##0',
     'SUM(mart_family_summary[jobs_unfiltered_feed])'),
    ('Family Jobs', '2 Families', 'Postings in the family including targeted queries', '#,##0',
     'SUM(mart_family_summary[jobs_all_sources])'),
    ('Family Share of Feed', '2 Families', 'Share of the unfiltered feed the family holds', '0.0%',
     'DIVIDE([Family Feed Jobs], CALCULATE([Family Feed Jobs], ALL(mart_family_summary[role_family])))'),
    ('Targeted Inflation %', '2 Families', 'How much targeted queries add to a family', '0.0%',
     'DIVIDE([Family Jobs] - [Family Feed Jobs], [Family Jobs])'),
    ('Family Himalayas Feed Jobs', '2 Families', 'The family as one board sees it', '#,##0',
     'SUM(mart_family_summary[jobs_himalayas_feed])'),
    ('Family Share of Himalayas Feed', '2 Families', 'The family as a share of that one board', '0.0%',
     'DIVIDE([Family Himalayas Feed Jobs], CALCULATE([Family Himalayas Feed Jobs], ALL(mart_family_summary[role_family])))'),
    ('Family Share Gap', '2 Families', 'Points between the two feeds for the same family', '+0.0;-0.0;0.0',
     '([Family Share of Feed] - [Family Share of Himalayas Feed]) * 100'),
    ('Family Rank', '2 Families', 'Where the family sits by postings', '#,##0',
     'RANKX(ALL(mart_family_summary[role_family]), [Family Feed Jobs], , DESC, DENSE)'),
    ('Family Skills', '2 Families', 'Skills the family asks for', '#,##0',
     'DISTINCTCOUNT(mart_family_skill_gap[skill])'),
    ('Family Skill Jobs', '2 Families', 'Family postings that name the skill. Blank unless one skill is in context (counts across skills cannot be added)', '#,##0',
     'IF(HASONEVALUE(mart_family_skill_gap[skill_id]), SUM(mart_family_skill_gap[jobs]))'),
    ('Family Demand Share', '2 Families', "Share of the family's postings that name the skill (denominator is the family's Total Jobs)", '0.0%',
     'DIVIDE([Family Skill Jobs], [Total Jobs])'),
    ('Family Gap Index', '2 Families', 'Gap index of one skill inside one family, read from mart_family_skill_gap. Never an average of the skill-level index', '0.00',
     'IF(HASONEVALUE(mart_family_skill_gap[skill_id]) && HASONEVALUE(mart_family_skill_gap[role_family]), MAX(mart_family_skill_gap[gap_index]))'),
    ('Family Skill Lift', '2 Families', 'How much more the family asks for this skill than every other family does: the skill share inside the family over the same skill\'s share of every other family, with this family taken out of the denominator. Above 1 means the family over-weights it, below 1 that the rest of the market asks for it more. Blank unless one family and one skill are in context', '0.00',
     'IF(HASONEVALUE(dim_role_family[role_family]) && HASONEVALUE(dim_skill[skill_id]), DIVIDE(DIVIDE(SUM(mart_family_skill_gap[jobs]), MAX(mart_family_skill_gap[family_jobs])), DIVIDE(CALCULATE(SUM(mart_family_skill_gap[jobs]), REMOVEFILTERS(dim_role_family)) - SUM(mart_family_skill_gap[jobs]), [Market Jobs] - MAX(mart_family_skill_gap[family_jobs]))))'),
    ('Source Skill Signature Jobs', '2 Families', 'Postings in one source that name one skill, which is how a source signature reads: pick a source, then read its skills. One block of rows per run date, so a date filter returns that day and a page with no date returns the newest stored day', '#,##0',
     'IF(HASONEVALUE(mart_source_family_skill[skill_id]), SUM(mart_source_family_skill[jobs]))'),
    ('Family Top Skill', '2 Families', 'The skill the family asks for most', '',
     'CONCATENATEX(TOPN(1, VALUES(mart_family_skill_gap[skill]), [Family Demand Share], DESC), mart_family_skill_gap[skill], ", ")'),
    ('Largest Family', '2 Families', 'The family with the most unfiltered postings', '',
     'CONCATENATEX(TOPN(1, VALUES(mart_family_summary[role_family]), [Family Feed Jobs], DESC), mart_family_summary[role_family], ", ")'),

    # ---------------------------------------------------------------- page 3
    ('Skill Job Count', '3 Demand', 'Postings that name the skill, inside the slicers. Reads mart_family_skill_gap (follows the role family slicer; summed over all families it equals mart_skill_gap[jobs] for 181 of 181 skills) or mart_country_skill_gap when a country is selected. Blank unless exactly one skill is in context, because a posting names many skills and the counts cannot be added. Blank by design when a job source is selected, or a family and a country together: no table holds those combinations (see Scope Note)', '#,##0',
     'IF(HASONEVALUE(dim_skill[skill_id]) && NOT ISCROSSFILTERED(dim_source) && NOT (ISCROSSFILTERED(dim_country) && ISCROSSFILTERED(dim_role_family)), IF(ISCROSSFILTERED(dim_country), SUM(mart_country_skill_gap[jobs]), SUM(mart_family_skill_gap[jobs])))'),
    ('Skill Mentions', '3 Demand', 'Skill and posting pairs. This is a count of mentions, never of postings', '#,##0',
     'SUMX(VALUES(dim_skill[skill_id]), [Skill Job Count])'),
    ('Demand Share', '3 Demand', 'Share of the postings in scope that name the skill (denominator is Total Jobs, so it is the family or country demand share when one is selected, and the market share when none is)', '0.0%',
     'DIVIDE([Skill Job Count], [Total Jobs])'),
    ('Demand Rank', '3 Demand', 'Where the skill sits by postings', '#,##0',
     'RANKX(ALL(dim_skill[skill]), [Skill Job Count], , DESC, DENSE)'),
    ('Skills Ranked', '3 Demand', 'Skills with enough postings to rank', '#,##0',
     'COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30))'),
    ('Soft Skill Mentions', '3 Demand', 'Mentions of soft skills (pairs, not postings)', '#,##0',
     'SUMX(VALUES(dim_skill[skill_id]), CALCULATE([Skill Job Count], dim_skill[is_soft_skill] = 1))'),
    ('Soft Skill Share', '3 Demand', 'Soft skills as a share of every skill mention', '0.0%',
     'DIVIDE([Soft Skill Mentions], CALCULATE([Skill Mentions], ALL(dim_skill)))'),
    ('Top Skill', '3 Demand', 'The most asked skill in the current filter', '',
     'CONCATENATEX(TOPN(1, VALUES(dim_skill[skill]), [Skill Job Count], DESC), dim_skill[skill], ", ")'),
    ('Salary Sample USD', '3 Demand', 'Postings with an annual USD figure to average', '#,##0',
     'CALCULATE(COUNTROWS(stg_job), stg_job[is_duplicate] = 0, stg_job[currency] = "USD", stg_job[salary_min] > 0)'),
    ('Avg Min Salary USD', '3 Demand', 'Average bottom of the stated band, suppressed under ten postings', '$#,##0',
     'IF([Salary Sample USD] >= 10, CALCULATE(AVERAGE(stg_job[salary_min]), stg_job[currency] = "USD", stg_job[salary_min] > 0, stg_job[salary_period] IN {"annual", "yearly"}))'),
    ('Avg Max Salary USD', '3 Demand', 'Average top of the stated band, suppressed under ten postings', '$#,##0',
     'IF([Salary Sample USD] >= 10, CALCULATE(AVERAGE(stg_job[salary_max]), stg_job[currency] = "USD", stg_job[salary_max] > 0, stg_job[salary_period] IN {"annual", "yearly"}))'),
    ('Salary Mid USD', '3 Demand', 'Midpoint of the stated band', '$#,##0',
     'DIVIDE([Avg Min Salary USD] + [Avg Max Salary USD], 2)'),
    ('Salary Mid All USD', '3 Demand', 'The same midpoint with every filter cleared: the sample average a skill premium is measured against', '$#,##0',
     'CALCULATE([Salary Mid USD], ALL(dim_skill), ALL(mart_family_summary), ALL(fact_job_skill))'),
    ('Skill Pay Premium', '3 Demand', 'What postings that name this skill pay above the sample average. Needs the local model: it reads fact_job_skill, which is posting-level and not published, and carries the skill filter to stg_job with TREATAS because dim_skill filters fact_job_skill and not the postings. Blank, never zero, when either side has no sample', '$#,##0;-$#,##0',
     'VAR SkillMid = CALCULATE([Salary Mid USD], TREATAS(VALUES(fact_job_skill[job_key]), stg_job[job_key])) VAR AllMid = [Salary Mid All USD] RETURN IF(ISBLANK(SkillMid) || ISBLANK(AllMid), BLANK(), SkillMid - AllMid)'),
    ('Senior to Entry', '3 Demand', 'How far senior pay sits above entry pay', '0.0"x"',
     'DIVIDE(CALCULATE([Salary Mid USD], stg_job[seniority] = "Senior"), CALCULATE([Salary Mid USD], stg_job[seniority] = "Entry-level"))'),

    # ---------------------------------------------------------------- page 4
    ('Skill Course Count', '4 Supply', 'Courses that teach the skill', '#,##0',
     'DISTINCTCOUNT(fact_course_skill[course_key])'),
    ('Course Skill Matches', '4 Supply', 'Skill and course pairs in the current selection. Put it in a course list as a visual filter (is not blank) so that a skill slicer narrows the list: the skill filters fact_course_skill, the course row filters it too, and only courses that teach the skill keep a pair. Uses the normal one-to-many direction, no reverse filtering', '#,##0',
     'COUNTROWS(fact_course_skill)'),
    ('Courses In Skill Scope', '4 Supply', 'Courses that teach the selected skills, from the provider-by-skill summary: a skill filter reaches it through dim_skill. With no skill selected it falls back to Courses, because adding every skill\'s count would count one course once per skill', '#,##0',
     'IF(ISFILTERED(dim_skill) || ISCROSSFILTERED(dim_skill), SUM(mart_course_provider_skill[courses]), [Courses])'),
    ('Supply Share', '4 Supply', 'Share of the catalogue that teaches the skill', '0.0%',
     'DIVIDE([Skill Course Count], [Courses])'),
    ('Courses With Hours', '4 Supply', 'Courses that state a length: the summary counts them per provider', '#,##0',
     'SUM(mart_course_provider[hours_stated])'),
    ('Hours Known %', '4 Supply', 'How much of the catalogue states its length', '0.0%',
     'DIVIDE([Courses With Hours], [Courses])'),
    ('Avg Hours', '4 Supply', 'Average stated length, weighted by each provider\'s count of courses that state one, so a catalogue that publishes no duration cannot drag the average down. A blank provider average stays blank, never zero', '0.0 "h"',
     'DIVIDE(SUMX(mart_course_provider, mart_course_provider[hours_stated] * mart_course_provider[hours_avg]), SUM(mart_course_provider[hours_stated]))'),
    ('Median Hours Band', '4 Supply', 'The length band that holds the middle course: the histogram is walked from the shortest band until half of the courses with a stated length are counted, and that band\'s label is returned. A point median needs the per-course rows, which are MIT only, so the band is the honest market answer', '',
     'VAR T = FILTER(VALUES(mart_course_hours[hours_bucket]), mart_course_hours[hours_bucket] <> "not stated") VAR Tab = ADDCOLUMNS(T, "@b", mart_course_hours[hours_bucket], "@o", CALCULATE(MIN(mart_course_hours[hours_order])), "@c", CALCULATE(SUM(mart_course_hours[courses]))) VAR Run = ADDCOLUMNS(Tab, "@run", SUMX(FILTER(Tab, [@o] <= EARLIER([@o])), [@c])) VAR Total = SUMX(Tab, [@c]) VAR Band = MINX(FILTER(Run, [@run] >= Total / 2), [@o]) RETURN MAXX(FILTER(Run, [@o] = Band), [@b])'),
    ('Certificate Share', '4 Supply', 'How much of the catalogue ends in a certificate: each provider\'s certificate share applied to its own course count, then divided by every course', '0.0%',
     'DIVIDE(SUMX(mart_course_provider, mart_course_provider[courses] * mart_course_provider[certificate_share]), [Courses])'),
    ('Beginner Share', '4 Supply', 'Courses on the Beginner rung of the level scale, from the level mix, over every course at the same providers', '0.0%',
     'DIVIDE(CALCULATE(SUM(mart_course_level[courses]), mart_course_level[level] = "Beginner"), [Courses])'),
    ('Provider Share', '4 Supply', 'How much of the catalogue one provider holds', '0.0%',
     'DIVIDE([Courses], CALCULATE([Courses], ALL(mart_course_provider[provider])))'),
    ('Top Provider', '4 Supply', 'The provider holding the most items', '',
     'CONCATENATEX(TOPN(1, VALUES(mart_course_provider[provider]), [Courses], DESC), mart_course_provider[provider], ", ")'),
    ('Published Courses Teaching a Skill', '4 Supply', 'Courses in the published per-course rows that name at least one tracked skill. The published rows are the providers on the publish switch, so this is not a market count: use Courses In Skill Scope for that', '#,##0',
     'DISTINCTCOUNT(fact_course_skill[course_key])'),
    ('Published Courses Teaching Nothing', '4 Supply', 'Published per-course rows that name none of the tracked skills: the published row count minus the ones the skill bridge holds, both sides scoped to the rows whose attributes are published. It cannot go negative: on 2026-12-08 it did, because the two sides counted different universes', '#,##0',
     'COUNTROWS(stg_course) - [Published Courses Teaching a Skill]'),
    ('Courses Updated Recently', '4 Supply', 'Items touched in the last year: each provider\'s recent share applied to its own course count, then added up', '#,##0',
     'ROUND(SUMX(mart_course_provider, mart_course_provider[courses] * mart_course_provider[updated_recent_share]), 0)'),

    # ---------------------------------------------------------------- page 5
    ('Gap Index', '5 Gap', 'Market-wide gap for one skill: demand share over supply share, with supply floored at Gap Floor. Matches mart_skill_gap[gap_index]', '0.00',
     'DIVIDE([Demand Share], MAX([Supply Share], [Gap Floor]))'),
    ('Gap Quadrant', '5 Gap', 'Which corner of the scatter the skill sits in', '',
     'SWITCH(TRUE(), [Demand Share] >= 0.05 && [Supply Share] < 0.01, "High demand, low supply", [Demand Share] >= 0.05, "High demand, well supplied", [Supply Share] >= 0.05, "Low demand, oversupplied", "Low demand, low supply")'),
    ('High Demand Low Supply', '5 Gap', 'Skills in the quadrant that needs action', '#,##0',
     'COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Demand Share] >= 0.05 && [Supply Share] < 0.01))'),
    ('Uncovered Skills', '5 Gap', 'Skills asked for often and taught by nothing', '#,##0',
     'COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Skill Course Count] = 0))'),
    ('Top Uncovered Skill', '5 Gap', 'The ranked skill with the most postings and no course', '',
     'CONCATENATEX(TOPN(1, FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Skill Course Count] = 0), [Skill Job Count], DESC), dim_skill[skill], ", ")'),
    ('Over-Represented Skills', '5 Gap', 'Ranked skills whose share of courses is bigger than their share of postings', '#,##0',
     'COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Supply Share] > [Demand Share]))'),
    ('Gap Signal', '5 Gap', 'Plain word for the gap index: No mentions, High above 15, Medium above 8, else Low', '',
     'SWITCH(TRUE(), [Skill Course Count] = 0, "No mentions", [Gap Index] > 15, "High", [Gap Index] > 8, "Medium", "Low")'),
    ('Gap Signal Colour', '5 Gap', 'Fill colour for the gap signal cell', '',
     'SWITCH([Gap Signal], "High", "#E6EFFD", "Medium", "#FFF4DC", "Low", "#EDF2FA", "#FFFFFF")'),
    ('Over-Represented Flag', '5 Gap', '1 when the skill has a bigger share of courses than of postings', '0',
     'IF([Supply Share] > [Demand Share], 1, 0)'),
    ('Uncovered Demand Share', '5 Gap', 'How much of the sample the uncovered skills touch', '0.0%',
     'SUMX(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30 && [Skill Course Count] = 0), [Demand Share])'),
    ('Oversupplied Skills', '5 Gap', 'Skills taught far more than they are asked for', '#,##0',
     'COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Supply Share] >= 0.05 && [Demand Share] < 0.05))'),
    ('Thin Coverage Skills', '5 Gap', 'Family and skill pairs with almost no course', '#,##0',
     'CALCULATE(COUNTROWS(mart_family_skill_gap), mart_family_skill_gap[thin_coverage] = 1)'),
    ('Thin Coverage %', '5 Gap', 'Share of family and skill pairs that are thin', '0.0%',
     'DIVIDE([Thin Coverage Skills], COUNTROWS(mart_family_skill_gap))'),
    ('Taught But Not Asked', '5 Gap', 'Skills the catalogue teaches that no posting names', '#,##0',
     'COUNTROWS(FILTER(VALUES(dim_skill[skill]), [Skill Course Count] > 0 && [Skill Job Count] = 0))'),
    ('Median Gap Index', '5 Gap', 'The middle gap, to judge what counts as a big one', '0.00',
     'MEDIANX(FILTER(VALUES(dim_skill[skill]), [Skill Job Count] >= 30), [Gap Index])'),
    ('Priority Score', '5 Gap', 'Gap weighted by how often the skill is asked for', '0.00',
     '[Demand Share] * [Gap Index]'),

    # ---------------------------------------------------------------- page 6
    ('Path Steps', '6 Paths', 'Courses in the selected path', '#,##0',
     'COUNTROWS(fact_family_path)'),
    ('Path Coverage %', '6 Paths', 'Share of the top required skills the path covers, for ONE family. The path is one row per step, so the family\'s figure is the last step\'s running total; across several families this would read one family\'s value as if it were the whole, so use Average Coverage for that', '0.0%',
     'IF(HASONEVALUE(fact_family_path[role_family]), DIVIDE(MAX(fact_family_path[covered_after]), MAX(fact_family_path[required])))'),
    ('Path Hours', '6 Paths', 'Listed hours along the path', '#,##0.0 "h"',
     'SUM(fact_family_path[hours])'),
    ('Path Missing Skills', '6 Paths', 'Required skills no course in the path adds, for ONE family (blank across several families, where it would report the best-covered family as if it were all of them)', '#,##0',
     'IF(HASONEVALUE(fact_family_path[role_family]), MAX(fact_family_path[required]) - MAX(fact_family_path[covered_after]))'),
    ('Families With a Path', '6 Paths', 'Families that have an ordered path', '#,##0',
     'DISTINCTCOUNT(fact_family_path[role_family])'),
    ('Average Coverage', '6 Paths', 'Coverage averaged across families', '0.0%',
     'AVERAGEX(VALUES(fact_family_path[role_family]), [Path Coverage %])'),
    ('Average Path Hours', '6 Paths', 'Listed hours averaged across families', '#,##0.0 "h"',
     'AVERAGEX(VALUES(fact_family_path[role_family]), [Path Hours])'),
    ('Best Covered Family', '6 Paths', 'The family the catalogue serves best', '',
     'CONCATENATEX(TOPN(1, VALUES(fact_family_path[role_family]), [Path Coverage %], DESC), fact_family_path[role_family], ", ")'),
    ('Coverage Rank', '6 Paths', 'Where the family sits by coverage', '#,##0',
     'RANKX(ALL(fact_family_path[role_family]), [Path Coverage %], , DESC, DENSE)'),
    ('Hours per Step', '6 Paths', 'How long one course in the path runs', '#,##0.0 "h"',
     'DIVIDE([Path Hours], [Path Steps])'),

    # ---------------------------------------------------------------- page 7
    ('Postings by Date', '7 Health', 'Postings on the date axis, for trends', '#,##0',
     '[Job Rows]'),
    ('Gate Pass Rate', '7 Health', 'Share of quality checks that passed', '0.0%',
     'DIVIDE([Gates Passed], [Gates Run])'),
    ('Gates Passed', '7 Health', 'Checks that ran and passed in the latest run; a gate recorded as not checked or exempt is not a pass', '#,##0',
     'COUNTROWS(FILTER(gate_results, gate_results[passed] = 1 && NOT CONTAINSSTRING(gate_results[detail], "NOT CHECKED") && NOT CONTAINSSTRING(gate_results[detail], "EXEMPT")))'),
    ('Gates Not Checked', '7 Health', 'Gates the run recorded as not checked or exempt: they cover nothing in that run', '#,##0',
     'COUNTROWS(FILTER(gate_results, CONTAINSSTRING(gate_results[detail], "NOT CHECKED") || CONTAINSSTRING(gate_results[detail], "EXEMPT")))'),
    ('Gates Run', '7 Health', 'Checks recorded in the latest run', '#,##0',
     'COUNTROWS(gate_results)'),
    ('Sources Reporting', '7 Health', 'Sources that returned rows on the day in context', '#,##0',
     "VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(pipeline_run), 'Date'[Date] = _asof)"),
    ('Sources In Error', '7 Health', 'Sources whose pull status is error on the day in context', '#,##0',
     "VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(pipeline_run, CONTAINSSTRING(pipeline_run[status], \"error\"))), 'Date'[Date] = _asof)"),
    ('Sources Partial', '7 Health', 'Sources cut off part way on the day in context (status partial:NNN); their rows are real but fewer', '#,##0',
     "VAR _asof = [Run Date] RETURN CALCULATE(COUNTROWS(FILTER(pipeline_run, CONTAINSSTRING(pipeline_run[status], \"partial\"))), 'Date'[Date] = _asof)"),
    ('Records Clean', '7 Health', 'Rows kept after cleaning, on the day in context', '#,##0',
     "VAR _asof = [Run Date] RETURN CALCULATE(SUM(pipeline_run[records_clean]), 'Date'[Date] = _asof)"),
    ('Records Raw', '7 Health', 'Rows returned before cleaning, on the day in context', '#,##0',
     "VAR _asof = [Run Date] RETURN CALCULATE(SUM(pipeline_run[records_raw]), 'Date'[Date] = _asof)"),
    ('Raw to Clean', '7 Health', 'How much of what arrived survived cleaning', '0.0%',
     'DIVIDE([Records Clean], [Records Raw])'),
    ('Days Since Last Pull', '7 Health', 'Age of the pull for the day in context, in whole days, measured to today. pipeline_run records a run date, not a timestamp, so this is day-resolution by construction: an hours figure would overstate the age by up to a day', '#,##0 "d"',
     'DATEDIFF(MAX(pipeline_run[run_date]), TODAY(), DAY)'),
    ('Freshness Flag', '7 Health', 'One word on whether to trust the numbers', '',
     'SWITCH(TRUE(), [Days Since Last Pull] > 3, "Stale", [Days Since Last Pull] > 1, "Check", "Fresh")'),
    ('Runs Recorded', '7 Health', 'Run dates that are comparable: every job source pulled ok (run_quality = "full")', '#,##0',
     'CALCULATE(DISTINCTCOUNT(skill_daily[run_date]), skill_daily[run_quality] = "full")'),
    ('Runs Not Comparable', '7 Health', 'Run dates left out of the trend: a job source failed (degraded) or the day predates the quality flag (unknown)', '#,##0',
     'CALCULATE(DISTINCTCOUNT(skill_daily[run_date]), skill_daily[run_quality] <> "full")'),
    ('Skill Share Change', '7 Health', 'Day over day move in the selected skill, between two full days only; blank otherwise', '+0.0%;-0.0%;0.0%',
     'VAR Today = CALCULATE(AVERAGE(skill_daily[demand_share]), skill_daily[run_quality] = "full") '
     'VAR Before = CALCULATE(AVERAGE(skill_daily[demand_share]), DATEADD(\'Date\'[Date], -1, DAY), skill_daily[run_quality] = "full") '
     'RETURN IF(NOT ISBLANK(Today) && NOT ISBLANK(Before), Today - Before)'),
    ('Postings per Day', '7 Health', 'Average postings on a day with any', '#,##0',
     'DIVIDE([Job Rows], DISTINCTCOUNT(stg_job[posted_at]))'),
    # ---------------------------------------------------------------- page 8
    ('Coverage Jobs', '8 Countries', 'Every current posting, placed or not, from the coverage table. Equals Market Jobs (gate and model check)', '#,##0',
     'SUM(mart_country_coverage[jobs])'),
    ('Placed Jobs', '8 Countries', 'Postings that resolve to exactly one country', '#,##0',
     'CALCULATE(SUM(mart_country_coverage[jobs]), mart_country_coverage[country_method] <> "unresolved")'),
    ('Unplaced Jobs', '8 Countries', 'Postings no single country could be read from', '#,##0',
     'CALCULATE(SUM(mart_country_coverage[jobs]), mart_country_coverage[country_method] = "unresolved")'),
    ('Several Countries Jobs', '8 Countries', 'Postings that list several countries (cannot be placed in one)', '#,##0',
     'CALCULATE(SUM(mart_country_coverage[jobs]), mart_country_coverage[unresolved_reason] = "multiple_countries")'),
    ('Not Placeable Jobs', '8 Countries', 'Unplaced postings that do not list several countries: a city, a region or no text', '#,##0',
     '[Unplaced Jobs] - [Several Countries Jobs]'),
    ('Several Countries Share', '8 Countries', 'Postings that list several countries, as a share of all current postings (denominator: Market Jobs)', '0.0%',
     'DIVIDE([Several Countries Jobs], [Market Jobs])'),
    ('Not Placeable Share', '8 Countries', 'Postings that cannot be placed and do not list several countries, as a share of all current postings', '0.0%',
     'DIVIDE([Not Placeable Jobs], [Market Jobs])'),
    ('Unrecognised Location Jobs', '8 Countries', 'Postings whose location text the lookup does not recognise', '#,##0',
     'CALCULATE(SUM(mart_country_coverage[jobs]), mart_country_coverage[unresolved_reason] = "unrecognised")'),
    ('Placed Share', '8 Countries', 'How much of the sample the country map covers', '0.0%',
     'DIVIDE([Placed Jobs], [Market Jobs])'),
    ('Unplaced Share', '8 Countries', 'How much of the sample the country map leaves out', '0.0%',
     'DIVIDE([Unplaced Jobs], [Market Jobs])'),
    ('Countries Placed', '8 Countries', 'Countries with at least one posting placed in them', '#,##0',
     'COUNTROWS(mart_country_summary)'),
    ('Country Jobs', '8 Countries', 'Postings placed in the selected country', '#,##0',
     'SUM(mart_country_summary[jobs])'),
    ('Country Share of Placed Jobs', '8 Countries', 'Share of placed postings the country holds', '0.0%',
     'DIVIDE([Country Jobs], CALCULATE([Country Jobs], ALL(mart_country_summary)))'),
    ('Country Share of All Jobs', '8 Countries', 'Share of all current postings the country holds', '0.0%',
     'DIVIDE([Country Jobs], [Market Jobs])'),
    ('Named Country Jobs', '8 Countries', 'Placed postings whose text names the country', '#,##0',
     'SUM(mart_country_summary[named_jobs])'),
    ('Place Country Jobs', '8 Countries', 'Placed postings read from a known city or place', '#,##0',
     'SUM(mart_country_summary[place_jobs])'),
    ('Named Country Share', '8 Countries', 'How much of the placement rests on a named country', '0.0%',
     'DIVIDE([Named Country Jobs], [Country Jobs])'),
    ('Top Country', '8 Countries', 'The country with the most placed postings', '',
     'CONCATENATEX(TOPN(1, VALUES(mart_country_summary[country]), [Country Jobs], DESC), mart_country_summary[country], ", ")'),
    ('Top Country Share', '8 Countries', 'Share of placed postings the top country holds', '0.0%',
     'DIVIDE(MAXX(VALUES(mart_country_summary[country]), [Country Jobs]), CALCULATE([Country Jobs], ALL(mart_country_summary)))'),
    ('Top Five Countries Share', '8 Countries', 'Share of placed postings the five largest countries hold', '0.0%',
     'DIVIDE(SUMX(TOPN(5, VALUES(mart_country_summary[country]), [Country Jobs], DESC), [Country Jobs]), CALCULATE([Country Jobs], ALL(mart_country_summary)))'),
    ('Single Country Jobs', '8 Countries', 'Postings placed in the country, from the reach table', '#,##0',
     'SUM(mart_country_reach[single_jobs])'),
    ('Listed Country Mentions', '8 Countries', 'Posting and country mentions: a posting that lists n countries is counted n times. Only Single Country Jobs adds up to a real posting count (' + f"{_H['SINGLE']:,} of {_H['JOBS']:,}" + '). Single plus listed (' + f"{_H['SINGLE_PLUS_MENTIONS']:,}" + ') is NOT a posting count and no total may add them', '#,##0',
     'SUM(mart_country_reach[listed_country_mentions])'),
    ('Countries Reached', '8 Countries', 'Countries named by any posting, alone or in a list', '#,##0',
     'COUNTROWS(FILTER(mart_country_reach, mart_country_reach[single_jobs] + mart_country_reach[listed_country_mentions] > 0))'),
    ('Countries Listed Only', '8 Countries', 'Countries that appear only inside multi-country postings', '#,##0',
     'COUNTROWS(FILTER(mart_country_reach, mart_country_reach[single_jobs] = 0 && mart_country_reach[listed_country_mentions] > 0))'),
    ('Listed to Single Ratio', '8 Countries', 'Listed mentions per posting placed in the country (a ratio of mentions to postings, not a share of postings, and not a share of anything that adds the two)', '0.00',
     'DIVIDE([Listed Country Mentions], [Single Country Jobs])'),
    ('Country Skill Threshold', '8 Countries', 'Placed postings a country needs before it gets a skill comparison (mart_country_skill_gap covers only countries at or above it)', '#,##0',
     '30'),
    ('Country Skill Coverage', '8 Countries', 'Says whether the selected country is inside the skill-comparison threshold, and reads below it when the country has too few placed postings to compare', '',
     'IF(ISCROSSFILTERED(dim_country), IF(COUNTROWS(mart_country_skill_gap) > 0, "Inside: " & [Country Skill Threshold] & " or more placed postings, skill comparison available", "Below the " & [Country Skill Threshold] & " posting threshold: no skill comparison for this selection"))'),
    ('Countries Ranked', '8 Countries', 'Countries with enough postings for a skill comparison', '#,##0',
     'DISTINCTCOUNT(mart_country_skill_gap[country])'),
    ('Country Skill Jobs', '8 Countries', 'Postings in the country that name the skill. Blank unless one skill is in context', '#,##0',
     'IF(HASONEVALUE(mart_country_skill_gap[skill_id]), SUM(mart_country_skill_gap[jobs]))'),
    ('Country Skill Demand', '8 Countries', "Share of the country's placed postings that name the skill", '0.0%',
     'DIVIDE([Country Skill Jobs], MAX(mart_country_skill_gap[country_jobs]))'),
    ('Country Gap Index', '8 Countries', 'Gap index of one skill in one country, read from mart_country_skill_gap. Never an average of the skill-level index', '0.00',
     'IF(HASONEVALUE(mart_country_skill_gap[skill_id]) && HASONEVALUE(mart_country_skill_gap[country_iso2]), MAX(mart_country_skill_gap[gap_index]))'),
    ('Country Priority Score', '8 Countries', 'Country gap weighted by how often the skill is asked for there', '0.00',
     '[Country Skill Demand] * [Country Gap Index]'),
    ('Country Top Gap Skill', '8 Countries', 'The skill with the highest priority score in the selected country', '',
     'CONCATENATEX(TOPN(1, VALUES(mart_country_skill_gap[skill]), [Country Priority Score], DESC), mart_country_skill_gap[skill], ", ")'),
    ('Country Thin Skills', '8 Countries', 'Country and skill pairs that almost no course teaches', '#,##0',
     'CALCULATE(COUNTROWS(mart_country_skill_gap), mart_country_skill_gap[thin_coverage] = 1)'),
    ('Board Jobs Remote', '8 Countries', 'Current postings from the remote-first boards', '#,##0',
     'CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[source_kind] = "remote_board")'),
    ('Board Jobs Company', '8 Countries', 'Current postings from employer career boards', '#,##0',
     'CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[source_kind] = "company_board")'),
    ('Work Mode Stated Share', '8 Countries', 'How much of the sample states remote, hybrid or onsite', '0.0%',
     'DIVIDE(CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[work_mode] <> "unknown"), SUM(mart_job_mix[jobs]))'),
    ('Remote Share of Stated', '8 Countries', 'Remote postings among those that state a work mode', '0.0%',
     'DIVIDE(CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[work_mode] = "remote"), CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[work_mode] <> "unknown"))'),
    ('Employment Stated Share', '8 Countries', 'How much of the sample states an employment type', '0.0%',
     'DIVIDE(CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[employment_type_std] <> "unknown"), SUM(mart_job_mix[jobs]))'),
    ('Full Time Share of Stated', '8 Countries', 'Full time postings among those that state a type', '0.0%',
     'DIVIDE(CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[employment_type_std] = "full_time"), CALCULATE(SUM(mart_job_mix[jobs]), mart_job_mix[employment_type_std] <> "unknown"))'),
    ('Source Region Jobs', '8 Countries', 'Postings by source and region group', '#,##0',
     'SUM(mart_source_region[jobs])'),
    ('Source Region Share', '8 Countries', 'Share of a source\'s postings in the region group', '0.0%',
     'DIVIDE([Source Region Jobs], CALCULATE([Source Region Jobs], ALL(mart_source_region[region_group])))'),
    ('Source Family Jobs', '8 Countries', 'Postings by source and role family', '#,##0',
     'SUM(mart_source_family[jobs])'),
    ('Source Family Share', '8 Countries', 'Share of a source\'s postings in the role family', '0.0%',
     'DIVIDE([Source Family Jobs], CALCULATE([Source Family Jobs], ALL(mart_source_family[role_family])))'),
    # ---------------------------------------------------------------- time
    ('Postings This Month', '9 Time', 'Postings since the first of the selected month', '#,##0',
     "CALCULATE([Job Rows], DATESMTD('Date'[Date]))"),
    ('Postings Last Month', '9 Time', 'Postings in the month before the selected one', '#,##0',
     "CALCULATE([Job Rows], DATEADD('Date'[Date], -1, MONTH))"),
    ('Postings Month on Month', '9 Time', 'Whether this month is ahead of the month before', '+0.0%;-0.0%;0.0%',
     'DIVIDE([Postings This Month] - [Postings Last Month], [Postings Last Month])'),
    ('Postings Year to Date', '9 Time', 'Postings since the first of the year', '#,##0',
     "CALCULATE([Job Rows], DATESYTD('Date'[Date]))"),
    ('Postings Same Month Last Year', '9 Time', 'Postings in the same month a year earlier', '#,##0',
     "CALCULATE([Job Rows], SAMEPERIODLASTYEAR('Date'[Date]))"),
    ('Postings Year on Year', '9 Time', 'Whether this month is ahead of the same month last year',
     '+0.0%;-0.0%;0.0%',
     'DIVIDE([Postings This Month] - [Postings Same Month Last Year], [Postings Same Month Last Year])'),
    ('Weekend Share', '9 Time', 'How much of the flow lands on a Saturday or a Sunday', '0.0%',
     "DIVIDE(CALCULATE([Job Rows], 'Date'[Is Weekend] = TRUE()), [Job Rows])"),
    ('Days Since Last Posting', '9 Time', 'Age of the newest posting in the sample', '#,##0 "d"',
     'DATEDIFF(MAX(stg_job[posted_at]), TODAY(), DAY)'),
]


# Measures that read job-level tables that are never published (stg_job, fact_job_skill) or that depend on them.
# skill_daily (the history tab) and the Date table built from it are part of the published model, so the measures on them are core. They go to dashboard/measures-local.dax, so the main query never names a missing table.
_LOCAL_TOKENS = ('stg_job', 'fact_job_skill')
LOCAL = {m[0] for m in MEASURES if any(tok in m[4] for tok in _LOCAL_TOKENS)}
_changed = True
while _changed:
    _changed = False
    for _m in MEASURES:
        if _m[0] not in LOCAL and any(f'[{n}]' in _m[4] for n in LOCAL):
            LOCAL.add(_m[0]); _changed = True
CORE = [m for m in MEASURES if m[0] not in LOCAL]
LOCAL_MEASURES = [m for m in MEASURES if m[0] in LOCAL]


# ---------------------------------------------------------------- the run-date pin
# A history table holds every stored day, so a measure that reads one must say which day it means or a page with no date
# selected adds every day together (four days of postings, four times the total). Every measure that reads a history table is
# therefore pinned to [Run Date] when it is written to dashboard/measures.dax:
#
#     VAR _asof = [Run Date] RETURN CALCULATE(<the authored expression>, 'Date'[Date] = _asof)
#
# Filtering the Date table reaches every history table through its own relationship, so one filter argument covers them all.
# Three kinds of measure are left as they are, because they mean to span days: a measure that reads skill_daily[run_date]
# (Runs Recorded, Runs Not Comparable) and one that moves the Date table (Skill Share Change, DATEADD). A measure that removes
# filters from a whole history table (REMOVEFILTERS(mart_source_family) and the like) would lift an outer Date filter, so for those
# the Date filter goes inside their own CALCULATE instead. The authored text in MEASURES stays the readable one; the documents
# print it, and dashboard/measures.dax carries the pinned version.
import re as _re

def _reads(dax, table):
    return _re.search(r'(?<![A-Za-z0-9_])' + table + r'(?![A-Za-z0-9_])', dax) is not None

def _removes(dax):
    """True when the measure clears filters on a history table, which would lift an outer Date filter."""
    return any(_re.search(r'(REMOVEFILTERS|ALLEXCEPT|ALL|ALLSELECTED)\s*\(\s*' + t + r'\s*\)', dax) for t in HISTORY_TABLES)

def _spans_days(dax):
    return 'DATEADD(' in dax or 'skill_daily[run_date]' in dax

def _inject(dax, arg):
    """Add one filter argument to the measure's own outermost CALCULATE(...)."""
    m = _re.search(r'CALCULATE\s*\(', dax)
    if not m:
        raise ValueError('no CALCULATE to pin: ' + dax[:80])
    depth, i = 0, m.end() - 1
    while i < len(dax):
        if dax[i] == '(':
            depth += 1
        elif dax[i] == ')':
            depth -= 1
            if depth == 0:
                return dax[:i] + ', ' + arg + dax[i:]
        i += 1
    raise ValueError('unbalanced CALCULATE: ' + dax[:80])

# A measure that would read as a market total gets a second filter with the day: the published per-course rows are the
# providers on the publish switch, and dim_course holds a row for every course key with metadata_published = 0 where the
# attributes are not published. The filter joins the same CALCULATE as the date so the line reads as one filter set.
PIN_ALSO = {'Published Courses Teaching a Skill': 'dim_course[metadata_published] = 1'}


def pin(name, dax):
    """The DAX written to dashboard/measures.dax: the authored expression, pinned to the day in context."""
    if name in ('Free Gap Base', 'Free Gap Items'):
        return dax  # paid keys and links are explicitly restricted to [Run Date]
    if not any(_reads(dax, t) for t in HISTORY_TABLES + _mr.ARCHIVE_TABLES) or _spans_days(dax):
        return dax
    arg = "'Date'[Date] = _asof"
    if PIN_ALSO.get(name):
        arg += ', ' + PIN_ALSO[name]
    if dax.strip().upper().startswith('CALCULATE(') and _removes(dax):
        return 'VAR _asof = [Run Date] RETURN ' + _inject(dax, arg)     # the filter goes inside the measure's own CALCULATE
    return f'VAR _asof = [Run Date] RETURN CALCULATE({dax}, {arg})'

PINNED = {m[0]: pin(m[0], m[4]) for m in CORE}
UNPINNED = [m[0] for m in CORE if PINNED[m[0]] != m[4]]
