#!/usr/bin/env python3
"""Resample microbial rasters onto soil_global 10-arcmin mask (1080x2160, 1/6 deg).
Usage: python align_to_10arcmin.py --src path.tif --out data_aligned/name.npz --var NAME
Does not modify soil_global.
"""
from __future__ import annotations
import argparse, json
from pathlib import Path
import numpy as np

ROOT = Path('/workspace/soil_microbe')
MASK = Path('/workspace/soil_global/out/v4/mask.npy')
H, W = 1080, 2160
RES = 1/6  # degrees
ORIGIN_X, ORIGIN_Y = -180.0, 90.0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--var', default='value')
    ap.add_argument('--band', type=int, default=1)
    args = ap.parse_args()
    import rasterio
    from rasterio.warp import reproject, Resampling
    from rasterio.transform import from_origin
    mask = np.load(MASK)
    assert mask.shape == (H, W)
    dst = np.full((H, W), np.nan, dtype=np.float32)
    dst_transform = from_origin(ORIGIN_X, ORIGIN_Y, RES, RES)
    with rasterio.open(args.src) as src:
        reproject(
            source=rasterio.band(src, args.band),
            destination=dst,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_transform=dst_transform,
            dst_crs='EPSG:4326',
            resampling=Resampling.average,
        )
    vec = dst[mask].astype(np.float32)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, **{args.var: vec, 'mask_true': np.int32(mask.sum())})
    meta = {
        'src': str(args.src),
        'out': str(out),
        'var': args.var,
        'grid': '10arcmin_soil_global',
        'shape_full': [H, W],
        'n_land': int(mask.sum()),
        'finite': int(np.isfinite(vec).sum()),
        'nan': int((~np.isfinite(vec)).sum()),
        'min': float(np.nanmin(vec)) if np.isfinite(vec).any() else None,
        'max': float(np.nanmax(vec)) if np.isfinite(vec).any() else None,
        'mean': float(np.nanmean(vec)) if np.isfinite(vec).any() else None,
    }
    Path(str(out) + '.meta.json').write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))

if __name__ == '__main__':
    main()
