#!/usr/bin/env python
"""
FAST TRACK F6 - Cut every HyP3 product of one track to the same small grid around the AOI.

MintPy needs all interferograms on an identical grid. Each HyP3 pair is geocoded separately, so the
rasters are re-cut here to one box (AOI + stable margin, from aoi/extents.txt MINTPY_SUBSET_LALO)
on one aligned 20 m UTM grid. Writes *_clipped.tif next to each original file.

  python hyp3/H3_clip_to_aoi.py --track A087
"""
import argparse
import glob
import os
import re
from collections import Counter

import numpy as np
from osgeo import gdal, osr

gdal.UseExceptions()
osr.UseExceptions()

SUFFIXES = ["_unw_phase", "_corr", "_conncomp", "_dem", "_lv_theta", "_lv_phi", "_water_mask"]

p = argparse.ArgumentParser()
p.add_argument("--track", required=True)
p.add_argument("--extents", default="aoi/extents.txt")
p.add_argument("--overwrite", action="store_true")
a = p.parse_args()

# ---- box in lat/lon from extents.txt  (S:N,W:E) ----
txt = open(a.extents).read()
m = re.search(r'MINTPY_SUBSET_LALO="([\d.]+):([\d.]+),([\d.]+):([\d.]+)"', txt)
S, N, W, E = map(float, m.groups())

prods = sorted(d for d in glob.glob(f"data_hyp3/{a.track}/*") if os.path.isdir(d))
unw = [f for d in prods for f in glob.glob(f"{d}/*_unw_phase.tif")]
if not unw:
    raise SystemExit(f"No *_unw_phase.tif under data_hyp3/{a.track}/ - run H2_download.py first")

# ---- common projection (most frequent EPSG) and pixel size ----
def epsg_of(f):
    srs = osr.SpatialReference(wkt=gdal.Open(f).GetProjection())
    try:
        srs.AutoIdentifyEPSG()
    except Exception:                                  # noqa: BLE001
        pass
    code = srs.GetAuthorityCode(None)
    if code is None:
        raise SystemExit(f"Cannot read the EPSG code of {f}")
    return code

epsgs = Counter(epsg_of(f) for f in unw)
epsg = epsgs.most_common(1)[0][0]
res = abs(gdal.Open(unw[0]).GetGeoTransform()[1])
print(f"{len(prods)} products | EPSG {dict(epsgs)} -> using EPSG:{epsg} | pixel {res:.0f} m")

# ---- AOI box -> UTM bounds ----
src = osr.SpatialReference(); src.ImportFromEPSG(4326)
dst = osr.SpatialReference(); dst.ImportFromEPSG(int(epsg))
for s in (src, dst):
    s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
tr = osr.CoordinateTransformation(src, dst)
lons, lats = np.meshgrid(np.linspace(W, E, 11), np.linspace(S, N, 11))
xy = np.array([tr.TransformPoint(float(x), float(y))[:2] for x, y in zip(lons.ravel(), lats.ravel())])
bounds = (xy[:, 0].min(), xy[:, 1].min(), xy[:, 0].max(), xy[:, 1].max())
print(f"clip box (UTM): {np.round(bounds, 1)}")

done = skipped = 0
for d in prods:
    for suf in SUFFIXES:
        for f in glob.glob(f"{d}/*{suf}.tif"):
            out = f.replace(".tif", "_clipped.tif")
            if os.path.exists(out) and not a.overwrite:
                skipped += 1
                continue
            gdal.Warp(out, f, format="GTiff", dstSRS=f"EPSG:{epsg}", outputBounds=bounds,
                      xRes=res, yRes=res, targetAlignedPixels=True, resampleAlg="near",
                      creationOptions=["COMPRESS=DEFLATE"])
            done += 1

# ---- sanity check: all clipped unw rasters same size, AOI covered ----
clipped = sorted(glob.glob(f"data_hyp3/{a.track}/*/*_unw_phase_clipped.tif"))
shapes = Counter((gdal.Open(f).RasterYSize, gdal.Open(f).RasterXSize) for f in clipped)
print(f"wrote {done}, skipped {skipped} existing | unw grids (rows, cols): {dict(shapes)}")
if len(shapes) > 1:
    print("WARNING: grids differ - re-run with --overwrite")
low = []
for f in clipped:
    ds = gdal.Open(f)
    arr = ds.GetRasterBand(1).ReadAsArray()
    nod = ds.GetRasterBand(1).GetNoDataValue()
    valid = np.isfinite(arr) & (arr != 0) if nod is None else (arr != nod) & np.isfinite(arr)
    if valid.mean() < 0.8:
        low.append((os.path.basename(f), round(float(valid.mean()), 2)))
if low:
    print("Pairs with <80% valid pixels in the box (burst edge or water?):")
    for x in low:
        print("  ", x)
print("Next:  bash hyp3/H4_run_mintpy.sh", a.track, "load")
