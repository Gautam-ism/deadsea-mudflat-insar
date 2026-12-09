#!/usr/bin/env python
"""
F10d - How much do our numbers depend on the reference? (run after H5_figures.sh, before 13)

    python scripts/14_reference_test.py --asc A087 --desc D021 --stable "31.7775:31.7795,35.5225:35.5245"
    python scripts/14_reference_test.py --asc A087_v2 --desc D021_v2 --candidates results/stable_candidates.json

What it does, per track (line of sight, mm/yr, relative to the current reference):
  1. Fits a plane to reliable land far from the water (--min-lake-dist). A gradient of several mm/yr per km
     that has the SAME sign in both tracks is vertical-like: a tropospheric/orbital ramp or broad real motion.
     Opposite signs would point to east-west motion.
  2. Splits the far-inland land into tiles (--tile-m) and lists the velocity of the most coherent ones,
     or of the candidate boxes written by 10_find_stable.py (--candidates).
  3. Shows that zone-to-zone contrasts do NOT change when the reference changes (only absolute rates do),
     and how big the absolute shift is for each candidate.
Saves results/reference_test/{tiles.csv, tiles_map.png} and prints a short verdict.

InSAR alone cannot prove a reference is stable. Agreement between several independent, coherent,
firm-ground candidates is the best this data can give; GNSS or a corner reflector is the real test.
"""
import argparse
import json
import os
import sys

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from deadsea_io import box_mask, lake_and_distance, load_track, lonlat, parse_box, read_tif  # noqa: E402

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--asc", default="A087")
p.add_argument("--desc", default="D021")
p.add_argument("--results", default="results")
p.add_argument("--stable", default="31.7775:31.7795,35.5225:35.5245", help="current reference box S:N,W:E")
p.add_argument("--candidates", help="JSON from 10_find_stable.py (else automatic tiles)")
p.add_argument("--lake", help="optional GeoTIFF, 1 = water (else: largest unreliable area)")
p.add_argument("--min-lake-dist", type=float, default=800, help="m from water for 'far inland'")
p.add_argument("--tile-m", type=float, default=500)
p.add_argument("--top", type=int, default=15)
p.add_argument("--max-lon", type=float, default=None,
               help="leave out ground east of this longitude (e.g. 35.555, east of the Jordan channel)")
p.add_argument("--outdir", default=None, help="output folder (default: <results>/reference_test)")
a = p.parse_args()

vA, mA, gt, epsg = load_track(a.asc, a.results)
vD, mD, _, _ = load_track(a.desc, a.results)
lon, lat, xx, yy = lonlat(gt, epsg, vA.shape)
pix = abs(gt[1])
ok = mA & mD & np.isfinite(vA) & np.isfinite(vD)
lake, dist, _, _ = lake_and_distance(mA | mD, pix, a.lake)
far_all = ok & (dist > a.min_lake_dist)
far = far_all & (lon <= a.max_lon) if a.max_lon is not None else far_all

tc = None
tcs = [f"{a.results}/{t}/temporalCoherence_{t}.tif" for t in (a.asc, a.desc)]
if all(os.path.exists(f) for f in tcs):
    tc = np.minimum(read_tif(tcs[0])[0], read_tif(tcs[1])[0])

out = a.outdir or f"{a.results}/reference_test"
os.makedirs(out, exist_ok=True)

# 1) planar ramp on far-inland land (v2.1: with and without the ground east of --max-lon, to see whether
#    the "ramp" is really the step across the Jordan channel)
def plane(m, label):
    X = np.c_[np.ones(m.sum()), (xx[m] - xx[m].mean()) / 1000, (yy[m] - yy[m].mean()) / 1000]
    g = {}
    print(f"1) Plane fitted to reliable land > {a.min_lake_dist:.0f} m from the water, {label} ({m.sum()} pixels)")
    for name, v in [(a.asc, vA), (a.desc, vD)]:
        c, *_ = np.linalg.lstsq(X, v[m], rcond=None)
        res = v[m] - X @ c
        g[name] = c[1:]
        print(f"   {name}: east gradient {c[1]:+.1f}, north gradient {c[2]:+.1f} mm/yr per km; "
              f"residual IQR {np.subtract(*np.percentile(res, [75, 25])):.1f} mm/yr")
    return g

if a.max_lon is not None:
    plane(far_all, "whole box")
grads = plane(far, f"west of {a.max_lon} E" if a.max_lon is not None else "whole box")
same = np.all(np.sign(grads[a.asc]) == np.sign(grads[a.desc]))
mag = max(np.abs(np.r_[grads[a.asc], grads[a.desc]]))
if mag > 2:
    print(f"   -> gradients up to {mag:.1f} mm/yr/km, {'same' if same else 'opposite'} sign in both tracks: "
          f"{'vertical-like ramp (troposphere/orbit, or broad real motion)' if same else 'check for east-west motion'}."
          " Across the 4.6 km polygon that is up to ~" f"{mag * 4.6:.0f} mm/yr: use deramp/tropo correction"
          " and local (segment-wise) contrasts in 13_shoreline_profiles.py.")

