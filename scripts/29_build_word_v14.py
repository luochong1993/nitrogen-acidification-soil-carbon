#!/usr/bin/env python3
"""Build DualHit Main Text + SI Word documents (v14).

Expands prose to Nature-sister / Science density, inserts numbered native
Word (OMML) equations with symbol definitions, and a 53-item DOI-checked
reference list. Figures and locked numbers are unchanged from v13 / numbers_v03.
"""
from __future__ import annotations

import os
import re
import sys
import json
from pathlib import Path

# pandoc shipped inside pypandoc
os.environ["PATH"] = (
    "/home/box/.local/lib/python3.13/site-packages/pypandoc/files:"
    + os.environ.get("PATH", "")
)

ROOT = Path("/workspace/soil_microbe")
sys.path.insert(0, str(ROOT / "scripts" / "_lib"))
import omml  # noqa: E402
from refs_v14 import REFS  # noqa: E402

omml.CACHE = str(ROOT / "scripts" / "_lib" / "_omml_cache_v14.json")
if Path(omml.CACHE).exists():
    omml._cache = json.loads(Path(omml.CACHE).read_text())
else:
    omml._cache = {}

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from PIL import Image

FIGS = ROOT / "figs" / "v13_balanced"
OUT = ROOT / "manuscript"
OUT.mkdir(parents=True, exist_ok=True)
PREV = OUT / "_preview_png"
PREV.mkdir(exist_ok=True)

MAIN_MD = (ROOT / "manuscript_draft_v14_Nature_en.md").read_text()
METH_MD = (ROOT / "manuscript_methods_v14_en.md").read_text()
SI_MD = (ROOT / "manuscript_SI_v14_en.md").read_text()


# ---------------------------------------------------------------------------
# typography
# ---------------------------------------------------------------------------
def set_run_font(run, name="Times New Roman", size=11, bold=False, italic=False, color=None, superscript=False):
    run.font.name = name
    if run._element.rPr is not None:
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.font.superscript = superscript
    if color is not None:
        run.font.color.rgb = color


def _new_para(doc, *, size=11, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_line=True,
              space_after=8, space_before=0, line=1.15):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_after = Pt(space_after)
    pf.space_before = Pt(space_before)
    pf.line_spacing = line
    if first_line and align == WD_ALIGN_PARAGRAPH.JUSTIFY:
        pf.first_line_indent = Cm(0.75)
    else:
        pf.first_line_indent = Cm(0)
    return p


TOKEN = re.compile(
    r"(\*\*[^*]+?\*\*|\*[^*]+?\*|\{[0-9,\u2013\- ]+\}|`[^`]+`)"
)


def add_rich(p, text, *, size=11, italic=False, bold=False, color=None):
    """Write text with **bold**, *italic*, {1,2,3} superscript citations."""
    text = text.replace("\u00a0", " ")
    parts = TOKEN.split(text)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            r = p.add_run(part[2:-2])
            set_run_font(r, size=size, bold=True, italic=italic, color=color)
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            r = p.add_run(part[1:-1])
            set_run_font(r, size=size, bold=bold, italic=True, color=color)
        elif part.startswith("{") and part.endswith("}") and re.fullmatch(r"\{[0-9,\u2013\- ]+\}", part):
            inner = part[1:-1].replace(" ", "").replace("-", "\u2013")
            r = p.add_run(inner)
            set_run_font(r, size=size, superscript=True, color=color)
        elif part.startswith("`") and part.endswith("`"):
            r = p.add_run(part[1:-1])
            set_run_font(r, size=size, italic=True, color=color)
        else:
            r = p.add_run(part)
            set_run_font(r, size=size, bold=bold, italic=italic, color=color)
    return p


def add_para(doc, text, *, size=11, bold=False, italic=False, space_after=8, space_before=0,
             align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_line=True, color=None, line=1.15):
    p = _new_para(doc, size=size, align=align, first_line=first_line,
                  space_after=space_after, space_before=space_before, line=line)
    add_rich(p, text, size=size, italic=italic, bold=bold, color=color)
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
        add_rich(p, rest, size=9)
    else:
        add_rich(p, text, size=9)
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
    prev = PREV / f"v14_{stem}.png"
    shrink_png(src, prev)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.first_line_indent = Cm(0)
    run = p.add_run()
    run.add_picture(str(prev), width=Inches(width_in))
    add_caption(doc, caption)


