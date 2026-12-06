from pathlib import Path

R = Path('/home/sandbox/mainwt')


def sub(path, old, new, count=1):
    p = R / path
    s = p.read_text(encoding='utf-8')
    assert s.count(old) == count, (path, s.count(old), old[:100])
    p.write_text(s.replace(old, new), encoding='utf-8')
    print('patched', path)


# ---------- 9. aggregates rebuild whenever a document changes ----------
sub('pipeline/build_docs.py',
    """AGGREGATES=('Skills-Gap-Project-Docs.pdf','Analysis-and-Design.pdf')   # every document in one file: built weekly, not daily""",
    """AGGREGATES=('Skills-Gap-Project-Docs.pdf','Analysis-and-Design.pdf')   # every document in one file, rebuilt whenever a document changes""")
sub('pipeline/build_docs.py',
    """def aggregates_due(today=None):
    \"\"\"True on a day the aggregates are rebuilt: Monday in UTC, or any run of a manual dispatch, which sets
    DOCS_AGGREGATES=now. On other days they keep the copy built on the last Monday: each one embeds every document, so
    rebuilding them on a weekday costs 6.4 MB for a page edit that is already published as its own PDF.\"\"\"
    return os.environ.get('DOCS_AGGREGATES')=='now' or (today or utc_today()).weekday()==0
""",
    "")
sub('pipeline/build_docs.py',
    """def aggregate_plan(name,pdf,keyword,force=False,today=None,record_path=None):
    \"\"\"('build'|'refresh'|'keep', why) for one aggregate PDF. One rule, used by both builders and by check_pdfs, so a
    skip and a pass cannot disagree. build: write the PDF and its record. refresh: the PDF already carries the current
    keyword, so only the record's date moves. keep: leave both alone until the next Monday.\"\"\"
    day=today or utc_today(); pdf=Path(pdf)
    if force: return 'build','forced'
    if not pdf.exists(): return 'build','no PDF yet'
    rec=aggregate_records(record_path).get(name)
    if not rec: return 'build','no build record yet'
    if not has_keyword(pdf,rec.get('keyword','')): return 'build','the PDF is not the file its record describes'
    try: age=(day-date.fromisoformat(rec['built_on'])).days
    except (KeyError,ValueError): return 'build','the record has no readable build date'
    if age>=7: return 'build',f'last built {age} days ago on {rec["built_on"]}'
    if has_keyword(pdf,keyword): return 'refresh','already built from the current documents'
    if aggregates_due(day): return 'build','a weekly build is due'
    return 'keep',f'kept from the {rec["built_on"]} build, next rebuilt on Monday'""",
    """def aggregate_plan(name,pdf,keyword,force=False,today=None,record_path=None):
    \"\"\"('build'|'refresh', why) for one aggregate PDF. One rule, used by both builders and by check_pdfs, so a skip and
    a pass cannot disagree. build: write the PDF and its record. refresh: the PDF already carries the current keyword, so
    only the record's date moves. The day is not part of the rule: an aggregate is rebuilt the first run after any
    document inside it changes, so a weekday edit is published in the bundle the same day instead of waiting for Monday.\"\"\"
    pdf=Path(pdf)
    if force: return 'build','forced'
    if not pdf.exists(): return 'build','no PDF yet'
    rec=aggregate_records(record_path).get(name)
    if not rec: return 'build','no build record yet'
    if not has_keyword(pdf,rec.get('keyword','')): return 'build','the PDF is not the file its record describes'
    if has_keyword(pdf,keyword): return 'refresh','already built from the current documents'
    return 'build','a document changed since the last build'""")

sub('pipeline/check_pdfs.py',
    """The two aggregates embed every document, so they are built once a week, on Monday, and on a manual dispatch (see
aggregates_due in build_docs.py). This check follows the same rule, from the same functions, so a skip and a pass cannot
disagree:
  a weekday run  accepts the copy built on the last Monday, provided docs/pdf/aggregates.json says which keyword that PDF
                 carries and when it was built, the PDF really carries that keyword, and the record is at most 7 days old
  a Monday run   requires every current document hash to be inside the aggregate, so a stale aggregate is never accepted
                 on the day it is due (a manual dispatch counts as a build day too)""",
    """The two aggregates embed every document, so they are rebuilt by the first run after any document inside them changes
(see aggregate_plan in build_docs.py). This check follows the same rule, from the same functions, so a skip and a pass
cannot disagree: every current document hash must be inside the aggregate, and docs/pdf/aggregates.json must say which
keyword the PDF carries and the PDF must really carry it.""")
sub('pipeline/check_pdfs.py',
    """    if not B.has_keyword(pdf,rec.get('keyword','')):return 'is not the file its build record describes'
    if B.aggregates_due(day):
        hashes=[doc_hash(B.DOCS_DIR/m) for m in BUNDLES[name]]
        missing=[h for h in hashes if not B.has_keyword(pdf,h)]
        if missing:return f'was not rebuilt for today: {len(missing)} of {len(hashes)} document hash(es) are not in it, and today is a build day'
        return None
    try:age=(day-date.fromisoformat(rec['built_on'])).days
    except (KeyError,ValueError):return 'has a build record with no readable date'
    if age>7:return f'was last built on {rec["built_on"]}, {age} days ago: the weekly build has been missed'
    return None""",
    """    if not B.has_keyword(pdf,rec.get('keyword','')):return 'is not the file its build record describes'
    hashes=[doc_hash(B.DOCS_DIR/m) for m in BUNDLES[name]]
    missing=[h for h in hashes if not B.has_keyword(pdf,h)]
    if missing:return f'was not rebuilt after a document changed: {len(missing)} of {len(hashes)} document hash(es) are not in it'
    return None""")

