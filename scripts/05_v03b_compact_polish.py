#!/usr/bin/env python3
"""v03b: same panel structure as v02/v03, compact polish (less whitespace).
Numbers locked to numbers_v03.json; maps from maps_v02_ssp585.npz.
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
from matplotlib.patches import Rectangle, FancyBboxPatch
import cartopy.crs as ccrs
import cartopy.feature as cfeat

ROOT = Path("/workspace/soil_microbe")
SG = Path("/workspace/soil_global")
OUT = ROOT / "out"
FIG = ROOT / "figs" / "v03b_compact"
FIG.mkdir(parents=True, exist_ok=True)

# Compact style
mpl.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 6.5,
    "axes.linewidth": 0.55,
    "axes.labelsize": 6.5,
    "axes.titlesize": 7.5,
    "xtick.labelsize": 5.5,
    "ytick.labelsize": 5.5,
    "xtick.major.width": 0.45,
    "ytick.major.width": 0.45,
    "xtick.major.size": 2.2,
    "ytick.major.size": 2.2,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "savefig.dpi": 300,
    "legend.frameon": False,
    "legend.fontsize": 5.5,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": "white",
})

GREY = "#d4d0c8"
INK = "#222"
TEAL = "#2f6f5e"
OCHRE = "#8b5a2b"
CUE_COLS = ["#f7f1e1", "#e8d5a8", "#c9b06a", "#8f9e5a", "#4f8f70", "#2a6b5a", "#134038"]
DPH_COLS = ["#3d1f0a", "#8a4b1f", "#c9843c", "#e8d7b8", "#9dcbbc", "#3f8f78", "#145244"]
BROWN_TEAL = ["#5c3a1e", "#a0672e", "#d4a76a", "#f0e6d2", "#a8d5c4", "#4f9e86", "#1b5a48"]
FUNG_COLS = ["#f7f1e1", "#e6d3a8", "#c4b06a", "#7f9a5a", "#3d7a5c", "#1f5244", "#0d2e28"]
TEAL_SEQ = ["#f0f7f4", "#cce8dc", "#9ecfb8", "#6bb392", "#3d8a6a", "#1f5c45", "#0d3326"]
LOSS_COLS = ["#f5efe4", "#e0c49a", "#b06a38", "#6b3a22", "#2c1810", "#1a0e08", "#0a0503"]
MICLOSS_COLS = ["#dcefe6", "#8fbfa0", "#3d8a6a", "#1f5a48", "#0f2f28", "#081a16", "#040d0b"]

NUM = json.loads((OUT / "numbers_v03.json").read_text())
SSPs = ["126", "245", "370", "585"]
SSP_LBL = {"126": "SSP1-2.6", "245": "SSP2-4.5", "370": "SSP3-7.0", "585": "SSP5-8.5"}
MECH_SLOPE = {"low": 0.015, "mid": 0.03, "high": 0.05}

mask = np.load(SG / "out/v4/mask.npy")
H, W = mask.shape
maps = np.load(OUT / "maps_v02_ssp585.npz")
ens = np.load(SG / "out/v10/ens_maps.npz")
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

lat = 90 - (np.arange(H) + 0.5) / 6.0
# fung OLS
ok = np.isfinite(ph) & np.isfinite(fp)
rng = np.random.default_rng(42)
ii = rng.choice(np.where(ok)[0], min(100000, int(ok.sum())), replace=False)
fung_fit = stats.linregress(ph[ii], fp[ii])

h = NUM["headline_SSP585_crop_x_acid"]
hots = h["hotspots"]
results_by = NUM["by_SSP"]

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

def classed(ax, v, bins, cols, title=""):
    bins = list(bins)
    cols = list(cols)
    while len(bins) - 1 > len(cols):
        bins.pop(-2)
    while len(cols) > len(bins) - 1:
        cols = cols[: len(bins) - 1]
    cmap = ListedColormap(cols)
    norm = BoundaryNorm(bins, len(cols), clip=True)
    ax.imshow(to2d(v), origin="upper", extent=[-180, 180, -90, 90],
              transform=ccrs.PlateCarree(), cmap=cmap, norm=norm,
              interpolation="nearest", zorder=1)
    if title:
        ax.set_title(title, fontsize=7.5, pad=1.5, loc="left")

def cbar(fig, rect, cols, bins, label):
    cax = fig.add_axes(rect)
    n = len(cols)
    for i, col in enumerate(cols):
        cax.add_patch(Rectangle((i, 0), 1, 1, color=col, lw=0))
    cax.set_xlim(0, n); cax.set_ylim(0, 1); cax.set_yticks([])
    # ticks on interior boundaries
    if len(bins) >= 3:
        cax.set_xticks(np.arange(1, n))
        labs = [f"{b:g}" for b in bins[1:-1]]
        if len(labs) > len(cax.get_xticks()):
            labs = labs[: len(cax.get_xticks())]
        elif len(labs) < len(cax.get_xticks()):
            cax.set_xticks(np.arange(1, 1 + len(labs)))
        cax.set_xticklabels(labs, fontsize=5)
    for s in cax.spines.values():
        s.set_visible(False)
    cax.set_xlabel(label, fontsize=6, labelpad=1)
    return cax

def letter(ax, s, x=-0.02, y=1.04):
    ax.text(x, y, s, transform=ax.transAxes, fontsize=9, fontweight="bold",
            va="bottom", ha="left", color=INK)

def save(fig, name):
    # pad_inches small → less white border
    fig.savefig(FIG / f"{name}.png", dpi=300, bbox_inches="tight", pad_inches=0.04, facecolor="white")
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight", pad_inches=0.04, facecolor="white")
    plt.close(fig)
    print("saved", name)

print("building compact v03b")

# =============================================================================
# Fig1 — CUE map + SSP bars + path decomp (tighter)
# =============================================================================
fig = plt.figure(figsize=(7.0, 4.85))
ax = mapax(fig, [0.01, 0.36, 0.98, 0.60])
bins = [0.05, 0.15, 0.22, 0.28, 0.34, 0.40, 0.48, 0.60]
classed(ax, cue, bins, CUE_COLS, "Present microbial CUE (Tao et al. 2023; 10′)")
letter(ax, "a", 0.0, 1.01)
cbar(fig, [0.28, 0.335, 0.44, 0.016], CUE_COLS, bins, "CUE")

ax2 = fig.add_axes([0.07, 0.06, 0.40, 0.24])
letter(ax2, "b", -0.08, 1.02)
xs = np.arange(len(SSPs))
mic_vals = [results_by[s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_central"] for s in SSPs]
chem_vals = [results_by[s]["headline_crop_x_acid"]["chemical_SIC_loss_0_30_Pg"] for s in SSPs]
los = [results_by[s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_low"] for s in SSPs]
his = [results_by[s]["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_sens_high"] for s in SSPs]
w = 0.36
ax2.bar(xs - w/2, mic_vals, w, color=TEAL, edgecolor=INK, lw=0.25, label="Mic. ΔSOC (CUE path)")
ax2.bar(xs + w/2, [-c for c in chem_vals], w, color=OCHRE, edgecolor=INK, lw=0.25, label="−Chem. SIC loss")
ylo = np.minimum(mic_vals, los); yhi = np.maximum(mic_vals, his)
ax2.errorbar(xs - w/2, mic_vals, yerr=[np.array(mic_vals) - ylo, yhi - np.array(mic_vals)],
             fmt="none", ecolor="#1a332c", capsize=1.8, lw=0.8)
ax2.axhline(0, color=INK, lw=0.45)
ax2.set_xticks(xs); ax2.set_xticklabels([SSP_LBL[s] for s in SSPs], fontsize=5.5, rotation=12)
ax2.set_ylabel("Pg C (0–30 cm)", fontsize=6.5)
ax2.set_title("Headline: cropland ∩ ΔpH < 0", fontsize=7, loc="left", pad=2)
ax2.legend(fontsize=5, loc="lower left", handlelength=1.0, borderpad=0.2, labelspacing=0.2)

ax3 = fig.add_axes([0.56, 0.06, 0.40, 0.24])
letter(ax3, "c", -0.08, 1.02)
labs = ["Chem.\nSIC", "Mic.\nSOC", "Dual\nmic", "Dual\nchem"]
vals = [h["chemical_SIC_loss_0_30_Pg"], -h["microbial_dSOC_0_30_Pg_central"],
        -h["dual_hit_microbial_dSOC_Pg"], h["dual_hit_chemical_SIC_loss_0_30_Pg"]]
ax3.bar(range(4), vals, color=[OCHRE, TEAL, "#3d2a1a", "#a0672e"], width=0.72, edgecolor=INK, lw=0.25)
ax3.set_xticks(range(4)); ax3.set_xticklabels(labs, fontsize=5.5)
ax3.set_ylabel("Pg C (loss > 0)", fontsize=6.5)
ax3.set_title("SSP5-8.5 path decomposition", fontsize=7, loc="left", pad=2)
ax3.axhline(0, color=INK, lw=0.4)
for i, v in enumerate(vals):
    ax3.text(i, v + 0.04, f"{v:.2f}", ha="center", va="bottom", fontsize=5)
fig.text(0.01, 0.005, "Grey = no data. Microbial path: Malik-direction prior (not spatial OLS).",
         fontsize=5, color="#555")
save(fig, "Fig1_headline_CUE_and_paths")

# =============================================================================
# Fig2 — stacked ΔpH / ΔCUE maps (tighter gap)
# =============================================================================
fig = plt.figure(figsize=(7.0, 5.35))
ax = mapax(fig, [0.01, 0.515, 0.98, 0.455])
dph_crop = np.where(crop, dph, np.nan)
bins_dph = [-1.5, -0.8, -0.4, -0.1, 0.1, 0.4, 0.8, 1.8]
classed(ax, dph_crop, bins_dph, DPH_COLS, "Cropland ΔpH 2020–2050 (SSP5-8.5; non-crop grey)")
letter(ax, "a", 0.0, 1.01)
cbar(fig, [0.28, 0.492, 0.44, 0.014], DPH_COLS, bins_dph, "ΔpH")

ax2 = mapax(fig, [0.01, 0.04, 0.98, 0.425])
dcue_hl = np.where(hl, dcue, np.nan)
bins_dc = [-0.10, -0.06, -0.03, -0.01, -0.002, 0.002, 0.01]
classed(ax2, dcue_hl, bins_dc, BROWN_TEAL, "ΔCUE on cropland ∩ acidifying (prior +0.03×ΔpH)")
letter(ax2, "b", 0.0, 1.01)
cbar(fig, [0.28, 0.015, 0.44, 0.014], BROWN_TEAL, bins_dc, "ΔCUE")
save(fig, "Fig2_cropland_dph_dcue")

# =============================================================================
# Fig3 — bivariate dual-hit (same structure, tighter)
# =============================================================================
fig = plt.figure(figsize=(7.0, 4.55))
ax = mapax(fig, [0.01, 0.06, 0.98, 0.90])
cols4 = {(0, 0): "#c8b896", (1, 0): "#8b5a2b", (0, 1): "#2f6f5e", (1, 1): "#3d2a1a"}
okc = crop & np.isfinite(chem) & np.isfinite(micl)
qx = (chem > 0).astype(int)
qy = (micl > 0).astype(int)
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
ax.set_title("Dual-hit on cropland (SSP5-8.5): chemical SIC loss × microbial SOC loss",
             fontsize=7.5, pad=2, loc="left")
letter(ax, "a", 0.0, 1.01)
L = ax.inset_axes([0.035, 0.10, 0.125, 0.22])
for (i, j), c in cols4.items():
    L.add_patch(Rectangle((i, j), 1, 1, color=c, lw=0.3, ec="white"))
L.set_xlim(0, 2); L.set_ylim(0, 2)
L.set_xticks([0.5, 1.5]); L.set_yticks([0.5, 1.5])
L.set_xticklabels(["no", "yes"], fontsize=5)
L.set_yticklabels(["no", "yes"], fontsize=5)
L.set_xlabel("Chem. SIC loss", fontsize=5, labelpad=0.5)
L.set_ylabel("Mic. SOC loss", fontsize=5, labelpad=0.5)
L.tick_params(length=0)
for s in L.spines.values():
    s.set_linewidth(0.4)
B = ax.inset_axes([0.185, 0.10, 0.145, 0.22])
order = [(0, 0), (1, 0), (0, 1), (1, 1)]
tot = area[okc].sum()
p = [100 * area[okc & (qx == i) & (qy == j)].sum() / tot for (i, j) in order]
B.bar(range(4), p, color=[cols4[k] for k in order], width=0.78, edgecolor=INK, lw=0.2)
for k, v in enumerate(p):
    B.text(k, v + 0.6, f"{v:.0f}", ha="center", fontsize=5)
B.set_xticks([]); B.set_ylabel("Cropland area %", fontsize=5)
B.tick_params(labelsize=5, length=1.5)
for box in [(68, 90, 6, 36), (105, 122, 32, 42)]:
    ax.plot([box[0], box[1], box[1], box[0], box[0]],
            [box[2], box[2], box[3], box[3], box[2]],
            transform=ccrs.PlateCarree(), color="#f5efe4", lw=0.85, zorder=3)
save(fig, "Fig3_bivariate_dualhit_cropland")

# =============================================================================
# Fig4 — fungi map + Δfung + scatter (tighter)
# =============================================================================
fig = plt.figure(figsize=(7.0, 4.85))
ax = mapax(fig, [0.01, 0.455, 0.98, 0.515])
fbins = [0.04, 0.10, 0.14, 0.18, 0.22, 0.26, 0.30, 0.36]
classed(ax, fp, fbins, FUNG_COLS, "Fungal proportion (Yu 2022 → 10′)")
letter(ax, "a", 0.0, 1.01)
cbar(fig, [0.28, 0.432, 0.44, 0.014], FUNG_COLS, fbins, "F/(F+B)")

ax2 = mapax(fig, [0.01, 0.03, 0.58, 0.375])
df_hl = np.where(hl, dfung, np.nan)
dbins = [-0.005, 0.0, 0.01, 0.02, 0.04, 0.06, 0.10, 0.16]
classed(ax2, df_hl, dbins, TEAL_SEQ, "Δ fungal proportion on cropland ∩ acidifying")
letter(ax2, "b", 0.0, 1.01)
cbar(fig, [0.08, 0.01, 0.42, 0.012], TEAL_SEQ, dbins, "ΔF/(F+B)")

ax3 = fig.add_axes([0.66, 0.08, 0.30, 0.32])
letter(ax3, "c", -0.12, 1.02)
okp = np.isfinite(ph) & np.isfinite(fp)
ii = rng.choice(np.where(okp)[0], 30000, replace=False)
ax3.scatter(ph[ii], fp[ii], s=0.8, c="#6b8f71", alpha=0.12, rasterized=True, linewidths=0)
xs = np.linspace(4, 8.5, 50)
ax3.plot(xs, fung_fit.intercept + fung_fit.slope * xs, color="#3d5c34", lw=1.15,
         label=f"OLS {fung_fit.slope:+.3f}/pH")
ax3.set_xlabel("pH", fontsize=6.5); ax3.set_ylabel("Fungal proportion", fontsize=6.5)
ax3.set_title("Spatial pH–F:B", fontsize=7, loc="left", pad=2)
ax3.legend(fontsize=5, loc="upper right", handlelength=1.2)
save(fig, "Fig4_fungal_proportion_acidification")

# =============================================================================
# Fig5 — hotspots + MAOC/POC scatters
# =============================================================================
fig = plt.figure(figsize=(7.0, 4.35))
ax = fig.add_axes([0.10, 0.10, 0.42, 0.82])
letter(ax, "a", -0.10, 1.01)
names = list(hots.keys())
labels = ["India", "N China", "Europe", "US Midwest", "SE Asia"]
mic_h = [-hots[n]["microbial_dSOC_Pg"] for n in names]
chem_h = [hots[n]["chemical_SIC_loss_0_30_Pg"] for n in names]
y = np.arange(len(names))
ax.barh(y - 0.16, mic_h, 0.30, color=TEAL, edgecolor=INK, lw=0.25, label="Mic. SOC loss")
ax.barh(y + 0.16, chem_h, 0.30, color=OCHRE, edgecolor=INK, lw=0.25, label="Chem. SIC loss")
ax.set_yticks(y); ax.set_yticklabels(labels, fontsize=6.5)
ax.set_xlabel("Pg C (0–30 cm)", fontsize=6.5)
ax.set_title("Dual-hit hotspots (SSP5-8.5)", fontsize=7.5, loc="left", pad=2)
ax.legend(fontsize=5.5, loc="lower right", handlelength=1.0)
ax.invert_yaxis()

ax2 = fig.add_axes([0.60, 0.56, 0.36, 0.36])
letter(ax2, "b", -0.12, 1.02)
sel = hl & np.isfinite(dcue) & np.isfinite(dMA)
ii = rng.choice(np.where(sel)[0], min(20000, int(sel.sum())), replace=False)
ax2.scatter(dcue[ii], dMA[ii], s=1.5, c="#4f8f70", alpha=0.14, rasterized=True, linewidths=0)
ax2.axhline(0, color=INK, lw=0.35); ax2.axvline(0, color=INK, lw=0.35)
ax2.set_xlabel("ΔCUE (N path)", fontsize=6); ax2.set_ylabel("Parent ΔMAOC", fontsize=6)
ax2.set_title("ΔCUE vs parent ΔMAOC", fontsize=7, loc="left", pad=2)
r = NUM["MAOC_POC_honest"]["spearman"]["spearman_dcue_dMA"]
ax2.text(0.04, 0.92, f"ρ={r:.2f}", transform=ax2.transAxes, fontsize=5.5)

ax3 = fig.add_axes([0.60, 0.10, 0.36, 0.36])
letter(ax3, "c", -0.12, 1.02)
sel = hl & np.isfinite(dcue) & np.isfinite(dPO)
ii = rng.choice(np.where(sel)[0], min(20000, int(sel.sum())), replace=False)
ax3.scatter(dcue[ii], dPO[ii], s=1.5, c="#a0672e", alpha=0.14, rasterized=True, linewidths=0)
ax3.axhline(0, color=INK, lw=0.35); ax3.axvline(0, color=INK, lw=0.35)
ax3.set_xlabel("ΔCUE (N path)", fontsize=6); ax3.set_ylabel("Parent ΔPOC", fontsize=6)
ax3.set_title("ΔCUE vs parent ΔPOC", fontsize=7, loc="left", pad=2)
r = NUM["MAOC_POC_honest"]["spearman"]["spearman_dcue_dPO"]
ax3.text(0.04, 0.92, f"ρ={r:.2f}", transform=ax3.transAxes, fontsize=5.5)
save(fig, "Fig5_hotspots_MAOC_POC")

# =============================================================================
# SI compact
# =============================================================================
# S1
fig = plt.figure(figsize=(6.6, 3.55))
ax = fig.add_axes([0.10, 0.18, 0.86, 0.72])
labels = []; vals = []
for sk in ("low", "mid", "high"):
    for ek, elab in [("eps_low", "ε0.5"), ("eps_mid", "εmid"), ("eps_high", "ε1.5")]:
        labels.append(f"{MECH_SLOPE[sk]:.3f}|{elab}")
        vals.append(results_by["585"]["sensitivity_grid"][f"{sk}_{ek}"]["headline_microbial_dSOC_Pg"])
ax.bar(range(len(vals)), vals, color="#3d8a6a", edgecolor=INK, lw=0.2, width=0.82)
ax.axhline(0, color=INK, lw=0.45)
ax.set_xticks(range(len(vals)))
ax.set_xticklabels(labels, fontsize=5, rotation=28, ha="right")
ax.set_ylabel("Headline microbial ΔSOC (Pg C)", fontsize=6.5)
ax.set_title("Sensitivity: Malik slope × ε (cropland ∩ acidifying, SSP5-8.5)", fontsize=7.5, loc="left")
# mark mid
ax.axvline(4, color=OCHRE, lw=0.7, ls=":", alpha=0.8)
save(fig, "FigS1_sensitivity_slope_eps")

# S2
fig = plt.figure(figsize=(6.0, 3.2))
ax = fig.add_axes([0.12, 0.16, 0.84, 0.72])
cats = ["All land", "Cropland", "Acidifying", "Crop∩Acid\n(HEADLINE)"]
v585 = results_by["585"]
vals = [v585["SI_contrast"]["all_land_microbial_dSOC_Pg"],
        v585["SI_contrast"]["crop_only_microbial_dSOC_Pg"],
        v585["SI_contrast"]["acid_only_microbial_dSOC_Pg"],
        v585["headline_crop_x_acid"]["microbial_dSOC_0_30_Pg_central"]]
cols = ["#c8b896", "#a0672e", "#4f8f70", "#1f5c45"]
ax.bar(cats, vals, color=cols, edgecolor=INK, lw=0.25, width=0.72)
ax.axhline(0, color=INK, lw=0.45)
ax.set_ylabel("Microbial-path ΔSOC (Pg C)", fontsize=6.5)
ax.set_title("Mask contrast SSP5-8.5 (all-land ≠ Abstract headline)", fontsize=7.5, loc="left")
for i, v in enumerate(vals):
    ax.text(i, v + (1.2 if v >= 0 else -2.5), f"{v:.1f}", ha="center", fontsize=5.5)
save(fig, "FigS2_mask_contrast")

# S3
fig = plt.figure(figsize=(6.8, 3.25))
ax = mapax(fig, [0.01, 0.16, 0.98, 0.78])
loss = np.where(hl, micl, np.nan)
lbins = [0, 0.5, 2, 5, 10, 25, 60, 150]
classed(ax, loss, lbins, MICLOSS_COLS, "Microbial-path SOC loss (headline; Mg C ha⁻¹)")
cbar(fig, [0.26, 0.05, 0.48, 0.035], MICLOSS_COLS, lbins, "Mg C ha⁻¹")
save(fig, "FigS3_mic_SOC_loss_map")

# S4
fig = plt.figure(figsize=(6.8, 3.25))
ax = mapax(fig, [0.01, 0.16, 0.98, 0.78])
cl = np.where(crop, chem, np.nan)
cbins = [0, 0.2, 0.5, 1, 2, 5, 15, 40]
classed(ax, cl, cbins, LOSS_COLS, "Chemical SIC loss 0–30 cm on cropland (Mg C ha⁻¹)")
cbar(fig, [0.26, 0.05, 0.48, 0.035], LOSS_COLS, cbins, "Mg C ha⁻¹")
save(fig, "FigS4_chem_SIC_loss_cropland")

# S5
fig = plt.figure(figsize=(6.8, 3.55))
ax = fig.add_axes([0.08, 0.13, 0.40, 0.78])
sel = hl & np.isfinite(dMA) & np.isfinite(dPO)
ii = rng.choice(np.where(sel)[0], min(25000, int(sel.sum())), replace=False)
ax.scatter(dPO[ii], dMA[ii], s=1.5, c="#6b8f71", alpha=0.12, rasterized=True, linewidths=0)
ax.axhline(0, color=INK, lw=0.35); ax.axvline(0, color=INK, lw=0.35)
ax.set_xlabel("Parent ΔPOC"); ax.set_ylabel("Parent ΔMAOC")
ax.set_title("Parent ΔMAOC vs ΔPOC (headline)", fontsize=7, loc="left")
letter(ax, "a", -0.10, 1.01)
ax2 = fig.add_axes([0.56, 0.13, 0.40, 0.78])
sel = hl & np.isfinite(dfung) & np.isfinite(dMA)
ii = rng.choice(np.where(sel)[0], min(25000, int(sel.sum())), replace=False)
ax2.scatter(dfung[ii], dMA[ii], s=1.5, c="#3d7a5c", alpha=0.12, rasterized=True, linewidths=0)
ax2.axhline(0, color=INK, lw=0.35); ax2.axvline(0, color=INK, lw=0.35)
ax2.set_xlabel("Δ fungal proportion"); ax2.set_ylabel("Parent ΔMAOC")
r = NUM["MAOC_POC_honest"]["spearman"]["spearman_dfung_dMA"]
ax2.set_title(f"ΔF:B vs ΔMAOC (ρ={r:.2f})", fontsize=7, loc="left")
letter(ax2, "b", -0.10, 1.01)
save(fig, "FigS5_MAOC_POC_fungi")

# S6
fig = plt.figure(figsize=(6.6, 3.05))
ax = fig.add_axes([0.04, 0.06, 0.92, 0.86])
ax.axis("off"); ax.set_xlim(0, 10); ax.set_ylim(0, 5.2)
ax.set_title("Necromass path status (Fu 2025) — no global raster / no invented Pg",
             fontsize=7.5, pad=4, loc="left")
boxes = [
    (0.2, 2.7, 3.0, 1.9, "#e8d5a8", "Fu 2025 spatial:\nlower pH → higher\nFNC/BNC/LPC"),
    (3.5, 2.7, 3.0, 1.9, "#cce8dc", "N acidification\nΔpH < 0"),
    (6.8, 2.7, 3.0, 1.9, "#f0e6d2", "Spatial logic:\nnecromass ↑\n(not a loss path)"),
    (0.2, 0.25, 4.5, 2.1, "#dcefe6", "Headline microbial loss:\nCUE path only\n(Malik prior + ε)"),
    (5.0, 0.25, 4.8, 2.1, "#e8d7b8", "Gap: Fu SM blocked.\nNo Pg for necromass.\nReplace when points land."),
]
for x, y, w, h_, c, t in boxes:
    ax.add_patch(FancyBboxPatch((x, y), w, h_, boxstyle="round,pad=0.04,rounding_size=0.12",
                                facecolor=c, edgecolor="#444", lw=0.55))
    ax.text(x + w/2, y + h_/2, t, ha="center", va="center", fontsize=6.2)
save(fig, "FigS6_necromass_lit_gap")

# S7 covariate
fig = plt.figure(figsize=(6.8, 3.7))
ax = fig.add_axes([0.08, 0.12, 0.40, 0.78])
letter(ax, "a", -0.10, 1.01)
diag = NUM["covariate_diagnostics_v03"]
bins = diag["CUE"]["cropland"]["bins_pH"]
xc = [0.5 * (b["lo"] + b["hi"]) for b in bins if b["mean"] is not None]
ym = [b["mean"] for b in bins if b["mean"] is not None]
ys = [b["sd"] for b in bins if b["mean"] is not None]
ax.errorbar(xc, ym, yerr=ys, fmt="o", color=TEAL, ms=3.5, lw=0.9, capsize=1.8, label="Cropland bins")
xs = np.linspace(4, 8.5, 50)
cue_partial = diag["CUE"]["cropland"]["multivariate"]["partial_pH_slope"]
ph_m = np.nanmean(ph[crop & np.isfinite(ph)])
cue_m = np.nanmean(cue[crop & np.isfinite(cue)])
ax.plot(xs, cue_m + cue_partial * (xs - ph_m), color=OCHRE, lw=1.2,
        label=f"Partial obs {cue_partial:+.3f}/pH")
ax.plot(xs, 0.30 + 0.03 * (xs - 6.5), color="#1b5a48", lw=1.25, ls="--", label="Malik prior +0.03/pH")
hg = diag["CUE"]["cropland"]["hgb_partial"]
ax.plot(hg["grid_pH"], hg["pred"], color="#6b8f71", lw=0.95, alpha=0.9, label="HGB partial")
ax.set_xlabel("Soil pH (0–30 cm)"); ax.set_ylabel("CUE")
ax.set_title("Cropland pH–CUE: obs vs prior", fontsize=7, loc="left")
ax.legend(fontsize=4.8, loc="upper right", handlelength=1.2, labelspacing=0.2)

ax2 = fig.add_axes([0.56, 0.12, 0.40, 0.78])
letter(ax2, "b", -0.10, 1.01)
bins = diag["fung_prop"]["cropland"]["bins_pH"]
xc = [0.5 * (b["lo"] + b["hi"]) for b in bins if b["mean"] is not None]
ym = [b["mean"] for b in bins if b["mean"] is not None]
ys = [b["sd"] for b in bins if b["mean"] is not None]
ax2.errorbar(xc, ym, yerr=ys, fmt="o", color="#3d7a5c", ms=3.5, lw=0.9, capsize=1.8, label="Cropland bins")
fung_partial = diag["fung_prop"]["cropland"]["multivariate"]["partial_pH_slope"]
fp_m = np.nanmean(fp[crop & np.isfinite(fp)])
ax2.plot(xs, fp_m + fung_partial * (xs - ph_m), color=OCHRE, lw=1.2,
         label=f"Partial obs {fung_partial:+.3f}/pH")
hg = diag["fung_prop"]["cropland"]["hgb_partial"]
ax2.plot(hg["grid_pH"], hg["pred"], color="#6b8f71", lw=0.95, alpha=0.9, label="HGB partial")
ax2.set_xlabel("Soil pH"); ax2.set_ylabel("Fungal proportion")
ax2.set_title("Cropland pH–F:B (diagnostic)", fontsize=7, loc="left")
ax2.legend(fontsize=4.8, loc="upper right", handlelength=1.2, labelspacing=0.2)
save(fig, "FigS7_covariate_pH_responses")

meta = {
    "version": "v03b_compact",
    "structure": "same as v02/v03 (not v04 sparse Science layout)",
    "numbers": "numbers_v03.json locked",
    "figures": sorted(p.name for p in FIG.glob("*.png")),
}
(OUT / "v03b_figure_meta.json").write_text(json.dumps(meta, indent=2))
print("DONE", len(meta["figures"]), "pngs →", FIG)
