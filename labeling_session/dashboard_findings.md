# Dashboard findings
Severity | Reproduction and observed vs expected | Evidence | Proposed fix
---|---|---|---
P0 | Select a later Label date: third option snaps back to first rather than loading requested scene. | VERIFIED live, probes/events.txt; dashboard/index.html:56,59 | Populate dates only on lake change.
P0 | Apply a label by STAC ID: sibling windows receive unrelated coordinates. Even disjoint dates within an export do not protect unlabeled siblings. | VERIFIED static, aquasat/run.py:54,110,188; shared_ids.csv | Require lake,date,scene_id and raster dimensions.
P0 | Choose Varthur in Compare: Agara preview. Switch Label to sibling: marker filter matches unrelated point. Dedup can replace sibling. | VERIFIED live + static, events.txt; dashboard/index.html:51,58–59 | Use composite identity throughout.
P0 | Pan then release: a second label is written; only raster bounds are checked. No undo. | VERIFIED live, probes/events.txt and index.html:59 | Suppress click after drag; add undo and mask check.
P0 | Invalid split is accepted; bounds failures skipped; holdout training labels do not train. Single-lake fallback evaluates training data. | VERIFIED static model.py:14–39,64–77; run.py:110–115 | Validate before ingest and refuse unsplittable evaluation.
P0 | Proxy uses hand-mutated y; claim text constant. | VERIFIED run.py:108–128,268 | Use weak_seed_y and compute claim from actual counts.
P0 | Quick/full share output paths; generator omits outlines required by map clip. | VERIFIED run.py:271–302, index.html:38–42 | Isolate quick artifacts, emit geometry and restore clip before annotations.
P1 | Bundled overlay lacks dates on disk, latest only in dashboard. Scale capped but still labeled 5 km. | VERIFIED data_checks.json; index.html:42 | Export acquisition date and scale numeric distance with drawn length.
P1 | Compare displays same RGB twice rather than masks; trend smoothing counts quarter slots. | VERIFIED index.html:45–51 | Display masks; label smoothing by quarter.
P1 | Fixed search end, no next-page iteration, integer reflectance nearest-neighbor path and cache keyed by supplied name. | VERIFIED fetch.py:88–117 | Follow pagination, parameterize dates, choose resampling by band role, include acquisition and geometry in cache identity.
P1 | Storage writes/image failures have no recovery UI; online Esri not acquisition-matched. | VERIFIED static index.html:55–59 | Handle errors and clarify basemap date.
 
## Scientific interpretation
Kaikondrahalli weak-label holdout: accuracy 0.9398, macro-F1 0.8165, foam F1 0.228. Independent test n=0. Baseline 1,973 vs adaptive 2,796 open-water-seed overlap pixels: 50% reduction not demonstrated. All boundaries Nominatim fallback; Agara −52.8%, Hebbal −41.0% relative to reference definitions. Inspect [data checks](data_checks.json) and [window catalog](scene_catalog.csv), including zero-water windows where 0% is not measured absence.
 
## Reliability
RGB appearance is subjective: sediment vs open water, mats vs discoloration, foam vs cloud/glint. No field truth. Mixed 10 m pixels and resampled 20 m bands cannot resolve individual objects. An uncertain polygon and water mask cannot certify a click. Purposive selection, same-window correlation, temporal clustering and missing quarters limit representativeness. About 50 points would still give wide uncertainty: do not publish per-class F1. Keep test labels away from threshold tuning. Comparison lakes are not validated references. No inter-annotator agreement; independently recheck all medium and 15–20 random accepted points when available.
### Additional evidence
- Live: a black pixel (98,293) was accepted as Open water. Duplicate clicks replaced rather than incremented. Both DPRs hit the target at 4x/8x; at 1x the rounded synthetic click landed one pixel southeast. This does not establish a DPR defect. See [coordinate probes](probes/edge-cases.txt).
- File-mode screenshots had nonuniform map, trend and label canvases. Historical date and hotspot controls operated. Focus followed the label selections, zoom buttons, markers, export and basemap with solid outlines. See [map/keyboard probes](probes/map-keyboard.txt). No horizontal overflow in the two measured narrow layouts.
- Offline Esri returned zero natural width; never use it as acquisition-matched evidence. Simulated storage denial raised an exception. File-route PNG abort was inconclusive (nonzero natural width).
- Bounds geographic aspect corrected for latitude / PNG aspect: 0.977–1.005. All 232 PNG sizes matched. Weak count totals matched every scene; timeseries and metrics matched their source records. Varthur baseline/adaptive 6.9%/35.9%, proxy 40/559; Madiwala reverses the proxy direction (549/95). See [per-lake results](per_lake_thresholds.csv).
- CLI help at end of run.py says one recent scene, inconsistent with 29 windows/lake. Generated SVG labels adaptive as Otsu even for fallback; use adaptive path in the legend. RESULTS.md:5 and STATUS.md:14 broadly agree with bundled run size; 29 dates per lake does not imply every lake picked identical dates.
