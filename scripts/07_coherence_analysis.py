#!/usr/bin/env python
"""
STEP 11 (PROCEDURE.md) - Coherence analysis (MAIN RESULT 1): where/when/why does Sentinel-1 lose coherence on the mudflats?

Run AFTER MintPy 'load_data' (ifgramStack.h5 exists), from the project root:
    python scripts/07_coherence_analysis.py --mintpy processing/A087/mintpy --tag A087   (ISCE2 route)
    python scripts/07_coherence_analysis.py --mintpy mintpy_hyp3/A087 --tag A087         (HyP3 route)

Uses:
    <mintpy>/inputs/ifgramStack.h5      (coherence of every pair)
    <mintpy>/inputs/geometryRadar.h5    (ISCE2 route: latitude/longitude of each pixel)
                                        HyP3 route: pixel positions from the UTM grid attributes
    aoi/mud_aoi.geojson                 (slide polygon)
    ancillary/rain_daily.csv            (from 06_rainfall.py; optional)
Stable reference box: set --stable "S:N,W:E" to a patch of firm, non-moving ground you identified
(roads/buildings/older terraces north of the mudflats). Default is a guess north of the AOI - CHECK IT.

Outputs (results/<tag>/):
    coherence_pairs.csv           per pair: dates, dt, mean coherence slide/stable, % pixels > 0.3
    coh_vs_time.png               coherence of each pair drawn as a bar spanning its two dates + rain
    coh_vs_dt.png                 coherence vs temporal baseline (decorrelation curve)
    coh_maps_examples.png         coherence maps of best / median / worst pairs
"""
import argparse
import json
import os

import h5py
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.path import Path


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
        return yy, xx                                   # already lat/lon
    from pyproj import Transformer                      # UTM (HyP3) -> lat/lon
    lon, lat = Transformer.from_crs(f"EPSG:{epsg}", "EPSG:4326", always_xy=True).transform(xx, yy)
    return lat, lon

p = argparse.ArgumentParser()
p.add_argument("--mintpy", required=True)
p.add_argument("--tag", required=True)
p.add_argument("--aoi", default="aoi/mud_aoi.geojson")
p.add_argument("--stable", default="31.778:31.788,35.500:35.520",
               help="S:N,W:E of a STABLE patch (verify in Google Earth / velocity map!)")
p.add_argument("--rain", default="ancillary/rain_daily.csv")
p.add_argument("--thr", type=float, default=0.3)
p.add_argument("--water-thr", type=float, default=0.4, help="median short-pair coherence below this = lake")
a = p.parse_args()

out = f"results/{a.tag}"
os.makedirs(out, exist_ok=True)

# ---------- read stack ----------
with h5py.File(f"{a.mintpy}/inputs/ifgramStack.h5", "r") as f:
    dates = f["date"][:].astype(str)                 # (N, 2)
    coh = f["coherence"]
    N = coh.shape[0]
    geo_attrs = dict(f.attrs)
    coh_stack = coh[:]                               # small AOI -> fits in memory

# ---------- lat/lon of every pixel ----------
lat, lon = pixel_latlon(a.mintpy, coh_stack.shape[1:], geo_attrs)

# ---------- masks ----------
poly = json.load(open(a.aoi))["features"][0]["geometry"]["coordinates"][0]
path = Path(np.array(poly))
in_slide = path.contains_points(np.c_[lon.ravel(), lat.ravel()]).reshape(lat.shape)
s0, s1 = map(float, a.stable.split(",")[0].split(":"))
w0, w1 = map(float, a.stable.split(",")[1].split(":"))
in_stable = (lat >= s0) & (lat <= s1) & (lon >= w0) & (lon <= w1)
# ---------- remove open water (the lake) from the polygon ----------
# Water never becomes coherent: its median coherence over short pairs stays near the ~0.25 noise floor,
# while bare land is ~0.9. Pixels below --water-thr are treated as lake and left out of the slide statistics.
dt_all = np.array([(pd.Timestamp(str(b)) - pd.Timestamp(str(x))).days for x, b in dates])
short = dt_all <= 12
land = np.nanmedian(coh_stack[short], axis=0) >= a.water_thr
in_poly = in_slide.copy()
in_slide = in_poly & land
print(f"slide polygon: {in_poly.sum()} pixels = {in_slide.sum()} land + {(in_poly & ~land).sum()} water "
      f"({100 * (in_poly & ~land).mean() / max(in_poly.mean(), 1e-9):.0f}% of the polygon is lake, excluded)")
