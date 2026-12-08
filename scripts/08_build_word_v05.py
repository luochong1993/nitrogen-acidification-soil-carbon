#!/usr/bin/env python3
"""Build DualHit Main Text + SI Word docs (v05 Nature/Tao style)."""
from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from PIL import Image

ROOT = Path("/workspace/soil_microbe")
FIGS = ROOT / "figs" / "v05_tao_style"
OUT = ROOT / "manuscript"
OUT.mkdir(parents=True, exist_ok=True)
NUM = json.loads((ROOT / "out" / "numbers_v03.json").read_text())
H = NUM["headline_SSP585_crop_x_acid"]
PREV = OUT / "_preview_png"
PREV.mkdir(exist_ok=True)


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
    # Nature-like short section heads as bold paragraphs
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(14 if level == 1 else 10)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.first_line_indent = Cm(0)
    run = p.add_run(text)
    set_run_font(run, size=12 if level == 1 else 11, bold=True)
    return p


def add_caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(10)
    p.paragraph_format.first_line_indent = Cm(0)
    # bold label up to first period or pipe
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
        im = im.resize((max_w, h), Image.Resampling.LANCZOS)
    if im.mode in ("RGBA", "P"):
        bg = Image.new("RGB", im.size, (255, 255, 255))
        if im.mode == "P":
            im = im.convert("RGBA")
        bg.paste(im, mask=im.split()[-1] if im.mode == "RGBA" else None)
        im = bg
    elif im.mode != "RGB":
        im = im.convert("RGB")
    im.save(dst, "PNG", optimize=True)
    return dst


def add_figure(doc, png_name: str, caption: str, width_in=6.3):
    src = FIGS / png_name
    if not src.exists():
        add_para(doc, f"[Figure file missing: figs/v05_tao_style/{png_name}]", first_line=False, italic=True, size=9)
        add_caption(doc, caption)
        return
    dst = PREV / png_name
    shrink_png(src, dst)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.first_line_indent = Cm(0)
    run = p.add_run()
    run.add_picture(str(dst), width=Inches(width_in))
    note = doc.add_paragraph()
    note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    note.paragraph_format.space_after = Pt(2)
    note.paragraph_format.first_line_indent = Cm(0)
    nr = note.add_run(f"Preview; high-resolution PDF: figs/v05_tao_style/{png_name.replace('.png', '.pdf')}")
    set_run_font(nr, size=8, italic=True, color=RGBColor(0x66, 0x66, 0x66))
    add_caption(doc, caption)


def setup_doc():
    doc = Document()
    for section in doc.sections:
        section.top_margin = Cm(2.5)
        section.bottom_margin = Cm(2.5)
        section.left_margin = Cm(2.5)
        section.right_margin = Cm(2.5)
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(11)
    style._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    return doc


