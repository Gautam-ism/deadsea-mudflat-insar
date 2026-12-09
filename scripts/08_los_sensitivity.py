#!/usr/bin/env python
"""
STEP 13 (PROCEDURE.md) - How much of the slide's motion can each track actually see?

Run after MintPy load_data, from the project root:
    python scripts/08_los_sensitivity.py --mintpy processing/A087/mintpy --tag A087 --aspect 180 --slope 3   (ISCE2)
    python scripts/08_los_sensitivity.py --mintpy mintpy_hyp3/A087 --tag A087 --aspect 180 --slope 3         (HyP3)

--aspect : downslope direction in degrees clockwise from north (180 = moving due south, toward the lake)
--slope  : local slope of the moving surface in degrees (measure from Google Earth / LiDAR / DEM)

MintPy convention: incidenceAngle from vertical; azimuthAngle = angle of the LOS vector
(ground -> satellite) from north, anti-clockwise positive. Then
   d_LOS = dE * (-sin(inc) sin(az)) + dN * (sin(inc) cos(az)) + dU * cos(inc)
(positive = motion toward the satellite).
"""
import argparse
import os

import h5py
import json
import numpy as np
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
p.add_argument("--aspect", type=float, default=180.0)
p.add_argument("--slope", type=float, default=3.0)
a = p.parse_args()

geom = f"{a.mintpy}/inputs/geometryRadar.h5"
if not os.path.exists(geom):
    geom = f"{a.mintpy}/inputs/geometryGeo.h5"          # HyP3 route (already geocoded)
with h5py.File(geom, "r") as g:
    inc = g["incidenceAngle"][:]
    az = g["azimuthAngle"][:]
    attrs = dict(g.attrs)
lat, lon = pixel_latlon(a.mintpy, inc.shape, attrs)
poly = np.array(json.load(open(a.aoi))["features"][0]["geometry"]["coordinates"][0])
m = Path(poly).contains_points(np.c_[lon.ravel(), lat.ravel()]).reshape(lat.shape)
inc_d, az_d = np.nanmean(inc[m]), np.nanmean(az[m])
i, z = np.deg2rad(inc_d), np.deg2rad(az_d)

los = np.array([-np.sin(i) * np.sin(z), np.sin(i) * np.cos(z), np.cos(i)])   # E, N, U coefficients
asp, slp = np.deg2rad(a.aspect), np.deg2rad(a.slope)
down = np.array([np.cos(slp) * np.sin(asp), np.cos(slp) * np.cos(asp), -np.sin(slp)])  # unit downslope vector

print(f"Track {a.tag}: mean incidence {inc_d:.1f} deg, LOS azimuth (MintPy) {az_d:.1f} deg")
print(f"LOS sensitivity  East: {los[0]:+.2f}   North: {los[1]:+.2f}   Up: {los[2]:+.2f}")
print(f"Downslope motion (aspect {a.aspect:.0f} deg, slope {a.slope:.0f} deg): "
      f"1.0 m of slide -> {np.dot(los, down):+.3f} m in LOS  ({100*abs(np.dot(los, down)):.0f}% visible)")
print(f"Pure subsidence: 1.0 m down -> {-los[2]:+.3f} m in LOS")
print("\nSensitivity to downslope motion for other aspects (same slope):")
for asp_deg in range(0, 360, 45):
    t = np.deg2rad(asp_deg)
    dv = np.array([np.cos(slp) * np.sin(t), np.cos(slp) * np.cos(t), -np.sin(slp)])
    print(f"  aspect {asp_deg:3d} deg : {np.dot(los, dv):+.2f}")
