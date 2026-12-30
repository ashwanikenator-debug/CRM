import csv
import html
import json
import re
from urllib.parse import urlparse
import frappe
from softtrix_calendly.core import identity

def escaped(value):
    return html.escape(str(value if value is not None else ""), quote=True)

def website(answers):
    for item in answers:
        if "website" in item.get("question", "").lower():
            value = item.get("answer", "").strip()
            candidate = value if "://" in value else "https://" + value
            parsed = urlparse(candidate)
            if parsed.scheme in ("https", "http") and parsed.hostname and "." in parsed.hostname and not parsed.username and not re.search(r"\s", candidate):
                return parsed._replace(netloc=parsed.netloc.lower()).geturl()
    return None

def render(lead):
    bookings=frappe.get_all("Calendly Booking",filters={"lead":lead},fields=["name","details_json","booking_status"],order_by="creation desc")
    blocks=[]
    summary=[]
    main_data=[]
    for b in bookings:
        p=json.loads(b.details_json or "{}")
        if not p:
            continue
        meeting=p.get("scheduled_event") or {}; tracking=p.get("tracking") or {}
        from softtrix_calendly.country import identify
        existing=frappe.db.get_value("CRM Lead",lead,"country") if frappe.get_meta("CRM Lead").has_field("country") else None
        country,label,basis=identify(p,frappe.db.get_value("CRM Lead",lead,"mobile_no"),existing)
        main_data.append(dict(event_type=meeting.get('name'),start_time=meeting.get('start_time'),end_time=meeting.get('end_time'),
            timezone=p.get('timezone'),booking_status=b.booking_status,campaign=tracking.get('utm_campaign'),source=tracking.get('utm_source'),
            country=country,country_label=label,country_basis=basis,questions=p.get('questions_and_answers') or []))
        blocks.append('<article style="width:100%;overflow-wrap:anywhere"><h3>'+escaped(meeting.get("name") or "Calendly booking")+'</h3>')
        blocks.append('<p><strong>'+escaped(label)+':</strong> '+escaped(country)+'</p><p>'+escaped(basis)+'</p>')
        summary.extend(["Event type: "+str(meeting.get("name") or "Unavailable"),"Campaign (UTM): "+str(tracking.get("utm_campaign") or "Unavailable"),"Booking status: "+str(b.booking_status),"Meeting: "+str(meeting.get("start_time") or "Unavailable")+" to "+str(meeting.get("end_time") or "Unavailable"),""])
        for label,value in [("Booking status",b.booking_status),("Meeting start",meeting.get("start_time")),("Meeting end",meeting.get("end_time")),("Invitee timezone",p.get("timezone")),("Campaign (UTM)",tracking.get("utm_campaign")),("Source (UTM)",tracking.get("utm_source"))]:
            blocks.append('<p><strong>'+escaped(label)+':</strong> '+escaped(value or "Unavailable")+'</p>')
        blocks.append('<h4>Original booking questions and answers</h4><ol style="list-style:decimal;padding-left:1.4rem">')
        for index,qa in enumerate(p.get("questions_and_answers",[]),1):
            blocks.append('<li style="margin-bottom:1rem"><p style="white-space:pre-wrap;font-weight:600">'+escaped(qa.get("question",""))+'</p><p style="white-space:pre-wrap;margin-top:0.35rem">'+escaped(qa.get("answer",""))+'</p></li>')
            summary.extend([str(index)+". "+qa.get("question",""),qa.get("answer",""),""])
        blocks.append('</ol></article>')
    frappe.db.set_value("CRM Lead",lead,"custom_calendly_display","".join(blocks),update_modified=False)
    frappe.db.set_value("CRM Lead",lead,"custom_calendly_main_data",json.dumps(main_data,ensure_ascii=False),update_modified=False)
    # Actual newlines, not slash-delimited import metadata. The full original
    # description remains in the restricted booking's imported_details.
    if blocks:
        frappe.db.set_value("CRM Lead",lead,"company_description","\n".join(summary).rstrip(),update_modified=False)

def update_fields(lead,p):
    tracking=p.get("tracking") or {}; meeting=p.get("scheduled_event") or {}
    values={"custom_calendly_event_type":meeting.get("name"),"custom_calendly_utm_campaign":tracking.get("utm_campaign"),"custom_calendly_utm_source":tracking.get("utm_source")}
    from softtrix_calendly.country import identify
    existing=frappe.db.get_value("CRM Lead",lead,"country") if frappe.get_meta("CRM Lead").has_field("country") else None
    country,label,basis=identify(p,frappe.db.get_value("CRM Lead",lead,"mobile_no"),existing)
    values.update(custom_calendly_country=country,custom_calendly_country_basis=label+': '+basis)
    found=website(p.get("questions_and_answers",[]))
    current=frappe.db.get_value("CRM Lead",lead,"website")
    if found and not current:
        values["website"]=found
    elif current:
        normalized=website([dict(question='website',answer=current)])
        if normalized and normalized!=current:
            values['website']=normalized
    frappe.db.set_value("CRM Lead",lead,{k:v for k,v in values.items() if v is not None},update_modified=False)
    render(lead)
    from softtrix_calendly.arrival import refresh as refresh_arrival
    if frappe.get_meta('CRM Lead').has_field('custom_lead_received_iso'): refresh_arrival(lead)
    from softtrix_calendly.segments import refresh
    if frappe.get_meta('CRM Lead').has_field('custom_business_segment'): refresh(lead)

