#!/usr/bin/env python3
"""Build DualHit Main Text + SI Word documents (v16).

Starts from the v15 Word files (which already contain native OMML equations
(1)–(14) and the 53-item reference list), replaces figures with the v16
redraws, and updates prose, captions and in-text figure letters to the
polished v16 text and sequential Fig. 3 lettering.
"""
from __future__ import annotations

import json
import re
import shutil
import zipfile
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor, Cm, Inches, Emu
from PIL import Image

ROOT = Path("/workspace/soil_microbe")
FIGS = ROOT / "figs" / "v16_polish"
OUT = ROOT / "manuscript"
PREV = OUT / "_preview_png"
PREV.mkdir(exist_ok=True)

# Import typography helpers from the v15 builder without executing main()
import importlib.util
spec = importlib.util.spec_from_file_location(
    "word_v15_lib", ROOT / "scripts" / "31_build_word_v15.py"
)
mod = importlib.util.module_from_spec(spec)
# Prevent main() by temporarily renaming __name__ handling — the module
# only runs main under __name__ == '__main__', so import is safe.
spec.loader.exec_module(mod)
add_rich = mod.add_rich
set_run_font = mod.set_run_font
shrink_png = mod.shrink_png


# ---------------------------------------------------------------------------
# Fig. 3 letter map (old -> new after moving tension block to the top)
# old a,e,f  => new a,b,c
# old b,c,d  => new d,e,f
# ---------------------------------------------------------------------------
FIG3_MAP = {"a": "a", "b": "d", "c": "e", "d": "f", "e": "b", "f": "c"}


def remap_fig3(text: str) -> str:
    def _one(m):
        prefix, letters = m.group(1), m.group(2)
        mapped = []
        for part in re.split(r"(,\s*)", letters):
            if part.startswith(","):
                mapped.append(part)
            else:
                mapped.append("".join(FIG3_MAP.get(ch, ch) for ch in part))
        return prefix + "".join(mapped)

    return re.sub(r"(Fig(?:ure)?\.?\s*3)([a-f](?:,\s*[a-f])*)", _one, text)


PHRASES = [
    ("Headline numbers locked to the archived ledger", "Polished submission draft"),
    ("Draft v15", "Draft v16"),
    ("locked outputs", "inherited ensemble products"),
    ("the locked mid-prior integral", "the mid-prior microbial integral"),
    ("the locked mid-prior ledger", "the mid-prior ledger"),
    ("locked mid-prior ledger", "mid-prior ledger"),
    ("locked mid-prior", "mid-prior"),
    ("locked mid prior", "mid prior"),
    ("the locked ledger", "the quantitative ledger"),
    ("locked ledger", "quantitative ledger"),
    ("the locked dual-hit ledger used throughout this draft will be archived with the public code and data package, including the standard filenames",
     "the 10\u2032 dual-hit integrals, maps and observational diagnostics will be archived with the public code and data package, including the standard filenames"),
    ("Parent 10\u2032 ensemble fields and the locked dual-hit ledger used throughout this draft",
     "The 10\u2032 acidification-ensemble fields of Huang et al. and the dual-hit integrals"),
    ("diagnostic linear rescaling of the locked mid-prior integral",
     "first-order spatial substitution of the mid-prior microbial integral"),
    ("Diagnostic linear rescaling of the locked mid-prior integral",
     "First-order spatial substitution of the mid-prior microbial integral"),
    ("Linear rescaling of the locked mid-prior microbial integral",
     "First-order spatial substitution of the mid-prior microbial integral"),
    ("a linearly rescaled topsoil microbial total",
     "a first-order spatially substituted topsoil microbial total"),
    ("a linear substitution of the site slope",
     "a first-order spatial substitution of the site slope"),
    ("A linear counterfactual that replaces the Malik mid prior with the Tao site slope rescales the locked \u22122.05 Pg integral",
     "A first-order spatial substitution that replaces the Malik mid prior with the Tao site slope reverses the mid-prior \u22122.05 Pg integral"),
    ("the parent nitrogen-acidification ensemble",
     "the baseline nitrogen-acidification ensemble of Huang et al."),
    ("in the parent ensemble", "in the baseline ensemble of Huang et al."),
    ("from the parent ensemble", "from the baseline ensemble of Huang et al."),
    ("the parent ensemble", "the baseline ensemble of Huang et al."),
    ("parent ensemble", "baseline ensemble of Huang et al."),
    ("parent-ensemble", "baseline-ensemble"),
    ("parent convention", "baseline convention"),
    ("parent 10\u2032", "baseline 10\u2032"),
    ("Parent 10\u2032", "Baseline 10\u2032"),
    ("parent 10'", "baseline 10'"),
    ("10\u2032 parent pH", "10\u2032 baseline pH"),
    ("Parent \u0394 MAOC", "Baseline-ensemble \u0394MAOC"),
    ("Parent \u0394 POC", "Baseline-ensemble \u0394POC"),
    ("Parent \u0394MAOC", "Baseline-ensemble \u0394MAOC"),
    ("Parent \u0394POC", "Baseline-ensemble \u0394POC"),
    ("parent \u0394 MAOC", "baseline-ensemble \u0394MAOC"),
    ("parent \u0394 POC", "baseline-ensemble \u0394POC"),
    ("parent \u0394MAOC", "baseline-ensemble \u0394MAOC"),
    ("parent \u0394POC", "baseline-ensemble \u0394POC"),
    ("parent \u0394 CUE", "nitrogen-driven \u0394CUE"),
    ("parent N_{in}", "N_in"),
    ("parent \u0394pH", "nitrogen-driven \u0394pH"),
    ("the locked colours", "the same representative colours"),
    ("the locked India", "the same India"),
    ("locked India (terracotta)", "India (terracotta)"),
    ("colours are locked across", "colours are held fixed across"),
    ("India and China colours are locked across", "India and China colours are held fixed across"),
    ("(\u22120.58 / 0.45 Pg)", "(0.58 / 0.45 Pg, both as positive losses)"),
    ("\u22120.58 / 0.45 Pg", "0.58 / 0.45 Pg, both as positive losses"),
    ("cue_meta.mat contributes", "the Tao meta-analysis dataset contributes"),
    ("Tao cue_meta.mat contributes", "The Tao meta-analysis dataset contributes"),
    "PLACEHOLDER",
]

