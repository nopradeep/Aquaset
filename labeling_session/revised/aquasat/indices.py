"""Sentinel-2 spectral indices; inputs are surface reflectance arrays."""
from __future__ import annotations

import numpy as np


def _ratio(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    denom = a + b
    return np.divide(a - b, denom, out=np.zeros_like(denom, dtype=np.float32), where=np.abs(denom) > 1e-8)


def compute_indices(bands: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Compute MNDWI, NDVI, FAI, FDI, NDCI, NDTI from named S2 bands.

    FDI follows the project's reported scaled red-edge baseline formulation.
    """
    b2, b3, b4 = (np.asarray(bands[k], dtype=np.float32) for k in ("B02", "B03", "B04"))
    b5, b6, b8, b11 = (np.asarray(bands[k], dtype=np.float32) for k in ("B05", "B06", "B08", "B11"))
    fai = b8 - (b4 + (b11 - b4) * ((842 - 665) / (1610 - 665)))
    fdi = b8 - (b6 + (b11 - b6) * ((842 - 665) / (1610 - 665)) * 10)
    return {"MNDWI": _ratio(b3, b11), "NDVI": _ratio(b8, b4), "FAI": fai.astype(np.float32),
            "FDI": fdi.astype(np.float32), "NDCI": _ratio(b5, b4), "NDTI": _ratio(b4, b3)}


def water_mask(indices: dict[str, np.ndarray], scl: np.ndarray | None = None) -> np.ndarray:
    """Open water plus floating vegetation adjacent to water (SCL 6 or 4)."""
    mndwi, ndvi = indices["MNDWI"], indices["NDVI"]
    valid = np.isfinite(mndwi) & np.isfinite(ndvi)
    if scl is not None:
        valid &= np.isin(scl, [4, 5, 6, 7])
    return valid & ((mndwi > 0) | ((ndvi > 0.25) & (mndwi > -0.25)))
