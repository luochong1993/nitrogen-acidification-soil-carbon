#!/usr/bin/env python3
"""Build DualHit Main Text + SI Word documents (v21), PNAS submission format.

Authoritative prose lives in manuscript/source_v21/{main,si}_v21.txt.
Native OMML equations (1)–(14) are copied from DualHit_MainText_v17.docx.
Figures are embedded from figs/v21_polish/.
Does not upload to Google Drive. Does not invent ORCIDs.
Competing Interest: "The authors declare no competing interest." (user confirmed).
"""
from __future__ import annotations

import importlib.util
import json
import re
import zipfile
from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, Twips
from lxml import etree

ROOT = Path("/workspace/soil_microbe")
FIGS = ROOT / "figs" / "v21_polish"
OUT = ROOT / "manuscript"
SRC = OUT / "source_v21"
PREV = OUT / "_preview_png"
PREV.mkdir(exist_ok=True)
V17_MAIN = OUT / "DualHit_MainText_v17.docx"

spec = importlib.util.spec_from_file_location(
    "word_v15_lib", ROOT / "scripts" / "31_build_word_v15.py"
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
set_run_font = mod.set_run_font
add_rich = mod.add_rich
shrink_png = mod.shrink_png
set_three_line_borders = mod.set_three_line_borders

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

TITLE = "Nitrogen acidification imposes a dual hit on cropland soil carbon"
CLASSIFICATION = "Environmental Sciences / Earth, Atmospheric, and Planetary Sciences"
KEYWORDS = (
    "soil acidification; soil inorganic carbon; microbial carbon-use efficiency; "
    "nitrogen fertilizer; cropland soil carbon"
)
FUNDING = (
    "This work was supported by the National Natural Science Foundation of China "
    "(42401460, to Chong Luo)."
)
CONTRIBUTIONS = (
    "Chong Luo conceived the study, developed the methodology, performed the data "
    "analysis, prepared the figures, and wrote the original draft. Xiangtian Meng "
    "contributed to data processing, analysis, and figure preparation. Wenqi Zhang "
    "contributed to study design, interpretation, and manuscript revision. Huanjun Liu "
    "contributed to study design, supervision, and manuscript revision. All authors "
    "approved the final manuscript."
)

MAIN_FIGS = [
    "Fig1_observation_foundation",
    "Fig2_global_dualhit",
    "Fig3_path_weights",
    "Fig4_countries_budgets",
    "Fig5_robustness",
]
SI_FIGS = [
    "FigS01_microbial_sites_traits",
    "FigS02_HGB_MAOC",
    "FigS03_fraction_ledger",
    "FigS04_necromass_direction",
    "FigS05_country_top15",
    "FigS06_chem_mic_hexbin",
    "FigS07_regional_counterfactual",
    "FigS08_gap_fill_sensitivity",
]

SUBHEADS = {
    "Shared pH Axis Across Profile and Site Observations.",
    "Global Geography and Spatial Co-Location of the Dual Hit.",
    "Pathway Weights, Spatial Concentration, and Accounting Boundaries.",
    "National Vulnerability and Multi-Scenario Trajectories.",
    "Empirical Stress-Tests and Prior–Observation Tension.",
    "Carbonate Equilibria and Nitrogen-Driven pH Change.",
    "Chemical SIC Dissolution.",
    "Spatial Masks and the Dual-Hit Subset.",
    "Microbial CUE Transfer and SOC Elasticity.",
    "Spatial Integrals, Parametric Envelope, and Scenario Evaluation.",
    "Diagnostic Fungal Mapping and Spatial-Slope Substitution.",
    "National Aggregation.",
    "Grid, Scenario Forcing, and Inherited Fields.",
    "Alignment of Microbial Products.",
    "Point Observations and Spatial Matching.",
    "Partial Regressions and Machine-Learning Diagnostics.",
    "National Aggregation and Exclusion of Microbial Necromass.",
    "Scope of the Headline Ledger.",
}

LOCKED_ANY = [
    "0.89", "0.87–0.92", "2.05", "0.51–5.09",
    "13.93", "19.30", "−0.24", "0.300", "0.544", "2.58", "0.844",
    "0.142", "0.110", "1.34", "0.252", "−0.082", "−0.016", "+0.03",
    "+5.57", "+1.10", "+36.60", "+17.80", "−4.10",
    "2.94", "2.47", "0.47", "1.60",
]
LOCKED_SI_ONLY = [
    "0.60 (0.59–0.62)", "0.67 (0.66–0.69)",
    "0.85 (0.82–0.87)", "0.89 (0.87–0.92)",
]
JARGON = ["locked ledger", "parent ensemble", "naive linear rescaling"]


def load_source():
    main = (SRC / "main_v21.txt").read_text(encoding="utf-8")
    si = (SRC / "si_v21.txt").read_text(encoding="utf-8")
    if "按这个改支撑材料" in si:
        raise SystemExit("SI source still contains the trailing Chinese instruction")
    return main, si


def extract_between(text: str, start: str, end: str | None, *, last=False) -> str:
    i = text.rfind(start) if last else text.find(start)
    if i < 0:
        raise SystemExit(f"missing start marker: {start!r}")
    i += len(start)
    if end is None:
        return text[i:].strip()
    j = text.find(end, i)
    if j < 0:
        raise SystemExit(f"missing end marker: {end!r} after {start!r}")
    return text[i:j].strip()


def parse_fig_legends(block: str) -> list[str]:
    items, cur = [], []
    start_pat = re.compile(r"^Fig\. S?\d+")
    for line in block.strip().splitlines():
        if start_pat.match(line.strip()) and cur:
            items.append(" ".join(x.strip() for x in cur if x.strip()))
            cur = [line]
        else:
            cur.append(line)
    if cur:
        items.append(" ".join(x.strip() for x in cur if x.strip()))
    return items


def parse_references(block: str) -> list[str]:
    refs, cur = [], []
    for line in block.splitlines():
        m = re.match(r"^(\d+)\.\s+(.*)$", line.strip())
        if m:
            if cur:
                refs.append(" ".join(cur).strip())
            cur = [m.group(2).strip()]
        elif line.strip():
            cur.append(line.strip())
    if cur:
        refs.append(" ".join(cur).strip())
    if len(refs) != 53:
        raise SystemExit(f"expected 53 references, got {len(refs)}")
    return refs


# ----- PNAS reference typography -----
SUR = r"(?:van |de la |de |del |da |von )?[A-ZÄÖÜÁÉÍÓÚÅŠŽČĆŁ][A-Za-zÄÖÜäöüáéíóúàèìòùÅå’'\-]*"
INI = r"(?:[A-Z]\.(?: [A-Z]\.){0,4})"
AUTHOR_RE = re.compile(rf"^({SUR}), ({INI})")
ARTICLE_RE = re.compile(
    r"^(?P<title>.+?)\.\s+(?P<journal>.+?)\s+(?P<volume>\d+),\s+(?P<pages>\S+)\s+"
    r"\((?P<year>\d{4})\)\.(?:\s*doi:(?P<doi>\S+))?$"
)
DATA_RE = re.compile(
    r"^(?P<title>.+?)\.\s+(?P<venue>figshare|Zenodo)\s+(?P<url>https://doi\.org/\S+)\s+"
    r"\((?P<year>\d{4})\)\.$"
)
BOOK_RE = re.compile(r"^(?P<title>.+?)\s+\((?P<pub>.+?),\s+(?P<year>\d{4})\)\.$")


def split_authors(s: str):
    authors, pos = [], 0
    while pos < len(s):
        chunk = s[pos:]
        stripped = chunk.lstrip(" ,&")
        consumed = len(chunk) - len(stripped)
        if stripped.startswith("et al."):
            return authors, True, stripped[len("et al."):].lstrip(" ,")
        m = AUTHOR_RE.match(stripped)
        if not m:
            rest = s[pos:].lstrip(" ,")
            if rest.startswith("."):
                rest = rest[1:].lstrip()
            return authors, False, rest
        authors.append((m.group(1), m.group(2).strip()))
        pos = pos + consumed + m.end()
    return authors, False, ""


def convert_ref(raw: str) -> str:
    authors, et_al, rest = split_authors(raw)
    if not authors:
        raise SystemExit(f"could not parse authors: {raw[:90]!r}")
    if (not et_al) and len(authors) > 5:
        et_al, authors = True, authors[:1]
    names = [f"{ini} {sur}" for sur, ini in authors]
    auth = (names[0] + " et al.") if et_al else ", ".join(names)
    rest = rest.strip()
    m = ARTICLE_RE.match(rest)
    if m:
        out = (
            f"{auth}, {m.group('title')}. *{m.group('journal')}* **{m.group('volume')}**, "
            f"{m.group('pages')} ({m.group('year')})."
        )
        if m.group("doi"):
            out += f" doi:{m.group('doi')}"
        return out
    m = DATA_RE.match(rest)
    if m:
        return f"{auth}, {m.group('title')}. *{m.group('venue')}* {m.group('url')} ({m.group('year')})."
    m = BOOK_RE.match(rest)
    if m:
        return f"{auth}, *{m.group('title')}* ({m.group('pub')}, {m.group('year')})."
    raise SystemExit(f"could not parse reference remainder: {rest!r}")


# ----- document setup -----
def _add_page_field(paragraph):
    r1 = paragraph.add_run()
    set_run_font(r1, size=10)
    fc1 = OxmlElement("w:fldChar")
    fc1.set(qn("w:fldCharType"), "begin")
    r1._r.append(fc1)
    r2 = paragraph.add_run()
    set_run_font(r2, size=10)
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = " PAGE "
    r2._r.append(it)
    r3 = paragraph.add_run()
    set_run_font(r3, size=10)
    fc2 = OxmlElement("w:fldChar")
    fc2.set(qn("w:fldCharType"), "end")
    r3._r.append(fc2)


def setup_doc(*, body_size=12, line_numbers=True):
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(body_size)
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for key in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(key), "Times New Roman")
    for section in doc.sections:
        section.page_width = Inches(8.5)
        section.page_height = Inches(11)
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)
        section.header_distance = Inches(0.5)
        section.footer_distance = Inches(0.5)
        footer = section.footer
        footer.is_linked_to_previous = False
        fp = footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for r in list(fp.runs):
            r._element.getparent().remove(r._element)
        _add_page_field(fp)
        if line_numbers:
            sectPr = section._sectPr
            for child in list(sectPr):
                if child.tag == qn("w:lnNumType"):
                    sectPr.remove(child)
            ln = OxmlElement("w:lnNumType")
            ln.set(qn("w:countBy"), "1")
            ln.set(qn("w:restart"), "continuous")
            sectPr.append(ln)
    return doc


