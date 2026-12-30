"""REVIEW DRAFT ONLY. Not imported by live automation; no sending or DB writes."""
import html
import re
EVENT='Free White Label SEO Consultation for Agencies'
CAMPAIGN='white_label_seo'
SUPPORT_QUESTION='Where does your agency need support?'
SUPPORT={'Lead Generation':'lead generation','White Label SEO Delivery':'white label SEO delivery','Both':'lead generation and white label SEO delivery'}
SUBJECT='Thank you for scheduling your White Label consultation with Softtrix'
BODY='''Hi {{first_name}},

Thank you for scheduling a consultation with Softtrix and sharing your agency’s requirements.

{{support_sentence}} Our team will review your agency website and the information you’ve shared ahead of our call, so we can focus on your priorities and discuss how we can support your agency.

Your consultation: {{meeting_time}}
Join the call: {{join_url}}
Need to change the time? {{reschedule_url}}

I look forward to connecting with you.'''

def route(payload,category=''):
    event=(payload.get('scheduled_event') or {}).get('name')
    campaign=(payload.get('tracking') or {}).get('utm_campaign')
    if event==EVENT or campaign==CAMPAIGN or category=='White Label':return 'white_label_draft'
    return 'existing_approved_template'  # Jewellery/Supplements unchanged.

def render(payload,values,signature='',subject=SUBJECT,body=BODY):
    if route(payload,values.get('category',''))!='white_label_draft':raise ValueError('This draft applies only to explicit White Label metadata')
    answer=next((qa.get('answer') for qa in payload.get('questions_and_answers',[]) if qa.get('question')==SUPPORT_QUESTION),None)
    area=SUPPORT.get(answer) if isinstance(answer,str) else None
    sentence='We understand you’re looking for support with '+area+'.' if area else 'Our discussion will focus on your agency’s requirements.'
    context=dict(values,support_sentence=sentence)
    allowed={'first_name','support_sentence','meeting_time','join_url','reschedule_url'}
    def interpolate(text):
        def replace(match):
            key=match[1]
            if key not in allowed:raise ValueError('Unknown draft variable')
            return str(context.get(key,''))
        return re.sub(r'{{\s*([a-z_]+)\s*}}',replace,text)
    if '\n' in subject or '\r' in subject:raise ValueError('Invalid subject')
    plain=interpolate(body);markup=html.escape(plain)
    return dict(status='DRAFT — not active; no email sent',subject=interpolate(subject),plain=plain,
        html='<div style="white-space:pre-wrap">'+markup+'</div>'+signature,
        selected_support_original=answer,support_area=area or 'your agency’s requirements')
