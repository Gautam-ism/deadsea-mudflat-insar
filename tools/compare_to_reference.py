#!/usr/bin/env python3
"""Compare a new run's results with the published reference outputs.

Usage (from the repository root, after running the pipeline):
    python tools/compare_to_reference.py                 # results/ vs reference_outputs/
    python tools/compare_to_reference.py --results /path/to/results --strict

For every table that exists in both places it matches rows on their key columns and reports the
largest absolute difference in each numeric column. For every GeoTIFF that exists in both places
(GDAL needed) it reports the median and 95th-percentile absolute difference over pixels valid in
both. Nothing is written; the exit code is 1 with --strict if any tolerance is exceeded.

What to expect: HyP3 reruns the same ISCE2 processing, but software updates between orders,
re-ordered orbit files or a different MintPy version can move numbers slightly. Contrasts within
about 1 mm/yr and coherence within about 0.02 mean the run reproduced.
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

# (results path, reference path, key columns, tolerance for numeric columns)
TABLES = [
    ("A087/coherence_pairs.csv", "v1/A087/coherence_pairs.csv", ["date1", "date2"], 0.02),
    ("D021/coherence_pairs.csv", "v1/D021/coherence_pairs.csv", ["date1", "date2"], 0.02),
    ("A087/ts_slide_vs_stable.csv", "v1/A087/ts_slide_vs_stable.csv", ["date"], 1.0),
    ("D021/ts_slide_vs_stable.csv", "v1/D021/ts_slide_vs_stable.csv", ["date"], 1.0),
    ("A087_v2/ts_slide_vs_stable.csv", "v2/A087_v2/ts_slide_vs_stable.csv", ["date"], 1.0),
    ("D021_v2/ts_slide_vs_stable.csv", "v2/D021_v2/ts_slide_vs_stable.csv", ["date"], 1.0),
    ("v2/profiles/shoreline_profiles_v2_area.csv", "v2/profiles/shoreline_profiles_v2_area.csv",
     ["zone", "component", "band"], 1.0),
    ("v2/profiles/shoreline_segments_v2_area.csv", "v2/profiles/shoreline_segments_v2_area.csv",
     ["zone", "component", "band", "segment"], 1.0),
    ("v2/profiles/network_test.csv", "v2/profiles/network_test.csv",
     ["variant", "zone", "component", "band"], 1.0),
    ("v2/reference_test/tiles.csv", "v2/reference_test/tiles.csv", ["name"], 1.0),
]
RASTERS = [
    ("A087/velocity_A087.tif", "v1/A087/velocity_A087.tif", 1.0),
    ("D021/velocity_D021.tif", "v1/D021/velocity_D021.tif", 1.0),
    ("A087_v2/velocity_A087_v2.tif", "v2/A087_v2/velocity_A087_v2.tif", 1.0),
    ("D021_v2/velocity_D021_v2.tif", "v2/D021_v2/velocity_D021_v2.tif", 1.0),
]
SKIP = {"n", "n_band", "n_inland", "n_segments", "dt_days"}   # counts: reported only if they differ


def compare_table(new, ref, keys, tol):
    a, b = pd.read_csv(new), pd.read_csv(ref)
    keys = [k for k in keys if k in a.columns and k in b.columns]
    m = a.merge(b, on=keys, how="outer", suffixes=("_new", "_ref"), indicator=True)
    only_new, only_ref = (m._merge == "left_only").sum(), (m._merge == "right_only").sum()
    both = m[m._merge == "both"]
    worst, lines = 0.0, []
    for c in b.columns:
        if c in keys or f"{c}_new" not in both or not np.issubdtype(b[c].dtype, np.number):
            continue
        d = (pd.to_numeric(both[f"{c}_new"], errors="coerce") - pd.to_numeric(both[f"{c}_ref"], errors="coerce")).abs()
        if d.notna().any():
            mx = float(d.max())
            if c in SKIP:
                if mx > 0:
                    lines.append(f"      {c}: counts differ (max {mx:g})")
                continue
            worst = max(worst, mx)
            lines.append(f"      {c:24s} max |diff| {mx:9.3f}" + ("   <-- over tolerance" if mx > tol else ""))
    status = "OK" if worst <= tol and not only_new and not only_ref else "CHECK"
    head = f"  [{status}] {new}  rows matched {len(both)}, only new {only_new}, only reference {only_ref}"
    return status, [head] + lines


def compare_raster(new, ref, tol):
    try:
        from osgeo import gdal
    except ImportError:
        return "SKIP", [f"  [SKIP] {new}: GDAL not installed"]
    x = gdal.Open(new).ReadAsArray().astype(float)
    y = gdal.Open(ref).ReadAsArray().astype(float)
    if x.shape != y.shape:
        return "CHECK", [f"  [CHECK] {new}: grid {x.shape} differs from reference {y.shape}"]
    ok = np.isfinite(x) & np.isfinite(y) & (x != 0) & (y != 0)
    d = np.abs(x[ok] - y[ok])
    if d.size == 0:
        return "CHECK", [f"  [CHECK] {new}: no pixel valid in both"]
    med, p95 = float(np.median(d)), float(np.percentile(d, 95))
    status = "OK" if med <= tol else "CHECK"
    return status, [f"  [{status}] {new}  {d.size} pixels, median |diff| {med:.3f}, 95th pct {p95:.3f}"]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--results", default="results")
    p.add_argument("--reference", default="reference_outputs")
    p.add_argument("--strict", action="store_true", help="exit 1 if anything is over tolerance")
    a = p.parse_args()
    n, bad = 0, 0
    print(f"Comparing {a.results}/ with {a.reference}/")
    for rel_new, rel_ref, keys, tol in TABLES:
        new, ref = os.path.join(a.results, rel_new), os.path.join(a.reference, rel_ref)
        if os.path.exists(new) and os.path.exists(ref):
            status, lines = compare_table(new, ref, keys, tol)
            n += 1; bad += status != "OK"
            print("\n".join(lines))
    for rel_new, rel_ref, tol in RASTERS:
        new, ref = os.path.join(a.results, rel_new), os.path.join(a.reference, rel_ref)
        if os.path.exists(new) and os.path.exists(ref):
            status, lines = compare_raster(new, ref, tol)
            n += status != "SKIP"; bad += status == "CHECK"
            print("\n".join(lines))
    if n == 0:
        print("Nothing to compare: run the pipeline first (see docs/REPRODUCE.md).")
        return 0
    print(f"\n{n} outputs compared, {bad} to check.")
    return 1 if (a.strict and bad) else 0


if __name__ == "__main__":
    sys.exit(main())
