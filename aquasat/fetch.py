"""Public data discovery and windowed Sentinel-2 COG reads."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import requests
import rasterio
from rasterio.features import geometry_mask
from rasterio.warp import reproject, Resampling, transform_geom
from rasterio.windows import from_bounds
from shapely.geometry import shape, mapping
from shapely.ops import transform as geom_transform
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
STAC = "https://earth-search.aws.element84.com/v1"
OVERPASS = "https://overpass-api.de/api/interpreter"
OVERPASS_ENDPOINTS = [OVERPASS, "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter"]
LAKES = {
    "Bellandur": (77.64, 12.91, 77.71, 12.96),
    "Varthur": (77.72, 12.92, 77.77, 12.97),
    "Agara": (77.61, 12.91, 77.64, 12.94),
    "Madiwala": (77.60, 12.91, 77.63, 12.94),
    "Hebbal": (77.58, 13.02, 77.62, 13.06),
    "Ulsoor": (77.60, 12.96, 77.63, 12.99),
    "Sankey Tank": (77.57, 13.00, 77.59, 13.02),
    "Kaikondrahalli": (77.67, 12.89, 77.70, 12.92),
}
ASSETS = {"B02": "blue", "B03": "green", "B04": "red", "B05": "rededge1", "B06": "rededge2",
          "B07": "rededge3", "B08": "nir", "B8A": "nir08", "B11": "swir16", "B12": "swir22", "SCL": "scl"}


def lake_polygon(name: str, refresh: bool = False):
    """Return OSM lake polygon. A cached polygon is reused on subsequent runs."""
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / "polygons" / (name.lower().replace(" ", "-") + ".geojson")
    if path.exists() and not refresh:
        return shape(json.loads(path.read_text())["features"][0]["geometry"])
    bbox = LAKES[name]
    query = f'[out:json][timeout:45];(way["natural"="water"]["name"~"{name}",i]({bbox[1]},{bbox[0]},{bbox[3]},{bbox[2]});relation["natural"="water"]["name"~"{name}",i]({bbox[1]},{bbox[0]},{bbox[3]},{bbox[2]});way["water"="lake"]["name"~"{name}",i]({bbox[1]},{bbox[0]},{bbox[3]},{bbox[2]});relation["water"="lake"]["name"~"{name}",i]({bbox[1]},{bbox[0]},{bbox[3]},{bbox[2]}););out geom;'
    polys = []
    source = "OpenStreetMap Overpass"
    for attempt in range(3):
        for endpoint in OVERPASS_ENDPOINTS:
            try:
                response = requests.post(endpoint, data={"data": query},
                    headers={"User-Agent": "AquaSat student research prototype/0.1", "Accept": "application/json"}, timeout=50)
                response.raise_for_status()
                for el in response.json().get("elements", []):
                    coords = el.get("geometry")
                    if coords:
                        ring = [(p["lon"], p["lat"]) for p in coords]
                        if len(ring) >= 4:
                            if ring[0] != ring[-1]: ring.append(ring[0])
                            polys.append(shape({"type": "Polygon", "coordinates": [ring]}))
                if polys: break
            except (requests.RequestException, ValueError):
                continue
        if polys: break
        time.sleep(1.5 * (2 ** attempt))
    if not polys:
        # OSM Nominatim also returns OSM relation/way geometry; this is a resilient
        # fallback for Overpass overload, not a different boundary source.
        for search_name in (f"{name}, Bengaluru", f"{name} Lake, Bengaluru"):
            resp = requests.get("https://nominatim.openstreetmap.org/search", params={"q": search_name,
                "format": "jsonv2", "polygon_geojson": 1, "limit": 5},
                headers={"User-Agent": "AquaSat student research prototype/0.1"}, timeout=45)
            resp.raise_for_status()
            for result in resp.json():
                geom = result.get("geojson")
                if geom and geom.get("type") in ("Polygon", "MultiPolygon"):
                    polys.append(shape(geom))
            if polys: break
        source = "OpenStreetMap Nominatim geometry fallback"
    if not polys:
        raise RuntimeError(f"OSM Overpass returned no named lake polygon for {name}; check the lake name/bbox or retry later")
    # Keep the largest matching water polygon; OSM relation member ways can duplicate/fragment.
    poly = max(polys, key=lambda p: p.area)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"name": name, "source": source}, "geometry": mapping(poly)}]}))
    return poly


def search_items(geometry, start="2019-01-01", end="2026-12-07", limit=1):
    resp = requests.post(f"{STAC}/search", json={"collections": ["sentinel-2-l2a"], "intersects": mapping(geometry),
        "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z", "query": {"eo:cloud_cover": {"lt": 40}}, "limit": limit}, timeout=60)
    resp.raise_for_status()
    items = resp.json().get("features", [])
    # Select low-cloud, recent items; quick runs ask for just one.
    return sorted(items, key=lambda f: (float(f.get("properties", {}).get("eo:cloud_cover", 100)), f["properties"].get("datetime", "")), reverse=False)


def _read_window(href: str, geom_geojson, target_profile=None):
    """Read a COG by its lake-sized pixel window, then warp to B02's 10 m grid."""
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif,.TIF"):
        with rasterio.open(href) as src:
            geom_native = transform_geom("EPSG:4326", src.crs, geom_geojson)
            geom = shape(geom_native)
            win = from_bounds(*geom.bounds, transform=src.transform).round_offsets().round_lengths()
            win = win.intersection(rasterio.windows.Window(0, 0, src.width, src.height))
            arr = src.read(1, window=win, boundless=False)
            tr = src.window_transform(win)
            if target_profile is None:
                return arr, tr, src.crs
            dest = np.zeros((target_profile["height"], target_profile["width"]), dtype=arr.dtype)
            reproject(arr, dest, src_transform=tr, src_crs=src.crs, dst_transform=target_profile["transform"],
                      dst_crs=target_profile["crs"], resampling=Resampling.nearest if arr.dtype.kind in "iu" else Resampling.bilinear)
            return dest


