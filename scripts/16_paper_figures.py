#!/usr/bin/env python
"""
Figures of the assignment report (Figures 1-10, A1 and A2), drawn in one plain journal style.

    python scripts/16_paper_figures.py --dem data_hyp3/A087/<pair>/<pair>_dem_clipped.tif

Inputs, all in this repository except the DEM:
  reference_outputs/v2/                       round-2 velocities, masks, lake mask, profiles/, reference_test/, logs/
  reference_outputs/v1/{A087,D021}/coherence_pairs.csv   per-pair coherence (script 07)
  aoi/mud_aoi.geojson                          slide polygon
  aoi/naturalearth_inset.geojson               Natural Earth land and lakes for the location inset (public domain)
  --dem   any HyP3 *_dem_clipped.tif (Copernicus GLO-30 on the 311 x 453 grid). Optional: without it the maps
          have a plain background instead of a hillshade.

Writes PNGs to --outdir (default docs/figures/paper). Before drawing, it recomputes the per-stretch shore-band
contrasts and stops if they differ from reference_outputs/v2/profiles/shoreline_segments_v2_area.csv.
"""
import argparse
import json
import os
import re
import sys

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.lines as mlines
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource, ListedColormap
from matplotlib.patches import Arc, PathPatch
from matplotlib.path import Path as MPath
from matplotlib.ticker import FuncFormatter
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from deadsea_io import (box_mask, lake_and_distance, load_track, lonlat, parse_box,  # noqa: E402
                        polygon_mask, read_tif, rereference)

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--results", default="reference_outputs/v2")
p.add_argument("--coherence", default="reference_outputs/v1", help="folder with A087/ and D021/coherence_pairs.csv")
p.add_argument("--aoi", default="aoi/mud_aoi.geojson")
p.add_argument("--inset", default="aoi/naturalearth_inset.geojson")
p.add_argument("--dem", default=None, help="HyP3 *_dem_clipped.tif on the same grid (for the hillshade)")
p.add_argument("--outdir", default="docs/figures/paper")
a = p.parse_args()
os.makedirs(a.outdir, exist_ok=True)

# ---------------------------------------------------------------- style
CTR = {"A": "#1f5fa8", "D": "#d6791f"}          # ascending blue, descending orange, in every figure
LAKEC = "#cfe2ef"
plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans", "Helvetica", "DejaVu Sans"],
    "font.size": 8, "axes.titlesize": 9, "axes.labelsize": 9, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "legend.fontsize": 7, "legend.frameon": False, "axes.titlelocation": "left",
    "axes.linewidth": 0.7, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
    "savefig.dpi": 400, "savefig.bbox": "tight", "savefig.pad_inches": 0.03, "pdf.fonttype": 42})


def letter(ax, s, dx=-0.18, dy=1.02):
    ax.text(dx, dy, s, transform=ax.transAxes, fontsize=10, fontweight="bold", ha="left", va="bottom")


def save(fig, name, dpi=400):
    path = os.path.join(a.outdir, name)
    fig.savefig(path, dpi=dpi)
    plt.close(fig)
    print("saved", path)


def degE(v, _):
    return f"{v:.2f}°E"


def degN(v, _):
    return f"{v:.2f}°N"


# ---------------------------------------------------------------- data
vA, mA, gt, epsg = load_track("A087_v2", a.results)
vD, mD, _, _ = load_track("D021_v2", a.results)
lon, lat, xx, yy = lonlat(gt, epsg, vA.shape)
okA0, okD0 = mA & np.isfinite(vA), mD & np.isfinite(vD)
ref_area = box_mask(lon, lat, parse_box("31.776:31.784,35.515:35.528"))
rA, _ = rereference(vA, okA0, ref_area)
rD, _ = rereference(vD, okD0, ref_area)
okA, okD = okA0 & (lon <= 35.555), okD0 & (lon <= 35.555)
lake, dist, ri, ci = lake_and_distance(mA | mD, abs(gt[1]), f"{a.results}/lake.tif")
shore_x, shore_y = xx[ri, ci], yy[ri, ci]
in_poly, poly = polygon_mask(lon, lat, a.aoi)
west = (lon < 35.51) & (lat < poly[:, 1].max())
coh = {t: pd.read_csv(f"{a.coherence}/{t}/coherence_pairs.csv", parse_dates=["date1", "date2"]) for t in ("A087", "D021")}

if a.dem:
    dem = read_tif(a.dem)[0]
    if dem.shape != vA.shape:
        raise SystemExit(f"DEM grid {dem.shape} differs from the velocity grid {vA.shape}: use a *_dem_clipped.tif")
    hs = LightSource(azdeg=315, altdeg=40).hillshade(ndimage.gaussian_filter(dem, 1.0), vert_exag=4, dx=20, dy=20)
else:
    hs = np.full(vA.shape, 0.93)
    print("no --dem: maps drawn without a hillshade")
MAPW, MAPE, MAPS, MAPN = 35.4918, 35.5805, 31.7386, 31.7924
ASP = 1 / np.cos(np.deg2rad(31.765))


def within(z):
    return (dist > z[0]) & (dist <= z[1])


