#!/usr/bin/env python
"""
STEP 5 (PROCEDURE.md) - Find which Sentinel-1 tracks / bursts / dates cover the AOI.

Usage (from the project root, env 'deadsea' active):
    python scripts/01_search_bursts.py --start 2025-11-01 --end 2026-04-30
    python scripts/01_search_bursts.py --start 2025-11-01 --end 2026-11-30   # full year later

Outputs (folder ./search/):
    bursts_<start>_<end>.csv     one row per burst acquisition
    summary_<start>_<end>.csv    one row per track (relative orbit + direction)
Read the summary to choose ONE ascending and ONE descending track.
"""
import argparse
import os

import asf_search as asf
import pandas as pd

p = argparse.ArgumentParser()
p.add_argument("--wkt", default="aoi/mud_aoi.wkt")
p.add_argument("--start", required=True, help="YYYY-MM-DD")
p.add_argument("--end", required=True, help="YYYY-MM-DD")
a = p.parse_args()

wkt = open(a.wkt).read().strip()
os.makedirs("search", exist_ok=True)

print(f"Searching SLC bursts intersecting AOI {a.start} -> {a.end} ...")
res = asf.search(
    dataset=asf.DATASET.SLC_BURST,
    intersectsWith=wkt,
    start=a.start,
    end=a.end,
    polarization="VV",
    beamMode="IW",
)
print(f"Found {len(res)} burst products")

rows = []
for r in res:
    pr = r.properties
    b = pr.get("burst", {}) or {}
    rows.append(
        dict(
            date=pr["startTime"][:10],
            time_utc=pr["startTime"][11:19],
            platform=pr.get("platform"),
            rel_orbit=pr.get("pathNumber"),
            direction=pr.get("flightDirection"),
            full_burst_id=b.get("fullBurstID"),
            subswath=b.get("subswath"),
            granule=pr.get("sceneName") or pr.get("fileID"),
        )
    )
df = pd.DataFrame(rows).sort_values(["direction", "rel_orbit", "date"])
tag = f"{a.start}_{a.end}"
df.to_csv(f"search/bursts_{tag}.csv", index=False)

summ = (
    df.groupby(["direction", "rel_orbit"])
    .agg(
        n_dates=("date", "nunique"),
        first=("date", "min"),
        last=("date", "max"),
        platforms=("platform", lambda s: ",".join(sorted(set(map(str, s))))),
        burst_ids=("full_burst_id", lambda s: ",".join(sorted(set(map(str, s))))),
    )
    .reset_index()
)
summ.to_csv(f"search/summary_{tag}.csv", index=False)
pd.set_option("display.width", 200)
print(summ.to_string(index=False))

# gaps in each track (useful to see missing acquisitions / constellation change)
for (d, ro), g in df.groupby(["direction", "rel_orbit"]):
    dates = pd.to_datetime(sorted(g["date"].unique()))
    gaps = pd.Series(dates).diff().dt.days.dropna()
    print(f"\n{d} track {ro}: {len(dates)} dates, revisit (days) counts:")
    print(gaps.value_counts().sort_index().to_string())