def build_main():
    doc = setup_doc()

    # Title
    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t.paragraph_format.space_after = Pt(10)
    tr = t.add_run("Nitrogen acidification imposes a dual hit on cropland soil carbon")
    set_run_font(tr, size=16, bold=True)

    # Authors
    a = doc.add_paragraph()
    a.alignment = WD_ALIGN_PARAGRAPH.CENTER
    a.paragraph_format.space_after = Pt(4)
    ar = a.add_run("Authors [to be completed]")
    set_run_font(ar, size=11, italic=True)

    aff = doc.add_paragraph()
    aff.alignment = WD_ALIGN_PARAGRAPH.CENTER
    aff.paragraph_format.space_after = Pt(12)
    afr = aff.add_run("Affiliations [to be completed]\nCorrespondence: [email]")
    set_run_font(afr, size=9)

    # Meta line
    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.LEFT
    meta.paragraph_format.space_after = Pt(10)
    mr = meta.add_run(
        "Draft v05 (Nature Article skeleton aligned to Tao et al. 2023). "
        "Numbers locked to out/numbers_v03.json. Figures: figs/v05_tao_style/. "
        "Date: 2026-11-03 (Asia/Shanghai)."
    )
    set_run_font(mr, size=9, italic=True, color=RGBColor(0x44, 0x44, 0x44))

    chem = H["chemical_SIC_loss_0_30_Pg"]
    chem200 = H["chemical_SIC_loss_0_200_Pg"]
    mic = H["microbial_dSOC_0_30_Pg_central"]
    mic_lo = H["microbial_dSOC_0_30_Pg_sens_low"]
    mic_hi = H["microbial_dSOC_0_30_Pg_sens_high"]
    dual_a = H["masks"]["dual_hit_area_Mkm2"]
    dual_mic = H["dual_hit_microbial_dSOC_Pg"]
    dual_chem = H["dual_hit_chemical_SIC_loss_0_30_Pg"]
    india = H["hotspots"]["India"]

    add_heading_custom(doc, "Abstract")
    abstract = (
        f"Soils store organic and inorganic carbon that respond differently to reactive nitrogen, "
        f"yet global assessments usually treat the two pools apart. Nitrogen fertilization acidifies "
        f"soils and dissolves soil inorganic carbon (SIC), while the same ΔpH can alter microbial "
        f"carbon-use efficiency (CUE) and thereby soil organic carbon (SOC). Here we place Huang-style "
        f"N-driven ΔpH and chemical SIC loss on a common 10′ grid with aligned CUE and fungal-proportion "
        f"maps, and restrict headline accounting to cropland that acidifies (crop fraction >0.01 and "
        f"ΔpH<0). Under SSP5-8.5, this mask implies {chem:.2f} Pg C chemical topsoil SIC loss "
        f"({chem200:.2f} Pg to 200 cm) and {mic:.2f} Pg C microbial-path SOC change "
        f"(sensitivity {mic_lo:.1f} to {mic_hi:.2f} Pg). Dual-loss land covers ~{dual_a:.0f} Mkm², "
        f"with India the largest hotspot. Spatial pH–CUE associations remain negative after climate and "
        f"SOC covariates and are treated as diagnostics only; projections follow a Malik-direction "
        f"mechanistic prior. Necromass is left unresolved because Fu et al. (2025) report an opposite-sign "
        f"pH association. We conclude that nitrogen acidification constitutes a dual hit—chemical SIC "
        f"dissolution plus microbial SOC loss—only under explicit boundary conditions, and that resolving "
        f"the observational–mechanistic tension in CUE is required before unconditional global write-downs."
    )
    add_para(doc, abstract, first_line=False)

    add_heading_custom(doc, "Main text")

    p1 = (
        "Losses of soil carbon under reactive nitrogen have been framed either as carbonate chemistry or "
        "as organic-matter ecology, rarely both. Huang et al.1 quantified global SIC vulnerability to "
        "N-associated acidification, projecting multi-petagram carbonate losses concentrated in South and "
        "East Asia. Separately, microbial CUE has emerged as a first-order correlate of SOC storage: "
        "Tao et al.2 showed that CUE can dominate spatial variation in SOC relative to plant inputs, "
        "decomposition and vertical transport. Fungal versus bacterial dominance further structures "
        "decomposition channels3,4. What remains missing is an integrative attribution that places "
        "chemical SIC dissolution and microbial SOC change under one N-driven ΔpH field, on the land "
        "where acidification actually occurs."
    )
    add_para(doc, p1)

    p2 = (
        f"Analogous to the two contrasting CUE–SOC pathways distinguished by Tao et al.2, we distinguish "
        f"two acidification pathways that jointly define a dual hit (Fig. 1a,b). Path 1 is abiotic: "
        f"H⁺–carbonate equilibria dissolve the SIC pool, yielding ΔSIC<0. Path 2 is biotic: a mechanistic "
        f"prior in which CUE rises toward neutrality5 implies that acidification lowers CUE and, through "
        f"a CUE→SOC elasticity ε, lowers SOC. Unlike Tao’s pathways—which compete to sign the CUE–SOC "
        f"correlation—our two paths are concurrent losses when ΔpH<0. An explicit tension remains: "
        f"cropland spatial pH–CUE slopes are negative even after MAT/MAP/SOC controls (partial ≈ −0.016 "
        f"per pH), opposite the Malik prior used for projection (Fig. 1c; Extended Data Table 1). We "
        f"therefore treat spatial slopes as diagnostics and report slope×ε sensitivity as first-class "
        f"uncertainty. On the locked headline mask under SSP5-8.5, chemical topsoil SIC loss is "
        f"{chem:.2f} Pg and microbial-path SOC loss is {abs(mic):.2f} Pg (sensitivity "
        f"{abs(mic_hi):.2f}–{abs(mic_lo):.1f} Pg), with dual-hit subsets carrying {dual_chem:.2f} and "
        f"{abs(dual_mic):.2f} Pg respectively (Fig. 1d)."
    )
    add_para(doc, p2)

    p3 = (
        "To evaluate whether acidification–microbe diagnostics are coherent before scaling, we examine "
        "cropland relationships in the style of Tao’s meta-analysis and global CUE–SOC regressions "
        "(Fig. 2). Present CUE declines with pH on cropland (raw and partial slopes ≈ −0.016 per pH; "
        "Fig. 2a), and fungal proportion likewise declines with pH (partial ≈ −0.014 per pH; Fig. 2b). "
        "On headline cells, more negative ΔpH maps to more negative microbial ΔSOC under the prior "
        "transfer (cell-level r ≈ 0.79; Fig. 2c)—a built-in consequence of ΔCUE = slope×ΔpH and "
        "ΔSOC/SOC = ε×(ΔCUE/CUE), shown as a diagnostic rather than independent proof. Climate-banded "
        "mean CUE–pH curves preserve the negative spatial pattern across tropical to boreal belts "
        "(Fig. 2d), reinforcing that the observational–mechanistic sign conflict is not an artefact of "
        "a single biome."
    )
    add_para(doc, p3)

    p4 = (
        f"Global patterns of the dual hit were mapped on cropland∩acidifying cells and summarized by "
        f"climate band (Fig. 3), following Tao’s multi-panel map-plus-boxplot layout. ΔpH is most "
        f"negative on temperate and subtropical cropland belts of South and East Asia and parts of "
        f"Africa (Fig. 3a). Chemical SIC loss concentrates where carbonates and N loads coincide "
        f"(Fig. 3b), whereas microbial SOC loss is broader across humid croplands with higher baseline "
        f"SOC (Fig. 3c). Dual-hit intensity—cells with concurrent chemical SIC loss and microbial SOC "
        f"loss—covers {dual_a:.1f} Mkm² and is geographically coherent in India and parts of North China "
        f"(Fig. 3d). Climate-band boxplots show that temperate/subtropical croplands carry the heaviest "
        f"chemical-loss tails, while microbial-loss intensity on dual-hit land varies strongly across bands."
    )
    add_para(doc, p4)

    si585 = NUM["by_SSP"]["585"]["SI_contrast"]
    p5 = (
        f"We next ask which path and which assumptions dominate the headline totals, echoing Tao’s "
        f"relative-importance and sensitivity analyses (Fig. 4). Across SSPs, microbial-path ΔSOC on "
        f"the headline mask ranges from −1.47 to −2.05 Pg, always larger in magnitude than concurrent "
        f"topsoil chemical SIC loss (0.60–0.89 Pg), with microbial sensitivity whiskers spanning roughly "
        f"a factor of ten (Fig. 4a). A 3×3 slope×ε grid for SSP5-8.5 shows headline microbial ΔSOC from "
        f"−0.51 Pg (slope 0.015, ε=0.5) to −5.09 Pg (slope 0.05, ε=1.5), with the mid prior at −2.05 Pg "
        f"(Fig. 4b and Extended Data Table 2). Mask choice is load-bearing: transferring the same prior "
        f"over all land flips the microbial total strongly positive (+{si585['all_land_microbial_dSOC_Pg']:.1f} Pg) "
        f"because Huang’s intercept produces widespread ΔpH>0; acidifying land alone yields "
        f"{si585['acid_only_microbial_dSOC_Pg']:.1f} Pg, and the cropland∩acidifying headline "
        f"{mic:.2f} Pg (Fig. 4c). On dual-hit land, microbial SOC accounts for ~65% and chemical SIC "
        f"~35% of the combined {(abs(dual_mic)+dual_chem):.2f} Pg topsoil path total (Fig. 4d)—a partition "
        f"of concurrent pathways, not a claim that one process “explains” the other."
    )
    add_para(doc, p5)

    p6 = (
        f"Regional aggregation identifies India as the dominant dual-hit hotspot "
        f"(~{abs(india['microbial_dSOC_Pg']):.2f} Pg microbial and ~{india['chemical_SIC_loss_0_30_Pg']:.2f} Pg "
        f"chemical topsoil), with North China and Europe more chemically weighted and Southeast Asia more "
        f"microbially weighted (Fig. 5a). Fungal proportion is projected to rise under acidification on "
        f"headline cells (positive Δfung where ΔpH<0; Fig. 5b), consistent with the negative spatial "
        f"pH–fungi slope, but fungal change is not converted into a separate headline Pg. Continental "
        f"distributions of cell-level microbial ΔSOC on dual-hit land are negative across continents "
        f"(Fig. 5c). Four boundary conditions close the argument (Fig. 5d): (i) the crop∩acidifying mask; "
        f"(ii) the Malik prior versus opposite-sign spatial OLS; (iii) necromass unresolved under Fu et al.6; "
        f"(iv) parent ΔMAOC/ΔPOC (~{H['parent_dMAOC_Pg']:.1f}/{H['parent_dPOC_Pg']:.1f} Pg on the headline "
        f"mask) remain climate-mixed and are not explained by N-driven ΔCUE alone (Extended Data Fig. 6; "
        f"Spearman |ρ|≲0.2)."
    )
    add_para(doc, p6)

    p7 = (
        "Together, chemical SIC chemistry and microbial transfer functions identify a coherent dual-hit "
        "geography on acidifying croplands. The claim is a framework with named boundary conditions, not "
        "an unconditional global carbon write-down. Resolving the observational–mechanistic CUE tension—"
        "with paired time series, manipulation meta-analyses, and point-level CUE–fraction calibration—"
        "would convert the present sensitivity envelope into a falsifiable attribution."
    )
    add_para(doc, p7)

    add_heading_custom(doc, "Methods")
    methods = [
        (
            "Data. Parent 10′ ensemble (read-only companion project): present pH/SOC (0–30 cm), MAOC/POC, "
            "Huang-style ΔpH = −0.06×Nin + 0.11 and chemical N_loss_* for SSP1-2.6–5-8.5, ISIMIP IMAGE crop "
            "fraction. Microbial layers: Tao et al.2 CUE (~94% land match); Yu et al.3,4 fungal proportion "
            "(~99.8% match). Patoine et al.7 MBC points reserved for calibration. Fu et al.6 necromass "
            "supplementary materials were inaccessible this round and the path is left unresolved."
        ),
        (
            "Headline mask. Cropland fr>0.01 ∩ ΔpH<0. Dual hit: headline ∩ microbial ΔSOC<0 ∩ SIC loss>0."
        ),
        (
            "Transfer functions. Mechanistic prior: ΔCUE = slope×ΔpH with slope ∈ {0.015, 0.03, 0.05} "
            "(Malik direction5). ΔSOC/SOC = ε×(ΔCUE/CUE) with mid ε = MAT-partial dlnSOC/dlnCUE ≈ 1.005 "
            "and sens ε ∈ {0.5, mid, 1.5}. Spatial pH–CUE/fungi slopes (OLS, multivariate partial, "
            "HistGradientBoosting partial dependence) are diagnostics only (Extended Data Table 1). "
            "Chemical loss = −parent N_loss (not re-modelled). Δfung = spatial fungal–pH slope × ΔpH for "
            "maps only."
        ),
        (
            "Uncertainty. Microbial: slope×ε grid. Chemical: parent ensemble. Reported separately. Not a "
            "joint N×climate Earth-system simulation."
        ),
        (
            "Climate bands. Cell latitudinal bands Tropical / Subtropical / Temperate / Boreal used for "
            "Tao-style boxplots beside maps."
        ),
    ]
    for m in methods:
        add_para(doc, m)

    add_heading_custom(doc, "Data availability")
    add_para(
        doc,
        "Aligned layers, locked numbers (out/numbers_v03.json), figures (figs/v05_tao_style/) and tables "
        "(tables/) are archived in the project workspace /workspace/soil_microbe. Parent SOC–SIC ensemble "
        "is reused read-only. Public sources: Tao CUE Zenodo 10.5281/zenodo.7676632; Yu fungal maps "
        "10.6084/m9.figshare.19556419; companion Huang-formula ΔpH fields from the parent project.",
        first_line=False,
    )

    add_heading_custom(doc, "Code availability")
    add_para(
        doc,
        "Analysis and figure scripts are in /workspace/soil_microbe/scripts/ (including "
        "07_v05_tao_style_figures.py and 08_build_word_v05.py).",
        first_line=False,
    )

    # References — VERIFIED from stub
    add_heading_custom(doc, "References")
    refs = [
        "1. Huang, Y. et al. Size, distribution, and vulnerability of the global soil inorganic carbon. Science 384, 233–239 (2024). https://doi.org/10.1126/science.adi7918",
        "2. Tao, F. et al. Microbial carbon use efficiency promotes global soil carbon storage. Nature 618, 981–985 (2023). https://doi.org/10.1038/s41586-023-06042-3",
        "3. Yu, K. et al. The biogeography of relative abundance of soil fungi versus bacteria in surface topsoil. Earth Syst. Sci. Data 14, 4339–4359 (2022). https://doi.org/10.5194/essd-14-4339-2022",
        "4. Yu, K. A global map of relative abundance of soil fungi and bacteria in top surface soil. figshare (2022). https://doi.org/10.6084/m9.figshare.19556419",
        "5. Malik, A. A. et al. Land use driven change in soil pH affects microbial carbon cycling processes. Nat. Commun. 9, 3591 (2018). https://doi.org/10.1038/s41467-018-05980-1",
        "6. Fu, H. et al. Fungal necromass carbon dominates global soil organic carbon storage. Glob. Change Biol. 31, e70413 (2025). https://doi.org/10.1111/gcb.70413",
        "7. Patoine, G. et al. Drivers and trends of global soil microbial carbon over two decades. Nat. Commun. 13, 4747 (2022). https://doi.org/10.1038/s41467-022-31833-z  [article number confirm on proof]",
        "8. Georgiou, K. et al. Global stocks and capacity of mineral-associated soil organic carbon. Nat. Commun. 13, 3797 (2022). https://doi.org/10.1038/s41467-022-31540-9",
        "9. Bahram, M. et al. Structure and function of the global topsoil microbiome. Nature 560, 233–237 (2018). https://doi.org/10.1038/s41586-018-0386-6",
        "10. Delgado-Baquerizo, M. et al. A global atlas of the dominant bacteria found in soil. Science 359, 320–325 (2018). https://doi.org/10.1126/science.aap9516",
        "11. Tao, F. et al. Global maps of soil microbial carbon use efficiency. Zenodo (2023). https://doi.org/10.5281/zenodo.7676632",
        "12. Patoine, G. et al. Data and code for global soil microbial carbon. Zenodo (2022). https://doi.org/10.5281/zenodo.6645922",
    ]
    for r in refs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.left_indent = Cm(0.5)
        p.paragraph_format.first_line_indent = Cm(-0.5)
        run = p.add_run(r)
        set_run_font(run, size=9)

    note = doc.add_paragraph()
    note.paragraph_format.space_before = Pt(8)
    note.paragraph_format.first_line_indent = Cm(0)
    nr = note.add_run(
        "All core DOIs above were verified in-project (2026-11-03 Asia/Shanghai; see references_stub.md). "
        "Patoine page/article number marked for proof confirmation."
    )
    set_run_font(nr, size=8, italic=True)

    # Figure legends + embedded previews
    add_heading_custom(doc, "Figure legends")
    add_para(
        doc,
        "High-resolution PDFs accompany the previews below under figs/v05_tao_style/. "
        "Panel labels are a/b/c… only (no in-panel subplot titles).",
        first_line=False,
        size=9,
        italic=True,
    )

    captions = [
        (
            "Fig1_dual_pathways.png",
            "Fig. 1 | Two concurrent pathways of nitrogen-driven acidification (dual hit). a, Path 1 (chemical): "
            "N-driven ΔpH dissolves the SIC pool. b, Path 2 (microbial): a Malik-direction CUE–pH prior implies "
            "CUE declines under acidification and transfers to SOC via elasticity ε. c, Tension between the "
            "mechanistic prior (positive CUE–pH) and cropland spatial partial slope (negative); projections use "
            "the prior; spatial slopes are diagnostic. d, Locked headline path totals under SSP5-8.5 on "
            "cropland∩acidifying land (Pg C, loss>0), with microbial sensitivity whisker.",
        ),
        (
            "Fig2_diagnostics.png",
            "Fig. 2 | Diagnostic relationships on cropland and headline cells. a, Present pH–CUE hexbin density "
            "on cropland with raw and covariate-adjusted partial slopes. b, Present pH–fungal proportion. "
            "c, ΔpH versus microbial ΔSOC on headline cells under the prior transfer. d, Climate-banded mean "
            "CUE versus pH. Statistics as annotated; no subplot titles.",
        ),
        (
            "Fig3_global_maps_climate.png",
            "Fig. 3 | Global dual-hit patterns and climate-band summaries. a–d, Maps on the headline mask "
            "(cropland∩ΔpH<0) of ΔpH (a), chemical SIC loss 0–30 cm (b), microbial SOC loss (c), and dual-hit "
            "intensity (d), each with horizontal boxplots by Tropical, Subtropical, Temperate and Boreal bands. "
            "Grey = outside mask.",
        ),
        (
            "Fig4_importance_sensitivity.png",
            "Fig. 4 | Relative path importance and sensitivity. a, Microbial ΔSOC and chemical SIC loss across "
            "SSPs on the headline mask (microbial whiskers = slope×ε envelope). b, SSP5-8.5 slope×ε heatmap of "
            "headline microbial ΔSOC (Pg). c, Mask contrast for microbial ΔSOC (all land, crop only, acid only, "
            "headline). d, Partition of dual-hit topsoil path total into microbial SOC versus chemical SIC.",
        ),
        (
            "Fig5_hotspots_boundaries.png",
            "Fig. 5 | Hotspots, fungal heterogeneity and boundary conditions. a, Regional dual-hit contributions "
            "(India, North China, Europe, US Midwest, Southeast Asia). b, Map of Δ fungal proportion on the "
            "headline mask. c, Continental distributions of cell-level microbial ΔSOC on dual-hit land. "
            "d, Load-bearing boundary conditions: mask; prior versus spatial OLS; unresolved necromass; "
            "unexplained MAOC/POC.",
        ),
    ]
    for fn, cap in captions:
        add_figure(doc, fn, cap, width_in=6.2)

    add_heading_custom(doc, "Extended Data (pointers)")
    add_para(
        doc,
        "Extended Data Figs. 1–7 and Tables 1–2 are provided in the Supplementary Information Word file "
        "(DualHit_SI_v05.docx) with figure files under figs/v05_tao_style/ and tables under tables/.",
        first_line=False,
        size=10,
    )

    path = OUT / "DualHit_MainText_v05.docx"
    doc.save(path)
    # word count approx
    text = "\n".join([p.text for p in doc.paragraphs])
    words = len(text.split())
    return path, words, len(text)