def basemap(ax):
    ax.pcolormesh(lon, lat, hs, cmap="gray", vmin=0, vmax=1, shading="auto", rasterized=True, zorder=0)
    ax.pcolormesh(lon, lat, np.ma.masked_where(~lake, lake.astype(float)), cmap=ListedColormap([LAKEC]),
                  shading="auto", rasterized=True, zorder=1)
    ax.set_xlim(MAPW, MAPE)
    ax.set_ylim(MAPS, MAPN)
    ax.set_aspect(ASP)


# shore profiles (20 m bins) and per-stretch contrasts (500 m stretches), as in scripts/13_shoreline_profiles.py
BAND, INL = (0, 200), (300, 600)
edges = np.arange(0, 820, 20)
midb = (edges[:-1] + edges[1:]) / 2
prof, rows, segmap = {}, [], {}
for zname, sel, along, pos in (("North shore", in_poly, shore_x, lon), ("West shore", west, shore_y, lat)):
    seg = np.floor((along - np.nanmin(along[sel])) / 500).astype(int)
    segmap[zname] = (sel, seg)
    for k, v, okc in (("A", rA, okA), ("D", rD, okD)):
        r = np.full((midb.size, 3), np.nan)
        for i in range(midb.size):
            x = v[sel & okc & (dist > edges[i]) & (dist <= edges[i + 1])]
            if x.size >= 10:
                r[i] = np.median(x), *np.percentile(x, [25, 75])
        prof[(zname, k)] = r
        for s in np.unique(seg[sel & okc]):
            S = sel & okc & (seg == s)
            nb, ni = v[S & within(BAND)], v[S & within(INL)]
            if nb.size >= 10 and ni.size >= 10:
                rows.append(dict(zone=zname, track=k, segment=int(s), contrast=float(np.median(nb) - np.median(ni)),
                                 pos=float(np.mean(pos[S & (within(BAND) | within(INL))]))))
segs = pd.DataFrame(rows)
pub = pd.read_csv(f"{a.results}/profiles/shoreline_segments_v2_area.csv")
pub = pub[(pub.band == "0-200") & pub.component.str.startswith("LOS")].copy()
pub["track"] = np.where(pub.component.str.contains("A087"), "A", "D")
chk = segs.merge(pub[["zone", "track", "segment", "contrast"]], on=["zone", "track", "segment"], suffixes=("", "_pub"))
diff = float((chk.contrast - chk.contrast_pub).abs().max())
if len(chk) != len(segs) or len(segs) != len(pub) or diff > 1e-6:
    raise SystemExit(f"recomputed stretches do not match the published table ({len(chk)}/{len(pub)}, max diff {diff})")
print(f"check: {len(segs)} per-stretch contrasts equal shoreline_segments_v2_area.csv")


# ---------------------------------------------------------------- Figure 1: study area
def inset_paths():
    out = {}
    for f in json.load(open(a.inset))["features"]:
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        paths = []
        for pg in polys:
            verts, codes = [], []
            for ring in pg:
                ring = np.asarray(ring)
                verts += list(ring)
                codes += [MPath.MOVETO] + [MPath.LINETO] * (len(ring) - 2) + [MPath.CLOSEPOLY]
            paths.append(MPath(verts, codes))
        out[f["properties"]["kind"]] = paths
    return out


