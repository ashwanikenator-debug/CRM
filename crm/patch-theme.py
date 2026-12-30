"""Scoped CRM shell and lead theme, no Desk or data behavior changes."""
from pathlib import Path
import os
root=Path(os.environ.get('SOFTTRIX_BENCH','/home/frappe/frappe-bench'))
src=root/'apps/crm/frontend/src'
def replace(file,old,new):
    p=src/file;t=p.read_text()
    if new in t:return
    if old not in t:raise RuntimeError(f'Theme mount changed: {file}')
    p.write_text(t.replace(old,new,1))
for name in ['DesktopLayout','MobileLayout']:
    replace(f'components/Layouts/{name}.vue','class="flex h-screen w-screen"','class="softtrix-crm flex h-screen w-screen"')
replace('components/Layouts/DesktopLayout.vue','class="flex-1 flex flex-col h-full overflow-auto bg-surface-base"','class="softtrix-workspace flex-1 flex flex-col h-full overflow-auto bg-surface-base"')
replace('components/Layouts/MobileLayout.vue','class="flex h-full flex-1 flex-col overflow-auto bg-surface-base"','class="softtrix-workspace flex h-full flex-1 flex-col overflow-auto bg-surface-base"')
replace('components/Layouts/AppSidebar.vue','class="relative flex h-full bg-surface-gray-1"','class="softtrix-nav relative flex h-full bg-surface-gray-1"')
replace('components/Layouts/AppHeader.vue','class="flex border-b pr-5"','class="softtrix-app-header flex border-b pr-5"')
replace('components/ListViews/LeadsListView.vue','  <ListView\n','  <ListView class="softtrix-lead-list"\n')
replace('components/ListViews/LeadsListView.vue','class="sm:mx-5 mx-3"','class="softtrix-list-header sm:mx-5 mx-3"')
replace('components/ListViews/ListRows.vue','<ListRow\n','<ListRow class="softtrix-list-row"\n')
# Both grouped and ungrouped rows share this component.
p=src/'components/ListViews/ListRows.vue';t=p.read_text()
t=t.replace('<ListRow\n','<ListRow class="softtrix-list-row"\n');p.write_text(t)
replace('pages/Lead.vue','<Resizer class="flex flex-col justify-between border-l"','<Resizer class="softtrix-lead-sidebar flex flex-col justify-between border-l"')
theme=Path(__file__).parent/'integration/ui/softtrix-theme.css'
(src/'softtrix-theme.css').write_text(theme.read_text())
p=src/'App.vue';t=p.read_text()
if "import './softtrix-theme.css'" not in t:t=t.replace('<script setup>',"<script setup>\nimport './softtrix-theme.css'",1)
p.write_text(t)
(root/'.softtrix-member-build-needed').touch()
