"""One-time scoped Gmail history migration. No scheduler, SMTP, or receive hooks."""
import hashlib
import html
import json
import re
from datetime import datetime,timedelta,timezone
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses,parsedate_to_datetime
from zoneinfo import ZoneInfo
import frappe

ACCOUNT='sales@example.com'
LEADS=[] # Configure an explicit authorized migration scope locally; no customer IDs shipped.
SOURCE_SENT='Gmail Sent (read-only)'
SOURCE_RECEIVED='Gmail Inbox (read-only)'

def conversation_counts(messages):
    result=dict(sent=0,received=0,sent_replies=0,received_replies=0,without_reply_headers=0)
    for msg in messages:
        is_reply=bool(re.findall(r'<[^<>\s]+@[^<>\s]+>',(msg.get('custom_original_in_reply_to') or '')+' '+(msg.get('custom_original_references') or ''))) or bool(msg.get('in_reply_to'))
        if msg.get('sent_or_received')=='Received':
            result['received']+=1
            if is_reply: result['received_replies']+=1
        elif msg.get('confirmed_sent'):
            result['sent']+=1
            if is_reply: result['sent_replies']+=1
            else: result['without_reply_headers']+=1
    result['total']=result['sent']+result['received']
    return result

def install():
    from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
    create_custom_fields({'Communication':[
        dict(fieldname='custom_history_source',label='History source',fieldtype='Data',read_only=1),
        dict(fieldname='custom_original_in_reply_to',label='Original In-Reply-To header',fieldtype='Long Text',read_only=1),
        dict(fieldname='custom_original_references',label='Original References header',fieldtype='Long Text',read_only=1),
        dict(fieldname='custom_history_key',label='History deduplication key',fieldtype='Data',unique=1,hidden=1,read_only=1)],
        'CRM Lead':[
        dict(fieldname='custom_mail_sync_at',label='Last email sync',fieldtype='Datetime',read_only=1),
        dict(fieldname='custom_mail_sync_scope',label='Email sync scope',fieldtype='Small Text',read_only=1),
        dict(fieldname='custom_mail_sync_result',label='Email sync result',fieldtype='Small Text',read_only=1)]})
    frappe.db.commit()

def validate_provenance(doc,method=None):
    if not frappe.get_meta('Communication').has_field('custom_history_source'): return
    previous=doc.get_doc_before_save()
    for field in ('custom_history_source','custom_history_key','custom_original_in_reply_to','custom_original_references'):
        if (doc.get(field) or '') != ((previous.get(field) if previous else '') or ''):
            frappe.throw('Historical email provenance is managed by the scoped importer.',frappe.PermissionError)

def decode(raw,lead_email,direction,start,end):
    msg=BytesParser(policy=policy.default).parsebytes(raw)
    sender=getaddresses([str(msg.get('From',''))])[0][1].lower() if msg.get('From') else ''
    recipients=[a.lower() for _,a in getaddresses([str(msg.get(h,'')) for h in ('To','Cc','Bcc') if str(msg.get(h,'')).strip()])]
    if direction=='Received' and sender!=lead_email: return None
    if direction=='Sent' and lead_email not in recipients: return None
    mid=str(msg.get('Message-ID','')).strip()
    if not mid: return None
    try:
        date=parsedate_to_datetime(str(msg.get('Date','')))
        if not date.tzinfo: return None
        if not start<=date<end: return None
    except (TypeError,ValueError,OverflowError): return None
    body=msg.get_body(preferencelist=('html','plain'))
    if body:
        content=body.get_content()
        if body.get_content_type()=='text/plain': content='<pre>'+html.escape(content)+'</pre>'
    else:
        content='<p>No text body available.</p>'
    from bs4 import BeautifulSoup
    from frappe.utils import sanitize_html
    soup=BeautifulSoup(sanitize_html(content),'html.parser')
    # Do not fetch remote pixels, embedded frames, CSS, or active content on opening history.
    for tag in soup(['img','iframe','script','style','link','object','embed']): tag.decompose()
    for tag in soup.find_all(True):
        tag.attrs.pop('style',None)
    return dict(message_id=mid,sender=sender,recipients=', '.join(a for _,a in getaddresses([str(msg.get('To',''))])),
        cc=str(msg.get('Cc','')),bcc=str(msg.get('Bcc','')),subject=str(msg.get('Subject','(no subject)')),
        content=str(soup),communication_date=date.astimezone(ZoneInfo(frappe.utils.get_system_timezone())).replace(tzinfo=None),
        custom_original_in_reply_to=str(msg.get('In-Reply-To','')),custom_original_references=str(msg.get('References','')),sent_or_received=direction)