def add_table_from_csv_md(doc, title, rows, headers):
    add_heading_custom(doc, title, level=2)
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    hdr = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = h
        for p in hdr[i].paragraphs:
            for r in p.runs:
                set_run_font(r, size=8, bold=True)
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            table.rows[ri + 1].cells[ci].text = str(val)
            for p in table.rows[ri + 1].cells[ci].paragraphs:
                for r in p.runs:
                    set_run_font(r, size=8)
    doc.add_paragraph()


def build_si():
    doc = setup_doc()

    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tr = t.add_run("Supplementary Information")
    set_run_font(tr, size=14, bold=True)

    st = doc.add_paragraph()
    st.alignment = WD_ALIGN_PARAGRAPH.CENTER
    st.paragraph_format.space_after = Pt(12)
    sr = st.add_run(
        "Nitrogen acidification imposes a dual hit on cropland soil carbon\n"
        "Draft v05 · Numbers locked to out/numbers_v03.json · 2026-11-03 (Asia/Shanghai)"
    )
    set_run_font(sr, size=10, italic=True)

    add_heading_custom(doc, "Supplementary Methods")

    add_heading_custom(doc, "S1. Parent data and grid", level=2)
    add_para(
        doc,
        "All chemical ΔpH and SIC-loss fields are reused from the companion 10′ ensemble without "
        "re-fitting SOC or SIC models. Present soil pH and SOC stocks (0–30 cm), MAOC and POC stocks, "
        "Huang-style ΔpH = −0.06×Nin + 0.11, and chemical N_loss layers for SSP1-2.6, SSP2-4.5, "
        "SSP3-7.0 and SSP5-8.5 are read from the parent project. Cropland extent uses ISIMIP IMAGE crop "
        "fraction; headline cells require fr>0.01. Cell areas and climate-band labels follow parent "
        "geometry metadata. Chemical SIC loss reported here equals −N_loss (positive = loss).",
    )

    add_heading_custom(doc, "S2. Microbial layers and alignment", level=2)
    add_para(
        doc,
        "Tao et al. (2023) CUE rasters (Zenodo 10.5281/zenodo.7676632) were resampled/aligned to the "
        "parent 10′ land mask (~94% land match). Yu et al. (2022) fungal relative-abundance / proportion "
        "layers (figshare 10.6084/m9.figshare.19556419; ESSD companion) were similarly aligned "
        "(~99.8% match). Patoine et al. (2022) MBC products are retained as point/calibration references "
        "and are not used to retrain a global microbial biomass map in this draft. No new SOC/SIC "
        "emulator was trained.",
    )

    add_heading_custom(doc, "S3. Headline and dual-hit masks", level=2)
    add_para(
        doc,
        "Headline mask = cropland (fr>0.01) ∩ acidifying (ΔpH<0). Dual-hit mask = headline ∩ "
        "(microbial ΔSOC<0) ∩ (chemical SIC loss>0). All Abstract/headline Pg totals use the headline "
        "mask under SSP5-8.5 unless stated. All-land and cropland-only contrasts are sensitivity/"
        "Extended Data only: Huang’s positive intercept produces widespread ΔpH>0, which can flip the "
        "sign of the microbial transfer when alkalinizing cells are included.",
    )

    add_heading_custom(doc, "S4. Transfer functions", level=2)
    add_para(
        doc,
        "Mechanistic prior (Malik direction): ΔCUE = slope × ΔpH with slope ∈ {0.015, 0.03, 0.05} "
        "CUE units per pH (mid = 0.03). SOC response: ΔSOC/SOC = ε × (ΔCUE/CUE), with mid ε equal to the "
        "MAT-partial dlnSOC/dlnCUE on the aligned grid (≈1.005) and sensitivity ε ∈ {0.5, mid, 1.5}. "
        "Fungal change maps use Δfung = spatial fungal–pH OLS slope × ΔpH; fungal change is not "
        "converted into an additional headline Pg (no invented fungi→SOC elasticity). Chemical path "
        "uses parent N_loss only.",
    )

    add_heading_custom(doc, "S5. Spatial diagnostics (not used for headline Pg)", level=2)
    add_para(
        doc,
        "On cropland cells we estimate raw OLS and multivariate partial slopes of CUE and fungal "
        "proportion versus pH, controlling MAT, log MAP and log SOC (Extended Data Table 1). "
        "HistGradientBoosting partial-dependence curves provide a nonlinear check (Extended Data "
        "Fig. 5). Cropland partial pH–CUE ≈ −0.016 per pH remains opposite in sign to the Malik prior; "
        "methods rule: observational slopes are diagnostic only; projection uses the mechanistic prior "
        "plus the slope×ε sensitivity grid.",
    )

    add_heading_custom(doc, "S6. Uncertainty reporting", level=2)
    add_para(
        doc,
        "Microbial uncertainty is the 3×3 slope×ε envelope (Extended Data Table 2). Chemical uncertainty "
        "follows the parent ensemble and is not merged into a single joint posterior. This study is not "
        "a coupled N×climate Earth-system simulation; climate-mixed parent ΔMAOC/ΔPOC are shown only "
        "associatively (Extended Data Fig. 6).",
    )

    add_heading_custom(doc, "S7. Necromass path (unresolved)", level=2)
    add_para(
        doc,
        "Fu et al. (2025, GCB e70413) report spatial associations in which lower pH coincides with "
        "higher fungal/bacterial necromass carbon contributions—opposite a simple “acidification → "
        "necromass loss” narrative. Supplementary tables/rasters were not obtainable this round. "
        "No necromass Pg is invented; the path is explicitly open (Extended Data Fig. 7).",
    )

    add_heading_custom(doc, "S8. MAOC versus POC", level=2)
    add_para(
        doc,
        f"On the SSP5-8.5 headline mask, parent ensemble ΔMAOC ≈ {H['parent_dMAOC_Pg']:.2f} Pg and "
        f"ΔPOC ≈ {H['parent_dPOC_Pg']:.2f} Pg. Spearman correlations with N-driven ΔCUE/Δfung have "
        f"|ρ| ≲ 0.2. Parent deltas mix climate and edaphic change; they are not attributed to "
        f"N-acidification alone in this manuscript.",
    )

    # Extended Data figures
    add_heading_custom(doc, "Extended Data / Supplementary Figures")
    ext = [
        ("ExtFig1_present_CUE.png", "Extended Data Fig. 1 | Present CUE (Tao 2023) on the aligned 10′ grid."),
        ("ExtFig2_chem_SIC_cropland.png", "Extended Data Fig. 2 | Chemical SIC loss on cropland (context for headline restriction)."),
        ("ExtFig3_mic_SOC_loss.png", "Extended Data Fig. 3 | Microbial SOC loss on the headline mask."),
        ("ExtFig4_bivariate_dualhit.png", "Extended Data Fig. 4 | Bivariate chemical × microbial loss quadrants on cropland."),
        ("ExtFig5_partial_responses.png", "Extended Data Fig. 5 | HGB partial-response curves for CUE and fungal proportion versus pH."),
        ("ExtFig6_MAOC_POC.png", "Extended Data Fig. 6 | Parent ΔMAOC/ΔPOC versus N-driven ΔCUE (associative only)."),
        ("ExtFig7_necromass_gap.png", "Extended Data Fig. 7 | Necromass path left open (Fu 2025 opposite-sign literature; no raster/Pg)."),
    ]
    for fn, cap in ext:
        add_figure(doc, fn, cap, width_in=5.8)

    # Tables
    add_heading_custom(doc, "Extended Data Tables")
    add_table_from_csv_md(
        doc,
        "Extended Data Table 1 | Spatial pH responses (cropland)",
        rows=[
            ["CUE", "274258", "-0.0165", "-0.0161", "0.00016", "-0.192", "0.318", "-0.0022"],
            ["fungal_proportion", "276500", "-0.0139", "-0.0141", "0.00007", "-0.343", "0.420", "0.0002"],
        ],
        headers=["Response", "n", "Raw OLS /pH", "Partial /pH", "SE", "partial r", "R² full", "HGB local"],
    )
    add_para(
        doc,
        "Covariates in multivariate model: MAT, log MAP, log SOC. Diagnostic only; projection uses Malik prior. "
        "Source: tables/ExtData_Table1_partial_slopes.csv.",
        first_line=False,
        size=8,
        italic=True,
    )

    sens_rows = []
    for key, block in NUM["by_SSP"]["585"]["sensitivity_grid"].items():
        sens_rows.append(
            [
                f"{block['slope']:g}",
                f"{block['eps']:.4f}",
                f"{block['headline_microbial_dSOC_Pg']:.3f}",
                f"{block['all_land_microbial_dSOC_Pg']:.2f}",
                f"{block['acid_only_microbial_dSOC_Pg']:.3f}",
            ]
        )
    add_table_from_csv_md(
        doc,
        "Extended Data Table 2 | Slope × ε sensitivity (SSP5-8.5)",
        rows=sens_rows,
        headers=["Slope (CUE/pH)", "ε", "Headline mic. ΔSOC (Pg)", "All-land (Pg)", "Acid-only (Pg)"],
    )
    add_para(
        doc,
        "Mid prior (slope=0.03, ε≈1.005) = −2.046 Pg on headline. Source: tables/ExtData_Table2_sensitivity_grid.csv "
        "and out/numbers_v03.json.",
        first_line=False,
        size=8,
        italic=True,
    )

    add_heading_custom(doc, "Supplementary Notes")
    add_para(
        doc,
        "Note S1 — Observational versus mechanistic CUE. The negative spatial pH–CUE association persists "
        "after covariates and within cropland. We interpret it as an equilibrium/confounded pattern and "
        "do not use it as the acidification transfer function.",
        first_line=False,
    )
    add_para(
        doc,
        "Note S2 — Mask dependence. Reporting all-land microbial ΔSOC without restricting to ΔpH<0 "
        "produces a large positive total under the same Malik-direction prior because alkalinizing cells "
        "dominate. Headline claims therefore always state the cropland∩acidifying mask.",
        first_line=False,
    )
    add_para(
        doc,
        "Note S3 — No invented numbers. Necromass Pg, fungi→SOC elasticity, and N-only MAOC/POC "
        "attribution are withheld pending data/identification.",
        first_line=False,
    )

    add_heading_custom(doc, "Supplementary References")
    for r in [
        "Huang, Y. et al. Science 384, 233–239 (2024). https://doi.org/10.1126/science.adi7918",
        "Tao, F. et al. Nature 618, 981–985 (2023). https://doi.org/10.1038/s41586-023-06042-3",
        "Yu, K. et al. Earth Syst. Sci. Data 14, 4339–4359 (2022). https://doi.org/10.5194/essd-14-4339-2022",
        "Malik, A. A. et al. Nat. Commun. 9, 3591 (2018). https://doi.org/10.1038/s41467-018-05980-1",
        "Fu, H. et al. Glob. Change Biol. 31, e70413 (2025). https://doi.org/10.1111/gcb.70413",
        "Patoine, G. et al. Nat. Commun. (2022). https://doi.org/10.1038/s41467-022-31833-z",
        "Georgiou, K. et al. Nat. Commun. 13, 3797 (2022). https://doi.org/10.1038/s41467-022-31540-9",
    ]:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.first_line_indent = Cm(0)
        run = p.add_run(r)
        set_run_font(run, size=9)

    path = OUT / "DualHit_SI_v05.docx"
    doc.save(path)
    text = "\n".join([p.text for p in doc.paragraphs])
    words = len(text.split())
    return path, words, len(text)


def main():
    main_path, main_w, main_c = build_main()
    si_path, si_w, si_c = build_si()
    summary = {
        "main": {"path": str(main_path), "words": main_w, "chars": main_c},
        "si": {"path": str(si_path), "words": si_w, "chars": si_c},
        "outline": str(ROOT / "paper_logic_outline_zh.md"),
        "numbers": "v03 locked",
    }
    (OUT / "word_build_meta_v05.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
