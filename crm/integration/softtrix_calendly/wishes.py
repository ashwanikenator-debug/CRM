"""Draft-only Wishes campaigns. No send, scheduling, enqueue or SMTP endpoints."""
import html,json
from email.utils import getaddresses
import frappe
from softtrix_calendly import automation as mail
C='Softtrix Wishes Campaign';D='Softtrix Wishes Delivery';S='Softtrix Wishes Settings'
SOURCE='Wishes campaign (SMTP accepted)'

def admin():frappe.only_for('System Manager')
def install():
    definitions={S:[('label','Data',None)],C:[('title','Data',None),('occasion','Data',None),('subject','Small Text',None),('body','Long Text',None),('selected_leads','Long Text',None),('include_signature','Check',None),('state','Data',None)],D:[('campaign','Link',C),('lead','Link','CRM Lead'),('email','Data',None),('state','Data',None),('reason','Small Text',None),('message_id','Data',None),('sent_at','Data',None),('communication','Link','Communication')]}
    for name,specs in definitions.items():
        if not frappe.db.exists('DocType',name):
            fields=[dict(fieldname=n,label=n.replace('_',' ').title(),fieldtype=t,options=o) for n,t,o in specs]
            frappe.get_doc(dict(doctype='DocType',name=name,module='Softtrix Calendly',custom=1,autoname='hash' if name==C else 'prompt',fields=fields,track_changes=1,permissions=[dict(role='System Manager',read=1,write=1,create=1,report=1)])).insert(ignore_permissions=True)
    if not frappe.db.exists(S,'main'):frappe.get_doc(dict(doctype=S,name='main',label='Wishes marketing preferences')).insert(ignore_permissions=True)
    frappe.db.commit()

def address(value):
    value=(value or '').strip().lower()
    if not value or any(c in value for c in '\r\n'):return ''
    parsed=[a.lower() for _,a in getaddresses([value])]
    return value if len(parsed)==1 and parsed[0]==value and frappe.utils.validate_email_address(value,throw=False) else ''

def suppressed(email):return bool(frappe.db.exists('Email Unsubscribe',dict(email=email)))

def recipients(selected):
    if isinstance(selected,str):selected=json.loads(selected or '[]')
    if not isinstance(selected,list) or len(selected)>100:frappe.throw('Choose at most 100 leads per Wishes campaign.')
    result=[];excluded=[];seen=set()
    for name in dict.fromkeys(selected):
        doc=frappe.get_doc('CRM Lead',name);doc.check_permission('read')
        email=address(doc.email)
        reason='Missing/invalid email' if not email else 'Unsubscribed' if suppressed(email) else 'Duplicate email' if email in seen else ''
        if reason:excluded.append(dict(lead=name,reason=reason));continue
        seen.add(email);result.append(dict(lead=name,email=email,first_name=doc.first_name or 'there'))
    return result,excluded

def validate(subject,body):
    if not isinstance(subject,str) or not subject.strip() or len(subject)>200 or '\n' in subject or '\r' in subject:frappe.throw('Enter a single-line subject up to 200 characters.')
    if not isinstance(body,str) or not body.strip() or len(body)>20000:frappe.throw('Enter the Wishes message (up to 20,000 characters).')
    for value in (subject,body):
        cleaned=value.replace('{{first_name}}','')
        if '{{' in cleaned or '}}' in cleaned:frappe.throw('Only {{first_name}} is supported as a personalisation field.')

def render(campaign,recipient,unsubscribe=None):
    validate(campaign.subject,campaign.body)
    subject=campaign.subject.replace('{{first_name}}',recipient['first_name']);body=campaign.body.replace('{{first_name}}',recipient['first_name'])
    if '\n' in subject or '\r' in subject:frappe.throw('Recipient data cannot create email headers.')
    signature=mail.clean_signature(frappe.db.get_value(mail.SETTINGS,'main','signature_html') or '') if campaign.include_signature else ''
    footer='\n\nDraft preview only — sending is not enabled.'
    markup='<div style="white-space:pre-wrap">'+html.escape(body+footer)+'</div>'+signature
    if unsubscribe:markup=markup.replace(html.escape(unsubscribe),'<a href="'+html.escape(unsubscribe,quote=True)+'">Unsubscribe from Wishes</a>',1)
    return dict(subject=subject,plain=body+footer,html=markup)

@frappe.whitelist()
def get_state():
    admin()
    leads=frappe.get_list('CRM Lead',fields=['name','first_name','last_name','email','status','custom_business_segment'],order_by='creation desc',limit_page_length=1000)
    for row in leads:row['eligible']=bool(address(row.email)) and not suppressed(address(row.email))
    return dict(draft_only=True,sender=mail.SENDER,campaigns=frappe.get_all(C,fields=['name','title','occasion','subject','body','selected_leads','include_signature','state'],order_by='modified desc',limit=100),leads=leads,deliveries=frappe.get_all(D,fields=['campaign','lead','state','reason','sent_at'],order_by='modified desc',limit=200))

@frappe.whitelist(methods=['POST'])
def save_campaign(title,occasion,subject,body,selected_leads=None,include_signature=1,campaign=None):
    admin();validate(subject,body)
    if not isinstance(title,str) or not title.strip() or len(title)>100:frappe.throw('Enter a campaign name up to 100 characters.')
    chosen=json.loads(selected_leads) if isinstance(selected_leads,str) else selected_leads or []
    recipients(chosen)
    doc=frappe.get_doc(C,campaign) if campaign else frappe.get_doc(dict(doctype=C,state='Draft'))
    if doc.state!='Draft':frappe.throw('This campaign has already been submitted. Create a new draft to change content or audience.')
    doc.update(dict(title=title.strip(),occasion=str(occasion)[:100],subject=subject,body=body,selected_leads=json.dumps(chosen),include_signature=int(str(include_signature).lower() in ('1','true'))))
    doc.save() if campaign else doc.insert()
    return dict(name=doc.name,state=doc.state)

@frappe.whitelist(methods=['POST'])
def preview_campaign(subject,body,selected_leads=None,include_signature=1):
    admin();validate(subject,body)
    eligible,excluded=recipients(selected_leads or [])
    sample=eligible[0] if eligible else dict(first_name='First name',email='',lead='')
    content=render(frappe._dict(subject=subject,body=body,include_signature=str(include_signature).lower() in ('1','true')),sample)
    return dict(**content,eligible=eligible,excluded=excluded,count=len(eligible),preview_only=True)