def store(parsed,lead):
    key=hashlib.sha256((ACCOUNT+'\n'+lead+'\n'+parsed['message_id']).encode()).hexdigest()
    existing=frappe.db.get_value('Communication',{'custom_history_key':key},'name') or frappe.db.get_value('Communication',{'reference_doctype':'CRM Lead','reference_name':lead,'message_id':parsed['message_id']},'name')
    parent_ids=re.findall(r'<[^<>\s]+@[^<>\s]+>',parsed.get('custom_original_in_reply_to',''))
    parsed['in_reply_to']=frappe.db.get_value('Communication',{'reference_doctype':'CRM Lead','reference_name':lead,'message_id':parent_ids[-1]},'name') if parent_ids else None
    if existing:
        if frappe.db.get_value('Communication',existing,'custom_history_source') in (SOURCE_SENT,SOURCE_RECEIVED):
            frappe.db.set_value('Communication',existing,{k:parsed.get(k) for k in ('custom_original_in_reply_to','custom_original_references','in_reply_to')},update_modified=False)
        return False
    source=SOURCE_SENT if parsed['sent_or_received']=='Sent' else SOURCE_RECEIVED
    doc=frappe.get_doc(dict(doctype='Communication',name='history-'+key[:48],
        communication_type='Communication',communication_medium='Email',status='Linked',email_status='Open',
        reference_doctype='CRM Lead',reference_name=lead,email_account=ACCOUNT,
        custom_history_source=source,custom_history_key=key,
        owner='Administrator',modified_by='Administrator',creation=parsed['communication_date'],modified=frappe.utils.now_datetime(),**parsed))
    # Controlled historical migration deliberately bypasses event dispatch. Native
    # insert/receive hooks can send notifications or trigger automations. Never call
    # receive(), send_email(), sendmail(), or schedule jobs from this importer.
    doc.db_insert()
    return True

