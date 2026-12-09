#!/usr/bin/env bash
# =====================================================================
# FAST TRACK F1 - Create ONE new, isolated environment for the Dead Sea assignment.
#
# Jharia protection rules built into this script:
#   * uses your EXISTING Miniforge (~/tools/miniforge); never installs a second conda
#   * never runs `conda init`, never edits ~/.bashrc, never changes `conda config`
#   * refuses to run if the environment name already exists
#   * installs ONLY into the new env (-n deadsea-hyp3); jharia-* envs are not touched
#
# Usage:   bash hyp3/H0_create_env.sh
# =====================================================================
set -euo pipefail
ENV=deadsea-hyp3

# 1. find the existing conda installation (do NOT install a new one)
CONDA_BASE=""
if command -v conda >/dev/null 2>&1; then
  CONDA_BASE=$(conda info --base 2>/dev/null || true)
fi
if [ -z "$CONDA_BASE" ] && [ -x "$HOME/tools/miniforge/bin/conda" ]; then
  CONDA_BASE="$HOME/tools/miniforge"
fi
if [ -z "$CONDA_BASE" ]; then
  echo "STOP: no existing conda found. Do not install a new one; check ~/tools/miniforge first."
  exit 1
fi
CONDA="$CONDA_BASE/bin/conda"
MAMBA="$CONDA_BASE/bin/mamba"; [ -x "$MAMBA" ] || MAMBA="$CONDA"
echo ">>> Using existing conda at: $CONDA_BASE"

# 2. refuse to overwrite anything
if "$CONDA" env list | awk '{print $1}' | grep -qx "$ENV"; then
  echo "STOP: environment '$ENV' already exists. Nothing changed."
  exit 1
fi

# 3. create the new env (conda-forge only, like the Jharia setup)
"$MAMBA" create -y -n "$ENV" -c conda-forge --override-channels \
  python=3.11 mintpy hyp3_sdk asf_search gdal pyproj utm shapely \
  h5py numpy pandas matplotlib requests

# 4. smoke test (runs inside the new env only)
"$CONDA" run -n "$ENV" python -c "import mintpy, hyp3_sdk, asf_search, osgeo, pyproj, shapely; \
print('mintpy', mintpy.__version__, '| hyp3_sdk', hyp3_sdk.__version__, '| asf_search', asf_search.__version__)"
"$CONDA" run -n "$ENV" smallbaselineApp.py -h >/dev/null && echo "smallbaselineApp.py: PASS"

echo
echo ">>> Done. Activate with:   conda activate $ENV"
echo ">>> Jharia environments were not modified. Check any time with:  conda env list"
