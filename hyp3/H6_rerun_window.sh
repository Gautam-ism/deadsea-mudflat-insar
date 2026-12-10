#!/usr/bin/env bash
# =====================================================================
# FAST TRACK F8c - Re-run MintPy for one track on the window AFTER the 11 Dec 2025 rain event,
# with unwrapping-error correction (bridging) and a lake mask. Everything in one command.
#
#   bash hyp3/H6_rerun_window.sh A087 20251212
#   bash hyp3/H6_rerun_window.sh D021 20251214
#
# Why: in every pair spanning 6-12 Dec (A087) / 8-14 Dec (D021) the reference area lost coherence and
# SNAPHU split the scene into separate pieces -> 2*pi jumps between pieces (2.8 cm) that show up as
# sharp-edged, track-inconsistent velocity patterns. Starting after that event keeps the reference linked
# in all remaining pairs, so MintPy's bridging correction can join the pieces.
# Earlier full-winter results are kept in results/<TRK>_fullwinter/. If bridging fails, the script
# re-runs without it and says so.
# =====================================================================
set -uo pipefail
TRK=$1; START=$2
ROOT=$(pwd); W="$ROOT/mintpy_hyp3/$TRK"; CFG="$W/DeadSeaMudHyP3$TRK.txt"
STABLE="31.7775:31.7795,35.5225:35.5245"
[ "${CONDA_DEFAULT_ENV:-}" = "deadsea-hyp3" ] || { echo "STOP: conda activate deadsea-hyp3"; exit 1; }
[ -f "$CFG" ] || { echo "STOP: $CFG not found (run H4 ... load first)"; exit 1; }

set_key() {   # set or replace one template line
  if grep -q "^$1 " "$CFG"; then sed -i "s|^$1 .*|$1 = $2|" "$CFG"; else echo "$1 = $2" >> "$CFG"; fi
}
clean() { rm -f "$W"/timeseries*.h5 "$W"/velocity.h5 "$W"/temporalCoherence.h5 "$W"/numInvIfgram.h5 \
                "$W"/maskTempCoh.h5 "$W"/demErr.h5 "$W"/reference_date.txt; }

# 1) keep the full-winter results for comparison
mkdir -p "results/${TRK}_fullwinter"
cp -n results/$TRK/velocity* results/$TRK/ts_slide* "results/${TRK}_fullwinter/" 2>/dev/null || true

# 2) lake mask (1 = land): average coherence >= 0.4
(cd "$W" && generate_mask.py avgSpatialCoh.h5 -m 0.4 -o waterMask.h5 > /dev/null) && echo ">>> waterMask.h5 written"

# 3) template: time window + bridging
set_key mintpy.network.startDate "$START"
set_key mintpy.unwrapError.method bridging
set_key mintpy.unwrapError.waterMaskFile waterMask.h5
set_key mintpy.unwrapError.connCompMinArea 500
echo ">>> template now contains:"; grep -E "startDate|unwrapError|reference\.(lalo|maskFile)" "$CFG"

# 4) run MintPy (log to file), fall back to no bridging if it fails
clean
if bash hyp3/H4_run_mintpy.sh "$TRK" full > "$W/run_window.log" 2>&1; then
  echo ">>> MintPy finished WITH bridging"
else
  echo ">>> bridging failed (see $W/run_window.log); re-running WITHOUT bridging"
  grep -m3 -E "Error|error" "$W/run_window.log"
  set_key mintpy.unwrapError.method no
  clean
  bash hyp3/H4_run_mintpy.sh "$TRK" full > "$W/run_window_nobridge.log" 2>&1 && echo ">>> MintPy finished without bridging"
fi
grep -E "number of interferograms to keep|use dataset|number of reliable pixels|input reference date" "$W"/run_window*.log | tail -5

# 5) figures + numbers
bash hyp3/H5_figures.sh "$TRK" > /dev/null 2>&1 && echo ">>> figures in results/$TRK"
python scripts/11_velocity_summary.py --mintpy "mintpy_hyp3/$TRK" --tag "$TRK" --stable "$STABLE"
