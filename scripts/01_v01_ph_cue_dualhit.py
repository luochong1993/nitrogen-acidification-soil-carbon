#!/usr/bin/env python3
"""v01: pH–CUE empirics, ΔpH→ΔCUE→microbial ΔSOC, dual-hit vs chemical ΔSIC."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
from scipy import stats
import rasterio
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
FIG = ROOT / "figs" / "v01"
OUT.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)

mpl.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 7, "axes.linewidth": 0.5,
    "pdf.fonttype": 42, "savefig.dpi": 300, "legend.frameon": False,
})
GREY = "#d9d6cf"
CUE_COLS = ["#f7f1e1", "#e8d5a8", "#c9b06a", "#8f9e5a", "#4f8f70", "#2a6b5a", "#134038"]
DPH_COLS = ["#3d1f0a", "#8a4b1f", "#c9843c", "#e8d7b8", "#9dcbbc", "#3f8f78", "#145244"]
BROWN_TEAL_DIV = ["#5c3a1e", "#a0672e", "#d4a76a", "#f0e6d2", "#a8d5c4", "#4f9e86", "#1b5a48"]

mask = np.load(SG / "out/v4/mask.npy")
H, W = mask.shape
lat = 90 - (np.arange(H) + 0.5) / 6.0
area = ((111.32 / 6) ** 2 * np.cos(np.deg2rad(lat))[:, None] * np.ones((1, W)) * 100)[mask]

ens = np.load(SG / "out/v10/ens_maps.npz")
cue = np.load(ROOT / "data_aligned/cue_tao2023_10am.npz")["cue"].astype(np.float64)
ph = ens["p_ph_0_30"].astype(np.float64)
soc030 = ens["p_soc_0_30"].astype(np.float64)
nin = np.load(SG / "out/v10/Nin_585_2020_2050.npz")
fr = nin["fr"].astype(np.float64)

# MAT (BIO1) on same 10' grid
with rasterio.open(SG / "data/wc2.1_10m_bio/wc2.1_10m_bio_1.tif") as src:
    # WorldClim 10m is 1080x2160 typically
    bio1 = src.read(1).astype(np.float64)
    if bio1.shape != (H, W):
        # resample nearest by simple block if needed
        raise SystemExit(f"BIO1 shape {bio1.shape} != {(H,W)}")
    bio1[bio1 < -100] = np.nan
mat = bio1[mask]

SSPs = ["126", "245", "370", "585"]
SSP_LBL = {"126": "SSP1-2.6", "245": "SSP2-4.5", "370": "SSP3-7.0", "585": "SSP5-8.5"}
rng = np.random.default_rng(42)


def to2d(v):
    a = np.full((H, W), np.nan, np.float32)
    a[mask] = v
    return a


def pg_sum(v):
    return float(np.nansum(np.nan_to_num(v) * area) * 1e-9)


def ols(x, y, nmax=100000):
    m = np.isfinite(x) & np.isfinite(y)
    x, y = x[m], y[m]
    if x.size < 500:
        return None
    if x.size > nmax:
        ii = rng.choice(x.size, nmax, replace=False)
        x, y = x[ii], y[ii]
    slope, intercept, r, p, se = stats.linregress(x, y)
    return dict(slope=float(slope), intercept=float(intercept), r=float(r), p=float(p), se=float(se), n=int(m.sum()))


def partial_ols(y, x, z, nmax=100000):
    """OLS of residuals: y~z and x~z then y_res ~ x_res."""
    m = np.isfinite(y) & np.isfinite(x) & np.isfinite(z)
    y, x, z = y[m], x[m], z[m]
    if y.size > nmax:
        ii = rng.choice(y.size, nmax, replace=False)
        y, x, z = y[ii], x[ii], z[ii]
    # residualize
    bz = ols(z, y); bx = ols(z, x)
    if bz is None or bx is None:
        return None
    yr = y - (bz["intercept"] + bz["slope"] * z)
    xr = x - (bx["intercept"] + bx["slope"] * z)
    return ols(xr, yr, nmax=len(xr))


def mapax(fig, rect):
    ax = fig.add_axes(rect, projection=ccrs.Robinson())
    ax.set_extent([-180, 180, -58, 84], ccrs.PlateCarree())
    ax.add_feature(cfeat.LAND.with_scale("110m"), facecolor=GREY, edgecolor="none", zorder=0)
    ax.spines["geo"].set_visible(False)
    return ax


def classed_map(ax, v, bins, cols, title=""):
    cmap = ListedColormap(cols)
    norm = BoundaryNorm(bins, len(cols), clip=True)
    ax.imshow(to2d(v), origin="upper", extent=[-180, 180, -90, 90],
              transform=ccrs.PlateCarree(), cmap=cmap, norm=norm,
              interpolation="nearest", zorder=1, regrid_shape=1200)
    if title:
        ax.set_title(title, fontsize=8, pad=2)


def cbar_discrete(fig, rect, cols, bins, label):
    cax = fig.add_axes(rect)
    for i, col in enumerate(cols):
        cax.add_patch(Rectangle((i, 0), 1, 1, color=col, lw=0))
    cax.set_xlim(0, len(cols)); cax.set_ylim(0, 1); cax.set_yticks([])
    cax.set_xticks(np.arange(1, len(cols)))
    cax.set_xticklabels([f"{b:g}" for b in bins[1:-1]], fontsize=6)
    for s in cax.spines.values():
        s.set_visible(False)
    cax.text(-0.4, 0.5, label, ha="right", va="center", fontsize=7)


def save(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


# ---- Observational pH–CUE ----
ok = np.isfinite(cue) & np.isfinite(ph)
idx = np.where(ok)[0]
idx_s = rng.choice(idx, min(80000, len(idx)), replace=False)
r_p, p_p = stats.pearsonr(ph[idx_s], cue[idx_s])
r_s, p_s = stats.spearmanr(ph[idx_s], cue[idx_s])

ph_bins = np.arange(3.5, 9.0 + 1e-9, 0.5)
ph_c = 0.5 * (ph_bins[:-1] + ph_bins[1:])
bin_mean, bin_sd, bin_n = [], [], []
for lo, hi in zip(ph_bins[:-1], ph_bins[1:]):
    m = ok & (ph >= lo) & (ph < hi)
    bin_n.append(int(m.sum()))
    bin_mean.append(float(np.nanmean(cue[m])) if m.any() else np.nan)
    bin_sd.append(float(np.nanstd(cue[m])) if m.any() else np.nan)

slopes = {
    "spatial_all": ols(ph[ok], cue[ok]),
    "spatial_pH_lt_6.2": ols(ph[ok & (ph < 6.2)], cue[ok & (ph < 6.2)]),
    "spatial_pH_ge_6.2": ols(ph[ok & (ph >= 6.2)], cue[ok & (ph >= 6.2)]),
    "cropland_fr_gt_0.01": ols(ph[ok & (fr > 0.01)], cue[ok & (fr > 0.01)]),
    "partial_MAT": partial_ols(cue, ph, mat),
}

# Literature-informed mechanistic prior (Malik et al. 2018 direction: CUE rises with pH;
# quantitative slope not taken from a single meta-number — use conservative range).
# Units: CUE per pH unit. Central 0.03; sens 0.015–0.05.
mech_slope_c = 0.03
mech_slope_lo, mech_slope_hi = 0.015, 0.05

# Empirical elasticity dlnSOC/dlnCUE
ok2 = ok & np.isfinite(soc030) & (soc030 > 1) & (cue > 0.05) & np.isfinite(mat)
el = ols(np.log(cue[ok2]), np.log(soc030[ok2]))
elasticity_emp = el["slope"]
# partial elasticity controlling MAT
el_part = partial_ols(np.log(soc030), np.log(cue), mat)
elasticity_partial = el_part["slope"] if el_part else elasticity_emp

# Use partial elasticity as central (less climate confounding); sens 0.5–1.5× and fixed
eps_c = float(np.clip(elasticity_partial, 0.2, 3.0))
eps_lo, eps_hi = 0.5 * eps_c, 1.5 * eps_c

lon2d, lat2d = np.meshgrid(
    np.linspace(-180 + 1 / 12, 180 - 1 / 12, W),
    np.linspace(90 - 1 / 12, -90 + 1 / 12, H),
)
lon_v, lat_v = lon2d[mask], lat2d[mask]

results_ssp = {}
maps_out = {}


def pathway(dph, slope, eps):
    dcue = slope * dph
    rel = dcue / np.clip(cue, 0.05, None)
    valid = np.isfinite(cue) & np.isfinite(dph) & np.isfinite(soc030)
    dsoc = np.where(valid, soc030 * eps * rel, np.nan)
    return dcue, dsoc, valid


for s in SSPs:
    dph = ens[f"dph_{s}"].astype(np.float64)
    nloss030 = ens[f"N_loss_0_30_{s}"].astype(np.float64)
    nloss200 = ens[f"N_loss_0_200_{s}"].astype(np.float64)

    # Mechanistic prior (positive pH→CUE): acidification lowers CUE → SOC loss
    dcue_m, dsoc_m, valid = pathway(dph, mech_slope_c, eps_c)
    _, dsoc_m_lo, _ = pathway(dph, mech_slope_lo, eps_lo)
    _, dsoc_m_hi, _ = pathway(dph, mech_slope_hi, eps_hi)
    _, dsoc_e05, _ = pathway(dph, mech_slope_c, 0.5)
    _, dsoc_e10, _ = pathway(dph, mech_slope_c, 1.0)
    _, dsoc_e15, _ = pathway(dph, mech_slope_c, 1.5)

    # Spatial OLS track (diagnostic; often opposite sign due to climate confounding)
    slope_sp = slopes["spatial_all"]["slope"]
    dcue_sp, dsoc_sp, _ = pathway(dph, slope_sp, eps_c)
    # Partial-MAT slope track
    slope_pa = slopes["partial_MAT"]["slope"] if slopes["partial_MAT"] else slope_sp
    dcue_pa, dsoc_pa, _ = pathway(dph, slope_pa, eps_c)

    chem_loss = np.where(np.isfinite(nloss030), -nloss030, np.nan)
    mic_loss = np.where(np.isfinite(dsoc_m), -dsoc_m, np.nan)  # positive = loss
    dual = valid & (dsoc_m < 0) & (nloss030 < 0)
    acid = valid & (dph < 0)

    india = dual & (lon_v > 68) & (lon_v < 90) & (lat_v > 6) & (lat_v < 36)
    n_china = dual & (lon_v > 105) & (lon_v < 122) & (lat_v > 32) & (lat_v < 42)
    europe = dual & (lon_v > -10) & (lon_v < 40) & (lat_v > 35) & (lat_v < 60)
    usa_mw = dual & (lon_v > -105) & (lon_v < -80) & (lat_v > 35) & (lat_v < 49)

    def hotspot(sel):
        return {
            "area_Mkm2": float(area[sel].sum() / 1e8),
            "microbial_dSOC_Pg": pg_sum(np.where(sel, dsoc_m, 0)),
            "chemical_SIC_loss_0_30_Pg": -pg_sum(np.where(sel, nloss030, 0)),
        }

    results_ssp[s] = {
        "label": SSP_LBL[s],
        "dph_mean_all": float(np.nanmean(dph)),
        "dph_frac_negative": float(np.mean(dph < 0)),
        "dph_mean_where_neg": float(np.nanmean(dph[dph < 0])) if np.any(dph < 0) else None,
        "mechanistic_prior": {
            "dcue_mean_all": float(np.nanmean(dcue_m[valid])),
            "dcue_mean_acidifying": float(np.nanmean(dcue_m[acid])) if acid.any() else None,
            "microbial_dSOC_0_30_Pg_central": pg_sum(np.where(valid, dsoc_m, 0)),
            "microbial_dSOC_0_30_Pg_acidifying_only": pg_sum(np.where(acid, dsoc_m, 0)),
            "microbial_dSOC_0_30_Pg_slope_eps_lo": pg_sum(np.where(valid, dsoc_m_lo, 0)),
            "microbial_dSOC_0_30_Pg_slope_eps_hi": pg_sum(np.where(valid, dsoc_m_hi, 0)),
            "microbial_dSOC_0_30_Pg_elas0.5": pg_sum(np.where(valid, dsoc_e05, 0)),
            "microbial_dSOC_0_30_Pg_elas1.0": pg_sum(np.where(valid, dsoc_e10, 0)),
            "microbial_dSOC_0_30_Pg_elas1.5": pg_sum(np.where(valid, dsoc_e15, 0)),
        },
        "spatial_OLS_diagnostic": {
            "slope": slope_sp,
            "microbial_dSOC_0_30_Pg": pg_sum(np.where(valid, dsoc_sp, 0)),
            "note": "Raw spatial pH–CUE is negative (climate/SOC confounding); NOT used for headline dual-hit.",
        },
        "partial_MAT_track": {
            "slope": slope_pa,
            "microbial_dSOC_0_30_Pg": pg_sum(np.where(valid, dsoc_pa, 0)),
        },
        "chemical_SIC_loss_0_30_Pg": -pg_sum(nloss030),
        "chemical_SIC_loss_0_200_Pg": -pg_sum(nloss200),
        "dual_hit_land_frac": float(dual.sum() / mask.sum()),
        "dual_hit_area_Mkm2": float(area[dual].sum() / 1e8),
        "dual_hit_microbial_dSOC_Pg": pg_sum(np.where(dual, dsoc_m, 0)),
        "dual_hit_chemical_SIC_loss_0_30_Pg": -pg_sum(np.where(dual, nloss030, 0)),
        "hotspots": {
            "India": hotspot(india),
            "N_China_NCP": hotspot(n_china),
            "Europe": hotspot(europe),
            "US_Midwest": hotspot(usa_mw),
        },
    }
    maps_out[s] = dict(
        dph=dph, dcue=dcue_m, dsoc_mic=dsoc_m, nloss030=nloss030,
        dual=dual.astype(np.float32), chem_loss=chem_loss, mic_loss=mic_loss,
    )

np.savez_compressed(
    OUT / "maps_v01_ssp585.npz",
    cue=cue.astype(np.float32), ph=ph.astype(np.float32), mat=mat.astype(np.float32),
    dph=maps_out["585"]["dph"].astype(np.float32),
    dcue_mech=maps_out["585"]["dcue"].astype(np.float32),
    dsoc_mic_mech=maps_out["585"]["dsoc_mic"].astype(np.float32),
    chem_sic_loss_0_30=maps_out["585"]["chem_loss"].astype(np.float32),
    dual=maps_out["585"]["dual"], area=area.astype(np.float64),
)

h585 = results_ssp["585"]
numbers = {
    "version": "v01",
    "generated": "2026-11-03 Asia/Shanghai",
    "grid": "soil_global 10arcmin land mask; n_land=551218",
    "assumptions": {
        "pH_CUE_spatial": "Tao2023 CUE aligned vs parent pH_0_30; also cropland (fr>0.01) and MAT-partial. Raw spatial slope is negative (confounded).",
        "pH_CUE_mechanistic_prior": (
            f"For N-acidification pathway attribution, use literature-direction positive slope "
            f"CUE per pH unit = {mech_slope_c} (sens {mech_slope_lo}–{mech_slope_hi}), "
            "consistent with Malik et al. 2018 (CUE rises toward neutrality). "
            "This prior is NOT fitted from Tao grid (spatial confounding); flagged as prior."
        ),
        "CUE_to_SOC": (
            f"ΔSOC/SOC = ε × (ΔCUE/CUE). Central ε = MAT-partial dlnSOC/dlnCUE = {eps_c:.3f} "
            f"(raw spatial ε={elasticity_emp:.3f}). Sens: 0.5–1.5× and fixed {{0.5,1.0,1.5}}. "
            "Not a joint N×climate simulation; microbial path separate from chemical SIC."
        ),
        "chemical_SIC": "Parent N_loss_*; positive loss = −N_loss. Not re-modelled.",
        "fungi_necromass": "PENDING (figshare 403; Wayback resume). Not in v01 maps.",
        "MBC": "Patoine points only; not in v01 ΔSOC.",
        "uncertainty": "Microbial: slope prior × ε ranges. Chemical: parent. Report separately.",
    },
    "pH_CUE_obs": {
        "n_matched_cue": int(np.isfinite(cue).sum()),
        "cue_mean": float(np.nanmean(cue)),
        "pearson_r": float(r_p), "pearson_p": float(p_p),
        "spearman_r": float(r_s), "spearman_p": float(p_s),
        "bins_ph": ph_c.tolist(),
        "bins_cue_mean": bin_mean,
        "bins_cue_sd": bin_sd,
        "bins_n": bin_n,
        "ols_slopes": slopes,
        "mechanistic_prior_slope_CUE_per_pH": {
            "central": mech_slope_c, "low": mech_slope_lo, "high": mech_slope_hi,
            "basis": "Direction from Malik et al. 2018 / Tao debate; magnitude conservative prior range, not a single published meta-slope.",
        },
    },
    "CUE_SOC_elasticity": {
        "spatial_dlnSOC_dlnCUE": elasticity_emp,
        "MAT_partial_dlnSOC_dlnCUE": eps_c,
        "spatial_fit": el,
        "partial_fit": el_part,
        "sensitivity_0.5x_1.5x": [eps_lo, eps_hi],
        "fixed_epsilons": [0.5, 1.0, 1.5],
    },
    "by_SSP": results_ssp,
    "headline_SSP585_mechanistic_prior": {
        "microbial_dSOC_0_30_Pg": h585["mechanistic_prior"]["microbial_dSOC_0_30_Pg_central"],
        "microbial_dSOC_0_30_Pg_acidifying_cells_only": h585["mechanistic_prior"]["microbial_dSOC_0_30_Pg_acidifying_only"],
        "microbial_range_slope_eps_Pg": [
            h585["mechanistic_prior"]["microbial_dSOC_0_30_Pg_slope_eps_lo"],
            h585["mechanistic_prior"]["microbial_dSOC_0_30_Pg_slope_eps_hi"],
        ],
        "chemical_SIC_loss_0_30_Pg": h585["chemical_SIC_loss_0_30_Pg"],
        "chemical_SIC_loss_0_200_Pg": h585["chemical_SIC_loss_0_200_Pg"],
        "dual_hit_area_Mkm2": h585["dual_hit_area_Mkm2"],
        "dual_hit_microbial_dSOC_Pg": h585["dual_hit_microbial_dSOC_Pg"],
        "dual_hit_chemical_SIC_loss_0_30_Pg": h585["dual_hit_chemical_SIC_loss_0_30_Pg"],
        "hotspots": h585["hotspots"],
        "spatial_OLS_diagnostic_Pg": h585["spatial_OLS_diagnostic"]["microbial_dSOC_0_30_Pg"],
        "partial_MAT_track_Pg": h585["partial_MAT_track"]["microbial_dSOC_0_30_Pg"],
    },
}
# JSON-serialize numpy types in nested ols dicts
def _clean(o):
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_clean(v) for v in o]
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if o is None or isinstance(o, (str, float, int, bool)):
        return o
    return o

with open(OUT / "numbers_v01.json", "w") as f:
    json.dump(_clean(numbers), f, indent=2)

print("Wrote numbers_v01.json")
print("slopes", {k: (v["slope"] if v else None) for k, v in slopes.items()})
print("eps", eps_c, "headline mic", h585["mechanistic_prior"]["microbial_dSOC_0_30_Pg_central"])
print("acid-only", h585["mechanistic_prior"]["microbial_dSOC_0_30_Pg_acidifying_only"])
print("chem 0-30", h585["chemical_SIC_loss_0_30_Pg"], "dual area", h585["dual_hit_area_Mkm2"])

# ---- Fig1 ----
fig = plt.figure(figsize=(7.2, 5.2))
ax = mapax(fig, [0.02, 0.38, 0.96, 0.58])
bins = [0.05, 0.15, 0.22, 0.28, 0.34, 0.40, 0.48, 0.60]
classed_map(ax, cue, bins, CUE_COLS, "Present microbial CUE (Tao et al. 2023 → 10′)")
cbar_discrete(fig, [0.22, 0.36, 0.56, 0.018], CUE_COLS, bins, "CUE")
ax2 = fig.add_axes([0.10, 0.08, 0.36, 0.22])
ax2.scatter(ph[idx_s][::4], cue[idx_s][::4], s=1, c="#6b8f71", alpha=0.12, rasterized=True)
ax2.errorbar(ph_c, bin_mean, yerr=bin_sd, fmt="o", color="#3d5c34", ms=3.5, lw=0.9, capsize=2)
xs = np.linspace(4, 8.5, 50)
sp = slopes["spatial_all"]
ax2.plot(xs, sp["intercept"] + sp["slope"] * xs, color="#8b4513", lw=1.1,
         label=f"spatial OLS {sp['slope']:+.3f}/pH")
ax2.plot(xs, 0.25 + mech_slope_c * (xs - 6.5), color="#1b5a48", lw=1.2, ls="--",
         label=f"mech. prior {mech_slope_c:+.3f}/pH")
ax2.axvline(6.2, color="#888", ls=":", lw=0.7)
ax2.set_xlabel("Soil pH (0–30 cm)"); ax2.set_ylabel("CUE")
ax2.legend(fontsize=5, loc="upper right"); ax2.set_title("pH–CUE: spatial vs prior", fontsize=7)
ax3 = fig.add_axes([0.56, 0.08, 0.38, 0.22])
vals = [results_ssp[s]["mechanistic_prior"]["microbial_dSOC_0_30_Pg_central"] for s in SSPs]
los = [results_ssp[s]["mechanistic_prior"]["microbial_dSOC_0_30_Pg_slope_eps_lo"] for s in SSPs]
his = [results_ssp[s]["mechanistic_prior"]["microbial_dSOC_0_30_Pg_slope_eps_hi"] for s in SSPs]
x = np.arange(len(SSPs))
ax3.bar(x, vals, color="#4f8f70", width=0.65)
ylo = np.minimum(vals, los); yhi = np.maximum(vals, his)
ax3.errorbar(x, vals, yerr=[np.array(vals) - ylo, yhi - np.array(vals)],
             fmt="none", ecolor="#2a4030", capsize=3, lw=1)
ax3.axhline(0, color="k", lw=0.5)
ax3.set_xticks(x); ax3.set_xticklabels([SSP_LBL[s] for s in SSPs], fontsize=5.5, rotation=15)
ax3.set_ylabel("Microbial-path ΔSOC 0–30 (Pg C)")
ax3.set_title("N-ΔpH → ΔCUE → ΔSOC (mech. prior)", fontsize=7)
fig.text(0.02, 0.96, "a", fontsize=10, fontweight="bold")
fig.text(0.08, 0.30, "b", fontsize=10, fontweight="bold")
fig.text(0.54, 0.30, "c", fontsize=10, fontweight="bold")
save(fig, "Fig1_CUE_ph_relation")

# ---- Fig2 ----
fig = plt.figure(figsize=(7.2, 6.0))
dph = maps_out["585"]["dph"]; dcue = maps_out["585"]["dcue"]
ax = mapax(fig, [0.02, 0.52, 0.96, 0.44])
bins_dph = [-1.5, -0.8, -0.4, -0.1, 0.1, 0.4, 0.8, 1.8]
classed_map(ax, dph, bins_dph, DPH_COLS, "ΔpH 2020–2050 (Huang-style; SSP5-8.5)")
cbar_discrete(fig, [0.22, 0.50, 0.56, 0.016], DPH_COLS, bins_dph, "ΔpH")
ax2 = mapax(fig, [0.02, 0.05, 0.96, 0.44])
bins_dc = [-0.08, -0.04, -0.02, -0.005, 0.005, 0.02, 0.04, 0.08]
classed_map(ax2, dcue, bins_dc, BROWN_TEAL_DIV, "Mechanistic-prior ΔCUE = +0.03 × ΔpH (SSP5-8.5)")
cbar_discrete(fig, [0.22, 0.03, 0.56, 0.016], BROWN_TEAL_DIV, bins_dc, "ΔCUE")
fig.text(0.02, 0.96, "a", fontsize=10, fontweight="bold")
fig.text(0.02, 0.48, "b", fontsize=10, fontweight="bold")
save(fig, "Fig2_dph_dcue_ssp585")

# ---- Fig3 bivariate ----
fig = plt.figure(figsize=(7.2, 5.0))
ax = mapax(fig, [0.02, 0.12, 0.96, 0.82])
chem = maps_out["585"]["chem_loss"]
mic = maps_out["585"]["mic_loss"]
okm = np.isfinite(chem) & np.isfinite(mic)
cols = {
    (0, 0): "#c8b896",
    (1, 0): "#8b5a2b",
    (0, 1): "#2f6f5e",
    (1, 1): "#3d2a1a",
}
qx = (chem > 0).astype(int)
qy = (mic > 0).astype(int)
rgb = np.full((len(chem), 4), np.nan)
for (i, j), c in cols.items():
    sel = okm & (qx == i) & (qy == j)
    rgb[sel] = mpl.colors.to_rgba(c)
img = np.zeros((H, W, 4), np.float32)
for k in range(4):
    img[..., k][mask] = np.nan_to_num(rgb[:, k])
invalid = ~okm
for k in range(3):
    img[..., k][mask] = np.where(invalid, np.nan, img[..., k][mask])
img[..., 3][mask] = np.where(invalid, 0.0, 1.0)
ax.imshow(img, origin="upper", extent=[-180, 180, -90, 90],
          transform=ccrs.PlateCarree(), interpolation="nearest", zorder=1, regrid_shape=1200)
L = ax.inset_axes([0.04, 0.12, 0.14, 0.22])
for (i, j), c in cols.items():
    L.add_patch(Rectangle((i, j), 1, 1, color=c))
L.set_xlim(0, 2); L.set_ylim(0, 2)
L.set_xticks([0.5, 1.5]); L.set_yticks([0.5, 1.5])
L.set_xticklabels(["no", "yes"], fontsize=5)
L.set_yticklabels(["no", "yes"], fontsize=5)
L.set_xlabel("Chem. SIC loss", fontsize=5)
L.set_ylabel("Mic. SOC loss", fontsize=5)
L.tick_params(length=0)
B = ax.inset_axes([0.22, 0.12, 0.16, 0.22])
order = [(0, 0), (1, 0), (0, 1), (1, 1)]
p = [100 * area[okm & (qx == i) & (qy == j)].sum() / area[okm].sum() for (i, j) in order]
B.bar(range(4), p, color=[cols[k] for k in order], width=0.75)
for k, v in enumerate(p):
    B.text(k, v + 1, f"{v:.0f}", ha="center", fontsize=5)
B.set_xticks([]); B.set_ylabel("Area %", fontsize=5); B.set_title("Quadrants", fontsize=6)
ax.set_title("Dual-hit: chemical SIC loss × microbial-path SOC loss (SSP5-8.5, mech. prior)", fontsize=8)
for box in [(68, 90, 6, 36), (105, 122, 32, 42)]:
    ax.plot([box[0], box[1], box[1], box[0], box[0]],
            [box[2], box[2], box[3], box[3], box[2]],
            transform=ccrs.PlateCarree(), color="#f0e6d2", lw=0.8, zorder=3)
save(fig, "Fig3_bivariate_dualhit_ssp585")

print("Figures OK:", list(FIG.glob("Fig*")))
