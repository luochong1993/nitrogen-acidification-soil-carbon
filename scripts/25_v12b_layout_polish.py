#!/usr/bin/env python3
"""v12b layout polish: balanced panel proportions for DualHit main + SI figures.
Numbers locked. Output: figs/v12b_layout/
"""
from __future__ import annotations
import json, shutil
from pathlib import Path
import numpy as np
from scipy import stats
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Rectangle
from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec
from mpl_toolkits.axes_grid1.inset_locator import inset_axes
import cartopy.crs as ccrs
import cartopy.feature as cfeat

ROOT = Path("/workspace/soil_microbe")
SG = Path("/workspace/soil_global")
OUT = ROOT / "out"
FIG = ROOT / "figs" / "v12b_layout"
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
NAVY = "#1b3a4b"; OLIVE = "#6b7f4a"
CLIM_COLS = {"Tropical": "#c45c48", "Subtropical": "#d4a373",
             "Temperate": "#2a6f6a", "Boreal": "#3d5a80"}
CHEM_COLS = ["#f7f1ea", "#e8d5c4", "#d4a373", "#c45c48", "#8b3a2a", "#4a1f18"]
MIC_COLS = ["#eef4f2", "#b7d0c8", "#5b9a8c", "#2a6f6a", "#1b3a4b", "#0d1f2a"]

NUM = json.loads((OUT / "numbers_v03.json").read_text())
CT = json.loads((OUT / "country_dualhit_top15_v08.json").read_text())
EXP = json.loads((OUT / "experiment_results_v09.json").read_text())
GAP = json.loads((OUT / "gap_fill_results_v10.json").read_text())
mask = np.load(SG / "out/v4/mask.npy"); H, W = mask.shape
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
lat = geo["lat"]; lon = geo["lon"]
rng = np.random.default_rng(42)


def to2d(v):
    a = np.full((H, W), np.nan, np.float32)
    a[mask] = np.asarray(v, dtype=np.float32)
    return a


def mapax_on(ax, extent=None):
    """Reuse an existing GeoAxes or convert — we create with projection."""
    ax.set_extent(extent or [-180, 180, -56, 82], ccrs.PlateCarree())
    ax.add_feature(cfeat.LAND.with_scale("110m"), facecolor=GREY, edgecolor="none", zorder=0)
    ax.add_feature(cfeat.OCEAN.with_scale("110m"), facecolor="#e8ecf0", edgecolor="none", zorder=0)
    ax.add_feature(cfeat.COASTLINE.with_scale("110m"), edgecolor="#8a9098", linewidth=0.28, zorder=2)
    try:
        ax.spines["geo"].set_visible(False)
    except Exception:
        pass
    return ax


def add_map(fig, gs_cell, extent=None):
    ax = fig.add_subplot(gs_cell, projection=ccrs.Robinson())
    return mapax_on(ax, extent)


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


def cbar_h(fig, ax_map, cols, bins, label, pad=0.08, height=0.035):
    """Horizontal colorbar tightly under a map axes."""
    pos = ax_map.get_position()
    cax = fig.add_axes([pos.x0 + 0.08 * pos.width, pos.y0 - pad * pos.height - 0.012,
                        0.84 * pos.width, 0.012])
    for i, col in enumerate(cols):
        cax.add_patch(Rectangle((i, 0), 1, 1, color=col, lw=0))
    cax.set_xlim(0, len(cols)); cax.set_ylim(0, 1); cax.set_yticks([])
    labs = [f"{b:g}" for b in bins[1:-1]]
    cax.set_xticks(np.arange(1, 1 + len(labs)))
    cax.set_xticklabels(labs, fontsize=5.2)
    for s in cax.spines.values():
        s.set_visible(False)
    cax.set_xlabel(label, fontsize=6.0, labelpad=1)
    return cax


def letter(ax, s, x=0.01, y=0.98):
    ax.text(x, y, s, transform=ax.transAxes, fontsize=9.5, fontweight="bold",
            va="top", ha="left", color=INK,
            bbox=dict(boxstyle="square,pad=0.12", facecolor="white", edgecolor="none", alpha=0.92),
            zorder=10)



def discrete_cbar_inset(ax, cols, bins, label, width="72%", height="5.5%", borderpad=0.6):
    cax = inset_axes(ax, width=width, height=height, loc="lower center", borderpad=borderpad)
    for i, col in enumerate(cols):
        cax.add_patch(Rectangle((i, 0), 1, 1, color=col, lw=0))
    cax.set_xlim(0, len(cols)); cax.set_ylim(0, 1); cax.set_yticks([])
    labs = [f"{b:g}" for b in bins[1:-1]]
    cax.set_xticks(np.arange(1, 1 + len(labs)))
    cax.set_xticklabels(labs, fontsize=4.8)
    for s in cax.spines.values():
        s.set_visible(False)
    cax.set_xlabel(label, fontsize=5.5, labelpad=0.2)
    return cax

