#!/usr/bin/env python
"""
FAST TRACK F3 - Find the Sentinel-1 burst that covers the AOI on each track, build short-baseline
pairs, and (only with --submit) order them from ASF HyP3 as INSAR_ISCE_BURST jobs (ISCE2, in the cloud).

Run from the project root with the 'deadsea-hyp3' env active.

1) DRY RUN (no credits used) - lists tracks, chosen burst, dates, pairs, credit estimate:
     python hyp3/H1_plan_and_submit.py --start 2025-11-01 --end 2026-04-30
2) SUBMIT one track (repeat for the other track):
     python hyp3/H1_plan_and_submit.py --start 2025-11-01 --end 2026-04-30 --track A087 --submit

Options worth knowing
  --max-dt 24   longest pair in days (6/12/18/24-day pairs at 6-day revisit). Use 48 to extend the
                coherence-decay curve to Dr. Nof's 44-day TerraSAR-X pair (about twice as many jobs).
  --looks 5x1   20 m pixels (finest). The polygon is ~1.3 km N-S, so 20 m gives ~65 pixels across it.
  --multi       force a multi-burst job (only if no single burst contains the whole polygon).
  --pairs-file  CSV with date1,date2 columns (e.g. pairs/A087_pairs.csv): order EXACTLY these date pairs
                instead of every pair up to --max-dt. Use it with --track to reproduce the published run.

Water mask is deliberately OFF: a shoreline mask can be older than the current shoreline and would
blank out the very mudflats we want to study.

Outputs: search/hyp3_bursts_<start>_<end>.csv, search/hyp3_pairs_<TRK>.csv
Re-running with --submit is safe: pairs already submitted under the same job name are skipped.
"""
import argparse
import os
import sys

import asf_search as asf
import pandas as pd
from shapely import wkt as shp_wkt
from shapely.geometry import shape

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--aoi", default="aoi/mud_aoi.wkt")
p.add_argument("--start", required=True, help="YYYY-MM-DD")
p.add_argument("--end", required=True, help="YYYY-MM-DD")
p.add_argument("--max-dt", type=int, default=24)
p.add_argument("--looks", default="5x1", choices=["5x1", "10x2", "20x4"])
p.add_argument("--track", default=None, help="e.g. A087 or D021 (required with --submit)")
p.add_argument("--project", default="deadsea_mud", help="prefix of the HyP3 job name")
p.add_argument("--multi", action="store_true", help="use all bursts touching the AOI (multi-burst job)")
p.add_argument("--submit", action="store_true", help="actually submit to HyP3 (uses credits)")
p.add_argument("--pairs-file", default=None,
               help="CSV with date1,date2 (YYYY-MM-DD): order exactly these pairs (needs --track)")
a = p.parse_args()
if a.pairs_file and not a.track:
    sys.exit("--pairs-file needs --track (one pair list per track)")

aoi = shp_wkt.loads(open(a.aoi).read().strip())
os.makedirs("search", exist_ok=True)

print(f"Searching Sentinel-1 IW VV bursts over the AOI, {a.start} -> {a.end} ...")
res = asf.search(dataset=asf.DATASET.SLC_BURST, intersectsWith=aoi.wkt,
                 start=a.start, end=a.end, polarization="VV", beamMode="IW")
print(f"  {len(res)} burst acquisitions found")
if len(res) == 0:
    sys.exit("Nothing found: check the dates, the AOI file and your internet connection.")

rows = []
for r in res:
    pr = r.properties
    b = pr.get("burst") or {}
    d = pr.get("flightDirection", "")
    rows.append(dict(
        track=f"{'A' if d.upper().startswith('ASC') else 'D'}{int(pr['pathNumber']):03d}",
        direction=d, rel_orbit=int(pr["pathNumber"]),
        full_burst_id=b.get("fullBurstID"), subswath=b.get("subswath"),
        date=pr["startTime"][:10], start_time=pr["startTime"], platform=pr.get("platform"),
        granule=pr["sceneName"], footprint=shape(r.geometry),
    ))
df = pd.DataFrame(rows).sort_values(["track", "full_burst_id", "start_time"])
df.drop(columns="footprint").to_csv(f"search/hyp3_bursts_{a.start}_{a.end}.csv", index=False)


def burst_quality(g):
    """Does this burst contain the whole polygon, and how far is the polygon from its edges (km)?"""
    fp = g.footprint.iloc[0]
    contains = fp.contains(aoi)
    margin_km = fp.exterior.distance(aoi) * 111.0 if contains else 0.0
    return pd.Series(dict(n_dates=g.date.nunique(), contains_aoi=contains, edge_margin_km=round(margin_km, 2),
                          platforms=",".join(sorted(set(map(str, g.platform))))))


summary = df.groupby(["track", "full_burst_id"]).apply(burst_quality).reset_index()
pd.set_option("display.width", 200)
print("\nBursts touching the AOI (choose tracks with many dates; contains_aoi should be True):")
print(summary.to_string(index=False))


