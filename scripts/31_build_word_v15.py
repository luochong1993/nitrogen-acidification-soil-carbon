#!/usr/bin/env python3
"""Build DualHit Main Text + SI Word documents (v15).

Expands prose to Nature-sister / Science density, inserts numbered native
Word (OMML) equations with symbol definitions, and a 53-item DOI-checked
reference list. Figures from figs/v15_review/; headline numbers locked to the archived ledger.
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

FIGS = ROOT / "figs" / "v15_review"
OUT = ROOT / "manuscript"
OUT.mkdir(parents=True, exist_ok=True)
PREV = OUT / "_preview_png"
PREV.mkdir(exist_ok=True)

MAIN_MD = (ROOT / "manuscript_draft_v15_Nature_en.md").read_text()
METH_MD = (ROOT / "manuscript_methods_v15_en.md").read_text()
SI_MD = (ROOT / "manuscript_SI_v15_en.md").read_text()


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
    prev = PREV / f"v15_{stem}.png"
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
        "Values are signed microbial \u0394SOC (negative = carbon loss; positive = carbon gain). "
        "All-land and cropland-only integrals are positive under the Malik-direction prior because "
        "alkalinizing cells contribute CUE/SOC gains; acidifying and headline masks are negative.",
    )

    add_table_caption(
        doc,
        "Table S2. Dual-hit / headline chemical\u2013microbial ledger by SSP, with ISO ADM0 India and China path losses.",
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
            "India mic / chem, ADM0 (Pg)",
            "China mic / chem, ADM0 (Pg)",
        ],
        rows=[
            ["SSP1-2.6", "\u22121.47", "\u22123.66\u2013\u22120.37", "0.60", "4.46", "17.40", "23.33", "0.272 / 0.103", "0.119 / 0.149"],
            ["SSP2-4.5", "\u22121.62", "\u22124.04\u2013\u22120.40", "0.67", "4.75", "15.57", "21.16", "0.349 / 0.183", "0.096 / 0.132"],
            ["SSP3-7.0", "\u22121.85", "\u22124.61\u2013\u22120.46", "0.85", "5.93", "14.71", "19.51", "0.436 / 0.274", "0.115 / 0.166"],
            ["SSP5-8.5", "\u22122.05", "\u22125.09\u2013\u22120.51", "0.89", "6.06", "13.93", "19.30", "0.544 / 0.300", "0.110 / 0.142"],
        ],
        numeric_cols={1, 2, 3, 4, 5, 6, 7, 8},
        size=8,
    )
    add_table_note(
        doc,
        "Note: India and China columns are ISO ADM0 dual-hit path losses (positive = carbon loss), "
        "consistent with Fig. 4a, Fig. S5 and the Abstract (India first; China second; equation (14)). "
        "Headline microbial \u0394SOC in columns 2\u20133 remains a signed integral (negative = loss; equation (10)). "
        "The geographic India-box hotspot under SSP5-8.5 (\u22120.58 / 0.45 Pg) is larger than ISO India "
        "because the box includes near-border cells; box values are not used for country ranking.",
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
        "Fig. 1 | Observational foundation on a shared pH axis. a, Quality-controlled WoSIS profiles (n = 174,092) shown as a 0.5\u00b0 grid of median topsoil (0\u201330 cm) SIC where SIC > 0 (n = 25,234); light-grey cells are 0.5\u00b0 bins that contain only SIC = 0 observations, corresponding to humid, non-carbonate domains. b, Microbial site locations: Tao CUE meta-analysis (n = 295), Yu fungal proportion (n = 3,224) and Patoine microbial biomass (n = 762). c, log\u2081\u2080 SIC by pH class for profiles with paired finite pH and SIC \u2265 0 (sample sizes under each class). The vertical dashed line marks pH = 7.0; the horizontal dashed line is the log-axis display floor (SIC = 0.001 in the 0\u201330 cm stock units of the quality-controlled table; zeros and smaller positives are clipped to this floor). No laboratory detection limit is recorded in the locked outputs, so the line is the display floor already used for the log axis rather than a formal LOD. d, Tao sites with paired pH and CUE (n = 264): ordinary-least-squares fit (slope \u22120.082 pH\u207b\u00b9) with a 95% confidence band, and the Malik-direction prior (+0.03 pH\u207b\u00b9) drawn as a red dashed line through the sample-mean point (mean pH, mean CUE) = (6.16, 0.176). Fungal and MBC trait scatters are in Fig. S1.",
    ),
    (
        "Global patterns of the dual hit",
        "Fig2_global_dualhit",
        "Fig. 2 | Global dual-hit patterns on cropland \u2229 acidifying land (SSP5-8.5). a, Nitrogen-driven \u0394pH on the headline mask (equation (3)). b, Chemical SIC loss 0\u201330 cm (equations (4) and (5)). c, Microbial SOC loss (equations (9) and (10)); dual-hit area is 13.93 Mkm\u00b2. d, Bivariate choropleth of chemical and microbial loss on headline cells, each classified by tertiles (L, M, H); the 3 \u00d7 3 legend gives the colour of each tertile pair and avoids a single \u2018high\u2019 threshold. Rectangles on a\u2013d mark the geographic extents of the India (e) and North China Plain (f) insets, which show dual-hit intensity (chemical + microbial loss, Mg C ha\u207b\u00b9). Grey, outside the headline mask or no data. Maps are rendered on the parent 10\u2032 land grid.",
    ),
    (
        "Path weights, sensitivity and mask dependence",
        "Fig3_path_weights",
        "Fig. 3 | Path weights, prior\u2013observation tension and mask dependence. The figure is organized in two blocks. Ledger bounds: b, Slope \u00d7 elasticity sensitivity grid of microbial \u0394SOC (Pg C) on the headline mask (mid \u22122.05; equation (11)); warm colours denote carbon loss (\u0394SOC < 0). c, Microbial \u0394SOC by mask (equation (10)); the y-axis is broken so that the all-land gain (+36.60 Pg) and the headline loss (\u22122.05 Pg) remain readable. Warm (red-brown) bars denote carbon loss and cool (teal) bars carbon gain, with a zero line. d, Headline path totals across SSPs, shown as carbon loss (Pg C, positive); whiskers are the slope \u00d7 elasticity envelope on the microbial term. Prior\u2013observation tension: a, CUE\u2013pH slopes with the Malik prior (+0.03) as a red dashed line and diamond, and observational estimates as dark-blue points (Tao meta 95% bootstrap CI; cropland partial; histogram-gradient-boosting local slope near pH 5.7\u20136.7). e, Leave-one-covariate cropland partial pH\u2013CUE slopes (intervals \u00b11.96 \u00d7 partial s.e.; n = 274,295 cropland cells) on the same x-axis and visual language as a. f, Diagnostic linear rescaling of the locked mid-prior integral when the site or cropland-partial slope replaces the Malik mid prior (equation (13)); sign colouring follows c. The headline petagram remains the mid-prior value.",
    ),
    (
        "Country vulnerability and carbon-path budgets",
        "Fig4_countries_budgets",
        "Fig. 4 | Country vulnerability and dual-path budgets. a, Top-10 countries by dual-hit surface total (chemical + microbial) on ADM0 ISO cells under SSP5-8.5 (equation (14)), shown as horizontal stacked bars of carbon loss (Pg C). India (0.544 Pg microbial versus 0.300 Pg chemical over 2.58 Mkm\u00b2) is first and microbially dominated; China (0.110 versus 0.142 Pg over 1.34 Mkm\u00b2) and Pakistan are more chemically weighted. Affected dual-hit area is annotated at right. India and China colours are locked across a, c, d and Figs. S5, S6 and S8. b, Dual-hit 0\u201330 cm microbial (1.60 Pg) and chemical (0.87 Pg) losses beside headline chemical loss at 0\u201330 cm (0.89 Pg) and 0\u2013200 cm (6.06 Pg). Dashed boxes separate the 0\u201330 cm comparison from the 0\u2013200 cm integral; the \u00d76.8 annotation is 6.06/0.89. c, India and China microbial carbon loss stacked by climate band. d, India and China dual-hit totals (carbon loss, Pg C) across SSPs; ranks remain first and second.",
    ),
    (
        "Observational tests of the transfer decision",
        "Fig5_robustness",
        "Fig. 5 | Robustness of the dual-hit ledger. a, b, Site (a) and dual-hit-grid (b) pH\u2013CUE slope forests with 95% bootstrap confidence intervals, aligned on a shared x-axis. A solid line marks zero and a red dashed line marks the Malik prior (+0.03); observational points and intervals are dark blue. One site stratum (high nitrogen input) has an interval that slightly crosses zero (upper bound 0.004); all other displayed intervals lie to the left of zero and away from the prior. c, Headline microbial and chemical totals, shown as carbon loss (Pg C), versus the cropland-fraction threshold (vertical dashed line at the headline value 0.01). d, Split panel with no dual axis. Left, stacked SIC > 0 versus SIC = 0 fractions for WoSIS profiles with paired finite pH and SIC (0.21; n = 91,278) and for Tao\u2013WoSIS nearest matches within 0.5\u00b0 (0.53; n = 169). Right, pH\u2013CUE scatter on those matched Tao sites with the OLS fit and 95% mean-response band (slope \u22120.101) and the Malik prior (red dashed) anchored at the matched-sample means.",
    ),
]

SI_FIGS = [
    ("FigS01_microbial_sites_traits",
     "Fig. S1 | Microbial sites on gridded CUE and trait\u2013pH scatters. a, Tao CUE meta-analysis sites (n = 295), Yu fungal-proportion sites (n = 3,224) and Patoine microbial-biomass sites (n = 762) overlaid on the 10\u2032 Tao CUE product (518,835 finite land cells). b, Yu fungal proportion versus 10\u2032 parent pH at the site location (n = 3,224); hexbin counts and an ordinary-least-squares line. c, log\u2081\u2080 Patoine MBC versus 10\u2032 parent pH (n = 762) with an ordinary-least-squares line. These panels support the main-text citations of Fig. S1b and Fig. S1c."),
    ("FigS02_HGB_MAOC",
     "Fig. S2 | Histogram-gradient-boosting partial CUE response and associative \u0394CUE\u2013\u0394MAOC. a, Cropland histogram-gradient-boosting partial-response curve of CUE versus pH (the local slope near pH 5.7\u20136.7 is reported in Fig. 3a); used only as a diagnostic, not as a replacement for \u03b2 in equation (7). b, Nitrogen-driven \u0394CUE (mid prior) versus parent-ensemble \u0394MAOC on headline cells (30,000-cell random sample of finite cells; Spearman \u03c1). Parent \u0394MAOC is a mixed climate and edaphic ensemble magnitude and is not attributed as an acidification impact."),
    ("FigS03_fraction_ledger",
     "Fig. S3 | Path and fraction ledger magnitudes on the headline mask under SSP5-8.5. Bars show mid-prior microbial \u0394SOC (equation (10); signed, negative = loss), headline chemical SIC loss at 0\u201330 cm and 0\u2013200 cm (equation (5); positive = loss), and parent \u0394MAOC and \u0394POC integrals on the same mask. Warm colours denote carbon loss and cool colours carbon gain; the zero line marks the sign convention. Parent \u0394MAOC and \u0394POC are mixed climate and edaphic terms and are not N-only attribution."),
    ("FigS04_necromass_gap",
     "Fig. S4 | Literature direction of microbial necromass versus pH, and exclusion from the quantitative ledger. a, Topsoil fungal necromass carbon (FNC), bacterial necromass carbon (BNC) and plant-derived lignin-phenol carbon (LPC) stocks reported by Fu et al. (2025), with published ranges as error bars; these literature stocks are shown for context only and are not entered in equations (10) or (14). b, The same study reports that lower soil pH is associated with higher FNC, BNC and LPC contents, a spatial association opposite a necromass-loss pathway under acidification. Because no harmonized global microbial necromass raster product was publicly accessible at the required spatial alignment, necromass was excluded from the quantitative ledger. No necromass petagram is invented."),
    ("FigS05_country_top15",
     "Fig. S5 | Top-15 countries by dual-hit chemical plus microbial loss under SSP5-8.5 (equation (14)). Horizontal stacked bars show carbon loss (Pg C, positive) on ADM0 ISO dual-hit cells, ranked by the combined total, with affected area annotated at right. India (terracotta label) and China (teal label) use the same representative colours as Fig. 4a, c, d. Values match Table S2 (SSP5-8.5) and the Abstract."),
    ("FigS06_chem_mic_hexbin",
     "Fig. S6 | Chemical versus microbial loss on dual-hit cells. Hexbin of cell-level chemical SIC loss and microbial SOC loss (Mg C ha\u207b\u00b9; 10\u2032 dual-hit cells with both losses > 0; log\u2081\u2080 counts). Open symbols mark regional means for the India box, the North China Plain box and Europe, using the locked India (terracotta) and China (teal) colours of Fig. 4. Display uses up to 40,000 randomly sampled dual-hit cells when the full set is larger."),
    ("FigS07_regional_counterfactual",
     "Fig. S7 | Regional dual-hit grid slopes and prior-counterfactual diagnostic (equation (13)). a, pH\u2013CUE slopes on 10\u2032 dual-hit cells for ISO India, ISO China, the geographic India box and the North China Plain box, with 95% bootstrap confidence intervals (dark blue). The solid line is zero and the red dashed line is the Malik prior (+0.03). b, Linear rescaling of the locked mid-prior microbial integral (\u22122.05 Pg) when the Tao site slope or the cropland partial slope replaces the Malik mid prior, yielding diagnostic +5.57 and +1.10 Pg under the same \u0394pH field. Warm bars denote carbon loss and cool bars carbon gain. Headline Pg remain the mid-prior ledger."),
    ("FigS08_gap_fill_sensitivity",
     "Fig. S8 | Cross-checks on country ranking and on the slope \u00d7 elasticity grid. a, Top-five ADM0 dual-hit totals (carbon loss, Pg C) under SSP5-8.5, with India and China in the locked colours of Fig. 4. b, Headline microbial \u0394SOC (Pg C; equation (11)) on the 3 \u00d7 3 Malik-slope \u00d7 elasticity grid; mid cell \u22122.05 Pg; warm colours denote carbon loss. Companion numerical values by SSP appear in Table S2."),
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
        "Draft v15  \u00b7  5 main figures  \u00b7  SI Figs. S1\u2013S8  \u00b7  Headline numbers locked to the archived ledger",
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
        "Parent 10\u2032 ensemble fields and the locked dual-hit ledger used throughout this draft will be archived with the public code and data package, including the standard filenames numbers_v03.json, maps_v02_ssp585.npz, country_dualhit_top15_v08.json, experiment_results_v09.json and gap_fill_results_v10.json.",
        size=10,
    )

    add_heading_custom(doc, "References", level=1)
    add_references(doc)

    path = OUT / "DualHit_MainText_v15.docx"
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

    path = OUT / "DualHit_SI_v15.docx"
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
        "numbers": "locked ledger (0.89 / 6.06 chem; -2.05 micro, envelope -5.1 to -0.51; dual 13.93 Mkm2; India #1 0.544/0.300, China #2 0.110/0.142 ADM0)",
        "main_figures": [s for _, s, _ in FIG_SPEC],
        "si_figures": [s for s, _ in SI_FIGS],
    }
    (OUT / "word_build_meta_v15.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))
    print("saved", main_path, "size", main_path.stat().st_size)
    print("saved", si_path, "size", si_path.stat().st_size)


if __name__ == "__main__":
    main()
