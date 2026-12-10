# Reference outputs (run of 8–9 December 2026)

Small outputs of the published run, kept so that a rerun can be checked (`python tools/compare_to_reference.py`). Large data (HyP3 products, MintPy HDF5 files) are not stored. Home-folder paths in the logs were replaced by `$HOME`; nothing else was edited.

| Folder | Contents |
|---|---|
| `v1/A087`, `v1/D021` | Round 1 after the 11 Dec rain: `coherence_pairs.csv` (every pair: slide and stable coherence, share of slide pixels above 0.3, rain between the dates), `ts_slide_vs_stable.csv`, `velocity_<TRK>.tif` (m/yr), `temporalCoherence_<TRK>.tif`, `maskTempCoh_<TRK>.tif` |
| `v1/<TRK>_fullwinter` | Round-1 slide vs stable time series over the whole winter (before the restart) |
| `v2/A087_v2`, `v2/D021_v2` | Main round-2 run: velocity (m/yr), bootstrap `velocityStd`, temporal coherence, reliable-pixel mask, closure-phase bias mask, slide vs stable series |
| `v2/profiles` | `shoreline_profiles_*.csv` (band-minus-inland contrasts per zone and component, with 90% ranges), `shoreline_segments_*.csv` (per 500 m stretch), `network_test.csv` (variant vs base, stretch by stretch) |
| `v2/reference_test` | `tiles.csv`: eight far-inland reference candidates and their LOS rates relative to the round-1 point |
| `v2/stable_candidates.json`, `v2/lake.tif`, `v2/variant_status.txt` | Candidate list, the lake mask used for every compared run, status of each variant |
| `v2/logs` | MintPy and figure logs per variant, and `H8_terminal_output.txt` (the full round-2 run, ending with the round-1 integrity check) |

GeoTIFFs are on the 20 m UTM zone 36N grid (EPSG:32636). Velocity rasters are line-of-sight, positive toward the satellite, relative to the round-1 reference point (31.7780 N, 35.5240 E).
