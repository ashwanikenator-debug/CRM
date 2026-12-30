"""One-time provider authorization and exact, verified missing-booking reconciliation."""
import json,re
from datetime import datetime,timezone
import frappe,requests
from frappe.installer import update_site_config
from softtrix_calendly.core import identity

EVENTS={'invitee.created','invitee.canceled'}
def install():
    from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
    create_custom_fields({'Calendly Delivery':[dict(fieldname='ingestion_source',label='Ingestion source',fieldtype='Data',read_only=1)]})
    frappe.db.commit()

def status():
    sub=frappe.conf.get('calendly_subscription') or {}
    has_source=frappe.get_meta('Calendly Delivery').has_field('ingestion_source')
    receipts=frappe.db.count('Calendly Delivery',{'ingestion_source':'Webhook'}) if has_source else 0
    imports=frappe.db.count('Calendly Delivery',{'ingestion_source':'API backfill'}) if has_source else 0
    latest=[]
    if has_source:
        for delivery in frappe.get_all('Calendly Delivery',filters={'ingestion_source':'API backfill'},fields=['booking'],order_by='creation desc',limit_page_length=5):
            booking=frappe.db.get_value('Calendly Booking',delivery.booking,['lead','meeting_name'],as_dict=True)
            if booking and booking.lead:latest.append(dict(lead=booking.lead,event_type=booking.meeting_name))
    return dict(subscription_recorded=bool(sub.get('uri')),state=sub.get('state') or 'Not authorized',callback=frappe.conf.get('calendly_callback_url'),account=sub.get('account_name'),last_verified=sub.get('last_verified_at'),webhook_receipts=receipts,api_backfills=imports,bookings=frappe.db.count('Calendly Booking'),pending_backfills=len(frappe.conf.get('calendly_pending_backfill') or []),latest_imports=latest)

def _request(method,path,headers,**kwargs):
    response=requests.request(method,'https://api.calendly.com'+path,headers=headers,timeout=20,allow_redirects=False,**kwargs)
    if response.status_code not in (200,201):raise ValueError(f'Calendly {method} {path.split("/")[1]} failed (HTTP {response.status_code}). Check users:read, scheduled_events:read and webhooks:write permissions.')
    return response.json()

def _canonical(uri):
    if not isinstance(uri,str) or not re.fullmatch(r'https://api\.calendly\.com/(?:api/v2/)?scheduled_events/[A-Za-z0-9-]+(?:/invitees/[A-Za-z0-9-]+)?',uri):raise ValueError('Unexpected Calendly resource URI; no import performed.')
    return uri.replace('https://api.calendly.com/api/v2/','https://api.calendly.com/')

def _verified_payloads(user,headers):
    result=[]
    for target in frappe.conf.get('calendly_pending_backfill') or []:
        uuid=target.get('event_uuid','')
        if not re.fullmatch(r'[A-Za-z0-9-]{10,64}',uuid) or not target.get('email'):raise ValueError('Invalid verified backfill target.')
        event_uri='https://api.calendly.com/scheduled_events/'+uuid
        event=_request('GET','/scheduled_events/'+uuid,headers)['resource']
        if _canonical(event['uri'])!=event_uri or not any(m.get('user')==user['uri'] for m in event.get('event_memberships',[])):raise ValueError('The verified booking does not belong to this token’s Calendly host. Nothing imported.')
        matched=[];page=None
        for _ in range(5):
            params={'count':100}
            if page:params['page_token']=page
            data=_request('GET','/scheduled_events/'+uuid+'/invitees',headers,params=params)
            matched.extend(p for p in data.get('collection',[]) if (p.get('email') or '').strip().lower()==target['email'].strip().lower())
            page=data.get('pagination',{}).get('next_page_token')
            if not page:break
        if page or len(matched)!=1:raise ValueError('Could not uniquely match the verified invitee; no guessed booking imported.')
        invitee_uri=_canonical(matched[0]['uri'])
        if not invitee_uri.startswith(event_uri+'/invitees/'):raise ValueError('Invitee/event identity mismatch.')
        original=_request('GET',invitee_uri.removeprefix('https://api.calendly.com'),headers)['resource']
        if _canonical(original['uri'])!=invitee_uri or (original.get('email') or '').strip().lower()!=target['email'].strip().lower():raise ValueError('Verified invitee identity changed; import stopped.')
        if original.get('status') not in ('active','canceled'):raise ValueError('Unknown invitee status; import stopped.')
        payload=dict(original);payload['uri']=invitee_uri;payload['event']=event_uri;payload['scheduled_event']=event
        for field in ('old_invitee','new_invitee'):
            if payload.get(field):payload[field]=_canonical(payload[field])
        payload['_softtrix_provenance']={'source':'Authenticated Calendly API backfill','original_invitee_uri':original['uri'],'retrieved_at':datetime.now(timezone.utc).isoformat(),'host':user['uri']}
        result.append(dict(event='invitee.canceled' if original['status']=='canceled' else 'invitee.created',payload=payload))
    return result

