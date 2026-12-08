#!/usr/bin/env python3
"""v08 Huang-style figures (Fig1–4 + Extended).
Numbers locked to numbers_v03.json; maps maps_v02_ssp585.npz;
real points from out/points_v08_bundle.npz.
Palette: indigo/coral/slate (distinct from Huang yellow-brown-teal).
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
from scipy import stats
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm, Normalize
from matplotlib.patches import Rectangle, Patch
from matplotlib.lines import Line2D
import cartopy.crs as ccrs
import cartopy.feature as cfeat

ROOT = Path("/workspace/soil_microbe")
SG = Path("/workspace/soil_global")
OUT = ROOT / "out"
FIG = ROOT / "figs" / "v08_huang_style"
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
INDIGO = "#3d5a80"; SLATE = "#4a5568"; CREAM = "#f4f1ea"
NAVY = "#1b3a4b"; SAND = "#d4a373"; TEALSOFT = "#6b8cae"
CLIM_COLS = {"Tropical": "#c45c48", "Subtropical": "#d4a373",
             "Temperate": "#5b8a72", "Boreal": "#3d5a80"}
DPH_COLS = ["#1b3a4b", "#3d5a80", "#6b8cae", "#b8c5d6", "#e8d5c4", "#d4a373", "#c45c48"]
CHEM_COLS = ["#f4f1ea", "#e8d5c4", "#d4a373", "#c45c48", "#8b3a2a", "#4a1f18"]
MIC_COLS = ["#eef2f6", "#b8c5d6", "#6b8cae", "#3d5a80", "#1b3a4b", "#0d1f2a"]

NUM = json.loads((OUT / "numbers_v03.json").read_text())
SSPs = ["126", "245", "370", "585"]
SSP_LBL = {"126": "SSP1-2.6", "245": "SSP2-4.5", "370": "SSP3-7.0", "585": "SSP5-8.5"}

mask = np.load(SG / "out/v4/mask.npy")
H, W = mask.shape
maps = np.load(OUT / "maps_v02_ssp585.npz")
geo = np.load(ROOT / "data_aligned/cell_geo_meta.npz")
pts = np.load(OUT / "points_v08_bundle.npz")

cue = maps["cue"].astype(np.float64)
fp = maps["fung_prop"].astype(np.float64)
ph = maps["ph"].astype(np.float64)
dph = maps["dph"].astype(np.float64)
dsoc = maps["dsoc_mic"].astype(np.float64)
micl = np.where(np.isfinite(dsoc), -dsoc, np.nan)  # loss > 0
chem = maps["chem_sic_loss_0_30"].astype(np.float64)
crop = maps["crop"].astype(bool)
hl = maps["headline"].astype(bool)
dual = maps["dual"].astype(bool)
dMA = maps["dMA"].astype(np.float64)
dPO = maps["dPO"].astype(np.float64)
area = maps["area"].astype(np.float64)
lat_band = geo["lat_band"]
lat = geo["lat"]; lon = geo["lon"]
h = NUM["headline_SSP585_crop_x_acid"]
hots = h["hotspots"]
cd = NUM["covariate_diagnostics_v03"]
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
    n = len(cols)
    for i, col in enumerate(cols):
        cax.add_patch(Rectangle((i, 0), 1, 1, color=col, lw=0))
    cax.set_xlim(0, n); cax.set_ylim(0, 1); cax.set_yticks([])
    if len(bins) >= 3:
        labs = [f"{b:g}" for b in bins[1:-1]]
        cax.set_xticks(np.arange(1, 1 + len(labs)))
        cax.set_xticklabels(labs, fontsize=5.5)
    for s in cax.spines.values():
        s.set_visible(False)
    cax.set_xlabel(label, fontsize=6.5, labelpad=1)
    return cax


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


def clim_box(ax, values, mask_ok, unit_scale=1.0, xlim=None):
    order = ["Tropical", "Subtropical", "Temperate", "Boreal"]
    data, cols, labels = [], [], []
    for b in order:
        sel = mask_ok & (lat_band == b) & np.isfinite(values)
        if sel.sum() < 20:
            continue
        idx = np.where(sel)[0]
        if len(idx) > 8000:
            idx = rng.choice(idx, 8000, replace=False)
        data.append(values[idx] * unit_scale)
        cols.append(CLIM_COLS[b]); labels.append(b)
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
    ax.set_yticklabels(labels, fontsize=5.5)
    if xlim is not None:
        ax.set_xlim(*xlim)
    ax.axvline(0, color="#888", lw=0.4, ls="--", zorder=0)


print("building v08 Huang-style figures…")

# =============================================================================
# Fig1 — Observational foundation (Huang Fig1 spirit: points first)
# =============================================================================
fig = plt.figure(figsize=(7.6, 8.6))

# a: SIC > 0 points (subsample for speed/clarity)
w_lon, w_lat = pts["wosis_lon"], pts["wosis_lat"]
w_sic, w_ph = pts["wosis_sic"], pts["wosis_ph"]
pos = np.isfinite(w_sic) & (w_sic > 0) & np.isfinite(w_lon)
zero = np.isfinite(w_sic) & (w_sic == 0) & np.isfinite(w_lon)
# subsample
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
cax = fig.add_axes([0.40, 0.70, 0.065, 0.012])
cb = plt.colorbar(sc, cax=cax, orientation="horizontal")
cb.set_label(r"log$_{10}$ SIC", fontsize=5)
cb.ax.tick_params(labelsize=4.5)

ax = mapax(fig, [0.52, 0.68, 0.46, 0.28])
ax.scatter(w_lon[idx_zero], w_lat[idx_zero], c=INDIGO, s=1.2,
           transform=ccrs.PlateCarree(), linewidths=0, alpha=0.55, zorder=3)
letter(ax, "b")
ax.text(0.02, 0.02, f"SIC = 0  (n={zero.sum():,}; shown {len(idx_zero):,})",
        transform=ax.transAxes, fontsize=5.5, color=INK,
        bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.5))

# c: pH–SIC boxplots (Huang 1D spirit)
ax = fig.add_axes([0.08, 0.40, 0.38, 0.22])
bins_ph = [3.5, 5, 6, 7, 8, 9.5]
labs = ["<5", "5–6", "6–7", "7–8", "≥8"]
data = []
ns = []
ok = np.isfinite(w_ph) & np.isfinite(w_sic) & (w_sic >= 0)
for i in range(len(bins_ph) - 1):
    sel = ok & (w_ph >= bins_ph[i]) & (w_ph < bins_ph[i + 1])
    vals = w_sic[sel]
    # plot as log1p for readability but keep raw in box via clip
    data.append(vals)
    ns.append(sel.sum())
bp = ax.boxplot([np.log10(v.clip(1e-3)) for v in data], patch_artist=True, showfliers=False,
                medianprops=dict(color=INK, lw=0.9),
                boxprops=dict(lw=0.5, edgecolor=INK),
                whiskerprops=dict(color=INK, lw=0.5),
                capprops=dict(color=INK, lw=0.5), widths=0.6)
cols_b = ["#b8c5d6", "#6b8cae", "#d4a373", "#c45c48", "#8b3a2a"]
for patch, c in zip(bp["boxes"], cols_b):
    patch.set_facecolor(c); patch.set_alpha(0.9)
ax.set_xticklabels([f"{lb}\nn={n:,}" for lb, n in zip(labs, ns)], fontsize=5.2)
ax.set_ylabel(r"log$_{10}$ SIC (0–30 cm)", fontsize=6.5)
ax.set_xlabel("Soil pH class", fontsize=6.5)
letter(ax, "c", x=-0.08, y=1.05)
ax.text(0.98, 0.05, "WoSIS profiles", transform=ax.transAxes, ha="right", fontsize=5.2, color="#555")

# d: Tao meta pH–CUE (264 sites)
ax = fig.add_axes([0.55, 0.40, 0.40, 0.22])
t_ph, t_cue = pts["tao_ph"], pts["tao_cue"]
t_lon, t_lat = pts["tao_lon"], pts["tao_lat"]
ok = np.isfinite(t_ph) & np.isfinite(t_cue)
ax.scatter(t_ph[ok], t_cue[ok], s=14, c=CORAL, edgecolors=INK, linewidths=0.25, alpha=0.85, zorder=3)
# inset map of sites
sl = stats.linregress(t_ph[ok], t_cue[ok])
xs = np.linspace(np.nanpercentile(t_ph[ok], 2), np.nanpercentile(t_ph[ok], 98), 50)
ax.plot(xs, sl.intercept + sl.slope * xs, color=NAVY, lw=1.4, zorder=4)
# Malik prior reference line (shifted for visual)
ax.plot(xs, np.nanmedian(t_cue[ok]) + 0.03 * (xs - np.nanmedian(t_ph[ok])),
        color=INDIGO, lw=1.2, ls="--", zorder=4, label="Malik prior slope (+0.03)")
ax.plot([], [], color=NAVY, lw=1.4, label=f"site OLS ({sl.slope:+.3f}/pH)")
ax.legend(fontsize=5.2, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
ax.set_xlabel("pH (site)"); ax.set_ylabel("CUE (site)")
ax.text(0.03, 0.05, f"Tao meta sites n={ok.sum()}\nr={sl.rvalue:.2f}",
        transform=ax.transAxes, fontsize=5.5, color="#333")
letter(ax, "d", x=-0.08, y=1.05)

# e: Yu fungi vs pH + MBC vs pH
ax = fig.add_axes([0.08, 0.08, 0.38, 0.26])
y_ph, y_fung = pts["yu_ph"], pts["yu_fung"]
ok = np.isfinite(y_ph) & np.isfinite(y_fung)
# hexbin-like scatter density
hb = ax.hexbin(y_ph[ok], y_fung[ok], gridsize=40, cmap="cividis", mincnt=1, linewidths=0, rasterized=True)
sl = stats.linregress(y_ph[ok], y_fung[ok])
xs = np.linspace(np.nanpercentile(y_ph[ok], 2), np.nanpercentile(y_ph[ok], 98), 40)
ax.plot(xs, sl.intercept + sl.slope * xs, color="white", lw=2.0)
ax.plot(xs, sl.intercept + sl.slope * xs, color=CORAL, lw=1.1)
ax.set_xlabel("pH (10′ at site)"); ax.set_ylabel("Fungal proportion")
ax.text(0.03, 0.97, f"Yu sites n={ok.sum()}\nslope={sl.slope:+.4f}/pH",
        transform=ax.transAxes, va="top", fontsize=5.5, color="white",
        bbox=dict(fc="#222", ec="none", alpha=0.7, pad=2))
letter(ax, "e")
cax = fig.add_axes([0.47, 0.08, 0.012, 0.26]); plt.colorbar(hb, cax=cax); cax.tick_params(labelsize=5)

ax = fig.add_axes([0.58, 0.08, 0.36, 0.26])
m_ph, m_mbc = pts["mb_ph"], pts["mb_mbc"]
ok = np.isfinite(m_ph) & np.isfinite(m_mbc) & (m_mbc > 0)
ax.scatter(m_ph[ok], np.log10(m_mbc[ok]), s=12, c=INDIGO, edgecolors="white",
           linewidths=0.2, alpha=0.8, zorder=3)
sl = stats.linregress(m_ph[ok], np.log10(m_mbc[ok]))
xs = np.linspace(np.nanpercentile(m_ph[ok], 2), np.nanpercentile(m_ph[ok], 98), 40)
ax.plot(xs, sl.intercept + sl.slope * xs, color=CORAL, lw=1.3)
ax.set_xlabel("pH (10′ at site)"); ax.set_ylabel(r"log$_{10}$ MBC")
ax.text(0.03, 0.97, f"Patoine sites n={ok.sum()}\nslope={sl.slope:+.3f}",
        transform=ax.transAxes, va="top", fontsize=5.5,
        bbox=dict(fc="white", ec="none", alpha=0.8, pad=2))
letter(ax, "f", x=-0.08, y=1.02)

save(fig, "Fig1_observation_points")

# =============================================================================
# Fig2 — Global dual-hit maps (Huang Fig2 spirit)
# =============================================================================
fig = plt.figure(figsize=(7.6, 8.2))

dph_m = np.where(hl, dph, np.nan)
chem_m = np.where(hl, chem, np.nan)
mic_m = np.where(hl, micl, np.nan)

ax = mapax(fig, [0.02, 0.66, 0.70, 0.30])
classed(ax, dph_m, [-1.2, -0.6, -0.3, -0.1, 0.0], ["#4a1f18", "#c45c48", "#d4a373", "#e8d5c4"])
letter(ax, "a")
ax.text(0.01, 0.02, "ΔpH (cropland ∩ acidifying)", transform=ax.transAxes, fontsize=6,
        bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.5))
cbar(fig, [0.74, 0.78, 0.20, 0.012], ["#4a1f18", "#c45c48", "#d4a373", "#e8d5c4"],
     [-1.2, -0.6, -0.3, -0.1, 0.0], "ΔpH")

axb = fig.add_axes([0.76, 0.66, 0.20, 0.28])
clim_box(axb, dph, hl, xlim=(-1.5, 0.1))
axb.set_xlabel("ΔpH", fontsize=6)
letter(axb, "b", x=-0.05, y=1.02)

ax = mapax(fig, [0.02, 0.34, 0.70, 0.30])
classed(ax, chem_m, [0, 0.5, 2, 5, 15, 40, 120], CHEM_COLS)
letter(ax, "c")
ax.text(0.01, 0.02, "Chemical SIC loss 0–30 cm (Mg C ha⁻¹)", transform=ax.transAxes, fontsize=6,
        bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.5))
cbar(fig, [0.74, 0.46, 0.20, 0.012], CHEM_COLS, [0, 0.5, 2, 5, 15, 40, 120], "Mg C ha⁻¹")

axd = fig.add_axes([0.76, 0.34, 0.20, 0.28])
clim_box(axd, chem, hl, xlim=(-1, 40))
axd.set_xlabel("Chem. loss", fontsize=6)
letter(axd, "d", x=-0.05, y=1.02)

ax = mapax(fig, [0.02, 0.02, 0.70, 0.30])
classed(ax, mic_m, [0, 0.5, 2, 5, 10, 20, 50], MIC_COLS)
letter(ax, "e")
dual_area = h["masks"]["dual_hit_area_Mkm2"]
ax.text(0.01, 0.02, f"Microbial SOC loss  ·  dual-hit area ≈ {dual_area:.1f} Mkm²",
        transform=ax.transAxes, fontsize=6,
        bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.5))
cbar(fig, [0.74, 0.14, 0.20, 0.012], MIC_COLS, [0, 0.5, 2, 5, 10, 20, 50], "Mg C ha⁻¹")

axf = fig.add_axes([0.76, 0.02, 0.20, 0.28])
clim_box(axf, micl, hl, xlim=(-1, 30))
axf.set_xlabel("Mic. loss", fontsize=6)
letter(axf, "f", x=-0.05, y=1.02)

save(fig, "Fig2_global_dualhit_maps")

# =============================================================================
# Fig3 — Diagnostics / path weights (Huang Fig3 spirit)
# =============================================================================
fig = plt.figure(figsize=(7.6, 6.8))

# a: tension bars — prior vs site vs grid partial
ax = fig.add_axes([0.08, 0.58, 0.38, 0.36])
labels = ["Malik\nprior", "Tao meta\nsites", "Grid partial\n(cropland)", "HGB local\n(cropland)"]
vals = [0.03, -0.0817, cd["CUE"]["cropland"]["multivariate"]["partial_pH_slope"],
        cd["CUE"]["cropland"]["hgb_partial"]["local_slope_5.7_6.7"]]
cols = [INDIGO, CORAL, SAND, SLATE]
bars = ax.barh(range(len(vals)), vals, color=cols, edgecolor=INK, lw=0.4, height=0.65)
ax.axvline(0, color=INK, lw=0.5)
ax.set_yticks(range(len(vals))); ax.set_yticklabels(labels, fontsize=6)
ax.set_xlabel("CUE per pH unit", fontsize=6.5)
ax.set_title("pH–CUE slopes (diagnostic vs prior)", fontsize=7.5, pad=3)
for i, v in enumerate(vals):
    ax.text(v + (0.002 if v >= 0 else -0.002), i, f"{v:+.3f}",
            va="center", ha="left" if v >= 0 else "right", fontsize=5.8)
letter(ax, "a", x=-0.08, y=1.05)

# b: slope x eps heatmap
ax = fig.add_axes([0.55, 0.58, 0.40, 0.36])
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
ax.set_title("Headline microbial ΔSOC (Pg)", fontsize=7.5, pad=3)
letter(ax, "b", x=-0.08, y=1.05)
cax = fig.add_axes([0.96, 0.58, 0.015, 0.36]); plt.colorbar(im, cax=cax)

# c: mask contrast
ax = fig.add_axes([0.08, 0.10, 0.38, 0.38])
si = NUM["by_SSP"]["585"]["SI_contrast"]
mvals = [si["all_land_microbial_dSOC_Pg"], si["crop_only_microbial_dSOC_Pg"],
         si["acid_only_microbial_dSOC_Pg"], h["microbial_dSOC_0_30_Pg_central"]]
mlabs = ["All land", "Crop only", "Acid only", "Headline\ncrop∩acid"]
mcols = [SAND, "#a98467", CORAL, INDIGO]
ax.bar(range(4), mvals, color=mcols, edgecolor=INK, lw=0.4, width=0.7)
ax.axhline(0, color=INK, lw=0.5)
ax.set_xticks(range(4)); ax.set_xticklabels(mlabs, fontsize=5.8)
ax.set_ylabel("Microbial ΔSOC (Pg)", fontsize=6.5)
ax.set_title("Mask flips the sign", fontsize=7.5, pad=3)
for i, v in enumerate(mvals):
    ax.text(i, v + (1.2 if v >= 0 else -1.2), f"{v:+.1f}", ha="center",
            va="bottom" if v >= 0 else "top", fontsize=5.8)
letter(ax, "c", x=-0.08, y=1.05)

# d: path partition + SSP comparison
ax = fig.add_axes([0.55, 0.10, 0.40, 0.38])
x = np.arange(len(SSPs))
mic_c = [-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_central"] for s in SSPs]
chem_c = [NUM["by_SSP"][s]["headline_crop_x_acid"]["chemical_SIC_loss_0_30_Pg"] for s in SSPs]
mic_lo = [-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_high"] for s in SSPs]
mic_hi = [-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_low"] for s in SSPs]
# convert to loss>0 already with minus on central which is negative... wait central is negative
# mic_c as loss magnitude:
mic_loss = [-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_central"] for s in SSPs]
ylo = [mic_loss[i] - (-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_high"]) for i, s in enumerate(SSPs)]
yhi = [(-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_low"]) - mic_loss[i] for i, s in enumerate(SSPs)]
w = 0.36
ax.bar(x - w/2, mic_loss, width=w, color=INDIGO, edgecolor=INK, lw=0.3, label="Microbial SOC")
ax.bar(x + w/2, chem_c, width=w, color=CORAL, edgecolor=INK, lw=0.3, label="Chemical SIC")
ax.errorbar(x - w/2, mic_loss, yerr=[ylo, yhi], fmt="none", ecolor=NAVY, capsize=2, lw=0.8)
ax.set_xticks(x); ax.set_xticklabels([SSP_LBL[s] for s in SSPs], fontsize=6)
ax.set_ylabel("Topsoil path total (Pg C, loss > 0)", fontsize=6.5)
ax.legend(fontsize=5.8, loc="upper left", frameon=True, fancybox=False, edgecolor="#ccc")
ax.set_title("Path weights across SSPs", fontsize=7.5, pad=3)
letter(ax, "d", x=-0.08, y=1.05)

save(fig, "Fig3_diagnostics_weights")

# =============================================================================
# Fig4 — Vulnerability budgets (Huang Fig4 spirit; DATA ONLY — no flowcharts/text boxes)
# =============================================================================
fig = plt.figure(figsize=(7.6, 7.2))

# a: regional dual-hit bars (ranked by total loss descending)
ax = fig.add_axes([0.10, 0.56, 0.52, 0.38])
regions = ["India", "N_China_NCP", "Europe", "SE_Asia", "US_Midwest"]
rlabels = ["India", "N. China", "Europe", "SE Asia", "US Midwest"]
mic_r = [-hots[r]["microbial_dSOC_Pg"] for r in regions]
chem_r = [hots[r]["chemical_SIC_loss_0_30_Pg"] for r in regions]
order = sorted(range(len(regions)), key=lambda i: mic_r[i] + chem_r[i], reverse=True)
mic_r = [mic_r[i] for i in order]
chem_r = [chem_r[i] for i in order]
rlabels = [rlabels[i] for i in order]
y = np.arange(len(regions))
ax.barh(y + 0.18, mic_r, height=0.34, color=INDIGO, edgecolor=INK, lw=0.3, label="Microbial SOC loss")
ax.barh(y - 0.18, chem_r, height=0.34, color=CORAL, edgecolor=INK, lw=0.3, label="Chemical SIC loss")
ax.set_yticks(y); ax.set_yticklabels(rlabels, fontsize=7)
ax.set_xlabel("Pg C on dual-hit cells (SSP5-8.5)", fontsize=6.5)
ax.legend(fontsize=5.8, loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
ax.set_title("Regional dual-hit ranking", fontsize=8, pad=3)
for i, (m, c) in enumerate(zip(mic_r, chem_r)):
    ax.text(m + 0.01, i + 0.18, f"{m:.2f}", va="center", fontsize=5.5)
    ax.text(c + 0.01, i - 0.18, f"{c:.2f}", va="center", fontsize=5.5)
ax.invert_yaxis()
letter(ax, "a", x=-0.08, y=1.05)

# b: dual-hit subset partition + depth chem contrast (numeric bars, not schematic)
ax = fig.add_axes([0.70, 0.56, 0.26, 0.38])
dual_mic = -h["dual_hit_microbial_dSOC_Pg"]
dual_chem = h["dual_hit_chemical_SIC_loss_0_30_Pg"]
cats = ["Dual-hit\nmic", "Dual-hit\nchem", "Headline\nchem 0–30", "Headline\nchem 0–200"]
vals = [dual_mic, dual_chem, h["chemical_SIC_loss_0_30_Pg"], h["chemical_SIC_loss_0_200_Pg"]]
cols_b = [INDIGO, CORAL, "#e8a87c", "#8b3a2a"]
ax.bar(range(4), vals, color=cols_b, edgecolor=INK, lw=0.3, width=0.72)
ax.set_xticks(range(4)); ax.set_xticklabels(cats, fontsize=5.2)
ax.set_ylabel("Pg C", fontsize=6.5)
ax.set_title("Path totals (dual-hit vs depth)", fontsize=7, pad=3)
for i, v in enumerate(vals):
    ax.text(i, v + 0.08, f"{v:.2f}", ha="center", va="bottom", fontsize=5.5)
letter(ax, "b", x=-0.12, y=1.05)

# c: India / N. China dual-hit intensity zoom maps (real mapped data)
dual_int = np.where(dual, micl + chem, np.nan)
for i, (name, extent, lab) in enumerate([
    ("India", [66, 92, 6, 36], "c"),
    ("N. China", [108, 124, 32, 42], None),
]):
    ax = mapax(fig, [0.04 + i * 0.30, 0.08, 0.28, 0.38], extent=extent)
    classed(ax, dual_int, [0, 2, 5, 12, 30, 80], ["#f4f1ea", "#d4a373", "#c45c48", "#3d5a80", "#1b3a4b"])
    if lab:
        letter(ax, lab)
    ax.text(0.02, 0.02, name, transform=ax.transAxes, fontsize=7, fontweight="bold",
            bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.5))
cbar(fig, [0.10, 0.035, 0.46, 0.016], ["#f4f1ea", "#d4a373", "#c45c48", "#3d5a80", "#1b3a4b"],
     [0, 2, 5, 12, 30, 80], "Dual-hit intensity (mic+chem, Mg C ha⁻¹)")

# d: bivariate mic vs chem on dual-hit cells (hexbin) + regional means
ax = fig.add_axes([0.68, 0.10, 0.28, 0.36])
ok = dual & np.isfinite(micl) & np.isfinite(chem) & (micl > 0) & (chem > 0)
idx = np.where(ok)[0]
if len(idx) > 40000:
    idx = rng.choice(idx, 40000, replace=False)
hb = ax.hexbin(chem[idx], micl[idx], gridsize=40, cmap="magma", mincnt=1,
               linewidths=0, rasterized=True, bins="log")
# Prefer true cell-mean markers from maps via lat/lon boxes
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
ax.set_xlabel("Chemical SIC loss (Mg C ha⁻¹)", fontsize=6)
ax.set_ylabel("Microbial SOC loss (Mg C ha⁻¹)", fontsize=6)
ax.set_title("Dual-hit cells: chem vs mic", fontsize=7, pad=3)
ax.legend(fontsize=5.2, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc",
          handletextpad=0.2, borderpad=0.3)
letter(ax, "d", x=-0.15, y=1.05)
cax = fig.add_axes([0.97, 0.10, 0.012, 0.36])
plt.colorbar(hb, cax=cax, label="log₁₀ count")

save(fig, "Fig4_vulnerability_budgets")

# =============================================================================
# Ext Fig1 — Site map of microbial points + grid CUE background note
# =============================================================================
fig = plt.figure(figsize=(7.4, 5.0))
ax = mapax(fig, [0.02, 0.12, 0.96, 0.82])
# present CUE as soft background on land
classed(ax, cue, [0.1, 0.2, 0.25, 0.3, 0.35, 0.4, 0.55],
        ["#f4f1ea", "#e8d5c4", "#c9b06a", "#7a9e7e", "#3d5a80", "#1b3a4b"])
ax.scatter(t_lon[np.isfinite(t_cue)], t_lat[np.isfinite(t_cue)],
           s=18, c=CORAL, edgecolors="white", linewidths=0.3,
           transform=ccrs.PlateCarree(), zorder=5, label=f"Tao CUE meta (n={np.isfinite(t_cue).sum()})")
ax.scatter(pts["yu_lon"], pts["yu_lat"], s=3, c=INDIGO, alpha=0.5,
           transform=ccrs.PlateCarree(), zorder=4, linewidths=0, label=f"Yu fungi (n={len(pts['yu_lon'])})")
ax.scatter(pts["mb_lon"], pts["mb_lat"], s=10, c=SAND, edgecolors=INK, linewidths=0.2,
           transform=ccrs.PlateCarree(), zorder=5, label=f"Patoine MBC (n={len(pts['mb_lon'])})")
leg = ax.legend(loc="lower left", fontsize=5.8, frameon=True, fancybox=False, edgecolor="#ccc",
                markerscale=1.2)
letter(ax, "a")
cbar(fig, [0.20, 0.06, 0.60, 0.018],
     ["#f4f1ea", "#e8d5c4", "#c9b06a", "#7a9e7e", "#3d5a80", "#1b3a4b"],
     [0.1, 0.2, 0.25, 0.3, 0.35, 0.4, 0.55], "Background: gridded CUE (Tao product; not field sites)")
save(fig, "ExtFig1_microbial_site_map")

# =============================================================================
# Ext Fig2 — Hotspot zooms (kept; also mirrored compactly in Fig4c)
# =============================================================================
fig = plt.figure(figsize=(7.4, 3.6))
for i, (name, extent, lab) in enumerate([
    ("India", [66, 92, 6, 36], "a"),
    ("N. China", [108, 124, 32, 42], "b"),
]):
    ax = mapax(fig, [0.04 + i * 0.48, 0.12, 0.44, 0.78], extent=extent)
    classed(ax, dual_int, [0, 2, 5, 12, 30, 80], ["#f4f1ea", "#d4a373", "#c45c48", "#3d5a80", "#1b3a4b"])
    letter(ax, lab)
    ax.text(0.02, 0.02, name, transform=ax.transAxes, fontsize=7, fontweight="bold",
            bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.5))
cbar(fig, [0.25, 0.06, 0.50, 0.03], ["#f4f1ea", "#d4a373", "#c45c48", "#3d5a80", "#1b3a4b"],
     [0, 2, 5, 12, 30, 80], "Dual-hit intensity (mic+chem loss, Mg C ha⁻¹)")
save(fig, "ExtFig2_hotspot_zooms")

# =============================================================================
# Ext Fig3 — HGB partial + MAOC/POC associative
# =============================================================================
fig = plt.figure(figsize=(7.4, 3.8))
ax = fig.add_axes([0.08, 0.15, 0.38, 0.75])
hg = cd["CUE"]["cropland"]["hgb_partial"]
ax.plot(hg["grid_pH"], hg["pred"], color=INDIGO, lw=1.6)
ax.set_xlabel("pH"); ax.set_ylabel("HGB partial CUE (cropland)")
ax.set_title("Extended diagnostic: HGB partial", fontsize=7.5)
ax.axhline(np.nanmean(hg["pred"]), color="#aaa", lw=0.4, ls="--")
letter(ax, "a", x=-0.08, y=1.05)

ax = fig.add_axes([0.56, 0.15, 0.40, 0.75])
ok = hl & np.isfinite(maps["dcue"]) & np.isfinite(dMA)
idx = np.where(ok)[0]
if len(idx) > 25000:
    idx = rng.choice(idx, 25000, replace=False)
hb = ax.hexbin(maps["dcue"][idx], dMA[idx], gridsize=45, cmap="magma", mincnt=1, linewidths=0, rasterized=True)
rho = stats.spearmanr(maps["dcue"][idx], dMA[idx]).correlation
ax.set_xlabel("ΔCUE (N-driven prior)"); ax.set_ylabel("Parent ΔMAOC")
ax.set_title(f"Associative only  Spearman ρ={rho:.2f}", fontsize=7.5)
letter(ax, "b", x=-0.08, y=1.05)
cax = fig.add_axes([0.97, 0.15, 0.015, 0.75]); plt.colorbar(hb, cax=cax)
save(fig, "ExtFig3_HGB_MAOC")

# =============================================================================
# Ext Fig4 — Necromass / fraction attribution as DATA (no text-box concept panel)
# =============================================================================
fig = plt.figure(figsize=(7.4, 3.6))

# a: Spearman |ρ| bars — why MAOC/POC not N-attributed
ax = fig.add_axes([0.10, 0.18, 0.38, 0.70])
expl = h["MAOC_POC_explanation"]
names = ["ΔCUE–ΔMAOC", "ΔCUE–ΔPOC", "Δfung–ΔMAOC", "Δfung–ΔPOC"]
rhos = [expl["spearman_dcue_dMA"], expl["spearman_dcue_dPO"],
        expl["spearman_dfung_dMA"], expl["spearman_dfung_dPO"]]
cols_r = [INDIGO if abs(r) < 0.25 else CORAL for r in rhos]
ax.barh(range(len(rhos)), rhos, color=cols_r, edgecolor=INK, lw=0.35, height=0.62)
ax.axvline(0, color=INK, lw=0.5)
ax.axvline(0.2, color="#aaa", lw=0.5, ls="--")
ax.axvline(-0.2, color="#aaa", lw=0.5, ls="--")
ax.set_yticks(range(len(names))); ax.set_yticklabels(names, fontsize=6.2)
ax.set_xlabel("Spearman ρ (headline mask)", fontsize=6.5)
ax.set_xlim(-0.35, 0.35)
ax.set_title("Fraction deltas weakly tied to N-driven traits", fontsize=7.2, pad=3)
for i, r in enumerate(rhos):
    ax.text(r + (0.01 if r >= 0 else -0.01), i, f"{r:+.2f}",
            va="center", ha="left" if r >= 0 else "right", fontsize=6)
letter(ax, "a", x=-0.10, y=1.05)

# b: ledger magnitudes that ARE counted vs parent fraction Pg (not attributed)
ax = fig.add_axes([0.58, 0.18, 0.38, 0.70])
labs = ["Chem SIC\n0–30", "Mic SOC\n(mid)", "Parent\nΔMAOC", "Parent\nΔPOC"]
# loss>0 display for counted paths; parent as absolute magnitude of negative deltas
mags = [
    h["chemical_SIC_loss_0_30_Pg"],
    -h["microbial_dSOC_0_30_Pg_central"],
    abs(h["parent_dMAOC_Pg"]),
    abs(h["parent_dPOC_Pg"]),
]
cols_l = [CORAL, INDIGO, "#b8c5d6", "#d4a373"]
bars = ax.bar(range(4), mags, color=cols_l, edgecolor=INK, lw=0.35, width=0.7)
# hatch the two parent bars to mark "not in dual-hit ledger"
for i in (2, 3):
    bars[i].set_hatch("///")
    bars[i].set_alpha(0.85)
ax.set_xticks(range(4)); ax.set_xticklabels(labs, fontsize=5.8)
ax.set_ylabel("|Pg C| (topsoil)", fontsize=6.5)
ax.set_title("Counted dual-hit paths vs parent fractions", fontsize=7.2, pad=3)
for i, v in enumerate(mags):
    ax.text(i, v + 0.08, f"{v:.2f}", ha="center", va="bottom", fontsize=5.8)
# tiny legend via proxy
from matplotlib.patches import Patch
ax.legend(handles=[
    Patch(facecolor=CORAL, edgecolor=INK, label="In dual-hit ledger"),
    Patch(facecolor="#b8c5d6", edgecolor=INK, hatch="///", label="Parent Δ (not N-attributed)"),
], fontsize=5.2, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "b", x=-0.10, y=1.05)

save(fig, "ExtFig4_necromass_gap")

meta = {
    "version": "v08_huang_style",
    "fig_dir": str(FIG),
    "palette": "indigo/coral/slate (distinct from Huang yellow-brown-teal)",
    "main": ["Fig1_observation_points", "Fig2_global_dualhit_maps",
             "Fig3_diagnostics_weights", "Fig4_vulnerability_budgets"],
    "extended": ["ExtFig1_microbial_site_map", "ExtFig2_hotspot_zooms",
                 "ExtFig3_HGB_MAOC", "ExtFig4_necromass_gap"],
    "points": json.loads((OUT / "point_inventory_v08.json").read_text()),
    "numbers": "numbers_v03.json locked",
}
(OUT / "v08_figure_meta.json").write_text(json.dumps(meta, indent=2))
print("DONE", meta["main"])
