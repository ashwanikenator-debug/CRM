from pathlib import Path
p = Path('/home/frappe/frappe-bench/apps/crm/crm/www/crm.py')
if p.exists():
    text = p.read_text()
    marker = 'def get_context():\n'
    redirect = '''def get_context():
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=%2Fcrm"
		redirect = frappe.Redirect()
		redirect.http_status_code = 302
		raise redirect
'''
    if 'redirect_location = "/login?redirect-to=%2Fcrm"' not in text:
        p.write_text(text.replace(marker, redirect, 1))
