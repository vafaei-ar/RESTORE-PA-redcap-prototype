# RESTORE-PA current project status

**Stage:** v0.5 synthetic operational workflow candidate. Not production-ready.

The [December 11 readiness review](progress/2026-12-11_project_report.md) identified the priorities addressed by the candidate.

| Milestone | State in candidate |
|---|---|
| Separate source records and registry identity | Implemented |
| Progressive registry abstraction | Implemented |
| Explicit source linkage and reconciliation | Implemented, simulated |
| Dated follow-up and report denominators | Implemented, provisional definitions |
| Synthetic-only runtime and loopback launch | Implemented |
| AppTest and Chromium validation | Tests added; check PR CI for execution evidence |
| REDCap integration and approval | Not started |

The live dictionary uses app/field_catalog.py. Existing mappings and the earlier generator/store remain historical references. No external patient data are read and no edits persist outside the browser session. The follow-up window, field requirements, demographic definitions and reporting eligibility are demo assumptions. Clinical validation and final collaborator field selection remain open.
