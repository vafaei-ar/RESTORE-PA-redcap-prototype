"""Typed synthetic-only registry field catalog. Proposed demo definitions, not GWTG certification rules."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Field:
    key: str
    label: str
    phase: str
    kind: str
    source: str
    choices: tuple = ()
    minimum: int = 0
    maximum: int = 100
    required: bool = False
    when: str = ""

STROKES = ("Ischemic stroke", "TIA", "ICH", "SAH", "Undetermined")
DISPOSITIONS = ("Home", "Home health", "Inpatient rehab", "Skilled nursing facility", "Hospice", "Expired", "Other")
ETIOLOGIES = {
    "Ischemic stroke": ("Large artery atherosclerosis", "Cardioembolic", "Small vessel", "Cryptogenic", "Other determined"),
    "TIA": ("Probable vascular", "Cryptogenic", "Other determined"),
    "ICH": ("Hypertensive", "Anticoagulant-associated", "Amyloid angiopathy", "Other"),
    "SAH": ("Aneurysmal", "Non-aneurysmal", "Other"),
    "Undetermined": (),
}
FIELDS = (
    Field("admit_date", "Admission date", "Admission", "date", "Stroke Universe: Admit Date", required=True),
    Field("stroke_type", "Stroke type", "Admission", "choice", "Stroke Universe: Type", STROKES, required=True),
    Field("nihss_admit", "Admission NIHSS", "Admission", "int", "Stroke Universe: NIHSS on Admission", maximum=42, required=True),
    Field("mrs_admit", "Admission mRS", "Admission", "int", "Stroke Universe: mRS at Admission", maximum=5),
    Field("stroke_etiology", "Stroke etiology", "Admission", "etiology", "Stroke Universe: Stroke Etiology"),
    Field("last_known_well", "Last known well", "Acute treatment", "datetime", "Stroke Universe: LKW"),
    Field("arrival_datetime", "Arrival date and time", "Acute treatment", "datetime", "Stroke Universe: Arrival Date & Time"),
    Field("iv_thrombolysis", "IV thrombolysis", "Acute treatment", "bool", "Stroke Universe: tPA/TNK", required=True),
    Field("thrombolytic_agent", "Thrombolytic agent", "Acute treatment", "choice", "Stroke Universe: tPA/TNK", ("TNK", "tPA"), required=True, when="iv_thrombolysis"),
    Field("door_to_needle_min", "Door-to-needle (minutes)", "Acute treatment", "int", "Stroke Universe: DTN", maximum=1440, when="iv_thrombolysis"),
    Field("thrombectomy", "Mechanical thrombectomy", "Acute treatment", "bool", "Stroke Universe: Thrombectomy", required=True),
    Field("door_to_puncture_min", "Door-to-puncture (minutes)", "Acute treatment", "int", "Stroke Universe: DTP", maximum=2880, when="thrombectomy"),
    Field("hemorrhagic_conversion", "Hemorrhagic conversion", "Hospital course", "bool", "Stroke Universe: Hemorrhagic Conversion", required=True),
    Field("discharge_date", "Discharge date", "Discharge", "date", "Stroke Universe: Discharge Date", required=True),
    Field("nihss_discharge", "Discharge NIHSS", "Discharge", "int", "Stroke Universe: NIHSS at Discharge", maximum=42),
    Field("mrs_discharge", "Discharge mRS", "Discharge", "int", "Stroke Universe: mRS at Discharge", maximum=6, required=True),
    Field("registry_discharge_disposition", "Discharge destination", "Discharge", "choice", "Stroke Universe: D/C Location", DISPOSITIONS, required=True),
)
BY_KEY = {f.key:f for f in FIELDS}
PHASES = ("Admission", "Acute treatment", "Hospital course", "Discharge")
PATIENT_FIELDS = (
    Field("age", "Age at first recorded episode", "Patient", "int", "Registry demographic (demo)", minimum=18, maximum=110),
    Field("sex", "Sex", "Patient", "choice", "Registry demographic (demo)", ("Female","Male","Unknown")),
    Field("race", "Race", "Patient", "choice", "Registry demographic (demo)", ("White","Black/African American","Asian","Other/Multiple","Unknown")),
    Field("ethnicity", "Hispanic/Latino ethnicity", "Patient", "choice", "Registry demographic (demo)", ("Yes","No","Unknown")),
    Field("ruca_code", "RUCA code (demo)", "Patient", "int", "PCORnet local extension: RUCA_CODE", minimum=1, maximum=10),
)
EHR_FIELDS = {
    "PATID": "PCORnet patient identifier",
    "ENCOUNTERID": "PCORnet encounter identifier",
    "admit_date": "EHR admission date",
    "discharge_date": "EHR discharge date",
    "pcori_discharge_disposition": "EHR discharge destination",
    "ldl": "LDL (mg/dL)",
    "glucose": "Glucose (mg/dL)",
    "creatinine": "Creatinine (mg/dL)",
    "death_in_hospital": "EHR in-hospital death",
    "mortality_90d": "EHR 90-day mortality",
    "readmission_30d": "Recorded 30-day readmission",
    "ed_revisit_30d": "Recorded 30-day ED revisit",
}
COMPARE = {"admit_date":"admit_date", "discharge_date":"discharge_date", "registry_discharge_disposition":"pcori_discharge_disposition"}
FOLLOWUP_FIELDS = {
    "date": "Assessment / contact date",
    "status": "Contact outcome",
    "mrs": "Modified Rankin Scale",
    "recurrent_stroke": "Recurrent stroke reported",
}
FOLLOWUP_STATUSES = ("Completed", "Unable to reach", "Declined", "Death confirmed")
REASONS = ("Registry/chart review", "EHR verified", "Source timing differs", "Unable to establish", "Other (demo)")