def fetch_scene(item: dict, polygon, cache_key: str) -> dict[str, np.ndarray]:
    """Read only per-lake COG windows, reproject 20 m bands to 10 m and cache arrays."""
    out = DATA / "scenes" / f"{cache_key}.npz"
    if out.exists():
        loaded = np.load(out)
        return {k: loaded[k] for k in loaded.files}
    gj = mapping(polygon)
    assets = item["assets"]
    missing = [v for v in ASSETS.values() if v not in assets]
    if missing: raise RuntimeError(f"STAC item lacks required assets: {missing}")
    b2, tr, crs = _read_window(assets["blue"]["href"], gj)
    from rasterio.transform import array_bounds
    h, w = b2.shape
    profile = {"height": h, "width": w, "transform": tr, "crs": crs}
    xform = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform
    metric = geom_transform(xform, polygon).buffer(-20)
    if metric.is_empty: metric = geom_transform(xform, polygon)
    localgeom = mapping(metric)
    mask = geometry_mask([localgeom], out_shape=(h, w), transform=tr, invert=True, all_touched=False)
    arrays = {"B02": b2.astype(np.float32)}
    for band, key in ASSETS.items():
        if band == "B02": continue
        arrays[band] = _read_window(assets[key]["href"], gj, profile)
        if band != "SCL": arrays[band] = arrays[band].astype(np.float32)
    # Apply STAC raster scale/offset where present; preserve reflectance as unit scale.
    for band, key in ASSETS.items():
        if band == "SCL": continue
        rb = assets[key].get("raster:bands", [{}])[0]
        scale, offset = float(rb.get("scale", 0.0001)), float(rb.get("offset", 0))
        arrays[band] = arrays[band] * scale + offset
    arrays["valid"] = mask.astype(np.uint8)
    arrays["transform"] = np.array(tuple(tr)[:6], dtype=np.float64)
    arrays["crs_wkt"] = np.array(crs.to_wkt())
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, **arrays)
    return arrays
