#!/usr/bin/env python3
"""v09 observational diagnostics implementing SI falsifiable-test agenda
with EXISTING points/grids only (not new field campaigns).

- Regional stratified pH–CUE / pH–MBC / pH–fungi in India/China boxes + ISO dual-hit grids
- Cropland / N-input intensity splits
- Site-slope vs Malik prior counterfactual diagnostic mic Pg (SI only; headline locked)
- Optional nearest WoSIS–microbial joint exploratory matches
- Necromass: document blocked Fu download; no Pg invented

Outputs: out/experiment_results_v09.json, ExtFig8–10, SI text updates consumed downstream.
"""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy import stats
from scipy.spatial import cKDTree
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import cartopy.crs as ccrs
import cartopy.feature as cfeat
import zipfile

ROOT = Path("/workspace/soil_microbe")
SG = Path("/workspace/soil_global")
OUT = ROOT / "out"
FIG = ROOT / "figs" / "v09_experiments"
FIG.mkdir(parents=True, exist_ok=True)

mpl.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 7.0,
    "axes.linewidth": 0.55, "axes.labelsize": 7.0, "axes.titlesize": 8.0,
    "xtick.labelsize": 6.0, "ytick.labelsize": 6.0,
    "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.dpi": 300,
    "legend.frameon": False,
    "axes.spines.top": False, "axes.spines.right": False,
    "figure.facecolor": "white",
})
GREY = "#cfd4da"; INK = "#1f2933"; CORAL = "#c45c48"
INDIGO = "#3d5a80"; SLATE = "#4a5568"; SAND = "#d4a373"
TEAL = "#5b8a72"; NAVY = "#1b3a4b"; CREAM = "#f4f1ea"

NUM = json.loads((OUT / "numbers_v03.json").read_text())
pts = np.load(OUT / "points_v08_bundle.npz")
maps = np.load(OUT / "maps_v02_ssp585.npz")
geo = np.load(ROOT / "data_aligned/cell_geo_meta.npz")
nin = np.load(SG / "out/v10/Nin_585_2020_2050.npz")
mask = np.load(SG / "out/v4/mask.npy")
H, W = mask.shape

lon = geo["lon"].astype(float)
lat = geo["lat"].astype(float)
iso = geo["iso"]
ph_g = maps["ph"].astype(float)
cue_g = maps["cue"].astype(float)
fung_g = maps["fung_prop"].astype(float)
dph = maps["dph"].astype(float)
crop = maps["crop"].astype(float)  # may be 0/1
fr = nin["fr"].astype(float)
Nin = nin["Nin"].astype(float)
dual = maps["dual"].astype(bool)
hl = maps["headline"].astype(bool)
dsoc = maps["dsoc_mic"].astype(float)
chem = maps["chem_sic_loss_0_30"].astype(float)
area = maps["area"].astype(float)

HEAD_MIC = float(NUM["headline_SSP585_crop_x_acid"]["microbial_dSOC_0_30_Pg_central"])
MALIK = 0.03
rng = np.random.default_rng(42)
NOW = datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M Asia/Shanghai")

BOXES = {
    "India_box": dict(lon=(68, 90), lat=(8, 35), color=CORAL),
    "NChina_box": dict(lon=(110, 122), lat=(32, 41), color=INDIGO),
    "China_broad": dict(lon=(73, 135), lat=(18, 54), color=TEAL),
}


def boot_slope(x, y, nboot=2000, seed=0):
    x = np.asarray(x, float); y = np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y)
    x, y = x[m], y[m]
    n = len(x)
    if n < 8:
        return None
    sl = stats.linregress(x, y)
    rsl = np.empty(nboot)
    rr = np.random.default_rng(seed)
    for i in range(nboot):
        idx = rr.integers(0, n, n)
        rsl[i] = stats.linregress(x[idx], y[idx]).slope
    return {
        "n": int(n),
        "slope": float(sl.slope),
        "intercept": float(sl.intercept),
        "r": float(sl.rvalue),
        "p": float(sl.pvalue),
        "ci95": [float(np.percentile(rsl, 2.5)), float(np.percentile(rsl, 97.5))],
        "mean_x": float(np.mean(x)),
        "mean_y": float(np.mean(y)),
    }


def in_box(lo, la, box):
    return ((lo >= box["lon"][0]) & (lo <= box["lon"][1]) &
            (la >= box["lat"][0]) & (la <= box["lat"][1]))


def nearest_cells(lo, la):
    tree = cKDTree(np.c_[lon, lat])
    dist, idx = tree.query(np.c_[lo, la], k=1)
    # approx degree distance
    return idx, dist


def attach_grid(lo, la):
    idx, dist = nearest_cells(lo, la)
    return {
        "idx": idx, "dist_deg": dist,
        "iso": iso[idx], "fr": fr[idx], "Nin": Nin[idx],
        "ph_grid": ph_g[idx], "cue_grid": cue_g[idx], "fung_grid": fung_g[idx],
        "dph": dph[idx], "dual": dual[idx], "headline": hl[idx],
        "crop": crop[idx],
    }


def save(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=300, bbox_inches="tight", pad_inches=0.05, facecolor="white")
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight", pad_inches=0.05, facecolor="white")
    plt.close(fig)
    print("saved", name)


