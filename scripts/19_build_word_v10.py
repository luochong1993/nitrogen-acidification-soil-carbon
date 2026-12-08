#!/usr/bin/env python3
"""Build DualHit Main Text + SI Word docs (v10; 5 main figures)."""
from __future__ import annotations
import json, re
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from PIL import Image

ROOT = Path("/workspace/soil_microbe")
FIGS = ROOT / "figs" / "v10_five"
OUT = ROOT / "manuscript"
OUT.mkdir(parents=True, exist_ok=True)
PREV = OUT / "_preview_png"
PREV.mkdir(exist_ok=True)
MD = (ROOT / "manuscript_draft_v10_Science_en.md").read_text()
NUM = json.loads((ROOT / "out" / "numbers_v03.json").read_text())
GAP = json.loads((ROOT / "out" / "gap_fill_results_v10.json").read_text())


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
    text = text.replace("**", "").strip()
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
    prev = PREV / f"v10_{stem}.png"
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
    if end_h:
        m = re.search(rf"{re.escape(start_h)}\n(.+?)\n{re.escape(end_h)}", md, re.S)
    else:
        m = re.search(rf"{re.escape(start_h)}\n(.+)$", md, re.S)
    if not m:
        return []
    block = m.group(1).strip()
    parts = re.split(r"\n\s*\n", block)
    return [p.strip() for p in parts if p.strip()]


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
add_para(doc, "Draft v10 · 5 main figures · Numbers locked: out/numbers_v03.json · Figures: figs/v10_five/",
         align=WD_ALIGN_PARAGRAPH.CENTER, first_line=False, size=9, space_after=12, color=RGBColor(0x55, 0x55, 0x55))

add_heading_custom(doc, "Abstract", level=1)
for a in section_paras(MD, "## Abstract", "---"):
    if a.startswith("**") or a.startswith("#"):
        continue
    add_para(doc, a, size=10, space_after=6)

add_heading_custom(doc, "Main text", level=1)
main_m = re.search(r"## Main text\n(.+?)\n---\n\n## Discussion", MD, re.S)
main_block = main_m.group(1).strip() if main_m else ""
chunks = re.split(r"\n(?=### )", main_block)

fig_map = {
    "Observational constraints from sites and profiles": (
        "Fig1_observation_points",
        "Fig. 1 | Observational constraints from profiles and microbial sites.",
    ),
    "Global patterns of the dual hit": (
        "Fig2_global_dualhit_maps",
        "Fig. 2 | Global patterns of the dual hit (SSP5-8.5, cropland∩acidifying).",
    ),
    "Path weights, sensitivity and mask dependence": (
        "Fig3_diagnostics_weights",
        "Fig. 3 | Path weights, sensitivity and observational tension.",
    ),
    "Country vulnerability and carbon-path budgets": (
        "Fig4_country_vulnerability",
        "Fig. 4 | Country vulnerability and dual-path budgets. India 0.54/0.30, China 0.11/0.14 Pg.",
    ),
    "Observational tests of the transfer decision": (
        "Fig5_observational_tests",
        "Fig. 5 | Observational tests and sensitivity of the dual-hit ledger.",
    ),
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
        if h in fig_map:
            stem, cap = fig_map[h]
            add_figure(doc, stem, cap)
    else:
        for para in re.split(r"\n\s*\n", chunk):
            para = para.strip()
            if para and not para.startswith("#"):
                add_para(doc, para)

add_heading_custom(doc, "Discussion", level=1)
for para in section_paras(MD, "## Discussion", "---"):
    if not para.startswith("#"):
        add_para(doc, para)

add_heading_custom(doc, "Methods", level=1)
for para in section_paras(MD, "## Methods", "---"):
    if not para.startswith("#"):
        add_para(doc, para, size=10, first_line=False)

add_heading_custom(doc, "Figure legends", level=1)
for para in section_paras(MD, "## Figure legends", "## Extended Data"):
    if para.startswith("**Fig"):
        add_caption(doc, para.strip("*"))

add_heading_custom(doc, "References", level=1)
for para in section_paras(MD, "## References", None):
    if re.match(r"^\d+\.", para):
        add_para(doc, para, size=9, first_line=False, space_after=4)

main_path = OUT / "DualHit_MainText_v10.docx"
doc.save(main_path)
print("saved", main_path)

# SI
si = Document()
for section in si.sections:
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.2)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.2)
p = si.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("Supplementary Information"); set_run_font(r, size=14, bold=True)
add_para(si, title, align=WD_ALIGN_PARAGRAPH.CENTER, first_line=False, italic=True, size=11)
add_para(si, "Draft v10 · Numbers: out/numbers_v03.json · Gap fill: out/gap_fill_results_v10.json · Figures: figs/v10_five/",
         align=WD_ALIGN_PARAGRAPH.CENTER, first_line=False, size=9, space_after=12, color=RGBColor(0x55,0x55,0x55))

