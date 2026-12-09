#!/usr/bin/env python
"""
FAST TRACK F10c - Velocity against distance from the water's edge (main result 2 figure).

    python scripts/13_shoreline_profiles.py --asc A087 --desc D021

Uses results/<TRK>/velocity_<TRK>.tif and maskTempCoh_<TRK>.tif (written by H5_figures.sh) and the mean
LOS unit vectors from mintpy_hyp3/<TRK>/inputs/geometryGeo.h5. Combines both tracks into vertical and
east-west velocity (north-south assumed zero), finds the lake as the largest unreliable area, and plots the
median (and 25-75 % band) against distance from the water for:
  left : your slide polygon on the north shore (shore faces south -> lake-ward motion is north-south)
  right: the west shore west of 35.51 E (shore faces east -> lake-ward motion is east-west, visible)
Saves results/decomposition/shoreline_profiles.png and prints the band statistics.
"""
import argparse
import json

import h5py
import matplotlib
import numpy as np
from osgeo import gdal
from pyproj import Transformer
from scipy import ndimage

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.path import Path  # noqa: E402

gdal.UseExceptions()
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--asc", default="A087")
p.add_argument("--desc", default="D021")
p.add_argument("--aoi", default="aoi/mud_aoi.geojson")
p.add_argument("--west-lon", type=float, default=35.51)
a = p.parse_args()


def load(trk):
    ds = gdal.Open(f"results/{trk}/velocity_{trk}.tif")
    v = ds.ReadAsArray() * 1000.0
    m = gdal.Open(f"results/{trk}/maskTempCoh_{trk}.tif").ReadAsArray().astype(bool)
    with h5py.File(f"mintpy_hyp3/{trk}/inputs/geometryGeo.h5", "r") as g:
        inc, az = np.deg2rad(g["incidenceAngle"][:]), np.deg2rad(g["azimuthAngle"][:])
    return v, m, -np.sin(inc) * np.sin(az), np.cos(inc), ds


vA, mA, eA, uA, ds = load(a.asc)
vD, mD, eD, uD, _ = load(a.desc)
det = eA * uD - eD * uA
vE, vU = (vA * uD - vD * uA) / det, (eA * vD - eD * vA) / det
ok = mA & mD & np.isfinite(vE) & np.isfinite(vU)

gt = ds.GetGeoTransform()
L, W = vA.shape
xx, yy = np.meshgrid(gt[0] + gt[1] * (np.arange(W) + 0.5), gt[3] + gt[5] * (np.arange(L) + 0.5))
from osgeo import osr  # noqa: E402
srs = osr.SpatialReference(wkt=ds.GetProjection()); srs.AutoIdentifyEPSG()
lon, lat = Transformer.from_crs(f"EPSG:{srs.GetAuthorityCode(None)}", "EPSG:4326", always_xy=True).transform(xx, yy)

unrel = ~(mA | mD)
lab, n = ndimage.label(unrel)
lake = lab == (np.argmax(ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))) + 1)
dist = ndimage.distance_transform_edt(~lake) * abs(gt[1])

poly = np.array(json.load(open(a.aoi))["features"][0]["geometry"]["coordinates"][0])
in_poly = Path(poly).contains_points(np.c_[lon.ravel(), lat.ravel()]).reshape(L, W)
west = (lon < a.west_lon) & (lat < poly[:, 1].max())

edges = np.arange(0, 820, 40); mid = (edges[:-1] + edges[1:]) / 2
fig, axs = plt.subplots(1, 2, figsize=(13, 4.3))
for ax, sel, title in [(axs[0], in_poly, "North shore - slide polygon (shore faces south)"),
                       (axs[1], west, f"West shore, west of {a.west_lon} E (shore faces east)")]:
    print(f"\n{title}")
    for comp, col, name in [(vU, "tab:red", "vertical (+ up)"), (vE, "tab:blue", "east-west (+ east)")]:
        rows = []
        for lo_, hi_ in zip(edges[:-1], edges[1:]):
            x = comp[sel & ok & (dist > lo_) & (dist <= hi_)]
            rows.append((np.median(x), np.percentile(x, 25), np.percentile(x, 75)) if x.size > 30 else (np.nan,) * 3)
        r = np.array(rows)
        ax.plot(mid, r[:, 0], "o-", color=col, ms=3, label=name)
        ax.fill_between(mid, r[:, 1], r[:, 2], color=col, alpha=0.15)
        near = comp[sel & ok & (dist > 40) & (dist <= 200)]
        far = comp[sel & ok & (dist > 300) & (dist <= 600)]
        print(f"  {name:<20} 40-200 m from water: median {np.median(near):6.1f} | 300-600 m: median {np.median(far):6.1f}"
              f" | contrast {np.median(near) - np.median(far):6.1f} mm/yr")
    ax.axhline(0, color="k", lw=0.6); ax.set_ylim(-45, 45)
    ax.set_xlabel("distance from the water's edge (m)"); ax.set_ylabel("mm/yr (relative to reference)")
    ax.set_title(title, fontsize=10); ax.legend(fontsize=8)
fig.suptitle(f"Sentinel-1 {a.asc} + {a.desc}: velocity vs distance from the shoreline (median, 25-75 % band; N-S assumed 0)",
             fontsize=10)
fig.tight_layout(); fig.savefig("results/decomposition/shoreline_profiles.png", dpi=170)
print("\nsaved results/decomposition/shoreline_profiles.png")
