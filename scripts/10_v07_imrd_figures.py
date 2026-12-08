#!/usr/bin/env python3
"""v07 IMRD main figures (Fig1–8) + Extended Data.
Numbers locked to numbers_v03.json; maps from maps_v02_ssp585.npz.
Palette: indigo / coral / slate (distinct from v05 teal–ochre).
Panel letters a,b,c… only; grey land/ocean for no-data; discrete colorbars.
"""
from __future__ import annotations
import csv
import json
from pathlib import Path
import numpy as np
from scipy import stats
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Rectangle, FancyBboxPatch
import cartopy.crs as ccrs
import cartopy.feature as cfeat

ROOT = Path("/workspace/soil_microbe")
SG = Path("/workspace/soil_global")
OUT = ROOT / "out"
FIG = ROOT / "figs" / "v07_imrd"
TAB = ROOT / "tables"
FIG.mkdir(parents=True, exist_ok=True)
TAB.mkdir(parents=True, exist_ok=True)

mpl.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 7.0,
    "axes.linewidth": 0.55,
    "axes.labelsize": 7.0,
    "axes.titlesize": 8.0,
    "xtick.labelsize": 6.0,
    "ytick.labelsize": 6.0,
    "xtick.major.width": 0.45,
    "ytick.major.width": 0.45,
    "xtick.major.size": 2.2,
    "ytick.major.size": 2.2,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "savefig.dpi": 300,
    "legend.frameon": False,
    "legend.fontsize": 6.0,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": "white",
})

# Distinct IMRD palette (indigo / coral / slate) — not v05 teal–ochre
GREY = "#cfd4da"
INK = "#1f2933"
CORAL = "#c45c48"
INDIGO = "#3d5a80"
SLATE = "#4a5568"
CREAM = "#f4f1ea"
NAVY = "#1b3a4b"
SAND = "#d4a373"
CLIM_COLS = {
    "Tropical": "#c45c48",
    "Subtropical": "#d4a373",
    "Temperate": "#5b8a72",
    "Boreal": "#3d5a80",
}
DPH_COLS = ["#1b3a4b", "#3d5a80", "#6b8cae", "#b8c5d6", "#e8d5c4", "#d4a373", "#c45c48"]
CHEM_COLS = ["#f4f1ea", "#e8d5c4", "#d4a373", "#c45c48", "#8b3a2a", "#4a1f18"]
MIC_COLS = ["#eef2f6", "#b8c5d6", "#6b8cae", "#3d5a80", "#1b3a4b", "#0d1f2a"]
DUAL_COLS = ["#f4f1ea", "#d4a373", "#c45c48", "#1b3a4b"]
CUE_COLS = ["#f4f1ea", "#e8d5c4", "#c9b06a", "#7a9e7e", "#3d5a80", "#1b3a4b", "#0d1f2a"]
FUNG_COLS = ["#f4f1ea", "#e8d5c4", "#b8c5d6", "#6b8cae", "#3d5a80", "#1b3a4b", "#0d1f2a"]

NUM = json.loads((OUT / "numbers_v03.json").read_text())
SSPs = ["126", "245", "370", "585"]
SSP_LBL = {"126": "SSP1-2.6", "245": "SSP2-4.5", "370": "SSP3-7.0", "585": "SSP5-8.5"}

mask = np.load(SG / "out/v4/mask.npy")
H, W = mask.shape
maps = np.load(OUT / "maps_v02_ssp585.npz")
geo = np.load(ROOT / "data_aligned/cell_geo_meta.npz")

cue = maps["cue"].astype(np.float64)
fp = maps["fung_prop"].astype(np.float64)
ph = maps["ph"].astype(np.float64)
dph = maps["dph"].astype(np.float64)
dcue = maps["dcue"].astype(np.float64)
dsoc = maps["dsoc_mic"].astype(np.float64)
dfung = maps["dfung"].astype(np.float64)
chem = maps["chem_sic_loss_0_30"].astype(np.float64)
micl = np.where(np.isfinite(dsoc), -dsoc, np.nan)
crop = maps["crop"].astype(bool)
hl = maps["headline"].astype(bool)
dual = maps["dual"].astype(bool)
dMA = maps["dMA"].astype(np.float64)
dPO = maps["dPO"].astype(np.float64)
area = maps["area"].astype(np.float64)
lat_band = geo["lat_band"]
continent = geo["continent_box"]
lat = geo["lat"]
lon = geo["lon"]

h = NUM["headline_SSP585_crop_x_acid"]
hots = h["hotspots"]
results_by = NUM["by_SSP"]
cd = NUM["covariate_diagnostics_v03"]
rng = np.random.default_rng(42)


def to2d(v):
    a = np.full((H, W), np.nan, np.float32)
    a[mask] = np.asarray(v, dtype=np.float32)
    return a


def mapax(fig, rect, extent=None):
    ax = fig.add_axes(rect, projection=ccrs.Robinson())
    if extent is None:
        ax.set_extent([-180, 180, -56, 82], ccrs.PlateCarree())
    else:
        ax.set_extent(extent, ccrs.PlateCarree())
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
        cax.set_xticks(np.arange(1, n))
        labs = [f"{b:g}" for b in bins[1:-1]]
        if len(labs) > len(cax.get_xticks()):
            labs = labs[: len(cax.get_xticks())]
        elif len(labs) < len(cax.get_xticks()):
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


