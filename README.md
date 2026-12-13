# Sentinel-1 InSAR of a mudflat landslide on the northern Dead Sea shore

[![checks](../../actions/workflows/checks.yml/badge.svg)](../../actions/workflows/checks.yml)

Can free C-band Sentinel-1 data keep enough coherence on the wet, changing mudflats of the northern Dead Sea shore (west of the Jordan River mouth) to measure a mudflat landslide, and which parts of its motion can it see? This repository holds every script, setting and pair list used to answer that for the winter of 2025–26, plus the outputs of the actual run, so the work can be repeated and checked.

**Processing:** ASF HyP3 burst interferograms (ISCE2; `INSAR_ISCE_BURST` for A087, `INSAR_ISCE_MULTI_BURST` for D021; 5×1 looks ≈ 20 m) → MintPy 1.6.4 small-baseline time series → scripted analysis (coherence, viewing geometry, shoreline contrasts, robustness and reference tests).
**Data:** Sentinel-1 ascending track 087 (30 dates, 204 pairs) and descending track 021 (29 dates, 98 pairs), 2 Nov 2025 – 29 Apr 2026.

![Workflow](docs/figures/paper/fig02_workflow.png)

## Main results

| | Result | Status |
|---|---|---|
| **Coherence** | On the slide, median coherence is 0.91 in 6-day pairs and 0.57 in 48-day pairs; in the median 48-day pair 86% of slide pixels stay above 0.3. Rain causes short drops that recover in the next 6-day pair. | firm |
| **West shore** | The band within 200 m of the water sinks ≈ 21 mm/yr and moves ≈ 21 mm/yr toward the lake relative to ground 300–600 m inland (Dec 2025 – Apr 2026). Both tracks fit this combination. | firm |
| **North shore (slide)** | The band sinks ≈ 19 mm/yr relative to inland, but the two tracks agree only west of 35.53° E. | provisional |
| **Geometry** | Sentinel-1 sees 75–76% of vertical motion but only 7–8% of the slide's southward (lake-ward) motion on the north shore. | – |
| **Robustness** | Pairs ≤ 24 vs ≤ 48 days: ≤ 1.4 mm/yr; no troposphere correction: ≤ 0.7 mm/yr; pairs ≤ 12 days only: 3–5 mm/yr more subsidence in 3 of 8 comparisons. | – |

All rates are **contrasts** (band minus inland). Absolute rates are not given: eight far-inland reference candidates disagree by up to 19 mm/yr, and the first-round reference terrace probably subsides itself. Details and figures: [docs/RESULTS.md](docs/RESULTS.md).

| Band − inland, mm/yr (90% range over 500 m stretches) | Ascending LOS | Descending LOS | Vertical | East–west (+east) |
|---|---|---|---|---|
| West shore (6 stretches) | −25.2 (−35.2 to −10.9) | −2.7 (−10.4 to −0.5) | −20.7 (−29.3 to −12.4) | +21.2 (+9.0 to +27.6) |
| North shore (9 stretches) | +0.1 (−8.3 to +2.5) | −15.5 (−25.1 to −11.8) | −19.0 (−20.6 to −11.0) | −14.1 (−18.8 to −3.4) |

## Repository layout

```
aoi/                  slide polygon (GeoJSON, WKT), processing extents, Natural Earth extract for the location inset
pairs/                the exact interferogram networks that were processed (date pairs per track)
hyp3/                 H0-H9: environment, HyP3 order and download, gridding, MintPy runs, figures, v1 protection
scripts/              06-15: rain, coherence, geometry, reference search, summaries, decomposition,
                      shoreline contrasts, reference and network tests; deadsea_io.py (shared helpers)
                      16: the report figures (docs/figures/paper/)
                      00-05, 09: local ISCE2 topsStack route (written, not run; see docs/LOCAL_ISCE2_ROUTE.md)
mintpy/               MintPy template for the local ISCE2 route
reference_outputs/    tables, small GeoTIFFs and logs from the run of 8-9 Dec 2026 (v1 and v2)
tools/                compare_to_reference.py: check a new run against reference_outputs/
tests/                tests that run without SAR data (helpers, geometry, pinned pairs, headline numbers)
docs/                 REPRODUCE, METHODS, RESULTS, RELATED_REPOS, LOCAL_ISCE2_ROUTE, figures, history
environment.yml       conda environment (main packages, versions as run)
environment.lock.yml  exact export of the environment that ran
```

