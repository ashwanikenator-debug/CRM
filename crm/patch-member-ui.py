"""Small, idempotent native settings entry point; no upstream provisioning override."""
from pathlib import Path
p=Path('/home/frappe/frappe-bench/apps/crm/frontend/src/components/Settings/InviteUserPage.vue')
text=p.read_text()
if 'softtrix-unified-member-route' in text:raise SystemExit(0)
marker='<div class="flex-1 flex flex-col px-2 gap-8 overflow-y-auto">'
addition='''
      <div v-if="isAdmin()" class="rounded border p-4">
        <h3 class="font-semibold">Create CRM account immediately</h3>
        <p class="my-2">Create an enabled member now, ready for assignment. Password setup uses a secure email link when a public CRM login URL is configured.</p>
        <a href="/crm_members" class="underline">Create member now</a>
      </div>'''
if 'href="/crm_members"' not in text:
    if marker not in text: raise RuntimeError('Native member settings structure changed; review patch')
    p.write_text(text.replace(marker,marker+addition,1))
    Path('/home/frappe/frappe-bench/.softtrix-member-build-needed').touch()
elif '<div v-if="isAdmin" class="rounded border p-4">' in text:
    p.write_text(text.replace('<div v-if="isAdmin" class="rounded border p-4">','<div v-if="isAdmin()" class="rounded border p-4">'))
    Path('/home/frappe/frappe-bench/.softtrix-member-build-needed').touch()