def install():
    from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
    from frappe.custom.doctype.property_setter.property_setter import make_property_setter
    # Calendly has a full-width readable panel; avoid showing the same information
    # again in the narrow company-description control. Other sources are unchanged.
    make_property_setter("CRM Lead","company_description","depends_on","eval:doc.source != 'Calendly'","Data")
    make_property_setter("CRM Lead","status","label","Lead status","Data")
    create_custom_fields({"CRM Lead":[
        dict(fieldname="custom_calendly_country",label="Country / phone country",fieldtype="Data",read_only=1),
        dict(fieldname="custom_calendly_country_basis",label="Country source",fieldtype="Small Text",read_only=1),
        dict(fieldname="custom_calendly_event_type",label="Calendly event type",fieldtype="Data",read_only=1),
        dict(fieldname="custom_calendly_utm_campaign",label="UTM campaign",fieldtype="Data",read_only=1),
        dict(fieldname="custom_calendly_utm_source",label="UTM source",fieldtype="Data",read_only=1),
        dict(fieldname="custom_calendly_display",label="Calendly booking display",fieldtype="Long Text",hidden=1,read_only=1),
        dict(fieldname="custom_calendly_main_data",label="Calendly main panel data",fieldtype="Long Text",hidden=1,read_only=1),
        dict(fieldname="custom_calendly_panel",label="Calendly booking details",fieldtype="HTML",options="{{custom_calendly_display}}")
    ]})
    for kind in ("Side Panel","Data Fields"):
        name=frappe.db.get_value("CRM Fields Layout",{"dt":"CRM Lead","type":kind})
        if name:
            doc=frappe.get_doc("CRM Fields Layout",name); layout=json.loads(doc.layout or "[]")
        else:
            from crm.fcrm.doctype.crm_fields_layout.crm_fields_layout import get_default_layout
            doc=frappe.new_doc("CRM Fields Layout"); doc.dt="CRM Lead"; doc.type=kind
            layout=get_default_layout("CRM Lead")
        section=dict(name="softtrix_calendly",label="Calendly summary",opened=True,columns=[dict(name="calendly_full",fields=["status","website","custom_calendly_event_type","custom_calendly_utm_campaign"])])
        if kind=="Side Panel":
            layout=[s for s in layout if s.get("name")!="softtrix_calendly"]
            layout.insert(0,section)
        else:
            if layout and not any("sections" in tab for tab in layout): layout=[dict(name="lead_details",label="Lead",sections=layout)]
            full=dict(name='softtrix_calendly_data',label='Calendly questions and answers',opened=True,
                columns=[dict(name='calendly_data_full',fields=['status','website','custom_calendly_panel'])])
            existing=next((tab for tab in layout if tab.get('name')=='softtrix_calendly_tab'),None)
            if existing: existing['sections']=[full]
            else: layout.append(dict(name='softtrix_calendly_tab',label='Calendly',sections=[full]))
        doc.layout=json.dumps(layout); doc.save(ignore_permissions=True)
    frappe.db.commit()

def backfill():
    path="/workspace/import-source.csv"
    count=0
    with open(path,encoding="utf-8-sig",newline="") as stream:
        for row in csv.DictReader(stream):
            uri=f'https://api.calendly.com/scheduled_events/{row["Event UUID"]}/invitees/{row["Invitee UUID"]}'
            booking=identity(uri)
            if not frappe.db.exists("Calendly Booking",booking):
                continue
            answers=[dict(question=row.get(f"Question {i}",""),answer=row.get(f"Response {i}","")) for i in range(1,9) if row.get(f"Question {i}") or row.get(f"Response {i}")]
            payload=dict(uri=uri,email=row["Invitee Email"],timezone=row["Invitee Time Zone"],questions_and_answers=answers,
                scheduled_event=dict(name=row["Event Type Name"],start_time=row["Start Date & Time"]+" Asia/Calcutta",end_time=row["End Date & Time"]+" Asia/Calcutta"),
                tracking={"utm_"+k.lower():row.get("UTM "+k,"") for k in ("Campaign","Source","Medium","Content","Term")})
            doc=frappe.get_doc("Calendly Booking",booking)
            if not doc.details_json:
                doc.details_json=json.dumps(payload,ensure_ascii=False); doc.meeting_name=payload["scheduled_event"]["name"]; doc.timezone=payload["timezone"]
                doc.start_time=payload["scheduled_event"]["start_time"]; doc.end_time=payload["scheduled_event"]["end_time"]; doc.save(ignore_permissions=True)
            update_fields(doc.lead,json.loads(doc.details_json))
            # Compare decoded displayed content to every original complete value.
            from bs4 import BeautifulSoup
            shown=BeautifulSoup(frappe.db.get_value("CRM Lead",doc.lead,"custom_calendly_display"),"html.parser").get_text()
            assert all(q["question"] in shown and q["answer"] in shown for q in answers)
            count+=1
    frappe.db.commit()
    print(f"Backfilled and verified exact original Q&A for {count} existing leads")


