#!/usr/bin/env python3
"""Build DualHit Main Text + SI Word docs (v07 IMRD)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from PIL import Image

ROOT = Path("/workspace/soil_microbe")
FIGS = ROOT / "figs" / "v07_imrd"
OUT = ROOT / "manuscript"
OUT.mkdir(parents=True, exist_ok=True)
PREV = OUT / "_preview_png"
PREV.mkdir(exist_ok=True)
MD = (ROOT / "manuscript_draft_v07_IMRD_en.md").read_text()
NUM = json.loads((ROOT / "out" / "numbers_v03.json").read_text())


def set_run_font(run, name="Times New Roman", size=11, bold=False, italic=False, color=None):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def add_para(doc, text, *, size=11, bold=False, italic=False, space_after=8, space_before=0,
             align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_line=True, color=None):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_after = Pt(space_after)
    pf.space_before = Pt(space_before)
    pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
    if first_line and align == WD_ALIGN_PARAGRAPH.JUSTIFY:
        pf.first_line_indent = Cm(0.75)
    run = p.add_run(text)
    set_run_font(run, size=size, bold=bold, italic=italic, color=color)
    return p


def add_heading_custom(doc, text, level=1):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(14 if level == 1 else 10)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.first_line_indent = Cm(0)
    run = p.add_run(text)
    set_run_font(run, size=13 if level == 1 else 11, bold=True)
    return p


def add_caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(10)
    p.paragraph_format.first_line_indent = Cm(0)
    if "|" in text:
        label, rest = text.split("|", 1)
        r1 = p.add_run(label.strip() + " |")
        set_run_font(r1, size=9, bold=True)
        r2 = p.add_run(rest)
        set_run_font(r2, size=9)
    else:
        r = p.add_run(text)
        set_run_font(r, size=9)
    return p


def shrink_png(src: Path, dst: Path, max_w=1600):
    im = Image.open(src)
    if im.width > max_w:
        h = int(im.height * max_w / im.width)
        im = im.resize((max_w, h), Image.LANCZOS)
    im.save(dst, optimize=True)
    return dst


def add_figure(doc, stem, caption, width_in=6.3):
    src = FIGS / f"{stem}.png"
    if not src.exists():
        add_para(doc, f"[Missing figure: {stem}]", first_line=False, italic=True, size=9)
        return
    prev = PREV / f"v07_{stem}.png"
    shrink_png(src, prev)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.first_line_indent = Cm(0)
    run = p.add_run()
    run.add_picture(str(prev), width=Inches(width_in))
    add_caption(doc, caption)


def section_paras(md: str, start_h: str, end_h: str | None = None) -> list[str]:
    """Extract paragraphs under a ## heading until next ## or end_h."""
    if end_h:
        m = re.search(rf"{re.escape(start_h)}\n(.+?)\n{re.escape(end_h)}", md, re.S)
    else:
        m = re.search(rf"{re.escape(start_h)}\n(.+)$", md, re.S)
    if not m:
        return []
    block = m.group(1).strip()
    # split on blank lines; keep ### as headings
    parts = re.split(r"\n\s*\n", block)
    return [p.strip() for p in parts if p.strip()]


# ---------- Main text ----------
doc = Document()
for section in doc.sections:
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.2)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.2)

title = re.search(r"^# (.+)$", MD, re.M).group(1)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(6)
r = p.add_run(title)
set_run_font(r, size=16, bold=True)

add_para(doc, "Authors: [to be completed]", align=WD_ALIGN_PARAGRAPH.CENTER, first_line=False, italic=True, size=10, space_after=4)
add_para(doc, "Draft v07 IMRD · Numbers locked: out/numbers_v03.json · Figures: figs/v07_imrd/",
         align=WD_ALIGN_PARAGRAPH.CENTER, first_line=False, size=9, space_after=12, color=RGBColor(0x55, 0x55, 0x55))

add_heading_custom(doc, "Abstract", level=1)
abs_paras = section_paras(MD, "## Abstract", "---")
for a in abs_paras:
    if a.startswith("**") or a.startswith("#"):
        continue
    add_para(doc, a, size=10, space_after=6)

# Introduction
add_heading_custom(doc, "Introduction", level=1)
intro = section_paras(MD, "## Introduction", "---")
for para in intro:
    if para.startswith("#"):
        continue
    add_para(doc, para)

