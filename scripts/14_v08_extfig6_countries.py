#!/usr/bin/env python3
"""ExtFig6 — Top-15 countries by dual-hit chem+mic loss (SSP5-8.5).
ISO from cell_geo_meta.npz; names from Natural Earth 50m (+ short overrides).
No concept / flowchart panels. Numbers locked to maps_v02 + numbers_v03.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
import geopandas as gpd

ROOT = Path("/workspace/soil_microbe")
OUT = ROOT / "out"
FIG = ROOT / "figs" / "v08_huang_style"
FIG.mkdir(parents=True, exist_ok=True)
NE = Path("/workspace/freeze-thaw-n/data_raw/natural_earth/ne_50m_admin_0_countries.shp")

mpl.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 7.5,
    "axes.linewidth": 0.55, "axes.labelsize": 8.0, "axes.titlesize": 9.0,
    "xtick.labelsize": 7.0, "ytick.labelsize": 7.5,
    "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.dpi": 300,
    "legend.frameon": False,
    "axes.spines.top": False, "axes.spines.right": False,
    "figure.facecolor": "white",
})
INK = "#1f2933"; CORAL = "#c45c48"; INDIGO = "#3d5a80"; SLATE = "#6b7280"

maps = np.load(OUT / "maps_v02_ssp585.npz")
geo = np.load(ROOT / "data_aligned/cell_geo_meta.npz")
iso = geo["iso"]
dual = maps["dual"].astype(bool)
hl = maps["headline"].astype(bool)
dsoc = maps["dsoc_mic"].astype(np.float64)
chem = maps["chem_sic_loss_0_30"].astype(np.float64)
area = maps["area"].astype(np.float64)

OVERRIDES = {
    "CHN": "China", "USA": "United States", "RUS": "Russia", "COD": "DR Congo",
    "CAF": "Cent. African Rep.", "TZA": "Tanzania", "SDS": "S. Sudan",
    "BIH": "Bosnia & Herz.", "GBR": "United Kingdom", "ARE": "UAE",
    "SAU": "Saudi Arabia", "EGY": "Egypt", "FRA": "France", "NOR": "Norway",
    "ARG": "Argentina", "AUS": "Australia", "PER": "Peru", "PAK": "Pakistan",
    "SDN": "Sudan", "ETH": "Ethiopia", "KEN": "Kenya", "TCD": "Chad", "IND": "India",
}


def pg(v, sel):
    vv = np.nan_to_num(np.asarray(v, dtype=np.float64), nan=0.0)
    w = np.zeros_like(area)
    w[sel] = area[sel]
    return float(np.sum(vv * w) * 1e-9)


gdf = gpd.read_file(NE)
name_map = {}
for _, row in gdf.iterrows():
    code = row.get("ADM0_A3") or row.get("ISO_A3")
    if not isinstance(code, str) or code in ("-99", "UNK"):
        continue
    name_map[code] = str(row.get("ADMIN") or row.get("NAME") or code)


def label_for(code: str) -> str:
    return OVERRIDES.get(code, name_map.get(code, code))


def aggregate(mask):
    rows = []
    for code in np.unique(iso):
        if code == "UNK":
            continue
        sel = mask & (iso == code) & np.isfinite(dsoc) & np.isfinite(chem)
        if int(sel.sum()) < 10:
            continue
        mic = -pg(dsoc, sel)
        ch = pg(chem, sel)
        rows.append({
            "iso": str(code), "name": label_for(str(code)),
            "mic_loss_Pg": mic, "chem_loss_Pg": ch, "total_loss_Pg": mic + ch,
            "area_Mkm2": float(area[sel].sum() / 1e8), "n_cells": int(sel.sum()),
        })
    rows.sort(key=lambda r: r["total_loss_Pg"], reverse=True)
    return rows


dual_rows = aggregate(dual)
hl_rows = aggregate(hl)
top15 = dual_rows[:15]
ind = next(r for r in dual_rows if r["iso"] == "IND")
chn = next(r for r in dual_rows if r["iso"] == "CHN")
meta = {
    "version": "v08_extfig6",
    "mask": "dual_hit SSP5-8.5",
    "admin_source": "cell_geo_meta.iso + Natural Earth 50m ADMIN (+ short overrides)",
    "India_rank_dual": 1, "China_rank_dual": 2,
    "India": ind, "China": chn,
    "top15_dual": top15, "top15_headline": hl_rows[:15],
    "note": "ISO India totals differ from Fig4 India geographic box; country bars use ADM0 ISO.",
}
(OUT / "country_dualhit_top15_v08.json").write_text(json.dumps(meta, indent=2))

fig = plt.figure(figsize=(7.2, 6.0))
ax = fig.add_axes([0.26, 0.10, 0.68, 0.82])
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
xmax = max(max(chem_b), max(mic_b)) * 1.32
ax.set_xlim(0, xmax)
for y, a, c, m in zip(yy, areas, chem_b, mic_b):
    ax.text(max(c, m) + 0.012, y, f"{a:.2f} Mkm²", va="center", fontsize=5.5, color=SLATE)
ax.set_title("Top 15 countries — dual-hit chemical + microbial loss", fontsize=9, pad=6)
fig.text(0.26, 0.02,
         "Admin via 10′ cell ISO (Natural Earth ADM0). Area-weighted path totals on dual-hit cells.",
         fontsize=6.0, color=SLATE)
for ext in ("png", "pdf"):
    fig.savefig(FIG / f"ExtFig6_country_top15_dualhit.{ext}", bbox_inches="tight")
plt.close(fig)
print("saved ExtFig6; India#1 China#2; top", [r["iso"] for r in top15])
