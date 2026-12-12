from __future__ import annotations

from datetime import date, datetime, time, timedelta
from pathlib import Path
import sys

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = Path(__file__).resolve().parent
for directory in (ROOT, APP_DIR):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

from field_catalog import (FIELDS, BY_KEY, PATIENT_FIELDS, PHASES, EHR_FIELDS, COMPARE,
                           ETIOLOGIES, FOLLOWUP_STATUSES, FOLLOWUP_FIELDS, REASONS)
from workspace_model import make_workspace, show, AS_OF, WINDOW

st.set_page_config(page_title="RESTORE-PA | Stroke Registry", page_icon="🧠",
                   layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
.block-container {padding-top:2rem; max-width:1450px; padding-bottom:3rem}
div[data-testid="stMetric"] {border:1px solid #dbe4ed; border-radius:10px; padding:12px; background:#f8fafc}
div[data-testid="stMetricValue"] {font-size:1.7rem}
div[data-testid="stMetricLabel"] p {white-space:normal; font-size:.9rem}
@media print {section[data-testid="stSidebar"] {display:none} .block-container {padding:0; max-width:100%}}
</style>
""", unsafe_allow_html=True)

PAGES = ["Overview", "Work queue", "Patients", "New entry", "Follow-up", "Reports",
         "Data quality", "Data dictionary", "Workflow"]
FLAGS = ["Incomplete abstraction", "Needs EHR linkage", "Ambiguous linkage", "Source review", "Follow-up due"]

def workspace():
    if "workspace" not in st.session_state:
        st.session_state.workspace = make_workspace()
    return st.session_state.workspace

def go(page, episode=None, section=None):
    if episode is not None:
        st.session_state["active_episode"] = episode
        st.session_state["open_episode"] = episode
    if section is not None:
        st.session_state["episode_section"] = section
    st.session_state["next_page"] = page

def notice(text):
    st.session_state["notice"] = text

def display_table(rows, columns=None, *, height=None):
    frame = pd.DataFrame(rows, columns=columns)
    # Presentation only: preserve numeric types in the underlying model, not mixed Arrow columns.
    for col in frame.columns:
        if not pd.api.types.is_numeric_dtype(frame[col]) or pd.api.types.is_bool_dtype(frame[col]):
            frame[col] = frame[col].map(show).astype("string")
    if frame.empty:
        st.caption("No records match.")
    else:
        kwargs = {"hide_index": True, "width":"stretch"}
        if height:
            kwargs["height"] = height
        st.dataframe(frame, **kwargs)
    return frame

def lookup_rows(w, ids):
    rows = []
    for eid in ids:
        ep = w.episodes[eid]
        state, due, _ = w.followup_state(eid)
        rows.append({"Episode":eid, "Patient":ep["patient_id"], "Stroke":ep["stroke_type"],
                     "Admission":ep["admit_date"], "Tasks":", ".join(w.flags(eid)) or "No open tasks",
                     "Follow-up":state, "Target":due})
    return rows

def choose_and_open(w, ids, key, section="Admission"):
    if not ids:
        return
    eid = st.selectbox("Select episode to open", ids, key=key,
                       format_func=lambda x: f"{x} | {w.episodes[x]['patient_id']} | {show(w.episodes[x]['admit_date'])}")
    st.button("Open episode", key=key+"_open", type="primary", on_click=open_selected, args=(key, section))

def open_selected(key, section):
    go("Patients", st.session_state[key], section)

def overview(w):
    st.title("Registry overview")
    st.caption(f"Stroke Program workspace · Demo as of {w.as_of:%B %d, %Y}")
    a,b,c = st.columns(3)
    a.metric("Stroke episodes",len(w.episodes))
    b.metric("Synthetic patients",len(w.patients))
    c.metric("Episodes with open tasks",sum(bool(w.flags(e)) for e in w.episodes))
    st.subheader("Work requiring attention")
    groups = [("Incomplete abstraction", ["Incomplete abstraction"]),
              ("EHR linkage", ["Needs EHR linkage","Ambiguous linkage"]),
              ("Source review", ["Source review"]),("Follow-up due", ["Follow-up due"])]
    for pair in (groups[:2],groups[2:]):
        cols = st.columns(2)
        for col,(label,flags) in zip(cols,pair):
            with col:
                with st.container(border=True):
                    st.metric(label, sum(bool(set(flags)&set(w.flags(e))) for e in w.episodes))
                    st.button("View "+label.lower(), key="overview_"+label,
                              on_click=queue_navigation,args=("EHR linkage (all)" if len(flags)>1 else flags[0],))
    st.caption("Tasks can overlap. An episode may need linkage, abstraction and follow-up at the same time.")
    st.button("Create stroke episode", type="primary", on_click=go,args=("New entry",))
    st.subheader("Recent episodes")
    ids=sorted(w.episodes,key=lambda x:w.episodes[x]["admit_date"],reverse=True)[:8]
    display_table(lookup_rows(w,ids))
    choose_and_open(w,ids,"recent")

def queue_navigation(flag):
    st.session_state["queue_filter_next"] = flag
    go("Work queue")

def work_queue(w):
    st.title("Work queue")
    st.caption("Open a case directly from its pending work.")
    if "queue_filter_next" in st.session_state:
        st.session_state["queue_filter"] = st.session_state.pop("queue_filter_next")
    flag=st.selectbox("Task",["All open tasks","EHR linkage (all)"]+FLAGS,key="queue_filter")
    ids=[e for e in w.episodes if (bool(w.flags(e)) if flag=="All open tasks" else
         bool({"Needs EHR linkage","Ambiguous linkage"} & set(w.flags(e))) if flag=="EHR linkage (all)" else flag in w.flags(e))]
    ids.sort(key=lambda e:w.episodes[e]["admit_date"])
    st.write(f"**{len(ids)} episodes**")
    display_table(lookup_rows(w,ids),height=440)
    section = {"Follow-up due":"Follow-up","Source review":"Source review","Needs EHR linkage":"Source review",
               "Ambiguous linkage":"Source review","EHR linkage (all)":"Source review"}.get(flag,"Admission")
    choose_and_open(w,ids,"queue_open",section)

def widget(field, value, prefix, *, stroke=None):
    key = prefix + field.key
    label=field.label
    if field.kind == "bool":
        return st.selectbox(label,[None,True,False],index=[None,True,False].index(value),
                            format_func=show,key=key)
    if field.kind in ("choice","etiology"):
        options=[None]+list(ETIOLOGIES.get(stroke,()) if field.kind=="etiology" else field.choices)
        return st.selectbox(label,options,index=options.index(value) if value in options else 0,
                            format_func=show,key=key)
    if field.kind=="int":
        return st.number_input(label,min_value=field.minimum,max_value=field.maximum,
                               value=None if value is None else int(value),step=1,key=key)
    if field.kind=="date":
        return st.date_input(label,value=value,min_value=date(1900,1,1),max_value=AS_OF,key=key)
    if field.kind=="datetime":
        d=st.date_input(label+" (date)",value=value.date() if value else None,
                        min_value=date(1900,1,1),max_value=AS_OF,key=key+"_date")
        t=st.time_input(label+" (time)",value=value.time() if value else time(0),key=key+"_time")
        return datetime.combine(d,t) if d else None
    raise ValueError("Unknown field kind")

def new_entry(w):
    st.title("New stroke episode")
    st.caption("Start with admission information. Treatment, discharge and follow-up can be added later.")
    mode=st.radio("Patient",["New synthetic patient","Existing synthetic patient"],horizontal=True,key="new_patient_mode")
    demographics={}
    pid=None
    if mode=="Existing synthetic patient":
        pid=st.selectbox("Patient identifier",list(w.patients),key="new_existing_patient",
                         format_func=lambda p:f"{p} | {w.patients[p]['mrn']}")
    else:
        with st.container(border=True):
            st.subheader("Synthetic patient demographics")
            cols=st.columns(2)
            for i,f in enumerate(PATIENT_FIELDS):
                with cols[i%2]:
                    demographics[f.key]=widget(f,None,"new_patient_")
    with st.container(border=True):
        st.subheader("Start admission")
        admit=widget(BY_KEY["admit_date"],None,"new_episode_")
        stroke=widget(BY_KEY["stroke_type"],None,"new_episode_")
        nihss=widget(BY_KEY["nihss_admit"],None,"new_episode_")
        st.caption("Only admission date is required to start a draft. Blank is not the same as No.")
        if st.button("Create draft episode",type="primary",key="create_draft"):
            created=None
            try:
                if pid is None:
                    created=w.create_patient(demographics)
                    pid=created
                eid=w.create_episode(pid,dict(admit_date=admit,stroke_type=stroke,nihss_admit=nihss))
            except ValueError as exc:
                if created:
                    w.patients.pop(created,None)
                st.error(str(exc))
            else:
                notice(f"Draft {eid} created. Continue abstraction or return later.")
                go("Patients",eid,"Admission")
                st.rerun()

def phase_editor(w,eid,phase):
    ep=w.episodes[eid]
    fields=[f for f in FIELDS if f.phase==phase]
    st.subheader(phase)
    count,total=w.completion(eid,phase)
    st.caption(f"{count} of {total} applicable required fields recorded. Demo rules only.")
    # Widgets outside a form allow conditional controls to update immediately.
    # A versioned key keeps one episode's unsaved widget state out of another.
    version=st.session_state.get("edit_version",0)
    prefix=f"edit_{eid}_{phase}_{version}_"
    values={}
    with st.container(border=True):
        cols=st.columns(2)
        for i,f in enumerate(fields):
            if f.when and values.get(f.when,ep.get(f.when)) is not True:
                continue
            with cols[i%2]:
                values[f.key]=widget(f,ep[f.key],prefix,stroke=values.get("stroke_type",ep["stroke_type"]))
        if st.button("Save "+phase.lower(),type="primary",key=prefix+"save"):
            try:
                w.update(eid,values)
            except ValueError as exc:
                st.error(str(exc))
            else:
                notice(f"{phase} saved for {eid}.")
                st.session_state["edit_version"]=version+1
                st.rerun()
    st.caption("Imported EHR records are not changed by this form.")

def source_review(w,eid):
    st.subheader("EHR linkage and source review")
    ep=w.episodes[eid]
    ehr=w.source(eid)
    if not ehr:
        candidates=w.candidates(eid)
        st.warning("No EHR encounter linked. Imported values are unavailable.")
        if candidates:
            st.caption("Synthetic candidates: same patient crosswalk and admission date within one day. Confirm the match explicitly.")
            display_table([{"Encounter":k,"Admission":w.ehr[k]["admit_date"],"Discharge":w.ehr[k]["discharge_date"],
                            "Disposition":w.ehr[k]["pcori_discharge_disposition"]} for k in candidates])
            target=st.selectbox("Confirm EHR encounter",[None]+candidates,format_func=show,key=f"link_target_{eid}")
            if st.button("Link selected EHR encounter",disabled=target is None,key=f"link_{eid}"):
                try:
                    w.link(eid,target)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    notice("EHR encounter linked. Original source values preserved.")
                    st.rerun()
        else:
            st.caption("No matching source candidate. Registry abstraction can continue independently.")
        return
    st.success(f"Linked to {ehr['ENCOUNTERID']}")
    differences=w.differences(eid)
    rows=[]
    for reg,src in COMPARE.items():
        decision=w.resolutions.get((eid,reg),{})
        rows.append({"Concept":BY_KEY[reg].label,"Registry":ep[reg],"Imported EHR":ehr[src],
                     "Status":decision.get("decision","Needs review" if reg in differences else
                              "Incomplete" if ep[reg] is None or ehr[src] is None else "Agrees"),
                     "Reviewed value":w.reviewed_value(eid,reg)})
    display_table(rows)
    if differences:
        field=st.selectbox("Disagreement to review",list(differences),format_func=lambda x:BY_KEY[x].label,key=f"conflict_{eid}")
        decision=st.selectbox("Review decision",["Registry value accepted","EHR value accepted","Unresolved"],key=f"decision_{eid}_{field}")
        reason=st.selectbox("Reason",REASONS,key=f"reason_{eid}_{field}")
        if st.button("Record review decision",type="primary",key=f"reconcile_{eid}"):
            w.reconcile(eid,field,decision,reason)
            notice("Review decision recorded without altering either source.")
            st.rerun()
    with st.expander("Imported EHR details (read-only)"):
        display_table([{"Field":label,"Value":ehr.get(k)} for k,label in EHR_FIELDS.items()])
    with st.expander("Correct a synthetic encounter link"):
        confirm=st.checkbox("Confirm unlinking",key=f"unlink_confirm_{eid}")
        if st.button("Unlink EHR encounter",disabled=not confirm,key=f"unlink_{eid}"):
            w.unlink(eid)
            notice("Link removed. Original EHR record retained.")
            st.rerun()

def followup_editor(w,eid):
    st.subheader("Follow-up assessments")
    state,target,score=w.followup_state(eid)
    a,b,c=st.columns(3)
    a.caption("Follow-up status")
    a.markdown(f"**{state}**")
    b.caption("90-day target")
    b.markdown(f"**{show(target)}**")
    c.metric("90-day mRS",show(score))
    st.caption(f"Demo assessment window: discharge + 90 days ± {WINDOW} days. Not an approved GWTG definition.")
    display_table([{"Assessment date":r["date"],"Contact outcome":r["status"],"mRS":r["mrs"],
                    "Recurrent stroke":r["recurrent_stroke"]} for r in sorted(w.followups[eid],key=lambda x:x["date"])])
    if state in ("Not discharged","In-hospital death"):
        st.info("Post-discharge contact entry is not applicable yet.")
        return
    with st.container(border=True):
        st.markdown("**Record contact or assessment**")
        version=st.session_state.get("followup_version",0)
        prefix=f"fu_{eid}_{version}_"
        day=st.date_input("Assessment / contact date",value=None,min_value=date(1900,1,1),max_value=w.as_of,key=prefix+"date")
        status=st.selectbox("Contact outcome",FOLLOWUP_STATUSES,key=prefix+"status")
        mrs=None
        recurrence=None
        if status=="Completed":
            mrs=st.number_input("Modified Rankin Scale (mRS)",0,5,value=None,step=1,key=prefix+"mrs")
            recurrence=st.selectbox("Recurrent stroke reported",[None,True,False],format_func=show,key=prefix+"recurrence")
        elif status=="Death confirmed":
            st.caption("mRS 6. Record the confirmed death date, not a living-patient contact.")
        if st.button("Save follow-up",type="primary",key=prefix+"save"):
            try:
                w.add_followup(eid,day,status,mrs,recurrence)
            except ValueError as exc:
                st.error(str(exc))
            else:
                notice("Follow-up recorded. Work queues and reports updated.")
                st.session_state["followup_version"]=version+1
                st.rerun()

def patients(w):
    st.title("Patient & episode workspace")
    query=st.text_input("Search synthetic patient, MRN, FIN, episode or EHR ID",key="patient_search").strip().casefold()
    ids=[]
    for eid,ep in w.episodes.items():
        p=w.patients[ep["patient_id"]]
        haystack=" ".join(str(x) for x in [eid,ep["fin"],p["patient_id"],p["mrn"],p["patid"],w.links.get(eid)]).casefold()
        if query in haystack:
            ids.append(eid)
    if not ids:
        st.info("No matching synthetic episodes.")
        return
    current=st.session_state.get("active_episode")
    if st.session_state.get("open_episode") not in ids:
        st.session_state["open_episode"]=current if current in ids else ids[0]
    eid=st.selectbox("Stroke episode",ids,key="open_episode",format_func=lambda x:f"{x} | {w.episodes[x]['patient_id']} | {show(w.episodes[x]['admit_date'])}")
    st.session_state["active_episode"]=eid
    ep=w.episodes[eid]
    p=w.patients[ep["patient_id"]]
    with st.container(border=True):
        st.markdown(f"### {p['patient_id']} · {eid}")
        st.caption(f"Registry {ep['fin']} | Synthetic MRN {p['mrn']} | EHR: {w.links.get(eid,'Not linked')}")
        a,b,c=st.columns(3)
        a.caption("Stroke type")
        a.markdown(f"**{show(ep['stroke_type'])}**")
        b.metric("Admission NIHSS",show(ep["nihss_admit"]))
        c.metric("Discharge mRS",show(ep["mrs_discharge"]))
        st.write("**Open tasks:** "+(", ".join(w.flags(eid)) or "None"))
        with st.expander("Patient demographics and episode history"):
            display_table([{"Field":f.label,"Value":p[f.key]} for f in PATIENT_FIELDS])
            other=[k for k,v in w.episodes.items() if v["patient_id"]==ep["patient_id"]]
            display_table(lookup_rows(w,other))
    st.write("**Section completion**")
    cols=st.columns(4)
    for col,phase in zip(cols,PHASES):
        done,total=w.completion(eid,phase)
        col.caption(phase)
        col.progress(done/total if total else 1,text=f"{done}/{total} required")
    sections=list(PHASES)+["Follow-up","Source review","Change history"]
    section=st.radio("Episode section",sections,horizontal=True,key="episode_section")
    if section in PHASES:
        phase_editor(w,eid,section)
    elif section=="Follow-up":
        followup_editor(w,eid)
    elif section=="Source review":
        source_review(w,eid)
    else:
        st.subheader("Session change history")
        display_table([event for event in reversed(w.history) if event["episode"]==eid])
        st.caption("Demonstration history only. Not an institutional audit log.")

def followup_queue(w):
    st.title("Follow-up worklist")
    state=st.selectbox("Follow-up status",["Due or overdue","All","Not yet due","Completed","Not discharged","In-hospital death","Death before target","Death after target"])
    ids=[e for e in w.episodes if state=="All" or w.followup_state(e)[0] in
         (("Due","Overdue") if state=="Due or overdue" else (state,))]
    ids.sort(key=lambda e:w.followup_state(e)[1] or date.max)
    display_table(lookup_rows(w,ids),height=440)
    choose_and_open(w,ids,"followup_open","Follow-up")

def rate_row(name,rows,eligible,field,definition):
    candidates=[r for r in rows if eligible(r)]
    known=[r for r in candidates if r[field] is not None]
    positives=sum(r[field] is True for r in known)
    return {"Metric":name,"Positive":positives,"Known denominator":len(known),
            "Unknown":len(candidates)-len(known),"Excluded":len(rows)-len(candidates),
            "Rate":f"{positives/len(known):.1%}" if known else "N/A","Eligibility":definition}

def reports(w):
    st.title("Reports")
    st.caption("Synthetic demonstration statistics, not Penn State Health quality measures.")
    rows=w.records()
    choices=sorted({r["stroke"] for r in rows if r["stroke"]})
    strokes=st.multiselect("Stroke type",choices)
    period=st.date_input("Admission period",value=(min(r["admission"] for r in rows),w.as_of),
                         min_value=date(1900,1,1),max_value=w.as_of)
    if not isinstance(period,(tuple,list)) or len(period)!=2:
        st.info("Select both start and end dates.")
        return
    rows=[r for r in rows if period[0]<=r["admission"]<=period[1] and (not strokes or r["stroke"] in strokes)]
    st.write(f"**{len(rows)} episodes · {len(set(r['patient_id'] for r in rows))} patients**")
    tab=st.radio("Report",["Clinical outcomes","Stroke care","Equity","Cohort export"],horizontal=True)
    if tab=="Clinical outcomes":
        survivors=lambda r:r["linked"] and r["in_hospital_death"] is False and r["discharge"] is not None and r["discharge"]+timedelta(days=30)<=w.as_of
        all_linked=lambda r:r["linked"]
        display_table([rate_row("Recorded 30-day readmission",rows,survivors,"readmission","Linked, alive at discharge, 30-day observation window"),
                       rate_row("Recorded 30-day ED revisit",rows,survivors,"ed_revisit","Linked, alive at discharge, 30-day observation window"),
                       rate_row("In-hospital death",rows,all_linked,"in_hospital_death","Linked episodes"),
                       rate_row("90-day mortality",rows,all_linked,"mortality","Linked episodes with known outcome")])
        st.caption("Readmission and ED revisit are synthetic within-system events. Missing outcome data are excluded from known denominators.")
        st.subheader("Follow-up status")
        display_table([{"Status":s,"Episodes":sum(r["followup"]==s for r in rows)} for s in sorted({r["followup"] for r in rows})])
        st.subheader("90-day mRS (known)")
        display_table([{"mRS":x,"Episodes":sum(r["mrs90"]==x for r in rows)} for x in range(7)])
    elif tab=="Stroke care":
        ischemic=lambda r:r["stroke"]=="Ischemic stroke"
        display_table([rate_row("IV thrombolysis",rows,ischemic,"ivt","Ischemic episodes; not a formal treatment eligibility measure"),
                       rate_row("Thrombectomy",rows,ischemic,"evt","Ischemic episodes; not a formal treatment eligibility measure")])
        timing=[]
        for label,treatment,field in [("Door-to-needle","ivt","dtn"),("Door-to-puncture","evt","dtp")]:
            elig=[r for r in rows if ischemic(r) and r[treatment] is True]
            vals=[r[field] for r in elig if r[field] is not None]
            timing.append({"Measure":label,"Treated episodes":len(elig),"Known timing":len(vals),"Missing timing":len(elig)-len(vals),
                           "Median minutes":round(float(pd.Series(vals).median()),1) if vals else None})
        display_table(timing)
    elif tab=="Equity":
        dim=st.selectbox("Group by",["sex","race","ethnicity","rurality","age group at first episode"])
        def group(r):
            if dim=="rurality":
                return "Unknown" if r["ruca"] is None else "Rural (demo RUCA ≥4)" if r["ruca"]>=4 else "Urban (demo)"
            if dim=="age group at first episode":
                return "Unknown" if r["age"] is None else "18–64" if r["age"]<65 else "65+"
            return show(r[dim])
        result=[]
        for g in sorted({group(r) for r in rows}):
            sub=[r for r in rows if group(r)==g]
            due=[r for r in sub if r["followup"] in ("Completed","Due","Overdue")]
            complete=sum(r["followup"]=="Completed" for r in due)
            result.append({"Group":g,"Episodes":len(sub),"Follow-up complete":complete,"Eligible observed/due":len(due),
                           "Completion":f"{complete/len(due):.1%}" if due else "N/A"})
        display_table(result)
        st.caption("Exploratory synthetic comparison only. Rurality grouping and demographic definitions are provisional.")
    else:
        frame=pd.DataFrame(rows)
        display_table(rows,height=450)
        st.download_button("Download synthetic cohort CSV",data=frame.to_csv(index=False).encode(),
                           file_name="restore_pa_synthetic_cohort.csv",mime="text/csv")

def quality(w):
    st.title("Data quality")
    st.caption("Independent quality flags and missingness. A single case can contribute to several categories.")
    display_table([{"Task":f,"Episodes":sum(f in w.flags(e) for e in w.episodes)} for f in FLAGS])
    st.subheader("Registry field completeness")
    rows=[]
    for f in FIELDS:
        eligible=[ep for ep in w.episodes.values() if not f.when or ep[f.when] is True]
        missing_count=sum(ep[f.key] is None for ep in eligible)
        rows.append({"Section":f.phase,"Field":f.label,"Applicable":len(eligible),"Not recorded":missing_count,
                     "Not applicable":len(w.episodes)-len(eligible)})
    display_table(rows,height=460)

def allowed_values(field):
    if field.kind == "int":
        return f"{field.minimum}–{field.maximum}"
    if field.kind == "bool":
        return "Yes / No / Not recorded"
    if field.kind == "etiology":
        return "Depends on stroke type"
    if field.choices:
        return " | ".join(field.choices)
    if field.kind in ("date","datetime"):
        return "Date/time, not after demo as-of date"
    return ""

def dictionary():
    st.title("Prototype data dictionary")
    st.caption("Generated from the same catalog used by the forms and validators. Proposed subset, not a REDCap import dictionary.")
    rows=[{"Section":f.phase,"Field":f.label,"Variable":f.key,"Source mapping":f.source,
           "Type":f.kind,"Allowed values":allowed_values(f),"Required for section":f.required,
           "Condition":f.when or "Always","Editable":"At patient creation" if f.phase=="Patient" else "Yes"} for f in PATIENT_FIELDS+FIELDS]
    rows += [{"Section":"EHR import","Field":v,"Variable":k,"Source mapping":"Synthetic PCORnet observation","Type":"Source value",
              "Allowed values":"Source value","Required for section":False,"Condition":"Linked encounter","Editable":"No"} for k,v in EHR_FIELDS.items()]
    rows += [{"Section":"Follow-up","Field":v,"Variable":k,"Source mapping":"GWTG follow-up concept (proposed)","Type":"Assessment field",
              "Allowed values":(" | ".join(FOLLOWUP_STATUSES) if k=="status" else "0–5 completed; 6 death confirmed" if k=="mrs" else "Yes / No / Not recorded" if k=="recurrent_stroke" else "Dated contact"),
              "Required for section":k in ("date","status","mrs"),"Condition":"Completed or death confirmed for mRS" if k=="mrs" else "Follow-up assessment","Editable":"New assessment"} for k,v in FOLLOWUP_FIELDS.items()]
    section=st.selectbox("Section",["All"]+sorted({r["Section"] for r in rows}))
    shown=[r for r in rows if section=="All" or r["Section"]==section]
    display_table(shown,height=560)
    st.download_button("Download prototype field catalog",pd.DataFrame(rows).to_csv(index=False).encode(),
                       file_name="restore_pa_prototype_fields.csv",mime="text/csv")

def workflow():
    st.title("Proposed workflow")
    for heading,body in [
        ("1. Start or find an episode","Use a synthetic patient ID and save an admission draft. Add information as it becomes available."),
        ("2. Link EHR information","Review candidate encounters. Preserve the independent imported EHR record."),
        ("3. Complete abstraction","Record acute treatment, hospital course and discharge. Unknown values remain unknown."),
        ("4. Review source disagreements","Record which source value is accepted and why. Keep both originals and the review history."),
        ("5. Follow up and report","Add dated assessments and use due-date work queues and transparent report denominators.")]:
        with st.container(border=True):
            st.markdown("**"+heading+"**")
            st.write(body)
    st.info("Synthetic-only discussion prototype. Actual GWTG fields, REDCap design, data linkage and institutional permissions require team approval.")

w=workspace()
if "next_page" in st.session_state:
    st.session_state["nav"]=st.session_state.pop("next_page")
st.sidebar.markdown("## RESTORE-PA")
st.sidebar.caption("Stroke Registry & Outcomes")
page=st.sidebar.radio("Workspace",PAGES,key="nav")
st.sidebar.divider()
st.sidebar.warning("Synthetic data only. Do not enter patient information.")
st.sidebar.caption("Changes remain in this browser session; no external data files are read.")
with st.sidebar.expander("Reset demonstration"):
    confirm=st.checkbox("Discard all demo edits",key="reset_confirm")
    if st.button("Reset demo",disabled=not confirm,key="reset_demo"):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()
if "notice" in st.session_state:
    st.success(st.session_state.pop("notice"))
{"Overview":overview,"Work queue":work_queue,"Patients":patients,"New entry":new_entry,
 "Follow-up":followup_queue,"Reports":reports,"Data quality":quality,
 "Data dictionary":lambda _:dictionary(),"Workflow":lambda _:workflow()}[page](w)
