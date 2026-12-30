"""Provider is mocked; all CRM fixture data and configuration changes roll back."""
import json
from unittest.mock import patch
import frappe
from softtrix_calendly import connection
from softtrix_calendly.core import identity

def run():
    original=frappe.session.user;before=frappe.db.count('CRM Lead');queue_before=frappe.db.count('Email Queue')
    user={'uri':'https://api.calendly.com/users/fixture-user','current_organization':'https://api.calendly.com/organizations/fixture-org','name':'Fixture host'}
    uuid='aaaaaaaa-1111-2222-3333-bbbbbbbbbbbb';event_uri='https://api.calendly.com/scheduled_events/'+uuid
    uri=event_uri+'/invitees/cccccccc-1111-2222-3333-dddddddddddd';email='calendar-api-fixture@example.invalid'
    answers=[dict(question='Any new White-label SEO question?\nExact wording',answer='Complete multiline\nAnswer & original typo',position=0),dict(question='Your agency website URL',answer='www.example.invalid',position=1)]
    event={'uri':event_uri,'name':'Free White Label SEO Consultation for Agencies','start_time':'2026-12-25T13:00:00Z','end_time':'2026-12-25T13:30:00Z','event_memberships':[{'user':user['uri']}]}
    invitee={'uri':uri,'email':email,'name':'API FIXTURE ONLY','status':'active','created_at':'2026-12-24T09:16:00Z','timezone':'Asia/Kolkata','questions_and_answers':answers,'tracking':{'utm_campaign':'white_label_seo','utm_source':'meta'}}
    subscriptions=[];writes=[]
    class Response:
        status_code=200
        def __init__(self,data):self.data=data
        def json(self):return self.data
    def remote(method,url,**kwargs):
        path=url.removeprefix('https://api.calendly.com')
        if path=='/users/me':return Response({'resource':user})
        if path=='/scheduled_events':return Response({'collection':[event]})
        if path=='/scheduled_events/'+uuid:return Response({'resource':event})
        if path=='/scheduled_events/'+uuid+'/invitees':return Response({'collection':[invitee],'pagination':{}})
        if url==uri:return Response({'resource':invitee})
        if path=='/webhook_subscriptions' and method=='GET':return Response({'collection':subscriptions})
        if path=='/webhook_subscriptions' and method=='POST':
            assert kwargs['json']['scope']=='user' and set(kwargs['json']['events'])==connection.EVENTS
            writes.append('subscription')
            resource=dict(uri='https://api.calendly.com/webhook_subscriptions/fixture',callback_url=kwargs['json']['url'],state='active',scope='user',user=user['uri'],events=sorted(connection.EVENTS))
            subscriptions.append(resource);return Response({'resource':resource})
        raise AssertionError('Unexpected provider operation')
    def save(key,value):frappe.conf[key]=value
    target=dict(event_uuid=uuid,email=email)
    try:
        frappe.set_user('Administrator')
        with patch.dict(frappe.conf,{'calendly_signing_key':'fixture-signing-key','calendly_callback_url':'https://crm.example.invalid/webhooks/calendly','calendly_subscription':{},'calendly_pending_backfill':[target]}),patch('requests.request',side_effect=remote),patch.object(connection,'update_site_config',side_effect=save),patch.object(frappe.db,'commit'):
            result=connection.activate('fixture-not-a-credential',frappe.conf.calendly_callback_url)
            assert result['ok'] and len(writes)==1
            booking=frappe.get_doc('Calendly Booking',identity(uri));lead=booking.lead
            assert json.loads(booking.details_json)['questions_and_answers']==answers
            assert frappe.db.get_value('CRM Lead',lead,'custom_business_segment')=='White Label'
            assert '24 Dec 2026' in __import__('softtrix_calendly.arrival',fromlist=['get_arrival']).get_arrival(lead)['display']
            assert frappe.db.count('Calendly Delivery',{'booking':booking.name,'ingestion_source':'API backfill'})==1
            assert frappe.db.count('Calendly Delivery',{'booking':booking.name,'ingestion_source':'Webhook'})==0
            frappe.conf.calendly_pending_backfill=[target]
            assert connection.activate('fixture-not-a-credential',frappe.conf.calendly_callback_url)['ok']
            assert len(writes)==1 and frappe.db.count('CRM Lead')==before+1
            from softtrix_calendly.api import process
            payload=dict(invitee,event=event_uri,scheduled_event=event)
            process(dict(event='invitee.created',payload=payload))
            assert frappe.db.count('Calendly Delivery',{'booking':booking.name,'ingestion_source':'Webhook'})==1
            event['event_memberships']=[{'user':'https://api.calendly.com/users/different-host'}]
            frappe.conf.calendly_pending_backfill=[target]
            assert not connection.activate('fixture-not-a-credential',frappe.conf.calendly_callback_url)['ok'] and len(writes)==1
        frappe.set_user('Guest')
        try:connection.activate('fixture-not-a-credential','https://crm.example.invalid/webhooks/calendly')
        except frappe.PermissionError:pass
        else:raise AssertionError('Guest connection allowed')
    finally:frappe.db.rollback();frappe.set_user(original)
    assert frappe.db.count('CRM Lead')==before and frappe.db.count('Email Queue')==queue_before
    print('PASS all event types, exact verified API backfill, Q&A/date/source preservation, separate webhook provenance, duplicate subscription/lead prevention, wrong-host and Guest denial; no real provider/email calls and all fixtures rolled back')
