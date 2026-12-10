#!/usr/bin/env python
"""
FAST TRACK F8b - Numbers and figures for main result 2 (deformation): slide polygon vs stable box.

    python scripts/11_velocity_summary.py --mintpy mintpy_hyp3/A087 --tag A087 --stable "31.7760:31.7800,35.5220:35.5260"

Prints (reliable pixels only = maskTempCoh):
  * share of slide pixels that are reliable
  * LOS velocity (mm/yr) inside the slide polygon and inside the stable box
  * a vertical estimate assuming purely vertical motion: v_LOS / cos(incidence)
Saves in results/<tag>/:
  velocity_map_polygon.png   velocity map in lat/lon with the slide polygon, stable box and reference point
  ts_slide_vs_stable.png/csv median cumulative LOS displacement per date (slide vs stable) + rain bars
Sign (MintPy): positive = towards the satellite (uplift), negative = away (subsidence).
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
p.add_argument("--tag", required=True)
p.add_argument("--stable", required=True, help='"S:N,W:E" in degrees, e.g. "31.7760:31.7800,35.5220:35.5260"')
p.add_argument("--aoi", default="aoi/mud_aoi.geojson")
p.add_argument("--rain", default="ancillary/rain_daily.csv")
a = p.parse_args()
out = f"results/{a.tag}"
os.makedirs(out, exist_ok=True)
m = a.mintpy

with h5py.File(f"{m}/velocity.h5", "r") as f:
    vel = f["velocity"][:] * 1000.0                          # mm/yr
    attrs = dict(f.attrs)
with h5py.File(f"{m}/maskTempCoh.h5", "r") as f:
    rel = f["mask"][:].astype(bool)
geom = f"{m}/inputs/geometryRadar.h5" if os.path.exists(f"{m}/inputs/geometryRadar.h5") else f"{m}/inputs/geometryGeo.h5"
with h5py.File(geom, "r") as g:
    inc = g["incidenceAngle"][:]

lat, lon = pixel_latlon(m, vel.shape, attrs)
poly = np.array(json.load(open(a.aoi))["features"][0]["geometry"]["coordinates"][0])
in_slide = Path(poly).contains_points(np.c_[lon.ravel(), lat.ravel()]).reshape(vel.shape)
(s0, s1), (w0, w1) = [tuple(map(float, x.split(":"))) for x in a.stable.split(",")]
in_stable = (lat >= s0) & (lat <= s1) & (lon >= w0) & (lon <= w1)

# remove open water (lake) from the polygon: median coherence of short pairs below 0.4 = water
with h5py.File(f"{m}/inputs/ifgramStack.h5", "r") as f:
    d12 = f["date"][:].astype(str)
    dt_all = np.array([(pd.Timestamp(str(b)) - pd.Timestamp(str(x))).days for x, b in d12])
    land = np.nanmedian(f["coherence"][np.where(dt_all <= 12)[0].tolist()], axis=0) >= 0.4
in_poly = in_slide.copy()
in_slide = in_poly & land
print(f"slide polygon: {in_poly.sum()} pixels = {in_slide.sum()} land + {(in_poly & ~land).sum()} lake (excluded)")


def stats(name, sel, v):
    x = v[sel & rel & np.isfinite(v)]
    if x.size == 0:
        print(f"  {name:<28} no reliable pixels")
        return np.nan
    print(f"  {name:<28} n={x.size:5d}  median {np.median(x):7.1f}  5%..95% {np.percentile(x, 5):7.1f} .. "
          f"{np.percentile(x, 95):6.1f}  mm/yr")
    return float(np.median(x))


try:                                                   # REF_LAT/LON are UTM metres for HyP3 -> use REF_Y/X
    ry, rx = int(attrs["REF_Y"]), int(attrs["REF_X"])
    ref_la, ref_lo = float(lat[ry, rx]), float(lon[ry, rx])
except (KeyError, ValueError, IndexError):
    ref_la = ref_lo = np.nan
print(f"== {a.tag}: reference point {ref_la:.5f}, {ref_lo:.5f} | "
      f"{attrs.get('START_DATE', '?')} -> {attrs.get('END_DATE', '?')}")
print(f"reliable slide pixels (maskTempCoh): {100 * (in_slide & rel).sum() / in_slide.sum():.0f}% "
      f"of {in_slide.sum()} | stable box: {100 * (in_stable & rel).sum() / max(1, in_stable.sum()):.0f}% of {in_stable.sum()}")
print("LOS velocity (positive = towards satellite, negative = away / subsidence):")
v_sl = stats("slide polygon", in_slide, vel)
v_st = stats("stable box", in_stable, vel)
print(f"  slide minus stable (medians): {v_sl - v_st:.1f} mm/yr")
vert = vel / np.cos(np.deg2rad(inc))
print("Vertical estimate IF motion were purely vertical (v_LOS / cos(inc)):")
stats("slide polygon, vertical", in_slide, vert)
print(f"  mean incidence angle over slide: {np.nanmean(inc[in_slide]):.1f} deg")

# ---------- map with polygon ----------
fig, ax = plt.subplots(figsize=(10, 4.8))
show = np.where(rel, vel, np.nan)
lim = np.nanpercentile(np.abs(show[np.isfinite(show)]), 98) if np.isfinite(show).any() else 10
ax.pcolormesh(lon, lat, np.where(rel, np.nan, 1.0), cmap="Greys", vmin=0, vmax=3, shading="auto")
im = ax.pcolormesh(lon, lat, show, cmap="RdBu", vmin=-lim, vmax=lim, shading="auto")
ax.plot(poly[:, 0], poly[:, 1], "k-", lw=1.5, label="slide polygon")
ax.contour(lon, lat, land.astype(int), levels=[0.5], colors="0.3", linewidths=0.8, linestyles="--")
ax.plot([w0, w1, w1, w0, w0], [s0, s0, s1, s1, s0], "g-", lw=1.5, label="stable box")
if np.isfinite(ref_la):
    ax.plot(ref_lo, ref_la, "ks", ms=6, mfc="yellow", label="reference point")
plt.colorbar(im, ax=ax, label="LOS velocity (mm/yr), + towards satellite")
ax.set_xlabel("Longitude"); ax.set_ylabel("Latitude"); ax.set_aspect(1 / np.cos(np.deg2rad(31.76)))
ax.set_title(f"{a.tag}: LOS velocity, reliable pixels (grey = unreliable)")
ax.legend(loc="upper right", fontsize=8)
fig.tight_layout(); fig.savefig(f"{out}/velocity_map_polygon.png", dpi=200); plt.close(fig)

# ---------- time series: slide vs stable ----------
# v2.1: the final corrected file is timeseries_demErr.h5 in v1 but e.g. timeseries_tropHgt_ramp_demErr.h5 in v2
import glob  # noqa: E402
_ts = sorted(glob.glob(f"{m}/timeseries*_demErr.h5"), key=os.path.getmtime)
ts_file = _ts[-1] if _ts else f"{m}/timeseries.h5"
print(f"   time series file: {os.path.basename(ts_file)}")
with h5py.File(ts_file, "r") as f:
    dates = pd.to_datetime([d.decode() if isinstance(d, bytes) else str(d) for d in f["date"][:]])
    ts = f["timeseries"][:] * 1000.0                         # mm
sl = np.array([np.nanmedian(t[in_slide & rel]) if (in_slide & rel).any() else np.nan for t in ts])
st = np.array([np.nanmedian(t[in_stable & rel]) if (in_stable & rel).any() else np.nan for t in ts])
pd.DataFrame(dict(date=dates.date, slide_mm=sl.round(2), stable_mm=st.round(2))).to_csv(f"{out}/ts_slide_vs_stable.csv", index=False)

fig, ax = plt.subplots(figsize=(11, 4.2))
ax.plot(dates, sl, "o-", color="tab:red", label="slide polygon (median)")
ax.plot(dates, st, "s-", color="tab:green", label="stable box (median)")
ax.axhline(0, color="k", lw=0.5)
ax.set_ylabel("Cumulative LOS displacement (mm)")
ax.set_title(f"{a.tag}: {os.path.basename(ts_file)} - negative = away from satellite")
if os.path.exists(a.rain):
    r = pd.read_csv(a.rain, parse_dates=["date"])
    ax2 = ax.twinx(); ax2.bar(r.date, r.precip_mm, width=1, color="tab:blue", alpha=0.3); ax2.set_ylabel("ERA5 rain (mm/day)")
ax.legend(loc="lower left")
fig.tight_layout(); fig.savefig(f"{out}/ts_slide_vs_stable.png", dpi=200); plt.close(fig)
print(f"cumulative median LOS displacement over the period: slide {sl[-1] - sl[0]:.1f} mm, stable {st[-1] - st[0]:.1f} mm")
print(f"saved {out}/velocity_map_polygon.png, ts_slide_vs_stable.png/.csv")
