#!/usr/bin/env python
"""
F10e (v2.1, new) - Paired test: does the shore contrast change between processing variants?

    python scripts/15_network_test.py --dir results/v2/profiles --base net_dt48 \
        --compare net_dt12 net_dt24 net_notropo

Reads <dir>/shoreline_segments_<tag>.csv written by 13_shoreline_profiles.py for each tag. For every zone,
component and band, it pairs the SAME along-shore segments of a variant and of the base, takes
(variant - base) per segment, and bootstraps the median difference over segments (90% interval).
If the interval excludes 0 AND the shift is at least --min-diff (2 mm/yr), the variant changes the result:
  * net_dt12 / net_dt24 vs net_dt48: the short-pair network is biased (fading signal) -> report dt48;
  * net_notropo vs the main run: the atmospheric correction moves the contrast -> say so, and check
    whether it removed real motion that correlates with elevation (the shore is the lowest ground).
All runs being compared must use the same lake mask (13 --lake), so that segments are identical.
Note: the descending track has no pairs longer than 24 days, so its "dt48" equals dt24; judge the network
test on the per-track LOS rows ("LOS A087...", "LOS D021...").
Writes <dir>/network_test.csv.
"""
import argparse
import os

import numpy as np
import pandas as pd

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--dir", default="results/v2/profiles")
p.add_argument("--base", required=True, help="tag of the reference run, e.g. net_dt48")
p.add_argument("--compare", nargs="+", required=True, help="tags to compare with the base")
p.add_argument("--nboot", type=int, default=4000)
p.add_argument("--min-diff", type=float, default=2.0,
               help="smallest change (mm/yr) that counts; smaller shifts are reported but not flagged")
a = p.parse_args()

rng = np.random.default_rng(0)
load = lambda t: pd.read_csv(os.path.join(a.dir, f"shoreline_segments_{t}.csv"))
base = load(a.base)
key = ["zone", "component", "band", "segment"]
# component names carry the track folder (e.g. "LOS A087_v2"): compare per track, not per folder name
norm = lambda df: df.assign(component=df.component.str.replace(r"^LOS (\w{4})\w*", r"LOS \1", regex=True))
base = norm(base)
rows = []
for tag in a.compare:
    path = os.path.join(a.dir, f"shoreline_segments_{tag}.csv")
    if not os.path.exists(path):
        print(f"(skip {tag}: {path} not found)")
        continue
    m = norm(load(tag)).merge(base, on=key, suffixes=("", "_base"))
    for (zone, comp, band), g in m.groupby(["zone", "component", "band"]):
        d = (g.contrast - g.contrast_base).to_numpy()
        if d.size < 3:
            continue
        b = np.median(rng.choice(d, (a.nboot, d.size)), axis=1)
        lo, hi = np.percentile(b, [5, 95])
        rows.append(dict(variant=tag, zone=zone, component=comp, band=band, n_segments=d.size,
                         base_contrast=np.median(g.contrast_base), variant_contrast=np.median(g.contrast),
                         median_diff=np.median(d), ci90_low=lo, ci90_high=hi,
                         outside_ci=bool(lo > 0 or hi < 0),
                         changes=bool((lo > 0 or hi < 0) and abs(np.median(d)) >= a.min_diff)))
T = pd.DataFrame(rows)
if T.empty:
    raise SystemExit("nothing to compare (check the tags and that 13 wrote shoreline_segments_<tag>.csv)")
T.to_csv(os.path.join(a.dir, "network_test.csv"), index=False)
show = T[T.band == "0-200"].copy()
pd.set_option("display.width", 160)
print(show.round(1).to_string(index=False))
print(f"\nsaved {os.path.join(a.dir, 'network_test.csv')} (both bands)")
hit = show[show.changes]
if hit.empty:
    small = show[show.outside_ci & ~show.changes]
    print(f"VERDICT: no variant changes the 0-200 m contrast by >= {a.min_diff} mm/yr beyond its 90% interval"
          + (f" ({len(small)} smaller shifts are outside the interval but below {a.min_diff} mm/yr)." if len(small) else "."))
else:
    print(f"VERDICT: these change the 0-200 m contrast by >= {a.min_diff} mm/yr, beyond the 90% interval:")
    for r in hit.itertuples():
        print(f"   {r.variant}: {r.zone}, {r.component}: {r.median_diff:+.1f} mm/yr [{r.ci90_low:+.1f}, {r.ci90_high:+.1f}]")
