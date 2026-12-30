import json
import frappe
from email.utils import getaddresses, parseaddr
from frappe.utils import get_datetime, now_datetime

def summarize(tasks, emails, assigned, owner, now=None):
    now=now or now_datetime()
    opened=[t for t in tasks if t.get('status') not in ('Done','Canceled')]
    opened.sort(key=lambda t:(not bool(t.get('due_date')),get_datetime(t['due_date']) if t.get('due_date') else now,t.get('name','')))
    task=opened[0] if opened else {}
    due=task.get('due_date')
    overdue=bool(due and get_datetime(due)<now)
    received=[e for e in emails if e.get('direction')=='Received']
    sent=[e for e in emails if e.get('direction')=='Sent' and e.get('verified')]
    evidence=sorted(received+sent,key=lambda e:get_datetime(e['date']),reverse=True)
    gaps=[]
    if not assigned and not owner: gaps.append('Assign owner')
    if not opened: gaps.append('Set next task')
    elif overdue: gaps.append('Overdue task')
    elif not due: gaps.append('Set task due date')
    if not emails: gaps.append('Email history unknown')
    return dict(custom_action_gap='; '.join(gaps) or 'Next task scheduled',
        custom_next_action=task.get('title'),custom_next_task=task.get('name'),custom_next_due=due,
        custom_next_task_owner=task.get('assigned_to'),custom_followup_state='Overdue' if overdue else ('Task scheduled' if due else ('Task missing date' if opened else 'No next task')),
        custom_task_overdue=int(overdue),custom_recorded_sent=len(sent),custom_recorded_received=len(received),
        custom_email_state=('No recorded email; history unknown' if not emails else ('Recorded received email' if received else ('Recorded sent email' if sent else 'Outbound record; sending unverified'))),
        custom_last_contact=evidence[0]['date'] if evidence else None,
        custom_contact_evidence=(evidence[0]['direction']+' email'+(' (Gmail Sent folder)' if evidence[0].get('source')=='Gmail Sent (read-only)' else (' (SMTP accepted)' if evidence[0].get('source')=='Booking automation (SMTP accepted)' else (' (queue confirmed)' if evidence[0]['direction']=='Sent' else ' (synced/recorded)')))) if evidence else 'No verified email contact recorded')

def refresh(lead):
    if not frappe.get_meta('CRM Lead').has_field('custom_action_gap'): return
    doc=frappe.get_doc('CRM Lead',lead)
    tasks=frappe.get_all('CRM Task',filters={'reference_doctype':'CRM Lead','reference_docname':lead},fields=['name','title','assigned_to','status','due_date'])
    communications=frappe.get_all('Communication',filters={'reference_doctype':'CRM Lead','reference_name':lead,'communication_type':'Communication','communication_medium':'Email'},fields=['name','sender','recipients','cc','bcc','sent_or_received','communication_date','creation','custom_history_source'])
    emails=[]; address=(doc.email or '').strip().lower()
    for comm in communications:
        direction=comm.sent_or_received
        # Count prospect correspondence, not a linked platform notification.
        if direction=='Received' and parseaddr(comm.sender or '')[1].lower()!=address: continue
        if direction=='Sent' and address not in [a.lower() for _,a in getaddresses([v for v in (comm.recipients,comm.cc,comm.bcc) if v])]: continue
        verified=(comm.custom_history_source in ('Gmail Sent (read-only)','Booking automation (SMTP accepted)') or bool(frappe.db.exists('Email Queue',{'communication':comm.name,'status':'Sent'}))) if direction=='Sent' else True
        emails.append(dict(direction=direction,verified=verified,date=comm.communication_date or comm.creation,source=comm.custom_history_source))
    values=summarize(tasks,emails,json.loads(doc.get('_assign') or '[]'),doc.lead_owner)
    assignees=json.loads(doc.get('_assign') or '[]')
    responsible=assignees or ([doc.lead_owner] if doc.lead_owner else [])
    owner_names=[frappe.db.get_value('User',name,'full_name') or name for name in responsible]
    values['custom_responsible']=(', '.join(owner_names)) if owner_names else 'Unassigned'
    values['custom_action_summary']=values.get('custom_next_action') or ('Set next task' if responsible else 'Assign owner + task')
    due=values.get('custom_next_due')
    if values['custom_task_overdue']:
        due_text='OVERDUE '+get_datetime(due).strftime('%d %b')
    elif due:
        date=get_datetime(due)
        due_text=('Today '+date.strftime('%H:%M')) if date.date()==now_datetime().date() else date.strftime('%d %b %H:%M')
    else:
        due_text='No due date' if values.get('custom_next_task') else 'No next task'
    values['custom_due_summary']=due_text
    if not emails:
        contact='History unknown'
    elif values['custom_last_contact']:
        direction='Received' if values['custom_contact_evidence'].startswith('Received') else 'Sent'
        contact=direction+' '+get_datetime(values['custom_last_contact']).strftime('%d %b')
    else:
        contact='Send unverified'
    values['custom_contact_summary']=contact
    frappe.db.set_value('CRM Lead',lead,values,update_modified=False)

