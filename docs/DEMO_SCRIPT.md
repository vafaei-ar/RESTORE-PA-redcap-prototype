# Collaborator demonstration (v0.5)

Use only synthetic information. The demo snapshot date is December 11, 2026.

1. **Overview:** show the number of patients and episodes and the independent open-task counters. Click a counter to open a work queue.
2. **New entry:** create a new synthetic patient, optionally enter demographics, set admission to July 1, 2026, choose ischemic stroke and NIHSS 7. Create a draft. Notice that EHR linkage, treatment and discharge remain incomplete.
3. **Patients:** in the new case, complete acute treatment (e.g., IV thrombolysis Yes, TNK, door-to-needle 40 minutes, thrombectomy No), hospital course and discharge (July 4, mRS 2, Home). Use the save button in each section. No imported EHR values are invented.
4. **Follow-up:** record an unsuccessful contact on October 2, then a completed assessment on October 3 with mRS 1. Show the contact history, updated task state and change history.
5. **EHR linkage:** use Overview > EHR linkage > Work queue. Select a synthetic case with ambiguous linkage. Compare candidate encounters, then confirm one. Review the linked EHR values. Do not claim that the date match is validated for real data.
6. **Source reconciliation:** select a case with Source review. Record which value is accepted and a reason. Show both original source values and the recorded decision. Review history.
7. **Reports:** filter admission period and stroke type. Show outcomes, treatment, equity and synthetic cohort export. Explain known denominators, excluded episodes and missing outcomes. These are not actual hospital performance measures.
8. **Data quality / Data dictionary:** show missing fields, independent task flags, field definitions and provisional source mappings. Discuss what should enter the future REDCap build.

## Decisions to discuss

Which sections and fields are essential, who should enter them, when follow-up should occur, what reports the team needs, how to resolve source disagreement, and which institutional data interfaces and access controls are available.

The session resets when the browser session ends or the user confirms Reset demonstration. No edits persist to disk. This is not a clinical system.
