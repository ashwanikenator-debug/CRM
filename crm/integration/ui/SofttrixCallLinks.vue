<template>
  <section ref="panel" class="call-links" aria-label="Call recordings">
    <div class="heading"><div><h2>Call recordings <span v-if="current">({{ current.items.length }})</span></h2><p>Save links from Loom, Drive, YouTube or another service. Recordings stay there.</p></div><button v-if="current?.can_add && !editing" type="button" @click="startAdd">+ Add link</button></div>
    <form v-if="editing" @submit.prevent="save">
      <label>Recording link <input v-model="url" type="url" placeholder="https://…" required autofocus></label>
      <div class="optional"><label>Title (optional)<input v-model="title" maxlength="140" placeholder="e.g. Discovery call"></label><label>Call date (optional)<input v-model="recordedOn" type="date"></label></div>
      <button type="submit" :disabled="busy">{{ busy?'Saving…':'Save link' }}</button><button type="button" class="quiet" :disabled="busy" @click="editing=false">Cancel</button>
    </form>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="links.loading">Loading call links…</p>
    <ul v-else-if="current?.items?.length">
      <li v-for="item in current.items" :key="item.name">
        <div class="link-info"><a :href="safeUrl(item.url)" target="_blank" rel="noopener noreferrer nofollow">{{ item.title || host(item.url) }} ↗</a><p class="url">{{ item.url }}</p><small>{{ item.recorded_on?'Call date: '+item.recorded_on:'Added: '+item.creation }}<span v-if="item.from_original_lead"> · Original lead recording</span></small></div>
        <div v-if="item.can_edit" class="actions"><button type="button" class="quiet" :disabled="busy" @click="startEdit(item)">Edit</button><button type="button" class="quiet" :disabled="busy" @click="remove(item)">Delete</button></div>
      </li>
    </ul>
    <p v-else-if="!links.loading" class="empty">No call recording links saved yet. Add another link for each call.</p>
  </section>
</template>
<script setup>
import { computed,ref,watch,nextTick } from 'vue'
import { createResource,call } from 'frappe-ui'
const props=defineProps({recordType:{type:String,required:true},recordName:{type:String,required:true}})
const links=createResource({url:'softtrix_calendly.call_links.list_links'})
const current=computed(()=>links.data?.reference_name===props.recordName && links.data?.reference_doctype===props.recordType?links.data:null)
const editing=ref(false),editId=ref(null),url=ref(''),title=ref(''),recordedOn=ref(''),busy=ref(false),error=ref('')
const panel=ref(null)
watch(()=>[props.recordType,props.recordName],async ()=>{editing.value=false;error.value='';if(props.recordName){load();await nextTick();panel.value?.parentElement?.scrollTo({top:0,behavior:'instant'})}},{immediate:true})
function params(){return {reference_doctype:props.recordType,reference_name:props.recordName}}
async function load(){try{await links.submit(params())}catch{error.value='Call links could not be loaded. Check access and try again.'}}
function safeUrl(value){try{const parsed=new URL(value);return ['https:','http:'].includes(parsed.protocol)?value:undefined}catch{return undefined}}
function host(value){try{return new URL(value).hostname}catch{return 'Recording link'}}
function startAdd(){editId.value=null;url.value='';title.value='';recordedOn.value='';error.value='';editing.value=true}
function startEdit(item){editId.value=item.name;url.value=item.url;title.value=item.title || '';recordedOn.value=item.recorded_on || '';error.value='';editing.value=true}
async function save(){
  if(busy.value)return
  if(!safeUrl(url.value)){error.value='Use a complete http or https URL.';return}
  const record=props.recordName;busy.value=true;error.value=''
  try{await call('softtrix_calendly.call_links.'+(editId.value?'edit_link':'add_link'),{...params(),link_id:editId.value || undefined,url:url.value,title:title.value,recorded_on:recordedOn.value || null});
    if(record===props.recordName){editing.value=false;await load()}
  }catch(e){if(record===props.recordName)error.value=e?.messages?.[0] || 'Link could not be saved. Check the URL and write access.'}finally{busy.value=false}
}
async function remove(item){
  if(busy.value || !window.confirm('Delete this saved call link? The external recording will not be deleted.'))return
  const record=props.recordName;busy.value=true;error.value=''
  try{await call('softtrix_calendly.call_links.delete_link',{...params(),link_id:item.name});if(record===props.recordName)await load()}
  catch{if(record===props.recordName)error.value='Link could not be deleted. Check write access.'}finally{busy.value=false}
}
</script>
<style scoped>
.call-links{margin:20px 20px 0;padding:20px 24px;border:1px solid #dce4ea;border-radius:10px;background:white;flex-shrink:0;color:#172b3a}.heading{display:flex;justify-content:space-between;gap:16px;align-items:center}h2{font-size:18px;font-weight:650}p,small{font-size:12px;line-height:1.5;color:#647787;margin-top:5px}button{padding:7px 12px;border:1px solid #cbd7e0;border-radius:6px;background:#f5f9fb;font-size:13px;white-space:nowrap}button:disabled{opacity:.5}.quiet{background:white;margin-left:6px}.empty{margin-top:14px}form{margin-top:18px;padding-top:16px;border-top:1px solid #e5ebef}label{display:block;font-size:12px;font-weight:550;margin-bottom:12px}input{display:block;border:1px solid #cbd7e0;border-radius:5px;padding:8px;margin-top:5px;width:100%;font-size:14px}.optional{display:grid;grid-template-columns:2fr 1fr;gap:16px}ul{list-style:none;padding:0;margin-top:12px}li{display:flex;justify-content:space-between;gap:16px;border-top:1px solid #e5ebef;padding:14px 0}.link-info{min-width:0}a{font-size:15px;font-weight:600;text-decoration:underline;color:#145c8d;overflow-wrap:anywhere}.url{white-space:pre-wrap;overflow-wrap:anywhere}.actions{display:flex;align-items:flex-start}.error{color:#b42318}small{display:block}@media(max-width:700px){.call-links{margin:12px 12px 0;padding:16px}.optional{grid-template-columns:1fr}li{flex-direction:column}}
</style>
