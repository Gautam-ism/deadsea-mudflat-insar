#!/usr/bin/env bash
# =====================================================================
# STEP 6 (PROCEDURE.md) - Download only the bursts over the AOI and assemble them into SAFE files
#          (ASF burst2stack). Needs ~/.netrc with your NASA Earthdata login.
# =====================================================================
# Usage:   bash scripts/02_download_bursts.sh <REL_ORBIT> <ASC|DSC> <START YYYY-MM-DD> <END YYYY-MM-DD>
# Example: bash scripts/02_download_bursts.sh 87 ASC 2025-11-01 2026-04-30
set -euo pipefail
source aoi/extents.txt               # gives BURST_EXTENT

RELORB=$1; DIR=$2; START=$3; END=$4
TRK=$(printf "%s%03d" "${DIR:0:1}" "$RELORB")      # e.g. A087 / D021
OUT="data/${TRK}/SLC"
mkdir -p "$OUT"

echo ">>> Track $TRK  $START -> $END  extent: $BURST_EXTENT  -> $OUT"
burst2stack --rel-orbit "$RELORB" \
            --start-date "$START" --end-date "$END" \
            --extent $BURST_EXTENT \
            --pols VV \
            --output-dir "$OUT"

echo ">>> Done. SAFE folders:"
ls -1d "$OUT"/*.SAFE | wc -l
du -sh "$OUT"
# If stackSentinel.py later says it finds no SLCs, zip each SAFE:
#   cd $OUT && for s in *.SAFE; do zip -qr "${s%.SAFE}.zip" "$s"; done
