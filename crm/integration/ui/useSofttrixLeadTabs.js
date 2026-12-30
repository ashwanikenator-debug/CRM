import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { leadTab } from '@/utils/softtrixLeadTab.mjs'
export function useSofttrixLeadTabs(tabs) {
  const route = useRoute(), router = useRouter()
  const activeTab = ref(leadTab(route.hash, tabs.value))
  // No cross-lead localStorage preference: a fresh lead defaults to Data.
  // Explicit URL tab links and deliberate selections still win.
  watch(() => [route.path, route.hash], () => {
    activeTab.value = leadTab(route.hash, tabs.value)
  })
  watch(activeTab, tab => {
    if (tabs.value.some(t => t.value === tab) && leadTab(route.hash, tabs.value) !== tab)
      router.push({path:route.path, query:route.query, hash:'#'+tab})
  })
  return {activeTab, changeTabTo(tab) {
    if (tabs.value.some(t => t.value === tab)) activeTab.value = tab
  }}
}
