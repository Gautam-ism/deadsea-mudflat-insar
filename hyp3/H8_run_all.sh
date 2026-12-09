#!/usr/bin/env bash
# =====================================================================
# H8 (v2.1) - Reprocess both tracks with the v2 corrections, run the tests, and check that v1 is untouched.
# Run from the project root, in a normal terminal (not tmux), one line at a time:
#
#   conda activate deadsea-hyp3
#   bash hyp3/H8_run_all.sh                    # everything (processing + analysis)
#   STAGE=process bash hyp3/H8_run_all.sh      # only the MintPy variants + figures
#   STAGE=analyse bash hyp3/H8_run_all.sh      # only steps 10/14/13/15/11 (e.g. after changing REF_AREA)
#
# Before the first run:  bash hyp3/H9_protect_v1.sh snapshot   then   bash hyp3/H9_protect_v1.sh lock
#
# Variants (each in mintpy_hyp3/<TRK>_<TAG>/, figures in results/<TRK>_<TAG>/):
#   v2          main: height-correlation tropo, far-inland ramp, bridging+phase closure, max 48 days, bootstrap
#   v2_notropo  control: same without atmospheric correction
#   v2_dt12     network test: pairs up to 12 days       (both tracks)
#   v2_dt24     network test: pairs up to 24 days       (A087 only: D021 has no pairs over 24 days, so its v2 IS dt24)
# Dates: each track keeps the window of its v1 template (A087 from 12 Dec, D021 from 14 Dec 2025) unless
# START_A / START_D are given. All analysis outputs go to results/v2/; v1 folders are only read.
# =====================================================================
set -uo pipefail
ASC=${ASC:-A087}; DESC=${DESC:-D021}; STAGE=${STAGE:-all}
START_A=${START_A:-}; START_D=${START_D:-}
UNW=${UNW:-bridging+phase_closure}
REF_AREA=${REF_AREA:-"31.776:31.784,35.515:35.528"}   # firm-ground cluster around the v1 reference; revisit after 14
MAX_LON=${MAX_LON:-35.555}                           # west of the Jordan channel until the step there is explained
OUT=results/v2; LOGS=$OUT/logs
[ "${CONDA_DEFAULT_ENV:-}" = "deadsea-hyp3" ] || { echo "STOP: conda activate deadsea-hyp3"; exit 1; }
[ -d hyp3 ] && [ -d mintpy_hyp3 ] || { echo "STOP: run from the project root"; exit 1; }
[ -f protect/v1_checksums.sha256 ] || { echo "STOP: first run   bash hyp3/H9_protect_v1.sh snapshot   (then lock)"; exit 1; }
mkdir -p "$OUT" "$LOGS"
STATUS="$OUT/variant_status.txt"
echo ">>> $(date '+%F %T') H8 start, STAGE=$STAGE"
bash hyp3/H9_protect_v1.sh status

run_variant() {   # TRK TAG [VAR=value ...]  -> H7 with those settings, log, status line; returns H7's status
  local trk=$1 tag=$2; shift 2
  local log="$LOGS/${trk}_${tag}.log" st
  echo ">>> $(date '+%T') H7 $trk $tag $*"
  env "$@" UNW="$UNW" bash hyp3/H7_reprocess.sh "$trk" "$tag" 2>&1 | tee "$log" | grep -E "^>>>|STOP|FAILED|rerun"
  st=${PIPESTATUS[0]}
  if [ "$st" -eq 0 ]; then
    bash hyp3/H5_figures.sh "${trk}_$tag" > "$LOGS/${trk}_${tag}_H5.log" 2>&1
    echo "${trk}_$tag OK" >> "$STATUS"
  else
    echo "${trk}_$tag FAILED (see $log)" >> "$STATUS"
  fi
  return "$st"
}
ok() { grep -qx "$1 OK" "$STATUS" 2>/dev/null; }

