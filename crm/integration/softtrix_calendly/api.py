import json
import frappe
from softtrix_calendly.core import verify, validate, identity, state

def reply(code, status):
    frappe.local.response.http_status_code = code
    return {"status": status}

@frappe.whitelist(allow_guest=True, methods=["POST"])
def webhook():
    raw = frappe.request.get_data(cache=True)
    if len(raw) > 262144:
        return reply(413, "payload too large")
    if not verify(raw, frappe.request.headers.get("Calendly-Webhook-Signature"), frappe.conf.get("calendly_signing_key")):
        return reply(401, "invalid signature")
    try:
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError()
        validate(data)
    except (ValueError, TypeError):
        return reply(400, "invalid payload")
    # Serialize all booking writes including reschedules and imported lead matching.
    # This is a tiny own-business stream; transaction lock avoids race duplicates.
    frappe.db.sql("SELECT name FROM `tabModule Def` WHERE name=%s FOR UPDATE", ("Softtrix Calendly",))
    result = process(data)
    frappe.db.commit()
    return {"status": result}

def process(data, source='Webhook'):
    if source not in ('Webhook','API backfill'):raise ValueError('Invalid ingestion source')
    event, p = validate(data)
    booking_id = identity(p["uri"])
    delivery_id = identity(('api:' if source=='API backfill' else '')+event + ":" + p["uri"])
    if frappe.db.exists("Calendly Delivery", delivery_id):
        return "duplicate"
    old_id = identity(p["old_invitee"]) if p.get("old_invitee") else None
    lead = frappe.db.get_value("Calendly Booking", booking_id, "lead")
    if not lead and old_id:
        lead = frappe.db.get_value("Calendly Booking", old_id, "lead")
    if not lead and p.get("new_invitee"):
        lead = frappe.db.get_value("Calendly Booking", identity(p["new_invitee"]), "lead")
    if not lead:
        # Historical import uses this exact marker. Email is the secondary match.
        lead = frappe.db.get_value("CRM Lead", {"company_description":["like", "%Invitee UUID: " + p["uri"].rsplit("/",1)[1] + "%"]}, "name")
    if not lead:
        lead = frappe.db.get_value("CRM Lead", {"email": p["email"].strip().lower()}, "name")
    new_lead = not bool(lead)
    if not lead:
        if not frappe.db.exists("CRM Lead Source", "Calendly"):
            frappe.get_doc(dict(doctype="CRM Lead Source", source_name="Calendly")).insert(ignore_permissions=True)
        lead = frappe.get_doc(dict(doctype="CRM Lead", first_name=p.get("first_name") or p.get("name") or "Calendly invitee",
            last_name=p.get("last_name"), email=p["email"].strip().lower(), source="Calendly", status="New")).insert(ignore_permissions=True).name
    exists = frappe.db.exists("Calendly Booking", booking_id)
    doc = frappe.get_doc("Calendly Booking", booking_id) if exists else frappe.get_doc(dict(doctype="Calendly Booking", name=booking_id, invitee_uri=p["uri"]))
    meeting = p.get("scheduled_event") or {}
    doc.lead = lead
    doc.event_uri = p.get("event") or p["uri"].split("/invitees/")[0]
    doc.booking_status = state(doc.get("booking_status"), event, p)
    doc.old_invitee = p.get("old_invitee") or doc.get("old_invitee")
    doc.new_invitee = p.get("new_invitee") or doc.get("new_invitee")
    for field in ("start_time", "end_time"):
        doc.set(field, meeting.get(field) or doc.get(field))
    doc.meeting_name = meeting.get("name") or doc.get("meeting_name")
    doc.timezone = p.get("timezone") or doc.get("timezone")
    merged = json.loads(doc.get("details_json") or "{}")
    merged.update({k:v for k,v in p.items() if v is not None})
    doc.details_json = json.dumps(merged, ensure_ascii=False)
    if exists:
        doc.save(ignore_permissions=True)
    else:
        doc.insert(ignore_permissions=True)
    if old_id and frappe.db.exists("Calendly Booking", old_id):
        frappe.db.set_value("Calendly Booking", old_id, {"new_invitee":p["uri"], "booking_status":"Rescheduled"})
    # A cancellation can arrive after the replacement booking.
    if p.get("new_invitee") and frappe.db.exists("Calendly Booking", identity(p["new_invitee"])):
        frappe.db.set_value("Calendly Booking", identity(p["new_invitee"]), "old_invitee", p["uri"])
    delivery=dict(doctype="Calendly Delivery", name=delivery_id, booking=booking_id,event_type=event,payload_json=json.dumps(data,ensure_ascii=False))
    if frappe.get_meta('Calendly Delivery').has_field('ingestion_source'):delivery['ingestion_source']=source
    frappe.get_doc(delivery).insert(ignore_permissions=True)
    from softtrix_calendly.presentation import update_fields
    update_fields(lead, merged)
    from softtrix_calendly.automation import on_booking
    on_booking(doc.name, new_lead=new_lead, source=source)
    return "processed"
