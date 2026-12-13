# Results

All numbers come from `reference_outputs/` (run of 8–9 Dec 2026); the tests in `tests/` check that the headline values below match those files. Rates cover 12/14 Dec 2025 – 26/29 Apr 2026 and are contrasts unless stated.

## Pair networks

![Every interferogram](figures/paper/fig03_network.png)

Each arc is one pair (taller = longer), coloured by its median coherence on the slide; dashed line: the 11 Dec 2025 rain.

## 1. Coherence

![Coherence against pair length and through time](figures/paper/fig05_coherence.png)

| Pair length (days) | 1 | 6 | 12 | 18 | 24 | 30 | 36 | 42 | 48 |
|---|---|---|---|---|---|---|---|---|---|
| Slide, A087 | – | 0.91 | 0.88 | 0.85 | 0.81 | 0.77 | 0.68 | 0.59 | 0.57 |
| Slide, D021 | 0.94 | 0.91 | 0.89 | 0.85 | 0.81 | – | – | – | – |
| Stable, A087 | – | 0.99 | 0.99 | 0.97 | 0.95 | 0.92 | 0.86 | 0.82 | 0.84 |

- Slide coherence falls about 0.008 per day from 6 to 48 days and is the same in both tracks; in the median 48-day pair 86% of slide pixels stay above 0.3.
- Four drops, each recovering in the next 6-day pair. **Mid-November (12–18 Nov ascending, 14–20 Nov descending): slide only, both tracks, during light rain (8–9 mm, ERA5)** (A087 0.69 vs stable 0.95; D021 0.79 vs 0.97). 24–30 Nov, 11 Dec and 18–24 Mar: regional. On 11 Dec the stable terrace fell to 0.31–0.32 while the slide kept 0.53–0.66.
- Rain vs 6-day slide coherence: Spearman ρ = −0.62 (A087), −0.54 (D021); 24–30 Dec had 55 mm (ERA5) and kept 0.90.

![Coherence matrices](figures/paper/figA1_coherence_matrix.png)

## 2. Velocity maps

![v2 LOS velocity, ascending, descending and their difference](figures/paper/fig06_los_maps.png)

Positive = toward the satellite. Descending minus ascending is mostly east–west motion (vertical looks almost the same to both tracks). Ground east of 35.555° E, across the Jordan channel, reads 27–35 mm/yr lower with a sharp step and is left out.

## 3. Shore contrasts

![Profiles from the water and per-stretch contrasts](figures/paper/fig07_shore_contrasts.png)

| Band − inland, mm/yr | Ascending LOS | Descending LOS | Vertical | East–west (+east) |
|---|---|---|---|---|
| West shore (6 stretches) | −25.2 (−35.2 to −10.9) | −2.7 (−10.4 to −0.5) | −20.7 (−29.3 to −12.4) | +21.2 (+9.0 to +27.6) |
| North shore (9 stretches) | +0.1 (−8.3 to +2.5) | −15.5 (−25.1 to −11.8) | −19.0 (−20.6 to −11.0) | −14.1 (−18.8 to −3.4) |

![Why the west shore is convincing and the north shore is not](figures/paper/fig10_two_track.png)

- **West shore (firm).** The shore faces ESE. Ascending reads strongly negative and descending only slightly: sinking plus motion toward the lake, about 21 and 21 mm/yr.
- **North shore (provisional).** West of 35.53° E both tracks sink (median −11.6 asc, −15.1 desc, LOS). Between 35.53° and 35.555° E only descending does (−15.5; asc +2.5). The decomposed "westward" −14 mm/yr cannot be lake-ward motion: the shore faces south (181–199°), and southward motion is almost invisible to both tracks. Likely causes are track-specific: unwrapping at the water's edge, or moisture phase differing between the dawn (descending) and evening (ascending) passes. No straight burst-seam step was found.

## 4. Whole-polygon time series

![Slide polygon vs stable box](figures/paper/figA2_timeseries.png)

Averaged over the whole ~4 km² polygon, the slide differs little from the stable box (−3.2 mm/yr A087, −0.9 mm/yr D021): the motion is concentrated in the band near the water.

## Robustness

![Effect of each variant on the 0-200 m contrasts](figures/paper/fig08_robustness.png)

| Test | Result |
|---|---|
| Pairs ≤ 24 vs ≤ 48 days | ≤ 1.4 mm/yr |
| Pairs ≤ 12 days only | 3–5 mm/yr more subsidence in 3 of 8 comparisons (short-pair bias) |
| No troposphere correction | ≤ 0.7 mm/yr |
| Closure-phase bias mask | 1–3% of band pixels, none inland |
| Residual tilt west of the channel | ≤ 1.1 mm/yr per km |
| Round-1 definition recomputed on v2 | within 1.3 mm/yr of round 1 |

## Reference

![Reference candidates](figures/paper/fig09_reference.png)

All eight far-inland candidates read 10–38 mm/yr higher than the round-1 reference point, in both tracks, so that terrace probably sinks. The candidates disagree by up to 19 mm/yr; measured from them, the shore band reads −17 to −37 mm/yr LOS. A reference adds a constant to every pixel, so it moves rates but not contrasts. Only candidate S2 (31.7641 N, 35.5000 E) stays connected in all 204 ascending pairs, so it is the candidate for a full-year series.

## Limitations

| Limitation | What would fix it |
|---|---|
| One winter (~4.5 months of velocity) | Full year; archive since 2015 |
| North-shore track disagreement | Per-track, per-date contrasts; local unwrapping with a shoreline mask |
| No absolute rates | GNSS tie or corner reflector |
| 4–8 mm/yr per-pixel uncertainty | Longer series; more pixels |
| North = 0 in the decomposition | Repeat LiDAR; azimuth offsets |
| 20 m pixels; mixed land/water at the edge | Local processing with fewer looks; LiDAR DEM |
| Nov – early Dec not in the velocity | A reference connected in every pair (S2) |
| ERA5 rain is coarse | Israel Meteorological Service stations |