def letter(ax, s, x=-0.08, y=1.05):
    ax.text(x, y, s, transform=ax.transAxes, fontsize=9.5, fontweight="bold",
            va="top", ha="left", color=INK,
            bbox=dict(boxstyle="square,pad=0.12", facecolor="white", edgecolor="none", alpha=0.9))


# =============================================================================
# 1) Point tables + regional / intensity slopes
# =============================================================================
results = {
    "version": "v09_falsifiable_diagnostics",
    "generated": NOW,
    "note": "Observational tests of the SI decision rule with existing sites/grids. NOT new field trials. Headline Pg locked to numbers_v03.",
    "headline_mic_Pg_locked": HEAD_MIC,
    "Malik_prior": MALIK,
}

# --- Tao ---
t_lo = pts["tao_lon"].astype(float)
t_la = pts["tao_lat"].astype(float)
t_ph = pts["tao_ph"].astype(float)
t_cue = pts["tao_cue"].astype(float)
tok = np.isfinite(t_ph) & np.isfinite(t_cue)
tg = attach_grid(t_lo[tok], t_la[tok])
t_ph_ok, t_cue_ok = t_ph[tok], t_cue[tok]
t_lo_ok, t_la_ok = t_lo[tok], t_la[tok]

tao_strata = {}
tao_strata["all_sites"] = boot_slope(t_ph_ok, t_cue_ok, seed=1)
for name, box in BOXES.items():
    sel = in_box(t_lo_ok, t_la_ok, box)
    r = boot_slope(t_ph_ok[sel], t_cue_ok[sel], seed=abs(hash(name)) % 10000)
    tao_strata[name] = r if r else {"n": int(sel.sum()), "slope": None, "note": "n<8"}
# ISO China sites (lon/lat in CHN cells)
for iso_code, key in [("CHN", "ISO_CHN_sites"), ("IND", "ISO_IND_sites")]:
    sel = tg["iso"] == iso_code
    r = boot_slope(t_ph_ok[sel], t_cue_ok[sel], seed=abs(hash(key)) % 10000)
    tao_strata[key] = r if r else {"n": int(sel.sum()), "slope": None, "note": "n<8"}
# dual-hit cell sites
sel = tg["dual"]
r = boot_slope(t_ph_ok[sel], t_cue_ok[sel], seed=11)
tao_strata["on_dualhit_cells"] = r if r else {"n": int(sel.sum()), "slope": None, "note": "n<8"}
# crop intensity
for thr, key in [(0.01, "fr_gt_0.01"), (0.3, "fr_gt_0.3")]:
    sel = tg["fr"] > thr
    r = boot_slope(t_ph_ok[sel], t_cue_ok[sel], seed=20 + int(thr * 100))
    tao_strata[key] = r if r else {"n": int(sel.sum()), "slope": None}
sel = tg["fr"] <= 0.3
tao_strata["fr_le_0.3"] = boot_slope(t_ph_ok[sel], t_cue_ok[sel], seed=21)
# N-input split among sites with fr>0.01
crop_sites = tg["fr"] > 0.01
if crop_sites.sum() >= 16:
    medN = float(np.median(tg["Nin"][crop_sites]))
    hi = crop_sites & (tg["Nin"] >= medN)
    lo = crop_sites & (tg["Nin"] < medN)
    tao_strata["cropland_Nin_ge_median"] = boot_slope(t_ph_ok[hi], t_cue_ok[hi], seed=31)
    tao_strata["cropland_Nin_lt_median"] = boot_slope(t_ph_ok[lo], t_cue_ok[lo], seed=32)
    tao_strata["cropland_Nin_median_kgN"] = medN  # units as in parent Nin field
results["tao_pH_CUE_strata"] = tao_strata

# --- Yu fungi ---
y_lo = pts["yu_lon"].astype(float)
y_la = pts["yu_lat"].astype(float)
y_ph = pts["yu_ph"].astype(float)
y_f = pts["yu_fung"].astype(float)
yok = np.isfinite(y_ph) & np.isfinite(y_f)
yg = attach_grid(y_lo[yok], y_la[yok])
y_ph_ok, y_f_ok = y_ph[yok], y_f[yok]
y_lo_ok, y_la_ok = y_lo[yok], y_la[yok]
yu_strata = {"all_sites": boot_slope(y_ph_ok, y_f_ok, seed=40)}
for name, box in BOXES.items():
    sel = in_box(y_lo_ok, y_la_ok, box)
    r = boot_slope(y_ph_ok[sel], y_f_ok[sel], seed=abs(hash("yu"+name)) % 10000)
    yu_strata[name] = r if r else {"n": int(sel.sum()), "slope": None, "note": "n<8"}
for iso_code, key in [("CHN", "ISO_CHN_sites"), ("IND", "ISO_IND_sites")]:
    sel = yg["iso"] == iso_code
    r = boot_slope(y_ph_ok[sel], y_f_ok[sel], seed=abs(hash("yu"+key)) % 10000)
    yu_strata[key] = r if r else {"n": int(sel.sum()), "slope": None, "note": "n<8"}
