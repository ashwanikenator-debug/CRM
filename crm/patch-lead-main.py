"""Minimal native lead-page mount; component source lives in the custom app tree."""
from pathlib import Path
root=Path('/home/frappe/frappe-bench')
source=Path('/workspace/integration/ui/SofttrixCalendlyMain.vue').read_text()
target=root/'apps/crm/frontend/src/components/SofttrixCalendlyMain.vue'
changed=not target.exists() or target.read_text()!=source
if changed: target.write_text(source)
page=root/'apps/crm/frontend/src/pages/Lead.vue'
text=page.read_text()
if 'SofttrixCalendlyMain' not in text and 'useSofttrixLeadTabs(tabs)' not in text:
    start='  <div v-if="doc.name" class="flex h-full overflow-hidden">'
    end='    <Resizer class="flex flex-col justify-between border-l" side="right">'
    if start not in text or end not in text: raise RuntimeError('Lead page changed; review central panel mount')
    text=text.replace(start,start+'''
    <div class="flex flex-1 min-w-0 flex-col overflow-y-auto">
      <SofttrixCalendlyMain :doc="doc" :lead-id="leadId" @synced="reloadResources" @activity="activityAnchor?.scrollIntoView({behavior:'smooth',block:'start'})" />
      <div ref="activityAnchor" class="flex min-h-[560px] flex-col shrink-0">''',1)
    text=text.replace(end,'      </div>\n    </div>\n'+end,1)
    text=text.replace('<script setup>','<script setup>\nimport SofttrixCalendlyMain from \'@/components/SofttrixCalendlyMain.vue\'\nconst activityAnchor = ref(null)',1)
    page.write_text(text); changed=True
elif '<SofttrixCalendlyMain :doc="doc" @activity=' in text:
    page.write_text(text.replace('<SofttrixCalendlyMain :doc="doc" @activity=','<SofttrixCalendlyMain :doc="doc" :lead-id="leadId" @activity=',1)); changed=True
text=page.read_text()
if '<SofttrixCalendlyMain :doc="doc" :lead-id="leadId" @activity=' in text:
    page.write_text(text.replace('<SofttrixCalendlyMain :doc="doc" :lead-id="leadId" @activity=','<SofttrixCalendlyMain :doc="doc" :lead-id="leadId" @synced="reloadResources" @activity=',1)); changed=True
activity=root/'apps/crm/frontend/src/components/Activities/Activities.vue'
activity_text=activity.read_text()
old_guard='''
  // softtrix-preserve-booking-position: initial async activity loads must
  // not scroll past the main booking card. Explicit hash targets still work.
  const booking = document.querySelector('.calendly-main')
  if (!hash && props.doctype === 'CRM Lead' && booking && booking.getBoundingClientRect().bottom > 64) return
'''
if old_guard in activity_text:
    activity_text=activity_text.replace(old_guard,'',1); changed=True
if 'softtrix-preserve-booking-position' not in activity_text:
    marker='    let el\n    if (!hash)'
    guard='''    // softtrix-preserve-booking-position: check after async load delay.
    const booking = document.querySelector('.calendly-main')
    if (!hash && props.doctype === 'CRM Lead' && booking && booking.getBoundingClientRect().bottom > 64) return
    let el
    if (!hash)'''
    if marker not in activity_text: raise RuntimeError('Activity scroll hook changed; review mount')
    activity.write_text(activity_text.replace(marker,guard,1)); changed=True
if changed: (root/'.softtrix-member-build-needed').touch()

