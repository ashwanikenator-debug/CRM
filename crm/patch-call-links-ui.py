from pathlib import Path
root=Path('/home/frappe/frappe-bench')
source=Path('/workspace/integration/ui/SofttrixCallLinks.vue').read_text()
target=root/'apps/crm/frontend/src/components/SofttrixCallLinks.vue'
changed=not target.exists() or target.read_text()!=source
if changed: target.write_text(source)
page=root/'apps/crm/frontend/src/pages/Lead.vue'
text=page.read_text()
if '<SofttrixCallLinks' not in text and "value: 'recordings'" not in text:
    marker='    <div class="flex flex-1 min-w-0 flex-col overflow-y-auto">'
    if marker not in text: raise RuntimeError('Lead main wrapper changed; review call links mount')
    text=text.replace(marker,marker+'\n      <SofttrixCallLinks record-type="CRM Lead" :record-name="leadId" />',1)
    text=text.replace('<script setup>','<script setup>\nimport SofttrixCallLinks from \'@/components/SofttrixCallLinks.vue\'',1)
    page.write_text(text);changed=True
page=root/'apps/crm/frontend/src/pages/Deal.vue'
text=page.read_text()
if '<SofttrixCallLinks' not in text and "value: 'recordings'" not in text:
    start='  <div v-if="doc.name" class="flex h-full overflow-hidden">'
    end='    <Resizer side="right" class="flex flex-col justify-between border-l">'
    if start not in text or end not in text: raise RuntimeError('Deal main wrapper changed; review call links mount')
    text=text.replace(start,start+'''
    <div class="flex flex-1 min-w-0 flex-col overflow-y-auto">
      <SofttrixCallLinks record-type="CRM Deal" :record-name="dealId" />
      <div class="flex min-h-[560px] flex-col shrink-0">''',1)
    text=text.replace(end,'      </div>\n    </div>\n'+end,1)
    text=text.replace('<script setup>','<script setup>\nimport SofttrixCallLinks from \'@/components/SofttrixCallLinks.vue\'',1)
    page.write_text(text);changed=True
activity=root/'apps/crm/frontend/src/components/Activities/Activities.vue'
text=activity.read_text()
updated=text
if "|| document.querySelector('.call-links')" not in updated:
    updated=updated.replace("const booking = document.querySelector('.calendly-main')","const booking = document.querySelector('.calendly-main') || document.querySelector('.call-links')")
updated=updated.replace("if (!hash && props.doctype === 'CRM Lead' && booking", "if (!hash && ['CRM Lead', 'CRM Deal'].includes(props.doctype) && booking")
if updated!=text:activity.write_text(updated);changed=True
if changed:(root/'.softtrix-member-build-needed').touch()