def figure1():
    zones = np.zeros(lake.shape, int)
    for zname in ("North shore", "West shore"):
        sel, seg = segmap[zname]
        par = seg % 2
        zones[sel & within(BAND)] = 1 + par[sel & within(BAND)]
        zones[sel & within(INL)] = 3 + par[sel & within(INL)]
    bandc, inlc = ("#e39a4f", "#f2c594"), ("#6d5a96", "#a99cc9")
    fig = plt.figure(figsize=(7.2, 3.5))
    ax = fig.add_axes([0.075, 0.12, 0.64, 0.84])
    basemap(ax)
    ax.pcolormesh(lon, lat, np.ma.masked_where(zones == 0, zones), cmap=ListedColormap([*bandc, *inlc]),
                  vmin=0.5, vmax=4.5, shading="auto", rasterized=True, zorder=2, alpha=0.8)
    ax.plot(poly[:, 0], poly[:, 1], color="black", lw=0.9, zorder=4)
    ax.axvline(35.51, color="0.1", lw=0.7, ls=(0, (1, 1.5)), zorder=3)
    ax.axvline(35.555, color="0.1", lw=0.7, ls=(0, (4, 2)), zorder=3)
    ax.add_patch(mpatches.Rectangle((35.515, 31.776), 0.013, 0.008, fill=False, ec="black", lw=0.9, zorder=4))
    ax.plot(35.524, 31.778, marker="^", ms=5, mfc="white", mec="black", mew=0.8, ls="none", zorder=5)
    ax.text(35.535, 31.747, "Dead Sea", style="italic", color="#2f5f86", fontsize=8, ha="center", zorder=5)
    ax.xaxis.set_major_formatter(FuncFormatter(degE))
    ax.yaxis.set_major_formatter(FuncFormatter(degN))
    ax.set_xticks([35.50, 35.52, 35.54, 35.56, 35.58])
    ax.set_yticks([31.74, 31.76, 31.78])
    km = 1 / (111.32 * np.cos(np.deg2rad(31.765)))
    x0, y0 = 35.4950, 31.7890
    ax.add_patch(mpatches.Rectangle((x0 - 0.0015, y0 - 0.0012), km + 0.003, 0.0045, fc="white", ec="none", alpha=0.85, zorder=5))
    ax.plot([x0, x0 + km], [y0, y0], color="black", lw=2.2, solid_capstyle="butt", zorder=6)
    ax.text(x0 + km / 2, y0 + 0.0011, "1 km", ha="center", va="bottom", fontsize=7, zorder=6)
    ax.add_patch(mpatches.Rectangle((35.5740, 31.7812), 0.005, 0.0102, fc="white", ec="none", alpha=0.85, zorder=5))
    ax.annotate("", xy=(35.5765, 31.7902), xytext=(35.5765, 31.7842),
                arrowprops=dict(arrowstyle="-|>", color="black", lw=0.8, mutation_scale=8), zorder=6)
    ax.text(35.5765, 31.7827, "N", ha="center", va="top", fontsize=8, zorder=6)
    letter(ax, "a", dx=-0.1)
    axi = fig.add_axes([0.745, 0.50, 0.22, 0.46])
    ip = inset_paths()
    for pth in ip["land"]:
        axi.add_patch(PathPatch(pth, fc="0.88", ec="0.45", lw=0.4))
    for pth in ip["lake"]:
        axi.add_patch(PathPatch(pth, fc=LAKEC, ec="0.45", lw=0.4))
    axi.set_facecolor(LAKEC)
    axi.plot(35.537, 31.766, marker="s", ms=4.5, mfc="#c0392b", mec="black", mew=0.5, zorder=5)
    axi.set_xlim(33.8, 37.2)
    axi.set_ylim(29.3, 33.5)
    axi.set_aspect(1 / np.cos(np.deg2rad(31.5)))
    axi.set_xticks([34, 35, 36, 37])
    axi.set_yticks([30, 31, 32, 33])
    axi.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}°E"))
    axi.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}°N"))
    axi.tick_params(labelsize=7, labelleft=False, labelright=True)
    axi.text(34.3, 32.9, "Mediterranean\nSea", style="italic", fontsize=7, color="#2f5f86", ha="left", va="top")
    letter(axi, "b", dx=-0.16, dy=1.0)
    handles = [mpatches.Patch(fc=bandc[0], ec="none", label="Shore band, 0–200 m"),
               mpatches.Patch(fc=inlc[0], ec="none", label="Inland zone, 300–600 m"),
               mlines.Line2D([], [], color="black", lw=0.9, label="Slide polygon"),
               mpatches.Patch(fc="none", ec="black", lw=0.9, label="Reference area"),
               mlines.Line2D([], [], marker="^", ms=5, mfc="white", mec="black", ls="none", label="Reference point (round 1)"),
               mlines.Line2D([], [], color="0.15", lw=0.7, ls=(0, (1, 1.5)), label="West-shore limit"),
               mlines.Line2D([], [], color="0.15", lw=0.7, ls=(0, (4, 2)), label="Eastern limit (Jordan)")]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.735, 0.44), fontsize=7, handlelength=1.6, borderaxespad=0)
    save(fig, "fig01_study_area.png")


# ---------------------------------------------------------------- Figure 2: workflow
def figure2():
    fig = plt.figure(figsize=(7.2, 3.0))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.65)
    ax.axis("off")

    def box(x, y, w, h, s):
        ax.add_patch(mpatches.Rectangle((x, y), w, h, fc="white", ec="black", lw=0.7, zorder=2))
        ax.text(x + w / 2, y + h / 2, s, ha="center", va="center", fontsize=7, zorder=3, linespacing=1.25)

    def arr(x0, y0, x1, y1):
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0), zorder=1,
                    arrowprops=dict(arrowstyle="-|>", color="black", lw=0.7, mutation_scale=7, shrinkA=0, shrinkB=0))

    def frame(x, y, w, h, label):
        ax.add_patch(mpatches.Rectangle((x, y), w, h, fill=False, ec="0.45", lw=0.6, ls=(0, (3, 2)), zorder=0))
        ax.text(x + 0.08, y + h - 0.08, label, ha="left", va="top", fontsize=7, color="0.25", style="italic")

    frame(0.1, 3.2, 6.35, 1.38, "ASF HyP3 (cloud)")
    frame(0.1, 0.08, 9.8, 2.98, "Local processing (MintPy 1.6.4, Python)")
    box(0.4, 3.35, 2.3, 0.8, "Sentinel-1 SLC bursts\n(ASF archive)")
    box(3.3, 3.3, 2.9, 0.9, "Interferograms (ISCE2)\n5 × 1 looks, Goldstein filter,\nSNAPHU, geocoded at 20 m")
    arr(2.7, 3.75, 3.3, 3.75)
    y2, h2 = 1.62, 0.9
    box(0.4, y2, 1.95, h2, "Clip to a common\ngrid, 311 × 453")
    box(2.75, y2, 2.2, h2, "SBAS time series\nnetwork, inversion,\nDEM error, velocity")
    box(5.35, y2, 2.1, h2, "Round 2\ntroposphere, ramp,\nphase closure, bootstrap")
    box(7.85, y2, 1.9, h2, "Shore-band contrasts\nand decomposition")
    for x0, x1 in ((2.35, 2.75), (4.95, 5.35), (7.45, 7.85)):
        arr(x0, y2 + h2 / 2, x1, y2 + h2 / 2)
    ax.plot([4.75, 4.75, 1.375], [3.3, 2.82, 2.82], color="black", lw=0.7, zorder=1)
    arr(1.375, 2.82, 1.375, y2 + h2)
    y3, h3 = 0.3, 0.8
    box(0.4, y3, 1.95, h3, "Coherence analysis\n302 pairs, ERA5 rain")
    box(7.85, y3, 1.9, h3, "Robustness and\nreference tests")
    arr(1.375, y2, 1.375, y3 + h3)
    arr(8.8, y2, 8.8, y3 + h3)
    save(fig, "fig02_workflow.png")


