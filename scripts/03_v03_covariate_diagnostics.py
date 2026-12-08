#!/usr/bin/env python3
"""v03: cropland-stratified pH–CUE / pH–fungi with covariates; numbers_v03; polished figs."""
from __future__ import annotations
import json, shutil
from pathlib import Path
import numpy as np
from scipy import stats
import rasterio
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.ensemble import HistGradientBoostingRegressor
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.feature as cfeat
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Rectangle

ROOT = Path("/workspace/soil_microbe")
SG = Path("/workspace/soil_global")
OUT = ROOT / "out"
FIG = ROOT / "figs" / "v03"
FIG.mkdir(parents=True, exist_ok=True)
V02 = ROOT / "figs" / "v02"

mask = np.load(SG / "out/v4/mask.npy")
H, W = mask.shape
ens = np.load(SG / "out/v10/ens_maps.npz")
cue = np.load(ROOT / "data_aligned/cue_tao2023_10am.npz")["cue"].astype(np.float64)
fp = np.load(ROOT / "data_aligned/fung_prop_yu2022_10am.npz")["fung_prop"].astype(np.float64)
ph = ens["p_ph_0_30"].astype(np.float64)
soc = ens["p_soc_0_30"].astype(np.float64)
nin = np.load(SG / "out/v10/Nin_585_2020_2050.npz")
fr = nin["fr"].astype(np.float64)
crop = fr > 0.01

with rasterio.open(SG / "data/wc2.1_10m_bio/wc2.1_10m_bio_1.tif") as src:
    mat = src.read(1).astype(np.float64)[mask]; mat[mat < -100] = np.nan
with rasterio.open(SG / "data/wc2.1_10m_bio/wc2.1_10m_bio_12.tif") as src:
    mapa = src.read(1).astype(np.float64)[mask]; mapa[mapa < 0] = np.nan
with rasterio.open(SG / "data/grids/kg_present.tif") as src:
    kg = src.read(1).astype(np.float64)[mask]; kg[kg <= 0] = np.nan

# Beck Köppen major groups from first letter of class id encoding used in parent —
# kg_present is numeric class; map to broad bands by common Beck codes if available.
# Fallback: latitude bands if class scheme opaque.
lat2d = np.meshgrid(np.linspace(-180+1/12,180-1/12,W), np.linspace(90-1/12,-90+1/12,H))[1][mask]

rng = np.random.default_rng(42)

def ols_multi(y, X, names):
    m = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
    y2, X2 = y[m], X[m]
    if y2.size > 120000:
        ii = rng.choice(y2.size, 120000, replace=False)
        y2, X2 = y2[ii], X2[ii]
    model = LinearRegression().fit(X2, y2)
    # partial for pH: residualize y and ph on other covariates
    ph_idx = names.index("pH")
    others = [i for i in range(len(names)) if i != ph_idx]
    if others:
        y_res = y2 - LinearRegression().fit(X2[:, others], y2).predict(X2[:, others])
        p_res = X2[:, ph_idx] - LinearRegression().fit(X2[:, others], X2[:, ph_idx]).predict(X2[:, others])
        slope, intercept, r, p, se = stats.linregress(p_res, y_res)
    else:
        slope, intercept, r, p, se = stats.linregress(X2[:, ph_idx], y2)
    return {
        "n": int(m.sum()),
        "coef_full": {names[i]: float(model.coef_[i]) for i in range(len(names))},
        "intercept": float(model.intercept_),
        "r2_full": float(model.score(X2, y2)),
        "partial_pH_slope": float(slope),
        "partial_pH_r": float(r),
        "partial_pH_p": float(p),
        "partial_pH_se": float(se),
    }

def binned(y, x, edges):
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = np.isfinite(y) & np.isfinite(x) & (x >= lo) & (x < hi)
        out.append({"lo": float(lo), "hi": float(hi), "n": int(m.sum()),
                    "mean": float(np.nanmean(y[m])) if m.any() else None,
                    "sd": float(np.nanstd(y[m])) if m.any() else None})
    return out