def add_equation(doc, tex, label):
    # page text width ~ 6.5 in with 2.2 cm margins on A4 is a bit less; use 6.5 as parent
    return omml.add_equation(doc, tex, str(label), text_width_in=6.5, size=11)


# ---------------------------------------------------------------------------
# three-line tables (SI)
# ---------------------------------------------------------------------------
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
    el = OxmlElement(f"w:{tag}")
    el.set(qn("w:val"), val)
    el.set(qn("w:sz"), sz)
    el.set(qn("w:space"), space)
    el.set(qn("w:color"), color)
    return el


def set_three_line_borders(table):
    tbl = table._tbl
    tblPr = tbl.tblPr
    if tblPr is None:
        tblPr = OxmlElement("w:tblPr")
        tbl.insert(0, tblPr)
    for child in list(tblPr):
        if child.tag == qn("w:tblBorders"):
            tblPr.remove(child)
    borders = OxmlElement("w:tblBorders")
    borders.append(_border_el("top", "single", "12"))
    borders.append(_border_el("left", "nil", "0"))
    borders.append(_border_el("bottom", "single", "12"))
    borders.append(_border_el("right", "nil", "0"))
    borders.append(_border_el("insideH", "nil", "0"))
    borders.append(_border_el("insideV", "nil", "0"))
    tblPr.append(borders)
    for cell in table.rows[0].cells:
        tc = cell._tc
        tcPr = tc.get_or_add_tcPr()
        for child in list(tcPr):
            if child.tag == qn("w:tcBorders"):
                tcPr.remove(child)
        tcBorders = OxmlElement("w:tcBorders")
        tcBorders.append(_border_el("top", "nil", "0"))
        tcBorders.append(_border_el("left", "nil", "0"))
        tcBorders.append(_border_el("bottom", "single", "6"))
        tcBorders.append(_border_el("right", "nil", "0"))
        tcPr.append(tcBorders)


def add_table_caption(doc, text):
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
    numeric_cols = set(numeric_cols or range(1, len(headers)))
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.autofit = True
    try:
        table.style = "Table Grid"
    except Exception:
        pass
    for i, h in enumerate(headers):
        align = WD_ALIGN_PARAGRAPH.RIGHT if i in numeric_cols and i != 0 else WD_ALIGN_PARAGRAPH.LEFT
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
    return add_para(doc, text, first_line=False, size=8, space_after=8, space_before=2,
                    align=WD_ALIGN_PARAGRAPH.LEFT)