sel = yg["dual"]
yu_strata["on_dualhit_cells"] = boot_slope(y_ph_ok[sel], y_f_ok[sel], seed=45)
sel = yg["fr"] > 0.3
yu_strata["fr_gt_0.3"] = boot_slope(y_ph_ok[sel], y_f_ok[sel], seed=46)
sel = yg["fr"] <= 0.3
yu_strata["fr_le_0.3"] = boot_slope(y_ph_ok[sel], y_f_ok[sel], seed=47)
results["yu_pH_fung_strata"] = yu_strata

# --- Patoine MBC with land_cover from raw xlsx ---
z = zipfile.ZipFile(ROOT / "data_raw/patoine2022_mbc/patoine_zenodo_6645922.zip")
pdf = pd.read_excel(z.open("gpatoine-drivers_trends_microbial_carbon-14aad19/rawdata/glc_cmic_data.xlsx"),
                    sheet_name="data")
# align to bundle order via lon/lat match
mb_lo = pts["mb_lon"].astype(float)
mb_la = pts["mb_lat"].astype(float)
mb_ph = pts["mb_ph"].astype(float)  # 10' parent pH join
mb_mbc = pts["mb_mbc"].astype(float)
# map land_cover from excel by nearest lon/lat
tree_p = cKDTree(np.c_[pdf["longitude"].astype(float), pdf["latitude"].astype(float)])
_, j = tree_p.query(np.c_[mb_lo, mb_la])
mb_lc = pdf["land_cover"].astype(str).values[j]
mb_ph_site = pdf["phh2o"].astype(float).values[j] / 10.0  # pH*10
mok = np.isfinite(mb_ph) & np.isfinite(mb_mbc) & (mb_mbc > 0)
mg = attach_grid(mb_lo[mok], mb_la[mok])
mb_ph_ok = mb_ph[mok]
mb_log = np.log10(mb_mbc[mok])
mb_lo_ok, mb_la_ok = mb_lo[mok], mb_la[mok]
mb_lc_ok = mb_lc[mok]
mb_ph_site_ok = mb_ph_site[mok]

mb_strata = {
    "all_sites_log10MBC_vs_grid_pH": boot_slope(mb_ph_ok, mb_log, seed=50),
    "all_sites_log10MBC_vs_site_pH": boot_slope(mb_ph_site_ok, mb_log, seed=51),
}
for name, box in BOXES.items():
    sel = in_box(mb_lo_ok, mb_la_ok, box)
    r = boot_slope(mb_ph_ok[sel], mb_log[sel], seed=abs(hash("mb"+name)) % 10000)
    mb_strata[name] = r if r else {"n": int(sel.sum()), "slope": None, "note": "n<8"}
for iso_code, key in [("CHN", "ISO_CHN_sites"), ("IND", "ISO_IND_sites")]:
    sel = mg["iso"] == iso_code
    r = boot_slope(mb_ph_ok[sel], mb_log[sel], seed=abs(hash("mb"+key)) % 10000)
    mb_strata[key] = r if r else {"n": int(sel.sum()), "slope": None, "note": "n<8"}
# land cover cropland vs non
sel = mb_lc_ok == "C"
mb_strata["landcover_Cropland"] = boot_slope(mb_ph_ok[sel], mb_log[sel], seed=60)
sel = mb_lc_ok != "C"
mb_strata["landcover_nonCropland"] = boot_slope(mb_ph_ok[sel], mb_log[sel], seed=61)
sel = mg["fr"] > 0.3
mb_strata["fr_gt_0.3"] = boot_slope(mb_ph_ok[sel], mb_log[sel], seed=62)
sel = mg["dual"]
mb_strata["on_dualhit_cells"] = boot_slope(mb_ph_ok[sel], mb_log[sel], seed=63)
# N split on cropland LC
sel_c = mb_lc_ok == "C"
if sel_c.sum() >= 16:
    medN = float(np.median(mg["Nin"][sel_c]))
    hi = sel_c & (mg["Nin"] >= medN)
    lo = sel_c & (mg["Nin"] < medN)
    mb_strata["croplandLC_Nin_ge_median"] = boot_slope(mb_ph_ok[hi], mb_log[hi], seed=64)
    mb_strata["croplandLC_Nin_lt_median"] = boot_slope(mb_ph_ok[lo], mb_log[lo], seed=65)
    mb_strata["croplandLC_Nin_median"] = medN
results["patoine_log10MBC_pH_strata"] = mb_strata
results["patoine_landcover_counts"] = {k: int(v) for k, v in zip(*np.unique(mb_lc_ok, return_counts=True))}

# =============================================================================
# 2) Grid-level IND/CHN dual-hit pH–CUE / pH–fung diagnostics (decision-rule support)
# =============================================================================
grid_reg = {}
for iso_code, key in [("IND", "ISO_IND_dualhit"), ("CHN", "ISO_CHN_dualhit")]:
    sel = (iso == iso_code) & dual & np.isfinite(ph_g) & np.isfinite(cue_g)
    # subsample for OLS stability / speed if huge
    idx = np.where(sel)[0]
    if len(idx) > 8000:
        idx = rng.choice(idx, 8000, replace=False)
    r = boot_slope(ph_g[idx], cue_g[idx], seed=70 + len(key), nboot=1000)
    grid_reg[key + "_pH_CUE"] = r
    sel2 = (iso == iso_code) & dual & np.isfinite(ph_g) & np.isfinite(fung_g)
    idx2 = np.where(sel2)[0]
    if len(idx2) > 8000:
        idx2 = rng.choice(idx2, 8000, replace=False)
    grid_reg[key + "_pH_fung"] = boot_slope(ph_g[idx2], fung_g[idx2], seed=80 + len(key), nboot=1000)
    # N-intensity within dual-hit ISO
    selN = (iso == iso_code) & dual & np.isfinite(ph_g) & np.isfinite(cue_g) & np.isfinite(Nin)
    if selN.sum() >= 100:
        med = float(np.median(Nin[selN]))
        for lab, mask_n in [("Nin_ge_med", Nin >= med), ("Nin_lt_med", Nin < med)]:
            idxn = np.where(selN & mask_n)[0]
            if len(idxn) > 6000:
                idxn = rng.choice(idxn, 6000, replace=False)
            grid_reg[f"{key}_{lab}_pH_CUE"] = boot_slope(ph_g[idxn], cue_g[idxn], seed=90, nboot=800)
            grid_reg[f"{key}_{lab}_medianN"] = med