# drop the placeholder
PHRASES = [p for p in PHRASES if p != "PLACEHOLDER"]


def polish_text(s: str) -> str:
    s = remap_fig3(s)
    for a, b in PHRASES:
        s = s.replace(a, b)
    return s


# Full paragraph replacements (plain text as stored by python-docx / paragraph.text)
# Citations in NEW text use {n} markup and are written with superscripts.
ABSTRACT = (
    "Reactive nitrogen inputs acidify cropland soils and dissolve soil inorganic carbon (SIC). "
    "The same proton load also perturbs microbial carbon-use efficiency (CUE) and, consequently, "
    "the soil organic carbon (SOC) stock that microbial physiology helps to stabilize. Yet these "
    "inorganic and organic carbon pathways are almost always evaluated in isolation. Here, we "
    "integrate 174,092 quality-controlled WoSIS soil profiles, 295 Tao CUE meta-analysis sites "
    "(264 with paired pH), 3,224 Yu fungal-proportion sites, and 762 Patoine microbial-biomass "
    "sites with a global nitrogen-driven \u0394pH field and its associated SIC-loss ensemble on a "
    "common 10\u2032 grid to quantify a dual hit across acidifying croplands (cropland fraction > 0.01 "
    "and \u0394pH < 0). Under SSP5-8.5, acidifying croplands experience a topsoil (0\u201330 cm) SIC loss "
    "of 0.89 Pg C (6.06 Pg C integrated to 200 cm) alongside a microbial SOC change of \u22122.05 Pg C "
    "(slope \u00d7 elasticity sensitivity envelope: \u22125.09 to \u22120.51 Pg C). Regions experiencing "
    "simultaneous inorganic and organic losses cover ~14 Mkm\u00b2 (13.93 Mkm\u00b2). National aggregation "
    "on dual-hit grid cells ranks India first (0.544 Pg C microbial and 0.300 Pg C chemical topsoil "
    "loss) and China second (0.110 Pg C and 0.142 Pg C), a ranking that holds consistently from "
    "SSP1-2.6 to SSP5-8.5. Notably, spatial, intensity-stratified, and regional dual-hit grid "
    "pH\u2013CUE slopes are consistently negative (Tao meta-analysis: \u22120.082 pH\u207b\u00b9), opposing the "
    "physiological perturbation prior (+0.03 pH\u207b\u00b9) in which acidification depresses CUE. "
    "Leave-one-covariate partial regressions remain negative, and a first-order spatial substitution "
    "of the empirical site slope reverses the microbial integral to +5.57 Pg C under the same "
    "\u0394pH field, pinpointing the space-for-time vs. experimental perturbation slope as the primary "
    "observational priority for coupled soil-carbon projections."
)