def save(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=300, bbox_inches="tight", pad_inches=0.04, facecolor="white")
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight", pad_inches=0.04, facecolor="white")
    plt.close(fig)
    print("saved", name)


print("building v12b polished layouts…")

# =============================================================================
# Fig1 — equal 2×2; continuous cbar as inset under map a
# =============================================================================
fig = plt.figure(figsize=(7.6, 6.0))
gs = GridSpec(2, 2, figure=fig, height_ratios=[1.05, 1.0], width_ratios=[1, 1],
              hspace=0.14, wspace=0.16, left=0.08, right=0.98, top=0.97, bottom=0.08)

w_lon, w_lat = pts["wosis_lon"], pts["wosis_lat"]
w_sic, w_ph = pts["wosis_sic"], pts["wosis_ph"]
pos = np.isfinite(w_sic) & (w_sic > 0) & np.isfinite(w_lon)
idx_pos = np.where(pos)[0]
if len(idx_pos) > 14000:
    idx_pos = rng.choice(idx_pos, 14000, replace=False)

ax = add_map(fig, gs[0, 0])
sc = ax.scatter(w_lon[idx_pos], w_lat[idx_pos], c=np.log10(w_sic[idx_pos].clip(1e-3)),
                s=1.4, cmap="YlOrBr", transform=ccrs.PlateCarree(),
                linewidths=0, alpha=0.8, zorder=3, vmin=-1, vmax=2)
letter(ax, "a")
ax.text(0.02, 0.14, f"WoSIS SIC > 0  (n={pos.sum():,})",
        transform=ax.transAxes, fontsize=5.4, color=INK,
        bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.2))
cax = inset_axes(ax, width="70%", height="5%", loc="lower center", borderpad=0.5)
cb = plt.colorbar(sc, cax=cax, orientation="horizontal")
cb.set_label(r"log$_{10}$ SIC (0–30 cm)", fontsize=5.2); cb.ax.tick_params(labelsize=4.3)

ax = add_map(fig, gs[0, 1])
ax.scatter(pts["yu_lon"], pts["yu_lat"], s=2.2, c=TEAL, alpha=0.45,
           transform=ccrs.PlateCarree(), zorder=3, linewidths=0, label=f"Yu fungi n={len(pts['yu_lon'])}")
ax.scatter(pts["mb_lon"], pts["mb_lat"], s=7, c=SAND, edgecolors=INK, linewidths=0.2,
           transform=ccrs.PlateCarree(), zorder=4, label=f"Patoine MBC n={len(pts['mb_lon'])}")
t_ok = np.isfinite(pts["tao_cue"])
ax.scatter(pts["tao_lon"][t_ok], pts["tao_lat"][t_ok], s=14, c=CORAL, edgecolors="white",
           linewidths=0.25, transform=ccrs.PlateCarree(), zorder=5,
           label=f"Tao CUE meta n={int(t_ok.sum())}")
ax.legend(loc="lower left", fontsize=4.7, frameon=True, fancybox=False, edgecolor="#ccc",
          markerscale=1.05, handletextpad=0.25, borderpad=0.25, labelspacing=0.22)
letter(ax, "b")

ax = fig.add_subplot(gs[1, 0])
bins_ph = [3.5, 5, 6, 7, 8, 9.5]
labs = ["<5", "5–6", "6–7", "7–8", "≥8"]
data, ns = [], []
ok = np.isfinite(w_ph) & np.isfinite(w_sic) & (w_sic >= 0)
for i in range(len(bins_ph) - 1):
    sel = ok & (w_ph >= bins_ph[i]) & (w_ph < bins_ph[i + 1])
    data.append(w_sic[sel]); ns.append(int(sel.sum()))
bp = ax.boxplot([np.log10(v.clip(1e-3)) for v in data], patch_artist=True, showfliers=False,
                medianprops=dict(color=INK, lw=0.9), boxprops=dict(lw=0.5, edgecolor=INK),
                whiskerprops=dict(color=INK, lw=0.5), capprops=dict(color=INK, lw=0.5), widths=0.58)
cols_b = ["#b7d0c8", "#5b9a8c", "#d4a373", "#c45c48", "#8b3a2a"]
for patch, c in zip(bp["boxes"], cols_b):
    patch.set_facecolor(c); patch.set_alpha(0.9)
ax.set_xticklabels([f"{lb}\nn={n:,}" for lb, n in zip(labs, ns)], fontsize=5.0)
ax.set_ylabel(r"log$_{10}$ SIC (0–30 cm)"); ax.set_xlabel("Soil pH class")
letter(ax, "c", x=-0.08, y=1.04)