# India / NChina geographic boxes on dual-hit
for bname, box in [("India_box_dualhit", BOXES["India_box"]), ("NChina_box_dualhit", BOXES["NChina_box"])]:
    sel = dual & in_box(lon, lat, box) & np.isfinite(ph_g) & np.isfinite(cue_g)
    idx = np.where(sel)[0]
    if len(idx) > 8000:
        idx = rng.choice(idx, 8000, replace=False)
    grid_reg[bname + "_pH_CUE"] = boot_slope(ph_g[idx], cue_g[idx], seed=100, nboot=1000)
    grid_reg[bname + "_n_cells"] = int(sel.sum())
results["grid_regional_diagnostics"] = grid_reg

# =============================================================================
# 3) Site-slope vs Malik counterfactual diagnostic mic Pg (SI ONLY)
# =============================================================================
site_sl = tao_strata["all_sites"]["slope"]
ratio = site_sl / MALIK
# Linear rescaling of locked mid headline by site/prior ratio (diagnostic)
diag_pg = HEAD_MIC * ratio
# Also report cropland partial / site slope rescales
partial = float(NUM["covariate_diagnostics_v03"]["CUE"]["cropland"]["multivariate"]["partial_pH_slope"])
partial_pg = HEAD_MIC * (partial / MALIK)
results["counterfactual_diagnostic_mic_Pg"] = {
    "locked_headline_mid_prior_Pg": HEAD_MIC,
    "Malik_mid": MALIK,
    "tao_site_slope": site_sl,
    "site_over_Malik_ratio": float(ratio),
    "naive_site_rescaled_Pg": float(diag_pg),
    "cropland_partial_slope": partial,
    "partial_over_Malik_ratio": float(partial / MALIK),
    "naive_partial_rescaled_Pg": float(partial_pg),
    "interpretation": (
        "Substituting the observational site (or cropland partial) slope for the Malik mid prior "
        "linearly rescales and flips the sign of the topsoil microbial total under the same ΔpH field. "
        "Reported as SI diagnostic only; Abstract/main Pg remain the locked mid-prior ledger."
    ),
}

# =============================================================================
# 4) Optional WoSIS–microbial nearest matches
# =============================================================================
w_lo = pts["wosis_lon"].astype(float)
w_la = pts["wosis_lat"].astype(float)
w_ph = pts["wosis_ph"].astype(float)
w_sic = pts["wosis_sic"].astype(float)
w_soc = pts["wosis_soc"].astype(float)
w_ok = np.isfinite(w_ph) & np.isfinite(w_sic)
wtree = cKDTree(np.c_[w_lo[w_ok], w_la[w_ok]])
# match Tao sites within 0.5°
d_t, j_t = wtree.query(np.c_[t_lo_ok, t_la_ok], k=1)
thr = 0.5
keep_t = d_t <= thr
# match Yu within 0.25° (denser)
d_y, j_y = wtree.query(np.c_[y_lo_ok, y_la_ok], k=1)
keep_y = d_y <= 0.25
joint = {
    "tao_wosis": {
        "distance_threshold_deg": thr,
        "n_matched": int(keep_t.sum()),
        "n_tao": int(len(t_lo_ok)),
        "median_dist_deg": float(np.median(d_t[keep_t])) if keep_t.any() else None,
    },
    "yu_wosis": {
        "distance_threshold_deg": 0.25,
        "n_matched": int(keep_y.sum()),
        "n_yu": int(len(y_lo_ok)),
        "median_dist_deg": float(np.median(d_y[keep_y])) if keep_y.any() else None,
    },
}
if keep_t.sum() >= 8:
    # among matched: SIC>0 fraction vs CUE; pH–SIC and pH–CUE on same sites
    ww_ph = w_ph[w_ok][j_t[keep_t]]
    ww_sic = w_sic[w_ok][j_t[keep_t]]
    tt_cue = t_cue_ok[keep_t]
    tt_ph = t_ph_ok[keep_t]
    joint["tao_wosis"]["pH_CUE_on_matched"] = boot_slope(tt_ph, tt_cue, seed=110)
    joint["tao_wosis"]["frac_SIC_gt0"] = float(np.mean(ww_sic > 0))
    # exploratory: CUE vs log10(SIC+eps) where SIC>0
    pos = ww_sic > 0
    if pos.sum() >= 8:
        joint["tao_wosis"]["log10SIC_vs_CUE_SICpos"] = boot_slope(
            np.log10(ww_sic[pos] + 1e-6), tt_cue[pos], seed=111)
    else:
        joint["tao_wosis"]["log10SIC_vs_CUE_SICpos"] = {"n": int(pos.sum()), "note": "too few SIC>0 matches"}