def refresh_all():
    for row in frappe.get_all('CRM Lead',pluck='name'):
        refresh(row)

def before_list():
    if frappe.session.user=='Guest' or not frappe.request: return
    if frappe.request.path.endswith('/api/method/crm.api.doc.get_data') and frappe.form_dict.get('doctype')=='CRM Lead':
        refresh_all()

def on_record(doc,method=None):
    if doc.doctype=='CRM Lead':
        refresh(doc.name)
    elif doc.get('reference_doctype')=='CRM Lead':
        name=doc.get('reference_docname') or doc.get('reference_name')
        if name and frappe.db.exists('CRM Lead',name): refresh(name)
    elif doc.doctype=='Email Queue' and doc.get('communication'):
        lead=frappe.db.get_value('Communication',doc.communication,['reference_doctype','reference_name'],as_dict=True)
        if lead and lead.reference_doctype=='CRM Lead': refresh(lead.reference_name)

def install():
    from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
    specs=[('custom_action_summary','Next action','Data',None),('custom_responsible','Responsible','Data',None),('custom_due_summary','Due / overdue','Data',None),('custom_contact_summary','Email evidence','Data',None),('custom_action_gap','Action needed','Data',None),('custom_next_action','Next action / task','Data',None),
        ('custom_next_task','Next task','Link','CRM Task'),('custom_next_due','Next action due','Datetime',None),
        ('custom_next_task_owner','Task assigned to','Link','User'),('custom_followup_state','Follow-up task state','Data',None),
        ('custom_task_overdue','Task overdue','Check',None),('custom_recorded_sent','Confirmed sent emails','Int',None),
        ('custom_recorded_received','Recorded prospect emails received','Int',None),('custom_email_state','Recorded email state','Data',None),
        ('custom_last_contact','Last recorded email contact','Datetime',None),('custom_contact_evidence','Contact evidence','Data',None)]
    create_custom_fields({'CRM Lead':[dict(fieldname=n,label=l,fieldtype=t,options=o,read_only=1) for n,l,t,o in specs]})
    columns=[dict(key=k,label=l,type=t,width=w) for k,l,t,w in [
        ('lead_name','Lead','Data','8.5rem'),('custom_responsible','Responsible','Data','7rem'),
        ('custom_action_summary','Next action','Data','11.5rem'),('custom_due_summary','Due / overdue','Data','9rem'),
        ('custom_contact_summary','Email evidence','Data','9.5rem'),('status','Lead status','Link','6rem')]]
    for col in columns:
        if col['key'] in ('lead_owner','custom_next_task_owner'): col['options']='User'
        if col['key']=='status': col['options']='CRM Lead Status'
    for label,filters in [('Actionable leads',{}),('Unassigned leads',{'_assign':['is','not set'],'lead_owner':['is','not set']}),('Overdue follow-ups',{'custom_task_overdue':1})]:
        name=frappe.db.get_value('CRM View Settings',{'dt':'CRM Lead','label':label})
        view=frappe.get_doc('CRM View Settings',name) if name else frappe.new_doc('CRM View Settings')
        view.update(dict(label=label,dt='CRM Lead',user='Administrator',type='list',route_name='Leads',public=1,pinned=1,
            columns=json.dumps(columns),rows=json.dumps(list(dict.fromkeys(['name','image','first_name','email','mobile_no']+[c['key'] for c in columns]))),
            filters=json.dumps(filters),order_by='modified desc',load_default_columns=0))
        view.save(ignore_permissions=True)
        if label=='Actionable leads': frappe.defaults.set_user_default('crm_default_view:CRM Lead',str(view.name),user='Administrator')
    name=frappe.db.get_value('CRM Fields Layout',{'dt':'CRM Lead','type':'Side Panel'})
    if name:
        layout=frappe.get_doc('CRM Fields Layout',name); data=json.loads(layout.layout)
        section=dict(name='softtrix_actions',label='Owner and next action',opened=True,columns=[dict(name='actions',fields=['lead_owner','custom_action_gap','custom_next_task','custom_next_due','custom_followup_state','custom_email_state','custom_recorded_sent','custom_recorded_received','custom_last_contact','custom_contact_evidence'])])
        data=[s for s in data if s.get('name')!='softtrix_actions']; data.insert(0,section)
        layout.layout=json.dumps(data); layout.save(ignore_permissions=True)
    refresh_all(); frappe.db.commit()

