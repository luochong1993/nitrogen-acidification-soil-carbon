#!/usr/bin/env python3
"""v22: dual-hit definition sensitivity. Default dual-hit = headline ∩ (mic loss>0) ∩ (chem loss>0) is nearly
the whole headline because the chemical raster is >0 almost everywhere ΔpH<0. Here both losses must exceed
x Mg C per cropland ha (diagnostic thresholds 0.1 / 0.5 / 1.0, analyst choice, not literature)."""
import json
from pathlib import Path
import numpy as np
ROOT = Path("/workspace/soil_microbe")
m = np.load(ROOT / "out/v22/maps_v22_ssp585.npz")
area = m["area"]; fr = np.clip(m["fr"].astype(float), 0, 1); hl = m["headline"].astype(bool)
chem = m["chem_sic_loss_0_30"].astype(float); mic = -m["dsoc_mic"].astype(float)
ph = m["ph"].astype(float)
safe = np.where(fr > 0, fr, np.nan)
chem_i = chem / safe; mic_i = mic / safe  # Mg C per cropland ha
pg = lambda v, s: float(np.nansum(v[s] * area[s]) * 1e-9)
out = {}
tot_c, tot_m = pg(chem, hl), pg(mic, hl)
for x in (0.1, 0.5, 1.0):
    d = hl & (chem_i >= x) & (mic_i >= x)
    c_only = hl & (chem_i >= x) & ~(mic_i >= x); m_only = hl & (mic_i >= x) & ~(chem_i >= x)
    out[str(x)] = dict(dual_cropw_Mkm2=float((area * fr)[d].sum() / 1e8), chem_only_cropw_Mkm2=float((area * fr)[c_only].sum() / 1e8),
                       mic_only_cropw_Mkm2=float((area * fr)[m_only].sum() / 1e8), dual_chem_Pg=pg(chem, d), dual_mic_Pg=pg(mic, d),
                       dual_share_of_combined=(pg(chem, d) + pg(mic, d)) / (tot_c + tot_m),
                       dual_pH_class_cropw_share={k: float((area * fr)[d & c].sum() / max((area * fr)[d].sum(), 1e-9))
                                                  for k, c in (("<6.5", ph < 6.5), ("6.5-7.5", (ph >= 6.5) & (ph <= 7.5)), (">7.5", ph > 7.5))})
p = ROOT / "numbers_v22.json"; n = json.loads(p.read_text()); n["dual_hit_threshold_sensitivity_585"] = out
n["dual_hit_threshold_sensitivity_585_note"] = __doc__
p.write_text(json.dumps(n, indent=1, ensure_ascii=False)); (ROOT / "out/v22/numbers_v22.json").write_text(json.dumps(n, indent=1, ensure_ascii=False))
print(json.dumps(out, indent=1))