def sync(since='2026-12-17',until='2026-12-24',preview=True,selected_leads=None):
    frappe.only_for('System Manager')
    preview=str(preview).lower() not in ('false','0')
    zone=ZoneInfo('Asia/Kolkata')
    start=datetime.fromisoformat(since).replace(tzinfo=zone); end=datetime.fromisoformat(until).replace(tzinfo=zone)
    if end<=start or (end-start).days>8: raise ValueError('Scope must be at most eight days')
    account=frappe.get_doc('Email Account',ACCOUNT)
    if account.email_id.lower()!=ACCOUNT or account.email_server!='imap.gmail.com' or not account.use_ssl or not account.use_imap:
        raise ValueError('Expected the configured sales Gmail IMAP account with TLS')
    server=account.get_incoming_server(in_receive=True)
    client=server.imap
    leads=selected_leads or LEADS
    if not set(leads).issubset(LEADS): raise ValueError('Lead outside the authorized five-lead scope')
    report={'since_ist':since,'until_ist_exclusive':until,'preview':preview,'lead_count':len(leads),'results':[]}
    queue_before=frappe.db.count('Email Queue')
    try:
        status,listed=client.list()
        if status!='OK': raise RuntimeError('Cannot list authorized Gmail folders')
        sent=[]
        for line in listed:
            match=re.match(rb'\(([^)]*)\) "[^"]*" (.+)$',line or b'')
            if match and b'\\Sent' in match[1]: sent.append(match[2])
        if len(sent)!=1: raise RuntimeError('Exactly one Gmail Sent folder with the Sent special-use flag is required')
        # Broad date search by one day to account for server INTERNALDATE zones;
        # each fetched message is then bounded by its actual RFC Date in IST.
        search_start=(start-timedelta(days=1)).strftime('%d-%b-%Y')
        search_end=(end+timedelta(days=1)).strftime('%d-%b-%Y')
        for lead in leads:
            doc=frappe.get_doc('CRM Lead',lead); email=(doc.email or '').strip().lower()
            if not re.fullmatch(r'[A-Za-z0-9.!#$%&*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+',email): raise ValueError('Invalid scoped lead email')
            for folder,direction in [('INBOX','Received'),(sent[0],'Sent')]:
                status,_=client.select(folder,readonly=True)
                if status!='OK': raise RuntimeError('A required Gmail folder is unavailable')
                query=['SINCE',search_start,'BEFORE',search_end]
                query+=['FROM','"'+email+'"'] if direction=='Received' else ['OR','OR','TO','"'+email+'"','CC','"'+email+'"','BCC','"'+email+'"']
                status,found=client.uid('SEARCH',None,*query)
                if status!='OK': raise RuntimeError('Scoped Gmail search failed')
                uids=found[0].split() if found and found[0] else []
                if len(uids)>100: raise RuntimeError('More than 100 matching messages for one lead/folder; narrow the date range')
                row=dict(lead=lead,direction=direction,matched=len(uids),imported=0,duplicates=0,skipped=0,skip_reasons={},message_sizes=[])
                if not preview:
                    for uid in uids:
                        status,metadata=client.uid('FETCH',uid,'(RFC822.SIZE)')
                        sizes=re.findall(rb'RFC822.SIZE (\d+)',b' '.join(x for x in metadata if isinstance(x,bytes)))
                        row['message_sizes'].append(int(sizes[0]) if sizes else None)
                        if status!='OK' or not sizes or int(sizes[0])>2*1024*1024:
                            row['skipped']+=1
                            reason='oversized' if sizes and int(sizes[0])>2*1024*1024 else 'size unavailable'
                            row['skip_reasons'][reason]=row['skip_reasons'].get(reason,0)+1
                            continue
                        status,data=client.uid('FETCH',uid,'(BODY.PEEK[])')
                        parts=[v[1] for v in data if isinstance(v,tuple)]
                        if status!='OK' or len(parts)!=1: raise RuntimeError('Could not read a selected message safely')
                        parsed=decode(parts[0],email,direction,start,end)
                        if not parsed:
                            row['skipped']+=1
                            row['skip_reasons']['address/direction/date/message-id validation']=row['skip_reasons'].get('address/direction/date/message-id validation',0)+1
                            headers=BytesParser(policy=policy.default).parsebytes(parts[0],headersonly=True)
                            row.setdefault('validation_details',[]).append(dict(date=str(headers.get('Date','')),message_id_present=bool(headers.get('Message-ID')),
                                sender_matches=any(a.lower()==email for _,a in getaddresses([str(headers.get('From',''))])),
                                recipient_matches=any(a.lower()==email for _,a in getaddresses([str(headers.get(h,'')) for h in ('To','Cc','Bcc') if str(headers.get(h,'')).strip()])),
                                target_in_raw_recipient_headers=any(email in str(headers.get(h,'')).lower() for h in ('To','Cc','Bcc')),
                                parsed_recipient_count=len(getaddresses([str(headers.get(h,'')) for h in ('To','Cc','Bcc') if str(headers.get(h,'')).strip()])),
                                header_defects=[type(d).__name__ for d in headers.defects]))
                            continue
                        row['imported' if store(parsed,lead) else 'duplicates']+=1
                report['results'].append(row)
        if not preview:
            for lead in leads:
                rows=[r for r in report['results'] if r['lead']==lead]
                summary='; '.join(f"{r['direction']}: {r['imported']} imported, {r['duplicates']} already linked, {r['skipped']} skipped" for r in rows)
                frappe.db.set_value('CRM Lead',lead,dict(custom_mail_sync_at=frappe.utils.now_datetime(),
                    custom_mail_sync_scope=f'Inbox + Sent only; {since} to {until} exclusive, Asia/Kolkata; not lifetime history',
                    custom_mail_sync_result=summary),update_modified=False)
            from softtrix_calendly.action_dashboard import refresh_all
            refresh_all()
            assert frappe.db.count('Email Queue')==queue_before
            frappe.db.commit()
    except Exception:
        frappe.db.rollback()
        raise
    finally:
        try: client.logout()
        except Exception: pass
    return report

@frappe.whitelist()
def get_history(lead):
    frappe.has_permission('CRM Lead','read',lead,throw=True)
    doc=frappe.get_doc('CRM Lead',lead)
    messages=frappe.get_all('Communication',filters={'reference_doctype':'CRM Lead','reference_name':lead,
        'communication_type':'Communication','communication_medium':'Email'},fields=['name','subject','content','sent_or_received','communication_date','custom_history_source','custom_original_in_reply_to','custom_original_references','in_reply_to'],order_by='communication_date desc',limit=100)
    for msg in messages:
        msg['confirmed_sent']=msg.custom_history_source in (SOURCE_SENT,'Booking automation (SMTP accepted)') or bool(frappe.db.exists('Email Queue',{'communication':msg.name,'status':'Sent'}))
        msg['reply_evidence']=bool(re.findall(r'<[^<>\s]+@[^<>\s]+>',(msg.custom_original_in_reply_to or '')+' '+(msg.custom_original_references or ''))) or bool(msg.in_reply_to)
    counts=conversation_counts(messages)
    from softtrix_calendly.action_dashboard import refresh
    refresh(lead)
    summary=frappe.db.get_value('CRM Lead',lead,['custom_email_state','custom_recorded_sent','custom_recorded_received','custom_last_contact','custom_contact_evidence','custom_contact_summary'],as_dict=True)
    return dict(lead=lead,messages=messages,last_sync=doc.get('custom_mail_sync_at'),scope=doc.get('custom_mail_sync_scope'),
        result=doc.get('custom_mail_sync_result'),counts=counts,summary=summary,can_sync=lead in LEADS and 'System Manager' in frappe.get_roles())

