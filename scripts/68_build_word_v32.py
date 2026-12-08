#!/usr/bin/env python3
"""Build the v32 Data Availability update of v30 two-pathway Main Text + SI Word documents, PNAS submission format.

Derived from 66_build_word_v30.py. Authoritative prose: manuscript/source_v32/{main,si}_v32.txt (v30/v31 text with Data Availability citing GitHub national/pH summaries (no derived-grid deposit sentence) pointing to GitHub; SI unchanged).
Native OMML equations (1)–(16) are generated from the LaTeX in the source via pandoc (scripts/_lib/omml.py).
Figures: figs/v30/ (65_v30_figures.py). SI tables are filled from numbers_v24.json, not typed by hand.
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
FIGS = ROOT / "figs" / "v30"
OUT = ROOT / "manuscript"
SRC = OUT / "source_v32"
NUM = json.loads((ROOT / "numbers_v24.json").read_text(encoding="utf-8"))
MAIN_DOCX = OUT / "NAcid_TwoPathways_MainText_v32.docx"
SI_DOCX = OUT / "NAcid_TwoPathways_SI_v32.docx"
N_REFS = 61
N_EQS = 16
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

TITLE = "Soil pH partitions nitrogen-driven cropland carbon loss between carbonate dissolution and microbial pathways"
CLASSIFICATION = "Environmental Sciences / Earth, Atmospheric, and Planetary Sciences"
KEYWORDS = (
    "soil acidification; soil inorganic carbon; microbial carbon-use efficiency; "
    "nitrogen fertilizer; soil pH"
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
    "Fig2_global_pathways",
    "Fig3_countries_budgets",
    "Fig4_prior_tension_bounds",
    "Fig5_robustness",
]
SI_FIGS = [
    "FigS01_microbial_sites_traits",
    "FigS02_HGB_partial",
    "FigS03_cropland_masks",
    "FigS04_country_top15",
    "FigS05_intensity_sensitivity",
    "FigS06_chem_mic_hexbin",
    "FigS07_N_intensity_slopes",
    "FigS08_pH_stratified_partial",
    "FigS09_necromass_stocks",
]

SUBHEADS = {
    "Opposing Geochemical and Microbial Structuring Along the Soil pH Axis.",
    "Two Pathways Partitioned by Background Soil pH.",
    "National Concentration and Scenario Trajectories.",
    "Priors, Realization Times, and the Space-for-Time Sign Reversal.",
    "Data and Grid.",
    "Carbonate Equilibria and Nitrogen-Driven pH Change.",
    "Topsoil Chemical SIC Dissolution.",
    "Acidifying Cropland, Areas, and pH Classes.",
    "Microbial CUE Transfer and SOC Elasticity.",
    "Spatial Integrals and Parametric Envelope.",
    "Unimodal CUE–pH Priors.",
    "Committed Versus Realized Losses.",
    "Spatial-Slope Substitution and Spatial Block Bootstrap.",
    "National Aggregation and Accounting Scope.",
    "Grid, Scenario Forcing, and Inherited Fields.",
    "Chemical Uncertainty and Depth.",
    "Alignment of Microbial Products.",
    "Point Observations and Spatial Matching.",
    "Partial Regressions, Spatial Block Bootstrap, and Machine-Learning Diagnostics.",
    "National Aggregation and Exclusion of Microbial Necromass.",
}

# v21-era numbers that must not reappear (user list) and forbidden framing
OLD_NUMBERS = ["0.89", "2.05", "13.93", "19.30", "6.06", "0.844", "0.252", "+5.57", "+36.60"]
FORBIDDEN = ["dual hit", "dual-hit", "Dual hit", "Dual-hit", "dual‐hit", "single-hit", "This panel replaces",
             "These panels support", ".json", ".npz", "numbers_v", "maps_v",
             "equilibrium carbonate chemistry", "without changing either sign",
             "0.3–3%", "0.3-3%", "1,000–10,000 years would realize"]
JARGON = ["locked ledger", "parent ensemble", "naive linear rescaling"]


def load_source():
    main = (SRC / "main_v32.txt").read_text(encoding="utf-8")
    si = (SRC / "si_v32.txt").read_text(encoding="utf-8")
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
    if len(refs) != N_REFS:
        raise SystemExit(f"expected {N_REFS} references, got {len(refs)}")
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
    r"|ΔSIC_\{N,j\}"
    r"|[A-Za-zΔβεφτ]+\^\{[^}]+\}(?:_\{[^}]+\})?"
    r"|[A-Za-zΔβεφτ]+_\{[^}]+\}"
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
    if t == "ΔSIC_{N,j}":
        I("ΔSIC"); U("N,j"); return
    m = re.match(r"^([A-Za-zΔβεφτ]+)(?:\^\{([^}]+)\})?(?:_\{([^}]+)\})?$", t)
    if m and (m.group(2) or m.group(3)):
        I(m.group(1))
        if m.group(2): P(m.group(2))
        if m.group(3): U(m.group(3))
        return
    add_rich(p, t, size=size)


import sys
sys.path.insert(0, str(ROOT / "scripts" / "_lib"))
import omml as inline_omml
_sources_spec = importlib.util.spec_from_file_location("sources_v24", ROOT / "scripts/52_v24_sources.py")
_sources_mod = importlib.util.module_from_spec(_sources_spec)
_sources_spec.loader.exec_module(_sources_mod)

def add_inline_math(p, tex, size=12):
    om=inline_omml.omath(tex)
    for mr in om.findall(f".//{{{M_NS}}}r"):
        wr=mr.find(f"{{{W_NS}}}rPr")
        if wr is None:
            wr=etree.Element(f"{{{W_NS}}}rPr")
            mt=mr.find(f"{{{M_NS}}}t")
            mr.insert(list(mr).index(mt) if mt is not None else len(mr),wr)
        sz=etree.SubElement(wr,f"{{{W_NS}}}sz"); sz.set(f"{{{W_NS}}}val",str(int(size*2)))
    p._p.append(om)

def add_sci(p, text: str, *, size=12):
    text=_sources_mod.inline_clean(text)
    if "$" in text:
        parts=re.split(r"(\$[^$]+\$)",text)
        for part in parts:
            if part.startswith("$") and part.endswith("$"):
                add_inline_math(p,part[1:-1],size)
            else:
                _add_sci_legacy(p,part,size=size)
        return p
    return _add_sci_legacy(p,text,size=size)

def _add_sci_legacy(p, text: str, *, size=12):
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
        add_sci(p, text, size=size)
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
    prev = PREV / f"v30_{stem}.png"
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
        head = next((h for h in SUBHEADS if block.startswith(h + " ")), None)
        if head:  # PNAS run-in bold subheading
            p = new_para(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_line=first_line, line=line)
            run(p, head + " ", size=size, bold=True)
            rest = block[len(head) + 1:]
            add_sci(p, rest, size=size)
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
        "Figs. S1 to S9",
        "Tables S1 to S4",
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
        add_sci(p, part, size=size)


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


def _f(x, nd=2, sign=False):
    v = round(float(x), nd)
    if v == 0:
        return f"{0:.{nd}f}"
    t = f"{abs(v):.{nd}f}"
    if v < 0:
        return "−" + t
    return ("+" + t) if sign else t


SSPS = [("126", "SSP1-2.6"), ("245", "SSP2-4.5"), ("370", "SSP3-7.0"), ("585", "SSP5-8.5")]

def _us_spelling(text: str) -> str:
    if not text:
        return text
    repls = (
        ("Malik-centred", "Malik-centered"),
        ("cell-centre", "cell-center"),
        ("reorganised", "reorganized"),
        ("mineralisation", "mineralization"),
        ("neighbouring", "neighboring"),
        ("colours", "colors"),
        ("colour", "color"),
    )
    for a, b in repls:
        text = text.replace(a, b)
    return text


def add_si_tables(doc):
    IA = NUM["intercept_artifact"]; R = NUM["by_SSP"]; HM = NUM["headline_mask_v22"]
    add_table_caption(doc, "Table S1. Topsoil (0–30 cm) carbon change on acidifying cropland, alkalinizing cropland and all cropland by SSP (Pg C).")
    rows = []
    for k, lab in SSPS:
        T = R[k]["tableS1_restructured"]; a = IA[k]
        rows.append([lab,
                     _f(T["headline_dph_lt0"]["mic"], sign=True), _f(T["headline_dph_lt0"]["chem_net"], sign=True), _f(T["headline_dph_lt0"]["cropw_Mkm2"]),
                     _f(T["alkalinizing_dph_gt0"]["mic"], sign=True), _f(T["alkalinizing_dph_gt0"]["chem_net"], sign=True),
                     f'{_f(T["alkalinizing_dph_gt0"]["cropw_Mkm2"])} ({100*a["alk_share_of_cropland_cropw"]:.1f}%)',
                     _f(T["all_cropland_net"]["mic"], sign=True), _f(T["all_cropland_net"]["chem_net"], sign=True), _f(R[k]["areas"]["cropland_cropw_Mkm2"])])
    add_three_line_table(doc, ["SSP", "ΔpH < 0\nmicrobial", "ΔpH < 0\nchemical net", "ΔpH < 0\narea (Mkm²)",
                               "ΔpH > 0\nmicrobial", "ΔpH > 0\nchemical net", "ΔpH > 0\narea (Mkm²)",
                               "All cropland\nmicrobial", "All cropland\nchemical net", "All cropland\narea (Mkm²)"], rows, size=7)
    add_table_note(doc, "Note: Signed stock changes (negative = loss; mid prior β = 0.03 pH⁻¹, ε ≈ 1.005). Areas are cropland-weighted. "
                        "Because ΔpH = 0 outside cropland (equation (3)), all-land totals equal all-cropland totals and acidifying land equals acidifying cropland. "
                        "ΔpH > 0 arises only where cumulative input is below 1.83 Mg N ha⁻¹ through the +0.11 intercept of equation (3); these gains are an artifact "
                        "of the empirical formula and are excluded from the headline (Text S1). "
                        "The ΔpH < 0 chemical-net column is the signed ensemble-mean field N_net (SSP5-8.5: −2.07 Pg C). "
                        "Headline dissolution in the main text and Table S2 is the inherited fold-level truncated field N_loss (2.12 Pg C; equation (5)). "
                        "The 0.05 Pg C gap is (i) 0.005 Pg C of ensemble-mean gains on 6,086 acidifying cells and (ii) 0.046 Pg C because "
                        "mean_k[min(ΔSIC_k, 0)] ≤ min(mean_k ΔSIC_k, 0). The same two-field accounting is used for every SSP. "
                        + "Inherited definitions: $" + _sources_mod.DEFLOSS + "$; $" + _sources_mod.DEFNET + "$. Archived fold rasters are not reconstructed.")

    add_table_caption(doc, "Table S2. Topsoil (0–30 cm) budgets of the two pathways by SSP, with China, India and the United States.")
    rows = []
    for k, lab in SSPS:
        H = R[k]["headline"]; A = R[k]["areas"]; fi = H["chem_fold_interval"]["0_30"]; env = H["mic_dSOC_0_30_Pg_envelope"]
        bi = HM[k]["by_iso"]
        cc = lambda c: f'{bi[c]["chem_loss_Pg"]:.3f} / {bi[c]["mic_loss_Pg"]:.3f} (#{bi[c]["rank"]})'
        rows.append([lab, f'{H["chem_SIC_loss_0_30_Pg"]:.2f} ({fi["low"]:.2f}–{fi["high"]:.2f})',
                     f'{-H["mic_dSOC_0_30_Pg_mid"]:.2f} ({-env[1]:.2f}–{-env[0]:.2f})',
                     f'{H["combined_loss_0_30_Pg"]:.2f} ({100*H["share_chem"]:.0f}%)',
                     f'{A["headline_cropw_Mkm2"]:.2f} ({A["headline_gross_Mkm2"]:.2f})',
                     f'{R[k]["Nin"]["crop_mean_cropw_Mg_ha"]:.2f}', cc("CHN"), cc("IND"), cc("USA")])
    add_three_line_table(doc, ["SSP", "Chemical loss\n(10-fold range)", "Microbial loss\n(envelope)", "Combined\n(chemical %)",
                               "Acidifying cropland\nMkm² (gross)", "Mean N input\n(Mg N ha⁻¹)",
                               "China chem / mic\n(rank)", "India chem / mic\n(rank)", "United States\nchem / mic (rank)"], rows, size=7)
    add_table_note(doc, "Note: Losses in Pg C, positive = loss, on acidifying cropland (equation (6)). The chemical range applies the 5th–95th percentile relative "
                        "width of the ten fold-trained SIC models (all-land) to the headline integral with the ΔpH slope fixed; it is approximate. The microbial "
                        "envelope is the 3 × 3 slope × elasticity grid (equation (11)). Areas are cropland-weighted, with gross cell area in parentheses; mean N input "
                        "is the cropland-weighted cumulative 2020–2050 input. Country values are aggregated on acidifying cropland (equation (16)); ranks are by "
                        "combined loss. SSP2-4.5 fields are the average of SSP1-2.6 and SSP3-7.0. "
                        "Combined totals are computed before rounding.")

    add_table_caption(doc, "Table S3. Microbial ΔSOC by background pH class under alternative priors, spatial-slope substitution and linear-ramp realization times (SSP5-8.5; Pg C).")
    PW = NUM["piecewise_prior_585"]; CF = NUM["prior_vs_observed_585"]; TR = NUM["transient_585_v23"]
    cls = ["pH<6.5", "6.5–7.5", "pH>7.5"]
    lin = PW["linear_beta+0.03"]
    def prow(lab, key):
        d = PW[key]
        return [lab] + [_f(d["by_pH_class"][c]["mic_dSOC_Pg"], sign=True) for c in cls] + [_f(d["mic_dSOC_Pg"], sign=True)]
    rows = [prow("Linear prior, β = +0.03 pH⁻¹ (headline)", "linear_beta+0.03"),
            prow("Unimodal, optimum pH 7.0, β above = 0", "pHopt7.0_beta_above+0.00"),
            prow("Unimodal, optimum pH 7.0, β above = −0.03", "pHopt7.0_beta_above-0.03"),
            prow("Unimodal, optimum pH 6.5, β above = 0", "pHopt6.5_beta_above+0.00"),
            prow("Unimodal, optimum pH 6.5, β above = −0.03", "pHopt6.5_beta_above-0.03")]
    for lab, ratio in ((f'Site-slope substitution (ratio {_f(CF["site_ratio"], 3)})', CF["site_ratio"]),
                       (f'Cropland partial-slope substitution (ratio {_f(CF["partial_ratio"], 3)})', CF["partial_ratio"])):
        rows.append([lab] + [_f(lin["by_pH_class"][c]["mic_dSOC_Pg"] * ratio, sign=True) for c in cls] + [_f(lin["mic_dSOC_Pg"] * ratio, sign=True)])
    for tau in ("20", "50", "100"):
        fr = TR[tau]["phi_ramp"]
        rows.append([f"Realized by 2050, linear ramp, τ = {tau} yr (φ_ramp = {fr:.2f})"] + [_f(lin["by_pH_class"][c]["mic_dSOC_Pg"] * fr, sign=True) for c in cls] + [_f(lin["mic_dSOC_Pg"] * fr, sign=True)])
    add_three_line_table(doc, ["Variant", "pH < 6.5", "pH 6.5–7.5", "pH > 7.5", "Total"], rows, size=8)
    pc = HM["585"]["pH_class"]
    add_table_note(doc, "Note: Signed microbial ΔSOC on acidifying cropland (negative = loss). Chemical losses by class are unaffected by the microbial prior: "
                        + ", ".join(f'{c.replace("pH<", "pH < ").replace("pH>", "pH > ")} {pc[c]["chem_loss_Pg"]:.2f} Pg C ({pc[c]["cropw_Mkm2"]:.2f} Mkm²)' for c in cls)
                        + f'. Substituting the site slope gives a combined net loss of {max(CF["combined_with_site_slope_Pg"], 0):.2f} Pg C and the partial slope '
                        f'{CF["combined_with_partial_slope_Pg"]:.2f} Pg C (equation (14)). Realized-by-2050 rows use the linear-ramp solution of equation (13) '
                        "for assumed microbial turnover times τ ∈ {20, 50, 100} yr (φ_ramp = 0.49, 0.25 and 0.14). "
                        "No millennial carbonate turnover time is applied to the chemical term.")

    add_table_caption(doc, "Table S4. Published pH-gradient, liming and acidification studies reporting CUE or a closely related microbial carbon-use response.")
    cue_rows = []
    for r in NUM["cue_experiment_table"]:
        slope = r.get("numeric_slope")
        if isinstance(slope, dict):
            parts = []
            for k, v in slope.items():
                sign = "−" if float(v) < 0 else "+"
                parts.append(f"{k} {sign}{abs(float(v)):.3f}")
            slope_s = "; ".join(parts)
        else:
            slope_s = "—"
        support = _us_spelling(r["supports_beta_interval"]).strip()
        if slope_s == "—" and support:
            support = support[0].upper() + support[1:]
        cue_rows.append([
            f'{r["citation"]} ({r["doi"]})',
            _us_spelling(r["design"]),
            _us_spelling(r["reports"]),
            (slope_s + ". " if slope_s != "—" else "") + support,
        ])
    add_three_line_table(doc,
                         ["Study (DOI)", "Design", "CUE or related response reported", "Relation to β ∈ {0.015, 0.03, 0.05}"],
                         cue_rows, size=7)
    add_table_note(doc, "Note: Entries were checked against the published articles. Two-point slopes for Schroeder et al. (2024) were computed from the published "
                        "end-member pH and CUE values and are not slopes reported by the authors. Jones et al. (2019) is a spatial survey, not a controlled pH manipulation. "
                        "Li et al. (2021) estimates CUE from ecoenzymatic stoichiometry rather than ¹⁸O or ¹⁴C. "
                        "β_mid = +0.03 pH⁻¹ and the interval remain a Malik-centered assumption informed by this mixed range; they are not a pooled experimental fit. "
                        "Reference numbers: Malik et al. (28); Jones et al. (54); Horn et al. (55); Schroeder et al. (56); Moran-Rodas et al. (57); Li et al. (58).")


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

    dst = MAIN_DOCX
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
    if len(legends) != 9:
        raise SystemExit(f"expected 9 SI figure legends, got {len(legends)}: {legends}")

    doc = setup_doc(body_size=12, line_numbers=True)
    write_title_page(doc, si=True, size=11, line=1.15)
    write_si_contents(doc, size=11, line=1.15)

    heading(doc, "Supplementary Materials and Methods", size=12, line=1.15)
    write_prose(doc, methods, size=12, line=2.0, sci=True, first_line=True)

    heading(doc, "Supplementary Text", size=12, line=1.15)
    # S1–S4 headings
    chunks = re.split(r"(?m)^(S[1-4]\.\s.+)$", text_s)
    # chunks[0] may be empty/preamble
    if chunks[0].strip():
        write_prose(doc, chunks[0], size=12, line=2.0, sci=True)
    i = 1
    while i < len(chunks):
        subheading(doc, chunks[i].strip(), size=11, line=1.15)
        if i + 1 < len(chunks):
            write_prose(doc, chunks[i + 1], size=12, line=2.0, sci=True)
        i += 2

    heading(doc, "Supplementary Figures", size=12, line=1.15)
    for stem, cap in zip(SI_FIGS, legends):
        add_figure(doc, stem, cap, width_in=6.3, size=9)

    heading(doc, "Supplementary Tables", size=12, line=1.15)
    add_si_tables(doc)

    # SI references: same list as main, PNAS typography, plus the user's intro sentence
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

    dst = SI_DOCX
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
                if docx_path == MAIN_DOCX and found != list(range(1, N_EQS + 1)):
                    raise SystemExit(f"OMML placeholders not 1–{N_EQS} in order: {found}")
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


def build_equation_xml(main_src: str) -> list[dict]:
    """LaTeX display equations in the source → native OMML paragraphs (pandoc), numbered 1..N_EQS."""
    import sys
    sys.path.insert(0, str(ROOT / "scripts" / "_lib"))
    import omml  # noqa: E402
    blocks = re.findall(r"\$\$(.*?)\$\$", main_src, flags=re.S)
    eqs, tmpdoc = [], Document()
    for b in blocks:
        m = re.search(r"\\qquad\s*\((\d+)\)\s*$", b.strip())
        if not m:
            raise SystemExit(f"equation without number: {b[:80]!r}")
        n = int(m.group(1)); tex = b.strip()[: m.start()].rstrip()
        if "&=" in tex:
            raise SystemExit(f"alignment marker '&=' in equation ({n})")
        tex = tex.replace(r"\sum_", r"\sum\limits_").replace(r"\int_", r"\int\limits_")
        if not tex.lstrip().startswith(r"\displaystyle"):
            tex = r"\displaystyle " + tex
        omml.prefetch([tex])
        para = omml.add_equation(tmpdoc, tex, str(n), text_width_in=6.5, size=12)
        eqs.append({"n": n, "xml": etree.tostring(para._p).decode(), "tex": tex})
    if [e["n"] for e in eqs] != list(range(1, N_EQS + 1)):
        raise SystemExit(f"equations not numbered 1..{N_EQS}: {[e['n'] for e in eqs]}")
    return eqs


def _first_cites(text: str) -> list[int]:
    """Order of first appearance of reference numbers in parenthetical citations (body text only)."""
    order = []
    for grp in re.findall(r"\(((?:\d+(?:–\d+)?)(?:,\s*\d+(?:–\d+)?)*)\)", text):
        for part in grp.split(","):
            part = part.strip()
            if "–" in part:
                a, b = map(int, part.split("–")); nums = list(range(a, b + 1))
            else:
                nums = [int(part)]
            for x in nums:
                if x not in order:
                    order.append(x)
    return order


def _seq_labels(text: str, pat: str) -> list[str]:
    seen = []
    for m in re.finditer(pat, text):
        lab = m.group(1)
        if lab not in seen:
            seen.append(lab)
    return seen


def qa(main_path: Path, si_path: Path, counts: dict, main_src: str, si_src: str) -> dict:
    main_txt = doc_text(main_path)
    si_txt = doc_text(si_path)
    issues = []
    n_om_all = count_omath(main_path)
    xmlroot=etree.fromstring(zipfile.ZipFile(main_path).read("word/document.xml"))
    n_om=sum(1 for p in xmlroot.findall(f".//{{{W_NS}}}p") if p.find(f"{{{M_NS}}}oMath") is not None and re.search(r"\(\d+\)$", "".join(p.itertext()).strip()))
    if n_om != N_EQS:
        issues.append(f"main oMath count {n_om} != {N_EQS}")
    if "<<<OMML" in main_txt or "<<<OMML" in si_txt:
        issues.append("OMML placeholder left in document")
    if "Version" in main_txt.split("Abstract")[0] or "Version" in si_txt.split("Supplementary Materials")[0]:
        issues.append("Version label on a title page")
    if "ORCID" in main_txt or "ORCID" in si_txt:
        issues.append("ORCID present")
    if "The authors declare no competing interest." not in main_txt:
        issues.append("main missing Competing Interest statement")
    if not CONTRIBUTIONS.endswith("All authors approved the final manuscript."):
        issues.append("Author Contributions ending changed")
    for phrase in FORBIDDEN + JARGON:
        for nm, t in (("main", main_txt), ("SI", si_txt)):
            if phrase.lower() in t.lower():
                issues.append(f"forbidden phrase in {nm}: {phrase}")
    old_hits = {}
    for nm, t in (("main", main_txt), ("SI", si_txt)):
        for num in OLD_NUMBERS:
            hits = [m.start() for m in re.finditer(r"(?<![\d.])" + re.escape(num) + r"(?![\d])", t)]
            if hits:
                old_hits.setdefault(nm, {})[num] = [t[max(0, h - 50):h + 20].replace("\n", " ") for h in hits]
    if old_hits:
        issues.append(f"old v21 numbers present: {old_hits}")

    def refs_after_heading(path, heading_name):
        doc = Document(str(path)); started = False; seen = []
        for p in doc.paragraphs:
            if p.text.strip() == heading_name:
                started = True; continue
            if started:
                m = re.match(r"^(\d+)\.\s", p.text)
                if m:
                    seen.append(int(m.group(1)))
        return seen
    main_refs = refs_after_heading(main_path, "References")
    si_refs = refs_after_heading(si_path, "SI References")
    if main_refs != list(range(1, N_REFS + 1)):
        issues.append(f"main refs not 1–{N_REFS}: n={len(main_refs)}")
    if si_refs != list(range(1, N_REFS + 1)):
        issues.append(f"SI refs not 1–{N_REFS}: n={len(si_refs)}")
    body = main_src.split("\nIntroduction\n", 1)[1].split("\nAcknowledgments\n")[0]
    body = re.sub(r"\$\$.*?\$\$", " ", body, flags=re.S)
    body = re.sub(r"equations? \(\d+\)(?:(?:–|,? and |,? or |, )\(\d+\))*", " ", body)
    cites = _first_cites(body)
    cites = [c for c in cites if c <= N_REFS]
    if cites != sorted(cites) or cites != list(range(1, N_REFS + 1)):
        issues.append(f"reference first-citation order not sequential/complete: {cites}")
    main_body = main_src.split("\nAbstract\n", 1)[1].split("\nFigure Legends\n")[0]
    figs = []
    for m in re.finditer(r"Figs?\. (\d)(?![\d])[a-f]?(?:(?:–|, )[a-f])*(?: and (\d)(?![\d]))?", main_body):
        for g in m.groups():
            if g and g not in figs:
                figs.append(g)
    if figs != ["1", "2", "3", "4", "5"]:
        issues.append(f"main Fig first-citation order {figs}")
    sfigs = _seq_labels(main_body, r"Figs?\. S(\d)")
    if sfigs != [str(i) for i in range(1, 10)]:
        issues.append(f"SI Fig first-citation order in main {sfigs}")
    tabs = _seq_labels(main_body, r"Tables? S(\d)")
    if tabs != ["1", "2", "3", "4"]:
        issues.append(f"Table first-citation order {tabs}")
    eqs_cited = sorted({int(x) for x in re.findall(r"equations? \((\d+)\)", main_src + si_src)})
    if eqs_cited and max(eqs_cited) > N_EQS:
        issues.append(f"equation reference beyond {N_EQS}: {eqs_cited}")
    for name in ["Chong Luo", "Xiangtian Meng", "Wenqi Zhang", "Huanjun Liu", "zhangwenqi@jlau.edu.cn",
                 "huanjunliu@yeah.net", "luochong@iga.ac.cn", "mengxiangtian@iga.ac.cn", "42401460"]:
        if name not in main_txt:
            issues.append(f"main missing {name}")

    def para_after(path, heading_name):
        doc = Document(str(path)); take = False
        for p in doc.paragraphs:
            if p.text.strip() == heading_name:
                take = True; continue
            if take and p.text.strip():
                return p.text.strip()
        return ""
    abs_n = len(para_after(main_path, "Abstract").split())
    sig_n = len(para_after(main_path, "Significance Statement").split())
    if abs_n > 250:
        issues.append(f"abstract {abs_n} words > 250")
    if sig_n > 120:
        issues.append(f"significance {sig_n} words > 120")

    def words(t):
        return len(re.sub(r"\$[^$]*\$", " MATH ", re.sub(r"\$\$.*?\$\$", " ", t, flags=re.S)).split())
    imrd = sum(words(counts[k]) for k in ("introduction", "results", "discussion", "methods"))
    legends = words(main_src.split("\nFigure Legends\n")[1].split("\nReferences\n")[0])
    return {
        "abstract_words": abs_n, "significance_words": sig_n,
        "imrd_words": imrd, "abs_sig_imrd_words": imrd + abs_n + sig_n, "figure_legend_words": legends,
        "main_omath": n_om, "main_inline_omath": n_om_all-n_om, "si_inline_omath": count_omath(si_path), "main_refs": len(main_refs), "si_refs": len(si_refs),
        "fig_citation_order": figs, "si_fig_citation_order": sfigs, "table_citation_order": tabs,
        "title_chars": len(TITLE), "issues": issues,
    }


def set_math_pr(docx_path: Path):
    v17_settings = zipfile.ZipFile(V17_MAIN).read("word/settings.xml")
    mathPr = deepcopy(etree.fromstring(v17_settings).find(f"{{{M_NS}}}mathPr"))
    tmp = docx_path.with_suffix(".injecting.docx")
    with zipfile.ZipFile(docx_path, "r") as zin, zipfile.ZipFile(tmp, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/settings.xml":
                sroot = etree.fromstring(data)
                ex = sroot.find(f"{{{M_NS}}}mathPr")
                if ex is not None:
                    sroot.replace(ex, deepcopy(mathPr))
                else:
                    sroot.append(deepcopy(mathPr))
                data = etree.tostring(sroot, xml_declaration=True, encoding="UTF-8", standalone=True)
            zout.writestr(item, data)
    tmp.replace(docx_path)


def main():
    main_src, si_src = load_source()
    eqs = build_equation_xml(main_src)
    refs_raw = parse_references(extract_between(main_src, "\nReferences\n", None))
    main_path, counts = build_main(main_src)
    si_path = build_si(si_src, refs_raw)
    inject_equations_and_mathpr(main_path, eqs)
    set_math_pr(si_path)
    report = qa(main_path, si_path, counts, main_src, si_src)
    meta = {"main": str(main_path), "si": str(si_path), "source_main": str(SRC / "main_v32.txt"),
            "source_si": str(SRC / "si_v32.txt"), "figs": str(FIGS), "equations_tex": [e["tex"] for e in eqs],
            "keywords": KEYWORDS, "drive_upload": False, **report}
    (OUT / "word_build_meta_v32.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in meta.items() if k != "equations_tex"}, indent=2, ensure_ascii=False))
    print("QA ISSUES:" if report["issues"] else "QA OK")
    for i in report["issues"]:
        print(" -", i)


if __name__ == "__main__":
    main()
