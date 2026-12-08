# Soil pH partitions nitrogen-driven cropland carbon loss between carbonate dissolution and microbial pathways — analysis code

Code for a global study of nitrogen-fertilizer-driven soil acidification (2020–2050, IMAGE 3.0 / ISIMIP nitrogen inputs under SSP1-2.6, SSP2-4.5, SSP3-7.0 and SSP5-8.5) and its two pathways of cropland topsoil (0–30 cm) carbon loss:

1. **Chemical pathway** — dissolution of soil inorganic carbon (SIC), inherited from the acidification ensemble of Huang et al. (2024, *Science*).
2. **Microbial pathway** — acidification effects on soil organic carbon (SOC) through microbial carbon-use efficiency (CUE), fungal/bacterial composition and microbial necromass carbon, using a physiological CUE–pH prior coupled to a temperature-partial CUE-to-SOC elasticity.

Both pathways are evaluated on one nitrogen-driven ΔpH field, ΔpH = −0.06 N_in + 0.11 (Huang et al. 2024, eq. 3), and headline losses are aggregated over the acidifying-cropland mask (crop fraction > 0.01 and ΔpH < 0). Cropland with ΔpH > 0 (low nitrogen input) is reported separately in the SI.

**This repository contains analysis, figure and manuscript-build scripts plus curated national and pH-class summary tables and locked headline numbers. It does not contain raw provider data, derived gridded rasters or binary figure/Word files.** Figures (`figs/v30/`) and the manuscript Word files (`manuscript/NAcid_TwoPathways_{MainText,SI}_v32.docx`) are stored separately (locally and on Google Drive), not here.

## Layout

| Path | Contents |
|------|----------|
| `scripts/` | Analysis, figure and Word-build scripts, numbered by manuscript version (v01–v31). Final figure script: `scripts/65_v30_figures.py` (writes `figs/v30/`). Final Word builder: `scripts/68_build_word_v32.py` (v31 Data Availability update; figures unchanged from v30). `scripts/_lib/` holds the LaTeX→OMML equation helper (`omml.py`, pandoc-based, with cache) and the reference list (`refs_v14.py`). `scripts/align_to_10arcmin.py` resamples microbial rasters to the 10′ grid. |
| `numbers_v24.json` | Locked headline numbers used by the v24–v31 figures and SI tables. |
| `analysis-outputs/` | Compact summary JSONs from earlier diagnostics (numbers v02/v03, country top-15 v08, observational experiments v09, gap-fill v10, point inventory) and alignment metadata for the Tao 2023 CUE, Yu 2022 fungal-proportion and Patoine 2022 MBC layers. |
| `tables/` | Extended-data slope/sensitivity tables plus curated `countries_top15_by_ssp` and `pH_class_by_ssp` summaries (CSV/JSON). See `tables/README.md`. |
| `audit_v22/` | Read-only audit of the ΔpH / crop-fraction basis (`01_audit_dph_fcrop.py`, `audit_v22_results.json`, notes in Chinese). |
| `manuscript/source_v30/`, `manuscript/source_v31/`, `manuscript/source_v32/` | Plain-text sources of the main text and SI. v32 Data Availability cites this repo for code and national/pH-class summaries and omits any derived-grid deposit sentence. |
| `manuscript/mathPr_settings_v17.xml` | `word/settings.xml` extracted from the v17 Word file; Word builders copy its `m:mathPr` (Cambria Math) into the generated documents. See *Rebuilding the Word files*. |
| `requirements.txt` | Python packages used by the scripts. |

Excluded on purpose: `data_raw/` (~2.7 GB: Tao 2023 CUE archive, Yu 2022 fungi/bacteria GeoTIFF and supplements, Patoine 2022 MBC compilation), `data_aligned/` (10′ aligned microbial layers, ~2.8 MB), `figs/` (all figure versions, PNG/PDF), Word `.docx` manuscripts, literature PDFs in `refs/`, working notes, and the companion soil-carbon project `/workspace/soil_global`.

