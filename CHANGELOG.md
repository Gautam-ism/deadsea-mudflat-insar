# Changelog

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
