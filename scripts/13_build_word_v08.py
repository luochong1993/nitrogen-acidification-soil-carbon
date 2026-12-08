#!/usr/bin/env python3
"""Build DualHit Main Text + SI Word docs (v08 Huang style)."""
from __future__ import annotations
import json, re
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from PIL import Image

ROOT = Path("/workspace/soil_microbe")
FIGS = ROOT / "figs" / "v08_huang_style"
OUT = ROOT / "manuscript"
OUT.mkdir(parents=True, exist_ok=True)
PREV = OUT / "_preview_png"
PREV.mkdir(exist_ok=True)
MD = (ROOT / "manuscript_draft_v08_Science_en.md").read_text()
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
    prev = PREV / f"v08_{stem}.png"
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
add_para(doc, "Draft v08 Science rhythm · Numbers locked: out/numbers_v03.json · Figures: figs/v08_huang_style/",
         align=WD_ALIGN_PARAGRAPH.CENTER, first_line=False, size=9, space_after=12, color=RGBColor(0x55, 0x55, 0x55))

add_heading_custom(doc, "Abstract", level=1)
for a in section_paras(MD, "## Abstract", "---"):
    if a.startswith("**") or a.startswith("#"):
        continue
    add_para(doc, a, size=10, space_after=6)

# Main text with thematic subheads (Science style — no "Results" umbrella required,
# but we keep continuous narrative under ## Main text)
add_heading_custom(doc, "Main text", level=1)
main_m = re.search(r"## Main text\n(.+?)\n---\n\n## Discussion", MD, re.S)
main_block = main_m.group(1).strip() if main_m else ""
chunks = re.split(r"\n(?=### )", main_block)

