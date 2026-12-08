"""End-to-end reproducible AquaSat prototype runner."""
from __future__ import annotations

import argparse
import json
import os
import time
import warnings
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
import rasterio
from rasterio.warp import transform, transform_bounds
from scipy import ndimage
from shapely.geometry import box

from . import fetch
from .indices import compute_indices, water_mask
from .detection import detect
from .model import CLASSES, feature_matrix, fit_evaluate, weak_labels, load_hand_labels

ROOT = Path(__file__).resolve().parents[1]
DASH = ROOT / "dashboard"
OUT = ROOT / "outputs"


def _json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, allow_nan=False))


def _finite_or_none(value):
    value = float(value)
    return value if np.isfinite(value) else None


def run(quick=False):
    os.environ["OMP_NUM_THREADS"] = "4"
    os.environ["OPENBLAS_NUM_THREADS"] = "4"
    t0 = time.time()
    lake_names = ["Bellandur", "Ulsoor"] if quick else list(fetch.LAKES)
    statuses = []
    scenes = []
    features = []
    geo_features = []
    lake_polygons = {}
    scene_spatial = {}
    records = []
    hand_labels = load_hand_labels(ROOT / "labels")
    labels_by_scene = {}
    for label in hand_labels:
        if not label.get("lake") or not label.get("date"):
            raise ValueError("Label requires lake and date to identify its raster window")
        labels_by_scene.setdefault((label["lake"], label["date"], label["scene_id"]), []).append(label)
    # Resolve the eight OSM outlines once, then build a bounded acquisition plan.
    for name in lake_names:
        statuses.append({"step": f"OSM polygon: {name}", "status": "running"})
        lake_polygons[name] = fetch.lake_polygon(name, refresh=os.environ.get("AQUASAT_REFRESH_BOUNDARIES") == "1")
        statuses[-1]["status"] = "complete"

    scene_plan = []
    if quick:
        for name in lake_names:
            items = fetch.search_items(lake_polygons[name], start="2024-01-01", limit=30)
            if items:
                item = min(items, key=lambda f: (float(f.get("properties", {}).get("eo:cloud_cover", 100)),
                    -int(f.get("properties", {}).get("datetime", "1970")[:10].replace("-", ""))))
                scene_plan.append((name, item))
            else:
                statuses.append({"step": f"Sentinel-2 scene: {name}", "status": "no-scene"})
    else:
        # Search each lake/year once, then choose one clear scene per quarter.
        # Earth Search typically returns enough scenes to cover all four seasons.
        for name in lake_names:
            for year in range(2019, 2027):
                year_end = "2026-12-07" if year == 2026 else f"{year}-12-31"
                year_items = fetch.search_items(lake_polygons[name], start=f"{year}-01-01", end=year_end, limit=100)
                year_items = [item for item in year_items if float(item.get("properties", {}).get("eo:cloud_cover", 100)) <= 30]
                year_items = [item for item in year_items if "43PGQ" in item.get("id", "")] or year_items
                for quarter, (month0, month1) in enumerate(((1, 3), (4, 6), (7, 9), (10, 12)), 1):
                    items = [item for item in year_items if month0 <= int(item.get("properties", {}).get("datetime", "0000-00")[5:7]) <= month1]
                    if not items:
                        statuses.append({"step": f"Quarterly scene: {name} {year}-Q{quarter}", "status": "no-scene"})
                        continue
                    item = min(items, key=lambda f: (float(f.get("properties", {}).get("eo:cloud_cover", 100)),
                        -int(f.get("properties", {}).get("datetime", "1970")[:10].replace("-", ""))))
                    scene_plan.append((name, item))

    def fetch_job(task):
        name, item = task
        date = item.get("properties", {}).get("datetime", "")[:10]
        poly = lake_polygons[name]
        arrays = fetch.fetch_scene(item, poly, f"{name.lower().replace(' ', '-')}_{date}")
        return name, item, arrays

    with ThreadPoolExecutor(max_workers=4) as workers:
      for name, item, arrays in workers.map(fetch_job, scene_plan):
        poly = lake_polygons[name]
        date = item.get("properties", {}).get("datetime", "")[:10]
        statuses.append({"step": f"Sentinel-2 scene: {name} {date}", "status": "running"})
        bands = {key: arrays[key] for key in fetch.ASSETS if key != "SCL"}
        ix = compute_indices(bands)
        valid = arrays["valid"].astype(bool)
        scl = arrays["SCL"]
        water = water_mask(ix, scl) & valid
        det = detect(ix, water)
        y = weak_labels(bands, ix, water)
        weak_seed_y = y.copy()
        x = feature_matrix(bands, ix)
        scene_hand = labels_by_scene.get((name, date, item["id"]), [])
        for label in scene_hand:
            r, c = label["row"], label["col"]
            if 0 <= r < y.shape[0] and 0 <= c < y.shape[1]:
                if label["split"] == "train": y[r, c] = label["class_id"]
                else: y[r, c] = -1
        scenes.append((name, x, y))
        scene_spatial[(name, date)] = {"water": water, "transform": arrays["transform"].tolist(), "crs": arrays["crs_wkt"].item()}
        from rasterio.transform import array_bounds
        from rasterio.warp import transform_bounds
        bounds = array_bounds(water.shape[0], water.shape[1], rasterio.Affine(*arrays["transform"].tolist()))
        bounds4326 = transform_bounds(arrays["crs_wkt"].item(), "EPSG:4326", *bounds)
        signal = np.maximum(ix["FAI"], ix["FDI"])
        wf = int(water.sum())
        baseline_area = int(np.asarray(det["baseline"]).sum())
        otsu_area = int(np.asarray(det["otsu"]).sum())
        open_seed = (y == 0) & water
        base_fp = int((np.asarray(det["baseline"]) & open_seed).sum())
        otsu_fp = int((np.asarray(det["otsu"]) & open_seed).sum())
        records.append({"lake": name, "date": date, "scene_id": item["id"], "cloud_cover_pct": item.get("properties", {}).get("eo:cloud_cover"),
            "valid_pixels": int(valid.sum()), "water_pixels": wf, "otsu_threshold": _finite_or_none(det["otsu_threshold"]),
            "baseline_threshold": _finite_or_none(det["baseline_threshold"]), "baseline_candidate_pct_water": 100 * baseline_area / max(wf, 1),
            "otsu_eta": float(det["otsu_eta"]), "otsu_accepted": bool(det["otsu_accepted"]), "adaptive_path": det["adaptive_path"],
            "otsu_candidate_pct_water": 100 * otsu_area / max(wf, 1),
            "baseline_open_water_false_positive_proxy_pixels": base_fp,
            "otsu_open_water_false_positive_proxy_pixels": otsu_fp,
            "fp_proxy_reduction_pct": 100 * (base_fp - otsu_fp) / base_fp if base_fp else None,
            "source": "Earth Search Sentinel-2 L2A COG; OSM polygon"})
        classes, counts = np.unique(weak_seed_y[water], return_counts=True)
        weak_counts = {CLASSES[int(c)]: int(n) for c, n in zip(classes, counts)}
        records[-1]["weak_label_counts"] = weak_counts
        records[-1]["boundary_source"] = json.loads((fetch.DATA / "polygons" / (name.lower().replace(" ", "-") + ".geojson")).read_text())["features"][0]["properties"]["source"]
        # Dashboard label page uses PNGs rendered directly from this exact scene.
        try:
            rgb = np.stack([bands[k] for k in ("B04", "B03", "B02")], axis=-1)
            rgb = np.clip((rgb - 0.005) / 0.22, 0, 1) ** (1 / 2.2)
            rgb8 = (rgb * 255).astype(np.uint8)
            # Stretch each saved channel here so the PNG works from file://.
            # Keep this pixel-for-pixel: label row/column coordinates map
            # directly to the original raster array.
            for channel in range(3):
                hist = np.bincount(rgb8[:, :, channel].ravel(), minlength=256)
                n = rgb8.shape[0] * rgb8.shape[1]
                lo = int(np.searchsorted(np.cumsum(hist), n * 0.02))
                hi = int(np.searchsorted(np.cumsum(hist), n * 0.98))
                rgb8[:, :, channel] = np.clip(
                    (rgb8[:, :, channel].astype(np.float32) - lo) * 255 / max(1, hi - lo), 0, 255
                ).astype(np.uint8)
            png_path = DASH / "scenes" / f"{name.lower().replace(' ', '-')}_{date}.png"
            png_path.parent.mkdir(parents=True, exist_ok=True)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", rasterio.errors.NotGeoreferencedWarning)
                with rasterio.open(png_path, "w", driver="PNG", width=rgb8.shape[1], height=rgb8.shape[0], count=3, dtype="uint8") as dst:
                    for band_i in range(3): dst.write(rgb8[:, :, band_i], band_i + 1)
            records[-1]["true_color_png"] = "scenes/" + png_path.name
            records[-1]["image_width"], records[-1]["image_height"] = rgb8.shape[1], rgb8.shape[0]
            records[-1]["bounds"] = list(bounds4326)
        except Exception as exc:
            records[-1]["true_color_error"] = str(exc)
        # class-specific hectares are generated after the spatial hold-out RF fit below.
        statuses[-1]["status"] = "complete"
        # Component centroids make compact hotspot overlay GeoJSON (candidate blobs from Otsu).
        labels, nlab = ndimage.label(np.asarray(det["otsu"]))
        for lab in range(1, nlab + 1):
            rr, cc = np.where(labels == lab)
            if len(rr) < 9: continue
            row, col = float(rr.mean()), float(cc.mean())
            aff = rasterio.Affine(*arrays["transform"].tolist())
            xx, yy = rasterio.transform.xy(aff, row, col)
            crs = arrays["crs_wkt"].item()
            lon, lat = transform(crs, "EPSG:4326", [xx], [yy])
            geo_features.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon[0], lat[0]]},
                "properties": {"lake": name, "date": date, "class": "adaptive candidate (unverified)", "pixel_count": len(rr)}})
    if not scenes:
        raise RuntimeError("No scenes processed. Check Earth Search and Overpass connectivity, then retry.")
    rf, metrics = fit_evaluate(scenes)
    hand_test_rows = []
    for (name, x, y), record in zip(scenes, records):
        for label in labels_by_scene.get((name, record["date"], record["scene_id"]), []):
            if label["split"] == "test" and 0 <= label["row"] < y.shape[0] and 0 <= label["col"] < y.shape[1]:
                hand_test_rows.append((name, int(label["class_id"]), int(rf.predict(x[label["row"], label["col"]].reshape(1, -1))[0])))
    if hand_test_rows:
        from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
        truth = np.array([r[1] for r in hand_test_rows]); pred_hand = np.array([r[2] for r in hand_test_rows])
        hp, hr, hf, hs = precision_recall_fscore_support(truth, pred_hand, labels=list(range(5)), zero_division=0)
        hand_metrics = {"n": len(truth), "accuracy": float(accuracy_score(truth, pred_hand)), "macro_f1": float(np.mean(hf)),
            "classes": [{"class": CLASSES[i], "precision": float(hp[i]), "recall": float(hr[i]), "f1": float(hf[i]), "support": int(hs[i])} for i in range(5)],
            "confusion_matrix": confusion_matrix(truth, pred_hand, labels=list(range(5))).tolist(),
            "basis": "hand labels on explicitly held-out label split"}
    else:
        hand_metrics = {"n": 0, "accuracy": None, "macro_f1": None, "basis": "No hand labels in labels/*.json; label exports default to split=test"}
    metrics["hand_label_test"] = hand_metrics
    metrics["hand_label_counts"] = {"train": sum(1 for x in hand_labels if x["split"] == "train"), "test": sum(1 for x in hand_labels if x["split"] == "test")}
    metrics["candidate_proxy_comparison"] = {
        "scene_count": len(records),
        "baseline_proxy_pixels": sum(r["baseline_open_water_false_positive_proxy_pixels"] for r in records),
        "adaptive_proxy_pixels": sum(r["otsu_open_water_false_positive_proxy_pixels"] for r in records),
        "baseline_wins": sum(r["baseline_open_water_false_positive_proxy_pixels"] < r["otsu_open_water_false_positive_proxy_pixels"] for r in records),
        "adaptive_wins": sum(r["otsu_open_water_false_positive_proxy_pixels"] < r["baseline_open_water_false_positive_proxy_pixels"] for r in records),
        "ties": sum(r["otsu_open_water_false_positive_proxy_pixels"] == r["baseline_open_water_false_positive_proxy_pixels"] for r in records),
        "interpretation": "Same-scene weak open-water seed overlap proxy; not independently observed false positives."}
    model_records = []
    overlay_features = []
    latest_dates = {name: max((r["date"] for r in records if r["lake"] == name), default="") for name in lake_names}
    known_areas = {
        "Bellandur": (361.3, "https://wgbis.ces.iisc.ac.in/biodiversity/sahyadri_enews/newsletter/issue25/article1.htm"),
        "Varthur": (180.8, "https://wgbis.ces.iisc.ac.in/energy/water/paper/ETR116/sec2.html"),
        "Agara": (56.7, "https://prod-qt-images.s3.amazonaws.com/indiawaterportal/import/sites/default/files/iwp2/Conservation_and_management_of_lakes___An_Indian_perspective_MoEF_2011.pdf"),
        "Madiwala": (114.2, "https://prod-qt-images.s3.amazonaws.com/indiawaterportal/import/sites/default/files/iwp2/Conservation_and_management_of_lakes___An_Indian_perspective_MoEF_2011.pdf"),
        "Hebbal": (76.9, "https://prod-qt-images.s3.amazonaws.com/indiawaterportal/import/sites/default/files/iwp2/Conservation_and_management_of_lakes___An_Indian_perspective_MoEF_2011.pdf"),
        "Ulsoor": (49.8, "https://prod-qt-images.s3.amazonaws.com/indiawaterportal/import/sites/default/files/iwp2/Conservation_and_management_of_lakes___An_Indian_perspective_MoEF_2011.pdf"),
        "Sankey Tank": (15.0, "https://indianexpress.com/article/cities/bangalore/bengaluru-sankey-lake-road-widening-project-8395775/lite/"),
        "Kaikondrahalli": (19.4, "https://indianexpress.com/article/cities/bangalore/lakes-of-bengaluru-publicized-for-its-restoration-kaikondrahalli-lake-today-is-in-a-shambles-8157130/"),
    }
    from pyproj import Transformer
    from shapely.ops import transform as project_geometry
    area_audit = []
    for lake, poly in lake_polygons.items():
        project = Transformer.from_crs("EPSG:4326", "EPSG:32643", always_xy=True).transform
        area_ha = float(project_geometry(project, poly).area / 10000)
        reference, source_url = known_areas[lake]
        area_audit.append({"lake": lake, "osm_polygon_area_ha": round(area_ha, 2), "reference_area_ha": reference,
            "difference_pct": round(100 * (area_ha - reference) / reference, 1), "reference_source": source_url,
            "boundary_source": json.loads((fetch.DATA / "polygons" / (lake.lower().replace(" ", "-") + ".geojson")).read_text())["features"][0]["properties"]["source"]})
    for (name, x, y), record in zip(scenes, records):
        pred = rf.predict(x.reshape(-1, x.shape[-1])).reshape(y.shape)
        coverage_water = scene_spatial[(name, record["date"])]["water"]
        total = max(int(coverage_water.sum()), 1)
        counts = np.bincount(pred[coverage_water], minlength=len(CLASSES))
        coverage = {CLASSES[i]: {"pixels": int(counts[i]), "surface_pct": 100 * int(counts[i]) / total} for i in range(len(CLASSES))}
        model_records.append({"lake": name, "date": record["date"], "coverage": coverage,
                             "weak_label_basis": "spectral-rule seeds; not validated observations"})
        if record["date"] != latest_dates[name]:
            continue
        # Compact georeferenced class overlay, aggregated to at most about 80
        # cells per axis for an offline canvas map.
        sp = scene_spatial[(name, record["date"])]
        aff = rasterio.Affine(*sp["transform"])
        step = max(1, int(np.ceil(max(y.shape) / 80)))
        for r0 in range(0, y.shape[0], step):
            for c0 in range(0, y.shape[1], step):
                r1, c1 = min(r0 + step, y.shape[0]), min(c0 + step, x.shape[1])
                block_valid = sp["water"][r0:r1, c0:c1]
                if not block_valid.any():
                    continue
                vals = pred[r0:r1, c0:c1][block_valid]
                klass = int(np.bincount(vals, minlength=len(CLASSES)).argmax())
                corners = [rasterio.transform.xy(aff, r0, c0, offset="ul"),
                    rasterio.transform.xy(aff, r0, c1, offset="ul"),
                    rasterio.transform.xy(aff, r1, c1, offset="ul"),
                    rasterio.transform.xy(aff, r1, c0, offset="ul"),
                    rasterio.transform.xy(aff, r0, c0, offset="ul")]
                xs, ys = zip(*corners)
                lon, lat = transform(sp["crs"], "EPSG:4326", list(xs), list(ys))
                overlay_features.append({"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[float(a), float(b)] for a, b in zip(lon, lat)]]},
                    "properties": {"lake": name, "date": record["date"], "class": CLASSES[klass], "pixel_count": int(block_valid.sum())}})
    metrics["target_macro_f1"] = 0.75
    metrics["target_fp_reduction_pct"] = 50
    metrics["claim_status"] = "Exploratory weak-label consistency only; no hand-checked points or independent ground truth"
    sampled_years = sorted({r["date"][:4] for r in records})
    temporal_status = "not run in quick mode" if quick else f"quarterly windows queried for 2019–2026; {len(records)} clear scenes processed"
    data = {"generated_at": datetime.now().astimezone().isoformat(timespec="seconds"), "run_mode": "quick" if quick else "all",
        "title": "AquaSat · Bengaluru lake surface indicators", "lakes": lake_names, "scenes": records, "coverage": model_records,
        "metrics": metrics, "boundary_area_audit": area_audit, "pipeline": statuses + [{"step": "SCL mask + resample + inward clip + indices + MNDWI + thresholds", "status": "complete"},
        {"step": "Rule-seeded RF + lake hold-out", "status": "complete"}, {"step": "Quarterly lake time series", "status": temporal_status}],
        "runtime_seconds": round(time.time() - t0, 1), "notes": ["All classifier labels are spectral-rule pseudo-labels, not ground truth.",
            "The Otsu/top-15% comparison reports same-scene candidate area and an open-water-seed false-positive proxy.",
            "The all-lake mode selects the clearest scene at <=30% scene cloud cover in each available quarterly lake window; missing cloudy windows are skipped.",
            "Otsu is used only when water-mask histogram effectiveness eta is at least 0.60; otherwise the adaptive candidate layer uses FAI > 0.02."]}
    OUT.mkdir(parents=True, exist_ok=True)
    _json(OUT / "results.json", data)
    _json(OUT / "metrics.json", metrics)
    _json(OUT / "timeseries.json", {"series": [{"lake": r["lake"], "date": r["date"], **m["coverage"]} for r, m in zip(records, model_records)], "sampling": "quarterly lake-window search, 2019–2026, <=30% scene cloud cover; missing quarters skipped"})
    _json(OUT / "hotspots.geojson", {"type": "FeatureCollection", "features": geo_features})
    _json(OUT / "lake-class-overlay.geojson", {"type": "FeatureCollection", "features": overlay_features})
    _json(OUT / "pipeline-status.json", {"steps": data["pipeline"], "runtime_seconds": data["runtime_seconds"]})
    _json(OUT / "boundary-audit.json", {"areas": area_audit, "area_definition": "OSM polygon planimetric area projected to UTM 43N; published area figures are approximate and may refer to different water extents/dates."})
    # A small SVG comparison figure accompanies the numeric JSON results.
    comparison_records = [r for r in records if r["date"] == latest_dates.get(r["lake"])]
    width, height = 720, max(160, 70 + 48 * len(comparison_records))
    bars = []
    for i, rec in enumerate(comparison_records):
        y = 42 + i * 48
        bars.append(f'<text x="12" y="{y+12}" font-size="13">{rec["lake"]}</text>')
        bars.append(f'<rect x="150" y="{y}" width="{min(500,rec["baseline_candidate_pct_water"]*5):.1f}" height="14" fill="#d9a441"/><text x="{160+min(500,rec["baseline_candidate_pct_water"]*5):.1f}" y="{y+12}" font-size="11">Top-15% {rec["baseline_candidate_pct_water"]:.1f}%</text>')
        bars.append(f'<rect x="150" y="{y+18}" width="{min(500,rec["otsu_candidate_pct_water"]*5):.1f}" height="14" fill="#087f70"/><text x="{160+min(500,rec["otsu_candidate_pct_water"]*5):.1f}" y="{y+30}" font-size="11">Otsu {rec["otsu_candidate_pct_water"]:.1f}%</text>')
    (OUT / "threshold-comparison.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}"><rect width="100%" height="100%" fill="white"/><text x="12" y="22" font-size="16" font-family="sans-serif">Latest scene per lake: candidates as percent of water mask</text>{"".join(bars)}</svg>')
    data["overlay_features"] = overlay_features
    data["hotspots"] = geo_features
    data["lake_centroids"] = [{"lake": name, "coordinates": [float(poly.centroid.x), float(poly.centroid.y)]} for name, poly in lake_polygons.items()]
    # data.js lets the dashboard open directly with file:// and no network or CDN.
    data["hand_labels"] = {"count": len(hand_labels), "train": metrics["hand_label_counts"]["train"], "test": metrics["hand_label_counts"]["test"], "metrics": hand_metrics}
    (DASH / "data.js").write_text("window.AQUASAT_DATA=" + json.dumps(data, allow_nan=False) + ";\n")
    print(json.dumps({"run_mode": data["run_mode"], "lakes_processed": len(records), "scene_ids": [r["scene_id"] for r in records],
        "weak_label_macro_f1": metrics["macro_f1"], "runtime_seconds": data["runtime_seconds"], "outputs": ["outputs/results.json", "outputs/metrics.json", "outputs/timeseries.json", "outputs/lake-class-overlay.geojson", "outputs/hotspots.geojson", "dashboard/data.js"]}, indent=2))
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--quick", action="store_true", help="2-lake live-demo subset")
    group.add_argument("--all", action="store_true", help="process one recent clear scene for all eight lakes")
    args = parser.parse_args()
    run(quick=args.quick or not args.all)


if __name__ == "__main__": main()
