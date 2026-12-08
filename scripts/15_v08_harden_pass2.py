#!/usr/bin/env python3
"""Hardening pass 2: Fig4a → country Top-10; ExtFig7 climate-band Tao scatters
+ cropland-intensity / grid land-use site–grid slope diagnostics.
Numbers locked to numbers_v03 / country_dualhit_top15_v08 / maps_v02.
No concept diagrams.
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
import cartopy.crs as ccrs
import cartopy.feature as cfeat
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Rectangle

ROOT = Path("/workspace/soil_microbe")
SG = Path("/workspace/soil_global")
OUT = ROOT / "out"
FIG = ROOT / "figs" / "v08_huang_style"
FIG.mkdir(parents=True, exist_ok=True)

mpl.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 7.0,
    "axes.linewidth": 0.55, "axes.labelsize": 7.0, "axes.titlesize": 8.0,
    "xtick.labelsize": 6.0, "ytick.labelsize": 6.0,
    "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.dpi": 300,
    "legend.frameon": False,
    "axes.spines.top": False, "axes.spines.right": False,
    "figure.facecolor": "white",
})
GREY = "#cfd4da"; INK = "#1f2933"; CORAL = "#c45c48"
INDIGO = "#3d5a80"; SLATE = "#4a5568"; SAND = "#d4a373"
TEALSOFT = "#5b8a72"; NAVY = "#1b3a4b"; CREAM = "#f4f1ea"
CLIM_COLS = {"Subtropical": SAND, "Temperate": TEALSOFT, "Boreal+": INDIGO}

NUM = json.loads((OUT / "numbers_v03.json").read_text())
CT = json.loads((OUT / "country_dualhit_top15_v08.json").read_text())
HD = json.loads((OUT / "hardening_diagnostics_v08.json").read_text())
maps = np.load(OUT / "maps_v02_ssp585.npz")
geo = np.load(ROOT / "data_aligned/cell_geo_meta.npz")
pts = np.load(OUT / "points_v08_bundle.npz")
mask = np.load(SG / "out/v4/mask.npy")
H, W = mask.shape
nin = np.load(SG / "out/v10/Nin_585_2020_2050.npz")
fr = nin["fr"].astype(np.float64)

h = NUM["headline_SSP585_crop_x_acid"]
cd = NUM["covariate_diagnostics_v03"]
dual = maps["dual"].astype(bool)
micl = np.where(np.isfinite(maps["dsoc_mic"]), -maps["dsoc_mic"].astype(np.float64), np.nan)
chem = maps["chem_sic_loss_0_30"].astype(np.float64)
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


def clim_label(la):
    a = abs(float(la))
    if a < 23.5:
        return "Tropical"
    if a < 35:
        return "Subtropical"
    if a < 50:
        return "Temperate"
    return "Boreal+"


def boot_slope(x, y, nboot=2000, seed=42):
    rng_l = np.random.default_rng(seed)
    n = len(x)
    slopes = np.empty(nboot)
    for i in range(nboot):
        idx = rng_l.integers(0, n, n)
        slopes[i] = stats.linregress(x[idx], y[idx]).slope
    return float(np.percentile(slopes, 2.5)), float(np.percentile(slopes, 97.5))


# ---- Tao site diagnostics ----
t_ph = pts["tao_ph"].astype(float)
t_cue = pts["tao_cue"].astype(float)
t_lon = pts["tao_lon"].astype(float)
t_lat = pts["tao_lat"].astype(float)
ok = np.isfinite(t_ph) & np.isfinite(t_cue)
tree = cKDTree(np.c_[lon.astype(float), lat.astype(float)])
_, ii = tree.query(np.c_[t_lon[ok], t_lat[ok]])
fr_s = fr[ii]
clim = np.array([clim_label(a) for a in t_lat[ok]])
ph_ok = t_ph[ok]; cue_ok = t_cue[ok]

site_rows = {}
sl_all = stats.linregress(ph_ok, cue_ok)
ci_all = boot_slope(ph_ok, cue_ok)
site_rows["all_sites"] = {"n": int(ok.sum()), "slope": float(sl_all.slope), "r": float(sl_all.rvalue),
                          "p": float(sl_all.pvalue), "ci95": list(ci_all)}

for thr, key in [(0.3, "fr_gt_0.3"), (0.3, "fr_le_0.3")]:
    pass
hi = fr_s > 0.3
lo = fr_s <= 0.3
for name, sel in [("fr_gt_0.3", hi), ("fr_le_0.3", lo)]:
    sl = stats.linregress(ph_ok[sel], cue_ok[sel])
    ci = boot_slope(ph_ok[sel], cue_ok[sel], seed=hash(name) % 10_000)
    site_rows[name] = {"n": int(sel.sum()), "slope": float(sl.slope), "r": float(sl.rvalue),
                       "p": float(sl.pvalue), "ci95": list(ci),
                       "fr_mean": float(np.mean(fr_s[sel]))}

clim_rows = {}
for b in ["Subtropical", "Temperate", "Boreal+"]:
    sel = clim == b
    if sel.sum() < 8:
        continue
    sl = stats.linregress(ph_ok[sel], cue_ok[sel])
    ci = boot_slope(ph_ok[sel], cue_ok[sel], seed=abs(hash(b)) % 10_000)
    clim_rows[b] = {"n": int(sel.sum()), "slope": float(sl.slope), "r": float(sl.rvalue),
                    "p": float(sl.pvalue), "ci95": list(ci)}

grid_rows = {
    "cropland_raw": {"slope": cd["CUE"]["cropland"]["raw_ols_slope"],
                     "n": cd["CUE"]["cropland"]["multivariate"]["n"]},
    "cropland_partial": {"slope": cd["CUE"]["cropland"]["multivariate"]["partial_pH_slope"],
                         "n": cd["CUE"]["cropland"]["multivariate"]["n"]},
    "noncropland_raw": {"slope": cd["CUE"]["noncropland"]["raw_ols_slope"],
                        "n": cd["CUE"]["noncropland"]["multivariate"]["n"]},
    "noncropland_partial": {"slope": cd["CUE"]["noncropland"]["multivariate"]["partial_pH_slope"],
                            "n": cd["CUE"]["noncropland"]["multivariate"]["n"]},
}

diag = {
    "version": "v08_harden_pass2",
    "note": "Diagnostics only; headline Pg locked to numbers_v03. All Tao paired sites fall on fr>0.01 cells; intensity split uses fr=0.3.",
    "tao_climate_scatters": clim_rows,
    "tao_crop_intensity": site_rows,
    "grid_landuse_CUE": grid_rows,
    "Malik_prior": 0.03,
}
(OUT / "hardening_extfig7_v08.json").write_text(json.dumps(diag, indent=2))

# =============================================================================
# Fig4 rebuild — a = Top-10 countries; b/c/d retained spirit
# =============================================================================
top10 = CT["top15_dual"][:10]
fig = plt.figure(figsize=(7.6, 7.2))

ax = fig.add_axes([0.22, 0.54, 0.42, 0.40])
names = [r["name"] for r in top10][::-1]
chem_b = [r["chem_loss_Pg"] for r in top10][::-1]
mic_b = [r["mic_loss_Pg"] for r in top10][::-1]
yy = np.arange(len(names))
ax.barh(yy + 0.18, mic_b, 0.34, color=INDIGO, edgecolor=INK, lw=0.3, label="Microbial SOC loss")
ax.barh(yy - 0.18, chem_b, 0.34, color=CORAL, edgecolor=INK, lw=0.3, label="Chemical SIC loss")
ax.set_yticks(yy); ax.set_yticklabels(names, fontsize=6.5)
ax.set_xlabel("Pg C on dual-hit cells (SSP5-8.5)", fontsize=6.5)
ax.legend(fontsize=5.6, loc="lower right", frameon=True, fancybox=False, edgecolor="#ccc")
ax.set_title("Country Top-10 dual-hit ranking (ADM0 ISO)", fontsize=8, pad=3)
xmax = max(max(chem_b), max(mic_b)) * 1.28
ax.set_xlim(0, xmax)
for y, m, c in zip(yy, mic_b, chem_b):
    ax.text(m + 0.008, y + 0.18, f"{m:.2f}", va="center", fontsize=5.0, color=SLATE)
    ax.text(c + 0.008, y - 0.18, f"{c:.2f}", va="center", fontsize=5.0, color=SLATE)
letter(ax, "a", x=-0.18, y=1.04)

# b depth / dual-hit totals
ax = fig.add_axes([0.72, 0.54, 0.24, 0.40])
dual_mic = -h["dual_hit_microbial_dSOC_Pg"]
dual_chem = h["dual_hit_chemical_SIC_loss_0_30_Pg"]
cats = ["Dual-hit\nmic 0–30", "Dual-hit\nchem 0–30", "Headline\nchem 0–30", "Headline\nchem 0–200"]
vals = [dual_mic, dual_chem, h["chemical_SIC_loss_0_30_Pg"], h["chemical_SIC_loss_0_200_Pg"]]
cols_b = [INDIGO, CORAL, "#e8a87c", "#8b3a2a"]
ax.bar(range(4), vals, color=cols_b, edgecolor=INK, lw=0.3, width=0.72)
ax.set_xticks(range(4)); ax.set_xticklabels(cats, fontsize=5.0)
ax.set_ylabel("Pg C", fontsize=6.5)
ax.set_title("Surface dual-hit vs chemical depth", fontsize=7, pad=3)
for i, v in enumerate(vals):
    ax.text(i, v + 0.08, f"{v:.2f}", ha="center", va="bottom", fontsize=5.5)
letter(ax, "b", x=-0.14, y=1.04)

# c zooms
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

# d hexbin
ax = fig.add_axes([0.68, 0.10, 0.28, 0.36])
okh = dual & np.isfinite(micl) & np.isfinite(chem) & (micl > 0) & (chem > 0)
idx = np.where(okh)[0]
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
    sel = okh & (lon >= lonb[0]) & (lon <= lonb[1]) & (lat >= latb[0]) & (lat <= latb[1])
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
# ExtFig7 — climate-band Tao scatters + land-use slope forest
# =============================================================================
fig = plt.figure(figsize=(7.6, 6.4))
bands = ["Subtropical", "Temperate", "Boreal+"]
for i, b in enumerate(bands):
    ax = fig.add_axes([0.08 + i * 0.31, 0.56, 0.28, 0.38])
    sel = clim == b
    ax.scatter(ph_ok[sel], cue_ok[sel], s=18, c=CLIM_COLS[b], edgecolors="white",
               linewidths=0.35, alpha=0.85, zorder=3)
    sl = stats.linregress(ph_ok[sel], cue_ok[sel])
    xs = np.linspace(np.nanpercentile(ph_ok[sel], 5), np.nanpercentile(ph_ok[sel], 95), 40)
    ax.plot(xs, sl.intercept + sl.slope * xs, color=NAVY, lw=1.5,
            label=f"OLS {sl.slope:+.3f}/pH")
    # Malik prior through mean point for visual contrast
    x0 = float(np.nanmean(ph_ok[sel])); y0 = float(np.nanmean(cue_ok[sel]))
    ax.plot(xs, y0 + 0.03 * (xs - x0), color=CORAL, lw=1.1, ls="--",
            label="Malik +0.03 ref.")
    ax.set_xlabel("Site pH")
    if i == 0:
        ax.set_ylabel("Site CUE")
    ax.set_title(f"{b} (n={sel.sum()})", fontsize=8, pad=3)
    ax.legend(fontsize=5.2, loc="best", frameon=True, fancybox=False, edgecolor="#ccc")
    letter(ax, chr(ord("a") + i), x=-0.08, y=1.05)

# d: forest of slopes — climate + crop intensity + grid land use
ax = fig.add_axes([0.14, 0.08, 0.72, 0.38])
rows_plot = []
# climate
for b in bands:
    r = clim_rows[b]
    rows_plot.append((f"{b} sites", r["slope"], r["ci95"], CLIM_COLS[b], f"n={r['n']}"))
# crop intensity sites
for name, lab, col in [
    ("all_sites", "All Tao sites", CORAL),
    ("fr_gt_0.3", "Tao sites fr>0.3", INDIGO),
    ("fr_le_0.3", "Tao sites fr≤0.3", SAND),
]:
    r = site_rows[name]
    rows_plot.append((lab, r["slope"], r["ci95"], col, f"n={r['n']}"))
# grid
for name, lab, col in [
    ("cropland_partial", "Grid cropland partial", TEALSOFT),
    ("noncropland_partial", "Grid non-cropland partial", SLATE),
]:
    r = grid_rows[name]
    rows_plot.append((lab, r["slope"], [r["slope"], r["slope"]], col, f"n={r['n']:,}"))

yy = np.arange(len(rows_plot))[::-1]
ax.axvline(0, color=INK, lw=0.6)
ax.axvline(0.03, color=CORAL, lw=0.9, ls="--", label="Malik +0.03")
for y, (lab, slope, ci, col, nlab) in zip(yy, rows_plot):
    if ci[0] != ci[1]:
        ax.plot([ci[0], ci[1]], [y, y], color=col, lw=1.6, solid_capstyle="round")
    ax.plot(slope, y, "o", color=col, ms=6, markeredgecolor=INK, markeredgewidth=0.4, zorder=3)
    ax.text(0.055, y, f"{slope:+.3f}  {nlab}", va="center", fontsize=5.5, color=SLATE)
ax.set_yticks(yy)
ax.set_yticklabels([r[0] for r in rows_plot], fontsize=6.5)
ax.set_xlabel("CUE per pH unit", fontsize=7)
ax.set_xlim(-0.28, 0.12)
ax.set_title("Site and grid pH–CUE slopes across climate and land use", fontsize=8, pad=4)
ax.legend(fontsize=5.8, loc="lower left", frameon=True, fancybox=False, edgecolor="#ccc")
letter(ax, "d", x=-0.12, y=1.05)
fig.text(0.14, 0.01,
         "Tao meta sites (n=264 paired). Climate by |lat|. Crop intensity from ISIMIP IMAGE fr at nearest 10′ cell. "
         "Grid partials from numbers_v03 (MAT/MAP/SOC controls). No concept panels.",
         fontsize=5.8, color=SLATE)
save(fig, "ExtFig7_climate_landuse_site_slopes")

print("India", CT["India"]["mic_loss_Pg"], CT["India"]["chem_loss_Pg"])
print("China", CT["China"]["mic_loss_Pg"], CT["China"]["chem_loss_Pg"])
print("ExtFig7 clim", {k: v["slope"] for k, v in clim_rows.items()})
print("DONE")
