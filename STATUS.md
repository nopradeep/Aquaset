# AquaSat Phase-3 prototype status

## What works

- Earth Search Sentinel-2 L2A COG discovery and cached lake-sized window reads. `make all` selected clear (scene cloud cover <=30%) quarterly scenes separately for each of eight lake geometries from 2019–2026. Missing quarter windows are recorded; the series is not interpolated.
- SCL-aware MNDWI water mask, 20 m to 10 m resampling, inward polygon buffer, six indices, and a water-only Otsu effectiveness guard. Otsu is accepted only at eta >=0.60 with at least 20 water pixels; otherwise the adaptive layer uses FAI >0.02. Each scene records eta and selected path.
- Same-scene comparison against the top-15% baseline. The run reports baseline and adaptive candidate areas and weak open-water-seed overlap proxies by scene and lake. Overall the baseline proxy is lower; the output makes no reduction claim.
- Five-class Random Forest and lake-wise weak-label hold-out metrics. Hand-label JSON files under `labels/*.json` can add train points and an independent test split; test points are excluded from weak-label training and scored separately. No hand labels were present in this run.
- Offline dashboard with per-lake class trend lines, selected scene dates, matching legend colours, a hotspot toggle, and a Label tab. True-colour PNGs are rendered from the selected Sentinel-2 arrays. Label clicks persist in browser localStorage and export JSON; place the download in `labels/` for the next run. Esri World Imagery is optional and online-only.
- OSM provenance and area audit. Each polygon records its actual source. The current full run used cached Nominatim geometry for all lakes. Overpass retries and alternate endpoints are implemented; set `AQUASAT_REFRESH_BOUNDARIES=1` to force refresh attempts. The audit flags the large Agara and Hebbal differences from published approximate extents for manual review.

## Full-run findings (2026-12-07)

- `make all`: exit 0; 232 lake/scene windows (29 acquisition dates x 8 lakes), 2019-03-30 to 2026-11-23, 537.8 seconds; weak-label macro-F1 0.8165425791266792.
- Across 232 windows, baseline open-water proxy = 1,973 pixels and guarded adaptive proxy = 2,796. Baseline had fewer proxy overlaps in 45 windows, adaptive in 15, and 172 tied. Proxy counts are weak-label overlap, not ground-truth false positives.
- The full run used 174 Otsu splits and 58 FAI fallbacks. Independent hand-label test set size = 0.
- Polygon areas from cached Nominatim geometry: Bellandur 315.36 ha, Varthur 154.32 ha, Agara 26.76 ha, Madiwala 82.84 ha, Hebbal 45.34 ha, Ulsoor 37.87 ha, Sankey Tank 12.48 ha, Kaikondrahalli 16.54 ha. Published-reference differences and URLs are in `outputs/boundary-audit.json` and `RESULTS.md`.

## Commands run and outputs

| Command | Output |
|---|---|
| `make test` | Exit 0: `8 passed in 0.66s`. Covers indices, accepted/rejected Otsu guard paths, water mask, threshold behavior, label loader and model output. |
| `aquasat/.venv/bin/python -m py_compile aquasat/aquasat/run.py aquasat/aquasat/fetch.py aquasat/aquasat/model.py aquasat/aquasat/detection.py` | Exit 0. |
| `python3 -c 'import re; s=open("aquasat/dashboard/index.html").read(); x=re.findall(r"<script>(.*?)</script>",s,re.S)[0]; open("/tmp/aquasat-inline-dashboard.js","w").write(x)' && node --check /tmp/aquasat-inline-dashboard.js` | Exit 0. |
| `node --check aquasat/dashboard/data.js` | Exit 0. |
| `aquasat/.venv/bin/python -c 'import json; from pathlib import Path; p=Path("aquasat/outputs"); d=json.loads((p/"results.json").read_text()); a=json.loads((p/"boundary-audit.json").read_text()); g=json.loads((p/"lake-class-overlay.geojson").read_text()); h=json.loads((p/"hotspots.geojson").read_text()); assert len(d["scenes"])==232 and len(d["coverage"])==232 and len(a["areas"])==8; assert all(s["adaptive_path"] in ("otsu","FAI fallback (0.02)") for s in d["scenes"]); assert all(len(x["geometry"]["coordinates"][0])>=4 for x in g["features"]); print("232 scenes; 8 lake audits;",len(g["features"]),"class polygons;",len(h["features"]),"hotspots")'` | `232 scenes; 8 lake audits; 2712 class polygons; 1267 hotspots`. |
| `make all` | Exit 0. JSON summary: `run_mode=all`, `lakes_processed=232`, `weak_label_macro_f1=0.8165425791266792`, `runtime_seconds=537.8`. Generated `outputs/results.json`, `metrics.json`, `timeseries.json`, `boundary-audit.json`, `lake-class-overlay.geojson`, `hotspots.geojson`, `pipeline-status.json`, `threshold-comparison.svg`, `dashboard/data.js`, and 232 PNG scene previews. |

