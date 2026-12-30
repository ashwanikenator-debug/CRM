<template><span v-if="compact" class="received-list-date" :title="value?.display+' · '+value?.basis">{{ value?.date ? (value.label==='CRM record created'?'CRM created ':'Received ')+value.date : (value?'Received date unknown':'Loading date…') }}</span><div v-else class="lead-arrival"><dt>{{ value?.label || 'Lead received' }}</dt><dd>{{ value?.display || (failed?'Date unavailable':'Loading…') }}</dd><small :title="value?.raw">{{ value?.basis }}</small></div></template>
<script setup>
import {ref,watch} from 'vue'
import {call} from 'frappe-ui'
const props=defineProps({leadId:{type:String,required:true},compact:{type:Boolean,default:false}})
const value=ref(null),failed=ref(false)
watch(()=>props.leadId,async lead=>{value.value=null;failed.value=false;if(!lead)return
try{const result=await call('softtrix_calendly.arrival.get_arrival',{lead});if(lead===props.leadId)value.value=result}catch{if(lead===props.leadId)failed.value=true}
},{immediate:true})
</script>
<style scoped>.received-list-date{font-size:10.5px;line-height:13px;color:var(--st-muted,#536b7d);white-space:nowrap}</style>
