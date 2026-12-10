#!/usr/bin/env python
"""
F7b (v2) - Suggest SEVERAL stable reference areas: the most coherent ground away from the water and the
slide polygon, spread across the processing box. Writes them to JSON for 14_reference_test.py.

    python scripts/10_find_stable.py --mintpy mintpy_hyp3/A087
    python scripts/10_find_stable.py --mintpy mintpy_hyp3/A087 --max-lon 35.555 --top 8 --sep-m 1000

Changes from v1 (why):
  * No longer restricted to north of 31.772 N: candidates come from the whole box, at least --min-lake-dist
    from the water (v1 searched one strip and gave one point, so a subsiding terrace could not be spotted).
  * Returns --top candidates at least --sep-m apart, as areas (--half), saved to results/stable_candidates.json.
  * --max-lon / --exclude drop ground you already know is unsuitable (e.g. east of the Jordan channel, fields).
How: --pct percentile of coherence over all pairs (stays coherent in long and rainy pairs too) -> smoothed
over ~100 m -> water, slide polygon + buffer and excluded boxes removed -> greedy pick of separated maxima.
ALWAYS check each candidate in Google Earth / Sentinel-2: road, old firm terrace, bedrock = good;
mudflat, fields, palms, riverbed, fresh sediment, construction = bad. Then run 14_reference_test.py.
"""
import argparse
import json
import os
import sys

import h5py
import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from deadsea_io import box_mask, parse_box, polygon_mask  # noqa: E402


def pixel_latlon(mintpy_dir, shape, attrs):
    """Latitude/longitude of every pixel: ISCE2 radar grid, geocoded degrees, or HyP3 UTM grid."""
    geom_r = f"{mintpy_dir}/inputs/geometryRadar.h5"
    if os.path.exists(geom_r):
        with h5py.File(geom_r, "r") as g:
            return g["latitude"][:], g["longitude"][:]
    L, W = shape
    y0, dy = float(attrs["Y_FIRST"]), float(attrs["Y_STEP"])
    x0, dx = float(attrs["X_FIRST"]), float(attrs["X_STEP"])
    yy, xx = np.meshgrid(y0 + dy * (np.arange(L) + 0.5), x0 + dx * (np.arange(W) + 0.5), indexing="ij")
    epsg = str(attrs.get("EPSG", "4326"))
    if epsg in ("4326", "None") and abs(x0) <= 360:
        return yy, xx
    from pyproj import Transformer
    lon, lat = Transformer.from_crs(f"EPSG:{epsg}", "EPSG:4326", always_xy=True).transform(xx, yy)
    return lat, lon


p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--mintpy", required=True)
p.add_argument("--aoi", default="aoi/mud_aoi.geojson")
p.add_argument("--max-dt", type=int, default=999, help="use pairs up to this length (days)")
p.add_argument("--pct", type=float, default=10, help="percentile of coherence over pairs (10 = robust low end)")
p.add_argument("--water-coh", type=float, default=0.4, help="median coherence below this = water")
p.add_argument("--min-lake-dist", type=float, default=800, help="m from the water")
p.add_argument("--buffer-m", type=float, default=300, help="keep this far from the slide polygon")
p.add_argument("--max-lon", type=float, default=None, help="ignore ground east of this longitude")
p.add_argument("--exclude", action="append", default=[], help="box S:N,W:E to ignore (repeatable)")
p.add_argument("--top", type=int, default=8)
p.add_argument("--sep-m", type=float, default=1000, help="min distance between candidates")
p.add_argument("--half", type=float, default=0.002, help="half-size of each box (deg, ~200 m)")
p.add_argument("--out", default="results/stable_candidates.json")
p.add_argument("--after", default=None, help="also count unlinked pairs among those starting on/after this date "
                                              "(YYYYMMDD, e.g. the start of the time series)")
a = p.parse_args()

with h5py.File(f"{a.mintpy}/inputs/ifgramStack.h5", "r") as f:
    dates = f["date"][:].astype(str)
    attrs = dict(f.attrs)
    dt = np.array([(np.datetime64(f"{d2[:4]}-{d2[4:6]}-{d2[6:]}") - np.datetime64(f"{d1[:4]}-{d1[4:6]}-{d1[6:]}"))
                   .astype(int) for d1, d2 in dates])
    idx = np.where(dt <= a.max_dt)[0].tolist()
    stack = f["coherence"][idx]
coh = np.nanpercentile(stack, a.pct, axis=0)
med = np.nanmedian(stack, axis=0)
print(f"{a.pct:.0f}th-percentile coherence over {len(idx)} pairs with dt <= {a.max_dt} d")

