# Local ISCE2 topsStack route (written, not run)

These scripts were prepared as the first plan and kept for the next stage (full resolution, LiDAR DEM). They have **not** been run; expect to debug them. They use a separate conda environment, not `deadsea-hyp3`.

| Script | Step |
|---|---|
| `scripts/00_environment.sh` | Create the local-processing environment (ISCE2 with Sentinel-1C/1D support, MintPy) |
| `scripts/01_search_bursts.py` | Find tracks, bursts and dates covering the AOI; writes `search/` tables |
| `scripts/02_download_bursts.sh <REL_ORBIT> <ASC\|DSC> <START> <END>` | Download only the bursts over the AOI and assemble SAFE files (ASF burst2stack; needs `~/.netrc`) |
| `scripts/03_orbits_dem.sh <TRK>` | Precise orbits and a Copernicus GLO-30 DEM in ISCE format (swap in a LiDAR DEM here) |
| `scripts/04_stack_sentinel.sh <TRK> <START> <STOP> [REF_DATE]` | Configure the topsStack run files (box from `aoi/extents.txt`) |
| `scripts/05_run_isce.sh <TRK> [FIRST_STEP]` | Run the topsStack steps in order with one log per step; resume from a step |
| `mintpy/DeadSeaMud_template.txt` | MintPy template for the local stack |
| `scripts/09_mintpy_figures.sh <TRK>` | Standard MintPy figures and exports |

Scripts 06–08 and 10–15 work on either route (`--mintpy processing/<TRK>/mintpy` for the local stack). `aoi/extents.txt` lists the download, processing, DEM and MintPy boxes; the download box is padded north–south so that at least two bursts are fetched, which ESD coregistration needs.