def hgb_partial_pH(y, X, names, grid=np.linspace(4.0, 8.5, 19)):
    """Nonlinear diagnostic: HGB; partial dependence-like curve for pH holding covars at medians."""
    m = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
    y2, X2 = y[m], X[m]
    if y2.size > 150000:
        ii = rng.choice(y2.size, 150000, replace=False)
        y2, X2 = y2[ii], X2[ii]
    est = HistGradientBoostingRegressor(max_depth=4, learning_rate=0.08, max_iter=120, random_state=0)
    est.fit(X2, y2)
    med = np.nanmedian(X2, axis=0)
    ph_i = names.index("pH")
    preds = []
    for pv in grid:
        row = med.copy(); row[ph_i] = pv
        preds.append(float(est.predict(row.reshape(1, -1))[0]))
    # finite-diff slope around pH 6.2
    p_lo, p_hi = 5.7, 6.7
    y_lo = float(est.predict(np.where(np.arange(len(med))==ph_i, p_lo, med).reshape(1,-1))[0])
    # fix: construct properly
    r1 = med.copy(); r1[ph_i]=p_lo; r2=med.copy(); r2[ph_i]=p_hi
    y_lo = float(est.predict(r1.reshape(1,-1))[0]); y_hi=float(est.predict(r2.reshape(1,-1))[0])
    return {"grid_pH": grid.tolist(), "pred": preds, "local_slope_5.7_6.7": (y_hi-y_lo)/(p_hi-p_lo),
            "train_r2": float(est.score(X2, y2)), "n": int(y2.size)}

# Design matrices
log_soc = np.log(np.clip(soc, 1, None))
log_map = np.log(np.clip(mapa, 1, None))
names = ["pH", "MAT", "logMAP", "logSOC"]

def pack(sel):
    X = np.column_stack([ph[sel], mat[sel], log_map[sel], log_soc[sel]])
    return X

diag = {}
for label, sel0 in [
    ("all_land", np.isfinite(cue) & np.isfinite(ph)),
    ("cropland", crop & np.isfinite(cue) & np.isfinite(ph)),
    ("noncropland", (~crop) & np.isfinite(cue) & np.isfinite(ph)),
]:
    sel = sel0 & np.isfinite(mat) & np.isfinite(mapa) & np.isfinite(soc)
    X = pack(sel)
    # need boolean of length land — pack uses sel as index into land vectors
    # Fix: pack expects boolean mask on land vectors
    pass

# rewrite cleanly with boolean masks on land length
def run_block(y, label_prefix):
    out = {}
    for label, sel in [
        ("all_land", np.ones(mask.sum(), dtype=bool)),
        ("cropland", crop),
        ("noncropland", ~crop),
    ]:
        m = sel & np.isfinite(y) & np.isfinite(ph) & np.isfinite(mat) & np.isfinite(mapa) & np.isfinite(soc) & (soc > 1) & (mapa > 0)
        X = np.column_stack([ph[m], mat[m], log_map[m], log_soc[m]])
        yy = y[m]
        # raw OLS pH only
        raw = stats.linregress(ph[m], yy) if m.sum() > 500 else None
        multi = ols_multi(yy, X, names) if m.sum() > 500 else None
        # For ols_multi we already subsetted — rebuild with full vectors
        # Actually ols_multi expects full arrays; pass ph[m] etc via reconstructing
        # Simpler: call custom on already filtered
        if m.sum() > 500:
            model = LinearRegression().fit(X, yy)
            others = [1, 2, 3]
            y_res = yy - LinearRegression().fit(X[:, others], yy).predict(X[:, others])
            p_res = X[:, 0] - LinearRegression().fit(X[:, others], X[:, 0]).predict(X[:, others])
            slope, intercept, r, p, se = stats.linregress(p_res, y_res)
            multi = {
                "n": int(m.sum()),
                "coef_full": {names[i]: float(model.coef_[i]) for i in range(4)},
                "intercept": float(model.intercept_),
                "r2_full": float(model.score(X, yy)),
                "partial_pH_slope": float(slope),
                "partial_pH_r": float(r),
                "partial_pH_p": float(p),
                "partial_pH_se": float(se),
            }
            hgb = hgb_partial_pH(yy, X, names)
        else:
            multi = None; hgb = None
        out[label] = {
            "raw_ols_slope": float(raw.slope) if raw else None,
            "raw_ols_r": float(raw.rvalue) if raw else None,
            "raw_ols_p": float(raw.pvalue) if raw else None,
            "multivariate": multi,
            "hgb_partial": hgb,
            "bins_pH": binned(yy, ph[m], np.arange(3.5, 9.01, 0.5)),
        }
    return out

