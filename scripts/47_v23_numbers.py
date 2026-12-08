#!/usr/bin/env python3
"""v23 numbers: 2.12 vs 2.07 diagnosis, linear-ramp realisation, China Qinling–Huaihe
and pH-class splits, 0.01–0.30 chemical shares, and 2°/5° spatial block bootstrap on
acidifying-cropland grids of China, India and the USA. Copies v22 ledger and appends
v23 keys. Does not overwrite numbers_v22.json or out/v22/."""
from __future__ import annotations
import json
from copy import deepcopy
from pathlib import Path
import numpy as np
from scipy import stats

ROOT = Path("/workspace/soil_microbe")
SG = Path("/workspace/soil_global")
N22 = json.loads((ROOT / "numbers_v22.json").read_text())
EPS = N22["elasticity_mid"]

mask = np.load(SG / "out/v4/mask.npy"); H, W = mask.shape
latc = 90 - (np.arange(H) + 0.5) / 6
area = ((111.32 / 6) ** 2 * np.cos(np.deg2rad(latc))[:, None] * np.ones((1, W)) * 100)[mask]
ens = np.load(SG / "out/v10/ens_maps.npz")
D = np.load(ROOT / "out/v22/dph_N_huang_eq3_v22.npz")
geo = np.load(ROOT / "data_aligned/cell_geo_meta.npz")
iso, lon, lat, band = geo["iso"], geo["lon"].astype(float), geo["lat"].astype(float), geo["lat_band"]
ph = ens["p_ph_0_30"].astype(float)
soc = ens["p_soc_0_30"].astype(float)
cue = np.load(ROOT / "data_aligned/cue_tao2023_10am.npz")["cue"].astype(float)
pg = lambda v, s: float(np.sum(np.nan_to_num(v)[s] * area[s]) * 1e-9)
Mk = lambda s, w=None: float((area[s] * (1.0 if w is None else w[s])).sum() / 1e8)

# ----- climate-band definition (inferred from cell_geo_meta.npz cell centres) -----
# Tropical |lat|<23.5; Subtropical 23.5≤|lat|<35; Temperate 35≤|lat|<55; Boreal |lat|≥55
abs_lat = np.abs(lat)
climate_band_definition = {
    "source": "data_aligned/cell_geo_meta.npz lat_band, inferred from cell-centre |latitude|",
    "Tropical": "|lat| < 23.5° (cell centres ≤ 23.4167°)",
    "Subtropical": "23.5° ≤ |lat| < 35° (cell centres 23.5833–34.9167°)",
    "Temperate": "35° ≤ |lat| < 55° (cell centres 35.0833–54.9167°)",
    "Boreal": "|lat| ≥ 55° (cell centres ≥ 55.0833°)",
    "note": "Latitudinal belts, not Köppen or temperature classes. The 35° cut places the southern North China Plain / Huang-Huai-Hai in the subtropical belt.",
}

# ----- 2.12 vs 2.07 diagnosis -----
chem_diag = {}
for s in ("126", "245", "370", "585"):
    dph = D[f"dph_N_{s}"].astype(float); fr = D[f"fr_{s}"].astype(float)
    hl = (fr > 0.01) & (dph < 0)
    nl = ens[f"N_loss_0_30_{s}"].astype(float)   # ensemble mean of fold-level min(ΔSIC, 0)
    nn = ens[f"N_net_0_30_{s}"].astype(float)    # ensemble mean of signed ΔSIC
    loss = -pg(nl, hl)
    net = pg(nn, hl)
    trunc_mean = -pg(np.minimum(nn, 0), hl)
    gain_mean = pg(np.maximum(nn, 0), hl)
    chem_diag[s] = dict(
        dissolution_loss_Pg=loss,                 # headline (N_loss)
        signed_net_Pg=net,                        # Table S1 chem_net
        trunc_of_mean_net_Pg=trunc_mean,          # max(0,-mean ΔSIC)
        mean_net_gain_on_acidifying_Pg=gain_mean, # component (i)
        n_cells_mean_net_positive=int((hl & (nn > 0)).sum()),
        noncommutativity_gap_Pg=loss - trunc_mean,  # component (ii): mean(min)-min(mean)
        total_gap_loss_minus_abs_net_Pg=loss - (-net),
        parent_definition="N_loss = mean_k min(ΔSIC_k, 0); N_net = mean_k ΔSIC_k (soil_global/scripts/50_v10_ensemble.py:113)",
    )
