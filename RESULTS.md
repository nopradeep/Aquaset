# AquaSat prototype results

## Full run

The successful `make all` run completed on 2026-12-07 using Earth Search Sentinel-2 L2A COGs. It processed **232 lake/scene windows**: 29 selected acquisition dates from 2019-03-30 through 2026-11-23, with 29 scenes per lake for all eight lakes. Quarterly windows without a scene at or below 30% reported scene cloud cover were skipped. The run covered 1,693,629 valid pixels and 308,743 water-mask pixels and took **537.8 s**. Data arrays and true-colour previews are cached for resume-safe reruns.

The dates are quarterly samples, not monthly composites. Some quarterly windows are absent; values are not interpolated. Cloud cover is the Sentinel scene-level `eo:cloud_cover` property queried separately for each lake geometry, not a pixel-level cloud fraction.

## Threshold guard and same-scene comparison

Otsu effectiveness eta was calculated only over valid MNDWI/SCL water pixels. Otsu was selected for 174 of 232 scenes; 58 scenes used the FAI > 0.02 fallback because eta was below 0.60 or fewer than 20 water pixels were available. Mean eta was 0.721. The FAI threshold is a literature-informed screening value, not a Bengaluru-specific validated threshold. FAI thresholds around 0.02 have been used for floating matter/algae screening in remote-sensing studies ([Hu, 2009](https://doi.org/10.1016/j.rse.2009.05.012); [Sentinel-2 inland-water example](https://www.mdpi.com/2072-4292/14/13/3155)).

Both adaptive and top-15% baseline candidates use the same water pixels and minimum 9-pixel connected component filter. Across all scenes, the baseline overlapped the weak open-water seed class **1,973** times; the guarded adaptive method overlapped it **2,796** times. The baseline had fewer overlaps in 45 scenes, the adaptive method in 15, and 172 were ties. This proxy therefore favors the **baseline overall**; it is not observed false-positive area or independent validation. No false-positive reduction claim is supported.

| Lake | Scenes | Mean baseline candidates (% water) | Mean guarded-adaptive candidates (% water) | Baseline / adaptive open-water proxy |
|---|---:|---:|---:|---:|
| Bellandur | 29 | 7.1% | 32.6% | 627 / 1,110 |
| Varthur | 29 | 6.9% | 35.9% | 40 / 559 |
| Agara | 29 | 3.2% | 14.0% | 244 / 736 |
| Madiwala | 29 | 9.3% | 32.7% | 549 / 95 |
| Hebbal | 29 | 7.0% | 28.8% | 426 / 218 |
| Ulsoor | 29 | 2.6% | 5.5% | 22 / 27 |
| Sankey Tank | 29 | 1.3% | 2.6% | 46 / 14 |
| Kaikondrahalli | 29 | 3.3% | 15.5% | 19 / 37 |

The output `metrics.json` retains scene-level thresholds, eta, selected path, candidate area, and proxy counts. `threshold-comparison.svg` shows the latest scene per lake.

## Weak-label model results

The lake-wise hold-out is Kaikondrahalli. The RF was trained on 271,584 weak-rule pixels and evaluated on 5,186 held-out weak-rule pixels. Macro-F1 was **0.817** and accuracy **0.940** against those generated labels. This is not environmental classification accuracy. The larger quarterly sample includes more weak-label examples than the earlier annual prototype.

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Open water | 0.988 | 0.855 | 0.917 | 1,131 |
| Turbid water | 0.958 | 0.970 | 0.964 | 875 |
| Algal bloom | 0.958 | 0.991 | 0.974 | 1,390 |
| Water hyacinth | 1.000 | 1.000 | 1.000 | 1,635 |
| Froth / foam | 0.185 | 0.297 | 0.228 | 155 |

No hand-label files were present in `labels/`. Independent hand-label test count is **0**, so independent performance is not measured. The Label tab stores clicks in localStorage and exports JSON; exported files must be placed in `labels/` before rerunning. Test-split labels are excluded from weak-label training; train-split labels can join training.

## Boundary area audit

All eight polygons used in this run came from the **OpenStreetMap Nominatim geometry fallback**; Overpass geometry was unavailable in the cached boundary set. The audit projects polygons to UTM 43N and compares their planimetric area with approximate published areas. Published extents can use older or different definitions, so these are review flags, not proof of polygon error.

| Lake | OSM polygon (ha) | Published reference (ha) | Difference | Source |
|---|---:|---:|---:|---|
| Bellandur | 315.36 | 361.3 | -12.7% | [IISc/CES](https://wgbis.ces.iisc.ac.in/biodiversity/sahyadri_enews/newsletter/issue25/article1.htm) |
| Varthur | 154.32 | 180.8 | -14.6% | [IISc/CES](https://wgbis.ces.iisc.ac.in/energy/water/paper/ETR116/sec2.html) |
| Agara | 26.76 | 56.7 | -52.8% | [MoEF lake area summary](https://prod-qt-images.s3.amazonaws.com/indiawaterportal/import/sites/default/files/iwp2/Conservation_and_management_of_lakes___An_Indian_perspective_MoEF_2011.pdf) |
| Madiwala | 82.84 | 114.2 | -27.5% | [MoEF lake area summary](https://prod-qt-images.s3.amazonaws.com/indiawaterportal/import/sites/default/files/iwp2/Conservation_and_management_of_lakes___An_Indian_perspective_MoEF_2011.pdf) |
| Hebbal | 45.34 | 76.9 | -41.0% | [MoEF lake area summary](https://prod-qt-images.s3.amazonaws.com/indiawaterportal/import/sites/default/files/iwp2/Conservation_and_management_of_lakes___An_Indian_perspective_MoEF_2011.pdf) |
| Ulsoor | 37.87 | 49.8 | -23.9% | [MoEF lake area summary](https://prod-qt-images.s3.amazonaws.com/indiawaterportal/import/sites/default/files/iwp2/Conservation_and_management_of_lakes___An_Indian_perspective_MoEF_2011.pdf) |
| Sankey Tank | 12.48 | 15.0 | -16.8% | [Indian Express, 37.1 acres](https://indianexpress.com/article/cities/bangalore/bengaluru-sankey-lake-road-widening-project-8395775/lite/) |
| Kaikondrahalli | 16.54 | 19.4 | -14.8% | [Indian Express, 48 acres](https://indianexpress.com/article/cities/bangalore/lakes-of-bengaluru-publicized-for-its-restoration-kaikondrahalli-lake-today-is-in-a-shambles-8157130/) |

Agara and Hebbal have the largest differences and should receive manual boundary review before area-based conclusions. `outputs/boundary-audit.json` includes the machine-readable values and exact OSM source for each lake.

## Outputs and limits

The run generated `results.json`, `metrics.json`, `timeseries.json`, `boundary-audit.json`, `hotspots.geojson`, `lake-class-overlay.geojson`, `pipeline-status.json`, `threshold-comparison.svg`, `dashboard/data.js`, and 232 true-colour PNG previews under `dashboard/scenes/`. The dashboard's per-lake chart plots class percentages at the available scene dates.

All five model classes remain spectral-rule pseudo-labels until hand-checked labels are added. Surface percentages and candidate maps are exploratory indicators, not pollution or chemical water-quality measurements. Seasonal gaps, boundary differences, cloud metadata, mixed pixels, and the lack of independent labels limit interpretation.
