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

TS=$(ls timeseries_demErr.h5 2>/dev/null || ls timeseries.h5)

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

echo ">>> Figures + GeoTIFFs in $RES"
echo ">>> Interactive time series (click slide vs stable pixels):"
echo "    cd mintpy_hyp3/$TRK && tsview.py $TS -m maskTempCoh.h5"
echo ">>> Save one point:  tsview.py $TS --lalo 31.760 35.535 --ref-lalo <stable lat> <stable lon> --save --nodisplay"