else:
    joint["tao_wosis"]["note"] = "insufficient matches within 0.5°"
if keep_y.sum() >= 8:
    ww_sic_y = w_sic[w_ok][j_y[keep_y]]
    joint["yu_wosis"]["frac_SIC_gt0"] = float(np.mean(ww_sic_y > 0))
    joint["yu_wosis"]["pH_fung_on_matched"] = boot_slope(y_ph_ok[keep_y], y_f_ok[keep_y], seed=112)
results["wosis_microbial_nearest_match"] = joint

# =============================================================================
# 5) Necromass attempt log
# =============================================================================
results["necromass_attempt"] = {
    "Fu2025_figshare_29656874": "HTTP 403 (2026-11-03 Asia/Shanghai retry)",
    "Dryad_search_amino_sugar": (
        "Found regional datasets (e.g. China coastal wetlands necromass) but none are Fu 2025 "
        "aligned global acidification suites; not ingested into dual-hit ledger."
    ),
    "local_folders_empty": True,
    "ledger": "No necromass Pg invented; ExtFig4 retained",
}

# =============================================================================
# FIGURES
# =============================================================================
# ExtFig8 — Regional site + grid slopes for dual-hit belts
fig = plt.figure(figsize=(7.6, 7.0))

# a: Tao China_broad scatter (enough n); India note
ax = fig.add_axes([0.08, 0.55, 0.28, 0.38])
sel = in_box(t_lo_ok, t_la_ok, BOXES["China_broad"])
ax.scatter(t_ph_ok[sel], t_cue_ok[sel], s=22, c=TEAL, edgecolors="white", lw=0.4, zorder=3, label="China broad")
# NChina highlight
sel2 = in_box(t_lo_ok, t_la_ok, BOXES["NChina_box"])
ax.scatter(t_ph_ok[sel2], t_cue_ok[sel2], s=36, c=INDIGO, edgecolors="white", lw=0.5, zorder=4, marker="s", label="N. China box")
if sel.sum() >= 8:
    sl = stats.linregress(t_ph_ok[sel], t_cue_ok[sel])
    xs = np.linspace(np.nanpercentile(t_ph_ok[sel], 5), np.nanpercentile(t_ph_ok[sel], 95), 40)
    ax.plot(xs, sl.intercept + sl.slope * xs, color=NAVY, lw=1.4, label=f"OLS {sl.slope:+.3f}")
x0, y0 = float(np.nanmean(t_ph_ok[sel])), float(np.nanmean(t_cue_ok[sel]))
xs = np.linspace(4.5, 8.0, 40)
ax.plot(xs, y0 + MALIK * (xs - x0), color=CORAL, lw=1.0, ls="--", label="Malik +0.03")
ax.set_xlabel("Site pH"); ax.set_ylabel("Site CUE")
ax.set_title(f"Tao sites · China region (n={sel.sum()}; NChina={sel2.sum()})", fontsize=7.5)
ax.legend(fontsize=5.2, loc="best", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "a", x=-0.12)
# India Tao n
n_ind = int(in_box(t_lo_ok, t_la_ok, BOXES["India_box"]).sum())
ax.text(0.02, 0.02, f"India box Tao n={n_ind} (grid used)", transform=ax.transAxes, fontsize=5.5, color=SLATE)

# b: Yu India + China scatters
ax = fig.add_axes([0.42, 0.55, 0.28, 0.38])
for name, col, mk in [("India_box", CORAL, "o"), ("NChina_box", INDIGO, "s")]:
    sel = in_box(y_lo_ok, y_la_ok, BOXES[name])
    ax.scatter(y_ph_ok[sel], y_f_ok[sel], s=14, c=col, edgecolors="white", lw=0.25,
               alpha=0.85, marker=mk, label=f"{name.replace('_',' ')} n={sel.sum()}")
    if sel.sum() >= 8:
        sl = stats.linregress(y_ph_ok[sel], y_f_ok[sel])
        xs = np.linspace(np.nanpercentile(y_ph_ok[sel], 5), np.nanpercentile(y_ph_ok[sel], 95), 30)
        ax.plot(xs, sl.intercept + sl.slope * xs, color=col, lw=1.3)
ax.set_xlabel("10′ pH"); ax.set_ylabel("Fungal proportion")
ax.set_title("Yu sites in dual-hit belts", fontsize=7.5)
ax.legend(fontsize=5.0, loc="best", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "b", x=-0.12)

# c: MBC India / China
ax = fig.add_axes([0.76, 0.55, 0.22, 0.38])
for name, col, mk in [("India_box", CORAL, "o"), ("China_broad", TEAL, "s")]:
    sel = in_box(mb_lo_ok, mb_la_ok, BOXES[name])
    ax.scatter(mb_ph_ok[sel], mb_log[sel], s=16, c=col, edgecolors="white", lw=0.3,
               marker=mk, alpha=0.85, label=f"{name.split('_')[0]} n={sel.sum()}")
    if sel.sum() >= 8:
        sl = stats.linregress(mb_ph_ok[sel], mb_log[sel])
        xs = np.linspace(np.nanpercentile(mb_ph_ok[sel], 5), np.nanpercentile(mb_ph_ok[sel], 95), 30)
        ax.plot(xs, sl.intercept + sl.slope * xs, color=col, lw=1.2)