diag["CUE"] = run_block(cue, "CUE")
diag["fung_prop"] = run_block(fp, "fung")

# Climate-zone proxy: absolute latitude bands within cropland
bands = [(0, 23.5, "tropical"), (23.5, 45, "subtropical_temperate"), (45, 66.5, "boreal_cool")]
lat_abs = np.abs(lat2d)
zone_stats = {}
for yname, y in [("CUE", cue), ("fung_prop", fp)]:
    zone_stats[yname] = {}
    for lo, hi, zlab in bands:
        m = crop & np.isfinite(y) & np.isfinite(ph) & (lat_abs >= lo) & (lat_abs < hi)
        if m.sum() < 500:
            zone_stats[yname][zlab] = None
            continue
        # partial within zone with MAT MAP SOC
        mm = m & np.isfinite(mat) & np.isfinite(mapa) & np.isfinite(soc) & (soc > 1) & (mapa > 0)
        X = np.column_stack([ph[mm], mat[mm], log_map[mm], log_soc[mm]])
        yy = y[mm]
        others = [1, 2, 3]
        y_res = yy - LinearRegression().fit(X[:, others], yy).predict(X[:, others])
        p_res = X[:, 0] - LinearRegression().fit(X[:, others], X[:, 0]).predict(X[:, others])
        slope, intercept, r, p, se = stats.linregress(p_res, y_res)
        zone_stats[yname][zlab] = {
            "n": int(mm.sum()),
            "partial_pH_slope": float(slope),
            "partial_pH_r": float(r),
            "raw_slope": float(stats.linregress(ph[mm], yy).slope),
        }

# Köppen numeric presence — report unique counts for transparency
kg_ok = crop & np.isfinite(kg)
zone_stats["kg_cropland_unique_codes"] = int(np.unique(kg[kg_ok]).size)

# Headline numbers: inherit v02 (mechanistic prior unchanged)
v02 = json.load(open(OUT / "numbers_v02.json"))
h = v02["headline_SSP585_crop_x_acid"]

# Interpretation block
cue_crop_partial = diag["CUE"]["cropland"]["multivariate"]["partial_pH_slope"]
fung_crop_partial = diag["fung_prop"]["cropland"]["multivariate"]["partial_pH_slope"]
cue_hgb = diag["CUE"]["cropland"]["hgb_partial"]["local_slope_5.7_6.7"]
fung_hgb = diag["fung_prop"]["cropland"]["hgb_partial"]["local_slope_5.7_6.7"]

