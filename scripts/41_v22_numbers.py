#!/usr/bin/env python3
"""v22 numbers on the corrected basis.
- ΔpH = Huang eq.(3) N-driven field: −0.06·Nin + 0.11 where f_crop>0.01, else 0 (persisted per SSP).
- Microbial ΔSOC_j = SOC_j · ε · β·ΔpH_j / CUE_j · f_crop,j  (cropland-weighted, like the chemical N_loss raster).
- Chemical N_loss_* rasters unchanged (already × clip(f_crop)).
- Areas: gross cell area AND cropland-weighted area (A_j·f_crop,j).
Writes: out/v22/*.npz|json, /workspace/soil_microbe/numbers_v22.json. Never touches v21 outputs.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
from scipy import stats
import rasterio

ROOT = Path("/workspace/soil_microbe"); SG = Path("/workspace/soil_global")
O22 = ROOT / "out" / "v22"; O22.mkdir(parents=True, exist_ok=True)
mask = np.load(SG / "out/v4/mask.npy"); H, W = mask.shape
latc = 90 - (np.arange(H) + .5) / 6
area = ((111.32 / 6) ** 2 * np.cos(np.deg2rad(latc))[:, None] * np.ones((1, W)) * 100)[mask]  # ha
ens = np.load(SG / "out/v10/ens_maps.npz")
ENS10 = json.load(open(SG / "paper/packages/Global_Soil_Carbon_v14_package/numbers/out_v10/ensemble_v10.json"))
cue = np.load(ROOT / "data_aligned/cue_tao2023_10am.npz")["cue"].astype(float)
fp = np.load(ROOT / "data_aligned/fung_prop_yu2022_10am.npz")["fung_prop"].astype(float)
geo = np.load(ROOT / "data_aligned/cell_geo_meta.npz"); iso = geo["iso"]; lon = geo["lon"].astype(float); lat = geo["lat"].astype(float); lat_band = geo["lat_band"]
ph = ens["p_ph_0_30"].astype(float); soc = ens["p_soc_0_30"].astype(float)
NUM3 = json.load(open(ROOT / "out/numbers_v03.json")); EXP9 = json.load(open(ROOT / "out/experiment_results_v09.json"))
EPS_MID = NUM3["elasticity"]["mid_MAT_partial"]
SL = {"low": .015, "mid": .03, "high": .05}; EP = {"eps_low": .5, "eps_mid": EPS_MID, "eps_high": 1.5}
SSPs = ["126", "245", "370", "585"]; LBL = {"126": "SSP1-2.6", "245": "SSP2-4.5", "370": "SSP3-7.0", "585": "SSP5-8.5"}
NAMES = {"CHN": "China", "IND": "India", "USA": "United States", "PAK": "Pakistan", "EGY": "Egypt", "FRA": "France",
         "TUR": "Turkey", "ESP": "Spain", "SAU": "Saudi Arabia", "CAN": "Canada", "ITA": "Italy", "DEU": "Germany",
         "IDN": "Indonesia", "GBR": "United Kingdom", "IRN": "Iran", "BRA": "Brazil", "MEX": "Mexico", "BGD": "Bangladesh",
         "VNM": "Vietnam", "POL": "Poland", "UKR": "Ukraine", "RUS": "Russia", "ARG": "Argentina", "AUS": "Australia",
         "UZB": "Uzbekistan", "IRQ": "Iraq", "MAR": "Morocco", "SYR": "Syria", "KAZ": "Kazakhstan", "THA": "Thailand",
         "NLD": "Netherlands", "BEL": "Belgium", "HUN": "Hungary", "ROU": "Romania", "ZAF": "South Africa", "JPN": "Japan",
         "KOR": "South Korea", "PHL": "Philippines", "MYS": "Malaysia", "NZL": "New Zealand", "CHL": "Chile", "COL": "Colombia",
         "PER": "Peru", "VEN": "Venezuela", "NOR": "Norway", "SDN": "Sudan", "ETH": "Ethiopia", "KEN": "Kenya", "TCD": "Chad",
         "AFG": "Afghanistan", "TKM": "Turkmenistan", "GRC": "Greece", "PRT": "Portugal", "AUT": "Austria", "CZE": "Czechia",
         "DNK": "Denmark", "SWE": "Sweden", "IRL": "Ireland", "NPL": "Nepal", "LKA": "Sri Lanka", "MMR": "Myanmar"}
nm = lambda c: NAMES.get(str(c), str(c))

def pg(v, sel): return float(np.sum(np.nan_to_num(v)[sel] * area[sel]) * 1e-9)
def Mkm2(sel, w=None): return float((area[sel] * (1.0 if w is None else w[sel])).sum() / 1e8)

def load_N(s):
    z = np.load(SG / f"out/v10/Nin_{s}_2020_2050.npz"); return z["Nin"].astype(float), z["fr"].astype(float)

# ---------- 1) persist ΔpH rasters
dph_store = {}
for s in SSPs:
    Nin, fr = load_N(s)
    dph_store[f"dph_N_{s}"] = np.where(fr > 0.01, -0.06 * Nin + 0.11, 0.0).astype(np.float32)
    dph_store[f"fr_{s}"] = fr.astype(np.float32); dph_store[f"Nin_{s}"] = Nin.astype(np.float32)
np.savez_compressed(O22 / "dph_N_huang_eq3_v22.npz", **dph_store,
                    note=np.array("dph_N_{s}=-0.06*Nin+0.11 where fr>0.01 else 0; Nin cumulative 2020-2050 Mg N per cropland ha (IMAGE/ISIMIP3b); fr mean cropland fraction"))

def mic_field(dph, fr, slope=SL["mid"], eps=EPS_MID, dcue=None):
    valid = np.isfinite(cue) & np.isfinite(dph) & np.isfinite(soc)
    dc = slope * dph if dcue is None else dcue
    return np.where(valid, soc * eps * dc / np.clip(cue, .05, None) * np.clip(fr, 0, 1), np.nan), valid

def countries(dual, dsoc, nl030, frc, n=15):
    rows = []
    for c in np.unique(iso[dual]):
        if c == "UNK": continue
        sel = dual & (iso == c) & np.isfinite(dsoc) & np.isfinite(nl030)
        if sel.sum() < 10: continue
        mi, ch = -pg(dsoc, sel), -pg(nl030, sel); ag, ac = Mkm2(sel), Mkm2(sel, frc)
        rows.append(dict(iso=str(c), name=nm(c), chem_loss_Pg=ch, mic_loss_Pg=mi, total_loss_Pg=mi + ch,
                         area_gross_Mkm2=ag, area_cropw_Mkm2=ac, n_cells=int(sel.sum()),
                         intensity_cropw_MgC_ha=dict(chem=ch / ac * 10, mic=mi / ac * 10, total=(mi + ch) / ac * 10) if ac > 0 else None))
    rows.sort(key=lambda r: -r["total_loss_Pg"])
    for i, r in enumerate(rows): r["rank"] = i + 1
    return rows

results, maps585 = {}, {}
for s in SSPs:
    Nin, fr = load_N(s); frc = np.clip(fr, 0, 1); dph = dph_store[f"dph_N_{s}"].astype(float)
    nl030 = ens[f"N_loss_0_30_{s}"].astype(float); nl200 = ens[f"N_loss_0_200_{s}"].astype(float); nnet = ens[f"N_net_0_30_{s}"].astype(float)
    dsoc, valid = mic_field(dph, fr)
    crop = fr > 0.01; acid = dph < 0; alk = crop & (dph > 0); hl = crop & acid
    dual = hl & valid & (dsoc < 0) & (nl030 < 0); single = hl & ~dual
    sens = {}
    for a, sv in SL.items():
        for b, ev in EP.items():
            d_, _ = mic_field(dph, fr, sv, ev); sens[f"{a}_{b}"] = dict(slope=sv, eps=ev, headline_microbial_dSOC_Pg=pg(d_, hl & valid))
    env = [min(v["headline_microbial_dSOC_Pg"] for v in sens.values()), max(v["headline_microbial_dSOC_Pg"] for v in sens.values())]
    chem = -pg(nl030, hl); mic = pg(dsoc, hl); comb = chem - mic
    dchem, dmic = -pg(nl030, dual), pg(dsoc, dual); schem, smic = -pg(nl030, single), pg(dsoc, single)
    # 10-fold relative width (same approximation as v17: all-land p05/p95 relative to mean)
    fold = {}
    for lay, val in (("0_30", chem), ("0_200", -pg(nl200, hl))):
        e = ENS10["N"][s][f"loss_{lay}"]; m = abs(e["mean"])
        fold[lay] = dict(central=val, low=val * abs(e["p95"]) / m, high=val * abs(e["p05"]) / m)
    rows = countries(dual, dsoc, nl030, frc)
    clim = {}
    for c in [r["iso"] for r in rows[:2]]:
        clim[c] = [dict(band=b, area_gross_Mkm2=Mkm2(dual & (iso == c) & (lat_band == b)),
                        mic_loss_Pg=-pg(dsoc, dual & (iso == c) & (lat_band == b)), chem_loss_Pg=-pg(nl030, dual & (iso == c) & (lat_band == b)))
                   for b in ("Tropical", "Subtropical", "Temperate", "Boreal")]
    results[s] = dict(
        label=LBL[s],
        headline=dict(chem_SIC_loss_0_30_Pg=chem, chem_SIC_loss_0_200_Pg=-pg(nl200, hl), chem_fold_interval=fold,
                      mic_dSOC_0_30_Pg_mid=mic, mic_dSOC_0_30_Pg_envelope=env, combined_loss_0_30_Pg=comb,
                      share_chem=chem / comb, share_mic=-mic / comb,
                      dph_mean_headline_areaw=float(np.average(dph[hl], weights=(area * frc)[hl])),
                      dcue_mean=float(np.nanmean((SL["mid"] * dph)[hl & valid]))),
        partition=dict(dual_chem=dchem, dual_mic_loss=-dmic, dual_total=dchem - dmic, single_chem=schem, single_mic_loss=-smic,
                       single_total=schem - smic, dual_share_of_combined=(dchem - dmic) / comb,
                       dual_share_of_chem=dchem / chem, dual_share_of_mic=dmic / mic if mic else None),
        areas=dict(headline_gross_Mkm2=Mkm2(hl), headline_cropw_Mkm2=Mkm2(hl, frc), dual_gross_Mkm2=Mkm2(dual), dual_cropw_Mkm2=Mkm2(dual, frc),
                   single_gross_Mkm2=Mkm2(single), single_cropw_Mkm2=Mkm2(single, frc),
                   cropland_gross_Mkm2=Mkm2(crop), cropland_cropw_Mkm2=Mkm2(crop, frc), alk_gross_Mkm2=Mkm2(alk), alk_cropw_Mkm2=Mkm2(alk, frc),
                   n_headline=int(hl.sum()), n_dual=int(dual.sum())),
        tableS1_restructured=dict(
            headline_dph_lt0=dict(mic=mic, chem_loss=chem, chem_net=pg(nnet, hl), cropw_Mkm2=Mkm2(hl, frc)),
            alkalinizing_dph_gt0=dict(mic=pg(dsoc, alk & valid), chem_loss=-pg(nl030, alk), chem_net=pg(nnet, alk), cropw_Mkm2=Mkm2(alk, frc)),
            all_cropland_net=dict(mic=pg(dsoc, crop & valid), chem_net=pg(nnet, crop), chem_loss=-pg(nl030, crop)),
            all_land_check=dict(mic=pg(dsoc, valid), chem_loss=-pg(nl030, np.ones_like(valid)), chem_net=pg(nnet, np.ones_like(valid))),
            note="With eq.(3) ΔpH=0 off cropland, All land ≡ Cropland and Acidifying ≡ Headline; table restructured as headline (ΔpH<0) vs alkalinizing (ΔpH>0, intercept artefact) vs net cropland."),
        sensitivity_grid=sens,
        countries_top15=rows[:15], country_IND=next((r for r in rows if r["iso"] == "IND"), None), country_CHN=next((r for r in rows if r["iso"] == "CHN"), None),
        climate_x_top2=clim,
        Nin=dict(crop_mean_cropw_Mg_ha=float(np.average(Nin[crop], weights=(area * frc)[crop])),
                 frac_cropw_below_1p83=float((area * frc)[crop & (Nin < 0.11 / .06)].sum() / (area * frc)[crop].sum()),
                 total_N_Tg=float(np.sum((Nin * area * frc)[crop]) * 1e-6),
                 CHN=dict(Nin_cropw=float(np.average(Nin[crop & (iso == "CHN")], weights=(area * frc)[crop & (iso == "CHN")])), cropw_Mkm2=Mkm2(crop & (iso == "CHN"), frc),
                          total_N_Tg=float(np.sum((Nin * area * frc)[crop & (iso == "CHN")]) * 1e-6)),
                 IND=dict(Nin_cropw=float(np.average(Nin[crop & (iso == "IND")], weights=(area * frc)[crop & (iso == "IND")])), cropw_Mkm2=Mkm2(crop & (iso == "IND"), frc),
                          total_N_Tg=float(np.sum((Nin * area * frc)[crop & (iso == "IND")]) * 1e-6)),
                 USA=dict(Nin_cropw=float(np.average(Nin[crop & (iso == "USA")], weights=(area * frc)[crop & (iso == "USA")])), cropw_Mkm2=Mkm2(crop & (iso == "USA"), frc))),
    )
    if s == "585":
        frt = []
        for t in (0.01, 0.05, 0.10, 0.20, 0.30):
            m_ = (fr > t) & acid & valid
            d_ = m_ & (dsoc < 0) & (nl030 < 0)
            frt.append(dict(fr_gt=t, mic_dSOC_Pg=pg(dsoc, m_), chem_SIC_0_30_Pg=-pg(nl030, m_), headline_cropw_Mkm2=Mkm2(m_, frc), headline_gross_Mkm2=Mkm2(m_),
                            dual_mic=pg(dsoc, d_), dual_chem=-pg(nl030, d_)))
        results[s]["fr_threshold_sensitivity"] = frt
        maps585 = dict(dph=dph, dsoc=dsoc, nl030=nl030, hl=hl, dual=dual, fr=fr, Nin=Nin, valid=valid, alk=alk, crop=crop)

# ---------- maps for figures
m = maps585
dMA = ens["dMA_585"].astype(np.float32); dPO = ens["dPO_585"].astype(np.float32)
np.savez_compressed(O22 / "maps_v22_ssp585.npz", cue=cue.astype(np.float32), fung_prop=fp.astype(np.float32), ph=ph.astype(np.float32),
                    dph=m["dph"].astype(np.float32), dcue=(SL["mid"] * m["dph"]).astype(np.float32), dsoc_mic=m["dsoc"].astype(np.float32),
                    chem_sic_loss_0_30=(-m["nl030"]).astype(np.float32), headline=m["hl"], dual=m["dual"], crop=m["crop"], alk=m["alk"],
                    fr=m["fr"].astype(np.float32), Nin=m["Nin"].astype(np.float32), dMA=dMA, dPO=dPO, area=area)
r585 = results["585"]; hl = m["hl"]; valid = m["valid"]; dph = m["dph"]; fr = m["fr"]; frc = np.clip(fr, 0, 1); nl030 = m["nl030"]

# ---------- parent dMA/dPO on new headline (Fig S3)
r585["parent_dMAOC_Pg_headline"] = pg(ens["dMA_585"].astype(float), hl); r585["parent_dPOC_Pg_headline"] = pg(ens["dPO_585"].astype(float), hl)

# ---------- 2a piecewise / unimodal prior (integrated along pH0→pH0+ΔpH), SSP5-8.5
def piecewise_dcue(ph0, d, opt, b_above, b_below=0.03):
    ph1 = ph0 + d
    return b_below * (np.minimum(ph1, opt) - np.minimum(ph0, opt)) + b_above * (np.maximum(ph1, opt) - np.maximum(ph0, opt))
pclass = {"pH<6.5": ph < 6.5, "6.5–7.5": (ph >= 6.5) & (ph <= 7.5), "pH>7.5": ph > 7.5}
def split(dsoc_, dual_):
    return {k: dict(mic_dSOC_Pg=pg(dsoc_, hl & valid & c), chem_loss_Pg=-pg(nl030, hl & c), cropw_Mkm2=Mkm2(hl & c, frc),
                    dual_cropw_Mkm2=Mkm2(dual_ & c, frc), dual_mic_Pg=pg(dsoc_, dual_ & c), dual_chem_Pg=-pg(nl030, dual_ & c)) for k, c in pclass.items()}
pw = {"linear_beta+0.03": dict(mic_dSOC_Pg=r585["headline"]["mic_dSOC_0_30_Pg_mid"], dual_cropw_Mkm2=r585["areas"]["dual_cropw_Mkm2"],
                               dual_gross_Mkm2=r585["areas"]["dual_gross_Mkm2"], by_pH_class=split(m["dsoc"], m["dual"]))}
for opt in (6.5, 7.0):
    for ba in (0.0, -0.03):
        dc = piecewise_dcue(ph, dph, opt, ba)
        d_, _ = mic_field(dph, fr, dcue=dc)
        du = hl & valid & (d_ < 0) & (nl030 < 0)
        pw[f"pHopt{opt}_beta_above{ba:+.2f}"] = dict(mic_dSOC_Pg=pg(d_, hl & valid), mic_loss_cells_Pg=pg(np.minimum(d_, 0), hl & valid),
                                                    mic_gain_cells_Pg=pg(np.maximum(d_, 0), hl & valid),
                                                    dual_cropw_Mkm2=Mkm2(du, frc), dual_gross_Mkm2=Mkm2(du), dual_chem_Pg=-pg(nl030, du),
                                                    by_pH_class=split(d_, du))
pw["headline_pH_class_share_cropw"] = {k: Mkm2(hl & c, frc) / r585["areas"]["headline_cropw_Mkm2"] for k, c in pclass.items()}
pw["note"] = "ΔCUE integrated piecewise from background pH0 (ensemble 0–30 cm) to pH0+ΔpH: β=+0.03 below pH_opt, β_above above. Dual-hit = headline ∩ microbial loss ∩ chemical loss."

# ---------- 2b transient vs committed
tr = {}
for tau in (20, 50, 100):
    f = 1 - np.exp(-31 / tau)
    tr[str(tau)] = dict(realized_fraction=f, mic_loss_mid_Pg=-r585["headline"]["mic_dSOC_0_30_Pg_mid"] * f,
                        mic_loss_env_Pg=[-x * f for x in r585["headline"]["mic_dSOC_0_30_Pg_envelope"][::-1]],
                        combined_if_chem_committed_Pg=r585["headline"]["chem_SIC_loss_0_30_Pg"] - r585["headline"]["mic_dSOC_0_30_Pg_mid"] * f)
tr["source_note"] = ("τ ∈ {20, 50, 100} yr spans the 0–30 cm SOC turnover prior already used in the parent ensemble "
                     "(soil_global/scripts/52_v10_aggregate.py:38, log-uniform 20–100 yr, an assumption of that project). "
                     "No new literature value is introduced here. The chemical SIC term is equally an equilibrium (committed) quantity; "
                     "parent prior τ_SIC 1000–10000 yr would make its 31-yr realized fraction 0.3–3%, which is NOT applied in the headline.")
tr["chem_realized_fraction_tauSIC_1000_10000"] = [1 - np.exp(-31 / 1000), 1 - np.exp(-31 / 10000)]

# ---------- 2c spatial block bootstrap of cropland partial pH–CUE slope
with rasterio.open(SG / "data/wc2.1_10m_bio/wc2.1_10m_bio_1.tif") as src:
    mat = src.read(1).astype(float)[mask]; mat[mat < -100] = np.nan
with rasterio.open(SG / "data/wc2.1_10m_bio/wc2.1_10m_bio_12.tif") as src:
    mapa = src.read(1).astype(float)[mask]; mapa[mapa < 0] = np.nan
crop585 = fr > 0.01
mm = crop585 & np.isfinite(cue) & np.isfinite(ph) & np.isfinite(mat) & np.isfinite(mapa) & np.isfinite(soc) & (soc > 1) & (mapa > 0)
Xall = {"pH": ph[mm], "MAT": mat[mm], "logMAP": np.log(mapa[mm]), "logSOC": np.log(soc[mm])}; yv = cue[mm]
lo_, la_ = lon[mm], lat[mm]
def partial_slope(cov, w=None):
    X = np.column_stack([np.ones(len(yv))] + [Xall[c] for c in cov])
    if w is None:
        beta = np.linalg.lstsq(X, yv, rcond=None)[0]
    else:
        sw = np.sqrt(w); beta = np.linalg.lstsq(X * sw[:, None], yv * sw, rcond=None)[0]
    return beta[1]
rngb = np.random.default_rng(2026)
boot = {"n_cells": int(mm.sum())}
for drop in ("none", "MAT", "logMAP", "logSOC"):
    cov = ["pH"] + [c for c in ("MAT", "logMAP", "logSOC") if c != drop]
    b0 = partial_slope(cov)
    X = np.column_stack([np.ones(len(yv))] + [Xall[c] for c in cov]); res_ = yv - X @ np.linalg.lstsq(X, yv, rcond=None)[0]
    XtXi = np.linalg.inv(X.T @ X); se_iid = float(np.sqrt(res_.var(ddof=X.shape[1]) * XtXi[1, 1]))
    out = dict(partial_pH_slope=float(b0), se_iid=se_iid, ci95_iid=[b0 - 1.96 * se_iid, b0 + 1.96 * se_iid])
    for bs in (2.0, 5.0):
        bid = (np.floor((lo_ + 180) / bs).astype(int) * 1000 + np.floor((la_ + 90) / bs).astype(int))
        ub, inv = np.unique(bid, return_inverse=True); nb = len(ub)
        sl = []
        for _ in range(300):
            cnt = np.bincount(rngb.integers(0, nb, nb), minlength=nb).astype(float)
            sl.append(partial_slope(cov, cnt[inv]))
        sl = np.array(sl); se_b = float(sl.std(ddof=1))
        out[f"block{int(bs)}deg"] = dict(n_blocks=int(nb), se=se_b, ci95_pct=[float(np.percentile(sl, 2.5)), float(np.percentile(sl, 97.5))],
                                        n_eff=float(len(yv) * (se_iid / se_b) ** 2), se_inflation=se_b / se_iid)
    boot[drop] = out
# ---------- 2e ΔpH>0 vs <0 cells (intercept artefact)
art = {}
for s in SSPs:
    t = results[s]["tableS1_restructured"]; a = results[s]["areas"]
    art[s] = dict(alk_cropw_Mkm2=a["alk_cropw_Mkm2"], alk_share_of_cropland_cropw=a["alk_cropw_Mkm2"] / a["cropland_cropw_Mkm2"],
                  alk_mic_gain_Pg=t["alkalinizing_dph_gt0"]["mic"], alk_chem_net_Pg=t["alkalinizing_dph_gt0"]["chem_net"],
                  headline_mic=t["headline_dph_lt0"]["mic"], headline_chem_loss=t["headline_dph_lt0"]["chem_loss"],
                  net_cropland_mic=t["all_cropland_net"]["mic"], net_cropland_chem=t["all_cropland_net"]["chem_net"],
                  max_intercept_dph=0.11, Nin_threshold_Mg_ha=0.11 / 0.06)
# ---------- prior vs observed substitution (linear rescale under the same corrected ΔpH field)
cf = EXP9["counterfactual_diagnostic_mic_Pg"]; hm = r585["headline"]["mic_dSOC_0_30_Pg_mid"]
cfv = dict(headline_mid_prior_Pg=hm, tao_site_slope=cf["tao_site_slope"], site_ratio=cf["site_over_Malik_ratio"], site_rescaled_Pg=hm * cf["site_over_Malik_ratio"],
           cropland_partial_slope=cf["cropland_partial_slope"], partial_ratio=cf["partial_over_Malik_ratio"], partial_rescaled_Pg=hm * cf["partial_over_Malik_ratio"],
           combined_with_site_slope_Pg=r585["headline"]["chem_SIC_loss_0_30_Pg"] - hm * cf["site_over_Malik_ratio"],
           combined_with_partial_slope_Pg=r585["headline"]["chem_SIC_loss_0_30_Pg"] - hm * cf["partial_over_Malik_ratio"])
# ---------- grid regional diagnostics on new dual (top two countries)
def boot_slope(x, y, nboot=800, seed=0):
    ok = np.isfinite(x) & np.isfinite(y); x, y = x[ok], y[ok]
    if len(x) < 8: return None
    s_ = stats.linregress(x, y); rr = np.random.default_rng(seed); n = len(x)
    bs = [stats.linregress(x[i], y[i]).slope for i in (rr.integers(0, n, n) for _ in range(nboot))]
    return dict(n=int(n), slope=float(s_.slope), r=float(s_.rvalue), ci95=[float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))])
rngd = np.random.default_rng(42); dual = m["dual"]; Nin = m["Nin"]; grid_reg = {}
for c in ("CHN", "IND", "USA"):
    sel = dual & (iso == c) & np.isfinite(ph) & np.isfinite(cue)
    idx = np.where(sel)[0]; idx = rngd.choice(idx, min(8000, len(idx)), replace=False)
    grid_reg[f"ISO_{c}_dualhit_pH_CUE"] = boot_slope(ph[idx], cue[idx], seed=70)
    if sel.sum() >= 100:
        med = float(np.median(Nin[sel]))
        for lab, mk in (("Nin_ge_med", Nin >= med), ("Nin_lt_med", Nin < med)):
            ii = np.where(sel & mk)[0]; ii = rngd.choice(ii, min(6000, len(ii)), replace=False)
            grid_reg[f"ISO_{c}_dualhit_{lab}_pH_CUE"] = boot_slope(ph[ii], cue[ii], seed=90); grid_reg[f"ISO_{c}_dualhit_{lab}_medianN"] = med
# ---------- regional diag: Sahel / Midwest / W Europe / NCP / India / Indo-Gangetic
boxes = dict(Sahel=(-18, 40, 8, 18), US_Midwest=(-100, -80, 36, 48), W_Europe=(-5, 15, 43, 55), N_China_Plain=(110, 122, 32, 41), India=(68, 90, 6, 36))
reg = {}
for k, (x0, x1, y0, y1) in boxes.items():
    sel = crop585 & (lon > x0) & (lon < x1) & (lat > y0) & (lat < y1)
    hsel = hl & sel
    reg[k] = dict(Nin_cropw=float(np.average(Nin[sel], weights=(area * frc)[sel])), frac_acid_cropw=Mkm2(hsel, frc) / Mkm2(sel, frc),
                  dph_mean_cropw=float(np.average(dph[sel], weights=(area * frc)[sel])), chem_loss_Pg=-pg(nl030, hsel), mic_loss_Pg=-pg(m["dsoc"], hsel & valid),
                  mean_pH=float(np.average(ph[sel][np.isfinite(ph[sel])], weights=(area * frc)[sel][np.isfinite(ph[sel])])),
                  chem_intensity_MgC_ha_crop=-pg(nl030, hsel) / max(Mkm2(hsel, frc), 1e-9) * 10, mic_intensity_MgC_ha_crop=-pg(m["dsoc"], hsel & valid) / max(Mkm2(hsel, frc), 1e-9) * 10)
# ---------- eq.12 fungal map check
eq12 = dict(found_in_v21_figs=False, note=("Δf_j = β_F·ΔpH_j map existed only in early v02 SI (figs/v02, script 02 FigS5 ΔF:B vs ΔMAOC scatter); "
            "v21 Figs/SI contain no Δf map or Pg from it (39_v21 has no dfung usage). Recommend dropping eq.12 or stating it is not used."))

def clean(o):
    if isinstance(o, dict): return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [clean(v) for v in o]
    if isinstance(o, np.generic): return o.item()
    return o
out = dict(version="v22", basis="Huang eq.(3) N-driven ΔpH (fr>0.01) for microbial term and masks; microbial ΔSOC × f_crop; areas gross and cropland-weighted",
           elasticity_mid=EPS_MID, malik_slopes=SL, by_SSP=results, piecewise_prior_585=pw, transient_585=tr, block_bootstrap_cropland_partial=boot,
           intercept_artifact=art, prior_vs_observed_585=cfv, grid_regional_diagnostics_585=grid_reg, regional_diag_585=reg, eq12_check=eq12,
           inputs=dict(dph="out/v22/dph_N_huang_eq3_v22.npz", chem="soil_global/out/v10/ens_maps.npz N_loss_*", soc="ens_maps p_soc_0_30", cue="Tao 2023 10′",
                       fold_widths="Global_Soil_Carbon_v14_package/numbers/out_v10/ensemble_v10.json N.{s}.loss_*"))
(ROOT / "numbers_v22.json").write_text(json.dumps(clean(out), indent=1, ensure_ascii=False))
(O22 / "numbers_v22.json").write_text(json.dumps(clean(out), indent=1, ensure_ascii=False))
print("wrote numbers_v22.json")