def add_si_tables(doc):
    add_table_caption(doc, "Table S1. Microbial \u0394SOC (Pg C, mid prior) by mask \u00d7 SSP.")
    add_three_line_table(
        doc,
        headers=["SSP", "All land", "Cropland only", "Acidifying land", "Headline cropland\u2229acidifying"],
        rows=[
            ["SSP1-2.6", "11.44", "6.61", "\u22124.09", "\u22121.47"],
            ["SSP2-4.5", "19.71", "11.01", "\u22124.33", "\u22121.62"],
            ["SSP3-7.0", "29.62", "15.42", "\u22124.32", "\u22121.85"],
            ["SSP5-8.5", "36.60", "17.80", "\u22124.10", "\u22122.05"],
        ],
        numeric_cols={1, 2, 3, 4},
    )
    add_table_note(
        doc,
        "Note: Mask dependence of the microbial sign is a result (main text equation (10)). "
        "All-land and cropland-only integrals are positive under the Malik-direction prior because "
        "alkalinizing cells contribute CUE/SOC gains; acidifying and headline masks are negative. "
        "Source: out/numbers_v03.json.",
    )

    add_table_caption(
        doc,
        "Table S2. Dual-hit / headline chemical\u2013microbial ledger by SSP (SSP5-8.5 locked headline).",
    )
    add_three_line_table(
        doc,
        headers=[
            "SSP",
            "Mic. \u0394SOC mid (Pg)",
            "Mic. sens low\u2013high",
            "Chem SIC 0\u201330 (Pg)",
            "Chem SIC 0\u2013200 (Pg)",
            "Dual-hit area (Mkm\u00b2)",
            "Headline area (Mkm\u00b2)",
            "India mic / chem (Pg)",
        ],
        rows=[
            ["SSP1-2.6", "\u22121.47", "\u22123.66\u2013\u22120.37", "0.60", "4.46", "17.40", "23.33", "\u22120.29 / 0.16"],
            ["SSP2-4.5", "\u22121.62", "\u22124.04\u2013\u22120.40", "0.67", "4.75", "15.57", "21.16", "\u22120.37 / 0.27"],
            ["SSP3-7.0", "\u22121.85", "\u22124.61\u2013\u22120.46", "0.85", "5.93", "14.71", "19.51", "\u22120.47 / 0.41"],
            ["SSP5-8.5", "\u22122.05", "\u22125.09\u2013\u22120.51", "0.89", "6.06", "13.93", "19.30", "\u22120.58 / 0.45"],
        ],
        numeric_cols={1, 2, 3, 4, 5, 6, 7},
        size=8,
    )
    add_table_note(
        doc,
        "Note: India hotspot values follow the geographic India box in numbers_v03 hotspots "
        "(also Fig. 4c). Fig. 4a and Fig. S5 rank countries by ISO ADM0 on dual-hit cells "
        "(India first; China second; equation (14)); ISO India totals are slightly lower than the "
        "geographic box because the box includes near-border cells.",
    )

    add_table_caption(
        doc,
        "Table S3. Diagnostic site-slope versus Malik prior scale (not a replacement headline).",
    )
    add_three_line_table(
        doc,
        headers=["Item", "Value"],
        rows=[
            ["Locked mid-prior microbial \u0394SOC", "\u22122.046 Pg"],
            ["Tao meta OLS slope / Malik mid (+0.03)", "\u22122.722"],
            ["Naive linear rescaling by site/prior ratio (diagnostic only)", "+5.568 Pg"],
            ["Cropland partial / Malik mid ratio", "\u22120.538"],
            ["Naive partial-rescaled diagnostic Pg", "+1.101 Pg"],
        ],
        numeric_cols={1},
    )
    add_table_note(
        doc,
        "Note: Substituting the observational site slope for the Malik-direction prior would flip the "
        "sign of a linearly rescaled topsoil microbial total under the same \u0394pH field (equation (13)). "
        "Reported as a sensitivity diagnostic only. Abstract and main-text Pg remain the locked mid-prior "
        "ledger (\u22122.05 Pg).",
    )


def add_references(doc, refs=REFS, start=1):
    for i, ref in enumerate(refs, start=start):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf = p.paragraph_format
        pf.space_after = Pt(3)
        pf.space_before = Pt(0)
        pf.first_line_indent = Cm(0)
        pf.left_indent = Cm(0.75)
        pf.first_line_indent = Cm(-0.75)
        r0 = p.add_run(f"{i}. ")
        set_run_font(r0, size=9)
        add_rich(p, ref, size=9)


# ---------------------------------------------------------------------------
# markdown block parser: paragraphs, ### headings, @@eq:N tex @@
# ---------------------------------------------------------------------------
EQ_RE = re.compile(r"@@eq:([0-9]+)\n(.*?)\n@@", re.S)


def iter_blocks(md: str):
    """Yield ('h', level, text) | ('p', text) | ('eq', num, tex)."""
    md = md.strip()
    pos = 0
    # split on eq markers first, then paragraphs
    pieces = EQ_RE.split(md)
    # EQ_RE.split -> [text, num, tex, text, num, tex, ...]
    i = 0
    while i < len(pieces):
        if i == 0 or i % 3 == 0:
            text = pieces[i]
            # paragraph / heading split
            chunks = re.split(r"\n\s*\n", text)
            for ch in chunks:
                ch = ch.strip()
                if not ch:
                    continue
                if ch.startswith("### "):
                    lines = ch.split("\n", 1)
                    yield ("h", 2, lines[0][4:].strip())
                    rest = lines[1].strip() if len(lines) > 1 else ""
                    if rest:
                        yield ("p", rest)
                elif ch.startswith("## "):
                    lines = ch.split("\n", 1)
                    yield ("h", 1, lines[0][3:].strip())
                    rest = lines[1].strip() if len(lines) > 1 else ""
                    if rest:
                        yield ("p", rest)
                else:
                    yield ("p", ch)
            i += 1
        else:
            num = pieces[i]
            tex = pieces[i + 1].strip()
            yield ("eq", int(num), tex)
            i += 2


