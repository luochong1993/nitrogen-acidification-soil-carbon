#!/usr/bin/env python3
"""v10 gap-fill analyses on existing grids/points (headline Pg locked to numbers_v03).

Adds:
- cropland fr threshold sensitivity of headline/dual totals (SSP5-8.5)
- leave-one-covariate partial pH–CUE slopes (cropland)
- climate × country (IND/CHN) dual-hit path totals
- SSP country Top-10 rank stability (recomputed from ens_maps; Abstract stays SSP5-8.5)
- ε×slope table already in numbers_v03 (re-exported for SI)

Writes: out/gap_fill_results_v10.json
"""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
from scipy import stats
from sklearn.linear_model import LinearRegression
import rasterio

ROOT = Path("/workspace/soil_microbe")
SG = Path("/workspace/soil_global")
OUT = ROOT / "out"
NUM = json.loads((OUT / "numbers_v03.json").read_text())
CT = json.loads((OUT / "country_dualhit_top15_v08.json").read_text())
EXP = json.loads((OUT / "experiment_results_v09.json").read_text())

mask = np.load(SG / "out/v4/mask.npy")
H, W = mask.shape
ens = np.load(SG / "out/v10/ens_maps.npz")
cue = np.load(ROOT / "data_aligned/cue_tao2023_10am.npz")["cue"].astype(np.float64)
ph = ens["p_ph_0_30"].astype(np.float64)
soc = ens["p_soc_0_30"].astype(np.float64)
geo = np.load(ROOT / "data_aligned/cell_geo_meta.npz")
iso = geo["iso"]
lat_band = geo["lat_band"]
lon = geo["lon"].astype(float)
lat = geo["lat"].astype(float)

lat1d = 90 - (np.arange(H) + 0.5) / 6.0
area = ((111.32 / 6) ** 2 * np.cos(np.deg2rad(lat1d))[:, None] * np.ones((1, W)) * 100)[mask]

MECH_MID = 0.03
EPS_MID = float(NUM["elasticity"]["mid_MAT_partial"])
SSPs = ["126", "245", "370", "585"]
OVERRIDES = {
    "CHN": "China", "USA": "United States", "RUS": "Russia", "IND": "India",
    "PAK": "Pakistan", "SDN": "Sudan", "ETH": "Ethiopia", "EGY": "Egypt",
    "TCD": "Chad", "KEN": "Kenya", "ARG": "Argentina", "AUS": "Australia",
    "FRA": "France", "TUR": "Turkey", "IRN": "Iran", "IRQ": "Iraq",
    "MEX": "Mexico", "BRA": "Brazil", "NGA": "Nigeria", "ZAF": "South Africa",
}

NOW = datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M Asia/Shanghai")
rng = np.random.default_rng(42)


def pg(v, sel):
    vv = np.nan_to_num(np.asarray(v, dtype=np.float64), nan=0.0)
    w = np.zeros_like(area)
    w[sel] = area[sel]
    return float(np.sum(vv * w) * 1e-9)


def area_Mkm2(sel):
    return float(area[sel].sum() / 1e8)


def name_for(code):
    return OVERRIDES.get(str(code), str(code))


# WorldClim covariates for leave-one-out
with rasterio.open(SG / "data/wc2.1_10m_bio/wc2.1_10m_bio_1.tif") as src:
    mat = src.read(1).astype(np.float64)[mask]; mat[mat < -100] = np.nan
with rasterio.open(SG / "data/wc2.1_10m_bio/wc2.1_10m_bio_12.tif") as src:
    mapa = src.read(1).astype(np.float64)[mask]; mapa[mapa < 0] = np.nan
logMAP = np.log(np.clip(mapa, 1, None))
logSOC = np.log(np.clip(soc, 1, None))

nin585 = np.load(SG / "out/v10/Nin_585_2020_2050.npz")
fr585 = nin585["fr"].astype(np.float64)
dph585 = ens["dph_585"].astype(np.float64)
nloss030_585 = ens["N_loss_0_30_585"].astype(np.float64)
nloss200_585 = ens["N_loss_0_200_585"].astype(np.float64)

valid_base = np.isfinite(cue) & np.isfinite(dph585) & np.isfinite(soc) & (cue > 0.05)


def mic_dsoc(dph, slope=MECH_MID, eps=EPS_MID):
    dcue = slope * dph
    rel = dcue / np.clip(cue, 0.05, None)
    return np.where(valid_base & np.isfinite(dph), soc * eps * rel, np.nan)


dsoc585 = mic_dsoc(dph585)
chem585 = np.where(np.isfinite(nloss030_585), -nloss030_585, np.nan)