ax = fig.add_subplot(gs[1, 1])
t_ph, t_cue = pts["tao_ph"], pts["tao_cue"]
ok = np.isfinite(t_ph) & np.isfinite(t_cue)
ax.scatter(t_ph[ok], t_cue[ok], s=14, c=CORAL, edgecolors=INK, linewidths=0.25, alpha=0.88, zorder=3)
sl = stats.linregress(t_ph[ok], t_cue[ok])
xs = np.linspace(np.nanpercentile(t_ph[ok], 2), np.nanpercentile(t_ph[ok], 98), 50)
ax.plot(xs, sl.intercept + sl.slope * xs, color=NAVY, lw=1.5, zorder=4, label=f"Site OLS ({sl.slope:+.3f}/pH)")
ax.plot(xs, np.nanmedian(t_cue[ok]) + 0.03 * (xs - np.nanmedian(t_ph[ok])),
        color=TEAL, lw=1.3, ls="--", zorder=4, label="Malik prior (+0.03)")
ax.legend(fontsize=5.0, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
ax.set_xlabel("Site pH"); ax.set_ylabel("Site CUE")
ax.text(0.03, 0.05, f"Tao meta n={ok.sum()}\nr={sl.rvalue:.2f}",
        transform=ax.transAxes, fontsize=5.3, color="#333")
letter(ax, "d", x=-0.08, y=1.04)
save(fig, "Fig1_observation_foundation")

# =============================================================================
# Fig2 — 3 stacked maps left with inset colorbars; right column balanced
# =============================================================================
fig = plt.figure(figsize=(7.8, 7.6))
gs = GridSpec(3, 2, figure=fig, height_ratios=[1, 1, 1], width_ratios=[1.7, 1.0],
              hspace=0.10, wspace=0.08, left=0.02, right=0.98, top=0.98, bottom=0.04)

dph_m = np.where(hl, dph, np.nan)
chem_m = np.where(hl, chem, np.nan)
mic_m = np.where(hl, micl, np.nan)
dual_area = h["masks"]["dual_hit_area_Mkm2"]

ax = add_map(fig, gs[0, 0])
classed(ax, dph_m, [-1.2, -0.6, -0.3, -0.1, 0.0], ["#4a1f18", "#c45c48", "#d4a373", "#e8d5c4"])
letter(ax, "a")
ax.text(0.01, 0.14, "ΔpH  ·  cropland ∩ acidifying", transform=ax.transAxes, fontsize=5.7,
        bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.1))
discrete_cbar_inset(ax, ["#4a1f18", "#c45c48", "#d4a373", "#e8d5c4"], [-1.2, -0.6, -0.3, -0.1, 0.0], "ΔpH")

ax = add_map(fig, gs[1, 0])
classed(ax, chem_m, [0, 0.5, 2, 5, 15, 40, 120], CHEM_COLS)
letter(ax, "b")
ax.text(0.01, 0.14, "Chemical SIC loss 0–30 cm", transform=ax.transAxes, fontsize=5.7,
        bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.1))
discrete_cbar_inset(ax, CHEM_COLS, [0, 0.5, 2, 5, 15, 40, 120], "Mg C ha⁻¹")

ax = add_map(fig, gs[2, 0])
classed(ax, mic_m, [0, 0.5, 2, 5, 10, 20, 50], MIC_COLS)
letter(ax, "c")
ax.text(0.01, 0.14, f"Microbial SOC loss  ·  dual-hit ≈ {dual_area:.1f} Mkm²",
        transform=ax.transAxes, fontsize=5.7,
        bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.1))
discrete_cbar_inset(ax, MIC_COLS, [0, 0.5, 2, 5, 10, 20, 50], "Mg C ha⁻¹")

# right nested: d (larger), e, f equal
gs_r = GridSpecFromSubplotSpec(3, 1, subplot_spec=gs[:, 1], height_ratios=[1.0, 1.0, 1.0], hspace=0.10)

ax = add_map(fig, gs_r[0])
chem_hi = np.nanpercentile(chem[hl & np.isfinite(chem) & (chem > 0)], 60) if (hl & (chem > 0)).sum() > 100 else 2.0
mic_hi = np.nanpercentile(micl[hl & np.isfinite(micl) & (micl > 0)], 60) if (hl & (micl > 0)).sum() > 100 else 2.0
bi = np.full(len(chem), np.nan)
sel = np.where(hl & np.isfinite(chem) & np.isfinite(micl))[0]
bi[sel] = (chem[sel] >= chem_hi).astype(float) * 2 + (micl[sel] >= mic_hi).astype(float)
bi_cols = ["#f4f1ea", "#5b9a8c", "#d4a373", "#5c3a2e"]
classed(ax, bi, [-0.5, 0.5, 1.5, 2.5, 3.5], bi_cols)
letter(ax, "d")
ax.text(0.02, 0.14, "Co-occurrence (headline)", transform=ax.transAxes, fontsize=5.4,
        bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.0))
# tiny legend as inset
leg = inset_axes(ax, width="92%", height="10%", loc="lower center", borderpad=0.35)
leg.set_xlim(0, 4); leg.set_ylim(0, 1); leg.axis("off")
for i, (c, lb) in enumerate(zip(bi_cols, ["Both low", "Mic↑", "Chem↑", "Both↑"])):
    leg.add_patch(Rectangle((i + 0.05, 0.2), 0.25, 0.55, color=c, lw=0.3, ec=INK))
    leg.text(i + 0.34, 0.45, lb, ha="left", va="center", fontsize=4.5)