def checks():
    from datetime import datetime,timedelta
    now=datetime(2030,1,2,12)
    empty=summarize([],[],[],None,now)
    assert empty['custom_email_state']=='No recorded email; history unknown'
    assert 'Assign owner' in empty['custom_action_gap'] and empty['custom_last_contact'] is None
    t=dict(name='fixture',title='Call prospect',status='Todo',due_date=now-timedelta(hours=1))
    result=summarize([t],[],['test-user'],None,now)
    assert result['custom_task_overdue']==1 and result['custom_next_task']=='fixture'
    assert summarize([dict(t,status='Done')],[],[],None,now)['custom_next_task'] is None
    assert summarize([], [dict(direction='Sent',verified=False,date=now)],[],None,now)['custom_recorded_sent']==0
    assert summarize([], [dict(direction='Sent',verified=True,date=now)],[],None,now)['custom_recorded_sent']==1
    assert summarize([], [dict(direction='Received',verified=True,date=now)],[],None,now)['custom_recorded_received']==1
    print('PASS action summary: unknown history, unassigned, overdue, done task, verified vs unverified sent and received')

def record_checks():
    lead=frappe.db.get_value('CRM Lead',{},'name')
    if not lead: return
    before=frappe.db.count('CRM Task')
    try:
        task=frappe.get_doc(dict(doctype='CRM Task',title='SOFTTRIX TRANSACTION TEST',status='Todo',
            reference_doctype='CRM Lead',reference_docname=lead,due_date=frappe.utils.add_to_date(now_datetime(),hours=-1))).insert(ignore_permissions=True)
        summary=frappe.db.get_value('CRM Lead',lead,['custom_next_task','custom_task_overdue'],as_dict=True)
        assert str(summary.custom_next_task)==str(task.name) and summary.custom_task_overdue
        task.status='Done'; task.save(ignore_permissions=True)
        assert frappe.db.get_value('CRM Lead',lead,'custom_next_task') is None
    finally:
        frappe.db.rollback()
    assert frappe.db.count('CRM Task')==before
    print('PASS native CRM task create/complete hooks; task and summaries rolled back')

def inspect():
    leads=frappe.get_all('CRM Lead',fields=['name','status','lead_owner','_assign'])
    print('Lead states:',json.dumps(leads))
    print('CRM tasks:',frappe.db.count('CRM Task'))
    print('Communications:',frappe.db.count('Communication',{'communication_type':'Communication','communication_medium':'Email'}))
    print('Email account metadata:',json.dumps(frappe.get_all('Email Account',fields=['name','enable_incoming','enable_outgoing','email_sync_option','initial_sync_count'])))
    print('Communication link fields:',[(f.fieldname,f.fieldtype) for f in frappe.get_meta('Communication').fields if any(x in f.fieldname for x in ('reference','sent','email_status','date','status'))])
    print('Views:',json.dumps(frappe.get_all('CRM View Settings',fields=['name','label','dt','type','is_standard','public'])))

def mail_diagnostics():
    print('Outgoing queue status counts:',frappe.db.sql("SELECT status,count(*) FROM `tabEmail Queue` GROUP BY status"))
    print('Outgoing queue reference categories:',frappe.db.sql("SELECT coalesce(reference_doctype,'Unlinked'),status,count(*) FROM `tabEmail Queue` GROUP BY reference_doctype,status"))
    print('Mute outgoing:',bool(frappe.conf.get('mute_emails')))
    print('Incoming creation behavior:',frappe.get_all('Email Account',fields=['enable_incoming','enable_outgoing','append_to','create_lead_from_incoming_email','email_sync_option','initial_sync_count']))
