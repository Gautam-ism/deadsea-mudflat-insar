#!/usr/bin/env python
"""
FAST TRACK F10b - Combine ascending + descending LOS velocities into VERTICAL and EAST-WEST velocity.

    python scripts/12_decompose_asc_desc.py --asc mintpy_hyp3/A087 --desc mintpy_hyp3/D021 \
           --stable "31.7775:31.7795,35.5225:35.5245"

Per pixel it solves   v_LOS = e*v_east + u*v_up   for both tracks (2 equations, 2 unknowns), with the
MintPy unit vector e = -sin(inc)*sin(az), u = cos(inc). North-south motion is assumed ZERO (Sentinel-1
sees only ~11% of it) - state this in the report. Both tracks must use the same reference point and grid.
Only pixels reliable in BOTH tracks (maskTempCoh) and on land are used.
Saves results/decomposition/vertical_east_maps.png and prints slide-vs-stable statistics.
"""
import argparse
import json
import os

import h5py
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.path import Path  # noqa: E402


def pixel_latlon(attrs, shape):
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


def read_track(d):
    with h5py.File(f"{d}/velocity.h5", "r") as f:
        v = f["velocity"][:] * 1000.0
        attrs = dict(f.attrs)
    with h5py.File(f"{d}/maskTempCoh.h5", "r") as f:
        m = f["mask"][:].astype(bool)
    with h5py.File(f"{d}/inputs/geometryGeo.h5", "r") as g:
        inc, az = np.deg2rad(g["incidenceAngle"][:]), np.deg2rad(g["azimuthAngle"][:])
    with h5py.File(f"{d}/inputs/ifgramStack.h5", "r") as f:
        d12 = f["date"][:].astype(str)
        dt = np.array([(pd.Timestamp(str(b)) - pd.Timestamp(str(a))).days for a, b in d12])
        land = np.nanmedian(f["coherence"][np.where(dt <= 12)[0].tolist()], axis=0) >= 0.4
    return v, m & land, -np.sin(inc) * np.sin(az), np.cos(inc), attrs


p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--asc", required=True)
p.add_argument("--desc", required=True)
p.add_argument("--stable", required=True)
p.add_argument("--aoi", default="aoi/mud_aoi.geojson")
a = p.parse_args()
os.makedirs("results/decomposition", exist_ok=True)

vA, mA, eA, uA, attrs = read_track(a.asc)
vD, mD, eD, uD, attrsD = read_track(a.desc)
if vA.shape != vD.shape:
    raise SystemExit("Tracks are on different grids - re-clip them with the same box")
if (attrs.get("REF_Y"), attrs.get("REF_X")) != (attrsD.get("REF_Y"), attrsD.get("REF_X")):
    print("WARNING: the two tracks use different reference pixels")

det = eA * uD - eD * uA
v_east = (vA * uD - vD * uA) / det
v_up = (eA * vD - eD * vA) / det
ok = mA & mD & np.isfinite(v_east) & np.isfinite(v_up)
print(f"mean unit vectors  A: east {np.nanmean(eA):+.2f} up {np.nanmean(uA):.2f} | "
      f"D: east {np.nanmean(eD):+.2f} up {np.nanmean(uD):.2f}")

lat, lon = pixel_latlon(attrs, vA.shape)
poly = np.array(json.load(open(a.aoi))["features"][0]["geometry"]["coordinates"][0])
in_slide = Path(poly).contains_points(np.c_[lon.ravel(), lat.ravel()]).reshape(vA.shape)
(s0, s1), (w0, w1) = [tuple(map(float, x.split(":"))) for x in a.stable.split(",")]
in_stable = (lat >= s0) & (lat <= s1) & (lon >= w0) & (lon <= w1)

print(f"pixels reliable in both tracks: slide {(in_slide & ok).sum()} of {in_slide.sum()}, "
      f"stable {(in_stable & ok).sum()} of {in_stable.sum()}")
for name, comp in [("VERTICAL (+ up)", v_up), ("EAST-WEST (+ east)", v_east)]:
    sl, st = comp[in_slide & ok], comp[in_stable & ok]
    print(f"{name:<20} slide median {np.median(sl):6.1f} (5..95%: {np.percentile(sl, 5):6.1f} .. "
          f"{np.percentile(sl, 95):5.1f}) | stable median {np.median(st):5.1f}  mm/yr")
# strongest subsiding part of the slide
if (in_slide & ok).sum() > 50:
    thr = np.percentile(v_up[in_slide & ok], 10)
    print(f"most-subsiding 10% of slide pixels: vertical <= {thr:.1f} mm/yr")

fig, axs = plt.subplots(1, 2, figsize=(16, 5))
for ax, comp, title in [(axs[0], v_up, "Vertical velocity (mm/yr, + up)"),
                        (axs[1], v_east, "East-west velocity (mm/yr, + east)")]:
    im = ax.pcolormesh(lon, lat, np.where(ok, comp, np.nan), cmap="RdBu", vmin=-40, vmax=40, shading="auto")
    ax.plot(poly[:, 0], poly[:, 1], "k-", lw=1.3)
    ax.plot([w0, w1, w1, w0, w0], [s0, s0, s1, s1, s0], "g-", lw=1.3)
    ax.set_aspect(1 / np.cos(np.deg2rad(31.76))); ax.set_title(title)
    plt.colorbar(im, ax=ax)
fig.suptitle("Ascending A087 + descending D021 combined (north-south motion assumed zero); relative to the reference point")
fig.tight_layout(); fig.savefig("results/decomposition/vertical_east_maps.png", dpi=200)
print("saved results/decomposition/vertical_east_maps.png")
