"""Transactional fixtures. SMTP and commits intercepted; never sends real mail."""
from datetime import datetime, timezone, timedelta
import json
from unittest.mock import patch
import frappe
from softtrix_calendly import automation as a, automation_core as c

def pure_checks():
    instant=datetime(2026,12,24,12,tzinfo=timezone.utc)
    assert c.due_at('2026-12-24T14:00:00Z',120,instant)[0] is None
    assert c.due_at('2026-12-24T14:00:01Z',120,instant)[0]>instant
    assert c.instant('2026-12-24 12:00:00') is None
    for value in ['javascript:alert(1)','http://example.invalid','https://user:pass@example.invalid','https://example.invalid/a\nb']:
        assert not c.safe_url(value)
    book=dict(start_time='2026-12-25T13:00:00Z',payload=dict(timezone='Australia/Sydney',reschedule_url='https://calendly.com/reschedulings/fixture',scheduled_event={'location':{'join_url':'https://meet.google.com/fixture'}}))
    values=c.context(dict(first_name='A < B'),book)
    assert values['time_before']=='2 hours' and values['hours_before']=='2'
    assert c.context({},book,1)['time_before']=='1 hour'
    assert c.context({},book,1.5)['time_before']=='1 hour 30 minutes'
    assert c.context({},book,0.5)['time_before']=='30 minutes'
    assert '26 Dec 2026' in values['meeting_time'] and 'Australia/Sydney' in values['meeting_time']
    result=c.render(dict(subject=c.SUBJECT,body=c.BODY,kind='Welcome'),values)
    assert not result['missing'] and 'A &lt; B' in result['html'] and c.BODY.replace('{{first_name}}','A < B') in result['plain']
    assert 'href="https://meet.google.com/fixture"' in result['html'] and 'href="https://calendly.com/reschedulings/fixture"' in result['html']
    values['join_url']='';assert 'join_url' in c.render(dict(subject=c.SUBJECT,body=c.BODY),values)['missing']
    for subject,body in [('bad\nheader',c.BODY),(c.SUBJECT,'{{unknown}}'),(c.SUBJECT,'{{ first_name')]:
        try:c.validate_template(subject,body)
        except ValueError:pass
        else:raise AssertionError('Invalid template accepted')

