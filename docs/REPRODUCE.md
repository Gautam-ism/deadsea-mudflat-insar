# Reproducing the run

Every command runs from the repository root in the `deadsea-hyp3` environment. Steps 1–4 order and prepare the interferograms; steps 5–9 are round 1 (v1); steps 10–11 are round 2 (v2); step 12 checks your numbers against `reference_outputs/`.

Time and cost on the original run (8–9 Dec 2026): HyP3 returned all 302 interferograms within hours; round 1 took an afternoon including inspection; round 2 took about 6 minutes of computing. About 1,200 HyP3 credits.

## 0. Requirements

- Linux (tested on Ubuntu), conda or mamba.
- A NASA Earthdata account, with the login in `~/.netrc` (`machine urs.earthdata.nasa.gov login … password …`, mode 600). H1 and H2 ask for the login if it is missing; they never write `~/.netrc`.
- HyP3 credits: 204 single-burst pairs (A087) plus 98 three-burst pairs (D021). H1's dry run prints the estimate.
- A few GB of disk for the products and MintPy folders (round 2 needs about 2 GB more).

## 1. Environment

```bash
mamba env create -f environment.yml      # or: bash hyp3/H0_create_env.sh (same packages, no pins)
conda activate deadsea-hyp3
pytest -q tests                          # 12 tests, no SAR data needed
```

## 2. Find the bursts and order the published networks

```bash
python hyp3/H1_plan_and_submit.py --start 2025-11-01 --end 2026-04-30          # dry run: tracks, bursts, cost
python hyp3/H1_plan_and_submit.py --start 2025-11-01 --end 2026-04-30 --track A087 --pairs-file pairs/A087_pairs.csv --submit
python hyp3/H1_plan_and_submit.py --start 2025-11-01 --end 2026-04-30 --track D021 --pairs-file pairs/D021_pairs.csv --submit
```

Expected: A087 uses one burst (`087_184906_IW2`) that contains the polygon; D021 uses three (`021_043845_IW3`, `021_043846_IW2`, `021_043846_IW3`). With `--pairs-file`, H1 orders exactly the 204 and 98 date pairs that were processed; it warns if a listed date is missing from the archive search. Without it, H1 builds every pair up to `--max-dt` days (the original orders used `--max-dt 48` for A087 and 24 for D021).

## 3. Download

```bash
python hyp3/H2_download.py --track A087 --watch
python hyp3/H2_download.py --track D021 --watch
```

Products land in `data_hyp3/<TRK>/`. They expire on ASF 14 days after processing.

## 4. One common 20 m grid

```bash
python hyp3/H3_clip_to_aoi.py --track A087
python hyp3/H3_clip_to_aoi.py --track D021
```

Check the printout: a single grid size per track (311 × 453 pixels for A087).

## 5. Rain and coherence (result 1)

```bash
python scripts/06_rainfall.py --start 2025-11-01 --end 2026-04-30
bash hyp3/H4_run_mintpy.sh A087 load
bash hyp3/H4_run_mintpy.sh D021 load
python scripts/07_coherence_analysis.py --mintpy mintpy_hyp3/A087 --tag A087
python scripts/07_coherence_analysis.py --mintpy mintpy_hyp3/D021 --tag D021
```

Outputs: `results/<TRK>/coherence_pairs.csv` and figures.

## 6. Time series and reference (round 1)

```bash
bash hyp3/H4_run_mintpy.sh A087 full
bash hyp3/H4_run_mintpy.sh D021 full
python scripts/10_find_stable.py --mintpy mintpy_hyp3/A087
```

Set the reference in both templates (`mintpy_hyp3/<TRK>/DeadSeaMudHyP3<TRK>.txt`): the published run used `mintpy.reference.lalo = 31.7780, 35.5240`. Then:

```bash
bash hyp3/H4_run_mintpy.sh A087 reref
bash hyp3/H4_run_mintpy.sh D021 reref
```

## 7. Full-winter maps, then start after the 11 December rain

