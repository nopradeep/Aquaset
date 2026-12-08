# Five-minute AquaSat demo

## Before the room

Run `make quick` with an internet connection, then open `aquasat/dashboard/index.html`. This short demo processes Bellandur and Ulsoor. For the full quarterly archive, run `make all`; windows without a scene below the 30% cloud cutoff are omitted. The generated dashboard and true-colour scene PNGs work offline.

## Click path and script

1. **Overview:** Point out the actual run date, lake count and water pixels. Explain that the class proportions use weak spectral-rule seeds, not ground truth.
2. **Lake map:** The colored blocks are georeferenced class predictions. Candidate hotspots are small, semi-transparent and can be toggled. They are unverified spectral detections.
3. **Coverage & trends:** Choose a lake to see each available quarterly scene date from 2019–2026. Gaps mean no qualifying clear scene; there is no interpolation.
4. **Model & comparison:** Explain that Otsu is accepted only when water-only histogram eta is at least 0.60 and there are at least 20 water pixels. Other scenes use the fixed FAI > 0.02 fallback. Compare the top-15% baseline and guarded adaptive counts on identical scenes, including when the baseline has fewer open-water-seed overlaps. Those overlaps are weak-label proxies.
5. **Label:** Choose a lake/date, click a pixel, choose one of five classes and mark it as training or independent test. Labels remain in browser localStorage. Export JSON and place it in `aquasat/labels/`; the next run reports hand-test metrics separately.
6. **Pipeline status:** Show the actual selected scene metadata, runtime and recorded boundary provenance. `outputs/boundary-audit.json` compares OSM polygon areas with approximate published values.

## If the network is unavailable

Use the existing generated dashboard only if its date is visible. The Esri imagery preview is optional and requires internet; the local scene image and label workflow do not. Do not describe cached output as a fresh run. Synthetic tests validate behavior, not environmental performance.