# ---------------------------------------------------------------- Figure 3: networks
def figure3():
    fig, axs = plt.subplots(2, 1, figsize=(7.2, 3.5), constrained_layout=True, sharex=True)
    norm = matplotlib.colors.Normalize(0.3, 1.0)
    cm = plt.get_cmap("viridis")
    t0 = pd.Timestamp("2025-11-01")
    for ax, t, name in zip(axs, ["A087", "D021"], ["Ascending (A087)", "Descending (D021)"]):
        for _, r in coh[t].sort_values("coh_slide").iterrows():
            d1, d2 = (r.date1 - t0).days, (r.date2 - t0).days
            ax.add_patch(Arc(((d1 + d2) / 2, 0), d2 - d1, (d2 - d1) * 0.9, theta1=0, theta2=180,
                             color=cm(norm(r.coh_slide)), lw=0.6))
        dates = pd.to_datetime(pd.concat([coh[t].date1, coh[t].date2]).unique())
        ax.plot([(x - t0).days for x in dates], np.zeros(len(dates)), "|", color="0.15", ms=5, mew=0.7)
        ax.axvline((pd.Timestamp("2025-12-11") - t0).days, color="0.35", ls=(0, (3, 2)), lw=0.7)
        ax.set_ylim(-1.5, 24)
        ax.set_yticks([])
        for s in ("left", "right", "top"):
            ax.spines[s].set_visible(False)
        ax.tick_params(top=False, right=False, left=False, direction="out")
        ax.text(0.0, 1.0, name, transform=ax.transAxes, ha="left", va="top", fontsize=8)
    ticks = pd.date_range("2025-11-01", "2026-05-01", freq="MS")
    axs[1].set_xticks([(x - t0).days for x in ticks])
    axs[1].set_xticklabels([x.strftime("%b %Y") if x.month in (11, 1) else x.strftime("%b") for x in ticks])
    axs[1].set_xlim(-2, (pd.Timestamp("2026-05-03") - t0).days)
    plt.setp(axs[0].get_xticklabels(), visible=False)
    cb = fig.colorbar(matplotlib.cm.ScalarMappable(norm=norm, cmap=cm), ax=axs, shrink=0.75, pad=0.01, aspect=25)
    cb.set_label("Coherence")
    cb.outline.set_linewidth(0.6)
    letter(axs[0], "a", dx=-0.04, dy=1.0)
    letter(axs[1], "b", dx=-0.04, dy=1.0)
    save(fig, "fig03_network.png", dpi=300)


# ---------------------------------------------------------------- Figure 4: viewing geometry
def figure4():
    cats = ["Up", "East", "North", "Downslope,\nnorth shore", "Downslope,\nwest shore"]
    vals = {"A": [0.759, -0.641, -0.113, 0.07, -0.68], "D": [0.747, 0.655, -0.116, 0.08, 0.62]}
    fig, ax = plt.subplots(figsize=(3.5, 2.8), constrained_layout=True)
    y, hgt = np.arange(len(cats)), 0.36
    for k, off in (("A", -hgt / 2), ("D", hgt / 2)):
        ax.barh(y + off, vals[k], height=hgt, color=CTR[k], label={"A": "Ascending", "D": "Descending"}[k])
        for yi, v in zip(y + off, vals[k]):
            ax.text(v + (0.03 if v >= 0 else -0.03), yi, f"{v:+.2f}", ha="left" if v >= 0 else "right", va="center", fontsize=7)
    ax.axvline(0, color="black", lw=0.6)
    ax.set_yticks(y)
    ax.set_yticklabels(cats)
    ax.tick_params(axis="y", left=False, right=False)
    ax.invert_yaxis()
    ax.set_xlim(-1.0, 1.0)
    ax.set_xticks([-1, -0.5, 0, 0.5, 1])
    ax.set_xlabel("LOS share (+ toward satellite)")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, handlelength=1.2, borderaxespad=0.2)
    save(fig, "fig04_geometry.png")


# ---------------------------------------------------------------- Figure 5: coherence
def six_day(t):
    s = coh[t][coh[t].dt_days == 6].sort_values("date1").reset_index(drop=True)
    out = []
    for i, r in s.iterrows():
        if i > 0 and r.date1 != s.date2[i - 1]:
            out.append({"mid": s.date2[i - 1] + (r.date1 - s.date2[i - 1]) / 2, "coh_slide": np.nan, "coh_stable": np.nan, "rain": np.nan})
        out.append({"mid": r.date1 + (r.date2 - r.date1) / 2, "coh_slide": r.coh_slide, "coh_stable": r.coh_stable, "rain": r.rain_mm_between})
    return pd.DataFrame(out)