@frappe.whitelist(methods=['POST'])
def sync_lead(lead):
    frappe.only_for('System Manager')
    frappe.has_permission('CRM Lead','read',lead,throw=True)
    if lead not in LEADS: return {'ok':False,'message':'This lead is outside the currently authorized five-lead sync scope.'}
    lock=frappe.cache.lock('softtrix-scoped-mail-sync',timeout=120)
    if not lock.acquire(blocking=False): return {'ok':False,'message':'An email sync is already running. Please wait.'}
    try:
        today=datetime.now(ZoneInfo('Asia/Kolkata')).date()
        report=sync(since=(today-timedelta(days=6)).isoformat(),until=(today+timedelta(days=1)).isoformat(),preview=False,selected_leads=[lead])
        rows=report['results']
        return {'ok':True,'message':f"Sync finished: {sum(r['imported'] for r in rows)} imported, {sum(r['duplicates'] for r in rows)} already linked, {sum(r['skipped'] for r in rows)} skipped. Inbox + Sent, last 7 IST calendar days only."}
    except Exception:
        frappe.db.rollback()
        return {'ok':False,'message':'Sync failed. No partial import was committed. Check the Gmail connection, required folders, and authorized scope; no email was sent.'}
    finally:
        lock.release()

def checks():
    from unittest.mock import patch
    from datetime import datetime
    start=datetime(2026,12,17,tzinfo=timezone.utc); end=datetime(2026,12,24,tzinfo=timezone.utc)
    raw=b'From: prospect@example.invalid\r\nTo: sales@example.com\r\nDate: Mon, 21 Dec 2026 10:00:00 +0000\r\nMessage-ID: <fixture-history@example.invalid>\r\nSubject: Fixture\r\nContent-Type: text/html; charset=utf-8\r\n\r\n<p>Exact body &amp; reply</p><script>bad()</script><img src="https://example.invalid/pixel">'
    p=decode(raw,'prospect@example.invalid','Received',start,end)
    assert p and 'Exact body' in p['content'] and '<img' not in p['content'] and '<script' not in p['content']
    assert decode(raw,'unrelated@example.invalid','Received',start,end) is None
    assert decode(raw,'prospect@example.invalid','Sent',start,end) is None
    sent_raw=raw.replace(b'From: prospect@example.invalid',b'From: sales@example.com').replace(b'To: sales@example.com',b'To: prospect@example.invalid')
    assert decode(sent_raw,'prospect@example.invalid','Sent',start,end)
    counts=conversation_counts([dict(sent_or_received='Sent',confirmed_sent=True),
        dict(sent_or_received='Sent',confirmed_sent=True,custom_original_in_reply_to='<parent@example.invalid>'),
        dict(sent_or_received='Received',custom_original_references='<parent@example.invalid>'),
        dict(sent_or_received='Sent',confirmed_sent=False,custom_original_in_reply_to='<parent@example.invalid>')])
    assert counts==dict(sent=2,received=1,sent_replies=1,received_replies=1,without_reply_headers=1,total=3)
    assert decode(raw,'prospect@example.invalid','Received',end,end+timedelta(days=1)) is None
    before=frappe.db.count('Communication'); queue=frappe.db.count('Email Queue')
    try:
        with patch('frappe.sendmail',side_effect=AssertionError('Email sending forbidden')):
            assert store(p,LEADS[0]); assert not store(p,LEADS[0])
            assert frappe.db.count('Communication')==before+1
            assert frappe.db.count('Email Queue')==queue
    finally: frappe.db.rollback()
    print('PASS scoped history: exact address/direction/date, sanitization, Message-ID dedup, no send/queue; records rolled back')

def import_authorized():
    result=sync(preview=False)
    from pathlib import Path
    Path('/workspace/mail-history-result.json').write_text(json.dumps(result,indent=2))
