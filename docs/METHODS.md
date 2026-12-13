# Methods and decisions

## Why HyP3 instead of local ISCE2 processing

![HyP3 per-pair jobs vs a local stack](figures/g07_hyp3_vs_stack.png)

1. **Time.** The study had about one week. HyP3 returned the interferograms for 302 pairs within hours of ordering; a local stack for 59 dates on two tracks means downloading SLCs and orbits, coregistering, forming and unwrapping every pair, and debugging, which is days before any analysis.
2. **Same engine.** HyP3's `INSAR_ISCE_BURST` (A087) and `INSAR_ISCE_MULTI_BURST` (D021) jobs run ISCE2, the processor that would have been used locally.
3. **No risk to other work on the same workstation.** Sentinel-1C/1D data need a recent ISCE2 build; HyP3 needed only a light, separate conda environment.
4. **Free and small.** About 1,200 of the 8,000 free monthly credits; only the bursts over the area were processed.
5. **Recorded.** Each product's metadata records its parameters and software version; anyone can order the same products again (`pairs/`, `H1 --pairs-file`).

![Which step was fixed by HyP3, chosen among its options, or ours](figures/g03_who_decides.png)

### What it costs

| Compromise | Effect here | Mitigation now / later |
|---|---|---|
| Resolution floor ~20 m (5×1 looks) | The 200 m band is ~10 pixels; the first 20–40 m mix land and water; metre-scale steps and sinkholes are invisible | Medians over many pixels; later local processing with fewer looks, and LiDAR |
| Fixed Goldstein filter (0.5) | May smooth a sharp phase step at the shoreline and raise apparent coherence | Later: test filter strength locally |
| Fixed SNAPHU unwrapping per pair | Errors most likely in the narrow coherent strip at the water's edge; a candidate cause of the north-shore track disagreement | MintPy bridging + phase closure; closure-phase bias mask; later: unwrap locally with a shoreline mask |
| Independent coregistration per pair, no ESD control | Possible small ramps or steps at burst edges (D021 uses three bursts) | Checked: no straight burst-seam step; residual tilt west of the channel ≤ 1.1 mm/yr per km |
| Copernicus GLO-30 DEM only | Mudflat exposed after ~2011–2015 carries old heights → baseline-dependent phase | MintPy DEM-error correction; later a LiDAR DEM |
| Only multilooked unwrapped pairs | No persistent- or distributed-scatterer (phase-linking) analysis | Later: StaMPS, MiaplPy or dolphin on a local stack |
| Coherence on 20 m pixels | Higher, upward-biased coherence compared with ~3 m X-band pixels | Stated with every coherence comparison |
| Credits and 14-day expiry | Three-burst D021 pairs cost more | D021 network kept to 24 days |
| External service | Software can change between orders | All products ordered within one day; versions in product metadata |

## Decisions

| Decision | Options | Chosen | Why |
|---|---|---|---|
| Period | a few months; a year | Nov 2025 – Apr 2026 | Start with the rainy season, the hardest case for coherence |
| Tracks | any asc/desc over the area | A087, D021 | Most dates with bursts covering the polygon; two directions separate vertical from east–west |
| Pair lengths | 6–24 d; up to 48 d | A087 ≤ 48 d; D021 ≤ 24 d | Reach the 44-day interval at which an X-band pair had decorrelated |
| Looks | 20×4, 10×2, 5×1 | 5×1 | Finest offered; ~65 pixels across the 1.3 km polygon |
| Water mask | on / off | off | A global mask predates the current shoreline and would blank the new mudflat |
| Lake mask | shoreline vector; coherence | median coherence of pairs ≤ 12 d below 0.4 | Follows the water at the time of the data |
| Network filter | all; coherence-based | pairs with coherence ≥ 0.3 in the area; coherence weights | Drops pairs that are mostly noise |
| Start date | November; after 11 Dec rain | 12 Dec (A087), 14 Dec (D021) | The rain disconnected the reference in 34/204 and 10/98 pairs |
| Unwrapping corrections | none; bridging; phase closure | v1 bridging; v2 bridging + phase closure | Join disconnected regions; check triplets for whole-cycle errors |
| Troposphere | none; weather model; height-correlated | height-correlated (v2) | Local and cheap; tested: ≤ 0.7 mm/yr effect on contrasts |
| Ramp | none; all pixels; masked | linear, on land ≥ 800 m from water and west of 35.555° E (v2) | Removes tilt without fitting the shoreline signal or the offset ground across the Jordan channel |
| Reference | point; area; GNSS | v1 point 31.7780 N, 35.5240 E; v2 contrasts on area 31.776–31.784 N, 35.515–35.528 E | Most coherent stable ground; contrasts do not depend on it |
| Reported quantity | absolute velocity; contrasts | band 0–200 m minus inland 300–600 m per 500 m stretch | Cancels reference motion and long-wavelength errors |
| Uncertainty | none; residual; bootstrap | per-pixel bootstrap (v2) + bootstrap over stretches | Spread estimated from the data |
| Two tracks | separately; decomposed | both, plus vertical/east with north = 0 | North is nearly invisible to both tracks |

## Viewing geometry

![Viewing geometry and LOS shares](figures/paper/fig04_geometry.png)

For a right-looking satellite with heading h and incidence θ, the LOS rate toward the satellite is
`v_LOS = U cos θ − E sin θ cos h + N sin θ sin h`.
With the mean angles (A087: θ = 40.6°, h = 350°; D021: θ = 41.7°, h = 190°):
`v_A = 0.759 U − 0.641 E − 0.113 N`, `v_D = 0.747 U + 0.655 E − 0.116 N`.
Setting N = 0 gives `U = (0.655 v_A + 0.641 v_D) / 0.976` and `E = (−0.747 v_A + 0.759 v_D) / 0.976` (script 12 uses each pixel's own angles). A northward rate N leaks into U as about −0.15 N and into E as almost nothing.

## The contrast

![Study area: shore band, inland zone and 500 m stretches](figures/paper/fig01_study_area.png)

In each 500 m stretch of shore: median velocity of the band 0–200 m from the water minus the median of the zone 300–600 m inland. Reported: the median over stretches with a 90% range from 2,000 bootstrap resamples of the stretches. The range shows along-shore spread, not the full uncertainty (stretches share atmosphere and reference).

## Round 2 (v2)

Round 1 was checksummed (SHA-256) and made read-only before round 2 ran in new folders with copied inputs; after the run, `H9 verify` confirmed all 113 round-1 files unchanged.

![Round-1 protection](figures/g15_protection.png)

| Change | Outcome |
|---|---|
| Height-correlated troposphere | Contrasts move ≤ 0.7 mm/yr |
| Ramp on a far-inland mask west of 35.555° E | Residual tilt west of the channel ≤ 1.1 mm/yr per km |
| Phase-closure unwrapping correction | Fewer isolated jumps |
| Closure-phase bias mask (`closure_phase_bias.py --nl 4 -a mask`) | 1–3% of band pixels flagged, none inland |
| Bootstrap velocity uncertainty | 4.0–4.6 mm/yr (D021), 6.3–8.4 mm/yr (A087) per pixel |
| Network variants ≤ 12 and ≤ 24 days; no troposphere | See [RESULTS.md](RESULTS.md#robustness) |
| Eight far-inland reference candidates | See [RESULTS.md](RESULTS.md#reference) |

Full change notes: [history/CHANGES_v2.1.md](history/CHANGES_v2.1.md) and [../CHANGELOG.md](../CHANGELOG.md).
