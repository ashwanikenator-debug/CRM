"""Explicit business-segment rules; never infer a person's identity or country."""
import frappe
DT='Softtrix Lead Segment Rule'

def choose(campaign,event_type,override,rules):
    if (override or '').strip():return override.strip(),'Manual override'
    for rule in rules:
        if not rule.get('enabled'):continue
        actual=(campaign if rule['match_field']=='UTM campaign' else event_type) or ''
        actual=actual.strip().casefold(); expected=(rule.get('match_value') or '').strip().casefold()
        if expected and (actual==expected if rule['match_type']=='Exact' else actual.startswith(expected)):
            return rule['category'],rule['match_field']+' · '+rule['match_type'].lower()+' rule'
    return 'Uncategorised','No matching verified event type or campaign rule'

def rules():
    return frappe.get_all(DT,fields=['category','match_field','match_type','match_value','enabled'],order_by='priority asc, creation asc')

def classify(doc,method=None):
    if not frappe.db.exists('DocType',DT):return
    label,basis=choose(doc.get('custom_calendly_utm_campaign'),doc.get('custom_calendly_event_type'),doc.get('custom_business_segment_override'),rules())
    doc.custom_business_segment=label;doc.custom_business_segment_basis=basis

def refresh(lead):
    doc=frappe.get_doc('CRM Lead',lead);classify(doc)
    frappe.db.set_value('CRM Lead',lead,dict(custom_business_segment=doc.custom_business_segment,custom_business_segment_basis=doc.custom_business_segment_basis),update_modified=False)

def refresh_all(doc=None,method=None):
    if not frappe.get_meta('CRM Lead').has_field('custom_business_segment'):return
    for lead in frappe.get_all('CRM Lead',pluck='name'):refresh(lead)

def install():
    from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
    create_custom_fields({'CRM Lead':[
        dict(fieldname='custom_business_segment',label='Business category',fieldtype='Data',read_only=1,in_standard_filter=1),
        dict(fieldname='custom_business_segment_basis',label='Category source',fieldtype='Small Text',read_only=1),
        dict(fieldname='custom_business_segment_override',label='Business category override',fieldtype='Data',description='Optional explicit category. Clear to use event/campaign rules.')
    ]})
    if not frappe.db.exists('DocType',DT):
        frappe.get_doc(dict(doctype='DocType',name=DT,module='Softtrix Calendly',custom=1,autoname='hash',track_changes=1,
            fields=[dict(fieldname='category',label='Category label',fieldtype='Data',reqd=1,in_list_view=1),
                dict(fieldname='match_field',label='Match field',fieldtype='Select',options='UTM campaign\nEvent type',reqd=1,in_list_view=1),
                dict(fieldname='match_type',label='Match type',fieldtype='Select',options='Exact\nPrefix',reqd=1),
                dict(fieldname='match_value',label='Verified value / prefix',fieldtype='Data',reqd=1,in_list_view=1),
                dict(fieldname='priority',label='Priority (lower first)',fieldtype='Int',default=100),
                dict(fieldname='enabled',label='Enabled',fieldtype='Check',default=1)],
            permissions=[dict(role='System Manager',read=1,write=1,create=1,delete=1,report=1)])).insert(ignore_permissions=True)
    seeds=[('Jewellery','UTM campaign','Prefix','au_jewellery_'),('Supplements','UTM campaign','Prefix','au_supplement_'),
        ('Jewellery','Event type','Exact','Free Jewellery Store CRO Discovery Call'),
        ('Supplements','Event type','Exact','Free Supplement Store Website Review'),
        ('White Label SEO','UTM campaign','Exact','white_label_seo'),
        ('White Label SEO','Event type','Exact','Free White Label SEO Consultation for Agencies')]
    for category,field,mode,value in seeds:
        match=dict(category=category,match_field=field,match_type=mode,match_value=value)
        if not frappe.db.exists(DT,match):frappe.get_doc(dict(doctype=DT,**match,priority=100,enabled=1)).insert(ignore_permissions=True)
    refresh_all();frappe.db.commit()

@frappe.whitelist()
def get_segment(lead):
    doc=frappe.get_doc('CRM Lead',lead);doc.check_permission('read')
    label,basis=choose(doc.get('custom_calendly_utm_campaign'),doc.get('custom_calendly_event_type'),doc.get('custom_business_segment_override'),rules())
    return dict(lead=lead,label=label,basis=basis,override=doc.get('custom_business_segment_override') or '',can_edit=frappe.has_permission('CRM Lead','write',doc),can_configure='System Manager' in frappe.get_roles())

