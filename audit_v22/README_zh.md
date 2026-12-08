# audit_v22（只读诊断，未改动任何既有输出）
- 01_audit_dph_fcrop.py → audit_v22_results.json
- 变体：orig（原样复现 numbers_v03，已校验一致）、A_fcrop（仅微生物项×f_crop）、B_huang（仅改用 Huang 氮驱动 ΔpH）、AB（两者都改＝与 Methods 公式 3/4/9/10 一致的版本）
- 关键发现：ens_maps.npz 的 dph_{s} 是 2081–2100 气候驱动的 pH 变化（soil_global/scripts/50_v10_ensemble.py:97,102），不是公式 (3) 的氮驱动 ΔpH；氮驱动 ΔpH 只在化学项内部用过（50_v10_ensemble.py:110–113），没有存盘。
