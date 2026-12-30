<template>
  <div class="segment-wrap" @click.stop>
    <span class="business-segment" :class="tone" :title="value?.basis || 'Loading category'">{{ value?.label || (failed?'Category unavailable':'…') }}</span>
    <button v-if="editable && value?.can_edit && !editing" class="segment-edit" type="button" @click="editing=true;draft=value.override">Edit category</button>
    <form v-if="editable && editing" @submit.prevent="save">
      <label>Category override <input v-model="draft" maxlength="60" placeholder="Clear to use mapping rules"></label>
      <button type="submit" :disabled="busy">Save</button><button type="button" @click="editing=false">Cancel</button>
      <p>Leave blank to classify from verified event/campaign rules.</p>
    </form>
    <a v-if="editable && value?.can_configure" class="segment-edit" href="/crm_segments" target="_blank" rel="noopener noreferrer">Category rules ↗</a>
    <p v-if="failed && editable" role="status">Category could not be loaded or saved. Check access and retry.</p>
  </div>
</template>
<script setup>
import {computed,ref,watch} from 'vue'
import {call} from 'frappe-ui'
const props=defineProps({leadId:{type:String,required:true},editable:{type:Boolean,default:false}})
const value=ref(null),failed=ref(false),editing=ref(false),draft=ref(''),busy=ref(false)
const tone=computed(()=>({jewellery:'segment-jewellery',supplements:'segment-supplements',liquor:'segment-liquor',alcohol:'segment-liquor','white label':'segment-white-label','white label seo':'segment-white-label'}[value.value?.label?.toLowerCase()] || 'segment-neutral'))
watch(()=>props.leadId,async lead=>{value.value=null;failed.value=false;editing.value=false
  if(!lead)return
  try{const result=await call('softtrix_calendly.segments.get_segment',{lead});if(lead===props.leadId)value.value=result}catch{if(lead===props.leadId)failed.value=true}
},{immediate:true})
async function save(){if(busy.value)return;const lead=props.leadId;busy.value=true;failed.value=false
  try{const result=await call('softtrix_calendly.segments.set_override',{lead,category:draft.value});if(lead===props.leadId){value.value=result;editing.value=false}}
  catch{failed.value=true}finally{busy.value=false}
}
</script>
<style scoped>
.segment-wrap{display:flex;align-items:center;flex-wrap:wrap;gap:6px;min-width:0}.business-segment{display:inline-block;max-width:100%;overflow-wrap:anywhere;border-radius:4px;padding:2px 6px;font-size:10px;line-height:1.3;font-weight:650;border:1px solid transparent;letter-spacing:.01em}.segment-jewellery{color:#6b3f88;background:#f3eaf8;border-color:#e6d7ef}.segment-supplements{color:#176047;background:#e6f4ed;border-color:#cde6d9}.segment-liquor{color:#815215;background:#fff3d8;border-color:#efdbac}.segment-neutral{color:#4c6173;background:#edf1f5;border-color:#dae2e9}.segment-edit{font-size:11px;color:var(--st-accent,#146c70);text-decoration:underline;padding:1px 3px}form{width:100%;padding:12px;background:var(--st-soft,#f5f8fb);border:1px solid var(--st-line,#dce5ed);border-radius:6px;font-size:12px}input{display:block;margin:6px 0;padding:6px;border:1px solid var(--st-line,#dce5ed);border-radius:4px;color:var(--st-ink,#20374a);background:var(--st-card,#fff)}form button{margin-right:8px;text-decoration:underline}p{font-size:11px;margin-top:6px}
</style>
<style scoped>
.segment-white-label{color:#244e8c;background:#eaf0fc;border-color:#cbd9ef}
</style>

