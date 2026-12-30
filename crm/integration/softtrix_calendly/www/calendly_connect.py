import frappe
no_cache = 1

def get_context(context):
    frappe.only_for("System Manager")
    context.csrf = frappe.sessions.get_csrf_token()
    context.callback = (frappe.conf.get("calendly_callback_url") or "")
    context.no_cache = 1

    from softtrix_calendly.connection import status
    context.connection_status=status()

