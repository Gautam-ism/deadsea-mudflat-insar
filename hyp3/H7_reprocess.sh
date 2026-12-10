#!/usr/bin/env bash
# =====================================================================
# H7 (v2.1) - Re-run MintPy for one track as a named VARIANT in its own folder, with:
#   tropospheric correction, ramp removal fitted on far-inland land only, bridging + phase-closure
#   unwrapping correction, a maximum pair length, seasonal terms (>= 330 days) and velocity uncertainty.
#
#   bash hyp3/H7_reprocess.sh A087 v2                          # main variant
#   MAXDT=12 bash hyp3/H7_reprocess.sh A087 v2_dt12            # short-pair network (fading-signal test)
#   TROPO=no bash hyp3/H7_reprocess.sh A087 v2_notropo         # control: no atmospheric correction
#   TROPO=pyaps bash hyp3/H7_reprocess.sh A087 v2_era5         # ERA5 (needs an existing ~/.cdsapirc)
#   UNW=bridging bash hyp3/H7_reprocess.sh A087 v2             # if phase_closure fails
#   DERAMP=no bash hyp3/H7_reprocess.sh A087 v2_noramp         # control: no ramp removal
#   START=20251212 / END=... / REF_LALO="31.7780,35.5240" / STEP_DATE=20251211 / UQ=residue / BOOT=400
#
# The v1 folder mintpy_hyp3/<TRK>/ is ONLY READ. The variant lives in mintpy_hyp3/<TRK>_<TAG>/ with its own
# copies of inputs/, waterMask.h5 and avgSpatialCoh.h5 (copies, not links: MintPy rewrites avgSpatialCoh.h5
# and the stack, and a link would write through into v1).
#
# v2.1 fixes:  re-copies inputs/ when the v1 stack has changed (stale copy); makes the copies writable
# (works with v1 locked by H9); UNW variable (the method is no longer forced back each run); ramp mask also
# drops ground east of RAMP_MAX_LON (the Jordan-channel step); settings saved to variant_settings.txt.
# =====================================================================
set -uo pipefail
TRK=${1:-}; TAG=${2:-}
[ -n "$TRK" ] && [ -n "$TAG" ] || { echo "usage: bash hyp3/H7_reprocess.sh <TRACK> <TAG>   e.g. A087 v2"; exit 1; }
case "$TAG" in *[!A-Za-z0-9_]*) echo "STOP: TAG may only hold letters, digits and _"; exit 1;; esac

START=${START:-}; END=${END:-}; MAXDT=${MAXDT:-48}
TROPO=${TROPO:-height_correlation}; UNW=${UNW:-bridging+phase_closure}
DERAMP=${DERAMP:-linear}; RAMP_MIN_DIST=${RAMP_MIN_DIST:-800}; RAMP_MAX_LON=${RAMP_MAX_LON:-35.555}
REF_LALO=${REF_LALO:-}; STEP_DATE=${STEP_DATE:-}; UQ=${UQ:-bootstrap}; BOOT=${BOOT:-400}

ROOT=$(pwd); B="$ROOT/mintpy_hyp3/$TRK"; V="$ROOT/mintpy_hyp3/${TRK}_${TAG}"
BCFG="$B/DeadSeaMudHyP3$TRK.txt"; CFG="$V/DeadSeaMudHyP3${TRK}_${TAG}.txt"
[ "${CONDA_DEFAULT_ENV:-}" = "deadsea-hyp3" ] || { echo "STOP: conda activate deadsea-hyp3"; exit 1; }
[ -f "$B/inputs/ifgramStack.h5" ] || { echo "STOP: $B/inputs/ifgramStack.h5 not found (run H4 ... load first)"; exit 1; }
[ -f "$B/waterMask.h5" ] || { echo "STOP: $B/waterMask.h5 missing (it is made by H6)"; exit 1; }
[ -f "$BCFG" ] || { echo "STOP: $BCFG not found"; exit 1; }
if [ "$TROPO" = pyaps ] && [ ! -f "$HOME/.cdsapirc" ]; then
  echo "STOP: TROPO=pyaps needs an ERA5 (CDS) login in ~/.cdsapirc, which does not exist."
  echo "      Use the default TROPO=height_correlation, or set up the CDS login first (do not overwrite other login files)."
  exit 1