```bash
bash hyp3/H5_figures.sh A087                    # full-winter maps (H6 keeps a copy of them)
bash hyp3/H5_figures.sh D021
bash hyp3/H6_rerun_window.sh A087 20251212
bash hyp3/H6_rerun_window.sh D021 20251214
```

H6 copies the full-winter maps to `results/<TRK>_fullwinter/`, then restarts the time series after the rain with bridging unwrapping-error correction and a lake mask. If bridging fails, it reruns without it and says so.

## 8. Final round-1 maps

```bash
bash hyp3/H5_figures.sh A087
bash hyp3/H5_figures.sh D021
```

## 9. Round-1 analysis

```bash
python scripts/08_los_sensitivity.py --mintpy mintpy_hyp3/A087 --tag A087 --aspect 180 --slope 3
python scripts/08_los_sensitivity.py --mintpy mintpy_hyp3/D021 --tag D021 --aspect 180 --slope 3
python scripts/11_velocity_summary.py --mintpy mintpy_hyp3/A087 --tag A087 --stable "31.7760:31.7800,35.5220:35.5260"
python scripts/11_velocity_summary.py --mintpy mintpy_hyp3/D021 --tag D021 --stable "31.7760:31.7800,35.5220:35.5260"
python scripts/12_decompose_asc_desc.py --asc mintpy_hyp3/A087 --desc mintpy_hyp3/D021 --stable "31.7775:31.7795,35.5225:35.5245"
python scripts/13_shoreline_profiles.py --asc A087 --desc D021
```

## 10. Protect round 1

```bash
bash hyp3/H9_protect_v1.sh snapshot      # SHA-256 of every v1 file
bash hyp3/H9_protect_v1.sh lock          # v1 folders read-only
```

## 11. Round 2: corrections, variants and tests

```bash
bash hyp3/H8_run_all.sh
```

H8 copies the round-1 inputs into new folders and runs: the main v2 run for both tracks (height-correlated troposphere, masked ramp, bridging + phase closure, bootstrap uncertainty), the closure-phase bias mask, the controls `v2_notropo`, `v2_dt12` and `v2_dt24`, then scripts 10, 14, 13, 15 and 11 with outputs in `results/v2/`, and finally `H9_protect_v1.sh verify`. The run log of the published run is `reference_outputs/v2/logs/H8_terminal_output.txt`; it ends with `v1 unchanged: all 113 recorded files match`. If MintPy fails at unwrapping-error correction, rerun with `UNW=bridging bash hyp3/H8_run_all.sh`.

## 12. Compare with the published outputs

```bash
python tools/compare_to_reference.py            # add --strict to exit 1 on any difference over tolerance
```

Contrasts within about 1 mm/yr and coherence within about 0.02 mean the run reproduced. Larger differences usually come from a different HyP3 software version (ASF updates the service), different reference coordinates, or a different MintPy version; record these if you report a difference.

## 13. Report figures

```bash
python scripts/16_paper_figures.py --dem data_hyp3/A087/<pair>/<pair>_dem_clipped.tif
```

Draws Figures 1–10, A1 and A2 of the report into `docs/figures/paper/` from `reference_outputs/` alone; `--dem` takes any pair's clipped DEM (all share the GLO-30 heights on the 311 × 453 grid) and only adds the hillshade behind the maps. The script first recomputes the 30 per-stretch contrasts and stops if they differ from `reference_outputs/v2/profiles/shoreline_segments_v2_area.csv`; the location inset uses `aoi/naturalearth_inset.geojson`, so no download is needed.

## What is not pinned

- The HyP3 processing software can change between orders. Each product's metadata `.txt` records the version used.
- `environment.yml` pins the main packages only. For an exact copy, use `environment.lock.yml` (Linux, conda-forge).
- The reference stable boxes in step 9 are those in the scripts' usage lines; the v2 contrasts use the area `31.776:31.784,35.515:35.528`, set inside H8.
