#!/bin/sh
# One command: collect all sources, clean+enrich+gates+load, marts+exports, rebuild site.
set -e
cd "$(dirname "$0")"
python3 src/collect.py mit mitx msl fcc him rem rok arb jobi
python3 src/clean_load.py
python3 src/marts.py
python3 src/build_site.py