print(f"pixels used: slide (land only) {in_slide.sum()},  stable box {in_stable.sum()}")
if in_stable.sum() == 0:
    raise SystemExit("Stable box has no pixels inside the MintPy subset - change --stable")

# ---------- per-pair statistics ----------
rows = []
for i in range(N):
    d1, d2 = pd.to_datetime(dates[i, 0]), pd.to_datetime(dates[i, 1])
    c = coh_stack[i]
    rows.append(dict(date1=d1.date(), date2=d2.date(), dt_days=(d2 - d1).days,
                     coh_slide=np.nanmean(c[in_slide]), coh_stable=np.nanmean(c[in_stable]),
                     pct_slide_above_thr=100 * np.nanmean(c[in_slide] > a.thr)))
df = pd.DataFrame(rows)

rain = None
if os.path.exists(a.rain):
    rain = pd.read_csv(a.rain, parse_dates=["date"])
    def rain_between(r):
        m = (rain.date > pd.Timestamp(r.date1)) & (rain.date <= pd.Timestamp(r.date2))
        return rain.loc[m, "precip_mm"].sum()
    df["rain_mm_between"] = df.apply(rain_between, axis=1)
df.to_csv(f"{out}/coherence_pairs.csv", index=False)
print(df.describe().to_string())

# ---------- figure 1: coherence through time ----------
fig, ax = plt.subplots(figsize=(12, 4.5))
for _, r in df.iterrows():
    x = [pd.Timestamp(r.date1), pd.Timestamp(r.date2)]
    ax.plot(x, [r.coh_slide] * 2, color="tab:red", alpha=0.7, lw=2)
    ax.plot(x, [r.coh_stable] * 2, color="tab:green", alpha=0.7, lw=2)
ax.plot([], [], color="tab:red", lw=2, label="slide polygon (mean)")
ax.plot([], [], color="tab:green", lw=2, label="stable reference (mean)")
ax.set_ylabel("Mean coherence")
ax.set_ylim(0, 1)
if rain is not None:
    ax2 = ax.twinx()
    ax2.bar(rain.date, rain.precip_mm, width=1, color="tab:blue", alpha=0.35, label="rain (mm/day)")
    ax2.set_ylabel("Rain (mm/day)")
ax.legend(loc="upper left")
ax.set_title(f"{a.tag}: coherence of each interferogram (bar spans its two dates)")
fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(f"{out}/coh_vs_time.png", dpi=200)

# ---------- figure 2: decorrelation vs temporal baseline ----------
fig, ax = plt.subplots(figsize=(6, 4.5))
sc = ax.scatter(df.dt_days, df.coh_slide, c=df.get("rain_mm_between", None), cmap="Blues",
                edgecolor="k", label="slide")
ax.scatter(df.dt_days, df.coh_stable, marker="^", facecolor="none", edgecolor="tab:green", label="stable")
if "rain_mm_between" in df:
    plt.colorbar(sc, ax=ax, label="rain between dates (mm)")
ax.set_xlabel("Temporal baseline (days)"); ax.set_ylabel("Mean coherence"); ax.set_ylim(0, 1)
ax.legend(); ax.set_title(f"{a.tag}: coherence vs temporal baseline")
fig.tight_layout(); fig.savefig(f"{out}/coh_vs_dt.png", dpi=200)

# ---------- figure 3: example coherence maps ----------
order = df.coh_slide.sort_values().index
picks = {"worst": order[0], "median": order[len(order) // 2], "best": order[-1]}
fig, axs = plt.subplots(1, 3, figsize=(15, 4))
for ax, (k, i) in zip(axs, picks.items()):
    im = ax.imshow(coh_stack[i], vmin=0, vmax=1, cmap="gray")
    ax.contour(in_poly.astype(int), levels=[0.5], colors="r", linewidths=1)
    ax.set_title(f"{k}: {dates[i,0]}_{dates[i,1]}  (slide {df.coh_slide[i]:.2f})")
    ax.axis("off")
fig.colorbar(im, ax=axs, shrink=0.8, label="coherence")
fig.savefig(f"{out}/coh_maps_examples.png", dpi=200, bbox_inches="tight")
print(f"saved figures and table in {out}/")
