import re
import json
import secrets
from pathlib import Path
import frappe
from softtrix_calendly.core import identity

def install():
    if not frappe.db.exists("Module Def", "Softtrix Calendly"):
        frappe.get_doc(dict(doctype="Module Def", module_name="Softtrix Calendly", app_name="softtrix_calendly")).insert(ignore_permissions=True)
    definitions = {
        "Calendly Booking": [
            ("invitee_uri", "Data", None), ("event_uri", "Data", None),
            ("lead", "Link", "CRM Lead"), ("booking_status", "Data", None),
            ("old_invitee", "Data", None), ("new_invitee", "Data", None),
            ("meeting_name", "Data", None), ("start_time", "Data", None),
            ("end_time", "Data", None), ("timezone", "Data", None),
            ("details_json", "Long Text", None), ("imported_details", "Long Text", None)],
        "Calendly Delivery": [("booking", "Link", "Calendly Booking"),
            ("event_type", "Data", None), ("payload_json", "Long Text", None)]}
    for name, specs in definitions.items():
        if not frappe.db.exists("DocType", name):
            fields = [dict(fieldname=f, label=f.replace("_", " ").title(), fieldtype=t, options=o) for f,t,o in specs]
            frappe.get_doc(dict(doctype="DocType", name=name, module="Softtrix Calendly", custom=1,
                autoname="prompt", track_changes=1, fields=fields,
                permissions=[dict(role="System Manager", read=1, write=1, create=1, report=1)])).insert(ignore_permissions=True)
        else:
            doc=frappe.get_doc("DocType",name)
            doc.set("permissions",[dict(role="System Manager", read=1, write=1, create=1, report=1)])
            doc.save(ignore_permissions=True)
    # Seed identities only. Preserve imported text and all original lead fields.
    for lead in frappe.get_all("CRM Lead", filters={"source":"Calendly"}, fields=["name","company_description"]):
        text = lead.company_description or ""
        event = re.search(r"Event UUID: ([a-f0-9-]+)", text)
        invitee = re.search(r"Invitee UUID: ([a-f0-9-]+)", text)
        if event and invitee:
            uri = f"https://api.calendly.com/scheduled_events/{event[1]}/invitees/{invitee[1]}"
            if not frappe.db.exists("Calendly Booking", identity(uri)):
                frappe.get_doc(dict(doctype="Calendly Booking", name=identity(uri), invitee_uri=uri,
                    event_uri=uri.split("/invitees/")[0], lead=lead.name, booking_status="Scheduled",
                    imported_details=text)).insert(ignore_permissions=True)
    frappe.db.commit()

def configure():
    path = Path(frappe.get_site_path("site_config.json"))
    conf = json.loads(path.read_text())
    if not conf.get("calendly_signing_key"):
        conf["calendly_signing_key"] = secrets.token_hex(32)
        path.write_text(json.dumps(conf, indent=2))
    print("Calendly signing key configured (not displayed)")