def figure5():
    C = {"A087": CTR["A"], "D021": CTR["D"]}
    fig = plt.figure(figsize=(7.2, 3.3))
    gs = fig.add_gridspec(2, 2, width_ratios=[1, 1.3], height_ratios=[2.6, 1], wspace=0.28, hspace=0.08,
                          left=0.08, right=0.98, top=0.97, bottom=0.13)
    ax = fig.add_subplot(gs[:, 0])
    for t in ("A087", "D021"):
        d = coh[t]
        g = d.groupby("dt_days")
        n = g.size()
        main = n[n >= 20].index
        x = np.array(main)
        q = g[["coh_slide", "coh_stable"]].quantile([0.25, 0.5, 0.75]).unstack()
        ax.fill_between(x, q.loc[main, ("coh_slide", 0.25)], q.loc[main, ("coh_slide", 0.75)], color=C[t], alpha=0.15, lw=0)
        ax.plot(x, q.loc[main, ("coh_slide", 0.5)], "-o", color=C[t], lw=1.3, ms=3, mec="white", mew=0.4, zorder=3)
        ax.plot(x, q.loc[main, ("coh_stable", 0.5)], ls=(0, (4, 2)), color=C[t], lw=1.0, zorder=2)
        odd = n[n < 20].index
        ax.plot(np.array(odd), d.set_index("dt_days").loc[odd, "coh_slide"], "o", mfc="white", mec=C[t], mew=0.9, ms=3.5, zorder=4)
    ax.axhline(0.3, color="0.45", lw=0.6, ls=(0, (1, 1.5)))
    ax.set_xlim(0, 50)
    ax.set_ylim(0, 1.03)
    ax.set_xticks([1, 6, 12, 18, 24, 30, 36, 42, 48])
    ax.set_xlabel("Pair length (days)")
    ax.set_ylabel("Coherence")
    ax.legend(handles=[mlines.Line2D([], [], color=CTR["A"], lw=1.3, label="Ascending (A087)"),
                       mlines.Line2D([], [], color=CTR["D"], lw=1.3, label="Descending (D021)"),
                       mlines.Line2D([], [], color="0.2", lw=1.3, label="Slide"),
                       mlines.Line2D([], [], color="0.2", lw=1.0, ls=(0, (4, 2)), label="Stable terrace")],
              loc="lower left", handlelength=2.0, borderaxespad=0.6)
    letter(ax, "a", dx=-0.17)
    axb = fig.add_subplot(gs[0, 1])
    axr = fig.add_subplot(gs[1, 1], sharex=axb)
    for t in ("A087", "D021"):
        s = six_day(t)
        axb.plot(s.mid, s.coh_slide, "-o", color=C[t], lw=1.0, ms=2.6, mec="white", mew=0.3, zorder=3)
        axb.plot(s.mid, s.coh_stable, ls=(0, (4, 2)), color=C[t], lw=0.8, zorder=2)
    axb.set_ylim(0.2, 1.03)
    axb.set_ylabel("Coherence")
    plt.setp(axb.get_xticklabels(), visible=False)
    s = six_day("A087")
    axr.bar(s.mid, s.rain, width=5, color="0.55", lw=0)
    axr.set_ylabel("Rain (mm)")
    axr.set_ylim(0, 62)
    axr.set_yticks([0, 20, 40, 60])
    axr.xaxis.set_major_locator(mdates.MonthLocator())
    axr.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    axr.set_xlim(pd.Timestamp("2025-10-26"), pd.Timestamp("2026-05-04"))
    axr.set_xlabel("2025–2026")
    letter(axb, "b", dx=-0.13)
    letter(axr, "c", dx=-0.13, dy=1.0)
    save(fig, "fig05_coherence.png")


# ---------------------------------------------------------------- Figure 6: velocity maps
def figure6():
    fig, axs = plt.subplots(1, 3, figsize=(7.2, 2.45), sharey=True, constrained_layout=True)
    panels = [(np.where(okA0 & ~lake, rA, np.nan), "Ascending"),
              (np.where(okD0 & ~lake, rD, np.nan), "Descending"),
              (np.where(okA0 & okD0 & ~lake, rD - rA, np.nan), "Descending − ascending")]
    for i, (ax, (arr, t)) in enumerate(zip(axs, panels)):
        basemap(ax)
        im = ax.pcolormesh(lon, lat, np.ma.masked_invalid(arr), cmap="RdBu", vmin=-40, vmax=40, shading="auto",
                           rasterized=True, zorder=2)
        ax.plot(poly[:, 0], poly[:, 1], color="black", lw=0.7, zorder=4)
        ax.add_patch(mpatches.Rectangle((35.515, 31.776), 0.013, 0.008, fill=False, ec="black", lw=0.7, zorder=4))
        ax.axvline(35.555, color="0.1", lw=0.6, ls=(0, (4, 2)), zorder=4)
        ax.set_title(t)
        ax.set_xticks([35.50, 35.53, 35.56])
        ax.set_xticklabels(["35.50", "35.53", "35.56"])
        ax.set_xlabel("Longitude (°E)")
        letter(ax, "abc"[i], dx=-0.12 if i else -0.33)
    axs[0].set_ylabel("Latitude (°N)")
    axs[0].set_yticks([31.74, 31.76, 31.78])
    cb = fig.colorbar(im, ax=axs, shrink=0.8, pad=0.015, aspect=22)
    cb.set_label("LOS velocity (mm/yr)")
    cb.set_ticks([-40, -20, 0, 20, 40])
    cb.outline.set_linewidth(0.6)
    save(fig, "fig06_los_maps.png")


