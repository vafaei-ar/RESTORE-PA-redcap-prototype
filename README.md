# RESTORE-PA REDCap Prototype

Synthetic-only prototype of an integrated stroke registry workspace for collaborator discussion. The intended production system is REDCap with selected PCORI/PCORnet EHR context and Stroke Universe/GWTG abstraction, subject to institutional approval.

## v0.5 demonstration

The operational landing page prioritizes work requiring attention. Start or find a patient and episode, save a draft admission, complete clinical sections as information becomes available, link a synthetic EHR encounter, review source disagreements, add dated follow-ups, and review reports with explicit denominators.

- **Overview / Work queue:** separate, overlapping tasks with direct navigation to a case.
- **Patients / New entry:** synthetic patient identity, separate episode IDs, progressive admission, acute treatment, hospital course, discharge, follow-up and source review.
- **Follow-up:** dated contacts, 90-day target, due/overdue and death states. The fixed demo as-of date is December 11, 2026. The ±14-day assessment window is illustrative, not an approved GWTG definition.
- **Source review:** synthetic patient crosswalk, explicit encounter linkage, possible ambiguous matches, read-only EHR values, reconciliation decisions and session change history.
- **Reports / Data quality:** outcome, treatment, equity and missingness summaries with known/unknown/excluded denominators and synthetic CSV export.
- **Data dictionary:** generated directly from the active field catalog; not an approved REDCap import dictionary.

## Quick start

From the actual clone:

```bash
cd ~/works/repos/RESTORE-PA-redcap-prototype
source .venv/bin/activate
pip install -r requirements.txt
bash scripts/run_demo.sh
```

For a new environment, use Python 3.12 or 3.13 and create the venv first. Open http://127.0.0.1:8501. The local demo binds to loopback by default. Dependencies are constrained to the versions recorded in prior CI environments.

The application generates 200 synthetic episodes and 180 patients in memory. It never loads an external patient data file. The base synthetic generator remains available separately for historical demonstration outputs, but these are not inputs to the active app. Session changes are not stored on disk. Use **Reset demonstration** to restore the seeded workspace.

## Architecture

- `app/field_catalog.py`: active typed fields, labels, choices, conditions and provisional source definitions.
- `app/workspace_model.py`: separate patient, registry episode, EHR source, link, follow-up and history collections.
- `app/app.py`: active Streamlit interface.
- `synthetic_data/generate_demo_data.py`: base synthetic generator. The active adapter enforces nonoverlap, chronological episodes and outcome windows.
- `data_model/field_mapping.csv`, `data_model/schema.yaml` and `app/registry_store.py`: historical v0.4 prototype references, not the authority for active fields.
- `tests/`: model and UI regression tests.
- `scripts/browser_smoke.py`: Chromium navigation and screenshots at two viewport widths.

See [the collaborator walkthrough](docs/DEMO_SCRIPT.md) and [security boundary](SECURITY.md).

## Validation

```bash
python -m pytest -q
```

CI checks Python 3.12 and 3.13, plus a separate Chromium smoke job. The AppTest suite exercises application interactions, and Chromium verifies navigation and captures screenshots. The screenshot artifact is not itself a human usability evaluation.

## Current status

<!-- project-status:start -->
See [current project status](docs/PROJECT_STATUS.md) and [prototype readiness review](docs/progress/LATEST.md).
<!-- project-status:end -->

**Synthetic demonstration only.** This application has no clinical authentication, database persistence, institutional audit log, production REDCap integration or real patient data. Do not enter real patient information, real identifiers or dates into the demo. Source mappings, clinical definitions, registry scope and production data permissions require collaborator approval.
