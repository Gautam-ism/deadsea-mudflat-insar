#!/usr/bin/env python
"""
F10c (v2.1) - Velocity against distance from the water's edge, and band-minus-inland contrasts.

    python scripts/13_shoreline_profiles.py --asc A087 --desc D021
    python scripts/13_shoreline_profiles.py --asc A087_v2 --desc D021_v2 --max-lon 35.555 \
        --ref "31.776:31.784,35.515:35.528" --outdir results/v2/profiles --tag v2_area --save-lake results/v2/lake.tif

What it reports, for the north shore (slide polygon) and the west shore:
  * profiles in 20 m bins from 0 m (vertical and east-west, both tracks combined, north-south assumed 0);
  * LOCAL contrasts: the shore is cut into --seg-m along-shore segments; in each, band minus inland is taken,
    then the median over segments with a bootstrap 90% interval over segments. This interval is the
    along-shore spread; segments share atmosphere, so it is not a full uncertainty;
  * contrasts for the v2 band (0-200 m) AND the v1 band (40-200 m), so v1 and v2 can be compared;
  * contrasts in line of sight for each track separately (needed when the tracks' networks differ);
  * if present: median velocity uncertainty (velocityStd_<TRK>.tif) and the share of pixels flagged by the
    closure-phase mask (maskClosurePhase_<TRK>.tif) in the band and inland.
Writes <outdir>/shoreline_profiles[_tag].png, shoreline_profiles[_tag].csv (summary) and
shoreline_segments[_tag].csv (one row per segment; used by 15_network_test.py for paired comparisons).
--save-lake writes the lake mask it used; pass it back with --lake to every run you want to compare, so that
all runs use identical distances and segments.

v2.1 changes: --outdir (default keeps v1's results/decomposition), v1-band and per-track LOS contrasts,
per-segment CSV, --save-lake, velocityStd and closure-phase summaries.
"""
import argparse
import os
import sys

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from deadsea_io import (box_mask, lake_and_distance, load_track, lonlat, los_vectors,  # noqa: E402
                        parse_box, polygon_mask, read_opt, rereference, write_tif)

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--asc", default="A087")
p.add_argument("--desc", default="D021")
p.add_argument("--geom-asc", help="MintPy folder name holding the asc geometry (default: --asc)")
p.add_argument("--geom-desc", help="MintPy folder name holding the desc geometry (default: --desc)")
p.add_argument("--results", default="results")
p.add_argument("--mintpy-root", default="mintpy_hyp3")
p.add_argument("--aoi", default="aoi/mud_aoi.geojson")
p.add_argument("--west-lon", type=float, default=35.51)
p.add_argument("--max-lon", type=float, default=None, help="ignore pixels east of this longitude")
p.add_argument("--ref", default=None, help="stable AREA S:N,W:E to re-reference both tracks to")
p.add_argument("--lake", default=None, help="GeoTIFF on the same grid, 1 = water")
p.add_argument("--save-lake", default=None, help="write the lake mask used here to this GeoTIFF")
p.add_argument("--band", default="0:200", help="near-shore band, m")
p.add_argument("--band-v1", default="40:200", help="v1 band, reported alongside for comparison")
p.add_argument("--inland", default="300:600", help="inland comparison zone, m")
p.add_argument("--bin-m", type=float, default=20)
p.add_argument("--seg-m", type=float, default=500, help="along-shore segment length for local contrasts")
p.add_argument("--min-pix", type=int, default=10, help="min pixels per zone per segment")
p.add_argument("--outdir", default=None, help="output folder (default: <results>/decomposition)")
p.add_argument("--tag", default="")
a = p.parse_args()
outdir = a.outdir or f"{a.results}/decomposition"

vA, mA, gt, epsg = load_track(a.asc, a.results)
vD, mD, _, _ = load_track(a.desc, a.results)
eA, uA = los_vectors(a.geom_asc or a.asc, a.mintpy_root, vA.shape)
eD, uD = los_vectors(a.geom_desc or a.desc, a.mintpy_root, vD.shape)
sA = read_opt(f"{a.results}/{a.asc}/velocityStd_{a.asc}.tif")
sD = read_opt(f"{a.results}/{a.desc}/velocityStd_{a.desc}.tif")
cpA = read_opt(f"{a.results}/{a.asc}/maskClosurePhase_{a.asc}.tif")
cpD = read_opt(f"{a.results}/{a.desc}/maskClosurePhase_{a.desc}.tif")
lon, lat, xx, yy = lonlat(gt, epsg, vA.shape)
pix = abs(gt[1])