# ---------------------------------------------------------------- Figure 7: shore profiles and contrasts
def figure7():
    name = {"A": "Ascending (A087)", "D": "Descending (D021)"}
    fig, axs = plt.subplots(2, 2, figsize=(7.2, 5.0), constrained_layout=True)
    for j, zname in enumerate(("North shore", "West shore")):
        ax = axs[0, j]
        ax.axvspan(0, 200, color="0.90", lw=0, zorder=0)
        ax.axvspan(300, 600, color="0.95", lw=0, zorder=0)
        ax.axhline(0, color="0.3", lw=0.5, zorder=1)
        for k in ("A", "D"):
            r = prof[(zname, k)]
            ax.fill_between(midb, r[:, 1], r[:, 2], color=CTR[k], alpha=0.18, lw=0, zorder=2)
            ax.plot(midb, r[:, 0], color=CTR[k], lw=1.3, zorder=3, label=name[k])
        ax.set_xlim(0, 800)
        ax.set_ylim(-60, 40)
        ax.set_xlabel("Distance from the water (m)")
        ax.set_title(zname)
        letter(ax, "ab"[j])
    axs[0, 0].set_ylabel("LOS velocity (mm/yr)")
    axs[0, 1].legend(loc="lower right", handlelength=1.6)
    for j, zname in enumerate(("North shore", "West shore")):
        ax = axs[1, j]
        s = segs[segs.zone == zname]
        ax.axhline(0, color="0.3", lw=0.5)
        for k in ("A", "D"):
            g = s[s.track == k].sort_values("pos")
            ax.plot(g.pos, g.contrast, "-o", color=CTR[k], ms=3.2, lw=0.9, mfc=CTR[k], mec="white", mew=0.4)
        ax.set_ylim(-60, 40)
        ax.margins(x=0.06)
        letter(ax, "cd"[j])
    axs[1, 0].axvline(35.5305, color="0.4", lw=0.6, ls=(0, (2, 2)))
    axs[1, 0].set_xlabel("Longitude (°E)")
    axs[1, 0].set_xticks([35.515, 35.530, 35.545])
    axs[1, 1].set_xlabel("Latitude (°N)")
    axs[1, 1].set_xticks([31.74, 31.75, 31.76])
    axs[1, 0].set_ylabel("Band − inland (mm/yr)")
    save(fig, "fig07_shore_contrasts.png")


# ---------------------------------------------------------------- Figure 8: robustness
def figure8():
    net = pd.read_csv(f"{a.results}/profiles/network_test.csv")
    T = net[net.band == "0-200"]
    var = [("net_dt24", "Pairs ≤ 24 days", "#333333", "o"), ("net_dt12", "Pairs ≤ 12 days", "#7b3294", "s"),
           ("net_notropo", "No troposphere correction", "#9a9a9a", "^")]
    comps = [("vertical (+ up)", "Vertical"), ("east-west (+ east)", "East–west"),
             ("LOS A087", "LOS ascending"), ("LOS D021", "LOS descending")]
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.9), sharex=True, sharey=True, constrained_layout=True)
    for ax, zone in zip(axs, ["West shore", "North shore"]):
        ax.axvspan(-2, 2, color="0.92", lw=0, zorder=0)
        ax.axvline(0, color="0.3", lw=0.6, zorder=1)
        for j, (v, _, col, mk) in enumerate(var):
            for i, (c, _) in enumerate(comps):
                r = T[(T.variant == v) & (T.zone == zone) & (T.component == c)].iloc[0]
                yv = i * 4 + j
                ax.plot([r.ci90_low, r.ci90_high], [yv, yv], color=col, lw=1.0, zorder=2)
                ax.plot(r.median_diff, yv, mk, color=col, ms=4.2, mfc=col if r.changes else "white", mew=0.9, zorder=3)
        ax.set_yticks([i * 4 + 1 for i in range(4)])
        ax.set_yticklabels([c[1] for c in comps])
        ax.tick_params(axis="y", length=0)
        ax.set_xlabel("Change from main run (mm/yr)")
        ax.set_title(zone)
    axs[0].invert_yaxis()
    axs[0].set_xlim(-14, 9)
    h = [mlines.Line2D([], [], color=col, marker=mk, mfc="white", mew=0.9, lw=1.0, ms=4.2, label=lab) for _, lab, col, mk in var]
    h.append(mlines.Line2D([], [], color="0.2", marker="o", mfc="0.2", lw=0, ms=4.2, label="Counted as a real change"))
    fig.legend(handles=h, loc="outside lower center", ncol=4, handlelength=1.8)
    letter(axs[0], "a")
    letter(axs[1], "b")
    save(fig, "fig08_robustness.png")


