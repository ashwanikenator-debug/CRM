from pathlib import Path
import os
root=Path(os.environ.get('SOFTTRIX_BENCH','/home/frappe/frappe-bench'))
ui=Path(__file__).parent/'integration/ui'
src=root/'apps/crm/frontend/src'
(src/'components/SofttrixSegmentBadge.vue').write_text((ui/'SofttrixSegmentBadge.vue').read_text())
p=src/'components/ListViews/LeadsListView.vue';text=p.read_text()
if 'SofttrixSegmentBadge' not in text:
    marker='          <div\n            v-else-if="label"'
    assert marker in text,'Lead label slot changed; review badge placement'
    text=text.replace(marker,'''          <div v-else-if="column.key === 'lead_name' && label" class="min-w-0 flex flex-col gap-0.5">
            <span class="truncate text-base font-medium">{{ getLabel(label, column) }}</span>
            <SofttrixSegmentBadge :lead-id="row.name" />
          </div>
'''+marker,1)
    text=text.replace('<script setup>',"<script setup>\nimport SofttrixSegmentBadge from '@/components/SofttrixSegmentBadge.vue'",1)
p.write_text(text)
p=src/'components/ListViews/LeadsListView.vue';text=p.read_text()
if 'SofttrixLeadArrival' not in text:
    marker='<SofttrixSegmentBadge :lead-id="row.name" />'
    assert marker in text
    text=text.replace(marker,marker+'\n            <SofttrixLeadArrival :lead-id="row.name" compact />',1)
    text=text.replace('<script setup>',"<script setup>\nimport SofttrixLeadArrival from '@/components/SofttrixLeadArrival.vue'",1)
p.write_text(text)
(src/'components/SofttrixLeadArrival.vue').write_text((ui/'SofttrixLeadArrival.vue').read_text())
p=src/'components/SofttrixCalendlyMain.vue';text=p.read_text()
if 'SofttrixSegmentBadge' not in text:
    marker="{{ current.event_type || 'Booking details' }}</h2>"
    assert marker in text
    text=text.replace(marker,marker+'<SofttrixSegmentBadge :lead-id="leadId" editable class="mt-3" />',1)
    text=text.replace('<script setup>',"<script setup>\nimport SofttrixSegmentBadge from '@/components/SofttrixSegmentBadge.vue'",1)
p.write_text(text)
(root/'.softtrix-member-build-needed').touch()
