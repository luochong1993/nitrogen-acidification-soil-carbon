#!/usr/bin/env python3
"""audit_v22: diagnostic recomputation only. Reads existing inputs; writes ONLY to audit_v22/.
Variants (SSP-wise):
  orig   : as shipped (ΔpH = ens_maps dph_{s} [climate-driven 2081-2100 pH change], no f_crop on microbial)
  A_fcrop: orig ΔpH, microbial term × f_crop
  B_huang: Huang N-driven ΔpH (eq 3, fr>0.01), no f_crop on microbial
  AB     : Huang ΔpH + microbial × f_crop   (= what Methods eq 3/4/9/10 describe, consistently weighted)
"""
import json
from pathlib import Path
import numpy as np
R = Path('/workspace/soil_microbe'); SG = Path('/workspace/soil_global'); OUT = R / 'audit_v22'
mask = np.load(SG / 'out/v4/mask.npy'); H, W = mask.shape
lat = 90 - (np.arange(H) + .5) / 6
area = ((111.32 / 6) ** 2 * np.cos(np.deg2rad(lat))[:, None] * np.ones((1, W)) * 100)[mask]  # ha
ens = np.load(SG / 'out/v10/ens_maps.npz')
cue = np.load(R / 'data_aligned/cue_tao2023_10am.npz')['cue'].astype(float)
soc = ens['p_soc_0_30'].astype(float)
iso = np.load(R / 'data_aligned/cell_geo_meta.npz')['iso']
NUM = json.load(open(R / 'out/numbers_v03.json'))
EPS_MID = NUM['elasticity']['mid_MAT_partial']
SL = {'low': .015, 'mid': .03, 'high': .05}; EP = {'eps_low': .5, 'eps_mid': EPS_MID, 'eps_high': 1.5}
lon_v, lat_v = [a[mask] for a in np.meshgrid(np.linspace(-180 + 1/12, 180 - 1/12, W), np.linspace(90 - 1/12, -90 + 1/12, H))]

def pg(v, sel): return float(np.sum(np.nan_to_num(v)[sel] * area[sel]) * 1e-9)
def Mkm2(sel, w=None): return float((area[sel] * (1 if w is None else w[sel])).sum() / 1e8)

def run(s, variant):
    z = np.load(SG / f'out/v10/Nin_{s}_2020_2050.npz'); Nin = z['Nin'].astype(float); fr = z['fr'].astype(float)
    frc = np.clip(fr, 0, 1)
    dph = ens[f'dph_{s}'].astype(float) if variant in ('orig', 'A_fcrop') else np.where(fr > 0.01, -0.06 * Nin + 0.11, 0.0)
    wmic = frc if variant in ('A_fcrop', 'AB') else 1.0
    nl030 = ens[f'N_loss_0_30_{s}'].astype(float); nl200 = ens[f'N_loss_0_200_{s}'].astype(float)
    valid = np.isfinite(cue) & np.isfinite(dph) & np.isfinite(soc)
    def dsoc_f(sl, ep): return np.where(valid, soc * ep * (sl * dph) / np.clip(cue, .05, None) * wmic, np.nan)
    dsoc = dsoc_f(SL['mid'], EP['eps_mid'])
    crop = fr > 0.01; acid = dph < 0; hl = crop & acid
    dual = hl & valid & (dsoc < 0) & (nl030 < 0)
    grid = [pg(dsoc_f(SL[a], EP[b]), hl & valid) for a in SL for b in EP]
    chem = -pg(nl030, hl); mic = pg(dsoc, hl); dchem = -pg(nl030, dual); dmic = pg(dsoc, dual)
    out = dict(
        chem_0_30=chem, chem_0_200=-pg(nl200, hl), mic_mid=mic, mic_env=[min(grid), max(grid)],
        combined=chem - mic, mic_share=-mic / (chem - mic) if chem - mic else None,
        dual_chem=dchem, dual_mic=dmic, dual_combined=dchem - dmic,
        dual_share_of_combined=(dchem - dmic) / (chem - mic) if chem - mic else None,
        area_headline_gross=Mkm2(hl), area_headline_cropw=Mkm2(hl, frc),
        area_dual_gross=Mkm2(dual), area_dual_cropw=Mkm2(dual, frc),
        tableS1=dict(all_land=pg(dsoc, valid), crop_only=pg(dsoc, crop & valid), acid_only=pg(dsoc, acid & valid), headline=mic,
                     all_land_chem_0_30=-pg(nl030, np.ones_like(valid))),
        fr_threshold={str(t): dict(chem=-pg(nl030, (fr > t) & acid & valid & (cue > .05)), mic=pg(dsoc, (fr > t) & acid & valid & (cue > .05)))
                      for t in (0.01, 0.05, 0.10, 0.20, 0.30)},
    )
    rows = []
    for c in np.unique(iso):
        if c == 'UNK': continue
        sel = dual & (iso == c) & np.isfinite(dsoc) & np.isfinite(nl030)
        if sel.sum() < 10: continue
        m_, ch = -pg(dsoc, sel), -pg(nl030, sel)
        rows.append(dict(iso=str(c), chem=ch, mic=m_, total=m_ + ch, area_gross=Mkm2(sel), area_cropw=Mkm2(sel, frc)))
    rows.sort(key=lambda r: -r['total'])
    out['top15_dual'] = rows[:15]
    out['IND'] = next((r for r in rows if r['iso'] == 'IND'), None); out['CHN'] = next((r for r in rows if r['iso'] == 'CHN'), None)
    return out, dict(dph=dph, dsoc=dsoc, fr=fr, Nin=Nin, crop=crop, valid=valid)

