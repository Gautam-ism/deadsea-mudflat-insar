#!/usr/bin/env bash
# =====================================================================
# H9 - Protect the v1 results while v2 runs. Run from the project root (~/deadsea_insar).
#
#   bash hyp3/H9_protect_v1.sh snapshot   # record a checksum of every v1 file (once, before any v2 run)
#   bash hyp3/H9_protect_v1.sh lock       # make the v1 folders read-only: an accidental write fails
#   bash hyp3/H9_protect_v1.sh verify     # check that no v1 file changed (H8 runs this at the end)
#   bash hyp3/H9_protect_v1.sh status     # show what is protected and whether it is locked
#   bash hyp3/H9_protect_v1.sh unlock     # writable again (only when you really mean to change v1)
#
# v1 = mintpy_hyp3/A087, mintpy_hyp3/D021, results/A087, results/D021, results/A087_fullwinter,
#      results/D021_fullwinter and results/decomposition (whichever exist).
# This script never edits or deletes a v1 file: snapshot/verify only read them, lock/unlock only change
# the write permission. data_hyp3/ (the HyP3 products) is only read by v2 and is not hashed (too big).
# The Jharia environments and files are not touched.
# =====================================================================
set -uo pipefail
MODE=${1:-status}
V1_TRACKS=${V1_TRACKS:-"A087 D021"}
OUT=protect
SUMS="$OUT/v1_checksums.sha256"

[ -d hyp3 ] && [ -d mintpy_hyp3 ] || { echo "STOP: run from the project root (the folder that holds hyp3/ and mintpy_hyp3/)"; exit 1; }

paths=()
for t in $V1_TRACKS; do
  for p in "mintpy_hyp3/$t" "results/$t" "results/${t}_fullwinter"; do [ -d "$p" ] && paths+=("$p"); done
done
[ -d results/decomposition ] && paths+=("results/decomposition")
[ ${#paths[@]} -gt 0 ] || { echo "STOP: no v1 folders found"; exit 1; }

is_locked() { [ -z "$(find "${paths[@]}" -perm -u+w -print -quit 2>/dev/null)" ]; }

case "$MODE" in
  snapshot)
    mkdir -p "$OUT"
    if [ -f "$SUMS" ]; then
      echo "STOP: $SUMS already exists. Keep it as the baseline (run 'verify'); delete it only if you want a new one."
      exit 1
    fi
    echo ">>> v1 folders: ${paths[*]}"
    # links left by an earlier run of the first v2 H7 point INTO the v1 folders (H7 v2.1 removes them)
    links=$(find mintpy_hyp3 -mindepth 2 -maxdepth 2 -type l 2>/dev/null)
    if [ -n "$links" ]; then
      echo "   NOTE: links from an earlier v2 run (they will be removed by H7, the v1 files they point to stay):"
      find mintpy_hyp3 -mindepth 2 -maxdepth 2 -type l -printf "      %p -> %l\n"
    fi
    for t in $V1_TRACKS; do
      b="mintpy_hyp3/$t"
      if [ -f "$b/avgSpatialCoh.h5" ] && [ -f "$b/velocity.h5" ] && [ "$b/avgSpatialCoh.h5" -nt "$b/velocity.h5" ]; then
        echo "   NOTE: $b/avgSpatialCoh.h5 is newer than $b/velocity.h5: an earlier v2 run may have rewritten it"
        echo "         through a link. The v1 velocity is not affected; mention it to Claude."
      fi
    done
    find "${paths[@]}" -type f -print0 | sort -z | xargs -0 sha256sum > "$SUMS"
    printf "%s\n" "${paths[@]}" > "$OUT/v1_paths.txt"
    echo ">>> $(wc -l < "$SUMS") files recorded in $SUMS"
    ;;
  lock)
    [ -f "$SUMS" ] || { echo "STOP: run 'snapshot' first"; exit 1; }
    chmod -R a-w "${paths[@]}" && echo ">>> read-only now: ${paths[*]}"
    ;;
  unlock)
    chmod -R u+w "${paths[@]}" && echo ">>> writable again: ${paths[*]}"
    ;;
  verify)
    [ -f "$SUMS" ] || { echo "STOP: no baseline yet - run: bash hyp3/H9_protect_v1.sh snapshot"; exit 1; }
    bad=0
    if sha256sum --quiet -c "$SUMS" 2>/dev/null; then
      echo ">>> v1 unchanged: all $(wc -l < "$SUMS") recorded files match"
    else
      echo ">>> WARNING: the v1 files listed above changed or are missing"; bad=1
    fi
    # byte order for both lists (v2.1.1: the locale's sort order made comm warn "not in sorted order")
    new=$(LC_ALL=C comm -13 <(cut -c67- "$SUMS" | LC_ALL=C sort) <(find "${paths[@]}" -type f | LC_ALL=C sort))
    if [ -n "$new" ]; then echo ">>> WARNING: new files appeared in v1 folders:"; echo "$new" | sed 's/^/      /'; bad=1; fi
    is_locked && echo ">>> v1 folders are read-only" || echo ">>> note: v1 folders are writable (run 'lock' to protect them)"
    exit $bad
    ;;
  status)
    echo ">>> v1 folders: ${paths[*]}"
    [ -f "$SUMS" ] && echo ">>> baseline: $SUMS ($(wc -l < "$SUMS") files)" || echo ">>> no baseline yet (run 'snapshot')"
    is_locked && echo ">>> locked (read-only)" || echo ">>> not locked"
    ;;
  *) echo "usage: bash hyp3/H9_protect_v1.sh snapshot | lock | verify | status | unlock"; exit 1 ;;
esac
