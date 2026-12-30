#!/bin/bash
set -e
cd /home/frappe/frappe-bench
if [ ! -e apps/softtrix_calendly ]; then ln -s /workspace/integration apps/softtrix_calendly; fi
if ! env/bin/python -c 'import softtrix_calendly' 2>/dev/null; then
    env/bin/pip install -e apps/softtrix_calendly
fi
if ! grep -qx softtrix_calendly sites/apps.txt; then printf '\nsofttrix_calendly\n' >> sites/apps.txt; fi
bench --site crm.localhost install-app softtrix_calendly
bench --site crm.localhost execute softtrix_calendly.setup.configure

bench --site crm.localhost execute softtrix_calendly.presentation.install
bench --site crm.localhost execute softtrix_calendly.mail_history.install
bench --site crm.localhost execute softtrix_calendly.action_dashboard.install
bench --site crm.localhost execute softtrix_calendly.members.install
bench --site crm.localhost execute softtrix_calendly.call_links.install
bench --site crm.localhost execute softtrix_calendly.connection.install
python3 /workspace/patch-member-ui.py
python3 /workspace/patch-lead-main.py
python3 /workspace/patch-call-links-ui.py
python3 /workspace/patch-reply-ui.py
python3 /workspace/patch-reply-draft-ui.py
python3 /workspace/patch-thread-headers.py
python3 /workspace/patch-lead-tabs.py
python3 /workspace/patch-theme.py
bench --site crm.localhost execute softtrix_calendly.segments.install
python3 /workspace/patch-segments.py
python3 /workspace/patch-keyboard-scroll.py
bench --site crm.localhost execute softtrix_calendly.arrival.install
python3 /workspace/patch-arrival.py
python3 /workspace/patch-member-access-ui.py
python3 /workspace/patch-member-routes.py
bench --site crm.localhost execute softtrix_calendly.automation.install
python3 /workspace/patch-email-automation.py
python3 /workspace/patch-white-label-choices.py
python3 /workspace/patch-lead-dashboard.py
bench --site crm.localhost execute softtrix_calendly.wishes.install
python3 /workspace/patch-wishes.py
if [ -f .softtrix-member-build-needed ]; then
    bench build --app crm
    rm .softtrix-member-build-needed
fi