def clim_box(ax, values, bands, mask_ok, unit_scale=1.0, xlim=None):
    order = ["Tropical", "Subtropical", "Temperate", "Boreal"]
    data, cols, labels = [], [], []
    for b in order:
        sel = mask_ok & (lat_band == b) & np.isfinite(values)
        if sel.sum() < 20:
            continue
        vals = values[sel] * unit_scale
        if sel.sum() > 8000:
            idx = rng.choice(np.where(sel)[0], 8000, replace=False)
            vals = values[idx] * unit_scale
        data.append(vals); cols.append(CLIM_COLS[b]); labels.append(b)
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
    ax.tick_params(axis="x", labelsize=5.5)
    if xlim is not None:
        ax.set_xlim(*xlim)
    ax.axvline(0, color="#888", lw=0.4, ls="--", zorder=0)


print("building v07 IMRD Fig1–8 + Extended")

# =============================================================================
# Fig1 — Conceptual dual-hit pathways + headline accounting
# =============================================================================
fig = plt.figure(figsize=(7.4, 5.8))


def draw_path_panel(ax, mode="chem"):
    ax.set_xlim(0, 10); ax.set_ylim(0, 10); ax.axis("off")

    def box(x, y, w, h, text, fc, ec=INK, fs=6.2):
        p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.12,rounding_size=0.15",
                           facecolor=fc, edgecolor=ec, lw=0.7, zorder=2)
        ax.add_patch(p)
        ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=fs,
                color=INK, zorder=3, linespacing=1.15)

    def arrow(x1, y1, x2, y2, color=INK):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color=color, lw=1.05,
                                    mutation_scale=9), zorder=4)

    box(3.2, 8.6, 3.6, 1.0, "N fertilization\n→ ΔpH (Huang)", "#efe8dc")
    if mode == "chem":
        box(0.4, 6.4, 3.4, 1.1, "H⁺ / carbonate\nequilibria", "#f0d9c4")
        box(6.2, 6.4, 3.4, 1.1, "SIC pool\n(CaCO₃, …)", "#e8d5c4")
        box(3.0, 3.8, 4.0, 1.2, "Chemical\nSIC dissolution", CORAL)
        box(3.0, 1.2, 4.0, 1.2, "ΔSIC < 0\n(loss as CO₂ / HCO₃⁻)", "#8b3a2a")
        for a in [(5.0, 8.6, 2.1, 7.5), (5.0, 8.6, 7.9, 7.5),
                  (2.1, 6.4, 4.2, 5.0), (7.9, 6.4, 5.8, 5.0), (5.0, 3.8, 5.0, 2.4)]:
            arrow(*a, CORAL)
        ax.text(5.0, 0.35, "Path 1 · chemical hit", ha="center", fontsize=7,
                fontweight="bold", color=CORAL)
    else:
        box(0.4, 6.4, 3.4, 1.1, "Microbial CUE\n(Malik prior)", "#d6e0ec")
        box(6.2, 6.4, 3.4, 1.1, "Fungi / bacteria\n(Yu 2022)", "#b8c5d6")
        box(3.0, 3.8, 4.0, 1.2, "CUE ↓ with\nacidification", INDIGO)
        box(3.0, 1.2, 4.0, 1.2, "ΔSOC < 0\n(ε × ΔCUE/CUE)", NAVY)
        for a in [(5.0, 8.6, 2.1, 7.5), (5.0, 8.6, 7.9, 7.5),
                  (2.1, 6.4, 4.2, 5.0), (7.9, 6.4, 5.8, 5.0), (5.0, 3.8, 5.0, 2.4)]:
            arrow(*a, INDIGO)
        ax.text(5.0, 0.35, "Path 2 · microbial hit", ha="center", fontsize=7,
                fontweight="bold", color=INDIGO)


axa = fig.add_axes([0.04, 0.38, 0.45, 0.58]); draw_path_panel(axa, "chem"); letter(axa, "a", x=0.02, y=0.98)
axb = fig.add_axes([0.52, 0.38, 0.45, 0.58]); draw_path_panel(axb, "mic"); letter(axb, "b", x=0.02, y=0.98)

