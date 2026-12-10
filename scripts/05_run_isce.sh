#!/usr/bin/env bash
# =====================================================================
# STEP 8 (PROCEDURE.md), part 2 - Execute all ISCE2 run files in order, with a log per step.
#           Stops at the first failing step so you can fix and resume.
# =====================================================================
# Usage: bash scripts/05_run_isce.sh A087 [FIRST_STEP_NUMBER]
#   e.g. resume from step 10:   bash scripts/05_run_isce.sh A087 10
set -uo pipefail
TRK=$1; FIRST=${2:-1}
WORK="$(pwd)/processing/${TRK}"
cd "$WORK"; mkdir -p logs

for f in $(ls run_files/run_* | sort -V); do
  n=$(basename "$f" | cut -d_ -f2 | sed 's/^0*//')
  [ "$n" -lt "$FIRST" ] && continue
  echo "=== $(date '+%F %T')  $(basename $f)"
  if ! bash "$f" > "logs/$(basename $f).log" 2>&1; then
     echo "!!! FAILED: $(basename $f)  -> see $WORK/logs/$(basename $f).log"
     tail -n 30 "logs/$(basename $f).log"
     exit 1
  fi
done
echo ">>> ALL ISCE STEPS DONE. Interferograms in $WORK/merged/interferograms/"
ls merged/interferograms | head