def section_after(md: str, heading: str) -> str:
    """Return text after a heading, stopping at the next heading of the same or higher level."""
    m = re.search(r"^(#{1,3}) " + re.escape(heading) + r"\s*$", md, re.M)
    if not m:
        return ""
    level = len(m.group(1))
    start = m.end()
    m2 = re.search(r"^#{1,%d} " % level, md[start:], re.M)
    return md[start: start + m2.start() if m2 else None].strip()

def write_blocks(doc, md, *, para_size=11, first_line=True, heading_shift=0):
    n_eq = 0
    for kind, *rest in iter_blocks(md):
        if kind == "h":
            level, text = rest
            add_heading_custom(doc, text, level=level + heading_shift if heading_shift else level)
        elif kind == "p":
            text = rest[0]
            # skip markdown titles already handled
            if text.startswith("# "):
                continue
            add_para(doc, text, size=para_size, first_line=first_line if not text.startswith("where") else False)
        elif kind == "eq":
            num, tex = rest
            add_equation(doc, tex, num)
            n_eq += 1
    return n_eq


FIG_SPEC = [
    (
        "Observational constraints from sites and profiles",
        "Fig1_observation_foundation",
        "Fig. 1 | Observational foundation on a shared pH axis. a, WoSIS topsoil points with SIC > 0 coloured by log\u2081\u2080 SIC. b, Microbial site locations (Tao CUE meta, Yu fungal proportion, Patoine MBC). c, log\u2081\u2080 SIC by pH class (WoSIS). d, Tao meta pH\u2013CUE (site OLS) with the Malik-direction prior (+0.03). Fungal and MBC trait scatters are in Fig. S1.",
    ),
    (
        "Global patterns of the dual hit",
        "Fig2_global_dualhit",
        "Fig. 2 | Global dual-hit patterns on cropland \u2229 acidifying land (SSP5-8.5). a, Nitrogen-driven \u0394pH (equation (3)). b, Chemical SIC loss 0\u201330 cm (equations (4) and (5)). c, Microbial SOC loss with dual-hit area annotated (~13.9 Mkm\u00b2; equations (9) and (10)). d, Co-occurrence of high chemical and high microbial loss on headline cells. e, f, Dual-hit intensity insets for India and the North China Plain. Grey, outside mask or no data.",
    ),
    (
        "Path weights, sensitivity and mask dependence",
        "Fig3_path_weights",
        "Fig. 3 | Path weights, prior\u2013observation tension and mask dependence. a, CUE\u2013pH slopes (Malik prior, Tao sites, cropland partial, histogram-gradient boosting). b, Slope \u00d7 elasticity sensitivity grid (Pg C; mid \u22122.05; equation (11)). c, Microbial \u0394SOC by mask (sign flips off the headline; equation (10)). d, SSP path totals with microbial sensitivity whiskers. e, Leave-one-covariate cropland partials. f, Site and partial counterfactual rescale (equation (13); diagnostic only).",
    ),
    (
        "Country vulnerability and carbon-path budgets",
        "Fig4_countries_budgets",
        "Fig. 4 | Country vulnerability and dual-path budgets. a, Top-10 countries by dual-hit chemical + microbial loss on ADM0 ISO cells (SSP5-8.5; equation (14)); India first, China second. b, Dual-hit 0\u201330 cm path totals beside headline chemical 0\u201330 versus 0\u2013200 cm. c, India and China microbial loss stacked by climate band. d, India and China dual-hit totals across SSPs (ranks stable).",
    ),
    (
        "Observational tests of the transfer decision",
        "Fig5_robustness",
        "Fig. 5 | Robustness of the dual-hit ledger. a, b, Site and dual-hit-grid pH\u2013CUE slope forests with bootstrap confidence intervals; Malik +0.03 reference. c, Headline microbial and chemical totals versus cropland-fraction threshold. d, SIC > 0 fraction in the WoSIS display set versus Tao\u2013WoSIS nearest matches (\u22640.5\u00b0), with the matched pH\u2013CUE slope.",
    ),
]

