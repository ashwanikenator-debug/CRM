from datetime import datetime,timezone,timedelta
from types import SimpleNamespace
from unittest.mock import patch,MagicMock
import json
import frappe
from softtrix_calendly import automation as a, booking_reply as reply

def checks():
    sent=datetime(2026,12,24,10,tzinfo=timezone.utc)
    raw=b'From: prospect@example.invalid\r\nReferences: <reminder@example.invalid>\r\n\r\n'
    meta=b'1 (INTERNALDATE "24-Dec-2026 11:00:00 +0000")'
    assert reply.matches(raw,meta,'prospect@example.invalid',sent,{'<reminder@example.invalid>'})
    assert not reply.matches(raw,meta,'other@example.invalid',sent,{'<reminder@example.invalid>'})
    assert not reply.matches(raw,meta,'prospect@example.invalid',sent,{'<unrelated@example.invalid>'})
    assert not reply.matches(raw,meta,'prospect@example.invalid',sent+timedelta(hours=2),{'<reminder@example.invalid>'})
    frappe.db.savepoint('sequence_checks');previous=frappe.session.user;frappe.set_user('Administrator');sent_messages=[]
    try:
        with patch.object(frappe.db,'commit',lambda:None),patch.object(a,'smtp_send',side_effect=lambda msg:sent_messages.append(msg)):
            frappe.db.set_value(a.SETTINGS,'main','paused',0)
            for rule in frappe.get_all(a.RULE,pluck='name'):frappe.db.set_value(a.RULE,rule,dict(enabled=1,approved=1))
            lead=frappe.get_doc(dict(doctype='CRM Lead',first_name='SEQUENCE FIXTURE',email='sequence@example.invalid',status='New')).insert(ignore_permissions=True)
            book=frappe.get_doc(dict(doctype='Calendly Booking',name='sequence-fixture',lead=lead.name,booking_status='Scheduled',start_time=(a.now()+timedelta(hours=4)).isoformat(),invitee_uri='https://api.calendly.com/scheduled_events/sequence/invitees/sequence',details_json=json.dumps(dict(timezone='Asia/Kolkata',reschedule_url='https://calendly.com/reschedulings/sequence',scheduled_event=dict(location=dict(join_url='https://meet.google.com/sequence')))))).insert(ignore_permissions=True)
            a.on_booking(book.name,False);a.on_booking(book.name,False)
            assert frappe.db.count(a.JOB,dict(booking=book.name))==3
            welcome=frappe.db.get_value(a.JOB,dict(booking=book.name,rule='First email'));frappe.db.set_value(a.JOB,welcome,'state','Paused')
            final=frappe.db.get_value(a.JOB,dict(booking=book.name,rule='1h reminder'))
            frappe.db.set_value(a.JOB,final,dict(due_at=a.now().isoformat(),state='Pending'))
            a.dispatch();assert frappe.db.get_value(a.JOB,final,'state')=='Blocked' and not sent_messages
            parent=frappe.db.get_value(a.JOB,dict(booking=book.name,rule='2h reminder'))
            frappe.db.set_value(a.JOB,parent,dict(state='Sent',sent_at=(a.now()-timedelta(hours=1)).isoformat(),message_id='<reminder@example.invalid>'))
            for outcome,expected in [('Replied','Skipped'),('Unknown','Blocked'),('No reply','Sent')]:
                frappe.db.set_value(a.JOB,final,dict(state='Pending',due_at=a.now().isoformat()))
                with patch.object(reply,'check',return_value=(outcome,'fixture evidence')):a.dispatch()
                assert frappe.db.get_value(a.JOB,final,'state')==expected
            assert len(sent_messages)==1
            a.dispatch();assert len(sent_messages)==1
            # Read-only IMAP: no reply verified, fetch failure fails closed.
            account=MagicMock();account.email_id='sales@example.com';account.email_server='imap.gmail.com';account.use_ssl=account.use_imap=True
            client=account.get_incoming_server.return_value.imap;client.select.return_value=('OK',[]);client.uid.return_value=('OK',[b''])
            real_get=frappe.get_doc
            def get_doc(kind,*args,**kwargs):return account if kind=='Email Account' else real_get(kind,*args,**kwargs)
            with patch.object(frappe,'get_doc',side_effect=get_doc):
                parent_doc=real_get(a.JOB,parent)
                assert reply.check(lead.name,parent_doc)[0]=='No reply'
                assert client.select.call_args.kwargs['readonly'] is True
                client.uid.side_effect=RuntimeError('fixture connection failure')
                assert reply.check(lead.name,parent_doc)[0]=='Unknown'
    finally:
        frappe.db.rollback(save_point='sequence_checks');frappe.set_user(previous)
    print('PASS sequence: repeat contact booking confirmation, duplicate guard, final requires sent 2h parent, reply suppresses, unknown blocks, verified no reply sends mocked once, read-only IMAP, no real email')
