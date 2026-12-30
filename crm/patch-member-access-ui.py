from pathlib import Path
import os
root=Path(os.environ.get('SOFTTRIX_BENCH','/home/frappe/frappe-bench'));src=root/'apps/crm/frontend/src'
p=src/'components/Settings/Users.vue';t=p.read_text()
if 'softtrix-add-new-user' not in t and 'softtrix-unified-member-route' not in t:
    marker='        <Dropdown\n'
    assert marker in t
    t=t.replace(marker,'''        <Button v-if="isAdmin()" data-softtrix-add-new-user :label="__('Add new user')" iconLeft="lucide-user-plus" variant="solid" @click="openNewMember()" />
'''+marker,1)
    t=t.replace("label: __('New'),","label: __('More'),",1).replace("iconLeft: 'lucide-plus',","iconLeft: 'lucide-more-horizontal',",1).replace("variant: 'solid',","variant: 'ghost',",1)
    t=t.replace('class="flex item-center space-x-2 w-3/12 justify-end"','class="flex items-center space-x-2 shrink-0 justify-end"',1)
    t=t.replace('class="flex flex-col gap-1 w-9/12"','class="flex flex-1 min-w-0 flex-col gap-1 pr-3"',1)
    t=t.replace('Add or invite users and choose their role to control what they can see and do.','Create a new CRM account immediately. Existing accounts and invitation links are under More.',1)
    t=t.replace('<script setup>',"<script setup>\nfunction openNewMember(){window.open('/crm_members#new','_blank','noopener,noreferrer')}",1)
p.write_text(t)
p=src/'components/Settings/InviteUserPage.vue';t=p.read_text()
t=t.replace('Create CRM account immediately','Add new user').replace('Create member now','Add new user')
t=t.replace('Create an enabled member now, ready for assignment. Password setup uses a secure email link when a public CRM login URL is configured.','Create the account immediately, send its setup email when selected, or copy a private password-setup link for manual sharing. Existing pending invitations stay unchanged.')
t=t.replace('href="/crm_members" class="underline"','href="/crm_members" target="_blank" rel="noopener noreferrer" class="underline"')
p.write_text(t)
(root/'.softtrix-member-build-needed').touch()

# Upgrade already-patched entry points without adding duplicate buttons.
p=src/'components/Settings/Users.vue';t=p.read_text();p.write_text(t.replace("window.open('/crm_members'","window.open('/crm_members#new'"))
p=src/'components/Settings/InviteUserPage.vue';t=p.read_text();p.write_text(t.replace('href="/crm_members"','href="/crm_members#new"'))