INTRO1 = (
    "Soils store more carbon than the atmosphere and terrestrial vegetation combined and dominate "
    "the uncertainty of the contemporary land carbon sink{1,2,3}. Twelve millennia of agricultural "
    "expansion have already incurred a substantial soil organic carbon (SOC) debt, placing modern "
    "cropland management under dual pressure to halt ongoing losses and rebuild depleted stocks{4,5}. "
    "At the same time, industrial fertilizer synthesis and application have massively perturbed the "
    "terrestrial nitrogen cycle{6,7}, driving widespread soil acidification across major agricultural "
    "regions{8,9}. The protons generated by nitrification and nitrogen uptake do not act on a single "
    "soil carbon reservoir."
)

INTRO2 = (
    "Along the inorganic pathway, acidification directly attacks carbonate equilibria. Pedogenic "
    "carbonates sequester carbon over millennial timescales in arid and semi-arid landscapes{10,11}, "
    "but dissolve when soil pH declines: aqueous CO\u2082 supplies carbonic acid, and solid CaCO\u2083 "
    "consumes protons to release bicarbonate and calcium{12,13}. Field resurveys and national "
    "inventories have already documented multi-petagram losses of soil inorganic carbon (SIC) under "
    "intensive fertilization, particularly in Chinese croplands and across continental drylands{14,15}. "
    "Globally, climatic water balance organizes a sharp soil pH threshold near neutrality, confining "
    "major carbonate stocks to sub-humid and arid domains{16,17}. Building on this constraint, Huang "
    "et al.{18} quantified the global SIC stock and its vulnerability to nitrogen-induced acidification, "
    "demonstrating multi-petagram topsoil carbonate losses concentrated in South and East Asia."
)

DISC1 = (
    "Huang and colleagues placed inorganic carbon in the same policy conversation long occupied by "
    "SOC, through country rankings and vulnerability budgets{18}. The dual-hit framing answers the "
    "complementary quantitative question. On acidifying cropland, a mechanistically signed microbial "
    "path adds a concurrent topsoil SOC term (\u22122.05 Pg) beside chemical SIC loss (0.89 Pg at "
    "0\u201330 cm; 6.06 Pg to 200 cm). The two terms are not substitutes: one is a carbonate dissolution "
    "integral inherited from the baseline nitrogen-acidification ensemble of Huang et al., the other "
    "is a CUE-mediated stock change applied in the 0\u201330 cm layer. Because microbial SOC change is "
    "evaluated strictly in that topsoil layer, \u22122.05 Pg is a topsoil-only bound; deep SOC turnover "
    "is buffered by slower microbial cycling and radiocarbon age constraints{41,42,43}. National "
    "dual-hit totals place India first and China second across SSPs (Fig. 4a,d), a geography that "
    "coincides with intense fertilizer use and with previously reported acidification and SIC "
    "loss{8,14,18}. The surface partition and the deeper chemical ledger must therefore be reported "
    "together (Fig. 4b)."
)

DISC2 = (
    "The signed transfer itself is a result, not a hidden premise. Present-day site, "
    "intensity-stratified and dual-hit-grid pH\u2013CUE associations are negative across climate bands "
    "and across India and China (Fig. 5a,b), and leave-one-covariate cropland partials remain "
    "negative (Fig. 3b). That pattern records a space-for-time versus physiological-perturbation "
    "discrepancy. Across global spatial gradients{27}, low-pH soils occur predominantly in cool, "
    "humid or weathered ecosystems where temperature or mineral controls elevate apparent CUE, "
    "producing a negative spatial correlation between pH and CUE. By contrast, Malik et al.{28} "
    "evaluated within-site pH shifts driven by land-use management, capturing the direct "
    "physiological stress of acidification on microbial growth efficiency\u2014the +0.03 pH\u207b\u00b9 prior "
    "used for the headline transfer. Under a space-for-time substitution, acidification therefore "
    "appears to enhance CUE, whereas under a physiological perturbation response it depresses CUE. "
    "The slope \u00d7 elasticity envelope (\u22125.09 to \u22120.51 Pg) and the first-order spatial substitution "
    "(+5.57 Pg diagnostic) quantify that distance under an unchanged \u0394pH field (Fig. 3c,d). The "
    "headline budget remains on the mid prior until paired temporal nitrogen-addition experiments "
    "on calcareous and acidifying croplands replace it; the observational contrast is carried in "
    "the figures and in Table S3 rather than absorbed into a revised headline number."
)

