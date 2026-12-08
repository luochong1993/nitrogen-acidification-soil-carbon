#!/usr/bin/env python3
"""v22 (no dual-hit framing): national, climate-band, pH-class and grid-slope diagnostics on the
acidifying-cropland mask M_HL = {f_crop>0.01, ΔpH<0} for all SSPs. Appends keys to numbers_v22.json."""
import json
from pathlib import Path
import numpy as np
from scipy import stats
ROOT = Path("/workspace/soil_microbe"); SG = Path("/workspace/soil_global")
P = ROOT / "numbers_v22.json"; N = json.loads(P.read_text())
mask = np.load(SG / "out/v4/mask.npy"); H, W = mask.shape
latc = 90 - (np.arange(H) + .5) / 6
area = ((111.32 / 6) ** 2 * np.cos(np.deg2rad(latc))[:, None] * np.ones((1, W)) * 100)[mask]
ens = np.load(SG / "out/v10/ens_maps.npz"); D = np.load(ROOT / "out/v22/dph_N_huang_eq3_v22.npz")
cue = np.load(ROOT / "data_aligned/cue_tao2023_10am.npz")["cue"].astype(float)
geo = np.load(ROOT / "data_aligned/cell_geo_meta.npz"); iso = geo["iso"]; lat_band = geo["lat_band"]
ph = ens["p_ph_0_30"].astype(float); soc = ens["p_soc_0_30"].astype(float)
EPS = N["elasticity_mid"]
NAMES = {r["iso"]: r["name"] for s in N["by_SSP"].values() for r in s["countries_top15"]}
NAMES.update({"USA": "United States", "CHN": "China", "IND": "India"})
pg = lambda v, s: float(np.sum(np.nan_to_num(v)[s] * area[s]) * 1e-9)
Mk = lambda s, w=None: float((area[s] * (1.0 if w is None else w[s])).sum() / 1e8)
pcls = {"pH<6.5": ph < 6.5, "6.5–7.5": (ph >= 6.5) & (ph <= 7.5), "pH>7.5": ph > 7.5}
out = {}
for s in ("126", "245", "370", "585"):
    dph = D[f"dph_N_{s}"].astype(float); fr = D[f"fr_{s}"].astype(float); frc = np.clip(fr, 0, 1)
    valid = np.isfinite(cue) & np.isfinite(soc)
    dsoc = np.where(valid, soc * EPS * 0.03 * dph / np.clip(cue, .05, None) * frc, np.nan)
    nl = ens[f"N_loss_0_30_{s}"].astype(float)
    hl = (fr > 0.01) & (dph < 0)
    rows = []
    for c in np.unique(iso[hl]):
        if c == "UNK": continue
        sel = hl & (iso == c)
        if sel.sum() < 10: continue
        mi, ch = -pg(dsoc, sel & valid), -pg(nl, sel); ac = Mk(sel, frc)
        rows.append(dict(iso=str(c), name=NAMES.get(str(c), str(c)), chem_loss_Pg=ch, mic_loss_Pg=mi, total_loss_Pg=ch + mi,
                         area_cropw_Mkm2=ac, area_gross_Mkm2=Mk(sel), n_cells=int(sel.sum()),
                         intensity_cropw_MgC_ha=dict(chem=ch / ac * 10, mic=mi / ac * 10, total=(ch + mi) / ac * 10) if ac > 0 else None))
    rows.sort(key=lambda r: -r["total_loss_Pg"])
    for i, r in enumerate(rows): r["rank"] = i + 1
    tot = sum(r["total_loss_Pg"] for r in rows)
    d = dict(countries_top15=rows[:15], n_countries=len(rows),
             by_iso={k: next((r for r in rows if r["iso"] == k), None) for k in ("CHN", "IND", "USA", "PAK", "EGY", "SAU")},
             top3_share=sum(r["total_loss_Pg"] for r in rows[:3]) / tot,
             pH_class={k: dict(chem_loss_Pg=-pg(nl, hl & c), mic_loss_Pg=-pg(dsoc, hl & c & valid), cropw_Mkm2=Mk(hl & c, frc),
                               chem_share_of_chem=-pg(nl, hl & c) / -pg(nl, hl), mic_share_of_mic=pg(dsoc, hl & c & valid) / pg(dsoc, hl & valid))
                       for k, c in pcls.items()},
             unclassified_pH_cropw_Mkm2=Mk(hl & ~np.isfinite(ph), frc))
    if s == "585":
        d["climate_x_top2"] = {c: [dict(band=b, chem_loss_Pg=-pg(nl, hl & (iso == c) & (lat_band == b)),
                                        mic_loss_Pg=-pg(dsoc, hl & (iso == c) & (lat_band == b) & valid)) for b in ("Tropical", "Subtropical", "Temperate", "Boreal")]
                               for c in [r["iso"] for r in rows[:2]]}
        Nin = D["Nin_585"].astype(float); rng = np.random.default_rng(42); gr = {}
        def bs(x, y, seed):
            n = len(x); s_ = stats.linregress(x, y); rr = np.random.default_rng(seed)
            b = [stats.linregress(x[i], y[i]).slope for i in (rr.integers(0, n, n) for _ in range(800))]
            return dict(n=int(n), slope=float(s_.slope), r=float(s_.rvalue), ci95=[float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))])
        for c in ("CHN", "IND", "USA"):
            sel = hl & (iso == c) & np.isfinite(ph) & np.isfinite(cue)
            ii = rng.choice(np.where(sel)[0], min(8000, int(sel.sum())), replace=False)
            gr[f"{c}_pH_CUE"] = bs(ph[ii], cue[ii], 70)
            med = float(np.median(Nin[sel]))
            for lab, mk in (("Nin_ge_med", Nin >= med), ("Nin_lt_med", Nin < med)):
                jj = rng.choice(np.where(sel & mk)[0], min(6000, int((sel & mk).sum())), replace=False)
                gr[f"{c}_{lab}_pH_CUE"] = bs(ph[jj], cue[jj], 90); gr[f"{c}_{lab}_medianN_Mg_ha"] = med
        d["grid_slopes_acidifying_cropland"] = gr
    out[s] = d