fi

mkdir -p "$V"
# --- inputs: copy once, and again whenever the v1 stack has changed since the copy was made
STAMP="$V/inputs/.copied_from_v1"
NOW=$(stat -c '%s %Y' "$B/inputs/ifgramStack.h5")
if [ ! -f "$STAMP" ] || [ "$(cat "$STAMP")" != "$NOW" ]; then
  [ -d "$V/inputs" ] && echo ">>> the v1 stack changed since this variant was made: copying inputs/ again"
  rm -rf "$V/inputs"
  cp -r "$B/inputs" "$V/inputs" || { echo "STOP: copy of inputs/ failed (disk full?)"; exit 1; }
  chmod -R u+w "$V/inputs"
  echo "$NOW" > "$STAMP"
  echo ">>> copied $B/inputs -> $V/inputs ($(du -sh "$V/inputs" | cut -f1))"
fi
# small files: remove any old link first (rm on a link removes the link only), then copy
for f in waterMask.h5 avgSpatialCoh.h5; do
  rm -f "$V/$f"
  [ -f "$B/$f" ] && cp "$B/$f" "$V/$f" && chmod u+w "$V/$f"
done
cp "$BCFG" "$CFG" && chmod u+w "$CFG"

set_key() { if grep -q "^$1 " "$CFG"; then sed -i "s|^$1 .*|$1 = $2|" "$CFG"; else echo "$1 = $2" >> "$CFG"; fi; }
get_key() { grep -E "^$1 " "$CFG" | tail -1 | sed 's/^[^=]*= *//; s/ *#.*//'; }

# --- ramp mask: reliable land >= RAMP_MIN_DIST m from the water and west of RAMP_MAX_LON
python - "$V" "$RAMP_MIN_DIST" "$RAMP_MAX_LON" <<'EOF'
import sys, numpy as np
from scipy import ndimage
from mintpy.utils import readfile, writefile
v, dmin, max_lon = sys.argv[1], float(sys.argv[2]), sys.argv[3]
land, atr = readfile.read(f"{v}/waterMask.h5")             # 1 = land (coherent)
land = land.astype(bool)
lab, n = ndimage.label(~land)
lake = lab == (np.argmax(ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))) + 1)
step = abs(float(atr["X_STEP"])); pix = step if step > 1 else step * 111000 * 0.85
far = land & (ndimage.distance_transform_edt(~lake) * pix >= dmin)
note = ""
if max_lon not in ("", "none", "no"):
    try:
        L, W = land.shape
        y0, dy, x0, dx = (float(atr[k]) for k in ("Y_FIRST", "Y_STEP", "X_FIRST", "X_STEP"))
        yy, xx = np.meshgrid(y0 + dy * (np.arange(L) + 0.5), x0 + dx * (np.arange(W) + 0.5), indexing="ij")
        epsg = str(atr.get("EPSG", "4326"))
        if epsg in ("4326", "None") and abs(x0) <= 360:
            lon = xx
        else:
            from pyproj import Transformer
            lon, _ = Transformer.from_crs(f"EPSG:{epsg}", "EPSG:4326", always_xy=True).transform(xx, yy)
        far &= lon <= float(max_lon)
        note = f", west of {float(max_lon):.3f} E"
    except Exception as e:                                    # never block the run on this
        note = f" (longitude cut skipped: {e})"
atr["FILE_TYPE"] = "mask"
writefile.write(far.astype(np.bool_), out_file=f"{v}/rampMask.h5", metadata=atr)
print(f">>> rampMask.h5: {far.mean() * 100:.0f}% of pixels (land >= {dmin:.0f} m from water{note})")
EOF

