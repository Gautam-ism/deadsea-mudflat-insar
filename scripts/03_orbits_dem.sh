#!/usr/bin/env bash
# =====================================================================
# STEP 7 (PROCEDURE.md) - Precise orbits + Copernicus GLO-30 DEM (WGS84 ellipsoid heights, ISCE format)
# =====================================================================
# Usage: bash scripts/03_orbits_dem.sh A087
set -euo pipefail
source aoi/extents.txt          # gives DEM_BBOX
TRK=$1

# --- orbits (ASF public bucket; no login needed with --force-asf) ---
mkdir -p "data/${TRK}/orbits"
eof --search-path "data/${TRK}/SLC" --save-dir "data/${TRK}/orbits" --force-asf
echo ">>> orbits: $(ls data/${TRK}/orbits/*.EOF | wc -l) files"

# --- empty aux folder (needed as argument by stackSentinel; no AUX_CAL needed for modern S1 data) ---
mkdir -p data/aux

# --- DEM (one DEM shared by both tracks; only created once) ---
mkdir -p data/dem
if [ ! -f data/dem/elevation.dem ]; then
  ( cd data/dem && sardem --bbox $DEM_BBOX --data-source COP -isce -o elevation.dem )
fi
ls -lh data/dem/
# Expect: elevation.dem, elevation.dem.rsc, elevation.dem.xml, elevation.dem.vrt