DISC3 = (
    "Mask choice is likewise a result. Under the same prior, alkalinizing cells reverse the "
    "microbial integral, so abstract totals name cropland \u2229 acidifying land (Fig. 3e and Table S1). "
    "Raising the cropland-fraction threshold contracts both paths without reversing signs or the "
    "India\u2013China order (Fig. 5c). Two further caveats bound the transfer. At 10\u2032 resolution "
    "(\u223c18 km at the equator), calcareous and non-calcareous croplands can coexist within the same "
    "grid cell, so carbonate dissolution may buffer local pH in calcareous patches while adjacent "
    "non-calcareous patches acidify rapidly. And because the Tao et al.{27} gridded CUE product was "
    "derived using SOC and climate predictors, the elasticity \u03b5 = \u2202ln SOC/\u2202ln CUE estimated from "
    "spatial residuals of gridded SOC and CUE carries potential circularity\u2014making the broad "
    "sensitivity envelope \u03b5 \u2208 {0.5, 1.005, 1.5} an essential reported bound (Fig. 3d; equation (11)). "
    "Climate-driven SOC and SIC changes remain a separate experiment in the baseline ensemble of "
    "Huang et al.; they are not added into the nitrogen dual-hit ledger{41,42,43}. Models that ingest "
    "these acidification fields can therefore report microbial transfers only under an explicit mask "
    "protocol, and should dual-report chemical and microbial petagrams with path-specific uncertainty. "
    "A dual-hit account does not require inventories to merge the two pools into one number; it "
    "requires them to report both, on a common acidification field, and to state the mask under which "
    "each integral is taken."
)

DISC4 = (
    "Two further paths stay outside that ledger. Baseline-ensemble \u0394MAOC and \u0394POC are climate-mixed "
    "magnitudes and correlate only weakly with nitrogen-driven \u0394CUE, so they are not attributed as "
    "acidification impacts (Fig. S3){35,36,37}. An aligned global necromass raster was not available; "
    "published pH\u2013necromass associations are not converted into a third petagram (Fig. S4){39,40}. "
    "The field measurements that can replace the literature prior are well defined: paired temporal "
    "\u0394pH\u2013CUE\u2013SOC responses on fertilized dual-hit plots, particularly in the Indo-Gangetic and "
    "Deccan belts and on the North China Plain, and multi-year CUE time series under controlled "
    "acidification. Until those series exist, the dual hit is best read as a joint, mask-explicit "
    "account of two concurrent carbon responses to one proton field, with the chemical term taken "
    "from the baseline ensemble of Huang et al. and the microbial term carried at a published "
    "physiological prior and a quantified space-for-time tension."
)

FIG3_CAP = (
    "Fig. 3 | Path weights, prior\u2013observation tension and mask dependence. The figure is organized "
    "in two blocks, lettered sequentially from top-left to bottom-right. Prior\u2013observation tension: "
    "a, CUE\u2013pH slopes with the Malik physiological-perturbation prior (+0.03) as a red dashed line "
    "and diamond, and observational estimates as dark-blue points (Tao meta 95% bootstrap CI; "
    "cropland partial; histogram-gradient-boosting local slope near pH 5.7\u20136.7). b, Leave-one-covariate "
    "cropland partial pH\u2013CUE slopes (intervals \u00b11.96 \u00d7 partial s.e.; n = 274,295 cropland cells) "
    "on the same x-axis and visual language as a. c, First-order spatial substitution of the mid-prior "
    "microbial integral when the site or cropland-partial slope replaces the Malik mid prior "
    "(equation (13)); sign colouring follows e. The headline petagram remains the mid-prior value. "
    "Ledger bounds: d, Slope \u00d7 elasticity sensitivity grid of microbial \u0394SOC (Pg C) on the headline "
    "mask under SSP5-8.5 (mid \u22122.05; equation (11)); warm colours denote carbon loss (\u0394SOC < 0). "
    "e, Microbial \u0394SOC by mask (equation (10)); the y-axis is broken so that the all-land gain "
    "(+36.60 Pg) and the headline loss (\u22122.05 Pg) remain readable. Warm (red-brown) bars denote "
    "carbon loss and cool (teal) bars carbon gain, with a zero line. f, Headline path totals across "
    "SSPs, shown as carbon loss (Pg C, positive); whiskers are the slope \u00d7 elasticity envelope on "
    "the microbial term."
)

