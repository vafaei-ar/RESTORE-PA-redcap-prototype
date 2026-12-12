"""Exercise the active Streamlit workflow using AppTest."""
from datetime import date
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app" / "app.py"

def test_create_draft_edit_discharge_followup_switch_and_reset():
    at=AppTest.from_file(str(APP),default_timeout=60).run()
    assert not at.exception, at.exception
    at.sidebar.radio[0].set_value("New entry").run()
    at.date_input(key="new_episode_admit_date").set_value(date(2026,7,1))
    at.selectbox(key="new_episode_stroke_type").set_value("Ischemic stroke")
    at.button(key="create_draft").click().run()
    assert not at.exception, at.exception
    w=at.session_state["workspace"]
    eid=at.session_state["active_episode"]
    assert len(w.episodes)==201
    assert w.episodes[eid]["discharge_date"] is None
    assert w.source(eid) is None
    at.radio(key="episode_section").set_value("Discharge").run()
    version=at.session_state["edit_version"] if "edit_version" in at.session_state else 0
    prefix=f"edit_{eid}_Discharge_{version}_"
    at.date_input(key=prefix+"discharge_date").set_value(date(2026,7,4))
    at.number_input(key=prefix+"mrs_discharge").set_value(2)
    at.selectbox(key=prefix+"registry_discharge_disposition").set_value("Home")
    at.button(key=prefix+"save").click().run()
    assert not at.exception, at.exception
    assert at.session_state["workspace"].episodes[eid]["mrs_discharge"]==2
    at.radio(key="episode_section").set_value("Follow-up").run()
    prefix=f"fu_{eid}_0_"
    at.date_input(key=prefix+"date").set_value(date(2026,10,2))
    at.number_input(key=prefix+"mrs").set_value(1)
    at.button(key=prefix+"save").click().run()
    assert not at.exception, at.exception
    assert at.session_state["workspace"].followup_state(eid)[0]=="Completed"
    at.selectbox(key="open_episode").set_value("SYN-EP-00001").run()
    assert not at.exception, at.exception
    at.selectbox(key="open_episode").set_value(eid).run()
    assert not at.exception, at.exception
    assert at.session_state["workspace"].followup_state(eid)[2]==1
    at.text_input(key="patient_search").set_value("[").run()
    assert not at.exception, at.exception
    at.text_input(key="patient_search").set_value("").run()
    at.sidebar.radio[0].set_value("Reports").run()
    assert not at.exception, at.exception
    at.checkbox(key="reset_confirm").check().run()
    at.button(key="reset_demo").click().run()
    assert not at.exception, at.exception
    assert len(at.session_state["workspace"].episodes)==200

def test_open_linkage_queue_and_reconcile():
    at=AppTest.from_file(str(APP),default_timeout=60).run()
    w=at.session_state["workspace"]
    eid=next(e for e in w.episodes if w.source(e) is None and len(w.candidates(e))>1)
    at.button(key="overview_EHR linkage").click().run()
    assert not at.exception, at.exception
    assert at.selectbox(key="queue_filter").value=="EHR linkage (all)"
    at.selectbox(key="queue_open").set_value(eid)
    at.button(key="queue_open_open").click().run()
    assert not at.exception, at.exception
    assert at.session_state["active_episode"]==eid
    candidate=w.candidates(eid)[0]
    at.selectbox(key=f"link_target_{eid}").set_value(candidate).run()
    at.button(key=f"link_{eid}").click().run()
    assert not at.exception, at.exception
    assert at.session_state["workspace"].links[eid]==candidate
