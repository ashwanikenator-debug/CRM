"""Dedicated, opt-in booking email channel. Never processes native Email Queue."""
import hashlib
import json
import re
import smtplib
import ssl
from datetime import datetime, timezone, timedelta
from email.message import EmailMessage
from email.utils import formatdate, getaddresses
from pathlib import Path
import frappe
from softtrix_calendly import automation_core as core

SETTINGS='Softtrix Email Automation'
RULE='Softtrix Email Rule'
JOB='Softtrix Email Job'
SENDER='sales@example.com'
SOURCE='Booking automation (SMTP accepted)'

def now():return datetime.now(timezone.utc)
def field(name,kind='Data',**kw):return dict(fieldname=name,label=name.replace('_',' ').title(),fieldtype=kind,**kw)

def checkpoint():
    """Nonsecret operational summary for deployment verification."""
    frappe.only_for('System Manager')
    result=dict(global_paused=bool(frappe.db.get_value(SETTINGS,'main','paused')),
        enabled_rules=frappe.db.count(RULE,dict(enabled=1)),approved_rules=frappe.db.count(RULE,dict(approved=1)),
        jobs=frappe.db.count(JOB),leads=frappe.db.count('CRM Lead'),bookings=frappe.db.count('Calendly Booking'),
        general_mail_muted=bool(frappe.conf.get('mute_emails')),native_scheduler_paused=bool(frappe.conf.get('pause_scheduler')))
    booking=frappe.db.get_value('Calendly Booking',dict(lead='CRM-LEAD-FIXTURE'))
    if booking:
        lead,book=values('CRM-LEAD-FIXTURE',booking)
        rendered=build(frappe.get_doc(RULE,'First email').as_dict(),lead,book,frappe.db.get_value(SETTINGS,'main','signature_html') or '')
        result.update(Example_preview_missing=rendered['missing'],Example_thread_mode=rendered['thread_mode'],signature_warning=bool(rendered['warning']))
    return result

def install():
    definitions={SETTINGS:[field('paused','Check',default=1),field('signature_html','Long Text')],
        RULE:[field('kind','Select',options='Welcome\nReminder'),field('subject','Small Text'),field('body','Long Text'),field('minutes_before','Int'),field('enabled','Check'),field('approved','Check')],
        JOB:[field('lead','Link',options='CRM Lead'),field('booking','Link',options='Calendly Booking'),field('rule','Link',options=RULE),field('state'),field('due_at'),field('reason','Small Text'),field('message_id'),field('communication','Link',options='Communication'),field('sent_at'),field('attempt_at')]}
    for name,fields in definitions.items():
        if not frappe.db.exists('DocType',name):
            frappe.get_doc(dict(doctype='DocType',name=name,module='Softtrix Calendly',custom=1,autoname='prompt',fields=fields,
                permissions=[dict(role='System Manager',read=1,write=1,create=1,report=1)])).insert(ignore_permissions=True)
    if not frappe.db.exists(SETTINGS,'main'):
        signature=(Path(__file__).parent/'templates'/'signature-gary.html').read_text(encoding='utf-8')
        frappe.get_doc(dict(doctype=SETTINGS,name='main',paused=1,signature_html=signature)).insert(ignore_permissions=True)
    for name,kind,minutes in [('First email','Welcome',0),('2h reminder','Reminder',120),('1h reminder','Reminder',60)]:
        if not frappe.db.exists(RULE,name):
            frappe.get_doc(dict(doctype=RULE,name=name,kind=kind,minutes_before=minutes,enabled=0,approved=0,
                subject=core.SUBJECT if kind=='Welcome' else 'Your Softtrix consultation: {{meeting_time}}',
                body=core.BODY if kind=='Welcome' else core.REMINDER)).insert(ignore_permissions=True)
        elif kind=='Reminder':
            existing=frappe.get_doc(RULE,name)
            old=core.REMINDER.replace('{{time_before}}','{{hours_before}} hour(s)')
            if not existing.approved and existing.body==old:
                frappe.db.set_value(RULE,name,'body',core.REMINDER)
    from softtrix_calendly.category_templates import install as install_categories
    install_categories()
    frappe.db.commit()