FIG5_ADD = (
    " d, Split panel with no dual axis. Left, carbonate-bearing fraction: stacked SIC > 0 versus "
    "SIC = 0 fractions for WoSIS profiles with paired finite pH and SIC (0.21; n = 91,278) and for "
    "Tao\u2013WoSIS nearest matches within 0.5\u00b0 (0.53; n = 169). Right, pH\u2013CUE slope: scatter on those "
    "matched Tao sites with the OLS fit and 95% mean-response band (slope \u22120.101) and the Malik "
    "prior (red dashed) anchored at the matched-sample means."
)

S7_CAP = (
    "Fig. S7 | Fertilizer-N intensity splits of dual-hit grid pH\u2013CUE slopes in India and China. "
    "a, Ordinary-least-squares pH\u2013CUE slopes on 10\u2032 ISO-India dual-hit cells split at the median "
    "fertilizer nitrogen rate, with 95% bootstrap confidence intervals (dark blue; n = 4,081 high-N "
    "and 4,077 low-N cells). b, The same split on ISO-China dual-hit cells (n = 2,470 in each arm). "
    "The solid line marks zero and the red dashed line marks the Malik physiological-perturbation "
    "prior (+0.03 pH\u207b\u00b9). These intensity-stratified grid slopes are not shown in Figs. 3 or 5; "
    "the unsplit India and China dual-hit grid slopes appear in Fig. 5b."
)

S8_CAP = (
    "Fig. S8 | Country ranking cross-check and slope \u00d7 elasticity matrices for SSP1-2.6, SSP2-4.5 "
    "and SSP3-7.0. a, Top-five ADM0 dual-hit totals (carbon loss, Pg C) under SSP5-8.5, with India "
    "and China in the same terracotta and teal colours as Fig. 4. b\u2013d, Headline microbial \u0394SOC "
    "(Pg C; equation (11)) on the 3 \u00d7 3 Malik-slope \u00d7 elasticity grid for SSP1-2.6 (b), SSP2-4.5 (c) "
    "and SSP3-7.0 (d). Mid-prior, mid-elasticity cells are \u22121.47, \u22121.62 and \u22121.85 Pg C, respectively; "
    "the corresponding SSP5-8.5 matrix (mid cell \u22122.05 Pg C) is shown in Fig. 3d. Warm colours denote "
    "carbon loss. Companion numerical values by SSP appear in Table S2."
)

S2_CAP_FIX = (
    "parent-ensemble \u0394MAOC",
    "baseline-ensemble \u0394MAOC",
)
# handled by PHRASES

DATA_AVAIL = (
    "WoSIS profile data, the Tao CUE product, the Yu fungal-proportion map and the Patoine "
    "microbial-biomass compilation are publicly available at the sources cited{44,51,52,53}. "
    "The 10\u2032 acidification-ensemble fields of Huang et al.{18} and the dual-hit integrals, maps and "
    "observational diagnostics will be archived with the public code and data package, including the "
    "standard filenames numbers_v03.json, maps_v02_ssp585.npz, country_dualhit_top15_v08.json, "
    "experiment_results_v09.json and gap_fill_results_v10.json."
)

S3_TEXT = (
    "Site and dual-hit-grid pH\u2013CUE slopes are negative across climate bands, crop and nitrogen-input "
    "intensity splits, and India/China strata (Figs. S6\u2013S8; main Fig. 5). A first-order spatial "
    "substitution that replaces the Malik mid prior with the Tao site slope reverses the mid-prior "
    "\u22122.05 Pg integral to a diagnostic +5.57 Pg under the same \u0394pH field (Table S3; equation (13); "
    "Fig. 3c). Fertilizer-N intensity splits of the India and China dual-hit grid slopes, which are "
    "not repeated in Figs. 3 or 5, are shown in Fig. S7. Headline Pg remain \u22122.05 until a multi-site "
    "signed transfer replaces the literature prior by protocol."
)

RESULTS_S7S8 = (
    "Headline microbial and chemical totals contract as the cropland-fraction threshold is raised, "
    "without a sign change (Fig. 5c). Fertilizer-N intensity splits of the India and China dual-hit "
    "grid slopes appear in Fig. S7. Cross-SSP country totals and the slope \u00d7 elasticity matrices for "
    "SSP1-2.6, SSP2-4.5 and SSP3-7.0, complementing the SSP5-8.5 matrix in Fig. 3d, are reported in "
    "Fig. S8."
)

TABLE_S2_NOTE = (
    "Note: India and China columns are ISO ADM0 dual-hit path losses (positive = carbon loss), "
    "consistent with Fig. 4a, Fig. S5 and the Abstract (India first; China second; equation (14)). "
    "Headline microbial \u0394SOC in columns 2\u20133 remains a signed integral (negative = loss; equation (10)). "
    "The geographic India-box hotspot under SSP5-8.5 (0.58 / 0.45 Pg, both as positive losses) is "
    "larger than ISO India because the box includes near-border cells; box values are not used for "
    "country ranking."
)

