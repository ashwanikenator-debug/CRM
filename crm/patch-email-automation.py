"""Add a native Settings entry, using the same protected route bridge as users."""
from pathlib import Path
import os
root=Path(os.environ.get('SOFTTRIX_BENCH','/home/frappe/frappe-bench'))
base=root/'apps/crm/frontend/src/components/Settings'
source=(Path(__file__).parent/'integration/ui/SofttrixMemberRoute.vue').read_text().replace('__SOFTTRIX_MEMBER_ROUTE__','/crm_email_automation')
source=source.replace("destination.endsWith('#new') ? 'Add new user' : 'CRM users and account status'","'Email automation'")
source=source.replace('current user-management screen','booking email automation screen').replace("destination.endsWith('#new') ? 'the name, email and password form' : 'the current user list'","'email automation'").replace('User management requires','Email automation requires')
(base/'SofttrixEmailAutomation.vue').write_text(source)
p=base/'Settings.vue';text=p.read_text()
if 'SofttrixEmailAutomation' not in text:
    text=text.replace('<script setup>',"<script setup>\nimport SofttrixEmailAutomation from '@/components/Settings/SofttrixEmailAutomation.vue'",1)
    anchor="label: __('Workflow Automations'),"
    assert anchor in text,'Native automation settings changed'
    text=text.replace(anchor,"label: __('Email Automation'), icon: Email2Icon, component: markRaw(SofttrixEmailAutomation), condition: () => isManager(),\n        },\n        {\n          "+anchor,1)
    p.write_text(text)
