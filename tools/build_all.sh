#!/usr/bin/env bash
# Rebuild every built collection, then the icons, the root catalog and the gates.
# Builders download their own sources into sources/ (gitignored).
#
# One builder needs a credential: the two nz-linz-* collections read the LINZ
# Data Service, which refuses a keyless data request. Export LINZ_API_KEY
# before this script, or those two builders stop the run with a message
# naming the variable.
#
# The loop below runs the builders in file-name order, which puts every
# <source>-aerodromes builder before the <source>-runways builder that reads
# its GeoParquet (fr-ign, nz-linz). Keep that true when you add a pair.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-python}
# Order matters: OurAirports first (the national and derived builders join to it),
# derived products last.
ORDER=(airports runways navaids frequencies)
for id in "${ORDER[@]}"; do
  f="tools/collections/build_${id}.py"; [ -f "$f" ] && "$PY" "$f"
done
for f in tools/collections/build_*.py; do
  id=$(basename "$f" .py); id=${id#build_}
  [[ " ${ORDER[*]} " == *" $id "* ]] && continue
  [[ "$id" == derived-* || "$id" == airport-crosswalk || "$id" == source-gaps || "$id" == airport-access ]] && continue
  "$PY" "$f"
done
for id in airport-crosswalk source-gaps airport-access; do
  f="tools/collections/build_${id}.py"; [ -f "$f" ] && "$PY" "$f"
done
"$PY" tools/icons.py
"$PY" tools/make_catalog.py
"$PY" tests/run_all.py
