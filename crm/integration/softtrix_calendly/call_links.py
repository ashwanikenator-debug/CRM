"""External recording links only. No remote requests, previews, or uploads."""
import re
from datetime import date
from urllib.parse import urlsplit
import frappe

DT='Softtrix Call Link'
ALLOWED=('CRM Lead','CRM Deal')

def validate_url(value):
    value=str(value or '').strip()
    if not value or len(value)>2048 or re.search(r'[\x00-\x20\x7f\\]',value):
        frappe.throw('Paste a complete http or https recording URL (maximum 2048 characters).')
    try:
        parsed=urlsplit(value)
        if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError()
        parsed.port
    except ValueError:
        frappe.throw('Only valid http or https recording links without embedded login credentials are allowed.')
    return value

def authorize(kind,name,mode='read'):
    if kind not in ALLOWED or not name or not frappe.db.exists(kind,name):
        frappe.throw('Lead or deal not found.',frappe.DoesNotExistError)
    frappe.has_permission(kind,mode,name,throw=True)

def references(kind,name):
    authorize(kind,name)
    refs=[(kind,name)]
    if kind=='CRM Deal':
        source=frappe.db.get_value(kind,name,'lead')
        if source and frappe.has_permission('CRM Lead','read',source): refs.append(('CRM Lead',source))
    return refs

def validate_record(doc,method=None):
    authorize(doc.reference_doctype,doc.reference_name,'write')
    doc.url=validate_url(doc.url)
    doc.title=str(doc.title or '').strip()
    if len(doc.title)>140: frappe.throw('Title must be 140 characters or fewer.')
    if doc.recorded_on:
        try: date.fromisoformat(str(doc.recorded_on))
        except ValueError: frappe.throw('Call date must be a valid YYYY-MM-DD date.')

def install():
    if not frappe.db.exists('DocType',DT):
        frappe.get_doc(dict(doctype='DocType',name=DT,module='Softtrix Calendly',custom=1,
            autoname='hash',track_changes=1,
            fields=[dict(fieldname='url',label='Recording URL',fieldtype='Small Text',reqd=1),
                dict(fieldname='title',label='Title',fieldtype='Data'),dict(fieldname='recorded_on',label='Call date (optional)',fieldtype='Date'),
                dict(fieldname='reference_doctype',label='Record type',fieldtype='Link',options='DocType',reqd=1),
                dict(fieldname='reference_name',label='Lead / deal',fieldtype='Dynamic Link',options='reference_doctype',reqd=1)],
            permissions=[dict(role='System Manager',read=1,write=1,create=1,delete=1,report=1)])).insert(ignore_permissions=True)
    frappe.db.commit()

@frappe.whitelist()
def list_links(reference_doctype,reference_name):
    rows=[]
    for kind,name in references(reference_doctype,reference_name):
        links=frappe.get_all(DT,filters={'reference_doctype':kind,'reference_name':name},
            fields=['name','url','title','recorded_on','creation','reference_doctype','reference_name'],order_by='creation desc')
        for item in links:
            item['can_edit']=bool(frappe.has_permission(kind,'write',name))
            item['from_original_lead']=kind=='CRM Lead' and reference_doctype=='CRM Deal'
        rows.extend(links)
    rows.sort(key=lambda row:row.creation,reverse=True)
    return dict(reference_name=reference_name,reference_doctype=reference_doctype,items=rows,
        can_add=bool(frappe.has_permission(reference_doctype,'write',reference_name)))

@frappe.whitelist(methods=['POST'])
def add_link(reference_doctype,reference_name,url,title='',recorded_on=None):
    authorize(reference_doctype,reference_name,'write')
    doc=frappe.get_doc(dict(doctype=DT,reference_doctype=reference_doctype,reference_name=reference_name,
        url=validate_url(url),title=title,recorded_on=recorded_on or None))
    validate_record(doc)
    doc.insert(ignore_permissions=True)
    return {'name':doc.name}

def writable_link(reference_doctype,reference_name,link_id):
    allowed=references(reference_doctype,reference_name)
    item=frappe.get_doc(DT,link_id)
    if (item.reference_doctype,item.reference_name) not in allowed:
        frappe.throw('This call link does not belong to the current record.',frappe.PermissionError)
    authorize(item.reference_doctype,item.reference_name,'write')
    return item