N["headline_mask_v22"] = out
N["headline_mask_v22_note"] = __doc__
P.write_text(json.dumps(N, indent=1, ensure_ascii=False)); (ROOT / "out/v22/numbers_v22.json").write_text(json.dumps(N, indent=1, ensure_ascii=False))
r = lambda x: round(x, 3)
for s, d in out.items():
    print(s, [(x["iso"], r(x["chem_loss_Pg"]), r(x["mic_loss_Pg"]), r(x["area_cropw_Mkm2"])) for x in d["countries_top15"][:5]], r(d["top3_share"]))
    print("   ", {k: (r(v["chem_loss_Pg"]), r(v["mic_loss_Pg"]), r(v["cropw_Mkm2"]), r(v["chem_share_of_chem"]), r(v["mic_share_of_mic"])) for k, v in d["pH_class"].items()}, r(d["unclassified_pH_cropw_Mkm2"]))
print({k: (round(v["slope"], 4), [round(x, 4) for x in v["ci95"]], v["n"]) for k, v in out["585"]["grid_slopes_acidifying_cropland"].items() if isinstance(v, dict)})
print(out["585"]["by_iso"]["USA"], out["585"]["climate_x_top2"])

# ---- cropland-fraction threshold sensitivity on the acidifying-cropland mask (both terms on the same mask)
s = "585"; dph = D[f"dph_N_{s}"].astype(float); fr = D[f"fr_{s}"].astype(float); frc = np.clip(fr, 0, 1)
valid = np.isfinite(cue) & np.isfinite(soc)
dsoc = np.where(valid, soc * EPS * 0.03 * dph / np.clip(cue, .05, None) * frc, np.nan); nl = ens[f"N_loss_0_30_{s}"].astype(float)
thr = []
for t in (0.01, 0.05, 0.1, 0.2, 0.3):
    m = (fr > t) & (dph < 0)
    thr.append(dict(fr_gt=t, chem_SIC_0_30_Pg=-pg(nl, m), mic_dSOC_Pg=pg(dsoc, m & valid), cropw_Mkm2=Mk(m, frc), gross_Mkm2=Mk(m)))
N["headline_mask_v22"]["585"]["fr_threshold_sensitivity"] = thr
P.write_text(json.dumps(N, indent=1, ensure_ascii=False)); (ROOT / "out/v22/numbers_v22.json").write_text(json.dumps(N, indent=1, ensure_ascii=False))
print([(t["fr_gt"], round(t["chem_SIC_0_30_Pg"], 3), round(t["mic_dSOC_Pg"], 3), round(t["cropw_Mkm2"], 2)) for t in thr])
