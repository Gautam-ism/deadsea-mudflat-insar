# Related repositories and how this one compares

Searched on 10 December 2026. Descriptions come from each project's README or documentation as listed by search engines; open each repository for current details.

## Closest workflows: HyP3 interferograms + MintPy

| Repository | What it is | Same as here | Different |
|---|---|---|---|
| [ASFHyP3/hyp3-docs](https://github.com/ASFHyP3/hyp3-docs), tutorial `hyp3_isce2_burst_stack_for_ts_analysis.ipynb` | ASF's own notebook: search bursts with asf_search, order an SBAS stack of ISCE2 burst InSAR with hyp3_sdk, run MintPy. Example: 2014 Mount Edgecumbe volcano, Alaska. Adapted from the GAMMA-product tutorial (2019 Ridgecrest earthquake). | The whole chain: burst search → HyP3 `INSAR_ISCE_BURST` → MintPy | A minimal teaching example (a volcano, no site-specific analysis); notebook format; no pinned pair list, reference outputs or tests |
| [ASFOpenSARlab/opensarlab_MintPy_Recipe_Book](https://github.com/ASFOpenSARlab/opensarlab_MintPy_Recipe_Book) | Jupyter Book of recipes for loading HyP3 `INSAR_GAMMA` and `INSAR_ISCE_BURST` stacks into MintPy: access and subset, load, configure, run, error analysis, plots, GeoTIFF export. Replaces ASF's older stack-preparation notebooks. | HyP3 → MintPy; error analysis and GeoTIFF export (like H5) | Generic, interactive recipes; reconfigure-and-rerun in notebooks rather than scripted variants |
| [forrestfwilliams/hyp3_insar](https://github.com/forrestfwilliams/hyp3_insar) | Notebooks for detecting active landslides with HyP3 InSAR + MintPy: download a stack, compute a MintPy window from a shapefile, run SBAS, then combine ascending and descending velocities and make a "hotspot" mask of likely landslide motion. | Topic (slow landslides), HyP3 + MintPy, both geometries | Regional screening for active slopes; here a single site with a shoreline-band contrast, a viewing-geometry analysis and robustness tests |
| [insarlab/MintPy-tutorial](https://github.com/insarlab/MintPy-tutorial) | Official MintPy notebooks: `smallbaselineApp` with ISCE topsStack (Fernandina) and ARIA (San Francisco Bay), interactive time series, coherence matrix, transects. | MintPy steps and diagnostics used here | Starts from local ISCE or ARIA stacks, not HyP3 |

## Other processing routes (what a next version could use)

| Repository | What it is | Relevance here |
|---|---|---|
| [isce-framework/sweets](https://github.com/isce-framework/sweets) | "Simple Workflows for End-to-End InSAR Time Series": from geocoded Sentinel-1 SLCs to unwrapped interferograms, configured by one YAML file, installed from a conda environment file. | A scripted, reproducible local route with full-resolution phase, as an alternative to HyP3 |
| [isce-framework/dolphin](https://github.com/isce-framework/dolphin) | Phase-linking library for persistent- and distributed-scatterer (PS/DS) processing; published in JOSS (2024). | PS/DS could use the few stable scatterers on the mudflat at full resolution, which HyP3's multilooked pairs cannot |
| [insarlab/MiaplPy](https://github.com/insarlab/MiaplPy) | Non-linear phase inversion at full resolution from a stack of coregistered SLCs, feeding MintPy. | Same idea as dolphin; pairs naturally with this repository's MintPy analysis |
| [AlexeyPechnikov/pygmtsar](https://github.com/AlexeyPechnikov/pygmtsar) (PyGMTSAR / InSAR.dev) | Python Sentinel-1 interferometry (SBAS, PSI) on GMTSAR, with Google Colab notebooks and Docker images; processes bursts or full scenes. | Its Colab/Docker examples are a model for one-click reproducibility (this repository has none yet) |
| [jldz9/InSARHub](https://github.com/jldz9/InSARHub) | Modular framework with a web interface; engines include HyP3, ISCE2 `stackSentinel`, GMTSAR and ISCE3 + dolphin, with MintPy for time series. | A way to run HyP3 and local ISCE2 on the same pairs and compare them |
| [GeoscienceAustralia/ga_sar_workflow](https://github.com/GeoscienceAustralia/ga_sar_workflow) | Sentinel-1 SLC to analysis-ready data with GAMMA (commercial). | Shows an operational, national-scale scripted design |

## Dead Sea

No public code repository for Dead Sea InSAR was found. The nearest published work:

- Dekel, Nof, Sarafian and Rudich (2026), *Remote Sensing* 18(2), 211: a U-Net applied to InSAR to detect sinkhole-related subsidence along the western Dead Sea shore, automating the Geological Survey of Israel's manual mapping. Check the paper for code or data availability.
- Al-Rabayah et al. (2024), *Remote Sensing* 16, 2264, https://doi.org/10.3390/rs16132264: U-Net sinkhole recognition on the eastern shore, trained on drone imagery and transferred to satellite images.
- Nof et al. (2019), *Remote Sensing* 11, 89, https://doi.org/10.3390/rs11010089: six years of high-resolution InSAR for sinkhole early warning, refined with LiDAR.

## What this repository adds

| Feature | Here | Closest repositories above |
|---|---|---|
| Exact network pinned and re-orderable (`pairs/`, `H1 --pairs-file`) | yes | pair selection by rules in notebooks |
| Outputs of the actual run kept (`reference_outputs/`) and a tool to compare a rerun (`tools/compare_to_reference.py`) | yes | not found |
| Tests and CI without SAR data | yes | not found in the notebook workflows |
| Coherence vs time, pair length and rain, slide vs stable ground | yes | coherence matrix diagnostics (MintPy) |
| Band-minus-inland contrasts with along-shore bootstrap | yes | not found |
| Robustness variants (network length, troposphere) compared stretch by stretch | yes | single-configuration runs |
| Reference-candidate test | yes | not found |
| Protection of a first run while reprocessing (checksums, read-only) | yes | not found |
| Interactive notebooks, Docker or Colab | no | ASF tutorials, Recipe Book, PyGMTSAR |
| Full-resolution PS/DS | no | dolphin, MiaplPy, sweets |

## Worth adopting next

1. ASF is moving from `INSAR_ISCE_BURST` to `INSAR_ISCE_MULTI_BURST` (see the HyP3 burst InSAR product guide). H1 already orders multi-burst jobs for D021; a full-year rerun could use the multi-burst job type for both tracks if single-burst jobs are retired.
2. A Binder or Docker image, as in PyGMTSAR, so the tests and the comparison run in one click.
3. A local full-resolution route (sweets or MiaplPy/dolphin) with a LiDAR DEM, run on the same pinned pairs, to measure what the 20 m HyP3 products lose at the shoreline.
4. The asc/desc hotspot mask from hyp3_insar, to map which parts of the shore are active rather than relying on drawn polygons.
