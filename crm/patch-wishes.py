from pathlib import Path
import os
root=Path(os.environ.get('SOFTTRIX_BENCH','/home/frappe/frappe-bench'));src=root/'apps/crm/frontend/src'
tracked=[src/'pages/Wishes.vue',src/'router.js',src/'utils/navigation.js']
before={p:p.read_bytes() if p.exists() else None for p in tracked}
(src/'pages/Wishes.vue').write_text('''<template><div class="p-8"><h1>Wishes</h1><a href="/crm_wishes">Open Wishes campaigns</a></div></template><script setup>window.location.assign('/crm_wishes')</script>''')
p=src/'router.js';s=p.read_text()
if "name: 'Wishes'" not in s:
    assert 'const routes = [' in s;s=s.replace('const routes = [',"const routes = [\n  { path: '/wishes', name: 'Wishes', component: () => import('@/pages/Wishes.vue') },",1);p.write_text(s)
p=src/'utils/navigation.js';s=p.read_text()
if "route: 'Wishes'" not in s:
    s="import WishesIcon from '~icons/lucide/gift'\n"+s
    assert "{ label: 'Notes', icon: NoteIcon, route: 'Notes' }," in s
    s=s.replace("{ label: 'Notes', icon: NoteIcon, route: 'Notes' },","{ label: 'Wishes', icon: WishesIcon, route: 'Wishes' },\n  { label: 'Notes', icon: NoteIcon, route: 'Notes' },",1);p.write_text(s)

if any((p.read_bytes() if p.exists() else None)!=before[p] for p in tracked):
    (root/'.softtrix-member-build-needed').touch()
