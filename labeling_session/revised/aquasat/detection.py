"""Adaptive and fixed-threshold candidate detection."""
from __future__ import annotations

import numpy as np
from scipy import ndimage


def otsu_threshold(values: np.ndarray, bins: int = 128) -> float:
    x = np.asarray(values, dtype=np.float64)
    x = x[np.isfinite(x)]
    if x.size == 0:
        return float("inf")
    lo, hi = float(x.min()), float(x.max())
    if hi <= lo:
        return hi
    hist, edges = np.histogram(x, bins=bins, range=(lo, hi))
    prob = hist.astype(float) / max(hist.sum(), 1)
    centers = (edges[:-1] + edges[1:]) / 2
    omega = np.cumsum(prob)
    mean = np.cumsum(prob * centers)
    total = mean[-1]
    variance = (total * omega - mean) ** 2 / np.maximum(omega * (1 - omega), 1e-12)
    variance[(omega <= 0) | (omega >= 1)] = -1
    best = float(np.max(variance))
    # Histogram gaps can yield a plateau of equally optimal bins. Choosing its
    # midpoint places the split in the gap instead of hugging one populated mode.
    winners = np.flatnonzero(np.isclose(variance, best, rtol=1e-10, atol=1e-12))
    return float((centers[winners[0]] + centers[winners[-1]]) / 2)


def otsu_separability(values: np.ndarray, bins: int = 128) -> float:
    """Return Otsu effectiveness eta (between-class / total variance)."""
    x = np.asarray(values, dtype=np.float64)
    x = x[np.isfinite(x)]
    if x.size < 2 or float(x.max()) <= float(x.min()):
        return 0.0
    hist, edges = np.histogram(x, bins=bins, range=(float(x.min()), float(x.max())))
    p = hist.astype(np.float64) / x.size
    centers = (edges[:-1] + edges[1:]) / 2
    omega = np.cumsum(p)
    mean = np.cumsum(p * centers)
    total_mean = mean[-1]
    between = (total_mean * omega - mean) ** 2 / np.maximum(omega * (1 - omega), 1e-15)
    between[(omega <= 0) | (omega >= 1)] = 0
    total = float(np.sum((x - x.mean()) ** 2) / x.size)
    return float(np.max(between) / total) if total > 0 else 0.0


def _remove_small(mask: np.ndarray, min_pixels: int = 9) -> np.ndarray:
    labels, count = ndimage.label(mask)
    if count == 0:
        return mask
    sizes = np.bincount(labels.ravel())
    keep = sizes >= min_pixels
    keep[0] = False
    return keep[labels]


def detect(indices: dict[str, np.ndarray], water: np.ndarray, min_pixels: int = 9,
           eta_min: float = 0.60, fai_fallback: float = 0.02) -> dict[str, np.ndarray | float | str]:
    signal = np.maximum(indices["FAI"], indices["FDI"])
    values = signal[water]
    threshold = otsu_threshold(values)
    eta = otsu_separability(values)
    accepted = bool(values.size >= 20 and eta >= eta_min)
    if accepted:
        adaptive = water & (signal > threshold)
        path = "otsu"
    else:
        # Hu (2009) FAI and subsequent inland-water studies commonly use ~0.02
        # reflectance as a conservative floating-matter screening threshold.
        adaptive = water & (indices["FAI"] > fai_fallback)
        path = "FAI fallback (0.02)"
    otsu = _remove_small(adaptive, min_pixels)
    base_threshold = float(np.quantile(values, 0.85)) if values.size else float("inf")
    # Include ties at the quantile. This reproduces the fixed-threshold baseline's
    # forced detections on flat histograms instead of silently returning zero.
    baseline = _remove_small(water & (signal >= base_threshold), min_pixels)
    return {"otsu": otsu, "baseline": baseline, "otsu_threshold": threshold,
            "baseline_threshold": base_threshold, "otsu_eta": eta, "otsu_accepted": accepted,
            "adaptive_path": path, "fallback_threshold": fai_fallback}