TABLE_S3_NOTE = (
    "Note: Substituting the observational site slope for the Malik-direction prior would flip the "
    "sign of a first-order spatially substituted topsoil microbial total under the same \u0394pH field "
    "(equation (13)). Reported as a sensitivity diagnostic only. Abstract and main-text Pg remain "
    "the mid-prior ledger (\u22122.05 Pg)."
)

# SI methods opening (user polished), used if we find the matching v15 paragraph
SI_GRID = (
    "All mapped computations were executed on the 10\u2032 global land mask (551,218 terrestrial grid "
    "cells). Present-day soil pH, SOC, and SIC stocks, the nitrogen-driven \u0394pH field of equation (3), "
    "and the signed nitrogen-driven SIC-change field N^{loss} of equations (4)\u2013(5) were inherited "
    "directly from the baseline digital-soil-mapping acidification ensemble of Huang et al.{18,45} "
    "without refitting. IMAGE 3.0 fertilizer nitrogen application rates and cropland area fractions "
    "enter exclusively through those inherited fields and the spatial mask definition in equation "
    "(6){47,49,50}. SSP5-8.5 serves as the default reporting pathway, while SSP1-2.6, SSP2-4.5, and "
    "SSP3-7.0 are evaluated to assess scenario sensitivity in pathway weights and national rankings "
    "(Tables S1\u2013S2; Fig. 3f; Fig. 4d). For SSP2-4.5, where a native IMAGE marker is not used in the "
    "baseline protocol, N_in and f_crop follow the baseline convention of averaging the SSP1-2.6 and "
    "SSP3-7.0 fields."
)

SI_POINTS = (
    "Quality-controlled WoSIS soil profiles provide paired observations of topsoil pH, SIC, and SOC "
    "(n = 174,092){44}. The Tao meta-analysis dataset contributes 295 global sites (264 with paired "
    "pH and CUE){27,53}, the Yu compilation contributes 3,224 fungal-proportion sites{33,51}, and the "
    "Patoine compilation contributes 762 MBC sites (Fig. S1){34,52}. In Fig. 5d, nearest-neighbor "
    "spatial joins pair each Tao meta-analysis site with quality-controlled WoSIS soil profiles "
    "located within a 0.5\u00b0 search radius (n = 169 matched sites). Climate-band and land-use site "
    "slopes, regional India and China dual-hit grid slopes, agricultural-intensity splits, and linear "
    "site-slope counterfactuals (Figs. S6\u2013S8; Table S3) are archived alongside the primary "
    "carbon-accounting outputs."
)

SI_PARTIAL = (
    "Multivariate partial pH\u2013CUE slopes across global croplands (n = 274,295 cells) control linearly "
    "for MAT, mean annual precipitation (MAP), and SOC. Leave-one-covariate partial regressions refit "
    "the same linear specification after sequentially omitting each control variable (main Fig. 3b). "
    "Non-parametric histogram-gradient-boosting (HGB) partial-dependence curves of cropland CUE against "
    "soil pH serve strictly as local-slope diagnostics (Fig. S2a) and do not replace the parametric "
    "slope \u03b2 in equation (7). Spearman associations between nitrogen-driven \u0394CUE and baseline-ensemble "
    "\u0394MAOC or \u0394POC are associative (Fig. S3){35,36,37}."
)


def infer_size(p, default=11):
    for r in p.runs:
        if r.font.size is not None:
            return r.font.size.pt
    return default


def clear_runs(p):
    for r in list(p.runs):
        el = r._element
        el.getparent().remove(el)


def rewrite(p, text, size=None):
    size = size or infer_size(p)
    # captions use 9 pt
    if p.text.startswith("Fig.") or p.text.startswith("Table S") or p.text.startswith("Note:"):
        size = size or 9
    clear_runs(p)
    add_rich(p, text, size=int(size) if size else 11)
    return True


def looks_like(ptext, start, minlen=40):
    return ptext.startswith(start) or (start[:minlen] in ptext[: minlen + 80])