# ---------------------------------------------------------------------------
# 1) Cropland fraction thresholds
# ---------------------------------------------------------------------------
fr_thresholds = [0.01, 0.05, 0.10, 0.20, 0.30]
fr_rows = []
for thr in fr_thresholds:
    crop = fr585 > thr
    acid = dph585 < 0
    hl = crop & acid & valid_base
    dual = hl & (dsoc585 < 0) & (nloss030_585 < 0)
    fr_rows.append({
        "fr_gt": thr,
        "headline_n": int(hl.sum()),
        "headline_area_Mkm2": area_Mkm2(hl),
        "dual_n": int(dual.sum()),
        "dual_area_Mkm2": area_Mkm2(dual),
        "mic_dSOC_Pg": pg(dsoc585, hl),
        "chem_SIC_0_30_Pg": pg(chem585, hl),
        "chem_SIC_0_200_Pg": -pg(nloss200_585, hl),
        "dual_mic_Pg": pg(dsoc585, dual),
        "dual_chem_Pg": pg(chem585, dual),
        "India_dual_mic_Pg": -pg(dsoc585, dual & (iso == "IND")),
        "India_dual_chem_Pg": pg(chem585, dual & (iso == "IND")),
        "China_dual_mic_Pg": -pg(dsoc585, dual & (iso == "CHN")),
        "China_dual_chem_Pg": pg(chem585, dual & (iso == "CHN")),
    })

# Locked check
locked_mic = float(NUM["headline_SSP585_crop_x_acid"]["microbial_dSOC_0_30_Pg_central"])
row01 = next(r for r in fr_rows if r["fr_gt"] == 0.01)
assert abs(row01["mic_dSOC_Pg"] - locked_mic) < 0.05, (row01["mic_dSOC_Pg"], locked_mic)

# ---------------------------------------------------------------------------
# 2) Leave-one-covariate partial pH–CUE (cropland fr>0.01)
# ---------------------------------------------------------------------------
crop01 = fr585 > 0.01
y = cue
X_full = np.column_stack([ph, mat, logMAP, logSOC])
names_full = ["pH", "MAT", "logMAP", "logSOC"]


def partial_pH(y, X, names, drop=None, nmax=120000):
    use = list(range(len(names)))
    if drop is not None:
        use = [i for i, n in enumerate(names) if n != drop]
    names2 = [names[i] for i in use]
    X2 = X[:, use]
    m = np.isfinite(y) & np.all(np.isfinite(X2), axis=1) & crop01
    y2, X2 = y[m], X2[m]
    if y2.size > nmax:
        ii = rng.choice(y2.size, nmax, replace=False)
        y2, X2 = y2[ii], X2[ii]
    ph_idx = names2.index("pH")
    others = [i for i in range(len(names2)) if i != ph_idx]
    if others:
        y_res = y2 - LinearRegression().fit(X2[:, others], y2).predict(X2[:, others])
        p_res = X2[:, ph_idx] - LinearRegression().fit(X2[:, others], X2[:, ph_idx]).predict(X2[:, others])
        slope, intercept, r, p, se = stats.linregress(p_res, y_res)
    else:
        slope, intercept, r, p, se = stats.linregress(X2[:, ph_idx], y2)
    model = LinearRegression().fit(X2, y2)
    return {
        "drop": drop or "none",
        "covariates": names2,
        "n": int(m.sum()),
        "partial_pH_slope": float(slope),
        "partial_pH_r": float(r),
        "partial_pH_p": float(p),
        "partial_pH_se": float(se),
        "r2_full": float(model.score(X2, y2)),
        "coef_pH": float(model.coef_[ph_idx]),
    }


loo = [
    partial_pH(y, X_full, names_full, drop=None),
    partial_pH(y, X_full, names_full, drop="MAT"),
    partial_pH(y, X_full, names_full, drop="logMAP"),
    partial_pH(y, X_full, names_full, drop="logSOC"),
]
# also raw OLS cropland
m_raw = crop01 & np.isfinite(y) & np.isfinite(ph)
if m_raw.sum() > 5000:
    idx = np.where(m_raw)[0]
    if len(idx) > 120000:
        idx = rng.choice(idx, 120000, replace=False)
    sl = stats.linregress(ph[idx], y[idx])
    raw_ols = {"n": int(m_raw.sum()), "slope": float(sl.slope), "r": float(sl.rvalue), "p": float(sl.pvalue)}
else:
    raw_ols = None

# ---------------------------------------------------------------------------
# 3) Climate × country dual-hit path totals (SSP5-8.5)
# ---------------------------------------------------------------------------
hl585 = (fr585 > 0.01) & (dph585 < 0) & valid_base
dual585 = hl585 & (dsoc585 < 0) & (nloss030_585 < 0)
clim_country = {}
for code in ("IND", "CHN"):
    clim_country[code] = []
    for band in ("Tropical", "Subtropical", "Temperate", "Boreal"):
        sel = dual585 & (iso == code) & (lat_band == band)
        if sel.sum() < 20:
            clim_country[code].append({
                "band": band, "n": int(sel.sum()), "area_Mkm2": area_Mkm2(sel) if sel.any() else 0.0,
                "mic_loss_Pg": 0.0, "chem_loss_Pg": 0.0,
            })
            continue
        clim_country[code].append({
            "band": band,
            "n": int(sel.sum()),
            "area_Mkm2": area_Mkm2(sel),
            "mic_loss_Pg": -pg(dsoc585, sel),
            "chem_loss_Pg": pg(chem585, sel),
        })

