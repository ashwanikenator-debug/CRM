"""One editable approved category override; existing default copy stays intact."""
import re
import frappe
from softtrix_calendly import white_label_copy as copy
DT='Softtrix Booking Template'

def validate(subject,body):
    if not isinstance(subject,str) or not subject or len(subject)>200 or any(c in subject for c in '\r\n'):raise ValueError('Use a single-line subject of 1–200 characters.')
    if not isinstance(body,str) or not body or len(body)>20000:raise ValueError('Body must be 1–20,000 characters.')
    allowed={'first_name','support_sentence','meeting_time','join_url','reschedule_url'}
    for value in (subject,body):
        token=re.compile(r'{{\s*([a-z_]+)\s*}}')
        if set(token.findall(value))-allowed or '{{' in token.sub('',value) or '}}' in token.sub('',value):raise ValueError('Unknown or malformed template variable.')

def install():
    if not frappe.db.exists('DocType',DT):
        frappe.get_doc(dict(doctype='DocType',name=DT,module='Softtrix Calendly',custom=1,autoname='prompt',track_changes=1,
            fields=[dict(fieldname='subject',label='Subject',fieldtype='Small Text',reqd=1),dict(fieldname='body',label='Body',fieldtype='Long Text',reqd=1),dict(fieldname='active',label='Active category routing',fieldtype='Check',default=1)],
            permissions=[dict(role='System Manager',read=1,write=1,create=1,report=1)])).insert(ignore_permissions=True)
    if not frappe.db.exists(DT,'White Label'):
        frappe.get_doc(dict(doctype=DT,name='White Label',subject=copy.SUBJECT,body=copy.BODY,active=1)).insert(ignore_permissions=True)
    frappe.db.commit()

def select(payload,category=''):
    if copy.route(payload,category)!='white_label_draft' or not frappe.db.exists('DocType',DT):return None
    row=frappe.db.get_value(DT,'White Label',['subject','body','active'],as_dict=True)
    return row if row and row.active else None

def render(payload,values,signature,template):
    validate(template.subject,template.body)
    result=copy.render(payload,values,signature,subject=template.subject,body=template.body)
    markup=result['html']
    import html
    from softtrix_calendly.automation_core import safe_url
    for key in ('join_url','reschedule_url'):
        url=safe_url(values.get(key))
        if url:
            escaped=html.escape(url,quote=True);markup=markup.replace(escaped,'<a href="'+escaped+'">'+escaped+'</a>',1)
    return dict(subject=result['subject'],template_subject=result['subject'],plain=result['plain'],html=markup,
        missing=[key for key in ('meeting_time','join_url','reschedule_url') if not values.get(key)],
        warning='Signature contains a historical September 2026 booking link; it is not this booking’s join/reschedule link.' if 'month=2026-09' in signature else '',template_category='White Label')

@frappe.whitelist()
def get_template():
    frappe.only_for('System Manager')
    return frappe.db.get_value(DT,'White Label',['name','subject','body','active'],as_dict=True)

@frappe.whitelist(methods=['POST'])
def save_template(subject,body):
    frappe.only_for('System Manager');validate(subject,body)
    doc=frappe.get_doc(DT,'White Label');doc.subject=subject;doc.body=body;doc.save()
    return get_template()

@frappe.whitelist(methods=['POST'])
def preview_template(lead,booking,subject=None,body=None):
    frappe.only_for('System Manager')
    from softtrix_calendly import automation as a
    person,book=a.values(lead,booking);values=a.core.context(person.as_dict(),book);values['category']=person.get('custom_business_segment')
    if copy.route(book['payload'],values['category'])!='white_label_draft':frappe.throw('Choose a White Label booking to preview this template.')
    template=frappe._dict(get_template())
    if subject is not None:template.subject=subject
    if body is not None:template.body=body
    return render(book['payload'],values,a.clean_signature(frappe.db.get_value(a.SETTINGS,'main','signature_html') or ''),template)