def values(lead,booking):
    lead=frappe.get_doc('CRM Lead',lead)
    book=frappe.get_doc('Calendly Booking',booking) if booking else None
    if book and book.lead!=lead.name:frappe.throw('Booking does not belong to this lead.')
    data=book.as_dict() if book else {}
    data['payload']=json.loads(data.get('details_json') or '{}')
    return lead,data

def thread(lead,booking):
    """Only use an actual prospect email explicitly associated with this booking.

    A subject mentioning a consultation is insufficient evidence of booking identity.
    The exact invitee reschedule URL or event UUID must occur in a genuine message.
    """
    address=(lead.email or '').strip().lower()
    event=(booking.get('event_uri') or '').rsplit('/',1)[-1]
    url=(booking.get('payload') or {}).get('reschedule_url')
    rows=frappe.get_all('Communication',filters=dict(reference_doctype='CRM Lead',reference_name=lead.name,communication_medium='Email'),
        fields=['name','subject','sender','recipients','sent_or_received','message_id','content','custom_original_references','custom_history_source'],order_by='communication_date desc',limit=100)
    for row in rows:
        received=row.sent_or_received=='Received' and address in [a.lower() for _,a in getaddresses([row.sender or ''])]
        sent=row.sent_or_received=='Sent' and address in [a.lower() for _,a in getaddresses([row.recipients or ''])] and (row.custom_history_source in ('Gmail Sent (read-only)',SOURCE) or frappe.db.exists('Email Queue',dict(communication=row.name,status='Sent')))
        related=(url and url in (row.content or '')) or (len(event)>20 and event in (row.content or ''))
        if (received or sent) and related and re.fullmatch(r'<[^<>\s]+@[^<>\s]+>',row.message_id or ''):
            return row
    return None

def build(rule,lead,booking,signature):
    signature=clean_signature(signature)
    from softtrix_calendly import category_templates
    values=core.context(lead.as_dict(),booking,rule.get('minutes_before',120)/60)
    values['category']=lead.get('custom_business_segment')
    template=category_templates.select(booking.get('payload') or {},values['category']) if rule.get('kind')=='Welcome' else None
    result=category_templates.render(booking.get('payload') or {},values,signature,template) if template else core.render(rule,values,signature)
    parent=thread(lead,booking)
    result.update(thread_mode='Reply in verified prospect booking thread' if parent else 'New booking-linked conversation (no reliable prospect thread found)',parent=parent)
    if parent:
        subject=parent.subject or '(no subject)'
        result['subject']=subject if re.match(r'^\s*re\s*:',subject,re.I) else 'Re: '+subject
    if '\n' in result['subject'] or '\r' in result['subject']:frappe.throw('Invalid email subject.')
    return result

def clean_signature(signature):
    """Use local approved photo; replace remote decorative icons with text."""
    from bs4 import BeautifulSoup
    original=BeautifulSoup((Path(__file__).parent/'templates/signature-gary.html').read_text(encoding='utf-8'),'html.parser')
    photo=next((img.get('src') for img in original.find_all('img') if (img.get('src') or '').startswith('data:image/jpeg;base64,')),None)
    soup=BeautifulSoup(signature or '','html.parser');restored=False
    icons=['☎','✉','🌐','📅','▶'];index=0
    for img in soup.find_all('img'):
        src=img.get('src') or ''
        if src.startswith('https://fonts.gstatic.com/'):
            img.replace_with(img.get('alt') or icons[min(index,4)]);index+=1
        elif not src and photo:
            img['src']=photo;img['alt']='Gary';restored=True
        elif src.startswith('data:image/'):restored=True
        else:img.replace_with(img.get('alt') or '')
    if photo and not restored:
        img=soup.new_tag('img',src=photo,alt='Gary',width='100');soup.append(img)
    return str(soup)

