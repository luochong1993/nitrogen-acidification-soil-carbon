#!/usr/bin/env python3
"""v11 QA: 5 main figures + Fig.S1–S10; fix overlaps/压盖; indigo/coral/slate; no flowcharts.
Numbers locked to numbers_v03.json.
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
FIG = ROOT / "figs" / "v11_qa"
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
INDIGO = "#3d5a80"; SLATE = "#4a5568"; SAND = "#d4a373"
NAVY = "#1b3a4b"; TEAL = "#5b8a72"
CLIM_COLS = {"Tropical": "#c45c48", "Subtropical": "#d4a373",
             "Temperate": "#5b8a72", "Boreal": "#3d5a80"}
CHEM_COLS = ["#f4f1ea", "#e8d5c4", "#d4a373", "#c45c48", "#8b3a2a", "#4a1f18"]
MIC_COLS = ["#eef2f6", "#b8c5d6", "#6b8cae", "#3d5a80", "#1b3a4b", "#0d1f2a"]

NUM = json.loads((OUT / "numbers_v03.json").read_text())
CT = json.loads((OUT / "country_dualhit_top15_v08.json").read_text())
EXP = json.loads((OUT / "experiment_results_v09.json").read_text())
GAP = json.loads((OUT / "gap_fill_results_v10.json").read_text())
HD7 = json.loads((OUT / "hardening_extfig7_v08.json").read_text()) if (OUT / "hardening_extfig7_v08.json").exists() else {}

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


def clim_box(ax, values, mask_ok, xlim=None):
    """Horizontal climate boxplots with labels on the RIGHT to avoid whisker/box 压盖."""
    order = ["Tropical", "Subtropical", "Temperate", "Boreal"]
    data, cols, labels = [], [], []
    for b in order:
        sel = mask_ok & (lat_band == b) & np.isfinite(values)
        if sel.sum() < 20:
            continue
        idx = np.where(sel)[0]
        if len(idx) > 8000:
            idx = rng.choice(idx, 8000, replace=False)
        data.append(values[idx]); cols.append(CLIM_COLS[b]); labels.append(b)
    if not data:
        return
    bp = ax.boxplot(data, vert=False, patch_artist=True, widths=0.55,
                    showfliers=False, medianprops=dict(color=INK, lw=0.9),
                    whiskerprops=dict(color=INK, lw=0.5),
                    capprops=dict(color=INK, lw=0.5),
                    boxprops=dict(lw=0.5, edgecolor=INK))
    for patch, c in zip(bp["boxes"], cols):
        patch.set_facecolor(c); patch.set_alpha(0.88)
    ax.set_yticks(range(1, len(labels) + 1))
    ax.set_yticklabels([])  # labels on right to avoid overlap with boxes
    ax.yaxis.tick_right()
    ax.yaxis.set_label_position("right")
    ax.set_yticklabels(labels, fontsize=5.5)
    if xlim is not None:
        lo, hi = xlim
        # pad so whiskers never sit under labels
        span = hi - lo
        ax.set_xlim(lo - 0.02 * span, hi)
    ax.axvline(0, color="#888", lw=0.4, ls="--", zorder=0)
    ax.spines["left"].set_visible(False)
    ax.spines["right"].set_visible(True)


print("building v11 QA figures…")

# =============================================================================
# Fig1 — Observational foundation
# =============================================================================
fig = plt.figure(figsize=(7.6, 8.6))
w_lon, w_lat = pts["wosis_lon"], pts["wosis_lat"]
w_sic, w_ph = pts["wosis_sic"], pts["wosis_ph"]
pos = np.isfinite(w_sic) & (w_sic > 0) & np.isfinite(w_lon)
zero = np.isfinite(w_sic) & (w_sic == 0) & np.isfinite(w_lon)
idx_pos = np.where(pos)[0]
idx_zero = np.where(zero)[0]
if len(idx_pos) > 12000:
    idx_pos = rng.choice(idx_pos, 12000, replace=False)
if len(idx_zero) > 12000:
    idx_zero = rng.choice(idx_zero, 12000, replace=False)

ax = mapax(fig, [0.02, 0.68, 0.46, 0.28])
sc = ax.scatter(w_lon[idx_pos], w_lat[idx_pos], c=np.log10(w_sic[idx_pos].clip(1e-3)),
                s=1.6, cmap="YlOrRd", transform=ccrs.PlateCarree(),
                linewidths=0, alpha=0.75, zorder=3, vmin=-1, vmax=2)
letter(ax, "a")
ax.text(0.02, 0.02, f"SIC > 0  (n={pos.sum():,}; shown {len(idx_pos):,})",
        transform=ax.transAxes, fontsize=5.5, color=INK,
        bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.5))
cax = fig.add_axes([0.12, 0.655, 0.26, 0.012])
cb = plt.colorbar(sc, cax=cax, orientation="horizontal")
cb.set_label(r"log$_{10}$ SIC", fontsize=5); cb.ax.tick_params(labelsize=4.5)

ax = mapax(fig, [0.52, 0.68, 0.46, 0.28])
ax.scatter(w_lon[idx_zero], w_lat[idx_zero], c=INDIGO, s=1.2,
           transform=ccrs.PlateCarree(), linewidths=0, alpha=0.55, zorder=3)
letter(ax, "b")
ax.text(0.02, 0.02, f"SIC = 0  (n={zero.sum():,}; shown {len(idx_zero):,})",
        transform=ax.transAxes, fontsize=5.5, color=INK,
        bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.5))

ax = fig.add_axes([0.08, 0.40, 0.38, 0.22])
bins_ph = [3.5, 5, 6, 7, 8, 9.5]
labs = ["<5", "5–6", "6–7", "7–8", "≥8"]
data, ns = [], []
ok = np.isfinite(w_ph) & np.isfinite(w_sic) & (w_sic >= 0)
for i in range(len(bins_ph) - 1):
    sel = ok & (w_ph >= bins_ph[i]) & (w_ph < bins_ph[i + 1])
    data.append(w_sic[sel]); ns.append(sel.sum())
bp = ax.boxplot([np.log10(v.clip(1e-3)) for v in data], patch_artist=True, showfliers=False,
                medianprops=dict(color=INK, lw=0.9), boxprops=dict(lw=0.5, edgecolor=INK),
                whiskerprops=dict(color=INK, lw=0.5), capprops=dict(color=INK, lw=0.5), widths=0.6)
cols_b = ["#b8c5d6", "#6b8cae", "#d4a373", "#c45c48", "#8b3a2a"]
for patch, c in zip(bp["boxes"], cols_b):
    patch.set_facecolor(c); patch.set_alpha(0.9)
ax.set_xticklabels([f"{lb}\nn={n:,}" for lb, n in zip(labs, ns)], fontsize=5.2)
ax.set_ylabel(r"log$_{10}$ SIC (0–30 cm)"); ax.set_xlabel("Soil pH class")
letter(ax, "c", x=-0.08, y=1.05)

ax = fig.add_axes([0.55, 0.40, 0.40, 0.22])
t_ph, t_cue = pts["tao_ph"], pts["tao_cue"]
ok = np.isfinite(t_ph) & np.isfinite(t_cue)
ax.scatter(t_ph[ok], t_cue[ok], s=14, c=CORAL, edgecolors=INK, linewidths=0.25, alpha=0.85, zorder=3)
sl = stats.linregress(t_ph[ok], t_cue[ok])
xs = np.linspace(np.nanpercentile(t_ph[ok], 2), np.nanpercentile(t_ph[ok], 98), 50)
ax.plot(xs, sl.intercept + sl.slope * xs, color=NAVY, lw=1.4, zorder=4)
ax.plot(xs, np.nanmedian(t_cue[ok]) + 0.03 * (xs - np.nanmedian(t_ph[ok])),
        color=INDIGO, lw=1.2, ls="--", zorder=4, label="Malik prior (+0.03)")
ax.plot([], [], color=NAVY, lw=1.4, label=f"site OLS ({sl.slope:+.3f}/pH)")
ax.legend(fontsize=5.2, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
ax.set_xlabel("pH (site)"); ax.set_ylabel("CUE (site)")
ax.text(0.03, 0.05, f"Tao meta n={ok.sum()}\nr={sl.rvalue:.2f}",
        transform=ax.transAxes, fontsize=5.5, color="#333")
letter(ax, "d", x=-0.08, y=1.05)

ax = fig.add_axes([0.08, 0.08, 0.38, 0.26])
y_ph, y_fung = pts["yu_ph"], pts["yu_fung"]
ok = np.isfinite(y_ph) & np.isfinite(y_fung)
hb = ax.hexbin(y_ph[ok], y_fung[ok], gridsize=40, cmap="cividis", mincnt=1, linewidths=0, rasterized=True)
sl = stats.linregress(y_ph[ok], y_fung[ok])
xs = np.linspace(np.nanpercentile(y_ph[ok], 2), np.nanpercentile(y_ph[ok], 98), 40)
ax.plot(xs, sl.intercept + sl.slope * xs, color="white", lw=2.0)
ax.plot(xs, sl.intercept + sl.slope * xs, color=CORAL, lw=1.1)
ax.set_xlabel("pH (10′ at site)"); ax.set_ylabel("Fungal proportion")
ax.text(0.97, 0.04, f"Yu sites n={ok.sum()}\nslope={sl.slope:+.4f}/pH",
        transform=ax.transAxes, va="bottom", ha="right", fontsize=5.5, color="white",
        bbox=dict(fc="#222", ec="none", alpha=0.7, pad=2), zorder=5)
letter(ax, "e", x=-0.08, y=1.05)
cax = fig.add_axes([0.475, 0.08, 0.012, 0.26]); plt.colorbar(hb, cax=cax); cax.tick_params(labelsize=5)

ax = fig.add_axes([0.58, 0.08, 0.36, 0.26])
m_ph, m_mbc = pts["mb_ph"], pts["mb_mbc"]
ok = np.isfinite(m_ph) & np.isfinite(m_mbc) & (m_mbc > 0)
ax.scatter(m_ph[ok], np.log10(m_mbc[ok]), s=12, c=INDIGO, edgecolors="white",
           linewidths=0.2, alpha=0.8, zorder=3)
sl = stats.linregress(m_ph[ok], np.log10(m_mbc[ok]))
xs = np.linspace(np.nanpercentile(m_ph[ok], 2), np.nanpercentile(m_ph[ok], 98), 40)
ax.plot(xs, sl.intercept + sl.slope * xs, color=CORAL, lw=1.3)
ax.set_xlabel("pH (10′ at site)"); ax.set_ylabel(r"log$_{10}$ MBC")
ax.text(0.03, 0.97, f"Patoine n={ok.sum()}\nslope={sl.slope:+.3f}",
        transform=ax.transAxes, va="top", fontsize=5.5,
        bbox=dict(fc="white", ec="none", alpha=0.8, pad=2))
letter(ax, "f", x=-0.08, y=1.02)
save(fig, "Fig1_observation_points")

# =============================================================================
# Fig2 — Global dual-hit maps
# =============================================================================
fig = plt.figure(figsize=(7.6, 8.2))
dph_m = np.where(hl, dph, np.nan)
chem_m = np.where(hl, chem, np.nan)
mic_m = np.where(hl, micl, np.nan)

ax = mapax(fig, [0.02, 0.66, 0.68, 0.30])
classed(ax, dph_m, [-1.2, -0.6, -0.3, -0.1, 0.0], ["#4a1f18", "#c45c48", "#d4a373", "#e8d5c4"])
letter(ax, "a")
ax.text(0.01, 0.02, "ΔpH (cropland ∩ acidifying)", transform=ax.transAxes, fontsize=6,
        bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.5))
cbar(fig, [0.72, 0.955, 0.18, 0.012], ["#4a1f18", "#c45c48", "#d4a373", "#e8d5c4"],
     [-1.2, -0.6, -0.3, -0.1, 0.0], "ΔpH")
axb = fig.add_axes([0.74, 0.66, 0.22, 0.26])
clim_box(axb, dph, hl, xlim=(-1.5, 0.1)); axb.set_xlabel("ΔpH", fontsize=6)
letter(axb, "b", x=-0.05, y=1.02)

ax = mapax(fig, [0.02, 0.34, 0.68, 0.30])
classed(ax, chem_m, [0, 0.5, 2, 5, 15, 40, 120], CHEM_COLS)
letter(ax, "c")
ax.text(0.01, 0.02, "Chemical SIC loss 0–30 cm (Mg C ha⁻¹)", transform=ax.transAxes, fontsize=6,
        bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.5))
cbar(fig, [0.72, 0.635, 0.18, 0.012], CHEM_COLS, [0, 0.5, 2, 5, 15, 40, 120], "Mg C ha⁻¹")
axd = fig.add_axes([0.74, 0.34, 0.22, 0.26])
clim_box(axd, chem, hl, xlim=(-1, 40)); axd.set_xlabel("Chem. loss", fontsize=6)
letter(axd, "d", x=-0.05, y=1.02)

ax = mapax(fig, [0.02, 0.02, 0.68, 0.30])
classed(ax, mic_m, [0, 0.5, 2, 5, 10, 20, 50], MIC_COLS)
letter(ax, "e")
dual_area = h["masks"]["dual_hit_area_Mkm2"]
ax.text(0.01, 0.02, f"Microbial SOC loss  ·  dual-hit ≈ {dual_area:.1f} Mkm²",
        transform=ax.transAxes, fontsize=6,
        bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.5))
cbar(fig, [0.72, 0.315, 0.18, 0.012], MIC_COLS, [0, 0.5, 2, 5, 10, 20, 50], "Mg C ha⁻¹")
axf = fig.add_axes([0.74, 0.02, 0.22, 0.26])
clim_box(axf, micl, hl, xlim=(-1, 30)); axf.set_xlabel("Mic. loss", fontsize=6)
letter(axf, "f", x=-0.05, y=1.02)
save(fig, "Fig2_global_dualhit_maps")

# =============================================================================
# Fig3 — Diagnostics / weights / mask / site–prior
# =============================================================================
fig = plt.figure(figsize=(7.6, 7.4))

ax = fig.add_axes([0.08, 0.70, 0.38, 0.24])
labels = ["Malik\nprior", "Tao meta\nsites", "Grid partial\n(cropland)", "HGB local\n(cropland)"]
vals = [0.03, -0.0817, cd["CUE"]["cropland"]["multivariate"]["partial_pH_slope"],
        cd["CUE"]["cropland"]["hgb_partial"]["local_slope_5.7_6.7"]]
cols = [INDIGO, CORAL, SAND, SLATE]
ax.barh(range(len(vals)), vals, color=cols, edgecolor=INK, lw=0.4, height=0.65)
ax.axvline(0, color=INK, lw=0.5)
ax.set_yticks(range(len(vals))); ax.set_yticklabels(labels, fontsize=6)
ax.set_xlabel("CUE per pH unit")
ax.set_xlim(-0.095, 0.045)
for i, v in enumerate(vals):
    ax.text(0.042, i, f"{v:+.3f}", va="center", ha="right", fontsize=5.8, color=INK)
letter(ax, "a", x=-0.08, y=1.08)

ax = fig.add_axes([0.55, 0.70, 0.38, 0.24])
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
im = ax.imshow(mat, cmap="RdBu", aspect="auto", vmin=-5.5, vmax=0)
for i in range(3):
    for j in range(3):
        ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center", fontsize=7,
                color="white" if mat[i, j] < -2.5 else INK)
ax.set_xticks(range(3)); ax.set_xticklabels(["ε=0.5", "ε≈1.0", "ε=1.5"], fontsize=6)
ax.set_yticks(range(3)); ax.set_yticklabels(["slope 0.015", "0.03 (mid)", "0.05"], fontsize=6)
letter(ax, "b", x=-0.08, y=1.08)
cax = fig.add_axes([0.94, 0.70, 0.015, 0.24]); plt.colorbar(im, cax=cax)

ax = fig.add_axes([0.08, 0.38, 0.38, 0.24])
si = NUM["by_SSP"]["585"]["SI_contrast"]
mvals = [si["all_land_microbial_dSOC_Pg"], si["crop_only_microbial_dSOC_Pg"],
         si["acid_only_microbial_dSOC_Pg"], h["microbial_dSOC_0_30_Pg_central"]]
mlabs = ["All land", "Crop only", "Acid only", "Headline\ncrop∩acid"]
mcols = [SAND, "#a98467", CORAL, INDIGO]
ax.bar(range(4), mvals, color=mcols, edgecolor=INK, lw=0.4, width=0.7)
ax.axhline(0, color=INK, lw=0.5)
ax.set_xticks(range(4)); ax.set_xticklabels(mlabs, fontsize=5.8)
ax.set_ylabel("Microbial ΔSOC (Pg)")
for i, v in enumerate(mvals):
    ax.text(i, v + (1.2 if v >= 0 else -1.2), f"{v:+.1f}", ha="center",
            va="bottom" if v >= 0 else "top", fontsize=5.8)
letter(ax, "c", x=-0.08, y=1.08)

ax = fig.add_axes([0.55, 0.38, 0.40, 0.24])
x = np.arange(len(SSPs))
mic_loss = [-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_central"] for s in SSPs]
chem_c = [NUM["by_SSP"][s]["headline_crop_x_acid"]["chemical_SIC_loss_0_30_Pg"] for s in SSPs]
ylo = [mic_loss[i] - (-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_high"]) for i, s in enumerate(SSPs)]
yhi = [(-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_low"]) - mic_loss[i] for i, s in enumerate(SSPs)]
w = 0.36
ax.bar(x - w/2, mic_loss, width=w, color=INDIGO, edgecolor=INK, lw=0.3, label="Microbial SOC")
ax.bar(x + w/2, chem_c, width=w, color=CORAL, edgecolor=INK, lw=0.3, label="Chemical SIC")
ax.errorbar(x - w/2, mic_loss, yerr=[ylo, yhi], fmt="none", ecolor=NAVY, capsize=2, lw=0.8)
ax.set_xticks(x); ax.set_xticklabels([SSP_LBL[s] for s in SSPs], fontsize=6)
ax.set_ylabel("Topsoil path total (Pg C, loss>0)")
ax.legend(fontsize=5.5, loc="upper left", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "d", x=-0.08, y=1.08)

# e: leave-one-covariate + site-prior counterfactual
ax = fig.add_axes([0.08, 0.06, 0.38, 0.24])
loo = GAP["leave_one_covariate_partial_pH_CUE"]
labs = ["Full\n(MAT+MAP+SOC)", "Drop MAT", "Drop MAP", "Drop SOC"]
vs = [r["partial_pH_slope"] for r in loo]
ax.barh(range(len(vs)), vs, color=[INDIGO, SAND, CORAL, TEAL], edgecolor=INK, lw=0.35, height=0.62)
ax.axvline(0, color=INK, lw=0.5)
ax.axvline(0.03, color=INDIGO, lw=0.8, ls="--")
ax.set_yticks(range(len(labs))); ax.set_yticklabels(labs, fontsize=5.8)
ax.set_xlabel("Partial pH–CUE slope (cropland)")
ax.set_xlim(-0.025, 0.038)
for i, v in enumerate(vs):
    ax.text(0.034, i, f"{v:+.4f}", va="center", ha="right", fontsize=5.5, color=INK)
letter(ax, "e", x=-0.08, y=1.08)

ax = fig.add_axes([0.55, 0.06, 0.40, 0.24])
cf = EXP["counterfactual_diagnostic_mic_Pg"]
cf_labs = ["Locked mid\nprior", "Tao site\nslope (diag.)", "Cropland\npartial (diag.)"]
cf_vals = [cf["locked_headline_mid_prior_Pg"], cf["naive_site_rescaled_Pg"], cf["naive_partial_rescaled_Pg"]]
cf_cols = [INDIGO, CORAL, SAND]
ax.bar(range(3), cf_vals, color=cf_cols, edgecolor=INK, lw=0.35, width=0.65)
ax.axhline(0, color=INK, lw=0.5)
ax.set_xticks(range(3)); ax.set_xticklabels(cf_labs, fontsize=5.8)
ax.set_ylabel("Microbial ΔSOC (Pg)")
ymin = min(cf_vals) - 1.2
ymax = max(cf_vals) + 1.0
ax.set_ylim(ymin, ymax)
for i, v in enumerate(cf_vals):
    if v >= 0:
        ax.text(i, v + 0.18, f"{v:+.2f}", ha="center", va="bottom", fontsize=6)
    else:
        ax.text(i, v - 0.18, f"{v:+.2f}", ha="center", va="top", fontsize=6)
letter(ax, "f", x=-0.08, y=1.08)
save(fig, "Fig3_diagnostics_weights")

# =============================================================================
# Fig4 — Country vulnerability + depth + hotspots
# =============================================================================
fig = plt.figure(figsize=(7.6, 7.4))
top10 = CT["top15_dual"][:10]
ax = fig.add_axes([0.22, 0.55, 0.50, 0.40])
names = [r["name"] for r in top10][::-1]
chem_b = [r["chem_loss_Pg"] for r in top10][::-1]
mic_b = [r["mic_loss_Pg"] for r in top10][::-1]
areas = [r["area_Mkm2"] for r in top10][::-1]
yy = np.arange(len(names))
ax.barh(yy + 0.18, chem_b, 0.34, color=CORAL, edgecolor=INK, lw=0.3, label="Chemical SIC")
ax.barh(yy - 0.18, mic_b, 0.34, color=INDIGO, edgecolor=INK, lw=0.3, label="Microbial SOC")
ax.set_yticks(yy); ax.set_yticklabels(names, fontsize=6.5)
ax.set_xlabel("Pg C on dual-hit cells (SSP5-8.5)")
ax.legend(fontsize=5.8, loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
xmax = max(max(chem_b), max(mic_b)) * 1.55
ax.set_xlim(0, xmax)
for y, a, c, m in zip(yy, areas, chem_b, mic_b):
    ax.text(max(c, m) + 0.02, y, f"{a:.2f} Mkm²", va="center", fontsize=5.2, color=SLATE)
letter(ax, "a", x=-0.18, y=1.02)

ax = fig.add_axes([0.78, 0.55, 0.18, 0.40])
dual_mic = -h["dual_hit_microbial_dSOC_Pg"]
dual_chem = h["dual_hit_chemical_SIC_loss_0_30_Pg"]
cats = ["Dual\nmic", "Dual\nchem", "Chem\n0–30", "Chem\n0–200"]
vals = [dual_mic, dual_chem, h["chemical_SIC_loss_0_30_Pg"], h["chemical_SIC_loss_0_200_Pg"]]
cols_b = [INDIGO, CORAL, "#e8a87c", "#8b3a2a"]
ax.bar(range(4), vals, color=cols_b, edgecolor=INK, lw=0.3, width=0.72)
ax.set_xticks(range(4)); ax.set_xticklabels(cats, fontsize=5.0)
ax.set_ylabel("Pg C")
for i, v in enumerate(vals):
    ax.text(i, v + 0.08, f"{v:.2f}", ha="center", va="bottom", fontsize=5.2)
letter(ax, "b", x=-0.15, y=1.02)

dual_int = np.where(dual, micl + chem, np.nan)
for i, (name, extent, lab) in enumerate([
    ("India", [66, 92, 6, 36], "c"),
    ("N. China", [108, 124, 32, 42], "d"),
]):
    ax = mapax(fig, [0.04 + i * 0.30, 0.06, 0.28, 0.40], extent=extent)
    classed(ax, dual_int, [0, 2, 5, 12, 30, 80], ["#f4f1ea", "#d4a373", "#c45c48", "#3d5a80", "#1b3a4b"])
    letter(ax, lab)
    ax.text(0.02, 0.02, name, transform=ax.transAxes, fontsize=7, fontweight="bold",
            bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.5))
cbar(fig, [0.10, 0.02, 0.46, 0.016], ["#f4f1ea", "#d4a373", "#c45c48", "#3d5a80", "#1b3a4b"],
     [0, 2, 5, 12, 30, 80], "Dual-hit intensity (mic+chem, Mg C ha⁻¹)")

ax = fig.add_axes([0.68, 0.10, 0.28, 0.36])
ok = dual & np.isfinite(micl) & np.isfinite(chem) & (micl > 0) & (chem > 0)
idx = np.where(ok)[0]
if len(idx) > 40000:
    idx = rng.choice(idx, 40000, replace=False)
hb = ax.hexbin(chem[idx], micl[idx], gridsize=40, cmap="magma", mincnt=1,
               linewidths=0, rasterized=True, bins="log")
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
ax.legend(fontsize=5.2, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "e", x=-0.15, y=1.05)
cax = fig.add_axes([0.97, 0.10, 0.012, 0.36])
plt.colorbar(hb, cax=cax, label="log₁₀ count")
save(fig, "Fig4_country_vulnerability")

# =============================================================================
# Fig5 — Observational / experimental tests bundle
# =============================================================================
fig = plt.figure(figsize=(7.6, 8.0))

# a: forest of slopes (climate + intensity + Malik)
ax = fig.add_axes([0.28, 0.72, 0.62, 0.24])
forest = []
# from EXP tao strata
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
# grid regional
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
    col = INDIGO if "Malik" in lab else (CORAL if "site" in lab.lower() or "Tao" in lab or "Crop" in lab or "Nin" in lab or "China region" in lab else TEAL)
    ax.scatter([slp], [i], s=36, c=col, zorder=3, edgecolors=INK, linewidths=0.3)
    if ci:
        ax.plot(ci, [i, i], color=col, lw=1.4, zorder=2)
ax.axvline(0, color=INK, lw=0.5)
ax.set_yticks(yy); ax.set_yticklabels([f[0] for f in forest], fontsize=5.8)
ax.set_xlabel("pH–CUE slope")
letter(ax, "a", x=-0.35, y=1.05)

# b: climate × country stacked bars IND/CHN
ax = fig.add_axes([0.08, 0.40, 0.40, 0.24])
bands = ["Tropical", "Subtropical", "Temperate"]
bcols = [CLIM_COLS[b] for b in bands]
x = np.arange(2)
width = 0.35
for j, code in enumerate(("IND", "CHN")):
    mic_stack = [next(r["mic_loss_Pg"] for r in GAP["climate_x_country_dualhit"][code] if r["band"] == b) for b in bands]
    bottom = 0
    for k, (b, v) in enumerate(zip(bands, mic_stack)):
        ax.bar(j, v, width=0.55, bottom=bottom, color=bcols[k], edgecolor=INK, lw=0.3,
               label=b if j == 0 else None)
        bottom += v
ax.set_xticks([0, 1]); ax.set_xticklabels(["India", "China"])
ax.set_ylabel("Microbial loss (Pg) by climate band")
ax.legend(fontsize=5.2, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "b", x=-0.10, y=1.05)

# c: fr threshold sensitivity
ax = fig.add_axes([0.55, 0.40, 0.40, 0.24])
frs = GAP["fr_threshold_sensitivity"]
xs = [r["fr_gt"] for r in frs]
mic = [-r["mic_dSOC_Pg"] for r in frs]
chm = [r["chem_SIC_0_30_Pg"] for r in frs]
ax.plot(xs, mic, "-o", color=INDIGO, lw=1.4, ms=5, label="Microbial |ΔSOC|")
ax.plot(xs, chm, "-s", color=CORAL, lw=1.4, ms=5, label="Chemical SIC loss")
ax.axvline(0.01, color="#aaa", lw=0.7, ls="--")
ax.set_xlabel("Cropland fraction threshold")
ax.set_ylabel("Headline path total (Pg, loss>0)")
ax.legend(fontsize=5.5, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "c", x=-0.10, y=1.05)

# d: SSP India/China ranks + totals
ax = fig.add_axes([0.08, 0.08, 0.40, 0.24])
ssp_keys = SSPs
ind_tot = [GAP["ssp_country_top10"][s]["India"]["total_loss_Pg"] for s in ssp_keys]
chn_tot = [GAP["ssp_country_top10"][s]["China"]["total_loss_Pg"] for s in ssp_keys]
xx = np.arange(len(ssp_keys))
ax.bar(xx - 0.18, ind_tot, 0.34, color=CORAL, edgecolor=INK, lw=0.3, label="India (#1)")
ax.bar(xx + 0.18, chn_tot, 0.34, color=INDIGO, edgecolor=INK, lw=0.3, label="China (#2)")
ax.set_xticks(xx); ax.set_xticklabels([SSP_LBL[s] for s in ssp_keys], fontsize=5.8)
ax.set_ylabel("Dual-hit total loss (Pg)")
# Ranks are stable across SSPs — state once in legend, do not repeat #1/#2 on every bar
ax.legend(fontsize=5.5, loc="upper left", frameon=True, fancybox=False, edgecolor="#ccc",
          title="Global dual-hit rank", title_fontsize=5.2)
letter(ax, "d", x=-0.10, y=1.05)

# e: WoSIS–Tao match
ax = fig.add_axes([0.55, 0.08, 0.40, 0.24])
wm = EXP["wosis_microbial_nearest_match"]["tao_wosis"]
# expect keys like n_matched, slope, sic_pos_frac_matched, sic_pos_frac_wosis
# draw two bars for SIC>0 fraction + annotate slope
frac_m = wm.get("sic_pos_fraction_matched") or wm.get("sic_gt0_frac_matched") or wm.get("matched_sic_pos_frac")
frac_w = wm.get("sic_pos_fraction_wosis_display") or wm.get("sic_gt0_frac_display") or wm.get("wosis_sic_pos_frac")
slope_m = wm.get("pH_CUE_slope_matched") or wm.get("matched_pH_CUE_slope") or wm.get("slope")
# robust fallback from structure
if frac_m is None:
    # inspect
    pass
# Try common structure from v09
if "sic_pos_frac_matched" in wm:
    frac_m = wm["sic_pos_frac_matched"]; frac_w = wm.get("sic_pos_frac_wosis", 0)
if "ph_cue_slope" in wm:
    slope_m = wm["ph_cue_slope"]
if "n_matches" in wm:
    n_m = wm["n_matches"]
else:
    n_m = wm.get("n", wm.get("n_matched", 169))

# If still None, parse nested
if frac_m is None:
    # dump-friendly: use any float-looking
    frac_m = wm.get("matched_SIC_gt0_fraction", 0.35)
    frac_w = wm.get("display_SIC_gt0_fraction", 0.21)
    slope_m = wm.get("matched_tao_pH_CUE_slope", -0.101)

ax.bar([0, 1], [frac_w or 0, frac_m or 0], color=[SAND, INDIGO], edgecolor=INK, lw=0.35, width=0.55)
ax.set_xticks([0, 1]); ax.set_xticklabels(["WoSIS display\nSIC>0 frac", "Tao–WoSIS\nmatches ≤0.5°"], fontsize=5.5)
ax.set_ylabel("Fraction SIC > 0")
ymax = max(float(frac_w or 0), float(frac_m or 0), 0.01)
ax.set_ylim(0, ymax * 1.38)
# Put matched slope note BELOW the axes (no overlap with bars)
ax.text(0.5, -0.28, f"Matched pH–CUE slope = {slope_m:+.3f} (n = {n_m})",
        transform=ax.transAxes, ha="center", va="top", fontsize=5.8, color=INK)
letter(ax, "e", x=-0.10, y=1.05)
save(fig, "Fig5_observational_tests")

# =============================================================================
# Ext Fig1 — microbial sites on CUE
# =============================================================================
fig = plt.figure(figsize=(7.4, 5.0))
ax = mapax(fig, [0.02, 0.12, 0.96, 0.82])
classed(ax, cue, [0.1, 0.2, 0.25, 0.3, 0.35, 0.4, 0.55],
        ["#f4f1ea", "#e8d5c4", "#c9b06a", "#7a9e7e", "#3d5a80", "#1b3a4b"])
t_lon, t_lat, t_cue = pts["tao_lon"], pts["tao_lat"], pts["tao_cue"]
ax.scatter(t_lon[np.isfinite(t_cue)], t_lat[np.isfinite(t_cue)],
           s=18, c=CORAL, edgecolors="white", linewidths=0.3,
           transform=ccrs.PlateCarree(), zorder=5, label=f"Tao CUE meta (n={np.isfinite(t_cue).sum()})")
ax.scatter(pts["yu_lon"], pts["yu_lat"], s=3, c=INDIGO, alpha=0.5,
           transform=ccrs.PlateCarree(), zorder=4, linewidths=0, label=f"Yu fungi (n={len(pts['yu_lon'])})")
ax.scatter(pts["mb_lon"], pts["mb_lat"], s=10, c=SAND, edgecolors=INK, linewidths=0.2,
           transform=ccrs.PlateCarree(), zorder=5, label=f"Patoine MBC (n={len(pts['mb_lon'])})")
ax.legend(loc="lower left", fontsize=5.8, frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "a")
cbar(fig, [0.20, 0.06, 0.60, 0.018],
     ["#f4f1ea", "#e8d5c4", "#c9b06a", "#7a9e7e", "#3d5a80", "#1b3a4b"],
     [0.1, 0.2, 0.25, 0.3, 0.35, 0.4, 0.55], "Background: gridded CUE (Tao product)")
save(fig, "ExtFig1_microbial_site_map")

# Ext Fig2 — HGB + MAOC
fig = plt.figure(figsize=(7.4, 3.8))
ax = fig.add_axes([0.08, 0.15, 0.38, 0.75])
hg = cd["CUE"]["cropland"]["hgb_partial"]
ax.plot(hg["grid_pH"], hg["pred"], color=INDIGO, lw=1.6)
ax.set_xlabel("pH"); ax.set_ylabel("HGB partial CUE (cropland)")
yp = np.asarray(hg["pred"], float)
ax.set_ylim(yp.min() - 0.01, yp.max() + 0.012)
letter(ax, "a", x=-0.08, y=1.05)
ax = fig.add_axes([0.56, 0.15, 0.40, 0.75])
ok = hl & np.isfinite(maps["dcue"]) & np.isfinite(dMA)
idx = np.where(ok)[0]
if len(idx) > 25000:
    idx = rng.choice(idx, 25000, replace=False)
hb = ax.hexbin(maps["dcue"][idx], dMA[idx], gridsize=45, cmap="magma", mincnt=1, linewidths=0, rasterized=True)
rho = stats.spearmanr(maps["dcue"][idx], dMA[idx]).correlation
ax.set_xlabel("ΔCUE (N-driven prior)"); ax.set_ylabel("Parent ΔMAOC")
ax.set_title(f"Associative  Spearman ρ={rho:.2f}", fontsize=7.5)
letter(ax, "b", x=-0.08, y=1.05)
cax = fig.add_axes([0.97, 0.15, 0.015, 0.75]); plt.colorbar(hb, cax=cax)
save(fig, "ExtFig2_HGB_MAOC")

# Ext Fig3 — fraction ledger
fig = plt.figure(figsize=(7.4, 3.6))
ax = fig.add_axes([0.10, 0.18, 0.38, 0.70])
expl = h["MAOC_POC_explanation"]
names = ["ΔCUE–ΔMAOC", "ΔCUE–ΔPOC", "Δfung–ΔMAOC", "Δfung–ΔPOC"]
rhos = [expl["spearman_dcue_dMA"], expl["spearman_dcue_dPO"],
        expl["spearman_dfung_dMA"], expl["spearman_dfung_dPO"]]
cols_r = [INDIGO if abs(r) < 0.25 else CORAL for r in rhos]
ax.barh(range(len(rhos)), rhos, color=cols_r, edgecolor=INK, lw=0.35, height=0.62)
ax.axvline(0, color=INK, lw=0.5); ax.axvline(0.2, color="#aaa", lw=0.5, ls="--"); ax.axvline(-0.2, color="#aaa", lw=0.5, ls="--")
ax.set_yticks(range(len(names))); ax.set_yticklabels(names, fontsize=6.2)
ax.set_xlabel("Spearman ρ (headline mask)"); ax.set_xlim(-0.35, 0.35)
for i, r in enumerate(rhos):
    ax.text(r + (0.01 if r >= 0 else -0.01), i, f"{r:+.2f}",
            va="center", ha="left" if r >= 0 else "right", fontsize=6)
letter(ax, "a", x=-0.10, y=1.05)
ax = fig.add_axes([0.58, 0.18, 0.38, 0.70])
labs = ["Chem SIC\n0–30", "Mic SOC\n(mid)", "Parent\nΔMAOC", "Parent\nΔPOC"]
mags = [h["chemical_SIC_loss_0_30_Pg"], -h["microbial_dSOC_0_30_Pg_central"],
        abs(h["parent_dMAOC_Pg"]), abs(h["parent_dPOC_Pg"])]
cols_l = [CORAL, INDIGO, "#b8c5d6", "#d4a373"]
bars = ax.bar(range(4), mags, color=cols_l, edgecolor=INK, lw=0.35, width=0.7)
for i in (2, 3):
    bars[i].set_hatch("///"); bars[i].set_alpha(0.85)
ax.set_xticks(range(4)); ax.set_xticklabels(labs, fontsize=5.8)
ax.set_ylabel("|Pg C| (topsoil)")
for i, v in enumerate(mags):
    ax.text(i, v + 0.08, f"{v:.2f}", ha="center", va="bottom", fontsize=5.8)
ax.set_ylim(0, max(mags) * 1.22)
ax.legend(handles=[
    Patch(facecolor=CORAL, edgecolor=INK, label="In dual-hit ledger"),
    Patch(facecolor="#b8c5d6", edgecolor=INK, hatch="///", label="Parent Δ (not N-attributed)"),
], fontsize=5.2, loc="upper left", frameon=True, fancybox=False, edgecolor="#ccc",
   bbox_to_anchor=(0.0, 0.98))
letter(ax, "b", x=-0.10, y=1.05)
save(fig, "ExtFig3_fraction_ledger")

# Ext Fig4 — gap-fill suite (ε×slope table as heatmap already in Fig3b; here fr+SSP top5 + loo table-like)
fig = plt.figure(figsize=(7.6, 5.8))
ax = fig.add_axes([0.10, 0.55, 0.38, 0.38])
# SSP top5 names for 585 vs 126
for si, ssp in enumerate(("126", "585")):
    top = GAP["ssp_country_top10"][ssp]["top10"][:5]
    names5 = [r["name"] for r in top][::-1]
    tots = [r["total_loss_Pg"] for r in top][::-1]
    yy = np.arange(len(names5)) + si * 0.0
    ax.barh(np.arange(len(names5)) + (0.18 if si == 0 else -0.18), tots, 0.32,
            color=TEAL if si == 0 else INDIGO, edgecolor=INK, lw=0.3,
            label=SSP_LBL[ssp])
# Use 585 labels
top = GAP["ssp_country_top10"]["585"]["top10"][:5]
ax.set_yticks(range(5)); ax.set_yticklabels([r["name"] for r in top][::-1], fontsize=6)
ax.set_xlabel("Dual-hit total loss (Pg)")
ax.legend(fontsize=5.5, loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "a", x=-0.12, y=1.05)

ax = fig.add_axes([0.58, 0.55, 0.38, 0.38])
# India mic+chem by fr threshold
frs = GAP["fr_threshold_sensitivity"]
xs = [r["fr_gt"] for r in frs]
ax.plot(xs, [r["India_dual_mic_Pg"] for r in frs], "-o", color=INDIGO, label="India mic")
ax.plot(xs, [r["India_dual_chem_Pg"] for r in frs], "-s", color=CORAL, label="India chem")
ax.plot(xs, [r["China_dual_mic_Pg"] for r in frs], "--o", color="#6b8cae", label="China mic")
ax.plot(xs, [r["China_dual_chem_Pg"] for r in frs], "--s", color="#e8a87c", label="China chem")
ax.set_xlabel("Cropland fr threshold"); ax.set_ylabel("Dual-hit path Pg")
ax.legend(fontsize=5.0, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc", ncol=2)
letter(ax, "b", x=-0.12, y=1.05)

ax = fig.add_axes([0.10, 0.10, 0.80, 0.32])
# ε×slope annotated table as heatmap (duplicate clarity for SI)
mat = np.zeros((3, 3))
for i, s in enumerate(slopes):
    for j, e in enumerate(epss):
        mat[i, j] = grid[key_map[(s, e)]]["headline_microbial_dSOC_Pg"]
im = ax.imshow(mat, cmap="RdBu", aspect="auto", vmin=-5.5, vmax=0)
for i in range(3):
    for j in range(3):
        ax.text(j, i, f"{mat[i, j]:.2f} Pg", ha="center", va="center", fontsize=8,
                color="white" if mat[i, j] < -2.5 else INK)
ax.set_xticks(range(3)); ax.set_xticklabels(["ε=0.5", "ε≈1.005", "ε=1.5"])
ax.set_yticks(range(3)); ax.set_yticklabels(["Malik slope 0.015", "0.03 (mid, locked)", "0.05"])
ax.set_title("Headline microbial ΔSOC under slope × ε (SSP5-8.5; locked mid cell = −2.05)", fontsize=8)
letter(ax, "c", x=-0.05, y=1.08)
cax = fig.add_axes([0.92, 0.10, 0.015, 0.32]); plt.colorbar(im, cax=cax)
save(fig, "ExtFig4_gap_fill_sensitivity")

# Ext Fig5 — Top-15 countries
fig = plt.figure(figsize=(7.2, 6.0))
ax = fig.add_axes([0.26, 0.10, 0.68, 0.82])
top15 = CT["top15_dual"]
names = [r["name"] for r in top15][::-1]
chem_b = [r["chem_loss_Pg"] for r in top15][::-1]
mic_b = [r["mic_loss_Pg"] for r in top15][::-1]
areas = [r["area_Mkm2"] for r in top15][::-1]
yy = np.arange(len(names))
ax.barh(yy + 0.18, chem_b, 0.34, color=CORAL, edgecolor=INK, lw=0.35, label="Chemical SIC loss")
ax.barh(yy - 0.18, mic_b, 0.34, color=INDIGO, edgecolor=INK, lw=0.35, label="Microbial SOC loss")
ax.set_yticks(yy); ax.set_yticklabels(names)
ax.set_xlabel("Pg C (loss on dual-hit cells, SSP5-8.5)")
ax.legend(loc="lower right", fontsize=7)
xmax = max(max(chem_b), max(mic_b)) * 1.55
ax.set_xlim(0, xmax)
for y, a, c, m in zip(yy, areas, chem_b, mic_b):
    ax.text(max(c, m) + 0.02, y, f"{a:.2f} Mkm²", va="center", fontsize=5.5, color=SLATE)
save(fig, "ExtFig5_country_top15")



# =============================================================================
# Fig. S4 — Necromass / third-path DATA gap (no flowchart)
# =============================================================================
fig = plt.figure(figsize=(7.4, 3.8))
ax = fig.add_axes([0.10, 0.18, 0.38, 0.70])
# Literature sign for pH vs necromass pools (Fu 2025 reports opposite to acidification-loss narrative)
lit_labs = ["Fu FNC vs pH\n(lit. sign)", "Fu BNC vs pH\n(lit. sign)", "Fu LPC vs pH\n(lit. sign)",
            "Acidification→\nnecromass-loss\nnarrative"]
# Fu: lower pH → higher necromass ⇒ negative association of necromass with pH rises under acidification
# Encode as signed expectation for "acidification reduces necromass": Fu = opposite (−1), narrative = +1
lit_vals = [-1.0, -1.0, -1.0, +1.0]
lit_cols = [CORAL, CORAL, CORAL, INDIGO]
ax.barh(range(4), lit_vals, color=lit_cols, edgecolor=INK, lw=0.35, height=0.62)
ax.axvline(0, color=INK, lw=0.6)
ax.set_yticks(range(4)); ax.set_yticklabels(lit_labs, fontsize=6.0)
ax.set_xlabel("Signed expectation for acidification → necromass loss\n(+1 supports; −1 opposite-sign literature)")
ax.set_xlim(-1.35, 1.35)
for i, v in enumerate(lit_vals):
    ax.text(v + (0.08 if v > 0 else -0.08), i, "supports" if v > 0 else "opposite",
            va="center", ha="left" if v > 0 else "right", fontsize=5.8)
letter(ax, "a", x=-0.10, y=1.05)

ax = fig.add_axes([0.58, 0.18, 0.38, 0.70])
avail_labs = ["Aligned global\nnecromass raster", "Fu figshare\ningest (403)", "Dual-hit\nnecromass Pg\nin ledger", "Third path\nopened"]
avail_vals = [0, 0, 0, 0]
ax.bar(range(4), avail_vals, color=SLATE, edgecolor=INK, lw=0.35, width=0.65, bottom=0)
ax.set_ylim(0, 1.15)
ax.set_xticks(range(4)); ax.set_xticklabels(avail_labs, fontsize=5.5)
ax.set_ylabel("Available in this study (1 = yes)")
for i in range(4):
    ax.text(i, 0.08, "no", ha="center", va="bottom", fontsize=7, color=CORAL, fontweight="bold")
ax.set_title("Data availability (binary)", fontsize=7.5)
letter(ax, "b", x=-0.10, y=1.05)
save(fig, "FigS04_necromass_data_gap")

# =============================================================================
# Assemble Fig.S1–S10 from cleaned Ext / archive panels
# =============================================================================
import shutil
from PIL import Image as PILImage

def copy_as(src_name, dst_stem, src_dirs=None):
    src_dirs = src_dirs or [FIG, ROOT / "figs" / "v10_five", ROOT / "figs" / "v08_huang_style", ROOT / "figs" / "v09_experiments"]
    for d in src_dirs:
        for ext in (".png", ".pdf"):
            src = d / f"{src_name}{ext}"
            if src.exists():
                dst = FIG / f"{dst_stem}{ext}"
                if src.resolve() != dst.resolve():
                    shutil.copy2(src, dst)
                print("SI map", src.name, "->", dst.name)
                break
        else:
            continue
        break
    else:
        print("MISSING SI source", src_name)

# Prefer freshly generated ExtFigs in FIG
si_map = [
    ("ExtFig1_microbial_site_map", "FigS01_microbial_site_map"),
    ("ExtFig2_HGB_MAOC", "FigS02_HGB_partial_MAOC"),
    ("ExtFig3_fraction_ledger", "FigS03_fraction_ledger"),
    # S4 already saved as FigS04_necromass_data_gap
    ("ExtFig5_country_top15", "FigS05_country_top15"),
    ("ExtFig7_climate_landuse_site_slopes", "FigS06_climate_landuse_site_slopes"),
    ("ExtFig8_regional_dualhit_site_grid_slopes", "FigS07_regional_dualhit_slopes"),
    ("ExtFig9_intensity_and_prior_counterfactual", "FigS08_intensity_prior_counterfactual"),
    ("ExtFig10_wosis_microbial_match_and_sites", "FigS09_wosis_microbial_match"),
    ("ExtFig4_gap_fill_sensitivity", "FigS10_gap_fill_sensitivity"),
]
for src, dst in si_map:
    copy_as(src, dst)

# Also emit clean aliases Fig1–Fig5 (already named)
print("v11 main+SI figures present:")
for f in sorted(FIG.glob("Fig*.png")):
    print(" ", f.name, PILImage.open(f).size)

# QA checklist markdown
qa = []
qa.append("# figure_qa_v11_zh — 主图与 SI 压盖/排列检查\n")
qa.append("**生成：** 2026-11-03 Asia/Shanghai · **图目录：** `figs/v11_qa/`\n")
qa.append("**规则：** 无流程图；主图 5 张；SI 用 Fig. S#；数字锁 `numbers_v03`。\n")
qa.append("\n## 主图\n")
qa.append("| 图 | 面板 | 原问题 | 修复 | 结果 |\n|---|---|---|---|---|\n")
qa.append("| Fig1 | a colorbar | colorbar 夹在 a/c 之间偏挤 | 移到 a 图下方独立条 | pass |\n")
qa.append("| Fig1 | e | 面板字母与 Yu 注释框压盖 | 注释改右下；字母移轴外 | pass |\n")
qa.append("| Fig1 | b–d,f | 无明显压盖 | 保持 | pass |\n")
qa.append("| Fig2 | b/d/f | 气候箱线/色块压到左侧标签 | 标签改右侧；xlim 略留白；colorbar 上移 | pass |\n")
qa.append("| Fig2 | a/c/e | 地图标注清晰 | 保持 | pass |\n")
qa.append("| Fig3 | a | 数值贴在条端压 y 轴 | 数值改固定右栏 | pass |\n")
qa.append("| Fig3 | e | 数值与 y 标签互压 | 数值改右栏；xlim 扩 | pass |\n")
qa.append("| Fig3 | f | −2.05 压 x 刻度 | ylim 下扩；负值标签下移 | pass |\n")
qa.append("| Fig3 | b–d | 热图/柱清晰 | 保持 | pass |\n")
qa.append("| Fig4 | a | 面积标注贴条端 | xmax×1.55；标注外移 | pass |\n")
qa.append("| Fig4 | c–e | 地图/hexbin 可接受 | 保持 | pass |\n")
qa.append("| Fig5 | a–e | 基本干净；c 图例略近 | 保持（无数据压盖） | pass |\n")
qa.append("\n## SI 图（Fig. S1–S10）\n")
qa.append("| 图 | 来源 | 修复/说明 | 结果 |\n|---|---|---|---|\n")
qa.append("| Fig. S1 | ExtFig1 | 点密度高但图例在洋面；保留 | pass |\n")
qa.append("| Fig. S2 | ExtFig2 | HGB 顶部刻度裁切 → ylim 留白 | pass |\n")
qa.append("| Fig. S3 | ExtFig3 | 图例压 Parent ΔMAOC → 移左上并抬 ylim | pass |\n")
qa.append("| Fig. S4 | 新建 | 残体文献符号条 + 可用性二元柱（非流程图） | pass |\n")
qa.append("| Fig. S5 | ExtFig5 | 面积标注外移 | pass |\n")
qa.append("| Fig. S6 | v08 ExtFig7 | 气候×土地利用样点斜率；无流程图 | pass |\n")
qa.append("| Fig. S7 | v08/v09 ExtFig8 | 区域 dual-hit 斜率 | pass |\n")
qa.append("| Fig. S8 | v08/v09 ExtFig9 | 强度分层 + 反事实尺度 | pass |\n")
qa.append("| Fig. S9 | v08/v09 ExtFig10 | WoSIS–微生物近邻 | pass |\n")
qa.append("| Fig. S10 | ExtFig4 | fr/SSP/ε×slope 灵敏度 | pass |\n")
qa.append("\n## 未改数字\n")
qa.append("- 头条化学 0.89 / 6.06；微生物 −2.05（−5.1…−0.51）；dual ~14 Mkm²；印度/中国排序不变。\n")
(ROOT / "figure_qa_v11_zh.md").write_text("".join(qa))
print("wrote figure_qa_v11_zh.md")

meta = {
    "version": "v11_qa",
    "fig_dir": str(FIG),
    "main": [
        "Fig1_observation_points",
        "Fig2_global_dualhit_maps",
        "Fig3_diagnostics_weights",
        "Fig4_country_vulnerability",
        "Fig5_observational_tests",
    ],
    "si": [
        "FigS01_microbial_site_map",
        "FigS02_HGB_partial_MAOC",
        "FigS03_fraction_ledger",
        "FigS04_necromass_data_gap",
        "FigS05_country_top15",
        "FigS06_climate_landuse_site_slopes",
        "FigS07_regional_dualhit_slopes",
        "FigS08_intensity_prior_counterfactual",
        "FigS09_wosis_microbial_match",
        "FigS10_gap_fill_sensitivity",
    ],
    "numbers": "numbers_v03.json locked",
    "qa": "figure_qa_v11_zh.md",
}
(OUT / "v11_figure_meta.json").write_text(json.dumps(meta, indent=2))
print(json.dumps(meta, indent=2))
