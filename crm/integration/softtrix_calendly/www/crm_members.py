import frappe
from softtrix_calendly.members import readiness
no_cache=1
def get_context(context):
    frappe.only_for('System Manager')
    context.csrf=frappe.sessions.get_csrf_token()
    state=readiness()
    context.can_email=state['can_email']
    context.public_base=state['public_base']
    context.delivery_status=state['reason']
