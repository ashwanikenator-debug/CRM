"""Email automation rendering and scheduling. No network, database or secrets."""
import html
import re
from datetime import datetime, timezone, timedelta
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

SUBJECT = 'Thank you for scheduling your consultation with Softtrix'
BODY = '''Hi {{first_name}},

Thank you for scheduling a consultation with Softtrix and sharing your initial inputs.

Our team will review the information you’ve provided to better understand your business goals and identify potential opportunities to improve your conversion rates.

We’ll be in touch shortly with our initial thoughts and recommendations ahead of our scheduled call.

I look forward to connecting with you.'''
REMINDER = '''Hi {{first_name}},

Our consultation is in {{time_before}}, at {{meeting_time}}.

Please join the call here: {{join_url}}

If you are unavailable, please reschedule here: {{reschedule_url}}

I look forward to connecting with you.'''
VARIABLES = {'first_name','meeting_time','event_name','join_url','reschedule_url','hours_before','time_before'}
TOKEN = re.compile(r'{{\s*([a-z_]+)\s*}}')

def instant(value):
    if not value: return None
    try:
        date = datetime.fromisoformat(str(value).replace('Z','+00:00'))
        return date.astimezone(timezone.utc) if date.tzinfo else None
    except (ValueError,TypeError): return None

def safe_url(value):
    try:
        parsed=urlsplit(value or '')
        return value if parsed.scheme=='https' and parsed.hostname and not parsed.username and not parsed.password and not any(c.isspace() for c in value) else ''
    except (ValueError,TypeError): return ''

def validate_template(subject,body):
    if not subject or len(subject)>200 or '\r' in subject or '\n' in subject: raise ValueError('Use a single-line subject of 1–200 characters.')
    if not body or len(body)>20000: raise ValueError('Body must be 1–20,000 characters.')
    for text in (subject,body):
        if set(TOKEN.findall(text))-VARIABLES: raise ValueError('Unknown template variable.')
        if '{{' in TOKEN.sub('',text) or '}}' in TOKEN.sub('',text): raise ValueError('Invalid template variable syntax.')

def context(lead,booking,hours=2):
    payload=booking.get('payload') or {}
    meeting=payload.get('scheduled_event') or {}
    location=meeting.get('location') or {}
    if not isinstance(location,dict):location={}
    date=instant(booking.get('start_time'))
    zone=payload.get('timezone') or booking.get('timezone')
    try: tz=ZoneInfo(zone); label=zone
    except (ZoneInfoNotFoundError,TypeError,ValueError):tz=ZoneInfo('Asia/Kolkata');label='Asia/Kolkata (fallback; invitee timezone unavailable)'
    minutes=round(float(hours)*60);whole,remainder=divmod(minutes,60)
    duration=[]
    if whole:duration.append(str(whole)+' hour'+('s' if whole!=1 else ''))
    if remainder:duration.append(str(remainder)+' minute'+('s' if remainder!=1 else ''))
    return dict(first_name=lead.get('first_name') or 'there',event_name=booking.get('meeting_name') or meeting.get('name') or '',
        meeting_time=date.astimezone(tz).strftime('%d %b %Y, %I:%M %p')+' · '+label if date else '',
        join_url=safe_url(location.get('join_url')),reschedule_url=safe_url(payload.get('reschedule_url')),hours_before=format(float(hours),'g'),time_before=' '.join(duration) or '0 minutes')

def render(rule,values,signature=''):
    validate_template(rule['subject'],rule['body'])
    missing=[key for key in ('meeting_time','join_url','reschedule_url') if not values.get(key)]
    used=set(TOKEN.findall(rule['subject']+' '+rule['body']))
    missing+=sorted(key for key in used if not values.get(key) and key not in missing)
    def sub(text):return TOKEN.sub(lambda match:str(values.get(match[1],'')),text)
    subject=sub(rule['subject'])
    if '\n' in subject or '\r' in subject:raise ValueError('Template data cannot create email headers.')
    body=sub(rule['body'])
    details='\n\nConsultation: '+values.get('event_name','')+'\nTime: '+values.get('meeting_time','')+'\nJoin: '+values.get('join_url','')+'\nReschedule: '+values.get('reschedule_url','')
    # Welcome body remains verbatim; booking details are a separate appended block.
    plain=body+(details if rule.get('kind')=='Welcome' else '')
    markup=html.escape(plain)
    for url in dict.fromkeys(values.get(key,'') for key in ('join_url','reschedule_url')):
        if safe_url(url):
            escaped=html.escape(url,quote=True)
            markup=markup.replace(escaped,'<a href="'+escaped+'">'+escaped+'</a>')
    return dict(subject=subject,plain=plain,html='<div style="white-space:pre-wrap">'+markup+'</div>'+signature,
        missing=missing,warning='Signature contains a historical September 2026 booking link; it is not this booking’s join/reschedule link.' if 'month=2026-09' in signature else '')

def due_at(start,minutes,now):
    date=instant(start)
    if not date:return None,'Meeting time unavailable'
    due=date-timedelta(minutes=minutes)
    if due<=now:return None,'Reminder stage already passed; no catch-up email'
    return due,''