chem_diag["note"] = (
    "Headline 2.12 Pg C (SSP5-8.5) is the ensemble mean of fold-level truncated dissolution, "
    "already inherited as N_loss_0_30. Signed ensemble-mean net on the same acidifying-cropland "
    "mask is −2.07 Pg C. Truncating that mean field, max(0, −N_net), yields only 2.076 Pg C. "
    "The 0.050 Pg C gap is therefore (i) 0.005 Pg C of ensemble-mean gains on acidifying cells "
    "and (ii) 0.045 Pg C from mean_k[min(ΔSIC_k,0)] ≤ min(mean_k ΔSIC_k, 0). "
    "Headline retains the inherited dissolution-loss field."
)

# ----- ramp vs step realisation -----
T = 31.0
def phi_step(tau): return 1.0 - np.exp(-T / tau)
def phi_ramp(tau): return 1.0 - (tau / T) * (1.0 - np.exp(-T / tau))
mic = -N22["by_SSP"]["585"]["headline"]["mic_dSOC_0_30_Pg_mid"]
env = N22["by_SSP"]["585"]["headline"]["mic_dSOC_0_30_Pg_envelope"]  # signed [lo, hi] more-neg to less-neg
transient = {"T_yr": T, "committed_mic_loss_Pg": mic}
for tau in (20, 50, 100):
    fs, fr_ = float(phi_step(tau)), float(phi_ramp(tau))
    transient[str(tau)] = dict(
        phi_step=fs, phi_ramp=fr_,
        mic_loss_step_Pg=mic * fs, mic_loss_ramp_Pg=mic * fr_,
        mic_loss_step_env_Pg=[-x * fs for x in env[::-1]],
        mic_loss_ramp_env_Pg=[-x * fr_ for x in env[::-1]],
    )
transient["source_note"] = (
    "τ ∈ {20, 50, 100} yr is the topsoil SOC turnover range assumed in the parent ensemble "
    "(soil_global/scripts/52_v10_aggregate.py:38, log-uniform 20–100 yr). It is an assumption, "
    "not a fitted value. Default realisation uses the linear-ramp solution for gradually accumulating "
    "2020–2050 forcing; the step-forcing φ=1−exp(−T/τ) is retained only as an upper bound in Fig. 4f. "
    "No carbonate turnover time is applied: dissolution under fertilizer-derived protons occurs on "
    "days-to-decades scales, whereas pedogenic re-precipitation after dissolution is millennial and "
    "is not used to scale the chemical term."
)

# ----- SSP5-8.5 fields used below -----
s = "585"
dph = D[f"dph_N_{s}"].astype(float); fr = D[f"fr_{s}"].astype(float); frc = np.clip(fr, 0, 1)
Nin = D["Nin_585"].astype(float)
valid = np.isfinite(cue) & np.isfinite(soc)
dsoc = np.where(valid, soc * EPS * 0.03 * dph / np.clip(cue, 0.05, None) * frc, np.nan)
nl = ens[f"N_loss_0_30_{s}"].astype(float)
hl = (fr > 0.01) & (dph < 0)
chn = hl & (iso == "CHN")

def pack(sel):
    return dict(chem_loss_Pg=-pg(nl, sel), mic_loss_Pg=-pg(dsoc, sel & valid),
                cropw_Mkm2=Mk(sel, frc),
                mean_pH=float(np.average(ph[sel], weights=(area * frc)[sel])) if sel.any() and np.isfinite(ph[sel]).any() else None,
                lat_min=float(lat[sel].min()) if sel.any() else None,
                lat_max=float(lat[sel].max()) if sel.any() else None)