# --- template keys
[ -n "$START" ] && set_key mintpy.network.startDate "$START"
[ -n "$END" ]   && set_key mintpy.network.endDate "$END"
[ -n "$REF_LALO" ] && set_key mintpy.reference.lalo "$REF_LALO"
set_key mintpy.network.tempBaseMax "$MAXDT"
set_key mintpy.unwrapError.method "$UNW"
set_key mintpy.unwrapError.waterMaskFile waterMask.h5
set_key mintpy.unwrapError.connCompMinArea 500
set_key mintpy.troposphericDelay.method "$TROPO"
set_key mintpy.deramp "$DERAMP"
set_key mintpy.deramp.maskFile rampMask.h5
set_key mintpy.topographicResidual yes
set_key mintpy.timeFunc.polynomial 1
[ -n "$STEP_DATE" ] && set_key mintpy.timeFunc.stepDate "$STEP_DATE"
set_key mintpy.timeFunc.uncertaintyQuantification "$UQ"
set_key mintpy.timeFunc.bootstrapCount "$BOOT"

# --- time span actually used (template start/end, inherited from v1 when not given) -> seasonal terms
S_EFF=$(get_key mintpy.network.startDate); E_EFF=$(get_key mintpy.network.endDate)
SPAN=$(python - "$V" "$S_EFF" "$E_EFF" <<'EOF'
import sys, h5py, numpy as np
v, s, e = sys.argv[1], sys.argv[2], sys.argv[3]
s = s if s.isdigit() else "00000000"; e = e if e.isdigit() else "99999999"
with h5py.File(f"{v}/inputs/ifgramStack.h5", "r") as f:
    d = sorted({x for p in f["date"][:].astype(str) for x in p if s <= x <= e})
day = lambda x: np.datetime64(f"{x[:4]}-{x[4:6]}-{x[6:]}")
print(int((day(d[-1]) - day(d[0])).astype(int)))
EOF
)
echo ">>> dates used: ${S_EFF:-all} to ${E_EFF:-end}, span $SPAN days"
if [ "${SPAN:-0}" -ge 330 ]; then
  set_key mintpy.timeFunc.periodic "1.0,0.5"
else
  set_key mintpy.timeFunc.periodic no
  echo ">>> < 330 days: no seasonal terms; the velocity is a rate for this window, not an annual rate"
fi

{ echo "variant ${TRK}_${TAG}  $(date -Iseconds)"
  echo "START=$START END=$END MAXDT=$MAXDT TROPO=$TROPO UNW=$UNW DERAMP=$DERAMP RAMP_MIN_DIST=$RAMP_MIN_DIST"
  echo "RAMP_MAX_LON=$RAMP_MAX_LON REF_LALO=$REF_LALO STEP_DATE=$STEP_DATE UQ=$UQ BOOT=$BOOT SPAN=$SPAN"; } > "$V/variant_settings.txt"
echo ">>> template $CFG:"
grep -E "startDate|endDate|tempBaseMax|unwrapError.method|troposphericDelay.method|deramp|timeFunc|reference\.lalo" "$CFG"

cd "$V"
rm -f timeseries*.h5 velocity*.h5 temporalCoherence.h5 numInvIfgram.h5 maskTempCoh.h5 demErr.h5 reference_date.txt
if smallbaselineApp.py "$CFG" --start modify_network > run.log 2>&1; then
  echo ">>> MintPy finished: $V"
else
  echo ">>> MintPy FAILED - see $V/run.log"; grep -m5 -iE "error|exception" run.log
  case "$UNW" in *phase_closure*)
    echo "    If the error is in the unwrapping step, rerun with bridging only:"
    echo "    UNW=bridging bash hyp3/H7_reprocess.sh $TRK $TAG";; esac
  [ "$TROPO" = pyaps ] && echo "    If ERA5 download failed: TROPO=height_correlation bash hyp3/H7_reprocess.sh $TRK $TAG"
  exit 1
fi
grep -E "number of interferograms to keep|number of reliable pixels|reference point|tropospheric|deramp" run.log | tail -8
echo ">>> next: bash hyp3/H5_figures.sh ${TRK}_${TAG}"