res = {}; keep = {}
for s in ('126', '245', '370', '585'):
    for v in ('orig', 'A_fcrop', 'B_huang', 'AB'):
        res.setdefault(s, {})[v], f = run(s, v)
        if s == '585': keep[v] = f
# sanity: orig reproduces locked numbers
o = res['585']['orig']; L = NUM['headline_SSP585_crop_x_acid']
res['sanity_orig_vs_numbers_v03'] = dict(mic=[o['mic_mid'], L['microbial_dSOC_0_30_Pg_central']], chem=[o['chem_0_30'], L['chemical_SIC_loss_0_30_Pg']])

# --- B diagnostics (SSP5-8.5)
fo = keep['orig']; fh = keep['AB']; fr = fo['fr']; Nin = fo['Nin']; crop = fr > 0.01
d_ens = fo['dph']; d_h = np.where(crop, -0.06 * Nin + 0.11, 0)
m = crop & np.isfinite(d_ens)
ds = fo['dsoc']; v = fo['valid']
res['B_diag_585'] = dict(
    ens_dph_offcrop_nonzero_frac=float(np.mean(d_ens[~crop & np.isfinite(d_ens)] != 0)),
    ens_dph_offcrop_mean=float(np.nanmean(d_ens[~crop])),
    ens_dph_pct_1_50_99=list(map(float, np.nanpercentile(d_ens, [1, 50, 99]))),
    huang_dph_crop_pct_1_50_99=list(map(float, np.nanpercentile(d_h[crop], [1, 50, 99]))),
    corr_ens_vs_huang_on_crop=float(np.corrcoef(d_ens[m], d_h[m])[0, 1]),
    sign_agreement_on_crop=float(np.mean(np.sign(d_ens[m]) == np.sign(d_h[m]))),
    huang_threshold_Nin_Mg_per_ha=0.11 / 0.06,
    crop_cells_huang_dph_pos_frac=float(np.mean(d_h[crop] > 0)),
    crop_area_huang_dph_pos_gross_Mkm2=Mkm2(crop & (d_h > 0)), crop_area_huang_dph_neg_gross_Mkm2=Mkm2(crop & (d_h < 0)),
    orig_crop_only_from_ens_dph_pos_Pg=pg(ds, crop & v & (d_ens > 0)), orig_crop_only_from_ens_dph_neg_Pg=pg(ds, crop & v & (d_ens < 0)),
    orig_crop_only_from_huang_dph_pos_cells_Pg=pg(ds, crop & v & (d_h > 0)),
    AB_crop_only_from_huang_dph_pos_Pg=pg(fh['dsoc'], crop & fh['valid'] & (d_h > 0)),
)
# --- Sahel vs US Midwest / W Europe (SSP5-8.5)
boxes = dict(Sahel=(-18, 40, 8, 18), US_Midwest=(-100, -80, 36, 48), W_Europe=(-5, 15, 43, 55), N_China=(105, 122, 32, 42), India=(68, 90, 6, 36))
reg = {}
for k, (x0, x1, y0, y1) in boxes.items():
    sel = crop & (lon_v > x0) & (lon_v < x1) & (lat_v > y0) & (lat_v < y1)
    reg[k] = dict(n=int(sel.sum()), Nin_mean_Mg_ha=float(np.nanmean(Nin[sel])), Nin_frac_lt_1p83=float(np.mean(Nin[sel] < 0.11/0.06)),
                  huang_dph_mean=float(np.nanmean(d_h[sel])), ens_dph_mean=float(np.nanmean(d_ens[sel])),
                  ens_dph_frac_lt_m0p6=float(np.mean(d_ens[sel] < -0.6)), ens_acid_frac=float(np.mean(d_ens[sel] < 0)), huang_acid_frac=float(np.mean(d_h[sel] < 0)))
res['region_diag_585'] = reg
cnt = {}
for c in ('SDN', 'TCD', 'ETH', 'NER', 'MLI', 'USA', 'FRA', 'DEU', 'IND', 'CHN', 'NOR'):
    sel = crop & (iso == c)
    cnt[c] = dict(Nin_mean=float(np.nanmean(Nin[sel])), fr_mean=float(np.nanmean(fr[sel])), huang_dph_mean=float(np.nanmean(d_h[sel])), ens_dph_mean=float(np.nanmean(d_ens[sel])),
                  gross_crop_Mkm2=Mkm2(sel), cropw_Mkm2=Mkm2(sel, np.clip(fr, 0, 1)))
res['country_diag_585'] = cnt

def clean(o):
    if isinstance(o, dict): return {k: clean(x) for k, x in o.items()}
    if isinstance(o, (list, tuple)): return [clean(x) for x in o]
    if isinstance(o, np.generic): return o.item()
    return o
(OUT / 'audit_v22_results.json').write_text(json.dumps(clean(res), indent=1))
print('done')
