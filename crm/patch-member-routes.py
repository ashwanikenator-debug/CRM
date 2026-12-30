"""Unify both primary native Settings routes; remove obsolete default invitation UI."""
from pathlib import Path
import os
root=Path(os.environ.get('SOFTTRIX_BENCH','/home/frappe/frappe-bench'))
template=(Path(__file__).parent/'integration/ui/SofttrixMemberRoute.vue').read_text()
for page,destination,expected in [('Users','/crm_members','showAddExistingModal'),('InviteUserPage','/crm_members#new','Send Invites To')]:
    path=root/f'apps/crm/frontend/src/components/Settings/{page}.vue';old=path.read_text()
    if expected not in old and 'softtrix-unified-member-route' not in old:raise RuntimeError(f'Native {page} changed; review route integration')
    source=template.replace('__SOFTTRIX_MEMBER_ROUTE__',destination)
    if old!=source:path.write_text(source);(root/'.softtrix-member-build-needed').touch()