SI_FIGS = [
    ("FigS01_microbial_sites_traits", "Fig. S1 | Microbial sites on gridded CUE, with Yu fungal and Patoine MBC trait scatters versus 10\u2032 pH."),
    ("FigS02_HGB_MAOC", "Fig. S2 | Histogram-gradient-boosting partial CUE response on cropland (a) and associative \u0394CUE versus parent \u0394MAOC (b)."),
    ("FigS03_fraction_ledger", "Fig. S3 | Path / fraction ledger magnitudes on the headline mask."),
    ("FigS04_necromass_gap", "Fig. S4 | Necromass data gap (signed literature versus availability). No necromass petagram is invented."),
    ("FigS05_country_top15", "Fig. S5 | Top-15 countries by dual-hit chemical + microbial loss (SSP5-8.5; equation (14))."),
    ("FigS06_chem_mic_hexbin", "Fig. S6 | Chemical versus microbial loss hexbin on dual-hit cells with regional means."),
    ("FigS07_regional_counterfactual", "Fig. S7 | Regional dual-hit grid slopes and prior-counterfactual diagnostic scale (equation (13))."),
    ("FigS08_gap_fill_sensitivity", "Fig. S8 | Gap-fill sensitivity: SSP top-five dual-hit totals and slope \u00d7 elasticity grid."),
]


def setup_doc():
    doc = Document()
    for section in doc.sections:
        section.page_width = Cm(21.0)
        section.page_height = Cm(29.7)
        section.top_margin = Cm(2.2)
        section.bottom_margin = Cm(2.2)
        section.left_margin = Cm(2.2)
        section.right_margin = Cm(2.2)
        # default font
        style = doc.styles["Normal"]
        style.font.name = "Times New Roman"
        style.font.size = Pt(11)
        rpr = style.element.get_or_add_rPr()
        rfonts = rpr.get_or_add_rFonts()
        rfonts.set(qn("w:eastAsia"), "Times New Roman")
    return doc


def prefetch_equations():
    texs = [m.group(2).strip() for m in EQ_RE.finditer(METH_MD)]
    print("prefetching", len(texs), "equations")
    omml.prefetch(texs)
    print("cache size", len(omml._cache))
    return texs


def build_main(n_eq):
    doc = setup_doc()
    title = "Nitrogen acidification imposes a dual hit on cropland soil carbon"
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run(title)
    set_run_font(r, size=16, bold=True)

    add_para(doc, "Authors: [to be completed]", align=WD_ALIGN_PARAGRAPH.CENTER,
             first_line=False, italic=True, size=10, space_after=2)
    add_para(doc, "Affiliations: [to be completed]", align=WD_ALIGN_PARAGRAPH.CENTER,
             first_line=False, italic=True, size=9, space_after=2)
    add_para(
        doc,
        "Draft v14  \u00b7  5 main figures  \u00b7  SI Figs. S1\u2013S8  \u00b7  Numbers locked to out/numbers_v03.json  \u00b7  Figures: figs/v13_balanced/",
        align=WD_ALIGN_PARAGRAPH.CENTER, first_line=False, size=9, space_after=12,
        color=RGBColor(0x55, 0x55, 0x55),
    )

    add_heading_custom(doc, "Abstract", level=1)
    abstract = section_after(MAIN_MD, "Abstract")
    add_para(doc, abstract, size=10, space_after=8, first_line=True)

    add_heading_custom(doc, "Introduction", level=1)
    intro = section_after(MAIN_MD, "Introduction")
    for para in re.split(r"\n\s*\n", intro):
        para = para.strip()
        if para:
            add_para(doc, para)

    add_heading_custom(doc, "Results", level=1)
    results = section_after(MAIN_MD, "Results")
    # split by ### headings
    chunks = re.split(r"\n(?=### )", results)
    fig_by_h = {h: (stem, cap) for h, stem, cap in FIG_SPEC}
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
            if h in fig_by_h:
                stem, cap = fig_by_h[h]
                add_figure(doc, stem, cap)
        else:
            for para in re.split(r"\n\s*\n", chunk):
                para = para.strip()
                if para and not para.startswith("#"):
                    add_para(doc, para)

    add_heading_custom(doc, "Discussion", level=1)
    disc = section_after(MAIN_MD, "Discussion")
    for para in re.split(r"\n\s*\n", disc):
        para = para.strip()
        if para:
            add_para(doc, para)

    add_heading_custom(doc, "Methods", level=1)
    # opening methods paragraphs sit before the first ### in METH_MD
    n = write_blocks(doc, METH_MD, para_size=10, first_line=True)

    add_heading_custom(doc, "Data and code availability", level=1)
    add_para(
        doc,
        "WoSIS profile data, the Tao CUE product, the Yu fungal-proportion map and the Patoine microbial-biomass compilation are publicly available at the sources cited{44,51,52,53}. "
        "Parent 10\u2032 ensemble fields and the locked ledger in out/numbers_v03.json are those used throughout this draft. Figure files are archived in figs/v13_balanced/.",
        size=10,
    )

    add_heading_custom(doc, "References", level=1)
    add_references(doc)

    path = OUT / "DualHit_MainText_v14.docx"
    doc.save(path)
    return path, n