# ---------------------------------------------------------------- Figure 9: reference test
def reference_shift_table():
    """Panel c values: part 3 of the reference test in the round-2 run log (scripts/14_reference_test.py)."""
    lines = open(f"{a.results}/logs/H8_terminal_output.txt").read().splitlines()
    start = next(i for i, s in enumerate(lines) if s.strip().startswith("3) Size of the shift"))
    out = []
    for s in lines[start + 2:]:
        m = re.match(r"\s+(\S+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s*$", s)
        if not m:
            break
        out.append((m.group(1), *map(float, m.groups()[1:])))
    return pd.DataFrame(out, columns=["ref", "asc_band", "asc_contrast", "desc_band", "desc_contrast"])


def figure9():
    tiles = pd.read_csv(f"{a.results}/reference_test/tiles.csv")
    shift = reference_shift_table()
    fig = plt.figure(figsize=(7.2, 4.7), layout="constrained")
    gs = fig.add_gridspec(2, 2, width_ratios=[1.55, 1], height_ratios=[1.35, 1])
    ax = fig.add_subplot(gs[0, 0])
    basemap(ax)
    ax.set_xlim(35.4865, MAPE)
    ax.plot(poly[:, 0], poly[:, 1], color="black", lw=0.7, zorder=3)
    for _, r in tiles.iterrows():
        ax.plot(r.lon, r.lat, "s", ms=5.5, mfc="#1b1b1b" if r["name"] == "S2" else "white", mec="black", mew=0.8, zorder=5)
        ax.text(r.lon + 0.0018, r.lat + 0.0012, r["name"], fontsize=7, zorder=6, bbox=dict(fc="white", ec="none", alpha=0.75, pad=0.6))
    ax.plot(35.52397, 31.77807, "^", ms=6, mfc="white", mec="black", mew=0.8, zorder=5)
    ax.set_xticks([35.50, 35.52, 35.54, 35.56])
    ax.set_yticks([31.74, 31.76, 31.78])
    ax.xaxis.set_major_formatter(FuncFormatter(degE))
    ax.yaxis.set_major_formatter(FuncFormatter(degN))
    letter(ax, "a", dx=-0.13)
    axb = fig.add_subplot(gs[0, 1])
    o = tiles.sort_values("v_desc")
    yv = np.arange(len(o))
    axb.plot(o.v_asc, yv, "o", color=CTR["A"], ms=4, label="Ascending")
    axb.plot(o.v_desc, yv, "o", color=CTR["D"], ms=4, label="Descending")
    axb.set_yticks(yv)
    axb.set_yticklabels(o["name"])
    axb.axvline(0, color="0.3", lw=0.6)
    axb.set_xlim(-3, 42)
    axb.set_xlabel("LOS velocity relative to\nround-1 point (mm/yr)")
    axb.legend(loc="lower right", handletextpad=0.2)
    letter(axb, "b", dx=-0.16)
    axc = fig.add_subplot(gs[1, :])
    x = np.arange(len(shift))
    axc.plot(x - 0.08, shift.asc_band, "o", color=CTR["A"], ms=4)
    axc.plot(x + 0.08, shift.desc_band, "o", color=CTR["D"], ms=4)
    axc.plot(x, shift.asc_contrast, "-", color=CTR["A"], lw=1.1)
    axc.plot(x, shift.desc_contrast, ls=(0, (3, 2)), color=CTR["D"], lw=1.1)
    axc.axhline(0, color="0.3", lw=0.6)
    axc.set_xticks(x)
    axc.set_xticklabels(["Round-1 point" if r == "current" else r for r in shift.ref])
    axc.set_ylim(-42, 16)
    axc.set_xlim(-0.5, len(shift) - 0.5)
    axc.set_xlabel("Reference")
    axc.set_ylabel("LOS velocity (mm/yr)")
    axc.legend(handles=[mlines.Line2D([], [], color="0.25", marker="o", lw=0, ms=4, label="Shore band"),
                        mlines.Line2D([], [], color="0.25", lw=1.1, label="Band − inland contrast")],
               loc="upper right", ncol=2, handletextpad=0.3, columnspacing=1.2)
    letter(axc, "c", dx=-0.07)
    save(fig, "fig09_reference.png")


