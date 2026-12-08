#!/usr/bin/env python3
"""v12 logic figures: 5 coherent main figs + compressed SI.
Narrative: observe → global dual-hit → path weights → countries → robustness.
Palette: coral/sand (chemical) × teal/slate (microbial); distinct from main soil-carbon blues/purples.
Numbers locked to numbers_v03.json. No flowcharts.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
from scipy import stats
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Rectangle, Patch
from matplotlib.lines import Line2D
import cartopy.crs as ccrs
import cartopy.feature as cfeat

ROOT = Path("/workspace/soil_microbe")
SG = Path("/workspace/soil_global")
OUT = ROOT / "out"
FIG = ROOT / "figs" / "v12_logic"
FIG.mkdir(parents=True, exist_ok=True)

mpl.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 7.0,
    "axes.linewidth": 0.55, "axes.labelsize": 7.0, "axes.titlesize": 8.0,
    "xtick.labelsize": 6.0, "ytick.labelsize": 6.0,
    "xtick.major.width": 0.45, "ytick.major.width": 0.45,
    "xtick.major.size": 2.2, "ytick.major.size": 2.2,
    "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.dpi": 300,
    "legend.frameon": False, "legend.fontsize": 6.0,
    "axes.spines.top": False, "axes.spines.right": False,
    "figure.facecolor": "white",
})
GREY = "#cfd4da"; INK = "#1f2933"; CORAL = "#c45c48"
TEAL = "#2a6f6a"; SLATE = "#4a5568"; SAND = "#d4a373"
NAVY = "#1b3a4b"; OLIVE = "#6b7f4a"; INDIGO = "#3d5a80"
CLIM_COLS = {"Tropical": "#c45c48", "Subtropical": "#d4a373",
             "Temperate": "#2a6f6a", "Boreal": "#3d5a80"}
CHEM_COLS = ["#f7f1ea", "#e8d5c4", "#d4a373", "#c45c48", "#8b3a2a", "#4a1f18"]
MIC_COLS = ["#eef4f2", "#b7d0c8", "#5b9a8c", "#2a6f6a", "#1b3a4b", "#0d1f2a"]
# bivariate 2x2 chem×mic (low/high)
BI_COLS = {
    (0, 0): "#f4f1ea",  # both low
    (1, 0): "#d4a373",  # chem high
    (0, 1): "#5b9a8c",  # mic high
    (1, 1): "#5c3a2e",  # both high (dual-hit intensity)
}

NUM = json.loads((OUT / "numbers_v03.json").read_text())
CT = json.loads((OUT / "country_dualhit_top15_v08.json").read_text())
EXP = json.loads((OUT / "experiment_results_v09.json").read_text())
GAP = json.loads((OUT / "gap_fill_results_v10.json").read_text())

mask = np.load(SG / "out/v4/mask.npy")
H, W = mask.shape
maps = np.load(OUT / "maps_v02_ssp585.npz")
geo = np.load(ROOT / "data_aligned/cell_geo_meta.npz")
pts = np.load(OUT / "points_v08_bundle.npz")
cd = NUM["covariate_diagnostics_v03"]
h = NUM["headline_SSP585_crop_x_acid"]
SSPs = ["126", "245", "370", "585"]
SSP_LBL = {"126": "SSP1-2.6", "245": "SSP2-4.5", "370": "SSP3-7.0", "585": "SSP5-8.5"}

cue = maps["cue"].astype(np.float64)
ph = maps["ph"].astype(np.float64)
dph = maps["dph"].astype(np.float64)
dsoc = maps["dsoc_mic"].astype(np.float64)
micl = np.where(np.isfinite(dsoc), -dsoc, np.nan)
chem = maps["chem_sic_loss_0_30"].astype(np.float64)
hl = maps["headline"].astype(bool)
dual = maps["dual"].astype(bool)
dMA = maps["dMA"].astype(np.float64)
area = maps["area"].astype(np.float64)
lat_band = geo["lat_band"]
lat = geo["lat"]; lon = geo["lon"]
rng = np.random.default_rng(42)


def to2d(v):
    a = np.full((H, W), np.nan, np.float32)
    a[mask] = np.asarray(v, dtype=np.float32)
    return a


def mapax(fig, rect, extent=None):
    ax = fig.add_axes(rect, projection=ccrs.Robinson())
    ax.set_extent(extent or [-180, 180, -56, 82], ccrs.PlateCarree())
    ax.add_feature(cfeat.LAND.with_scale("110m"), facecolor=GREY, edgecolor="none", zorder=0)
    ax.add_feature(cfeat.OCEAN.with_scale("110m"), facecolor="#e8ecf0", edgecolor="none", zorder=0)
    ax.add_feature(cfeat.COASTLINE.with_scale("110m"), edgecolor="#8a9098", linewidth=0.28, zorder=2)
    try:
        ax.spines["geo"].set_visible(False)
    except Exception:
        pass
    return ax


def classed(ax, v, bins, cols):
    bins = list(bins); cols = list(cols)
    while len(bins) - 1 > len(cols):
        bins.pop(-2)
    while len(cols) > len(bins) - 1:
        cols = cols[: len(bins) - 1]
    cmap = ListedColormap(cols)
    norm = BoundaryNorm(bins, len(cols), clip=True)
    ax.imshow(to2d(v), origin="upper", extent=[-180, 180, -90, 90],
              transform=ccrs.PlateCarree(), cmap=cmap, norm=norm,
              interpolation="nearest", zorder=1)


def cbar(fig, rect, cols, bins, label):
    cax = fig.add_axes(rect)
    for i, col in enumerate(cols):
        cax.add_patch(Rectangle((i, 0), 1, 1, color=col, lw=0))
    cax.set_xlim(0, len(cols)); cax.set_ylim(0, 1); cax.set_yticks([])
    labs = [f"{b:g}" for b in bins[1:-1]]
    cax.set_xticks(np.arange(1, 1 + len(labs)))
    cax.set_xticklabels(labs, fontsize=5.5)
    for s in cax.spines.values():
        s.set_visible(False)
    cax.set_xlabel(label, fontsize=6.5, labelpad=1)


def letter(ax, s, x=0.01, y=0.97):
    ax.text(x, y, s, transform=ax.transAxes, fontsize=9.5, fontweight="bold",
            va="top", ha="left", color=INK,
            bbox=dict(boxstyle="square,pad=0.12", facecolor="white", edgecolor="none", alpha=0.9),
            zorder=10)


def save(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=300, bbox_inches="tight", pad_inches=0.05, facecolor="white")
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight", pad_inches=0.05, facecolor="white")
    plt.close(fig)
    print("saved", name)


print("building v12 logic figures…")

# =============================================================================
# Fig1 — Observational foundation (pH axis for SIC + CUE)
# =============================================================================
fig = plt.figure(figsize=(7.6, 7.2))
w_lon, w_lat = pts["wosis_lon"], pts["wosis_lat"]
w_sic, w_ph = pts["wosis_sic"], pts["wosis_ph"]
pos = np.isfinite(w_sic) & (w_sic > 0) & np.isfinite(w_lon)
idx_pos = np.where(pos)[0]
if len(idx_pos) > 14000:
    idx_pos = rng.choice(idx_pos, 14000, replace=False)

# a: SIC>0 map
ax = mapax(fig, [0.02, 0.52, 0.58, 0.44])
sc = ax.scatter(w_lon[idx_pos], w_lat[idx_pos], c=np.log10(w_sic[idx_pos].clip(1e-3)),
                s=1.5, cmap="YlOrBr", transform=ccrs.PlateCarree(),
                linewidths=0, alpha=0.8, zorder=3, vmin=-1, vmax=2)
letter(ax, "a")
ax.text(0.02, 0.03, f"WoSIS SIC > 0  (n={pos.sum():,})",
        transform=ax.transAxes, fontsize=5.8, color=INK,
        bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.5))
cax = fig.add_axes([0.14, 0.505, 0.34, 0.012])
cb = plt.colorbar(sc, cax=cax, orientation="horizontal")
cb.set_label(r"log$_{10}$ SIC (0–30 cm)", fontsize=5.5); cb.ax.tick_params(labelsize=4.5)

# b: microbial sites map (Tao / Yu / MBC combined)
ax = mapax(fig, [0.62, 0.52, 0.36, 0.44])
ax.scatter(pts["yu_lon"], pts["yu_lat"], s=2.5, c=TEAL, alpha=0.45,
           transform=ccrs.PlateCarree(), zorder=3, linewidths=0, label=f"Yu fungi n={len(pts['yu_lon'])}")
ax.scatter(pts["mb_lon"], pts["mb_lat"], s=8, c=SAND, edgecolors=INK, linewidths=0.2,
           transform=ccrs.PlateCarree(), zorder=4, label=f"Patoine MBC n={len(pts['mb_lon'])}")
t_ok = np.isfinite(pts["tao_cue"])
ax.scatter(pts["tao_lon"][t_ok], pts["tao_lat"][t_ok], s=16, c=CORAL, edgecolors="white",
           linewidths=0.25, transform=ccrs.PlateCarree(), zorder=5,
           label=f"Tao CUE meta n={int(t_ok.sum())}")
ax.legend(loc="lower left", fontsize=5.0, frameon=True, fancybox=False, edgecolor="#ccc",
          markerscale=1.2, handletextpad=0.3, borderpad=0.3)
letter(ax, "b")

# c: pH–SIC boxes
ax = fig.add_axes([0.08, 0.08, 0.40, 0.36])
bins_ph = [3.5, 5, 6, 7, 8, 9.5]
labs = ["<5", "5–6", "6–7", "7–8", "≥8"]
data, ns = [], []
ok = np.isfinite(w_ph) & np.isfinite(w_sic) & (w_sic >= 0)
for i in range(len(bins_ph) - 1):
    sel = ok & (w_ph >= bins_ph[i]) & (w_ph < bins_ph[i + 1])
    data.append(w_sic[sel]); ns.append(int(sel.sum()))
bp = ax.boxplot([np.log10(v.clip(1e-3)) for v in data], patch_artist=True, showfliers=False,
                medianprops=dict(color=INK, lw=0.9), boxprops=dict(lw=0.5, edgecolor=INK),
                whiskerprops=dict(color=INK, lw=0.5), capprops=dict(color=INK, lw=0.5), widths=0.6)
cols_b = ["#b7d0c8", "#5b9a8c", "#d4a373", "#c45c48", "#8b3a2a"]
for patch, c in zip(bp["boxes"], cols_b):
    patch.set_facecolor(c); patch.set_alpha(0.9)
ax.set_xticklabels([f"{lb}\nn={n:,}" for lb, n in zip(labs, ns)], fontsize=5.2)
ax.set_ylabel(r"log$_{10}$ SIC (0–30 cm)"); ax.set_xlabel("Soil pH class")
letter(ax, "c", x=-0.08, y=1.04)

# d: Tao pH–CUE vs Malik prior
ax = fig.add_axes([0.58, 0.08, 0.38, 0.36])
t_ph, t_cue = pts["tao_ph"], pts["tao_cue"]
ok = np.isfinite(t_ph) & np.isfinite(t_cue)
ax.scatter(t_ph[ok], t_cue[ok], s=16, c=CORAL, edgecolors=INK, linewidths=0.25, alpha=0.88, zorder=3)
sl = stats.linregress(t_ph[ok], t_cue[ok])
xs = np.linspace(np.nanpercentile(t_ph[ok], 2), np.nanpercentile(t_ph[ok], 98), 50)
ax.plot(xs, sl.intercept + sl.slope * xs, color=NAVY, lw=1.5, zorder=4, label=f"Site OLS ({sl.slope:+.3f}/pH)")
ax.plot(xs, np.nanmedian(t_cue[ok]) + 0.03 * (xs - np.nanmedian(t_ph[ok])),
        color=TEAL, lw=1.3, ls="--", zorder=4, label="Malik prior (+0.03)")
ax.legend(fontsize=5.2, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
ax.set_xlabel("Site pH"); ax.set_ylabel("Site CUE")
ax.text(0.03, 0.05, f"Tao meta n={ok.sum()}\nr={sl.rvalue:.2f}",
        transform=ax.transAxes, fontsize=5.5, color="#333")
letter(ax, "d", x=-0.08, y=1.04)
save(fig, "Fig1_observation_foundation")

# =============================================================================
# Fig2 — Global dual-hit maps + co-occurrence + insets
# =============================================================================
fig = plt.figure(figsize=(7.6, 8.6))
dph_m = np.where(hl, dph, np.nan)
chem_m = np.where(hl, chem, np.nan)
mic_m = np.where(hl, micl, np.nan)
dual_area = h["masks"]["dual_hit_area_Mkm2"]

# a ΔpH
ax = mapax(fig, [0.02, 0.70, 0.62, 0.26])
classed(ax, dph_m, [-1.2, -0.6, -0.3, -0.1, 0.0], ["#4a1f18", "#c45c48", "#d4a373", "#e8d5c4"])
letter(ax, "a")
ax.text(0.01, 0.03, "ΔpH  ·  cropland ∩ acidifying", transform=ax.transAxes, fontsize=6,
        bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.5))
cbar(fig, [0.12, 0.688, 0.42, 0.010], ["#4a1f18", "#c45c48", "#d4a373", "#e8d5c4"],
     [-1.2, -0.6, -0.3, -0.1, 0.0], "ΔpH")

# b chemical
ax = mapax(fig, [0.02, 0.42, 0.62, 0.26])
classed(ax, chem_m, [0, 0.5, 2, 5, 15, 40, 120], CHEM_COLS)
letter(ax, "b")
ax.text(0.01, 0.03, "Chemical SIC loss 0–30 cm", transform=ax.transAxes, fontsize=6,
        bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.5))
cbar(fig, [0.12, 0.408, 0.42, 0.010], CHEM_COLS, [0, 0.5, 2, 5, 15, 40, 120], "Mg C ha⁻¹")

# c microbial
ax = mapax(fig, [0.02, 0.14, 0.62, 0.26])
classed(ax, mic_m, [0, 0.5, 2, 5, 10, 20, 50], MIC_COLS)
letter(ax, "c")
ax.text(0.01, 0.03, f"Microbial SOC loss  ·  dual-hit ≈ {dual_area:.1f} Mkm²",
        transform=ax.transAxes, fontsize=6,
        bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.5))
cbar(fig, [0.12, 0.128, 0.42, 0.010], MIC_COLS, [0, 0.5, 2, 5, 10, 20, 50], "Mg C ha⁻¹")

# d bivariate co-occurrence on headline
ax = mapax(fig, [0.66, 0.55, 0.32, 0.40])
chem_hi = np.nanpercentile(chem[hl & np.isfinite(chem) & (chem > 0)], 60) if (hl & (chem > 0)).sum() > 100 else 2.0
mic_hi = np.nanpercentile(micl[hl & np.isfinite(micl) & (micl > 0)], 60) if (hl & (micl > 0)).sum() > 100 else 2.0
bi = np.full(len(chem), np.nan)
for i in np.where(hl & np.isfinite(chem) & np.isfinite(micl))[0]:
    ch = 1 if chem[i] >= chem_hi else 0
    mi = 1 if micl[i] >= mic_hi else 0
    bi[i] = ch * 2 + mi  # 0..3
# map codes to colors via discrete
bi_cols = ["#f4f1ea", "#5b9a8c", "#d4a373", "#5c3a2e"]  # low/low, mic, chem, both
classed(ax, bi, [-0.5, 0.5, 1.5, 2.5, 3.5], bi_cols)
letter(ax, "d")
ax.text(0.02, 0.03, "Co-occurrence\n(headline cells)", transform=ax.transAxes, fontsize=5.5,
        bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.2))
# legend mini
leg_ax = fig.add_axes([0.68, 0.50, 0.28, 0.045])
leg_ax.set_xlim(0, 4); leg_ax.set_ylim(0, 1); leg_ax.axis("off")
labels_bi = ["Both low", "Mic high", "Chem high", "Both high"]
for i, (c, lb) in enumerate(zip(bi_cols, labels_bi)):
    leg_ax.add_patch(Rectangle((i, 0.2), 0.7, 0.6, color=c, lw=0.3, ec=INK))
    leg_ax.text(i + 0.35, -0.15, lb, ha="center", va="top", fontsize=4.5)

# e insets India + N China
dual_int = np.where(dual, micl + chem, np.nan)
for i, (name, extent, lab) in enumerate([
    ("India", [66, 92, 6, 36], "e"),
    ("N. China", [108, 124, 32, 42], "f"),
]):
    ax = mapax(fig, [0.66, 0.06 + (1 - i) * 0.21, 0.32, 0.20], extent=extent)
    classed(ax, dual_int, [0, 2, 5, 12, 30, 80], ["#f4f1ea", "#d4a373", "#c45c48", "#2a6f6a", "#1b3a4b"])
    letter(ax, lab)
    ax.text(0.03, 0.04, name, transform=ax.transAxes, fontsize=6.5, fontweight="bold",
            bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.2))
cbar(fig, [0.70, 0.02, 0.24, 0.010], ["#f4f1ea", "#d4a373", "#c45c48", "#2a6f6a", "#1b3a4b"],
     [0, 2, 5, 12, 30, 80], "Dual intensity")
save(fig, "Fig2_global_dualhit")

# =============================================================================
# Fig3 — Path weights / mask / sensitivity (no country ranks)
# =============================================================================
fig = plt.figure(figsize=(7.6, 7.2))

# a slope tension
ax = fig.add_axes([0.10, 0.70, 0.38, 0.24])
labels = ["Malik\nprior", "Tao meta\nsites", "Grid partial\n(cropland)", "HGB local\n(cropland)"]
vals = [0.03, -0.0817, cd["CUE"]["cropland"]["multivariate"]["partial_pH_slope"],
        cd["CUE"]["cropland"]["hgb_partial"]["local_slope_5.7_6.7"]]
cols = [TEAL, CORAL, SAND, SLATE]
ax.barh(range(len(vals)), vals, color=cols, edgecolor=INK, lw=0.4, height=0.65)
ax.axvline(0, color=INK, lw=0.5)
ax.set_yticks(range(len(vals))); ax.set_yticklabels(labels, fontsize=6)
ax.set_xlabel("CUE per pH unit")
ax.set_xlim(-0.095, 0.048)
for i, v in enumerate(vals):
    ax.text(0.045, i, f"{v:+.3f}", va="center", ha="right", fontsize=5.8, color=INK)
letter(ax, "a", x=-0.10, y=1.08)

# b ε×slope heatmap
ax = fig.add_axes([0.58, 0.70, 0.34, 0.24])
slopes = [0.015, 0.03, 0.05]
epss = [0.5, 1.004885766552873, 1.5]
grid = NUM["by_SSP"]["585"]["sensitivity_grid"]
key_map = {
    (0.015, 0.5): "low_eps_low", (0.015, 1.004885766552873): "low_eps_mid", (0.015, 1.5): "low_eps_high",
    (0.03, 0.5): "mid_eps_low", (0.03, 1.004885766552873): "mid_eps_mid", (0.03, 1.5): "mid_eps_high",
    (0.05, 0.5): "high_eps_low", (0.05, 1.004885766552873): "high_eps_mid", (0.05, 1.5): "high_eps_high",
}
mat = np.zeros((3, 3))
for i, s in enumerate(slopes):
    for j, e in enumerate(epss):
        mat[i, j] = grid[key_map[(s, e)]]["headline_microbial_dSOC_Pg"]
im = ax.imshow(mat, cmap="RdYlBu", aspect="auto", vmin=-5.5, vmax=0)
for i in range(3):
    for j in range(3):
        ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center", fontsize=7,
                color="white" if mat[i, j] < -2.5 else INK)
ax.set_xticks(range(3)); ax.set_xticklabels(["ε=0.5", "ε≈1.0", "ε=1.5"], fontsize=6)
ax.set_yticks(range(3)); ax.set_yticklabels(["slope 0.015", "0.03 (mid)", "0.05"], fontsize=6)
letter(ax, "b", x=-0.08, y=1.08)
cax = fig.add_axes([0.935, 0.70, 0.015, 0.24]); plt.colorbar(im, cax=cax)

# c mask contrast
ax = fig.add_axes([0.10, 0.38, 0.38, 0.24])
si = NUM["by_SSP"]["585"]["SI_contrast"]
mvals = [si["all_land_microbial_dSOC_Pg"], si["crop_only_microbial_dSOC_Pg"],
         si["acid_only_microbial_dSOC_Pg"], h["microbial_dSOC_0_30_Pg_central"]]
mlabs = ["All land", "Crop only", "Acid only", "Headline\ncrop∩acid"]
mcols = [SAND, "#a98467", CORAL, TEAL]
ax.bar(range(4), mvals, color=mcols, edgecolor=INK, lw=0.4, width=0.7)
ax.axhline(0, color=INK, lw=0.5)
ax.set_xticks(range(4)); ax.set_xticklabels(mlabs, fontsize=5.8)
ax.set_ylabel("Microbial ΔSOC (Pg)")
for i, v in enumerate(mvals):
    ax.text(i, v + (1.2 if v >= 0 else -1.2), f"{v:+.1f}", ha="center",
            va="bottom" if v >= 0 else "top", fontsize=5.8)
letter(ax, "c", x=-0.10, y=1.08)

# d SSP path totals
ax = fig.add_axes([0.58, 0.38, 0.36, 0.24])
x = np.arange(len(SSPs))
mic_loss = [-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_central"] for s in SSPs]
chem_c = [NUM["by_SSP"][s]["headline_crop_x_acid"]["chemical_SIC_loss_0_30_Pg"] for s in SSPs]
ylo = [mic_loss[i] - (-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_high"]) for i, s in enumerate(SSPs)]
yhi = [(-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_low"]) - mic_loss[i] for i, s in enumerate(SSPs)]
w = 0.36
ax.bar(x - w/2, mic_loss, width=w, color=TEAL, edgecolor=INK, lw=0.3, label="Microbial SOC")
ax.bar(x + w/2, chem_c, width=w, color=CORAL, edgecolor=INK, lw=0.3, label="Chemical SIC")
ax.errorbar(x - w/2, mic_loss, yerr=[ylo, yhi], fmt="none", ecolor=NAVY, capsize=2, lw=0.8)
ax.set_xticks(x); ax.set_xticklabels([SSP_LBL[s] for s in SSPs], fontsize=6)
ax.set_ylabel("Topsoil path total (Pg C, loss>0)")
ax.legend(fontsize=5.5, loc="upper left", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "d", x=-0.08, y=1.08)

# e LOO
ax = fig.add_axes([0.10, 0.06, 0.38, 0.24])
loo = GAP["leave_one_covariate_partial_pH_CUE"]
labs = ["Full\n(MAT+MAP+SOC)", "Drop MAT", "Drop MAP", "Drop SOC"]
vs = [r["partial_pH_slope"] for r in loo]
ax.barh(range(len(vs)), vs, color=[TEAL, SAND, CORAL, OLIVE], edgecolor=INK, lw=0.35, height=0.62)
ax.axvline(0, color=INK, lw=0.5)
ax.axvline(0.03, color=TEAL, lw=0.8, ls="--")
ax.set_yticks(range(len(labs))); ax.set_yticklabels(labs, fontsize=5.8)
ax.set_xlabel("Partial pH–CUE slope (cropland)")
ax.set_xlim(-0.025, 0.038)
for i, v in enumerate(vs):
    ax.text(0.034, i, f"{v:+.4f}", va="center", ha="right", fontsize=5.5, color=INK)
letter(ax, "e", x=-0.10, y=1.08)

# f counterfactual
ax = fig.add_axes([0.58, 0.06, 0.36, 0.24])
cf = EXP["counterfactual_diagnostic_mic_Pg"]
cf_labs = ["Locked mid\nprior", "Tao site\nslope (diag.)", "Cropland\npartial (diag.)"]
cf_vals = [cf["locked_headline_mid_prior_Pg"], cf["naive_site_rescaled_Pg"], cf["naive_partial_rescaled_Pg"]]
cf_cols = [TEAL, CORAL, SAND]
ax.bar(range(3), cf_vals, color=cf_cols, edgecolor=INK, lw=0.35, width=0.65)
ax.axhline(0, color=INK, lw=0.5)
ax.set_xticks(range(3)); ax.set_xticklabels(cf_labs, fontsize=5.8)
ax.set_ylabel("Microbial ΔSOC (Pg)")
ymin = min(cf_vals) - 1.2; ymax = max(cf_vals) + 1.0
ax.set_ylim(ymin, ymax)
for i, v in enumerate(cf_vals):
    ax.text(i, v + (0.18 if v >= 0 else -0.18), f"{v:+.2f}", ha="center",
            va="bottom" if v >= 0 else "top", fontsize=6)
letter(ax, "f", x=-0.08, y=1.08)
save(fig, "Fig3_path_weights")

# =============================================================================
# Fig4 — Countries + depth ledger + climate split (no hexbin; ranks in legend)
# =============================================================================
fig = plt.figure(figsize=(7.6, 6.8))
top10 = CT["top15_dual"][:10]
ax = fig.add_axes([0.20, 0.48, 0.52, 0.46])
names = [r["name"] for r in top10][::-1]
chem_b = [r["chem_loss_Pg"] for r in top10][::-1]
mic_b = [r["mic_loss_Pg"] for r in top10][::-1]
areas = [r["area_Mkm2"] for r in top10][::-1]
yy = np.arange(len(names))
ax.barh(yy + 0.18, chem_b, 0.34, color=CORAL, edgecolor=INK, lw=0.3, label="Chemical SIC")
ax.barh(yy - 0.18, mic_b, 0.34, color=TEAL, edgecolor=INK, lw=0.3, label="Microbial SOC")
ax.set_yticks(yy); ax.set_yticklabels(names, fontsize=6.5)
ax.set_xlabel("Pg C on dual-hit cells (SSP5-8.5)")
ax.legend(fontsize=5.8, loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
xmax = max(max(chem_b), max(mic_b)) * 1.55
ax.set_xlim(0, xmax)
for y, a, c, m in zip(yy, areas, chem_b, mic_b):
    ax.text(max(c, m) + 0.015, y, f"{a:.2f} Mkm²", va="center", fontsize=5.0, color=SLATE)
letter(ax, "a", x=-0.16, y=1.02)

# b depth ledger
ax = fig.add_axes([0.78, 0.48, 0.18, 0.46])
dual_mic = -h["dual_hit_microbial_dSOC_Pg"]
dual_chem = h["dual_hit_chemical_SIC_loss_0_30_Pg"]
cats = ["Dual\nmic", "Dual\nchem", "Chem\n0–30", "Chem\n0–200"]
vals = [dual_mic, dual_chem, h["chemical_SIC_loss_0_30_Pg"], h["chemical_SIC_loss_0_200_Pg"]]
cols_b = [TEAL, CORAL, "#e8a87c", "#8b3a2a"]
ax.bar(range(4), vals, color=cols_b, edgecolor=INK, lw=0.3, width=0.72)
ax.set_xticks(range(4)); ax.set_xticklabels(cats, fontsize=5.0)
ax.set_ylabel("Pg C")
for i, v in enumerate(vals):
    ax.text(i, v + 0.08, f"{v:.2f}", ha="center", va="bottom", fontsize=5.2)
letter(ax, "b", x=-0.15, y=1.02)

# c climate × country
ax = fig.add_axes([0.10, 0.08, 0.38, 0.30])
bands = ["Tropical", "Subtropical", "Temperate"]
bcols = [CLIM_COLS[b] for b in bands]
for j, code in enumerate(("IND", "CHN")):
    mic_stack = [next(r["mic_loss_Pg"] for r in GAP["climate_x_country_dualhit"][code] if r["band"] == b) for b in bands]
    bottom = 0
    for k, (b, v) in enumerate(zip(bands, mic_stack)):
        ax.bar(j, v, width=0.55, bottom=bottom, color=bcols[k], edgecolor=INK, lw=0.3,
               label=b if j == 0 else None)
        bottom += v
ax.set_xticks([0, 1]); ax.set_xticklabels(["India (#1)", "China (#2)"])
ax.set_ylabel("Microbial loss (Pg) by climate")
ax.legend(fontsize=5.2, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "c", x=-0.10, y=1.05)

# d SSP India/China totals (rank stable — legend only)
ax = fig.add_axes([0.58, 0.08, 0.38, 0.30])
ssp_keys = SSPs
ind_tot = [GAP["ssp_country_top10"][s]["India"]["total_loss_Pg"] for s in ssp_keys]
chn_tot = [GAP["ssp_country_top10"][s]["China"]["total_loss_Pg"] for s in ssp_keys]
xx = np.arange(len(ssp_keys))
ax.bar(xx - 0.18, ind_tot, 0.34, color=CORAL, edgecolor=INK, lw=0.3, label="India (rank #1)")
ax.bar(xx + 0.18, chn_tot, 0.34, color=TEAL, edgecolor=INK, lw=0.3, label="China (rank #2)")
ax.set_xticks(xx); ax.set_xticklabels([SSP_LBL[s] for s in ssp_keys], fontsize=5.8)
ax.set_ylabel("Dual-hit total loss (Pg)")
ax.legend(fontsize=5.5, loc="upper left", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "d", x=-0.10, y=1.05)
save(fig, "Fig4_countries_budgets")

# =============================================================================
# Fig5 — Robustness / observational tests (no mask totals / no ε heatmap)
# =============================================================================
fig = plt.figure(figsize=(7.6, 7.0))

# a forest
ax = fig.add_axes([0.30, 0.58, 0.62, 0.36])
forest = []
for key, lab in [
    ("all_sites", "All Tao sites"),
    ("China_broad", "China region sites"),
    ("fr_gt_0.3", "Crop fr>0.3 sites"),
    ("fr_le_0.3", "Crop fr≤0.3 sites"),
    ("cropland_Nin_ge_median", "High Nin sites"),
    ("cropland_Nin_lt_median", "Low Nin sites"),
]:
    r = EXP["tao_pH_CUE_strata"].get(key)
    if r and r.get("slope") is not None:
        forest.append((lab, r["slope"], r.get("ci95")))
for key, lab in [
    ("ISO_IND_dualhit_pH_CUE", "India dual-hit grid"),
    ("ISO_CHN_dualhit_pH_CUE", "China dual-hit grid"),
    ("India_box_dualhit_pH_CUE", "India-box dual grid"),
    ("NChina_box_dualhit_pH_CUE", "N.China-box dual grid"),
]:
    r = EXP["grid_regional_diagnostics"].get(key)
    if isinstance(r, dict) and r.get("slope") is not None:
        forest.append((lab, r["slope"], r.get("ci95")))
forest.append(("Malik prior", 0.03, None))
forest = forest[::-1]
yy = np.arange(len(forest))
for i, (lab, slp, ci) in enumerate(forest):
    col = TEAL if "Malik" in lab else (CORAL if "site" in lab.lower() or "Tao" in lab or "Crop" in lab or "Nin" in lab or "China region" in lab else OLIVE)
    ax.scatter([slp], [i], s=36, c=col, zorder=3, edgecolors=INK, linewidths=0.3)
    if ci:
        ax.plot(ci, [i, i], color=col, lw=1.4, zorder=2)
ax.axvline(0, color=INK, lw=0.5)
ax.set_yticks(yy); ax.set_yticklabels([f[0] for f in forest], fontsize=5.8)
ax.set_xlabel("pH–CUE slope")
letter(ax, "a", x=-0.38, y=1.04)

# b fr threshold
ax = fig.add_axes([0.10, 0.10, 0.38, 0.36])
frs = GAP["fr_threshold_sensitivity"]
xs = [r["fr_gt"] for r in frs]
mic = [-r["mic_dSOC_Pg"] for r in frs]
chm = [r["chem_SIC_0_30_Pg"] for r in frs]
ax.plot(xs, mic, "-o", color=TEAL, lw=1.5, ms=5.5, label="Microbial |ΔSOC|")
ax.plot(xs, chm, "-s", color=CORAL, lw=1.5, ms=5.5, label="Chemical SIC loss")
ax.axvline(0.01, color="#aaa", lw=0.7, ls="--")
ax.set_xlabel("Cropland fraction threshold")
ax.set_ylabel("Headline path total (Pg, loss>0)")
ax.legend(fontsize=5.5, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "b", x=-0.10, y=1.05)

# c WoSIS–Tao match
ax = fig.add_axes([0.58, 0.10, 0.36, 0.36])
wm = EXP["wosis_microbial_nearest_match"]["tao_wosis"]
frac_m = wm.get("frac_SIC_gt0", 0.52)
# display WoSIS SIC>0 among finite SIC
w_sic = pts["wosis_sic"]
frac_w = float(np.nansum(w_sic > 0) / np.nansum(np.isfinite(w_sic) & (w_sic >= 0)))
slope_m = wm["pH_CUE_on_matched"]["slope"]
n_m = wm["n_matched"]
ax.bar([0, 1], [frac_w, frac_m], color=[SAND, TEAL], edgecolor=INK, lw=0.35, width=0.55)
ax.set_xticks([0, 1]); ax.set_xticklabels(["WoSIS display\nSIC>0 frac", "Tao–WoSIS\nmatches ≤0.5°"], fontsize=5.5)
ax.set_ylabel("Fraction SIC > 0")
ax.set_ylim(0, max(frac_w, frac_m) * 1.35)
ax.text(0.5, -0.22, f"Matched pH–CUE slope = {slope_m:+.3f} (n = {n_m})",
        transform=ax.transAxes, ha="center", va="top", fontsize=5.8, color=INK)
letter(ax, "c", x=-0.10, y=1.05)
save(fig, "Fig5_robustness")

# =============================================================================
# SI figures (compressed S1–S8)
# =============================================================================
# S1 microbial sites + fungi/MBC scatter
fig = plt.figure(figsize=(7.4, 7.0))
ax = mapax(fig, [0.02, 0.52, 0.96, 0.44])
classed(ax, cue, [0.1, 0.2, 0.25, 0.3, 0.35, 0.4, 0.55],
        ["#f4f1ea", "#e8d5c4", "#c9b06a", "#7a9e7e", "#2a6f6a", "#1b3a4b"])
ax.scatter(pts["yu_lon"], pts["yu_lat"], s=2.5, c=TEAL, alpha=0.45,
           transform=ccrs.PlateCarree(), zorder=3, linewidths=0, label=f"Yu fungi (n={len(pts['yu_lon'])})")
ax.scatter(pts["mb_lon"], pts["mb_lat"], s=9, c=SAND, edgecolors=INK, linewidths=0.2,
           transform=ccrs.PlateCarree(), zorder=4, label=f"Patoine MBC (n={len(pts['mb_lon'])})")
ax.scatter(pts["tao_lon"][t_ok], pts["tao_lat"][t_ok], s=16, c=CORAL, edgecolors="white",
           linewidths=0.25, transform=ccrs.PlateCarree(), zorder=5, label=f"Tao CUE (n={int(t_ok.sum())})")
ax.legend(loc="lower left", fontsize=5.5, frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "a")
cbar(fig, [0.22, 0.50, 0.56, 0.012],
     ["#f4f1ea", "#e8d5c4", "#c9b06a", "#7a9e7e", "#2a6f6a", "#1b3a4b"],
     [0.1, 0.2, 0.25, 0.3, 0.35, 0.4, 0.55], "Gridded CUE (Tao product)")

ax = fig.add_axes([0.08, 0.08, 0.38, 0.34])
y_ph, y_fung = pts["yu_ph"], pts["yu_fung"]
ok = np.isfinite(y_ph) & np.isfinite(y_fung)
hb = ax.hexbin(y_ph[ok], y_fung[ok], gridsize=40, cmap="cividis", mincnt=1, linewidths=0, rasterized=True)
sl = stats.linregress(y_ph[ok], y_fung[ok])
xs = np.linspace(np.nanpercentile(y_ph[ok], 2), np.nanpercentile(y_ph[ok], 98), 40)
ax.plot(xs, sl.intercept + sl.slope * xs, color=CORAL, lw=1.2)
ax.set_xlabel("pH (10′ at site)"); ax.set_ylabel("Fungal proportion")
ax.text(0.97, 0.04, f"n={ok.sum()}\nslope={sl.slope:+.4f}", transform=ax.transAxes,
        ha="right", va="bottom", fontsize=5.5, color="white",
        bbox=dict(fc="#222", ec="none", alpha=0.7, pad=2))
letter(ax, "b", x=-0.08, y=1.05)

ax = fig.add_axes([0.58, 0.08, 0.36, 0.34])
m_ph, m_mbc = pts["mb_ph"], pts["mb_mbc"]
ok = np.isfinite(m_ph) & np.isfinite(m_mbc) & (m_mbc > 0)
ax.scatter(m_ph[ok], np.log10(m_mbc[ok]), s=12, c=TEAL, edgecolors="white", linewidths=0.2, alpha=0.8)
sl = stats.linregress(m_ph[ok], np.log10(m_mbc[ok]))
xs = np.linspace(np.nanpercentile(m_ph[ok], 2), np.nanpercentile(m_ph[ok], 98), 40)
ax.plot(xs, sl.intercept + sl.slope * xs, color=CORAL, lw=1.3)
ax.set_xlabel("pH (10′ at site)"); ax.set_ylabel(r"log$_{10}$ MBC")
ax.text(0.03, 0.97, f"n={ok.sum()}\nslope={sl.slope:+.3f}", transform=ax.transAxes, va="top", fontsize=5.5,
        bbox=dict(fc="white", ec="none", alpha=0.8, pad=2))
letter(ax, "c", x=-0.08, y=1.05)
save(fig, "FigS01_microbial_sites_traits")

# S2 HGB + MAOC
fig = plt.figure(figsize=(7.4, 3.6))
ax = fig.add_axes([0.08, 0.16, 0.38, 0.72])
hg = cd["CUE"]["cropland"]["hgb_partial"]
ax.plot(hg["grid_pH"], hg["pred"], color=TEAL, lw=1.6)
ax.fill_between(hg["grid_pH"], np.array(hg["pred"]) - np.array(hg.get("pred_se", [0]*len(hg["pred"]))),
                np.array(hg["pred"]) + np.array(hg.get("pred_se", [0]*len(hg["pred"]))),
                color=TEAL, alpha=0.15)
ax.axhline(0, color="#aaa", lw=0.4, ls="--")
ax.set_xlabel("pH"); ax.set_ylabel("HGB partial CUE response")
ax.set_ylim(min(hg["pred"]) - 0.01, max(hg["pred"]) + 0.015)
letter(ax, "a", x=-0.08, y=1.05)

ax = fig.add_axes([0.56, 0.16, 0.38, 0.72])
ok = hl & np.isfinite(maps["dcue"]) & np.isfinite(dMA)
idx = np.where(ok)[0]
if len(idx) > 30000:
    idx = rng.choice(idx, 30000, replace=False)
ax.scatter(maps["dcue"][idx], dMA[idx], s=2, c=SLATE, alpha=0.25, linewidths=0, rasterized=True)
rho = float(stats.spearmanr(maps["dcue"][idx], dMA[idx]).correlation)
ax.axhline(0, color="#aaa", lw=0.4); ax.axvline(0, color="#aaa", lw=0.4)
ax.set_xlabel("ΔCUE (mid prior)"); ax.set_ylabel("Parent ΔMAOC")
ax.text(0.03, 0.97, f"Spearman ρ={rho:.2f}", transform=ax.transAxes, va="top", fontsize=6)
letter(ax, "b", x=-0.08, y=1.05)
save(fig, "FigS02_HGB_MAOC")

# S3 fraction ledger
fig = plt.figure(figsize=(7.0, 3.4))
ax = fig.add_axes([0.12, 0.18, 0.78, 0.68])
items = [
    ("Headline mic\nΔSOC", h["microbial_dSOC_0_30_Pg_central"], TEAL),
    ("Headline chem\n0–30", h["chemical_SIC_loss_0_30_Pg"], CORAL),
    ("Headline chem\n0–200", h["chemical_SIC_loss_0_200_Pg"], "#8b3a2a"),
    ("Parent ΔMAOC\n(headline)", h.get("parent_dMAOC_Pg", 0), SAND),
    ("Parent ΔPOC\n(headline)", h.get("parent_dPOC_Pg", 0), OLIVE),
]
ax.bar(range(len(items)), [v for _, v, _ in items], color=[c for _, _, c in items], edgecolor=INK, lw=0.35)
ax.axhline(0, color=INK, lw=0.5)
ax.set_xticks(range(len(items))); ax.set_xticklabels([lb for lb, _, _ in items], fontsize=6)
ax.set_ylabel("Pg C")
ax.text(0.02, 0.95, "Parent ΔMAOC/ΔPOC are mixed climate+edaphic; not N-only attribution",
        transform=ax.transAxes, fontsize=5.5, va="top", color=SLATE)
letter(ax, "a", x=-0.08, y=1.08)
save(fig, "FigS03_fraction_ledger")

# S4 necromass gap (data bars, not flowchart)
fig = plt.figure(figsize=(6.8, 3.2))
ax = fig.add_axes([0.28, 0.18, 0.62, 0.68])
rows = [
    ("Fu 2025 FNC vs pH", +1, "opposite"),
    ("Fu 2025 BNC vs pH", +1, "opposite"),
    ("Global necromass raster", 0, "unavailable"),
    ("Headline necromass Pg", 0, "not invented"),
]
yy = np.arange(len(rows))
cols = []
for i, (lab, sign, tag) in enumerate(rows):
    col = CORAL if sign > 0 else GREY
    ax.barh(i, 1 if sign else 0.35, color=col, edgecolor=INK, lw=0.35, height=0.55)
    ax.text(1.08 if sign else 0.42, i, tag, va="center", fontsize=6, color=SLATE)
cols
ax.set_yticks(yy); ax.set_yticklabels([r[0] for r in rows], fontsize=6.5)
ax.set_xlim(0, 1.55); ax.set_xlabel("Signed literature support (acidification → necromass loss)")
ax.set_xticks([0, 1]); ax.set_xticklabels(["absent / opposite", "supports loss"])
letter(ax, "a", x=-0.35, y=1.08)
save(fig, "FigS04_necromass_gap")

# S5 country top15
fig = plt.figure(figsize=(7.0, 6.2))
ax = fig.add_axes([0.22, 0.08, 0.68, 0.86])
top15 = CT["top15_dual"]
names = [r["name"] for r in top15][::-1]
chem_b = [r["chem_loss_Pg"] for r in top15][::-1]
mic_b = [r["mic_loss_Pg"] for r in top15][::-1]
areas = [r["area_Mkm2"] for r in top15][::-1]
yy = np.arange(len(names))
ax.barh(yy + 0.18, chem_b, 0.34, color=CORAL, edgecolor=INK, lw=0.3, label="Chemical SIC")
ax.barh(yy - 0.18, mic_b, 0.34, color=TEAL, edgecolor=INK, lw=0.3, label="Microbial SOC")
ax.set_yticks(yy); ax.set_yticklabels(names, fontsize=6.5)
ax.set_xlabel("Pg C on dual-hit cells (SSP5-8.5)")
ax.legend(fontsize=6, loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
xmax = max(max(chem_b), max(mic_b)) * 1.55
ax.set_xlim(0, xmax)
for y, a, c, m in zip(yy, areas, chem_b, mic_b):
    ax.text(max(c, m) + 0.012, y, f"{a:.2f} Mkm²", va="center", fontsize=5.0, color=SLATE)
letter(ax, "a", x=-0.18, y=1.01)
save(fig, "FigS05_country_top15")

# S6 hexbin chem vs mic (moved from old Fig4e)
fig = plt.figure(figsize=(5.8, 5.0))
ax = fig.add_axes([0.14, 0.12, 0.72, 0.78])
ok = dual & np.isfinite(micl) & np.isfinite(chem) & (micl > 0) & (chem > 0)
idx = np.where(ok)[0]
if len(idx) > 40000:
    idx = rng.choice(idx, 40000, replace=False)
hb = ax.hexbin(chem[idx], micl[idx], gridsize=40, cmap="magma", mincnt=1, linewidths=0, rasterized=True, bins="log")
boxes = {
    "IN": ([68, 90], [8, 35], "India", "o"),
    "NC": ([110, 122], [32, 41], "N.China", "s"),
    "EU": ([-10, 40], [36, 60], "Europe", "^"),
}
for key, (lonb, latb, lab, mk) in boxes.items():
    sel = ok & (lon >= lonb[0]) & (lon <= lonb[1]) & (lat >= latb[0]) & (lat <= latb[1])
    if sel.sum() < 20:
        continue
    ax.scatter(np.nanmean(chem[sel]), np.nanmean(micl[sel]), s=60, marker=mk,
               facecolors="white", edgecolors="cyan", linewidths=1.2, zorder=6, label=lab)
ax.set_xlabel("Chemical SIC loss (Mg C ha⁻¹)"); ax.set_ylabel("Microbial SOC loss (Mg C ha⁻¹)")
ax.legend(fontsize=6, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "a", x=-0.10, y=1.02)
cax = fig.add_axes([0.88, 0.12, 0.025, 0.78]); plt.colorbar(hb, cax=cax, label="log₁₀ count")
save(fig, "FigS06_chem_mic_hexbin")

# S7 intensity + counterfactual note (compact)
fig = plt.figure(figsize=(7.2, 3.6))
ax = fig.add_axes([0.10, 0.16, 0.38, 0.70])
# use EXP intensity if present
inten = EXP.get("intensity_stratified") or EXP.get("nin_intensity") or {}
# fallback: show fr splits already in forest narrative as bars of grid slopes
keys = [
    ("ISO_IND_dualhit_pH_CUE", "India dual"),
    ("ISO_CHN_dualhit_pH_CUE", "China dual"),
    ("India_box_dualhit_pH_CUE", "India box"),
    ("NChina_box_dualhit_pH_CUE", "N.China box"),
]
labs, vs = [], []
for k, lb in keys:
    r = EXP["grid_regional_diagnostics"].get(k)
    if isinstance(r, dict) and r.get("slope") is not None:
        labs.append(lb); vs.append(r["slope"])
ax.barh(range(len(vs)), vs, color=TEAL, edgecolor=INK, lw=0.35, height=0.6)
ax.axvline(0, color=INK, lw=0.5); ax.axvline(0.03, color=CORAL, lw=0.8, ls="--", label="Malik +0.03")
ax.set_yticks(range(len(labs))); ax.set_yticklabels(labs, fontsize=6)
ax.set_xlabel("Grid pH–CUE slope on dual-hit cells")
ax.legend(fontsize=5.5, loc="lower right")
letter(ax, "a", x=-0.10, y=1.05)

ax = fig.add_axes([0.58, 0.16, 0.36, 0.70])
cf = EXP["counterfactual_diagnostic_mic_Pg"]
ax.bar([0, 1, 2],
       [cf["locked_headline_mid_prior_Pg"], cf["naive_site_rescaled_Pg"], cf["naive_partial_rescaled_Pg"]],
       color=[TEAL, CORAL, SAND], edgecolor=INK, lw=0.35, width=0.65)
ax.axhline(0, color=INK, lw=0.5)
ax.set_xticks([0, 1, 2]); ax.set_xticklabels(["Locked\nprior", "Site slope\n(diag.)", "Partial\n(diag.)"], fontsize=5.8)
ax.set_ylabel("Microbial ΔSOC (Pg)")
letter(ax, "b", x=-0.10, y=1.05)
save(fig, "FigS07_regional_counterfactual")

# S8 gap-fill sensitivity panel (SSP top5 + fr already in main; show ε×slope again for SI table companion)
fig = plt.figure(figsize=(7.2, 4.0))
ax = fig.add_axes([0.10, 0.15, 0.38, 0.72])
# SSP top5 microbial for 585
top = GAP["ssp_country_top10"]["585"]["top10"][:5]
names = [r["name"] for r in top][::-1]
tots = [r["total_loss_Pg"] for r in top][::-1]
ax.barh(range(len(names)), tots, color=TEAL, edgecolor=INK, lw=0.35, height=0.65)
ax.set_yticks(range(len(names))); ax.set_yticklabels(names, fontsize=6.5)
ax.set_xlabel("Dual-hit total loss (Pg), SSP5-8.5")
letter(ax, "a", x=-0.12, y=1.05)

ax = fig.add_axes([0.58, 0.15, 0.36, 0.72])
mat = np.zeros((3, 3))
for i, s in enumerate(slopes):
    for j, e in enumerate(epss):
        mat[i, j] = grid[key_map[(s, e)]]["headline_microbial_dSOC_Pg"]
im = ax.imshow(mat, cmap="RdYlBu", aspect="auto", vmin=-5.5, vmax=0)
for i in range(3):
    for j in range(3):
        ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center", fontsize=7,
                color="white" if mat[i, j] < -2.5 else INK)
ax.set_xticks(range(3)); ax.set_xticklabels(["ε=0.5", "ε≈1.0", "ε=1.5"], fontsize=6)
ax.set_yticks(range(3)); ax.set_yticklabels(["0.015", "0.03", "0.05"], fontsize=6)
ax.set_ylabel("Malik slope")
letter(ax, "b", x=-0.10, y=1.05)
save(fig, "FigS08_gap_fill_sensitivity")

# Also keep Ext aliases for word builder compatibility
import shutil
aliases = {
    "FigS01_microbial_sites_traits": "ExtFig1_microbial_site_map",
    "FigS02_HGB_MAOC": "ExtFig2_HGB_MAOC",
    "FigS03_fraction_ledger": "ExtFig3_fraction_ledger",
    "FigS04_necromass_gap": "ExtFig4_gap_fill_sensitivity",  # name kept for legacy refs; content is necromass
    "FigS05_country_top15": "ExtFig5_country_top15",
}
for src, dst in aliases.items():
    for ext in (".png", ".pdf"):
        s = FIG / f"{src}{ext}"
        if s.exists():
            shutil.copy2(s, FIG / f"{dst}{ext}")

meta = {
    "version": "v12_logic",
    "fig_dir": str(FIG),
    "numbers": "numbers_v03.json locked",
    "main_figures": [
        "Fig1_observation_foundation",
        "Fig2_global_dualhit",
        "Fig3_path_weights",
        "Fig4_countries_budgets",
        "Fig5_robustness",
    ],
    "si_figures": [
        "FigS01_microbial_sites_traits",
        "FigS02_HGB_MAOC",
        "FigS03_fraction_ledger",
        "FigS04_necromass_gap",
        "FigS05_country_top15",
        "FigS06_chem_mic_hexbin",
        "FigS07_regional_counterfactual",
        "FigS08_gap_fill_sensitivity",
    ],
    "logic": "observe → global dual-hit → path weights → countries → robustness",
}
(OUT / "v12_figure_meta.json").write_text(json.dumps(meta, indent=2))
print("DONE v12", meta["main_figures"])
