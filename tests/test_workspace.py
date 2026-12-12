"""Regression tests for the active v0.5 registry workspace."""
from copy import deepcopy
from datetime import date, timedelta
import pytest

from app.workspace_model import Workspace, make_workspace
from app.field_catalog import FIELDS, COMPARE

def draft(w, day=date(2026,7,1)):
    p=w.create_patient({"age":65})
    e=w.create_episode(p,{"admit_date":day,"stroke_type":"Ischemic stroke"})
    return p,e

def test_draft_and_missingness():
    w=Workspace()
    p,e=draft(w)
    assert w.source(e) is None
    assert w.episodes[e]["hemorrhagic_conversion"] is None
    assert w.episodes[e]["iv_thrombolysis"] is None
    assert w.episodes[e]["discharge_date"] is None
    assert w.records()[0]["mortality"] is None
    assert set(w.flags(e))=={"Needs EHR linkage","Incomplete abstraction"}
    assert w.followup_state(e)[0]=="Not discharged"

def test_progressive_abstraction_and_followup():
    w=Workspace()
    p,e=draft(w)
    w.update(e,{"nihss_admit":6,"stroke_etiology":"Cardioembolic"})
    w.update(e,{"iv_thrombolysis":True,"thrombolytic_agent":"TNK","door_to_needle_min":40,"thrombectomy":False})
    w.update(e,{"hemorrhagic_conversion":False})
    w.update(e,{"discharge_date":date(2026,7,4),"mrs_discharge":2,"registry_discharge_disposition":"Home"})
    assert w.flags(e)==["Needs EHR linkage","Follow-up due"]
    w.add_followup(e,date(2026,10,2),"Unable to reach")
    assert w.followup_state(e)[0]=="Overdue"
    w.add_followup(e,date(2026,10,3),"Completed",2,False)
    assert w.followup_state(e)[0]=="Completed"
    assert w.records()[0]["mrs90"]==2
    assert w.flags(e)==["Needs EHR linkage"]
    assert len(w.followups[e])==2
    assert len(w.history)>5

def test_validation_is_atomic_and_conditional():
    w=Workspace()
    p,e=draft(w)
    before=deepcopy(w.episodes[e])
    for values in ({"admit_date":None},{"nihss_admit":2.4},{"mrs_admit":6},
                   {"discharge_date":date(2026,6,30)},{"ldl":130},
                   {"stroke_type":"ICH","stroke_etiology":"Cardioembolic"},
                   {"stroke_type":"ICH","iv_thrombolysis":True}):
        with pytest.raises(ValueError):
            w.update(e,values)
        assert w.episodes[e]==before
    w.update(e,{"iv_thrombolysis":True,"thrombolytic_agent":"TNK","door_to_needle_min":35})
    w.update(e,{"iv_thrombolysis":False})
    assert w.episodes[e]["thrombolytic_agent"] is None
    assert w.episodes[e]["door_to_needle_min"] is None

def test_episode_timeline_and_death():
    w=Workspace()
    p,e=draft(w)
    with pytest.raises(ValueError,match="overlap"):
        w.create_episode(p,{"admit_date":date(2026,7,2)})
    w.update(e,{"discharge_date":date(2026,7,4),"mrs_discharge":6,"registry_discharge_disposition":"Expired"})
    with pytest.raises(ValueError,match="death"):
        w.create_episode(p,{"admit_date":date(2026,8,1)})
    with pytest.raises(ValueError):
        w.add_followup(e,date(2026,10,2),"Completed",2)
    assert w.followup_state(e)[0]=="In-hospital death"

def test_source_match_and_reconciliation_are_separate():
    w=make_workspace()
    eid=next(e for e in w.episodes if len(w.candidates(e))>1 and w.source(e) is None)
    assert "Ambiguous linkage" in w.flags(eid)
    candidate=w.candidates(eid)[0]
    original=deepcopy(w.ehr[candidate])
    w.link(eid,candidate)
    assert w.source(eid)==original
    current=w.episodes[eid]["registry_discharge_disposition"]
    alternate="Home health" if original["pcori_discharge_disposition"]=="Home" else "Home"
    if current=="Expired":
        pytest.fail("Expected nonterminal synthetic case")
    w.update(eid,{"registry_discharge_disposition":alternate})
    assert "Source review" in w.flags(eid)
    w.reconcile(eid,"registry_discharge_disposition","EHR value accepted","EHR verified")
    assert w.reviewed_value(eid,"registry_discharge_disposition")==original["pcori_discharge_disposition"]
    assert w.episodes[eid]["registry_discharge_disposition"]==alternate
    assert w.source(eid)==original
    assert "Source review" not in w.flags(eid)
    w.update(eid,{"registry_discharge_disposition":"Other"})
    assert "Source review" in w.flags(eid)
    w.unlink(eid)
    assert w.source(eid) is None
    assert w.ehr[candidate]==original

def test_longitudinal_seed_and_followup_observation_windows():
    w=make_workspace()
    assert len(w.episodes)==200 and len(w.patients)==180
    assert len(w.links)==195 and len(w.ehr)==201
    assert sum("Incomplete abstraction" in w.flags(e) for e in w.episodes)==8
    assert len(set(w.links.values()))==len(w.links)
    for e,ep in w.episodes.items():
        w._validate_episode(e,ep)
        assert ep["admit_date"]<=w.as_of
        for assessment in w.followups[e]:
            assert ep["discharge_date"]<=assessment["date"]<=w.as_of
        if w.source(e):
            src=w.source(e)
            if ep["discharge_date"]+timedelta(days=30)>w.as_of or src["death_in_hospital"]:
                assert src["readmission_30d"] is None
            if src["mortality_90d"] is False:
                assert ep["discharge_date"]+timedelta(days=90)<=w.as_of
    # Compare seeded tables, excluding timestamped audit events.
    second=make_workspace()
    assert w.episodes==second.episodes and w.ehr==second.ehr and w.links==second.links

def test_future_followup_rejected_and_unknown_is_not_negative():
    w=Workspace()
    p,e=draft(w)
    w.update(e,{"discharge_date":date(2026,7,4)})
    with pytest.raises(ValueError):
        w.add_followup(e,date(2026,12,12),"Completed",3)
    with pytest.raises(ValueError):
        w.add_followup(e,date(2026,10,2),"Completed",6)
    assert w.records()[0]["readmission"] is None
