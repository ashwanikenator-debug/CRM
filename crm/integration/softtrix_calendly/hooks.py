app_name = "softtrix_calendly"
app_title = "Softtrix Calendly"
app_publisher = "Softtrix"
app_description = "Verified Calendly bookings for CRM"
app_email = "sales@example.com"
app_license = "MIT"
after_install = "softtrix_calendly.setup.install"
before_request = ['softtrix_calendly.action_dashboard.before_list']
doc_events = {
    'Softtrix Call Link': {'validate':'softtrix_calendly.call_links.validate_record','on_trash':'softtrix_calendly.call_links.validate_record'},
    'Softtrix Lead Segment Rule': {'on_update':'softtrix_calendly.segments.refresh_all','after_delete':'softtrix_calendly.segments.refresh_all'},
    'CRM Lead': {'validate':'softtrix_calendly.segments.classify','on_update':'softtrix_calendly.action_dashboard.on_record'},
    'CRM Task': {'on_update':'softtrix_calendly.action_dashboard.on_record','after_delete':'softtrix_calendly.action_dashboard.on_record'},
    'Communication': {'on_update':'softtrix_calendly.action_dashboard.on_record','validate':'softtrix_calendly.mail_history.validate_provenance'},
    'Email Queue': {'on_update':'softtrix_calendly.action_dashboard.on_record'},
    'ToDo': {'on_update':'softtrix_calendly.action_dashboard.on_record'},
}


after_request = ['softtrix_calendly.members.protect_response']