def plan_track(trk):
    s = summary[summary.track == trk]
    good = s[s.contains_aoi]
    if len(good) and not a.multi:
        best = good.sort_values(["edge_margin_km", "n_dates"], ascending=False).iloc[0]
        ids = [best.full_burst_id]
        print(f"\n{trk}: single burst {best.full_burst_id} contains the AOI "
              f"(edge margin {best.edge_margin_km} km) -> INSAR_ISCE_BURST jobs")
    else:
        ids = sorted(s.full_burst_id)
        print(f"\n{trk}: no single burst contains the whole AOI -> multi-burst with {ids}")
    sub = df[(df.track == trk) & (df.full_burst_id.isin(ids))]
    # one entry per date, keeping only dates where ALL chosen bursts exist
    by_date = sub.groupby("date")
    acq = {dte: sorted(g.granule) for dte, g in by_date if g.full_burst_id.nunique() == len(ids)}
    dates = sorted(acq)
    wanted = None
    if a.pairs_file:   # reproduce a published network exactly (v2.2)
        pf = pd.read_csv(a.pairs_file, dtype=str)
        wanted = set(zip(pf.date1.str[:10], pf.date2.str[:10]))
        missing = sorted(w for w in wanted if w[0] not in acq or w[1] not in acq)
        if missing:
            print(f"  WARNING: {len(missing)} of {len(wanted)} listed pairs have a date with no burst in "
                  f"this search (first: {missing[0]}); check --start/--end and the archive")
    pairs = []
    for i, d1 in enumerate(dates):
        for d2 in dates[i + 1:]:
            dt = (pd.Timestamp(d2) - pd.Timestamp(d1)).days
            keep = (d1, d2) in wanted if wanted is not None else 0 < dt <= a.max_dt
            if keep:
                pairs.append(dict(date1=d1, date2=d2, dt_days=dt,
                                  reference=";".join(acq[d1]), secondary=";".join(acq[d2])))
    pairs = pd.DataFrame(pairs)
    gaps = pd.Series(pd.to_datetime(dates)).diff().dt.days.dropna().value_counts().sort_index()
    print(f"  {len(dates)} dates {dates[0]} -> {dates[-1]}; revisit counts (days:n): {gaps.to_dict()}")
    if len(pairs):
        src = f"listed in {a.pairs_file}" if wanted is not None else f"with dt <= {a.max_dt} d"
        print(f"  {len(pairs)} pairs {src}; dt counts: {pairs.dt_days.value_counts().sort_index().to_dict()}")
    credits = len(pairs) * (1 if len(ids) == 1 else {"20x4": 1, "10x2": 1, "5x1": 5}[a.looks])
    print(f"  approx. credit cost: {credits} (free allowance: 8,000 per month)")
    pairs.to_csv(f"search/hyp3_pairs_{trk}.csv", index=False)
    return ids, pairs


tracks = [a.track] if a.track else sorted(summary.track.unique())
plans = {t: plan_track(t) for t in tracks}

if not a.submit:
    print("\nDRY RUN only. Pick one ascending + one descending track, then re-run with --track <TRK> --submit")
    sys.exit(0)
if not a.track:
    sys.exit("--submit needs --track (submit one track at a time)")

import hyp3_sdk as sdk  # noqa: E402

try:
    hyp3 = sdk.HyP3()                     # uses the Earthdata entry already in ~/.netrc
except Exception as e:                    # noqa: BLE001
    print(f"netrc login failed ({e}); asking for Earthdata username/password instead")
    hyp3 = sdk.HyP3(prompt="password")
try:
    print(f"Remaining HyP3 credits: {hyp3.check_credits()}")
except Exception:                         # noqa: BLE001
    pass

ids, pairs = plans[a.track]
name = f"{a.project}_{a.track}"
existing = set()
for job in hyp3.find_jobs(name=name):
    jp = job.job_parameters or {}
    key = tuple(jp.get("granules") or (jp.get("reference", []) + jp.get("secondary", [])))
    existing.add(key)

batch = sdk.Batch()
for r in pairs.itertuples():
    ref, sec = r.reference.split(";"), r.secondary.split(";")
    if tuple(ref + sec) in existing:
        continue
    if len(ids) == 1:
        batch += hyp3.submit_insar_isce_burst_job(granule1=ref[0], granule2=sec[0], name=name,
                                                  apply_water_mask=False, looks=a.looks)
    else:
        batch += hyp3.submit_insar_isce_multi_burst_job(reference=ref, secondary=sec, name=name,
                                                        apply_water_mask=False, looks=a.looks)
print(f"\nSubmitted {len(batch)} new jobs under the name '{name}' ({len(existing)} were already there).")
print("Check progress:  python hyp3/H2_download.py --track", a.track, "--status")
