#!/usr/bin/env bash
# Refresh site data from the suite and zip the static site for a later Netlify deploy (drag-and-drop or CLI).
set -euo pipefail
SUITE="$(cd "$(dirname "$0")/.." && pwd)"
cd "$SUITE"
PYTHONDONTWRITEBYTECODE=1 python3 scripts/build_site_data.py
rm -f glamsterdam-suite-site.zip
python3 -c "import shutil; shutil.make_archive('glamsterdam-suite-site', 'zip', 'site')"
echo "wrote $SUITE/glamsterdam-suite-site.zip ($(du -h glamsterdam-suite-site.zip | cut -f1))"
