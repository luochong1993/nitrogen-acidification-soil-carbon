#!/usr/bin/env python3
"""v24 pH-stratified partial regression: exact block-sufficient-statistic OLS bootstrap.
Same full cropland (not acidifying-only) mask, controls, equal-cell OLS as script 41.
Resampled block-count weights are equivalent to repeating all rows in sampled blocks.
"""
from pathlib import Path
import json, numpy as np, rasterio
ROOT=Path('/workspace/soil_microbe'); SG=Path('/workspace/soil_global')
d=json.loads((ROOT/'numbers_v23.json').read_text()); d['version']='v24'
ens=np.load(SG/'out/v10/ens_maps.npz'); D=np.load(ROOT/'out/v22/dph_N_huang_eq3_v22.npz'); geo=np.load(ROOT/'data_aligned/cell_geo_meta.npz')
mask=np.load(SG/'out/v4/mask.npy'); H,W=mask.shape
ph=ens['p_ph_0_30'].astype(float); soc=ens['p_soc_0_30'].astype(float)
cue=np.load(ROOT/'data_aligned/cue_tao2023_10am.npz')['cue'].astype(float)
fr=D['fr_585'].astype(float); lon=geo['lon'].astype(float); lat=geo['lat'].astype(float)
with rasterio.open(SG/'data/wc2.1_10m_bio/wc2.1_10m_bio_1.tif') as src: mat=src.read(1).astype(float)[mask]
mat[mat < -100]=np.nan
with rasterio.open(SG/'data/wc2.1_10m_bio/wc2.1_10m_bio_12.tif') as src: rain=src.read(1).astype(float)[mask]
rain[rain<0]=np.nan
mm=(fr>.01)&np.isfinite(cue)&np.isfinite(ph)&np.isfinite(mat)&np.isfinite(rain)&np.isfinite(soc)&(soc>1)&(rain>0)

def fit(sel, seed):
    X=np.column_stack([np.ones(sel.sum()),ph[sel],mat[sel],np.log(rain[sel]),np.log(soc[sel])]); y=cue[sel]
    beta=np.linalg.lstsq(X,y,rcond=None)[0]; residual=y-X@beta
    sei=float(np.sqrt(residual.var(ddof=5)*np.linalg.inv(X.T@X)[1,1]))
    bid=np.floor((lon[sel]+180)/5).astype(int)*1000+np.floor((lat[sel]+90)/5).astype(int)
    ub,inv=np.unique(bid,return_inverse=True); nb=len(ub)
    xx=np.empty((nb,5,5)); xy=np.empty((nb,5))
    for j in range(5):
        xy[:,j]=np.bincount(inv,weights=X[:,j]*y,minlength=nb)
        for k in range(5): xx[:,j,k]=np.bincount(inv,weights=X[:,j]*X[:,k],minlength=nb)
    rng=np.random.default_rng(seed)
    # Script 41 draws 300 replicates at 2° before its 5° run; preserve that RNG stream.
    bid2=np.floor((lon[sel]+180)/2).astype(int)*1000+np.floor((lat[sel]+90)/2).astype(int)
    nb2=len(np.unique(bid2))
    for _ in range(300): rng.integers(0,nb2,nb2)
    slopes=[]
    for _ in range(300):
        cnt=np.bincount(rng.integers(0,nb,nb),minlength=nb)
        slopes.append(float(np.linalg.solve(np.einsum('b,bij->ij',cnt,xx),cnt@xy)[1]))
    se=float(np.std(slopes,ddof=1))
    return dict(n_cells=int(sel.sum()),n_blocks=nb,block_deg=5,nrep=300,seed=seed,slope=float(beta[1]),ci95_pct=list(map(float,np.percentile(slopes,[2.5,97.5]))),se_block=se,se_iid=sei,n_eff=float(sel.sum()*(sei/se)**2),bootstrap_slopes=slopes)
res={key:fit(sel,2026) for key,sel in [('all',mm),('pH_lt6.5',mm&(ph<6.5)),('pH_ge6.5',mm&(ph>=6.5))]}
res['method']={'mask':'SSP5-8.5 mean cropland fraction >0.01; finite CUE, pH, MAT, MAP, SOC; SOC>1 Mg C ha−1, MAP>0; no ΔpH filter', 'model':'CUE ~ intercept + pH + MAT + ln(MAP) + ln(SOC); separate refit within each pH stratum', 'weights':'equal weight per cell for OLS; block-count weights for resampling, not area/cropland-fraction weighted', 'bootstrap':'5° tiles; 300 block draws with replacement; percentile 95% interval; sufficient-statistic implementation algebraically equivalent to script 41 weighted row regression', 'site_slopes':'not mixed with partial-grid fits; existing site OLS remains separate'}
d['pH_stratified_partial_v24']=res
latc=90-(np.arange(H)+.5)/6
area=(((111.32/6)**2*np.cos(np.deg2rad(latc))[:,None]*np.ones((1,W)))*100)[mask]
hl=(fr>.01)&(D['dph_N_585']<0)
deep=float(-np.sum(ens['N_loss_0_200_585'].astype(float)[hl]*area[hl])*1e-9)
interval=d['by_SSP']['585']['headline']['chem_fold_interval']['0_200']
assert np.isclose(deep,interval['central'])
d['depth_audit_v24']={'scenario':'SSP5-8.5','mask':'f_crop>0.01 and ΔpH<0, identical to coupled topsoil ledger','chemical_only_loss_0_200_Pg':deep,'approx_interval_Pg':[interval['low'],interval['high']],'field':'N_loss_0_200_585: inherited ensemble mean of fold-level truncated loss, already cropland-fraction weighted; no reconstructed folds','uncertainty':'inherited all-land fold-relative width applied to mask total, fixed ΔpH slope; fold rasters unavailable','no_coupled_deep_SOC':True}
d['ssp126_rounding_v24']={'microbial_loss_raw_Pg':-d['by_SSP']['126']['headline']['mic_dSOC_0_30_Pg_mid'],'display_two_decimals':'0.66','display_three_decimals':'0.665','policy':'round raw value directly, never round 0.665 again'}
for row in d['cue_experiment_table']:
    if row['key']=='Schroeder2024': row['supports_beta_interval']='Shows strong nonlinearity and site-specific sign reversals, reinforcing the need to test nonlinear priors and falsifying a universal linear slope. The U-shaped minimum does not support an inverted-U maximum.'
    if isinstance(row.get('numeric_slope'),dict): row['numeric_slope']={k.replace('Durnast','Dürnast'):v for k,v in row['numeric_slope'].items()}
# Remove invalid carbonate-time material from active ledger, retaining v23 externally unchanged.
d['transient_585']=d['transient_585_v23']
for p in [ROOT/'numbers_v24.json',ROOT/'out/v24/numbers_v24.json']: p.write_text(json.dumps(d,indent=2,ensure_ascii=False))
print(json.dumps({k:{kk:vv for kk,vv in v.items() if kk!='bootstrap_slopes'} for k,v in res.items()},indent=2,ensure_ascii=False))
print('DEPTH',d['depth_audit_v24']); print('SSP126',d['ssp126_rounding_v24'])