# ------------------------------------------------------------------ 1) processing
if [ "$STAGE" = all ] || [ "$STAGE" = process ]; then
  : > "$STATUS"
  need=$(( $(du -sk "mintpy_hyp3/$ASC/inputs" | cut -f1) * 4 + $(du -sk "mintpy_hyp3/$DESC/inputs" | cut -f1) * 3 ))
  free=$(df -Pk . | awk 'NR==2 {print $4}')
  echo ">>> disk: variants need about $((need / 1048576 + 1)) GB, free $((free / 1048576)) GB"
  [ "$free" -gt "$need" ] || { echo "STOP: not enough free disk space"; exit 1; }

  # main variants first; everything else depends on them
  run_variant "$ASC" v2 ${START_A:+START=$START_A} MAXDT=48 || { echo "STOP: main $ASC run failed. If it failed in the unwrapping step: UNW=bridging bash hyp3/H8_run_all.sh"; exit 1; }
  run_variant "$DESC" v2 ${START_D:+START=$START_D} MAXDT=48 || { echo "STOP: main $DESC run failed. If it failed in the unwrapping step: UNW=bridging bash hyp3/H8_run_all.sh"; exit 1; }

  # closure-phase bias mask (Zheng et al. 2022, MintPy closure_phase_bias.py), connection level 4 = 24 days,
  # run inside the v2 folders (their own copy of the stack); exported by H5 and summarised by 13
  for T in "$ASC" "$DESC"; do
    if (cd "mintpy_hyp3/${T}_v2" && closure_phase_bias.py -i inputs/ifgramStack.h5 --nl 4 -a mask > closure_mask.log 2>&1); then
      bash hyp3/H5_figures.sh "${T}_v2" > "$LOGS/${T}_v2_H5.log" 2>&1
      echo ">>> closure-phase mask made for ${T}_v2"
    else
      echo ">>> closure-phase mask not made for ${T}_v2 (see mintpy_hyp3/${T}_v2/closure_mask.log); continuing"
    fi
  done

  # controls and network test (a failure here does not stop the rest); controls use the fast uncertainty
  run_variant "$ASC"  v2_notropo ${START_A:+START=$START_A} MAXDT=48 TROPO=no UQ=residue
  run_variant "$DESC" v2_notropo ${START_D:+START=$START_D} MAXDT=48 TROPO=no UQ=residue
  run_variant "$ASC"  v2_dt12    ${START_A:+START=$START_A} MAXDT=12 UQ=residue
  run_variant "$DESC" v2_dt12    ${START_D:+START=$START_D} MAXDT=12 UQ=residue
  run_variant "$ASC"  v2_dt24    ${START_A:+START=$START_A} MAXDT=24 UQ=residue
  echo ">>> variant status:"; sed 's/^/    /' "$STATUS"
fi

# ------------------------------------------------------------------ 2) analysis
if [ "$STAGE" = all ] || [ "$STAGE" = analyse ]; then
  ok "${ASC}_v2" && ok "${DESC}_v2" || { echo "STOP: the main v2 runs are missing (run STAGE=process first)"; exit 1; }
  P=$OUT/profiles
  AFTER=$(grep -E "^mintpy.network.startDate" "mintpy_hyp3/${ASC}_v2/DeadSeaMudHyP3${ASC}_v2.txt" | tail -1 | sed 's/^[^=]*= *//; s/ .*//')
  [[ "$AFTER" =~ ^[0-9]{8}$ ]] || AFTER=""

  echo; echo "=== 10: reference candidates (results/v2/stable_candidates.json)"
  python scripts/10_find_stable.py --mintpy "mintpy_hyp3/${ASC}_v2" --max-lon "$MAX_LON" --top 8 \
         ${AFTER:+--after $AFTER} --out "$OUT/stable_candidates.json"
  echo; echo "=== 14: ramp and reference test (results/v2/reference_test/)"
  python scripts/14_reference_test.py --asc "${ASC}_v2" --desc "${DESC}_v2" --candidates "$OUT/stable_candidates.json" \
         --max-lon "$MAX_LON" --outdir "$OUT/reference_test"

  echo; echo "=== 13: shoreline profiles, point reference (v1 style) and area reference"
  python scripts/13_shoreline_profiles.py --asc "${ASC}_v2" --desc "${DESC}_v2" --max-lon "$MAX_LON" \
         --outdir "$P" --tag v2_point --save-lake "$OUT/lake.tif"
  python scripts/13_shoreline_profiles.py --asc "${ASC}_v2" --desc "${DESC}_v2" --max-lon "$MAX_LON" \
         --outdir "$P" --tag v2_area --lake "$OUT/lake.tif" --ref "$REF_AREA"

  echo; echo "=== 13 + 15: network-length and atmosphere tests (same lake mask and reference area for all)"
  prof() { python scripts/13_shoreline_profiles.py --asc "$1" --desc "$2" --max-lon "$MAX_LON" --outdir "$P" \
           --lake "$OUT/lake.tif" --ref "$REF_AREA" --tag "$3" > "$LOGS/13_$3.log" 2>&1 && echo "    $3 done"; }
  prof "${ASC}_v2" "${DESC}_v2" net_dt48
  ok "${ASC}_v2_dt24" && prof "${ASC}_v2_dt24" "${DESC}_v2" net_dt24
  ok "${ASC}_v2_dt12" && ok "${DESC}_v2_dt12" && prof "${ASC}_v2_dt12" "${DESC}_v2_dt12" net_dt12
  ok "${ASC}_v2_notropo" && ok "${DESC}_v2_notropo" && prof "${ASC}_v2_notropo" "${DESC}_v2_notropo" net_notropo
  python scripts/15_network_test.py --dir "$P" --base net_dt48 --compare net_dt12 net_dt24 net_notropo

  echo; echo "=== 11: slide vs reference area, v2 (results/${ASC}_v2/, results/${DESC}_v2/)"
  python scripts/11_velocity_summary.py --mintpy "mintpy_hyp3/${ASC}_v2" --tag "${ASC}_v2" --stable "$REF_AREA"
  python scripts/11_velocity_summary.py --mintpy "mintpy_hyp3/${DESC}_v2" --tag "${DESC}_v2" --stable "$REF_AREA"
fi

echo; echo "=== v1 check"
bash hyp3/H9_protect_v1.sh verify
echo ">>> $(date '+%F %T') H8 done. Send me: results/v2/logs/, results/v2/*.json, results/v2/reference_test/,"
echo "    results/v2/profiles/ and this terminal output (zip results/v2 and the results/*_v2* folders)."