## Default paths

Scripts use absolute defaults on the authors' machine:

- `ROOT = /workspace/soil_microbe` — this project (scripts, numbers, `analysis-outputs/`, `data_aligned/`, `figs/`, `manuscript/`).
- `SG = /workspace/soil_global` — companion global SOC–SIC project, source of the 10′ land mask and the IMAGE-nitrogen / SIC ensemble fields:
  - `/workspace/soil_global/out/v4/mask.npy` (older scripts)
  - `/workspace/soil_global/out/v10/ens_maps.npz` and `Nin_*_2020_2050.npz`; on the current machine `out/` was removed and the v24–v30 scripts read the same rasters from the package copy `/workspace/soil_global/paper/packages/Global_Soil_Carbon_v14_package/numbers/out_v10/`.
- Natural Earth 50 m vectors for coastlines/borders are fetched by Cartopy (`cartopy.io.shapereader`); one early country-figure script refers to `/workspace/freeze-thaw-n/data_raw/natural_earth/`.

On another machine, edit these roots or symlink your data layout to match. Intermediate outputs that older scripts wrote to `/workspace/soil_microbe/out/` (e.g. `out/v22/dph_N_huang_eq3_v22.npz`) are not included and must be regenerated.

## Typical run order (final version)

1. Align microbial layers to the 10′ grid: `scripts/align_to_10arcmin.py` (needs the raw Tao / Yu downloads and the soil_global land mask) → `data_aligned/`.
2. Locked numbers on the corrected nitrogen-driven ΔpH basis: `scripts/41_v22_numbers.py`, `45_v22_headline_mask_numbers.py`, `47_v23_numbers.py`, `50_v24_numbers.py` → `numbers_v24.json`.
3. Figures: `python scripts/65_v30_figures.py` → `figs/v30/` (5 main + 9 SI figures, PNG and PDF).
4. Manuscript: `python scripts/68_build_word_v32.py` → `manuscript/NAcid_TwoPathways_MainText_v32.docx` and `…_SI_v32.docx`, with SI tables filled from `numbers_v24.json`.

Earlier numbered scripts document the version history of the analysis and figures and are kept for provenance.

## Environment

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

System libraries for `rasterio` / `cartopy` (GDAL, GEOS, PROJ) may be required. Equation conversion to native Word OMML uses pandoc (bundled with `pypandoc_binary`). Figures use Times New Roman (install it, or adjust the font settings in the figure scripts).

## Rebuilding the Word files

The Word builders read `manuscript/DualHit_MainText_v17.docx` only to copy its `m:mathPr` settings. That Word file is not shipped; instead `manuscript/mathPr_settings_v17.xml` contains its `word/settings.xml`. To rebuild, create a minimal docx at that path whose `word/settings.xml` is this file, or point `V17_MAIN` in the builder to such a file. The builders also embed the figure PNGs from `figs/v30/`, which must be regenerated first.

## Data you must supply yourself

- Soil profiles: WoSIS snapshot 2019 (Batjes et al. 2020).
- Microbial CUE: Tao et al. 2023, *Nature*; data and code at Zenodo, doi:10.5281/zenodo.7676632.
- Fungal proportion: Yu et al. 2022, *ESSD*; figshare, doi:10.6084/m9.figshare.19556419.
- Microbial biomass carbon: Patoine et al. 2022, *Nat Commun*; Zenodo, doi:10.5281/zenodo.6645922.
- Nitrogen fertilizer and cropland fractions: IMAGE 3.0 via the ISIMIP data portal.
- Soil acidification and SIC ensemble fields: Huang et al. 2024, *Science*, as processed in the companion soil-carbon project.

National and pH-class summary tables are in `tables/`. Derived gridded rasters produced in this study are not redistributed in this repository; obtain upstream soil, fertilizer and microbial products from the original providers listed above.

## Licence / citation

Code is provided for research reproducibility by the study authors. Cite the eventual peer-reviewed article when available. No repository DOI has been minted for this code.