# 2) candidate areas
rows = []
if a.candidates:
    for i, c in enumerate(json.load(open(a.candidates))):
        sel = ok & box_mask(lon, lat, parse_box(c["box"]))
        if sel.sum() > 5:
            rows.append(dict(name=c.get("name", f"cand{i + 1}"), lat=lat[sel].mean(), lon=lon[sel].mean(),
                             n=int(sel.sum()), tcoh=np.nanmedian(tc[sel]) if tc is not None else np.nan,
                             v_asc=np.median(vA[sel]), v_desc=np.median(vD[sel]),
                             dist_km=np.median(dist[sel]) / 1000))
else:
    n = int(round(a.tile_m / pix))
    L, W = vA.shape
    for i in range(0, L - n + 1, n):
        for j in range(0, W - n + 1, n):
            b = (slice(i, i + n), slice(j, j + n))
            sel = far[b]
            if sel.sum() > 0.5 * n * n:
                rows.append(dict(name=f"tile_{i}_{j}", lat=lat[b][sel].mean(), lon=lon[b][sel].mean(), n=int(sel.sum()),
                                 tcoh=np.nanmedian(tc[b][sel]) if tc is not None else np.nan,
                                 v_asc=np.median(vA[b][sel]), v_desc=np.median(vD[b][sel]),
                                 dist_km=np.median(dist[b][sel]) / 1000))
T = pd.DataFrame(rows).sort_values("tcoh", ascending=False)
T.to_csv(f"{out}/tiles.csv", index=False)
top = T.head(a.top)
print(f"\n2) Most coherent far-inland areas (LOS mm/yr relative to the current reference):")
print(top.round({"lat": 4, "lon": 4, "tcoh": 3, "v_asc": 1, "v_desc": 1, "dist_km": 2}).to_string(index=False))
print(f"   spread among them: {a.asc} {top.v_asc.min():.1f} to {top.v_asc.max():.1f}, "
      f"{a.desc} {top.v_desc.min():.1f} to {top.v_desc.max():.1f} mm/yr")

# 3) reference independence of contrasts
ref = ok & box_mask(lon, lat, parse_box(a.stable))
okw = ok & (lon <= a.max_lon) if a.max_lon is not None else ok
band, inland = okw & (dist > 0) & (dist <= 200), okw & (dist > 300) & (dist <= 600)
print("\n3) Size of the shift if another reference is used (shore band 0-200 m vs inland 300-600 m):")
print("   reference        asc band   asc contrast   desc band   desc contrast")
for name, sel in [("current", ref)] + [(r.name, ok & (np.hypot(lat - r.lat, (lon - r.lon) * 0.85) < 0.002))
                                      for r in top.head(5).itertuples()]:
    oA, oD = np.median(vA[sel]), np.median(vD[sel])
    print(f"   {name:<15} {np.median(vA[band]) - oA:8.1f} {np.median(vA[band]) - np.median(vA[inland]):12.1f}"
          f" {np.median(vD[band]) - oD:11.1f} {np.median(vD[band]) - np.median(vD[inland]):13.1f}")
print("   -> the contrast columns cannot change: a reference only adds a constant. What matters is the spread")
print(f"      of the band rate across candidates: absolute rates are only known within that range.")
sp = max(top.v_asc.max() - top.v_asc.min(), top.v_desc.max() - top.v_desc.min())
print(f"\nVERDICT: candidate references disagree by up to {sp:.0f} mm/yr (LOS). "
      + ("Quote absolute rates as a range, or not at all, until GNSS ties them down." if sp > 5 else
         "They agree within 5 mm/yr: an area reference over them is defensible."))

# map
fig, axs = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True)
for ax, col, name in [(axs[0], "v_asc", a.asc), (axs[1], "v_desc", a.desc)]:
    ax.imshow(np.where(lake, 1, np.nan), extent=[lon.min(), lon.max(), lat.min(), lat.max()], cmap="Blues", vmin=0, vmax=2)
    sc = ax.scatter(T.lon, T.lat, c=T[col], s=40, cmap="RdBu_r", vmin=-30, vmax=30, edgecolor="k", lw=0.3)
    ax.plot(*[(lambda b: [[b[2], b[3], b[3], b[2], b[2]], [b[0], b[0], b[1], b[1], b[0]]])(parse_box(a.stable))][0],
            color="lime", lw=2)
    ax.set_title(f"{name}: far-inland tiles, LOS mm/yr vs current reference (green)", fontsize=9)
    ax.set_xlabel("lon")
fig.colorbar(sc, ax=axs, shrink=0.8, label="mm/yr")
axs[0].set_ylabel("lat")
fig.savefig(f"{out}/tiles_map.png", dpi=160, bbox_inches="tight")
print(f"\nsaved {out}/tiles.csv and {out}/tiles_map.png")
