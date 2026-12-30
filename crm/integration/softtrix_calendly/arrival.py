"""Original Calendly booking creation, independent of import and meeting dates."""
import json,re
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
import frappe
IST=ZoneInfo('Asia/Kolkata')

def parse_origin(raw):
    if not isinstance(raw,str):return None
    try:
        if raw.endswith((' Asia/Calcutta',' Asia/Kolkata')):
            return datetime.strptime(raw.rsplit(' ',1)[0],'%Y-%m-%d %I:%M %p').replace(tzinfo=IST).astimezone(timezone.utc)
        value=datetime.fromisoformat(raw.replace('Z','+00:00'))
        return value.astimezone(timezone.utc) if value.tzinfo else None
    except (ValueError,TypeError):return None

def choose_origin(entries,existing=None):
    candidates=[]
    if existing and parse_origin(existing.get('iso')):candidates.append((parse_origin(existing['iso']),existing.get('raw') or existing['iso'],existing.get('basis') or 'Original Calendly booking creation'))
    for entry in entries:
        payload=entry.get('payload') or {}
        if not isinstance(payload,dict):payload={}
        raw=payload.get('created_at');stamp=parse_origin(raw)
        if stamp:candidates.append((stamp,raw,'Calendly invitee created_at'))
        found=re.search(r'^Calendly booking created: (.+)$',entry.get('imported') or '',re.M)
        if found and parse_origin(found[1]):candidates.append((parse_origin(found[1]),found[1],'Verified original Calendly import'))
    if not candidates:return None
    stamp,raw,basis=min(candidates,key=lambda item:item[0])
    local=stamp.astimezone(IST)
    return dict(iso=stamp.isoformat(),raw=raw,basis=basis,display=local.strftime('%d %b %Y · %I:%M %p IST'),date=local.strftime('%d %b %Y'),date_iso=local.date().isoformat())

def origin_for(doc):
    entries=[]
    for row in frappe.get_all('Calendly Booking',filters={'lead':doc.name},fields=['details_json','imported_details']):
        try:payload=json.loads(row.details_json or '{}')
        except (ValueError,TypeError):payload={}
        entries.append(dict(payload=payload,imported=row.imported_details))
    return choose_origin(entries,dict(iso=doc.get('custom_lead_received_iso'),raw=doc.get('custom_lead_received_original'),basis=doc.get('custom_lead_received_basis')))

def refresh(lead):
    doc=frappe.get_doc('CRM Lead',lead);origin=origin_for(doc)
    if origin:
        values=dict(custom_lead_received_iso=origin['iso'],custom_lead_received_original=origin['raw'],custom_lead_received_basis=origin['basis'])
        if frappe.get_meta('CRM Lead').has_field('custom_lead_received_date'):values['custom_lead_received_date']=origin['date_iso']
        frappe.db.set_value('CRM Lead',lead,values,update_modified=False)

def install():
    from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
    create_custom_fields({'CRM Lead':[
        dict(fieldname='custom_lead_received_iso',label='Original lead received timestamp (UTC ISO)',fieldtype='Data',read_only=1),
        dict(fieldname='custom_lead_received_original',label='Original lead received source timestamp',fieldtype='Small Text',read_only=1),
        dict(fieldname='custom_lead_received_basis',label='Lead received date source',fieldtype='Data',read_only=1),
        dict(fieldname='custom_lead_received_date',label='Lead received date (IST)',fieldtype='Date',read_only=1,in_standard_filter=1)]})
    for lead in frappe.get_all('CRM Lead',pluck='name'):refresh(lead)
    frappe.db.commit()

@frappe.whitelist()
def get_arrival(lead):
    doc=frappe.get_doc('CRM Lead',lead);doc.check_permission('read');origin=origin_for(doc)
    if origin:return dict(lead=lead,label='Lead received',**origin)
    if doc.source=='Calendly':return dict(lead=lead,label='Lead received',display='Original booking time unavailable',basis='Calendly original creation is missing; import and meeting dates are not substituted.')
    from frappe.utils import get_datetime,get_system_timezone
    created=None
    try:
        created=get_datetime(doc.creation);created=created.replace(tzinfo=ZoneInfo(get_system_timezone())) if created.tzinfo is None else created
        display=created.astimezone(IST).strftime('%d %b %Y · %I:%M %p IST')
    except (ValueError,TypeError,KeyError):display=str(doc.creation)
    return dict(lead=lead,label='CRM record created',display=display,date=created.astimezone(IST).strftime('%d %b %Y') if created and created.tzinfo else None,basis='Native CRM creation; not an original Calendly booking timestamp.',raw=str(doc.creation))

def checks():
    raw='2026-12-23 08:39 am Asia/Calcutta'
    assert parse_origin(raw)==parse_origin('2026-12-23T03:09:00Z')
    original=choose_origin([dict(payload={'created_at':'2026-12-17T01:00:00Z','scheduled_event':{'start_time':'2027-01-01T01:00:00Z'}}),dict(payload={'created_at':'2026-12-23T01:00:00Z'})])
    assert original['iso'].startswith('2026-12-17')
    assert choose_origin([dict(payload={'scheduled_event':{'start_time':'2027-01-01T01:00:00Z'}})]) is None
    assert parse_origin('2026-12-23 08:39') is None and parse_origin('invalid') is None
    assert choose_origin([dict(payload={'created_at':'2026-12-23T01:00:00Z'})],original)['iso']==original['iso']
    for row in frappe.get_all('Calendly Booking',fields=['lead','imported_details','start_time','creation']):
        match=re.search(r'^Calendly booking created: (.+)$',row.imported_details or '',re.M)
        if not match:continue
        doc=frappe.get_doc('CRM Lead',row.lead);arrival=origin_for(doc)
        assert parse_origin(arrival['iso'])<=parse_origin(match[1])
        assert choose_origin([dict(imported=row.imported_details)])['raw']==match[1]
        assert arrival['display'].endswith('IST')
        assert arrival['raw']!=row.start_time and arrival['raw']!=str(doc.creation)
    print('Original arrival, IST conversion, import/meeting separation and reschedule preservation passed')