def new_para(doc, *, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_line=False,
             space_after=0, space_before=0, line=2.0, keep_with_next=False):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_after = Pt(space_after)
    pf.space_before = Pt(space_before)
    pf.line_spacing = line
    pf.first_line_indent = Inches(0.5) if first_line else Inches(0)
    if keep_with_next:
        pf.keep_with_next = True
    return p


def run(p, text, *, size=12, bold=False, italic=False, superscript=False, subscript=False):
    r = p.add_run(text)
    set_run_font(r, size=size, bold=bold, italic=italic, superscript=superscript)
    if subscript:
        r.font.subscript = True
    return r


def heading(doc, text, *, size=12, space_before=18, space_after=6, line=2.0):
    p = new_para(doc, align=WD_ALIGN_PARAGRAPH.LEFT, space_before=space_before,
                 space_after=space_after, line=line, keep_with_next=True)
    run(p, text, size=size, bold=True)
    return p


def subheading(doc, text, *, size=12, line=2.0):
    p = new_para(doc, align=WD_ALIGN_PARAGRAPH.LEFT, space_before=12,
                 space_after=4, line=line, keep_with_next=True)
    run(p, text, size=size, bold=True, italic=True)
    return p


# Known methods/SI symbols → italic base + scripts. Longest first.
_SCI_RE = re.compile(
    r"("
    r"\\widehat\{\\mathrm\{pH\}\}_\{([^}]+)\}"
    r"|\\ln\\mathrm\{SOC\}\^\{\\perp\}"
    r"|\\ln\\mathrm\{CUE\}\^\{\\perp\}"
    r"|\\hat\{\\beta\}"
    r"|\\hat\{a\}_([SC])"
    r"|\\hat\{b\}_([SC])"
    r"|\\mathrm\{SOC\}"
    r"|\\mathrm\{CUE\}"
    r"|\\mathrm\{pH\}"
    r"|N\^\{loss\}_\{([^}]+)\}"
    r"|L\^\{chem\}_\{([^}]+)\}"
    r"|L\^\{chem\}_c"
    r"|L\^\{mic\}_c"
    r"|SIC\^\{stock\}_\{([^}]+)\}"
    r"|SIC_\{N,l,j\}"
    r"|ΔC\^\{mic\}"
    r"|ΔC\^\{diag\}"
    r"|ΔC\^mic"
    r"|f_\{crop,j\}"
    r"|f_\{crop\}"
    r"|N_\{in,j\}"
    r"|N_\{in\}"
    r"|r_\{c,y,j\}"
    r"|a_\{c,y,j\}"
    r"|M_\{HL\}"
    r"|M_\{DH\}"
    r"|β_\{mid\}"
    r"|β_\{obs\}"
    r"|ε_\{mid\}"
    r"|β_F"
    r"|Δf_j"
    r"|ΔSOC_j"
    r"|ΔCUE_j"
    r"|ΔpH_j"
    r"|SOC_j"
    r"|CUE_j"
    r"|A_j"
    r"|C_c"
    r"|f_r"
    r"|\\ln"
    r")"
)


