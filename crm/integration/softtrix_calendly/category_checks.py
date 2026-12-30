import copy as cp
import json
from datetime import timedelta
from unittest.mock import patch
import frappe
from softtrix_calendly import category_templates as c, automation as a

def checks():
    frappe.only_for('System Manager');frappe.db.savepoint('category_fixtures')
    previous=frappe.session.user
    try:
        original=frappe.db.get_value(a.RULE,'First email',['subject','body','enabled','approved'],as_dict=True)
        template=frappe._dict(c.get_template())
        with patch.object(frappe.db,'commit',lambda:None):
            values=dict(first_name='<Agency>',meeting_time='31 Dec 2026, 12:00 PM · Europe/London',join_url='https://meet.google.com/fixture',reschedule_url='https://calendly.com/reschedulings/fixture')
            for answer in ['Lead Generation','White Label SEO Delivery','Both',None,'<script>bad</script>']:
                payload=dict(scheduled_event={'name':c.copy.EVENT},questions_and_answers=[dict(question=c.copy.SUPPORT_QUESTION,answer=answer)])
                before=cp.deepcopy(payload);chosen=c.select(payload);assert chosen
                rendered=c.render(payload,values,'',chosen)
                assert '&lt;Agency&gt;' in rendered['html'] and '<script>' not in rendered['html'] and 'conversion rates' not in rendered['plain']
                assert rendered['plain'].count('Your consultation:')==1 and rendered['html'].count('href="https://meet.google.com/fixture"')==1
                assert payload==before
                if answer=='Both':assert 'lead generation and white label SEO delivery' in rendered['plain']
                if answer is None:assert 'your agency’s requirements' in rendered['plain']
            for event in ['Free Jewellery Store CRO Discovery Call','Free Supplement Store Website Review','Other']:
                assert c.select(dict(scheduled_event={'name':event})) is None
            c.save_template('Fixture edited White Label',template.body);c.install()
            assert c.get_template().subject=='Fixture edited White Label'  # restart/install preserves edits
            assert frappe.db.get_value(a.RULE,'First email',['subject','body','enabled','approved'],as_dict=True)==original
            # The selected copy still uses the same one-per-booking channel.
            c.save_template(template.subject,template.body)
            frappe.db.set_value(a.SETTINGS,'main','paused',0)
            frappe.db.set_value(a.RULE,'First email',dict(enabled=1,approved=1))
            lead=frappe.get_doc(dict(doctype='CRM Lead',first_name='CATEGORY FIXTURE',email='category-fixture@example.invalid',status='New')).insert(ignore_permissions=True)
            payload=dict(scheduled_event=dict(name=c.copy.EVENT,location=dict(join_url='https://meet.google.com/category-fixture')),reschedule_url='https://calendly.com/reschedulings/category-fixture',timezone='Europe/London',questions_and_answers=[dict(question=c.copy.SUPPORT_QUESTION,answer='Both')])
            book=frappe.get_doc(dict(doctype='Calendly Booking',name='category-fixture-booking',lead=lead.name,booking_status='Scheduled',meeting_name=c.copy.EVENT,start_time=(a.now()+timedelta(days=1)).isoformat(),details_json=json.dumps(payload),invitee_uri='https://api.calendly.com/scheduled_events/category-fixture/invitees/category-fixture')).insert(ignore_permissions=True)
            a.on_booking(book.name,True);a.on_booking(book.name,True)
            assert frappe.db.count(a.JOB,dict(booking=book.name,rule='First email'))==1
            captured=[];real_get=frappe.get_all
            def scoped_get(kind,*args,**kw):
                if kind==a.JOB and (kw.get('filters') or {}).get('state')=='Pending':kw['filters']=dict(kw['filters'],lead=lead.name)
                return real_get(kind,*args,**kw)
            with patch.object(a,'smtp_send',side_effect=lambda message:captured.append(message)),patch.object(frappe,'get_all',side_effect=scoped_get):a.dispatch();a.dispatch()
            assert len(captured)==1 and str(captured[0]['Subject'])==template.subject
            assert 'lead generation and white label SEO delivery' in captured[0].get_body(preferencelist=('plain',)).get_content()
            frappe.set_user('Guest')
            try:c.save_template('forbidden',template.body)
            except frappe.PermissionError:pass
            else:raise AssertionError('Guest write allowed')
    finally:
        frappe.set_user(previous);frappe.db.rollback(save_point='category_fixtures')
    print('PASS White Label routing/category isolation/exact support mapping/neutral fallback/escaping/one details block/persisted edits/default unchanged/Guest denied; no SMTP or customer writes')