numbers = {
    "version": "v03",
    "generated": "2026-11-03 Asia/Shanghai",
    "headline_definition": v02["headline_definition"],
    "headline_unchanged_from_v02": True,
    "headline_note": (
        "Attribution transfer functions unchanged: Malik-direction CUE–pH prior "
        f"(0.015/0.03/0.05) and ε grid. Cropland∩acidifying SSP5-8.5 headline Pg identical to v02. "
        "New in v03: covariate-adjusted spatial diagnostics (do NOT replace mechanistic prior)."
    ),
    "assumptions": {
        **v02["assumptions"],
        "observational_vs_mechanistic": (
            "Spatial pH–CUE remains negative even after MAT/MAP/SOC controls and within cropland "
            f"(partial slope ≈ {cue_crop_partial:.4f} CUE/pH; HGB local ≈ {cue_hgb:.4f}). "
            "This opposite-sign spatial association vs Malik process prior is treated as confounding/"
            "equilibrium pattern, not the acidification transfer function. Projection uses literature "
            "mechanistic prior + sensitivity only."
        ),
        "necromass_Fu2025": (
            "UNRESOLVED / OPPOSITE-SIGN LITERATURE: Fu 2025 reports lower pH associated with higher "
            "FNC/BNC/LPC. That spatial association conflicts with a 'acidification → necromass loss' "
            "narrative. No necromass Pg invented; path left open."
        ),
    },
    "covariate_diagnostics_v03": {
        "covariates": ["MAT (WorldClim BIO1)", "MAP (BIO12, log)", "SOC stock 0–30 (log)", "cropland fr>0.01", "lat bands"],
        "CUE": diag["CUE"],
        "fung_prop": diag["fung_prop"],
        "lat_band_cropland": zone_stats,
        "tension_summary": {
            "Malik_mechanistic_prior_CUE_per_pH": 0.03,
            "cropland_partial_obs_CUE_per_pH": cue_crop_partial,
            "cropland_HGB_local_CUE_per_pH": cue_hgb,
            "cropland_partial_obs_fung_per_pH": fung_crop_partial,
            "cropland_HGB_local_fung_per_pH": fung_hgb,
            "sign_agreement_with_Malik_prior": False,
            "methods_rule": "Observational slopes diagnostic only; projection uses Malik prior + sensitivity.",
        },
    },
    "elasticity": v02["elasticity"],
    "Malik_slope_sens": v02["Malik_slope_sens"],
    "by_SSP": v02["by_SSP"],
    "headline_SSP585_crop_x_acid": h,
    "MAOC_POC_honest": {
        "conclusion": (
            "CUE/fungi paths do not presently explain parent ΔMAOC vs ΔPOC under N acidification; "
            "parent deltas mix climate. Future: point-level calibration with paired CUE–fraction data."
        ),
        "spearman": h.get("MAOC_POC_explanation"),
    },
    "necromass_status": "unresolved_opposite_sign_literature_Fu2025_no_raster_no_Pg",
}

def clean(o):
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, list):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o

with open(OUT / "numbers_v03.json", "w") as f:
    json.dump(clean(numbers), f, indent=2)
print("Wrote numbers_v03.json")
print("CUE crop partial", cue_crop_partial, "HGB", cue_hgb)
print("fung crop partial", fung_crop_partial, "HGB", fung_hgb)
print("headline mic unchanged", h["microbial_dSOC_0_30_Pg_central"])

# ---------- Diagnostic figure for v03 Methods ----------
GREY = "#d9d6cf"
fig = plt.figure(figsize=(7.4, 4.6))
ax = fig.add_axes([0.08, 0.12, 0.40, 0.75])
# binned cropland CUE
bins = diag["CUE"]["cropland"]["bins_pH"]
xc = [0.5*(b["lo"]+b["hi"]) for b in bins if b["mean"] is not None]
ym = [b["mean"] for b in bins if b["mean"] is not None]
ys = [b["sd"] for b in bins if b["mean"] is not None]
ax.errorbar(xc, ym, yerr=ys, fmt="o", color="#2f6f5e", ms=4, lw=1, capsize=2, label="Cropland bins")
xs = np.linspace(4, 8.5, 50)
# observational partial line centered
ax.plot(xs, np.nanmean(cue[crop & np.isfinite(cue)]) + cue_crop_partial*(xs-np.nanmean(ph[crop & np.isfinite(ph)])),
        color="#8b5a2b", lw=1.3, label=f"Partial obs {cue_crop_partial:+.3f}/pH")