okA, okD = mA & np.isfinite(vA), mD & np.isfinite(vD)
if a.ref:
    sel = box_mask(lon, lat, parse_box(a.ref))
    vA, oA = rereference(vA, okA, sel)
    vD, oD = rereference(vD, okD, sel)
    print(f"re-referenced to area {a.ref}: removed {oA:+.1f} ({a.asc}) and {oD:+.1f} ({a.desc}) mm/yr LOS, "
          f"{(okA & okD & sel).sum()} pixels")

det = eA * uD - eD * uA
vE, vU = (vA * uD - vD * uA) / det, (eA * vD - eD * vA) / det
ok = okA & okD & np.isfinite(vE) & np.isfinite(vU)
if a.max_lon is not None:
    east = lon > a.max_lon
    ok &= ~east
    okA &= ~east
    okD &= ~east

lake, dist, ri, ci = lake_and_distance(mA | mD, pix, a.lake)
if a.save_lake:
    write_tif(a.save_lake, lake, gt, epsg)
    print(f"lake mask saved: {a.save_lake} (pass it with --lake to runs you compare with this one)")
shore_x, shore_y = xx[ri, ci], yy[ri, ci]          # nearest water pixel, for along-shore segments
in_poly, poly = polygon_mask(lon, lat, a.aoi)
west = (lon < a.west_lon) & (lat < poly[:, 1].max())

zone = lambda s: tuple(map(float, s.split(":")))
BAND, BAND1, INL = zone(a.band), zone(a.band_v1), zone(a.inland)
edges = np.arange(0, 800 + a.bin_m, a.bin_m)
mid = (edges[:-1] + edges[1:]) / 2
rng = np.random.default_rng(0)
rows_csv, rows_seg = [], []


def within(z):
    return (dist > z[0]) & (dist <= z[1])


def local_contrasts(comp, okc, sel, seg, band):
    """(segment, band median - inland median, n_band, n_inland) for every segment with enough pixels."""
    out = []
    for s in np.unique(seg[sel & okc]):
        S = sel & okc & (seg == s)
        nb, ni = comp[S & within(band)], comp[S & within(INL)]
        if nb.size >= a.min_pix and ni.size >= a.min_pix:
            out.append((int(s), float(np.median(nb) - np.median(ni)), nb.size, ni.size))
    return out


def boot90(x):
    if len(x) < 3:
        return np.nan, np.nan
    b = np.median(rng.choice(x, (2000, len(x))), axis=1)
    return tuple(np.percentile(b, [5, 95]))


comps = [("vertical (+ up)", vU, ok), ("east-west (+ east)", vE, ok),
         (f"LOS {a.asc}", vA, okA), (f"LOS {a.desc}", vD, okD)]

