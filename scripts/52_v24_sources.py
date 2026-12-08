#!/usr/bin/env python3
from pathlib import Path
import re
ROOT=Path('/workspace/soil_microbe')
LOSS=r'\Delta\mathrm{SIC}^{\mathrm{loss}}_{N,j}'
NET=r'\overline{\Delta\mathrm{SIC}}_{N,j}'
DEFLOSS=LOSS+r'=\frac{1}{10}\sum\limits_{k=1}^{10}\min\!\left(\Delta\mathrm{SIC}^{(k)}_{N,j},0\right)'
DEFNET=NET+r'=\frac{1}{10}\sum\limits_{k=1}^{10}\Delta\mathrm{SIC}^{(k)}_{N,j}'
NONCOMM=r'\frac{1}{10}\sum\limits_{k=1}^{10}\min(\Delta\mathrm{SIC}^{(k)}_{N,j},0)\leq\min\!\left(\overline{\Delta\mathrm{SIC}}_{N,j},0\right)'
TAU=r'\tau\in\{20,50,100\}\,\mathrm{yr}'

def inline_clean(text):
    """Convert known exposed legacy notation to delimited math, never alter existing math."""
    chunks=re.split(r'(\$[^$]*\$)',str(text))
    for i,t in enumerate(chunks):
        if i%2: continue
        repl={
            'φ_ramp(τ)':r'$\phi_{\mathrm{ramp}}(\tau)$','φ_step(τ)':r'$\phi_{\mathrm{step}}(\tau)$',
            'φ_ramp':r'$\phi_{\mathrm{ramp}}$','φ_step':r'$\phi_{\mathrm{step}}$',
            'β_mid':r'$\beta_{\mathrm{mid}}$','β_{mid}':r'$\beta_{\mathrm{mid}}$',
            'τ ∈ {20, 50, 100} yr':'$'+TAU+'$',
            r'\overline{ΔSIC}_{N,j}':'$'+NET+'$',
            'ΔSIC^{loss}_{N,j}':'$'+LOSS+'$',
            'mean_k[min(ΔSIC_k, 0)] ≤ min(mean_k ΔSIC_k, 0)':'$'+NONCOMM+'$',
            'N_loss_0_30':'$'+LOSS+'$', 'N_net_0_30':'$'+NET+'$',
            'N_loss':'$'+LOSS+'$', 'N_net':'$'+NET+'$',
            'pHCa':r'$\mathrm{pH}_{\mathrm{Ca}}$','pHH2O':r'$\mathrm{pH}_{\mathrm{H_2O}}$',
            'Al3+':r'$\mathrm{Al}^{3+}$','Al³⁺':r'$\mathrm{Al}^{3+}$',
            '14C-CUE':r'$^{14}\mathrm{C}$-CUE','18O-CUE':r'$^{18}\mathrm{O}$-CUE',
            'CaCl2+MgCl2':r'$\mathrm{CaCl}_2+\mathrm{MgCl}_2$',
            'Durnast':'Dürnast',
        }
        # Add bare isotope names to the same single-pass pattern: never rewrite inserted math.
        repl['18O']=r'$^{18}\mathrm{O}$'
        repl['14C']=r'$^{14}\mathrm{C}$'
        keys=sorted(repl,key=len,reverse=True)
        t=re.sub('|'.join(re.escape(k) for k in keys),lambda m:repl[m.group()],t)
        chunks[i]=t
    return ''.join(chunks)