# Results with subsections
add_heading_custom(doc, "Results", level=1)
# Extract Results block
res_m = re.search(r"## Results\n(.+?)\n---\n\n## Discussion", MD, re.S)
res_block = res_m.group(1).strip() if res_m else ""
# split by ### 
chunks = re.split(r"\n(?=### )", res_block)
fig_insert_after = {
    "Dual-hit conceptual framework and headline accounting": ("Fig1_dual_pathways",
        "Fig. 1 | Dual-hit conceptual framework and headline accounting. a, Path 1 (chemical). b, Path 2 (microbial). c, Prior vs spatial tension. d, Headline path totals under SSP5-8.5."),
    "Spatial diagnostics of pH–CUE and fungal associations": ("Fig2_diagnostics",
        "Fig. 2 | Spatial diagnostics of pH–CUE and fungal associations. a, pH–CUE. b, pH–fungal proportion. c, ΔpH vs microbial ΔSOC. d, Climate-banded mean CUE."),
    "Global patterns of chemical and microbial losses": [
        ("Fig3_dph_chem_maps",
         "Fig. 3 | Global patterns of ΔpH and chemical SIC loss. a, ΔpH. b, Chemical SIC loss 0–30 cm, with climate-band boxplots."),
        ("Fig4_mic_dual_maps",
         "Fig. 4 | Microbial SOC loss and dual-hit intensity. a, Microbial SOC loss. b, Dual-hit intensity."),
        ("Fig5_bivariate_dualhit",
         "Fig. 5 | Bivariate dual-hit map on cropland. Chemical × microbial loss quadrants under SSP5-8.5."),
    ],
    "Relative importance, sensitivity and mask dependence": ("Fig6_importance_sensitivity",
        "Fig. 6 | Relative path importance, sensitivity and mask dependence. a, Paths across SSPs. b, Slope×ε heatmap. c, Mask contrast. d, Dual-hit partition."),
    "Hotspots and boundary conditions": [
        ("Fig7_hotspots_zooms",
         "Fig. 7 | Hotspots, regional zooms and fungal heterogeneity. a, Regional bars. b,c, India and N China zooms. d, Δ fungal proportion. e, Continental distributions."),
        ("Fig8_boundaries_MAOC",
         "Fig. 8 | Boundary conditions and MAOC–POC associations. a, Four boundary conditions. b,c, Parent ΔMAOC/ΔPOC vs ΔCUE."),
    ],
}

for chunk in chunks:
    chunk = chunk.strip()
    if not chunk:
        continue
    if chunk.startswith("### "):
        lines = chunk.split("\n", 1)
        h = lines[0].replace("### ", "").strip()
        add_heading_custom(doc, h, level=2)
        body = lines[1].strip() if len(lines) > 1 else ""
        for para in re.split(r"\n\s*\n", body):
            para = para.strip()
            if para:
                add_para(doc, para)
        # insert figures
        key = h
        if key in fig_insert_after:
            items = fig_insert_after[key]
            if isinstance(items, tuple):
                items = [items]
            for stem, cap in items:
                add_figure(doc, stem, cap)
    else:
        for para in re.split(r"\n\s*\n", chunk):
            para = para.strip()
            if para and not para.startswith("#"):
                add_para(doc, para)

# Discussion
add_heading_custom(doc, "Discussion", level=1)
disc = section_paras(MD, "## Discussion", "---")
for para in disc:
    if para.startswith("#"):
        continue
    add_para(doc, para)

# Methods
add_heading_custom(doc, "Methods", level=1)
meth = section_paras(MD, "## Methods", "---")
for para in meth:
    if para.startswith("#"):
        continue
    add_para(doc, para, size=10, first_line=False)

# Figure legends (compact)
add_heading_custom(doc, "Figure legends", level=1)
leg = section_paras(MD, "## Figure legends", "## Extended Data")
for para in leg:
    if para.startswith("**Fig"):
        add_caption(doc, para.strip("*"))
    elif para.startswith("#"):
        continue

# References
add_heading_custom(doc, "References", level=1)
refs = section_paras(MD, "## References", None)
for para in refs:
    if re.match(r"^\d+\.", para):
        add_para(doc, para, size=9, first_line=False, space_after=4)

main_path = OUT / "DualHit_MainText_v07.docx"
doc.save(main_path)
print("saved", main_path)

# ---------- SI ----------
si = Document()
for section in si.sections:
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.2)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.2)

p = si.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("Supplementary Information")
set_run_font(r, size=14, bold=True)
add_para(si, title, align=WD_ALIGN_PARAGRAPH.CENTER, first_line=False, italic=True, size=11)
add_para(si, "Draft v07 · Numbers: out/numbers_v03.json", align=WD_ALIGN_PARAGRAPH.CENTER,
         first_line=False, size=9, color=RGBColor(0x55, 0x55, 0x55))