# ---------------------------------------------------------------------------
# 4) SSP country Top-10 rank stability
# ---------------------------------------------------------------------------
ssp_country = {}
for s in SSPs:
    nin = np.load(SG / f"out/v10/Nin_{s}_2020_2050.npz")
    fr = nin["fr"].astype(np.float64)
    dph = ens[f"dph_{s}"].astype(np.float64)
    nloss = ens[f"N_loss_0_30_{s}"].astype(np.float64)
    dsoc = mic_dsoc(dph)
    chem = np.where(np.isfinite(nloss), -nloss, np.nan)
    valid = np.isfinite(cue) & np.isfinite(dph) & np.isfinite(soc) & (cue > 0.05)
    hl = (fr > 0.01) & (dph < 0) & valid
    dual = hl & (dsoc < 0) & (nloss < 0)
    rows = []
    for code in np.unique(iso):
        if code == "UNK":
            continue
        sel = dual & (iso == code) & np.isfinite(dsoc) & np.isfinite(chem)
        if int(sel.sum()) < 10:
            continue
        mic = -pg(dsoc, sel)
        ch = pg(chem, sel)
        rows.append({
            "iso": str(code), "name": name_for(code),
            "mic_loss_Pg": mic, "chem_loss_Pg": ch, "total_loss_Pg": mic + ch,
            "area_Mkm2": area_Mkm2(sel), "n_cells": int(sel.sum()),
        })
    rows.sort(key=lambda r: r["total_loss_Pg"], reverse=True)
    top10 = rows[:10]
    ind_rank = next((i + 1 for i, r in enumerate(rows) if r["iso"] == "IND"), None)
    chn_rank = next((i + 1 for i, r in enumerate(rows) if r["iso"] == "CHN"), None)
    ssp_country[s] = {
        "label": NUM["by_SSP"][s]["label"],
        "headline_mic_Pg": pg(dsoc, hl),
        "headline_chem_Pg": pg(chem, hl),
        "dual_area_Mkm2": area_Mkm2(dual),
        "India_rank": ind_rank,
        "China_rank": chn_rank,
        "top10": top10,
        "India": next((r for r in rows if r["iso"] == "IND"), None),
        "China": next((r for r in rows if r["iso"] == "CHN"), None),
    }

# ---------------------------------------------------------------------------
# 5) ε×slope table from locked numbers
# ---------------------------------------------------------------------------
sens = NUM["by_SSP"]["585"]["sensitivity_grid"]
eps_slope_table = {k: {"headline_microbial_dSOC_Pg": v["headline_microbial_dSOC_Pg"],
                       "slope": v["slope"], "eps": v["eps"]} for k, v in sens.items()}

# ---------------------------------------------------------------------------
# Assemble
# ---------------------------------------------------------------------------
out = {
    "version": "v10_gap_fill",
    "generated": NOW,
    "note": "Sensitivity / diagnostics only. Headline Abstract Pg locked to numbers_v03 (fr>0.01 ∩ ΔpH<0, SSP5-8.5, Malik mid).",
    "headline_mic_Pg_locked": locked_mic,
    "fr_threshold_sensitivity": fr_rows,
    "leave_one_covariate_partial_pH_CUE": loo,
    "cropland_raw_ols_pH_CUE": raw_ols,
    "climate_x_country_dualhit": clim_country,
    "ssp_country_top10": ssp_country,
    "eps_slope_table_SSP585": eps_slope_table,
    "reuse_v09": {
        "counterfactual": EXP.get("counterfactual_diagnostic_mic_Pg"),
        "tao_all_sites_slope": EXP["tao_pH_CUE_strata"]["all_sites"]["slope"],
        "grid_IND_dual_slope": EXP["grid_regional_diagnostics"].get("ISO_IND_dual_pH_CUE"),
        "grid_CHN_dual_slope": EXP["grid_regional_diagnostics"].get("ISO_CHN_dual_pH_CUE"),
    },
    "still_field_only": [
        "Paired fertiliser×lime ΔpH–ΔCUE–ΔSOC plot trials",
        "Multi-year CUE time series under acidifying N",
        "Aligned global necromass raster for a third Pg path",
    ],
}
(OUT / "gap_fill_results_v10.json").write_text(json.dumps(out, indent=2))
print("wrote gap_fill_results_v10.json")
print("fr thresholds mic Pg:", [(r["fr_gt"], round(r["mic_dSOC_Pg"], 3)) for r in fr_rows])
print("loo slopes:", [(r["drop"], round(r["partial_pH_slope"], 5)) for r in loo])
print("SSP India/China ranks:", {s: (ssp_country[s]["India_rank"], ssp_country[s]["China_rank"]) for s in SSPs})
print("clim IND:", clim_country["IND"])
print("clim CHN:", clim_country["CHN"])