# ---------------------------------------------------------------- Figure 10: two-track check
def figure10():
    up, ea = {"A": 0.759, "D": 0.747}, {"A": -0.641, "D": 0.655}           # LOS shares, Section 4.5 / Figure 4
    pub3 = pd.read_csv(f"{a.results}/profiles/shoreline_profiles_v2_area.csv")
    pub3 = pub3[pub3.band == "0-200"].set_index(["zone", "component"]).local_contrast
    U_w, E_w = pub3[("West shore", "vertical (+ up)")], pub3[("West shore", "east-west (+ east)")]
    obs = {z: {"A": pub3[(z, "LOS A087_v2")], "D": pub3[(z, "LOS D021_v2")]} for z in ("West shore", "North shore")}
    CV, CE = "#8e9aaf", "#d8b365"
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.7), sharey=True, constrained_layout=True)
    ax = axs[0]
    for i, k in enumerate("AD"):
        u, e = up[k] * U_w, ea[k] * E_w
        ax.bar(i, u, width=0.5, color=CV, lw=0)
        ax.bar(i, e, width=0.5, bottom=u if e < 0 else 0, color=CE, lw=0)
        ax.plot([i - 0.25, i + 0.25], [u + e] * 2, color="black", lw=1.2)
        ax.plot(i + 0.38, obs["West shore"][k], "D", color="black", ms=4.5)
    ax.set_title("West shore")
    ax.set_ylabel("Band − inland, LOS (mm/yr)")
    ax = axs[1]
    U_n = obs["North shore"]["D"] / up["D"]
    for i, k in enumerate("AD"):
        ax.bar(i, up[k] * U_n, width=0.5, color=CV, lw=0)
        ax.plot([i - 0.25, i + 0.25], [up[k] * U_n] * 2, color="black", lw=1.2)
        ax.plot(i + 0.38, obs["North shore"][k], "D", color="black", ms=4.5)
    ax.set_title("North shore")
    for ax in axs:
        ax.axhline(0, color="0.3", lw=0.6)
        ax.set_xticks([0, 1])
        ax.set_xticklabels(["Ascending", "Descending"])
        ax.set_xlim(-0.55, 1.65)
        ax.tick_params(axis="x", length=0)
    axs[0].set_ylim(-42, 18)
    axs[1].legend(handles=[mpatches.Patch(fc=CV, ec="none", label="Vertical part"),
                           mpatches.Patch(fc=CE, ec="none", label="East–west part"),
                           mlines.Line2D([], [], color="black", lw=1.2, label="Predicted total"),
                           mlines.Line2D([], [], color="black", marker="D", lw=0, ms=4.5, label="Measured")],
                  loc="upper right", ncol=2, columnspacing=1.0)
    letter(axs[0], "a")
    letter(axs[1], "b")
    save(fig, "fig10_two_track.png")


# ---------------------------------------------------------------- Figures A1, A2
def figureA1():
    fig, axs = plt.subplots(1, 3, figsize=(7.2, 2.6), constrained_layout=True)
    for i, (ax, (t, col, ttl)) in enumerate(zip(axs, [("A087", "coh_slide", "Slide, ascending"),
                                                      ("A087", "coh_stable", "Stable terrace, ascending"),
                                                      ("D021", "coh_slide", "Slide, descending")])):
        d = coh[t]
        dates = sorted(set(d.date1) | set(d.date2))
        idx = {x: k for k, x in enumerate(dates)}
        n = len(dates)
        M = np.full((n, n), np.nan)
        for _, r in d.iterrows():
            M[idx[r.date1], idx[r.date2]] = M[idx[r.date2], idx[r.date1]] = r[col]
        im = ax.pcolormesh(np.arange(n + 1) - 0.5, np.arange(n + 1) - 0.5, np.ma.masked_invalid(M), cmap="viridis",
                           vmin=0, vmax=1, rasterized=True)
        rain = sum(x < pd.Timestamp("2025-12-11") for x in dates) - 0.5
        ax.axvline(rain, color="white", lw=0.8, ls=(0, (3, 2)))
        ax.axhline(rain, color="white", lw=0.8, ls=(0, (3, 2)))
        first = {}
        for k, x in enumerate(dates):
            first.setdefault((x.year, x.month), k)
        tk = list(first.values())
        tl = [dates[k].strftime("%b") for k in tk]
        ax.set_xticks(tk)
        ax.set_xticklabels(tl)
        ax.set_yticks(tk)
        ax.set_yticklabels(tl)
        ax.set_xlim(-0.5, n - 0.5)
        ax.set_ylim(-0.5, n - 0.5)
        ax.set_aspect("equal")
        ax.set_title(ttl)
        ax.set_xlabel("First image")
        letter(ax, "abc"[i], dx=-0.2)
    axs[0].set_ylabel("Second image")
    cb = fig.colorbar(im, ax=axs, shrink=0.85, pad=0.015, aspect=22)
    cb.set_label("Coherence")
    cb.outline.set_linewidth(0.6)
    save(fig, "figA1_coherence_matrix.png")


def figureA2():
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.6), sharey=True, constrained_layout=True)
    for i, (ax, t, k, ttl) in enumerate(zip(axs, ["A087", "D021"], "AD", ["Ascending (A087)", "Descending (D021)"])):
        ts = pd.read_csv(f"{a.results}/{t}_v2/ts_slide_vs_stable.csv", parse_dates=["date"])
        ax.axhline(0, color="0.3", lw=0.6)
        ax.plot(ts.date, ts.stable_mm, "-", color="0.55", lw=1.0, label="Stable box")
        ax.plot(ts.date, ts.slide_mm, "-o", color=CTR[k], ms=2.8, lw=1.0, mec="white", mew=0.3, label="Slide polygon")
        ax.xaxis.set_major_locator(mdates.MonthLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
        ax.set_xlim(pd.Timestamp("2025-12-05"), pd.Timestamp("2026-05-06"))
        ax.set_title(ttl)
        ax.legend(loc="lower left", handlelength=1.6)
        letter(ax, "ab"[i])
    axs[0].set_ylabel("LOS displacement (mm)")
    save(fig, "figA2_timeseries.png")


for f in (figure1, figure2, figure3, figure4, figure5, figure6, figure7, figure8, figure9, figure10, figureA1, figureA2):
    f()