## Reproduce

Short version (full guide with expected outputs: [docs/REPRODUCE.md](docs/REPRODUCE.md)):

```bash
mamba env create -f environment.yml && conda activate deadsea-hyp3     # needs an Earthdata login in ~/.netrc
python hyp3/H1_plan_and_submit.py --start 2025-11-01 --end 2026-04-30 --track A087 --pairs-file pairs/A087_pairs.csv --submit
python hyp3/H1_plan_and_submit.py --start 2025-11-01 --end 2026-04-30 --track D021 --pairs-file pairs/D021_pairs.csv --submit
# download, grid, round 1 (H2-H6, scripts 06-13), then protect it and run round 2:
bash hyp3/H9_protect_v1.sh snapshot && bash hyp3/H9_protect_v1.sh lock && bash hyp3/H8_run_all.sh
python tools/compare_to_reference.py        # compare your numbers with the published ones
python scripts/16_paper_figures.py --dem data_hyp3/A087/<pair>/<pair>_dem_clipped.tif   # report figures
```

Needs: Linux, conda/mamba, a free NASA Earthdata account, about 1,200 HyP3 credits (the free monthly allowance is 8,000), and a few GB of disk. Once the HyP3 products are downloaded, round 2 (seven MintPy variants and all tests) took about 6 minutes on the original workstation.

Tests that need no SAR data run on every push (`pytest tests`).

## Method choices in one table

| Choice | Value | Why |
|---|---|---|
| Interferograms | ASF HyP3 `INSAR_ISCE_BURST` (A087, one burst) and `INSAR_ISCE_MULTI_BURST` (D021, three bursts), 5×1 looks (~20 m), water mask off | Same ISCE2 engine as local processing, in hours; finest looks offered; a global water mask predates the current shoreline |
| Networks | A087 ≤ 48 days (204 pairs); D021 ≤ 24 days (98 pairs) | Reaches the 44-day interval where an X-band pair had decorrelated; short pairs survive wet periods |
| Time series | MintPy SBAS, coherence-weighted; bridging + phase-closure unwrap correction; DEM error; height-correlated troposphere; ramp fitted on inland land west of 35.555° E | Unwrapping checks for a wet mudflat; old DEM over new mudflat; small box next to an escarpment |
| Window | from 12 Dec (A087) / 14 Dec (D021) 2025 | The 11 Dec rain disconnected the reference from the slide in 34 of 204 and 10 of 98 pairs |
| What is reported | band (0–200 m from water) minus inland (300–600 m), median over 500 m stretches, 90% bootstrap range | Cancels the unknown reference motion and long-wavelength errors |

Why HyP3 instead of local processing, and what that costs (20 m floor, fixed filter and unwrapping, Copernicus DEM only, no PS/DS): [docs/METHODS.md](docs/METHODS.md).

## Related repositories

How this compares with other HyP3/MintPy and InSAR time-series workflows on GitHub: [docs/RELATED_REPOS.md](docs/RELATED_REPOS.md).

## Status and limitations

A feasibility study of one winter (about 4.5 months of velocity), not a full deformation study. The north-shore track disagreement is unresolved (likely unwrapping at the water's edge or track-specific moisture phase). No absolute rates without a GNSS tie. Southward motion is nearly invisible to Sentinel-1 here; repeat LiDAR is needed for it. See [docs/RESULTS.md](docs/RESULTS.md#limitations).

## Data, licence and credits

- Code: MIT licence ([LICENSE](LICENSE)).
- Outputs in `reference_outputs/` and `docs/figures/` contain modified Copernicus Sentinel data (2025–2026), processed by ASF HyP3, and the Copernicus GLO-30 DEM (map backgrounds are a hillshade of it). Rainfall: ERA5 via Open-Meteo. Location inset: Natural Earth (public domain).
- Software: ISCE2, SNAPHU, MintPy (Yunjun et al. 2019, https://doi.org/10.1016/j.cageo.2019.104331), hyp3_sdk, asf_search, GDAL.
- The study area and question were set by Dr. Ran Novitsky Nof (Geological Survey of Israel).
- Scripts, analysis and documentation were developed with the help of an AI assistant (Claude, Anthropic); all processing was run and checked by the author.

Cite this repository with [CITATION.cff](CITATION.cff).