@frappe.whitelist()
def get_state():
    frappe.only_for('System Manager')
    settings=frappe.get_doc(SETTINGS,'main')
    bookings=frappe.get_all('Calendly Booking',fields=['name','lead','meeting_name','booking_status'],order_by='creation desc',limit=100)
    for booking in bookings:
        person,data=values(booking.lead,booking.name)
        info=core.context(person.as_dict(),data)
        booking['display_label']=' '.join(filter(None,[person.first_name,person.last_name]))+' · '+(booking.meeting_name or 'Booking')+' · '+(info['meeting_time'] or 'Meeting time unavailable')
    return dict(paused=bool(settings.paused),sender=SENDER,signature_html=settings.signature_html,
        category_template=frappe.db.get_value('Softtrix Booking Template','White Label',['name','subject','body','active'],as_dict=True) if frappe.db.exists('DocType','Softtrix Booking Template') else None,
        rules=frappe.get_all(RULE,fields=['name','kind','subject','body','minutes_before','enabled','approved'],order_by='creation asc'),
        jobs=frappe.get_all(JOB,fields=['name','lead','booking','rule','state','due_at','reason','sent_at'],order_by='creation desc',limit=50),
        bookings=bookings)

@frappe.whitelist(methods=['POST'])
def preview(rule,lead,booking,subject=None,body=None,minutes_before=None):
    frappe.only_for('System Manager')
    definition=frappe.get_doc(RULE,rule).as_dict()
    for key,value in [('subject',subject),('body',body),('minutes_before',minutes_before)]:
        if value is not None:definition[key]=value
    person,book=values(lead,booking)
    result=build(definition,person,book,frappe.db.get_value(SETTINGS,'main','signature_html') or '')
    result.pop('parent',None)
    return dict(**result,to=person.email,sender=SENDER,preview_only=True)

@frappe.whitelist(methods=['POST'])
def save_rule(rule,subject,body,minutes_before=120,enabled=0,approved=0):
    frappe.only_for('System Manager');core.validate_template(subject,body)
    doc=frappe.get_doc(RULE,rule)
    minutes=int(minutes_before)
    if not 1<=minutes<=10080 and doc.kind=='Reminder':frappe.throw('Reminder timing must be 1–10,080 minutes.')
    enabled=str(enabled).lower() in ('true','1');approved=str(approved).lower() in ('true','1')
    if enabled and not approved:frappe.throw('Review the preview and approve the template before enabling.')
    with frappe.cache().lock('softtrix-email-dispatch',timeout=90,blocking_timeout=25):
        for key,value in dict(subject=subject,body=body,minutes_before=minutes,enabled=int(enabled),approved=int(approved)).items():doc.set(key,value)
        doc.save();cancel_pending('Rule changed; future bookings use the new version',rule)
        frappe.db.commit()
    return get_state()

def cancel_pending(reason,rule=None):
    filters={'state':['in',['Pending','Blocked']]}
    if rule:filters['rule']=rule
    for name in frappe.get_all(JOB,filters=filters,pluck='name'):
        frappe.db.set_value(JOB,name,dict(state='Paused' if not rule else 'Canceled',reason=reason))

@frappe.whitelist(methods=['POST'])
def set_pause(paused=1):
    frappe.only_for('System Manager')
    pause=str(paused).lower() in ('true','1')
    # STOP is committed promptly, even when an SMTP attempt is already in flight.
    frappe.db.set_value(SETTINGS,'main','paused',int(pause));frappe.db.commit()
    if pause:
        cancel_pending('Global STOP: pending work canceled; resuming does not replay it')
        frappe.db.commit()
    return get_state()

@frappe.whitelist(methods=['POST'])
def save_signature(signature_html):
    frappe.only_for('System Manager')
    from frappe.utils import sanitize_html
    if len(signature_html)>300000:frappe.throw('Signature is too large.')
    cleaned=sanitize_html(signature_html)
    frappe.db.set_value(SETTINGS,'main','signature_html',cleaned)
    return {'ok':True}