@frappe.whitelist(methods=['POST'])
def set_override(lead,category=''):
    if not isinstance(category,str) or len(category.strip())>60:frappe.throw('Use a category label of 60 characters or fewer.')
    doc=frappe.get_doc('CRM Lead',lead);doc.check_permission('write')
    doc.custom_business_segment_override=category.strip();doc.save()
    return get_segment(lead)

@frappe.whitelist()
def list_rules():
    frappe.only_for('System Manager')
    return frappe.get_all(DT,fields=['name','category','match_field','match_type','match_value','priority','enabled'],order_by='priority asc,creation asc')

@frappe.whitelist(methods=['POST'])
def save_rule(category,match_field,match_type,match_value,priority=100,enabled=1,rule=None):
    frappe.only_for('System Manager')
    if match_field not in ('UTM campaign','Event type') or match_type not in ('Exact','Prefix'):frappe.throw('Choose an exact event/campaign field and match type.')
    if not isinstance(category,str) or not category.strip() or len(category.strip())>60:frappe.throw('Category must be 1–60 characters.')
    if not isinstance(match_value,str) or not match_value.strip() or len(match_value.strip())>140:frappe.throw('Verified value must be 1–140 characters.')
    try:priority=int(priority)
    except (ValueError,TypeError):frappe.throw('Priority must be an integer.')
    if not -10000<=priority<=10000 or enabled not in (0,1,'0','1',True,False):frappe.throw('Invalid priority or enabled value.')
    values=dict(category=category.strip(),match_field=match_field,match_type=match_type,match_value=match_value.strip(),priority=priority,enabled=int(enabled))
    if not rule:rule=frappe.db.get_value(DT,{k:v for k,v in values.items() if k not in ('priority','enabled')})
    doc=frappe.get_doc(DT,rule) if rule else frappe.new_doc(DT)
    doc.check_permission('write' if rule else 'create');doc.update(values);doc.save()
    return {'ok':True,'message':'Rule saved. Matching lead categories refreshed; manual overrides retained.'}

def checks():
    r=[dict(category='Jewellery',match_field='UTM campaign',match_type='Prefix',match_value='au_jewellery_',enabled=1),
       dict(category='Supplements',match_field='Event type',match_type='Exact',match_value='Free Supplement Store Website Review',enabled=1)]
    assert choose('au_jewellery_cro','',None,r)[0]=='Jewellery'
    assert choose('', 'Free Supplement Store Website Review',None,r)[0]=='Supplements'
    assert choose('au_general','Website call',None,r)[0]=='Uncategorised'
    assert choose('au_jewellery_cro','', 'Custom business',r)==('Custom business','Manual override')
    assert choose('other','Jewellery personal guess',None,r)[0]=='Uncategorised'
    assert choose('au_jewellery_cro','',None,[dict(r[0],enabled=0)])[0]=='Uncategorised'
    original_user=frappe.session.user
    try:
        frappe.set_user('Administrator')
        doc=frappe.get_doc(dict(doctype='CRM Lead',first_name='Segment fixture',status='New',custom_calendly_utm_campaign='au_jewellery_cro')).insert()
        assert doc.custom_business_segment=='Jewellery'
        set_override(doc.name,'Supplements')
        doc.reload();assert doc.custom_business_segment=='Supplements'
        from softtrix_calendly.presentation import update_fields
        update_fields(doc.name,dict(scheduled_event=dict(name='Free Jewellery Store CRO Discovery Call'),tracking=dict(utm_campaign='au_jewellery_new')))
        doc.reload();assert doc.custom_business_segment=='Supplements'
        set_override(doc.name,'');doc.reload();assert doc.custom_business_segment=='Jewellery'
        frappe.set_user('Guest')
        for operation in [lambda:get_segment(doc.name),lambda:set_override(doc.name,'Liquor')]:
            try:operation()
            except frappe.PermissionError:pass
            else:raise AssertionError('Guest segment access must be denied')
        for operation in [list_rules,lambda:save_rule('Liquor','UTM campaign','Prefix','fixture_',enabled=1)]:
            try:operation()
            except frappe.PermissionError:pass
            else:raise AssertionError('Guest rule access must be denied')
        frappe.set_user('Administrator')
        save_rule('Liquor','UTM campaign','Prefix','fixture_liquor_',priority=1)
        assert choose('fixture_liquor_campaign','',None,rules())[0]=='Liquor'
        save_rule('Liquor','UTM campaign','Prefix','fixture_liquor_',enabled=0)
        assert choose('fixture_liquor_campaign','',None,rules())[0]=='Uncategorised'
    finally:
        frappe.db.rollback();frappe.set_user(original_user)
    print('Explicit segment rules, unknown fallback and override preservation passed')