def process_document(doc, kind):
    """kind is 'main' or 'si'."""
    n_full = n_phrase = 0
    for p in doc.paragraphs:
        raw = p.text
        if not raw.strip():
            continue
        # --- exact / startswith full replacements ---
        if kind == "main":
            if raw.startswith("Draft v15") or raw.startswith("Draft v16"):
                rewrite(p, "Draft v16  \u00b7  5 main figures  \u00b7  SI Figs. S1\u2013S8", size=10)
                n_full += 1
                continue
            if raw.startswith("Reactive nitrogen acidifies cropland soils") or raw.startswith(
                "Reactive nitrogen inputs acidify"
            ):
                rewrite(p, ABSTRACT, size=11)
                n_full += 1
                continue
            if raw.startswith("Soils hold more carbon") or raw.startswith("Soils store more carbon"):
                rewrite(p, INTRO1, size=11)
                n_full += 1
                continue
            if raw.startswith("The inorganic channel is carbonate") or raw.startswith(
                "Along the inorganic pathway"
            ):
                rewrite(p, INTRO2, size=11)
                n_full += 1
                continue
            if raw.startswith("Huang and colleagues placed inorganic carbon"):
                rewrite(p, DISC1, size=11)
                n_full += 1
                continue
            if raw.startswith("The signed transfer itself is a result"):
                rewrite(p, DISC2, size=11)
                n_full += 1
                continue
            if raw.startswith("Mask choice is likewise a result"):
                rewrite(p, DISC3, size=11)
                n_full += 1
                continue
            if raw.startswith("Two further paths stay outside"):
                rewrite(p, DISC4, size=11)
                n_full += 1
                continue
            if raw.startswith("Fig. 3 |"):
                rewrite(p, FIG3_CAP, size=9)
                n_full += 1
                continue
            if raw.startswith("Fig. 5 |"):
                # keep a–c from polished/v15, replace the d description
                head, sep, tail = raw.partition(" d, ")
                new = polish_text(head) + FIG5_ADD
                rewrite(p, new, size=9)
                n_full += 1
                continue
            if raw.startswith("WoSIS profile data, the Tao CUE product"):
                rewrite(p, DATA_AVAIL, size=11)
                n_full += 1
                continue
            if "Regional dual-hit grid slopes and the same prior-counterfactual diagnostic appear in Fig. S7" in raw:
                # replace just the closing two sentences by rewriting the whole para after polish of the prefix
                prefix = raw.split("Headline microbial and chemical totals contract")[0]
                rewrite(p, polish_text(prefix) + RESULTS_S7S8, size=11)
                n_full += 1
                continue
            if raw.startswith("Fig. 1 |"):
                new = polish_text(raw)
                if new != raw:
                    rewrite(p, new, size=9)
                    n_full += 1
                    continue
            if raw.startswith("Fig. "):
                new = polish_text(raw)
                if new != raw:
                    rewrite(p, new, size=9)
                    n_full += 1
                    continue

        if kind == "si":
            if raw.startswith("Draft") and "v15" in raw:
                rewrite(p, raw.replace("v15", "v16"), size=10)
                n_full += 1
                continue
            if "Nature / Science sister journal" in raw or raw.startswith("This PDF file includes"):
                new = polish_text(raw).replace("This PDF file includes:", "This Supplementary Information includes:")
                if new != raw:
                    rewrite(p, new, size=10)
                    n_full += 1
                    continue
            if raw.startswith("All mapped analyses use the parent") or raw.startswith(
                "All mapped computations were executed"
            ):
                rewrite(p, SI_GRID, size=10)
                n_full += 1
                continue
            if raw.startswith("WoSIS quality-controlled profiles provide pH") or raw.startswith(
                "Quality-controlled WoSIS soil profiles provide"
            ):
                rewrite(p, SI_POINTS, size=10)
                n_full += 1
                continue
            if raw.startswith("Cropland multivariate partial") or raw.startswith(
                "Multivariate partial pH"
            ):
                rewrite(p, SI_PARTIAL, size=10)
                n_full += 1
                continue
            if raw.startswith("Site and dual-hit-grid pH"):
                rewrite(p, S3_TEXT, size=10)
                n_full += 1
                continue
            if raw.startswith("Fig. S7 |"):
                rewrite(p, S7_CAP, size=9)
                n_full += 1
                continue
            if raw.startswith("Fig. S8 |"):
                rewrite(p, S8_CAP, size=9)
                n_full += 1
                continue
            if raw.startswith("Note:") and "India and China columns are ISO ADM0" in raw:
                rewrite(p, TABLE_S2_NOTE, size=9)
                n_full += 1
                continue
            if raw.startswith("Note:") and "Substituting the observational site slope" in raw:
                rewrite(p, TABLE_S3_NOTE, size=9)
                n_full += 1
                continue
            if raw.startswith("Fig. S") or raw.startswith("Table S"):
                new = polish_text(raw)
                if new != raw:
                    rewrite(p, new, size=9)
                    n_full += 1
                    continue

        # generic phrase + letter remap
        new = polish_text(raw)
        if new != raw:
            size = 9 if raw.startswith("Fig.") or raw.startswith("Note:") or raw.startswith("Table") else infer_size(p)
            rewrite(p, new, size=size)
            n_phrase += 1

    # tables
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    raw = p.text
                    if not raw.strip():
                        continue
                    new = polish_text(raw)
                    if new != raw:
                        rewrite(p, new, size=infer_size(p, 9))
                        n_phrase += 1
    return n_full, n_phrase


