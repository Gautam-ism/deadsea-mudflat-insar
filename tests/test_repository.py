"""Light tests that run without any SAR data (GitHub Actions runs them on every push).

They check the shared helpers, the viewing geometry behind the sensitivity table, the pinned pair
networks, and that the headline numbers quoted in README.md are the ones in reference_outputs/.
The full pipeline needs Earthdata, HyP3 credits and MintPy, so it is not run here; see
docs/REPRODUCE.md and tools/compare_to_reference.py for that.
"""
import os
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import deadsea_io as io  # noqa: E402

REF = os.path.join(ROOT, "reference_outputs")


# ---------- helpers in scripts/deadsea_io.py ----------
def test_parse_box_and_mask():
    box = io.parse_box("31.776:31.784,35.515:35.528")
    assert box == (31.776, 31.784, 35.515, 35.528)
    lon, lat = np.meshgrid([35.51, 35.52, 35.53], [31.77, 31.78, 31.79])
    m = io.box_mask(lon, lat, box)
    assert m.sum() == 1 and m[1, 1]


def test_rereference_moves_rates_not_contrasts():
    """The argument behind reporting band-minus-inland contrasts: a reference shift cancels."""
    rng = np.random.default_rng(0)
    v = rng.normal(0, 5, (50, 50))
    v[:10] -= 20.0                          # a "shore band" that sinks 20 mm/yr
    ok = np.ones_like(v, bool)
    sel = np.zeros_like(v, bool); sel[40:, 40:] = True
    v2, off = io.rereference(v, ok, sel)
    assert off == pytest.approx(np.median(v[40:, 40:]))
    contrast = lambda x: np.median(x[:10]) - np.median(x[20:30])   # noqa: E731
    assert contrast(v2) == pytest.approx(contrast(v))


def test_lake_and_distance_from_mask():
    unreliable = np.zeros((40, 30), bool)
    unreliable[30:] = True                  # lake = bottom 10 rows (largest unreliable region)
    unreliable[2, 2] = True                 # an isolated bad pixel is not the lake
    lake, dist, _, _ = io.lake_and_distance(~unreliable, pix_m=20.0)
    assert lake[30:].all() and not lake[:30].any()
    assert dist[29, 5] == pytest.approx(20.0)        # one row from the water
    assert dist[19, 5] == pytest.approx(220.0)       # eleven rows from the water


def test_polygon_mask_on_real_aoi():
    aoi = os.path.join(ROOT, "aoi", "mud_aoi.geojson")
    lon, lat = np.meshgrid(np.linspace(35.50, 35.57, 141), np.linspace(31.75, 31.77, 41))
    inside, poly = io.polygon_mask(lon, lat, aoi)
    assert inside.any() and not inside.all()
    assert poly[:, 0].min() > 35.51 and poly[:, 0].max() < 35.56


def test_los_vectors_match_sensitivity_table(tmp_path):
    """MintPy convention: e = -sin(inc) sin(az), u = cos(inc). With the mean angles of the two tracks this
    must give the numbers quoted in README.md (up 0.76/0.75, east -0.64/+0.66, north -0.11/-0.12)."""
    h5py = pytest.importorskip("h5py")
    expected = {"A087": (40.6, 100.0, -0.641, 0.759, -0.113), "D021": (41.7, 260.0, 0.655, 0.747, -0.116)}
    for trk, (inc, az, e_exp, u_exp, n_exp) in expected.items():
        d = tmp_path / trk / "inputs"; d.mkdir(parents=True)
        with h5py.File(d / "geometryGeo.h5", "w") as g:
            g["incidenceAngle"] = np.full((2, 2), inc, "f4")
            g["azimuthAngle"] = np.full((2, 2), az, "f4")
        e, u = io.los_vectors(trk, mintpy_root=str(tmp_path))
        assert e[0, 0] == pytest.approx(e_exp, abs=2e-3)
        assert u[0, 0] == pytest.approx(u_exp, abs=2e-3)
        n = np.sin(np.deg2rad(inc)) * np.cos(np.deg2rad(az))
        assert n == pytest.approx(n_exp, abs=2e-3)


def test_decomposition_algebra_west_shore():
    """Vertical/east from two LOS rates with north = 0, using the mean coefficients."""
    G = np.array([[0.759, -0.641], [0.747, 0.655]])
    U, E = -20.7, 21.2
    los = G @ [U, E]
    assert np.linalg.solve(G, los) == pytest.approx([U, E])
    assert los[0] < -25 and abs(los[1]) < 3      # asc sees both parts add up, desc sees them cancel


# ---------- pinned networks ----------
@pytest.mark.parametrize("trk,n,dt_max", [("A087", 204, 48), ("D021", 98, 24)])
def test_pinned_pairs(trk, n, dt_max):
    p = pd.read_csv(os.path.join(ROOT, "pairs", f"{trk}_pairs.csv"))
    assert len(p) == n and not p.duplicated(["date1", "date2"]).any()
    assert (pd.to_datetime(p.date2) > pd.to_datetime(p.date1)).all()
    dt = (pd.to_datetime(p.date2) - pd.to_datetime(p.date1)).dt.days
    assert (dt == p.dt_days).all() and dt.max() == dt_max


