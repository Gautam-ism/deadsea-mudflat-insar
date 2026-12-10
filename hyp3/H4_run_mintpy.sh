#!/usr/bin/env bash
# =====================================================================
# FAST TRACK F7/F8 - MintPy for one track of HyP3 products.
#
#   bash hyp3/H4_run_mintpy.sh A087 load      # load_data + modify_network only (enough for the coherence analysis)
#   bash hyp3/H4_run_mintpy.sh A087 full      # the whole smallbaselineApp run
#   bash hyp3/H4_run_mintpy.sh A087 reref     # after you set your stable reference point in the template
#
# Work folder: mintpy_hyp3/<TRK>/   (new folder; nothing of the Jharia project is touched)
# Run from the project root with:   conda activate deadsea-hyp3
# =====================================================================
set -euo pipefail
TRK=$1; MODE=${2:-full}
ROOT=$(pwd)
WORK="$ROOT/mintpy_hyp3/$TRK"
CFG="$WORK/DeadSeaMudHyP3${TRK}.txt"
mkdir -p "$WORK"

if [ "${CONDA_DEFAULT_ENV:-}" != "deadsea-hyp3" ]; then
  echo "STOP: activate the right env first:  conda activate deadsea-hyp3"; exit 1
fi

# create the template once (keep your later edits, e.g. the reference point)
if [ ! -f "$CFG" ]; then
  sed "s#__DATA__#$ROOT/data_hyp3/$TRK#g" "$ROOT/hyp3/DeadSeaMud_hyp3_template.txt" > "$CFG"
  echo ">>> template written: $CFG"
fi
cd "$WORK"

case "$MODE" in
  load)
    smallbaselineApp.py "$CFG" --dostep load_data
    smallbaselineApp.py "$CFG" --dostep modify_network
    echo ">>> Next: python scripts/07_coherence_analysis.py --mintpy mintpy_hyp3/$TRK --tag $TRK --stable \"S:N,W:E\""
    ;;
  full)
    smallbaselineApp.py "$CFG"
    echo ">>> Next: pick a stable reference point, edit mintpy.reference.lalo in $CFG, then run with 'reref'"
    ;;
  reref)
    smallbaselineApp.py "$CFG" --start reference_point
    ;;
  *) echo "MODE must be load | full | reref"; exit 1 ;;
esac
