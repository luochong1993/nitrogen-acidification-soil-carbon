#!/usr/bin/env python3
"""v04 Science-style multi-panel figures for dual-hit nitrogen acidification.
Numbers locked to out/numbers_v03.json; maps from maps_v02_ssp585.npz.
Palette: teal–ochre–brown (distinct from parent blue–purple–red).
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm, LinearSegmentedColormap
from matplotlib.patches import Rectangle, FancyArrowPatch, FancyBboxPatch, Polygon as MplPolygon
from matplotlib.collections import PatchCollection
import matplotlib.gridspec as gridspec
import cartopy.crs as ccrs
import cartopy.feature as cfeat
import cartopy.io.shapereader as shpreader

ROOT = Path("/workspace/soil_microbe")
SG = Path("/workspace/soil_global")
OUT = ROOT / "out"
FIG = ROOT / "figs" / "v04"
FIG.mkdir(parents=True, exist_ok=True)

mpl.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 7.0,
    "axes.linewidth": 0.45,
    "axes.labelsize": 7.0,
    "xtick.labelsize": 6.0,
    "ytick.labelsize": 6.0,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "savefig.dpi": 300,
    "legend.frameon": False,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

# --- Distinct palette (NOT parent blue-purple-red) ---
GREY = "#d8d4cc"
OCEAN = "#ffffff"
INK = "#2b2b2b"
TEAL = "#1f6f5b"
OCHRE = "#b8732d"
BROWN = "#5c3a1e"
CREAM = "#f4efe4"
TEAL_SEQ = ["#f3f7f4", "#d5ebe0", "#a8d4c0", "#6fb89a", "#3d8f72", "#1f5f4c", "#0d3328"]
OCHRE_SEQ = ["#f7f1e6", "#edd9b0", "#d4a86a", "#b8732d", "#8a4e1c", "#5c3212", "#2e1808"]
DPH_DIV = ["#5c3212", "#8a4e1c", "#b8732d", "#e8d7b8", "#a8d4c0", "#3d8f72", "#0d3328"]  # acid brown → alkali teal
DCUE_DIV = ["#3d1a08", "#8a4e1c", "#c9843c", "#f0e6d2", "#9ecfb8", "#3d8f72", "#0d3328"]
LOSS_SEQ = ["#f7f1e6", "#e6c898", "#c9843c", "#8a4e1c", "#4a280f"]  # chemical loss
MICLOSS_SEQ = ["#e8f2ec", "#a8d4c0", "#3d8f72", "#1f5f4c", "#0a241c"]  # microbial loss
# Bivariate 3x3: x=chem loss (ochre), y=mic loss (teal) → high-high brown
BIVAR = {
    (0, 0): "#f0ebe3", (1, 0): "#e0c49a", (2, 0): "#b8732d",
    (0, 1): "#b8d4c8", (1, 1): "#8a9e78", (2, 1): "#6b5a3a",
    (0, 2): "#3d8f72", (1, 2): "#3a6b55", (2, 2): "#3a2a1a",
}

NUM = json.loads((OUT / "numbers_v03.json").read_text())
H585 = NUM["headline_SSP585_crop_x_acid"]
HOTS = H585["hotspots"]
SENS = NUM["by_SSP"]["585"]["sensitivity_grid"]
MASKS = H585["masks"]

mask = np.load(SG / "out/v4/mask.npy")
H, W = mask.shape
lat = 90 - (np.arange(H) + 0.5) / 6.0
lon = -180 + (np.arange(W) + 0.5) / 6.0
lon2d, lat2d = np.meshgrid(lon, lat)
lon_v, lat_v = lon2d[mask], lat2d[mask]
area = ((111.32 / 6) ** 2 * np.cos(np.deg2rad(lat))[:, None] * np.ones((1, W)) * 100)[mask]

maps = np.load(OUT / "maps_v02_ssp585.npz")
geo = np.load(ROOT / "data_aligned/cell_geo_meta.npz", allow_pickle=True)
iso = geo["iso"]
cont = geo["continent_box"]
band = geo["lat_band"]

def to2d(v):
    a = np.full((H, W), np.nan, np.float32)
    a[mask] = np.asarray(v, dtype=np.float32)
    return a

def pg(v, sel=None):
    vv = np.nan_to_num(np.asarray(v, dtype=np.float64), nan=0.0)
    if sel is None:
        return float(np.sum(vv * area) * 1e-9)
    w = np.zeros_like(area)
    w[sel] = area[sel]
    return float(np.sum(vv * w) * 1e-9)

def save(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("saved", name)

def basemap(ax, extent=None):
    if extent is None:
        ax.set_extent([-180, 180, -58, 84], ccrs.PlateCarree())
    else:
        ax.set_extent(extent, ccrs.PlateCarree())
    ax.add_feature(cfeat.LAND.with_scale("110m"), facecolor=GREY, edgecolor="none", zorder=0)
    ax.add_feature(cfeat.BORDERS.with_scale("110m"), edgecolor="#8a8680", linewidth=0.25, zorder=2)
    ax.add_feature(cfeat.COASTLINE.with_scale("110m"), edgecolor="#6a6660", linewidth=0.3, zorder=2)
    try:
        ax.spines["geo"].set_visible(False)
    except Exception:
        pass

def classed_map(ax, v, bins, cols, mask_show=None):
    vv = np.asarray(v, dtype=np.float64).copy()
    if mask_show is not None:
        vv = np.where(mask_show, vv, np.nan)
    bins = list(bins)
    # BoundaryNorm needs ncolors >= n_bins-1 (+extensions handled by clip)
    while len(bins) - 1 > len(cols):
        bins.pop(-2)
    while len(cols) > len(bins) - 1:
        cols = cols[:len(bins)-1]
    cmap = ListedColormap(cols)
    norm = BoundaryNorm(bins, len(cols), clip=True)
    ax.imshow(to2d(vv), origin="upper", extent=[-180, 180, -90, 90],
              transform=ccrs.PlateCarree(), cmap=cmap, norm=norm,
              interpolation="nearest", zorder=1, regrid_shape=1000)

def discrete_cbar(fig, rect, cols, tick_labels, label, orient="h"):
    cax = fig.add_axes(rect)
    n = len(cols)
    # Align labels: if one more than colors, place on boundaries; else center on swatches
    if orient == "h":
        for i, c in enumerate(cols):
            cax.add_patch(Rectangle((i, 0), 1, 1, color=c, lw=0))
        cax.set_xlim(0, n); cax.set_ylim(0, 1)
        cax.set_yticks([])
        if len(tick_labels) == n + 1:
            cax.set_xticks(np.arange(n + 1)); cax.set_xticklabels(tick_labels, fontsize=5.5)
        elif len(tick_labels) == n:
            cax.set_xticks(np.arange(n) + 0.5); cax.set_xticklabels(tick_labels, fontsize=5.5)
        else:
            cax.set_xticks(np.linspace(0, n, len(tick_labels))); cax.set_xticklabels(tick_labels, fontsize=5.5)
    else:
        for i, c in enumerate(cols):
            cax.add_patch(Rectangle((0, i), 1, 1, color=c, lw=0))
        cax.set_ylim(0, n); cax.set_xlim(0, 1)
        cax.set_xticks([])
        if len(tick_labels) == n + 1:
            cax.set_yticks(np.arange(n + 1)); cax.set_yticklabels(tick_labels, fontsize=5.5)
        elif len(tick_labels) == n:
            cax.set_yticks(np.arange(n) + 0.5); cax.set_yticklabels(tick_labels, fontsize=5.5)
        else:
            cax.set_yticks(np.linspace(0, n, len(tick_labels))); cax.set_yticklabels(tick_labels, fontsize=5.5)
    for s in cax.spines.values():
        s.set_visible(False)
    if label:
        if orient == "h":
            cax.set_xlabel(label, fontsize=6.5, labelpad=1)
        else:
            cax.set_ylabel(label, fontsize=6.5, labelpad=1)
    return cax

def raincloud_h(ax, data, y=0, color=OCHRE, rng=None, width=0.55):
    rng = rng or np.random.default_rng(0)
    d = np.asarray(data, dtype=np.float64)
    d = d[np.isfinite(d)]
    if d.size == 0:
        return
    if d.size > 4000:
        d = rng.choice(d, 4000, replace=False)
    # jitter
    yy = y + rng.uniform(-width * 0.35, width * 0.35, size=d.size)
    ax.scatter(d, yy, s=1.2, c=color, alpha=0.18, linewidths=0, zorder=1, rasterized=True)
    q = np.percentile(d, [5, 25, 50, 75, 95])
    ax.hlines(y, q[1], q[3], color=INK, lw=1.6, zorder=3)
    ax.plot([q[0], q[4]], [y, y], color=INK, lw=0.7, zorder=3)
    ax.scatter([q[2]], [y], s=14, c="white", edgecolors=INK, linewidths=0.8, zorder=4)

def box_on_map(ax, lon0, lon1, lat0, lat1, label, color="#c0392b"):
    ax.add_patch(Rectangle((lon0, lat0), lon1 - lon0, lat1 - lat0,
                           fill=False, edgecolor=color, lw=0.9,
                           transform=ccrs.PlateCarree(), zorder=5))
    ax.text(lon0, lat1 + 0.6, label, color=color, fontsize=6, fontweight="bold",
            transform=ccrs.PlateCarree(), zorder=6)

# Shared arrays
headline = maps["headline"].astype(bool)
dual = maps["dual"].astype(bool)
crop = maps["crop"].astype(bool)
dph = maps["dph"].astype(np.float64)
dcue = maps["dcue"].astype(np.float64)
dsoc = maps["dsoc_mic"].astype(np.float64)
chem = maps["chem_sic_loss_0_30"].astype(np.float64)
mic_loss = maps["dsoc_mic"].astype(np.float64)  # negative = loss
dfung = maps["dfung"].astype(np.float64)
fung = maps["fung_prop"].astype(np.float64)
cue = maps["cue"].astype(np.float64)

# Hotspot boxes (lon0,lon1,lat0,lat1)
BOXES = {
    "I":  (-10, 40, 35, 60),    # Europe
    "II": (-105, -80, 35, 49),  # US Midwest
    "III": (68, 90, 6, 36),     # India
    "IV": (105, 122, 32, 42),   # N China
    "V":  (95, 110, 5, 25),     # SE Asia
}

print("data ready; building figures")

# =============================================================================
# Fig1 — Conceptual dual-hit + path bars + mask definition (Science lead)
# =============================================================================
fig = plt.figure(figsize=(7.2, 6.6))
# a: pathway schematic
ax = fig.add_axes([0.04, 0.58, 0.92, 0.38])
ax.set_xlim(0, 10); ax.set_ylim(0, 6); ax.axis("off")
ax.text(0.0, 5.7, "a", fontsize=10, fontweight="bold")

def box(ax, x, y, w, h, text, fc, ec=INK):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05,rounding_size=0.15",
                                facecolor=fc, edgecolor=ec, lw=0.8))
    ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=6.5, color=INK,
            wrap=True)

box(ax, 0.3, 3.6, 2.0, 1.2, "Reactive N\n(cropland)", "#efe6d6")
box(ax, 3.0, 3.6, 2.0, 1.2, "ΔpH < 0\n(Huang-style)", "#e8d7b8")
box(ax, 6.0, 4.5, 2.4, 1.1, "Chemical path\nSIC dissolution", "#e0c49a")
box(ax, 6.0, 2.6, 2.4, 1.1, "Microbial path\n↓CUE → ↓SOC", "#a8d4c0")
box(ax, 3.0, 0.6, 3.5, 1.2, "Dual hit\nchem SIC loss + mic SOC loss", "#3a2a1a")
ax.texts[-1].set_color("white")
for x0,y0,x1,y1 in [(2.3,4.2,3.0,4.2),(5.0,4.2,6.0,5.0),(5.0,4.2,6.0,3.1),
                    (7.2,4.5,6.5,1.8),(7.2,2.6,6.5,1.8)]:
    ax.annotate("", xy=(x1,y1), xytext=(x0,y0),
                arrowprops=dict(arrowstyle="->", color=INK, lw=0.9))
ax.text(0.3, 2.6, "Boundary conditions", fontsize=7, fontweight="bold")
ax.text(0.3, 1.7, "• Headline = cropland fr>0.01 ∩ ΔpH<0 (SSP5-8.5)\n"
                 "• CUE–pH: Malik mechanistic prior (spatial obs. opposite sign)\n"
                 "• Necromass path unresolved (Fu 2025 opposite-sign lit.)\n"
                 "• MAOC/POC not yet explained by CUE/fungi under N alone",
        fontsize=5.8, va="top", family="DejaVu Sans")

# b: path decomposition bars
axb = fig.add_axes([0.10, 0.08, 0.38, 0.42])
axb.text(-0.12, 1.02, "b", transform=axb.transAxes, fontsize=10, fontweight="bold", va="bottom")
labs = ["Chemical\nSIC loss\n0–30 cm", "Chemical\nSIC loss\n0–200 cm", "Microbial\nΔSOC\n(central)", "Dual-hit\nmic ΔSOC", "Dual-hit\nchem SIC"]
vals = [
    H585["chemical_SIC_loss_0_30_Pg"],
    H585["chemical_SIC_loss_0_200_Pg"],
    -H585["microbial_dSOC_0_30_Pg_central"],  # show as positive loss magnitude for mic? Better signed
    -H585["dual_hit_microbial_dSOC_Pg"],
    H585["dual_hit_chemical_SIC_loss_0_30_Pg"],
]
# Use signed: chem positive loss, mic as negative ΔSOC
vals_signed = [
    H585["chemical_SIC_loss_0_30_Pg"],
    H585["chemical_SIC_loss_0_200_Pg"],
    H585["microbial_dSOC_0_30_Pg_central"],
    H585["dual_hit_microbial_dSOC_Pg"],
    H585["dual_hit_chemical_SIC_loss_0_30_Pg"],
]
cols = [OCHRE, "#8a4e1c", TEAL, "#1f5f4c", "#6b5a3a"]
x = np.arange(len(labs))
bars = axb.bar(x, vals_signed, color=cols, width=0.72, edgecolor=INK, lw=0.4)
# error on mic central
ylo = H585["microbial_dSOC_0_30_Pg_sens_low"]
yhi = H585["microbial_dSOC_0_30_Pg_sens_high"]
axb.vlines(2, ylo, yhi, color=INK, lw=1.2)
axb.hlines([ylo, yhi], 2-0.12, 2+0.12, color=INK, lw=1.0)
axb.axhline(0, color="#888", lw=0.5)
axb.set_xticks(x)
axb.set_xticklabels(labs, fontsize=5.5)
axb.set_ylabel("Carbon change (Pg C)", fontsize=7)
axb.set_title("Headline path totals (crop∩acid, SSP5-8.5)", fontsize=7.5, pad=3)
for xi, v in zip(x, vals_signed):
    axb.text(xi, v + (0.15 if v >= 0 else -0.25), f"{v:.2f}", ha="center",
             va="bottom" if v >= 0 else "top", fontsize=5.5)

# c: SSP comparison
axc = fig.add_axes([0.58, 0.08, 0.38, 0.42])
axc.text(-0.12, 1.02, "c", transform=axc.transAxes, fontsize=10, fontweight="bold", va="bottom")
ssps = ["126", "245", "370", "585"]
ssp_lbl = ["SSP1-2.6", "SSP2-4.5", "SSP3-7.0", "SSP5-8.5"]
chem_v = [NUM["by_SSP"][s]["headline_crop_x_acid"]["chemical_SIC_loss_0_30_Pg"] for s in ssps]
mic_v = [NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_central"] for s in ssps]
mic_lo = [NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_low"] for s in ssps]
mic_hi = [NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_high"] for s in ssps]
xx = np.arange(len(ssps))
w = 0.36
axc.bar(xx - w/2, chem_v, width=w, color=OCHRE, edgecolor=INK, lw=0.4, label="Chem. SIC loss 0–30")
axc.bar(xx + w/2, mic_v, width=w, color=TEAL, edgecolor=INK, lw=0.4, label="Mic. ΔSOC (central)")
axc.vlines(xx + w/2, mic_lo, mic_hi, color=INK, lw=1.0)
axc.axhline(0, color="#888", lw=0.5)
axc.set_xticks(xx); axc.set_xticklabels(ssp_lbl, fontsize=6)
axc.set_ylabel("Pg C", fontsize=7)
axc.legend(fontsize=5.5, loc="lower left")
axc.set_title("Across SSPs (same headline mask)", fontsize=7.5, pad=3)
save(fig, "Fig1_framework_paths")

# =============================================================================
# Fig2 — ΔpH + ΔCUE global with insets + rainclouds (Science yield-style)
# =============================================================================
fig = plt.figure(figsize=(7.4, 8.8))

def panel_map_with_insets(fig, y0, h, v, bins, cols, title, letter, unit_label, color_rain, show_boxes=True):
    # global map
    ax = fig.add_axes([0.02, y0 + 0.18, 0.62, h - 0.18], projection=ccrs.Robinson())
    basemap(ax)
    classed_map(ax, v, bins, cols, mask_show=headline)
    ax.set_title(title, fontsize=8, pad=2)
    ax.text(0.01, 0.98, letter, transform=ax.transAxes, fontsize=10, fontweight="bold",
            va="top", ha="left")
    if show_boxes:
        for lab, (a,b,c,d) in BOXES.items():
            box_on_map(ax, a, b, c, d, lab, color="#c0392b")
    # raincloud above
    axr = fig.add_axes([0.08, y0 + h - 0.055, 0.50, 0.05])
    vals = v[headline & np.isfinite(v)]
    raincloud_h(axr, vals, y=0, color=color_rain)
    axr.set_yticks([]); axr.set_xlabel(unit_label, fontsize=6)
    for s in ["left", "top", "right"]:
        axr.spines[s].set_visible(False)
    axr.axvline(0, color="#888", lw=0.5, ls="--")
    # insets 2x2
    keys = ["III", "IV", "I", "II"]  # India, NCP, Europe, US
    positions = [
        [0.66, y0 + 0.38, 0.15, 0.20],
        [0.83, y0 + 0.38, 0.15, 0.20],
        [0.66, y0 + 0.14, 0.15, 0.20],
        [0.83, y0 + 0.14, 0.15, 0.20],
    ]
    for lab, rect in zip(keys, positions):
        a,b,c,d = BOXES[lab]
        axi = fig.add_axes(rect, projection=ccrs.PlateCarree())
        basemap(axi, extent=[a-2, b+2, c-2, d+2])
        classed_map(axi, v, bins, cols, mask_show=headline)
        axi.set_title(lab, fontsize=6, pad=1, color="#c0392b", fontweight="bold")
        try:
            axi.spines["geo"].set_edgecolor("#c0392b")
            axi.spines["geo"].set_linewidth(0.8)
        except Exception:
            pass
    return ax

# top: ΔpH
bins_dph = [-1.2, -0.6, -0.3, -0.05, 0.05, 0.3, 0.6, 1.2]
panel_map_with_insets(fig, 0.50, 0.46, dph, bins_dph, DPH_DIV,
                      "ΔpH on cropland∩acidifying (SSP5-8.5)", "a", "ΔpH", OCHRE)
discrete_cbar(fig, [0.12, 0.485, 0.42, 0.012], DPH_DIV,
              ["≤−0.6", "−0.3", "−0.05", "0", "0.3", "0.6", "≥"], "ΔpH")

# bottom: ΔCUE
bins_dc = [-0.06, -0.03, -0.015, -0.005, 0.005, 0.015, 0.03, 0.06]
panel_map_with_insets(fig, 0.02, 0.46, dcue, bins_dc, DCUE_DIV,
                      "Prior ΔCUE (Malik mid slope × ΔpH)", "b", "ΔCUE", TEAL)
discrete_cbar(fig, [0.12, 0.005, 0.42, 0.012], DCUE_DIV,
              ["≤−0.03", "−0.015", "−0.005", "0", "0.015", "0.03", "≥"], "ΔCUE")
save(fig, "Fig2_dph_dcue_insets")

# =============================================================================
# Fig3 — Bivariate dual-hit + hotspot insets (conflict-style)
# =============================================================================
fig = plt.figure(figsize=(7.4, 8.2))

# classify bivariate on dual cells primarily; show on headline with dual emphasis
chem_v = chem.copy()
mic_v = -dsoc.copy()  # positive = microbial SOC loss
# terciles on dual cells
sel = dual & np.isfinite(chem_v) & np.isfinite(mic_v) & (chem_v > 0) & (mic_v > 0)
cx = chem_v[sel]; my = mic_v[sel]
qx = np.quantile(cx, [0.33, 0.67]) if cx.size > 100 else np.array([0.1, 0.5])
qy = np.quantile(my, [0.33, 0.67]) if my.size > 100 else np.array([0.1, 0.5])

def bivar_code(c, m):
    ix = np.where(c < qx[0], 0, np.where(c < qx[1], 1, 2))
    iy = np.where(m < qy[0], 0, np.where(m < qy[1], 1, 2))
    return ix, iy

# build RGB image
rgb = np.full((H, W, 4), np.nan, np.float32)
# land grey already from basemap; paint dual cells
ix, iy = bivar_code(chem_v, mic_v)
# only paint dual
for i in range(3):
    for j in range(3):
        col = BIVAR[(i, j)]
        # hex to rgb
        r = int(col[1:3], 16) / 255
        g = int(col[3:5], 16) / 255
        b = int(col[5:7], 16) / 255
        msk = dual & (ix == i) & (iy == j)
        arr = to2d(msk.astype(np.float32))
        yy, xx = np.where(arr > 0.5)
        rgb[yy, xx, 0] = r
        rgb[yy, xx, 1] = g
        rgb[yy, xx, 2] = b
        rgb[yy, xx, 3] = 1.0

ax = fig.add_axes([0.04, 0.48, 0.92, 0.48], projection=ccrs.Robinson())
basemap(ax)
ax.imshow(rgb, origin="upper", extent=[-180, 180, -90, 90],
          transform=ccrs.PlateCarree(), interpolation="nearest", zorder=1, regrid_shape=1000)
ax.set_title("Bivariate dual hit: chemical SIC loss × microbial SOC loss (SSP5-8.5)", fontsize=8, pad=3)
ax.text(0.01, 0.98, "a", transform=ax.transAxes, fontsize=10, fontweight="bold", va="top")
inset_labs = ["c", "d", "e", "f", "g", "h"]
inset_boxes = {
    "c": (68, 90, 6, 36),      # India
    "d": (105, 122, 32, 42),   # NCP
    "e": (-10, 40, 35, 60),    # Europe
    "f": (-105, -80, 35, 49),  # US
    "g": (95, 110, 5, 25),     # SE Asia
    "h": (30, 50, 25, 42),     # Middle East / W Asia cropland strip
}
for lab, (a,b,c,d) in inset_boxes.items():
    box_on_map(ax, a, b, c, d, lab, color=INK)

# bivariate legend
L = fig.add_axes([0.08, 0.50, 0.14, 0.14])
L.set_xlim(0, 3); L.set_ylim(0, 3)
for i in range(3):
    for j in range(3):
        L.add_patch(Rectangle((i, j), 1, 1, color=BIVAR[(i, j)], lw=0.3, ec="white"))
L.set_xticks([0.5, 1.5, 2.5]); L.set_xticklabels(["Low", "Mid", "High"], fontsize=5)
L.set_yticks([0.5, 1.5, 2.5]); L.set_yticklabels(["Low", "Mid", "High"], fontsize=5)
L.set_xlabel("Chem. SIC loss →", fontsize=5.5)
L.set_ylabel("Mic. SOC loss →", fontsize=5.5)
L.set_title("b", fontsize=8, fontweight="bold", loc="left")
L.tick_params(length=0)
for s in L.spines.values():
    s.set_linewidth(0.4)

# insets
positions = [
    [0.02, 0.24, 0.15, 0.18], [0.19, 0.24, 0.15, 0.18], [0.36, 0.24, 0.15, 0.18],
    [0.53, 0.24, 0.15, 0.18], [0.70, 0.24, 0.15, 0.18], [0.87, 0.24, 0.11, 0.18],
]
# fix last width
positions = [
    [0.02, 0.22, 0.15, 0.20], [0.19, 0.22, 0.15, 0.20], [0.36, 0.22, 0.15, 0.20],
    [0.53, 0.22, 0.15, 0.20], [0.70, 0.22, 0.15, 0.20], [0.87, 0.22, 0.11, 0.20],
]
for (lab, ext), rect in zip(inset_boxes.items(), positions):
    a,b,c,d = ext
    axi = fig.add_axes(rect, projection=ccrs.PlateCarree())
    basemap(axi, extent=[a-1, b+1, c-1, d+1])
    axi.imshow(rgb, origin="upper", extent=[-180, 180, -90, 90],
               transform=ccrs.PlateCarree(), interpolation="nearest", zorder=1)
    axi.set_title(lab, fontsize=7, fontweight="bold", pad=1)
    try:
        axi.spines["geo"].set_edgecolor(INK)
        axi.spines["geo"].set_linewidth(0.7)
    except Exception:
        pass

# bottom bars: hotspot Pg
axb = fig.add_axes([0.10, 0.04, 0.80, 0.14])
axb.text(-0.08, 1.05, "i", transform=axb.transAxes, fontsize=10, fontweight="bold")
names = ["India", "N_China_NCP", "Europe", "US_Midwest", "SE_Asia"]
labels = ["India", "N China", "Europe", "US Midwest", "SE Asia"]
mic_pg = [-HOTS[n]["microbial_dSOC_Pg"] for n in names]  # loss magnitude
chem_pg = [HOTS[n]["chemical_SIC_loss_0_30_Pg"] for n in names]
xx = np.arange(len(names))
axb.bar(xx - 0.18, chem_pg, 0.36, color=OCHRE, edgecolor=INK, lw=0.4, label="Chem. SIC loss")
axb.bar(xx + 0.18, mic_pg, 0.36, color=TEAL, edgecolor=INK, lw=0.4, label="Mic. SOC loss")
axb.set_xticks(xx); axb.set_xticklabels(labels, fontsize=6.5)
axb.set_ylabel("Pg C (loss)", fontsize=7)
axb.legend(fontsize=6, ncol=2, loc="upper right")
axb.set_title("Regional dual-hit contributions", fontsize=7.5, pad=2)
save(fig, "Fig3_bivariate_hotspots")

# =============================================================================
# Fig4 — Fungi + heterogeneity forest/ridge
# =============================================================================
fig = plt.figure(figsize=(7.4, 7.0))
# a: Δfungal proportion map
ax = fig.add_axes([0.02, 0.52, 0.60, 0.42], projection=ccrs.Robinson())
basemap(ax)
bins_f = [-0.02, -0.01, -0.005, 0, 0.005, 0.01, 0.02, 0.04]
FUNG_DIV = ["#0d3328", "#1f5f4c", "#3d8f72", "#f0ebe3", "#e0c49a", "#b8732d", "#5c3212"]
classed_map(ax, dfung, bins_f, FUNG_DIV, mask_show=headline)
ax.set_title("Δ fungal proportion on cropland∩acidifying", fontsize=8, pad=2)
ax.text(0.01, 0.98, "a", transform=ax.transAxes, fontsize=10, fontweight="bold", va="top")
discrete_cbar(fig, [0.10, 0.50, 0.42, 0.012], FUNG_DIV,
              ["≤−0.01", "−0.005", "0", "0.005", "0.01", "0.02", "≥"], "Δ F/(F+B)")

# b: present fungal proportion vs pH on cropland (diagnostic)
axb = fig.add_axes([0.68, 0.55, 0.28, 0.35])
axb.text(-0.15, 1.02, "b", transform=axb.transAxes, fontsize=10, fontweight="bold")
ok = crop & np.isfinite(fung) & np.isfinite(maps["ph"])
phv = maps["ph"][ok]; fv = fung[ok]
rng = np.random.default_rng(1)
if phv.size > 8000:
    ii = rng.choice(phv.size, 8000, replace=False)
    phv, fv = phv[ii], fv[ii]
axb.scatter(phv, fv, s=2, c=TEAL, alpha=0.15, linewidths=0, rasterized=True)
# bin means
edges = np.arange(4.0, 8.6, 0.5)
xc=[]; yc=[]; ysd=[]
for i in range(len(edges)-1):
    m = (maps["ph"][ok] >= edges[i]) & (maps["ph"][ok] < edges[i+1])
    if m.sum() < 50: continue
    xc.append(0.5*(edges[i]+edges[i+1]))
    yc.append(np.nanmean(fung[ok][m])); ysd.append(np.nanstd(fung[ok][m]))
axb.errorbar(xc, yc, yerr=ysd, fmt="o-", color=OCHRE, ms=4, lw=1.2, capsize=2, zorder=3)
axb.set_xlabel("pH"); axb.set_ylabel("Fungal proportion")
axb.set_title("Spatial diagnostic (not prior)", fontsize=7)

# c: forest by continent — mean mic SOC density loss on dual
axc = fig.add_axes([0.10, 0.08, 0.38, 0.35])
axc.text(-0.15, 1.02, "c", transform=axc.transAxes, fontsize=10, fontweight="bold")
# loss density MgC/ha = (-dsoc * 1e9 Pg factor already in cells as kg/m2? dsoc is stock change same units as soc)
# Use cell-level ΔSOC (same units as parent soc stock); report mean ΔSOC on dual by continent
conts_order = ["Asia", "Europe", "Africa", "N_America", "S_America", "Oceania"]
means=[]; los=[]; his=[]; ns=[]
for cname in conts_order:
    sel = dual & (cont == cname) & np.isfinite(dsoc)
    if sel.sum() < 30:
        means.append(np.nan); los.append(np.nan); his.append(np.nan); ns.append(0)
        continue
    vals = dsoc[sel]
    means.append(float(np.mean(vals)))
    los.append(float(np.percentile(vals, 25)))
    his.append(float(np.percentile(vals, 75)))
    ns.append(int(sel.sum()))
yy = np.arange(len(conts_order))
cols_f = [TEAL if (np.isfinite(m) and m < 0) else OCHRE for m in means]
axc.axvline(0, color="#888", lw=0.6, ls="--")
for y, m, lo, hi, col in zip(yy, means, los, his, cols_f):
    if not np.isfinite(m): continue
    axc.hlines(y, lo, hi, color=col, lw=1.5)
    axc.plot(m, y, "o", color=col, ms=5, mec=INK, mew=0.4)
axc.set_yticks(yy); axc.set_yticklabels([f"{c} (n={n})" for c,n in zip(conts_order, ns)], fontsize=6)
axc.set_xlabel("Cell ΔSOC (mic. path)", fontsize=7)
axc.set_title("Heterogeneity by continent (dual-hit)", fontsize=7.5)

# d: ridge by climate band — chem loss density
axd = fig.add_axes([0.58, 0.08, 0.38, 0.35])
axd.text(-0.15, 1.02, "d", transform=axd.transAxes, fontsize=10, fontweight="bold")
bands_order = ["Tropical", "Subtropical", "Temperate", "Boreal"]
ridge_cols = ["#c9843c", "#b8732d", "#3d8f72", "#1f5f4c"]
for i, (bn, col) in enumerate(zip(bands_order, ridge_cols)):
    sel = dual & (band == bn) & np.isfinite(chem) & (chem > 0)
    vals = chem[sel]
    if vals.size < 50:
        continue
    if vals.size > 5000:
        vals = rng.choice(vals, 5000, replace=False)
    # simple kde-like histogram as ridge
    hist, edges = np.histogram(vals, bins=40, density=True)
    centers = 0.5 * (edges[:-1] + edges[1:])
    base = len(bands_order) - i - 1
    scale = 0.85 / (hist.max() + 1e-12)
    axd.fill_between(centers, base, base + hist * scale, color=col, alpha=0.75, lw=0)
    axd.plot(centers, base + hist * scale, color=INK, lw=0.4)
    q = np.percentile(vals, [25, 50, 75])
    axd.vlines(q, base, base + 0.15, colors=INK, lw=0.6)
axd.set_yticks(np.arange(len(bands_order)))
axd.set_yticklabels(list(reversed(bands_order)), fontsize=6.5)
axd.set_xlabel("Chemical SIC loss (cell stock units)", fontsize=7)
axd.set_title("Chem. loss distribution by climate band", fontsize=7.5)
axd.axvline(0, color="#888", lw=0.5, ls="--")
save(fig, "Fig4_fungi_heterogeneity")

# =============================================================================
# Fig5 — Country bars + sensitivity slope×ε
# =============================================================================
fig = plt.figure(figsize=(7.4, 6.4))
# a: top countries by dual-hit combined loss
ax = fig.add_axes([0.10, 0.42, 0.55, 0.50])
ax.text(-0.12, 1.02, "a", transform=ax.transAxes, fontsize=10, fontweight="bold")
# aggregate Pg by ISO on dual
isos_u = {}
for code in np.unique(iso):
    if code == "UNK":
        continue
    sel = dual & (iso == code) & np.isfinite(dsoc) & np.isfinite(chem)
    if sel.sum() < 20:
        continue
    isos_u[code] = {
        "mic": -pg(dsoc, sel),  # loss magnitude from ΔSOC
        "chem": pg(chem, sel),
        "area": float(area[sel].sum() / 1e8),
    }
# sort by chem+mic
items = sorted(isos_u.items(), key=lambda kv: kv[1]["chem"] + kv[1]["mic"], reverse=True)[:12]
codes = [k for k,_ in items]
chem_b = [v["chem"] for _,v in items]
mic_b = [v["mic"] for _,v in items]
areas_b = [v["area"] for _,v in items]
yy = np.arange(len(codes))
# bar width scaled by area (bubble-ish via linewidth) — use grouped bars
ax.barh(yy + 0.18, chem_b, 0.34, color=OCHRE, edgecolor=INK, lw=0.3, label="Chem. SIC loss")
ax.barh(yy - 0.18, mic_b, 0.34, color=TEAL, edgecolor=INK, lw=0.3, label="Mic. SOC loss")
ax.set_yticks(yy); ax.set_yticklabels(codes, fontsize=7)
ax.invert_yaxis()
ax.set_xlabel("Pg C (loss)", fontsize=7)
ax.legend(fontsize=6, loc="lower right")
ax.set_title("Top countries on dual-hit cells (SSP5-8.5)", fontsize=8)
# annotate area
for y, a in zip(yy, areas_b):
    ax.text(max(chem_b[y], mic_b[y]) + 0.01, y, f"{a:.2f} Mkm²", va="center", fontsize=5, color="#555")

# b: sensitivity heatmap slope × ε
axb = fig.add_axes([0.72, 0.42, 0.25, 0.50])
axb.text(-0.15, 1.02, "b", transform=axb.transAxes, fontsize=10, fontweight="bold")
slopes = ["low", "mid", "high"]
epss = ["eps_low", "eps_mid", "eps_high"]
eps_lbl = ["ε=0.5", "ε≈1.0", "ε=1.5"]
slope_lbl = ["0.015", "0.03", "0.05"]
Z = np.zeros((3, 3))
for i, sk in enumerate(slopes):
    for j, ek in enumerate(epss):
        Z[i, j] = SENS[f"{sk}_{ek}"]["headline_microbial_dSOC_Pg"]
im = axb.imshow(Z, cmap=ListedColormap(TEAL_SEQ), aspect="auto")
axb.set_xticks(range(3)); axb.set_xticklabels(eps_lbl, fontsize=6)
axb.set_yticks(range(3)); axb.set_yticklabels([f"slope {s}" for s in slope_lbl], fontsize=6)
axb.set_title("Mic. ΔSOC Pg\nslope × ε", fontsize=7.5)
for i in range(3):
    for j in range(3):
        axb.text(j, i, f"{Z[i,j]:.2f}", ha="center", va="center", fontsize=6,
                 color="white" if Z[i,j] < -2 else INK)

# c: path honesty / boundary strip
axc = fig.add_axes([0.08, 0.06, 0.84, 0.28])
axc.axis("off")
axc.text(0.0, 0.95, "c   Boundary conditions (updated framing)", fontsize=9, fontweight="bold", transform=axc.transAxes)
txt = (
    "1. Dual-hit headline is conditional on acidifying cropland; all-land microbial totals flip sign where ΔpH>0 (Huang intercept) and are SI-only.\n"
    "2. Spatial pH–CUE remains negative after MAT/MAP/SOC controls (partial ≈ −0.016 /pH); projections use Malik-direction prior + slope×ε sensitivity — not the spatial OLS.\n"
    "3. Fu et al. (2025) link lower pH to higher necromass carbon (opposite-sign); necromass is unresolved and carries no invented Pg.\n"
    "4. Parent ΔMAOC/ΔPOC mix climate; CUE/fungi do not presently explain their relative change under N acidification alone.\n"
    f"5. Locked headline (SSP5-8.5): chem SIC 0–30 = {H585['chemical_SIC_loss_0_30_Pg']:.2f} Pg; "
    f"mic ΔSOC = {H585['microbial_dSOC_0_30_Pg_central']:.2f} Pg "
    f"(sens {H585['microbial_dSOC_0_30_Pg_sens_low']:.2f} to {H585['microbial_dSOC_0_30_Pg_sens_high']:.2f}); "
    f"dual-hit area = {MASKS['dual_hit_area_Mkm2']:.1f} Mkm²."
)
axc.text(0.0, 0.78, txt, fontsize=6.2, va="top", transform=axc.transAxes, linespacing=1.45)
save(fig, "Fig5_countries_sensitivity")

# =============================================================================
# SI figures
# =============================================================================
# S1 sensitivity bars across SSPs
fig = plt.figure(figsize=(7.0, 4.2))
ax = fig.add_axes([0.10, 0.15, 0.85, 0.75])
xpos = 0
xticks=[]; xtlbl=[]
for s, sl in zip(ssps, ssp_lbl):
    grid = NUM["by_SSP"][s]["sensitivity_grid"]
    vals = [grid[f"{sk}_{ek}"]["headline_microbial_dSOC_Pg"] for sk in slopes for ek in epss]
    ax.scatter(np.full(len(vals), xpos) + np.linspace(-0.15, 0.15, len(vals)), vals,
               c=TEAL, s=18, alpha=0.8, edgecolors=INK, linewidths=0.3)
    h = NUM["by_SSP"][s]["headline_crop_x_acid"]
    ax.scatter([xpos], [h["microbial_dSOC_0_30_Pg_central"]], c=OCHRE, s=40, zorder=3, edgecolors=INK)
    ax.vlines(xpos, h["microbial_dSOC_0_30_Pg_sens_low"], h["microbial_dSOC_0_30_Pg_sens_high"], color=INK, lw=0.8)
    xticks.append(xpos); xtlbl.append(sl); xpos += 1
ax.axhline(0, color="#888", lw=0.5)
ax.set_xticks(xticks); ax.set_xticklabels(xtlbl)
ax.set_ylabel("Headline microbial ΔSOC (Pg C)")
ax.set_title("Fig. S1  Sensitivity envelope across SSPs (slope × ε)", fontsize=8)
save(fig, "FigS1_sensitivity_envelope")

# S2 mask contrast
fig = plt.figure(figsize=(7.0, 4.0))
ax = fig.add_axes([0.12, 0.15, 0.80, 0.75])
labs = ["All land", "Cropland\nonly", "Acidifying\nonly", "Crop ∩ acid\n(headline)"]
vals = [
    NUM["by_SSP"]["585"]["SI_contrast"]["all_land_microbial_dSOC_Pg"],
    NUM["by_SSP"]["585"]["SI_contrast"]["crop_only_microbial_dSOC_Pg"],
    NUM["by_SSP"]["585"]["SI_contrast"]["acid_only_microbial_dSOC_Pg"],
    H585["microbial_dSOC_0_30_Pg_central"],
]
cols = [GREY, "#c9843c", "#3d8f72", TEAL]
ax.bar(labs, vals, color=cols, edgecolor=INK, lw=0.5)
ax.axhline(0, color="#888", lw=0.5)
ax.set_ylabel("Microbial-path ΔSOC (Pg C)")
ax.set_title("Fig. S2  Why the headline mask matters (SSP5-8.5)", fontsize=8)
for i,v in enumerate(vals):
    ax.text(i, v + (1 if v>=0 else -2), f"{v:.1f}", ha="center", fontsize=6.5)
save(fig, "FigS2_mask_contrast")

# S3 chem loss map + insets
fig = plt.figure(figsize=(7.2, 5.2))
ax = fig.add_axes([0.02, 0.18, 0.96, 0.72], projection=ccrs.Robinson())
basemap(ax)
bins_c = [0, 0.05, 0.1, 0.2, 0.4, 1.5]
classed_map(ax, chem, bins_c, LOSS_SEQ, mask_show=headline)
ax.set_title("Fig. S3  Chemical SIC loss 0–30 cm (headline mask)", fontsize=8)
for lab, ext in list(inset_boxes.items())[:4]:
    a,b,c,d = ext
    box_on_map(ax, a,b,c,d, lab, color=INK)
discrete_cbar(fig, [0.20, 0.08, 0.55, 0.03], LOSS_SEQ,
              ["0", "0.05", "0.1", "0.2", "0.4", "≥"], "SIC loss (cell units)")
save(fig, "FigS3_chem_SIC_loss")

# S4 mic SOC loss map
fig = plt.figure(figsize=(7.2, 5.2))
ax = fig.add_axes([0.02, 0.18, 0.96, 0.72], projection=ccrs.Robinson())
basemap(ax)
micloss = -dsoc
bins_m = [0, 0.05, 0.1, 0.2, 0.4, 1.5]
classed_map(ax, micloss, bins_m, MICLOSS_SEQ, mask_show=headline)
ax.set_title("Fig. S4  Microbial-path SOC loss (headline; prior mid)", fontsize=8)
discrete_cbar(fig, [0.20, 0.08, 0.55, 0.03], MICLOSS_SEQ,
              ["0", "0.05", "0.1", "0.2", "0.4", "≥"], "SOC loss (cell units)")
save(fig, "FigS4_mic_SOC_loss")

# S5 observational vs mechanistic tension
fig = plt.figure(figsize=(7.0, 4.4))
ax = fig.add_axes([0.10, 0.15, 0.38, 0.75])
cov = NUM["covariate_diagnostics_v03"]["CUE"]["cropland"]
# raw vs partial
labs2 = ["Raw OLS\n(cropland)", "Partial\n(+MAT/MAP/SOC)", "Malik prior\n(mid)"]
vals2 = [cov["raw_ols_slope"], cov["multivariate"]["partial_pH_slope"], 0.03]
cols2 = [OCHRE, "#8a4e1c", TEAL]
ax.bar(labs2, vals2, color=cols2, edgecolor=INK, lw=0.5)
ax.axhline(0, color="#888", lw=0.5)
ax.set_ylabel("CUE per pH unit")
ax.set_title("a  Sign conflict: spatial vs prior", fontsize=8)
ax2 = fig.add_axes([0.58, 0.15, 0.38, 0.75])
# HGB curve
hgb = cov["hgb_partial"]
ax2.plot(hgb["grid_pH"], hgb["pred"], color=TEAL, lw=1.5)
ax2.set_xlabel("pH"); ax2.set_ylabel("Partial CUE (HGB)")
ax2.set_title("b  Cropland HGB partial", fontsize=8)
fig.text(0.02, 0.95, "Fig. S5  Observational pH–CUE diagnostics vs mechanistic prior", fontsize=8, fontweight="bold")
save(fig, "FigS5_obs_vs_prior")

# S6 necromass + MAOC/POC honesty
fig = plt.figure(figsize=(7.0, 4.0))
ax = fig.add_axes([0.06, 0.1, 0.88, 0.8])
ax.axis("off")
ax.text(0, 0.95, "Fig. S6  Open paths (no invented carbon)", fontsize=9, fontweight="bold")
ax.text(0, 0.78, "Necromass (Fu et al. 2025 GCB): literature associates lower pH with higher fungal/bacterial necromass carbon.\n"
               "That opposite-sign pattern conflicts with an 'acidification → necromass loss' narrative. Status: UNRESOLVED;\n"
               "no raster aligned this round (download blocked); no Pg invented.", fontsize=6.5, va="top")
sp = NUM["MAOC_POC_honest"]["spearman"]
ax.text(0, 0.42, "MAOC vs POC (parent ensemble on headline cells):\n"
               f"  Spearman ρ(ΔCUE, ΔMAOC) = {sp['spearman_dcue_dMA']:.2f};  ρ(ΔCUE, ΔPOC) = {sp['spearman_dcue_dPO']:.2f}\n"
               f"  Parent headline ΔMAOC / ΔPOC ≈ {H585['parent_dMAOC_Pg']:.2f} / {H585['parent_dPOC_Pg']:.2f} Pg\n"
               "Conclusion: CUE/fungi paths do not presently explain parent MAOC vs POC relative change under N acidification alone\n"
               "(parent deltas mix climate). Future: paired point-level CUE–fraction calibration.",
        fontsize=6.5, va="top")
save(fig, "FigS6_open_paths")

# S7 present CUE map small-multiples style with crop mask
fig = plt.figure(figsize=(7.2, 5.0))
ax = fig.add_axes([0.02, 0.16, 0.96, 0.75], projection=ccrs.Robinson())
basemap(ax)
bins_cue = [0.05, 0.15, 0.22, 0.28, 0.34, 0.40, 0.50, 0.70]
# TEAL_SEQ has 7 colors → 8 edges
classed_map(ax, cue, bins_cue, TEAL_SEQ, mask_show=np.isfinite(cue))
ax.set_title("Fig. S7  Present CUE (Tao 2023 aligned to 10′)", fontsize=8)
discrete_cbar(fig, [0.20, 0.06, 0.55, 0.03], TEAL_SEQ,
              ["0.15", "0.22", "0.28", "0.34", "0.40", "0.50", "≥"], "CUE")
save(fig, "FigS7_present_CUE")

# copy numbers pointer
meta = {
    "version": "v04",
    "numbers_source": "out/numbers_v03.json",
    "maps_source": "out/maps_v02_ssp585.npz",
    "headline_locked": {
        "chemical_SIC_loss_0_30_Pg": H585["chemical_SIC_loss_0_30_Pg"],
        "microbial_dSOC_0_30_Pg_central": H585["microbial_dSOC_0_30_Pg_central"],
        "microbial_sens": [H585["microbial_dSOC_0_30_Pg_sens_low"], H585["microbial_dSOC_0_30_Pg_sens_high"]],
        "dual_hit_area_Mkm2": MASKS["dual_hit_area_Mkm2"],
    },
    "figures": sorted([p.name for p in FIG.glob("Fig*")])
}
(OUT / "v04_figure_meta.json").write_text(json.dumps(meta, indent=2))
print("DONE v04 figures", len(meta["figures"]))
