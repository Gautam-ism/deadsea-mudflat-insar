#!/usr/bin/env python
"""
FAST TRACK F7b - Suggest a stable reference area: the most coherent ground OUTSIDE the slide polygon,
away from the shoreline. Prints candidate points, a ready --stable box for 07_coherence_analysis.py
and the mintpy.reference.lalo line for the MintPy template.

    python scripts/10_find_stable.py --mintpy mintpy_hyp3/A087
    python scripts/10_find_stable.py --mintpy mintpy_hyp3/A087 --min-lat 31.775 --buffer-m 500

How: 10th-percentile coherence over ALL pairs (so a point must stay coherent in long pairs and in the
rain-event pairs, not only in dry 6-day pairs) -> smoothed over ~100 m -> slide polygon plus a buffer
removed -> best points north of --min-lat, at least ~500 m apart.
ALWAYS check each candidate in Google Earth: road / buildings / old firm terrace = good;
mudflat, fields, palms, riverbed, fresh sediment = bad.
"""
import argparse
import json
import os

import h5py
import numpy as np
from matplotlib.path import Path
from scipy import ndimage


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
p.add_argument("--min-lat", type=float, default=31.772, help="only search north of this latitude")
p.add_argument("--buffer-m", type=float, default=300, help="keep this far from the slide polygon")
p.add_argument("--top", type=int, default=5)
p.add_argument("--half", type=float, default=0.002, help="half-size of the suggested box (deg, ~200 m)")
a = p.parse_args()

with h5py.File(f"{a.mintpy}/inputs/ifgramStack.h5", "r") as f:
    dates = f["date"][:].astype(str)
    attrs = dict(f.attrs)
    dt = np.array([(np.datetime64(f"{d2[:4]}-{d2[4:6]}-{d2[6:]}") - np.datetime64(f"{d1[:4]}-{d1[4:6]}-{d1[6:]}"))
                   .astype(int) for d1, d2 in dates])
    idx = np.where(dt <= a.max_dt)[0]
    coh = np.nanpercentile(f["coherence"][idx.tolist()], a.pct, axis=0)
print(f"{a.pct:.0f}th-percentile coherence over {len(idx)} pairs with dt <= {a.max_dt} d")

lat, lon = pixel_latlon(a.mintpy, coh.shape, attrs)
poly = np.array(json.load(open(a.aoi))["features"][0]["geometry"]["coordinates"][0])
in_slide = Path(poly).contains_points(np.c_[lon.ravel(), lat.ravel()]).reshape(coh.shape)

step = abs(float(attrs["X_STEP"]))
pix_m = step if step > 1 else step * 111000 * np.cos(np.deg2rad(np.nanmean(lat)))
buf = max(1, int(round(a.buffer_m / pix_m)))
near_slide = ndimage.binary_dilation(in_slide, iterations=buf)
smooth = ndimage.uniform_filter(np.nan_to_num(coh), size=max(3, int(round(100 / pix_m)) | 1))

edge = np.zeros_like(in_slide)
edge[5:-5, 5:-5] = True
ok = edge & ~near_slide & (lat >= a.min_lat) & np.isfinite(coh)
if not ok.any():
    raise SystemExit("No pixels left: lower --min-lat or --buffer-m")

print(f"slide polygon (median of that map): {np.nanmedian(coh[in_slide]):.2f} | "
      f"search area: north of {a.min_lat} N, >= {a.buffer_m:.0f} m from the polygon\n")
print(" rank      lat        lon     coherence(~100 m)   km from polygon")
work = np.where(ok, smooth, -1.0)
sep = int(round(500 / pix_m))
yy, xx = np.nonzero(in_slide)
best = []
for r in range(a.top):
    i, j = np.unravel_index(np.argmax(work), work.shape)
    if work[i, j] <= 0:
        break
    dist = np.min(np.hypot(yy - i, xx - j)) * pix_m / 1000
    best.append((lat[i, j], lon[i, j], smooth[i, j]))
    print(f"  {r + 1}     {lat[i, j]:.5f}   {lon[i, j]:.5f}        {smooth[i, j]:.2f}              {dist:.1f}")
    work[max(0, i - sep):i + sep + 1, max(0, j - sep):j + sep + 1] = -1.0

la, lo, c = best[0]
h = a.half
print("\nCheck these points in Google Earth (Add > Placemark, paste lat/lon). Then, for the best FIRM-ground one:")
print(f'  --stable "{la - h:.4f}:{la + h:.4f},{lo - h:.4f}:{lo + h:.4f}"')
print(f"  mintpy.reference.lalo = {la:.5f}, {lo:.5f}")
if c < 0.7:
    print("\nNOTE: even the best candidate has coherence < 0.7 - say so in the report; the reference is less certain.")
