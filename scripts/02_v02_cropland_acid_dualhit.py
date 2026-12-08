#!/usr/bin/env python3
"""v02: Headline = cropland (fr>0.01) ∩ acidifying (ΔpH<0).
Figures ≥5 main + ≥5 SI; numbers_v02.json; English draft support.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
from scipy import stats
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.feature as cfeat
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Rectangle, FancyBboxPatch

ROOT = Path("/workspace/soil_microbe")
SG = Path("/workspace/soil_global")
OUT = ROOT / "out"
FIG = ROOT / "figs" / "v02"
OUT.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)

mpl.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 7, "axes.linewidth": 0.5,
    "pdf.fonttype": 42, "savefig.dpi": 300, "legend.frameon": False,
})
GREY = "#d9d6cf"
TEAL = ["#f0f7f4", "#cce8dc", "#9ecfb8", "#6bb392", "#3d8a6a", "#1f5c45", "#0d3326"]
CUE_COLS = ["#f7f1e1", "#e8d5a8", "#c9b06a", "#8f9e5a", "#4f8f70", "#2a6b5a", "#134038"]
DPH_COLS = ["#3d1f0a", "#8a4b1f", "#c9843c", "#e8d7b8", "#9dcbbc", "#3f8f78", "#145244"]
BROWN_TEAL = ["#5c3a1e", "#a0672e", "#d4a76a", "#f0e6d2", "#a8d5c4", "#4f9e86", "#1b5a48"]
FUNG_COLS = ["#f7f1e1", "#e6d3a8", "#c4b06a", "#7f9a5a", "#3d7a5c", "#1f5244", "#0d2e28"]
LOSS_COLS = ["#f5efe4", "#e0c49a", "#b06a38", "#6b3a22", "#2c1810"]
MICLOSS_COLS = ["#dcefe6", "#8fbfa0", "#3d8a6a", "#1f5a48", "#0f2f28"]

mask = np.load(SG / "out/v4/mask.npy")
H, W = mask.shape
lat = 90 - (np.arange(H) + 0.5) / 6.0
area = ((111.32 / 6) ** 2 * np.cos(np.deg2rad(lat))[:, None] * np.ones((1, W)) * 100)[mask]
ens = np.load(SG / "out/v10/ens_maps.npz")
cue = np.load(ROOT / "data_aligned/cue_tao2023_10am.npz")["cue"].astype(np.float64)
fp = np.load(ROOT / "data_aligned/fung_prop_yu2022_10am.npz")["fung_prop"].astype(np.float64)
ph = ens["p_ph_0_30"].astype(np.float64)
soc = ens["p_soc_0_30"].astype(np.float64)
p_MA = ens["p_MA"].astype(np.float64)
p_PO = ens["p_PO"].astype(np.float64)

SSPs = ["126", "245", "370", "585"]
SSP_LBL = {"126": "SSP1-2.6", "245": "SSP2-4.5", "370": "SSP3-7.0", "585": "SSP5-8.5"}
rng = np.random.default_rng(42)

# Mechanistic priors / elasticity (same philosophy as v01, documented)
MECH_SLOPE = {"low": 0.015, "mid": 0.03, "high": 0.05}  # CUE per pH (Malik direction)
# Fungal proportion spatial OLS (from v01): negative — acidification raises fungal share
# Process note: higher F:B often linked to slower turnover / more fungal necromass pathways,
# but dual-hit headline remains CUE-mediated SOC loss; fungi used for co-variation / MAOC link.
FUNG_SPATIAL_SLOPE = -0.024  # per pH from Yu aligned (will recompute below)

lon2d, lat2d = np.meshgrid(
    np.linspace(-180 + 1/12, 180 - 1/12, W),
    np.linspace(90 - 1/12, -90 + 1/12, H),
)
lon_v, lat_v = lon2d[mask], lat2d[mask]


def to2d(v):
    a = np.full((H, W), np.nan, np.float32)
    a[mask] = v
    return a


def pg(v, sel=None):
    if sel is None:
        return float(np.nansum(np.nan_to_num(v) * area) * 1e-9)
    w = np.zeros_like(area)
    w[sel] = area[sel]
    return float(np.nansum(np.nan_to_num(v) * w) * 1e-9)


def area_Mkm2(sel):
    return float(area[sel].sum() / 1e8)


def ols(x, y, nmax=100000):
    m = np.isfinite(x) & np.isfinite(y)
    x, y = x[m], y[m]
    if x.size < 500:
        return None
    if x.size > nmax:
        ii = rng.choice(x.size, nmax, replace=False)
        x, y = x[ii], y[ii]
    s, i, r, p, se = stats.linregress(x, y)
    return dict(slope=float(s), intercept=float(i), r=float(r), p=float(p), se=float(se), n=int(m.sum()))


def mapax(fig, rect):
    ax = fig.add_axes(rect, projection=ccrs.Robinson())
    ax.set_extent([-180, 180, -58, 84], ccrs.PlateCarree())
    ax.add_feature(cfeat.LAND.with_scale("110m"), facecolor=GREY, edgecolor="none", zorder=0)
    ax.spines["geo"].set_visible(False)
    return ax


def classed(ax, v, bins, cols, title=""):
    cmap = ListedColormap(cols)
    norm = BoundaryNorm(bins, len(cols), clip=True)
    ax.imshow(to2d(v), origin="upper", extent=[-180, 180, -90, 90],
              transform=ccrs.PlateCarree(), cmap=cmap, norm=norm,
              interpolation="nearest", zorder=1, regrid_shape=1200)
    if title:
        ax.set_title(title, fontsize=8, pad=2)


def cbar(fig, rect, cols, bins, label):
    cax = fig.add_axes(rect)
    for i, col in enumerate(cols):
        cax.add_patch(Rectangle((i, 0), 1, 1, color=col, lw=0))
    cax.set_xlim(0, len(cols)); cax.set_ylim(0, 1); cax.set_yticks([])
    cax.set_xticks(np.arange(1, len(cols)))
    cax.set_xticklabels([f"{b:g}" for b in bins[1:-1]], fontsize=5.5)
    for s in cax.spines.values():
        s.set_visible(False)
    cax.text(-0.35, 0.5, label, ha="right", va="center", fontsize=6.5)


def save(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)
    print("saved", name)


def hotspot(sel, dsoc, nloss):
    return {
        "area_Mkm2": area_Mkm2(sel),
        "microbial_dSOC_Pg": pg(dsoc, sel),
        "chemical_SIC_loss_0_30_Pg": -pg(nloss, sel),
    }


# --- Observational fits ---
ok_cf = np.isfinite(cue) & np.isfinite(fp) & np.isfinite(ph)
fung_fit = ols(ph[ok_cf], fp[ok_cf])
FUNG_SPATIAL_SLOPE = fung_fit["slope"]
cue_fung = ols(fp[ok_cf], cue[ok_cf])

# MAT-partial elasticity
import rasterio
with rasterio.open(SG / "data/wc2.1_10m_bio/wc2.1_10m_bio_1.tif") as src:
    mat = src.read(1).astype(np.float64)[mask]
    mat[mat < -100] = np.nan

ok_el = np.isfinite(cue) & np.isfinite(soc) & np.isfinite(mat) & (soc > 1) & (cue > 0.05)
# residualize
def partial_slope(y, x, z):
    m = np.isfinite(y) & np.isfinite(x) & np.isfinite(z)
    y, x, z = y[m], x[m], z[m]
    if y.size > 100000:
        ii = rng.choice(y.size, 100000, replace=False)
        y, x, z = y[ii], x[ii], z[ii]
    bz = ols(z, y); bx = ols(z, x)
    yr = y - (bz["intercept"] + bz["slope"] * z)
    xr = x - (bx["intercept"] + bx["slope"] * z)
    return ols(xr, yr)

el_part = partial_slope(np.log(soc[ok_el]), np.log(cue[ok_el]), mat[ok_el])
EPS = {"low": 0.5, "mid": float(np.clip(el_part["slope"], 0.2, 3.0)), "high": 1.5}
# also keep emp mid from partial as primary mid; low/high are fixed 0.5/1.5 for clarity in sens
EPS_MID = EPS["mid"]

# MAOC/POC vs CUE/fungi observational
ok_m = np.isfinite(cue) & np.isfinite(p_MA) & np.isfinite(p_PO) & (p_MA > 0) & (p_PO > 0)
ma_cue = ols(cue[ok_m], np.log(p_MA[ok_m]))
po_cue = ols(cue[ok_m], np.log(p_PO[ok_m]))
ok_f = np.isfinite(fp) & np.isfinite(p_MA) & np.isfinite(p_PO) & (p_MA > 0) & (p_PO > 0)
ma_fp = ols(fp[ok_f], np.log(p_MA[ok_f]))
po_fp = ols(fp[ok_f], np.log(p_PO[ok_f]))
# ratio MA/(MA+PO)
frac_ma = p_MA / (p_MA + p_PO)
ok_r = np.isfinite(frac_ma) & np.isfinite(cue) & np.isfinite(fp)
frac_cue = ols(cue[ok_r], frac_ma[ok_r])
frac_fp = ols(fp[ok_r], frac_ma[ok_r])

# ΔMA/ΔPO vs ΔCUE (SSP585) for explanation
# Will compute after pathway

results = {}
maps = {}

for s in SSPs:
    nin = np.load(SG / f"out/v10/Nin_{s}_2020_2050.npz")
    fr = nin["fr"].astype(np.float64)
    dph = ens[f"dph_{s}"].astype(np.float64)
    nloss030 = ens[f"N_loss_0_30_{s}"].astype(np.float64)
    nloss200 = ens[f"N_loss_0_200_{s}"].astype(np.float64)
    dMA = ens[f"dMA_{s}"].astype(np.float64)
    dPO = ens[f"dPO_{s}"].astype(np.float64)

    crop = fr > 0.01
    acid = dph < 0
    headline = crop & acid  # FORCE headline mask
    land = np.ones(mask.sum(), dtype=bool)

    sens = {}
    for sk, slope in MECH_SLOPE.items():
        for ek, eps in [("eps_low", 0.5), ("eps_mid", EPS_MID), ("eps_high", 1.5)]:
            dcue = slope * dph
            rel = dcue / np.clip(cue, 0.05, None)
            valid = np.isfinite(cue) & np.isfinite(dph) & np.isfinite(soc)
            dsoc = np.where(valid, soc * eps * rel, np.nan)
            key = f"{sk}_{ek}"
            sens[key] = {
                "slope": slope, "eps": eps,
                "headline_microbial_dSOC_Pg": pg(dsoc, headline & valid),
                "headline_area_Mkm2": area_Mkm2(headline & valid),
                "all_land_microbial_dSOC_Pg": pg(dsoc, valid),
                "crop_only_microbial_dSOC_Pg": pg(dsoc, crop & valid),
                "acid_only_microbial_dSOC_Pg": pg(dsoc, acid & valid),
            }

    # Central path
    slope_c, eps_c = MECH_SLOPE["mid"], EPS_MID
    dcue = slope_c * dph
    rel = dcue / np.clip(cue, 0.05, None)
    valid = np.isfinite(cue) & np.isfinite(dph) & np.isfinite(soc)
    dsoc = np.where(valid, soc * eps_c * rel, np.nan)
    # fungi change (spatial)
    dfung = FUNG_SPATIAL_SLOPE * dph
    dfung = np.where(np.isfinite(fp) & np.isfinite(dph), dfung, np.nan)

    chem_loss = np.where(np.isfinite(nloss030), -nloss030, np.nan)
    mic_loss = np.where(np.isfinite(dsoc), -dsoc, np.nan)  # >0 = loss
    dual = headline & valid & (dsoc < 0) & (nloss030 < 0)
    # On headline mask, dsoc should already be <0 if slope>0 and dph<0 — dual ≈ headline ∩ chem loss
    dual_land = valid & (dsoc < 0) & (nloss030 < 0)  # SI

    india = dual & (lon_v > 68) & (lon_v < 90) & (lat_v > 6) & (lat_v < 36)
    ncp = dual & (lon_v > 105) & (lon_v < 122) & (lat_v > 32) & (lat_v < 42)
    europe = dual & (lon_v > -10) & (lon_v < 40) & (lat_v > 35) & (lat_v < 60)
    usa = dual & (lon_v > -105) & (lon_v < -80) & (lat_v > 35) & (lat_v < 49)
    se_asia = dual & (lon_v > 95) & (lon_v < 110) & (lat_v > 5) & (lat_v < 25)

    # Path decomposition on headline: chem vs mic
    chem_h = -pg(nloss030, headline)
    chem_h200 = -pg(nloss200, headline)
    mic_h = pg(dsoc, headline)
    # MAOC/POC parent deltas on headline
    dMA_h = pg(dMA, headline)
    dPO_h = pg(dPO, headline)

    # Does ΔCUE correlate with dMA vs dPO on headline cells?
    sel = headline & valid & np.isfinite(dMA) & np.isfinite(dPO) & np.isfinite(dcue)
    corr_dMA_dcue = None
    corr_dPO_dcue = None
    corr_dMA_dfung = None
    corr_dPO_dfung = None
    if sel.sum() > 500:
        ii = rng.choice(np.where(sel)[0], min(50000, int(sel.sum())), replace=False)
        corr_dMA_dcue = float(stats.spearmanr(dcue[ii], dMA[ii]).correlation)
        corr_dPO_dcue = float(stats.spearmanr(dcue[ii], dPO[ii]).correlation)
        jj = ii[np.isfinite(dfung[ii])]
        if jj.size > 500:
            corr_dMA_dfung = float(stats.spearmanr(dfung[jj], dMA[jj]).correlation)
            corr_dPO_dfung = float(stats.spearmanr(dfung[jj], dPO[jj]).correlation)

    # sens envelope on headline for mid/low/high slope × eps
    mic_lo = sens["low_eps_low"]["headline_microbial_dSOC_Pg"]
    mic_hi = sens["high_eps_high"]["headline_microbial_dSOC_Pg"]
    # ordered
    lo = min(mic_lo, mic_hi, sens["low_eps_mid"]["headline_microbial_dSOC_Pg"],
             sens["mid_eps_low"]["headline_microbial_dSOC_Pg"])
    hi = max(mic_lo, mic_hi, sens["high_eps_mid"]["headline_microbial_dSOC_Pg"],
             sens["mid_eps_high"]["headline_microbial_dSOC_Pg"])

    results[s] = {
        "label": SSP_LBL[s],
        "masks": {
            "cropland_fr_gt_0.01_n": int(crop.sum()),
            "acidifying_n": int(acid.sum()),
            "headline_crop_x_acid_n": int(headline.sum()),
            "headline_area_Mkm2": area_Mkm2(headline),
            "dual_hit_n": int(dual.sum()),
            "dual_hit_area_Mkm2": area_Mkm2(dual),
            "dual_hit_land_SI_area_Mkm2": area_Mkm2(dual_land),
        },
        "headline_crop_x_acid": {
            "chemical_SIC_loss_0_30_Pg": chem_h,
            "chemical_SIC_loss_0_200_Pg": chem_h200,
            "microbial_dSOC_0_30_Pg_central": mic_h,
            "microbial_dSOC_0_30_Pg_sens_low": lo,
            "microbial_dSOC_0_30_Pg_sens_high": hi,
            "dcue_mean": float(np.nanmean(dcue[headline & valid])),
            "dph_mean": float(np.nanmean(dph[headline])),
            "dfung_prop_mean": float(np.nanmean(dfung[headline & np.isfinite(dfung)])),
            "parent_dMAOC_Pg": dMA_h,
            "parent_dPOC_Pg": dPO_h,
            "dual_hit_microbial_dSOC_Pg": pg(dsoc, dual),
            "dual_hit_chemical_SIC_loss_0_30_Pg": -pg(nloss030, dual),
        },
        "SI_contrast": {
            "all_land_microbial_dSOC_Pg": pg(dsoc, valid),
            "crop_only_microbial_dSOC_Pg": pg(dsoc, crop & valid),
            "acid_only_microbial_dSOC_Pg": pg(dsoc, acid & valid),
            "all_land_chemical_SIC_loss_0_30_Pg": -pg(nloss030),
            "note": "All-land includes alkalinizing cells (Huang intercept); not Abstract headline.",
        },
        "sensitivity_grid": sens,
        "hotspots_on_dual_headline": {
            "India": hotspot(india, dsoc, nloss030),
            "N_China_NCP": hotspot(ncp, dsoc, nloss030),
            "Europe": hotspot(europe, dsoc, nloss030),
            "US_Midwest": hotspot(usa, dsoc, nloss030),
            "SE_Asia": hotspot(se_asia, dsoc, nloss030),
        },
        "MAOC_POC_explanation": {
            "spearman_dcue_dMA": corr_dMA_dcue,
            "spearman_dcue_dPO": corr_dPO_dcue,
            "spearman_dfung_dMA": corr_dMA_dfung,
            "spearman_dfung_dPO": corr_dPO_dfung,
            "gap": "Parent dMA/dPO are climate+edaphic ensemble deltas, not N-acidification-only. Correlations with N-driven ΔCUE/Δfung are associative, not causal attribution.",
        },
    }
    maps[s] = dict(
        dph=dph, dcue=dcue, dsoc=dsoc, dfung=dfung, fr=fr,
        chem_loss=chem_loss, mic_loss=mic_loss,
        crop=crop.astype(np.float32), acid=acid.astype(np.float32),
        headline=headline.astype(np.float32), dual=dual.astype(np.float32),
        nloss030=nloss030, dMA=dMA, dPO=dPO, valid=valid.astype(np.float32),
    )

# Save maps SSP585
m = maps["585"]
np.savez_compressed(
    OUT / "maps_v02_ssp585.npz",
    cue=cue.astype(np.float32), fung_prop=fp.astype(np.float32), ph=ph.astype(np.float32),
    dph=m["dph"].astype(np.float32), dcue=m["dcue"].astype(np.float32),
    dsoc_mic=m["dsoc"].astype(np.float32), dfung=m["dfung"].astype(np.float32),
    chem_sic_loss_0_30=m["chem_loss"].astype(np.float32),
    crop=m["crop"], acid=m["acid"], headline=m["headline"], dual=m["dual"],
    dMA=m["dMA"].astype(np.float32), dPO=m["dPO"].astype(np.float32),
    area=area.astype(np.float64),
)

h = results["585"]["headline_crop_x_acid"]
numbers = {
    "version": "v02",
    "generated": "2026-11-03 Asia/Shanghai",
    "headline_definition": "cropland (ISIMIP IMAGE crop fraction fr>0.01 from parent Nin_*.npz) ∩ acidifying (ΔpH<0 from parent ens_maps)",
    "assumptions": {
        "chemical_SIC": "Parent N_loss_*; positive loss=−N_loss. Not re-modelled.",
        "pH_CUE_mechanistic_prior": (
            f"Malik-direction positive CUE vs pH; slopes low/mid/high = "
            f"{MECH_SLOPE['low']}/{MECH_SLOPE['mid']}/{MECH_SLOPE['high']} CUE per pH unit. "
            "Raw Tao-grid spatial OLS is negative (confounded) — SI only."
        ),
        "CUE_to_SOC": (
            f"ΔSOC/SOC=ε×(ΔCUE/CUE); mid ε=MAT-partial dlnSOC/dlnCUE={EPS_MID:.3f}; "
            "sens ε∈{0.5, mid, 1.5}. Not joint N×climate simulation."
        ),
        "fungi": (
            f"Yu2022 fungal proportion aligned; spatial OLS slope={FUNG_SPATIAL_SLOPE:.4f}/pH. "
            "Δfung=slope×ΔpH. Used for co-variation with MAOC/POC and acidification→F:B maps; "
            "headline Pg still CUE-mediated (no separate fungi→SOC elasticity invented)."
        ),
        "necromass_Fu2025": (
            "No raster. Fu2025 abstract: lower pH associated with higher FNC/BNC/LPC "
            "(spatial ∂necromass/∂pH<0) — does NOT provide necromass-loss under acidification. "
            "See notes/fu2025_necromass_lit_sensitivity.md. No Pg invented."
        ),
        "MAOC_POC": "Parent ensemble dMA/dPO reused for associative comparison only.",
        "uncertainty": "Microbial: slope×ε grid. Chemical: parent. Reported separately.",
    },
    "pH_CUE_fungi_obs": {
        "fung_prop_ols_vs_ph": fung_fit,
        "cue_vs_fung_prop": cue_fung,
        "present_stocks_logMA_vs_cue": ma_cue,
        "present_stocks_logPO_vs_cue": po_cue,
        "present_stocks_logMA_vs_fung": ma_fp,
        "present_stocks_logPO_vs_fung": po_fp,
        "MA_frac_vs_cue": frac_cue,
        "MA_frac_vs_fung": frac_fp,
    },
    "elasticity": {"mid_MAT_partial": EPS_MID, "sens": [0.5, EPS_MID, 1.5]},
    "Malik_slope_sens": MECH_SLOPE,
    "by_SSP": results,
    "headline_SSP585_crop_x_acid": {
        **h,
        "hotspots": results["585"]["hotspots_on_dual_headline"],
        "MAOC_POC_explanation": results["585"]["MAOC_POC_explanation"],
        "masks": results["585"]["masks"],
    },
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

with open(OUT / "numbers_v02.json", "w") as f:
    json.dump(clean(numbers), f, indent=2)
print("Wrote numbers_v02.json")
print("HEADLINE SSP585 crop×acid mic", h["microbial_dSOC_0_30_Pg_central"],
      "chem", h["chemical_SIC_loss_0_30_Pg"],
      "dual area", results["585"]["masks"]["dual_hit_area_Mkm2"])

# ========== FIGURES ==========
m = maps["585"]
dph, dcue, dsoc = m["dph"], m["dcue"], m["dsoc"]
chem, micl = m["chem_loss"], m["mic_loss"]
hl = m["headline"].astype(bool)
dual = m["dual"].astype(bool)
crop = m["crop"].astype(bool)
dfung = m["dfung"]

# Fig1 — Conceptual / path overview: CUE map + headline bars by SSP
fig = plt.figure(figsize=(7.4, 5.4))
ax = mapax(fig, [0.02, 0.40, 0.96, 0.55])
bins = [0.05, 0.15, 0.22, 0.28, 0.34, 0.40, 0.48, 0.60]
classed(ax, cue, bins, CUE_COLS, "a  Present CUE (Tao 2023 → 10′)")
cbar(fig, [0.22, 0.38, 0.56, 0.015], CUE_COLS, bins, "CUE")
ax2 = fig.add_axes([0.08, 0.07, 0.38, 0.26])
xs = np.arange(len(SSPs))
mic_vals = [results[s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_central"] for s in SSPs]
chem_vals = [results[s]["headline_crop_x_acid"]["chemical_SIC_loss_0_30_Pg"] for s in SSPs]
los = [results[s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_low"] for s in SSPs]
his = [results[s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_high"] for s in SSPs]
w = 0.35
ax2.bar(xs - w/2, mic_vals, w, color="#2f6f5e", label="Mic. ΔSOC (CUE path)")
ax2.bar(xs + w/2, [-c for c in chem_vals], w, color="#8b5a2b", label="Chem. ΔSIC (as −loss)")
ylo = np.minimum(mic_vals, los); yhi = np.maximum(mic_vals, his)
ax2.errorbar(xs - w/2, mic_vals, yerr=[np.array(mic_vals)-ylo, yhi-np.array(mic_vals)],
             fmt="none", ecolor="#1a332c", capsize=2, lw=0.9)
ax2.axhline(0, color="k", lw=0.5)
ax2.set_xticks(xs); ax2.set_xticklabels([SSP_LBL[s] for s in SSPs], fontsize=5.5, rotation=15)
ax2.set_ylabel("Pg C (0–30 cm)")
ax2.set_title("b  Headline: cropland ∩ ΔpH<0", fontsize=7)
ax2.legend(fontsize=5, loc="lower left")
ax3 = fig.add_axes([0.55, 0.07, 0.38, 0.26])
# path stack for SSP585: chem loss + mic loss as positive hits
labs = ["Chem.\nSIC loss", "Mic.\nSOC loss", "Dual-hit\nmic", "Dual-hit\nchem"]
vals = [h["chemical_SIC_loss_0_30_Pg"], -h["microbial_dSOC_0_30_Pg_central"],
        -h["dual_hit_microbial_dSOC_Pg"], h["dual_hit_chemical_SIC_loss_0_30_Pg"]]
cols = ["#8b5a2b", "#2f6f5e", "#3d2a1a", "#a0672e"]
ax3.bar(range(4), vals, color=cols, width=0.7)
ax3.set_xticks(range(4)); ax3.set_xticklabels(labs, fontsize=5.5)
ax3.set_ylabel("Pg C (positive = loss)")
ax3.set_title("c  SSP5-8.5 path decomposition (headline)", fontsize=7)
ax3.axhline(0, color="k", lw=0.4)
save(fig, "Fig1_headline_CUE_and_paths")

# Fig2 — ΔpH and ΔCUE on cropland mask emphasis
fig = plt.figure(figsize=(7.4, 6.2))
# show dph everywhere but title notes headline
ax = mapax(fig, [0.02, 0.52, 0.96, 0.44])
# mask non-crop to nan for display of cropland ΔpH
dph_crop = np.where(crop, dph, np.nan)
bins_dph = [-1.5, -0.8, -0.4, -0.1, 0.1, 0.4, 0.8, 1.8]
classed(ax, dph_crop, bins_dph, DPH_COLS, "a  Cropland ΔpH 2020–2050 (SSP5-8.5; non-crop grey)")
cbar(fig, [0.22, 0.50, 0.56, 0.014], DPH_COLS, bins_dph, "ΔpH")
ax2 = mapax(fig, [0.02, 0.05, 0.96, 0.44])
dcue_hl = np.where(hl, dcue, np.nan)  # headline only
bins_dc = [-0.10, -0.06, -0.03, -0.01, -0.002, 0.002, 0.01]
# mostly negative on headline
classed(ax2, dcue_hl, bins_dc, BROWN_TEAL, "b  ΔCUE on cropland ∩ acidifying (mech. prior +0.03×ΔpH)")
cbar(fig, [0.22, 0.03, 0.56, 0.014], BROWN_TEAL, bins_dc, "ΔCUE")
save(fig, "Fig2_cropland_dph_dcue")

# Fig3 — Bivariate dual-hit (headline cells colored; else grey land)
fig = plt.figure(figsize=(7.4, 5.2))
ax = mapax(fig, [0.02, 0.12, 0.96, 0.82])
cols4 = {(0, 0): "#c8b896", (1, 0): "#8b5a2b", (0, 1): "#2f6f5e", (1, 1): "#3d2a1a"}
# classify on cropland cells; non-crop transparent
okc = crop & np.isfinite(chem) & np.isfinite(micl)
qx = (chem > 0).astype(int)
qy = (micl > 0).astype(int)
rgb = np.full((len(chem), 4), np.nan)
for (i, j), c in cols4.items():
    sel = okc & (qx == i) & (qy == j)
    rgb[sel] = mpl.colors.to_rgba(c)
img = np.zeros((H, W, 4), np.float32)
for k in range(4):
    img[..., k][mask] = np.nan_to_num(rgb[:, k])
img[..., 3][mask] = np.where(okc, 1.0, 0.0)
ax.imshow(img, origin="upper", extent=[-180, 180, -90, 90],
          transform=ccrs.PlateCarree(), interpolation="nearest", zorder=1, regrid_shape=1200)
L = ax.inset_axes([0.04, 0.12, 0.13, 0.20])
for (i, j), c in cols4.items():
    L.add_patch(Rectangle((i, j), 1, 1, color=c))
L.set_xlim(0, 2); L.set_ylim(0, 2)
L.set_xticks([0.5, 1.5]); L.set_yticks([0.5, 1.5])
L.set_xticklabels(["no", "yes"], fontsize=5)
L.set_yticklabels(["no", "yes"], fontsize=5)
L.set_xlabel("Chem. SIC loss", fontsize=5)
L.set_ylabel("Mic. SOC loss", fontsize=5)
B = ax.inset_axes([0.20, 0.12, 0.15, 0.20])
order = [(0, 0), (1, 0), (0, 1), (1, 1)]
tot = area[okc].sum()
p = [100 * area[okc & (qx == i) & (qy == j)].sum() / tot for (i, j) in order]
B.bar(range(4), p, color=[cols4[k] for k in order], width=0.75)
for k, v in enumerate(p):
    B.text(k, v + 0.8, f"{v:.0f}", ha="center", fontsize=5)
B.set_xticks([]); B.set_ylabel("Cropland area %", fontsize=5)
ax.set_title("Dual-hit on cropland (SSP5-8.5): chemical SIC loss × microbial SOC loss", fontsize=8)
for box in [(68, 90, 6, 36), (105, 122, 32, 42)]:
    ax.plot([box[0], box[1], box[1], box[0], box[0]],
            [box[2], box[2], box[3], box[3], box[2]],
            transform=ccrs.PlateCarree(), color="#f5efe4", lw=0.9, zorder=3)
save(fig, "Fig3_bivariate_dualhit_cropland")

# Fig4 — Acidification → fungal proportion (main fungi figure)
fig = plt.figure(figsize=(7.4, 5.6))
ax = mapax(fig, [0.02, 0.48, 0.96, 0.48])
fbins = [0.04, 0.10, 0.14, 0.18, 0.22, 0.26, 0.30, 0.36]
classed(ax, fp, fbins, FUNG_COLS, "a  Fungal proportion (Yu 2022 → 10′)")
cbar(fig, [0.22, 0.46, 0.56, 0.014], FUNG_COLS, fbins, "F/(F+B)")
ax2 = mapax(fig, [0.02, 0.02, 0.58, 0.40])
df_hl = np.where(hl, dfung, np.nan)
dbins = [-0.005, 0.0, 0.01, 0.02, 0.04, 0.06, 0.10, 0.16]
# acidification → positive Δfung under negative spatial slope
classed(ax2, df_hl, dbins, TEAL, "b  Δ fungal proportion on cropland ∩ acidifying")
cbar(fig, [0.10, 0.00, 0.42, 0.012], TEAL, dbins, "ΔF/(F+B)")
ax3 = fig.add_axes([0.66, 0.08, 0.28, 0.32])
okp = np.isfinite(ph) & np.isfinite(fp)
ii = rng.choice(np.where(okp)[0], 30000, replace=False)
ax3.scatter(ph[ii], fp[ii], s=1, c="#6b8f71", alpha=0.12, rasterized=True)
xs = np.linspace(4, 8.5, 50)
ax3.plot(xs, fung_fit["intercept"] + fung_fit["slope"] * xs, color="#3d5c34", lw=1.2,
         label=f"OLS {fung_fit['slope']:+.3f}/pH")
ax3.set_xlabel("pH"); ax3.set_ylabel("Fungal proportion")
ax3.set_title("c  Spatial pH–F:B", fontsize=7)
ax3.legend(fontsize=5)
save(fig, "Fig4_fungal_proportion_acidification")

# Fig5 — Hotspots + MAOC/POC associative panel
fig = plt.figure(figsize=(7.4, 5.0))
ax = fig.add_axes([0.08, 0.12, 0.42, 0.75])
hots = results["585"]["hotspots_on_dual_headline"]
names = list(hots.keys())
mic_h = [-hots[n]["microbial_dSOC_Pg"] for n in names]
chem_h = [hots[n]["chemical_SIC_loss_0_30_Pg"] for n in names]
y = np.arange(len(names))
ax.barh(y - 0.15, mic_h, 0.3, color="#2f6f5e", label="Mic. SOC loss")
ax.barh(y + 0.15, chem_h, 0.3, color="#8b5a2b", label="Chem. SIC loss")
ax.set_yticks(y); ax.set_yticklabels(names, fontsize=6)
ax.set_xlabel("Pg C (0–30 cm)")
ax.set_title("a  Dual-hit hotspots (SSP5-8.5, headline dual)", fontsize=8)
ax.legend(fontsize=5, loc="lower right")
ax2 = fig.add_axes([0.58, 0.55, 0.36, 0.35])
# scatter dMA vs dcue on headline sample
sel = hl & np.isfinite(dcue) & np.isfinite(m["dMA"])
ii = rng.choice(np.where(sel)[0], min(20000, int(sel.sum())), replace=False)
ax2.scatter(dcue[ii], m["dMA"][ii], s=2, c="#4f8f70", alpha=0.15, rasterized=True)
ax2.axhline(0, color="k", lw=0.4); ax2.axvline(0, color="k", lw=0.4)
ax2.set_xlabel("ΔCUE (N path)"); ax2.set_ylabel("Parent ΔMAOC")
ax2.set_title("b  ΔCUE vs parent ΔMAOC", fontsize=7)
r = results["585"]["MAOC_POC_explanation"]["spearman_dcue_dMA"]
ax2.text(0.05, 0.92, f"Spearman ρ={r:.2f}" if r is not None else "n/a",
         transform=ax2.transAxes, fontsize=6)
ax3 = fig.add_axes([0.58, 0.10, 0.36, 0.35])
sel = hl & np.isfinite(dcue) & np.isfinite(m["dPO"])
ii = rng.choice(np.where(sel)[0], min(20000, int(sel.sum())), replace=False)
ax3.scatter(dcue[ii], m["dPO"][ii], s=2, c="#a0672e", alpha=0.15, rasterized=True)
ax3.axhline(0, color="k", lw=0.4); ax3.axvline(0, color="k", lw=0.4)
ax3.set_xlabel("ΔCUE (N path)"); ax3.set_ylabel("Parent ΔPOC")
ax3.set_title("c  ΔCUE vs parent ΔPOC", fontsize=7)
r = results["585"]["MAOC_POC_explanation"]["spearman_dcue_dPO"]
ax3.text(0.05, 0.92, f"Spearman ρ={r:.2f}" if r is not None else "n/a",
         transform=ax3.transAxes, fontsize=6)
save(fig, "Fig5_hotspots_MAOC_POC")

# ----- SI figures -----
# FigS1 sensitivity heatmap-like bars
fig = plt.figure(figsize=(7.0, 4.2))
ax = fig.add_axes([0.10, 0.15, 0.80, 0.75])
grid_keys = [f"{sk}_{ek}" for sk in ("low", "mid", "high") for ek in ("eps_low", "eps_mid", "eps_high")]
labels = [f"{sk}\n{ek.replace('eps_','ε=')}" for sk in ("low", "mid", "high") for ek in ("eps_low", "eps_mid", "eps_high")]
# nicer labels
labels = []
vals = []
for sk in ("low", "mid", "high"):
    for ek, elab in [("eps_low", "ε0.5"), ("eps_mid", "εmid"), ("eps_high", "ε1.5")]:
        labels.append(f"s{MECH_SLOPE[sk]:.3f}|{elab}")
        vals.append(results["585"]["sensitivity_grid"][f"{sk}_{ek}"]["headline_microbial_dSOC_Pg"])
ax.bar(range(len(vals)), vals, color="#3d8a6a")
ax.axhline(0, color="k", lw=0.5)
ax.set_xticks(range(len(vals)))
ax.set_xticklabels(labels, fontsize=5, rotation=30, ha="right")
ax.set_ylabel("Headline microbial ΔSOC (Pg C)")
ax.set_title("SI  Sensitivity: Malik slope × ε on cropland ∩ acidifying (SSP5-8.5)", fontsize=8)
save(fig, "FigS1_sensitivity_slope_eps")

# FigS2 all-land vs headline contrast
fig = plt.figure(figsize=(6.5, 3.8))
ax = fig.add_axes([0.12, 0.18, 0.80, 0.70])
cats = ["All land", "Cropland", "Acidifying", "Crop∩Acid\n(HEADLINE)"]
v585 = results["585"]
vals = [v585["SI_contrast"]["all_land_microbial_dSOC_Pg"],
        v585["SI_contrast"]["crop_only_microbial_dSOC_Pg"],
        v585["SI_contrast"]["acid_only_microbial_dSOC_Pg"],
        v585["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_central"]]
cols = ["#c8b896", "#a0672e", "#4f8f70", "#1f5c45"]
ax.bar(cats, vals, color=cols)
ax.axhline(0, color="k", lw=0.5)
ax.set_ylabel("Microbial-path ΔSOC (Pg C)")
ax.set_title("SI  Mask contrast SSP5-8.5 (all-land not Abstract headline)", fontsize=8)
save(fig, "FigS2_mask_contrast")

# FigS3 microbial SOC loss magnitude map on headline
fig = plt.figure(figsize=(7.2, 3.8))
ax = mapax(fig, [0.02, 0.18, 0.96, 0.75])
loss = np.where(hl, micl, np.nan)
lbins = [0, 0.5, 2, 5, 10, 25, 60, 150]
classed(ax, loss, lbins, MICLOSS_COLS, "SI  Microbial-path SOC loss magnitude (headline, Mg C ha−1)")
cbar(fig, [0.22, 0.08, 0.56, 0.03], MICLOSS_COLS, lbins, "Mg C ha⁻¹")
save(fig, "FigS3_mic_SOC_loss_map")

# FigS4 chemical SIC loss on cropland
fig = plt.figure(figsize=(7.2, 3.8))
ax = mapax(fig, [0.02, 0.18, 0.96, 0.75])
cl = np.where(crop, chem, np.nan)
cbins = [0, 0.2, 0.5, 1, 2, 5, 15, 40]
classed(ax, cl, cbins, LOSS_COLS, "SI  Chemical SIC loss 0–30 cm on cropland (Mg C ha−1)")
cbar(fig, [0.22, 0.08, 0.56, 0.03], LOSS_COLS, cbins, "Mg C ha⁻¹")
save(fig, "FigS4_chem_SIC_loss_cropland")

# FigS5 parent dMA vs dPO on headline + fungi
fig = plt.figure(figsize=(7.2, 4.2))
ax = fig.add_axes([0.08, 0.15, 0.38, 0.70])
sel = hl & np.isfinite(m["dMA"]) & np.isfinite(m["dPO"])
ii = rng.choice(np.where(sel)[0], min(25000, int(sel.sum())), replace=False)
ax.scatter(m["dPO"][ii], m["dMA"][ii], s=2, c="#6b8f71", alpha=0.12, rasterized=True)
ax.axhline(0, color="k", lw=0.4); ax.axvline(0, color="k", lw=0.4)
ax.set_xlabel("Parent ΔPOC"); ax.set_ylabel("Parent ΔMAOC")
ax.set_title("SI  Parent ΔMAOC vs ΔPOC (headline cells)", fontsize=7)
ax2 = fig.add_axes([0.55, 0.15, 0.38, 0.70])
sel = hl & np.isfinite(dfung) & np.isfinite(m["dMA"])
ii = rng.choice(np.where(sel)[0], min(25000, int(sel.sum())), replace=False)
ax2.scatter(dfung[ii], m["dMA"][ii], s=2, c="#3d7a5c", alpha=0.12, rasterized=True)
ax2.axhline(0, color="k", lw=0.4); ax2.axvline(0, color="k", lw=0.4)
ax2.set_xlabel("Δ fungal proportion"); ax2.set_ylabel("Parent ΔMAOC")
r = results["585"]["MAOC_POC_explanation"]["spearman_dfung_dMA"]
ax2.set_title(f"SI  ΔF:B vs ΔMAOC (ρ={r:.2f})" if r else "SI  ΔF:B vs ΔMAOC", fontsize=7)
save(fig, "FigS5_MAOC_POC_fungi")

# FigS6 necromass literature sensitivity schematic (no invented Pg)
fig = plt.figure(figsize=(7.0, 3.6))
ax = fig.add_axes([0.08, 0.15, 0.84, 0.70])
ax.axis("off")
ax.set_xlim(0, 10); ax.set_ylim(0, 6)
ax.set_title("SI  Necromass path status (Fu 2025) — no global raster", fontsize=9, pad=8)
boxes = [
    (0.3, 3.2, 2.8, 2.0, "#e8d5a8", "Fu 2025 spatial\nlower pH → higher\nFNC/BNC/LPC"),
    (3.6, 3.2, 2.8, 2.0, "#cce8dc", "N acidification\nΔpH < 0"),
    (6.9, 3.2, 2.8, 2.0, "#f0e6d2", "Spatial logic:\nnecromass ↑\n(not a loss path)"),
    (0.3, 0.4, 4.2, 2.2, "#dcefe6", "v02 headline microbial loss:\nCUE path only\n(Malik prior + ε)"),
    (5.0, 0.4, 4.6, 2.2, "#e8d7b8", "Gap: Fu SM/figshare blocked.\nNo Pg invented for necromass.\nReplace when meta points land."),
]
for x, y, w, h_, c, t in boxes:
    ax.add_patch(FancyBboxPatch((x, y), w, h_, boxstyle="round,pad=0.05", facecolor=c, edgecolor="#444", lw=0.6))
    ax.text(x + w/2, y + h_/2, t, ha="center", va="center", fontsize=6.5)
save(fig, "FigS6_necromass_lit_gap")

print("All figures written to", FIG)
print("Main:", sorted([p.name for p in FIG.glob("Fig[1-9]*")]))
print("SI:", sorted([p.name for p in FIG.glob("FigS*")]))
