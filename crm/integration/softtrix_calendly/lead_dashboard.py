"""Read-only category/status drilldown under native CRM permissions and scope."""
import frappe

@frappe.whitelist()
def get_data(from_date=None,to_date=None,user=None):
    frappe.has_permission('CRM Lead','read',throw=True)
    from crm.api.dashboard import _dashboard_scope
    user,owners=_dashboard_scope(user)
    filters=[]
    if from_date or to_date:
        start=frappe.utils.getdate(from_date or '1900-01-01');end=frappe.utils.getdate(to_date or frappe.utils.nowdate())
        if start>end:frappe.throw('Choose a valid date range.')
        filters.extend([['creation','>=',str(start)],['creation','<',str(frappe.utils.add_days(end,1))]])
    if user:filters.append(['lead_owner','=',user])
    elif owners is not None:filters.append(['lead_owner','in',owners or ['__no_access__']])
    rows=frappe.get_list('CRM Lead',fields=['name','first_name','last_name','status','lead_owner','custom_business_segment','custom_lead_received_date'],filters=filters,order_by='creation desc',limit_page_length=10001)
    if len(rows)>10000:frappe.throw('Narrow the date range to view fewer than 10,000 leads.')
    groups={};statuses={}
    for row in rows:
        category=row.custom_business_segment or 'Uncategorised';row['category']=category
        group=groups.setdefault(category,dict(category=category,total=0,unqualified=0,statuses={}))
        group['total']+=1;group['unqualified']+=int(row.status=='Unqualified')
        group['statuses'][row.status]=group['statuses'].get(row.status,0)+1;statuses[row.status]=statuses.get(row.status,0)+1
    return dict(total=len(rows),unqualified=sum(r.status=='Unqualified' for r in rows),categories=sorted(groups.values(),key=lambda r:(-r['total'],r['category'])),statuses=statuses,leads=rows,from_date=from_date,to_date=to_date,user=user)

def checks():
    from unittest.mock import patch
    previous=frappe.session.user
    try:
        rows=[frappe._dict(name='fixture-a',first_name='A',last_name='',status='Unqualified',lead_owner='owner-fixture',custom_business_segment='White Label',custom_lead_received_date=None),frappe._dict(name='fixture-b',first_name='B',last_name='',status='New',lead_owner='owner-fixture',custom_business_segment='Supplements',custom_lead_received_date=None)]
        with patch('crm.api.dashboard._dashboard_scope',return_value=('owner-fixture',None)),patch.object(frappe,'get_list',return_value=rows) as query:
            result=get_data('2026-12-01','2026-12-30')
            assert result['total']==2 and result['unqualified']==1
            assert sum(r['total'] for r in result['categories'])==2
            assert ['lead_owner','=','owner-fixture'] in query.call_args.kwargs['filters']
            assert ['creation','<','2026-12-31'] in query.call_args.kwargs['filters']
        frappe.set_user('Guest')
        try:get_data()
        except frappe.PermissionError:pass
        else:raise AssertionError('Guest access allowed')
    finally:frappe.set_user(previous)
    real=get_data()
    assert real['total']==sum(r['total'] for r in real['categories'])==sum(real['statuses'].values())
    print(dict(total=real['total'],unqualified=real['unqualified'],categories=real['categories'],permission_scope='native get_list; Guest denied',checks='PASS date/owner filter and actual reconciliation; no writes'))