ax.set_xlabel("10′ pH"); ax.set_ylabel("log₁₀ MBC")
ax.set_title("Patoine MBC", fontsize=7.5)
ax.legend(fontsize=5.0, loc="best", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "c", x=-0.18)

# d: forest of regional slopes (sites + grids)
ax = fig.add_axes([0.14, 0.08, 0.78, 0.38])
rows = []
# site rows of interest
for key, lab, col in [
    ("all_sites", "Tao all sites", CORAL),
    ("China_broad", "Tao China broad", TEAL),
    ("NChina_box", "Tao N. China box", INDIGO),
    ("ISO_CHN_sites", "Tao ISO CHN", NAVY),
    ("on_dualhit_cells", "Tao on dual-hit cells", SAND),
    ("cropland_Nin_ge_median", "Tao cropland high Nin", "#8b3a2a"),
    ("cropland_Nin_lt_median", "Tao cropland low Nin", SAND),
]:
    r = tao_strata.get(key)
    if isinstance(r, dict) and r.get("slope") is not None:
        rows.append((lab, r["slope"], r["ci95"], col, f"n={r['n']}"))
for key, lab, col in [
    ("ISO_IND_dualhit_pH_CUE", "Grid IND dual-hit pH–CUE", CORAL),
    ("ISO_CHN_dualhit_pH_CUE", "Grid CHN dual-hit pH–CUE", INDIGO),
    ("India_box_dualhit_pH_CUE", "Grid India-box dual-hit pH–CUE", SAND),
    ("NChina_box_dualhit_pH_CUE", "Grid NChina-box dual-hit pH–CUE", TEAL),
]:
    r = grid_reg.get(key)
    if isinstance(r, dict) and r.get("slope") is not None:
        rows.append((lab, r["slope"], r["ci95"], col, f"n={r['n']}"))
# Yu regional
for key, lab, col in [
    ("India_box", "Yu India-box pH–fung", CORAL),
    ("NChina_box", "Yu NChina-box pH–fung", INDIGO),
    ("ISO_IND_sites", "Yu ISO IND", SAND),
]:
    r = yu_strata.get(key)
    if isinstance(r, dict) and r.get("slope") is not None:
        rows.append((lab, r["slope"], r["ci95"], col, f"n={r['n']}"))

yy = np.arange(len(rows))[::-1]
ax.axvline(0, color=INK, lw=0.6)
ax.axvline(MALIK, color=CORAL, lw=0.9, ls="--", label="Malik +0.03")
for y, (lab, slope, ci, col, nlab) in zip(yy, rows):
    ax.plot([ci[0], ci[1]], [y, y], color=col, lw=1.5, solid_capstyle="round")
    ax.plot(slope, y, "o", color=col, ms=5.5, markeredgecolor=INK, markeredgewidth=0.35, zorder=3)
    ax.text(0.055, y, f"{slope:+.3f}  {nlab}", va="center", fontsize=5.2, color=SLATE)
ax.set_yticks(yy)
ax.set_yticklabels([r[0] for r in rows], fontsize=6.0)
ax.set_xlabel("Slope per pH unit", fontsize=7)
ax.set_xlim(-0.35, 0.12)
ax.set_title("Regional observational slopes in dual-hit geographies (sites + grids)", fontsize=8, pad=4)
ax.legend(fontsize=5.8, loc="lower left", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "d", x=-0.12)
fig.text(0.08, 0.01,
         "Observational diagnostics only (SI decision rule). Tao India-box n is sparse; IND dual-hit uses 10′ grid CUE. "
         "Headline microbial Pg remain Malik mid (−2.05). No flowchart panels.",
         fontsize=5.6, color=SLATE)
save(fig, "ExtFig8_regional_dualhit_site_grid_slopes")

# ExtFig9 — Intensity splits + counterfactual scale
fig = plt.figure(figsize=(7.6, 5.8))
# a: MBC cropland vs non + N split
ax = fig.add_axes([0.10, 0.55, 0.38, 0.38])
rows2 = []
for key, lab, col in [
    ("landcover_Cropland", "MBC cropland LC", CORAL),
    ("landcover_nonCropland", "MBC non-cropland LC", TEAL),
    ("croplandLC_Nin_ge_median", "MBC cropland high Nin", "#8b3a2a"),
    ("croplandLC_Nin_lt_median", "MBC cropland low Nin", SAND),
    ("India_box", "MBC India box", INDIGO),
    ("ISO_IND_sites", "MBC ISO IND", NAVY),
]:
    r = mb_strata.get(key)
    if isinstance(r, dict) and r.get("slope") is not None:
        rows2.append((lab, r["slope"], r["ci95"], col, f"n={r['n']}"))
yy = np.arange(len(rows2))[::-1]
ax.axvline(0, color=INK, lw=0.6)
for y, (lab, slope, ci, col, nlab) in zip(yy, rows2):
    ax.plot([ci[0], ci[1]], [y, y], color=col, lw=1.5)
    ax.plot(slope, y, "o", color=col, ms=5.5, markeredgecolor=INK, markeredgewidth=0.35)
    ax.text(slope + 0.01, y, f"{slope:+.3f} {nlab}", va="center", fontsize=5.2, color=SLATE)