def checks():
    pure_checks();previous=frappe.session.user;frappe.set_user('Administrator')
    frappe.db.savepoint('automation_fixtures')
    captured=[]
    try:
        with patch.object(frappe.db,'commit',lambda:None),patch.object(a,'smtp_send',side_effect=lambda msg:captured.append(msg)):
            frappe.db.set_value(a.SETTINGS,'main','paused',0)
            for rule in frappe.get_all(a.RULE,pluck='name'):frappe.db.set_value(a.RULE,rule,dict(enabled=1,approved=1))
            lead=frappe.get_doc(dict(doctype='CRM Lead',first_name='AUTOMATION FIXTURE',email='automation-fixture@example.invalid',status='New')).insert(ignore_permissions=True)
            start=(a.now()+timedelta(hours=4)).isoformat()
            payload=dict(timezone='Australia/Sydney',reschedule_url='https://calendly.com/reschedulings/fixture',scheduled_event=dict(location={'join_url':'https://meet.google.com/fixture'}))
            book=frappe.get_doc(dict(doctype='Calendly Booking',name='automation-fixture-booking',invitee_uri='https://api.calendly.com/scheduled_events/fixture/invitees/fixture',event_uri='https://api.calendly.com/scheduled_events/fixture',lead=lead.name,booking_status='Scheduled',start_time=start,meeting_name='FIXTURE',details_json=json.dumps(payload))).insert(ignore_permissions=True)
            a.on_booking(book.name,True);a.on_booking(book.name,True)
            assert frappe.db.count(a.JOB,dict(lead=lead.name))==3
            a.dispatch();assert len(captured)==1 and captured[0]['To']==lead.email and captured[0]['Subject']==c.SUBJECT
            sent=frappe.get_doc(a.JOB,frappe.db.get_value(a.JOB,dict(lead=lead.name,rule='First email')))
            assert sent.state=='Sent' and sent.communication
            assert frappe.db.get_value('Communication',sent.communication,'custom_history_source')==a.SOURCE
            a.dispatch();assert len(captured)==1
            assert a.record_sent(sent,captured[0],dict(subject=c.SUBJECT,html='fixture'))==sent.communication
            # Reschedule terminal old booking cancels its pending reminders; no new welcome.
            frappe.db.set_value('Calendly Booking',book.name,'booking_status','Rescheduled')
            a.on_booking(book.name,False)
            assert not frappe.db.count(a.JOB,dict(lead=lead.name,state='Pending'))
            second=frappe.copy_doc(book);second.name='automation-fixture-booking-2';second.invitee_uri+='-2';second.booking_status='Scheduled';second.insert(ignore_permissions=True)
            a.on_booking(second.name,False)
            assert frappe.db.count(a.JOB,dict(lead=lead.name,rule='First email'))==2
            assert frappe.db.count(a.JOB,dict(booking=second.name,state='Pending'))==3
            a.set_pause(1);assert not frappe.db.count(a.JOB,dict(lead=lead.name,state='Pending'))
            a.dispatch();assert len(captured)==1
            a.set_pause(0);a.on_booking(second.name,False);assert not frappe.db.count(a.JOB,dict(lead=lead.name,state='Pending'))
            # API backfill and a disabled channel never enroll existing bookings.
            third=frappe.copy_doc(second);third.name='automation-fixture-booking-3';third.invitee_uri+='-3';third.insert(ignore_permissions=True)
            a.on_booking(third.name,True,source='API backfill');assert not frappe.db.count(a.JOB,dict(booking=third.name))
            # Missing actual URL blocks welcome before SMTP, with visible reason.
            third.details_json='{}';third.save(ignore_permissions=True)
            # Welcome identity is per lead, so use a different fixture lead for the missing-link check.
            other=frappe.copy_doc(lead);other.name=None;other.email='automation-fixture-other@example.invalid';other.insert(ignore_permissions=True)
            # A bot notification never becomes a reply parent. A genuine prospect
            # message must contain the actual unique booking reschedule URL.
            parent=frappe.get_doc(dict(doctype='Communication',name='automation-fixture-parent',communication_type='Communication',communication_medium='Email',
                reference_doctype='CRM Lead',reference_name=other.name,sent_or_received='Received',sender='no-reply@calendly.com',recipients=a.SENDER,
                subject='Existing exact consultation thread',message_id='<automation-parent@example.invalid>',content=payload['reschedule_url'],communication_date=frappe.utils.now_datetime()))
            parent.db_insert()
            data=dict(event_uri=book.event_uri,payload=payload,start_time=book.start_time)
            assert a.thread(other,data) is None
            frappe.db.set_value('Communication',parent.name,'sender',other.email)
            result=a.build(frappe.get_doc(a.RULE,'First email').as_dict(),other,data,'')
            assert result['parent'].name==parent.name and result['subject']=='Re: Existing exact consultation thread'
            assert result['thread_mode'].startswith('Reply in verified')
            third.lead=other.name;third.save(ignore_permissions=True);a.on_booking(third.name,True);a.dispatch()
            assert frappe.db.exists(a.JOB,dict(lead=other.name,state='Blocked')) and len(captured)==1
            frappe.set_user('Guest')
            for call in [a.get_state,lambda:a.set_pause(0),lambda:a.preview('First email',lead.name,book.name)]:
                try:call()
                except frappe.PermissionError:pass
                else:raise AssertionError('Guest access allowed')
    finally:
        frappe.set_user('Administrator');frappe.db.rollback(save_point='automation_fixtures');frappe.set_user(previous)
    print('PASS automation: exact copy, timezone, headers/variables, missing links blocked, idempotence, SMTP mock, Communication dedup, reschedule/cancel, STOP/resume, no backfill enrollment, Guest denied; no real email sent')