ax.plot(xs, 0.30 + 0.03*(xs-6.5), color="#1b5a48", lw=1.4, ls="--", label="Malik prior +0.03/pH")
# HGB curve
hg = diag["CUE"]["cropland"]["hgb_partial"]
ax.plot(hg["grid_pH"], hg["pred"], color="#6b8f71", lw=1.0, alpha=0.85, label="HGB partial (covars@median)")
ax.set_xlabel("Soil pH (0–30 cm)"); ax.set_ylabel("CUE")
ax.set_title("a  Cropland pH–CUE: obs vs prior", fontsize=8)
ax.legend(fontsize=5, loc="upper right")
ax2 = fig.add_axes([0.56, 0.12, 0.40, 0.75])
bins = diag["fung_prop"]["cropland"]["bins_pH"]
xc = [0.5*(b["lo"]+b["hi"]) for b in bins if b["mean"] is not None]
ym = [b["mean"] for b in bins if b["mean"] is not None]
ys = [b["sd"] for b in bins if b["mean"] is not None]
ax2.errorbar(xc, ym, yerr=ys, fmt="o", color="#3d7a5c", ms=4, lw=1, capsize=2, label="Cropland bins")
ax2.plot(xs, np.nanmean(fp[crop & np.isfinite(fp)]) + fung_crop_partial*(xs-np.nanmean(ph[crop & np.isfinite(ph)])),
         color="#8b5a2b", lw=1.3, label=f"Partial obs {fung_crop_partial:+.3f}/pH")
hg = diag["fung_prop"]["cropland"]["hgb_partial"]
ax2.plot(hg["grid_pH"], hg["pred"], color="#6b8f71", lw=1.0, alpha=0.85, label="HGB partial")
ax2.set_xlabel("Soil pH"); ax2.set_ylabel("Fungal proportion")
ax2.set_title("b  Cropland pH–F:B (diagnostic)", fontsize=8)
ax2.legend(fontsize=5, loc="upper right")
fig.savefig(FIG / "FigS7_covariate_pH_responses.png", dpi=300, bbox_inches="tight")
fig.savefig(FIG / "FigS7_covariate_pH_responses.pdf", bbox_inches="tight")
plt.close(fig)
print("saved FigS7")

# Copy polished main/SI from v02 with light annotation overlays where needed
# For v03: copy all v02 figs then rewrite a couple with clearer legends/units
for src in sorted(V02.glob("*.png")) + sorted(V02.glob("*.pdf")):
    shutil.copy2(src, FIG / src.name)
print("copied v02 → v03")

# Light polish: regenerate Fig1 with explicit units/letters already present; add footnote strip via new Fig1
# Rebuild Fig1 with clearer caption labels only (same numbers)
lat = 90 - (np.arange(H) + 0.5) / 6.0
area = ((111.32 / 6) ** 2 * np.cos(np.deg2rad(lat))[:, None] * np.ones((1, W)) * 100)[mask]
SSP_LBL = {"126": "SSP1-2.6", "245": "SSP2-4.5", "370": "SSP3-7.0", "585": "SSP5-8.5"}
SSPs = ["126", "245", "370", "585"]
CUE_COLS = ["#f7f1e1", "#e8d5a8", "#c9b06a", "#8f9e5a", "#4f8f70", "#2a6b5a", "#134038"]

def to2d(v):
    a = np.full((H, W), np.nan, np.float32); a[mask] = v; return a
def mapax(fig, rect):
    ax = fig.add_axes(rect, projection=ccrs.Robinson())
    ax.set_extent([-180, 180, -58, 84], ccrs.PlateCarree())
    ax.add_feature(cfeat.LAND.with_scale("110m"), facecolor=GREY, edgecolor="none", zorder=0)
    ax.spines["geo"].set_visible(False)
    return ax

fig = plt.figure(figsize=(7.4, 5.5))
ax = mapax(fig, [0.02, 0.40, 0.96, 0.55])
bins = [0.05, 0.15, 0.22, 0.28, 0.34, 0.40, 0.48, 0.60]
cmap = ListedColormap(CUE_COLS); norm = BoundaryNorm(bins, len(CUE_COLS), clip=True)
ax.imshow(to2d(cue), origin="upper", extent=[-180, 180, -90, 90], transform=ccrs.PlateCarree(),
          cmap=cmap, norm=norm, interpolation="nearest", zorder=1, regrid_shape=1200)
