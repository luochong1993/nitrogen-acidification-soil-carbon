#!/usr/bin/env python3
"""v23 two-pathway figures (no dual-hit framing; countries, climate bands, grid slopes and Fig. 3b on the
acidifying-cropland mask, see 45_v22_headline_mask_numbers.py). Derived from 43_v22_figures.py.
 (corrected basis: eq.3 N-driven ΔpH, microbial × f_crop). Adapted from 39_v21.\n\n(legacy notes below refer to v21 panel history)

Start from the v20 polish figures. Targeted changes only (pure 0–30 cm framework):
  Fig. 1c,d — move pH=7 label right of the dashed line; add median-floor note;
              shift n/r annotation to ~pH 4.3.
  Fig. 2a   — ΔpH colour ramp Sequential PuRd (not the brown SIC-loss ramp).
  Fig. 3e   — lower y-limit to -6.5; drop the -4.10 label to clear tick marks.
  Fig. 4b   — replace the 0–200 cm bar with three 0–30 cm stacked groups
              (all acidifying vs v21 partition, replaced in v22 by pH classes).
  Fig. 5a   — academic y-axis labels (no code-style 'Crop fr' / 'Nin').
  Fig. S1b  — move OLS box to the upper-right gap.
  Fig. S3   — drop the 0–200 cm bar; four downward (negative = loss) 0–30 cm bars.
  Fig. S8a  — unit-area combined-loss intensity (Mg C ha⁻¹) among top combined-loss countries.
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
FIG = ROOT / "figs" / "v24"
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
# Combined intensity (Fig. 2e,f): single-hue light grey → deep purple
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

NUM3 = json.loads((OUT / "numbers_v03.json").read_text())   # unchanged covariate diagnostics (cd) only
N22 = json.loads((ROOT / "numbers_v24.json").read_text())
EXP = json.loads((OUT / "experiment_results_v09.json").read_text())  # Tao/Yu/Patoine site strata (mask-independent)
GAP = json.loads((OUT / "gap_fill_results_v10.json").read_text())    # HGB/leave-one-covariate point estimates (mask-independent)
mask = np.load(SG / "out/v4/mask.npy")
H, W = mask.shape
maps = np.load(OUT / "v22" / "maps_v22_ssp585.npz")
geo = np.load(ROOT / "data_aligned/cell_geo_meta.npz")
pts = np.load(OUT / "points_v08_bundle.npz")
cd = NUM3["covariate_diagnostics_v03"]
R = N22["by_SSP"]; R5 = R["585"]
HM = N22["headline_mask_v22"]
for _s in ("126", "245", "370", "585"):
    R[_s]["countries_top15"] = HM[_s]["countries_top15"]
    for _c in ("CHN", "IND"):
        R[_s][f"country_{_c}"] = HM[_s]["by_iso"][_c]
R5["climate_x_top2"] = HM["585"]["climate_x_top2"]
SSPs = ["126", "245", "370", "585"]
SSP_LBL = {"126": "SSP1-2.6", "245": "SSP2-4.5", "370": "SSP3-7.0", "585": "SSP5-8.5"}

cue = maps["cue"].astype(np.float64)
ph = maps["ph"].astype(np.float64)
dph = maps["dph"].astype(np.float64)
fr = np.clip(maps["fr"].astype(np.float64), 0, 1)
crop = maps["crop"].astype(bool)
alk = maps["alk"].astype(bool)
dsoc = maps["dsoc_mic"].astype(np.float64)            # per cell ha (cropland-weighted)
micl = np.where(np.isfinite(dsoc), -dsoc, np.nan)      # loss > 0, per cell ha
chem = maps["chem_sic_loss_0_30"].astype(np.float64)   # per cell ha (cropland-weighted)
safe_fr = np.where(fr > 0, fr, np.nan)
chem_i = chem / safe_fr                                # Mg C per cropland ha
mic_i = micl / safe_fr
hl = maps["headline"].astype(bool)
dMA = maps["dMA"].astype(np.float64)
dPO = maps["dPO"].astype(np.float64)
area = maps["area"].astype(np.float64)
lat = geo["lat"]; lon = geo["lon"]
rng = np.random.default_rng(42)

# Fig. 2e,f insets (v22): South Asia (Indus–Ganges) and North China Plain
SASIA_EXT = [64, 92, 18, 36]
NCP_EXT = [104, 124, 26, 42]
SIC_DISPLAY_FLOOR = 1e-3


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
    for ext, lab in ((SASIA_EXT, "e"), (NCP_EXT, "f")):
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
    """Fig. 4c: teal for microbial loss (negative ΔSOC), slate blue for gain."""
    return TEAL if v < 0 else GAIN_SLATE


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


# c: pH class boxplots + % SIC>0 per class above boxes (reviewer fix)
ax = fig.add_subplot(gs[1, 0])
bins_ph = [3.5, 5, 6, 7, 8, 9.5]
labs = ["<5", "5–6", "6–7", "7–8", "≥8"]
data, ns, pct = [], [], []
ok = np.isfinite(w_ph) & np.isfinite(w_sic) & (w_sic >= 0)
for i in range(len(bins_ph) - 1):
    sel = ok & (w_ph >= bins_ph[i]) & (w_ph < bins_ph[i + 1])
    data.append(w_sic[sel]); ns.append(int(sel.sum())); pct.append(100.0 * float((w_sic[sel] > 0).mean()) if sel.any() else np.nan)
bp = ax.boxplot([np.log10(v.clip(SIC_DISPLAY_FLOOR)) for v in data],
                positions=np.arange(1, 6), patch_artist=True, showfliers=False,
                medianprops=dict(color=INK, lw=0.9), boxprops=dict(lw=0.5, edgecolor=INK),
                whiskerprops=dict(color=INK, lw=0.5), capprops=dict(color=INK, lw=0.5), widths=0.58)
for patch, c in zip(bp["boxes"], ["#b7d0c8", "#5b9a8c", "#d4a373", "#c45c48", "#8b3a2a"]):
    patch.set_facecolor(c); patch.set_alpha(0.9)
ax.axvline(3.5, color=INK, lw=0.8, ls="--", zorder=0)
ax.axhline(np.log10(SIC_DISPLAY_FLOOR), color=SLATE, lw=0.8, ls="--", zorder=0)
ax.set_xticks(range(1, 6))
ax.set_xticklabels([f"{lb}\nn={n:,}" for lb, n in zip(labs, ns)], fontsize=5.0)
ax.set_ylabel(r"log$_{10}$ SIC (0–30 cm)"); ax.set_xlabel("Soil pH class")
ytop = 3.05
ax.set_ylim(-3.35, ytop)
for i, p_ in enumerate(pct):
    ax.text(i + 1, ytop - 0.08, f"{p_:.0f}%", ha="center", va="top", fontsize=5.6, color=INK, fontweight="bold")
ax.text(0.5, ytop - 0.55, "SIC > 0:", ha="left", va="top", fontsize=5.0, color=SLATE)
ax.text(3.58, -2.55, "pH = 7", fontsize=5.2, color=INK, va="bottom", ha="left")
ax.text(5.35, np.log10(SIC_DISPLAY_FLOOR) + 0.12, "display floor", fontsize=5.0, color=SLATE, ha="right", va="bottom")
letter(ax, "c", x=-0.08, y=1.04)
FIG1C_PCT = dict(zip(labs, pct))

# d: Tao OLS + 95% CI + Malik prior; anchor text moved to lower-left, legend upper-right
ax = fig.add_subplot(gs[1, 1])
t_ph, t_cue = pts["tao_ph"], pts["tao_cue"]
ok = np.isfinite(t_ph) & np.isfinite(t_cue)
ax.scatter(t_ph[ok], t_cue[ok], s=14, c=OBS_BLUE, edgecolors="white", linewidths=0.25, alpha=0.85, zorder=3)
xs = np.linspace(np.nanpercentile(t_ph[ok], 2), np.nanpercentile(t_ph[ok], 98), 80)
sl, yhat, lo, hi = ols_ci(t_ph[ok], t_cue[ok], xs)
ax.fill_between(xs, lo, hi, color=OBS_BLUE, alpha=0.18, zorder=2, linewidth=0)
ax.plot(xs, yhat, color=OBS_BLUE, lw=1.55, zorder=4, label=f"Tao OLS ({sl.slope:+.3f} pH$^{{-1}}$)")
mean_ph = float(np.mean(t_ph[ok])); mean_cue = float(np.mean(t_cue[ok]))
ax.plot(xs, mean_cue + 0.03 * (xs - mean_ph), color=PRIOR_RED, lw=1.4, ls="--", zorder=4, label="Malik prior (+0.03)")
ax.scatter([mean_ph], [mean_cue], s=28, facecolors="white", edgecolors=PRIOR_RED, linewidths=1.0, zorder=5)
ax.legend(fontsize=5.0, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
ax.set_xlabel("Site pH"); ax.set_ylabel("Site CUE")
yl = ax.get_ylim(); ax.set_ylim(yl[0] - 0.06 * (yl[1] - yl[0]), yl[1])
ax.set_ylim(ax.get_ylim()[0], 0.98)
ax.text(0.24, 0.975, f"n={int(ok.sum())}, r={sl.rvalue:.2f}\nanchor (mean pH, mean CUE)\n= ({mean_ph:.2f}, {mean_cue:.3f})",
        transform=ax.transAxes, fontsize=4.9, color="#333", va="top", ha="left",
        bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.0), zorder=6)
letter(ax, "d", x=-0.08, y=1.04)
save(fig, "Fig1_observation_foundation")

# =============================================================================
# Fig. 2 — corrected global maps (per cropland ha), bivariate a–f
# =============================================================================
fig = plt.figure(figsize=(7.6, 7.0))
gs = GridSpec(3, 2, figure=fig, height_ratios=[1, 1, 1], width_ratios=[1, 1],
              hspace=0.10, wspace=0.08, left=0.02, right=0.98, top=0.98, bottom=0.04)
ALK_COL = "#b9c7d6"
DPH_BINS = [-1.2, -0.4, -0.2, -0.1, 0.0]
ax = add_map(fig, gs[0, 0])
classed(ax, np.where(crop & alk, 1.0, np.nan), [0.5, 1.5], [ALK_COL])
classed(ax, np.where(hl, dph, np.nan), DPH_BINS, PURD_DPH)
add_boxes(ax); letter(ax, "a")
ax.text(0.01, 0.17, "N-driven ΔpH 2020–2050 (eq. 3), cropland\nblue-grey: ΔpH > 0 (low N input)", transform=ax.transAxes, fontsize=5.3,
        bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.1))
discrete_cbar_inset(ax, PURD_DPH, DPH_BINS, "ΔpH")

CHEM_BINS = [0, 0.1, 0.5, 2, 5, 15, 60]
MIC_BINS = [0, 0.1, 0.25, 0.5, 1, 2.5, 8]
ax = add_map(fig, gs[0, 1])
classed(ax, np.where(hl, chem_i, np.nan), CHEM_BINS, CHEM_COLS); add_boxes(ax); letter(ax, "b")
ax.text(0.01, 0.16, "Chemical SIC loss 0–30 cm", transform=ax.transAxes, fontsize=5.7, bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.1))
discrete_cbar_inset(ax, CHEM_COLS, CHEM_BINS, "Mg C per cropland ha")
ax = add_map(fig, gs[1, 0])
classed(ax, np.where(hl, mic_i, np.nan), MIC_BINS, MIC_COLS); add_boxes(ax); letter(ax, "c")
ax.text(0.01, 0.16, "Microbial SOC loss 0–30 cm (mid prior)", transform=ax.transAxes, fontsize=5.7, bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.1))
discrete_cbar_inset(ax, MIC_COLS, MIC_BINS, "Mg C per cropland ha")

ax = add_map(fig, gs[1, 1])
sel = hl & np.isfinite(chem_i) & np.isfinite(mic_i)
qx = np.nanquantile(chem_i[sel], [1 / 3, 2 / 3]); qy = np.nanquantile(mic_i[sel], [1 / 3, 2 / 3])
bi = np.full(len(chem), np.nan); bi[sel] = np.digitize(mic_i[sel], qy) * 3 + np.digitize(chem_i[sel], qx)
bi_cols = [BIVAR[y][x] for y in range(3) for x in range(3)]
classed(ax, bi, list(np.arange(-0.5, 9.5, 1.0)), bi_cols); add_boxes(ax); letter(ax, "d")
def bivar_legend(ax, w="28%", h="28%", qx=qx, qy=qy):
    leg = inset_axes(ax, width=w, height=h, loc="lower left", borderpad=0.35); leg.set_facecolor("white")
    for y in range(3):
        for x in range(3):
            leg.add_patch(Rectangle((x, y), 1, 1, color=BIVAR[y][x], lw=0.25, ec=INK))
    leg.set_xlim(0, 3); leg.set_ylim(0, 3)
    xt = [f"L\n<{qx[0]:.2f}", f"M\n{qx[0]:.2f}–{qx[1]:.2f}", f"H\n>{qx[1]:.2f}"]
    yt = [f"L\n<{qy[0]:.2f}", f"M\n{qy[0]:.2f}–{qy[1]:.2f}", f"H\n>{qy[1]:.2f}"]
    leg.set_xticks([0.5, 1.5, 2.5]); leg.set_yticks([0.5, 1.5, 2.5])
    leg.set_xticklabels(xt, fontsize=3.3); leg.set_yticklabels(yt, fontsize=3.3)
    leg.set_xlabel("Chem. (Mg C ha$^{{-1}}$)", fontsize=4.0, labelpad=0.2)
    leg.set_ylabel("Mic. (Mg C ha$^{{-1}}$)", fontsize=4.0, labelpad=0.0)
    leg.tick_params(length=0, pad=0.4)
    for sp in leg.spines.values(): sp.set_linewidth(0.4)
bivar_legend(ax)

# e, f: dominant-pathway hue (chemical reddish-brown vs microbial teal) × total-loss lightness
I = np.where(sel, chem_i + mic_i, np.nan)
chem_dom = sel & (chem_i >= mic_i)
mic_dom = sel & (chem_i < mic_i)
I_BINS = [0, 0.5, 1.5, 3, 6, 15, 80]
CHEM_DOM_COLS = ["#f3e0d6", "#e6b89a", "#d4896a", "#c45c48", "#8f3b2c", "#5c2418"]
MIC_DOM_COLS = ["#d9ece8", "#a8d0c8", "#6eaba3", "#2a6f6a", "#1a4d4a", "#0d2f2d"]
dom = np.full(len(chem), np.nan)
dom[chem_dom] = np.digitize(I[chem_dom], I_BINS[1:-1])          # 0..5
dom[mic_dom] = np.digitize(I[mic_dom], I_BINS[1:-1]) + 6        # 6..11
DOM_COLS = CHEM_DOM_COLS + MIC_DOM_COLS
for k, (ext, lab, nm_) in enumerate(((SASIA_EXT, "e", "Indus–Ganges"), (NCP_EXT, "f", "North China Plain"))):
    ax = fig.add_subplot(gs[2, k], projection=ccrs.PlateCarree()); mapax_on(ax, ext)
    classed(ax, dom, list(np.arange(-0.5, 12.5, 1.0)), DOM_COLS)
    ax.add_feature(cfeat.BORDERS.with_scale("50m"), edgecolor="#6b7280", linewidth=0.3, zorder=3)
    letter(ax, lab)
    ax.text(0.03, 0.10, nm_, transform=ax.transAxes, fontsize=6.3, fontweight="bold", color=INK,
            bbox=dict(fc="white", ec="none", alpha=0.88, pad=1.0))
    if k == 0:
        # two-column intensity legend
        leg = fig.add_axes([0.39, -0.07, 0.22, 0.08]); leg.set_zorder(20)
        leg.set_facecolor("white")
        for i, (colc, colm) in enumerate(zip(CHEM_DOM_COLS, MIC_DOM_COLS)):
            leg.add_patch(Rectangle((i, 1), 1, 1, color=colc, lw=0.2, ec=INK))
            leg.add_patch(Rectangle((i, 0), 1, 1, color=colm, lw=0.2, ec=INK))
        leg.set_xlim(0, 6); leg.set_ylim(0, 2)
        leg.set_yticks([0.5, 1.5]); leg.set_yticklabels(["Microbial", "Chemical"], fontsize=4.1)
        mid = [f"{I_BINS[i]:g}–{I_BINS[i+1]:g}" for i in range(6)]
        leg.set_xticks(np.arange(6)+0.5); leg.set_xticklabels(mid, fontsize=4.0)
        leg.set_title("Combined loss (Mg C ha$^{-1}$)", fontsize=4.6, pad=6, bbox=dict(fc="white", ec="none"))
        leg.tick_params(length=0, pad=0.4)
        for sp in leg.spines.values(): sp.set_linewidth(0.4)
save(fig, "Fig2_global_pathways")
FIG2_TERTILES = dict(chem=list(map(float, qx)), mic=list(map(float, qy)))
FIG2_INTENSITY_BINS = I_BINS

# =============================================================================
# Fig. 3 (was Fig. 4) — national and scenario budgets
# =============================================================================
fig = plt.figure(figsize=(7.4, 6.8))
gs = GridSpec(2, 2, figure=fig, height_ratios=[1, 1], width_ratios=[1.15, 0.85],
              hspace=0.32, wspace=0.30, left=0.16, right=0.98, top=0.96, bottom=0.08)
top10 = R5["countries_top15"][:10]; TOP2 = [r["iso"] for r in R5["countries_top15"][:2]]
ax = fig.add_subplot(gs[0, 0])
names = [r["name"] for r in top10][::-1]; chem_b = [r["chem_loss_Pg"] for r in top10][::-1]
mic_b = [r["mic_loss_Pg"] for r in top10][::-1]; areas = [r["area_cropw_Mkm2"] for r in top10][::-1]
isos = [r["iso"] for r in top10][::-1]; yy = np.arange(len(names))
ax.barh(yy, chem_b, color=CORAL, edgecolor=INK, lw=0.25, height=0.68, label="Chemical SIC")
ax.barh(yy, mic_b, left=chem_b, color=TEAL, edgecolor=INK, lw=0.25, height=0.68, label="Microbial SOC")
ax.set_yticks(yy); ax.set_yticklabels(names, fontsize=6.2)
for tick, code in zip(ax.get_yticklabels(), isos):
    tick.set_color(INK)
    if code in TOP2: tick.set_fontweight("bold")
ax.set_xlabel("Carbon loss, 0–30 cm (Pg C)")
ax.legend(fontsize=5.5, loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
ax.set_xlim(0, max(m + c for m, c in zip(mic_b, chem_b)) * 1.42)
for y, a, c, m in zip(yy, areas, chem_b, mic_b):
    ax.text(m + c + 0.008, y, f"{a:.2f} Mkm²", va="center", fontsize=5.0, color=SLATE)
letter(ax, "a", x=-0.16, y=1.02)

ax = fig.add_subplot(gs[0, 1])
Hd = R5["headline"]
PC = HM["585"]["pH_class"]; klass = ["pH<6.5", "6.5–7.5", "pH>7.5"]
cats = [f"{k.replace('pH<', 'pH < ').replace('pH>', 'pH > ')}\n({PC[k]['cropw_Mkm2']:.2f} Mkm²)" for k in klass]
x = np.arange(3); w = 0.36
cv = [PC[k]["chem_loss_Pg"] for k in klass]; mv = [PC[k]["mic_loss_Pg"] for k in klass]
ax.bar(x - w / 2, cv, w, color=CORAL, edgecolor=INK, lw=0.3, label="Chemical SIC", zorder=2)
ax.bar(x + w / 2, mv, w, color=TEAL, edgecolor=INK, lw=0.3, label="Microbial SOC", zorder=2)
for i, (c_, m_) in enumerate(zip(cv, mv)):
    ax.text(i - w / 2, c_ + 0.02, f"{c_:.2f}", ha="center", va="bottom", fontsize=5.0)
    ax.text(i + w / 2, m_ + 0.02, f"{m_:.2f}", ha="center", va="bottom", fontsize=5.0)
    dom, sh = ("microbial", m_ / (c_ + m_)) if m_ > c_ else ("chemical", c_ / (c_ + m_))
    ax.text(i, 1.62, f"{100*sh:.0f}%\n{dom}", ha="center", va="top", fontsize=4.9, color=SLATE)
ax.set_ylim(0, 1.70); ax.set_xlim(-0.6, 2.6)
ax.set_xticks(x); ax.set_xticklabels(cats, fontsize=5.2); ax.set_ylabel("Carbon loss, 0–30 cm (Pg C)")
ax.set_xlabel("Background topsoil pH class (acidifying cropland)", fontsize=5.8)
ax.legend(fontsize=5.0, loc="center left", frameon=True, fancybox=False, edgecolor="#ccc", bbox_to_anchor=(0.0, 0.62))
letter(ax, "b", x=-0.14, y=1.02)

ax = fig.add_subplot(gs[1, 0])
xx = np.arange(4); w = 0.34
chem_c = [R[s]["headline"]["chem_SIC_loss_0_30_Pg"] for s in SSPs]
mic_c = [-R[s]["headline"]["mic_dSOC_0_30_Pg_mid"] for s in SSPs]
mic_lo = [-R[s]["headline"]["mic_dSOC_0_30_Pg_envelope"][1] for s in SSPs]
mic_hi = [-R[s]["headline"]["mic_dSOC_0_30_Pg_envelope"][0] for s in SSPs]
cf_lo = [R[s]["headline"]["chem_fold_interval"]["0_30"]["low"] for s in SSPs]
cf_hi = [R[s]["headline"]["chem_fold_interval"]["0_30"]["high"] for s in SSPs]
ax.bar(xx - w / 2, chem_c, w, color=CORAL, edgecolor=INK, lw=0.3, label="Chemical SIC")
ax.bar(xx + w / 2, mic_c, w, color=TEAL, edgecolor=INK, lw=0.3, label="Microbial SOC (mid)")
ax.errorbar(xx - w / 2, chem_c, yerr=[np.subtract(chem_c, cf_lo), np.subtract(cf_hi, chem_c)], fmt="none", ecolor="#4a1f18", capsize=2.4, lw=0.9)
ax.errorbar(xx + w / 2, mic_c, yerr=[np.subtract(mic_c, mic_lo), np.subtract(mic_hi, mic_c)], fmt="none", ecolor=NAVY, capsize=2.4, lw=0.9)
for i in range(4):
    ax.text(xx[i] - w / 2, cf_hi[i] + 0.04, f"{chem_c[i]:.2f}", ha="center", fontsize=5.0)
    ax.text(xx[i] + w / 2, mic_hi[i] + 0.04, f"{mic_c[i]:.2f}", ha="center", fontsize=5.0)
ax.set_xticks(xx); ax.set_xticklabels([SSP_LBL[s] for s in SSPs], fontsize=6.0)
ax.set_ylabel("Carbon loss, 0–30 cm (Pg C)"); ax.set_ylim(0, max(max(cf_hi), max(mic_hi)) * 1.22)
ax.legend(fontsize=5.2, loc="upper left", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "c", x=-0.12, y=1.05)

ax = fig.add_subplot(gs[1, 1])
TOP3 = ["CHN", "IND", "USA"]; TOP3_LBL = {"CHN": "CN", "IND": "IN", "USA": "US"}
w3 = 0.22
for j, code in enumerate(TOP3):
    rows_ = [next((r for r in R[s]["countries_top15"] if r["iso"] == code), {}) for s in SSPs]
    ch_ = [r.get("chem_loss_Pg", 0) for r in rows_]; mi_ = [r.get("mic_loss_Pg", 0) for r in rows_]
    pos = xx + (j - 1) * 0.26
    ax.bar(pos, ch_, w3, color=CORAL, edgecolor=INK, lw=0.3, label="Chemical SIC" if j == 0 else None)
    ax.bar(pos, mi_, w3, bottom=ch_, color=TEAL, edgecolor=INK, lw=0.3, label="Microbial SOC" if j == 0 else None)
    for p_, c_, m_ in zip(pos, ch_, mi_):
        ax.text(p_, c_ + m_ + 0.008, TOP3_LBL[code], ha="center", va="bottom", fontsize=4.4, color=INK, fontweight="bold")
ax.set_xticks(xx); ax.set_xticklabels([SSP_LBL[s] for s in SSPs], fontsize=5.6)
ax.set_ylabel("Carbon loss, 0–30 cm (Pg C)")
ax.set_ylim(0, 0.78)
ax.legend(fontsize=4.8, loc="upper left", frameon=True, fancybox=False, edgecolor="#ccc", ncol=2)
ax.text(0.02, 0.82, "CN = China, IN = India, US = United States", transform=ax.transAxes, ha="left", fontsize=4.8, color=SLATE)
letter(ax, "d", x=-0.14, y=1.05)
save(fig, "Fig3_countries_budgets")

# =============================================================================
# Fig. 4 (was Fig. 3) — prior–observation tension and microbial-term bounds (no outer frames)
# =============================================================================
fig = plt.figure(figsize=(7.5, 8.4))
gs = GridSpec(3, 2, figure=fig, left=0.16, right=0.97, top=0.97, bottom=0.10, hspace=0.55, wspace=0.58,
              height_ratios=[1, 1, 1])
BB = N22["block_bootstrap_cropland_partial"]
a_rows = [
    ("Malik prior (+0.03)", 0.03, None, True),
    ("Tao meta sites", EXP["tao_pH_CUE_strata"]["all_sites"]["slope"], EXP["tao_pH_CUE_strata"]["all_sites"]["ci95"], False),
    ("Grid partial (crop), 5° block", BB["none"]["partial_pH_slope"], BB["none"]["block5deg"]["ci95_pct"], False),
    ("HGB local (crop, pH 5.7–6.7)", cd["CUE"]["cropland"]["hgb_partial"]["local_slope_5.7_6.7"], None, False),
]
ax_a = fig.add_subplot(gs[0, 0]); forest_panel(ax_a, a_rows, show_xlabel=True, xlim=(-0.12, 0.05)); letter(ax_a, "a", x=-0.62, y=1.10)
loo_labs = {"none": "Full (MAT+MAP+SOC)", "MAT": "Drop MAT", "logMAP": "Drop MAP", "logSOC": "Drop SOC"}
e_rows = [(loo_labs[k], BB[k]["partial_pH_slope"], BB[k]["block5deg"]["ci95_pct"], False) for k in ("none", "MAT", "logMAP", "logSOC")]
ax_b = fig.add_subplot(gs[0, 1]); forest_panel(ax_b, e_rows, show_xlabel=True, xlim=(-0.03, 0.035))
ax_b.text(0.98, 0.04, f"95% CI: 5° spatial block bootstrap\nn = {BB['n_cells']:,} cells, $n_{{\mathrm{{eff}}}} \u2248 {BB['none']['block5deg']['n_eff']:,.0f}$",
          transform=ax_b.transAxes, ha="right", va="bottom", fontsize=4.8, color=SLATE, bbox=dict(fc="white", ec="none", alpha=0.9, pad=0.6))
letter(ax_b, "b", x=-0.50, y=1.10)

ax = fig.add_subplot(gs[1, 0])
CF = N22["prior_vs_observed_585"]
cf_vals = [CF["headline_mid_prior_Pg"], CF["site_rescaled_Pg"], CF["partial_rescaled_Pg"]]
cf_comb = [Hd["combined_loss_0_30_Pg"], CF["combined_with_site_slope_Pg"], CF["combined_with_partial_slope_Pg"]]
ax.bar(range(3), cf_vals, color=[sign_color(v) for v in cf_vals], edgecolor=INK, lw=0.35, width=0.62)
ax.axhline(0, color=INK, lw=0.7)
ax.set_xticks(range(3)); ax.set_xticklabels(["Mid prior\n(+0.03)", "Tao site\nslope", "Cropland\npartial slope"], fontsize=5.5)
ax.set_ylabel("Microbial ΔSOC (Pg C)")
ax.set_ylim(min(cf_vals) - 0.7, max(cf_vals) + 0.9)
for i, (v, cmb) in enumerate(zip(cf_vals, cf_comb)):
    ax.text(i, v + (0.08 if v >= 0 else -0.08), f"{v:+.2f}", ha="center", va="bottom" if v >= 0 else "top", fontsize=5.8)
    ax.text(i, max(cf_vals) + 0.80, f"net loss\n{max(cmb, 0.0):.2f}", ha="center", va="top", fontsize=4.8, color=SLATE)
letter(ax, "c", x=-0.30, y=1.10)

ax = fig.add_subplot(gs[1, 1])
slopes = [0.015, 0.03, 0.05]; eks = ["eps_low", "eps_mid", "eps_high"]; sks = ["low", "mid", "high"]
mat = np.array([[R5["sensitivity_grid"][f"{sk}_{ek}"]["headline_microbial_dSOC_Pg"] for ek in eks] for sk in sks])
cmap_loss = LinearSegmentedColormap.from_list("loss", ["#0d3b3a", "#2a6f6a", "#e6f0ee"])
im = ax.imshow(mat, cmap=cmap_loss, aspect="auto", vmin=-2.0, vmax=0)
for i in range(3):
    for j in range(3):
        ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center", fontsize=6.6, color="white" if mat[i, j] < -1.0 else INK)
ax.set_xticks(range(3)); ax.set_xticklabels(["ε = 0.5", f"ε ≈ {N22['elasticity_mid']:.2f}", "ε = 1.5"], fontsize=5.8)
ax.set_yticks(range(3)); ax.set_yticklabels(["β 0.015", "0.03 (mid)", "0.05"], fontsize=5.8)
ax.set_title("Microbial ΔSOC, SSP5-8.5 (Pg C)", fontsize=6.2, pad=2, color=SLATE)
cb = plt.colorbar(im, ax=ax, fraction=0.05, pad=0.03); cb.ax.tick_params(labelsize=4.8)
letter(ax, "d", x=-0.30, y=1.10)

ax = fig.add_subplot(gs[2, 0])
PW = N22["piecewise_prior_585"]
pw_keys = ["linear_beta+0.03", "pHopt7.0_beta_above+0.00", "pHopt7.0_beta_above-0.03", "pHopt6.5_beta_above+0.00", "pHopt6.5_beta_above-0.03"]
pw_labs = ["Linear\n+0.03", "opt 7.0\nβ↑=0", "opt 7.0\nβ↑=−0.03", "opt 6.5\nβ↑=0", "opt 6.5\nβ↑=−0.03"]
classes = ["pH<6.5", "6.5–7.5", "pH>7.5"]; ccols = ["#2a6f6a", "#8fb8ad", "#d4a373"]
for i, k in enumerate(pw_keys):
    pos_b, neg_b = 0.0, 0.0
    for c, col in zip(classes, ccols):
        v = PW[k]["by_pH_class"][c]["mic_dSOC_Pg"]
        if v >= 0:
            ax.bar(i, v, bottom=pos_b, color=col, edgecolor=INK, lw=0.3, width=0.62); pos_b += v
        else:
            ax.bar(i, v, bottom=neg_b, color=col, edgecolor=INK, lw=0.3, width=0.62); neg_b += v
    tot = PW[k]["mic_dSOC_Pg"]
    ax.plot([i - 0.33, i + 0.33], [tot, tot], color=INK, lw=1.2)
    ax.text(i, neg_b - 0.05, f"{tot:+.2f}", ha="center", va="top", fontsize=5.2)
ax.axhline(0, color=INK, lw=0.6)
ax.set_xticks(range(5)); ax.set_xticklabels(pw_labs, fontsize=5.0)
ax.set_ylabel("Microbial ΔSOC (Pg C)"); ax.set_ylim(-1.0, 0.85)
ax.legend(handles=[Patch(fc=c, ec=INK, lw=0.3, label=f"background {l}") for c, l in zip(ccols, classes)] +
          [plt.Line2D([], [], color=INK, lw=1.2, label="net")], fontsize=4.6, loc="upper left", frameon=True, fancybox=False, edgecolor="#ccc", ncol=3)
letter(ax, "e", x=-0.30, y=1.10)

ax = fig.add_subplot(gs[2, 1])
TR = N22["transient_585_v23"]
labs_t = ["Committed\n(equilibrium)", "τ = 20 yr", "τ = 50 yr", "τ = 100 yr"]
ramp_t = [TR["committed_mic_loss_Pg"]] + [TR[t]["mic_loss_ramp_Pg"] for t in ("20", "50", "100")]
step_t = [TR["committed_mic_loss_Pg"]] + [TR[t]["mic_loss_step_Pg"] for t in ("20", "50", "100")]
lo_t = [-Hd["mic_dSOC_0_30_Pg_envelope"][1]] + [TR[t]["mic_loss_ramp_env_Pg"][0] for t in ("20", "50", "100")]
hi_t = [-Hd["mic_dSOC_0_30_Pg_envelope"][0]] + [TR[t]["mic_loss_ramp_env_Pg"][1] for t in ("20", "50", "100")]
ax.bar(range(4), ramp_t, color=TEAL, edgecolor=INK, lw=0.3, width=0.55, label="Linear ramp (default)", zorder=2)
ax.errorbar(range(4), ramp_t, yerr=[np.subtract(ramp_t, lo_t), np.subtract(hi_t, ramp_t)], fmt="none", ecolor=NAVY, capsize=2.2, lw=0.8, zorder=3)
for i in range(1, 4):
    ax.plot([i, i], [ramp_t[i], step_t[i]], color=INK, lw=0.8, zorder=4)
    ax.scatter([i], [step_t[i]], s=18, facecolors="white", edgecolors=INK, linewidths=0.8, zorder=5,
               label="Step forcing (upper bound)" if i == 1 else None)
fracs = [1.0] + [TR[t]["phi_ramp"] for t in ("20", "50", "100")]
for i, (v, f_) in enumerate(zip(ramp_t, fracs)):
    ytxt = max(hi_t[i], step_t[i]) + 0.06
    ax.text(i, ytxt, f"{v:.2f}\n({f_:.2f})", ha="center", va="bottom", fontsize=4.8)
ax.set_xticks(range(4)); ax.set_xticklabels(labs_t, fontsize=5.4)
ax.set_ylabel("Microbial SOC loss by 2050 (Pg C)")
ax.set_ylim(0, max(max(hi_t), max(step_t)) * 1.38)
ax.legend(fontsize=4.6, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
ax.text(0.02, -0.22, r"$\phi_{\mathrm{ramp}}(\tau)=1-\frac{\tau}{T}(1-e^{-T/\tau});\ T=31\ \mathrm{yr}$", transform=ax.transAxes, ha='left', va='top', fontsize=4.6, color=SLATE)

letter(ax, "f", x=-0.30, y=1.10)
save(fig, "Fig4_prior_tension_bounds")

# =============================================================================
# Fig. 5 — robustness
# =============================================================================
fig = plt.figure(figsize=(7.4, 7.9))
gs = GridSpec(3, 3, figure=fig, height_ratios=[1.05, 1.05, 1.05], width_ratios=[1, 1, 1],
              hspace=0.48, wspace=0.36, left=0.22, right=0.98, top=0.97, bottom=0.08)
rows_a, rows_b = [], []
for key, lab in [("all_sites", "All Tao sites"), ("China_broad", "China region sites"), ("fr_gt_0.3", "Cropland fraction > 0.30"),
                 ("fr_le_0.3", "Cropland fraction ≤ 0.30"), ("cropland_Nin_ge_median", r"High fertilizer N ($N_{in}$)"),
                 ("cropland_Nin_lt_median", r"Low fertilizer N ($N_{in}$)")]:
    r = EXP["tao_pH_CUE_strata"].get(key)
    if r and r.get("slope") is not None:
        nlab = f"{lab} (n = {r['n']})" if r.get("n") is not None else lab
        rows_a.append((nlab, r["slope"], r.get("ci95"), False))
GBB = N22["grid_block_bootstrap_585"]
for code, lab in [("CHN", "China acidifying cropland"), ("IND", "India acidifying cropland"),
                  ("USA", "United States acidifying cropland")]:
    r = GBB[code]["block2deg"]
    rows_b.append((f"{lab} (n = {r['n_cells']:,})", r["slope"], r["ci95_pct"], False))
FXLIM = (-0.22, 0.055)
ax_a = fig.add_subplot(gs[0, :]); forest_panel(ax_a, rows_a, show_xlabel=False, xlim=FXLIM); ax_a.tick_params(labelbottom=False)
letter(ax_a, "a", x=-0.16, y=1.08)
ax_b = fig.add_subplot(gs[1, :], sharex=ax_a); forest_panel(ax_b, rows_b, show_xlabel=False, xlim=FXLIM)
fig.canvas.draw(); bb = ax_b.get_position()
fig.text((bb.x0 + 0.42 * bb.width), bb.y0 - 0.028, "pH–CUE slope", ha="center", va="top", fontsize=7.0, color=INK)
letter(ax_b, "b", x=-0.16, y=1.08)
ax = fig.add_subplot(gs[2, 0])
frs = N22["fr_threshold_shares_585"]; xs_ = [r["fr_gt"] for r in frs]
ax.plot(xs_, [r["chem_SIC_0_30_Pg"] for r in frs], "-s", color=CORAL, lw=1.5, ms=5, label="Chemical SIC")
ax.plot(xs_, [r["mic_loss_Pg"] for r in frs], "-o", color=TEAL, lw=1.5, ms=5, label="Microbial SOC")
ax.axvline(0.01, color="#aaa", lw=0.7, ls="--"); ax.set_ylim(0, None)
ax.set_xlabel("Cropland fraction threshold"); ax.set_ylabel("Carbon loss (Pg C)")
ax.legend(fontsize=5.0, loc="lower left", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "c", x=-0.30, y=1.08)
wm = EXP["wosis_microbial_nearest_match"]["tao_wosis"]
ok_disp = np.isfinite(w_ph) & np.isfinite(w_sic) & (w_sic >= 0)
frac_w = float(np.nansum(w_sic[ok_disp] > 0) / ok_disp.sum()); frac_m = float(wm["frac_SIC_gt0"])
ax = fig.add_subplot(gs[2, 1])
ax.bar([0, 1], [frac_w, frac_m], color="#c45c48", edgecolor=INK, lw=0.35, width=0.55, label="SIC > 0")
ax.bar([0, 1], [1 - frac_w, 1 - frac_m], bottom=[frac_w, frac_m], color="#d9dce0", edgecolor=INK, lw=0.35, width=0.55, label="SIC = 0")
ax.set_xticks([0, 1]); ax.set_xticklabels(["WoSIS\npaired pH–SIC", "Tao–WoSIS\nmatches ≤0.5°"], fontsize=5.2)
ax.set_ylabel("Fraction"); ax.set_ylim(0, 1.18); ax.set_xlim(-0.55, 1.55)
ax.set_title("Carbonate-bearing fraction", fontsize=6.4, pad=3, color=SLATE)
ax.legend(fontsize=4.8, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
for i, f in enumerate((frac_w, frac_m)):
    ax.text(i, f + 0.03, f"{f:.2f}", ha="center", va="bottom", fontsize=5.6, color=INK)
letter(ax, "d", x=-0.30, y=1.14)
w_ok = np.isfinite(w_ph) & np.isfinite(w_sic)
wtree = cKDTree(np.c_[w_lon[w_ok].astype(float), w_lat[w_ok].astype(float)])
tok = np.isfinite(pts["tao_ph"]) & np.isfinite(pts["tao_cue"])
d_t, j_t = wtree.query(np.c_[pts["tao_lon"][tok].astype(float), pts["tao_lat"][tok].astype(float)], k=1)
keep = d_t <= 0.5; tt_ph = pts["tao_ph"][tok][keep]; tt_cue = pts["tao_cue"][tok][keep]
ax = fig.add_subplot(gs[2, 2])
ax.scatter(tt_ph, tt_cue, s=12, c=OBS_BLUE, edgecolors="white", linewidths=0.2, alpha=0.85, zorder=3)
xs = np.linspace(np.nanpercentile(tt_ph, 5), np.nanpercentile(tt_ph, 95), 60)
slm, yhat, lo, hi = ols_ci(tt_ph, tt_cue, xs)
ax.fill_between(xs, lo, hi, color=OBS_BLUE, alpha=0.16, linewidth=0, zorder=2); ax.plot(xs, yhat, color=OBS_BLUE, lw=1.4, zorder=4)
mph, mcu = float(np.mean(tt_ph)), float(np.mean(tt_cue))
ax.plot(xs, mcu + 0.03 * (xs - mph), color=PRIOR_RED, lw=1.15, ls="--", zorder=4)
ax.set_xlabel("Matched site pH"); ax.set_ylabel("Matched site CUE"); ax.set_title("pH–CUE slope", fontsize=6.4, pad=3, color=SLATE)
ax.text(0.04, 0.96, f"slope = {wm['pH_CUE_on_matched']['slope']:+.3f}\nn = {wm['n_matched']}", transform=ax.transAxes, va="top", fontsize=5.3,
        color=OBS_BLUE, bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.0))
save(fig, "Fig5_robustness")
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

# S2 HGB partial response only (associative ΔCUE–ΔMAOC panel removed in v22)
fig = plt.figure(figsize=(3.8, 3.2))
ax = fig.add_axes([0.18, 0.16, 0.76, 0.76])
hg = cd["CUE"]["cropland"]["hgb_partial"]
ax.plot(hg["grid_pH"], hg["pred"], color=TEAL, lw=1.6)
ax.axhline(0, color="#aaa", lw=0.4, ls="--")
ax.set_xlabel("pH"); ax.set_ylabel("HGB partial CUE response")
ax.set_xlim(3.5, 8.5)
ax.set_ylim(min(hg["pred"]) - 0.01, max(hg["pred"]) + 0.015)
save(fig, "FigS02_HGB_partial")

# S3: restructured Table S1 (ΔpH<0 vs ΔpH>0 vs net cropland); climate ΔMAOC/ΔPOC panel removed in v22
fig = plt.figure(figsize=(4.0, 3.6))
S3_LEDGER = None
ax = fig.add_axes([0.17, 0.20, 0.79, 0.72])
T = R5["tableS1_restructured"]
grp = [("Acidifying\nΔpH < 0", T["headline_dph_lt0"]["mic"], T["headline_dph_lt0"]["chem_net"]),
       ("Alkalinizing\nΔpH > 0", T["alkalinizing_dph_gt0"]["mic"], T["alkalinizing_dph_gt0"]["chem_net"]),
       ("All cropland\n(net)", T["all_cropland_net"]["mic"], T["all_cropland_net"]["chem_net"])]
xg = np.arange(3); w = 0.34
ax.bar(xg - w / 2, [g[2] for g in grp], w, color=CORAL, edgecolor=INK, lw=0.3, label="Chemical ΔSIC (net)")
ax.bar(xg + w / 2, [g[1] for g in grp], w, color=TEAL, edgecolor=INK, lw=0.3, label="Microbial ΔSOC")
for i, g in enumerate(grp):
    for dx, v in ((-w / 2, g[2]), (w / 2, g[1])):
        ax.text(i + dx, v + (0.05 if v >= 0 else -0.05), f"{v:+.2f}", ha="center", va="bottom" if v >= 0 else "top", fontsize=5.2)
ax.axhline(0, color=INK, lw=0.7); ax.set_xticks(xg); ax.set_xticklabels([g[0] for g in grp], fontsize=5.6)
ax.set_ylabel("ΔC, 0–30 cm (Pg C)"); ax.set_ylim(-2.6, 0.9)
ax.legend(fontsize=5.0, loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
save(fig, "FigS03_cropland_masks")

# S4: literature stocks only (Fu et al. 2025 values from notes/fu2025_necromass_lit_sensitivity.md); text panel removed
fig = plt.figure(figsize=(3.6, 3.4))
ax = fig.add_axes([0.20, 0.16, 0.74, 0.72])
labs4 = ["FNC", "BNC", "LPC"]; mids = [211, 71, 168]; los = [156, 59, 151]; his = [270, 88, 186]
ax.bar(range(3), mids, color=["#2a6f6a", "#5b9a8c", "#d4a373"], edgecolor=INK, lw=0.35, width=0.62)
ax.errorbar(range(3), mids, yerr=[np.subtract(mids, los), np.subtract(his, mids)], fmt="none", ecolor=INK, capsize=3, lw=0.8)
ax.set_xticks(range(3)); ax.set_xticklabels(labs4, fontsize=7); ax.set_ylabel("Reported topsoil stock (Pg C)")
for i, (v, h_) in enumerate(zip(mids, his)):
    ax.text(i, h_ + 8, f"{v}", ha="center", va="bottom", fontsize=6)
ax.set_ylim(0, 300)
save(fig, "FigS09_necromass_stocks")

# S5: a top-15 countries; b climate bands for the top two
fig = plt.figure(figsize=(7.4, 5.6))
ax = fig.add_axes([0.16, 0.08, 0.46, 0.86])
top15 = R5["countries_top15"]
names = [r["name"] for r in top15][::-1]; chem_b = [r["chem_loss_Pg"] for r in top15][::-1]; mic_b = [r["mic_loss_Pg"] for r in top15][::-1]
areas = [r["area_cropw_Mkm2"] for r in top15][::-1]; isos = [r["iso"] for r in top15][::-1]; yy = np.arange(15)
ax.barh(yy, chem_b, color=CORAL, edgecolor=INK, lw=0.25, height=0.68, label="Chemical SIC")
ax.barh(yy, mic_b, left=chem_b, color=TEAL, edgecolor=INK, lw=0.25, height=0.68, label="Microbial SOC")
ax.set_yticks(yy); ax.set_yticklabels(names, fontsize=6.3)
for tick, code in zip(ax.get_yticklabels(), isos):
    tick.set_color(INK); tick.set_fontweight("bold" if code in TOP2 else "normal")
ax.set_xlabel("Carbon loss, 0–30 cm (Pg C)"); ax.legend(fontsize=5.6, loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
ax.set_xlim(0, max(m + c for m, c in zip(mic_b, chem_b)) * 1.45)
for y, a, c, m in zip(yy, areas, chem_b, mic_b):
    ax.text(m + c + 0.006, y, f"{a:.2f} Mkm²", va="center", fontsize=4.9, color=SLATE)
letter(ax, "a", x=-0.22, y=1.01)
ax = fig.add_axes([0.72, 0.14, 0.25, 0.76])
bands = ["Tropical", "Subtropical", "Temperate"]
for j, code in enumerate(TOP2):
    rows_ = {r["band"]: r for r in R5["climate_x_top2"][code]}
    bottom = 0
    for b in bands:
        v = rows_[b]["chem_loss_Pg"] + rows_[b]["mic_loss_Pg"]
        ax.bar(j, v, 0.55, bottom=bottom, color={"Tropical": "#e9c46a", "Subtropical": "#a8a29e", "Temperate": "#577590"}[b], edgecolor=INK, lw=0.3, label=b if j == 0 else None); bottom += v
ax.set_xticks(range(len(TOP2))); ax.set_xticklabels([next(r["name"] for r in top15 if r["iso"] == c) for c in TOP2], fontsize=6.2, fontweight="bold")
ax.set_ylabel("Carbon loss (Pg C)"); ax.legend(fontsize=5.0, loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc", title="Climate band", title_fontsize=5.0)
ax.set_ylim(0, ax.get_ylim()[1] * 1.35)
letter(ax, "b", x=-0.30, y=1.04)
save(fig, "FigS04_country_top15")

# S6: per-cropland-ha chem vs mic on acidifying-cropland cells (log axes) with region means
fig = plt.figure(figsize=(5.8, 5.0))
ax = fig.add_axes([0.14, 0.12, 0.72, 0.78])
ok = hl & np.isfinite(mic_i) & np.isfinite(chem_i) & (mic_i > 1e-3) & (chem_i > 1e-3)
idx = np.where(ok)[0]; idx = rng.choice(idx, min(40000, len(idx)), replace=False)
hb = ax.hexbin(np.log10(chem_i[idx]), np.log10(mic_i[idx]), gridsize=45, cmap="cividis", mincnt=1, linewidths=0, rasterized=True, bins="log")
boxes6 = {"Indus–Ganges": ([64, 92], [18, 36], "o", CORAL), "N. China Plain": ([110, 122], [32, 41], "s", "#1d4e89"),
          "W. Europe": ([-5, 15], [43, 55], "^", "#b08900"), "US Midwest": ([-100, -80], [36, 48], "D", "#3d5a40")}
for lab, (lonb, latb, mk, eco) in boxes6.items():
    s_ = ok & (lon >= lonb[0]) & (lon <= lonb[1]) & (lat >= latb[0]) & (lat <= latb[1])
    if s_.sum() < 20: continue
    wts = (area * fr)[s_]
    ax.scatter(np.log10(np.average(chem_i[s_], weights=wts)), np.log10(np.average(mic_i[s_], weights=wts)), s=70, marker=mk,
               facecolors="white", edgecolors=eco, linewidths=1.5, zorder=6, label=lab)
lim = [-3, 2]; ax.plot(lim, lim, color=SLATE, lw=0.6, ls="--"); ax.set_xlim(lim); ax.set_ylim(-3, 1.5)
ax.set_xlabel(r"log$_{10}$ chemical SIC loss (Mg C per cropland ha)"); ax.set_ylabel(r"log$_{10}$ microbial SOC loss (Mg C per cropland ha)")
ax.legend(fontsize=6, loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc", title="area-weighted mean", title_fontsize=5.5)
cax = fig.add_axes([0.88, 0.12, 0.025, 0.78]); plt.colorbar(hb, cax=cax, label="count (log)")
save(fig, "FigS06_chem_mic_hexbin")

# S7: N-intensity splits of acidifying-cropland grid slopes for the top two countries
fig = plt.figure(figsize=(7.2, 3.8))
for k, code in enumerate(TOP2):
    ax = fig.add_axes([0.16 + 0.46 * k, 0.14, 0.34, 0.72])
    rows_ = []
    for lab_k, lb in (("Nin_ge_med", "High fertilizer N"), ("Nin_lt_med", "Low fertilizer N")):
        r = GBB[code][lab_k]["block2deg"]
        rows_.append((f"{lb} (n = {r['n_cells']:,})", r["slope"], r["ci95_pct"], False))
    forest_panel(ax, rows_, show_xlabel=True, xlim=(-0.055, 0.045))
    ax.set_title(next(r["name"] for r in top15 if r["iso"] == code), fontsize=6.6, pad=3, color=INK, fontweight="bold")
    letter(ax, "ab"[k], x=-0.22, y=1.10)
save(fig, "FigS07_N_intensity_slopes")

# S8: a unit-area intensity (Mg C per cropland ha) among top-15; b–d sensitivity matrices other SSPs
def _sens_matrix(ax, ssp_key, title):
    mat = np.array([[R[ssp_key]["sensitivity_grid"][f"{sk}_{ek}"]["headline_microbial_dSOC_Pg"] for ek in eks] for sk in sks])
    im = ax.imshow(mat, cmap=cmap_loss, aspect="auto", vmin=-2.0, vmax=0)
    for i in range(3):
        for j in range(3):
            ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center", fontsize=6.2, color="white" if mat[i, j] < -1.0 else INK)
    ax.set_xticks(range(3)); ax.set_xticklabels(["ε=0.5", "ε≈1.0", "ε=1.5"], fontsize=5.2)
    ax.set_yticks(range(3)); ax.set_yticklabels(["0.015", "0.03", "0.05"], fontsize=5.2)
    ax.set_ylabel("Malik slope β", fontsize=5.6); ax.set_title(title, fontsize=6.4, pad=2, color=SLATE)
fig = plt.figure(figsize=(7.4, 6.2))
gs8 = GridSpec(2, 2, figure=fig, left=0.14, right=0.98, top=0.94, bottom=0.08, hspace=0.34, wspace=0.30)
ax = fig.add_subplot(gs8[0, 0])
rows = sorted([r for r in top15 if r["intensity_cropw_MgC_ha"]], key=lambda r: -r["intensity_cropw_MgC_ha"]["total"])[:10]
names = [r["name"] for r in rows][::-1]; ci_ = [r["intensity_cropw_MgC_ha"]["chem"] for r in rows][::-1]; mi_ = [r["intensity_cropw_MgC_ha"]["mic"] for r in rows][::-1]
isos = [r["iso"] for r in rows][::-1]; yy = np.arange(len(names))
ax.barh(yy, ci_, color=CORAL, edgecolor=INK, lw=0.25, height=0.65, label="Chemical SIC")
ax.barh(yy, mi_, left=ci_, color=TEAL, edgecolor=INK, lw=0.25, height=0.65, label="Microbial SOC")
ax.set_yticks(yy); ax.set_yticklabels(names, fontsize=6.0)
for tick, code in zip(ax.get_yticklabels(), isos):
    tick.set_color(INK); tick.set_fontweight("bold" if code in TOP2 else "normal")
ax.set_xlim(0, max(c + m for c, m in zip(ci_, mi_)) * 1.25)
for y, c, m in zip(yy, ci_, mi_):
    ax.text(c + m + 0.4, y, f"{c+m:.1f}", va="center", fontsize=5.0, color=SLATE)
ax.set_xlabel("Combined loss intensity (Mg C per cropland ha), SSP5-8.5")
ax.legend(fontsize=4.8, loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "a", x=-0.30, y=1.06)
for k, (s_, pos) in enumerate((("126", gs8[0, 1]), ("245", gs8[1, 0]), ("370", gs8[1, 1]))):
    a_ = fig.add_subplot(pos); _sens_matrix(a_, s_, SSP_LBL[s_]); letter(a_, "bcd"[k], x=-0.16, y=1.08)
save(fig, "FigS05_intensity_sensitivity")

# ---- Fig. S9 comparable pH-stratified partial slopes (not site or national OLS)
STR=N22["pH_stratified_partial_v24"]
fig, ax=plt.subplots(figsize=(6.5,3.2)); fig.subplots_adjust(left=.32,right=.96,bottom=.24,top=.88)
for yy,key in enumerate(("all","pH_lt6.5","pH_ge6.5")):
    r=STR[key]; ci=r["ci95_pct"]; b=r["slope"]
    ax.errorbar(b,yy,xerr=[[b-ci[0]],[ci[1]-b]],fmt="o",color=TEAL,capsize=3)
labels=[f"{lab} (n = {STR[key]['n_cells']:,})" for lab,key in (("All cropland","all"),("pH < 6.5","pH_lt6.5"),("pH ≥ 6.5","pH_ge6.5"))]
ax.set_yticks(range(3));ax.set_yticklabels(labels);ax.invert_yaxis();ax.axvline(0,color=SLATE,lw=.8)
ax.axvline(.03,color=CORAL,ls="--",lw=1);ax.set_xlim(-.04,.04)
ax.set_xlabel("Partial pH–CUE slope (pH$^{-1}$)")
ax.set_title("MAT, ln(MAP), ln(SOC) controls; 5° block-bootstrap 95% CI",fontsize=8)
save(fig,"FigS08_pH_stratified_partial")

# ---- figure-side numbers
(FIG / "fig_numbers_v24.json").write_text(json.dumps(dict(fig1c_pct_SIC_gt0=FIG1C_PCT, fig2_tertiles_per_cropland_ha=FIG2_TERTILES,
                                                          S3_ledger=S3_LEDGER, top2=TOP2), indent=1, ensure_ascii=False))

# ---- panel checks
from PIL import Image
CHK = FIG / "_panel_checks"; CHK.mkdir(parents=True, exist_ok=True)
for p in sorted(FIG.glob("Fig*.png")):
    im = Image.open(p); w_, h_ = im.size
    im.save(CHK / f"{p.stem}_full.png")
    for i in range(2):
        for j in range(2):
            im.crop((j * w_ // 2, i * h_ // 2, (j + 1) * w_ // 2, (i + 1) * h_ // 2)).save(CHK / f"{p.stem}_q{i}{j}.png")
print("Finished v24 two-pathway figures →", FIG)