def build_si():
    doc = setup_doc()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run("Supplementary Materials for")
    set_run_font(r, size=12, italic=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(8)
    r = p.add_run("Nitrogen acidification imposes a dual hit on cropland soil carbon")
    set_run_font(r, size=14, bold=True)

    add_para(doc, "Authors: [to be completed]", align=WD_ALIGN_PARAGRAPH.CENTER,
             first_line=False, italic=True, size=10, space_after=2)
    add_para(doc, "Corresponding authors: [to be completed]", align=WD_ALIGN_PARAGRAPH.CENTER,
             first_line=False, italic=True, size=10, space_after=2)
    add_para(doc, "Nature / Science sister journal [placeholder]  \u00b7  DOI: [to be assigned]",
             align=WD_ALIGN_PARAGRAPH.CENTER, first_line=False, size=9, space_after=10,
             color=RGBColor(0x55, 0x55, 0x55))

    add_para(doc, "This PDF file includes:", first_line=False, size=11, space_after=2)
    for line in [
        "Materials and Methods",
        "Supplementary Text S1 to S4",
        "Figs. S1 to S8",
        "Tables S1 to S3",
        "References",
    ]:
        add_para(doc, line, first_line=False, size=10, space_after=1, align=WD_ALIGN_PARAGRAPH.LEFT)

    # SI body: from Materials and Methods through S4, skip the caption placeholder
    # Manually walk SI_MD sections
    si_methods = section_after(SI_MD, "Materials and Methods")
    # The next heading inside may be ### and then ## Supplementary Text is outside this if section_after stops at ##
    # section_after stops at next #1-3, so ## Supplementary Text will cut it. Good if SI_MD uses ## for that.
    add_heading_custom(doc, "Materials and Methods", level=1)
    # include subsections in si_methods \u2014 but section_after already cut before ## Supplementary Text
    for kind, *rest in iter_blocks(si_methods):
        if kind == "h":
            add_heading_custom(doc, rest[1], level=2)
        elif kind == "p":
            add_para(doc, rest[0], size=10, first_line=True)
        elif kind == "eq":
            add_equation(doc, rest[1], rest[0])

    add_heading_custom(doc, "Supplementary Text", level=1)
    # grab from ## Supplementary Text to ## Figure captions
    m = re.search(r"## Supplementary Text\n(.+?)\n## Figure captions", SI_MD, re.S)
    st = m.group(1).strip() if m else ""
    for kind, *rest in iter_blocks(st):
        if kind == "h":
            # ### S1. ... as level 2
            add_heading_custom(doc, rest[1], level=2)
        elif kind == "p":
            add_para(doc, rest[0], size=10)

    add_heading_custom(doc, "Figs. S1 to S8", level=1)
    for stem, cap in SI_FIGS:
        add_figure(doc, stem, cap, width_in=6.3)

    add_heading_custom(doc, "Tables S1 to S3", level=1)
    add_si_tables(doc)

    add_heading_custom(doc, "References", level=1)
    add_para(
        doc,
        "Reference numbers follow the main text. The list is repeated here for a self-contained supplement.",
        size=9, first_line=False, italic=True, space_after=8,
    )
    add_references(doc)

    path = OUT / "DualHit_SI_v14.docx"
    doc.save(path)
    return path


def main():
    texs = prefetch_equations()
    main_path, n_eq_written = build_main(len(texs))
    si_path = build_si()
    meta = {
        "main": str(main_path),
        "si": str(si_path),
        "figs": str(FIGS),
        "n_equations": len(texs),
        "n_references": len(REFS),
        "numbers": "locked to out/numbers_v03 (0.89 / 6.06 chem; -2.05 micro, envelope -5.1 to -0.51; dual ~14 Mkm2; India #1 / China #2)",
        "main_figures": [s for _, s, _ in FIG_SPEC],
        "si_figures": [s for s, _ in SI_FIGS],
    }
    (OUT / "word_build_meta_v14.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))
    print("saved", main_path, "size", main_path.stat().st_size)
    print("saved", si_path, "size", si_path.stat().st_size)


if __name__ == "__main__":
    main()