def _sym(p, token: str, size: int):
    def I(s): run(p, s, size=size, italic=True)
    def R(s): run(p, s, size=size)
    def U(s): run(p, s, size=size, subscript=True)
    def P(s): run(p, s, size=size, superscript=True)
    t = token
    m = re.match(r"\\widehat\{\\mathrm\{pH\}\}_\{([^}]+)\}$", t)
    if m:
        I("p̂H"); U(m.group(1)); return
    if t == r"\ln\mathrm{SOC}^{\perp}":
        R("ln"); I("SOC"); P("⊥"); return
    if t == r"\ln\mathrm{CUE}^{\perp}":
        R("ln"); I("CUE"); P("⊥"); return
    if t == r"\hat{\beta}":
        I("β̂"); return
    m = re.match(r"\\hat\{a\}_([SC])$", t)
    if m:
        I("â"); U(m.group(1)); return
    m = re.match(r"\\hat\{b\}_([SC])$", t)
    if m:
        I("b̂"); U(m.group(1)); return
    if t == r"\mathrm{SOC}":
        I("SOC"); return
    if t == r"\mathrm{CUE}":
        I("CUE"); return
    if t == r"\mathrm{pH}":
        I("pH"); return
    m = re.match(r"N\^\{loss\}_\{([^}]+)\}$", t)
    if m:
        I("N"); P("loss"); U(m.group(1)); return
    m = re.match(r"L\^\{chem\}_\{([^}]+)\}$", t)
    if m:
        I("L"); P("chem"); U(m.group(1).replace(r"\text{--}", "–")); return
    if t == r"L^{chem}_c":
        I("L"); P("chem"); U("c"); return
    if t == r"L^{mic}_c":
        I("L"); P("mic"); U("c"); return
    m = re.match(r"SIC\^\{stock\}_\{([^}]+)\}$", t)
    if m:
        I("SIC"); P("stock"); U(m.group(1)); return
    if t == r"SIC_{N,l,j}":
        I("SIC"); U("N,l,j"); return
    if t in (r"ΔC^{mic}", "ΔC^mic"):
        I("ΔC"); P("mic"); return
    if t == r"ΔC^{diag}":
        I("ΔC"); P("diag"); return
    pairs = {
        r"f_{crop,j}": ("f", "crop,j"),
        r"f_{crop}": ("f", "crop"),
        r"N_{in,j}": ("N", "in,j"),
        r"N_{in}": ("N", "in"),
        r"r_{c,y,j}": ("r", "c,y,j"),
        r"a_{c,y,j}": ("a", "c,y,j"),
        r"M_{HL}": ("M", "HL"),
        r"M_{DH}": ("M", "DH"),
        r"β_{mid}": ("β", "mid"),
        r"β_{obs}": ("β", "obs"),
        r"ε_{mid}": ("ε", "mid"),
        "β_F": ("β", "F"),
        "Δf_j": ("Δf", "j"),
        "ΔSOC_j": ("ΔSOC", "j"),
        "ΔCUE_j": ("ΔCUE", "j"),
        "ΔpH_j": ("ΔpH", "j"),
        "SOC_j": ("SOC", "j"),
        "CUE_j": ("CUE", "j"),
        "A_j": ("A", "j"),
        "C_c": ("C", "c"),
        "f_r": ("f", "r"),
    }
    if t in pairs:
        I(pairs[t][0]); U(pairs[t][1]); return
    if t == r"\ln":
        R("ln"); return
    add_rich(p, t, size=size)


def add_sci(p, text: str, *, size=12):
    if not _SCI_RE.search(text):
        add_rich(p, text, size=size)
        return p
    pos = 0
    for m in _SCI_RE.finditer(text):
        if m.start() > pos:
            add_rich(p, text[pos:m.start()], size=size)
        _sym(p, m.group(0), size)
        pos = m.end()
    if pos < len(text):
        add_rich(p, text[pos:], size=size)
    return p


def add_body(doc, text, *, size=12, line=2.0, first_line=True, space_after=0,
             align=WD_ALIGN_PARAGRAPH.JUSTIFY, sci=False):
    p = new_para(doc, align=align, first_line=first_line, space_after=space_after, line=line)
    if sci:
        add_sci(p, text, size=size)
    else:
        add_rich(p, text, size=size)
    return p


def add_caption(doc, text, *, size=10, line=1.0, space_before=4, space_after=8):
    p = new_para(doc, align=WD_ALIGN_PARAGRAPH.LEFT, space_before=space_before,
                 space_after=space_after, line=line)
    text = text.strip()
    if " |" in text:
        label, rest = text.split(" |", 1)
        run(p, label.strip() + " |", size=size, bold=True)
        add_sci(p, rest, size=size)
    else:
        add_sci(p, text, size=size)
    return p


def add_figure(doc, stem, caption=None, *, width_in=6.3, size=10):
    src = FIGS / f"{stem}.png"
    if not src.exists():
        add_body(doc, f"[Missing figure: {stem}]", first_line=False, size=9, line=1.0)
        return
    prev = PREV / f"v21_{stem}.png"
    shrink_png(src, prev, max_w=2000)
    p = new_para(doc, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=10, space_after=2, line=1.0)
    r = p.add_run()
    r.add_picture(str(prev), width=Inches(width_in))
    if caption:
        add_caption(doc, caption, size=size)


