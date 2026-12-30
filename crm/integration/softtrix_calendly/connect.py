"""Compatibility endpoint: one-time authorization; no PAT is stored."""
import frappe
@frappe.whitelist(methods=['POST'])
def subscribe(token,callback_url):
    from softtrix_calendly.connection import activate
    return activate(token,callback_url)

@frappe.whitelist(methods=['GET'])
def get_status():
    frappe.only_for('System Manager')
    from softtrix_calendly.connection import status
    return status()
