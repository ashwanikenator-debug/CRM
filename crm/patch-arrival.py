from pathlib import Path
import os
root=Path(os.environ.get('SOFTTRIX_BENCH','/home/frappe/frappe-bench'));src=root/'apps/crm/frontend/src'
(src/'components/SofttrixLeadArrival.vue').write_text((Path(__file__).parent/'integration/ui/SofttrixLeadArrival.vue').read_text())
p=src/'components/SofttrixCalendlyMain.vue';t=p.read_text()
if 'SofttrixLeadArrival' not in t:
    old='<div class="meeting"><dt>Meeting</dt>'
    assert old in t
    t=t.replace(old,'<div class="meeting arrival-meeting"><SofttrixLeadArrival :lead-id="leadId" /><div><dt>Meeting</dt>',1)
    end='ISO meeting times are shown in Asia/Kolkata.</small></div>'
    assert end in t
    t=t.replace(end,'ISO meeting times are shown in Asia/Kolkata.</small></div></div>',1)
    t=t.replace('<script setup>',"<script setup>\nimport SofttrixLeadArrival from '@/components/SofttrixLeadArrival.vue'",1)
p.write_text(t)
p=src/'components/Activities/Activities.vue';t=p.read_text()
if 'SofttrixLeadArrival' not in t:
    marker='      <SofttrixCalendlyMain v-if='
    assert marker in t
    t=t.replace(marker,'''      <dl v-if="doctype === 'CRM Lead' && !softtrixHasBooking" class="softtrix-native-arrival"><SofttrixLeadArrival :lead-id="docname" /></dl>
'''+marker,1)
    t=t.replace('<script setup>',"<script setup>\nimport SofttrixLeadArrival from '@/components/SofttrixLeadArrival.vue'",1)
p.write_text(t)
(root/'.softtrix-member-build-needed').touch()