def add_omml_placeholder(doc, n: int):
    p = new_para(doc, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=6, space_after=6, line=1.0)
    run(p, f"<<<OMML:{n}>>>", size=12)
    return p


def write_prose(doc, text, *, size=12, line=2.0, sci=False, first_line=True):
    text = text.strip()
    if not text:
        return
    # Keep equation placeholders out; split on blank lines.
    for block in re.split(r"\n\s*\n", text):
        block = " ".join(line.strip() for line in block.splitlines() if line.strip()).strip()
        if not block:
            continue
        if block.startswith("$$") or block.endswith("$$"):
            continue
        if block in SUBHEADS or (block.endswith(".") and block in SUBHEADS):
            subheading(doc, block, size=size, line=line)
            continue
        add_body(doc, block, size=size, line=line, first_line=first_line, sci=sci)


def write_methods_with_eqs(doc, text, *, size=12, line=2.0):
    """Write methods prose, replacing $$...$$ (n) with OMML placeholders."""
    parts = re.split(r"(\$\$.*?\$\$)", text, flags=re.S)
    for part in parts:
        if not part.strip():
            continue
        if part.strip().startswith("$$"):
            m = re.search(r"\\qquad\s*\((\d+)\)\s*\$\$\s*$", part.strip(), re.S)
            if not m:
                m = re.search(r"\((\d+)\)\s*\$\$\s*$", part.strip())
            if not m:
                raise SystemExit(f"could not number equation block: {part[:80]!r}")
            add_omml_placeholder(doc, int(m.group(1)))
        else:
            write_prose(doc, part, size=size, line=line, sci=True)


def add_references(doc, refs_raw, *, size=10, line=1.0):
    heading(doc, "References", size=12, line=1.15)
    for i, raw in enumerate(refs_raw, 1):
        formatted = convert_ref(raw)
        p = new_para(doc, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=3, line=line)
        # hanging indent
        p.paragraph_format.left_indent = Inches(0.35)
        p.paragraph_format.first_line_indent = Inches(-0.35)
        run(p, f"{i}. ", size=size)
        add_rich(p, formatted, size=size)


print("module helpers loaded OK if imported")


def add_sup(p, text, *, size=12):
    run(p, text, size=size, superscript=True)


def write_title_page(doc, *, si=False, size=12, line=1.15):
    # Title
    p = new_para(doc, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=12, line=1.15)
    run(p, TITLE, size=16, bold=True)

    if si:
        p = new_para(doc, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=18, line=1.15)
        run(p, "SI Appendix", size=14, bold=True)

    # Authors with affiliation superscripts and co-corresponding asterisks
    p = new_para(doc, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6, line=1.15)
    run(p, "Chong Luo", size=size)
    add_sup(p, "a", size=size)
    run(p, ", Xiangtian Meng", size=size)
    add_sup(p, "a", size=size)
    run(p, ", Wenqi Zhang", size=size)
    add_sup(p, "b,*", size=size)
    run(p, ", and Huanjun Liu", size=size)
    add_sup(p, "a,*", size=size)

    # Affiliations
    p = new_para(doc, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2, line=1.15)
    add_sup(p, "a", size=11)
    run(p, " Northeast Institute of Geography and Agroecology, Chinese Academy of Sciences, Changchun 130012, China", size=11)
    p = new_para(doc, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10, line=1.15)
    add_sup(p, "b", size=11)
    run(p, " College of Economics and Management, Jilin Agricultural University, Changchun 130118, China", size=11)

    # Correspondence
    p = new_para(doc, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=4, line=1.15)
    run(p, "Co-corresponding authors: ", size=11, italic=True)
    run(
        p,
        "Wenqi Zhang, College of Economics and Management, Jilin Agricultural University, "
        "Changchun 130118, China; zhangwenqi@jlau.edu.cn; +86-133-224-350-28. "
        "Huanjun Liu, Northeast Institute of Geography and Agroecology, Chinese Academy of Sciences, "
        "Changchun 130012, China; huanjunliu@yeah.net; +86-137-960-751-27.",
        size=11,
    )
    p = new_para(doc, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=10, line=1.15)
    run(
        p,
        "Other author email addresses: Chong Luo, luochong@iga.ac.cn; Xiangtian Meng, mengxiangtian@iga.ac.cn.",
        size=11,
    )

    if not si:
        p = new_para(doc, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=2, line=1.15)
        run(p, "Classification: ", size=size, bold=True)
        run(p, CLASSIFICATION, size=size)
        p = new_para(doc, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=12, line=1.15)
        run(p, "Keywords: ", size=size, bold=True)
        run(p, KEYWORDS, size=size)


def write_si_contents(doc, *, size=11, line=1.15):
    heading(doc, "This SI Appendix includes:", size=size, space_before=6, space_after=4, line=line)
    for item in [
        "Supplementary Materials and Methods",
        "Supplementary Text S1 to S4",
        "Figs. S1 to S8",
        "Tables S1 to S3",
        "SI References",
    ]:
        p = new_para(doc, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=0, line=line)
        run(p, item, size=size)