fig, axs = plt.subplots(1, 2, figsize=(13, 4.3))
for ax, sel, title, along in [(axs[0], in_poly, "North shore - slide polygon (shore faces south)", shore_x),
                              (axs[1], west, f"West shore, west of {a.west_lon} E (shore faces east)", shore_y)]:
    zname = "North shore" if title.startswith("North") else "West shore"
    print(f"\n{title}")
    seg = np.floor((along - np.nanmin(along[sel])) / a.seg_m).astype(int)
    for name, comp, okc in comps:
        if name.startswith(("vertical", "east")):
            col = "tab:red" if name.startswith("vertical") else "tab:blue"
            prof = []
            for lo_, hi_ in zip(edges[:-1], edges[1:]):
                x = comp[sel & okc & (dist > lo_) & (dist <= hi_)]
                prof.append((np.median(x), np.percentile(x, 25), np.percentile(x, 75)) if x.size >= 10
                            else (np.nan, np.nan, np.nan))
            r = np.array(prof)
            ax.plot(mid, r[:, 0], "o-", color=col, ms=2.5, label=name)
            ax.fill_between(mid, r[:, 1], r[:, 2], color=col, alpha=0.15)
        for bname, band in [("band", BAND), ("band_v1", BAND1)]:
            loc = local_contrasts(comp, okc, sel, seg, band)
            vals = np.array([c for _, c, _, _ in loc])
            lo90, hi90 = boot90(vals)
            nb, ni = comp[sel & okc & within(band)], comp[sel & okc & within(INL)]
            glob_c = np.median(nb) - np.median(ni) if nb.size and ni.size else np.nan
            med = np.median(vals) if vals.size else np.nan
            print(f"  {name:<20} {bname:<7} {band[0]:.0f}-{band[1]:.0f} m: local contrast {med:6.1f} mm/yr "
                  f"[90%: {lo90:.1f}, {hi90:.1f}] over {vals.size} segments | polygon-wide {glob_c:6.1f} "
                  f"| band {np.median(nb) if nb.size else np.nan:6.1f}, inland {np.median(ni) if ni.size else np.nan:6.1f}")
            rows_csv.append(dict(zone=zname, component=name, band=f"{band[0]:.0f}-{band[1]:.0f}",
                                 band_median=np.median(nb) if nb.size else np.nan,
                                 inland_median=np.median(ni) if ni.size else np.nan,
                                 n_segments=vals.size, local_contrast=med, ci90_low=lo90, ci90_high=hi90,
                                 global_contrast=glob_c))
            rows_seg += [dict(zone=zname, component=name, band=f"{band[0]:.0f}-{band[1]:.0f}", segment=s,
                              contrast=c, n_band=n1, n_inland=n2) for s, c, n1, n2 in loc]
    near0 = vU[sel & ok & (dist > 0) & (dist <= 40)]
    print(f"  vertical in the first 0-40 m: {np.median(near0) if near0.size else np.nan:6.1f} mm/yr (n={near0.size}); "
          "mixed land/water pixels at the edge, read with care")
    for trk, s_, cp_, okc in [(a.asc, sA, cpA, okA), (a.desc, sD, cpD, okD)]:
        parts = []
        if s_ is not None:
            parts.append("velocity std band {:.1f} / inland {:.1f} mm/yr".format(
                np.nanmedian(s_[sel & okc & within(BAND)]) * 1000, np.nanmedian(s_[sel & okc & within(INL)]) * 1000))
        if cp_ is not None:
            parts.append("closure-phase flagged band {:.0f}% / inland {:.0f}%".format(
                100 * np.mean(cp_[sel & okc & within(BAND)] < 0.5), 100 * np.mean(cp_[sel & okc & within(INL)] < 0.5)))
        if parts:
            print(f"  {trk}: " + "; ".join(parts))
    ax.axhline(0, color="k", lw=0.6)
    ax.set_ylim(-45, 45)
    ax.axvspan(*BAND, color="0.9", zorder=0)
    ax.axvspan(*INL, color="0.95", zorder=0)
    ax.set_xlabel("distance from the water's edge (m)")
    ax.set_ylabel("mm/yr (relative to " + ("reference area" if a.ref else "reference point") + ")")
    ax.set_title(title, fontsize=10)
    ax.legend(fontsize=8)

fig.suptitle(f"Sentinel-1 {a.asc} + {a.desc}: velocity vs distance from the shoreline "
             f"(median, 25-75 % band, {a.bin_m:.0f} m bins; N-S assumed 0)", fontsize=10)
fig.tight_layout()
os.makedirs(outdir, exist_ok=True)
suf = f"_{a.tag}" if a.tag else ""
fig.savefig(f"{outdir}/shoreline_profiles{suf}.png", dpi=170)
pd.DataFrame(rows_csv).to_csv(f"{outdir}/shoreline_profiles{suf}.csv", index=False)
pd.DataFrame(rows_seg).to_csv(f"{outdir}/shoreline_segments{suf}.csv", index=False)
print(f"\nsaved {outdir}/shoreline_profiles{suf}.png, .csv and shoreline_segments{suf}.csv")