china = {
    "total": pack(chn),
    "by_lat_band": {b: pack(chn & (band == b)) for b in ("Tropical", "Subtropical", "Temperate", "Boreal")},
    "by_pH_class": {k: pack(chn & c) for k, c in (("pH<6.5", ph < 6.5), ("6.5–7.5", (ph >= 6.5) & (ph <= 7.5)), ("pH>7.5", ph > 7.5))},
    "Qinling_Huaihe_33N": {
        "definition": "Conventional Qinling–Huaihe line taken as 33°N (Huaihe River ≈ 33–33.5°N; Qinling Mountains ≈ 33–34°N).",
        "south": pack(chn & (lat < 33)),
        "north": pack(chn & (lat >= 33)),
    },
    "sensitivity_32_34N": {"south_32": pack(chn & (lat < 32)), "north_32": pack(chn & (lat >= 32)),
                           "south_34": pack(chn & (lat < 34)), "north_34": pack(chn & (lat >= 34))},
}

# ----- fr threshold shares (both terms on acidifying-cropland mask) -----
fr_shares = []
for t in (0.01, 0.05, 0.1, 0.2, 0.3):
    m = (fr > t) & (dph < 0)
    ch, mi = -pg(nl, m), -pg(dsoc, m & valid)
    fr_shares.append(dict(fr_gt=t, chem_SIC_0_30_Pg=ch, mic_loss_Pg=mi, combined_Pg=ch + mi,
                          share_chem=ch / (ch + mi) if ch + mi else None, cropw_Mkm2=Mk(m, frc), gross_Mkm2=Mk(m)))

# ----- Egypt / Saudi intensities -----
intensities = {}
for c, name in (("EGY", "Egypt"), ("SAU", "Saudi Arabia")):
    sel = hl & (iso == c); ac = Mk(sel, frc); ch, mi = -pg(nl, sel), -pg(dsoc, sel & valid)
    intensities[c] = dict(name=name, chem_loss_Pg=ch, mic_loss_Pg=mi, cropw_Mkm2=ac,
                          intensity_total_MgC_ha=(ch + mi) / ac * 10 if ac else None,
                          intensity_chem_MgC_ha=ch / ac * 10 if ac else None,
                          intensity_mic_MgC_ha=mi / ac * 10 if ac else None)

# ----- spatial block bootstrap on national acidifying-cropland pH–CUE slopes -----
rng = np.random.default_rng(2026)

def ols_slope(x, y, w=None):
    if w is None:
        return float(stats.linregress(x, y).slope)
    X = np.column_stack([np.ones(len(x)), x]); sw = np.sqrt(w)
    beta = np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None)[0]
    return float(beta[1])

def block_boot(x, y, lo, la, block_deg, nrep=300, seed=2026):
    bid = (np.floor((lo + 180) / block_deg).astype(int) * 10000
           + np.floor((la + 90) / block_deg).astype(int))
    ub, inv = np.unique(bid, return_inverse=True)
    nb = len(ub)
    sl0 = ols_slope(x, y)
    rr = np.random.default_rng(seed)
    sl = []
    for _ in range(nrep):
        cnt = np.bincount(rr.integers(0, nb, nb), minlength=nb).astype(float)
        sl.append(ols_slope(x, y, cnt[inv]))
    sl = np.array(sl); se = float(sl.std(ddof=1))
    # iid se for inflation
    n = len(x)
    s_iid = float(stats.linregress(x, y).stderr)
    return dict(n_cells=int(n), n_blocks=int(nb), slope=sl0, se_block=se,
                ci95_pct=[float(np.percentile(sl, 2.5)), float(np.percentile(sl, 97.5))],
                se_iid=s_iid, n_eff=float(n * (s_iid / se) ** 2) if se > 0 else None,
                se_inflation=se / s_iid if s_iid else None, nrep=nrep, block_deg=block_deg)