dual_int = np.where(dual, micl + chem, np.nan)
ax = add_map(fig, gs_r[1], extent=[68, 92, 8, 34])
classed(ax, dual_int, [0, 2, 5, 12, 30, 80], ["#f4f1ea", "#d4a373", "#c45c48", "#2a6f6a", "#1b3a4b"])
letter(ax, "e")
ax.text(0.03, 0.14, "India", transform=ax.transAxes, fontsize=6.5, fontweight="bold",
        bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.0))

ax = add_map(fig, gs_r[2], extent=[104, 126, 29, 44])
classed(ax, dual_int, [0, 2, 5, 12, 30, 80], ["#f4f1ea", "#d4a373", "#c45c48", "#2a6f6a", "#1b3a4b"])
letter(ax, "f")
ax.text(0.03, 0.14, "N. China", transform=ax.transAxes, fontsize=6.5, fontweight="bold",
        bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.0))
discrete_cbar_inset(ax, ["#f4f1ea", "#d4a373", "#c45c48", "#2a6f6a", "#1b3a4b"],
                    [0, 2, 5, 12, 30, 80], "Dual intensity", height="6%", borderpad=0.45)
save(fig, "Fig2_global_dualhit")

# =============================================================================
# Fig3 — 3×2 equal chart grid, tighter gaps
# =============================================================================
fig = plt.figure(figsize=(7.4, 7.0))
gs = GridSpec(3, 2, figure=fig, height_ratios=[1, 1, 1], width_ratios=[1.08, 1.0],
              hspace=0.28, wspace=0.28, left=0.14, right=0.93, top=0.96, bottom=0.07)

# a
ax = fig.add_subplot(gs[0, 0])
labels = ["Malik prior", "Tao meta sites", "Grid partial (crop)", "HGB local (crop)"]
vals = [0.03, -0.0817, cd["CUE"]["cropland"]["multivariate"]["partial_pH_slope"],
        cd["CUE"]["cropland"]["hgb_partial"]["local_slope_5.7_6.7"]]
cols = [TEAL, CORAL, SAND, SLATE]
ax.barh(range(len(vals)), vals, color=cols, edgecolor=INK, lw=0.4, height=0.62)
ax.axvline(0, color=INK, lw=0.5)
ax.set_yticks(range(len(vals))); ax.set_yticklabels(labels, fontsize=5.8)
ax.set_xlabel("CUE per pH unit")
ax.set_xlim(-0.10, 0.05)
for i, v in enumerate(vals):
    x = v + (0.004 if v >= 0 else -0.004)
    ax.text(x, i, f"{v:+.3f}", va="center", ha="left" if v >= 0 else "right", fontsize=5.5, color=INK)
letter(ax, "a", x=-0.12, y=1.08)

# b heatmap
ax = fig.add_subplot(gs[0, 1])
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
im = ax.imshow(mat, cmap="RdYlBu", aspect="equal", vmin=-5.5, vmax=0)
for i in range(3):
    for j in range(3):
        ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center", fontsize=6.5,
                color="white" if mat[i, j] < -2.5 else INK)
ax.set_xticks(range(3)); ax.set_xticklabels(["ε=0.5", "ε≈1.0", "ε=1.5"], fontsize=5.8)
ax.set_yticks(range(3)); ax.set_yticklabels(["slope 0.015", "0.03 (mid)", "0.05"], fontsize=5.8)
letter(ax, "b", x=-0.10, y=1.08)
# colorbar matching heatmap height
pos_b = ax.get_position()
cax = fig.add_axes([pos_b.x1 + 0.01, pos_b.y0, 0.015, pos_b.height])
plt.colorbar(im, cax=cax)

# c mask
ax = fig.add_subplot(gs[1, 0])
si = NUM["by_SSP"]["585"]["SI_contrast"]
mvals = [si["all_land_microbial_dSOC_Pg"], si["crop_only_microbial_dSOC_Pg"],
         si["acid_only_microbial_dSOC_Pg"], h["microbial_dSOC_0_30_Pg_central"]]
mlabs = ["All land", "Crop only", "Acid only", "Headline\ncrop∩acid"]
mcols = [SAND, "#a98467", CORAL, TEAL]
ax.bar(range(4), mvals, color=mcols, edgecolor=INK, lw=0.4, width=0.68)
ax.axhline(0, color=INK, lw=0.5)
ax.set_xticks(range(4)); ax.set_xticklabels(mlabs, fontsize=5.5)
ax.set_ylabel("Microbial ΔSOC (Pg)")
ymax = max(mvals) * 1.18; ymin = min(mvals) * 1.25
ax.set_ylim(ymin, ymax)
for i, v in enumerate(mvals):
    ax.text(i, v + (1.0 if v >= 0 else -1.0), f"{v:+.1f}", ha="center",
            va="bottom" if v >= 0 else "top", fontsize=5.6)
letter(ax, "c", x=-0.12, y=1.08)

