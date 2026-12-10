"""
Shared helpers for the Dead Sea scripts (12-15): read the velocity GeoTIFFs, pixel lat/lon, the lake,
distance from the water, LOS unit vectors, and referencing to a stable box.

Works with GDAL (the deadsea-hyp3 env) and falls back to rasterio if GDAL is missing.
"""
import json
import os

import numpy as np
from scipy import ndimage


def read_tif(path):
    """Return (array, geotransform 6-tuple, EPSG code as str)."""
    try:
        from osgeo import gdal, osr
        gdal.UseExceptions()
        ds = gdal.Open(path)
        srs = osr.SpatialReference(wkt=ds.GetProjection())
        srs.AutoIdentifyEPSG()
        return ds.ReadAsArray().astype(float), ds.GetGeoTransform(), str(srs.GetAuthorityCode(None))
    except ImportError:
        import rasterio
        with rasterio.open(path) as s:
            t = s.transform
            return s.read(1).astype(float), (t.c, t.a, t.b, t.f, t.d, t.e), str(s.crs.to_epsg())


def read_opt(path):
    """Array from a GeoTIFF if it exists, else None (optional layers such as velocityStd)."""
    return read_tif(path)[0] if path and os.path.exists(path) else None


def write_tif(path, arr, gt, epsg):
    """Write a single-band uint8 GeoTIFF (masks) on the same grid as the velocity GeoTIFFs."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    try:
        from osgeo import gdal, osr
        gdal.UseExceptions()
        ds = gdal.GetDriverByName("GTiff").Create(path, arr.shape[1], arr.shape[0], 1, gdal.GDT_Byte,
                                                  options=["COMPRESS=DEFLATE"])
        ds.SetGeoTransform(gt)
        srs = osr.SpatialReference()
        srs.ImportFromEPSG(int(epsg))
        ds.SetProjection(srs.ExportToWkt())
        ds.GetRasterBand(1).WriteArray(arr.astype(np.uint8))
        ds.FlushCache()
        ds = None
    except ImportError:
        import rasterio
        from rasterio.transform import Affine
        with rasterio.open(path, "w", driver="GTiff", height=arr.shape[0], width=arr.shape[1], count=1,
                           dtype="uint8", crs=f"EPSG:{epsg}",
                           transform=Affine(gt[1], gt[2], gt[0], gt[4], gt[5], gt[3])) as s:
            s.write(arr.astype(np.uint8), 1)


def lonlat(gt, epsg, shape):
    from pyproj import Transformer
    L, W = shape
    xx, yy = np.meshgrid(gt[0] + gt[1] * (np.arange(W) + 0.5), gt[3] + gt[5] * (np.arange(L) + 0.5))
    lon, lat = Transformer.from_crs(f"EPSG:{epsg}", "EPSG:4326", always_xy=True).transform(xx, yy)
    return lon, lat, xx, yy


def load_track(trk, results="results"):
    """Velocity (mm/yr), reliable mask, geotransform, EPSG for one track."""
    v, gt, epsg = read_tif(f"{results}/{trk}/velocity_{trk}.tif")
    m, _, _ = read_tif(f"{results}/{trk}/maskTempCoh_{trk}.tif")
    return v * 1000.0, m.astype(bool), gt, epsg


def los_vectors(trk, mintpy_root="mintpy_hyp3", shape=None):
    """East and up components of the ground-to-satellite LOS unit vector (MintPy convention), per pixel."""
    import h5py
    with h5py.File(f"{mintpy_root}/{trk}/inputs/geometryGeo.h5", "r") as g:
        inc, az = np.deg2rad(g["incidenceAngle"][:]), np.deg2rad(g["azimuthAngle"][:])
    e, u = -np.sin(inc) * np.sin(az), np.cos(inc)
    if shape is not None and e.shape != shape:
        raise SystemExit(f"geometry grid {e.shape} != velocity grid {shape}: re-export with H5_figures.sh")
    return e, u


def lake_and_distance(mask_any, pix_m, lake_tif=None):
    """Lake = largest unreliable region, or 1 = water in lake_tif. Returns lake mask, distance (m),
    and for every pixel the row/col of its nearest lake pixel (for along-shore segments)."""
    if lake_tif and os.path.exists(lake_tif):
        lake = read_tif(lake_tif)[0] > 0.5
    else:
        lab, n = ndimage.label(~mask_any)
        lake = lab == (np.argmax(ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))) + 1)
    dist, (ri, ci) = ndimage.distance_transform_edt(~lake, return_indices=True)
    return lake, dist * pix_m, ri, ci


def parse_box(s):
    """'S:N,W:E' -> (S, N, W, E)."""
    a, b = s.split(",")
    S, N = map(float, a.split(":"))
    W, E = map(float, b.split(":"))
    return S, N, W, E


def box_mask(lon, lat, box):
    S, N, W, E = box
    return (lat >= S) & (lat <= N) & (lon >= W) & (lon <= E)


def polygon_mask(lon, lat, aoi):
    from matplotlib.path import Path
    poly = np.array(json.load(open(aoi))["features"][0]["geometry"]["coordinates"][0])
    return Path(poly[:, :2]).contains_points(np.c_[lon.ravel(), lat.ravel()]).reshape(lon.shape), poly


def rereference(v, ok, sel):
    """Subtract the median velocity of the reference area. Returns (new v, offset removed)."""
    off = np.nanmedian(v[ok & sel])
    return v - off, off
