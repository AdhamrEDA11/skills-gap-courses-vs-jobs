"""Bind the pinned logical measures to the published star, independent of Power Query."""
import re

from powerbi_star import TARGET, STACK

NAMES = re.compile(r'\b(' + '|'.join(k for k in TARGET if k not in ('Date', 'Measures')) + r')\b')


def names(text):
    return NAMES.sub(lambda m: TARGET[m[1]], text).replace("'Date'[Date]", 'dim_date[Date]')


def expression(name, dax):
    # The old measure home was ROW("Placeholder", BLANK()), one row regardless
    # of filters. There is exactly one publication timestamp per manifest.
    if name == 'Run Date':
        # An archive rebuild can append a course day beyond the last released job run.
        # Direct date selections retain access to the full calendar.
        return ('VAR Selected = MAX(dim_date[Date]) RETURN '
                'IF(HASONEVALUE(dim_date[Date]) || Selected <= [Published Run Date], Selected, [Published Run Date])')
    if name == 'Measures In Model':
        return 'COUNTROWS(ALL(fact_publication[generated_at]))'
    dax = dax.replace('COUNTROWS(stg_course)', 'SUM(dim_catalog[published_courses])')
    dax = dax.replace('COUNTROWS(mart_country_summary)',
                      'COUNTROWS(FILTER(fact_country_daily, fact_country_daily[has_placement] = 1))')
    dax = dax.replace('VALUES(mart_country_summary[country])',
                      'CALCULATETABLE(VALUES(fact_country_daily[country]), fact_country_daily[has_placement] = 1)')
    dax = dax.replace(', REMOVEFILTERS(dim_country_region)', '')
    dax = dax.replace('REMOVEFILTERS(dim_source_region)', 'REMOVEFILTERS(fact_source_location[region_group])')
    dax = dax.replace('FILTER(VALUES(mart_course_hours[hours_bucket]),',
                      'FILTER(CALCULATETABLE(VALUES(fact_course_profile[hours_bucket]), '
                      'fact_course_profile[row_kind] = "hours"),')
    # Isolate each subtotal from the sibling grain's slicers. In particular
    # skill filters cannot narrow the job denominator, and a country filter
    # does not identify the source region of a posting.
    for source, (kind, old, new) in STACK.items():
        table = TARGET[source]
        token = f'{source}[{old}]'
        extra = {
            'role': ['dim_skill', 'fact_source_role[skill_id]'],
            'region': ['dim_country', 'fact_source_location[country_method]',
                       'fact_source_location[unresolved_reason]', 'fact_source_location[country_iso2]'],
            'method': ['dim_country', 'fact_source_location[region_group]',
                       'fact_source_location[country_iso2]', 'fact_source_location[source_kind]'],
            'level': ['fact_course_profile[hours_bucket]', 'fact_course_profile[hours_order]'],
            'hours': ['fact_course_profile[level]']
        }.get(kind, [])
        if extra and token in dax:
            total = f'SUM({table}[{new}])'
            filters = ', '.join(f'REMOVEFILTERS({col})' for col in extra)
            dax = dax.replace(f'SUM({token})', f'CALCULATE({total}, {filters})')
        dax = dax.replace(token, f'{table}[{new}]')
    if name == 'Source Skill Signature Jobs':
        dax = dax.replace(
            "'Date'[Date] = _asof", "'Date'[Date] = _asof, " 'fact_source_role[row_kind] = "skill"')
    if name == 'Runs Not Comparable':
        dax = dax.replace('skill_daily[run_quality] <> "full"',
                          'skill_daily[run_quality] <> "full", fact_skill_daily[has_daily] = 1')
    return names(dax)
