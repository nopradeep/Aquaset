# Latest export: 24 test points across eight lakes

[Dashboard download](followup/aquasat-labels-YOUR_NAME-2026-12-08-RAW.json) ? [validation](followup/validation_report.md) ? [review ledger](followup/annotation_ledger.csv). Includes the previous four points; do not merge exports. 51 additional candidate locations inspected, 20 accepted, 31 withheld. Class counts: 18 open water, 5 algal bloom candidates, 1 turbid water, 0 foam or hyacinth. AI-assisted RGB interpretations only. No external group delivery made.

# Earlier result: 4 revised test labels

[Revised summary](revised/annotation_summary.md) ? [RAW dashboard export](revised/aquasat-labels-YOUR_NAME-2026-12-08-RAW.json) ? [enriched labels](revised/aquasat-labels-enriched.json) ? [ledger](revised/annotation_ledger.csv) ? [review queue](revised/uncertain_annotations.md) ? [validation](revised/validation_report.md) ? [corrected dashboard copy](revised/dashboard/index.html). RAW SHA256: b1dd73fd3a356fccaa3a61dc6b6d5adddda5d9d00f8c731123dd2984a70307e8.

The following section records the earlier December 7 audit, not the current label count.

# AquaSat handoff — 7 December 2026
**Empty production export; do not use as an evaluation dataset.** Assumption: around 50 points for <YOUR_NAME>, not 50 per lake. No personal lake assignment identified; planned all eight for <TEAM_LEAD_NAME>. Independent test split only. No production clicks. Fallback A: reviewed 27 candidate centers but could not support a class confidently on the imagery in an enterable window. Later date selection resets to the first date; rebuilding a JSON or bypassing the UI would not constitute a dashboard export. Probe clicks were isolated. No pipeline execution, or external message.

## Deliverables
- [Original browser download](aquasat-labels-YOUR_NAME-2026-12-07-RAW.json), [sidecar](aquasat-labels-enriched.json), [localStorage backup](localstorage_backup.json). Original SHA256: 73E385E05DDC7352FA1F6832170E598186645604AAB838F1B777925EFDEE4346.
- [Annotation summary and count matrix](annotation_summary.md), [review order](uncertain_annotations.md), [uncertain points](uncertain_annotations.csv), [blank human worksheet](human_labeling_worksheet.csv), [ledger CSV](annotation_ledger.csv), [ledger JSONL](annotation_ledger.jsonl).
- [Sampling plan](sampling_plan.csv), [scene catalog](scene_catalog.csv), [shared acquisitions](shared_ids.csv), [full window grids](contact_sheets/), [paired nearest-neighbor crops](crops/), [candidate overview](overview.png). Temporal comparison is approximate and not proof of persistence. Not all planned windows yielded reviewable candidate points.
- [Source inspection](code_inspection.md), [dashboard findings and reliability risks](dashboard_findings.md), [data checks](data_checks.json), [threshold table](per_lake_thresholds.csv), [capability check](capability_probe.md), [synthetic grid](probe.png), [production screenshot](screenshots/label-tab.png), [throwaway screenshots/logs](probes/).
- [Validator](validate_labels.py), [JSON results](validation_report.json), [validation summary](validation_report.md). Empty export, sidecar, storage and accepted ledger agree. No markers to swap-check; all distribution targets missed.
- [Team update](team_update_message.md). JSON/report deadline: Dec 9 night.
- [Baseline hashes](baseline_manifest.sha256), [final hashes](manifest_after.sha256). Empty comparison across 260 protected files; labels contains only .gitkeep.

## Execution record
Windows PowerShell, direct Python 3.12 commands; offline file URL in Chromium. Existing Playwright, NumPy, Pillow and Shapely; pyproj installed to session-local deps. No project sync, build or spectral fetch.
 
Command | Outcome
---|---
git status --short | Not a Git repository (fatal); hashes used instead
python -B -m pytest -q -p no:cacheprovider | 0; 8 passed
python -B labeling_session/prepare.py | 0; catalog, plan, grids and candidates
python -B labeling_session/browser_check.py | First 1 (non-section navigation button); corrected selector then 0
python -B labeling_session/report.py | 0; ledgers, findings and data consistency
python -B labeling_session/edge_cases.py | 0; DPR, duplicate and offline checks
python -B labeling_session/map_probe.py | First failed (file-origin canvas pixel read); screenshot-based check then 0
python -B labeling_session/supplement.py | 0; crop ticks, aspect and threshold comparisons
python -B labeling_session/validate_labels.py | 0; no schema/consistency errors, 13 distribution warnings
PowerShell Get-FileHash and Compare-Object | 0; no differences
 
**UNVERIFIED:** class identities, actual water mask and spectral values at candidate pixels; field truth; neighboring-image coregistration; historical missing-PNG recovery, tooltip on a known feature, and visual accuracy of every scale/zoom and responsive layout. Cloud or shadow absence cannot be certified for withheld points. No model predictions used as truth. No claim of independent accuracy. Neither 50 points nor full per-lake/season coverage was achieved. A human should resolve the date reset and acquisition identity before entering the review queue.
