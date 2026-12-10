#!/usr/bin/env python
"""
FAST TRACK F5 - Check, download and unzip the HyP3 burst interferograms of one track.

  python hyp3/H2_download.py --track A087 --status      # just show how many jobs are done / running / failed
  python hyp3/H2_download.py --track A087               # download every finished job not downloaded yet
  python hyp3/H2_download.py --track A087 --watch       # wait until all jobs finish, then download

Products go to data_hyp3/<TRK>/<product_name>/ (one folder per pair).
Safe to re-run: folders that already exist are skipped. Products stay on ASF for 14 days.
"""
import argparse
import os
from pathlib import Path

import hyp3_sdk as sdk

p = argparse.ArgumentParser()
p.add_argument("--track", required=True)
p.add_argument("--project", default="deadsea_mud")
p.add_argument("--status", action="store_true")
p.add_argument("--watch", action="store_true")
a = p.parse_args()

name = f"{a.project}_{a.track}"
try:
    hyp3 = sdk.HyP3()
except Exception:                                    # noqa: BLE001
    hyp3 = sdk.HyP3(prompt="password")

jobs = hyp3.find_jobs(name=name)
n = len(jobs)
ok = [j for j in jobs if j.succeeded()]
bad = [j for j in jobs if j.failed()]
print(f"{name}: {n} jobs | succeeded {len(ok)} | failed {len(bad)} | still running/pending {n - len(ok) - len(bad)}")
for j in bad:
    print("  FAILED:", (j.job_parameters or {}).get("granules") or j.job_parameters)
if a.status:
    raise SystemExit(0)

if a.watch and n - len(ok) - len(bad) > 0:
    try:
        jobs = hyp3.watch(jobs, timeout=4 * 3600, interval=120)
    except Exception as e:                           # noqa: BLE001  (HyP3Error on timeout)
        print(f"still running after 4 h ({e}); downloading what is finished, re-run later for the rest")
        jobs = hyp3.find_jobs(name=name)
    ok = [j for j in jobs if j.succeeded()]

out = Path("data_hyp3") / a.track
out.mkdir(parents=True, exist_ok=True)
new = 0
for j in ok:
    if j.expired():
        print("  expired (older than 14 days), resubmit:", j.job_id)
        continue
    prod = Path(j.files[0]["filename"]).stem          # zip name without .zip
    if (out / prod).is_dir():
        continue
    for z in j.download_files(out):
        sdk.util.extract_zipped_product(z)            # unzips next to the zip and deletes the zip
        new += 1
print(f"downloaded {new} new products -> {out}/  (total folders: {len([d for d in out.iterdir() if d.is_dir()])})")
print("Next:  python hyp3/H3_clip_to_aoi.py --track", a.track)
