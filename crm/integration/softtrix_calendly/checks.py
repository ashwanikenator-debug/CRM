"""Transactional integration checks: all synthetic records rolled back."""
import copy
import hashlib
import hmac
import json
import time
import frappe
from softtrix_calendly.core import verify, identity
from softtrix_calendly.api import process

def run():
    before = frappe.db.count("CRM Lead")
    original_user = frappe.session.user
    uri = "https://api.calendly.com/scheduled_events/softtrix-fixture/invitees/softtrix-fixture"
    new_uri = uri + "-new"
    envelope = dict(event="invitee.created",payload=dict(uri=uri,name="SOFTTRIX FIXTURE",email="fixture-calendly@example.invalid",
        event=uri.split("/invitees/")[0], timezone="Asia/Kolkata",
        questions_and_answers=[dict(question="Website",answer="https://example.invalid"),dict(question="Exact question? < & >",answer="First line\nSecond line & <script>not executable</script> " + "complete answer " * 100)],
        tracking=dict(utm_source="facebook",utm_campaign="fixture"),
        scheduled_event=dict(name="FIXTURE",start_time="2030-01-01T10:00:00Z",end_time="2030-01-01T10:30:00Z")))
    raw=json.dumps(envelope).encode(); stamp=str(int(time.time())); key="test-only-key"
    sig=hmac.new(key.encode(),stamp.encode()+b"."+raw,hashlib.sha256).hexdigest()
    assert verify(raw,f"t={stamp},v1={sig}",key)
    assert not verify(raw+b" ",f"t={stamp},v1={sig}",key)
    assert not verify(raw,f"t={stamp},v1={sig}","wrong")
    assert not verify(raw,f"t={stamp},v1={sig}",key,now=int(stamp)+181)
    assert not verify(raw,"broken",key)
    try:
        frappe.set_user("Guest")
        assert process(envelope)=="processed"
        assert process(envelope)=="duplicate"
        lead=frappe.db.get_value("Calendly Booking",identity(uri),"lead")
        assert frappe.db.count("CRM Lead")==before+1
        from bs4 import BeautifulSoup
        rendered = BeautifulSoup(frappe.db.get_value("CRM Lead",lead,"custom_calendly_display"),"html.parser")
        text = rendered.get_text()
        assert all(qa["question"] in text and qa["answer"] in text for qa in envelope["payload"]["questions_and_answers"])
        assert rendered.find("script") is None
        assert frappe.db.get_value("CRM Lead",lead,"website")=="https://example.invalid"
        assert frappe.db.get_value("CRM Lead",lead,"custom_calendly_utm_campaign")=="fixture"
        # New booking arrives BEFORE cancellation; preserve one lead and both records.
        newer=copy.deepcopy(envelope); newer["payload"].update(uri=new_uri,old_invitee=uri)
        assert process(newer)=="processed"
        canceled=copy.deepcopy(envelope); canceled["event"]="invitee.canceled"
        canceled["payload"].update(rescheduled=True,new_invitee=new_uri)
        assert process(canceled)=="processed"
        assert frappe.db.get_value("Calendly Booking",identity(uri),"booking_status")=="Rescheduled"
        assert frappe.db.get_value("Calendly Booking",identity(new_uri),"lead")==lead
        canceled_new=copy.deepcopy(newer); canceled_new["event"]="invitee.canceled"
        canceled_new["payload"]["rescheduled"]=False
        assert process(canceled_new)=="processed"
        assert frappe.db.get_value("Calendly Booking",identity(new_uri),"booking_status")=="Canceled"
        # Cancellation before creation must never resurrect its invitee.
        third=copy.deepcopy(envelope); third["payload"]["uri"]=uri+"-third"
        third_cancel=copy.deepcopy(third); third_cancel["event"]="invitee.canceled"
        process(third_cancel); process(third)
        assert frappe.db.get_value("Calendly Booking",identity(third["payload"]["uri"]),"booking_status")=="Canceled"
        # Reverse reschedule ordering: canceled old booking, then replacement.
        fourth=copy.deepcopy(envelope); fourth["payload"]["uri"]=uri+"-fourth"
        fourth_cancel=copy.deepcopy(fourth); fourth_cancel["event"]="invitee.canceled"
        fourth_cancel["payload"].update(rescheduled=True,new_invitee=uri+"-fifth")
        process(fourth_cancel)
        fifth=copy.deepcopy(envelope); fifth["payload"].update(uri=uri+"-fifth",old_invitee=uri+"-fourth",email="changed-address@example.invalid")
        process(fifth)
        assert frappe.db.get_value("Calendly Booking",identity(uri+"-fifth"),"lead")==lead
        assert frappe.db.count("CRM Lead")==before+1
        # Replay of an imported booking uses its seeded identity, preserving notes.
        imported=frappe.get_all("Calendly Booking",filters={"imported_details":["is","set"]},fields=["details_json","lead"],limit=1)
        if imported:
            notes=frappe.db.get_value("CRM Lead",imported[0].lead,"company_description")
            process(dict(event="invitee.created",payload=json.loads(imported[0].details_json)))
            assert frappe.db.get_value("CRM Lead",imported[0].lead,"company_description")==notes
            assert frappe.db.count("CRM Lead")==before+1
        print("PASS: signatures, replay window, create, duplicate, reschedule ordering, cancellation, linked lead, payload preservation")
    finally:
        frappe.db.rollback()
        frappe.set_user(original_user)
    assert frappe.db.count("CRM Lead")==before