def activate(token,callback_url):
    frappe.only_for('System Manager')
    if callback_url!=frappe.conf.get('calendly_callback_url') or not callback_url.startswith('https://') or not callback_url.endswith('/webhooks/calendly'):return {'ok':False,'message':'Use this CRM’s configured public HTTPS callback URL.'}
    if not frappe.conf.get('calendly_signing_key'):return {'ok':False,'message':'CRM signing key is not provisioned.'}
    headers={'Authorization':'Bearer '+token.strip()};subscribed=False
    try:
        user=_request('GET','/users/me',headers)['resource']
        recorded=frappe.conf.get('calendly_subscription') or {}
        if recorded.get('user') and recorded['user']!=user['uri']:raise ValueError('This CRM is associated with a different Calendly host; no account was switched.')
        # Event-read authorization is necessary for live invitee events as well as backfill.
        _request('GET','/scheduled_events',headers,params={'user':user['uri'],'count':1})
        payloads=_verified_payloads(user,headers)
        subscriptions=_request('GET','/webhook_subscriptions',headers,params={'organization':user['current_organization'],'scope':'user','user':user['uri'],'count':100}).get('collection',[])
        matches=[s for s in subscriptions if s.get('callback_url')==callback_url]
        if matches:
            if len(matches)!=1 or matches[0].get('uri')!=recorded.get('uri'):raise ValueError('An unrecorded subscription already uses this callback. Its signing key cannot be assumed; nothing deleted or duplicated.')
            resource=matches[0]
            if resource.get('state')!='active' or not EVENTS.issubset(resource.get('events',[])):raise ValueError('Recorded subscription is inactive or missing booking events; review it before replacing anything.')
        else:
            resource=_request('POST','/webhook_subscriptions',headers,json={'url':callback_url,'events':sorted(EVENTS),'scope':'user','user':user['uri'],'organization':user['current_organization'],'signing_key':frappe.conf.calendly_signing_key})['resource']
        update_site_config('calendly_subscription',dict(uri=resource['uri'],callback_url=callback_url,user=user['uri'],organization=user['current_organization'],creator=resource.get('creator') or user['uri'],scope='user',events=sorted(EVENTS),state=resource.get('state') or 'active',account_name=user.get('name'),last_verified_at=datetime.now(timezone.utc).isoformat()))
        subscribed=True
        from softtrix_calendly.api import process
        frappe.db.sql('SELECT name FROM `tabModule Def` WHERE name=%s FOR UPDATE',('Softtrix Calendly',))
        imported=sum(process(p,source='API backfill')=='processed' for p in payloads)
        frappe.db.commit()
        if payloads:update_site_config('calendly_pending_backfill',[])
        current=status()
        result=(f'Verified backfill: {imported} added/updated, {len(payloads)-imported} already recorded.' if payloads else 'No verified backfill targets remain; previously imported bookings are retained.')
        return {'ok':True,'message':f"Active subscription for all event types hosted by {user.get('name') or 'this Calendly user'}. {result} CRM now contains {current['bookings']} bookings, including {current['api_backfills']} verified API backfill(s). Token discarded; no meeting booked and no email sent.",'connection_status':current}
    except ValueError as error:
        frappe.db.rollback();return {'ok':False,'message':str(error)}
    except Exception:
        frappe.db.rollback();return {'ok':False,'message':('Subscription saved, but verified import did not complete; pending targets retained for safe retry.' if subscribed else 'Authorization or subscription did not complete. Check account/scopes and connectivity before retrying.')}
    finally:headers.clear()