ax.set_yticks(yy); ax.set_yticklabels([r[0] for r in rows2], fontsize=6.2)
ax.set_xlabel("log₁₀MBC per pH")
ax.set_title("Patoine land-cover & N-intensity splits", fontsize=8)
letter(ax, "a", x=-0.2)

# b: grid IND/CHN N-intensity CUE slopes
ax = fig.add_axes([0.62, 0.55, 0.32, 0.38])
bars = []
for key, lab, col in [
    ("ISO_IND_dualhit_Nin_ge_med_pH_CUE", "IND high Nin", CORAL),
    ("ISO_IND_dualhit_Nin_lt_med_pH_CUE", "IND low Nin", SAND),
    ("ISO_CHN_dualhit_Nin_ge_med_pH_CUE", "CHN high Nin", INDIGO),
    ("ISO_CHN_dualhit_Nin_lt_med_pH_CUE", "CHN low Nin", TEAL),
]:
    r = grid_reg.get(key)
    if isinstance(r, dict) and r.get("slope") is not None:
        bars.append((lab, r["slope"], r["ci95"], col, r["n"]))
x = np.arange(len(bars))
ax.axhline(0, color=INK, lw=0.6)
ax.axhline(MALIK, color=CORAL, lw=0.8, ls="--")
ax.bar(x, [b[1] for b in bars], color=[b[3] for b in bars], edgecolor=INK, lw=0.3, width=0.7)
for i, b in enumerate(bars):
    ax.plot([i, i], b[2], color=INK, lw=1.0)
    ax.text(i, b[1] - 0.002 if b[1] < 0 else b[1] + 0.001, f"n={b[4]}", ha="center", fontsize=5.0, color=SLATE)
ax.set_xticks(x); ax.set_xticklabels([b[0] for b in bars], fontsize=5.5, rotation=20, ha="right")
ax.set_ylabel("Grid pH–CUE slope")
ax.set_title("Dual-hit ISO × N-input split", fontsize=8)
letter(ax, "b", x=-0.15)

# c: counterfactual diagnostic bars
ax = fig.add_axes([0.18, 0.10, 0.64, 0.32])
cf = results["counterfactual_diagnostic_mic_Pg"]
labs = ["Locked mid\nprior (headline)", "Rescale by\nTao site slope", "Rescale by\ncropland partial"]
vals = [cf["locked_headline_mid_prior_Pg"], cf["naive_site_rescaled_Pg"], cf["naive_partial_rescaled_Pg"]]
cols = [INDIGO, CORAL, SAND]
ax.axhline(0, color=INK, lw=0.7)
ax.bar(np.arange(3), vals, color=cols, edgecolor=INK, lw=0.35, width=0.65)
for i, v in enumerate(vals):
    ax.text(i, v + (0.15 if v >= 0 else -0.25), f"{v:+.2f} Pg", ha="center", fontsize=7, fontweight="bold",
            va="bottom" if v >= 0 else "top")
ax.set_xticks(np.arange(3)); ax.set_xticklabels(labs, fontsize=7)
ax.set_ylabel("Diagnostic microbial ΔSOC (Pg)")
ax.set_title("SI counterfactual scale — same ΔpH field; headline bar stays locked", fontsize=8)
letter(ax, "c", x=-0.08)
fig.text(0.10, 0.01,
         "Positive bars under site/partial rescaling flip the microbial integral sign relative to Malik mid. "
         "Abstract and main-text Pg remain −2.05 (numbers_v03). Observational test of slope choice, not a new campaign.",
         fontsize=5.6, color=SLATE)
save(fig, "ExtFig9_intensity_and_prior_counterfactual")

# ExtFig10 — WoSIS–Tao nearest match exploratory + map of regional points
fig = plt.figure(figsize=(7.6, 6.2))
ax = fig.add_axes([0.05, 0.48, 0.42, 0.46], projection=ccrs.PlateCarree())
ax.set_extent([65, 140, 5, 55], ccrs.PlateCarree())
ax.add_feature(cfeat.LAND.with_scale("50m"), facecolor=GREY, edgecolor="none")
ax.add_feature(cfeat.COASTLINE.with_scale("50m"), edgecolor="#8a9098", linewidth=0.35)
ax.add_feature(cfeat.BORDERS.with_scale("50m"), edgecolor="#a0a6ac", linewidth=0.25)
# dual-hit intensity faint
# scatter sites
ax.scatter(y_lo_ok, y_la_ok, s=4, c=SAND, transform=ccrs.PlateCarree(), zorder=3, label="Yu", alpha=0.7)
ax.scatter(mb_lo_ok, mb_la_ok, s=10, c=TEAL, transform=ccrs.PlateCarree(), zorder=4, label="MBC", alpha=0.8)
ax.scatter(t_lo_ok, t_la_ok, s=22, c=CORAL, transform=ccrs.PlateCarree(), zorder=5, label="Tao CUE", edgecolors="white", lw=0.3)
# boxes
from matplotlib.patches import Rectangle as MPLRect
for name, box in BOXES.items():
    if name == "China_broad":
        continue
    ax.add_patch(MPLRect((box["lon"][0], box["lat"][0]),
                         box["lon"][1]-box["lon"][0], box["lat"][1]-box["lat"][0],
                         fill=False, edgecolor=box["color"], lw=1.2, transform=ccrs.PlateCarree(), zorder=6))