fig_map = {
    "Observational constraints from sites and profiles": (
        "Fig1_observation_points",
        "Fig. 1 | Observational constraints from profiles and microbial sites. a,b, WoSIS SIC>0 and SIC=0 points. c, pH–SIC boxplots. d, Tao meta pH–CUE. e, Yu fungi–pH. f, Patoine MBC–pH.",
    ),
    "Global patterns of the dual hit": (
        "Fig2_global_dualhit_maps",
        "Fig. 2 | Global patterns of the dual hit (SSP5-8.5, cropland∩acidifying). a,b, ΔpH. c,d, Chemical SIC loss. e,f, Microbial SOC loss.",
    ),
    "Path weights, sensitivity and mask dependence": (
        "Fig3_diagnostics_weights",
        "Fig. 3 | Path weights, sensitivity and mask dependence. a, pH–CUE slopes. b, Slope×ε heatmap. c, Mask contrast. d, Paths across SSPs.",
    ),
    "Country vulnerability and carbon-path budgets": (
        "Fig4_vulnerability_budgets",
        "Fig. 4 | Country vulnerability and dual-path budgets. a, Top-10 countries (ADM0 ISO; not geographic regions): India 0.54/0.30, China 0.11/0.14 Pg. b, Surface dual-hit vs chemical 0–200 cm. c, India/N. China maps. d, Chem vs mic hexbin.",
    ),
    "Regional vulnerability and carbon-path budgets": (
        "Fig4_vulnerability_budgets",
        "Fig. 4 | Country vulnerability and dual-path budgets. a, Top-10 countries (ADM0 ISO). b, Surface dual-hit vs chemical depth. c, India/N. China maps. d, Chem vs mic hexbin.",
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

main_path = OUT / "DualHit_MainText_v09.docx"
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
add_para(si, "Draft v08+v09 · Numbers: out/numbers_v03.json · Point inventory: out/point_inventory_v08.json",
         align=WD_ALIGN_PARAGRAPH.CENTER, first_line=False, size=9, space_after=12, color=RGBColor(0x55,0x55,0x55))

ext = [
    ("ExtFig1_microbial_site_map", "Extended Data Fig. 1 | Microbial site locations on gridded CUE background."),
    ("ExtFig2_hotspot_zooms", "Extended Data Fig. 2 | Hotspot zooms of dual-hit intensity (India, N. China)."),
    ("ExtFig3_HGB_MAOC", "Extended Data Fig. 3 | HGB partial CUE and associative ΔCUE–ΔMAOC."),
    ("ExtFig4_necromass_gap", "Extended Data Fig. 4 | Fraction associations and ledger magnitudes."),
    ("ExtFig5_site_hardening", "Extended Data Fig. 5 | Site hardening: Tao bootstrap CI + WoSIS SIC presence."),
    ("ExtFig6_country_top15_dualhit", "Extended Data Fig. 6 | Top-15 countries by dual-hit chemical + microbial loss (SSP5-8.5; ADM0 ISO). India 0.544/0.300; China 0.110/0.142 Pg."),
    ("ExtFig7_climate_landuse_site_slopes", "Extended Data Fig. 7 | Climate-band Tao scatters and land-use pH–CUE slopes (sites + grid partials)."),
    ("ExtFig8_regional_dualhit_site_grid_slopes", "Extended Data Fig. 8 | Regional dual-hit observational slopes (Tao/Yu/MBC sites + IND/CHN dual-hit grids)."),
    ("ExtFig9_intensity_and_prior_counterfactual", "Extended Data Fig. 9 | Nin/land-cover intensity splits and site-prior counterfactual microbial Pg (diagnostic; headline locked)."),
    ("ExtFig10_wosis_microbial_match_and_sites", "Extended Data Fig. 10 | WoSIS–microbial nearest matches and India–China site map."),
]
add_heading_custom(si, "Extended Data figures", level=1)
for stem, cap in ext:
    add_figure(si, stem, cap, width_in=6.0)

add_heading_custom(si, "Point datasets used", level=1)
inv = json.loads((ROOT/"out"/"point_inventory_v08.json").read_text())
add_para(si, f"WoSIS QC profiles: n={inv['wosis_v7_n']:,} (SIC>0 {inv['wosis_sic_pos']:,}; SIC=0 {inv['wosis_sic_zero']:,}). Tao CUE meta sites: n={inv['tao_meta_n']} (paired pH–CUE n={inv['tao_meta_cue_ph_n']}). Yu fungal sites: n={inv['yu_n']:,}. Patoine MBC sites: n={inv['mbc_n']}.", first_line=False, size=10)
add_para(si, "Elements in dual-hit site panels: pH, SIC, SOC, CUE, fungal proportion, MBC. Necromass omitted from the Pg ledger pending an aligned global raster.", first_line=False, size=10)

add_heading_custom(si, "Headline numbers (locked)", level=1)
h = NUM["headline_SSP585_crop_x_acid"]
add_para(si, f"SSP5-8.5 cropland∩acidifying: chemical SIC 0–30 = {h['chemical_SIC_loss_0_30_Pg']:.3f} Pg; 0–200 = {h['chemical_SIC_loss_0_200_Pg']:.3f} Pg; microbial ΔSOC mid = {h['microbial_dSOC_0_30_Pg_central']:.3f} Pg (sens {h['microbial_dSOC_0_30_Pg_sens_low']:.3f} to {h['microbial_dSOC_0_30_Pg_sens_high']:.3f}); dual-hit area = {h['masks']['dual_hit_area_Mkm2']:.2f} Mkm²; dual-hit chem/mic = {h['dual_hit_chemical_SIC_loss_0_30_Pg']:.3f} / {h['dual_hit_microbial_dSOC_Pg']:.3f} Pg.", first_line=False, size=10)

add_heading_custom(si, "Tables S1–S3 — SSP × mask and diagnostic scale", level=1)
si_md_path = ROOT / "out" / "SI_table_SSP_mask_v08.md"
if si_md_path.exists():
    lines = si_md_path.read_text().splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("# ") and not line.startswith("# SI"):
            i += 1
            continue
        if line.startswith("## "):
            add_heading_custom(si, line[3:].strip(), level=2)
            i += 1
            continue
        if line.startswith("|"):
            while i < len(lines) and lines[i].startswith("|"):
                add_para(si, lines[i], first_line=False, size=7.5, space_after=0)
                i += 1
            add_para(si, " ", first_line=False, size=6, space_after=4)
            continue
        if not line.strip():
            i += 1
            continue
        # accumulate paragraph until blank
        buf = [line]
        i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].startswith("#") and not lines[i].startswith("|"):
            buf.append(lines[i])
            i += 1
        add_para(si, " ".join(buf), first_line=False, size=9, space_after=4)

# Observational experiment archive (v09)
exp_path = ROOT / "out" / "experiment_results_v09.json"
if exp_path.exists():
    exp = json.loads(exp_path.read_text())
    add_heading_custom(si, "Observational diagnostics already run (v09)", level=1)
    cf = exp["counterfactual_diagnostic_mic_Pg"]
    add_para(si, (
        f"Regional dual-hit grid pH–CUE: ISO IND {exp['grid_regional_diagnostics']['ISO_IND_dualhit_pH_CUE']['slope']:.3f}/pH; "
        f"ISO CHN {exp['grid_regional_diagnostics']['ISO_CHN_dualhit_pH_CUE']['slope']:.3f}/pH. "
        f"Tao China-region sites {exp['tao_pH_CUE_strata']['China_broad']['slope']:.3f}/pH (n={exp['tao_pH_CUE_strata']['China_broad']['n']}). "
        f"Site-prior counterfactual diagnostic microbial Pg = {cf['naive_site_rescaled_Pg']:+.2f} "
        f"(locked headline {cf['locked_headline_mid_prior_Pg']:.2f} Pg). "
        f"WoSIS–Tao matches ≤0.5°: n={exp['wosis_microbial_nearest_match']['tao_wosis']['n_matched']}. "
        f"Necromass: {exp['necromass_attempt']['Fu2025_figshare_29656874']}; no Pg invented. "
        f"Full JSON: out/experiment_results_v09.json."
    ), first_line=False, size=9)
    add_para(si, exp["decision_rule_observational_readout"]["summary"], first_line=False, size=9)

# Falsifiable tests (SI section)
ft_path = ROOT / "out" / "SI_falsifiable_tests_zh_en.md"
if ft_path.exists():
    add_heading_custom(si, "Falsifiable tests / experiment list", level=1)
    lines = ft_path.read_text().splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("# SI") or line.startswith("# "):
            i += 1
            continue
        if line.startswith("## "):
            add_heading_custom(si, line[3:].strip(), level=2)
            i += 1
            continue
        if line.startswith("### "):
            add_heading_custom(si, line[4:].strip(), level=2)
            i += 1
            continue
        if line.startswith("|"):
            while i < len(lines) and lines[i].startswith("|"):
                add_para(si, lines[i], first_line=False, size=7.5, space_after=0)
                i += 1
            add_para(si, " ", first_line=False, size=6, space_after=4)
            continue
        if line.strip() == "---":
            i += 1
            continue
        if not line.strip():
            i += 1
            continue
        buf = [line]
        i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].startswith("#") and not lines[i].startswith("|") and lines[i].strip() != "---":
            buf.append(lines[i])
            i += 1
        add_para(si, " ".join(buf), first_line=False, size=9, space_after=4)

