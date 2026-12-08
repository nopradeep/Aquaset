# AquaSat: Bengaluru lake surface indicators

A small, reproducible Phase-3 prototype for the Phase-1 satellite plan. It searches public Earth Search STAC for Sentinel-2 L2A COG scenes, obtains named lake outlines from OpenStreetMap (Overpass, with Nominatim geometry fallback), reads only lake-sized COG windows, applies SCL screening and a 20 m inward buffer, computes six indices, estimates water, compares a top-15% threshold with Otsu, and trains/evaluates a Random Forest using explicit spectral-rule pseudo-labels.

## Run it

From the repository root, with `uv` installed and internet access:

```bash
make setup       # creates aquasat/.venv from aquasat/pyproject.toml
make quick       # Bellandur + Ulsoor, one recent scene each; live demo mode
make test        # synthetic behavior, guard, and label-loader tests
make all         # quarterly lake scenes for 2019–2026 (clear windows only)
```

Equivalent entry point from this folder:

```bash
cd aquasat
uv sync --extra dev
nice -n 10 env OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 .venv/bin/python -m aquasat.run --quick
```

`--quick` is intentionally capped to two lakes and one scene per lake. The tested run duration is recorded in `RESULTS.md`. The public STAC/OSM endpoints can be busy; rerun after a short interval if a request times out. No accounts, tokens, GEE, GPU or local map tile server are required.

## Dashboard and outputs

Open `dashboard/index.html` directly after a successful run. It uses the generated `dashboard/data.js` and inline canvas drawing, so it works with `file://` and needs no CDN. The UI includes overview cards, georeferenced class blocks and toggleable hotspots, quarterly per-lake class trend charts, model metrics, threshold comparisons, pipeline status, and a hand-label page. Export labels and place the JSON in `labels/` for the next pipeline run. The dashboard works offline; the Esri World Imagery preview is optional and online-only.

Machine-readable outputs are written to `outputs/`: `results.json`, `metrics.json`, `timeseries.json`, `boundary-audit.json`, `lake-class-overlay.geojson`, `hotspots.geojson`, `pipeline-status.json`, and `threshold-comparison.svg`. Raw OSM geometries and cached scene windows are in `data/`; these are ignored by git. The class overlay contains georeferenced aggregated pixel blocks; candidate detections are not verified pollution.

## Processing details

- Source: Earth Search STAC API `https://earth-search.aws.element84.com/v1`, collection `sentinel-2-l2a`; COG bands are read over per-lake windows, cached, and fetched with at most four workers. In `--all`, the clearest scene under 30% reported cloud cover is selected in each available lake/quarter window for 2019–2026. Missing windows remain gaps. `--quick` uses one recent scene per demo lake.
- Boundary source: OSM named water features in city bboxes. Overpass retries three endpoints with exponential backoff. If unavailable, Nominatim geometry is used; provenance is stored per boundary and scene. `outputs/boundary-audit.json` compares projected polygon areas against approximate published extents and links the references.
- Cloud/shadow/cirrus screening: SCL retains classes 4, 5, 6, and 7 for the water-mask stage; the SCL band is sampled with nearest-neighbor resampling. The 20 m reflectance bands are reprojected to the B02 grid; the polygon is buffered inward by 20 m in UTM zone coordinates.
- Features: B02, B03, B04, B05, B06, B07, B08, B8A, B11, B12, MNDWI, NDVI, FAI, FDI, NDCI and NDTI. The formulas follow Chapter 4 of the Phase-1 report.
- The Random Forest has a lake-wise spatial hold-out when at least two lakes are processed. It reports per-class precision/recall/F1, confusion matrix, accuracy, macro-F1 and feature importance.
- Otsu effectiveness eta is computed on MNDWI/SCL-valid water pixels. Otsu is used only for eta >= 0.60 and at least 20 pixels; otherwise the adaptive candidate layer uses FAI > 0.02. Path and eta are recorded per scene. This is a literature-informed screening fallback, not a local validation: [Hu (2009) FAI overview](https://doi.org/10.1016/j.rse.2009.05.012), [Sentinel-2 inland-water FAI threshold example](https://www.mdpi.com/2072-4292/14/13/3155).
- Hand labels use `{scene_id,row,col,class,split}` records. The browser defaults to `split: test`; test pixels are excluded from weak-label training and scored separately. Mark selected points `train` to add them to training.

## Label honesty and limits

No MARIDA data was downloaded and no hand-checked satellite points were available. The classifier training labels are weak spectral rules derived from the same S2 indices (open water, turbid, algal, vegetation, foam-like reflectance). They are useful for checking code flow, not independent truth. Hold-out scores therefore report agreement with those rules and must not be presented as validated environmental classification accuracy. Froth cannot be chemically verified from these optical features.

The Otsu/top-15% comparison is made on identical pixels per scene. Candidate area is observable from the two algorithms. Its open-water false-positive proxy counts detections that overlap the pseudo-label's open-water seed class; because that label comes from spectral rules, it is not ground-truth false-positive area. No 50% reduction claim is made unless the particular output proxy supports it, and even then it remains exploratory.

The full run produces a quarterly-window series, not monthly composites; quarters with no clear scene are omitted. The quick run has one time point per lake. This is a data-download/labeling prototype, not a finished monitoring study. Scene selection, OSM naming, class thresholds, spatial resolution, mixed pixels, cloud cover, and inland-lake domain shift limit interpretation. Independent hand labels, event checks, and a reference-lake protocol remain necessary before scientific conclusions.

## Tests

`make test` covers index formulas, Otsu and its separability guard, SCL-aware water masking, fixed threshold behavior, label JSON loading, and Random Forest output shapes. It does not test public endpoint availability or establish model accuracy.
