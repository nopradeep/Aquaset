# AquaSat in 1 page (how to explain our project)

**One line:** we use free satellite photos to find and measure pollution floating on Bengaluru lakes (hyacinth, froth, algae) and show how it changes over the years on a dashboard.

**Why it matters (SDG 6, clean water):** lakes like Bellandur and Varthur get sewage, so they catch fire and get covered in froth and hyacinth. Right now people only test water by hand at a few spots, a few times a year. Satellites photograph every lake every ~5 days for free.

## How it works (5 steps)
1. **Get the photo.** Sentinel-2 satellite (European Space Agency, free). It sees normal colours *plus* infrared, which plants and froth reflect strongly but water doesn't.
2. **Find the water.** We use a formula called MNDWI (green vs short-wave infrared) to keep only water pixels. Each pixel is 10 m × 10 m.
3. **Find what's floating.** Six formulas (indices) like NDVI (plants), FAI (floating algae) and FDI (floating debris/froth) light up pixels that have something on the water.
4. **Decide the cut-off.** The seniors' old project always marked the top 15% brightest pixels as polluted, so even a clean lake showed pollution. We use **Otsu's method**, which picks the cut-off automatically for each photo, plus a safety check that falls back to a fixed scientific value when the photo doesn't have two clear groups.
5. **Name the type.** A **Random Forest** (machine learning) model labels each pixel as open water, turbid water, algae, hyacinth or froth. Then we compute the **% of each lake** covered by each type, for every date.

**Dashboard:** map of the 8 lakes with coloured pixels, % coverage per lake, trend over 2019–2026, model accuracy, and old method vs our method.

## Lakes
Polluted: Bellandur, Varthur, Agara, Madiwala, Hebbal, Ulsoor. Cleaner references: Sankey Tank, Kaikondrahalli.

## Why satellite and not drone
We have no drone, no flight permission and no drone images. Satellite data is free, already covers 2019–2026, and matches our Phase 1 report.

## Honest limits (say these if asked)
- Accuracy is measured against rule-based labels for now. Real hand labels (that's the labelling task) will give a true accuracy.
- 10 m pixels can't see small things like plastic bottles, and satellites can't measure chemistry (BOD, DO). That's future work with field samples.
- Clouds in the monsoon hide some months.

## Who explains what (suggested)
- Problem + SDG 6 + lakes: anyone
- Steps 1–3 (data + water + indices): 2 people
- Steps 4–5 (Otsu + Random Forest): 2 people
- Dashboard demo + results + limits: 1 person