# ---------- 8. docs.yml commits the PDFs it builds ----------
sub('.github/workflows/docs.yml',
    """# Builds every document PDF from the markdown on a clean machine, to prove the build works outside the developer's box.
# It does not commit: the PDFs are committed by the daily refresh (daily.yml) and by hand after a docs edit.""",
    """# Builds every document PDF from the markdown on a clean machine, to prove the build works outside the developer's box,
# and commits them, so a docs edit is published without anyone running the builder or waiting for the daily refresh.
# It commits docs/pdf only: the markdown and the assets are the inputs, and committing those here would retrigger this
# workflow on its own push.""")
sub('.github/workflows/docs.yml',
    """permissions:
  contents: read""",
    """permissions:
  contents: write""")
sub('.github/workflows/docs.yml',
    """          print(f'{len(docs)} documents checked, bundle {bundle.stat().st_size // 1024 if bundle.exists() else 0} KB')
          if bad:
              print('\\n'.join(bad)); sys.exit(1)
          PY""",
    """          print(f'{len(docs)} documents checked, bundle {bundle.stat().st_size // 1024 if bundle.exists() else 0} KB')
          if bad:
              print('\\n'.join(bad)); sys.exit(1)
          PY
      - name: Commit the PDFs
        run: |
          git config user.name "docs-pdf"
          git config user.email "actions@users.noreply.github.com"
          git add docs/pdf
          if git diff --cached --quiet; then echo "no PDF changed"; exit 0; fi
          git commit -m "Docs PDFs $(date -u +%F)"
          for i in 1 2 3; do
            git pull --rebase --autostash origin main && git push origin HEAD:main && exit 0
            echo "push attempt $i failed, retrying"; git rebase --abort 2>/dev/null || true; sleep $((i*10))
          done
          echo "the PDFs could not be pushed after 3 attempts"; exit 1""")

# ---------- 10. the store load stops being silent ----------
sub('.github/workflows/daily.yml',
    """      - name: Job store (Neon), append the day's postings, skipped when the secret is absent
        if: steps.pipeline.outputs.skipped != 'true'
        continue-on-error: true
        env:
          NEON_DATABASE_URL: ${{ secrets.NEON_DATABASE_URL }}
          RUN_DATE: ${{ steps.pipeline.outputs.run_date }}   # the day the pipeline fixed, not the clock at this step
        run: |
          python pipeline/job_snapshot.py
          python pipeline/job_store_load.py""",
    """      - name: Job store (Neon), append the day's postings
        # No continue-on-error: a load that fails or lands nothing must turn the run red. The loader asserts afterwards
        # that the day is in the store ledger and that job_current holds one open row per job.
        if: steps.pipeline.outputs.skipped != 'true'
        env:
          NEON_DATABASE_URL: ${{ secrets.NEON_DATABASE_URL }}
          RUN_DATE: ${{ steps.pipeline.outputs.run_date }}   # the day the pipeline fixed, not the clock at this step
        run: |
          if [ -z "$NEON_DATABASE_URL" ]; then
            echo "NEON_DATABASE_URL is not set, so the day's postings would not reach the job store"; exit 1
          fi
          python pipeline/job_snapshot.py
          python pipeline/job_store_load.py""")
sub('.github/workflows/daily.yml',
    """    env:
      MSSQL_SA_PASSWORD: ${{ secrets.MSSQL_SA_PASSWORD }}
      # A manual dispatch rebuilds the two aggregate PDFs; every other day they are built only on Monday, so a
      # weekday run publishes a page change as its own PDF without another 6.4 MB of aggregates.
      DOCS_AGGREGATES: ${{ github.event_name == 'workflow_dispatch' && 'now' || 'auto' }}""",
    """    env:
      MSSQL_SA_PASSWORD: ${{ secrets.MSSQL_SA_PASSWORD }}""")

# ---------- 10b. the loader verifies what it loaded ----------
sub('pipeline/job_store_load.py',
    """def report(conn):""",
    """def verify(conn, duck, src, run):
    \"\"\"What the load says has to be what the store holds: the ledger row for the day, and one open posting per job.\"\"\"
    row = conn.execute("select rows from job_store.job_load_run where run_date = %s", (run,)).fetchone()
    if not row:
        print(f'FAILED: the store has no ledger row for {run} after the load')
        return 1
    in_parquet, jobs = duck.execute(f"select count(*), count(distinct job_key) from read_parquet('{src}')").fetchone()
    live = conn.execute("select count(*) from job_store.job_current").fetchone()[0]
    if row[0] != in_parquet:
        print(f'FAILED: the ledger records {row[0]:,} postings for {run} but the day\\'s parquet holds {in_parquet:,}')
        return 1
    if live != jobs:
        print(f'FAILED: {live:,} open postings in the store, but {run} holds {jobs:,} distinct job(s)')
        return 1
    print(f'verified: {run} has {in_parquet:,} postings in the store ledger, {live:,} open in job_current')
    return 0


def report(conn):""")
sub('pipeline/job_store_load.py',
    """            return load(conn, duck.connect(), src, run, o.force)""",
    """            rc = load(conn, duck.connect(), src, run, o.force)
            if rc:
                return rc
            return verify(conn, duck.connect(), src, run)""")
print('all patches applied')