@frappe.whitelist(methods=['POST'])
def edit_link(reference_doctype,reference_name,link_id,url,title='',recorded_on=None):
    doc=writable_link(reference_doctype,reference_name,link_id)
    doc.url=validate_url(url);doc.title=title;doc.recorded_on=recorded_on or None
    validate_record(doc);doc.save(ignore_permissions=True)
    return {'name':doc.name}

@frappe.whitelist(methods=['POST'])
def delete_link(reference_doctype,reference_name,link_id):
    doc=writable_link(reference_doctype,reference_name,link_id)
    frappe.delete_doc(DT,doc.name,ignore_permissions=True)
    return {'removed':True}

def checks():
    from unittest.mock import patch
    before=frappe.db.count(DT)
    lead1='CRM-LEAD-FIXTURE';lead2='CRM-LEAD-FIXTURE'
    first_before=len(list_links('CRM Lead',lead1)['items']);second_before=len(list_links('CRM Lead',lead2)['items'])
    def denied(*args,**kwargs):
        if kwargs.get('throw'): raise frappe.PermissionError()
        return False
    try:
        one=add_link('CRM Lead',lead1,'https://example.invalid/call-1?key=preserve%2Fvalue')['name']
        two=add_link('CRM Lead',lead1,'https://example.invalid/call-2','Second call','2026-12-23')['name']
        assert len(list_links('CRM Lead',lead1)['items'])==first_before+2
        assert len(list_links('CRM Lead',lead2)['items'])==second_before
        assert frappe.db.get_value(DT,one,'url')=='https://example.invalid/call-1?key=preserve%2Fvalue'
        edit_link('CRM Lead',lead1,two,'https://example.invalid/call-2-updated','Updated second')
        assert frappe.db.get_value(DT,one,'url').endswith('key=preserve%2Fvalue')
        for invalid in ('javascript:alert(1)','data:text/html,x','file:///C:/test','//example.invalid/a','https://user:secret@example.invalid','https://example.invalid/\nnext'):
            try: validate_url(invalid); raise AssertionError('Unsafe URL accepted')
            except frappe.ValidationError: pass
        try:
            frappe.get_doc(dict(doctype=DT,reference_doctype='CRM Lead',reference_name=lead1,url='javascript:alert(1)')).insert(ignore_permissions=True)
            raise AssertionError('Native save bypassed URL validation')
        except frappe.ValidationError: pass
        try: edit_link('CRM Lead',lead2,one,'https://example.invalid/no');raise AssertionError('Cross-lead edit allowed')
        except frappe.PermissionError: pass
        # Native conversion retains CRM Deal.lead. Exercise that real stored relation,
        # without converting/mutating an actual prospect or dispatching deal hooks.
        deal=frappe.get_doc(dict(doctype='CRM Deal',name='SOFTTRIX-CALL-LINK-TEST',lead=lead1,status=frappe.db.get_value('CRM Deal Status',{},'name')))
        deal.db_insert()
        assert len(list_links('CRM Deal',deal.name)['items'])==first_before+2
        add_link('CRM Deal',deal.name,'https://example.invalid/deal-call')
        assert len(list_links('CRM Deal',deal.name)['items'])==first_before+3
        assert len(list_links('CRM Lead',lead1)['items'])==first_before+2
        def deal_only(kind,mode='read',name=None,**kwargs):
            if kind=='CRM Lead':
                if kwargs.get('throw'): raise frappe.PermissionError()
                return False
            return True
        with patch.object(frappe,'has_permission',side_effect=deal_only):
            visible=list_links('CRM Deal',deal.name)['items']
            assert len(visible)==1 and visible[0].reference_doctype=='CRM Deal'
        with patch.object(frappe,'has_permission',side_effect=denied):
            try:list_links('CRM Lead',lead1);raise AssertionError('Read denied not enforced')
            except frappe.PermissionError:pass
            try:add_link('CRM Lead',lead1,'https://example.invalid/denied');raise AssertionError('Write denied not enforced')
            except frappe.PermissionError:pass
        delete_link('CRM Lead',lead1,two)
        assert len(list_links('CRM Lead',lead1)['items'])==first_before+1
        actor=frappe.session.user
        try:
            frappe.set_user('Guest')
            try:list_links('CRM Lead',lead1);raise AssertionError('Guest could read call links')
            except frappe.PermissionError:pass
        finally:frappe.set_user(actor)
    finally: frappe.db.rollback()
    assert frappe.db.count(DT)==before
    print('PASS multiple persisted links, edit/delete, exact URL, unsafe scheme rejection, separate leads, native permissions, converted deal continuity; all fixtures rolled back')
