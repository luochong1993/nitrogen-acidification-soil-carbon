#!/usr/bin/env python3
"""v21 figures for the Dual-Hit paper.

Start from the v20 polish figures. Targeted changes only (pure 0–30 cm framework):
  Fig. 1c,d — move pH=7 label right of the dashed line; add median-floor note;
              shift n/r annotation to ~pH 4.3.
  Fig. 2a   — ΔpH colour ramp Sequential PuRd (not the brown SIC-loss ramp).
  Fig. 3e   — lower y-limit to -6.5; drop the -4.10 label to clear tick marks.
  Fig. 4b   — replace the 0–200 cm bar with three 0–30 cm stacked groups
              (all acidifying vs dual-hit core vs single-hit remainder).
  Fig. 5a   — academic y-axis labels (no code-style 'Crop fr' / 'Nin').
  Fig. S1b  — move OLS box to the upper-right gap.
  Fig. S3   — drop the 0–200 cm bar; four downward (negative = loss) 0–30 cm bars.
  Fig. S8a  — unit-area dual-hit intensity (Mg C ha⁻¹) among top combined-loss countries.
Other panels are redrawn from the same v20 code and locked numbers.
Output: figs/v21_polish/
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy import stats
from scipy.spatial import cKDTree
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm, LinearSegmentedColormap
from matplotlib.patches import Rectangle, FancyBboxPatch, Patch
from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec
from mpl_toolkits.axes_grid1.inset_locator import inset_axes
import cartopy.crs as ccrs
import cartopy.feature as cfeat

ROOT = Path("/workspace/soil_microbe")
SG = Path("/workspace/soil_global")
OUT = ROOT / "out"
FIG = ROOT / "figs" / "v21_polish"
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

# Palette (terracotta × teal), plus locked country colours and sign colours
GREY = "#cfd4da"
INK = "#1f2933"
CORAL = "#c45c48"       # terracotta / chemical
TEAL = "#2a6f6a"        # teal / microbial
SLATE = "#4a5568"
SAND = "#d4a373"
NAVY = "#1b3a4b"
OLIVE = "#6b7f4a"
LOSS = "#8b3a2a"        # warm / carbon loss (SI / legacy signed bars)
GAIN = "#2a6f6a"        # cool / carbon gain (SI only; do not use in Fig. 3c/e)
# Fig. 3c and 3e only: slate blue = gain, brick red = loss (avoid teal clash with 3f)
GAIN_SLATE = "#3B6E8C"
LOSS_BRICK = "#B23A2C"
CHEM_LIGHT = "#e8a87c"  # headline chem 0–30 cm and stacked 0–30 cm segment
CHEM_DARK = "#8b3a2a"   # 30–200 cm stacked segment
# Dual intensity (Fig. 2e,f): single-hue light grey → deep purple
INTENSITY_COLS = ["#f7f7f7", "#d8d0e6", "#9e9ac8", "#6a51a3", "#3f007d"]
PURD_DPH = ["#7a0177", "#c51b8a", "#f768a1", "#fbb4b9"]  # Fig. 2a ΔpH (PuRd)

PRIOR_RED = "#c1121f"   # Malik prior line (always)
OBS_BLUE = "#1d3557"    # observations (always)
INDIA_C = "#c45c48"     # locked across Fig. 4 and SI
CHINA_C = "#2a6f6a"
CLIM_COLS = {"Tropical": "#c45c48", "Subtropical": "#d4a373",
             "Temperate": "#2a6f6a", "Boreal": "#3d5a80"}
CHEM_COLS = ["#f7f1ea", "#e8d5c4", "#d4a373", "#c45c48", "#8b3a2a", "#4a1f18"]
MIC_COLS = ["#eef4f2", "#b7d0c8", "#5b9a8c", "#2a6f6a", "#1b3a4b", "#0d1f2a"]
# 3×3 bivariate: x = chemical tertile, y = microbial tertile
BIVAR = [
    ["#f4f1ea", "#e8c4a8", "#c45c48"],
    ["#b7d0c8", "#8a9a7a", "#8b5340"],
    ["#2a6f6a", "#3a5a50", "#3a2a28"],
]

NUM = json.loads((OUT / "numbers_v03.json").read_text())
CHEM_FOLD = json.loads((OUT / "chemical_fold_interval_v17.json").read_text())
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
micl = np.where(np.isfinite(dsoc), -dsoc, np.nan)  # loss > 0
chem = maps["chem_sic_loss_0_30"].astype(np.float64)
hl = maps["headline"].astype(bool)
dual = maps["dual"].astype(bool)
dMA = maps["dMA"].astype(np.float64)
area = maps["area"].astype(np.float64)
lat = geo["lat"]; lon = geo["lon"]
rng = np.random.default_rng(42)

# Inset extents used for Fig. 2e,f (and bounding boxes on a–d)
INDIA_EXT = [60, 100, 5, 35]
NCHINA_EXT = [98, 138, 20, 50]
SIC_DISPLAY_FLOOR = 1e-3  # existing log-axis clip in prior figures; not a lab LOD



def to2d(v):
    a = np.full((H, W), np.nan, np.float32)
    a[mask] = np.asarray(v, dtype=np.float32)
    return a


def mapax_on(ax, extent=None):
    ax.set_extent(extent or [-180, 180, -56, 82], ccrs.PlateCarree())
    ax.add_feature(cfeat.LAND.with_scale("110m"), facecolor=GREY, edgecolor="none", zorder=0)
    ax.add_feature(cfeat.OCEAN.with_scale("110m"), facecolor="#e8ecf0", edgecolor="none", zorder=0)
    ax.add_feature(cfeat.COASTLINE.with_scale("110m"), edgecolor="#8a9098", linewidth=0.28, zorder=2)
    try:
        ax.spines["geo"].set_visible(False)
    except Exception:
        pass
    return ax


def add_map(fig, gs_cell, extent=None, proj=None):
    ax = fig.add_subplot(gs_cell, projection=proj or ccrs.Robinson())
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


def letter(ax, s, x=-0.04, y=1.05):
    ax.text(x, y, s, transform=ax.transAxes, fontsize=9.5, fontweight="bold",
            va="top", ha="left", color=INK,
            bbox=dict(boxstyle="square,pad=0.12", facecolor="white",
                      edgecolor="none", alpha=0.92),
            zorder=10)


def discrete_cbar_inset(ax, cols, bins, label, width="72%", height="5.5%", borderpad=0.6):
    cax = inset_axes(ax, width=width, height=height, loc="lower center", borderpad=borderpad)
    for i, col in enumerate(cols):
        cax.add_patch(Rectangle((i, 0), 1, 1, color=col, lw=0))
    cax.set_xlim(0, len(cols)); cax.set_ylim(0, 1); cax.set_yticks([])
    labs = [f"{b:g}" for b in bins[1:-1]]
    cax.set_xticks(np.arange(1, 1 + len(labs)))
    cax.set_xticklabels(labs, fontsize=4.8)
    for sp in cax.spines.values():
        sp.set_visible(False)
    cax.set_xlabel(label, fontsize=5.5, labelpad=0.2)
    return cax


def save(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=300, bbox_inches="tight", pad_inches=0.04, facecolor="white")
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight", pad_inches=0.04, facecolor="white")
    plt.close(fig)
    print("saved", name)


def add_boxes(ax, lw=0.85):
    """Bounding boxes on global maps linking to Fig. 2e (India) and 2f (N. China)."""
    for ext, lab in ((INDIA_EXT, "e"), (NCHINA_EXT, "f")):
        lon0, lon1, lat0, lat1 = ext
        ax.add_patch(Rectangle((lon0, lat0), lon1 - lon0, lat1 - lat0,
                               fill=False, edgecolor=INK, linewidth=lw,
                               transform=ccrs.PlateCarree(), zorder=6))
        ax.text(lon0 + 1.5, lat1 - 1.2, lab, transform=ccrs.PlateCarree(),
                fontsize=6.0, fontweight="bold", color=INK, va="top", ha="left",
                bbox=dict(fc="white", ec="none", alpha=0.85, pad=0.6), zorder=7)


def ols_ci(x, y, xs, alpha=0.05):
    x = np.asarray(x, dtype=float); y = np.asarray(y, dtype=float)
    sl = stats.linregress(x, y)
    n = len(x)
    yhat = sl.intercept + sl.slope * xs
    xbar = float(np.mean(x))
    sxx = float(np.sum((x - xbar) ** 2))
    resid = y - (sl.intercept + sl.slope * x)
    s = float(np.sqrt(np.sum(resid ** 2) / (n - 2)))
    se = s * np.sqrt(1.0 / n + (xs - xbar) ** 2 / sxx)
    tcrit = float(stats.t.ppf(1 - alpha / 2, n - 2))
    return sl, yhat, yhat - tcrit * se, yhat + tcrit * se


def flux_color(v):
    return LOSS if v < 0 else GAIN


def sign_color(v):
    """Fig. 3c,e: brick red for carbon loss, slate blue for carbon gain."""
    return LOSS_BRICK if v < 0 else GAIN_SLATE


def forest_panel(ax, rows, *, show_xlabel=True, xlim=None):
    """rows: list of (label, slope, ci95 or None, is_prior). Observations in dark blue."""
    for i, (lab, slp, ci, is_prior) in enumerate(rows):
        if is_prior:
            ax.scatter(slp, i, s=28, facecolors="white", edgecolors=PRIOR_RED,
                       linewidths=1.1, zorder=4, marker="D")
        else:
            ax.scatter(slp, i, s=22, c=OBS_BLUE, zorder=4, edgecolors="none")
            if ci is not None:
                ax.plot(ci, [i, i], color=OBS_BLUE, lw=1.25, zorder=3, solid_capstyle="round")
    ax.axvline(0, color=INK, lw=0.7, zorder=1)
    ax.axvline(0.03, color=PRIOR_RED, lw=1.05, ls="--", zorder=2)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows], fontsize=5.6)
    ax.set_ylim(-0.7, len(rows) - 0.3)
    ax.invert_yaxis()
    if show_xlabel:
        ax.set_xlabel("pH–CUE slope")
    if xlim is not None:
        ax.set_xlim(*xlim)
    return ax


print("building v21 polish figures…")

# =============================================================================
# Fig. 1 — observational foundation (equal 2×2)
# =============================================================================
fig = plt.figure(figsize=(7.6, 5.4))
gs = GridSpec(2, 2, figure=fig, height_ratios=[1, 1], width_ratios=[1, 1],
              hspace=0.16, wspace=0.16, left=0.08, right=0.98, top=0.97, bottom=0.08)

w_lon, w_lat = pts["wosis_lon"], pts["wosis_lat"]
w_sic, w_ph = pts["wosis_sic"], pts["wosis_ph"]
pos = np.isfinite(w_sic) & (w_sic > 0) & np.isfinite(w_lon) & np.isfinite(w_lat)
zero = np.isfinite(w_sic) & (w_sic == 0) & np.isfinite(w_lon) & np.isfinite(w_lat)

# 0.5° median grid for SIC>0; light-grey cells where only SIC=0 is observed
lon_edges = np.arange(-180.0, 180.01, 0.5)
lat_edges = np.arange(-90.0, 90.01, 0.5)
med, _, _, _ = stats.binned_statistic_2d(
    w_lon[pos], w_lat[pos], w_sic[pos], statistic="median",
    bins=[lon_edges, lat_edges])
cnt0, _, _, _ = stats.binned_statistic_2d(
    w_lon[zero], w_lat[zero], np.ones(int(zero.sum())), statistic="count",
    bins=[lon_edges, lat_edges])
grid = np.full(med.shape, np.nan, dtype=np.float64)
only0 = np.isfinite(cnt0) & (cnt0 > 0) & ~np.isfinite(med)
# encode SIC=0-only as a sentinel just below the display floor for a two-layer plot
LONC, LATC = np.meshgrid(lon_edges, lat_edges, indexing="xy")  # not used
Lon, Lat = np.meshgrid(lon_edges, lat_edges, indexing="ij")

ax = add_map(fig, gs[0, 0])
# SIC=0 humid / non-carbonate background
if only0.any():
    zbg = np.ma.masked_where(~only0.T, np.ones_like(med.T))
    ax.pcolormesh(lon_edges, lat_edges, zbg, cmap=ListedColormap(["#b7c4ce"]),
                  transform=ccrs.PlateCarree(), shading="flat", zorder=1, rasterized=True)
# SIC>0 median
logmed = np.ma.masked_invalid(np.log10(np.clip(med, SIC_DISPLAY_FLOOR, None)))
pcm = ax.pcolormesh(lon_edges, lat_edges, logmed.T, cmap="YlOrBr", vmin=-1, vmax=2,
                    transform=ccrs.PlateCarree(), shading="flat", zorder=2, rasterized=True)
letter(ax, "a")
ax.text(0.02, 0.16, f"0.5° median SIC>0  (n={int(pos.sum()):,})\nlight grey: SIC = 0 cells",
        transform=ax.transAxes, fontsize=5.2, color=INK,
        bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.2))
cax = inset_axes(ax, width="70%", height="5%", loc="lower center", borderpad=0.45)
cb = plt.colorbar(pcm, cax=cax, orientation="horizontal")
cb.set_label(r"log$_{10}$ median SIC (0–30 cm)", fontsize=5.2)
cb.ax.tick_params(labelsize=4.3)

# b: microbial sites
ax = add_map(fig, gs[0, 1])
ax.scatter(pts["yu_lon"], pts["yu_lat"], s=2.2, c=TEAL, alpha=0.45,
           transform=ccrs.PlateCarree(), zorder=3, linewidths=0,
           label=f"Yu fungi n={len(pts['yu_lon']):,}")
ax.scatter(pts["mb_lon"], pts["mb_lat"], s=7, c=SAND, edgecolors=INK, linewidths=0.2,
           transform=ccrs.PlateCarree(), zorder=4,
           label=f"Patoine MBC n={len(pts['mb_lon']):,}")
t_ok = np.isfinite(pts["tao_cue"])
ax.scatter(pts["tao_lon"][t_ok], pts["tao_lat"][t_ok], s=14, c=CORAL, edgecolors="white",
           linewidths=0.25, transform=ccrs.PlateCarree(), zorder=5,
           label=f"Tao CUE meta n={int(t_ok.sum())}")
ax.legend(loc="lower left", fontsize=4.7, frameon=True, fancybox=False, edgecolor="#ccc",
          markerscale=1.05, handletextpad=0.25, borderpad=0.25, labelspacing=0.22)
letter(ax, "b")

# c: pH class boxplots + pH=7 and display-floor lines
ax = fig.add_subplot(gs[1, 0])
bins_ph = [3.5, 5, 6, 7, 8, 9.5]
labs = ["<5", "5–6", "6–7", "7–8", "≥8"]
data, ns = [], []
ok = np.isfinite(w_ph) & np.isfinite(w_sic) & (w_sic >= 0)
for i in range(len(bins_ph) - 1):
    sel = ok & (w_ph >= bins_ph[i]) & (w_ph < bins_ph[i + 1])
    data.append(w_sic[sel]); ns.append(int(sel.sum()))
# numeric x so pH=7 falls on the 6–7 | 7–8 boundary (x=3)
bp = ax.boxplot([np.log10(v.clip(SIC_DISPLAY_FLOOR)) for v in data],
                positions=np.arange(1, 6), patch_artist=True, showfliers=False,
                medianprops=dict(color=INK, lw=0.9), boxprops=dict(lw=0.5, edgecolor=INK),
                whiskerprops=dict(color=INK, lw=0.5), capprops=dict(color=INK, lw=0.5),
                widths=0.58)
cols_b = ["#b7d0c8", "#5b9a8c", "#d4a373", "#c45c48", "#8b3a2a"]
for patch, c in zip(bp["boxes"], cols_b):
    patch.set_facecolor(c); patch.set_alpha(0.9)
ax.axvline(3.5, color=INK, lw=0.8, ls="--", zorder=0)  # pH = 7 between 6–7 and 7–8
ax.axhline(np.log10(SIC_DISPLAY_FLOOR), color=SLATE, lw=0.8, ls="--", zorder=0)
ax.set_xticks(range(1, 6))
ax.set_xticklabels([f"{lb}\nn={n:,}" for lb, n in zip(labs, ns)], fontsize=5.0)
ax.set_ylabel(r"log$_{10}$ SIC (0–30 cm)")
ax.set_xlabel("Soil pH class")
# label sits clearly to the right of the pH=7 dashed line, in the 7–8 gap
ax.text(3.68, 2.15, "pH = 7", fontsize=5.2, color=INK, va="top", ha="left")
ax.text(5.2, np.log10(SIC_DISPLAY_FLOOR) + 0.12, "display floor", fontsize=5.0,
        color=SLATE, ha="right", va="bottom")
# first three class medians sit on the display floor (SIC = 0 clipped)
floor_y = np.log10(SIC_DISPLAY_FLOOR)
ax.text(2.0, floor_y + 0.38, "Median = 0 (clipped to floor)", fontsize=5.0,
        color=SLATE, ha="center", va="bottom")
letter(ax, "c", x=-0.08, y=1.04)

# d: Tao OLS + 95% CI + Malik prior anchored at sample means
ax = fig.add_subplot(gs[1, 1])
t_ph, t_cue = pts["tao_ph"], pts["tao_cue"]
ok = np.isfinite(t_ph) & np.isfinite(t_cue)
ax.scatter(t_ph[ok], t_cue[ok], s=14, c=OBS_BLUE, edgecolors="white",
           linewidths=0.25, alpha=0.85, zorder=3)
xs = np.linspace(np.nanpercentile(t_ph[ok], 2), np.nanpercentile(t_ph[ok], 98), 80)
sl, yhat, lo, hi = ols_ci(t_ph[ok], t_cue[ok], xs)
ax.fill_between(xs, lo, hi, color=OBS_BLUE, alpha=0.18, zorder=2, linewidth=0)
ax.plot(xs, yhat, color=OBS_BLUE, lw=1.55, zorder=4,
        label=f"Tao OLS ({sl.slope:+.3f} pH$^{{-1}}$)")
mean_ph = float(np.mean(t_ph[ok])); mean_cue = float(np.mean(t_cue[ok]))
ax.plot(xs, mean_cue + 0.03 * (xs - mean_ph), color=PRIOR_RED, lw=1.4, ls="--",
        zorder=4, label="Malik prior (+0.03)")
ax.scatter([mean_ph], [mean_cue], s=28, facecolors="white", edgecolors=PRIOR_RED,
           linewidths=1.0, zorder=5)
ax.legend(fontsize=5.0, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
ax.set_xlabel("Site pH"); ax.set_ylabel("Site CUE")
# place n/r in the pH ≈ 4.3 gap, clear of the left-hand cloud
ax.text(4.30, ax.get_ylim()[1] - 0.02, f"n={int(ok.sum())}  r={sl.rvalue:.2f}\nanchor (mean pH, mean CUE) = ({mean_ph:.2f}, {mean_cue:.3f})",
        fontsize=5.1, color="#333", va="top", ha="left",
        bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.0), zorder=6)
letter(ax, "d", x=-0.08, y=1.04)
save(fig, "Fig1_observation_foundation")


# =============================================================================
# Fig. 2 — global dual-hit, 3×3 bivariate, inset boxes, area 13.93
# =============================================================================
fig = plt.figure(figsize=(7.6, 7.0))
gs = GridSpec(3, 2, figure=fig, height_ratios=[1, 1, 1], width_ratios=[1, 1],
              hspace=0.10, wspace=0.08, left=0.02, right=0.98, top=0.98, bottom=0.04)

dph_m = np.where(hl, dph, np.nan)
chem_m = np.where(hl, chem, np.nan)
mic_m = np.where(hl, micl, np.nan)
dual_area = float(h["masks"]["dual_hit_area_Mkm2"])  # 13.93

ax = add_map(fig, gs[0, 0])
classed(ax, dph_m, [-1.2, -0.6, -0.3, -0.1, 0.0], PURD_DPH)
add_boxes(ax)
letter(ax, "a")
ax.text(0.01, 0.16, "ΔpH  ·  cropland ∩ acidifying", transform=ax.transAxes, fontsize=5.7,
        bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.1))
discrete_cbar_inset(ax, PURD_DPH,
                    [-1.2, -0.6, -0.3, -0.1, 0.0], "ΔpH")

ax = add_map(fig, gs[0, 1])
classed(ax, chem_m, [0, 0.5, 2, 5, 15, 40, 120], CHEM_COLS)
add_boxes(ax)
letter(ax, "b")
ax.text(0.01, 0.16, "Chemical SIC loss 0–30 cm", transform=ax.transAxes, fontsize=5.7,
        bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.1))
discrete_cbar_inset(ax, CHEM_COLS, [0, 0.5, 2, 5, 15, 40, 120], "Mg C ha⁻¹")

ax = add_map(fig, gs[1, 0])
classed(ax, mic_m, [0, 0.5, 2, 5, 10, 20, 50], MIC_COLS)
add_boxes(ax)
letter(ax, "c")
ax.text(0.01, 0.16, f"Microbial SOC loss  ·  dual-hit 13.93 Mkm²",
        transform=ax.transAxes, fontsize=5.7,
        bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.1))
discrete_cbar_inset(ax, MIC_COLS, [0, 0.5, 2, 5, 10, 20, 50], "Mg C ha⁻¹")

# d: 3×3 bivariate choropleth (tertiles; no single 'high' threshold)
ax = add_map(fig, gs[1, 1])
sel = hl & np.isfinite(chem) & np.isfinite(micl)
qx = np.nanquantile(chem[sel], [1 / 3, 2 / 3])
qy = np.nanquantile(micl[sel], [1 / 3, 2 / 3])
ix = np.digitize(chem, qx)
iy = np.digitize(micl, qy)
bi = np.full(len(chem), np.nan)
bi[sel] = iy[sel] * 3 + ix[sel]  # 0..8
bi_cols = [BIVAR[y][x] for y in range(3) for x in range(3)]
classed(ax, bi, list(np.arange(-0.5, 9.5, 1.0)), bi_cols)
add_boxes(ax)
letter(ax, "d")
# tertile definition is in the caption; legend sits lower-left
# 3×3 legend over the South Pacific (lower-left), white face
leg = inset_axes(ax, width="22%", height="22%", loc="lower left", borderpad=0.35)
leg.set_facecolor("white")
for y in range(3):
    for x in range(3):
        leg.add_patch(Rectangle((x, y), 1, 1, color=BIVAR[y][x], lw=0.25, ec=INK))
leg.set_xlim(0, 3); leg.set_ylim(0, 3)
leg.set_xticks([0.5, 1.5, 2.5]); leg.set_yticks([0.5, 1.5, 2.5])
leg.set_xticklabels(["L", "M", "H"], fontsize=4.2)
leg.set_yticklabels(["L", "M", "H"], fontsize=4.2)
leg.set_xlabel("Chem.", fontsize=4.4, labelpad=0.2)
leg.set_ylabel("Mic.", fontsize=4.4, labelpad=0.0)
leg.tick_params(length=0, pad=0.6)
for sp in leg.spines.values():
    sp.set_linewidth(0.4)

dual_int = np.where(dual, micl + chem, np.nan)
ax = fig.add_subplot(gs[2, 0], projection=ccrs.PlateCarree())
mapax_on(ax, INDIA_EXT)
classed(ax, dual_int, [0, 2, 5, 12, 30, 80], INTENSITY_COLS)
letter(ax, "e")
ax.text(0.03, 0.14, "India", transform=ax.transAxes, fontsize=6.5, fontweight="bold",
        color=INDIA_C, bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.0))

ax = fig.add_subplot(gs[2, 1], projection=ccrs.PlateCarree())
mapax_on(ax, NCHINA_EXT)
classed(ax, dual_int, [0, 2, 5, 12, 30, 80], INTENSITY_COLS)
letter(ax, "f")
ax.text(0.03, 0.14, "N. China", transform=ax.transAxes, fontsize=6.5, fontweight="bold",
        color=CHINA_C, bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.0))
discrete_cbar_inset(ax, INTENSITY_COLS,
                    [0, 2, 5, 12, 30, 80], "Dual intensity (Mg C ha⁻¹)", height="6%", borderpad=0.45)
save(fig, "Fig2_global_dualhit")

# =============================================================================
# Fig. 3 — sequential letters: tension a–c on top, ledger bounds d–f below
# =============================================================================
fig = plt.figure(figsize=(7.5, 8.6))
# background frames
def _block(x0, y0, w, h, title, ty):
    art = FancyBboxPatch((x0, y0), w, h, transform=fig.transFigure,
                         facecolor="none", edgecolor="#9aa3ad", linewidth=0.9,
                         boxstyle="round,pad=0.004,rounding_size=0.008", zorder=0)
    fig.add_artist(art)
    fig.text(x0 + 0.012, ty, title, fontsize=7.2, fontweight="bold", color=SLATE, va="top")

_block(0.035, 0.515, 0.94, 0.455, "Prior–observation tension", 0.968)
_block(0.035, 0.035, 0.94, 0.455, "Ledger bounds", 0.488)

gs_ten = GridSpec(2, 2, figure=fig, left=0.14, right=0.96, top=0.932, bottom=0.535,
                  hspace=0.15, wspace=0.36, height_ratios=[1, 1])
gs_led = GridSpec(2, 2, figure=fig, left=0.10, right=0.96, top=0.450, bottom=0.055,
                  hspace=0.42, wspace=0.32, height_ratios=[1.15, 0.95])

# --- b: 3×3 sensitivity (signed ΔSOC; warm = loss) ---
ax = fig.add_subplot(gs_led[0, 0])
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
# warm (loss, negative) → cream at zero; no gain in this grid
cmap_loss = LinearSegmentedColormap.from_list("loss", ["#4a1f18", "#c45c48", "#f4e6d8"])
im = ax.imshow(mat, cmap=cmap_loss, aspect="auto", vmin=-5.5, vmax=0)
for i in range(3):
    for j in range(3):
        ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center", fontsize=7.0,
                color="white" if mat[i, j] < -2.5 else INK)
ax.set_xticks(range(3)); ax.set_xticklabels(["ε = 0.5", "ε ≈ 1.00", "ε = 1.5"], fontsize=5.8)
ax.set_yticks(range(3)); ax.set_yticklabels(["slope 0.015", "0.03 (mid)", "0.05"], fontsize=5.8)
ax.set_title("Microbial ΔSOC (Pg C)", fontsize=6.4, pad=2, color=SLATE)
letter(ax, "d", x=-0.10, y=1.04)
pos_b = ax.get_position()
cax = fig.add_axes([pos_b.x1 + 0.008, pos_b.y0, 0.012, pos_b.height])
cb = plt.colorbar(im, cax=cax)
cb.set_label("ΔSOC (loss < 0)", fontsize=5.2)
cb.ax.tick_params(labelsize=4.8)

# --- c: mask bars with broken y-axis ---
si = NUM["by_SSP"]["585"]["SI_contrast"]
mvals = [si["all_land_microbial_dSOC_Pg"], si["crop_only_microbial_dSOC_Pg"],
         si["acid_only_microbial_dSOC_Pg"], h["microbial_dSOC_0_30_Pg_central"]]
mlabs = ["All land", "Crop only", "Acid only", "Headline\ncrop ∩ acid"]
# two axes: upper (gain) and lower (loss / near zero)
gs_c = GridSpecFromSubplotSpec(2, 1, subplot_spec=gs_led[0, 1], hspace=0.08, height_ratios=[0.42, 1.0])
ax_top = fig.add_subplot(gs_c[0])
ax_bot = fig.add_subplot(gs_c[1], sharex=ax_top)
x = np.arange(4)
cols_c = [sign_color(v) for v in mvals]
for axi in (ax_top, ax_bot):
    axi.bar(x, mvals, color=cols_c, edgecolor=INK, lw=0.4, width=0.68, zorder=2)
    axi.axhline(0, color=INK, lw=0.7, zorder=1)
ax_top.set_ylim(28, 42)
ax_bot.set_ylim(-6.5, 20.5)
ax_top.spines["bottom"].set_visible(False)
ax_bot.spines["top"].set_visible(False)
ax_top.tick_params(labelbottom=False, bottom=False)
# break marks on the left y-spine only
d = 0.025
kwargs = dict(color=INK, clip_on=False, lw=0.8)
ax_top.plot((-d, +d), (-0.02, 0.06), transform=ax_top.transAxes, **kwargs)
ax_bot.plot((-d, +d), (0.94, 1.02), transform=ax_bot.transAxes, **kwargs)
ax_bot.set_xticks(x)
ax_bot.set_xticklabels(mlabs, fontsize=5.4)
ax_bot.set_ylabel("Microbial ΔSOC (Pg C)", fontsize=6.2)
# labels on the visible segment
for i, v in enumerate(mvals):
    axi = ax_top if v > 24 else ax_bot
    # Acid-only (−4.10) sits near the broken-axis baseline: drop the label 0.4 units
    # so the x-axis tick marks do not strike the numerals; other negatives use −0.35.
    if v < 0 and abs(v + 4.10) < 0.05:
        yoff = -0.75
    elif v >= 0:
        yoff = 0.8
    else:
        yoff = -0.35
    axi.text(i, v + yoff, f"{v:+.2f}", ha="center",
             va="bottom" if v >= 0 else "top", fontsize=5.7, color=INK)
letter(ax_top, "e", x=-0.12, y=1.08)

# --- d: SSP path totals as Carbon loss (positive; no sign flip on headline) ---
ax = fig.add_subplot(gs_led[1, :])
x = np.arange(len(SSPs))
mic_loss = [-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_central"] for s in SSPs]
chem_c = [NUM["by_SSP"][s]["headline_crop_x_acid"]["chemical_SIC_loss_0_30_Pg"] for s in SSPs]
ylo = [mic_loss[i] - (-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_high"]) for i, s in enumerate(SSPs)]
yhi = [(-NUM["by_SSP"][s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_low"]) - mic_loss[i] for i, s in enumerate(SSPs)]
w = 0.34
ax.bar(x - w / 2, mic_loss, width=w, color=TEAL, edgecolor=INK, lw=0.3, label="Microbial SOC")
ax.bar(x + w / 2, chem_c, width=w, color=CORAL, edgecolor=INK, lw=0.3, label="Chemical SIC")
ax.errorbar(x - w / 2, mic_loss, yerr=[ylo, yhi], fmt="none", ecolor=NAVY, capsize=2, lw=0.8, zorder=4)
# 10-fold SIC-model spread on the chemical term (true scale; slope held fixed)
chem_lo = [CHEM_FOLD["dual_hit_unrounded"][s]["0_30"]["low"] for s in SSPs]
chem_hi = [CHEM_FOLD["dual_hit_unrounded"][s]["0_30"]["high"] for s in SSPs]
cylo = [chem_c[i] - chem_lo[i] for i in range(4)]
cyhi = [chem_hi[i] - chem_c[i] for i in range(4)]
ax.errorbar(x + w / 2, chem_c, yerr=[cylo, cyhi], fmt="none",
            ecolor="#4a1f18", capsize=2.6, lw=1.05, capthick=1.05, zorder=5)
ax.axhline(0, color=INK, lw=0.7)
ax.set_xticks(x); ax.set_xticklabels([SSP_LBL[s] for s in SSPs], fontsize=6.0)
ax.set_ylabel("Carbon loss (Pg C)")
ax.set_ylim(0, max(mic_loss[i] + yhi[i] for i in range(4)) * 1.10)
ax.legend(fontsize=5.4, loc="upper left", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "f", x=-0.06, y=1.08)

# --- a, e: forests sharing x; f: signed counterfactual ---
# a: prior vs observation slopes
a_rows = [
    ("Malik prior (+0.03)", 0.03, None, True),
    ("Tao meta sites", EXP["tao_pH_CUE_strata"]["all_sites"]["slope"],
     EXP["tao_pH_CUE_strata"]["all_sites"]["ci95"], False),
    ("Grid partial (crop)", cd["CUE"]["cropland"]["multivariate"]["partial_pH_slope"], None, False),
    ("HGB local (crop, pH 5.7–6.7)", cd["CUE"]["cropland"]["hgb_partial"]["local_slope_5.7_6.7"], None, False),
]
ax_a = fig.add_subplot(gs_ten[0, 0])
forest_panel(ax_a, a_rows, show_xlabel=False, xlim=(-0.12, 0.05))
letter(ax_a, "a", x=-0.18, y=1.08)

loo = GAP["leave_one_covariate_partial_pH_CUE"]
loo_labs = {"none": "Full (MAT+MAP+SOC)", "MAT": "Drop MAT", "logMAP": "Drop MAP", "logSOC": "Drop SOC"}
e_rows = []
for r in loo:
    lab = loo_labs.get(r["drop"], r["drop"])
    ci = None
    if r.get("partial_pH_se") is not None:
        se = r["partial_pH_se"]
        ci = [r["partial_pH_slope"] - 1.96 * se, r["partial_pH_slope"] + 1.96 * se]
    e_rows.append((lab, r["partial_pH_slope"], ci, False))
ax_e = fig.add_subplot(gs_ten[1, 0], sharex=ax_a)
forest_panel(ax_e, e_rows, show_xlabel=True, xlim=(-0.12, 0.05))
letter(ax_e, "b", x=-0.18, y=1.08)

ax = fig.add_subplot(gs_ten[:, 1])
cf = EXP["counterfactual_diagnostic_mic_Pg"]
cf_labs = ["Mid prior\n(headline)", "Tao site\nslope (diag.)", "Cropland\npartial (diag.)"]
cf_vals = [cf["locked_headline_mid_prior_Pg"], cf["naive_site_rescaled_Pg"], cf["naive_partial_rescaled_Pg"]]
ax.bar(range(3), cf_vals, color=[sign_color(v) for v in cf_vals], edgecolor=INK, lw=0.35, width=0.62)
ax.axhline(0, color=INK, lw=0.7)
ax.set_xticks(range(3)); ax.set_xticklabels(cf_labs, fontsize=5.5)
ax.set_ylabel("Microbial ΔSOC (Pg C)")
pad = (max(cf_vals) - min(cf_vals)) * 0.08
ax.set_ylim(min(cf_vals) - pad - 0.4, max(cf_vals) + pad + 0.5)
for i, v in enumerate(cf_vals):
    ax.text(i, v + (0.18 if v >= 0 else -0.18), f"{v:+.2f}", ha="center",
            va="bottom" if v >= 0 else "top", fontsize=6.0)
letter(ax, "c", x=-0.12, y=1.02)
for _ax in fig.axes:
    _ax.set_zorder(3)
    _ax.patch.set_facecolor("white")
    _ax.patch.set_alpha(1)
save(fig, "Fig3_path_weights")

# =============================================================================
# Fig. 4 — stacked country bars, depth boxes, locked India/China colours
# =============================================================================
fig = plt.figure(figsize=(7.4, 6.8))
gs = GridSpec(2, 2, figure=fig, height_ratios=[1, 1], width_ratios=[1.15, 0.85],
              hspace=0.28, wspace=0.28, left=0.16, right=0.98, top=0.96, bottom=0.08)

top10 = CT["top15_dual"][:10]
ax = fig.add_subplot(gs[0, 0])
names = [r["name"] for r in top10][::-1]
chem_b = [r["chem_loss_Pg"] for r in top10][::-1]
mic_b = [r["mic_loss_Pg"] for r in top10][::-1]
areas = [r["area_Mkm2"] for r in top10][::-1]
isos = [r["iso"] for r in top10][::-1]
yy = np.arange(len(names))
ax.barh(yy, mic_b, color=TEAL, edgecolor=INK, lw=0.25, height=0.68, label="Microbial SOC")
ax.barh(yy, chem_b, left=mic_b, color=CORAL, edgecolor=INK, lw=0.25, height=0.68, label="Chemical SIC")
ax.set_yticks(yy)
ax.set_yticklabels(names, fontsize=6.2)
for tick, code in zip(ax.get_yticklabels(), isos):
    if code == "IND":
        tick.set_color(INDIA_C); tick.set_fontweight("bold")
    elif code == "CHN":
        tick.set_color(CHINA_C); tick.set_fontweight("bold")
ax.set_xlabel("Carbon loss (Pg C)")
ax.legend(fontsize=5.5, loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
xmax = max(m + c for m, c in zip(mic_b, chem_b)) * 1.38
ax.set_xlim(0, xmax)
for y, a, c, m in zip(yy, areas, chem_b, mic_b):
    ax.text(m + c + 0.015, y, f"{a:.2f} Mkm²", va="center", fontsize=5.0, color=SLATE)
letter(ax, "a", x=-0.16, y=1.02)

# b: three 0–30 cm stacked groups — all acidifying vs dual-hit core vs remainder
ax = fig.add_subplot(gs[0, 1])
# locked rounded ledger (Pg C, 0–30 cm)
all_chem, all_mic = 0.89, 2.05          # 2.94 total; 30% / 70%
core_chem, core_mic = 0.87, 1.60        # 2.47 total; 35% / 65%; 84% of combined
rem_chem, rem_mic = 0.02, 0.45          # 0.47 total
vals = [(all_chem, all_mic), (core_chem, core_mic), (rem_chem, rem_mic)]
totals = [a + b for a, b in vals]
cats = [
    "All acidifying\ncroplands\n(19.30 Mkm²)",
    "Dual-hit core\n(13.93 Mkm², 72%)",
    "Single-hit\nremainder\n(5.37 Mkm², 28%)",
]
x = np.arange(3)
ax.bar(x, [v[0] for v in vals], color=CHEM_LIGHT, edgecolor=INK, lw=0.3, width=0.62,
       label="Chemical SIC", zorder=2)
ax.bar(x, [v[1] for v in vals], bottom=[v[0] for v in vals], color=TEAL,
       edgecolor=INK, lw=0.3, width=0.62, label="Microbial SOC", zorder=2)
ax.set_xticks(x)
ax.set_xticklabels(cats, fontsize=5.0)
ax.set_ylabel("Carbon loss (Pg C)")
ymax = 2.94 * 1.38
ax.set_ylim(0, ymax)
ax.set_xlim(-0.55, 2.55)
# in-bar pathway percentages (chemical at mid of lower segment; microbial mid of upper)
pcts = [("30%", "70%"), ("35%", "65%"), (None, None)]
for i, ((chem_v, mic_v), (pc, pm)) in enumerate(zip(vals, pcts)):
    if chem_v >= 0.15:
        ax.text(i, 0.5 * chem_v, f"{chem_v:.2f}" + (f"  [{pc}]" if pc else ""),
                ha="center", va="center", fontsize=5.2, color=INK, zorder=6)
    else:
        # 0.02 is too thin for an interior label — annotate just above the axis
        ax.text(i + 0.36, chem_v + 0.06, f"{chem_v:.2f}", ha="left", va="bottom",
                fontsize=5.0, color=INK, zorder=6)
    ax.text(i, chem_v + 0.5 * mic_v, f"{mic_v:.2f}" + (f"  [{pm}]" if pm else ""),
            ha="center", va="center", fontsize=5.2, color="white", fontweight="bold", zorder=6)
    ax.text(i, chem_v + mic_v + 0.07, f"{chem_v + mic_v:.2f}", ha="center", va="bottom",
            fontsize=5.6, color=INK, zorder=6, clip_on=False)
# concentration callout on the dual-hit core (bar 1)
ax.annotate(
    "84% of total combined loss\n(98% of SIC; 78% of SOC)",
    xy=(1, totals[1] + 0.22),
    xytext=(1.0, ymax * 0.92),
    ha="center", va="top", fontsize=5.1, color=INK, zorder=7,
    arrowprops=dict(arrowstyle="-", color=SLATE, lw=0.6, shrinkA=0, shrinkB=2),
    bbox=dict(fc="white", ec=SLATE, lw=0.4, pad=0.35, alpha=0.95),
)
ax.legend(fontsize=5.0, loc="center right", frameon=True, fancybox=False, edgecolor="#ccc",
          bbox_to_anchor=(1.0, 0.55))
letter(ax, "b", x=-0.14, y=1.02)

# c: climate stacks, locked colours on x labels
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
ax.set_xticks([0, 1])
ax.set_xticklabels(["India (#1)", "China (#2)"], fontsize=6.5)
ax.get_xticklabels()[0].set_color(INDIA_C); ax.get_xticklabels()[0].set_fontweight("bold")
ax.get_xticklabels()[1].set_color(CHINA_C); ax.get_xticklabels()[1].set_fontweight("bold")
ax.set_ylabel("Carbon loss (Pg C)")
ax.set_xlim(-0.55, 1.55)
ax.legend(fontsize=5.2, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc",
          title="Climate band", title_fontsize=5.2)
letter(ax, "c", x=-0.12, y=1.05)

ax = fig.add_subplot(gs[1, 1])
ssp_keys = SSPs
ind_tot = [GAP["ssp_country_top10"][s]["India"]["total_loss_Pg"] for s in ssp_keys]
chn_tot = [GAP["ssp_country_top10"][s]["China"]["total_loss_Pg"] for s in ssp_keys]
xx = np.arange(len(ssp_keys))
ax.bar(xx - 0.17, ind_tot, 0.32, color=INDIA_C, edgecolor=INK, lw=0.3, label="India (rank #1)")
ax.bar(xx + 0.17, chn_tot, 0.32, color=CHINA_C, edgecolor=INK, lw=0.3, label="China (rank #2)")
ax.set_xticks(xx); ax.set_xticklabels([SSP_LBL[s] for s in ssp_keys], fontsize=5.6)
ax.set_ylabel("Carbon loss (Pg C)")
ax.set_ylim(0, max(ind_tot) * 1.22)
ax.axhline(0, color=INK, lw=0.5)
ax.legend(fontsize=5.2, loc="upper left", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "d", x=-0.12, y=1.05)
save(fig, "Fig4_countries_budgets")

# =============================================================================
# Fig. 5 — aligned forests (shared x, 0 and +0.03); 5d split (no dual-y)
# =============================================================================
fig = plt.figure(figsize=(7.4, 7.9))
gs = GridSpec(3, 3, figure=fig, height_ratios=[1.05, 1.05, 1.05], width_ratios=[1, 1, 1],
              hspace=0.48, wspace=0.32, left=0.22, right=0.98, top=0.97, bottom=0.08)

rows_a, rows_b = [], []
for key, lab in [
    ("all_sites", "All Tao sites"),
    ("China_broad", "China region sites"),
    ("fr_gt_0.3", "Cropland fraction > 0.30"),
    ("fr_le_0.3", "Cropland fraction ≤ 0.30"),
    ("cropland_Nin_ge_median", r"High fertilizer N ($N_{in}$)"),
    ("cropland_Nin_lt_median", r"Low fertilizer N ($N_{in}$)"),
]:
    r = EXP["tao_pH_CUE_strata"].get(key)
    if r and r.get("slope") is not None:
        rows_a.append((lab, r["slope"], r.get("ci95"), False))
for key, lab in [
    ("ISO_IND_dualhit_pH_CUE", "India dual-hit grid"),
    ("ISO_CHN_dualhit_pH_CUE", "China dual-hit grid"),
    ("India_box_dualhit_pH_CUE", "India-box dual grid"),
    ("NChina_box_dualhit_pH_CUE", "N. China-box dual grid"),
]:
    r = EXP["grid_regional_diagnostics"].get(k) if False else EXP["grid_regional_diagnostics"].get(key)
    if isinstance(r, dict) and r.get("slope") is not None:
        rows_b.append((lab, r["slope"], r.get("ci95"), False))

FXLIM = (-0.16, 0.055)
ax_a = fig.add_subplot(gs[0, :])
forest_panel(ax_a, rows_a, show_xlabel=False, xlim=FXLIM)
ax_a.tick_params(labelbottom=False)
letter(ax_a, "a", x=-0.16, y=1.08)
ax_b = fig.add_subplot(gs[1, :], sharex=ax_a)
forest_panel(ax_b, rows_b, show_xlabel=False, xlim=FXLIM)
# xlabel placed under 5b only (a full-width xlabel would sit on top of panel d)
fig.canvas.draw()
bb = ax_b.get_position()
fig.text((bb.x0 + 0.42*bb.width), bb.y0 - 0.028, "pH–CUE slope",
         ha="center", va="top", fontsize=7.0, color=INK)
letter(ax_b, "b", x=-0.16, y=1.08)

# c: fr threshold (positive carbon loss)
ax = fig.add_subplot(gs[2, 0])
frs = GAP["fr_threshold_sensitivity"]
xs = [r["fr_gt"] for r in frs]
mic = [-r["mic_dSOC_Pg"] for r in frs]
chm = [r["chem_SIC_0_30_Pg"] for r in frs]
ax.plot(xs, mic, "-o", color=TEAL, lw=1.5, ms=5.5, label="Microbial SOC")
ax.plot(xs, chm, "-s", color=CORAL, lw=1.5, ms=5.5, label="Chemical SIC")
ax.axvline(0.01, color="#aaa", lw=0.7, ls="--")
ax.axhline(0, color=INK, lw=0.5)
ax.set_xlabel("Cropland fraction threshold")
ax.set_ylabel("Carbon loss (Pg C)")
ax.legend(fontsize=5.0, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "c", x=-0.18, y=1.08)

# d-left: stacked SIC>0 proportions (paired pH–SIC profiles vs matches)
wm = EXP["wosis_microbial_nearest_match"]["tao_wosis"]
ok_disp = np.isfinite(w_ph) & np.isfinite(w_sic) & (w_sic >= 0)
frac_w = float(np.nansum(w_sic[ok_disp] > 0) / ok_disp.sum())  # 0.21
frac_m = float(wm["frac_SIC_gt0"])  # 0.53
ax = fig.add_subplot(gs[2, 1])
ax.bar([0, 1], [frac_w, frac_m], color="#c45c48", edgecolor=INK, lw=0.35, width=0.55,
       label="SIC > 0")
ax.bar([0, 1], [1 - frac_w, 1 - frac_m], bottom=[frac_w, frac_m],
       color="#d9dce0", edgecolor=INK, lw=0.35, width=0.55, label="SIC = 0")
ax.set_xticks([0, 1])
ax.set_xticklabels(["WoSIS\npaired pH–SIC", "Tao–WoSIS\nmatches ≤0.5°"], fontsize=5.2)
ax.set_ylabel("Fraction")
ax.set_ylim(0, 1.18)
ax.set_xlim(-0.55, 1.55)
ax.set_title("Carbonate-bearing fraction", fontsize=6.4, pad=3, color=SLATE)
ax.legend(fontsize=4.8, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
for i, f in enumerate((frac_w, frac_m)):
    ax.text(i, f + 0.03, f"{f:.2f}", ha="center", va="bottom", fontsize=5.6, color=INK)
letter(ax, "d", x=-0.18, y=1.14)

# d-right: matched-set pH–CUE scatter / slope (n=169, slope −0.101)
# recompute the same 0.5° join as the diagnostic
w_ok = np.isfinite(w_ph) & np.isfinite(w_sic)
wtree = cKDTree(np.c_[w_lon[w_ok].astype(float), w_lat[w_ok].astype(float)])
t_ph_ok = t_ph[ok] if False else pts["tao_ph"]
# use finite Tao pH–CUE
tok = np.isfinite(pts["tao_ph"]) & np.isfinite(pts["tao_cue"])
d_t, j_t = wtree.query(np.c_[pts["tao_lon"][tok].astype(float), pts["tao_lat"][tok].astype(float)], k=1)
keep = d_t <= 0.5
tt_ph = pts["tao_ph"][tok][keep]
tt_cue = pts["tao_cue"][tok][keep]
ax = fig.add_subplot(gs[2, 2])
ax.scatter(tt_ph, tt_cue, s=12, c=OBS_BLUE, edgecolors="white", linewidths=0.2, alpha=0.85, zorder=3)
xs = np.linspace(np.nanpercentile(tt_ph, 5), np.nanpercentile(tt_ph, 95), 60)
slm, yhat, lo, hi = ols_ci(tt_ph, tt_cue, xs)
ax.fill_between(xs, lo, hi, color=OBS_BLUE, alpha=0.16, linewidth=0, zorder=2)
ax.plot(xs, yhat, color=OBS_BLUE, lw=1.4, zorder=4)
ax.axhline(0, color="none")
# prior through matched means
mph, mcu = float(np.mean(tt_ph)), float(np.mean(tt_cue))
ax.plot(xs, mcu + 0.03 * (xs - mph), color=PRIOR_RED, lw=1.15, ls="--", zorder=4)
ax.set_xlabel("Matched site pH")
ax.set_ylabel("Matched site CUE")
ax.set_title("pH–CUE slope", fontsize=6.4, pad=3, color=SLATE)
ax.text(0.04, 0.96, f"slope = {wm['pH_CUE_on_matched']['slope']:+.3f}\nn = {wm['n_matched']}",
        transform=ax.transAxes, va="top", fontsize=5.3, color=OBS_BLUE,
        bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.0))
# place the d letter already on the left subpanel; mark this as continuation
ax.text(-0.12, 1.08, " ", transform=ax.transAxes)  # spacing
letter(ax, "", x=-0.12, y=1.08)
# small 'd (right)' is not needed — caption will define the split
save(fig, "Fig5_robustness")


# =============================================================================
# SI figures S1–S8  (S4 rewritten as literature-direction summary)
# =============================================================================
# S1: sites on CUE grid + trait scatters, letters a–c
fig = plt.figure(figsize=(7.4, 7.0))
ax = fig.add_subplot([0.02, 0.52, 0.96, 0.44], projection=ccrs.Robinson())
mapax_on(ax)
classed(ax, cue, [0.1, 0.2, 0.25, 0.3, 0.35, 0.4, 0.55],
        ["#f4f1ea", "#e8d5c4", "#c9b06a", "#7a9e7e", "#2a6f6a", "#1b3a4b"])
ax.scatter(pts["yu_lon"], pts["yu_lat"], s=2.5, c=TEAL, alpha=0.45,
           transform=ccrs.PlateCarree(), zorder=3, linewidths=0,
           label=f"Yu fungi (n={len(pts['yu_lon']):,})")
ax.scatter(pts["mb_lon"], pts["mb_lat"], s=9, c=SAND, edgecolors=INK, linewidths=0.2,
           transform=ccrs.PlateCarree(), zorder=4,
           label=f"Patoine MBC (n={len(pts['mb_lon']):,})")
tok = np.isfinite(pts["tao_cue"])
ax.scatter(pts["tao_lon"][tok], pts["tao_lat"][tok], s=16, c=CORAL, edgecolors="white",
           linewidths=0.25, transform=ccrs.PlateCarree(), zorder=5,
           label=f"Tao CUE (n={int(tok.sum())})")
ax.legend(loc="lower left", fontsize=5.5, frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "a")
cax = fig.add_axes([0.22, 0.50, 0.56, 0.012])
for i, col in enumerate(["#f4f1ea", "#e8d5c4", "#c9b06a", "#7a9e7e", "#2a6f6a", "#1b3a4b"]):
    cax.add_patch(Rectangle((i, 0), 1, 1, color=col, lw=0))
cax.set_xlim(0, 6); cax.set_ylim(0, 1); cax.set_yticks([])
cax.set_xticks(np.arange(1, 6))
cax.set_xticklabels(["0.2", "0.25", "0.3", "0.35", "0.4"], fontsize=5.0)
for sp in cax.spines.values():
    sp.set_visible(False)
cax.set_xlabel("Gridded CUE (Tao product)", fontsize=6.0, labelpad=1)

ax = fig.add_axes([0.08, 0.08, 0.38, 0.34])
y_ph, y_fung = pts["yu_ph"], pts["yu_fung"]
ok = np.isfinite(y_ph) & np.isfinite(y_fung)
ax.hexbin(y_ph[ok], y_fung[ok], gridsize=40, cmap="cividis", mincnt=1, linewidths=0, rasterized=True)
sl = stats.linregress(y_ph[ok], y_fung[ok])
xs = np.linspace(np.nanpercentile(y_ph[ok], 2), np.nanpercentile(y_ph[ok], 98), 40)
ax.plot(xs, sl.intercept + sl.slope * xs, color=OBS_BLUE, lw=1.2)
ax.set_xlabel("pH (10′ at site)"); ax.set_ylabel("Fungal proportion")
# move the count/OLS box into the upper-right gap (pH 7.5–8.5, fungal 0.50–0.60)
ax.set_ylim(ax.get_ylim()[0], max(ax.get_ylim()[1], 0.66))
ax.text(8.45, 0.655, f"n={int(ok.sum()):,}\nOLS {sl.slope:+.4f} pH$^{{-1}}$",
        ha="right", va="top", fontsize=5.5,
        color="white", bbox=dict(fc="#222", ec="none", alpha=0.75, pad=2), zorder=6)
letter(ax, "b", x=-0.08, y=1.05)

ax = fig.add_axes([0.58, 0.08, 0.36, 0.34])
m_ph, m_mbc = pts["mb_ph"], pts["mb_mbc"]
ok = np.isfinite(m_ph) & np.isfinite(m_mbc) & (m_mbc > 0)
ax.scatter(m_ph[ok], np.log10(m_mbc[ok]), s=12, c=OBS_BLUE, edgecolors="white",
           linewidths=0.2, alpha=0.8)
sl = stats.linregress(m_ph[ok], np.log10(m_mbc[ok]))
xs = np.linspace(np.nanpercentile(m_ph[ok], 2), np.nanpercentile(m_ph[ok], 98), 40)
ax.plot(xs, sl.intercept + sl.slope * xs, color=OBS_BLUE, lw=1.3)
ax.set_xlabel("pH (10′ at site)"); ax.set_ylabel(r"log$_{10}$ MBC")
ax.text(0.03, 0.97, f"n={int(ok.sum())}\nOLS {sl.slope:+.3f} pH$^{{-1}}$",
        transform=ax.transAxes, va="top", fontsize=5.5,
        bbox=dict(fc="white", ec="none", alpha=0.8, pad=2))
letter(ax, "c", x=-0.08, y=1.05)
save(fig, "FigS01_microbial_sites_traits")

# S2 HGB + MAOC
fig = plt.figure(figsize=(7.4, 3.6))
ax = fig.add_axes([0.08, 0.16, 0.38, 0.72])
hg = cd["CUE"]["cropland"]["hgb_partial"]
ax.plot(hg["grid_pH"], hg["pred"], color=TEAL, lw=1.6)
ax.axhline(0, color="#aaa", lw=0.4, ls="--")
ax.axvline(0, color="none")
ax.set_xlabel("pH"); ax.set_ylabel("HGB partial CUE response")
ax.set_xlim(3.5, 8.5)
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
ax.set_xlabel("ΔCUE (mid prior)"); ax.set_ylabel("Baseline ensemble ΔMAOC")
ax.text(0.03, 0.97, f"Spearman ρ = {rho:.2f}", transform=ax.transAxes, va="top", fontsize=6)
letter(ax, "b", x=-0.08, y=1.05)
save(fig, "FigS02_HGB_MAOC")

# S3: four topsoil (0–30 cm) signed bars, all downward (negative = carbon loss)
fig = plt.figure(figsize=(7.0, 3.6))
ax = fig.add_axes([0.12, 0.22, 0.80, 0.66])
# locked signed 0–30 cm magnitudes (negative = net carbon loss)
# (do not reuse names of the global 10′ map arrays: chem, micl, ...)
s3_mic = h["microbial_dSOC_0_30_Pg_central"]          # −2.05
s3_chem_loss = h["chemical_SIC_loss_0_30_Pg"]         # +0.89 as a positive loss
s3_chem = -abs(s3_chem_loss)                          # plot downward with the others
s3_maoc = h.get("parent_dMAOC_Pg", -4.04)
s3_poc = h.get("parent_dPOC_Pg", -1.51)
# if MAOC/POC were stored as positive losses, force the signed (negative) convention
if s3_maoc > 0:
    s3_maoc = -s3_maoc
if s3_poc > 0:
    s3_poc = -s3_poc
items = [
    ("Headline mic\nΔSOC", s3_mic, LOSS),
    ("Headline chem\nΔSIC", s3_chem, CORAL),
    ("Baseline\nΔMAOC", s3_maoc, LOSS),
    ("Baseline\nΔPOC", s3_poc, LOSS),
]
vals = [v for _, v, _ in items]
ax.bar(range(len(items)), vals, color=[c for _, _, c in items],
       edgecolor=INK, lw=0.35, width=0.64, zorder=2)
# 10-fold SIC-model whiskers on the chemical bar, also signed downward
u030 = CHEM_FOLD["dual_hit_unrounded"]["585"]["0_30"]
# published interval 0.87–0.92 as positive loss → signed −0.92 to −0.87
chem_lo, chem_hi = -u030["high"], -u030["low"]  # high loss = more negative
ax.errorbar([1], [s3_chem],
            yerr=[[s3_chem - chem_lo], [chem_hi - s3_chem]],
            fmt="none", ecolor="#4a1f18", capsize=3.0, lw=1.05, capthick=1.05, zorder=5)
ax.axhline(0, color=INK, lw=0.7, zorder=1)
ax.set_xticks(range(len(items))); ax.set_xticklabels([lb for lb, _, _ in items], fontsize=6.2)
ax.set_ylabel("ΔC (Pg C; negative = carbon loss)")
ymin = min(vals + [chem_lo]) - 1.05
ax.set_ylim(ymin, 0.55)
for i, (_, v, _) in enumerate(items):
    # keep numerals clearly below bars (and below the tight chemical whiskers)
    y = (chem_lo - 0.48) if i == 1 else (v - 0.22)
    ax.text(i, y, f"{v:+.2f}", ha="center", va="top", fontsize=5.6, zorder=6,
            bbox=dict(fc="white", ec="none", alpha=0.9, pad=0.15))
fig.text(0.12, 0.015,
         "All bars are 0–30 cm and point downward (negative = carbon loss). "
         "Chemical whiskers: 10-fold SIC-model spread (−0.92 to −0.87 Pg C; ΔpH slope held fixed).\n"
         "Baseline ΔMAOC/ΔPOC are mixed climate+edaphic terms, not nitrogen-only attribution.",
         fontsize=5.0, color=SLATE, ha="left", va="bottom")
letter(ax, "a", x=-0.08, y=1.08)
save(fig, "FigS03_fraction_ledger")

# S4 rewritten: literature direction of necromass vs pH (no HTTP / no invented Pg)
fig = plt.figure(figsize=(7.2, 3.6))
ax = fig.add_axes([0.10, 0.16, 0.36, 0.72])
# Fu 2025 reported topsoil stocks (Pg C) — literature context only
labs = ["FNC", "BNC", "LPC"]
# published ranges and mid from Fu et al. 2025 GCB (notes/fu2025_necromass_lit_sensitivity.md)
mids = [211, 71, 168]
los = [156, 59, 151]
his = [270, 88, 186]
x = np.arange(3)
ax.bar(x, mids, color=["#2a6f6a", "#5b9a8c", "#d4a373"], edgecolor=INK, lw=0.35, width=0.62)
ax.errorbar(x, mids, yerr=[np.array(mids) - np.array(los), np.array(his) - np.array(mids)],
            fmt="none", ecolor=INK, capsize=3, lw=0.8)
ax.set_xticks(x); ax.set_xticklabels(labs, fontsize=7)
ax.set_ylabel("Reported topsoil stock (Pg C)")
ax.set_title("Fu et al. (2025) stocks", fontsize=7, pad=3, color=SLATE)
for i, (v, hi) in enumerate(zip(mids, his)):
    ax.text(i, hi + 8, f"{v}", ha="center", va="bottom", fontsize=6)
ax.set_ylim(0, 300)
letter(ax, "a", x=-0.12, y=1.08)

ax = fig.add_axes([0.56, 0.16, 0.40, 0.72])
# spatial association: lower pH ↔ higher necromass  →  acidification would not supply a loss path
ax.set_xlim(0, 10); ax.set_ylim(0, 10); ax.axis("off")
ax.set_title("Spatial pH association (Fu et al.)", fontsize=7, pad=3, color=SLATE)
# arrow: lower pH → higher FNC/BNC/LPC
ax.annotate("", xy=(8.2, 6.6), xytext=(1.8, 6.6),
            arrowprops=dict(arrowstyle="->", color=TEAL, lw=1.6))
ax.text(5, 7.3, "lower soil pH", ha="center", fontsize=6.5, color=INK)
ax.text(5, 5.7, "higher FNC, BNC and LPC contents", ha="center", fontsize=6.3, color=TEAL)
ax.text(0.5, 3.6,
        "The published spatial association is opposite\n"
        "a necromass-loss pathway under acidification.\n"
        "No harmonized global necromass raster was\n"
        "publicly accessible at the required spatial\n"
        "alignment, so necromass is excluded from the\n"
        "quantitative ledger. No necromass Pg is invented.",
        fontsize=5.6, color=SLATE, va="top")
letter(ax, "b", x=-0.08, y=1.08)
save(fig, "FigS04_necromass_direction")
# keep legacy filename used by the Word builder
import shutil
shutil.copy2(FIG / "FigS04_necromass_direction.png", FIG / "FigS04_necromass_gap.png")
shutil.copy2(FIG / "FigS04_necromass_direction.pdf", FIG / "FigS04_necromass_gap.pdf")

# S5 country top15, stacked, locked India/China colours
fig = plt.figure(figsize=(7.0, 6.2))
ax = fig.add_axes([0.22, 0.08, 0.68, 0.86])
top15 = CT["top15_dual"]
names = [r["name"] for r in top15][::-1]
chem_b = [r["chem_loss_Pg"] for r in top15][::-1]
mic_b = [r["mic_loss_Pg"] for r in top15][::-1]
areas = [r["area_Mkm2"] for r in top15][::-1]
isos = [r["iso"] for r in top15][::-1]
yy = np.arange(len(names))
ax.barh(yy, mic_b, color=TEAL, edgecolor=INK, lw=0.25, height=0.68, label="Microbial SOC")
ax.barh(yy, chem_b, left=mic_b, color=CORAL, edgecolor=INK, lw=0.25, height=0.68, label="Chemical SIC")
ax.set_yticks(yy); ax.set_yticklabels(names, fontsize=6.5)
for tick, code in zip(ax.get_yticklabels(), isos):
    if code == "IND":
        tick.set_color(INDIA_C); tick.set_fontweight("bold")
    elif code == "CHN":
        tick.set_color(CHINA_C); tick.set_fontweight("bold")
ax.set_xlabel("Carbon loss (Pg C)")
ax.legend(fontsize=6, loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
xmax = max(m + c for m, c in zip(mic_b, chem_b)) * 1.42
ax.set_xlim(0, xmax)
for y, a, c, m in zip(yy, areas, chem_b, mic_b):
    ax.text(m + c + 0.012, y, f"{a:.2f} Mkm²", va="center", fontsize=5.0, color=SLATE)
letter(ax, "a", x=-0.18, y=1.01)
save(fig, "FigS05_country_top15")

# S6 hexbin chem vs mic; India / China means use locked colours
fig = plt.figure(figsize=(5.8, 5.0))
ax = fig.add_axes([0.14, 0.12, 0.72, 0.78])
ok = dual & np.isfinite(micl) & np.isfinite(chem) & (micl > 0) & (chem > 0)
idx = np.where(ok)[0]
if len(idx) > 40000:
    idx = rng.choice(idx, 40000, replace=False)
hb = ax.hexbin(chem[idx], micl[idx], gridsize=40, cmap="magma", mincnt=1,
               linewidths=0, rasterized=True, bins="log")
boxes = {
    "IN": ([68, 90], [8, 35], "India", "o", INDIA_C),
    "NC": ([110, 122], [32, 41], "N. China", "s", CHINA_C),
    "EU": ([-10, 40], [36, 60], "Europe", "^", SLATE),
}
for key, (lonb, latb, lab, mk, col) in boxes.items():
    sel = ok & (lon >= lonb[0]) & (lon <= lonb[1]) & (lat >= latb[0]) & (lat <= latb[1])
    if sel.sum() < 20:
        continue
    ax.scatter(np.nanmean(chem[sel]), np.nanmean(micl[sel]), s=70, marker=mk,
               facecolors="white", edgecolors=col, linewidths=1.4, zorder=6, label=lab)
ax.set_xlabel("Chemical SIC loss (Mg C ha⁻¹)")
ax.set_ylabel("Microbial SOC loss (Mg C ha⁻¹)")
ax.legend(fontsize=6, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "a", x=-0.10, y=1.02)
cax = fig.add_axes([0.88, 0.12, 0.025, 0.78])
plt.colorbar(hb, cax=cax, label="log₁₀ count")
save(fig, "FigS06_chem_mic_hexbin")

# S7: unique N-intensity splits of India/China dual-hit grid slopes (not in Figs. 3 or 5)
fig = plt.figure(figsize=(7.2, 3.8))
ax = fig.add_axes([0.16, 0.14, 0.34, 0.72])
ind_rows = []
for k, lb in [
    ("ISO_IND_dualhit_Nin_ge_med_pH_CUE", "High fertilizer N"),
    ("ISO_IND_dualhit_Nin_lt_med_pH_CUE", "Low fertilizer N"),
]:
    r = EXP["grid_regional_diagnostics"].get(k)
    if isinstance(r, dict) and r.get("slope") is not None:
        ind_rows.append((lb, r["slope"], r.get("ci95"), False))
forest_panel(ax, ind_rows, show_xlabel=True, xlim=(-0.05, 0.045))
ax.set_title("India (ISO ADM0)", fontsize=6.6, pad=3, color=INDIA_C, fontweight="bold")
letter(ax, "a", x=-0.22, y=1.10)

ax = fig.add_axes([0.62, 0.14, 0.34, 0.72])
chn_rows = []
for k, lb in [
    ("ISO_CHN_dualhit_Nin_ge_med_pH_CUE", "High fertilizer N"),
    ("ISO_CHN_dualhit_Nin_lt_med_pH_CUE", "Low fertilizer N"),
]:
    r = EXP["grid_regional_diagnostics"].get(k)
    if isinstance(r, dict) and r.get("slope") is not None:
        chn_rows.append((lb, r["slope"], r.get("ci95"), False))
forest_panel(ax, chn_rows, show_xlabel=True, xlim=(-0.05, 0.045))
ax.set_title("China (ISO ADM0)", fontsize=6.6, pad=3, color=CHINA_C, fontweight="bold")
letter(ax, "b", x=-0.22, y=1.10)
save(fig, "FigS07_regional_counterfactual")

# S8: top-5 country check + 3×3 sensitivity matrices for SSP1-2.6 / 2-4.5 / 3-7.0
# (SSP5-8.5 matrix remains in main Fig. 3d)
def _sens_matrix(ax, ssp_key, title):
    g = NUM["by_SSP"][ssp_key]["sensitivity_grid"]
    mat = np.zeros((3, 3))
    for i, s in enumerate(slopes):
        for j, e in enumerate(epss):
            mat[i, j] = g[key_map[(s, e)]]["headline_microbial_dSOC_Pg"]
    cmap_loss = LinearSegmentedColormap.from_list("loss2", ["#4a1f18", "#c45c48", "#f4e6d8"])
    im = ax.imshow(mat, cmap=cmap_loss, aspect="auto", vmin=-5.5, vmax=0)
    for i in range(3):
        for j in range(3):
            ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center", fontsize=6.2,
                    color="white" if mat[i, j] < -2.5 else INK)
    ax.set_xticks(range(3)); ax.set_xticklabels(["ε=0.5", "ε≈1.0", "ε=1.5"], fontsize=5.2)
    ax.set_yticks(range(3)); ax.set_yticklabels(["0.015", "0.03", "0.05"], fontsize=5.2)
    ax.set_ylabel("Malik slope", fontsize=5.6)
    ax.set_title(title, fontsize=6.4, pad=2, color=SLATE)
    return im

fig = plt.figure(figsize=(7.4, 6.2))
gs8 = GridSpec(2, 2, figure=fig, left=0.12, right=0.98, top=0.94, bottom=0.08,
               hspace=0.32, wspace=0.28)
ax = fig.add_subplot(gs8[0, 0])
# Unit-area intensity among the existing top-15 combined-loss countries (Fig. S5 set).
# Intensity (Mg C ha⁻¹) = Pg C / Mkm² × 10. Ranked by combined intensity; top 10 shown.
rows = []
for r in CT["top15_dual"]:
    area_m = r["area_Mkm2"]
    if area_m <= 0:
        continue
    rows.append({
        "name": r["name"], "iso": r["iso"],
        "chem": r["chem_loss_Pg"] / area_m * 10.0,
        "mic": r["mic_loss_Pg"] / area_m * 10.0,
        "tot": r["total_loss_Pg"] / area_m * 10.0,
    })
rows = sorted(rows, key=lambda d: d["tot"], reverse=True)[:10]
names = [r["name"] for r in rows][::-1]
chem_i = [r["chem"] for r in rows][::-1]
mic_i = [r["mic"] for r in rows][::-1]
isos = [r["iso"] for r in rows][::-1]
yy = np.arange(len(names))
ax.barh(yy, mic_i, color=TEAL, edgecolor=INK, lw=0.25, height=0.65, label="Microbial SOC")
ax.barh(yy, chem_i, left=mic_i, color=CORAL, edgecolor=INK, lw=0.25, height=0.65, label="Chemical SIC")
ax.set_yticks(yy); ax.set_yticklabels(names, fontsize=6.2)
for tick, code in zip(ax.get_yticklabels(), isos):
    if code == "IND":
        tick.set_color(INDIA_C); tick.set_fontweight("bold")
    elif code == "CHN":
        tick.set_color(CHINA_C); tick.set_fontweight("bold")
xmax = max(c + m for c, m in zip(chem_i, mic_i)) * 1.28
ax.set_xlim(0, xmax)
for y, c, m in zip(yy, chem_i, mic_i):
    ax.text(c + m + 0.15, y, f"{c+m:.2f}", va="center", fontsize=5.0, color=SLATE)
ax.set_xlabel("Dual-hit intensity (Mg C ha⁻¹), SSP5-8.5")
ax.legend(fontsize=4.8, loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "a", x=-0.18, y=1.05)

im = _sens_matrix(fig.add_subplot(gs8[0, 1]), "126", "SSP1-2.6")
letter(fig.axes[-1], "b", x=-0.14, y=1.08)
im = _sens_matrix(fig.add_subplot(gs8[1, 0]), "245", "SSP2-4.5")
letter(fig.axes[-1], "c", x=-0.14, y=1.08)
im = _sens_matrix(fig.add_subplot(gs8[1, 1]), "370", "SSP3-7.0")
letter(fig.axes[-1], "d", x=-0.14, y=1.08)
save(fig, "FigS08_gap_fill_sensitivity")


# Panel-check crops for overlap inspection
from PIL import Image
CHK = FIG / "_panel_checks"
CHK.mkdir(parents=True, exist_ok=True)

def _crop(src_stem, dest, box):
    im = Image.open(FIG / f"{src_stem}.png")
    im.crop(box).save(CHK / dest)

# Approximate crops in px at 300 dpi from known figure sizes
# Fig1: 7.6 x 5.4 in -> 2280 x 1620
_crop("Fig1_observation_foundation", "Fig1c_crop.png", (0, 820, 1140, 1620))
_crop("Fig1_observation_foundation", "Fig1d_crop.png", (1140, 820, 2280, 1620))
_crop("Fig1_observation_foundation", "Fig1_full.png", (0, 0, 2280, 1620))
# Fig2: 7.6 x 7.0 in -> 2280 x 2100
_crop("Fig2_global_dualhit", "Fig2a_crop.png", (0, 0, 1140, 700))
_crop("Fig2_global_dualhit", "Fig2ef_crop.png", (0, 1400, 2280, 2100))
_crop("Fig2_global_dualhit", "Fig2_full.png", (0, 0, 2280, 2100))
# Fig3: 7.5 x 8.6 in -> 2250 x 2580
_crop("Fig3_path_weights", "Fig3e_crop.png", (1120, 1100, 2250, 2000))
_crop("Fig3_path_weights", "Fig3c_crop.png", (1120, 80, 2250, 1100))
_crop("Fig3_path_weights", "Fig3_full.png", (0, 0, 2250, 2580))
# Fig4: 7.4 x 6.8 in -> 2220 x 2040
_crop("Fig4_countries_budgets", "Fig4b_crop.png", (1180, 0, 2220, 1020))
_crop("Fig4_countries_budgets", "Fig4_full.png", (0, 0, 2220, 2040))
# Fig5: 7.4 x 7.9 in -> 2220 x 2370
_crop("Fig5_robustness", "Fig5a_crop.png", (0, 0, 2220, 800))
_crop("Fig5_robustness", "Fig5_full.png", (0, 0, 2220, 2370))
# SI
_crop("FigS01_microbial_sites_traits", "FigS1b_crop.png", (0, 1100, 1200, 2100))
_crop("FigS01_microbial_sites_traits", "FigS1_full.png", (0, 0, 2220, 2100))
_crop("FigS03_fraction_ledger", "FigS3_full.png", (0, 0, 2100, 1080))
_crop("FigS08_gap_fill_sensitivity", "FigS8a_crop.png", (0, 0, 1110, 930))
_crop("FigS08_gap_fill_sensitivity", "FigS8_full.png", (0, 0, 2220, 1860))
print("panel-check crops →", CHK)

print("Finished v21 polish figures →", FIG)