# ---------- the numbers in README.md come from reference_outputs ----------
def test_headline_contrasts():
    d = pd.read_csv(os.path.join(REF, "v2", "profiles", "shoreline_profiles_v2_area.csv"))
    d = d[d.band == "0-200"].set_index(["zone", "component"]).local_contrast.round(1)
    assert d[("West shore", "vertical (+ up)")] == -20.7
    assert d[("West shore", "east-west (+ east)")] == 21.2
    assert d[("West shore", "LOS A087_v2")] == -25.2
    assert d[("West shore", "LOS D021_v2")] == -2.7
    assert d[("North shore", "vertical (+ up)")] == -19.0
    assert d[("North shore", "LOS A087_v2")] == 0.1
    assert d[("North shore", "LOS D021_v2")] == -15.5


def test_headline_coherence():
    a = pd.read_csv(os.path.join(REF, "v1", "A087", "coherence_pairs.csv"))
    med = a.groupby("dt_days").coh_slide.median().round(2)
    assert med[6] == 0.91 and med[48] == 0.57


def test_robustness_variants_small():
    t = pd.read_csv(os.path.join(REF, "v2", "profiles", "network_test.csv"))
    t = t[t.band == "0-200"]
    assert t[t.variant == "net_dt24"].median_diff.abs().max() <= 1.5
    assert t[t.variant == "net_notropo"].median_diff.abs().max() <= 0.8
    assert t[t.variant == "net_dt12"].changes.sum() == 3


# ---------- tools/compare_to_reference.py ----------
def _results_like(tmp_path):
    """Lay the reference outputs out the way a new run writes results/."""
    import shutil
    r = tmp_path / "results"
    for trk in ("A087", "D021"):
        shutil.copytree(os.path.join(REF, "v1", trk), r / trk)
        shutil.copytree(os.path.join(REF, "v2", f"{trk}_v2"), r / f"{trk}_v2")
    for sub in ("profiles", "reference_test"):
        shutil.copytree(os.path.join(REF, "v2", sub), r / "v2" / sub)
    return r


def test_compare_tool_passes_identical_and_flags_changes(tmp_path):
    import subprocess
    r = _results_like(tmp_path)
    cmd = [sys.executable, os.path.join(ROOT, "tools", "compare_to_reference.py"),
           "--results", str(r), "--reference", REF, "--strict"]
    same = subprocess.run(cmd, capture_output=True, text=True)
    assert same.returncode == 0, same.stdout
    assert "0 to check" in same.stdout
    f = r / "v2" / "profiles" / "shoreline_profiles_v2_area.csv"
    d = pd.read_csv(f); d.loc[0, "local_contrast"] += 2.5; d.to_csv(f, index=False)
    changed = subprocess.run(cmd, capture_output=True, text=True)
    assert changed.returncode == 1 and "over tolerance" in changed.stdout


# ---------- inputs of scripts/16_paper_figures.py ----------
def test_inset_extract_covers_the_inset():
    import json
    gj = json.load(open(os.path.join(ROOT, "aoi", "naturalearth_inset.geojson")))
    kinds = {f["properties"]["kind"]: f["geometry"] for f in gj["features"]}
    assert set(kinds) == {"land", "lake"}
    pts = np.array([c for poly in kinds["lake"]["coordinates"] for ring in poly for c in ring])
    assert pts[:, 0].min() >= 33.8 and pts[:, 0].max() <= 37.2 and pts[:, 1].min() >= 29.3 and pts[:, 1].max() <= 33.5
    # the Dead Sea is among the lakes
    assert ((pts[:, 0] > 35.4) & (pts[:, 0] < 35.6) & (pts[:, 1] > 31.3) & (pts[:, 1] < 31.8)).any()


def test_reference_shift_table_in_log():
    """Figure 9c reads this table from the run log: a reference moves the band rate, never the contrast."""
    import re
    lines = open(os.path.join(REF, "v2", "logs", "H8_terminal_output.txt")).read().splitlines()
    start = next(i for i, s in enumerate(lines) if s.strip().startswith("3) Size of the shift"))
    rows = []
    for s in lines[start + 2:]:
        m = re.match(r"\s+(\S+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s*$", s)
        if not m:
            break
        rows.append((m.group(1), *map(float, m.groups()[1:])))
    t = pd.DataFrame(rows, columns=["ref", "asc_band", "asc_contrast", "desc_band", "desc_contrast"])
    assert list(t.ref) == ["current", "S1", "S4", "S6", "S8", "S7"]
    assert (t.asc_contrast == -14.0).all() and (t.desc_contrast == -14.4).all()
    assert t.asc_band.iloc[1:].between(-32, -23).all() and t.desc_band.iloc[1:].between(-37, -17).all()
