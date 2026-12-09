#!/usr/bin/env bash
# =====================================================================
# FAST TRACK F8 - Figures and GeoTIFF exports for the report (one track).
#   bash hyp3/H5_figures.sh A087
# Run from the project root with the deadsea-hyp3 env active, after H4_run_mintpy.sh ... full
# =====================================================================
set -uo pipefail
TRK=$1
ROOT=$(pwd)
RES="$ROOT/results/$TRK"
mkdir -p "$RES"
cd "$ROOT/mintpy_hyp3/$TRK"

# the final corrected time series: timeseries_demErr.h5 in v1, timeseries_tropHgt_ramp_demErr.h5 (or similar)
# in v2 variants. v2.1 fix: the old line fell back to the UNcorrected timeseries.h5 for v2 variants.
TS=$(ls -t timeseries*_demErr.h5 2>/dev/null | head -1)
[ -n "$TS" ] || TS=timeseries.h5
echo ">>> time series file: $TS"

plot_network.py inputs/ifgramStack.h5 --nodisplay && mv -f network.pdf coherenceHistory.pdf coherenceMatrix.pdf "$RES"/ 2>/dev/null
view.py avgSpatialCoh.h5 --nodisplay --save -o "$RES/avgSpatialCoh.png"
view.py temporalCoherence.h5 --nodisplay --save -o "$RES/temporalCoherence.png"
view.py velocity.h5 velocity -m maskTempCoh.h5 -u mm -v -50 50 --nodisplay --save -o "$RES/velocity_masked.png"
view.py velocity.h5 velocity -u mm -v -50 50 --nodisplay --save -o "$RES/velocity_unmasked.png"
view.py "$TS" -u cm --nodisplay --save -o "$RES/timeseries_all_dates.png"

# GeoTIFFs (UTM) for QGIS: overlay with aoi/mud_aoi.geojson
save_gdal.py velocity.h5 -d velocity -o "$RES/velocity_${TRK}.tif"
save_gdal.py temporalCoherence.h5 -o "$RES/temporalCoherence_${TRK}.tif"
save_gdal.py maskTempCoh.h5 -o "$RES/maskTempCoh_${TRK}.tif"
# v2.1: per-pixel velocity uncertainty (written by MintPy when timeFunc.uncertaintyQuantification is set)
if python -c "import h5py, sys; sys.exit(0 if 'velocityStd' in h5py.File('velocity.h5', 'r') else 1)" 2>/dev/null; then
  save_gdal.py velocity.h5 -d velocityStd -o "$RES/velocityStd_${TRK}.tif"
fi
# v2.1: closure-phase mask, if 15/H8 made one in this folder (0 = pixel prone to closure-phase bias)
[ -f maskClosurePhase.h5 ] && save_gdal.py maskClosurePhase.h5 -o "$RES/maskClosurePhase_${TRK}.tif"

echo ">>> Figures + GeoTIFFs in $RES"
echo ">>> Interactive time series (click slide vs stable pixels):"
echo "    cd mintpy_hyp3/$TRK && tsview.py $TS -m maskTempCoh.h5"
echo ">>> Save one point:  tsview.py $TS --lalo 31.760 35.535 --ref-lalo <stable lat> <stable lon> --save --nodisplay"