def set_cell(cell, text, *, size=9, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.first_line_indent = Inches(0)
    p.paragraph_format.line_spacing = 1.0
    # support explicit line breaks in headers
    parts = str(text).split("\n")
    for i, part in enumerate(parts):
        if i:
            r = p.add_run()
            br = OxmlElement("w:br")
            r._r.append(br)
        r = p.add_run(part)
        set_run_font(r, size=size, bold=bold)


def add_three_line_table(doc, headers, rows, *, numeric_cols=None, size=8):
    numeric_cols = set(numeric_cols or range(1, len(headers)))
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.autofit = True
    try:
        table.style = "Table Grid"
    except Exception:
        pass
    tbl = table._tbl
    tblPr = tbl.tblPr
    if tblPr is None:
        tblPr = OxmlElement("w:tblPr")
        tbl.insert(0, tblPr)
    # 100% width of text area
    for child in list(tblPr):
        if child.tag == qn("w:tblW"):
            tblPr.remove(child)
    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"), "5000")
    tblW.set(qn("w:type"), "pct")
    tblPr.append(tblW)
    for i, h in enumerate(headers):
        align = WD_ALIGN_PARAGRAPH.CENTER if i == 0 else WD_ALIGN_PARAGRAPH.RIGHT
        if i == 0:
            align = WD_ALIGN_PARAGRAPH.LEFT
        set_cell(table.rows[0].cells[i], h, size=size, bold=True, align=align)
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            align = WD_ALIGN_PARAGRAPH.LEFT if ci == 0 else WD_ALIGN_PARAGRAPH.RIGHT
            set_cell(table.rows[ri + 1].cells[ci], val, size=size, bold=False, align=align)
    set_three_line_borders(table)
    return table


def add_table_caption(doc, text, *, size=10):
    p = new_para(doc, align=WD_ALIGN_PARAGRAPH.LEFT, space_before=10, space_after=4, line=1.0)
    if ". " in text:
        label, rest = text.split(". ", 1)
        run(p, label + ". ", size=size, bold=True)
        run(p, rest, size=size, italic=True)
    else:
        run(p, text, size=size, bold=True)
    return p


def add_table_note(doc, text, *, size=8):
    p = new_para(doc, align=WD_ALIGN_PARAGRAPH.LEFT, space_before=2, space_after=8, line=1.0)
    add_sci(p, text, size=size)
    return p


def add_si_tables(doc):
    add_table_caption(
        doc,
        "Table S1. Signed topsoil (0–30 cm) microbial ΔSOC (Pg C, mid prior) by spatial mask × SSP.",
    )
    add_three_line_table(
        doc,
        [
            "SSP",
            "All land",
            "Cropland only",
            "Acidifying land",
            "Headline\n(cropland ∩ acidifying)",
        ],
        [
            ["SSP1-2.6", "+11.44", "+6.61", "−4.09", "−1.47"],
            ["SSP2-4.5", "+19.71", "+11.01", "−4.33", "−1.62"],
            ["SSP3-7.0", "+29.62", "+15.42", "−4.32", "−1.85"],
            ["SSP5-8.5", "+36.60", "+17.80", "−4.10", "−2.05"],
        ],
        size=9,
    )
    add_table_note(
        doc,
        "Note: Mask dependence of the microbial sign is a primary diagnostic result (main text equation (10)). "
        "Values are signed topsoil (0–30 cm) microbial ΔSOC in Pg C (negative = carbon loss; positive = carbon gain). "
        "All-land and cropland-only integrals are positive under the Malik physiological-perturbation prior because "
        "lightly fertilized alkalinizing cells (ΔpH > 0) contribute modeled CUE and SOC gains, whereas acidifying-land "
        "and headline acidifying-cropland masks are strictly negative.",
    )

    add_table_caption(
        doc,
        "Table S2. Topsoil (0–30 cm) dual-hit and headline chemical–microbial ledger by SSP, with ISO ADM0 "
        "India and China pathway losses.",
    )
    add_three_line_table(
        doc,
        [
            "SSP",
            "Mic. ΔSOC\nmid (Pg)",
            "Mic. env.\nlow–high (Pg)",
            "Chem. SIC\n0–30 (Pg)",
            "Dual-hit\narea (Mkm²)",
            "Headline\narea (Mkm²)",
            "India chem / mic\n(Pg)",
            "China chem / mic\n(Pg)",
        ],
        [
            ["SSP1-2.6", "−1.47", "−3.66 to −0.37", "0.60 (0.59–0.62)", "17.40", "23.33", "0.103 / 0.272", "0.149 / 0.119"],
            ["SSP2-4.5", "−1.62", "−4.04 to −0.40", "0.67 (0.66–0.69)", "15.57", "21.16", "0.183 / 0.349", "0.132 / 0.096"],
            ["SSP3-7.0", "−1.85", "−4.61 to −0.46", "0.85 (0.82–0.87)", "14.71", "19.51", "0.274 / 0.436", "0.166 / 0.115"],
            ["SSP5-8.5", "−2.05", "−5.09 to −0.51", "0.89 (0.87–0.92)", "13.93", "19.30", "0.300 / 0.544", "0.142 / 0.110"],
        ],
        size=8,
    )
    add_table_note(
        doc,
        "Note: All budgets are evaluated within the 0–30 cm topsoil layer. India and China columns report ISO ADM0 "
        "dual-hit topsoil losses using a positive-loss convention (chemical SIC loss / microbial SOC loss, Pg C; "
        "positive = carbon loss), matching main Fig. 4a, Fig. S5, and the Abstract (India first; China second; "
        "equation (14)). Headline topsoil microbial ΔSOC in columns 2–3 follows the signed integral convention of "
        "equation (10) (negative = carbon loss). Global topsoil chemical totals in column 4 are headline-mask integrals "
        "(positive = carbon loss) with a 10-fold SIC-model interval (5th–95th percentile relative width from the "
        "all-land ensemble applied to the headline-mask integral; member rasters were not re-summed on that mask; "
        "ΔpH slope held fixed). Country and hotspot chemical totals remain ensemble-mean point estimates. Under "
        "SSP5-8.5, the geographic India-box hotspot (0.45 / 0.58 Pg C chemical / microbial topsoil loss, both "
        "positive) exceeds ISO India because the rectangular box includes transboundary cells; box values are "
        "excluded from national rankings.",
    )

    add_table_caption(
        doc,
        "Table S3. Diagnostic spatial pH–CUE slope versus Malik physiological-perturbation prior scale "
        "(not a replacement headline).",
    )
    add_three_line_table(
        doc,
        ["Item", "Value"],
        [
            ["Mid-prior topsoil (0–30 cm) microbial ΔSOC (SSP5-8.5)", "−2.046 Pg C"],
            ["Tao meta-analysis OLS slope / Malik mid prior (+0.03 pH⁻¹) ratio", "−2.722"],
            ["First-order spatial substitution using Tao site slope (diagnostic only)", "+5.568 Pg C"],
            ["Multivariate cropland partial slope / Malik mid prior ratio", "−0.538"],
            ["First-order spatial substitution using cropland partial slope (diagnostic only)", "+1.101 Pg C"],
        ],
        numeric_cols={1},
        size=9,
    )
    add_table_note(
        doc,
        "Note: Substituting empirical spatial pH–CUE slopes for the Malik physiological-perturbation prior reverses "
        "the sign of a first-order spatially substituted topsoil (0–30 cm) microbial total under the unchanged ΔpH "
        "field (equation (13)). Reported strictly as a space-for-time sensitivity diagnostic; Abstract and main-text "
        "budgets retain the physiological mid-prior estimate (topsoil (0–30 cm) microbial loss of 2.05 Pg C; "
        "ΔC^mic = −2.05 Pg C).",
    )


def build_main(main_src: str) -> Path:
    abstract_orig = extract_between(main_src, "\nAbstract\n", "\nSignificance Statement\n")
    significance = extract_between(main_src, "\nSignificance Statement\n", "\nIntroduction\n")
    introduction = extract_between(main_src, "\nIntroduction\n", "\nResults\n")
    results = extract_between(main_src, "\nResults\n", "\nDiscussion\n")
    discussion = extract_between(main_src, "\nDiscussion\n", "\nMaterials and Methods\n")
    methods = extract_between(main_src, "\nMaterials and Methods\n", "\nAcknowledgments\n")
    data_avail = extract_between(
        main_src, "\nData, Materials, and Software Availability\n", "\nFigure Legends\n"
    )
    legends_block = extract_between(main_src, "\nFigure Legends\n", "\nReferences\n")
    refs_raw = parse_references(extract_between(main_src, "\nReferences\n", None))
    legends = parse_fig_legends(legends_block)
    if len(legends) != 5:
        raise SystemExit(f"expected 5 main figure legends, got {len(legends)}")

    doc = setup_doc(body_size=12, line_numbers=True)
    write_title_page(doc, si=False, size=12)

    heading(doc, "Abstract", space_before=6, line=2.0)
    add_body(doc, abstract_orig, size=12, line=2.0, first_line=False)

    heading(doc, "Significance Statement", line=2.0)
    add_body(doc, significance, size=12, line=2.0, first_line=False)

    heading(doc, "Introduction", line=2.0)
    write_prose(doc, introduction, size=12, line=2.0, sci=False)

    heading(doc, "Results", line=2.0)
    write_prose(doc, results, size=12, line=2.0, sci=True)

    heading(doc, "Discussion", line=2.0)
    write_prose(doc, discussion, size=12, line=2.0, sci=False)

    heading(doc, "Materials and Methods", line=2.0)
    write_methods_with_eqs(doc, methods, size=12, line=2.0)

    heading(doc, "Acknowledgments", line=2.0)
    add_body(doc, FUNDING, size=12, line=2.0, first_line=False)

    heading(doc, "Author Contributions", line=2.0)
    add_body(doc, CONTRIBUTIONS, size=12, line=2.0, first_line=False)

    heading(doc, "Competing Interest", line=2.0)
    add_body(doc, "The authors declare no competing interest.", size=12, line=2.0, first_line=False)

    heading(doc, "Data, Materials, and Software Availability", line=2.0)
    add_body(doc, data_avail, size=12, line=2.0, first_line=False)

    add_references(doc, refs_raw, size=10, line=1.0)

    heading(doc, "Figure Legends", size=12, line=1.15)
    for cap in legends:
        add_caption(doc, cap, size=10, line=1.0, space_before=8, space_after=8)

    for stem, cap in zip(MAIN_FIGS, legends):
        add_figure(doc, stem, cap, width_in=6.3, size=10)

    dst = OUT / "DualHit_MainText_v21.docx"
    doc.save(str(dst))
    return dst, {
        "abstract_orig_words": len(abstract_orig.split()),
        "abstract_words": len(abstract_orig.split()),
        "significance_words": len(significance.split()),
        "abstract_orig": abstract_orig,
        "abstract": abstract_orig,
        "abstract_trimmed": abstract_orig,
        "significance": significance,
        "introduction": introduction,
        "results": results,
        "discussion": discussion,
        "methods": methods,
    }


def build_si(si_src: str, refs_raw: list[str]) -> Path:
    methods = extract_between(si_src, "\nSupplementary Materials and Methods\n", "\nSupplementary Text\n", last=True)
    text_s = extract_between(si_src, "\nSupplementary Text\n", "\nSupplementary Figure Legends\n")
    legends_block = extract_between(si_src, "\nSupplementary Figure Legends\n", "\nSupplementary Tables\n")
    legends = parse_fig_legends(legends_block)
    if len(legends) != 8:
        raise SystemExit(f"expected 8 SI figure legends, got {len(legends)}: {legends}")

    doc = setup_doc(body_size=11, line_numbers=True)
    write_title_page(doc, si=True, size=11, line=1.15)
    write_si_contents(doc, size=11, line=1.15)

    heading(doc, "Supplementary Materials and Methods", size=12, line=1.15)
    write_prose(doc, methods, size=11, line=1.15, sci=True, first_line=True)

    heading(doc, "Supplementary Text", size=12, line=1.15)
    # S1–S4 headings
    chunks = re.split(r"(?m)^(S[1-4]\.\s.+)$", text_s)
    # chunks[0] may be empty/preamble
    if chunks[0].strip():
        write_prose(doc, chunks[0], size=11, line=1.15, sci=True)
    i = 1
    while i < len(chunks):
        subheading(doc, chunks[i].strip(), size=11, line=1.15)
        if i + 1 < len(chunks):
            write_prose(doc, chunks[i + 1], size=11, line=1.15, sci=True)
        i += 2

    heading(doc, "Supplementary Figures", size=12, line=1.15)
    for stem, cap in zip(SI_FIGS, legends):
        add_figure(doc, stem, cap, width_in=6.3, size=9)

    heading(doc, "Supplementary Tables", size=12, line=1.15)
    add_si_tables(doc)

    # SI references: same 53, PNAS typography, plus the user's intro sentence
    heading(doc, "SI References", size=12, line=1.15)
    p = new_para(doc, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=6, line=1.15)
    run(
        p,
        "Reference numbers follow the main text and are repeated here for a self-contained supplement.",
        size=11,
        italic=True,
    )
    # reuse add_references heading? write entries only
    for i, raw in enumerate(refs_raw, 1):
        formatted = convert_ref(raw)
        p = new_para(doc, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=3, line=1.0)
        p.paragraph_format.left_indent = Inches(0.35)
        p.paragraph_format.first_line_indent = Inches(-0.35)
        run(p, f"{i}. ", size=9)
        add_rich(p, formatted, size=9)

    dst = OUT / "DualHit_SI_v21.docx"
    doc.save(str(dst))
    return dst


def inject_equations_and_mathpr(docx_path: Path, eqs: list[dict]):
    v17_settings = zipfile.ZipFile(V17_MAIN).read("word/settings.xml")
    v17_root = etree.fromstring(v17_settings)
    mathPr = v17_root.find(f"{{{M_NS}}}mathPr")
    if mathPr is None:
        raise SystemExit("v17 settings.xml is missing m:mathPr")
    mathPr = deepcopy(mathPr)

    by_n = {int(e["n"]): etree.fromstring(e["xml"]) for e in eqs}
    tmp = docx_path.with_suffix(".injecting.docx")
    with zipfile.ZipFile(docx_path, "r") as zin, zipfile.ZipFile(tmp, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/document.xml":
                root = etree.fromstring(data)
                body = root.find(f"{{{W_NS}}}body")
                found = []
                for p in list(body):
                    if p.tag != f"{{{W_NS}}}p":
                        continue
                    text = "".join(p.itertext())
                    m = re.search(r"<<<OMML:(\d+)>>>", text)
                    if m:
                        n = int(m.group(1))
                        if n not in by_n:
                            raise SystemExit(f"no OMML XML for equation {n}")
                        body.replace(p, deepcopy(by_n[n]))
                        found.append(n)
                if docx_path.name.startswith("DualHit_MainText") and found != list(range(1, 15)):
                    raise SystemExit(f"OMML placeholders not 1–14 in order: {found}")
                data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            elif item.filename == "word/settings.xml":
                sroot = etree.fromstring(data)
                existing = sroot.find(f"{{{M_NS}}}mathPr")
                if existing is not None:
                    sroot.replace(existing, deepcopy(mathPr))
                else:
                    sroot.append(deepcopy(mathPr))
                data = etree.tostring(sroot, xml_declaration=True, encoding="UTF-8", standalone=True)
            zout.writestr(item, data)
    tmp.replace(docx_path)


def doc_text(path: Path) -> str:
    doc = Document(str(path))
    parts = [p.text for p in doc.paragraphs]
    for t in doc.tables:
        for row in t.rows:
            parts.append(" | ".join(c.text.replace("\n", " ") for c in row.cells))
    return "\n".join(parts)


def count_omath(path: Path) -> int:
    xml = zipfile.ZipFile(path).read("word/document.xml")
    root = etree.fromstring(xml)
    return len(root.findall(f".//{{{M_NS}}}oMath"))


def qa(main_path: Path, si_path: Path, counts: dict) -> dict:
    main_txt = doc_text(main_path)
    si_txt = doc_text(si_path)
    issues = []

    n_om = count_omath(main_path)
    if n_om != 14:
        issues.append(f"main oMath count {n_om} != 14")
    if "<<<OMML" in main_txt or "<<<OMML" in si_txt:
        issues.append("OMML placeholder left in document")
    if "[to be completed]" in main_txt or "[to be completed]" in si_txt:
        issues.append("leftover [to be completed]")
    if re.search(r"Version:\s*v2[01]", main_txt.split("Abstract")[0]):
        issues.append("Version label appears on the main title page")
    si_head = si_txt.split("Supplementary")[0] if "Supplementary" in si_txt else si_txt[:800]
    if re.search(r"Version:\s*v2[01]", si_head):
        issues.append("Version label appears on the SI title page")
    if "ORCID" in main_txt or "ORCID" in si_txt:
        issues.append("ORCID present")
    if "The authors declare no competing interest." not in main_txt:
        issues.append("main missing Competing Interest statement")
    if "Competing Interest" not in main_txt:
        issues.append("main missing Competing Interest heading")
    if re.search(r"competing interest", si_txt, re.I):
        issues.append("unexpected competing-interest statement in SI")
    for phrase in JARGON:
        if phrase in main_txt or phrase in si_txt:
            issues.append(f"forbidden jargon: {phrase}")

    # 53 numbered refs
    def nrefs(t, label):
        nums = re.findall(r"(?m)^(\d+)\. ", t)
        # hanging-indent refs may not have start-of-string if python-docx includes them as paragraph text starting with "1. "
        nums = re.findall(r"(?m)^(\d+)\. ", t)
        return [int(x) for x in nums]

    # paragraph-based count
    def count_ref_paras(path):
        doc = Document(str(path))
        n = 0
        seen = []
        for p in doc.paragraphs:
            m = re.match(r"^(\d+)\.\s", p.text)
            if m:
                n += 1
                seen.append(int(m.group(1)))
        return n, seen

    nm, sm = count_ref_paras(main_path)
    ns, ss = count_ref_paras(si_path)
    # SI also has Table S1 etc. and Fig. numbers; ref paras start at 1 after "SI References" or "References"
    def refs_after_heading(path, heading_name):
        doc = Document(str(path))
        started = False
        seen = []
        for p in doc.paragraphs:
            if p.text.strip() in (heading_name,):
                started = True
                continue
            if started:
                m = re.match(r"^(\d+)\.\s", p.text)
                if m:
                    seen.append(int(m.group(1)))
        return seen

    main_refs = refs_after_heading(main_path, "References")
    si_refs = refs_after_heading(si_path, "SI References")
    if main_refs != list(range(1, 54)):
        issues.append(f"main refs not 1–53: {main_refs[:5]}...{main_refs[-3:]} n={len(main_refs)}")
    if si_refs != list(range(1, 54)):
        issues.append(f"SI refs not 1–53: n={len(si_refs)} {si_refs[:5]}")

    # locked numbers
    missing_main = [k for k in LOCKED_ANY if k not in main_txt]
    # SI is not required to repeat every main-text national or slope number.
    missing_si = [k for k in LOCKED_SI_ONLY if k not in si_txt]
    if "6.06" in main_txt:
        issues.append("6.06 Pg C residual in main text (should not be a v21 headline number)")
    if "6.06" in si_txt:
        issues.append("6.06 Pg C residual in SI")
    if re.search(r"(?<!3[0])–200 cm", main_txt):
        # allowed only as 30–200 cm qualitative discussion
        leftover = [ln.strip()[:140] for ln in main_txt.splitlines() if "0–200 cm" in ln or re.search(r"(?<!30)–200 cm", ln) and "30–200" not in ln]
        if leftover:
            issues.append("non-qualitative 0–200 cm residual in main: " + " | ".join(leftover[:3]))
    # 0–200 cm headline totals (6.06 / 5.17 / 15% / 85%) must not re-enter the v21 ledger
    if ("0.60–0.89" not in main_txt) and ("0.60 to 0.89" not in main_txt):
        issues.append("main missing 0.60–0.89 (or 0.60 to 0.89)")
    if missing_main:
        issues.append(f"main missing locked numbers: {missing_main}")
    if missing_si:
        issues.append(f"SI missing locked numbers: {missing_si}")

    # authors present
    for name in ["Chong Luo", "Xiangtian Meng", "Wenqi Zhang", "Huanjun Liu",
                 "zhangwenqi@jlau.edu.cn", "huanjunliu@yeah.net",
                 "luochong@iga.ac.cn", "mengxiangtian@iga.ac.cn",
                 "42401460"]:
        if name not in main_txt:
            issues.append(f"main missing {name}")
        if name != "42401460" and name not in si_txt:
            issues.append(f"SI missing {name}")

    # word counts from built abstract / significance
    # recount from document
    def para_after(path, heading_name):
        doc = Document(str(path))
        take = False
        for p in doc.paragraphs:
            if p.text.strip() == heading_name:
                take = True
                continue
            if take and p.text.strip():
                return p.text.strip()
        return ""

    abs_txt = para_after(main_path, "Abstract")
    sig_txt = para_after(main_path, "Significance Statement")
    abs_n = len(abs_txt.split())
    sig_n = len(sig_txt.split())
    if abs_n > 250:
        issues.append(f"abstract {abs_n} words > 250")
    if sig_n > 120:
        issues.append(f"significance {sig_n} words > 120")

    # IMRD word count from source sections (methods include $$ which we strip)
    def words(s):
        s = re.sub(r"\$\$.*?\$\$", " ", s, flags=re.S)
        return len(s.split())

    imrd = words(counts["significance"]) + words(counts["abstract_trimmed"]) + words(counts["introduction"]) + words(counts["results"]) + words(counts["discussion"]) + words(counts["methods"])
    # printed page estimate
    # 4,000 words + 50 refs + 4 medium figures ≈ 6 pages
    printed = 6 + (imrd - 4000) / 1000.0 + 0.4 + 0.05  # 5th figure + 3 extra refs
    printed = round(printed, 1)

    report = {
        "abstract_words": abs_n,
        "significance_words": sig_n,
        "imrd_plus_abs_sig_words": imrd,
        "printed_page_estimate": printed,
        "main_omath": n_om,
        "main_refs": len(main_refs),
        "si_refs": len(si_refs),
        "issues": issues,
        "title_chars": len(TITLE),
    }
    return report


def write_changelog(report: dict, counts: dict):
    """Changelog is authored separately as manuscript/v21_changelog_zh.md."""
    return


def main():
    main_src, si_src = load_source()
    eqs = json.loads((SRC / "omml_equations_v17.json").read_text(encoding="utf-8"))
    if [e["n"] for e in eqs] != list(range(1, 15)):
        raise SystemExit("OMML cache does not contain equations 1–14 in order")

    refs_raw = parse_references(extract_between(main_src, "\nReferences\n", None))
    main_path, counts = build_main(main_src)
    si_path = OUT / "DualHit_SI_v21.docx"
    if not si_path.exists():
        raise SystemExit("existing SI Word missing; will not rebuild SI in this pass")
    # Keep the already-aligned SI Word; this pass only rebuilds the main text.

    inject_equations_and_mathpr(main_path, eqs)
    # SI has no display equations; still add mathPr for consistency
    inject_equations_and_mathpr(si_path, eqs) if False else None
    # inject mathPr only for SI
    # reuse function would error on missing placeholders; do settings only
    tmp = si_path.with_suffix(".injecting.docx")
    v17_settings = zipfile.ZipFile(V17_MAIN).read("word/settings.xml")
    mathPr = deepcopy(etree.fromstring(v17_settings).find(f"{{{M_NS}}}mathPr"))
    with zipfile.ZipFile(si_path, "r") as zin, zipfile.ZipFile(tmp, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/settings.xml":
                sroot = etree.fromstring(data)
                existing = sroot.find(f"{{{M_NS}}}mathPr")
                if existing is not None:
                    sroot.replace(existing, deepcopy(mathPr))
                else:
                    sroot.append(deepcopy(mathPr))
                data = etree.tostring(sroot, xml_declaration=True, encoding="UTF-8", standalone=True)
            zout.writestr(item, data)
    tmp.replace(si_path)

    report = qa(main_path, si_path, counts)
    write_changelog(report, counts)
    meta = {
        "main": str(main_path),
        "si": str(si_path),
        "changelog": str(OUT / "v21_changelog_zh.md"),
        "source_main": str(SRC / "main_v21.txt"),
        "source_si": str(SRC / "si_v21.txt"),
        "figs": str(FIGS),
        "omml_source": str(V17_MAIN),
        "n_references_main": report["main_refs"],
        "n_references_si": report["si_refs"],
        "n_omath_main": report["main_omath"],
        "abstract_words": report["abstract_words"],
        "abstract_words_original": counts["abstract_orig_words"],
        "significance_words": report["significance_words"],
        "main_text_words_abs_sig_imrd": report["imrd_plus_abs_sig_words"],
        "printed_page_estimate": report["printed_page_estimate"],
        "title_chars": report["title_chars"],
        "keywords": KEYWORDS,
        "competing_interests": "The authors declare no competing interest.",
        "orcid": "not inserted",
        "drive_upload": False,
        "issues": report["issues"],
        "fig3_lettering": "3c/3e gain bars slate blue; 4b all-vs-core stacked 0-30 cm; 2a PuRd; 2e/2f purple intensity; S8a unit-area intensity",
    }
    (OUT / "word_build_meta_v21.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(meta, indent=2, ensure_ascii=False))
    if report["issues"]:
        print("QA ISSUES:")
        for i in report["issues"]:
            print(" -", i)
    else:
        print("QA OK")


if __name__ == "__main__":
    main()