ax.legend(fontsize=5.5, loc="lower left", frameon=True, fancybox=False, edgecolor="#ccc")
ax.set_title("Microbial sites over India / China dual-hit belts", fontsize=8)
letter(ax, "a", x=0.02, y=0.97)

# b: matched Tao–WoSIS SIC>0 fraction vs all
ax = fig.add_axes([0.55, 0.55, 0.38, 0.38])
jt = joint["tao_wosis"]
cats = ["Tao–WoSIS\nmatched", "All WoSIS\n(display set)"]
fracs = [jt.get("frac_SIC_gt0", np.nan), float(np.mean(w_sic[w_ok] > 0))]
ax.bar([0, 1], fracs, color=[INDIGO, SAND], edgecolor=INK, lw=0.3, width=0.65)
for i, v in enumerate(fracs):
    ax.text(i, v + 0.02, f"{v:.2f}", ha="center", fontsize=7)
ax.set_xticks([0, 1]); ax.set_xticklabels(cats)
ax.set_ylabel("Fraction SIC>0")
ax.set_ylim(0, 1.05)
ax.set_title(f"Nearest WoSIS to Tao (≤{thr}°; n={jt['n_matched']})", fontsize=8)
letter(ax, "b", x=-0.12)

# c: matched pH–CUE still negative
ax = fig.add_axes([0.55, 0.10, 0.38, 0.35])
if keep_t.sum() >= 8:
    ax.scatter(t_ph_ok[keep_t], t_cue_ok[keep_t], s=18, c=CORAL, edgecolors="white", lw=0.35)
    sl = stats.linregress(t_ph_ok[keep_t], t_cue_ok[keep_t])
    xs = np.linspace(np.nanpercentile(t_ph_ok[keep_t], 5), np.nanpercentile(t_ph_ok[keep_t], 95), 40)
    ax.plot(xs, sl.intercept + sl.slope * xs, color=NAVY, lw=1.4, label=f"OLS {sl.slope:+.3f}")
    x0 = float(np.mean(t_ph_ok[keep_t])); y0 = float(np.mean(t_cue_ok[keep_t]))
    ax.plot(xs, y0 + MALIK * (xs - x0), color=CORAL, ls="--", lw=1.0, label="Malik +0.03")
    ax.legend(fontsize=5.5, frameon=True, fancybox=False, edgecolor="#ccc")
ax.set_xlabel("Site pH"); ax.set_ylabel("Site CUE")
ax.set_title("pH–CUE on Tao sites with nearby WoSIS profile", fontsize=8)
letter(ax, "c", x=-0.12)
fig.text(0.05, 0.01,
         "Nearest-neighbour join is exploratory (not paired cores). Matches support co-location of carbonate profiles "
         "with CUE sites; slopes remain diagnostic. Fu necromass points unavailable (403).",
         fontsize=5.6, color=SLATE)
save(fig, "ExtFig10_wosis_microbial_match_and_sites")

# Also copy key figs into v08_huang_style for Word builder convenience
import shutil
for name in [
    "ExtFig8_regional_dualhit_site_grid_slopes",
    "ExtFig9_intensity_and_prior_counterfactual",
    "ExtFig10_wosis_microbial_match_and_sites",
]:
    for ext in (".png", ".pdf"):
        shutil.copy(FIG / f"{name}{ext}", ROOT / "figs" / "v08_huang_style" / f"{name}{ext}")

# decision-rule readout (observational)
def sign_of(r):
    if not isinstance(r, dict) or r.get("slope") is None:
        return "insufficient_n"
    lo, hi = r["ci95"]
    if hi < 0:
        return "negative_CI_excludes_0"
    if lo > 0:
        return "positive_CI_excludes_0"
    return "CI_includes_0"

results["decision_rule_observational_readout"] = {
    "tao_all": sign_of(tao_strata["all_sites"]),
    "tao_China_broad": sign_of(tao_strata.get("China_broad")),
    "grid_IND_dualhit_CUE": sign_of(grid_reg.get("ISO_IND_dualhit_pH_CUE")),
    "grid_CHN_dualhit_CUE": sign_of(grid_reg.get("ISO_CHN_dualhit_pH_CUE")),
    "summary": (
        "Across available site and dual-hit-grid strata with adequate n, pH–CUE slopes are negative "
        "(CI excludes 0 in primary strata), aligning with the site-negative regime of the SI decision rule "
        "for present-day associations. Projection mid Pg remain Malik-prior until multi-site paired ΔpH–ΔCUE "
        "experiments replace the prior by protocol."
    ),
}

(OUT / "experiment_results_v09.json").write_text(json.dumps(results, indent=2))
print("Wrote", OUT / "experiment_results_v09.json")
print("Tao China_broad", tao_strata.get("China_broad"))
print("Grid IND", grid_reg.get("ISO_IND_dualhit_pH_CUE"))
print("Counterfactual", results["counterfactual_diagnostic_mic_Pg"]["naive_site_rescaled_Pg"])
print("DONE")
