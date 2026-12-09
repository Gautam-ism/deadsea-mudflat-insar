#!/usr/bin/env bash
# =====================================================================
# ROUTE B (local ISCE2, PROCEDURE.md Step 2) - separate env for the Dead Sea local processing.
# Only needed if you later process locally; the fast track (HyP3) uses hyp3/H0_create_env.sh instead.
#
# Jharia protection rules:
#   * uses the EXISTING Miniforge (~/tools/miniforge); never installs a second conda
#   * never runs `conda init`, never edits ~/.bashrc, never changes `conda config`
#   * refuses to run if the env already exists; installs only into -n deadsea-isce
#   * ISCE2 paths are set by an activation script INSIDE the new env (same pattern as jharia-insar)
# Usage:  bash scripts/00_environment.sh
# =====================================================================
set -euo pipefail
ENV=deadsea-isce

CONDA_BASE=""
command -v conda >/dev/null 2>&1 && CONDA_BASE=$(conda info --base 2>/dev/null || true)
[ -z "$CONDA_BASE" ] && [ -x "$HOME/tools/miniforge/bin/conda" ] && CONDA_BASE="$HOME/tools/miniforge"
[ -z "$CONDA_BASE" ] && { echo "STOP: no existing conda found; do not install a new one."; exit 1; }
CONDA="$CONDA_BASE/bin/conda"; MAMBA="$CONDA_BASE/bin/mamba"; [ -x "$MAMBA" ] || MAMBA="$CONDA"

if "$CONDA" env list | awk '{print $1}' | grep -qx "$ENV"; then
  echo "STOP: env '$ENV' already exists. Nothing changed."; exit 1
fi

"$MAMBA" create -y -n "$ENV" -c conda-forge --override-channels \
  python=3.11 isce2 mintpy gdal asf_search burst2safe sentineleof sardem pyproj utm \
  h5py numpy pandas matplotlib requests shapely

PREFIX="$CONDA_BASE/envs/$ENV"
mkdir -p "$PREFIX/etc/conda/activate.d"
cat > "$PREFIX/etc/conda/activate.d/deadsea_isce2.sh" <<'EOF'
export ISCE_HOME="$CONDA_PREFIX/lib/python3.11/site-packages/isce"
export ISCE_STACK="$CONDA_PREFIX/share/isce2"
export PATH="$ISCE_HOME/applications:$ISCE_STACK/topsStack:$PATH"
EOF

"$CONDA" run -n "$ENV" python -c "import isce, mintpy; print('ISCE2 + MintPy import: PASS')"
echo ">>> Done. Activate with: conda activate $ENV   (jharia-* environments untouched)"
