# RESTORE-PA current project status

**Stage:** Functional synthetic discussion prototype. Not production-ready.

**Reviewed:** 2026-12-11, main at `67e088af90993f7d7a33ca19a36a67a16a0c7f3a`. [Full readiness review](progress/LATEST.md).

| Milestone | State |
|---|---|
| Synthetic data and initial views | Implemented |
| Registry creation and update | Implemented, incomplete workflow |
| Source linkage and reconciliation | Partial, simulated |
| Reports and follow-up | Partial, denominator corrections needed |
| End-to-end user interaction validation | Not verified |
| Production REDCap dictionary and integration | Not started; requires collaborator decisions |

**Next release priorities:** Fix incomplete-record crash and missingness, enforce the synthetic-only boundary, separate episode identity and source linkage, centralize field definitions, redesign around a registry coordinator work queue and longitudinal episode entry, and verify browser interactions. Latest remote CI passed on Python 3.12 and 3.13, with 26 tests reported in the inspected Python 3.13 log. No new local execution or visual review was possible in this audit.

Do not introduce real patient data or production credentials.