def on_booking(booking,new_lead=False,source='Webhook'):
    if not frappe.db.exists('DocType',SETTINGS):return
    doc=frappe.get_doc('Calendly Booking',booking)
    for old in frappe.get_all(JOB,filters=dict(lead=doc.lead,state=['in',['Pending','Blocked']]),fields=['name','booking']):
        if frappe.db.get_value('Calendly Booking',old.booking,'booking_status')!='Scheduled':
            frappe.db.set_value(JOB,old.name,dict(state='Canceled',reason='Booking canceled or rescheduled'))
    if source!='Webhook' or frappe.db.get_value(SETTINGS,'main','paused') or doc.booking_status!='Scheduled':return
    if not core.instant(doc.start_time) or core.instant(doc.start_time)<=now():return
    for rule in frappe.get_all(RULE,filters=dict(enabled=1,approved=1),fields=['name','kind','minutes_before']):
        root=doc.name
        if rule.kind=='Welcome':
            from softtrix_calendly.core import identity
            seen=set()
            while root not in seen:
                seen.add(root);old=frappe.db.get_value('Calendly Booking',root,'old_invitee')
                if not old or not frappe.db.exists('Calendly Booking',identity(old)):break
                root=identity(old)
        key=hashlib.sha256((rule.name+'|'+(root if rule.kind=='Welcome' else doc.name)).encode()).hexdigest()
        if frappe.db.exists(JOB,key):continue
        due,reason=(now(),'') if rule.kind=='Welcome' else core.due_at(doc.start_time,rule.minutes_before,now())
        frappe.get_doc(dict(doctype=JOB,name=key,lead=doc.lead,booking=doc.name,rule=rule.name,
            state='Pending' if due else 'Skipped',due_at=due.isoformat() if due else '',reason=reason)).insert(ignore_permissions=True)

def smtp_send(message):
    from softtrix_calendly.members import outgoing_account
    account=outgoing_account()
    if account.email_id.lower()!=SENDER:raise ValueError('Approved sender is not the default outgoing account')
    config=account.sendmail_config();context=ssl.create_default_context()
    if not config.get('use_tls') and not config.get('use_ssl'):raise ValueError('TLS is required')
    client=None
    try:
        if config.get('use_ssl'):client=smtplib.SMTP_SSL(config['server'],int(config.get('port') or 465),timeout=20,context=context)
        else:
            client=smtplib.SMTP(config['server'],int(config.get('port') or 587),timeout=20);client.ehlo();client.starttls(context=context);client.ehlo()
        client.login(config['login'],config['password'])
        if client.send_message(message,from_addr=SENDER,to_addrs=[message['To']]):raise RuntimeError('Recipient refused')
    finally:
        if client:
            try:client.quit()
            except Exception:pass

def record_sent(job,message,rendered):
    existing=frappe.db.get_value('Communication',dict(reference_doctype='CRM Lead',reference_name=job.lead,message_id=job.message_id))
    if existing:return existing
    from softtrix_calendly.mail_history import store
    parsed=dict(message_id=job.message_id,sender=SENDER,recipients=str(message['To']),cc='',bcc='',subject=rendered['subject'],content=rendered['html'],
        communication_date=frappe.utils.now_datetime(),custom_original_in_reply_to=str(message.get('In-Reply-To','')),
        custom_original_references=str(message.get('References','')),sent_or_received='Sent')
    store(parsed,job.lead)
    comm=frappe.db.get_value('Communication',dict(reference_doctype='CRM Lead',reference_name=job.lead,message_id=job.message_id))
    frappe.db.set_value('Communication',comm,'custom_history_source',SOURCE,update_modified=False)
    return comm

