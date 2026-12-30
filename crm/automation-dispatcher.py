"""Dedicated process; never invokes native scheduler or native Email Queue."""
import os
import time
import frappe

site=os.environ.get('SITE_NAME','crm.example.com')
os.chdir('/home/frappe/frappe-bench/sites')
while True:
    try:
        frappe.init(site=site,sites_path='/home/frappe/frappe-bench/sites')
        frappe.connect();frappe.set_user('Administrator')
        from softtrix_calendly.automation import dispatch
        dispatch()
    except Exception:
        # Do not log recipient, message contents, credentials or raw provider errors.
        print('Booking email dispatcher check failed; inspect channel status.',flush=True)
        try:frappe.db.rollback()
        except Exception:pass
    finally:frappe.destroy()
    time.sleep(30)
