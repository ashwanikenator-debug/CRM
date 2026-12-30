"""Keep native activities/composer mounted; place custom content within native tabs."""
from pathlib import Path
import os,re
root=Path(os.environ.get('SOFTTRIX_BENCH','/home/frappe/frappe-bench'))
ui=Path(__file__).parent/'integration/ui'
pages=root/'apps/crm/frontend/src/pages'
for name in ['Lead','Deal']:
    p=pages/f'{name}.vue'; text=p.read_text()
    # Remove only the wrappers/cards installed by our earlier guarded patches.
    start='    <div class="flex flex-1 min-w-0 flex-col overflow-y-auto">'
    if start in text:
        a=text.index(start); b=text.index('    <Tabs',a)
        text=text[:a]+text[b:]
        text=text.replace('    </Tabs>\n      </div>\n    </div>','    </Tabs>',1)
    text=re.sub(r"import Softtrix(?:CallLinks|CalendlyMain) from [^\n]+\n",'',text)
    text=text.replace('const activityAnchor = ref(null)\n','')
    if "value: 'recordings'" not in text:
        marker="  return tabOptions.filter"
        insertion="  tabOptions.push({name: 'Call recordings', value: 'recordings', label: __('Call recordings'), iconLeft: PhoneIcon})\n"
        if name=='Lead': insertion+="  tabOptions = [tabOptions.find(t => t.value === 'data'), ...tabOptions.filter(t => t.value !== 'data')]\n"
        assert marker in text
        text=text.replace(marker,insertion+marker,1)
    if name=='Lead':
        text=text.replace("const { activeTab, changeTabTo } = useActiveTabManager(tabs, 'lastLeadTab')", "const { activeTab, changeTabTo } = useSofttrixLeadTabs(tabs)")
        if 'import { useSofttrixLeadTabs }' not in text:
            text=text.replace('<script setup>',"<script setup>\nimport { useSofttrixLeadTabs } from '@/composables/useSofttrixLeadTabs'",1)
    text=text.replace('class="flex flex-1 overflow-hidden flex-col [&_', 'class="softtrix-lead-tabs min-w-0 flex flex-1 overflow-hidden flex-col [&_',1)
    if 'softtrix-tab-overflow' not in text:
        text+='''
<style scoped>
/* softtrix-tab-overflow: keep all labels reachable inside the main column. */
.softtrix-lead-tabs :deep([role="tablist"]){min-width:0;max-width:100%;width:100%;overflow-x:auto!important;overflow-y:hidden;gap:8px!important;padding-left:12px!important;padding-right:12px!important;flex-shrink:0;scrollbar-width:thin;scrollbar-color:#94a3b8 #edf2f7}
.softtrix-lead-tabs :deep([role="tablist"]::-webkit-scrollbar){height:6px!important}
.softtrix-lead-tabs :deep([role="tablist"]::-webkit-scrollbar-thumb){background:#94a3b8;border-radius:4px}
.softtrix-lead-tabs :deep([role="tab"]){flex-shrink:0;white-space:nowrap}
</style>
'''
    p.write_text(text)
# The router used to insert a remembered #activity before the page mounted.
# Fix the actual entry route as well as the page's controlled tab model.
p=root/'apps/crm/frontend/src/router.js';text=p.read_text()
old="const activeTab = localStorage.getItem(storageKey) || 'activity'"
new="const activeTab = to.name === 'Lead' ? 'data' : (localStorage.getItem(storageKey) || 'activity')"
if old in text:text=text.replace(old,new,1)
elif new not in text:raise RuntimeError('Lead no-hash router guard changed; review default routing')
p.write_text(text)
p=root/'apps/crm/frontend/src/components/Activities/Activities.vue';text=p.read_text()
if 'softtrix-tabbed-content' not in text:
    marker='    <QuotationsList v-if="title == \'Quotations\'" :deal="docname" />'
    assert marker in text
    text=text.replace(marker,'''    <!-- softtrix-tabbed-content -->
    <SofttrixCallLinks v-if="title === 'Call recordings'" :record-type="doctype" :record-name="docname" />
    <QuotationsList v-else-if="title == 'Quotations'" :deal="docname" />''',1)
    text=text.replace('class="flex h-full min-h-0 flex-col overflow-hidden px-3 sm:px-10"','class="flex min-h-0 flex-col px-3 pb-6 sm:px-10"',1)
    marker='      <DataFields\n'
    assert marker in text
    text=text.replace(marker,'''      <SofttrixCalendlyMain v-if="doctype === 'CRM Lead'" :key="docname" :doc="doc" :lead-id="docname" @synced="emit('afterSave')" @activity="changeTabTo('activity')" />
      <details class="softtrix-additional-fields mt-4 shrink-0"><summary class="cursor-pointer text-sm font-medium py-3">Additional editable lead fields</summary><div class="min-h-[560px]">
      <DataFields
''',1)
    text=text.replace("@afterSave=\"(data) => emit('afterSave', data)\"\n      />", "@afterSave=\"(data) => emit('afterSave', data)\"\n      />\n      </div></details>",1)
    text=text.replace('<script setup>',"<script setup>\nimport SofttrixCalendlyMain from '@/components/SofttrixCalendlyMain.vue'\nimport SofttrixCallLinks from '@/components/SofttrixCallLinks.vue'",1)
p.write_text(text)
# Upgrade the already-installed expanded duplicate native fields wrapper.
text=p.read_text()
text=text.replace('<div class="min-h-[560px] shrink-0">\n      <DataFields','<details class="softtrix-additional-fields mt-4 shrink-0"><summary class="cursor-pointer text-sm font-medium py-3">Additional editable lead fields</summary><div class="min-h-[560px]">\n      <DataFields',1)
if '<details class="softtrix-additional-fields' in text:
    text=text.replace("@afterSave=\"(data) => emit('afterSave', data)\"\n      />\n      </div>\n    </div>","@afterSave=\"(data) => emit('afterSave', data)\"\n      />\n      </div></details>\n    </div>",1)
p.write_text(text)
# Only booked leads collapse duplicate native fields. Other records keep native Data open.
text=p.read_text()
old='<details class="softtrix-additional-fields mt-4 shrink-0"><summary class="cursor-pointer text-sm font-medium py-3">Additional editable lead fields</summary>'
new='''<component :is="softtrixHasBooking ? 'details' : 'div'" class="softtrix-additional-fields mt-4 shrink-0"><summary v-if="softtrixHasBooking" class="cursor-pointer text-sm font-medium py-3">Additional editable lead fields</summary>'''
if old in text:
    text=text.replace(old,new,1).replace('</div></details>\n    </div>','</div></component>\n    </div>',1)
    marker='const doc = computed(() => _document.doc || {})'
    assert marker in text
    text=text.replace(marker,marker+'''\nconst softtrixHasBooking = computed(() => {try {return props.doctype === 'CRM Lead' && JSON.parse(doc.value.custom_calendly_main_data || '[]').length > 0} catch {return false}})''',1)
p.write_text(text)
(root/'apps/crm/frontend/src/composables/useSofttrixLeadTabs.js').write_text((ui/'useSofttrixLeadTabs.js').read_text())
(root/'apps/crm/frontend/src/utils/softtrixLeadTab.mjs').write_text((ui/'leadTab.mjs').read_text())
(root/'.softtrix-member-build-needed').touch()
