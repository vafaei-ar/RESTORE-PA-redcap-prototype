"""Session-local, synthetic-only registry workspace.

Separate registry records, EHR observations, linkage, assessments and audit events.
No file input, external identifiers, database connections or real patient data.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
import pandas as pd

try:
    from .field_catalog import (FIELDS, BY_KEY, PHASES, PATIENT_FIELDS, COMPARE, ETIOLOGIES,
                                FOLLOWUP_STATUSES, REASONS)
except ImportError:
    from field_catalog import (FIELDS, BY_KEY, PHASES, PATIENT_FIELDS, COMPARE, ETIOLOGIES,
                               FOLLOWUP_STATUSES, REASONS)
from synthetic_data.generate_demo_data import generate_demo_data

AS_OF = date(2026, 12, 11)
WINDOW = 14  # proposed demo window around discharge + 90 days, not a GWTG rule


def missing(value):
    return value is None or bool(pd.isna(value))


def clean(value):
    if missing(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime(warn=False)
    if hasattr(value, "item"):
        return value.item()
    return value


def as_date(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def as_datetime(value):
    if value is None:
        return None
    if isinstance(value, pd.Timestamp):
        return value.floor("min").to_pydatetime()
    return value if isinstance(value, datetime) else datetime.fromisoformat(str(value))


def show(value):
    if missing(value):
        return "Not recorded"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    return str(value)


def normalize(field, value):
    if missing(value):
        return None
    if field.kind == "bool":
        if type(value) is not bool:
            raise ValueError(f"{field.label}: select Yes, No, or Not recorded.")
        return value
    if field.kind == "int":
        if isinstance(value, bool) or int(value) != value or not field.minimum <= int(value) <= field.maximum:
            raise ValueError(f"{field.label}: enter an integer from {field.minimum} to {field.maximum}.")
        return int(value)
    if field.kind == "choice" and value not in field.choices:
        raise ValueError(f"{field.label}: invalid choice.")
    if field.kind == "date":
        return as_date(value)
    if field.kind == "datetime":
        return as_datetime(value)
    return value


class Workspace:
    def __init__(self):
        self.patients = {}
        self.episodes = {}
        self.ehr = {}
        self.links = {}
        self.followups = {}
        self.resolutions = {}
        self.history = []
        self.as_of = AS_OF

    def _event(self, action, episode_id, field, before, after):
        self.history.append(dict(time=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                 episode=episode_id, action=action, field=field,
                                 before=show(before), after=show(after)))

    def _next(self, records, prefix):
        return f"{prefix}{max([int(k.rsplit('-',1)[-1]) for k in records] or [0])+1:05d}"

    def create_patient(self, values):
        if set(values) - {f.key for f in PATIENT_FIELDS}:
            raise ValueError("Only defined synthetic demographics may be entered.")
        patient_id = self._next(self.patients, "SYN-P-")
        data = {f.key: normalize(f, values.get(f.key)) for f in PATIENT_FIELDS}
        self.patients[patient_id] = dict(data, patient_id=patient_id,
                                       mrn=patient_id.replace("SYN-P-", "SYN-MRN-"),
                                       patid=None)
        return patient_id

    def _death_date(self, episode_id, record=None):
        ep = record if record is not None else self.episodes[episode_id]
        dates = []
        if ep.get("registry_discharge_disposition") == "Expired" and ep.get("discharge_date"):
            dates.append(ep["discharge_date"])
        dates += [f["date"] for f in self.followups.get(episode_id, []) if f["status"] == "Death confirmed"]
        ehr = self.source(episode_id)
        if ehr and ehr.get("death_date"):
            dates.append(ehr["death_date"])
        return min(dates) if dates else None

    def _validate_episode(self, episode_id, ep):
        admit, discharge = ep.get("admit_date"), ep.get("discharge_date")
        if admit is None:
            raise ValueError("Admission date is required.")
        if admit > self.as_of or discharge is not None and discharge > self.as_of:
            raise ValueError("Clinical dates cannot be after the demo as-of date.")
        if discharge is not None and (admit is None or discharge < admit):
            raise ValueError("Discharge requires an admission date and cannot precede it.")
        stroke = ep.get("stroke_type")
        etiology = ep.get("stroke_etiology")
        if etiology is not None and etiology not in ETIOLOGIES.get(stroke, ()):
            raise ValueError("Select an etiology consistent with the stroke type.")
        if stroke != "Ischemic stroke" and (ep.get("iv_thrombolysis") is True or ep.get("thrombectomy") is True):
            raise ValueError("This demo records acute reperfusion treatment only for ischemic stroke.")
        arrival, lkw = ep.get("arrival_datetime"), ep.get("last_known_well")
        if arrival and lkw and lkw > arrival:
            raise ValueError("Last known well cannot be after arrival.")
        if arrival and discharge and arrival.date() > discharge:
            raise ValueError("Arrival cannot be after discharge.")
        disp, mrs = ep.get("registry_discharge_disposition"), ep.get("mrs_discharge")
        if mrs == 6 and disp not in (None, "Expired") or disp == "Expired" and mrs not in (None, 6):
            raise ValueError("Discharge mRS and expired disposition disagree.")
        if (disp is not None or mrs is not None) and discharge is None:
            raise ValueError("Record a discharge date before discharge outcome information.")
        if disp == "Expired" and any(f["status"] != "Death confirmed" for f in self.followups.get(episode_id, [])):
            raise ValueError("An in-hospital death cannot have later contact assessments.")
        for assessment in self.followups.get(episode_id, []):
            if discharge is None or assessment["date"] < discharge:
                raise ValueError("Discharge must precede all follow-up contacts.")
        for other_id, other in self.episodes.items():
            if other_id == episode_id or other["patient_id"] != ep["patient_id"]:
                continue
            other_admit, other_discharge = other.get("admit_date"), other.get("discharge_date")
            if admit is not None and other_admit is not None:
                if (other_discharge is None or admit <= other_discharge) and (discharge is None or other_admit <= discharge):
                    raise ValueError("Stroke episodes for one patient cannot overlap.")
                other_death = self._death_date(other_id)
                if other_death is not None and admit > other_death:
                    raise ValueError("Admission cannot occur after a recorded death.")
                death = self._death_date(episode_id, ep)
                if death is not None and other_admit > death:
                    raise ValueError("This death precedes another recorded admission.")

    def create_episode(self, patient_id, values):
        if patient_id not in self.patients:
            raise ValueError("Select a synthetic patient.")
        episode_id = self._next(self.episodes, "SYN-EP-")
        ep = dict(episode_id=episode_id, patient_id=patient_id,
                  fin=episode_id.replace("SYN-EP-", "SYN-FIN-"))
        ep.update({f.key: None for f in FIELDS})
        if set(values) - set(BY_KEY):
            raise ValueError("Only registry fields may be edited.")
        ep.update({k: normalize(BY_KEY[k], v) for k, v in values.items()})
        if ep["admit_date"] is None:
            raise ValueError("Admission date is needed to start an episode.")
        self._clear_inactive(ep)
        self._validate_episode(episode_id, ep)
        self.episodes[episode_id] = ep
        self.followups[episode_id] = []
        self._event("Create episode", episode_id, "episode", None, episode_id)
        return episode_id

    def _clear_inactive(self, ep):
        for f in FIELDS:
            if f.when and ep.get(f.when) is not True:
                ep[f.key] = None

    def update(self, episode_id, values):
        if set(values) - set(BY_KEY):
            raise ValueError("Imported EHR fields and identifiers are read-only.")
        previous = self.episodes[episode_id]
        ep = dict(previous)
        ep.update({k: normalize(BY_KEY[k], v) for k, v in values.items()})
        self._clear_inactive(ep)
        self._validate_episode(episode_id, ep)
        ehr = self.source(episode_id)
        if ehr and abs((ep["admit_date"] - ehr["admit_date"]).days) > 1:
            raise ValueError("Unlink the EHR encounter before changing admission outside the match window.")
        self.episodes[episode_id] = ep
        for f in FIELDS:
            if previous[f.key] != ep[f.key]:
                self._event("Registry edit", episode_id, f.key, previous[f.key], ep[f.key])
                self.resolutions.pop((episode_id, f.key), None)

    def source(self, episode_id):
        return self.ehr.get(self.links.get(episode_id))

    def candidates(self, episode_id):
        ep = self.episodes[episode_id]
        patid = self.patients[ep["patient_id"]]["patid"]
        if not patid or ep["admit_date"] is None:
            return []
        used = set(self.links.values()) - {self.links.get(episode_id)}
        return [k for k, v in self.ehr.items() if k not in used and v["PATID"] == patid
                and abs((v["admit_date"] - ep["admit_date"]).days) <= 1]

    def link(self, episode_id, ehr_id):
        if ehr_id not in self.candidates(episode_id):
            raise ValueError("Select an unused EHR encounter for this patient and admission window.")
        old = self.links.get(episode_id)
        self.links[episode_id] = ehr_id
        try:
            self._validate_episode(episode_id, self.episodes[episode_id])
        except ValueError:
            if old is None:
                self.links.pop(episode_id)
            else:
                self.links[episode_id] = old
            raise
        for field in COMPARE:
            self.resolutions.pop((episode_id, field), None)
        self._event("EHR link", episode_id, "ENCOUNTERID", old, ehr_id)

    def unlink(self, episode_id):
        old = self.links.pop(episode_id, None)
        for field in COMPARE:
            self.resolutions.pop((episode_id, field), None)
        if old:
            self._event("EHR unlink", episode_id, "ENCOUNTERID", old, None)

    def differences(self, episode_id):
        ep, ehr = self.episodes[episode_id], self.source(episode_id)
        if ehr is None:
            return {}
        return {k:(ep[k], ehr[v]) for k,v in COMPARE.items()
                if ep[k] is not None and ehr[v] is not None and ep[k] != ehr[v]}

    def reconcile(self, episode_id, field, decision, reason):
        if field not in self.differences(episode_id):
            raise ValueError("Select a current source disagreement.")
        if decision not in ("Registry value accepted", "EHR value accepted", "Unresolved") or reason not in REASONS:
            raise ValueError("Select a valid decision and reason.")
        pair = self.differences(episode_id)[field]
        self.resolutions[(episode_id, field)] = dict(decision=decision, reason=reason, registry=pair[0], ehr=pair[1])
        self._event("Source review", episode_id, field, f"{show(pair[0])} | {show(pair[1])}", f"{decision}: {reason}")

    def reviewed_value(self, episode_id, field):
        review = self.resolutions.get((episode_id, field))
        if review and review["decision"] == "EHR value accepted":
            return review["ehr"]
        return self.episodes[episode_id][field]

    def add_followup(self, episode_id, day, status, mrs=None, recurrent_stroke=None):
        ep = self.episodes[episode_id]
        day = as_date(day)
        if day is None or ep["discharge_date"] is None or day < ep["discharge_date"] or day > self.as_of:
            raise ValueError("Follow-up must occur between discharge and the demo as-of date.")
        if status not in FOLLOWUP_STATUSES:
            raise ValueError("Select a contact outcome.")
        if recurrent_stroke is not None and type(recurrent_stroke) is not bool:
            raise ValueError("Select a valid recurrent stroke response.")
        patient_deaths = [self._death_date(k) for k,o in self.episodes.items() if o["patient_id"] == ep["patient_id"]]
        death = min((d for d in patient_deaths if d is not None), default=None)
        if ep["registry_discharge_disposition"] == "Expired" or death is not None and day >= death and status != "Death confirmed":
            raise ValueError("A living-patient assessment cannot follow recorded death.")
        if status == "Completed" and (mrs is None or isinstance(mrs, bool) or int(mrs) != mrs or not 0 <= mrs <= 5):
            raise ValueError("Completed living-patient assessment requires mRS 0–5.")
        if status == "Death confirmed":
            if mrs not in (None, 6):
                raise ValueError("Death confirmed requires mRS 6.")
            if any(o["patient_id"] == ep["patient_id"] and o["admit_date"] and o["admit_date"] > day
                   for k,o in self.episodes.items() if k != episode_id):
                raise ValueError("Recorded death precedes a later stroke episode.")
            if any(f["date"] > day and f["status"] != "Death confirmed" for f in self.followups[episode_id]):
                raise ValueError("Recorded death precedes a later living-patient contact.")
            mrs, recurrent_stroke = 6, None
        elif status != "Completed":
            mrs, recurrent_stroke = None, None
        rec = dict(date=day, status=status, mrs=mrs, recurrent_stroke=recurrent_stroke)
        if rec in self.followups[episode_id]:
            raise ValueError("This contact has already been recorded.")
        self.followups[episode_id].append(rec)
        self._event("Follow-up added", episode_id, "contact", None, f"{day}: {status}, mRS {show(mrs)}")

    def completion(self, episode_id, phase):
        ep = self.episodes[episode_id]
        req = [f for f in FIELDS if f.phase == phase and f.required and (not f.when or ep[f.when] is True)]
        return sum(ep[f.key] is not None for f in req), len(req)

    def followup_state(self, episode_id):
        ep = self.episodes[episode_id]
        if ep["discharge_date"] is None:
            return "Not discharged", None, None
        target = ep["discharge_date"] + timedelta(days=90)
        if ep["registry_discharge_disposition"] == "Expired" or (self.source(episode_id) or {}).get("death_in_hospital") is True:
            return "In-hospital death", target, None
        death = self._death_date(episode_id)
        if death is not None and death <= target:
            return "Death before target", target, 6
        assessments = [f for f in self.followups.get(episode_id, [])
                       if f["status"] == "Completed" and abs((f["date"] - target).days) <= WINDOW]
        if assessments:
            closest = min(assessments, key=lambda f: abs((f["date"] - target).days))
            return "Completed", target, closest["mrs"]
        if self.as_of < target:
            return "Not yet due", target, None
        if death is not None and death <= self.as_of:
            return "Death after target", target, None
        return ("Overdue" if self.as_of > target + timedelta(days=WINDOW) else "Due"), target, None

    def flags(self, episode_id):
        flags = []
        if not self.source(episode_id):
            flags.append("Ambiguous linkage" if len(self.candidates(episode_id)) > 1 else "Needs EHR linkage")
        if any(self.completion(episode_id, phase)[0] < self.completion(episode_id, phase)[1] for phase in PHASES):
            flags.append("Incomplete abstraction")
        if any(self.resolutions.get((episode_id, k), {}).get("decision") not in
               ("Registry value accepted", "EHR value accepted") for k in self.differences(episode_id)):
            flags.append("Source review")
        if self.followup_state(episode_id)[0] in ("Due", "Overdue"):
            flags.append("Follow-up due")
        return flags

    def records(self):
        rows = []
        for eid, ep in self.episodes.items():
            pat = self.patients[ep["patient_id"]]
            ehr = self.source(eid) or {}
            follow_state, due, score = self.followup_state(eid)
            row = dict(episode_id=eid, patient_id=ep["patient_id"], mrn=pat["mrn"], fin=ep["fin"],
                       patid=ehr.get("PATID"), encounter=ehr.get("ENCOUNTERID"),
                       age=pat["age"], sex=pat["sex"], race=pat["race"], ethnicity=pat["ethnicity"], ruca=pat["ruca_code"],
                       stroke=ep["stroke_type"], admission=ep["admit_date"], discharge=ep["discharge_date"],
                       disposition=self.reviewed_value(eid, "registry_discharge_disposition"),
                       ivt=ep["iv_thrombolysis"], evt=ep["thrombectomy"], dtn=ep["door_to_needle_min"], dtp=ep["door_to_puncture_min"],
                       linked=bool(ehr), followup=follow_state, due=due, mrs90=score,
                       mortality=ehr.get("mortality_90d"), in_hospital_death=ehr.get("death_in_hospital"),
                       readmission=ehr.get("readmission_30d"), ed_revisit=ehr.get("ed_revisit_30d"),
                       flags=" | ".join(self.flags(eid)) or "No open tasks")
            rows.append(row)
        return rows


def make_workspace(n=200, seed=20260913):
    """Generate sources in memory, then import them separately into a demo workspace.

    Base generator supplies synthetic values. This adapter imposes patient-level
    nonoverlap, survival ordering and explicit follow-up observation dates.
    """
    raw = generate_demo_data(n=n, seed=seed)["combined"]
    w = Workspace()
    for patid, group in raw.groupby("PATID", sort=True):
        first = group.iloc[0]
        race = str(first.race_ethnicity).split(";")[0]
        pid = w.create_patient(dict(age=int(first.age), sex=str(first.sex), race=race,
                                    ethnicity="Yes" if "Hispanic/Latino" in str(first.race_ethnicity) else "No",
                                    ruca_code=int(first.ruca_code)))
        w.patients[pid]["patid"] = str(patid)
        ordered = group.sort_values("admit_date")
        previous = None
        shifted = []
        for _, row in ordered.iterrows():
            start, end = as_date(row.admit_date), as_date(row.discharge_date)
            if previous is not None:
                start = max(start, previous + timedelta(days=121))
            end = start + (as_date(row.discharge_date) - as_date(row.admit_date))
            shifted.append((row, start, end))
            previous = end
        # Preserve spacing while keeping admissions/discharges before the snapshot.
        offset = max(timedelta(0), shifted[-1][2] - (AS_OF - timedelta(days=7)))
        for i, (row, start, end) in enumerate(shifted):
            start, end = start-offset, end-offset
            delta = start - as_date(row.admit_date)
            values = {f.key: clean(row[f.key]) for f in FIELDS}
            values["admit_date"], values["discharge_date"] = start, end
            values["arrival_datetime"] = as_datetime(row.arrival_datetime) + delta
            values["last_known_well"] = as_datetime(row.last_known_well) + delta
            values["thrombolytic_agent"] = None if row.thrombolytic_agent == "None" else str(row.thrombolytic_agent)
            terminal = i == len(shifted)-1
            hosp_death = bool(row.death_in_hospital and terminal)
            death90 = bool(row.mortality_90d and terminal)
            death_date = end if hosp_death else end + timedelta(days=30) if death90 else None
            if death_date and death_date > AS_OF:
                death90, death_date = False, None
            if not hosp_death and values["registry_discharge_disposition"] == "Expired":
                values["registry_discharge_disposition"] = "Home"
                values["mrs_discharge"] = 4
            eid = w.create_episode(pid, values)
            ehr_id = str(row.ENCOUNTERID)
            ehr_disposition = str(row.pcori_discharge_disposition)
            if not terminal and bool(row.death_in_hospital):
                ehr_disposition = "Home"
            ehr = dict(PATID=str(patid), ENCOUNTERID=ehr_id, admit_date=start, discharge_date=end,
                       pcori_discharge_disposition=ehr_disposition, ldl=float(row.ldl),
                       glucose=float(row.glucose), creatinine=float(row.creatinine),
                       death_in_hospital=hosp_death, death_date=death_date,
                       mortality_90d=True if death90 else False if end+timedelta(days=90)<=AS_OF else None,
                       readmission_30d=bool(row.readmission_30d) if not hosp_death and end+timedelta(days=30)<=AS_OF else None,
                       ed_revisit_30d=bool(row.ed_revisit_30d) if not hosp_death and end+timedelta(days=30)<=AS_OF else None)
            w.ehr[ehr_id] = ehr
            w.links[eid] = ehr_id
            if not hosp_death and death_date:
                w.add_followup(eid, death_date, "Death confirmed")
            elif not hosp_death and end + timedelta(days=90) <= AS_OF and bool(row.followup_completed):
                score = int(row.mrs_90d)
                if score <= 5:
                    w.add_followup(eid, end+timedelta(days=90), "Completed", score, None)
    # Deliberately leave a few known EHR source records unlinked.
    eligible = [eid for eid in w.episodes if w.source(eid) and w.source(eid)["death_date"] is None]
    for eid in eligible[:5]:
        w.links.pop(eid)
    if eligible:
        eid = eligible[0]
        source_id = w.candidates(eid)[0]
        extra = deepcopy(w.ehr[source_id])
        extra_id = "SYN-ENC-99999"
        extra["ENCOUNTERID"] = extra_id
        w.ehr[extra_id] = extra
    # Seed a small set of unfinished abstractions for the operational worklist.
    # Clear only registry observations, never imported EHR values.
    for index, eid in enumerate(eligible[5:13]):
        fields = ("nihss_admit", "hemorrhagic_conversion", "mrs_discharge")
        w.update(eid, {fields[index % len(fields)]: None})
    w.history.clear()
    return w
