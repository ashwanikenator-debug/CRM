"""Bounded, read-only reply evidence for one booking's sent reminder."""
import re
from datetime import datetime,timezone,timedelta
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses
import frappe

def matches(raw,metadata,address,sent_at,thread_ids):
    stamp=re.search(rb'INTERNALDATE "([^"]+)"',metadata)
    if not stamp:raise ValueError('Message receipt time unavailable')
    received=datetime.strptime(stamp[1].decode(),'%d-%b-%Y %H:%M:%S %z').astimezone(timezone.utc)
    if received<=sent_at:return False
    message=BytesParser(policy=policy.default).parsebytes(raw)
    if address.lower() not in [a.lower() for _,a in getaddresses([str(message.get('From',''))])]:return False
    ids=set(re.findall(r'<[^<>\s]+@[^<>\s]+>',str(message.get('In-Reply-To',''))+' '+str(message.get('References',''))))
    return bool(ids & thread_ids)

def check(lead,parent):
    from softtrix_calendly.automation_core import instant
    sent_at=instant(parent.sent_at)
    if not sent_at or not parent.message_id:return 'Unknown','Two-hour sent evidence is incomplete'
    if datetime.now(timezone.utc)-sent_at>timedelta(days=2):return 'Unknown','Reply check exceeds the two-day booking window'
    address=(frappe.db.get_value('CRM Lead',lead,'email') or '').strip().lower()
    if not address or any(c in address for c in '\r\n"\\'):return 'Unknown','Prospect address unavailable'
    ids={parent.message_id}
    if parent.communication:
        refs=frappe.db.get_value('Communication',parent.communication,'custom_original_references') or ''
        ids.update(re.findall(r'<[^<>\s]+@[^<>\s]+>',refs))
    server=None
    try:
        account=frappe.get_doc('Email Account','sales@example.com')
        if account.email_id.lower()!='sales@example.com' or account.email_server!='imap.gmail.com' or not account.use_ssl or not account.use_imap:raise ValueError()
        server=account.get_incoming_server(in_receive=True);client=server.imap
        status,_=client.select('INBOX',readonly=True)
        if status!='OK':raise ValueError()
        since=(sent_at-timedelta(days=1)).strftime('%d-%b-%Y')
        status,result=client.uid('SEARCH',None,'SINCE',since,'FROM','"'+address+'"')
        if status!='OK':raise ValueError()
        uids=result[0].split() if result and result[0] else []
        if len(uids)>100:raise ValueError()
        for uid in uids:
            status,parts=client.uid('FETCH',uid,'(INTERNALDATE BODY.PEEK[HEADER.FIELDS (FROM DATE MESSAGE-ID IN-REPLY-TO REFERENCES)])')
            tuples=[p for p in parts if isinstance(p,tuple)]
            if status!='OK' or len(tuples)!=1:raise ValueError()
            if matches(tuples[0][1],tuples[0][0],address,sent_at,ids):return 'Replied','Prospect replied in this booking thread after the two-hour reminder'
        return 'No reply','Inbox checked read-only after this booking’s sent two-hour reminder'
    except Exception:return 'Unknown','Reply check could not be verified; final reminder blocked'
    finally:
        if server:
            try:server.imap.logout()
            except Exception:pass