def main():
    main=(ROOT/'manuscript/source_v23/main_v23.txt').read_text(); si=(ROOT/'manuscript/source_v23/si_v23.txt').read_text()
    main=main.replace('The microbial term is the less certain one.','The microbial term carries the greater uncertainty.').replace('because spatial data contradict physiological experiments','because spatial data contradict the physiological prior')
    # Correct both fold definitions, not a min over model index.
    a=main.index('The inherited ensemble stores, for each scenario,'); b=main.index('Headline chemical loss',a)
    main=main[:a]+'The inherited ensemble stores two fields: the signed mean $'+DEFNET+'$ and the fold-level truncated mean $'+DEFLOSS+'$, where k indexes the ten fold-trained models. These definitions describe inherited products; the archived fold rasters are not available here for reconstruction. '+main[b:]
    main=main.replace('Truncating that mean field, ∑ max(0, −\\overline{ΔSIC}_{N,j}),','Truncating that mean field after ensemble averaging,')
    main=main.replace('where ΔSIC^{loss}_{N,j} is already ≤ 0 by construction (the fold-level truncation max(0, −ΔSIC^{(k)}_{N,j}) expressed as a signed field).','where the loss field is non-positive by construction; k is the summation index, not an index on the minimum operator.')
    # Main comparison appended to existing global partial result paragraph.
    needle='yet still excludes zero, as do all leave-one-covariate variants (Fig. 4b).'
    add=''' Separately refitting the same equal-cell partial model within pH strata gives −0.0104 pH⁻¹ below pH 6.5 (5° block-bootstrap 95% interval −0.0170 to −0.0028; 160,437 cells, 539 blocks) and −0.0220 pH⁻¹ at pH ≥ 6.5 (−0.0300 to −0.0124; 113,821 cells, 451 blocks; Fig. S9). Thus the global negative partial slope is not solely an alkaline-tail phenomenon, although it is weaker in acidic soils. These fits use the global cropland mask, not the acidifying-only national mask of Fig. 5b, and condition on MAT, log MAP and log SOC; they are spatial associations, not temporal acidification responses.'''
    assert needle in main; main=main.replace(needle,needle+add)
    # Discussion first paragraph end
    a=main.index('\nDiscussion\n'); end=main.index('\n\n',a+len('\nDiscussion\n')+1)
    deep=' Extending the same acidifying-cropland mask to 0–200 cm increases the chemical-only sensitivity to 16.64 Pg C (approximate 10-fold interval 15.89–17.39), but coupled microbial–chemical accounting remains restricted to 0–30 cm; the deeper estimate uses the inherited loss-only field and the same all-land relative-width uncertainty approximation, with the ΔpH slope fixed.'
    main=main[:end]+deep+main[end:]
    main=main.replace('The negative cropland partial slope survives controls for temperature, precipitation and SOC and a spatial block bootstrap, which means the reversal cannot be dismissed as pseudo-replication.','The negative cropland partial slope survives controls for temperature, precipitation and SOC and a spatial block bootstrap, including within the pH < 6.5 stratum (Fig. S9), so it is not explained solely by the alkaline decline in Fig. S2. The acidic-stratum association is weaker and does not identify the causal response to acidification; the nonlinear HGB diagnostic and a covariate-adjusted stratum-specific linear slope answer different questions.')
    # methods bootstrap stratification statement
    needle='the global cropland partial in Fig. 4b uses 5° blocks.'
    main=main.replace(needle,needle+' For Fig. S9 the same equal-cell OLS model, with intercept, pH, MAT, log MAP and log SOC, is refitted separately below pH 6.5 and at pH ≥ 6.5 on the same finite-data cropland mask (SOC > 1 Mg C ha⁻¹, MAP > 0), without a ΔpH filter. Five-degree tiles are resampled 300 times, with block-count weights and percentile 95% intervals; no area weighting or site data enter these fits.')
    si=si.replace('Figs. S1 to S8','Figs. S1 to S9')
    # add correct explicit definitions to SI
    a=si.index('Headline chemical loss uses'); b=si.index('\n\nChemical Uncertainty',a)
    si=si[:a]+('The inherited loss field is $'+DEFLOSS+'$ and the signed-mean field is $'+DEFNET+'$, where k indexes the ten fold-trained models; the minimum is taken against zero within each fold, not over k. These are inherited products, not reconstructed archived fold rasters. On the SSP5-8.5 acidifying-cropland mask the integrals are 2.12 Pg C and −2.07 Pg C, respectively. Truncating the mean net field recovers only 2.08 Pg C. Of the 0.050 Pg C gap, 0.005 Pg C is ensemble-mean gain on 6,086 acidifying cells and 0.046 Pg C is the non-commutativity of mean and min across the ten fold models. The same two-field accounting is used for every SSP (Table S1).')+si[b:]
    needle='A 5° tiling is retained for the global cropland partial (Fig. 4b) but is too coarse for India, where it leaves only 23 blocks.'
    si=si.replace(needle,needle+''' For Fig. S9 the global model is refitted within pH < 6.5 and pH ≥ 6.5 using the identical finite-data cropland mask, with no acidification restriction, equal-cell OLS weights, an intercept and controls for MAT, log MAP and log SOC. Each fit uses 300 draws of 5° tiles with replacement; percentile intervals and block counts are shown in the legend. Tile-level sufficient statistics reproduce the row-weighted OLS fit exactly. The random stream reproduces the original global run (300 2° draws precede the 5° draws); the all-cropland slope and 95% interval are −0.01614 and −0.02041 to −0.01200. Site OLS slopes remain separate and are not used in this stratification.''')
    i=si.index('\nSupplementary Tables\n')
    si=si[:i]+'''
Fig. S9 | Comparable pH-stratified cropland partial pH–CUE slopes.

Equal-cell OLS coefficients controlling for MAT, log MAP and log SOC on the same global finite-data cropland mask as Fig. 4b (no ΔpH filter). Error bars are percentile 95% intervals from 300 draws of 5° spatial blocks. All cropland: −0.01614 [−0.02041, −0.01200], n = 274,258 cells / 624 blocks; pH < 6.5: −0.01044 [−0.01699, −0.00284], n = 160,437 / 539; pH ≥ 6.5: −0.02198 [−0.03003, −0.01237], n = 113,821 / 451. Strata share some geographic tiles; these are separate descriptive fits, not independent treatment contrasts. The red dashed line is the physiological prior, not a fitted slope. Associations do not establish a causal temporal response to acidification.
''' +si[i:]
    main=main.replace('others a unimodal or even opposite response','others strong nonlinearity or opposite signs')
    main=main.replace('φ_ramp(τ) = 1 − (τ/T)(1 − e^{−T/τ})',r'$\phi_{\mathrm{ramp}}(\tau)=1-\frac{\tau}{T}(1-e^{-T/\tau})$')
    main=main.replace('φ_step(τ) = 1 − e^{−T/τ}',r'$\phi_{\mathrm{step}}(\tau)=1-e^{-T/\tau}$')
    # First-citation order: new pH-stratified diagnostic S8; former necromass S8 becomes S9.
    for name in ('main','si'):
        t=main if name=='main' else si
        t=t.replace('Fig. S8','Fig. SX').replace('Fig. S9','Fig. S8').replace('Fig. SX','Fig. S9')
        if name=='main': main=t
        else: si=t
    # Reorder SI legend blocks into numerical order.
    a=si.index('Fig. S9 | Reported global'); b=si.index('Fig. S8 | Comparable',a); c=si.index('\nSupplementary Tables\n',b)
    oldblock=si[a:b]; newblock=si[b:c]
    si=si[:a]+newblock+'\n'+oldblock+si[c:]

    # source scientific inline conversion; leave numbered equations untouched
    for name,text in [('main',main),('si',si)]:
        chunks=re.split(r'(\$\$.*?\$\$)',text,flags=re.S)
        text=''.join(t if i%2 else inline_clean(t) for i,t in enumerate(chunks))
        (ROOT/f'manuscript/source_v24/{name}_v24.txt').write_text(text)
    print('v24 sources written')
if __name__=='__main__': main()