The final full run emits a Shapely deprecation warning while computing area audit geometries; it completes successfully. For transparency: the first `make all` attempt exited 2 with `UnboundLocalError` at the PNG bounds calculation; the import-scope issue was fixed. A second sequential `make all` attempt was interrupted with exit 130 after slow progress. STAC queries were then batched by lake/year and COG windows fetched with at most four workers. The final `make all` completed successfully, using the partial scene cache where available.

## Limits and remaining validation

- All model labels remain spectral-rule pseudo-labels. Weak-label metrics show agreement with those rules, not environmental accuracy. No independent hand-label results exist until the team exports and adds labels.
- The FAI >0.02 fallback and eta cutoff are screening choices and need independent lake-specific validation.
- Nominatim geometries are the active boundaries in this run. The Agara and Hebbal area differences are large; manually inspect those polygons and any changed geometry before interpreting area. A forced Overpass refresh requires rerunning `make all` to regenerate imagery-derived outputs.
- The quarterly signal is sparse seasonal sampling, not monthly composites. Cloud cover uses scene-level STAC metadata queried for each lake window; it is not a locally calculated pixel cloud fraction.
- No in-situ or news-event validation is included. The pipeline does not establish pollution, microplastic, or chemical water-quality measurements.

## Dashboard UI refresh (2026-12-07)

- Reworked `dashboard/index.html` with consistent spacing, light cards, responsive layouts, projector-friendly chart/map sizing, keyboard focus styles, and a print stylesheet for report output. The page remains self-contained apart from local `data.js` and scene images; it uses no CDN, external font, or external script.
- The overview map now defaults candidate hotspots off, shows the latest classified scene per lake, draws cached OSM lake boundaries over the class layer, and includes a north arrow, approximate 5 km scale, class/date/coverage hover details, zoom, pan, and lake/date filters. Class colours use the Okabe–Ito colour-blind-friendly palette.
- The trend chart has class visibility controls, a three-observation rolling-mean toggle, and a quarterly axis that leaves missing quarters as gaps. Labeling now uses a 2nd–98th percentile per-channel stretch on a large image canvas, with pixel zoom/pan, crosshair cursor, and saved-point markers.
- The model view includes a weak-label confusion-matrix heatmap and same-scene true-colour context beside the baseline and adaptive candidate percentages. Candidate mask rasters are not generated by the pipeline, so the two images are explicitly labeled as shared scene context and no mask pixels are implied.
- Fixed the missing sentence boundary after the no-ground-truth disclaimer.
- Regenerated `dashboard/data.js` from the existing `outputs/results.json`, `lake-class-overlay.geojson`, `hotspots.geojson`, and cached polygon geometries (232 scenes, 2,712 class polygons, 8 lake outlines, 1,267 candidate features); retained cached lake centroids from the prior bundle. No scenes were downloaded or recomputed.
- `make test`: exit 0, 8 passed. `node --check` passed for the inline dashboard script and `dashboard/data.js`.
- Screenshot/open-in-browser check could not be completed: the computer-use browser host reported unavailable and no browser surfaces were present. The page was not visually inspected in a browser during this refresh.

## Dashboard bug fixes (2026-12-07)

- Moved the per-channel 2–98% true-colour stretch into PNG generation so scene images remain readable from `file://`. Updated the existing 232 previews using the same histogram stretch. The browser now draws the prepared image directly; label row/column mapping remains tied to the original PNG pixel grid and no file image is read back through canvas `getImageData`.
- Added scene dates to class-cell feature properties and the current dashboard bundle, restoring the latest-scene filter. Map cells are filled and clipped to the selected lake outline, and selecting a lake fits the map to that lake's bounds. The scene-date options are populated from the selected lake's scenes.
- `make test`: exit 0, 8 passed. Inline dashboard JavaScript, `data.js`, and `run.py` syntax checks passed.
- Requested headless `file://` screenshots and console check remain unverified. Chromium failed before page launch with `sandbox_host_linux.cc:41: Check failed: . shutdown: Operation not permitted`; the elevated retry could not be approved, and the computer-use browser host reports unavailable. A generated scene PNG was visually inspected directly, but the dashboard was not visually inspected in a browser.