axc = fig.add_axes([0.10, 0.06, 0.38, 0.26]); letter(axc, "c", x=-0.02, y=1.08)
xs = np.linspace(4.5, 8.0, 50)
prior = 0.25 + 0.03 * (xs - 6.5)
obs = 0.30 - 0.016 * (xs - 6.5)
axc.plot(xs, prior, color=INDIGO, lw=1.7, label="Malik prior (+)")
axc.plot(xs, obs, color=CORAL, lw=1.7, ls="--", label="Spatial partial (−)")
axc.set_xlabel("pH"); axc.set_ylabel("CUE")
axc.legend(fontsize=5.5, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc", framealpha=0.92)
axc.set_xlim(4.5, 8.0)
axc.text(0.03, 0.08, "projection uses prior;\nspatial slope = diagnostic",
         transform=axc.transAxes, fontsize=5.2, color="#444",
         bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none", alpha=0.9))

axd = fig.add_axes([0.58, 0.06, 0.36, 0.26]); letter(axd, "d", x=-0.02, y=1.08)
labs = ["Chem.\nSIC", "Mic.\nSOC", "Dual\nmic", "Dual\nchem"]
vals = [h["chemical_SIC_loss_0_30_Pg"], -h["microbial_dSOC_0_30_Pg_central"],
        -h["dual_hit_microbial_dSOC_Pg"], h["dual_hit_chemical_SIC_loss_0_30_Pg"]]
cols = [CORAL, INDIGO, NAVY, SAND]
axd.bar(range(4), vals, color=cols, width=0.72, edgecolor=INK, lw=0.3)
ylo = vals[1] - (-h["microbial_dSOC_0_30_Pg_sens_high"])
yhi = (-h["microbial_dSOC_0_30_Pg_sens_low"]) - vals[1]
axd.errorbar(1, vals[1], yerr=[[ylo], [yhi]], fmt="none", ecolor=NAVY, capsize=2.2, lw=0.9)
axd.set_xticks(range(4)); axd.set_xticklabels(labs, fontsize=5.8)
axd.set_ylabel("Pg C (loss > 0)", fontsize=6.5)
axd.axhline(0, color=INK, lw=0.4)
for i, v in enumerate(vals):
    axd.text(i, v + 0.08, f"{v:.2f}", ha="center", va="bottom", fontsize=5.5)
save(fig, "Fig1_dual_pathways")

# =============================================================================
# Fig2 — Diagnostic relationships
# =============================================================================
fig = plt.figure(figsize=(7.4, 6.4))


def density_scatter(ax, x, y, n=35000, cmap="viridis"):
    ok = np.isfinite(x) & np.isfinite(y)
    idx = np.where(ok)[0]
    if len(idx) > n:
        idx = rng.choice(idx, n, replace=False)
    xx, yy = x[idx], y[idx]
    hb = ax.hexbin(xx, yy, gridsize=55, cmap=cmap, mincnt=1, linewidths=0, rasterized=True)
    return hb, xx, yy


ax = fig.add_axes([0.08, 0.55, 0.40, 0.40])
sel = crop & np.isfinite(ph) & np.isfinite(cue)
hb, xx, yy = density_scatter(ax, ph[sel], cue[sel], cmap="cividis")
fit = stats.linregress(xx, yy)
xs = np.linspace(np.nanpercentile(xx, 1), np.nanpercentile(xx, 99), 60)
ax.plot(xs, fit.intercept + fit.slope * xs, color="white", lw=2.0, zorder=5)
ax.plot(xs, fit.intercept + fit.slope * xs, color="#111", lw=1.1, zorder=6)
partial = cd["CUE"]["cropland"]["multivariate"]["partial_pH_slope"]
partial_r = cd["CUE"]["cropland"]["multivariate"]["partial_pH_r"]
txt = (f"raw slope = {fit.slope:+.4f}/pH\npartial = {partial:+.4f}/pH\nr_partial = {partial_r:.3f}")
ax.text(0.03, 0.97, txt, transform=ax.transAxes, va="top", fontsize=5.8, color="white",
        bbox=dict(boxstyle="square,pad=0.2", fc="#222", ec="none", alpha=0.72))
ax.set_xlabel("pH"); ax.set_ylabel("CUE"); letter(ax, "a")
cax = fig.add_axes([0.49, 0.55, 0.012, 0.40]); plt.colorbar(hb, cax=cax); cax.set_ylabel("count", fontsize=5.5)

ax = fig.add_axes([0.58, 0.55, 0.35, 0.40])
sel = crop & np.isfinite(ph) & np.isfinite(fp)
hb2, xx, yy = density_scatter(ax, ph[sel], fp[sel], cmap="magma")
fit2 = stats.linregress(xx, yy)
xs = np.linspace(np.nanpercentile(xx, 1), np.nanpercentile(xx, 99), 60)
ax.plot(xs, fit2.intercept + fit2.slope * xs, color="white", lw=2.0, zorder=5)
ax.plot(xs, fit2.intercept + fit2.slope * xs, color="#111", lw=1.1, zorder=6)
pf = cd["fung_prop"]["cropland"]["multivariate"]["partial_pH_slope"]
txt = (f"raw slope = {fit2.slope:+.4f}/pH\npartial = {pf:+.4f}/pH")
ax.text(0.03, 0.97, txt, transform=ax.transAxes, va="top", fontsize=5.8, color="white",
        bbox=dict(boxstyle="square,pad=0.2", fc="#222", ec="none", alpha=0.72))
ax.set_xlabel("pH"); ax.set_ylabel("Fungal proportion"); letter(ax, "b")

ax = fig.add_axes([0.08, 0.08, 0.40, 0.38])
sel = hl & np.isfinite(dph) & np.isfinite(dsoc)
hb3, xx, yy = density_scatter(ax, dph[sel], dsoc[sel], n=30000, cmap="cividis")
fit3 = stats.linregress(xx, yy)
xs = np.linspace(np.nanpercentile(xx, 2), np.nanpercentile(xx, 98), 60)
ax.plot(xs, fit3.intercept + fit3.slope * xs, color="white", lw=2.0, zorder=5)
ax.plot(xs, fit3.intercept + fit3.slope * xs, color="#111", lw=1.1, zorder=6)
ax.axhline(0, color="#aaa", lw=0.4); ax.axvline(0, color="#aaa", lw=0.4)
ax.set_xlabel("ΔpH"); ax.set_ylabel("Microbial ΔSOC (Mg C ha⁻¹)")
ax.text(0.03, 0.97, f"slope = {fit3.slope:+.3f}\nr = {fit3.rvalue:.3f}",
        transform=ax.transAxes, va="top", fontsize=5.8, color="white",
        bbox=dict(boxstyle="square,pad=0.2", fc="#222", ec="none", alpha=0.72))
letter(ax, "c")

ax = fig.add_axes([0.58, 0.08, 0.35, 0.38])
sel = crop & np.isfinite(ph) & np.isfinite(cue)
for b, col in CLIM_COLS.items():
    s2 = sel & (lat_band == b)
    if s2.sum() < 100:
        continue
    edges = np.arange(4.0, 8.6, 0.5)
    xm, ym = [], []
    for i in range(len(edges) - 1):
        m = s2 & (ph >= edges[i]) & (ph < edges[i+1])
        if m.sum() < 30:
            continue
        xm.append(0.5 * (edges[i] + edges[i+1])); ym.append(np.nanmean(cue[m]))
    ax.plot(xm, ym, "-o", color=col, ms=3.5, lw=1.1, label=b, markeredgecolor="white", markeredgewidth=0.3)
ax.set_xlabel("pH"); ax.set_ylabel("Mean CUE")
ax.legend(fontsize=5.2, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc", framealpha=0.92, handlelength=1.2)
letter(ax, "d")
save(fig, "Fig2_diagnostics")

# =============================================================================
# Fig3 — ΔpH + chemical SIC maps + climate boxes
# =============================================================================
fig = plt.figure(figsize=(7.4, 5.2))
panels = [
    ("a", np.where(hl, dph, np.nan), [-1.2, -0.6, -0.3, -0.1, -0.02, 0.02, 0.15], DPH_COLS,
     "ΔpH", (-1.0, 0.05)),
    ("b", np.where(hl, chem, np.nan), [0, 0.02, 0.05, 0.10, 0.20, 0.40, 1.0], CHEM_COLS,
     "Chem. SIC loss (Mg C ha⁻¹)", (0, 0.5)),
]
ys = [0.54, 0.08]
for i, (let, arr, bins, cols, lab, xlim) in enumerate(panels):
    y0 = ys[i]
    axm = mapax(fig, [0.01, y0, 0.62, 0.40])
    classed(axm, arr, bins, cols); letter(axm, let)
    cbar(fig, [0.12, y0 - 0.028, 0.40, 0.014], cols, bins, lab)
    axb = fig.add_axes([0.70, y0 + 0.05, 0.27, 0.30])
    clim_box(axb, arr, lat_band, hl & np.isfinite(arr), xlim=xlim)
save(fig, "Fig3_dph_chem_maps")

# =============================================================================
# Fig4 — Microbial ΔSOC + dual-hit intensity
# =============================================================================
fig = plt.figure(figsize=(7.4, 5.2))
panels = [
    ("a", np.where(hl, micl, np.nan), [0, 0.5, 1.5, 3, 6, 12, 30], MIC_COLS,
     "Mic. SOC loss (Mg C ha⁻¹)", (0, 15)),
    ("b", np.where(dual, 1.0, np.where(hl, 0.35, np.nan)), [0, 0.2, 0.5, 0.8, 1.01],
     DUAL_COLS, "Dual-hit intensity", (0, 1.05)),
]
ys = [0.54, 0.08]
for i, (let, arr, bins, cols, lab, xlim) in enumerate(panels):
    y0 = ys[i]
    axm = mapax(fig, [0.01, y0, 0.62, 0.40])
    classed(axm, arr, bins, cols); letter(axm, let)
    cbar(fig, [0.12, y0 - 0.028, 0.40, 0.014], cols, bins, lab)
    axb = fig.add_axes([0.70, y0 + 0.05, 0.27, 0.30])
    if i == 1:
        clim_box(axb, np.where(dual, micl, np.nan), lat_band, dual & np.isfinite(micl), xlim=(0, 15))
        axb.set_xlabel("Mic. loss on dual-hit", fontsize=5.5)
    else:
        clim_box(axb, arr, lat_band, hl & np.isfinite(arr), xlim=xlim)
save(fig, "Fig4_mic_dual_maps")

# =============================================================================
# Fig5 — Bivariate dual-hit quadrant map
# =============================================================================
fig = plt.figure(figsize=(7.4, 4.4))
ax = mapax(fig, [0.02, 0.08, 0.96, 0.88])
cols4 = {(0, 0): "#c8b896", (1, 0): CORAL, (0, 1): INDIGO, (1, 1): NAVY}
okc = crop & np.isfinite(chem) & np.isfinite(micl)
qx = (chem > 0).astype(int); qy = (micl > 0).astype(int)
rgb = np.full((len(chem), 4), np.nan)
for (i, j), c in cols4.items():
    sel = okc & (qx == i) & (qy == j)
    rgb[sel] = mpl.colors.to_rgba(c)
img = np.zeros((H, W, 4), np.float32)
for k in range(4):
    img[..., k][mask] = np.nan_to_num(rgb[:, k])
img[..., 3][mask] = np.where(okc, 1.0, 0.0)
ax.imshow(img, origin="upper", extent=[-180, 180, -90, 90],
          transform=ccrs.PlateCarree(), interpolation="nearest", zorder=1)
letter(ax, "a")
L = ax.inset_axes([0.02, 0.04, 0.14, 0.24])
for (i, j), c in cols4.items():
    L.add_patch(Rectangle((i, j), 1, 1, color=c, lw=0.3, ec="white"))
L.set_xlim(0, 2); L.set_ylim(0, 2)
L.set_xticks([0.5, 1.5]); L.set_yticks([0.5, 1.5])
L.set_xticklabels(["no", "yes"], fontsize=5)
L.set_yticklabels(["no", "yes"], fontsize=5)
L.set_xlabel("Chem. SIC loss", fontsize=5)
L.set_ylabel("Mic. SOC loss", fontsize=5)
L.tick_params(length=0)
# area annotation
ax.text(0.98, 0.04, f"Dual-hit ~{h['masks']['dual_hit_area_Mkm2']:.1f} Mkm² (SSP5-8.5)",
        transform=ax.transAxes, ha="right", fontsize=6.5, color=INK,
        bbox=dict(boxstyle="square,pad=0.2", fc="white", ec="none", alpha=0.88))
save(fig, "Fig5_bivariate_dualhit")

# =============================================================================
# Fig6 — Relative importance + sensitivity + dual partition
# =============================================================================
fig = plt.figure(figsize=(7.4, 5.6))

ax = fig.add_axes([0.08, 0.55, 0.42, 0.40]); letter(ax, "a", x=-0.02, y=1.05)
xs = np.arange(len(SSPs)); w = 0.36
mic_vals = [results_by[s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_central"] for s in SSPs]
chem_vals = [results_by[s]["headline_crop_x_acid"]["chemical_SIC_loss_0_30_Pg"] for s in SSPs]
los = [results_by[s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_low"] for s in SSPs]
his = [results_by[s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_high"] for s in SSPs]
ax.bar(xs - w/2, mic_vals, w, color=INDIGO, edgecolor=INK, lw=0.3, label="Mic. ΔSOC")
ax.bar(xs + w/2, [-c for c in chem_vals], w, color=CORAL, edgecolor=INK, lw=0.3, label="−Chem. SIC")
ylo = np.minimum(mic_vals, los); yhi = np.maximum(mic_vals, his)
ax.errorbar(xs - w/2, mic_vals, yerr=[np.array(mic_vals) - ylo, yhi - np.array(mic_vals)],
            fmt="none", ecolor=NAVY, capsize=2.0, lw=0.85)
ax.axhline(0, color=INK, lw=0.45)
ax.set_xticks(xs); ax.set_xticklabels([SSP_LBL[s] for s in SSPs], fontsize=6, rotation=10)
ax.set_ylabel("Pg C (0–30 cm)")
ax.legend(fontsize=5.5, loc="lower left", frameon=True, fancybox=False, edgecolor="#ccc", framealpha=0.92)

ax = fig.add_axes([0.58, 0.55, 0.36, 0.40]); letter(ax, "b", x=-0.02, y=1.05)
sg = results_by["585"]["sensitivity_grid"]
slopes = [0.015, 0.03, 0.05]
eps_keys = ["low", "mid", "high"]
eps_vals = [0.5, NUM["elasticity"]["mid_MAT_partial"], 1.5]
mat = np.zeros((3, 3))
for i, sl in enumerate(["low", "mid", "high"]):
    for j, ek in enumerate(eps_keys):
        mat[i, j] = sg[f"{sl}_eps_{ek}"]["headline_microbial_dSOC_Pg"]
im = ax.imshow(mat, cmap="RdBu", aspect="auto", vmin=-5.5, vmax=0)
ax.set_xticks(range(3)); ax.set_xticklabels([f"ε={e:.2g}" for e in eps_vals], fontsize=6)
ax.set_yticks(range(3)); ax.set_yticklabels([f"slope={s}" for s in slopes], fontsize=6)
for i in range(3):
    for j in range(3):
        ax.text(j, i, f"{mat[i,j]:.2f}", ha="center", va="center", fontsize=6.5,
                color="white" if mat[i, j] < -2.5 else INK)
ax.set_xlabel("CUE→SOC elasticity")
cax = fig.add_axes([0.95, 0.55, 0.015, 0.40]); plt.colorbar(im, cax=cax); cax.set_ylabel("Mic. ΔSOC (Pg)", fontsize=5.5)

ax = fig.add_axes([0.08, 0.08, 0.42, 0.38]); letter(ax, "c", x=-0.02, y=1.06)
si = results_by["585"]["SI_contrast"]
names = ["All land", "Crop only", "Acid only", "Crop∩acid\n(headline)"]
vals_m = [si["all_land_microbial_dSOC_Pg"], si["crop_only_microbial_dSOC_Pg"],
          si["acid_only_microbial_dSOC_Pg"], h["microbial_dSOC_0_30_Pg_central"]]
cols_m = ["#b0a090", "#8a7a60", INDIGO, NAVY]
ax.barh(range(4), vals_m, color=cols_m, edgecolor=INK, lw=0.3, height=0.65)
ax.axvline(0, color=INK, lw=0.5)
ax.set_yticks(range(4)); ax.set_yticklabels(names, fontsize=6.5)
ax.set_xlabel("Microbial ΔSOC (Pg C)"); ax.invert_yaxis()
for i, v in enumerate(vals_m):
    ax.text(v + (1.2 if v >= 0 else -1.2), i, f"{v:.1f}", va="center",
            ha="left" if v >= 0 else "right", fontsize=5.8)

ax = fig.add_axes([0.58, 0.08, 0.36, 0.38]); letter(ax, "d", x=-0.02, y=1.06)
mic_d = -h["dual_hit_microbial_dSOC_Pg"]; chem_d = h["dual_hit_chemical_SIC_loss_0_30_Pg"]; tot = mic_d + chem_d
ax.bar([0], [mic_d], color=INDIGO, width=0.55, edgecolor=INK, lw=0.3, label="Mic. SOC")
ax.bar([0], [chem_d], bottom=[mic_d], color=CORAL, width=0.55, edgecolor=INK, lw=0.3, label="Chem. SIC")
ax.set_xlim(-0.8, 0.8); ax.set_xticks([]); ax.set_ylabel("Pg C on dual-hit land")
ax.text(0, tot + 0.08, f"total {tot:.2f} Pg\nmic {100*mic_d/tot:.0f}% · chem {100*chem_d/tot:.0f}%",
        ha="center", va="bottom", fontsize=6)
ax.legend(fontsize=5.5, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc", framealpha=0.92)
ax.set_ylim(0, tot * 1.35)
save(fig, "Fig6_importance_sensitivity")

# =============================================================================
# Fig7 — Hotspots with regional zooms + fungal change
# =============================================================================
fig = plt.figure(figsize=(7.4, 6.2))

ax = fig.add_axes([0.08, 0.58, 0.38, 0.36]); letter(ax, "a", x=-0.02, y=1.05)
names = list(hots.keys())
labels = ["India", "N China", "Europe", "US Midwest", "SE Asia"]
mic_h = [-hots[n]["microbial_dSOC_Pg"] for n in names]
chem_h = [hots[n]["chemical_SIC_loss_0_30_Pg"] for n in names]
y = np.arange(len(names))
ax.barh(y - 0.16, mic_h, 0.30, color=INDIGO, edgecolor=INK, lw=0.25, label="Mic. SOC")
ax.barh(y + 0.16, chem_h, 0.30, color=CORAL, edgecolor=INK, lw=0.25, label="Chem. SIC")
ax.set_yticks(y); ax.set_yticklabels(labels, fontsize=6.5)
ax.set_xlabel("Pg C (0–30 cm)"); ax.invert_yaxis()
ax.legend(fontsize=5.5, loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc", framealpha=0.92)

# India zoom
ax = mapax(fig, [0.52, 0.58, 0.22, 0.36], extent=[68, 92, 6, 36])
intensity = np.where(dual, micl + chem * 20, np.nan)  # visual composite only
classed(ax, intensity, [0, 1, 3, 6, 12, 25, 50], MIC_COLS)
letter(ax, "b")
ax.text(0.5, -0.08, "India", transform=ax.transAxes, ha="center", fontsize=6.5, color=INK)

# N China zoom
ax = mapax(fig, [0.76, 0.58, 0.22, 0.36], extent=[105, 125, 30, 45])
classed(ax, intensity, [0, 1, 3, 6, 12, 25, 50], MIC_COLS)
letter(ax, "c")
ax.text(0.5, -0.08, "N China", transform=ax.transAxes, ha="center", fontsize=6.5, color=INK)

# fungal Δ map
ax = mapax(fig, [0.02, 0.06, 0.58, 0.42])
df_hl = np.where(hl, dfung, np.nan)
dbins = [-0.005, 0.0, 0.01, 0.02, 0.04, 0.06, 0.10, 0.16]
classed(ax, df_hl, dbins, FUNG_COLS)
letter(ax, "d")
cbar(fig, [0.12, 0.03, 0.38, 0.014], FUNG_COLS, dbins, "Δ fungal proportion")

# continent distributions
ax = fig.add_axes([0.68, 0.10, 0.28, 0.38]); letter(ax, "e", x=-0.02, y=1.06)
cont_order = ["Asia", "Africa", "Europe", "N_America", "S_America", "Oceania"]
data, labs = [], []
for c in cont_order:
    sel = dual & (continent == c) & np.isfinite(dsoc)
    if sel.sum() < 30:
        continue
    idx = np.where(sel)[0]
    if len(idx) > 5000:
        idx = rng.choice(idx, 5000, replace=False)
    data.append(dsoc[idx]); labs.append(c.replace("_", " "))
bp = ax.boxplot(data, vert=False, patch_artist=True, widths=0.55, showfliers=False,
                medianprops=dict(color=INK, lw=0.9),
                whiskerprops=dict(color=INK, lw=0.5),
                capprops=dict(color=INK, lw=0.5),
                boxprops=dict(lw=0.5, edgecolor=INK))
for patch in bp["boxes"]:
    patch.set_facecolor("#6b8cae"); patch.set_alpha(0.88)
ax.axvline(0, color="#888", lw=0.45, ls="--")
ax.set_yticks(range(1, len(labs)+1)); ax.set_yticklabels(labs, fontsize=6)
ax.set_xlabel("Cell microbial ΔSOC (Mg C ha⁻¹)")
save(fig, "Fig7_hotspots_zooms")

# =============================================================================
# Fig8 — Boundary conditions + MAOC/POC association
# =============================================================================
fig = plt.figure(figsize=(7.4, 5.0))

ax = fig.add_axes([0.06, 0.12, 0.40, 0.78]); letter(ax, "a", x=-0.02, y=1.02)
ax.set_xlim(0, 10); ax.set_ylim(0, 10); ax.axis("off")
items = [
    (CREAM, CORAL, "1  Mask: crop ∩ ΔpH<0\n(all-land flips microbial sign)"),
    ("#e8eef4", INDIGO, "2  Prior ≠ spatial OLS\n(Malik + vs cropland partial −)"),
    ("#f4f1ea", NAVY, "3  Necromass unresolved\n(Fu 2025 opposite-sign association)"),
    ("#eef2f0", SLATE, "4  MAOC/POC not explained\nby N-driven ΔCUE alone (|ρ|≲0.2)"),
]
for i, (fc, ec, text) in enumerate(items):
    y = 8.4 - i * 2.2
    p = FancyBboxPatch((0.3, y - 0.95), 9.4, 1.9,
                       boxstyle="round,pad=0.12,rounding_size=0.12",
                       facecolor=fc, edgecolor=ec, lw=1.0)
    ax.add_patch(p)
    ax.text(5.0, y, text, ha="center", va="center", fontsize=6.5, color=INK, linespacing=1.25)

ax = fig.add_axes([0.55, 0.55, 0.40, 0.38]); letter(ax, "b", x=-0.02, y=1.05)
sel = hl & np.isfinite(dcue) & np.isfinite(dMA)
ii = rng.choice(np.where(sel)[0], min(20000, int(sel.sum())), replace=False)
ax.scatter(dcue[ii], dMA[ii], s=1.5, c=INDIGO, alpha=0.12, rasterized=True, linewidths=0)
ax.axhline(0, color=INK, lw=0.35); ax.axvline(0, color=INK, lw=0.35)
ax.set_xlabel("ΔCUE"); ax.set_ylabel("Parent ΔMAOC")
r = NUM["MAOC_POC_honest"]["spearman"]["spearman_dcue_dMA"]
ax.text(0.04, 0.06, f"ρ={r:.2f}", transform=ax.transAxes, fontsize=6,
        bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none", alpha=0.85))

ax2 = fig.add_axes([0.55, 0.10, 0.40, 0.38]); letter(ax2, "c", x=-0.02, y=1.05)
sel = hl & np.isfinite(dcue) & np.isfinite(dPO)
ii = rng.choice(np.where(sel)[0], min(20000, int(sel.sum())), replace=False)
ax2.scatter(dcue[ii], dPO[ii], s=1.5, c=CORAL, alpha=0.12, rasterized=True, linewidths=0)
ax2.axhline(0, color=INK, lw=0.35); ax2.axvline(0, color=INK, lw=0.35)
ax2.set_xlabel("ΔCUE"); ax2.set_ylabel("Parent ΔPOC")
r = NUM["MAOC_POC_honest"]["spearman"]["spearman_dcue_dPO"]
ax2.text(0.04, 0.06, f"ρ={r:.2f}", transform=ax2.transAxes, fontsize=6,
         bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none", alpha=0.85))
save(fig, "Fig8_boundaries_MAOC")

# =============================================================================
# Extended Data
# =============================================================================
fig = plt.figure(figsize=(7.0, 3.6))
ax = mapax(fig, [0.02, 0.12, 0.96, 0.82])
bins = [0.05, 0.15, 0.22, 0.28, 0.34, 0.40, 0.48, 0.60]
classed(ax, cue, bins, CUE_COLS); letter(ax, "a")
cbar(fig, [0.28, 0.06, 0.44, 0.035], CUE_COLS, bins, "Present CUE (Tao 2023)")
save(fig, "ExtFig1_present_CUE")

fig = plt.figure(figsize=(7.0, 3.6))
ax = mapax(fig, [0.02, 0.12, 0.96, 0.82])
classed(ax, np.where(crop, chem, np.nan), [0, 0.02, 0.05, 0.10, 0.20, 0.40, 1.0], CHEM_COLS)
letter(ax, "a")
cbar(fig, [0.28, 0.06, 0.44, 0.035], CHEM_COLS, [0, 0.02, 0.05, 0.10, 0.20, 0.40, 1.0],
     "Chem. SIC loss 0–30 (Mg C ha⁻¹)")
save(fig, "ExtFig2_chem_SIC_cropland")

fig = plt.figure(figsize=(7.0, 3.4))
ax = fig.add_axes([0.10, 0.15, 0.38, 0.75]); letter(ax, "a", x=-0.02, y=1.04)
g = cd["CUE"]["cropland"]["hgb_partial"]["grid_pH"]
p = cd["CUE"]["cropland"]["hgb_partial"]["pred"]
ax.plot(g, p, color=INDIGO, lw=1.6); ax.set_xlabel("pH"); ax.set_ylabel("Partial CUE (HGB)")
ax2 = fig.add_axes([0.58, 0.15, 0.38, 0.75]); letter(ax2, "b", x=-0.02, y=1.04)
g2 = cd["fung_prop"]["cropland"]["hgb_partial"]["grid_pH"]
p2 = cd["fung_prop"]["cropland"]["hgb_partial"]["pred"]
ax2.plot(g2, p2, color=CORAL, lw=1.6); ax2.set_xlabel("pH"); ax2.set_ylabel("Partial fungal proportion (HGB)")
save(fig, "ExtFig3_partial_responses")

fig = plt.figure(figsize=(6.0, 2.8))
ax = fig.add_axes([0.08, 0.15, 0.84, 0.70]); ax.axis("off"); letter(ax, "a", x=-0.02, y=1.08)
ax.set_xlim(0, 10); ax.set_ylim(0, 5)
p = FancyBboxPatch((0.5, 0.8), 9.0, 3.4, boxstyle="round,pad=0.2,rounding_size=0.15",
                   facecolor=CREAM, edgecolor=CORAL, lw=1.0)
ax.add_patch(p)
ax.text(5.0, 3.2, "Necromass path unresolved", ha="center", fontsize=9, fontweight="bold", color=NAVY)
ax.text(5.0, 2.0, "Fu et al. 2025 (GCB): lower pH associated with\n"
        "higher fungal/bacterial necromass carbon.\n"
        "Opposite sign vs acidification→necromass-loss narrative.\n"
        "No Pg invented; path left open.",
        ha="center", va="center", fontsize=6.5, color=INK, linespacing=1.35)
save(fig, "ExtFig4_necromass_gap")

# tables (same as v05)
rows = []
for resp, key in [("CUE", "CUE"), ("fungal_proportion", "fung_prop")]:
    rows.append({
        "response": resp, "scope": "cropland",
        "raw_OLS_slope_per_pH": cd[key]["cropland"]["raw_ols_slope"],
        "partial_pH_slope": cd[key]["cropland"]["multivariate"]["partial_pH_slope"],
        "partial_pH_SE": cd[key]["cropland"]["multivariate"]["partial_pH_se"],
        "partial_pH_r": cd[key]["cropland"]["multivariate"]["partial_pH_r"],
        "n": cd[key]["cropland"]["multivariate"]["n"],
        "r2_full": cd[key]["cropland"]["multivariate"]["r2_full"],
        "HGB_local_slope_5.7_6.7": cd[key]["cropland"]["hgb_partial"]["local_slope_5.7_6.7"],
    })
sens_rows = []
for k, v in sg.items():
    sens_rows.append({
        "key": k, "slope": v["slope"], "eps": v["eps"],
        "headline_microbial_dSOC_Pg": v["headline_microbial_dSOC_Pg"],
        "all_land_microbial_dSOC_Pg": v["all_land_microbial_dSOC_Pg"],
        "acid_only_microbial_dSOC_Pg": v["acid_only_microbial_dSOC_Pg"],
    })
with open(TAB / "ExtData_Table1_partial_slopes.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
with open(TAB / "ExtData_Table2_sensitivity_grid.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(sens_rows[0].keys())); w.writeheader(); w.writerows(sens_rows)

md1 = ["# Extended Data Table 1 | Spatial pH responses (cropland)\n",
       "Covariates: MAT, log MAP, log SOC. Diagnostic only; projection uses Malik prior.\n",
       "| Response | n | Raw OLS /pH | Partial /pH | SE | partial r | R² full | HGB local |\n",
       "|---|---:|---:|---:|---:|---:|---:|---:|\n"]
for r in rows:
    md1.append(f"| {r['response']} | {r['n']} | {r['raw_OLS_slope_per_pH']:.4f} | "
               f"{r['partial_pH_slope']:.4f} | {r['partial_pH_SE']:.5f} | {r['partial_pH_r']:.3f} | "
               f"{r['r2_full']:.3f} | {r['HGB_local_slope_5.7_6.7']:.4f} |\n")
(TAB / "ExtData_Table1_partial_slopes.md").write_text("".join(md1))
md2 = ["# Extended Data Table 2 | Slope × ε sensitivity (SSP5-8.5 headline)\n",
       "| Slope (CUE/pH) | ε | Headline mic. ΔSOC (Pg) | All-land (Pg) | Acid-only (Pg) |\n",
       "|---:|---:|---:|---:|---:|\n"]
for r in sens_rows:
    md2.append(f"| {r['slope']} | {r['eps']:.4f} | {r['headline_microbial_dSOC_Pg']:.3f} | "
               f"{r['all_land_microbial_dSOC_Pg']:.2f} | {r['acid_only_microbial_dSOC_Pg']:.3f} |\n")
(TAB / "ExtData_Table2_sensitivity_grid.md").write_text("".join(md2))

meta = {
    "version": "v07_imrd",
    "numbers": "out/numbers_v03.json",
    "figures": sorted([p.name for p in FIG.glob("*.png")]),
    "palette": "indigo/coral/slate (distinct from v05 teal-ochre)",
    "main_figs": [
        "Fig1_dual_pathways", "Fig2_diagnostics", "Fig3_dph_chem_maps",
        "Fig4_mic_dual_maps", "Fig5_bivariate_dualhit", "Fig6_importance_sensitivity",
        "Fig7_hotspots_zooms", "Fig8_boundaries_MAOC",
    ],
    "note": "IMRD layout: 8 main figs; letters only; grey no-data; discrete colorbars.",
}
(OUT / "v07_figure_meta.json").write_text(json.dumps(meta, indent=2))
print("done", len(list(FIG.glob('*.png'))), "pngs")
