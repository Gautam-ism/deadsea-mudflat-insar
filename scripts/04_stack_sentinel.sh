#!/usr/bin/env bash
# =====================================================================
# STEP 8 (PROCEDURE.md) - Configure the ISCE2 topsStack run files for one track
# =====================================================================
# Usage: bash scripts/04_stack_sentinel.sh A087 2025-11-01 2026-04-30 [REF_DATE_YYYYMMDD]
#   REF_DATE (optional): a dry-season date in the middle of the stack. If omitted ISCE picks the first date.
set -euo pipefail
source aoi/extents.txt          # gives ISCE_BBOX
TRK=$1; START=$2; STOP=$3; REF=${4:-}
ROOT=$(pwd)
WORK="$ROOT/processing/${TRK}"
mkdir -p "$WORK"; cd "$WORK"

REFOPT=""
[ -n "$REF" ] && REFOPT="-m $REF"

# Key choices (explain these in the report):
#  -b   small box around AOI + stable ground  -> fast, only needed pixels
#  -c 3 each date paired with its 3 nearest neighbours (6/12/18 days) -> short pairs survive decorrelation
#  -r 6 -z 2   6 range x 2 azimuth looks  (~22 m x 28 m ground pixels) -> keeps small slide features
#  -f 0.5      Goldstein filter strength (try 0.3 if fringes look over-smoothed)
#  -C NESD     enhanced spectral diversity coregistration (needs >=2 bursts)
#  -W interferogram  coregistered SLCs -> interferograms -> coherence -> unwrapping
stackSentinel.py \
  -s "$ROOT/data/${TRK}/SLC" \
  -o "$ROOT/data/${TRK}/orbits" \
  -a "$ROOT/data/aux" \
  -d "$ROOT/data/dem/elevation.dem" \
  -w "$WORK" \
  -b "$ISCE_BBOX" \
  --start_date "$START" --stop_date "$STOP" $REFOPT \
  -p vv -W interferogram -C NESD \
  -c 3 -r 6 -z 2 -f 0.5 \
  -u snaphu --num_proc 4

echo ">>> run files created:"
ls -1 "$WORK/run_files"
# If you only got ONE burst and NESD fails at run_04..run_08, re-run this script with  -C geometry  instead of -C NESD.