lat, lon = pixel_latlon(a.mintpy, coh.shape, attrs)
in_slide, _ = polygon_mask(lon, lat, a.aoi)
step = abs(float(attrs["X_STEP"]))
pix_m = step if step > 1 else step * 111000 * np.cos(np.deg2rad(np.nanmean(lat)))

lab, n = ndimage.label(med < a.water_coh)
water = lab == (np.argmax(ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))) + 1)
dist_water = ndimage.distance_transform_edt(~water) * pix_m
near_slide = ndimage.binary_dilation(in_slide, iterations=max(1, int(round(a.buffer_m / pix_m))))
smooth = ndimage.uniform_filter(np.nan_to_num(coh), size=max(3, int(round(100 / pix_m)) | 1))

ok = np.zeros_like(in_slide)
ok[5:-5, 5:-5] = True
ok &= ~near_slide & (dist_water >= a.min_lake_dist) & np.isfinite(coh)
if a.max_lon is not None:
    ok &= lon <= a.max_lon
for b in a.exclude:
    ok &= ~box_mask(lon, lat, parse_box(b))
if not ok.any():
    raise SystemExit("No pixels left: lower --min-lake-dist or --buffer-m")

print(f"slide polygon median of that map: {np.nanmedian(coh[in_slide]):.2f} | search: >= {a.min_lake_dist:.0f} m "
      f"from water, >= {a.buffer_m:.0f} m from the polygon\n")
print(" rank      lat        lon     coherence(~100 m)   km from water")
work = np.where(ok, smooth, -1.0)
sep = int(round(a.sep_m / pix_m))
out = []
for r in range(a.top):
    i, j = np.unravel_index(np.argmax(work), work.shape)
    if work[i, j] <= 0:
        break
    la, lo = float(lat[i, j]), float(lon[i, j])
    h = a.half
    out.append(dict(name=f"S{r + 1}", lat=la, lon=lo, coherence=float(smooth[i, j]),
                    km_from_water=float(dist_water[i, j] / 1000),
                    box=f"{la - h:.4f}:{la + h:.4f},{lo - h:.4f}:{lo + h:.4f}"))
    print(f"  S{r + 1}    {la:.5f}   {lo:.5f}        {smooth[i, j]:.2f}              {dist_water[i, j] / 1000:.1f}")
    work[max(0, i - sep):i + sep + 1, max(0, j - sep):j + sep + 1] = -1.0

# v2.1: is each candidate LINKED in every pair? SNAPHU label 0 at the reference = that pair cannot be
# referenced there (this is what broke the full-winter v1 run after the 11 Dec 2025 rain). A reference
# for a series that spans the rain must be linked in all pairs.
with h5py.File(f"{a.mintpy}/inputs/ifgramStack.h5", "r") as f:
    has_cc = "connectComponent" in f
    d1 = np.array([d[0] for d in dates])
    if has_cc and out:
        print("\n rank   unlinked pairs (all dates)" + ("   unlinked pairs from " + a.after if a.after else ""))
    for c in out if has_cc else []:
        sel = box_mask(lon, lat, parse_box(c["box"]))
        rr, cc_ = np.where(sel)
        if rr.size == 0:
            continue
        r0, r1, c0, c1 = rr.min(), rr.max() + 1, cc_.min(), cc_.max() + 1
        slab = f["connectComponent"][:, r0:r1, c0:c1]
        linked = (slab[:, sel[r0:r1, c0:c1]] > 0).mean(axis=1) >= 0.5
        c["unlinked_pairs_all"], c["n_pairs_all"] = int((~linked).sum()), int(linked.size)
        line = f"  {c['name']:<5} {c['unlinked_pairs_all']:4d} of {c['n_pairs_all']}"
        if a.after:
            m = d1 >= a.after
            c["unlinked_pairs_after"], c["n_pairs_after"] = int((~linked[m]).sum()), int(m.sum())
            line += f"              {c['unlinked_pairs_after']:4d} of {c['n_pairs_after']}"
        print(line)
    if not has_cc:
        print("\n(no connectComponent in the stack: linkage not checked)")

os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
json.dump(out, open(a.out, "w"), indent=1)
print(f"\nsaved {a.out}. Check each in Google Earth / Sentinel-2, delete bad ones from the JSON, then:")
print(f"  python scripts/14_reference_test.py --candidates {a.out}")
print("Use as reference the AREA covering the candidates that agree (pass it as --ref to 13 and 11),")
print("and set mintpy.reference.lalo to the most coherent pixel inside it.")
print("For a series that includes the 11 Dec 2025 rain (full year), use only candidates with 0 unlinked pairs.")
if out and out[0]["coherence"] < 0.7:
    print("\nNOTE: even the best candidate has coherence < 0.7 - say so in the report; the reference is less certain.")
