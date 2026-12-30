from pathlib import Path
import os
root=Path(os.environ.get('SOFTTRIX_BENCH','/home/frappe/frappe-bench'))
p=root/'apps/crm/frontend/src/components/Dashboard/DashboardItem.vue';s=p.read_text()
if 'openLeadDrilldown' not in s:
    anchor='v-if="item.type == \'number_chart\'"'
    assert anchor in s
    s=s.replace(anchor,anchor+'\n      :role="item.name === \'total_leads\' && !editing ? \'link\' : undefined"\n      :tabindex="item.name === \'total_leads\' && !editing ? 0 : undefined"\n      @click="openLeadDrilldown"\n      @keydown.enter="openLeadDrilldown"\n      @keydown.space.prevent="openLeadDrilldown"',1)
    s=s.replace('<script setup lang="ts">','<script setup lang="ts">\nimport { inject } from \'vue\'')
    marker='const axisChartComponents:'
    function='''const reportFrom = inject<any>('fromDate', null)
const reportTo = inject<any>('toDate', null)
const reportFilters = inject<any>('filters', null)
function openLeadDrilldown() {
  if (props.editing || props.item.name !== 'total_leads') return
  const query = new URLSearchParams()
  if (reportFrom?.value) query.set('from_date', reportFrom.value)
  if (reportTo?.value) query.set('to_date', reportTo.value)
  if (reportFilters?.user) query.set('user', reportFilters.user)
  window.location.assign('/crm_lead_dashboard?' + query.toString())
}

'''
    assert marker in s;s=s.replace(marker,function+marker,1);p.write_text(s)
