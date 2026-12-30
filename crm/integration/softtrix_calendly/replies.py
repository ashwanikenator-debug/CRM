import re
from email.utils import getaddresses
import frappe

def addresses(values):
    return list(dict.fromkeys(a.lower() for _,a in getaddresses([v for v in values if v]) if a))

def context(message,own,reply_all=False):
    own=set(a.lower() for a in own)
    external=lambda values:[a for a in addresses(values) if a not in own]
    original_to=external([message.get('recipients')])
    original_cc=external([message.get('cc')])
    if message.get('sent_or_received')=='Sent':
        to=original_to or original_cc
    else:
        to=external([message.get('sender')])
    cc=[a for a in external([message.get('sender'),message.get('recipients'),message.get('cc')]) if a not in to] if reply_all else []
    subject=message.get('subject') or '(no subject)'
    if not re.match(r'^\s*re\s*:',subject,re.I): subject='Re: '+subject
    return dict(ok=bool(to),subject=subject,to=to,cc=cc,bcc=[],in_reply_to=message.get('name'),
        reply_addresses=addresses([message.get('sender'),message.get('recipients'),message.get('cc')]))

@frappe.whitelist()
def get_reply_context(lead=None,communication=None,reply_all=False):
    reply_all=str(reply_all).lower() in ('true','1')
    if communication:
        message=frappe.get_doc('Communication',communication)
        if message.reference_doctype not in ('CRM Lead','CRM Deal'): return {'ok':False,'message':'This reply helper supports CRM lead/deal emails only.'}
        lead=message.reference_name
        frappe.has_permission(message.reference_doctype,'read',lead,throw=True)
    else:
        frappe.has_permission('CRM Lead','read',lead,throw=True)
        messages=frappe.get_all('Communication',filters={'reference_doctype':'CRM Lead','reference_name':lead,'communication_type':'Communication','communication_medium':'Email'},fields=['name','sent_or_received','custom_history_source','sender','recipients','cc','bcc'],order_by='communication_date desc',limit=100)
        prospect=(frappe.db.get_value('CRM Lead',lead,'email') or '').lower().strip()
        valid=[m for m in messages if
            (m.sent_or_received=='Received' and prospect in addresses([m.sender])) or
            (m.sent_or_received=='Sent' and prospect in addresses([m.recipients,m.cc,m.bcc]) and
             (m.custom_history_source in ('Gmail Sent (read-only)','Booking automation (SMTP accepted)') or frappe.db.exists('Email Queue',{'communication':m.name,'status':'Sent'})))]
        if not valid: return {'ok':False,'message':'No recorded email to reply to. Use New email.'}
        message=frappe.get_doc('Communication',valid[0].name)
    own=frappe.get_all('Email Account',pluck='email_id')
    own+=frappe.get_all('User Email',pluck='email_id')
    own+=[frappe.session.user]
    return context(message.as_dict(),own,reply_all)

def checks():
    own=['sales@example.com','alias@example.invalid']
    sent=dict(name='fixture',sent_or_received='Sent',sender=own[0],recipients='prospect@example.invalid, sales@example.com',cc='alias@example.invalid, other@example.invalid',bcc='hidden@example.invalid',subject='Original exact subject')
    result=context(sent,own)
    assert result['to']==['prospect@example.invalid'] and result['subject']=='Re: Original exact subject' and result['in_reply_to']=='fixture'
    assert not result['cc'] and not result['bcc']
    all_result=context(sent,own,True)
    assert all_result['cc']==['other@example.invalid'] and not all_result['bcc']
    received=dict(sent,sent_or_received='Received',sender='prospect@example.invalid',recipients=own[0],subject='Re: Existing thread')
    assert context(received,own)['to']==['prospect@example.invalid']
    assert context(received,own)['subject']=='Re: Existing thread'
    # Test native MIME construction without building a queue or using SMTP.
    from types import SimpleNamespace
    from unittest.mock import patch
    from frappe.email.doctype.email_queue.email_queue import QueueBuilder
    captured={}
    fake=SimpleNamespace(set_in_reply_to=lambda value:captured.update(in_reply_to=value),set_header=lambda key,value:captured.update({key:value}))
    def value(doctype,name,field,*args,**kwargs):
        return '<parent@example.invalid>' if field=='message_id' else '<ancestor@example.invalid>'
    with patch.object(frappe.db,'get_value',side_effect=value),patch.object(frappe.db,'has_column',return_value=True):
        QueueBuilder.set_thread_headers(SimpleNamespace(in_reply_to='parent-record',communication=None),fake)
    assert captured['in_reply_to']=='<parent@example.invalid>'
    assert captured['References']=='<ancestor@example.invalid> <parent@example.invalid>'
    print('PASS reply context: sent/incoming recipient, own/alias exclusion, exact subject, parent Communication link, reply-all dedup, no BCC disclosure')

def reference_chain(parent,existing):
    raw=frappe.db.get_value('Communication',parent,'custom_original_references') or ''
    ids=re.findall(r'<[^<>\s]+@[^<>\s]+>',raw)
    return list(dict.fromkeys(ids+existing))
