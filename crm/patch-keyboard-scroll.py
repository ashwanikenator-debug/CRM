from pathlib import Path
import os
root=Path(os.environ.get('SOFTTRIX_BENCH','/home/frappe/frappe-bench'))
src=root/'apps/crm/frontend/src'
p=src/'components/Activities/Activities.vue';t=p.read_text()
if 'softtrix-scroll-region' not in t:
    old='<FadedScrollableDiv class="flex flex-col h-full overflow-y-auto">'
    new='''<FadedScrollableDiv class="softtrix-scroll-region flex flex-col h-full overflow-y-auto" tabindex="0" role="region" :aria-label="doctype === 'CRM Lead' ? 'Lead content' : 'Record content'" @pointerdown="focusLeadContent">'''
    assert old in t,'Activity scroll container changed'
    t=t.replace(old,new,1).replace('<script setup>',"<script setup>\nimport { shouldFocusLeadContent } from '@/utils/softtrixKeyboardScroll.mjs'",1)
    marker='function scroll(hash) {'
    t=t.replace(marker,'''function focusLeadContent(event) {
  if (shouldFocusLeadContent(event, props.doctype) && !document.querySelector('[role="dialog"]')) event.currentTarget.focus({preventScroll:true})
}

'''+marker,1)
p.write_text(t)
(src/'utils/softtrixKeyboardScroll.mjs').write_text((Path(__file__).parent/'integration/ui/keyboardScroll.mjs').read_text())
(root/'.softtrix-member-build-needed').touch()