ext = [
    ("ExtFig1_microbial_site_map", "Extended Data Fig. 1 | Microbial site locations on gridded CUE background."),
    ("ExtFig2_HGB_MAOC", "Extended Data Fig. 2 | HGB partial CUE and associative ΔCUE–ΔMAOC."),
    ("ExtFig3_fraction_ledger", "Extended Data Fig. 3 | Fraction associations and ledger magnitudes."),
    ("ExtFig4_gap_fill_sensitivity", "Extended Data Fig. 4 | Gap-fill sensitivity: SSP Top-5, fr thresholds, slope×ε table."),
    ("ExtFig5_country_top15", "Extended Data Fig. 5 | Top-15 countries by dual-hit chemical + microbial loss (SSP5-8.5)."),
]
add_heading_custom(si, "Extended Data figures", level=1)
for stem, cap in ext:
    add_figure(si, stem, cap, width_in=6.0)

# Also attach promoted detail from v08/v09 archives as SI data figures if present
v08 = ROOT / "figs" / "v08_huang_style"
extra = [
    (v08 / "ExtFig7_climate_landuse_site_slopes.png", "SI Fig. S1 | Climate-band and land-use site pH–CUE diagnostics (archive)."),
    (v08 / "ExtFig8_regional_dualhit_site_grid_slopes.png", "SI Fig. S2 | Regional dual-hit observational slopes (archive)."),
    (v08 / "ExtFig9_intensity_and_prior_counterfactual.png", "SI Fig. S3 | Intensity splits and prior counterfactual (archive)."),
    (v08 / "ExtFig10_wosis_microbial_match_and_sites.png", "SI Fig. S4 | WoSIS–microbial nearest matches (archive)."),
]
add_heading_custom(si, "Additional SI data figures (archives)", level=1)
for src, cap in extra:
    if not src.exists():
        continue
    prev = PREV / f"v10_{src.stem}.png"
    shrink_png(src, prev)
    p = si.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    run = p.add_run(); run.add_picture(str(prev), width=Inches(6.0))
    add_caption(si, cap)

add_heading_custom(si, "Point datasets used", level=1)
inv = json.loads((ROOT/"out"/"point_inventory_v08.json").read_text())
add_para(si, f"WoSIS QC profiles: n={inv['wosis_v7_n']:,} (SIC>0 {inv['wosis_sic_pos']:,}; SIC=0 {inv['wosis_sic_zero']:,}). Tao CUE meta sites: n={inv['tao_meta_n']} (paired pH–CUE n={inv['tao_meta_cue_ph_n']}). Yu fungal sites: n={inv['yu_n']:,}. Patoine MBC sites: n={inv['mbc_n']}.", first_line=False, size=10)

add_heading_custom(si, "Headline numbers (locked)", level=1)
h = NUM["headline_SSP585_crop_x_acid"]
add_para(si, f"SSP5-8.5 cropland∩acidifying: chemical SIC 0–30 = {h['chemical_SIC_loss_0_30_Pg']:.3f} Pg; 0–200 = {h['chemical_SIC_loss_0_200_Pg']:.3f} Pg; microbial ΔSOC mid = {h['microbial_dSOC_0_30_Pg_central']:.3f} Pg (sens {h['microbial_dSOC_0_30_Pg_sens_low']:.3f} to {h['microbial_dSOC_0_30_Pg_sens_high']:.3f}); dual-hit area = {h['masks']['dual_hit_area_Mkm2']:.2f} Mkm².", first_line=False, size=10)

