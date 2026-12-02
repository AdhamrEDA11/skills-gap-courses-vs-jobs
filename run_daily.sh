#!/bin/sh
# One command: collect all sources, clean+enrich+gates+load, marts+exports, rebuild site.
set -e
cd "$(dirname "$0")"
python3 src/collect.py mit mitx msl fcc himf himm him him2 rem rema rok arb jobi
python3 src/clean_load.py
python3 src/marts.py
python3 src/build_site.py
python3 src/gate_report.py
rm -rf docs && cp -r site docs && touch docs/.nojekyll
