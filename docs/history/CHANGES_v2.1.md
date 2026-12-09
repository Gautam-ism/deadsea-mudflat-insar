# Dead Sea mudflat InSAR: v2.1 changes (9 Dec 2026)

v2.1 = the v2 changes (CHANGES_v2.md) with the review fixes. v1 results are protected: every v2 run works in
its own folders (`mintpy_hyp3/<TRK>_<TAG>/`, `results/<TRK>_<TAG>/`, `results/v2/`) and only reads v1.

## Files

| File | Status | What changed |
|---|---|---|
| `hyp3/H9_protect_v1.sh` | new | `snapshot` (checksums of every v1 file), `lock` (read-only), `verify`, `status`, `unlock`. Flags links left by the first v2 H7. |
| `hyp3/H7_reprocess.sh` | fixed | Re-copies `inputs/` when the v1 stack changes (was: stale copy). Copies `waterMask.h5`/`avgSpatialCoh.h5` instead of linking (MintPy rewrites `avgSpatialCoh.h5`; a link wrote into v1). Copies made writable (works with v1 locked). `UNW=` variable (the unwrapping method was forced back every run). Ramp mask also excludes ground east of `RAMP_MAX_LON=35.555`. `TROPO=pyaps` stops if `~/.cdsapirc` is missing (never creates or overwrites it). Seasonal switch uses the dates actually used (template start inherited from v1). `UQ=`, `BOOT=`, `STEP_DATE=`; settings saved in `variant_settings.txt`. |
| `hyp3/H8_run_all.sh` | rewritten | Requires the v1 snapshot; checks disk space; main v2 for both tracks (stops if they fail); closure-phase bias mask (`closure_phase_bias.py --nl 4 -a mask`); controls `v2_notropo`; network variants `v2_dt12` (both) and `v2_dt24` (A087 only: D021 has no pairs over 24 days). All analysis outputs in `results/v2/`; same lake mask and reference area for every compared run; ends with `H9 verify`. `STAGE=process` / `analyse`. |
| `hyp3/H5_figures.sh` | fixed | Uses the final corrected time series (`timeseries*_demErr.h5`, newest) instead of falling back to the raw `timeseries.h5`; exports `velocityStd_<TRK>.tif` and `maskClosurePhase_<TRK>.tif` when present. v1 behaviour unchanged. |
| `scripts/11_velocity_summary.py` | fixed | Same time-series file fix (one block at the time-series section). |
| `scripts/10_find_stable.py` | extended | Counts, for each candidate, the pairs in which it is unlinked (SNAPHU label 0), over all dates and from `--after`. A full-year reference must have 0. |
| `scripts/13_shoreline_profiles.py` | extended | `--outdir`; contrasts for the v2 band (0–200 m) and the v1 band (40–200 m); per-track LOS contrasts; per-segment CSV; `--save-lake`/`--lake` for identical segments across runs; median `velocityStd` and closure-phase-flagged share in band and inland. |
| `scripts/14_reference_test.py` | fixed | `--max-lon` for the plane fit (prints whole box and west-only), tiles and contrasts; `--outdir`; honest verdict on the spread among candidates (a constant reference shift cannot change contrasts, so that part tests nothing). |
| `scripts/15_network_test.py` | new | Paired per-segment test of a variant against the base (bootstrap of the difference); flags a change only if the 90% interval excludes 0 and the shift is ≥ 2 mm/yr. |
| `scripts/deadsea_io.py` | extended | `read_opt`, `write_tif`. |
| `.gitignore` | new | Keeps `data_hyp3/`, `mintpy_hyp3/`, `*.h5`, `*.zip` out of Git. |

## Finding while testing on the v1 rasters

The tilt that v2's ramp removal targeted comes mostly from the ground east of the Jordan channel:

| Far-inland land used for the plane fit | A087 east / north (mm/yr per km) | D021 east / north |
|---|---|---|
| Whole box | −5.7 / −0.4 | −4.0 / −2.4 |
| West of 35.555° E | −1.4 / −0.1 | +0.6 / −1.6 |
| East of 35.555° E only | −14.9 / −7.0 | −22.0 / −11.2 |

West of the channel the gradients are small and the east components have opposite signs in the two tracks, so
there is no common vertical-like ramp there. The inland area still reads +15 (A087) / +23 (D021) mm/yr LOS
relative to the v1 reference point: that is a reference offset, not a ramp.

## Not changed
H1–H4, H6, scripts 06–09 and 12. Do not run H6 again (it writes into the v1 folders; `lock` blocks it anyway).
