# RESTORE-PA prototype readiness review

Review date: 2026-12-11. Source: main at 67e088af90993f7d7a33ca19a36a67a16a0c7f3a.

## Assessment

The prototype demonstrates the intended combination of read-only EHR context and editable registry information using synthetic data. It is a functional discussion prototype, not a validated operational registry or production REDCap implementation. The next iteration should prioritize the registry coordinator's end-to-end workflow and correct data semantics before visual polish.

The remote [CI run](https://github.com/vafaei-ar/RESTORE-PA-redcap-prototype/actions/runs/41077096908) succeeded on Python 3.12 and 3.13. The inspected Python 3.13 log reports 26 passing tests and one dependency warning. This does not establish successful create/edit/reset workflows in a browser. This review inspected remote source and CI evidence, not a newly running browser or local checkout. The review environment could not resolve github.com for a local clone. No new test execution or visual rendering is claimed.

## Milestones

| Area | Status | Evidence or gap |
|---|---|---|
| Seeded synthetic episodes | Implemented | Generator and reproducibility tests; repeat-episode chronology unvalidated |
| Registry creation/update | Implemented, partial | Session-scoped store and entry forms; incomplete-field and save/reopen behavior need coverage |
| EHR provenance | Partial | Read-only fields and disposition comparison; separate source identity and immutable registry history missing |
| Reporting | Partial | Existing work queues and CSV reports; denominators and eligibility require correction |
| Workflow UX | Partial | Six pages render in AppTest; no current browser-level usability verification |
| REDCap handoff | Not started | Preliminary mapping is not an approved REDCap data dictionary |
| Production deployment | Out of scope | Synthetic-only; no approved PHI hosting, access control or institutional integration |

## Findings and recommended fixes

| Priority | Finding | Source | Acceptance criterion |
|---|---|---|---|
| P0 | Case Browser omits Not yet documented from its disposition choices although Registry Entry accepts it. Its list.index call can fail. | app/app.py:476–490; app/registry_store.py:15–18 | Create an incomplete episode, reopen and edit it in every applicable view without error. |
| P0 | Follow-up filters coerce unknown EHR mortality to false; newly created episodes mark hemorrhagic conversion false without abstraction. | app/app.py:587–594; app/registry_store.py:167 | Distinguish unknown, no and not applicable throughout storage, forms and reports. |
| P0 | Existing local Parquet is read without schema or synthetic-origin checks, and a network-accessible demo can be launched on a workstation. | app/app.py:66–70; scripts/run_demo.sh | Default to internally generated data; reject unsupported inputs, bind local demo to loopback by default. No claim that a synthetic ID prefix alone proves no PHI. |
| P1 | New entries require discharge date and default to completed-looking clinical values; update form lacks several fields available during creation. | app/registry_entry.py:74–135,172–214 | Support save-draft admission, later treatment/discharge completion and follow-up, without invented clinical facts. |
| P1 | Source linkage inferred from discharge disposition; registry-only records are assigned apparent EHR IDs and no independent linkage process exists. | app/app.py:216–245; app/registry_store.py:87–99,144–179 | Stable internal episode ID, nullable EHR encounter ID, separate registry identifier, explicit match state and synthetic crosswalk. |
| P1 | Registry edits may contradict retained etiology, treatment times or mortality; 90-day mRS 6 is accepted without corroborating death. | app/registry_store.py:36–99,189–224 | Validate dependent fields and distinguish data-quality conflicts from intended source disagreement; preserve source values and document reviewer resolution. |
| P1 | Generator draws repeat admission dates independently and does not prevent overlap or episodes after death; follow-up has no assessment date or as-of date. | synthetic_data/generate_demo_data.py:124–147,182–246 | Chronological patient histories, coherent event dates and explicit observation windows. |
| P1 | Mapping, schema and hardcoded controls disagree on editable fields, definitions and allowed values. | data_model/field_mapping.csv; data_model/schema.yaml; app/registry_store.py:19–24 | One authoritative typed field catalog drives form controls, validation, source/access flags and mapping export. Verify exact source codes with original forms before REDCap handoff. |
| P1 | Follow-up, treatment and readmission percentages use broad or mixed denominators, and one review status masks simultaneous needs. | app/app.py:95–186,572–602; app/registry_store.py:87–99 | Explicit eligible/known denominators, multiple independent work flags, and separate unknown/ineligible cases. |
| P2 | Search interprets regex input; case review and editing are duplicated across pages. | app/app.py:311–314,377–520; app/registry_entry.py | Literal search, direct navigation from report/work queue to episode, one shared edit workflow, and tests that ensure selected episode changes do not reuse stale form values. |
| P2 | Dependency floors are unbounded and no lock file is present. | requirements.txt; .github/workflows/ci.yml | Reproducible tested environment and clean-start checks on supported Python versions. |

## Proposed workflow (conceptual)

```mermaid
flowchart TD
  A[Registry overview and work queue] --> B[Patient search or new synthetic patient]
  B --> C[Select or create stroke episode]
  C --> D[Admission and stroke assessment]
  D --> E[Acute treatment and hospital course]
  E --> F[Discharge]
  F --> G[Follow-up]
  H[Separate synthetic EHR import] --> I[Link and compare source values]
  I --> C
  C --> J[Review discrepancies and record decisions]
  G --> K[Quality checks and reports]
  J --> K
```

Keep a draft/save workflow and section completion indicators. Add a dedicated follow-up work queue with due date and status. Place cohort statistics under Reports, with date, stroke type and appropriate denominator filters. Add a case-level source reconciliation panel with original source values, reviewed value, reason code and history. Separate patient identity, stroke episodes, source observations, follow-up records and review events logically. A lightweight in-memory or optional local synthetic-only SQLite implementation is sufficient for the demo. Do not build a production EHR or duplicate REDCap.

## Prioritized development plan

1. Reliability and synthetic-only boundary: correct crash paths, missingness and unsafe data loading. Test incomplete records and search inputs.
2. Data model and chronology: explicit source/episode IDs, typed fields, consistent patient timelines and independent work flags. Verify source separation and all report denominators.
3. Workflow UI: operational landing page, work queue, integrated patient/episode workspace, progressive admission/discharge/follow-up entry, clear save feedback and reset.
4. Reconciliation and reporting: demonstrate linked, unlinked, ambiguous and discordant synthetic records, with review decisions and history. Verify updates propagate to reports.
5. Release QA: scripted browser interaction tests for create, save, reopen, switch records, follow-up, reconcile and reset; browser screenshots at normal laptop widths; collaborator walkthrough. Keep production REDCap field selection and permissions for team input.

## Repository audit

| Check | Status | Evidence |
|---|---|---|
| Remote branch and CI | PASS | main SHA verified, latest run successful; no open PRs at snapshot |
| Source structure | PASS | No generated patient dataset filenames in tracked tree; no comprehensive content or secret scan performed |
| Synthetic output ignore rules | PASS | .gitignore covers generated outputs, parquet and local database files |
| Runtime synthetic-only guard | WARNING | External local Parquet accepted without validation |
| Source mapping and workflow docs | WARNING | Preliminary mapping and older two-column walkthrough need alignment |
| Dependency reproducibility | WARNING | Lower bounds only, no lock file |
| User interaction coverage | WARNING | AppTest navigation and model tests; no end-to-end create/edit/reset browser test identified |
| Local worktree, link check, visual QA | NOT CHECKED | Local checkout not available; remote source audit only |

This review proposes changes but does not modify application code or claim that the findings have been fixed. No real patient data were accessed. Clinical definitions, GWTG field scope, REDCap design and institutional security remain subject to collaborator approval.