grid_bb = {}
for code in ("CHN", "IND", "USA"):
    sel = hl & (iso == code) & np.isfinite(ph) & np.isfinite(cue)
    rec = {"n_cells": int(sel.sum())}
    rec["block2deg"] = block_boot(ph[sel], cue[sel], lon[sel], lat[sel], 2.0, 300, 2026)
    rec["block5deg"] = block_boot(ph[sel], cue[sel], lon[sel], lat[sel], 5.0, 300, 2027)
    med = float(np.median(Nin[sel]))
    rec["medianN_Mg_ha"] = med
    for lab, mk in (("Nin_ge_med", Nin >= med), ("Nin_lt_med", Nin < med)):
        s2 = sel & mk
        rec[lab] = {
            "block2deg": block_boot(ph[s2], cue[s2], lon[s2], lat[s2], 2.0, 300, 2030),
            "block5deg": block_boot(ph[s2], cue[s2], lon[s2], lat[s2], 5.0, 300, 2031),
        }
    grid_bb[code] = rec

# default for figures: 2° on national domains (India has only 23 blocks of 5°)
grid_bb["choice"] = {
    "fig5b_S7_block_deg": 2.0,
    "reason": "National domains are much smaller than the global cropland grid used in Fig. 4b (5°). "
              "At 5°, India has only 23 blocks (21–23 in nitrogen halves), which makes percentile intervals unstable; "
              "2° yields 96 (India), 208 (China) and 253 (United States) blocks. Fig. 4b remains 5°.",
}

# ----- CUE experiment table (verified citations; slopes computed only from published endpoints) -----
cue_experiments = [
    dict(key="Malik2018", citation="Malik et al. (2018)", doi="10.1038/s41467-018-05980-1",
         ref_n=28, design="UK land-use pH gradient (not a controlled acid/lime addition)",
         reports="CUE and carbon-cycling traits reorganised with land-use-driven pH; CUE and turnover increase as pH crosses a threshold near 6.2 toward neutrality.",
         numeric_slope=None,
         supports_beta_interval="qualitative: CUE increases toward neutrality, the mechanistic basis of the +0.03 prior. No numerical CUE–pH slope of +0.03 is reported; β_mid remains a Malik-centred assumption."),
    dict(key="Jones2019", citation="Jones et al. (2019)", doi="10.1016/j.soilbio.2019.107584",
         ref_n=54, design="Spatial survey of 970 agricultural soils (southwest Australia); 14C-CUE. Not a pH-manipulation experiment.",
         reports="Mean CUE 0.65; CUE declined below a breakpoint at pH 5.5, coinciding with soluble Al3+ becoming dominant.",
         numeric_slope=None,
         supports_beta_interval="directionally supports lower CUE in strongly acidic soils, but the response is threshold-like (not a linear +0.03 slope across the full pH range) and is a space-for-time survey."),
    dict(key="Horn2021", citation="Horn et al. (2021)", doi="10.1016/j.soilbio.2021.108392",
         ref_n=55, design="CaCl2+MgCl2 addition to the same 970 soils plus a residue × lime contrast; 14C-CUE. Base-cation addition, not a pure pH titration.",
         reports="Base cations increased CUE by up to 20% at pHCa < 4.7; MBC increased in nil-limed (pHCa 4.6) but not limed (pHCa 6.2) soils.",
         numeric_slope=None,
         supports_beta_interval="supports a positive CUE response when acidity stress is alleviated in very acidic soils; does not yield a whole-range linear slope."),
    dict(key="Schroeder2024", citation="Schroeder et al. (2024)", doi="10.1016/j.soilbio.2024.109342",
         ref_n=56, design="Long-term field liming at three European sites, plus immediate laboratory liming; 18O-CUE.",
         reports="Site-specific signs and a U-shaped CUE–pH curve with lowest CUE near pHH2O 6.4. Jyndevad: pH 4.5→7.3, CUE 0.46→0.28. Versailles: 5.5→8.6, CUE 0.73→0.85. Dürnast: 6.5→7.8, CUE 0.34→0.42. Immediate lab liming followed the same directions.",
         numeric_slope={"Jyndevad": (0.28 - 0.46) / (7.3 - 4.5), "Versailles": (0.85 - 0.73) / (8.6 - 5.5), "Durnast": (0.42 - 0.34) / (7.8 - 6.5)},
         supports_beta_interval="mixed. Versailles (+0.039) and Dürnast (+0.062) two-point slopes sit near or slightly above the 0.015–0.05 interval; Jyndevad is opposite in sign (−0.064) across a wide acidic-to-neutral shift. Motivates the unimodal priors."),
    dict(key="MoranRodas2023", citation="Moran-Rodas et al. (2023)", doi="10.1007/s00374-023-01722-8",
         ref_n=57, design="6-week incubation: lime added to a tropical acidic Acrisol with maize litter, versus a neighbouring Nitisol.",
         reports="Total CUE (including residues) decreased as pH increased; CUE of microbial biomass was similar across soils. Litter mineralisation and priming increased with pH.",
         numeric_slope=None,
         supports_beta_interval="does not support a positive linear CUE–pH slope in this tropical acidic soil (CUE fell as pH rose)."),
    dict(key="Li2021", citation="Li et al. (2021)", doi="10.1186/s13717-021-00309-1",
         ref_n=58, design="Field elemental-sulfur acidification of a meadow steppe (eight S levels). CUE estimated from ecoenzymatic stoichiometry, not 18O or 14C.",
         reports="S-induced acidification shifted microbes from N to C limitation and increased estimated CUE, which the authors interpret as counteracting metal stress.",
         numeric_slope=None,
         supports_beta_interval="opposite in sign to the physiological prior (estimated CUE rose as pH fell). Not a direct CUE assay."),
]
for row in cue_experiments:
    if isinstance(row.get("numeric_slope"), dict):
        row["numeric_slope"] = {k: float(v) for k, v in row["numeric_slope"].items()}