add_heading_custom(si, "Supplementary Methods", level=1)
si_methods = [
    ("S1 Data sources and grid alignment",
     "Parent 10′ ensemble (read-only companion project) supplies present pH and SOC (0–30 cm), MAOC/POC, Huang-style ΔpH = −0.06×Nin + 0.11, chemical N_loss for SSP1-2.6 through SSP5-8.5, and ISIMIP IMAGE crop fraction. Microbial layers: Tao et al. CUE (~94% land match after alignment); Yu et al. fungal proportion (~99.8% match). Alignment scripts and cell geometry metadata are in data_aligned/. Patoine microbial-biomass products are reserved for point calibration and are not interpolated into an additional global biomass map."),
    ("S2 Headline and dual-hit masks",
     "Headline = cropland (crop fraction fr>0.01) ∩ acidifying (ΔpH<0). Dual hit = headline ∩ microbial ΔSOC<0 ∩ chemical SIC loss>0. Abstract and headline petagram totals use the headline mask under SSP5-8.5 unless otherwise stated. All-land, cropland-only and acidifying-only contrasts are sensitivity results (Fig. 6c)."),
    ("S3 Transfer functions",
     "Mechanistic prior (Malik direction): ΔCUE = slope×ΔpH with slope ∈ {0.015, 0.03, 0.05} (mid = 0.03). SOC response: ΔSOC/SOC = ε×(ΔCUE/CUE), mid ε ≈ 1.005 (MAT-partial dlnSOC/dlnCUE), sensitivity ε ∈ {0.5, mid, 1.5}. Chemical loss = −parent N_loss (not re-modelled). Δfung = spatial fungal–pH slope × ΔpH for maps only; not converted to an additive headline Pg."),
    ("S4 Spatial diagnostics",
     "Raw OLS and multivariate partial slopes (covariates: MAT, log MAP, log SOC) for cropland pH–CUE and pH–fungal proportion are reported in Extended Data Table 1. HistGradientBoosting partial-dependence curves (Extended Data Fig. 3) are diagnostics only. Projection uses the Malik prior + sensitivity; spatial slopes do not replace the prior."),
    ("S5 Sensitivity and uncertainty",
     "Microbial uncertainty is the slope×ε 3×3 grid (Extended Data Table 2; Fig. 6b). Chemical uncertainty follows the parent ensemble. Uncertainties are reported separately. This study is not a coupled N×climate Earth-system simulation."),
    ("S6 Necromass and MAOC/POC honesty",
     "Fu et al. 2025 report opposite-sign spatial associations (lower pH with higher necromass contributions). Supplementary rasters were inaccessible; no necromass Pg is invented (Extended Data Fig. 4). Parent ΔMAOC/ΔPOC remain climate-mixed and show weak association with N-driven ΔCUE (|ρ|≲0.2; Fig. 8b,c)."),
    ("S7 Climate bands and regional hotspots",
     "Tropical, Subtropical, Temperate and Boreal latitudinal bands summarise maps (Figs. 3–4). Regional dual-hit aggregates (India, North China, Europe, US Midwest, Southeast Asia) use dual-hit cells only (Fig. 7)."),
    ("S8 Figure and table inventory",
     "Main Figs 1–8 in figs/v07_imrd/. Extended Data Figs 1–4 and Tables 1–2 as listed in the main-text legends. Numbers locked to out/numbers_v03.json."),
]
for h, body in si_methods:
    add_heading_custom(si, h, level=2)
    add_para(si, body, size=10, first_line=False)

add_heading_custom(si, "Extended Data Figures", level=1)
ext = [
    ("ExtFig1_present_CUE", "Extended Data Fig. 1 | Present CUE (Tao 2023) on the aligned 10′ grid."),
    ("ExtFig2_chem_SIC_cropland", "Extended Data Fig. 2 | Chemical SIC loss on cropland (context for headline restriction)."),
    ("ExtFig3_partial_responses", "Extended Data Fig. 3 | HGB partial-response curves for CUE and fungal proportion versus pH."),
    ("ExtFig4_necromass_gap", "Extended Data Fig. 4 | Necromass path left open (Fu 2025 opposite-sign literature; no raster/Pg)."),
]
for stem, cap in ext:
    add_figure(si, stem, cap, width_in=5.8)

add_heading_custom(si, "Extended Data Tables", level=1)
t1 = (ROOT / "tables" / "ExtData_Table1_partial_slopes.md").read_text()
add_para(si, t1, size=8, first_line=False, align=WD_ALIGN_PARAGRAPH.LEFT)
t2 = (ROOT / "tables" / "ExtData_Table2_sensitivity_grid.md").read_text()
add_para(si, t2, size=8, first_line=False, align=WD_ALIGN_PARAGRAPH.LEFT)

si_path = OUT / "DualHit_SI_v07.docx"
si.save(si_path)
print("saved", si_path)

# meta
meta = {
    "version": "v07_imrd",
    "main": str(main_path),
    "si": str(si_path),
    "figures_dir": str(FIGS),
    "numbers": "out/numbers_v03.json",
    "main_figs": [
        "Fig1_dual_pathways", "Fig2_diagnostics", "Fig3_dph_chem_maps",
        "Fig4_mic_dual_maps", "Fig5_bivariate_dualhit", "Fig6_importance_sensitivity",
        "Fig7_hotspots_zooms", "Fig8_boundaries_MAOC",
    ],
}
(OUT / "word_build_meta_v07.json").write_text(json.dumps(meta, indent=2))
print("done")