ct_path = ROOT / "out" / "country_dualhit_top15_v08.json"
if ct_path.exists():
    ct = json.loads(ct_path.read_text())
    add_heading_custom(si, "Country dual-hit Top-15 (Extended Data Fig. 6)", level=1)
    add_para(
        si,
        f"India rank {ct['India_rank_dual']} (mic {ct['India']['mic_loss_Pg']:.3f} Pg; chem {ct['India']['chem_loss_Pg']:.3f} Pg; {ct['India']['area_Mkm2']:.2f} Mkm²). "
        f"China rank {ct['China_rank_dual']} (mic {ct['China']['mic_loss_Pg']:.3f}; chem {ct['China']['chem_loss_Pg']:.3f}; {ct['China']['area_Mkm2']:.2f} Mkm²).",
        first_line=False, size=10,
    )
    add_para(si, "Rank  ISO   Country            Mic loss  Chem loss  Total   Area Mkm²", first_line=False, size=8, space_after=1)
    for j, r in enumerate(ct["top15_dual"], 1):
        line = f"{j:2d}    {r['iso']:<4} {r['name']:<18} {r['mic_loss_Pg']:8.3f}  {r['chem_loss_Pg']:9.3f}  {r['total_loss_Pg']:6.3f}  {r['area_Mkm2']:8.3f}"
        add_para(si, line, first_line=False, size=8, space_after=0)

si_path = OUT / "DualHit_SI_v09.docx"
si.save(si_path)
print("saved", si_path)

meta = {
    "main": str(main_path),
    "si": str(si_path),
    "figs": str(FIGS),
    "abstract_words": len(re.findall(r"[A-Za-z0-9'\-]+", section_paras(MD, '## Abstract', '---')[0])),
}
(OUT / "word_build_meta_v09.json").write_text(json.dumps(meta, indent=2))
print(meta)
