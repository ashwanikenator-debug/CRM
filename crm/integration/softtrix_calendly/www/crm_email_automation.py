import frappe
no_cache=1

def get_context(context):
    frappe.only_for('System Manager')
    context.csrf=frappe.sessions.get_csrf_token()
    context.no_cache=1