# d SSP
ax = fig.add_subplot(gs[1, 1])
x = np.arange(len(SSPs))
mic_loss = [-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_central"] for s in SSPs]
chem_c = [NUM["by_SSP"][s]["headline_crop_x_acid"]["chemical_SIC_loss_0_30_Pg"] for s in SSPs]
ylo = [mic_loss[i] - (-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_high"]) for i, s in enumerate(SSPs)]
yhi = [(-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_low"]) - mic_loss[i] for i, s in enumerate(SSPs)]
w = 0.34
ax.bar(x - w/2, mic_loss, width=w, color=TEAL, edgecolor=INK, lw=0.3, label="Microbial SOC")
ax.bar(x + w/2, chem_c, width=w, color=CORAL, edgecolor=INK, lw=0.3, label="Chemical SIC")
ax.errorbar(x - w/2, mic_loss, yerr=[ylo, yhi], fmt="none", ecolor=NAVY, capsize=2, lw=0.8)
ax.set_xticks(x); ax.set_xticklabels([SSP_LBL[s] for s in SSPs], fontsize=5.8)
ax.set_ylabel("Topsoil path total (Pg C, loss>0)")
ax.set_ylim(0, max(mic_loss[i] + yhi[i] for i in range(4)) * 1.08)
ax.legend(fontsize=5.2, loc="upper left", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "d", x=-0.10, y=1.08)

# e LOO
ax = fig.add_subplot(gs[2, 0])
loo = GAP["leave_one_covariate_partial_pH_CUE"]
labs = ["Full (MAT+MAP+SOC)", "Drop MAT", "Drop MAP", "Drop SOC"]
vs = [r["partial_pH_slope"] for r in loo]
ax.barh(range(len(vs)), vs, color=[TEAL, SAND, CORAL, OLIVE], edgecolor=INK, lw=0.35, height=0.58)
ax.axvline(0, color=INK, lw=0.5)
ax.axvline(0.03, color=TEAL, lw=0.8, ls="--")
ax.set_yticks(range(len(labs))); ax.set_yticklabels(labs, fontsize=5.6)
ax.set_xlabel("Partial pH–CUE slope (cropland)")
ax.set_xlim(-0.022, 0.036)
for i, v in enumerate(vs):
    ax.text(-0.001, i, f"{v:+.4f}", va="center", ha="right", fontsize=5.2, color=INK)
ax.text(0.03, len(vs) - 0.55, "Malik\n+0.03", ha="center", va="top", fontsize=4.8, color=TEAL)
letter(ax, "e", x=-0.12, y=1.08)

# f counterfactual
ax = fig.add_subplot(gs[2, 1])
cf = EXP["counterfactual_diagnostic_mic_Pg"]
cf_labs = ["Locked mid\nprior", "Tao site\nslope (diag.)", "Cropland\npartial (diag.)"]
cf_vals = [cf["locked_headline_mid_prior_Pg"], cf["naive_site_rescaled_Pg"], cf["naive_partial_rescaled_Pg"]]
ax.bar(range(3), cf_vals, color=[TEAL, CORAL, SAND], edgecolor=INK, lw=0.35, width=0.62)
ax.axhline(0, color=INK, lw=0.5)
ax.set_xticks(range(3)); ax.set_xticklabels(cf_labs, fontsize=5.5)
ax.set_ylabel("Microbial ΔSOC (Pg)")
pad = (max(cf_vals) - min(cf_vals)) * 0.08
ax.set_ylim(min(cf_vals) - pad - 0.4, max(cf_vals) + pad + 0.4)
for i, v in enumerate(cf_vals):
    ax.text(i, v + (0.15 if v >= 0 else -0.15), f"{v:+.2f}", ha="center",
            va="bottom" if v >= 0 else "top", fontsize=5.8)
letter(ax, "f", x=-0.10, y=1.08)
save(fig, "Fig3_path_weights")

# =============================================================================
# Fig4 — top: country bars (wide) + depth; bottom: climate + SSP equal
# =============================================================================
fig = plt.figure(figsize=(7.4, 6.8))
gs = GridSpec(2, 2, figure=fig, height_ratios=[1.4, 1.05], width_ratios=[1.6, 1.0],
              hspace=0.24, wspace=0.26, left=0.16, right=0.98, top=0.96, bottom=0.08)

top10 = CT["top15_dual"][:10]
ax = fig.add_subplot(gs[0, 0])
names = [r["name"] for r in top10][::-1]
chem_b = [r["chem_loss_Pg"] for r in top10][::-1]
mic_b = [r["mic_loss_Pg"] for r in top10][::-1]
areas = [r["area_Mkm2"] for r in top10][::-1]
yy = np.arange(len(names))
ax.barh(yy + 0.18, chem_b, 0.32, color=CORAL, edgecolor=INK, lw=0.3, label="Chemical SIC")
ax.barh(yy - 0.18, mic_b, 0.32, color=TEAL, edgecolor=INK, lw=0.3, label="Microbial SOC")
ax.set_yticks(yy); ax.set_yticklabels(names, fontsize=6.2)
ax.set_xlabel("Pg C on dual-hit cells (SSP5-8.5)")
ax.legend(fontsize=5.5, loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
xmax = max(max(chem_b), max(mic_b)) * 1.42
ax.set_xlim(0, xmax)
for y, a, c, m in zip(yy, areas, chem_b, mic_b):
    ax.text(max(c, m) + 0.012, y, f"{a:.2f} Mkm²", va="center", fontsize=4.8, color=SLATE)
letter(ax, "a", x=-0.14, y=1.02)

ax = fig.add_subplot(gs[0, 1])
dual_mic = -h["dual_hit_microbial_dSOC_Pg"]
dual_chem = h["dual_hit_chemical_SIC_loss_0_30_Pg"]
cats = ["Dual\nmic", "Dual\nchem", "Chem\n0–30", "Chem\n0–200"]
vals = [dual_mic, dual_chem, h["chemical_SIC_loss_0_30_Pg"], h["chemical_SIC_loss_0_200_Pg"]]
cols_b = [TEAL, CORAL, "#e8a87c", "#8b3a2a"]
ax.bar(range(4), vals, color=cols_b, edgecolor=INK, lw=0.3, width=0.7)
ax.set_xticks(range(4)); ax.set_xticklabels(cats, fontsize=5.2)
ax.set_ylabel("Pg C")
ax.set_ylim(0, max(vals) * 1.18)
for i, v in enumerate(vals):
    ax.text(i, v + 0.12, f"{v:.2f}", ha="center", va="bottom", fontsize=5.3)
letter(ax, "b", x=-0.12, y=1.02)

ax = fig.add_subplot(gs[1, 0])
bands = ["Tropical", "Subtropical", "Temperate"]
bcols = [CLIM_COLS[b] for b in bands]
for j, code in enumerate(("IND", "CHN")):
    mic_stack = [next(r["mic_loss_Pg"] for r in GAP["climate_x_country_dualhit"][code] if r["band"] == b) for b in bands]
    bottom = 0
    for k, (b, v) in enumerate(zip(bands, mic_stack)):
        ax.bar(j, v, width=0.52, bottom=bottom, color=bcols[k], edgecolor=INK, lw=0.3,
               label=b if j == 0 else None)
        bottom += v
ax.set_xticks([0, 1]); ax.set_xticklabels(["India (#1)", "China (#2)"], fontsize=6.5)
ax.set_ylabel("Microbial loss (Pg) by climate")
ax.set_xlim(-0.55, 1.55)
ax.legend(fontsize=5.2, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "c", x=-0.12, y=1.05)

ax = fig.add_subplot(gs[1, 1])
ssp_keys = SSPs
ind_tot = [GAP["ssp_country_top10"][s]["India"]["total_loss_Pg"] for s in ssp_keys]
chn_tot = [GAP["ssp_country_top10"][s]["China"]["total_loss_Pg"] for s in ssp_keys]
xx = np.arange(len(ssp_keys))
ax.bar(xx - 0.17, ind_tot, 0.32, color=CORAL, edgecolor=INK, lw=0.3, label="India (rank #1)")
ax.bar(xx + 0.17, chn_tot, 0.32, color=TEAL, edgecolor=INK, lw=0.3, label="China (rank #2)")
ax.set_xticks(xx); ax.set_xticklabels([SSP_LBL[s] for s in ssp_keys], fontsize=5.6)
ax.set_ylabel("Dual-hit total loss (Pg)")
ax.set_ylim(0, max(ind_tot) * 1.22)
ax.legend(fontsize=5.2, loc="upper left", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "d", x=-0.12, y=1.05)
save(fig, "Fig4_countries_budgets")

# =============================================================================
# Fig5 — forest top (taller); two equal panels bottom
# =============================================================================
fig = plt.figure(figsize=(7.4, 6.4))
gs = GridSpec(2, 2, figure=fig, height_ratios=[1.4, 1.0], width_ratios=[1.0, 1.0],
              hspace=0.22, wspace=0.26, left=0.26, right=0.97, top=0.96, bottom=0.11)

ax = fig.add_subplot(gs[0, :])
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
    ax.scatter([slp], [i], s=40, c=col, zorder=3, edgecolors=INK, linewidths=0.3)
    if ci:
        ax.plot(ci, [i, i], color=col, lw=1.5, zorder=2)
ax.axvline(0, color=INK, lw=0.5)
ax.set_yticks(yy); ax.set_yticklabels([f[0] for f in forest], fontsize=6.0)
ax.set_xlabel("pH–CUE slope")
# tighten x around data
xs_all = [f[1] for f in forest] + [c for f in forest if f[2] for c in f[2]]
ax.set_xlim(min(xs_all) - 0.02, max(xs_all) + 0.015)
letter(ax, "a", x=-0.32, y=1.04)

ax = fig.add_subplot(gs[1, 0])
frs = GAP["fr_threshold_sensitivity"]
xs = [r["fr_gt"] for r in frs]
mic = [-r["mic_dSOC_Pg"] for r in frs]
chm = [r["chem_SIC_0_30_Pg"] for r in frs]
ax.plot(xs, mic, "-o", color=TEAL, lw=1.5, ms=5.5, label="Microbial |ΔSOC|")
ax.plot(xs, chm, "-s", color=CORAL, lw=1.5, ms=5.5, label="Chemical SIC loss")
ax.axvline(0.01, color="#aaa", lw=0.7, ls="--")
ax.set_xlabel("Cropland fraction threshold")
ax.set_ylabel("Headline path total (Pg, loss>0)")
ax.set_ylim(min(min(mic), min(chm)) * 0.92, max(max(mic), max(chm)) * 1.08)
ax.legend(fontsize=5.3, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "b", x=-0.12, y=1.05)

ax = fig.add_subplot(gs[1, 1])
wm = EXP["wosis_microbial_nearest_match"]["tao_wosis"]
frac_m = wm.get("frac_SIC_gt0", 0.52)
w_sic = pts["wosis_sic"]
frac_w = float(np.nansum(w_sic > 0) / np.nansum(np.isfinite(w_sic) & (w_sic >= 0)))
slope_m = wm["pH_CUE_on_matched"]["slope"]
n_m = wm["n_matched"]
ax.bar([0, 1], [frac_w, frac_m], color=[SAND, TEAL], edgecolor=INK, lw=0.35, width=0.52)
ax.set_xticks([0, 1]); ax.set_xticklabels(["WoSIS display\nSIC>0 frac", "Tao–WoSIS\nmatches ≤0.5°"], fontsize=5.5)
ax.set_ylabel("Fraction SIC > 0")
ax.set_ylim(0, max(frac_w, frac_m) * 1.28)
ax.set_xlim(-0.55, 1.55)
ax.text(0.5, -0.20, f"Matched pH–CUE slope = {slope_m:+.3f} (n = {n_m})",
        transform=ax.transAxes, ha="center", va="top", fontsize=5.6, color=INK)
letter(ax, "c", x=-0.12, y=1.05)
save(fig, "Fig5_robustness")

# =============================================================================
# SI — reuse content from v12 with modest layout fixes (copy + light retune key ones)
# For SI S1 (map+2 scatters), apply same 2-row balance as Fig1
# =============================================================================
fig = plt.figure(figsize=(7.4, 6.4))
gs = GridSpec(2, 2, figure=fig, height_ratios=[1.2, 1.0], width_ratios=[1, 1],
              hspace=0.24, wspace=0.22, left=0.08, right=0.97, top=0.96, bottom=0.09)
# map spans top
ax = add_map(fig, gs[0, :])
classed(ax, cue, [0.1, 0.2, 0.25, 0.3, 0.35, 0.4, 0.55],
        ["#f4f1ea", "#e8d5c4", "#c9b06a", "#7a9e7e", "#2a6f6a", "#1b3a4b"])
ax.scatter(pts["yu_lon"], pts["yu_lat"], s=2.2, c=TEAL, alpha=0.45,
           transform=ccrs.PlateCarree(), zorder=3, linewidths=0, label=f"Yu fungi (n={len(pts['yu_lon'])})")
ax.scatter(pts["mb_lon"], pts["mb_lat"], s=8, c=SAND, edgecolors=INK, linewidths=0.2,
           transform=ccrs.PlateCarree(), zorder=4, label=f"Patoine MBC (n={len(pts['mb_lon'])})")
ax.scatter(pts["tao_lon"][t_ok], pts["tao_lat"][t_ok], s=14, c=CORAL, edgecolors="white",
           linewidths=0.25, transform=ccrs.PlateCarree(), zorder=5, label=f"Tao CUE (n={int(t_ok.sum())})")
ax.legend(loc="lower left", fontsize=5.2, frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "a")
cbar_h(fig, ax, ["#f4f1ea", "#e8d5c4", "#c9b06a", "#7a9e7e", "#2a6f6a", "#1b3a4b"],
       [0.1, 0.2, 0.25, 0.3, 0.35, 0.4, 0.55], "Gridded CUE (Tao product)", pad=0.12)

ax = fig.add_subplot(gs[1, 0])
y_ph, y_fung = pts["yu_ph"], pts["yu_fung"]
ok = np.isfinite(y_ph) & np.isfinite(y_fung)
hb = ax.hexbin(y_ph[ok], y_fung[ok], gridsize=40, cmap="cividis", mincnt=1, linewidths=0, rasterized=True)
sl = stats.linregress(y_ph[ok], y_fung[ok])
xs = np.linspace(np.nanpercentile(y_ph[ok], 2), np.nanpercentile(y_ph[ok], 98), 40)
ax.plot(xs, sl.intercept + sl.slope * xs, color=CORAL, lw=1.2)
ax.set_xlabel("pH (10′ at site)"); ax.set_ylabel("Fungal proportion")
ax.text(0.97, 0.04, f"n={ok.sum()}\nslope={sl.slope:+.4f}", transform=ax.transAxes,
        ha="right", va="bottom", fontsize=5.3, color="white",
        bbox=dict(fc="#222", ec="none", alpha=0.7, pad=2))
letter(ax, "b", x=-0.10, y=1.05)

ax = fig.add_subplot(gs[1, 1])
m_ph, m_mbc = pts["mb_ph"], pts["mb_mbc"]
ok = np.isfinite(m_ph) & np.isfinite(m_mbc) & (m_mbc > 0)
ax.scatter(m_ph[ok], np.log10(m_mbc[ok]), s=11, c=TEAL, edgecolors="white", linewidths=0.2, alpha=0.8)
sl = stats.linregress(m_ph[ok], np.log10(m_mbc[ok]))
xs = np.linspace(np.nanpercentile(m_ph[ok], 2), np.nanpercentile(m_ph[ok], 98), 40)
ax.plot(xs, sl.intercept + sl.slope * xs, color=CORAL, lw=1.3)
ax.set_xlabel("pH (10′ at site)"); ax.set_ylabel(r"log$_{10}$ MBC")
ax.text(0.03, 0.97, f"n={ok.sum()}\nslope={sl.slope:+.3f}", transform=ax.transAxes, va="top", fontsize=5.3,
        bbox=dict(fc="white", ec="none", alpha=0.8, pad=2))
letter(ax, "c", x=-0.10, y=1.05)
save(fig, "FigS01_microbial_sites_traits")

# Copy remaining SI from v12_logic then overwrite S1; also lightly regenerate S5/S6 for consistency
src_v12 = ROOT / "figs" / "v12_logic"
for name in ["FigS02_HGB_MAOC", "FigS03_fraction_ledger", "FigS04_necromass_gap",
             "FigS05_country_top15", "FigS06_chem_mic_hexbin",
             "FigS07_regional_counterfactual", "FigS08_gap_fill_sensitivity"]:
    for ext in (".png", ".pdf"):
        s = src_v12 / f"{name}{ext}"
        if s.exists():
            shutil.copy2(s, FIG / f"{name}{ext}")

# Retune S5 country top15 with better margins
fig = plt.figure(figsize=(6.8, 5.8))
ax = fig.add_axes([0.22, 0.08, 0.70, 0.88])
top15 = CT["top15_dual"]
names = [r["name"] for r in top15][::-1]
chem_b = [r["chem_loss_Pg"] for r in top15][::-1]
mic_b = [r["mic_loss_Pg"] for r in top15][::-1]
areas = [r["area_Mkm2"] for r in top15][::-1]
yy = np.arange(len(names))
ax.barh(yy + 0.18, chem_b, 0.32, color=CORAL, edgecolor=INK, lw=0.3, label="Chemical SIC")
ax.barh(yy - 0.18, mic_b, 0.32, color=TEAL, edgecolor=INK, lw=0.3, label="Microbial SOC")
ax.set_yticks(yy); ax.set_yticklabels(names, fontsize=6.2)
ax.set_xlabel("Pg C on dual-hit cells (SSP5-8.5)")
ax.legend(fontsize=5.8, loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
xmax = max(max(chem_b), max(mic_b)) * 1.42
ax.set_xlim(0, xmax)
for y, a, c, m in zip(yy, areas, chem_b, mic_b):
    ax.text(max(c, m) + 0.01, y, f"{a:.2f} Mkm²", va="center", fontsize=4.8, color=SLATE)
letter(ax, "a", x=-0.16, y=1.01)
save(fig, "FigS05_country_top15")

# Retune S6 hexbin square
fig = plt.figure(figsize=(5.4, 4.8))
ax = fig.add_axes([0.14, 0.12, 0.70, 0.80])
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
    ax.scatter(np.nanmean(chem[sel]), np.nanmean(micl[sel]), s=55, marker=mk,
               facecolors="white", edgecolors="cyan", linewidths=1.2, zorder=6, label=lab)
ax.set_xlabel("Chemical SIC loss (Mg C ha⁻¹)"); ax.set_ylabel("Microbial SOC loss (Mg C ha⁻¹)")
ax.set_aspect("auto")
ax.legend(fontsize=5.8, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "a", x=-0.10, y=1.02)
pos = ax.get_position()
cax = fig.add_axes([pos.x1 + 0.02, pos.y0, 0.03, pos.height])
plt.colorbar(hb, cax=cax, label="log₁₀ count")
save(fig, "FigS06_chem_mic_hexbin")

# Also sync into v12_logic for continuity
for p in FIG.glob("*"):
    shutil.copy2(p, src_v12 / p.name)

meta = {
    "version": "v12b_layout",
    "fig_dir": str(FIG),
    "also_synced_to": str(src_v12),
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
}
(OUT / "v12b_figure_meta.json").write_text(json.dumps(meta, indent=2))
(OUT / "v12_figure_meta.json").write_text(json.dumps({**meta, "version": "v12b_layout_synced_v12_logic"}, indent=2))
print("DONE v12b", list(FIG.glob("Fig*.png")))