add_heading_custom(si, "v10 gap-fill summary", level=1)
frs = GAP["fr_threshold_sensitivity"]
add_para(si, "Cropland fr thresholds (mic ΔSOC Pg): " + "; ".join(f"fr>{r['fr_gt']}: {r['mic_dSOC_Pg']:.3f}" for r in frs), first_line=False, size=9)
loo = GAP["leave_one_covariate_partial_pH_CUE"]
add_para(si, "Leave-one-covariate partial pH–CUE: " + "; ".join(f"drop={r['drop']}: {r['partial_pH_slope']:+.5f}" for r in loo), first_line=False, size=9)
add_para(si, "SSP India/China ranks: " + "; ".join(
    f"SSP{s}: IND#{GAP['ssp_country_top10'][s]['India_rank']} CHN#{GAP['ssp_country_top10'][s]['China_rank']}" for s in ["126","245","370","585"]
), first_line=False, size=9)
add_para(si, "Still field-only: " + "; ".join(GAP["still_field_only"]), first_line=False, size=9)

# Tables S1 from prior
si_md_path = ROOT / "out" / "SI_table_SSP_mask_v08.md"
if si_md_path.exists():
    add_heading_custom(si, "Tables S1–S3 — SSP × mask", level=1)
    lines = si_md_path.read_text().splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("# ") and not line.startswith("# SI"):
            i += 1; continue
        if line.startswith("## "):
            add_heading_custom(si, line[3:].strip(), level=2); i += 1; continue
        if line.startswith("|"):
            while i < len(lines) and lines[i].startswith("|"):
                add_para(si, lines[i], first_line=False, size=7.5, space_after=0); i += 1
            add_para(si, " ", first_line=False, size=6, space_after=4); continue
        if not line.strip():
            i += 1; continue
        buf = [line]; i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].startswith("#") and not lines[i].startswith("|"):
            buf.append(lines[i]); i += 1
        add_para(si, " ".join(buf), first_line=False, size=9, space_after=4)

ft_path = ROOT / "out" / "SI_falsifiable_tests_zh_en.md"
if ft_path.exists():
    add_heading_custom(si, "Falsifiable tests / experiment list", level=1)
    lines = ft_path.read_text().splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("#"):
            if line.startswith("## ") or line.startswith("### "):
                add_heading_custom(si, line.lstrip("# ").strip(), level=2)
            i += 1; continue
        if line.startswith("|"):
            while i < len(lines) and lines[i].startswith("|"):
                add_para(si, lines[i], first_line=False, size=7.5, space_after=0); i += 1
            add_para(si, " ", first_line=False, size=6, space_after=4); continue
        if line.strip() == "---" or not line.strip():
            i += 1; continue
        buf = [line]; i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].startswith("#") and not lines[i].startswith("|") and lines[i].strip() != "---":
            buf.append(lines[i]); i += 1
        add_para(si, " ".join(buf), first_line=False, size=9, space_after=4)

ct_path = ROOT / "out" / "country_dualhit_top15_v08.json"
if ct_path.exists():
    ct = json.loads(ct_path.read_text())
    add_heading_custom(si, "Country dual-hit Top-15", level=1)
    add_para(si, f"India rank {ct['India_rank_dual']} (mic {ct['India']['mic_loss_Pg']:.3f}; chem {ct['India']['chem_loss_Pg']:.3f}). China rank {ct['China_rank_dual']} (mic {ct['China']['mic_loss_Pg']:.3f}; chem {ct['China']['chem_loss_Pg']:.3f}).", first_line=False, size=10)
    for j, r in enumerate(ct["top15_dual"], 1):
        add_para(si, f"{j:2d}  {r['iso']:<4} {r['name']:<18} mic {r['mic_loss_Pg']:.3f}  chem {r['chem_loss_Pg']:.3f}  total {r['total_loss_Pg']:.3f}  {r['area_Mkm2']:.3f} Mkm²", first_line=False, size=8, space_after=0)

si_path = OUT / "DualHit_SI_v10.docx"
si.save(si_path)
print("saved", si_path)

meta = {
    "main": str(main_path),
    "si": str(si_path),
    "figs": str(FIGS),
    "main_figures": json.loads((ROOT/"out"/"v10_figure_meta.json").read_text())["main"],
}
(OUT / "word_build_meta_v10.json").write_text(json.dumps(meta, indent=2))
print(meta)
