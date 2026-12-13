# Changelog

## v2.3 (13 Dec 2026): report figures
- `scripts/16_paper_figures.py`: draws the 12 figures of the report (Figures 1–10, A1, A2) in one plain journal style from `reference_outputs/`, with an optional GLO-30 hillshade from any HyP3 `*_dem_clipped.tif`; checks its per-stretch contrasts against the published table before drawing.
- `docs/figures/paper/`: the 12 figures. `docs/RESULTS.md`, `docs/METHODS.md` and the README now show them; the 12 older figures they replace were removed (the explanatory diagrams g03, g04, g07 and g15 stay).
- `aoi/naturalearth_inset.geojson`: Natural Earth land and lakes (public domain), clipped to the inset area (3.6 kB).
- `docs/RESULTS.md`: the mid-November coherence drop happened during light rain (8–9 mm in ERA5), not without rain; dates given per track.
- `environment.lock.yml` (added in 23cf15a): `prefix:` line with the home-folder path removed; conda does not need it.
- Tests: the inset extract and the reference-shift table that Figure 9 reads from the run log.

## v2.2 (10 Dec 2026): repository packaging
- `pairs/A087_pairs.csv`, `pairs/D021_pairs.csv`: the networks that were processed (204 and 98 date pairs).
- `hyp3/H1_plan_and_submit.py --pairs-file`: order exactly a listed network (default behaviour unchanged).
- `reference_outputs/`: tables, small GeoTIFFs and logs from the run of 8–9 Dec 2026 (home-folder paths in logs replaced by `$HOME`).
- `tools/compare_to_reference.py`: compare a new run with `reference_outputs/`.
- `tests/` and GitHub Actions: script compilation, shell syntax, helper functions, viewing geometry, pinned networks, headline numbers, the comparison tool.
- `environment.yml` with the versions recorded in the run; README and `docs/`.

## v2.1.1 (9 Dec 2026)
- `H9_protect_v1.sh verify`: sort with `LC_ALL=C` (comm reported "not in sorted order"; the check itself passed).

## v2.1 (9 Dec 2026): round 2
- Corrections (height-correlated troposphere, masked ramp, phase-closure unwrapping check, bootstrap uncertainty), variants (`v2_notropo`, `v2_dt12`, `v2_dt24`), reference and network tests, protection of round 1. Details: `docs/history/CHANGES_v2.1.md`.

## v1.0 (8 Dec 2026): round 1
- HyP3 burst InSAR + MintPy for both tracks; coherence analysis; viewing geometry; shoreline profiles; restart after the 11 Dec 2025 rain.
