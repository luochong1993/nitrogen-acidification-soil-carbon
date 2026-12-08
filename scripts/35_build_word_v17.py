#!/usr/bin/env python3
"""Build DualHit Main Text + SI Word documents (v17).

Starts from the v16 Word files (OMML equations (1)–(14) and 53 references
already in place). Replaces figures with the v17 redraws and inserts the
10-fold SIC-model interval on the chemical path only. Does not remap Fig. 3
letters (v16 lettering is already sequential: top a–c, bottom d–f).
"""
from __future__ import annotations

import json
import re
import shutil
import zipfile
from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.text.paragraph import Paragraph

ROOT = Path("/workspace/soil_microbe")
FIGS = ROOT / "figs" / "v17_polish"
OUT = ROOT / "manuscript"
PREV = OUT / "_preview_png"
PREV.mkdir(exist_ok=True)

import importlib.util
spec = importlib.util.spec_from_file_location(
    "word_v15_lib", ROOT / "scripts" / "31_build_word_v15.py"
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
add_rich = mod.add_rich
set_run_font = mod.set_run_font
shrink_png = mod.shrink_png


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
    if p.text.startswith("Fig.") or p.text.startswith("Table S") or p.text.startswith("Note:"):
        size = size or 9
    clear_runs(p)
    add_rich(p, text, size=int(size) if size else 11)
    return True


def rewrite_caption(p, text, size=9):
    """Bold the 'Fig. X |' (or 'Table Sx.') prefix, then rich-write the rest."""
    clear_runs(p)
    if " |" in text:
        label, rest = text.split(" |", 1)
        r1 = p.add_run(label.strip() + " |")
        set_run_font(r1, size=size, bold=True)
        add_rich(p, rest, size=size)
    else:
        add_rich(p, text, size=size)


def insert_after(paragraph, text, size=11):
    """Insert a new paragraph after `paragraph`, copying its pPr, then write text."""
    new_elm = deepcopy(paragraph._element)
    for r in new_elm.findall(qn("w:r")):
        new_elm.remove(r)
    paragraph._element.addnext(new_elm)
    new_p = Paragraph(new_elm, paragraph._parent)
    add_rich(new_p, text, size=size)
    return new_p


# ---------------------------------------------------------------------------
# Full paragraph replacements
# ---------------------------------------------------------------------------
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
    "of 0.89 Pg C (10-fold model range 0.87\u20130.92) and 6.06 Pg C (5.79\u20136.34) to 200 cm, alongside "
    "a microbial SOC change of \u22122.05 Pg C "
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

RESULTS_PATHS = (
    "The two paths are then evaluated on the same nitrogen-driven \u0394 pH field (equations (1)\u2013(10)). "
    "On the headline mask under SSP5-8.5, cropland \u2229 acidifying land covers about 19.3 Mkm\u00b2, with a "
    "mean \u0394 pH of \u22120.24 (Fig. 2a). Chemical topsoil SIC loss totals 0.89 Pg C (10-fold model range "
    "0.87\u20130.92; Fig. 2b); integrating the same path to 200 cm yields 6.06 Pg C (5.79\u20136.34). "
    "Microbial-path SOC change under the mid prior is \u22122.05 Pg (Fig. 2c). Dual-loss cells\u2014headline "
    "cells with microbial \u0394 SOC < 0 and chemical SIC loss > 0\u2014span ~14 Mkm\u00b2 (13.93 Mkm\u00b2), carrying "
    "\u22121.60 Pg microbial and 0.87 Pg chemical topsoil change. Climate-banded distributions show heavier "
    "chemical-loss tails in temperate and subtropical cropland and broadly negative microbial-loss "
    "distributions on the acidifying-cropland filter. Coherent dual-hit patches occupy Indo-Gangetic "
    "and Deccan cropland, with more chemically weighted pockets in the North China Plain (Fig. 2d\u2013f)."
)

RESULTS_SSP = (
    "Raising the cropland-fraction threshold from 0.01 to 0.30 contracts headline microbial |\u0394 SOC| "
    "from 2.05 to 1.00 Pg and chemical SIC loss from 0.89 to about 0.70 Pg, with India and China "
    "dual-hit paths shrinking in parallel (Fig. 5c). Across SSP1-2.6 to SSP5-8.5, headline microbial "
    "\u0394 SOC spans about \u22121.47 to \u22122.05 Pg and chemical topsoil SIC loss a scenario range of "
    "0.60\u20130.89 Pg (Fig. 3f and Table S2). The spatial pattern is therefore stable in sign, while its "
    "magnitude tracks nitrogen forcing and the tightness of the cropland filter."
)

RESULTS_LEDGER = (
    "The ledger is a product of slope, elasticity and mask, not of a single free parameter (Fig. 3). "
    "Across SSPs, headline microbial topsoil path totals exceed chemical topsoil SIC loss in magnitude, "
    "whereas depth-integrated chemical loss exceeds the microbial topsoil term (Fig. 3f; Fig. 4b). "
    "Under SSP5-8.5 the mid contrast is \u22122.05 Pg microbial versus 0.89 Pg chemical at 0\u201330 cm, against "
    "6.06 Pg chemical to 200 cm. Chemical whiskers in Fig. 3f show the 10-fold SIC-model spread on that "
    "inherited field (0.87\u20130.92 Pg at 0\u201330 cm), not a confidence interval on the \u0394pH slope. "
    "A 3 \u00d7 3 grid over the Malik-direction slopes {0.015, 0.03, 0.05} and elasticities {0.5, 1.005, 1.5} "
    "places the mid microbial \u0394 SOC at \u22122.05 Pg and bounds the sensitivity envelope from \u22125.1 to "
    "\u22120.51 Pg (Fig. 3d; equation (11))."
)

FIG3_CAP = (
    "Fig. 3 | Path weights, prior\u2013observation tension and mask dependence. The figure is organized "
    "in two blocks, lettered sequentially from top-left to bottom-right. Prior\u2013observation tension: "
    "a, CUE\u2013pH slopes with the Malik physiological-perturbation prior (+0.03) as a red dashed line "
    "and diamond, and observational estimates as dark-blue points (Tao meta 95% bootstrap CI; cropland "
    "partial; histogram-gradient-boosting local slope near pH 5.7\u20136.7). b, Leave-one-covariate "
    "cropland partial pH\u2013CUE slopes (intervals \u00b11.96 \u00d7 partial s.e.; n = 274,295 cropland cells) "
    "on the same x-axis and visual language as a. c, First-order spatial substitution of the mid-prior "
    "microbial integral when the site or cropland-partial slope replaces the Malik mid prior "
    "(equation (13)); sign colouring follows e. The headline petagram remains the mid-prior value. "
    "Ledger bounds: d, Slope \u00d7 elasticity sensitivity grid of microbial \u0394SOC (Pg C) on the headline "
    "mask under SSP5-8.5 (mid \u22122.05; equation (11)); warm colours denote carbon loss (\u0394SOC < 0). "
    "e, Microbial \u0394SOC by mask (equation (10)); the y-axis is broken so that the all-land gain "
    "(+36.60 Pg) and the headline loss (\u22122.05 Pg) remain readable. Warm (red-brown) bars denote "
    "carbon loss and cool (teal) bars carbon gain, with a zero line. f, Headline path totals across "
    "SSPs, shown as carbon loss (Pg C, positive). Teal whiskers are the slope \u00d7 elasticity sensitivity "
    "envelope on the microbial term (equation (11)). Coral whiskers are the 10-fold SIC-model spread "
    "on the chemical term, obtained by applying the all-land 5th\u201395th percentile relative width to the "
    "headline-mask integral with the \u0394pH slope held at the published coefficient; they are not a "
    "statistical confidence interval on that slope, and they are not the same kind of uncertainty as "
    "the microbial envelope."
)

DISC_UNCERT = (
    "The contrasting uncertainty widths in Fig. 3f are structural, not a like-for-like statistical "
    "comparison. The microbial whiskers span the slope \u00d7 elasticity sensitivity envelope (\u22125.09 to "
    "\u22120.51 Pg C under SSP5-8.5), not a confidence interval on a single fitted parameter. The narrower "
    "chemical whiskers show only the 10-fold SIC-model spread on the inherited ensemble-mean field "
    "(0.87\u20130.92 Pg C at 0\u201330 cm; 5.79\u20136.34 Pg C to 200 cm) and do not include uncertainty in the "
    "published \u0394pH slope, which is held fixed{18}. Separately, the chemical scenario range from "
    "SSP1-2.6 to SSP5-8.5 remains 0.60\u20130.89 Pg C (0\u201330 cm) and 4.46\u20136.06 Pg C (0\u2013200 cm)."
)

METHODS_OPEN = (
    "Analyses were performed on the baseline 10\u2032 land mask (6 cells per degree; 551,218 land cells of "
    "area A_j). Present-day topsoil pH and SOC, layer-wise SIC stocks, the nitrogen-driven \u0394 pH field, "
    "and the associated SIC-change fields are inherited from the baseline acidification ensemble of "
    "Huang et al. and are not re-estimated here{18,45}. Cropland fractions and fertilizer application "
    "rates follow the IMAGE 3.0 agricultural implementation used in ISIMIP, evaluated for 2020\u20132050 "
    "under the ScenarioMIP markers SSP1-2.6, SSP2-4.5, SSP3-7.0 and SSP5-8.5{47,48,49,50}. SSP5-8.5 is "
    "the default reporting scenario. Mean annual temperature used in the elasticity estimate is "
    "WorldClim 2 bio1, aligned to the same grid{46}. Microbial CUE is the Tao product, fungal "
    "proportion the Yu product, and microbial biomass carbon the Patoine compilation, each aligned to "
    "10\u2032{27,33,34,51,52,53}. Point observations are quality-controlled WoSIS profiles (n = 174,092 "
    "with finite topsoil pH and SIC) together with 295 Tao meta-analysis sites (264 with paired pH), "
    "3,224 Yu fungal-proportion sites and 762 Patoine biomass sites{27,33,34,44}."
)

METHODS_CALCITE = (
    "Solid carbonate persists only while the soil solution remains close to calcite equilibrium. "
    "The acid-base system used by Huang and colleagues{18}, and adopted without modification for the "
    "inherited \u0394 pH field, is"
)

METHODS_STOCK = (
    "where \u0394 SIC_{N,l,j} is the nitrogen-driven SIC stock change in layer l and cell j (Mg C ha\u207b\u00b9; "
    "negative for dissolution), l denotes the 0\u201330 cm or 0\u2013200 cm integration, SIC^{stock}_{l,j}(pH) "
    "is the baseline-ensemble stock evaluated at the indicated pH, and pH\u0302_{l,j} is the present-day "
    "mapped pH of that layer. This study does not re-fit that stock model. The stored ensemble field "
    "used here is the ensemble-mean signed change N^{loss}_{l,j} \u2261 \u0394 SIC_{N,l,j}. Headline chemical "
    "loss, reported as a positive quantity, is the area-weighted integral over a mask M,"
)

METHODS_EQ5 = (
    "where A_j is cell area (ha) and 10\u207b\u2079 converts Mg C to Pg C. On the headline mask under SSP5-8.5, "
    "equation (5) equals 0.89 Pg C for l = 0\u201330 cm and 6.06 Pg C for l = 0\u2013200 cm (0.885 and 6.065 Pg "
    "before rounding). The mapped chemical field used in this integral is the ensemble-mean SIC-loss "
    "map. A 10-fold SIC-model interval is obtained from the 5th\u201395th percentile spread of the ten "
    "fold-trained SIC models in the baseline acidification ensemble, applied as a relative width "
    "(percentile/mean of the all-land loss magnitude) to the headline-mask integral, because the "
    "member rasters were not re-summed on that mask. The resulting intervals are 0.87\u20130.92 Pg C "
    "(0\u201330 cm) and 5.79\u20136.34 Pg C (0\u2013200 cm). The \u0394pH slope is held at the published coefficient "
    "of Huang et al. (equation (3)); this interval therefore captures SIC-model and stock spread, "
    "not uncertainty in the acidification slope."
)

SI_CHEM_INTERVAL = (
    "The chemical integrals reported globally in Table S2 use the ensemble-mean SIC-loss map. A "
    "10-fold SIC-model interval is given for those global headline chemical totals only: the "
    "5th\u201395th percentile spread across the ten fold-trained SIC models of the baseline "
    "acidification ensemble of Huang et al.{18}, expressed as a relative width (percentile/mean of "
    "the all-land loss magnitude) and applied to the headline-mask integral, because member rasters "
    "were not re-summed on that mask. The \u0394pH slope is held at the published coefficient. Country "
    "and hotspot chemical totals remain point values."
)

FIG_S3_CAP = (
    "Fig. S3 | Path and fraction ledger magnitudes on the headline mask under SSP5-8.5. Bars show "
    "mid-prior microbial \u0394SOC (equation (10); signed, negative = loss), headline chemical SIC loss "
    "at 0\u201330 cm and 0\u2013200 cm (equation (5); positive = loss), and baseline-ensemble \u0394MAOC and "
    "\u0394POC integrals on the same mask. Whiskers on the chemical bars are the 10-fold SIC-model "
    "spread, applied as a relative all-land width to the headline-mask integral with the \u0394pH slope "
    "held fixed; they are not a statistical confidence interval on that slope. Warm colours denote "
    "carbon loss and cool colours carbon gain; the zero line marks the sign convention. "
    "Baseline-ensemble \u0394MAOC and \u0394POC are mixed climate and edaphic terms and are not N-only "
    "attribution."
)

TABLE_S2_NOTE = (
    "Note: India and China columns are ISO ADM0 dual-hit path losses (positive = carbon loss), "
    "consistent with Fig. 4a, Fig. S5 and the Abstract (India first; China second; equation (14)). "
    "Headline microbial \u0394SOC in columns 2\u20133 remains a signed integral (negative = loss; equation (10)). "
    "Global chemical totals are the headline-mask integrals with a 10-fold SIC-model interval "
    "(5th\u201395th percentile relative width from the all-land ensemble, applied to the headline-mask "
    "integral; member rasters were not re-summed on that mask; \u0394pH slope held fixed). Country and "
    "hotspot chemical values remain point estimates. The geographic India-box hotspot under SSP5-8.5 "
    "(0.58 / 0.45 Pg, both as positive losses) is larger than ISO India because the box includes "
    "near-border cells; box values are not used for country ranking."
)

TABLE_S2_CHEM = {
    "SSP1-2.6": ("0.60 (0.59\u20130.62)", "4.46 (4.25\u20134.62)"),
    "SSP2-4.5": ("0.67 (0.66\u20130.69)", "4.75 (4.55\u20134.94)"),
    "SSP3-7.0": ("0.85 (0.82\u20130.87)", "5.93 (5.67\u20136.19)"),
    "SSP5-8.5": ("0.89 (0.87\u20130.92)", "6.06 (5.79\u20136.34)"),
}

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


def process_main(doc):
    n = 0
    inserted = False
    for p in doc.paragraphs:
        raw = p.text
        if not raw.strip():
            continue
        if raw.startswith("Draft v16") or raw.startswith("Draft v17"):
            rewrite(p, "Draft v17  \u00b7  5 main figures  \u00b7  SI Figs. S1\u2013S8", size=10)
            n += 1
            continue
        if raw.startswith("Reactive nitrogen inputs acidify"):
            rewrite(p, ABSTRACT, size=11)
            n += 1
            continue
        if raw.startswith("The two paths are then evaluated"):
            rewrite(p, RESULTS_PATHS, size=11)
            n += 1
            continue
        if raw.startswith("Raising the cropland-fraction threshold"):
            rewrite(p, RESULTS_SSP, size=11)
            n += 1
            continue
        if raw.startswith("The ledger is a product of slope"):
            rewrite(p, RESULTS_LEDGER, size=11)
            n += 1
            continue
        if raw.startswith("Fig. 3 |"):
            rewrite_caption(p, FIG3_CAP, size=9)
            n += 1
            continue
        if raw.startswith("Mask choice is likewise a result") and not inserted:
            insert_after(p, DISC_UNCERT, size=11)
            inserted = True
            n += 1
            # do not continue-skip; this paragraph itself is unchanged
            continue
        if raw.startswith("Analyses were performed on the baseline"):
            rewrite(p, METHODS_OPEN, size=11)
            n += 1
            continue
        if raw.startswith("Solid carbonate persists only"):
            rewrite(p, METHODS_CALCITE, size=11)
            n += 1
            continue
        if raw.startswith("where") and "is the parent stock evaluated" in raw:
            rewrite(p, METHODS_STOCK, size=11)
            n += 1
            continue
        if raw.startswith("where A_j is cell area"):
            rewrite(p, METHODS_EQ5, size=11)
            n += 1
            continue
    return n, inserted


def process_si(doc):
    n = 0
    inserted = False
    for p in doc.paragraphs:
        raw = p.text
        if not raw.strip():
            continue
        if raw.startswith("Draft") and ("v16" in raw or "v15" in raw or "v17" in raw):
            rewrite(p, raw.replace("v16", "v17").replace("v15", "v17"), size=10)
            n += 1
            continue
        if raw.startswith("All mapped computations were executed") and not inserted:
            insert_after(p, SI_CHEM_INTERVAL, size=10)
            inserted = True
            n += 1
            continue
        if raw.startswith("Fig. S3 |"):
            rewrite_caption(p, FIG_S3_CAP, size=9)
            n += 1
            continue
        if raw.startswith("Note:") and "India and China columns are ISO ADM0" in raw:
            rewrite(p, TABLE_S2_NOTE, size=9)
            n += 1
            continue

    # Table S2: add global chemical intervals only (table index 1)
    if len(doc.tables) >= 2:
        table = doc.tables[1]
        for row in table.rows[1:]:
            ssp = row.cells[0].text.strip()
            if ssp in TABLE_S2_CHEM:
                c030, c200 = TABLE_S2_CHEM[ssp]
                for ci, val in ((3, c030), (4, c200)):
                    cell = row.cells[ci]
                    p = cell.paragraphs[0]
                    clear_runs(p)
                    r = p.add_run(val)
                    set_run_font(r, size=8)
                n += 1
    return n, inserted


def replace_media(docx_path: Path, stems):
    tmp = Path("/tmp/v17_media")
    tmp.mkdir(exist_ok=True)
    names = []
    for i, stem in enumerate(stems, 1):
        src = FIGS / f"{stem}.png"
        if not src.exists():
            raise FileNotFoundError(src)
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


def remaining_jargon(path: Path):
    doc = Document(str(path))
    hits = []
    bad = [
        "locked ledger", "locked mid", "locked outputs", "locked prior",
        "parent ensemble", "parent digital-soil-mapping", "parent \u0394 pH",
        "parent \u0394pH", "naive linear", "naive linear rescaling",
        "Draft v15", "Draft v16",
    ]
    for i, p in enumerate(doc.paragraphs):
        t = p.text
        for b in bad:
            if b in t:
                hits.append((i, b, t[:180]))
    for ti, table in enumerate(doc.tables):
        for ri, row in enumerate(table.rows):
            for ci, cell in enumerate(row.cells):
                t = cell.text
                for b in bad:
                    if b in t:
                        hits.append((f"T{ti}R{ri}C{ci}", b, t[:180]))
    return hits


def main():
    main_src = OUT / "DualHit_MainText_v16.docx"
    si_src = OUT / "DualHit_SI_v16.docx"
    main_dst = OUT / "DualHit_MainText_v17.docx"
    si_dst = OUT / "DualHit_SI_v17.docx"

    shutil.copy2(main_src, main_dst)
    replace_media(main_dst, MAIN_STEMS)
    doc = Document(str(main_dst))
    n, inserted = process_main(doc)
    doc.save(str(main_dst))
    print(f"MAIN rewrites={n} disc_inserted={inserted} size={main_dst.stat().st_size}")

    shutil.copy2(si_src, si_dst)
    replace_media(si_dst, SI_STEMS)
    doc = Document(str(si_dst))
    n, inserted = process_si(doc)
    doc.save(str(si_dst))
    print(f"SI   rewrites={n} methods_inserted={inserted} size={si_dst.stat().st_size}")

    for path in (main_dst, si_dst):
        hits = remaining_jargon(path)
        print(f"jargon scan {path.name}: {len(hits)}")
        for h in hits:
            print("  ", h)

    # verify locked centrals still present and interval wording
    doc = Document(str(main_dst))
    abstract = next(p.text for p in doc.paragraphs if p.text.startswith("Reactive nitrogen inputs"))
    print("\nABSTRACT chemical clause:")
    i = abstract.find("Under SSP5-8.5")
    j = abstract.find("Regions experiencing")
    print(abstract[i:j].strip())

    meta = {
        "main": str(main_dst),
        "si": str(si_dst),
        "figs": str(FIGS),
        "interval_json": str(ROOT / "out" / "chemical_fold_interval_v17.json"),
        "n_references": 53,
        "numbers": (
            "0.89 (0.87-0.92) / 6.06 (5.79-6.34) chem 10-fold SIC-model; "
            "-2.05 micro, envelope -5.09 to -0.51; dual 13.93 Mkm2; "
            "India #1 0.544/0.300, China #2 0.110/0.142 ADM0"
        ),
        "fig3_lettering": "unchanged from v16: top a-c prior-observation; bottom d=3x3, e=mask, f=SSP bars with chem+mic whiskers",
    }
    (OUT / "word_build_meta_v17.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
