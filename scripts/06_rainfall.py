#!/usr/bin/env python
"""
STEP 10 (PROCEDURE.md) - Daily rainfall for the AOI (ERA5 reanalysis via Open-Meteo, free, no account).

Usage:
    python scripts/06_rainfall.py --start 2025-11-01 --end 2026-11-30
Output:
    ancillary/rain_daily.csv   (date, precip_mm)
    ancillary/rain_daily.png
Note: ERA5 is ~25-30 km resolution -> use it to identify RAIN DAYS, not exact amounts.
If you get station data (Israel Meteorological Service, e.g. a north Dead Sea / Jericho area station), prefer it.
"""
import argparse
import os

import matplotlib.pyplot as plt
import pandas as pd
import requests

p = argparse.ArgumentParser()
p.add_argument("--lat", type=float, default=31.761)
p.add_argument("--lon", type=float, default=35.538)
p.add_argument("--start", required=True)
p.add_argument("--end", required=True)
a = p.parse_args()

url = "https://archive-api.open-meteo.com/v1/archive"
params = dict(latitude=a.lat, longitude=a.lon, start_date=a.start, end_date=a.end,
              daily="precipitation_sum", timezone="Asia/Jerusalem")
r = requests.get(url, params=params, timeout=60)
r.raise_for_status()
d = r.json()["daily"]
df = pd.DataFrame({"date": pd.to_datetime(d["time"]), "precip_mm": d["precipitation_sum"]})
os.makedirs("ancillary", exist_ok=True)
df.to_csv("ancillary/rain_daily.csv", index=False)

wet = df[df.precip_mm >= 1.0]
print(f"{len(df)} days, {len(wet)} days with >=1 mm, total {df.precip_mm.sum():.1f} mm")
print(wet.to_string(index=False))

fig, ax = plt.subplots(figsize=(11, 3))
ax.bar(df.date, df.precip_mm, width=1.0, color="tab:blue")
ax.set_ylabel("Precipitation (mm/day)")
ax.set_title(f"Daily precipitation (ERA5 via Open-Meteo) at {a.lat:.3f}N {a.lon:.3f}E")
fig.tight_layout()
fig.savefig("ancillary/rain_daily.png", dpi=200)
print("saved ancillary/rain_daily.csv and .png")