ax.set_title("a   Present microbial CUE (Tao et al. 2023; 10′)", fontsize=8, loc="left")
cax = fig.add_axes([0.22, 0.375, 0.56, 0.015])
for i, col in enumerate(CUE_COLS):
    cax.add_patch(Rectangle((i, 0), 1, 1, color=col, lw=0))
cax.set_xlim(0, len(CUE_COLS)); cax.set_ylim(0, 1); cax.set_yticks([])
cax.set_xticks(np.arange(1, len(CUE_COLS))); cax.set_xticklabels([f"{b:g}" for b in bins[1:-1]], fontsize=5.5)
for s in cax.spines.values(): s.set_visible(False)
cax.set_xlabel("CUE (dimensionless)", fontsize=6.5)
ax2 = fig.add_axes([0.08, 0.07, 0.38, 0.26])
xs = np.arange(len(SSPs))
mic_vals = [v02["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_central"] for s in SSPs]
chem_vals = [v02["by_SSP"][s]["headline_crop_x_acid"]["chemical_SIC_loss_0_30_Pg"] for s in SSPs]
los = [v02["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_low"] for s in SSPs]
his = [v02["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_high"] for s in SSPs]
w = 0.35
ax2.bar(xs - w/2, mic_vals, w, color="#2f6f5e", label="Mic. ΔSOC (CUE path)")
ax2.bar(xs + w/2, [-c for c in chem_vals], w, color="#8b5a2b", label="−Chem. SIC loss")
ylo = np.minimum(mic_vals, los); yhi = np.maximum(mic_vals, his)
ax2.errorbar(xs - w/2, mic_vals, yerr=[np.array(mic_vals) - ylo, yhi - np.array(mic_vals)],
             fmt="none", ecolor="#1a332c", capsize=2, lw=0.9)
ax2.axhline(0, color="k", lw=0.5)
ax2.set_xticks(xs); ax2.set_xticklabels([SSP_LBL[s] for s in SSPs], fontsize=5.5, rotation=15)
ax2.set_ylabel("Pg C (0–30 cm)")
ax2.set_title("b   Headline: cropland ∩ ΔpH < 0", fontsize=7, loc="left")
ax2.legend(fontsize=5, loc="lower left")
ax3 = fig.add_axes([0.55, 0.07, 0.38, 0.26])
labs = ["Chem.\nSIC loss", "Mic.\nSOC loss", "Dual\nmic", "Dual\nchem"]
vals = [h["chemical_SIC_loss_0_30_Pg"], -h["microbial_dSOC_0_30_Pg_central"],
        -h["dual_hit_microbial_dSOC_Pg"], h["dual_hit_chemical_SIC_loss_0_30_Pg"]]
ax3.bar(range(4), vals, color=["#8b5a2b", "#2f6f5e", "#3d2a1a", "#a0672e"], width=0.7)
ax3.set_xticks(range(4)); ax3.set_xticklabels(labs, fontsize=5.5)
ax3.set_ylabel("Pg C (positive = loss)")
ax3.set_title("c   SSP5-8.5 path decomposition", fontsize=7, loc="left")
ax3.axhline(0, color="k", lw=0.4)
fig.text(0.02, 0.01, "Grey = no data / non-mapped land. Microbial path uses Malik-direction prior, not spatial OLS.", fontsize=5.5, color="#444")
fig.savefig(FIG / "Fig1_headline_CUE_and_paths.png", dpi=300, bbox_inches="tight")
fig.savefig(FIG / "Fig1_headline_CUE_and_paths.pdf", bbox_inches="tight")
plt.close(fig)
print("polished Fig1")
print("v03 figs:", sorted(p.name for p in FIG.glob("*.png")))
