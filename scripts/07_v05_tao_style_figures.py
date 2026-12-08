#!/usr/bin/env python3
"""v05 Tao-style main figures (Fig1–5) + Extended/SI.
Numbers locked to numbers_v03.json; maps from maps_v02_ssp585.npz.
No subplot titles — panel letters a/b/c only. Compact, no overlaps.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
from scipy import stats
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm, LinearSegmentedColormap
from matplotlib.patches import Rectangle, FancyBboxPatch, FancyArrowPatch, Circle, Polygon
from matplotlib.lines import Line2D
import matplotlib.patches as mpatches
import cartopy.crs as ccrs
import cartopy.feature as cfeat

ROOT = Path("/workspace/soil_microbe")
SG = Path("/workspace/soil_global")
OUT = ROOT / "out"
FIG = ROOT / "figs" / "v05_tao_style"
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

GREY = "#d4d0c8"
INK = "#222222"
TEAL = "#2f6f5e"
OCHRE = "#8b5a2b"
DARK = "#3d2a1a"
CREAM = "#f5efe4"
CLIM_COLS = {
    "Tropical": "#c44e3a",
    "Subtropical": "#d4a04a",
    "Temperate": "#5a9e6a",
    "Boreal": "#3a6ea5",
}
DPH_COLS = ["#3d1f0a", "#8a4b1f", "#c9843c", "#e8d7b8", "#9dcbbc", "#3f8f78", "#145244"]
CHEM_COLS = ["#f5efe4", "#e0c49a", "#b06a38", "#6b3a22", "#2c1810", "#1a0e08"]
MIC_COLS = ["#dcefe6", "#8fbfa0", "#3d8a6a", "#1f5a48", "#0f2f28", "#081a16"]
DUAL_COLS = ["#f0ebe3", "#c9b896", "#8b6a4a", "#5a3a28", "#2a1810"]
CUE_COLS = ["#f7f1e1", "#e8d5a8", "#c9b06a", "#8f9e5a", "#4f8f70", "#2a6b5a", "#134038"]
FUNG_COLS = ["#f7f1e1", "#e6d3a8", "#c4b06a", "#7f9a5a", "#3d7a5c", "#1f5244", "#0d2e28"]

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
micl = np.where(np.isfinite(dsoc), -dsoc, np.nan)  # positive = loss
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

def mapax(fig, rect):
    ax = fig.add_axes(rect, projection=ccrs.Robinson())
    ax.set_extent([-180, 180, -56, 82], ccrs.PlateCarree())
    ax.add_feature(cfeat.LAND.with_scale("110m"), facecolor=GREY, edgecolor="none", zorder=0)
    ax.add_feature(cfeat.COASTLINE.with_scale("110m"), edgecolor="#7a766e", linewidth=0.25, zorder=2)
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
    ax.text(x, y, s, transform=ax.transAxes, fontsize=9, fontweight="bold",
            va="top", ha="left", color=INK,
            bbox=dict(boxstyle="square,pad=0.12", facecolor="white", edgecolor="none", alpha=0.85),
            zorder=10)

def save(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=300, bbox_inches="tight", pad_inches=0.04, facecolor="white")
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight", pad_inches=0.04, facecolor="white")
    plt.close(fig)
    print("saved", name)

def clim_box(ax, values, bands, mask_ok, unit_scale=1.0, xlim=None):
    """Horizontal boxplots by climate band (Tao Fig3 style)."""
    order = ["Tropical", "Subtropical", "Temperate", "Boreal"]
    data = []
    cols = []
    labels = []
    for b in order:
        sel = mask_ok & (lat_band == b) & np.isfinite(values)
        if sel.sum() < 20:
            continue
        vals = values[sel] * unit_scale
        # subsample for speed / whiskers
        if sel.sum() > 8000:
            idx = rng.choice(np.where(sel)[0], 8000, replace=False)
            vals = values[idx] * unit_scale
        data.append(vals)
        cols.append(CLIM_COLS[b])
        labels.append(b)
    if not data:
        return
    bp = ax.boxplot(data, vert=False, patch_artist=True, widths=0.55,
                    showfliers=False, medianprops=dict(color=INK, lw=0.9),
                    whiskerprops=dict(color=INK, lw=0.5),
                    capprops=dict(color=INK, lw=0.5),
                    boxprops=dict(lw=0.5, edgecolor=INK))
    for patch, c in zip(bp["boxes"], cols):
        patch.set_facecolor(c)
        patch.set_alpha(0.85)
    ax.set_yticks(range(1, len(labels) + 1))
    ax.set_yticklabels(labels, fontsize=5.5)
    ax.tick_params(axis="x", labelsize=5.5)
    if xlim is not None:
        ax.set_xlim(*xlim)
    ax.axvline(0, color="#888", lw=0.4, ls="--", zorder=0)

print("building v05 Tao-style Fig1–5 + Extended")

# =============================================================================
# Fig1 — Conceptual dual-hit pathways (Tao Fig1 logic)
# =============================================================================
fig = plt.figure(figsize=(7.2, 5.6))

def draw_path_panel(ax, mode="chem"):
    ax.set_xlim(0, 10); ax.set_ylim(0, 10)
    ax.axis("off")
    # boxes
    def box(x, y, w, h, text, fc, ec=INK, fs=6.2):
        p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.12,rounding_size=0.15",
                           facecolor=fc, edgecolor=ec, lw=0.7, zorder=2)
        ax.add_patch(p)
        ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=fs,
                color=INK, zorder=3, linespacing=1.15)

    def arrow(x1, y1, x2, y2, color=INK):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color=color, lw=1.0,
                                    mutation_scale=9), zorder=4)

    # shared top
    box(3.2, 8.6, 3.6, 1.0, "N fertilization\n→ ΔpH (Huang)", "#efe6d8")
    if mode == "chem":
        box(0.4, 6.4, 3.4, 1.1, "H⁺ / carbonate\nequilibria", "#f0d9b8")
        box(6.2, 6.4, 3.4, 1.1, "SIC pool\n(CaCO₃, …)", "#e8d5a8")
        box(3.0, 3.8, 4.0, 1.2, "Chemical\nSIC dissolution", "#c9843c")
        box(3.0, 1.2, 4.0, 1.2, "ΔSIC < 0\n(loss as CO₂ / HCO₃⁻)", "#8b5a2b")
        arrow(5.0, 8.6, 2.1, 7.5, OCHRE)
        arrow(5.0, 8.6, 7.9, 7.5, OCHRE)
        arrow(2.1, 6.4, 4.2, 5.0, OCHRE)
        arrow(7.9, 6.4, 5.8, 5.0, OCHRE)
        arrow(5.0, 3.8, 5.0, 2.4, OCHRE)
        ax.text(5.0, 0.35, "Path 1 · chemical hit", ha="center", fontsize=7,
                fontweight="bold", color=OCHRE)
    else:
        box(0.4, 6.4, 3.4, 1.1, "Microbial CUE\n(Malik prior)", "#cfe6dc")
        box(6.2, 6.4, 3.4, 1.1, "Fungi / bacteria\n(Yu 2022)", "#b8d9c8")
        box(3.0, 3.8, 4.0, 1.2, "CUE ↓ with\nacidification", "#4f8f70")
        box(3.0, 1.2, 4.0, 1.2, "ΔSOC < 0\n(ε × ΔCUE/CUE)", "#2f6f5e")
        arrow(5.0, 8.6, 2.1, 7.5, TEAL)
        arrow(5.0, 8.6, 7.9, 7.5, TEAL)
        arrow(2.1, 6.4, 4.2, 5.0, TEAL)
        arrow(7.9, 6.4, 5.8, 5.0, TEAL)
        arrow(5.0, 3.8, 5.0, 2.4, TEAL)
        ax.text(5.0, 0.35, "Path 2 · microbial hit", ha="center", fontsize=7,
                fontweight="bold", color=TEAL)

axa = fig.add_axes([0.04, 0.38, 0.45, 0.58])
draw_path_panel(axa, "chem")
letter(axa, "a", x=0.02, y=0.98)

axb = fig.add_axes([0.52, 0.38, 0.45, 0.58])
draw_path_panel(axb, "mic")
letter(axb, "b", x=0.02, y=0.98)

# panel c — tension inset: prior vs observational slope
axc = fig.add_axes([0.10, 0.06, 0.38, 0.26])
letter(axc, "c", x=-0.02, y=1.08)
# schematic slopes
xs = np.linspace(4.5, 8.0, 50)
prior = 0.25 + 0.03 * (xs - 6.5)  # Malik positive
obs = 0.30 - 0.016 * (xs - 6.5)   # cropland partial negative
axc.plot(xs, prior, color=TEAL, lw=1.6, label="Malik prior (+)")
axc.plot(xs, obs, color=OCHRE, lw=1.6, ls="--", label="Spatial partial (−)")
axc.set_xlabel("pH")
axc.set_ylabel("CUE")
axc.legend(fontsize=5.5, loc="upper right", frameon=True, fancybox=False,
           edgecolor="#ccc", framealpha=0.92)
axc.set_xlim(4.5, 8.0)
axc.text(0.03, 0.08, "projection uses prior;\nspatial slope = diagnostic",
         transform=axc.transAxes, fontsize=5.2, color="#444",
         bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none", alpha=0.9))

# panel d — locked headline totals
axd = fig.add_axes([0.58, 0.06, 0.36, 0.26])
letter(axd, "d", x=-0.02, y=1.08)
labs = ["Chem.\nSIC", "Mic.\nSOC", "Dual\nmic", "Dual\nchem"]
vals = [h["chemical_SIC_loss_0_30_Pg"], -h["microbial_dSOC_0_30_Pg_central"],
        -h["dual_hit_microbial_dSOC_Pg"], h["dual_hit_chemical_SIC_loss_0_30_Pg"]]
cols = [OCHRE, TEAL, DARK, "#a0672e"]
axd.bar(range(4), vals, color=cols, width=0.72, edgecolor=INK, lw=0.3)
# whisker on mic
# bar shows loss>0; whisker spans sens_high..sens_low magnitudes
ylo = vals[1] - (-h["microbial_dSOC_0_30_Pg_sens_high"])  # down toward smaller loss
yhi = (-h["microbial_dSOC_0_30_Pg_sens_low"]) - vals[1]   # up toward larger loss
axd.errorbar(1, vals[1], yerr=[[ylo], [yhi]],
             fmt="none", ecolor="#1a332c", capsize=2.2, lw=0.9)
axd.set_xticks(range(4)); axd.set_xticklabels(labs, fontsize=5.8)
axd.set_ylabel("Pg C (loss > 0)", fontsize=6.5)
axd.axhline(0, color=INK, lw=0.4)
for i, v in enumerate(vals):
    axd.text(i, v + 0.08, f"{v:.2f}", ha="center", va="bottom", fontsize=5.5)
save(fig, "Fig1_dual_pathways")

# =============================================================================
# Fig2 — Diagnostic relationships (Tao Fig2 logic)
# =============================================================================
fig = plt.figure(figsize=(7.2, 6.4))

def density_scatter(ax, x, y, n=35000, cmap="viridis"):
    ok = np.isfinite(x) & np.isfinite(y)
    idx = np.where(ok)[0]
    if len(idx) > n:
        idx = rng.choice(idx, n, replace=False)
    xx, yy = x[idx], y[idx]
    # 2d hist for density coloring
    hb = ax.hexbin(xx, yy, gridsize=55, cmap="viridis", mincnt=1,
                   linewidths=0, rasterized=True)
    return hb, xx, yy

# a — cropland pH–CUE (raw + partial annotation)
ax = fig.add_axes([0.08, 0.55, 0.40, 0.40])
sel = crop & np.isfinite(ph) & np.isfinite(cue)
hb, xx, yy = density_scatter(ax, ph[sel], cue[sel])
fit = stats.linregress(xx, yy)
xs = np.linspace(np.nanpercentile(xx, 1), np.nanpercentile(xx, 99), 60)
ax.plot(xs, fit.intercept + fit.slope * xs, color="white", lw=2.0, zorder=5)
ax.plot(xs, fit.intercept + fit.slope * xs, color="#111", lw=1.1, zorder=6)
partial = cd["CUE"]["cropland"]["multivariate"]["partial_pH_slope"]
partial_r = cd["CUE"]["cropland"]["multivariate"]["partial_pH_r"]
txt = (f"raw slope = {fit.slope:+.4f}/pH\n"
       f"partial = {partial:+.4f}/pH\n"
       f"r_partial = {partial_r:.3f}")
ax.text(0.03, 0.97, txt, transform=ax.transAxes, va="top", fontsize=5.8,
        color="white",
        bbox=dict(boxstyle="square,pad=0.2", fc="#222", ec="none", alpha=0.72))
ax.set_xlabel("pH"); ax.set_ylabel("CUE")
letter(ax, "a")
cax = fig.add_axes([0.49, 0.55, 0.012, 0.40])
plt.colorbar(hb, cax=cax); cax.set_ylabel("count", fontsize=5.5)

# b — cropland pH–fungal proportion
ax = fig.add_axes([0.58, 0.55, 0.35, 0.40])
sel = crop & np.isfinite(ph) & np.isfinite(fp)
hb2, xx, yy = density_scatter(ax, ph[sel], fp[sel], cmap="plasma")
fit2 = stats.linregress(xx, yy)
xs = np.linspace(np.nanpercentile(xx, 1), np.nanpercentile(xx, 99), 60)
ax.plot(xs, fit2.intercept + fit2.slope * xs, color="white", lw=2.0, zorder=5)
ax.plot(xs, fit2.intercept + fit2.slope * xs, color="#111", lw=1.1, zorder=6)
pf = cd["fung_prop"]["cropland"]["multivariate"]["partial_pH_slope"]
txt = (f"raw slope = {fit2.slope:+.4f}/pH\n"
       f"partial = {pf:+.4f}/pH")
ax.text(0.03, 0.97, txt, transform=ax.transAxes, va="top", fontsize=5.8,
        color="white",
        bbox=dict(boxstyle="square,pad=0.2", fc="#222", ec="none", alpha=0.72))
ax.set_xlabel("pH"); ax.set_ylabel("Fungal proportion")
letter(ax, "b")

# c — ΔpH vs microbial ΔSOC on headline (cell-level)
ax = fig.add_axes([0.08, 0.08, 0.40, 0.38])
sel = hl & np.isfinite(dph) & np.isfinite(dsoc)
hb3, xx, yy = density_scatter(ax, dph[sel], dsoc[sel], n=30000)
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

# d — climate-coloured pH–CUE residual sketch (binned means)
ax = fig.add_axes([0.58, 0.08, 0.35, 0.38])
sel = crop & np.isfinite(ph) & np.isfinite(cue)
for b, col in CLIM_COLS.items():
    s2 = sel & (lat_band == b)
    if s2.sum() < 100:
        continue
    # bin means
    edges = np.arange(4.0, 8.6, 0.5)
    xm, ym, n = [], [], []
    for i in range(len(edges) - 1):
        m = s2 & (ph >= edges[i]) & (ph < edges[i+1])
        if m.sum() < 30:
            continue
        xm.append(0.5 * (edges[i] + edges[i+1]))
        ym.append(np.nanmean(cue[m]))
        n.append(m.sum())
    ax.plot(xm, ym, "-o", color=col, ms=3.5, lw=1.1, label=b, markeredgecolor="white", markeredgewidth=0.3)
ax.set_xlabel("pH"); ax.set_ylabel("Mean CUE")
ax.legend(fontsize=5.2, loc="upper right", frameon=True, fancybox=False,
          edgecolor="#ccc", framealpha=0.92, handlelength=1.2)
letter(ax, "d")
save(fig, "Fig2_diagnostics")

# =============================================================================
# Fig3 — Global maps + climate boxplots (Tao Fig3 logic)
# =============================================================================
fig = plt.figure(figsize=(7.2, 8.6))

panels = [
    ("a", np.where(hl, dph, np.nan), [-1.2, -0.6, -0.3, -0.1, -0.02, 0.02], DPH_COLS,
     "ΔpH", (-1.0, 0.05)),
    ("b", np.where(hl, chem, np.nan), [0, 0.02, 0.05, 0.10, 0.20, 0.40, 1.0], CHEM_COLS,
     "Chem. SIC loss\n(Mg C ha⁻¹)", (0, 0.5)),
    ("c", np.where(hl, micl, np.nan), [0, 0.5, 1.5, 3, 6, 12, 30], MIC_COLS,
     "Mic. SOC loss\n(Mg C ha⁻¹)", (0, 15)),
    ("d", np.where(dual, 1.0, np.where(hl, 0.35, np.nan)), [0, 0.2, 0.5, 0.8, 1.01],
     ["#e8e0d4", "#c9b896", "#8b5a2b", "#3d2a1a"], "Dual-hit\nintensity", (0, 1.05)),
]

# 4 rows: map left, box right
ys = [0.755, 0.525, 0.295, 0.065]
for i, (let, arr, bins, cols, lab, xlim) in enumerate(panels):
    y0 = ys[i]
    axm = mapax(fig, [0.01, y0, 0.62, 0.21])
    classed(axm, arr, bins, cols)
    letter(axm, let)
    cbar(fig, [0.12, y0 - 0.018, 0.40, 0.010], cols, bins, lab.replace("\n", " "))
    axb = fig.add_axes([0.70, y0 + 0.02, 0.27, 0.17])
    if i == 3:
        clim_box(axb, np.where(dual, micl, np.nan), lat_band, dual & np.isfinite(micl), xlim=(0, 15))
        axb.set_xlabel("Mic. loss on dual-hit", fontsize=5.5)
    else:
        clim_box(axb, arr, lat_band, hl & np.isfinite(arr), xlim=xlim)
save(fig, "Fig3_global_maps_climate")

# =============================================================================
# Fig4 — Relative importance / sensitivity (Tao Fig4 logic)
# =============================================================================
fig = plt.figure(figsize=(7.2, 5.4))

# a — path decomposition bars across SSPs
ax = fig.add_axes([0.08, 0.55, 0.42, 0.40])
letter(ax, "a", x=-0.02, y=1.05)
xs = np.arange(len(SSPs))
w = 0.36
mic_vals = [results_by[s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_central"] for s in SSPs]
chem_vals = [results_by[s]["headline_crop_x_acid"]["chemical_SIC_loss_0_30_Pg"] for s in SSPs]
los = [results_by[s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_low"] for s in SSPs]
his = [results_by[s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_high"] for s in SSPs]
ax.bar(xs - w/2, mic_vals, w, color=TEAL, edgecolor=INK, lw=0.3, label="Mic. ΔSOC")
ax.bar(xs + w/2, [-c for c in chem_vals], w, color=OCHRE, edgecolor=INK, lw=0.3, label="−Chem. SIC")
ylo = np.minimum(mic_vals, los); yhi = np.maximum(mic_vals, his)
ax.errorbar(xs - w/2, mic_vals,
            yerr=[np.array(mic_vals) - ylo, yhi - np.array(mic_vals)],
            fmt="none", ecolor="#1a332c", capsize=2.0, lw=0.85)
ax.axhline(0, color=INK, lw=0.45)
ax.set_xticks(xs); ax.set_xticklabels([SSP_LBL[s] for s in SSPs], fontsize=6, rotation=10)
ax.set_ylabel("Pg C (0–30 cm)")
ax.legend(fontsize=5.5, loc="lower left", frameon=True, fancybox=False,
          edgecolor="#ccc", framealpha=0.92)

# b — slope × ε sensitivity heatmap
ax = fig.add_axes([0.58, 0.55, 0.36, 0.40])
letter(ax, "b", x=-0.02, y=1.05)
sg = results_by["585"]["sensitivity_grid"]
slopes = [0.015, 0.03, 0.05]
eps_keys = ["low", "mid", "high"]
eps_vals = [0.5, NUM["elasticity"]["mid_MAT_partial"], 1.5]
mat = np.zeros((3, 3))
for i, sl in enumerate(["low", "mid", "high"]):
    for j, ek in enumerate(eps_keys):
        mat[i, j] = sg[f"{sl}_eps_{ek}"]["headline_microbial_dSOC_Pg"]
im = ax.imshow(mat, cmap="YlOrBr_r", aspect="auto")
ax.set_xticks(range(3)); ax.set_xticklabels([f"ε={e:.2g}" for e in eps_vals], fontsize=6)
ax.set_yticks(range(3)); ax.set_yticklabels([f"slope={s}" for s in slopes], fontsize=6)
for i in range(3):
    for j in range(3):
        ax.text(j, i, f"{mat[i,j]:.2f}", ha="center", va="center", fontsize=6.5,
                color="white" if mat[i, j] < -2.5 else INK)
ax.set_xlabel("CUE→SOC elasticity")
cax = fig.add_axes([0.95, 0.55, 0.015, 0.40])
plt.colorbar(im, cax=cax); cax.set_ylabel("Mic. ΔSOC (Pg)", fontsize=5.5)

# c — mask contrast (importance of boundary condition)
ax = fig.add_axes([0.08, 0.08, 0.42, 0.38])
letter(ax, "c", x=-0.02, y=1.06)
si = results_by["585"]["SI_contrast"]
names = ["All land", "Crop only", "Acid only", "Crop∩acid\n(headline)"]
vals = [si["all_land_microbial_dSOC_Pg"], si["crop_only_microbial_dSOC_Pg"],
        si["acid_only_microbial_dSOC_Pg"], h["microbial_dSOC_0_30_Pg_central"]]
cols = ["#b0a090", "#8a7a60", TEAL, DARK]
ax.barh(range(4), vals, color=cols, edgecolor=INK, lw=0.3, height=0.65)
ax.axvline(0, color=INK, lw=0.5)
ax.set_yticks(range(4)); ax.set_yticklabels(names, fontsize=6.5)
ax.set_xlabel("Microbial ΔSOC (Pg C)")
ax.invert_yaxis()
for i, v in enumerate(vals):
    ax.text(v + (1.2 if v >= 0 else -1.2), i, f"{v:.1f}", va="center",
            ha="left" if v >= 0 else "right", fontsize=5.8)

# d — relative path share on dual-hit
ax = fig.add_axes([0.58, 0.08, 0.36, 0.38])
letter(ax, "d", x=-0.02, y=1.06)
mic_d = -h["dual_hit_microbial_dSOC_Pg"]
chem_d = h["dual_hit_chemical_SIC_loss_0_30_Pg"]
tot = mic_d + chem_d
ax.bar([0], [mic_d], color=TEAL, width=0.55, edgecolor=INK, lw=0.3, label="Mic. SOC")
ax.bar([0], [chem_d], bottom=[mic_d], color=OCHRE, width=0.55, edgecolor=INK, lw=0.3, label="Chem. SIC")
ax.set_xlim(-0.8, 0.8); ax.set_xticks([])
ax.set_ylabel("Pg C on dual-hit land")
ax.text(0, tot + 0.08, f"total {tot:.2f} Pg\nmic {100*mic_d/tot:.0f}% · chem {100*chem_d/tot:.0f}%",
        ha="center", va="bottom", fontsize=6)
ax.legend(fontsize=5.5, loc="upper right", frameon=True, fancybox=False,
          edgecolor="#ccc", framealpha=0.92)
ax.set_ylim(0, tot * 1.35)
save(fig, "Fig4_importance_sensitivity")

# =============================================================================
# Fig5 — Hotspots + fungi heterogeneity + boundary conditions
# =============================================================================
fig = plt.figure(figsize=(7.2, 6.0))

# a — country/region dual-hit bars
ax = fig.add_axes([0.10, 0.55, 0.38, 0.40])
letter(ax, "a", x=-0.02, y=1.05)
names = list(hots.keys())
labels = ["India", "N China", "Europe", "US Midwest", "SE Asia"]
mic_h = [-hots[n]["microbial_dSOC_Pg"] for n in names]
chem_h = [hots[n]["chemical_SIC_loss_0_30_Pg"] for n in names]
y = np.arange(len(names))
ax.barh(y - 0.16, mic_h, 0.30, color=TEAL, edgecolor=INK, lw=0.25, label="Mic. SOC")
ax.barh(y + 0.16, chem_h, 0.30, color=OCHRE, edgecolor=INK, lw=0.25, label="Chem. SIC")
ax.set_yticks(y); ax.set_yticklabels(labels, fontsize=6.5)
ax.set_xlabel("Pg C (0–30 cm)")
ax.invert_yaxis()
ax.legend(fontsize=5.5, loc="lower right", frameon=True, fancybox=False,
          edgecolor="#ccc", framealpha=0.92)

# b — fungal proportion change on headline
ax = mapax(fig, [0.52, 0.52, 0.46, 0.42])
df_hl = np.where(hl, dfung, np.nan)
dbins = [-0.005, 0.0, 0.01, 0.02, 0.04, 0.06, 0.10, 0.16]
classed(ax, df_hl, dbins, ["#f7f1e1", "#dce8dc", "#9ecfb8", "#6bb392", "#3d8a6a", "#1f5c45", "#0d3326"])
letter(ax, "b")
cbar(fig, [0.60, 0.505, 0.30, 0.012],
     ["#f7f1e1", "#dce8dc", "#9ecfb8", "#6bb392", "#3d8a6a", "#1f5c45", "#0d3326"],
     dbins, "Δ fungal proportion")

# c — continent forest of cell microbial ΔSOC on dual-hit
ax = fig.add_axes([0.10, 0.08, 0.38, 0.36])
letter(ax, "c", x=-0.02, y=1.06)
cont_order = ["Asia", "Africa", "Europe", "N_America", "S_America", "Oceania"]
data, labs = [], []
for c in cont_order:
    sel = dual & (continent == c) & np.isfinite(dsoc)
    if sel.sum() < 30:
        continue
    idx = np.where(sel)[0]
    if len(idx) > 5000:
        idx = rng.choice(idx, 5000, replace=False)
    data.append(dsoc[idx])
    labs.append(c.replace("_", " "))
bp = ax.boxplot(data, vert=False, patch_artist=True, widths=0.55, showfliers=False,
                medianprops=dict(color=INK, lw=0.9),
                whiskerprops=dict(color=INK, lw=0.5),
                capprops=dict(color=INK, lw=0.5),
                boxprops=dict(lw=0.5, edgecolor=INK))
for patch in bp["boxes"]:
    patch.set_facecolor("#8fbfa0"); patch.set_alpha(0.85)
ax.axvline(0, color="#888", lw=0.45, ls="--")
ax.set_yticks(range(1, len(labs)+1)); ax.set_yticklabels(labs, fontsize=6)
ax.set_xlabel("Cell microbial ΔSOC (Mg C ha⁻¹)")

# d — boundary-condition checklist (visual, not text titles inside)
ax = fig.add_axes([0.58, 0.08, 0.36, 0.36])
letter(ax, "d", x=-0.02, y=1.06)
ax.set_xlim(0, 10); ax.set_ylim(0, 10); ax.axis("off")
items = [
    (CREAM, OCHRE, "Mask: crop ∩ ΔpH<0\n(all-land flips sign)"),
    ("#e8f0ec", TEAL, "Prior ≠ spatial OLS\n(Malik + vs partial −)"),
    ("#f0ebe3", DARK, "Necromass unresolved\n(Fu 2025 opposite sign)"),
    ("#eef2f0", "#555", "MAOC/POC not explained\nby N-driven ΔCUE alone"),
]
for i, (fc, ec, text) in enumerate(items):
    y = 8.2 - i * 2.2
    p = FancyBboxPatch((0.4, y - 0.9), 9.2, 1.8,
                       boxstyle="round,pad=0.12,rounding_size=0.12",
                       facecolor=fc, edgecolor=ec, lw=0.8)
    ax.add_patch(p)
    ax.text(5.0, y, text, ha="center", va="center", fontsize=6.2, color=INK, linespacing=1.2)
save(fig, "Fig5_hotspots_boundaries")

# =============================================================================
# Extended Data / SI
# =============================================================================
# Ext Fig1 — present CUE map
fig = plt.figure(figsize=(7.0, 3.6))
ax = mapax(fig, [0.02, 0.12, 0.96, 0.82])
bins = [0.05, 0.15, 0.22, 0.28, 0.34, 0.40, 0.48, 0.60]
classed(ax, cue, bins, CUE_COLS)
letter(ax, "a")
cbar(fig, [0.28, 0.06, 0.44, 0.035], CUE_COLS, bins, "Present CUE (Tao 2023)")
save(fig, "ExtFig1_present_CUE")

# Ext Fig2 — chemical SIC loss cropland
fig = plt.figure(figsize=(7.0, 3.6))
ax = mapax(fig, [0.02, 0.12, 0.96, 0.82])
classed(ax, np.where(crop, chem, np.nan), [0, 0.02, 0.05, 0.10, 0.20, 0.40, 1.0], CHEM_COLS)
letter(ax, "a")
cbar(fig, [0.28, 0.06, 0.44, 0.035], CHEM_COLS, [0, 0.02, 0.05, 0.10, 0.20, 0.40, 1.0],
     "Chem. SIC loss 0–30 (Mg C ha⁻¹)")
save(fig, "ExtFig2_chem_SIC_cropland")

# Ext Fig3 — microbial SOC loss
fig = plt.figure(figsize=(7.0, 3.6))
ax = mapax(fig, [0.02, 0.12, 0.96, 0.82])
classed(ax, np.where(hl, micl, np.nan), [0, 0.5, 1.5, 3, 6, 12, 30], MIC_COLS)
letter(ax, "a")
cbar(fig, [0.28, 0.06, 0.44, 0.035], MIC_COLS, [0, 0.5, 1.5, 3, 6, 12, 30],
     "Mic. SOC loss (Mg C ha⁻¹)")
save(fig, "ExtFig3_mic_SOC_loss")

# Ext Fig4 — bivariate dual hit
fig = plt.figure(figsize=(7.0, 4.2))
ax = mapax(fig, [0.02, 0.06, 0.96, 0.90])
cols4 = {(0, 0): "#c8b896", (1, 0): "#8b5a2b", (0, 1): "#2f6f5e", (1, 1): "#3d2a1a"}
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
L = ax.inset_axes([0.01, 0.02, 0.13, 0.22])
for (i, j), c in cols4.items():
    L.add_patch(Rectangle((i, j), 1, 1, color=c, lw=0.3, ec="white"))
L.set_xlim(0, 2); L.set_ylim(0, 2)
L.set_xticks([0.5, 1.5]); L.set_yticks([0.5, 1.5])
L.set_xticklabels(["no", "yes"], fontsize=5)
L.set_yticklabels(["no", "yes"], fontsize=5)
L.set_xlabel("Chem. SIC loss", fontsize=5)
L.set_ylabel("Mic. SOC loss", fontsize=5)
L.tick_params(length=0)
save(fig, "ExtFig4_bivariate_dualhit")

# Ext Fig5 — HGB partial response curves
fig = plt.figure(figsize=(7.0, 3.4))
ax = fig.add_axes([0.10, 0.15, 0.38, 0.75])
letter(ax, "a", x=-0.02, y=1.04)
g = cd["CUE"]["cropland"]["hgb_partial"]["grid_pH"]
p = cd["CUE"]["cropland"]["hgb_partial"]["pred"]
ax.plot(g, p, color=TEAL, lw=1.5)
ax.set_xlabel("pH"); ax.set_ylabel("Partial CUE (HGB)")
ax2 = fig.add_axes([0.58, 0.15, 0.38, 0.75])
letter(ax2, "b", x=-0.02, y=1.04)
g2 = cd["fung_prop"]["cropland"]["hgb_partial"]["grid_pH"]
p2 = cd["fung_prop"]["cropland"]["hgb_partial"]["pred"]
ax2.plot(g2, p2, color=OCHRE, lw=1.5)
ax2.set_xlabel("pH"); ax2.set_ylabel("Partial fungal proportion (HGB)")
save(fig, "ExtFig5_partial_responses")

# Ext Fig6 — MAOC/POC vs ΔCUE
fig = plt.figure(figsize=(7.0, 3.4))
ax = fig.add_axes([0.10, 0.15, 0.38, 0.75])
letter(ax, "a", x=-0.02, y=1.04)
sel = hl & np.isfinite(dcue) & np.isfinite(dMA)
ii = rng.choice(np.where(sel)[0], min(20000, int(sel.sum())), replace=False)
ax.scatter(dcue[ii], dMA[ii], s=1.5, c=TEAL, alpha=0.12, rasterized=True, linewidths=0)
ax.axhline(0, color=INK, lw=0.35); ax.axvline(0, color=INK, lw=0.35)
ax.set_xlabel("ΔCUE"); ax.set_ylabel("Parent ΔMAOC")
r = NUM["MAOC_POC_honest"]["spearman"]["spearman_dcue_dMA"]
ax.text(0.04, 0.06, f"ρ={r:.2f}", transform=ax.transAxes, fontsize=6,
        bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none", alpha=0.85))
ax2 = fig.add_axes([0.58, 0.15, 0.38, 0.75])
letter(ax2, "b", x=-0.02, y=1.04)
sel = hl & np.isfinite(dcue) & np.isfinite(dPO)
ii = rng.choice(np.where(sel)[0], min(20000, int(sel.sum())), replace=False)
ax2.scatter(dcue[ii], dPO[ii], s=1.5, c=OCHRE, alpha=0.12, rasterized=True, linewidths=0)
ax2.axhline(0, color=INK, lw=0.35); ax2.axvline(0, color=INK, lw=0.35)
ax2.set_xlabel("ΔCUE"); ax2.set_ylabel("Parent ΔPOC")
r = NUM["MAOC_POC_honest"]["spearman"]["spearman_dcue_dPO"]
ax2.text(0.04, 0.06, f"ρ={r:.2f}", transform=ax2.transAxes, fontsize=6,
         bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none", alpha=0.85))
save(fig, "ExtFig6_MAOC_POC")

# Ext Fig7 — necromass gap note (schematic)
fig = plt.figure(figsize=(6.0, 2.8))
ax = fig.add_axes([0.08, 0.15, 0.84, 0.70])
ax.axis("off")
letter(ax, "a", x=-0.02, y=1.08)
ax.set_xlim(0, 10); ax.set_ylim(0, 5)
p = FancyBboxPatch((0.5, 0.8), 9.0, 3.4, boxstyle="round,pad=0.2,rounding_size=0.15",
                   facecolor=CREAM, edgecolor=OCHRE, lw=1.0)
ax.add_patch(p)
ax.text(5.0, 3.2, "Necromass path unresolved", ha="center", fontsize=9, fontweight="bold", color=DARK)
ax.text(5.0, 2.0, "Fu et al. 2025 (GCB): lower pH associated with\n"
        "higher fungal/bacterial necromass carbon.\n"
        "Opposite sign vs acidification→necromass-loss narrative.\n"
        "No Pg invented; path left open.",
        ha="center", va="center", fontsize=6.5, color=INK, linespacing=1.35)
save(fig, "ExtFig7_necromass_gap")

# =============================================================================
# Tables
# =============================================================================
# Extended Data Table 1 — cropland mixed/partial slopes
rows = []
rows.append({
    "response": "CUE",
    "scope": "cropland",
    "raw_OLS_slope_per_pH": cd["CUE"]["cropland"]["raw_ols_slope"],
    "partial_pH_slope": cd["CUE"]["cropland"]["multivariate"]["partial_pH_slope"],
    "partial_pH_SE": cd["CUE"]["cropland"]["multivariate"]["partial_pH_se"],
    "partial_pH_r": cd["CUE"]["cropland"]["multivariate"]["partial_pH_r"],
    "n": cd["CUE"]["cropland"]["multivariate"]["n"],
    "r2_full": cd["CUE"]["cropland"]["multivariate"]["r2_full"],
    "HGB_local_slope_5.7_6.7": cd["CUE"]["cropland"]["hgb_partial"]["local_slope_5.7_6.7"],
})
rows.append({
    "response": "fungal_proportion",
    "scope": "cropland",
    "raw_OLS_slope_per_pH": cd["fung_prop"]["cropland"]["raw_ols_slope"],
    "partial_pH_slope": cd["fung_prop"]["cropland"]["multivariate"]["partial_pH_slope"],
    "partial_pH_SE": cd["fung_prop"]["cropland"]["multivariate"]["partial_pH_se"],
    "partial_pH_r": cd["fung_prop"]["cropland"]["multivariate"]["partial_pH_r"],
    "n": cd["fung_prop"]["cropland"]["multivariate"]["n"],
    "r2_full": cd["fung_prop"]["cropland"]["multivariate"]["r2_full"],
    "HGB_local_slope_5.7_6.7": cd["fung_prop"]["cropland"]["hgb_partial"]["local_slope_5.7_6.7"],
})
# sensitivity table
sens_rows = []
for k, v in sg.items():
    sens_rows.append({
        "key": k,
        "slope": v["slope"],
        "eps": v["eps"],
        "headline_microbial_dSOC_Pg": v["headline_microbial_dSOC_Pg"],
        "all_land_microbial_dSOC_Pg": v["all_land_microbial_dSOC_Pg"],
        "acid_only_microbial_dSOC_Pg": v["acid_only_microbial_dSOC_Pg"],
    })

import csv
with open(TAB / "ExtData_Table1_partial_slopes.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)
with open(TAB / "ExtData_Table2_sensitivity_grid.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(sens_rows[0].keys()))
    w.writeheader(); w.writerows(sens_rows)

# markdown tables
md1 = ["# Extended Data Table 1 | Spatial pH responses (cropland)\n",
       "Covariates in multivariate model: MAT, log MAP, log SOC. Diagnostic only; projection uses Malik prior.\n",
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
    "version": "v05_tao_style",
    "numbers": "out/numbers_v03.json",
    "figures": sorted([p.name for p in FIG.glob("*.png")]),
    "tables": sorted([p.name for p in TAB.glob("*")]),
    "note": "Tao 2023 Nature skeleton: Fig1 pathways, Fig2 diagnostics, Fig3 maps+climate boxes, Fig4 importance, Fig5 hotspots/boundaries. Letters only, no subplot titles.",
}
(OUT / "v05_figure_meta.json").write_text(json.dumps(meta, indent=2))
print("done", len(meta["figures"]), "pngs")
