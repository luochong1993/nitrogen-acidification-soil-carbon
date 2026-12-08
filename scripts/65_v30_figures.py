#!/usr/bin/env python3
"""v30 figure polish of v28: upright units, shared Fig. 3 legend, S8 forest style, and remaining punch-list typography (no dual-hit framing; countries, climate bands, grid slopes and Fig. 3b on the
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
from matplotlib.patheffects import withStroke
from matplotlib.gridspec import GridSpec, GridSpecFromSubplotSpec
from mpl_toolkits.axes_grid1.inset_locator import inset_axes
import cartopy.crs as ccrs
import cartopy.feature as cfeat

ROOT = Path("/workspace/soil_microbe")
SG = Path("/workspace/soil_global")
OUT = ROOT / "out"
FIG = ROOT / "figs" / "v30"
FIG.mkdir(parents=True, exist_ok=True)

from matplotlib import font_manager as _fm
for _fp in (
    "/home/box/.local/share/fonts/TimesNewRoman-Regular.ttf",
    "/home/box/.local/share/fonts/TimesNewRoman-Bold.ttf",
    "/home/box/.local/share/fonts/TimesNewRoman-Italic.ttf",
    "/home/box/.local/share/fonts/TimesNewRoman-BoldItalic.ttf",
):
    _fm.fontManager.addfont(_fp)

mpl.rcParams.update({
    "font.family": "Times New Roman",
    "font.serif": ["Times New Roman", "Times", "STIX"],
    "font.sans-serif": ["Times New Roman", "Times", "STIX"],
    "font.monospace": ["Times New Roman", "Times"],
    "mathtext.fontset": "stix",
    "mathtext.rm": "Times New Roman",
    "mathtext.it": "Times New Roman:italic",
    "mathtext.bf": "Times New Roman:bold",
    "mathtext.default": "it",
    "font.size": 8.5,
    "axes.linewidth": 0.6, "axes.labelsize": 9.0, "axes.titlesize": 9.0,
    "xtick.labelsize": 8.0, "ytick.labelsize": 8.0,
    "xtick.major.width": 0.5, "ytick.major.width": 0.5,
    "xtick.major.size": 2.6, "ytick.major.size": 2.6,
    "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.dpi": 300,
    "legend.frameon": False, "legend.fontsize": 8.0,
    "legend.title_fontsize": 8.0,
    "axes.spines.top": False, "axes.spines.right": False,
    "figure.facecolor": "white",
    "axes.unicode_minus": True,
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
QUIET = "#7a8490"       # faint annotation grey (SIC > 0, pH = 7, Combined net heading)
# Upright unit / operator strings (PNAS: unit names and numeric super/subscripts roman)
HA = r"$\mathrm{Mg\ C\ ha^{-1}}$"
LOG10 = r"$\mathrm{log}_{\mathrm{10}}$"
PHINV = r"$\mathrm{pH^{-1}}$"
NIN = r"$N_{\mathrm{in}}$"
DPH = "ΔpH"  # upright Unicode + TNR, not math-italic Delta
BETA_ABOVE = r"$\beta_{\mathrm{above}}$"

def fmt_minus(v, nd=2):
    """Format a number with Unicode minus (U+2212), preserving the value."""
    x = float(v)
    t = f"{abs(x):.{nd}f}"
    if x < 0:
        return "−" + t
    return t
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

# out/ was removed from this machine; use packaged v10 rasters + analysis-outputs
# and reconstruct the deleted maps_v22_ssp585 fields with script 41's exact formulae.
# Do not write rasters or touch numbers_v22/v24.
OUT = ROOT / "analysis-outputs"
PKG = SG / "paper/packages/Global_Soil_Carbon_v14_package/numbers/out_v10"
NUM3 = json.loads((OUT / "numbers_v03.json").read_text())   # unchanged covariate diagnostics (cd) only
N22 = json.loads((ROOT / "numbers_v24.json").read_text())
EXP = json.loads((OUT / "experiment_results_v09.json").read_text())  # Tao/Yu/Patoine site strata (mask-independent)
GAP = json.loads((OUT / "gap_fill_results_v10.json").read_text())    # HGB/leave-one-covariate point estimates (mask-independent)
geo = np.load(ROOT / "data_aligned/cell_geo_meta.npz")
pts = np.load(OUT / "points_v08_bundle.npz")
ens = np.load(PKG / "ens_maps.npz")
H, W = 1080, 2160
_row = np.rint((90.0 - geo["lat"].astype(np.float64)) * 6 - 0.5).astype(int)
_col = np.rint((geo["lon"].astype(np.float64) + 180.0) * 6 - 0.5).astype(int)
_latc = 90 - (np.arange(H) + 0.5) / 6
_area2d = ((111.32 / 6) ** 2 * np.cos(np.deg2rad(_latc))[:, None] * np.ones((1, W)) * 100)
area_cells = _area2d[_row, _col]
_nin = np.load(PKG / "Nin_585_2020_2050.npz")
Nin = _nin["Nin"].astype(np.float64)
fr_ = _nin["fr"].astype(np.float64)
cue_1d = np.load(ROOT / "data_aligned/cue_tao2023_10am.npz")["cue"].astype(np.float64)
fp_1d = np.load(ROOT / "data_aligned/fung_prop_yu2022_10am.npz")["fung_prop"].astype(np.float64)
ph_1d = ens["p_ph_0_30"].astype(np.float64)
soc_1d = ens["p_soc_0_30"].astype(np.float64)
dph_1d = np.where(fr_ > 0.01, -0.06 * Nin + 0.11, 0.0)
EPS_MID = float(NUM3["elasticity"]["mid_MAT_partial"])
_valid = np.isfinite(cue_1d) & np.isfinite(dph_1d) & np.isfinite(soc_1d)
_dc = 0.03 * dph_1d
dsoc_1d = np.where(_valid, soc_1d * EPS_MID * _dc / np.clip(cue_1d, 0.05, None) * np.clip(fr_, 0, 1), np.nan)
nl030 = ens["N_loss_0_30_585"].astype(np.float64)
crop_1d = fr_ > 0.01
alk_1d = crop_1d & (dph_1d > 0)
hl_1d = crop_1d & (dph_1d < 0)
# sanity: reconstructed totals must match locked numbers_v24 (chem exact; mic ~1e-11)
def _pg(v, sel):
    return float(np.sum(np.nan_to_num(v)[sel] * area_cells[sel]) * 1e-9)
_chem = -_pg(nl030, hl_1d); _mic = _pg(dsoc_1d, hl_1d)
_tgt_c = N22["by_SSP"]["585"]["headline"]["chem_SIC_loss_0_30_Pg"]
_tgt_m = N22["by_SSP"]["585"]["headline"]["mic_dSOC_0_30_Pg_mid"]
if abs(_chem - _tgt_c) > 1e-9 or abs(_mic - _tgt_m) > 1e-8:
    raise SystemExit(f"reconstructed maps diverge from numbers_v24: chem={_chem} vs {_tgt_c}, mic={_mic} vs {_tgt_m}")
class _Maps:
    def __getitem__(self, k):
        return dict(
            cue=cue_1d, ph=ph_1d, dph=dph_1d, fr=fr_, crop=crop_1d, alk=alk_1d,
            dsoc_mic=dsoc_1d, chem_sic_loss_0_30=(-nl030), headline=hl_1d,
            dMA=ens["dMA_585"].astype(np.float64), dPO=ens["dPO_585"].astype(np.float64),
            area=area_cells, fung_prop=fp_1d, Nin=Nin,
        )[k]
maps = _Maps()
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
    a[_row, _col] = np.asarray(v, dtype=np.float32)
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



def add_inset_vectors(ax):
    """50m coastline and land borders on regional insets, above the raster, with a thin white halo so lines remain visible on dark pixels."""
    import cartopy.io.shapereader as shpreader
    specs = (
        ("physical", "coastline", 0.45),
        ("cultural", "admin_0_boundary_lines_land", 0.40),
    )
    for category, name, lw in specs:
        shp = shpreader.natural_earth(resolution="50m", category=category, name=name)
        for geom in shpreader.Reader(shp).geometries():
            parts = geom.geoms if geom.geom_type.startswith("Multi") else [geom]
            for part in parts:
                if part.geom_type != "LineString":
                    continue
                xy = np.asarray(part.coords)
                ax.plot(xy[:, 0], xy[:, 1], transform=ccrs.PlateCarree(),
                        color="#4a5568", lw=lw, solid_capstyle="round",
                        solid_joinstyle="round", zorder=10, clip_on=True,
                        path_effects=[withStroke(linewidth=lw + 1.1, foreground="white")])



def letter(ax, s, x=-0.04, y=1.05):
    ax.text(x, y, s, transform=ax.transAxes, fontsize=11, fontweight="bold",
            fontfamily="Times New Roman", va="top", ha="left", color=INK, zorder=10)


def discrete_cbar_inset(ax, cols, bins, label, width="72%", height="5.5%", borderpad=0.6):
    # Kept for reference; Fig. 2/1 colorbars now use dedicated axes below the globes.
    cax = inset_axes(ax, width=width, height=height, loc="lower center", borderpad=borderpad)
    return discrete_cbar_axes(cax, cols, bins, label)


def discrete_cbar_axes(cax, cols, bins, label, *, ticksize=7.5, labelsize=8.5):
    cax.set_facecolor("white")
    for i, col in enumerate(cols):
        cax.add_patch(Rectangle((i, 0), 1, 1, color=col, lw=0, zorder=1))
    cax.set_xlim(0, len(cols)); cax.set_ylim(0, 1); cax.set_yticks([])
    labs = [fmt_minus(b, 1) if float(b) < 0 else f"{b:g}" for b in bins[1:-1]]
    cax.set_xticks(np.arange(1, 1 + len(labs)))
    cax.set_xticklabels(labs, fontsize=ticksize, fontfamily="Times New Roman")
    for sp in cax.spines.values():
        sp.set_visible(False)
    cax.set_xlabel(label, fontsize=labelsize, labelpad=1.5, fontfamily="Times New Roman")
    cax.tick_params(length=0, pad=1.5)
    cax.set_anchor("N")
    return cax


def slim_cbar_in_slot(fig, spec, cols, bins, label, *, x0=0.14, y0=0.42, width=0.72, height=0.40):
    """Colorbar in a GridSpec slot, drawn as a thin bar (not a full-slot block)."""
    host = fig.add_subplot(spec)
    host.set_axis_off()
    cax = host.inset_axes([x0, y0, width, height])
    return discrete_cbar_axes(cax, cols, bins, label)


def _force_tnr(fig):
    """Apply Times New Roman to every text artist; math glyphs still use STIX via mathtext."""
    def _apply(t):
        if t is None:
            return
        try:
            t.set_fontfamily("Times New Roman")
        except Exception:
            pass
    for ax in fig.axes:
        _apply(ax.title)
        _apply(ax.xaxis.label)
        _apply(ax.yaxis.label)
        _apply(getattr(ax.xaxis, "offsetText", None))
        _apply(getattr(ax.yaxis, "offsetText", None))
        for t in list(ax.get_xticklabels()) + list(ax.get_yticklabels()) + list(ax.texts):
            _apply(t)
        leg = ax.get_legend()
        if leg is not None:
            for t in leg.get_texts():
                _apply(t)
            _apply(leg.get_title())
    for t in fig.texts:
        _apply(t)


FONT_AUDIT = {}

def audit_fonts(fig, name):
    sizes = []
    def collect(t):
        if t is None:
            return
        try:
            sizes.append(float(t.get_fontsize()))
        except Exception:
            pass
    for ax in fig.axes:
        collect(ax.title); collect(ax.xaxis.label); collect(ax.yaxis.label)
        collect(getattr(ax.xaxis, "offsetText", None))
        collect(getattr(ax.yaxis, "offsetText", None))
        for t in list(ax.get_xticklabels()) + list(ax.get_yticklabels()) + list(ax.texts):
            collect(t)
        leg = ax.get_legend()
        if leg is not None:
            for t in leg.get_texts():
                collect(t)
            collect(leg.get_title())
    for t in fig.texts:
        collect(t)
    fig_w = float(fig.get_size_inches()[0])
    if fig_w >= 5.5:
        col_cm = 17.8
    elif fig_w >= 4.0:
        col_cm = 11.4
    else:
        col_cm = 8.7
    scale = (col_cm / 2.54) / fig_w
    mn = min(sizes) if sizes else None
    FONT_AUDIT[name] = dict(
        fig_w_in=round(fig_w, 3), preview_cm=col_cm, scale=round(scale, 4),
        min_pt_in_fig=None if mn is None else round(mn, 2),
        min_pt_at_print=None if mn is None else round(mn * scale, 2),
        n_artists=len(sizes),
    )

def save(fig, name):
    _force_tnr(fig)
    audit_fonts(fig, name)
    fig.savefig(FIG / f"{name}.png", dpi=300, bbox_inches="tight", pad_inches=0.04, facecolor="white")
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight", pad_inches=0.04, facecolor="white")
    plt.close(fig)
    print("saved", name)


def save_fig2_with_legend_crop(fig, name):
    """Save Fig. 2, then crop the 3×3 legend (with axis titles) for visual QA."""
    _force_tnr(fig)
    audit_fonts(fig, name)
    png = FIG / f"{name}.png"
    fig.savefig(png, dpi=300, bbox_inches="tight", pad_inches=0.04, facecolor="white")
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight", pad_inches=0.04, facecolor="white")
    # Crop using the tight-bbox of the legend axes in the saved (tight) image.
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    fig_bb = fig.get_tightbbox(renderer).expanded(1.0, 1.0)
    # get_tightbbox on Figure is in inches; pad_inches was 0.04
    pad = 0.04
    fig_bb = fig_bb.padded(pad)
    leg_bb = _BIVAR_LEG.get_tightbbox(renderer)  # display pixels
    # convert both to inches
    inv = fig.dpi_scale_trans.inverted()
    from matplotlib.transforms import Bbox, TransformedBbox
    if leg_bb is not None:
        leg_in = Bbox(inv.transform(leg_bb))
        # extra margin so titles are not clipped (inches)
        leg_in = leg_in.padded(0.08)
        # pixel crop in the saved PNG (origin top-left)
        dpi = 300
        x0 = (leg_in.x0 - fig_bb.x0) * dpi
        x1 = (leg_in.x1 - fig_bb.x0) * dpi
        # y in inches from bottom; PNG y from top
        h = (fig_bb.y1 - fig_bb.y0) * dpi
        y0_top = h - (leg_in.y1 - fig_bb.y0) * dpi
        y1_top = h - (leg_in.y0 - fig_bb.y0) * dpi
        from PIL import Image
        im = Image.open(png)
        w_im, h_im = im.size
        # scale if canvas tight bbox size != saved size slightly
        sx = w_im / ((fig_bb.x1 - fig_bb.x0) * dpi)
        sy = h_im / ((fig_bb.y1 - fig_bb.y0) * dpi)
        box = [int(max(0, x0 * sx) - 8), int(max(0, y0_top * sy) - 8),
               int(min(w_im, x1 * sx) + 8), int(min(h_im, y1_top * sy) + 8)]
        if box[2] > box[0] and box[3] > box[1]:
            im.crop(tuple(box)).save(FIG / "Fig2d_legend_crop.png")
            print("saved Fig2d_legend_crop", box, "from", im.size)
        else:
            print("WARN legend crop box", box, im.size)
    plt.close(fig)
    print("saved", name)



def add_boxes(ax, lw=0.50, index=True):
    """Thinner boxes on Fig. 2d only; e/f index letters sit just outside the NW corners."""
    for ext, lab in ((SASIA_EXT, "e"), (NCP_EXT, "f")):
        lon0, lon1, lat0, lat1 = ext
        ax.add_patch(Rectangle((lon0, lat0), lon1 - lon0, lat1 - lat0,
                               fill=False, edgecolor=INK, linewidth=lw,
                               transform=ccrs.PlateCarree(), zorder=6))
        if index:
            ax.text(lon0, lat1, lab, transform=ccrs.PlateCarree(),
                    fontsize=7.5, fontweight="normal", fontfamily="Times New Roman",
                    color=INK, va="bottom", ha="right", zorder=7,
                    path_effects=[withStroke(linewidth=2.2, foreground="white")])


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
    ax.set_yticklabels([r[0] for r in rows], fontsize=8.0)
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
fig = plt.figure(figsize=(7.6, 6.20))
gs = GridSpec(4, 2, figure=fig, height_ratios=[1.05, 0.26, 0.10, 1.40], width_ratios=[1, 1],
              hspace=0.08, wspace=0.16, left=0.09, right=0.98, top=0.96, bottom=0.08)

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

ax = add_map(fig, gs[0, 0]); ax.set_anchor("S")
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
host_cb = fig.add_subplot(gs[1, 0])
host_cb.set_axis_off()
cax = host_cb.inset_axes([0.14, 0.42, 0.72, 0.48])
cb = plt.colorbar(pcm, cax=cax, orientation="horizontal")
cb.set_label(r"$\mathrm{log}_{\mathrm{10}}$ median SIC ($\mathrm{Mg\ C\ ha^{-1}}$)", fontsize=8.5)
cb.ax.tick_params(labelsize=7.5)

# b: microbial sites (legend goes under the globe, not on South America)
ax = add_map(fig, gs[0, 1]); ax.set_anchor("S")
ax.scatter(pts["yu_lon"], pts["yu_lat"], s=2.2, c=TEAL, alpha=0.45,
           transform=ccrs.PlateCarree(), zorder=3, linewidths=0,
           label="Yu fungi")
ax.scatter(pts["mb_lon"], pts["mb_lat"], s=7, c=SAND, edgecolors=INK, linewidths=0.2,
           transform=ccrs.PlateCarree(), zorder=4,
           label="Patoine MBC")
t_ok = np.isfinite(pts["tao_cue"])
ax.scatter(pts["tao_lon"][t_ok], pts["tao_lat"][t_ok], s=14, c=CORAL, edgecolors="white",
           linewidths=0.25, transform=ccrs.PlateCarree(), zorder=5,
           label="Tao CUE")
letter(ax, "b")
h1, l1 = ax.get_legend_handles_labels()
host_leg = fig.add_subplot(gs[1, 1])
host_leg.set_axis_off()
host_leg.legend(h1, l1, loc="center", ncol=3, frameon=True, fancybox=False,
                edgecolor="#ccc", markerscale=1.05, handletextpad=0.35,
                borderpad=0.40, labelspacing=0.3, columnspacing=1.0,
                fontsize=8.0, prop={"family": "Times New Roman"})

# c: pH class boxplots + % SIC>0 per class above boxes (reviewer fix)
ax = fig.add_subplot(gs[3, 0])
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
ax.set_xticklabels(labs)
ax.set_ylabel(r"$\mathrm{log}_{\mathrm{10}}$ SIC (0–30 cm)"); ax.set_xlabel("Soil pH class")
ytop = 3.15
ax.set_ylim(-3.35, ytop)
ax.text(0.02, 1.015, "SIC > 0:", transform=ax.transAxes, fontsize=7.5,
        fontfamily="Times New Roman", color=QUIET, ha="left", va="bottom")
for i, p_ in enumerate(pct):
    ax.text(i + 1, 3.05, f"{p_:.0f}%", ha="center", va="top", fontsize=8.5,
            fontfamily="Times New Roman", color=INK)
ax.text(3.62, 2.35, "pH = 7", fontsize=7.5, fontfamily="Times New Roman",
        color=QUIET, ha="left", va="center")
letter(ax, "c", x=-0.08, y=1.04)
FIG1C_PCT = dict(zip(labs, pct))
FIG1C_N = dict(zip(labs, ns))

# d: Tao OLS + 95% CI + Malik prior; anchor text moved to lower-left, legend upper-right
ax = fig.add_subplot(gs[3, 1])
t_ph, t_cue = pts["tao_ph"], pts["tao_cue"]
ok = np.isfinite(t_ph) & np.isfinite(t_cue)
ax.scatter(t_ph[ok], t_cue[ok], s=14, c=OBS_BLUE, edgecolors="white", linewidths=0.25, alpha=0.85, zorder=3)
xs = np.linspace(np.nanpercentile(t_ph[ok], 2), np.nanpercentile(t_ph[ok], 98), 80)
sl, yhat, lo, hi = ols_ci(t_ph[ok], t_cue[ok], xs)
ax.fill_between(xs, lo, hi, color=OBS_BLUE, alpha=0.18, zorder=2, linewidth=0)
ax.plot(xs, yhat, color=OBS_BLUE, lw=1.55, zorder=4, label="OLS")
mean_ph = float(np.mean(t_ph[ok])); mean_cue = float(np.mean(t_cue[ok]))
ax.plot(xs, mean_cue + 0.03 * (xs - mean_ph), color=PRIOR_RED, lw=1.4, ls="--", zorder=4, label="Prior")
ax.scatter([mean_ph], [mean_cue], s=28, facecolors="white", edgecolors=PRIOR_RED, linewidths=1.0, zorder=5)
ax.legend(loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
ax.set_xlabel("Site pH"); ax.set_ylabel("Site CUE")
letter(ax, "d", x=-0.08, y=1.04)
FIG1D = dict(n=int(ok.sum()), r=float(sl.rvalue), slope=float(sl.slope), mean_ph=mean_ph, mean_cue=mean_cue)
save(fig, "Fig1_observation_foundation")

# =============================================================================
# Fig. 2 — corrected global maps (per cropland ha), bivariate a–f
# =============================================================================
# Five-row layout: maps a/b, colorbars a/b, maps c/d, colorbar c + 3×3 under d, zooms e/f.
# Color bars and the bivariate legend sit in slots below the Robinson globes, never inside the ellipse.
fig = plt.figure(figsize=(7.6, 9.05))
gs = GridSpec(5, 2, figure=fig, height_ratios=[1.00, 0.20, 1.00, 0.62, 1.12], width_ratios=[1, 1],
              hspace=0.12, wspace=0.10, left=0.06, right=0.98, top=0.98, bottom=0.112)
ALK_COL = "#b9c7d6"
DPH_BINS = [-1.2, -0.4, -0.2, -0.1, 0.0]
ax = add_map(fig, gs[0, 0])
classed(ax, np.where(crop & alk, 1.0, np.nan), [0.5, 1.5], [ALK_COL])
classed(ax, np.where(hl, dph, np.nan), DPH_BINS, PURD_DPH)
letter(ax, "a")
# Colorbar + standalone ΔpH>0 swatch in the under-map row (off the globe).
host_a = fig.add_subplot(gs[1, 0]); host_a.set_axis_off()
cax_a = host_a.inset_axes([0.02, 0.50, 0.56, 0.42])
discrete_cbar_axes(cax_a, PURD_DPH, DPH_BINS, DPH)
sw = host_a.inset_axes([0.66, 0.50, 0.08, 0.42])
sw.add_patch(Rectangle((0, 0), 1, 1, color=ALK_COL, lw=0.45, ec=INK))
sw.set_xlim(0, 1); sw.set_ylim(0, 1); sw.set_xticks([]); sw.set_yticks([])
for _sp in sw.spines.values():
    _sp.set_visible(False)
host_a.text(0.76, 0.70, "ΔpH > 0", transform=host_a.transAxes,
            fontsize=7.5, fontfamily="Times New Roman", color=INK, ha="left", va="center")

CHEM_BINS = [0, 0.1, 0.5, 2, 5, 15, 60]
MIC_BINS = [0, 0.1, 0.25, 0.5, 1, 2.5, 8]
ax = add_map(fig, gs[0, 1])
classed(ax, np.where(hl, chem_i, np.nan), CHEM_BINS, CHEM_COLS); letter(ax, "b")
slim_cbar_in_slot(fig, gs[1, 1], CHEM_COLS, CHEM_BINS, r"Chemical SIC loss ($\mathrm{Mg\ C\ ha^{-1}}$)", y0=0.50, height=0.42)
ax = add_map(fig, gs[2, 0])
classed(ax, np.where(hl, mic_i, np.nan), MIC_BINS, MIC_COLS); letter(ax, "c")
# Panel-c colorbar sits at the top of the taller slot, just under globe c (3×3 under d needs the height).
slim_cbar_in_slot(fig, gs[3, 0], MIC_COLS, MIC_BINS, r"Microbial SOC loss ($\mathrm{Mg\ C\ ha^{-1}}$)",
                  y0=0.68, height=0.22)

ax = add_map(fig, gs[2, 1])
sel = hl & np.isfinite(chem_i) & np.isfinite(mic_i)
qx = np.nanquantile(chem_i[sel], [1 / 3, 2 / 3]); qy = np.nanquantile(mic_i[sel], [1 / 3, 2 / 3])
bi = np.full(len(chem), np.nan); bi[sel] = np.digitize(mic_i[sel], qy) * 3 + np.digitize(chem_i[sel], qx)
bi_cols = [BIVAR[y][x] for y in range(3) for x in range(3)]
classed(ax, bi, list(np.arange(-0.5, 9.5, 1.0)), bi_cols); add_boxes(ax, lw=0.50, index=True); letter(ax, "d")

def bivar_legend_below(fig, spec, qx, qy):
    """Numeric-only 3×3 (no H/M/L), centered under globe d, entirely outside the ellipse."""
    host = fig.add_subplot(spec)
    host.set_axis_off()
    fw, fh = fig.get_size_inches()
    bbox = host.get_position()
    left_lab, bot_lab, top_pad = 0.50, 0.38, 0.03
    # Wide enough for three numeric x ticks (0.02–0.78 is long); height kept inside the slot.
    avail_h = bbox.height * fh - top_pad - bot_lab
    avail_w = bbox.width * fw * 0.80
    grid_w_in = min(1.85, avail_w)
    grid_h_in = min(0.92, max(0.72, avail_h))
    gw, gh = grid_w_in / fw, grid_h_in / fh
    gx = bbox.x0 + bbox.width / 2 - gw / 2
    gy = bbox.y1 - top_pad / fh - gh
    if gy - bot_lab / fh < bbox.y0 + 0.004:
        grid_h_in = (bbox.y1 - bbox.y0) * fh - top_pad - bot_lab - 0.02
        gh = grid_h_in / fh
        gy = bbox.y1 - top_pad / fh - gh
    leg = fig.add_axes([gx, gy, gw, gh])
    leg.set_facecolor("white")
    for y in range(3):
        for x in range(3):
            leg.add_patch(Rectangle((x, y), 1, 1, color=BIVAR[y][x], lw=0.25, ec=INK))
    leg.set_xlim(0, 3); leg.set_ylim(0, 3)
    xt = [f"<{qx[0]:.2f}", f"{qx[0]:.2f}–{qx[1]:.2f}", f">{qx[1]:.2f}"]
    yt = [f"<{qy[0]:.2f}", f"{qy[0]:.2f}–{qy[1]:.2f}", f">{qy[1]:.2f}"]
    leg.set_xticks([0.5, 1.5, 2.5]); leg.set_yticks([0.5, 1.5, 2.5])
    leg.set_xticklabels(xt, fontsize=7.5, fontfamily="Times New Roman")
    leg.set_yticklabels(yt, fontsize=7.5, fontfamily="Times New Roman")
    leg.set_xlabel(r"Chemical ($\mathrm{Mg\ C\ ha^{-1}}$)", fontsize=7.5, labelpad=3.0, fontfamily="Times New Roman")
    leg.set_ylabel(r"Microbial ($\mathrm{Mg\ C\ ha^{-1}}$)", fontsize=7.5, labelpad=8.0, fontfamily="Times New Roman")
    leg.tick_params(axis="x", length=0, pad=2.0)
    leg.tick_params(axis="y", length=0, pad=3.0)
    for sp in leg.spines.values():
        sp.set_linewidth(0.4)
        sp.set_visible(True)
    return leg
_BIVAR_LEG = bivar_legend_below(fig, gs[3, 1], qx, qy)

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
    ax = fig.add_subplot(gs[4, k], projection=ccrs.PlateCarree()); mapax_on(ax, ext)
    classed(ax, dom, list(np.arange(-0.5, 12.5, 1.0)), DOM_COLS)
    add_inset_vectors(ax)
    ax.set_extent(ext, ccrs.PlateCarree())
    if lab == "f":
        ax.plot([NCP_EXT[0], NCP_EXT[1]], [33.0, 33.0], transform=ccrs.PlateCarree(),
                color="#4a5568", lw=0.50, ls=(0, (3, 2)), zorder=11, solid_capstyle="butt",
                path_effects=[withStroke(linewidth=1.4, foreground="white")])
        # Tiny 33°N label on the gray sea at the right-hand end of the line, inside the frame.
        ax.text(0.97, (33.0 - NCP_EXT[2]) / (NCP_EXT[3] - NCP_EXT[2]) + 0.018,
                "33°N", transform=ax.transAxes, fontsize=7.5, fontfamily="Times New Roman",
                color="#4a5568", ha="right", va="bottom", zorder=12,
                path_effects=[withStroke(linewidth=2.0, foreground="white")])
    letter(ax, lab)
    # Both place names right-aligned inside the upper-right of the axes, like 2e.
    ax.text(0.97, 0.96, nm_, transform=ax.transAxes, fontsize=8.5, fontweight="bold",
            fontfamily="Times New Roman", color=INK, ha="right", va="top", zorder=12,
            clip_on=True,
            bbox=dict(boxstyle="round,pad=0.12", facecolor="white", edgecolor="none", alpha=0.75))
    if k == 0:
        leg = fig.add_axes([0.25, 0.015, 0.50, 0.080]); leg.set_zorder(20)
        leg.set_facecolor("white")
        for i, (colc, colm) in enumerate(zip(CHEM_DOM_COLS, MIC_DOM_COLS)):
            leg.add_patch(Rectangle((i, 1), 1, 1, color=colc, lw=0.2, ec=INK))
            leg.add_patch(Rectangle((i, 0), 1, 1, color=colm, lw=0.2, ec=INK))
        leg.set_xlim(0, 6); leg.set_ylim(0, 2)
        leg.set_yticks([0.5, 1.5]); leg.set_yticklabels(["Microbial", "Chemical"], fontsize=8.0)
        mid = [f"{I_BINS[i]:g}–{I_BINS[i+1]:g}" for i in range(6)]
        leg.set_xticks(np.arange(6)+0.5); leg.set_xticklabels(mid, fontsize=7.5)
        leg.set_xlabel(r"Combined loss ($\mathrm{Mg\ C\ ha^{-1}}$)", fontsize=8.5, labelpad=2)
        leg.tick_params(length=0, pad=1.0)
        for sp in leg.spines.values():
            sp.set_linewidth(0.5)
            sp.set_visible(True)
save_fig2_with_legend_crop(fig, "Fig2_global_pathways")
FIG2_TERTILES = dict(chem=list(map(float, qx)), mic=list(map(float, qy)))
FIG2_INTENSITY_BINS = I_BINS

# =============================================================================
# Fig. 3 (was Fig. 4) — national and scenario budgets
# =============================================================================
fig = plt.figure(figsize=(7.4, 7.05))
gs = GridSpec(2, 2, figure=fig, height_ratios=[1, 1], width_ratios=[1.15, 0.85],
              hspace=0.36, wspace=0.32, left=0.18, right=0.98, top=0.90, bottom=0.08)
top10 = R5["countries_top15"][:10]
TOP2 = [r["iso"] for r in R5["countries_top15"][:2]]
TOP3 = ["CHN", "IND", "USA"]
shared_handles = [Patch(fc=CORAL, ec=INK, lw=0.3, label="Chemical SIC"),
                  Patch(fc=TEAL, ec=INK, lw=0.3, label="Microbial SOC")]
fig.legend(handles=shared_handles, loc="upper center", ncol=2, frameon=False,
           fontsize=8.5, prop={"family": "Times New Roman"},
           handletextpad=0.4, columnspacing=1.6, borderaxespad=0.2)
ax = fig.add_subplot(gs[0, 0])
names = [r["name"] for r in top10][::-1]; chem_b = [r["chem_loss_Pg"] for r in top10][::-1]
mic_b = [r["mic_loss_Pg"] for r in top10][::-1]; areas = [r["area_cropw_Mkm2"] for r in top10][::-1]
isos = [r["iso"] for r in top10][::-1]; yy = np.arange(len(names))
ax.barh(yy, chem_b, color=CORAL, edgecolor=INK, lw=0.25, height=0.68, label="Chemical SIC")
ax.barh(yy, mic_b, left=chem_b, color=TEAL, edgecolor=INK, lw=0.25, height=0.68, label="Microbial SOC")
ax.set_yticks(yy); ax.set_yticklabels(names)
for tick, code in zip(ax.get_yticklabels(), isos):
    tick.set_color(INK)
    if code in TOP3: tick.set_fontweight("bold")
ax.set_xlabel("Carbon loss, 0–30 cm (Pg C)")
ax.set_xlim(0, max(m + c for m, c in zip(mic_b, chem_b)) * 1.18)
letter(ax, "a", x=-0.16, y=1.02)
FIG3A_AREAS = {iso: float(a) for iso, a in zip(isos[::-1], areas[::-1])}

ax = fig.add_subplot(gs[0, 1])
Hd = R5["headline"]
PC = HM["585"]["pH_class"]; klass = ["pH<6.5", "6.5–7.5", "pH>7.5"]
cats = [k.replace("pH<", "pH < ").replace("pH>", "pH > ") for k in klass]
x = np.arange(3); w = 0.36
cv = [PC[k]["chem_loss_Pg"] for k in klass]; mv = [PC[k]["mic_loss_Pg"] for k in klass]
ax.bar(x - w / 2, cv, w, color=CORAL, edgecolor=INK, lw=0.3, zorder=2)
ax.bar(x + w / 2, mv, w, color=TEAL, edgecolor=INK, lw=0.3, zorder=2)
FIG3B = []
for k, c_, m_ in zip(klass, cv, mv):
    dom, sh = ("microbial", m_ / (c_ + m_)) if m_ > c_ else ("chemical", c_ / (c_ + m_))
    FIG3B.append(dict(klass=k, area=float(PC[k]["cropw_Mkm2"]), chem=float(c_), mic=float(m_),
                      pct=float(100 * sh), dom=dom))
ax.set_ylim(0, 1.78); ax.set_xlim(-0.6, 2.6)
ax.set_xticks(x); ax.set_xticklabels(cats); ax.set_ylabel("Carbon loss, 0–30 cm (Pg C)")
ax.set_xlabel("Background topsoil pH class")
for i, rec in enumerate(FIG3B):
    col = TEAL if rec["dom"] == "microbial" else CORAL
    ax.text(i, 1.74, f"{rec['pct']:.0f}%\n{rec['dom']}", ha="center", va="top", fontsize=8.5,
            fontfamily="Times New Roman", color=col)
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
ax.set_xticks(xx); ax.set_xticklabels([SSP_LBL[s] for s in SSPs])
ax.set_ylabel("Carbon loss, 0–30 cm (Pg C)"); ax.set_ylim(0, max(max(cf_hi), max(mic_hi)) * 1.15)
letter(ax, "c", x=-0.12, y=1.05)

ax = fig.add_subplot(gs[1, 1])
TOP3_LBL = {"CHN": "CN", "IND": "IN", "USA": "US"}
w3 = 0.20
for j, code in enumerate(TOP3):
    rows_ = [next((r for r in R[s]["countries_top15"] if r["iso"] == code), {}) for s in SSPs]
    ch_ = [r.get("chem_loss_Pg", 0) for r in rows_]; mi_ = [r.get("mic_loss_Pg", 0) for r in rows_]
    pos = xx + (j - 1) * 0.28
    ax.bar(pos, ch_, w3, color=CORAL, edgecolor=INK, lw=0.3)
    ax.bar(pos, mi_, w3, bottom=ch_, color=TEAL, edgecolor=INK, lw=0.3)
    tots = [c_ + m_ for c_, m_ in zip(ch_, mi_)]
    for p_, tot in zip(pos, tots):
        ax.text(p_, tot + 0.008, TOP3_LBL[code], ha="center", va="bottom", fontsize=7.0,
                fontfamily="Times New Roman", color=INK, fontweight="normal")
ax.set_xticks(xx); ax.set_xticklabels([SSP_LBL[s] for s in SSPs])
ax.set_ylabel("Carbon loss, 0–30 cm (Pg C)")
ax.set_ylim(0, 0.65)
letter(ax, "d", x=-0.14, y=1.05)
save(fig, "Fig3_countries_budgets")

# =============================================================================
# Fig. 4 (was Fig. 3) — prior–observation tension and microbial-term bounds (no outer frames)
# =============================================================================
fig = plt.figure(figsize=(7.5, 8.4))
gs = GridSpec(3, 2, figure=fig, left=0.20, right=0.97, top=0.97, bottom=0.08, hspace=0.50, wspace=0.50,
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
letter(ax_b, "b", x=-0.50, y=1.10)
FIG4B = dict(n=int(BB["n_cells"]), n_eff=float(BB["none"]["block5deg"]["n_eff"]))

ax = fig.add_subplot(gs[1, 0])
CF = N22["prior_vs_observed_585"]
cf_vals = [CF["headline_mid_prior_Pg"], CF["site_rescaled_Pg"], CF["partial_rescaled_Pg"]]
cf_comb = [Hd["combined_loss_0_30_Pg"], CF["combined_with_site_slope_Pg"], CF["combined_with_partial_slope_Pg"]]
ax.bar(range(3), cf_vals, color=[sign_color(v) for v in cf_vals], edgecolor=INK, lw=0.35, width=0.62)
ax.axhline(0, color=INK, lw=0.7)
ax.set_xticks(range(3)); ax.set_xticklabels(["Mid prior\n(+0.03)", "Tao site\nslope", "Cropland\npartial slope"])
ax.set_ylabel("Microbial ΔSOC (Pg C)")
nets = [max(float(c), 0.0) for c in cf_comb]
ax.set_ylim(min(cf_vals) - 0.55, max(cf_vals) + 1.20)
ax.text(1.0, max(cf_vals) + 0.92, "Combined net loss (Pg C)", ha="center", va="bottom",
        fontsize=7.5, fontfamily="Times New Roman", color=QUIET)
for i, n_ in enumerate(nets):
    ax.text(i, max(cf_vals) + 0.42, f"{n_:.2f}", ha="center", va="bottom", fontsize=8.5,
            fontfamily="Times New Roman", color=INK)
letter(ax, "c", x=-0.30, y=1.10)
FIG4C = dict(mic=[float(v) for v in cf_vals], net=nets)

ax = fig.add_subplot(gs[1, 1])
slopes = [0.015, 0.03, 0.05]; eks = ["eps_low", "eps_mid", "eps_high"]; sks = ["low", "mid", "high"]
mat = np.array([[R5["sensitivity_grid"][f"{sk}_{ek}"]["headline_microbial_dSOC_Pg"] for ek in eks] for sk in sks])
cmap_loss = LinearSegmentedColormap.from_list("loss", ["#0d3b3a", "#2a6f6a", "#e6f0ee"])
im = ax.imshow(mat, cmap=cmap_loss, aspect="auto", vmin=-2.0, vmax=0)
for i in range(3):
    for j in range(3):
        ax.text(j, i, fmt_minus(mat[i, j], 2), ha="center", va="center", fontsize=9.0,
                fontfamily="Times New Roman", color="white" if mat[i, j] < -1.0 else INK)
ax.set_xticks(range(3)); ax.set_xticklabels(["0.5", "≈1.00", "1.5"])
ax.set_xlabel(r"Elasticity $\varepsilon$")
ax.set_yticks(range(3)); ax.set_yticklabels(["0.015", "0.03 (mid)", "0.05"])
ax.set_ylabel(r"Malik slope $\beta$ ($\mathrm{pH^{-1}}$)")
cb = plt.colorbar(im, ax=ax, fraction=0.05, pad=0.03)
cb.set_label("Pg C")
cb.ax.tick_params(labelsize=8.0)
letter(ax, "d", x=-0.30, y=1.10)

ax = fig.add_subplot(gs[2, 0])
PW = N22["piecewise_prior_585"]
pw_keys = ["linear_beta+0.03", "pHopt7.0_beta_above+0.00", "pHopt7.0_beta_above-0.03", "pHopt6.5_beta_above+0.00", "pHopt6.5_beta_above-0.03"]
pw_labs = ["Linear\n+0.03",
           "opt 7.0\nβ = 0",
           "opt 7.0\nβ = \u22120.03",
           "opt 6.5\nβ = 0",
           "opt 6.5\nβ = \u22120.03"]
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
ax.axhline(0, color=INK, lw=0.6)
ax.set_xticks(range(5)); ax.set_xticklabels(pw_labs, fontsize=7.5)
ax.set_xlabel("Prior setting (optimum pH and " + r"$\beta_{\mathrm{above}}$" + ")")
ax.set_ylabel("Microbial ΔSOC (Pg C)"); ax.set_ylim(-0.95, 0.85)
ax.legend(handles=[Patch(fc=c, ec=INK, lw=0.3, label=l) for c, l in zip(ccols, classes)] +
          [plt.Line2D([], [], color=INK, lw=1.2, label="net")],
          loc="upper left", frameon=True, fancybox=False, edgecolor="#ccc", ncol=2)
letter(ax, "e", x=-0.30, y=1.10)
FIG4E_NET = [float(PW[k]["mic_dSOC_Pg"]) for k in pw_keys]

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
ax.set_xticks(range(4)); ax.set_xticklabels(labs_t)
ax.set_ylabel("Microbial SOC loss (Pg C)")
ax.set_ylim(0, max(max(hi_t), max(step_t)) * 1.18)
ax.legend(loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "f", x=-0.30, y=1.10)
FIG4F = dict(ramp=[float(v) for v in ramp_t], frac=[float(v) for v in fracs], step=[float(v) for v in step_t])
save(fig, "Fig4_prior_tension_bounds")

# =============================================================================
# Fig. 5 — robustness
# =============================================================================
fig = plt.figure(figsize=(7.4, 6.90))
gs = GridSpec(4, 3, figure=fig, height_ratios=[0.80, 0.80, 0.20, 1.22], width_ratios=[1, 1, 1],
              hspace=0.18, wspace=0.38, left=0.24, right=0.98, top=0.96, bottom=0.08)
rows_a, rows_b = [], []; FIG5A_N, FIG5B_N = {}, {}
for key, lab in [("all_sites", "All Tao sites"), ("China_broad", "China region sites"), ("fr_gt_0.3", "Cropland fraction > 0.30"),
                 ("fr_le_0.3", "Cropland fraction ≤ 0.30"), ("cropland_Nin_ge_median", r"High fertilizer N ($N_{\mathrm{in}}$)"),
                 ("cropland_Nin_lt_median", r"Low fertilizer N ($N_{\mathrm{in}}$)")]:
    r = EXP["tao_pH_CUE_strata"].get(key)
    if r and r.get("slope") is not None:
        rows_a.append((lab, r["slope"], r.get("ci95"), False))
        if r.get("n") is not None:
            FIG5A_N[lab] = int(r["n"])
GBB = N22["grid_block_bootstrap_585"]
for code, lab in [("CHN", "China acidifying cropland"), ("IND", "India acidifying cropland"),
                  ("USA", "United States acidifying cropland")]:
    r = GBB[code]["block2deg"]
    rows_b.append((lab, r["slope"], r["ci95_pct"], False))
    FIG5B_N[lab] = int(r["n_cells"])
FXLIM = (-0.22, 0.055)
ax_a = fig.add_subplot(gs[0, :]); forest_panel(ax_a, rows_a, show_xlabel=False, xlim=FXLIM); ax_a.tick_params(labelbottom=False)
letter(ax_a, "a", x=-0.16, y=1.08)
ax_b = fig.add_subplot(gs[1, :], sharex=ax_a); forest_panel(ax_b, rows_b, show_xlabel=False, xlim=FXLIM)
ax_b.set_xlabel("pH–CUE slope", labelpad=3)
letter(ax_b, "b", x=-0.16, y=1.08)
ax = fig.add_subplot(gs[3, 0])
frs = N22["fr_threshold_shares_585"]; xs_ = [r["fr_gt"] for r in frs]
ax.plot(xs_, [r["chem_SIC_0_30_Pg"] for r in frs], "-s", color=CORAL, lw=1.5, ms=5, label="Chemical SIC")
ax.plot(xs_, [r["mic_loss_Pg"] for r in frs], "-o", color=TEAL, lw=1.5, ms=5, label="Microbial SOC")
ax.axvline(0.01, color="#aaa", lw=0.7, ls="--"); ax.set_ylim(0, None)
ax.set_xlabel("Cropland fraction threshold"); ax.set_ylabel("Carbon loss (Pg C)")
ax.legend(loc="lower left", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "c", x=-0.30, y=1.08)
wm = EXP["wosis_microbial_nearest_match"]["tao_wosis"]
ok_disp = np.isfinite(w_ph) & np.isfinite(w_sic) & (w_sic >= 0)
frac_w = float(np.nansum(w_sic[ok_disp] > 0) / ok_disp.sum()); frac_m = float(wm["frac_SIC_gt0"])
ax = fig.add_subplot(gs[3, 1])
ax.bar([0, 1], [frac_w, frac_m], color="#c45c48", edgecolor=INK, lw=0.35, width=0.55, label="SIC > 0")
ax.bar([0, 1], [1 - frac_w, 1 - frac_m], bottom=[frac_w, frac_m], color="#d9dce0", edgecolor=INK, lw=0.35, width=0.55, label="SIC = 0")
ax.set_xticks([0, 1]); ax.set_xticklabels(["All WoSIS", "Matched Tao"])
ax.set_ylabel("Fraction"); ax.set_ylim(0, 1.2); ax.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0]); ax.set_xlim(-0.55, 1.55)
ax.set_title("SIC presence", fontsize=8.5, pad=8, color=INK, fontfamily="Times New Roman")
ax.legend(loc="upper center", ncol=2, frameon=False, fontsize=7.5,
          prop={"family": "Times New Roman"}, handletextpad=0.35, columnspacing=1.0,
          bbox_to_anchor=(0.5, 1.02))
letter(ax, "d", x=-0.28, y=1.16)
FIG5D = dict(frac_wosis=float(frac_w), frac_tao=float(frac_m), n_wosis=int(ok_disp.sum()), n_matched=int(wm["n_matched"]))
w_ok = np.isfinite(w_ph) & np.isfinite(w_sic)
wtree = cKDTree(np.c_[w_lon[w_ok].astype(float), w_lat[w_ok].astype(float)])
tok = np.isfinite(pts["tao_ph"]) & np.isfinite(pts["tao_cue"])
d_t, j_t = wtree.query(np.c_[pts["tao_lon"][tok].astype(float), pts["tao_lat"][tok].astype(float)], k=1)
keep = d_t <= 0.5; tt_ph = pts["tao_ph"][tok][keep]; tt_cue = pts["tao_cue"][tok][keep]
ax = fig.add_subplot(gs[3, 2])
ax.scatter(tt_ph, tt_cue, s=12, c=OBS_BLUE, edgecolors="white", linewidths=0.2, alpha=0.85, zorder=3)
xs = np.linspace(np.nanpercentile(tt_ph, 5), np.nanpercentile(tt_ph, 95), 60)
slm, yhat, lo, hi = ols_ci(tt_ph, tt_cue, xs)
ax.fill_between(xs, lo, hi, color=OBS_BLUE, alpha=0.16, linewidth=0, zorder=2)
ax.plot(xs, yhat, color=OBS_BLUE, lw=1.4, zorder=4)
mph, mcu = float(np.mean(tt_ph)), float(np.mean(tt_cue))
ax.plot(xs, mcu + 0.03 * (xs - mph), color=PRIOR_RED, lw=1.15, ls="--", zorder=4)
ax.set_xlabel("Matched site pH"); ax.set_ylabel("Matched site CUE")
ax.set_title("Matched CUE–pH", fontsize=8.5, pad=4, color=INK, fontfamily="Times New Roman")
ax.legend(handles=[plt.Line2D([], [], color=OBS_BLUE, lw=1.4, label="OLS"),
                   plt.Line2D([], [], color=PRIOR_RED, lw=1.15, ls="--", label="Prior")],
          loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc")
FIG5D["slope"] = float(wm["pH_CUE_on_matched"]["slope"])
save(fig, "Fig5_robustness")
# S1: sites on CUE grid + trait scatters, letters a–c
fig = plt.figure(figsize=(7.4, 7.0))
ax = fig.add_subplot([0.02, 0.535, 0.96, 0.425], projection=ccrs.Robinson())
mapax_on(ax)
classed(ax, cue, [0.1, 0.2, 0.25, 0.3, 0.35, 0.4, 0.55],
        ["#f4f1ea", "#e8d5c4", "#c9b06a", "#7a9e7e", "#2a6f6a", "#1b3a4b"])
ax.scatter(pts["yu_lon"], pts["yu_lat"], s=2.5, c=TEAL, alpha=0.45,
           transform=ccrs.PlateCarree(), zorder=3, linewidths=0,
           label="Yu fungi")
ax.scatter(pts["mb_lon"], pts["mb_lat"], s=9, c=SAND, edgecolors=INK, linewidths=0.2,
           transform=ccrs.PlateCarree(), zorder=4,
           label="Patoine MBC")
tok = np.isfinite(pts["tao_cue"])
ax.scatter(pts["tao_lon"][tok], pts["tao_lat"][tok], s=16, c=CORAL, edgecolors="white",
           linewidths=0.25, transform=ccrs.PlateCarree(), zorder=5,
           label="Tao CUE")
letter(ax, "a")
h_s1, l_s1 = ax.get_legend_handles_labels()
# Legend and colorbar fully below the Robinson globe (off South America).
leg_s1 = fig.add_axes([0.22, 0.498, 0.56, 0.028])
leg_s1.set_axis_off()
leg_s1.legend(h_s1, l_s1, loc="center", ncol=3, frameon=True, fancybox=False, edgecolor="#ccc",
              markerscale=1.05, handletextpad=0.35, borderpad=0.35, labelspacing=0.25,
              columnspacing=1.1, fontsize=8.0, prop={"family": "Times New Roman"})
cax = fig.add_axes([0.22, 0.470, 0.56, 0.014])
for i, col in enumerate(["#f4f1ea", "#e8d5c4", "#c9b06a", "#7a9e7e", "#2a6f6a", "#1b3a4b"]):
    cax.add_patch(Rectangle((i, 0), 1, 1, color=col, lw=0))
cax.set_xlim(0, 6); cax.set_ylim(0, 1); cax.set_yticks([])
cax.set_xticks(np.arange(1, 6))
cax.set_xticklabels(["0.2", "0.25", "0.3", "0.35", "0.4"], fontsize=8.0)
for sp in cax.spines.values():
    sp.set_visible(False)
cax.set_xlabel("Gridded CUE", fontsize=8.5, labelpad=2)

_fit_pe = [withStroke(linewidth=3.2, foreground="white")]
ax = fig.add_axes([0.08, 0.08, 0.34, 0.34])
y_ph, y_fung = pts["yu_ph"], pts["yu_fung"]
ok = np.isfinite(y_ph) & np.isfinite(y_fung)
hb1 = ax.hexbin(y_ph[ok], y_fung[ok], gridsize=40, cmap="cividis", mincnt=1, linewidths=0, rasterized=True)
sl = stats.linregress(y_ph[ok], y_fung[ok])
xs = np.linspace(np.nanpercentile(y_ph[ok], 2), np.nanpercentile(y_ph[ok], 98), 40)
ax.plot(xs, sl.intercept + sl.slope * xs, color=CORAL, lw=1.6, zorder=5, path_effects=_fit_pe)
ax.set_xlabel("pH (10′ at site)"); ax.set_ylabel("Fungal proportion")
cax_b = fig.add_axes([0.425, 0.08, 0.015, 0.34])
cb_b = plt.colorbar(hb1, cax=cax_b)
cb_b.set_label("Site count", fontsize=8.0)
cb_b.ax.tick_params(labelsize=7.0)
letter(ax, "b", x=-0.08, y=1.05)

ax = fig.add_axes([0.58, 0.08, 0.36, 0.34])
m_ph, m_mbc = pts["mb_ph"], pts["mb_mbc"]
ok = np.isfinite(m_ph) & np.isfinite(m_mbc) & (m_mbc > 0)
ax.scatter(m_ph[ok], np.log10(m_mbc[ok]), s=12, c=OBS_BLUE, edgecolors="white",
           linewidths=0.2, alpha=0.8)
sl = stats.linregress(m_ph[ok], np.log10(m_mbc[ok]))
xs = np.linspace(np.nanpercentile(m_ph[ok], 2), np.nanpercentile(m_ph[ok], 98), 40)
ax.plot(xs, sl.intercept + sl.slope * xs, color=CORAL, lw=1.6, zorder=5, path_effects=_fit_pe)
ax.set_xlabel("pH (10′ at site)"); ax.set_ylabel(r"$\mathrm{log}_{\mathrm{10}}$ MBC")
letter(ax, "c", x=-0.08, y=1.05)
save(fig, "FigS01_microbial_sites_traits")

# S2 HGB partial response only (associative ΔCUE–ΔMAOC panel removed in v22)
fig = plt.figure(figsize=(3.8, 3.3))
ax = fig.add_axes([0.20, 0.18, 0.74, 0.74])
hg = cd["CUE"]["cropland"]["hgb_partial"]
ax.plot(hg["grid_pH"], hg["pred"], color=TEAL, lw=1.6)
ax.axhline(0, color="#aaa", lw=0.4, ls="--")
ax.set_xlabel("pH"); ax.set_ylabel("HGB partial CUE response")
ax.set_xlim(3.5, 8.5)
ax.set_ylim(min(hg["pred"]) - 0.01, max(hg["pred"]) + 0.015)
save(fig, "FigS02_HGB_partial")

# S3: restructured Table S1 (ΔpH<0 vs ΔpH>0 vs net cropland); climate ΔMAOC/ΔPOC panel removed in v22
fig = plt.figure(figsize=(3.50, 3.55))
S3_LEDGER = None
ax = fig.add_axes([0.22, 0.22, 0.74, 0.70])
T = R5["tableS1_restructured"]
grp = [("Acidifying\nΔpH < 0", T["headline_dph_lt0"]["mic"], T["headline_dph_lt0"]["chem_net"]),
       ("Alkalinizing\nΔpH > 0", T["alkalinizing_dph_gt0"]["mic"], T["alkalinizing_dph_gt0"]["chem_net"]),
       ("All cropland\n(net)", T["all_cropland_net"]["mic"], T["all_cropland_net"]["chem_net"])]
xg = np.arange(3); w = 0.34
chem_s3 = [g[2] for g in grp]; mic_s3 = [g[1] for g in grp]
ax.bar(xg - w / 2, chem_s3, w, color=CORAL, edgecolor=INK, lw=0.3, label="Chemical ΔSIC (net)")
ax.bar(xg + w / 2, mic_s3, w, color=TEAL, edgecolor=INK, lw=0.3, label="Microbial ΔSOC")
ax.axhline(0, color=INK, lw=0.7); ax.set_xticks(xg); ax.set_xticklabels([g[0] for g in grp])
ax.set_ylabel("ΔC, 0–30 cm (Pg C)"); ax.set_ylim(-2.75, 1.05)
for x_, v in list(zip(xg - w / 2, chem_s3)) + list(zip(xg + w / 2, mic_s3)):
    lab = fmt_minus(v, 2) if v < 0 else f"+{v:.2f}"
    ax.text(x_, v + (-0.07 if v < 0 else 0.06), lab, ha="center",
            va="top" if v < 0 else "bottom", fontsize=8.0,
            fontfamily="Times New Roman", color=INK)
ax.legend(loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
save(fig, "FigS03_cropland_masks")

# S4: literature stocks only (Fu et al. 2025 values from notes/fu2025_necromass_lit_sensitivity.md); text panel removed
fig = plt.figure(figsize=(3.6, 3.5))
ax = fig.add_axes([0.22, 0.18, 0.72, 0.70])
labs4 = ["FNC", "BNC", "LPC"]; mids = [211, 71, 168]; los = [156, 59, 151]; his = [270, 88, 186]
ax.bar(range(3), mids, color=["#2a6f6a", "#5b9a8c", "#d4a373"], edgecolor=INK, lw=0.35, width=0.62)
ax.errorbar(range(3), mids, yerr=[np.subtract(mids, los), np.subtract(his, mids)], fmt="none", ecolor=INK, capsize=3, lw=0.8)
ax.set_xticks(range(3)); ax.set_xticklabels(labs4, fontsize=7); ax.set_ylabel("Reported topsoil stock (Pg C)")
ax.set_ylim(0, 300)
save(fig, "FigS09_necromass_stocks")

# S5: a top-15 countries; b climate bands for the top two
fig = plt.figure(figsize=(7.4, 5.6))
ax = fig.add_axes([0.20, 0.08, 0.42, 0.86])
top15 = R5["countries_top15"]
names = [r["name"] for r in top15][::-1]; chem_b = [r["chem_loss_Pg"] for r in top15][::-1]; mic_b = [r["mic_loss_Pg"] for r in top15][::-1]
areas = [r["area_cropw_Mkm2"] for r in top15][::-1]; isos = [r["iso"] for r in top15][::-1]; yy = np.arange(15)
ax.barh(yy, chem_b, color=CORAL, edgecolor=INK, lw=0.25, height=0.68, label="Chemical SIC")
ax.barh(yy, mic_b, left=chem_b, color=TEAL, edgecolor=INK, lw=0.25, height=0.68, label="Microbial SOC")
ax.set_yticks(yy); ax.set_yticklabels(names)
for tick, code in zip(ax.get_yticklabels(), isos):
    tick.set_color(INK); tick.set_fontweight("bold" if code in TOP3 else "normal")
ax.set_xlabel("Carbon loss, 0–30 cm (Pg C)")
ax.legend(loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
ax.set_xlim(0, max(m + c for m, c in zip(mic_b, chem_b)) * 1.18)
letter(ax, "a", x=-0.22, y=1.01)
ax = fig.add_axes([0.72, 0.14, 0.25, 0.76])
bands = ["Tropical", "Subtropical", "Temperate"]
for j, code in enumerate(TOP2):
    rows_ = {r["band"]: r for r in R5["climate_x_top2"][code]}
    bottom = 0
    for b in bands:
        v = rows_[b]["chem_loss_Pg"] + rows_[b]["mic_loss_Pg"]
        ax.bar(j, v, 0.55, bottom=bottom, color={"Tropical": "#e9c46a", "Subtropical": "#a8a29e", "Temperate": "#577590"}[b], edgecolor=INK, lw=0.3, label=b if j == 0 else None); bottom += v
ax.set_xticks(range(len(TOP2))); ax.set_xticklabels([next(r["name"] for r in top15 if r["iso"] == c) for c in TOP2], fontweight="bold")
ax.set_ylabel("Carbon loss (Pg C)")
ax.legend(loc="upper right", frameon=True, fancybox=False, edgecolor="#ccc", title="Climate band")
ax.set_ylim(0, ax.get_ylim()[1] * 1.20)
letter(ax, "b", x=-0.30, y=1.04)
save(fig, "FigS04_country_top15")

# S6: per-cropland-ha chem vs mic on acidifying-cropland cells (log axes) with region means
fig = plt.figure(figsize=(5.8, 5.1))
ax = fig.add_axes([0.16, 0.14, 0.66, 0.76])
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
ax.set_xlabel(r"$\mathrm{log}_{\mathrm{10}}$ chemical SIC loss (Mg C per cropland ha)")
ax.set_ylabel(r"$\mathrm{log}_{\mathrm{10}}$ microbial SOC loss (Mg C per cropland ha)")
ax.legend(loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
cax = fig.add_axes([0.86, 0.14, 0.03, 0.76])
cb = plt.colorbar(hb, cax=cax)
cb.set_label("Cell count")
cb.ax.tick_params(labelsize=8.0)
save(fig, "FigS06_chem_mic_hexbin")

# S7: N-intensity splits of acidifying-cropland grid slopes for the top two countries
fig = plt.figure(figsize=(7.2, 2.55))
for k, code in enumerate(TOP2):
    ax = fig.add_axes([0.18 + 0.46 * k, 0.22, 0.34, 0.60])
    rows_ = []
    for lab_k, lb in (("Nin_ge_med", "High fertilizer N"), ("Nin_lt_med", "Low fertilizer N")):
        r = GBB[code][lab_k]["block2deg"]
        rows_.append((lb, r["slope"], r["ci95_pct"], False))
    forest_panel(ax, rows_, show_xlabel=True, xlim=(-0.055, 0.045))
    ax.text(0.5, 1.03, next(r["name"] for r in top15 if r["iso"] == code),
            transform=ax.transAxes, ha="center", va="bottom", fontsize=9.5,
            fontweight="bold", fontfamily="Times New Roman", color=INK)
    letter(ax, "ab"[k], x=-0.22, y=1.16)
save(fig, "FigS07_N_intensity_slopes")

# S8: a unit-area intensity (Mg C per cropland ha) among top-15; b–d sensitivity matrices other SSPs
def _sens_matrix(ax, ssp_key, title):
    mat = np.array([[R[ssp_key]["sensitivity_grid"][f"{sk}_{ek}"]["headline_microbial_dSOC_Pg"] for ek in eks] for sk in sks])
    im = ax.imshow(mat, cmap=cmap_loss, aspect="auto", vmin=-2.0, vmax=0)
    for i in range(3):
        for j in range(3):
            ax.text(j, i, fmt_minus(mat[i, j], 2), ha="center", va="center", fontsize=9.0,
                    fontfamily="Times New Roman", color="white" if mat[i, j] < -1.0 else INK)
    ax.set_xticks(range(3)); ax.set_xticklabels(["0.5", "≈1.00", "1.5"])
    ax.set_xlabel(r"Elasticity $\varepsilon$")
    ax.set_yticks(range(3)); ax.set_yticklabels(["0.015", "0.03 (mid)", "0.05"])
    ax.set_ylabel(r"Malik slope $\beta$ ($\mathrm{pH^{-1}}$)")
    ax.set_title(title, fontsize=9.0, pad=4, color=INK, fontfamily="Times New Roman")
    return im
fig = plt.figure(figsize=(7.4, 6.2))
gs8 = GridSpec(2, 2, figure=fig, left=0.16, right=0.98, top=0.93, bottom=0.10, hspace=0.42, wspace=0.32)
ax = fig.add_subplot(gs8[0, 0])
rows = sorted([r for r in top15 if r["intensity_cropw_MgC_ha"]], key=lambda r: -r["intensity_cropw_MgC_ha"]["total"])[:10]
names = [r["name"] for r in rows][::-1]; ci_ = [r["intensity_cropw_MgC_ha"]["chem"] for r in rows][::-1]; mi_ = [r["intensity_cropw_MgC_ha"]["mic"] for r in rows][::-1]
isos = [r["iso"] for r in rows][::-1]; yy = np.arange(len(names))
ax.barh(yy, ci_, color=CORAL, edgecolor=INK, lw=0.25, height=0.65, label="Chemical SIC")
ax.barh(yy, mi_, left=ci_, color=TEAL, edgecolor=INK, lw=0.25, height=0.65, label="Microbial SOC")
ax.set_yticks(yy); ax.set_yticklabels(names)
for tick, code in zip(ax.get_yticklabels(), isos):
    tick.set_color(INK); tick.set_fontweight("normal")
ax.set_xlim(0, max(c + m for c, m in zip(ci_, mi_)) * 1.15)
ax.set_xlabel(r"Combined loss intensity ($\mathrm{Mg\ C\ ha^{-1}}$)")
ax.legend(loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
ax.set_title("SSP5-8.5", fontsize=9.0, pad=4, color=INK, fontfamily="Times New Roman")
letter(ax, "a", x=-0.30, y=1.12)
for k, (s_, pos) in enumerate((("126", gs8[0, 1]), ("245", gs8[1, 0]), ("370", gs8[1, 1]))):
    a_ = fig.add_subplot(pos); _sens_matrix(a_, s_, SSP_LBL[s_]); letter(a_, "bcd"[k], x=-0.16, y=1.14)
save(fig, "FigS05_intensity_sensitivity")

# ---- Fig. S9 comparable pH-stratified partial slopes (not site or national OLS)
STR=N22["pH_stratified_partial_v24"]
fig, ax=plt.subplots(figsize=(6.5,3.2)); fig.subplots_adjust(left=.28,right=.96,bottom=.22,top=.90)
s8_rows=[]
for key, lab in (("all", "All cropland"), ("pH_lt6.5", "pH < 6.5"), ("pH_ge6.5", "pH ≥ 6.5")):
    r=STR[key]
    s8_rows.append((lab, r["slope"], r["ci95_pct"], False))
forest_panel(ax, s8_rows, show_xlabel=False, xlim=(-0.04, 0.04))
ax.set_xlabel(r"Partial pH–CUE slope ($\mathrm{pH^{-1}}$)")
save(fig, "FigS08_pH_stratified_partial")

# ---- figure-side numbers
(FIG / "fig_numbers_v30.json").write_text(json.dumps(dict(
    fig1c_pct_SIC_gt0=FIG1C_PCT, fig1c_n=FIG1C_N, fig1d=FIG1D,
    fig2_tertiles_per_cropland_ha=FIG2_TERTILES,
    fig3a_areas=FIG3A_AREAS, fig3b=FIG3B,
    fig4b=FIG4B, fig4c=FIG4C, fig4e_net=FIG4E_NET, fig4f=FIG4F,
    fig5a_n=FIG5A_N, fig5b_n=FIG5B_N, fig5d=FIG5D,
    S3_ledger=S3_LEDGER, top2=TOP2,
), indent=1, ensure_ascii=False))
(FIG / "font_preview_v30.json").write_text(json.dumps(FONT_AUDIT, indent=2), encoding="utf-8")
print("Finished v30 polish figures →", FIG)
for _k, _v in FONT_AUDIT.items():
    print(f"  font-audit {_k}: min { _v['min_pt_at_print'] } pt at {_v['preview_cm']} cm (fig {_v['min_pt_in_fig']} pt, width {_v['fig_w_in']} in)")