# ----- assemble -----
out = deepcopy(N22)
out["version"] = "v23"
out["chem_loss_vs_net_diagnosis"] = chem_diag
out["transient_585_v23"] = transient
out["climate_band_definition"] = climate_band_definition
out["china_splits_585"] = china
out["fr_threshold_shares_585"] = fr_shares
out["egypt_saudi_intensity_585"] = intensities
out["grid_block_bootstrap_585"] = grid_bb
out["cue_experiment_table"] = cue_experiments
# keep v22 keys; headline numbers unchanged
dst = ROOT / "numbers_v23.json"
dst.write_text(json.dumps(out, indent=1, ensure_ascii=False))
(ROOT / "out/v23/numbers_v23.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))

# prints
r = lambda x: None if x is None else round(float(x), 4)
print("DIAGNOSIS")
for s, d in chem_diag.items():
    if s == "note": continue
    print(s, {k: r(v) if isinstance(v, float) else v for k, v in d.items() if k != "parent_definition"})
print("RAMP", {k: {a: r(b) if isinstance(b, float) else b for a, b in v.items()} if isinstance(v, dict) else v
               for k, v in transient.items() if k != "source_note"})
print("FR shares", [(d["fr_gt"], r(d["chem_SIC_0_30_Pg"]), r(d["mic_loss_Pg"]), r(d["share_chem"])) for d in fr_shares])
print("CHINA QH", {k: {a: r(b) for a, b in v.items() if isinstance(b, float)} for k, v in china["Qinling_Huaihe_33N"].items() if k != "definition"})
print("EGY/SAU", intensities)
print("GRID BB 2deg", {c: (r(grid_bb[c]["block2deg"]["slope"]), [r(x) for x in grid_bb[c]["block2deg"]["ci95_pct"]], grid_bb[c]["block2deg"]["n_blocks"]) for c in ("CHN","IND","USA")})
print("GRID BB 5deg", {c: (r(grid_bb[c]["block5deg"]["slope"]), [r(x) for x in grid_bb[c]["block5deg"]["ci95_pct"]], grid_bb[c]["block5deg"]["n_blocks"]) for c in ("CHN","IND","USA")})
print("wrote", dst)
