#!/usr/bin/env bash
# =====================================================================
# STEP 12 (PROCEDURE.md) - Standard MintPy figures + exports for the report
# Run from processing/<TRK>/mintpy  after smallbaselineApp.py finished.
# Usage: bash ../../../scripts/09_mintpy_figures.sh A087
# =====================================================================
set -euo pipefail
TRK=$1
mkdir -p ../../../results/$TRK

# Network and coherence matrix (shows which pairs were kept / dropped)
plot_network.py inputs/ifgramStack.h5 --nodisplay
plot_coherence_matrix.py inputs/ifgramStack.h5 --save --nodisplay || true

# A few interferograms (wrapped phase) - pick dry vs rainy pairs from coherence_pairs.csv
view.py inputs/ifgramStack.h5 'unwrapPhase-*' --nodisplay --save -o ../../../results/$TRK/unw_all.png || true

# Velocity map (geocoded), masked by temporal coherence
view.py geo/geo_velocity.h5 velocity -m geo/geo_maskTempCoh.h5 --nodisplay --save \
        -o ../../../results/$TRK/velocity.png -u mm -v -50 50 || \
view.py geo/geo_velocity.h5 velocity --nodisplay --save -o ../../../results/$TRK/velocity.png -u mm

# Temporal coherence (quality of every pixel's time series)
view.py temporalCoherence.h5 --nodisplay --save -o ../../../results/$TRK/temporalCoherence.png

# Export for Google Earth (overlay on your polygon) and QGIS
save_kmz.py geo/geo_velocity.h5 -o ../../../results/$TRK/velocity_${TRK}.kmz || true
save_gdal.py geo/geo_velocity.h5 -d velocity -o ../../../results/$TRK/velocity_${TRK}.tif || true

echo ">>> Interactive time-series viewer (click points on slide vs stable ground):"
echo "    tsview.py geo/geo_timeseries*.h5 -m geo/geo_maskTempCoh.h5"
echo ">>> Point time series to PNG, e.g.:"
echo "    tsview.py geo/geo_timeseries*.h5 --lalo 31.760 35.535 --ref-lalo <stable lat> <stable lon> --save --nodisplay"