MAIN_STEMS = [
    "Fig1_observation_foundation",
    "Fig2_global_dualhit",
    "Fig3_path_weights",
    "Fig4_countries_budgets",
    "Fig5_robustness",
]
SI_STEMS = [
    "FigS01_microbial_sites_traits",
    "FigS02_HGB_MAOC",
    "FigS03_fraction_ledger",
    "FigS04_necromass_direction",
    "FigS05_country_top15",
    "FigS06_chem_mic_hexbin",
    "FigS07_regional_counterfactual",
    "FigS08_gap_fill_sensitivity",
]


def replace_media(docx_path: Path, stems):
    tmp = Path("/tmp/v16_media")
    tmp.mkdir(exist_ok=True)
    names = []
    for i, stem in enumerate(stems, 1):
        src = FIGS / f"{stem}.png"
        dst = tmp / f"{docx_path.stem}_image{i}.png"
        shrink_png(src, dst, max_w=1600)
        names.append(dst)

    buf = io_replace_zip(docx_path, names)
    docx_path.write_bytes(buf)


def io_replace_zip(docx_path: Path, pngs):
    import io as _io
    src = docx_path.read_bytes()
    zin = zipfile.ZipFile(_io.BytesIO(src))
    out = _io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            m = re.match(r"word/media/image(\d+)\.png$", item.filename)
            if m:
                idx = int(m.group(1))
                if 1 <= idx <= len(pngs):
                    data = pngs[idx - 1].read_bytes()
            zout.writestr(item, data)
    return out.getvalue()


def copy_and_edit(src, dst, kind, stems):
    shutil.copy2(src, dst)
    replace_media(dst, stems)
    doc = Document(str(dst))
    n_full, n_phrase = process_document(doc, kind)
    doc.save(str(dst))
    return n_full, n_phrase, dst.stat().st_size


def remaining_jargon(path: Path):
    doc = Document(str(path))
    hits = []
    bad = [
        "locked ledger", "locked mid", "locked outputs", "locked prior",
        "parent ensemble", "naive linear", "Draft v15", "HTTP 403",
        "figs/v15", "numbers_v03" # filenames OK in data availability only
    ]
    # allow numbers_v03 only in data availability
    for i, p in enumerate(doc.paragraphs):
        t = p.text
        for b in bad:
            if b in t:
                if b == "numbers_v03" and "public code and data package" in t:
                    continue
                hits.append((i, b, t[:160]))
    return hits


def main():
    main_src = OUT / "DualHit_MainText_v15.docx"
    si_src = OUT / "DualHit_SI_v15.docx"
    main_dst = OUT / "DualHit_MainText_v16.docx"
    si_dst = OUT / "DualHit_SI_v16.docx"

    nf, np_, sz = copy_and_edit(main_src, main_dst, "main", MAIN_STEMS)
    print(f"MAIN rewrites full={nf} phrase={np_} size={sz}")
    nf, np_, sz = copy_and_edit(si_src, si_dst, "si", SI_STEMS)
    print(f"SI   rewrites full={nf} phrase={np_} size={sz}")

    for path in (main_dst, si_dst):
        hits = remaining_jargon(path)
        print(f"jargon scan {path.name}: {len(hits)}")
        for h in hits:
            print("  ", h)

    meta = {
        "main": str(main_dst),
        "si": str(si_dst),
        "figs": str(FIGS),
        "n_references": 53,
        "numbers": "0.89 / 6.06 chem; -2.05 micro, envelope -5.09 to -0.51; dual 13.93 Mkm2; India #1 0.544/0.300, China #2 0.110/0.142 ADM0",
        "fig3_lettering": "top a-c = prior-observation (old a,e,f); bottom d-f = ledger bounds (old b,c,d)",
    }
    (OUT / "word_build_meta_v16.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
