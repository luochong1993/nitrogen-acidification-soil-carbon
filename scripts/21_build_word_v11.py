#!/usr/bin/env python3
"""Build DualHit Main Text + Huang-style SI Word docs (v11)."""
from __future__ import annotations
import json, re
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from PIL import Image

ROOT = Path("/workspace/soil_microbe")
FIGS = ROOT / "figs" / "v11_qa"
OUT = ROOT / "manuscript"
OUT.mkdir(parents=True, exist_ok=True)
PREV = OUT / "_preview_png"
PREV.mkdir(exist_ok=True)
MD = (ROOT / "manuscript_draft_v11_Science_en.md").read_text()
SI_MD = (ROOT / "manuscript_SI_v11_en.md").read_text()
NUM = json.loads((ROOT / "out" / "numbers_v03.json").read_text())
META = json.loads((ROOT / "out" / "v11_figure_meta.json").read_text())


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
    prev = PREV / f"v11_{stem}.png"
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



def _set_cell_text(cell, text, *, size=9, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.first_line_indent = Cm(0)
    run = p.add_run(str(text))
    set_run_font(run, size=size, bold=bold)


def _border_el(tag: str, val: str, sz: str = "0", color: str = "000000", space: str = "0"):
    from docx.oxml import OxmlElement
    el = OxmlElement(f"w:{tag}")
    el.set(qn("w:val"), val)
    el.set(qn("w:sz"), sz)
    el.set(qn("w:space"), space)
    el.set(qn("w:color"), color)
    return el


def set_three_line_borders(table):
    """Top + header-bottom + bottom borders only (no vertical / no body grid)."""
    from docx.oxml import OxmlElement

    tbl = table._tbl
    tblPr = tbl.tblPr
    if tblPr is None:
        tblPr = OxmlElement("w:tblPr")
        tbl.insert(0, tblPr)
    for child in list(tblPr):
        if child.tag == qn("w:tblBorders"):
            tblPr.remove(child)
    borders = OxmlElement("w:tblBorders")
    borders.append(_border_el("top", "single", "12"))      # 0.75 pt * 8 = 12
    borders.append(_border_el("left", "nil", "0"))
    borders.append(_border_el("bottom", "single", "12"))
    borders.append(_border_el("right", "nil", "0"))
    borders.append(_border_el("insideH", "nil", "0"))
    borders.append(_border_el("insideV", "nil", "0"))
    tblPr.append(borders)

    # Header row bottom rule (middle line of three-line table)
    for cell in table.rows[0].cells:
        tc = cell._tc
        tcPr = tc.get_or_add_tcPr()
        for child in list(tcPr):
            if child.tag == qn("w:tcBorders"):
                tcPr.remove(child)
        tcBorders = OxmlElement("w:tcBorders")
        tcBorders.append(_border_el("top", "nil", "0"))
        tcBorders.append(_border_el("left", "nil", "0"))
        tcBorders.append(_border_el("bottom", "single", "6"))  # thinner mid line
        tcBorders.append(_border_el("right", "nil", "0"))
        tcPr.append(tcBorders)


def add_table_caption(doc, text):
    """Caption above table: 'Table S1. ...' with label bold."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.first_line_indent = Cm(0)
    text = text.strip()
    if ". " in text:
        label, rest = text.split(". ", 1)
        r1 = p.add_run(label + ". ")
        set_run_font(r1, size=10, bold=True)
        r2 = p.add_run(rest)
        set_run_font(r2, size=10, italic=True)
    else:
        r = p.add_run(text)
        set_run_font(r, size=10, bold=True)
    return p


def add_three_line_table(doc, headers, rows, *, numeric_cols=None, size=9):
    """Science/Huang-style three-line Word table. numeric_cols: set of 0-based indices right-aligned."""
    from docx.oxml import OxmlElement

    numeric_cols = set(numeric_cols or range(1, len(headers)))
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.autofit = True
    # clear any default grid style borders via OOXML
    try:
        table.style = "Table Grid"
    except Exception:
        pass
    for i, h in enumerate(headers):
        align = WD_ALIGN_PARAGRAPH.RIGHT if i in numeric_cols else WD_ALIGN_PARAGRAPH.LEFT
        # first col usually text even if numeric_cols starts at 1
        if i == 0:
            align = WD_ALIGN_PARAGRAPH.LEFT
        _set_cell_text(table.rows[0].cells[i], h, size=size, bold=True, align=align)
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            align = WD_ALIGN_PARAGRAPH.RIGHT if ci in numeric_cols and ci != 0 else WD_ALIGN_PARAGRAPH.LEFT
            if ci == 0:
                align = WD_ALIGN_PARAGRAPH.LEFT
            _set_cell_text(table.rows[ri + 1].cells[ci], val, size=size, bold=False, align=align)
    set_three_line_borders(table)
    return table


def add_table_note(doc, text):
    p = add_para(doc, text, first_line=False, size=8, space_after=8, space_before=2,
                 align=WD_ALIGN_PARAGRAPH.LEFT)
    return p


def add_si_tables_s1_s3(doc):
    """Parse out/SI_table_SSP_mask_v08.md into real Tables S1–S3; clean S3 to 2-col."""
    # Table S1
    add_table_caption(doc, "Table S1. Microbial ΔSOC (Pg C, mid prior) by mask × SSP.")
    add_three_line_table(
        doc,
        headers=["SSP", "All land", "Cropland only", "Acidifying land", "Headline cropland∩acidifying"],
        rows=[
            ["SSP1-2.6", "11.44", "6.61", "−4.09", "−1.47"],
            ["SSP2-4.5", "19.71", "11.01", "−4.33", "−1.62"],
            ["SSP3-7.0", "29.62", "15.42", "−4.32", "−1.85"],
            ["SSP5-8.5", "36.60", "17.80", "−4.10", "−2.05"],
        ],
        numeric_cols={1, 2, 3, 4},
    )
    add_table_note(
        doc,
        "Note: Mask dependence of the microbial sign is a result. All-land and cropland-only integrals "
        "are positive under the Malik-direction prior because alkalinizing cells contribute CUE/SOC gains; "
        "acidifying and headline masks are negative. Source: out/numbers_v03.json.",
    )

    # Table S2
    add_table_caption(
        doc,
        "Table S2. Dual-hit / headline chemical–microbial ledger by SSP (SSP5-8.5 locked headline).",
    )
    add_three_line_table(
        doc,
        headers=[
            "SSP",
            "Mic. ΔSOC mid (Pg)",
            "Mic. sens low–high",
            "Chem SIC 0–30 (Pg)",
            "Chem SIC 0–200 (Pg)",
            "Dual-hit area (Mkm²)",
            "Headline area (Mkm²)",
            "India mic / chem (Pg)",
        ],
        rows=[
            ["SSP1-2.6", "−1.47", "−3.66–−0.37", "0.60", "4.46", "17.40", "23.33", "−0.29 / 0.16"],
            ["SSP2-4.5", "−1.62", "−4.04–−0.40", "0.67", "4.75", "15.57", "21.16", "−0.37 / 0.27"],
            ["SSP3-7.0", "−1.85", "−4.61–−0.46", "0.85", "5.93", "14.71", "19.51", "−0.47 / 0.41"],
            ["SSP5-8.5", "−2.05", "−5.09–−0.51", "0.89", "6.06", "13.93", "19.30", "−0.58 / 0.45"],
        ],
        numeric_cols={1, 2, 3, 4, 5, 6, 7},
        size=8,
    )
    add_table_note(
        doc,
        "Note: India hotspot values follow the geographic India box in numbers_v03 hotspots "
        "(also Fig. 4c). Fig. 4a and Fig. S5 rank countries by ISO ADM0 on dual-hit cells "
        "(India #1; China #2); ISO India totals are slightly lower than the geographic box "
        "because the box includes near-border cells.",
    )

    # Table S3 — cleaned single 2-column table (merged former addendum)
    add_table_caption(
        doc,
        "Table S3. Diagnostic site-slope versus Malik prior scale (not a replacement headline).",
    )
    add_three_line_table(
        doc,
        headers=["Item", "Value"],
        rows=[
            ["Locked mid-prior microbial ΔSOC", "−2.046 Pg"],
            ["Tao meta OLS slope / Malik mid (+0.03)", "−2.722"],
            ["Naive linear rescaling by site/prior ratio (diagnostic only)", "+5.568 Pg"],
            ["Cropland partial / Malik mid ratio", "−0.538"],
            ["Naive partial-rescaled diagnostic Pg", "+1.101 Pg"],
        ],
        numeric_cols={1},
    )
    add_table_note(
        doc,
        "Note: Substituting the observational site slope for the Malik-direction prior would flip the "
        "sign of a linearly rescaled topsoil microbial total under the same ΔpH field. Reported as a "
        "sensitivity diagnostic only (hardening_diagnostics_v08.json; experiment_results_v09.json). "
        "Abstract and main-text Pg remain the locked mid-prior ledger (−2.05 Pg).",
    )


# ===================== MAIN =====================
doc = Document()
for section in doc.sections:
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.2)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.2)

title = re.search(r"^# (.+)$", MD, re.M).group(1)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(6)
r = p.add_run(title); set_run_font(r, size=16, bold=True)
add_para(doc, "Authors: [to be completed]", align=WD_ALIGN_PARAGRAPH.CENTER, first_line=False, italic=True, size=10, space_after=4)
add_para(doc, "Draft v11 · 5 main figures · SI Figs. S1–S10 · Numbers locked: out/numbers_v03.json · Figures: figs/v11_qa/",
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
for para in section_paras(MD, "## Figure legends", "## Supplementary"):
    if para.startswith("**Fig"):
        add_caption(doc, para.strip("*"))

add_heading_custom(doc, "References", level=1)
for para in section_paras(MD, "## References", None):
    if re.match(r"^\d+\.", para):
        add_para(doc, para, size=9, first_line=False, space_after=4)

main_path = OUT / "DualHit_MainText_v11.docx"
doc.save(main_path)
print("saved", main_path)

# ===================== SI (Huang style) =====================
si = Document()
for section in si.sections:
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.2)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.2)

# Cover
p = si.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("Supplementary Materials for"); set_run_font(r, size=14, bold=True)
add_para(si, title, align=WD_ALIGN_PARAGRAPH.CENTER, first_line=False, italic=False, size=12, space_after=6)
add_para(si, "Authors: [to be completed]", align=WD_ALIGN_PARAGRAPH.CENTER, first_line=False, italic=True, size=10, space_after=2)
add_para(si, "Corresponding authors: [to be completed]", align=WD_ALIGN_PARAGRAPH.CENTER, first_line=False, size=10, space_after=6)
add_para(si, "Science [journal placeholder]", align=WD_ALIGN_PARAGRAPH.CENTER, first_line=False, size=10, space_after=2)
add_para(si, "DOI: [to be assigned]", align=WD_ALIGN_PARAGRAPH.CENTER, first_line=False, size=10, space_after=14)

add_para(si, "The PDF file includes:", align=WD_ALIGN_PARAGRAPH.LEFT, first_line=False, bold=True, size=11, space_after=4)
for item in [
    "Materials and Methods",
    "Supplementary Text",
    "Figs. S1 to S10",
    "Tables S1 to S3",
    "References",
]:
    add_para(si, item, align=WD_ALIGN_PARAGRAPH.LEFT, first_line=False, size=11, space_after=2)

# Materials and Methods from SI md
add_heading_custom(si, "Materials and Methods", level=1)
mm = re.search(r"# Materials and Methods\n(.+?)\n---\n\n# Supplementary Text", SI_MD, re.S)
if mm:
    for para in re.split(r"\n\s*\n", mm.group(1).strip()):
        para = para.strip()
        if para:
            add_para(si, para, size=10, first_line=False, space_after=6)

add_heading_custom(si, "Supplementary Text", level=1)
st = re.search(r"# Supplementary Text\n(.+?)\n---\n\n# Figs", SI_MD, re.S)
if st:
    block = st.group(1).strip()
    for chunk in re.split(r"\n(?=## )", block):
        chunk = chunk.strip()
        if not chunk:
            continue
        if chunk.startswith("## "):
            lines = chunk.split("\n", 1)
            add_heading_custom(si, lines[0].replace("## ", "").strip(), level=2)
            body = lines[1].strip() if len(lines) > 1 else ""
            for para in re.split(r"\n\s*\n", body):
                if para.strip():
                    add_para(si, para.strip(), size=10, first_line=False, space_after=6)
        else:
            for para in re.split(r"\n\s*\n", chunk):
                if para.strip():
                    add_para(si, para.strip(), size=10, first_line=False, space_after=6)

# Figs S1–S10
add_heading_custom(si, "Figs. S1 to S10", level=1)
si_figs = [
    ("FigS01_microbial_site_map", "Fig. S1 | Microbial site locations on gridded CUE background. Tao CUE meta sites, Yu fungal-proportion sites and Patoine MBC sites over the Tao-product CUE field."),
    ("FigS02_HGB_partial_MAOC", "Fig. S2 | HGB partial CUE response on cropland (a) and associative hexbin of N-driven ΔCUE versus parent ΔMAOC (b)."),
    ("FigS03_fraction_ledger", "Fig. S3 | Fraction associations and ledger magnitudes. a, Spearman ρ on the headline mask. b, Dual-hit path totals versus parent fraction |Pg|."),
    ("FigS04_necromass_data_gap", "Fig. S4 | Necromass data gap (data panels, not a flowchart). a, Signed expectation versus Fu literature signs. b, Binary data availability."),
    ("FigS05_country_top15", "Fig. S5 | Top-15 countries by dual-hit chemical + microbial loss (SSP5-8.5)."),
    ("FigS06_climate_landuse_site_slopes", "Fig. S6 | Climate-band and land-use site pH–CUE diagnostics."),
    ("FigS07_regional_dualhit_slopes", "Fig. S7 | Regional observational slopes in dual-hit geographies (sites + grids)."),
    ("FigS08_intensity_prior_counterfactual", "Fig. S8 | Intensity splits and prior-counterfactual diagnostic scale."),
    ("FigS09_wosis_microbial_match", "Fig. S9 | WoSIS–microbial nearest matches and co-located pH–CUE."),
    ("FigS10_gap_fill_sensitivity", "Fig. S10 | Gap-fill sensitivity: SSP Top-5, cropland-fraction thresholds, slope×ε table."),
]
for stem, cap in si_figs:
    add_figure(si, stem, cap, width_in=6.1)

# Tables — real Word three-line tables (Science/Huang style)
add_heading_custom(si, "Tables S1 to S3", level=1)
add_si_tables_s1_s3(si)

# Falsifiable tests abbreviated
ft_path = ROOT / "out" / "SI_falsifiable_tests_zh_en.md"
if ft_path.exists():
    add_heading_custom(si, "Falsifiable tests (summary)", level=1)
    add_para(si, "Full bilingual decision rule and observational readout are archived in out/SI_falsifiable_tests_zh_en.md. Observational tests already computed: regional dual-hit slopes (Fig. S7), intensity splits and prior counterfactual (Fig. S8), WoSIS–microbial matches (Fig. S9). Forward field designs still required: paired ΔpH–CUE–SOC on fertilised dual-hit plots; multi-year CUE time series; necromass resampling without inventing Pg.",
             first_line=False, size=9)

add_heading_custom(si, "References", level=1)
for para in [
    "1. Huang, Y. et al. Size, distribution, and vulnerability of the global soil inorganic carbon. Science 384, 233–239 (2024).",
    "2. Tao, F. et al. Microbial carbon use efficiency promotes global soil carbon storage. Nature (2023).",
    "3. Malik, A. A. et al. Land use driven change in soil pH affects microbial carbon cycling processes. Nature Communications (2018).",
    "4. Yu, X. et al. Global patterns of soil fungal relative abundance and its responses to climate and land use.",
    "5. Patoine, G. et al. Drivers of microbial biomass carbon across global soils.",
    "6. Fu, Y. et al. Global patterns of soil microbial necromass carbon (Fu 2025; figshare ingest HTTP 403 in this build).",
]:
    add_para(si, para, size=9, first_line=False, space_after=4)

si_path = OUT / "DualHit_SI_v11.docx"
si.save(si_path)
print("saved", si_path)
si_path_b = OUT / "DualHit_SI_v11b.docx"
si.save(si_path_b)
print("saved", si_path_b)

meta = {
    "main": str(main_path),
    "si": str(si_path),
    "figs": str(FIGS),
    "main_figures": META["main"],
    "si_figures": META["si"],
    "qa": str(ROOT / "figure_qa_v11_zh.md"),
}
(OUT / "word_build_meta_v11.json").write_text(json.dumps(meta, indent=2))
print(json.dumps(meta, indent=2))