def dispatch():
    """Called only by dedicated dispatcher, never native scheduler/Email Queue."""
    if not frappe.db.exists('DocType',SETTINGS):return {'paused':True}
    with frappe.cache().lock('softtrix-email-dispatch',timeout=180,blocking_timeout=1):
        if frappe.db.get_value(SETTINGS,'main','paused'):return {'paused':True}
        # One due item per lease; SMTP has bounded socket timeouts. No batch runway.
        items=frappe.get_all(JOB,filters=dict(state='Pending',due_at=['<=',now().isoformat()]),fields=['name','due_at'],order_by='creation asc',limit=1)
        for item in items:
            due=core.instant(item.due_at)
            if not due or due>now():continue
            job=frappe.get_doc(JOB,item.name);rule=frappe.get_doc(RULE,job.rule)
            if not rule.enabled or not rule.approved:job.state='Canceled';job.reason='Rule disabled'
            elif due<now()-timedelta(minutes=5):job.state='Skipped';job.reason='Missed dispatch window; no catch-up send'
            elif frappe.db.get_value('Calendly Booking',job.booking,'booking_status')!='Scheduled':job.state='Canceled';job.reason='Booking canceled or rescheduled'
            else:
                if rule.name=='1h reminder':
                    parent_name=frappe.db.get_value(JOB,dict(booking=job.booking,rule='2h reminder',state='Sent'))
                    if not parent_name:
                        job.state='Blocked';job.reason='Final reminder requires this booking’s two-hour reminder to be SMTP accepted first';job.save(ignore_permissions=True);frappe.db.commit();continue
                    from softtrix_calendly.booking_reply import check
                    outcome,reason=check(job.lead,frappe.get_doc(JOB,parent_name))
                    if outcome!='No reply':
                        job.state='Skipped' if outcome=='Replied' else 'Blocked';job.reason=reason;job.save(ignore_permissions=True);frappe.db.commit();continue
                lead,booking=values(job.lead,job.booking)
                rendered=build(rule.as_dict(),lead,booking,frappe.db.get_value(SETTINGS,'main','signature_html') or '')
                if rendered['missing']:job.state='Blocked';job.reason='Missing verified booking values: '+', '.join(rendered['missing'])
                elif not lead.email or '\n' in lead.email or '\r' in lead.email:job.state='Blocked';job.reason='Recipient email unavailable'
                else:
                    message=EmailMessage();message['From']=SENDER;message['To']=lead.email;message['Subject']=rendered['subject'];message['Date']=formatdate(localtime=False)
                    job.message_id='<softtrix-'+job.name+'@crm.example.com>';message['Message-ID']=job.message_id
                    parent=rendered['parent']
                    if parent:
                        message['In-Reply-To']=parent.message_id
                        ids=re.findall(r'<[^<>\s]+@[^<>\s]+>',parent.custom_original_references or '')+[parent.message_id]
                        message['References']=' '.join(dict.fromkeys(ids))
                    import base64
                    markup=rendered['html'];photos=re.findall(r'data:image/jpeg;base64,([A-Za-z0-9+/=]+)',markup)
                    for index,photo in enumerate(photos):markup=markup.replace('data:image/jpeg;base64,'+photo,'cid:gary-photo-'+str(index)+'@crm.example.com')
                    message.set_content(rendered['plain']);message.add_alternative(markup,subtype='html')
                    for index,photo in enumerate(photos):message.get_payload()[-1].add_related(base64.b64decode(photo,validate=True),maintype='image',subtype='jpeg',cid='<gary-photo-'+str(index)+'@crm.example.com>')
                    job.state='Sending';job.attempt_at=now().isoformat();job.reason='Attempt recorded; uncertain attempts are never automatically retried'
                    job.save(ignore_permissions=True);frappe.db.commit()
                    # A crash in/after SMTP leaves Sending for manual reconciliation, never requeues.
                    frappe.db.commit()  # New read view sees a STOP committed by another request.
                    if frappe.db.get_value(SETTINGS,'main','paused'):
                        job.state='Paused';job.reason='Global STOP before SMTP; no email sent';job.save(ignore_permissions=True);frappe.db.commit();continue
                    try:smtp_send(message)
                    except Exception:job.state='Failed';job.reason='SMTP acceptance not confirmed. Inspect mailbox before any manual retry.'
                    else:
                        job.state='Sent';job.sent_at=now().isoformat();job.reason='Accepted by SMTP; inbox delivery/read status unknown'
                        job.save(ignore_permissions=True);frappe.db.commit()
                        try:job.communication=record_sent(job,message,rendered)
                        except Exception:job.reason='Accepted by SMTP; timeline linking needs reconciliation. Do not resend.'
            job.save(ignore_permissions=True);frappe.db.commit()
            from softtrix_calendly.action_dashboard import refresh
            refresh(job.lead);frappe.db.commit()
    return {'ok':True}
