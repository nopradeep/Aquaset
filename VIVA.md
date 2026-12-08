# Likely evaluator questions

## Project-wide

**Why Sentinel-2 instead of drone RGB?** The Phase-1 plan and available data are Sentinel-2 L2A; no drone images were supplied. S2 provides calibrated multispectral surface reflectance, including red-edge and SWIR bands used by the indices.

**Does this detect microplastics or measure chemical water quality?** No. Microplastics are below the 10 m pixel scale, and BOD, dissolved oxygen, phosphate and similar quantities require in-situ sampling. This prototype estimates visible surface indicators only.

**Are the reported metrics ground-truth accuracy?** No. We did not obtain MARIDA or manually checked lake pixels. The current rule-seeded labels are pseudo-labels made from the indices, and hold-out scores show RF agreement with those rules. They cannot establish independent performance.

**Is the 50% false-positive target achieved?** No target is asserted as achieved. The software compares top-15% and Otsu on identical scene pixels and prints a weak open-water-seed overlap proxy. Independent labels are needed for a real false-positive evaluation.

**Is the 2019–2026 time series monthly?** No. The full run searches quarterly lake windows and selects the clearest scene under the 30% scene-cloud cutoff when available. Missing quarters stay missing; there is no interpolation. Monthly compositing and event validation remain future work.

**How are clouds and shoreline pixels handled?** SCL masks unsuitable pixels; imagery is clipped to an OSM lake geometry buffered inward by 20 m to reduce mixed shoreline pixels. Small lakes can still have few usable pixels.

**Why the Otsu guard?** Otsu's eta is measured on water-only pixels. The split is used only at eta >= 0.60 with at least 20 water pixels; otherwise the adaptive candidate layer falls back to FAI > 0.02. The threshold is literature-informed and still needs lake-specific independent validation.

**How are boundaries checked?** Overpass is retried across three endpoints with exponential backoff. If those endpoints fail, the pipeline uses the Nominatim OSM geometry fallback. The exact source is recorded; `outputs/boundary-audit.json` lists projected area and comparison references. Large differences should trigger manual boundary review.

**Can teammates contribute labels?** The offline Label tab stores clicks in browser localStorage and exports JSON. Place the exported file under `aquasat/labels/`. `split: train` points can train the RF; default `split: test` points are excluded from training and scored as a separate independent test set.

## Team role prompts (from the Phase-1 report)

- **Swapnil Gupta, team leader / ML and evaluation:** explain the five classes, feature vector, spatial hold-out, pseudo-label limits, and why macro-F1 is not yet validated accuracy.
- **Vikas M R, data pipeline and integrity:** explain Earth Search STAC, L2A COG windowed reads, SCL quality screening, band scale/offset, OSM polygon sources, and cached files.
- **Rohnak V Patil, backend and time series:** explain the static JSON outputs, quarterly lake-window selection, skipped cloudy windows, and what monthly compositing would require.
- **Ibrahim Zahi Shahidi, baseline and threshold validation:** explain top-15% versus guarded Otsu/FAI fallback on identical pixels, connected-component minimum size, and the weak-label false-positive proxy.
- **Pradeep H S, dashboard and visualisation:** explain the offline dashboard, quarterly trend chart, candidate toggle, hand-label export, class proportions, metrics and pipeline status.
