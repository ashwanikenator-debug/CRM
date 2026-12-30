<template>
  <section ref="panel" v-if="bookings.length" class="calendly-main" aria-label="Calendly booking and original answers">
    <div class="panel-heading">
      <div><span class="eyebrow">CALENDLY BOOKING</span><h2>{{ current.event_type || 'Booking details' }}</h2></div>
      <button type="button" @click="$emit('activity')">Open Activity →</button>
    </div>
    <dl class="facts">
      <div><dt>Lead status</dt><dd>{{ doc.status || 'Unavailable' }}</dd></div>
      <div><dt>Booking status</dt><dd>{{ current.booking_status || 'Unavailable' }}</dd></div>
      <div><dt>Website</dt><dd><a v-if="safeWebsite" :href="safeWebsite" target="_blank" rel="noopener noreferrer">{{ safeWebsite }}</a><span v-else>Not provided as a valid URL</span></dd></div>
      <div><dt>Campaign (UTM)</dt><dd>{{ current.campaign || 'Unavailable' }}</dd></div>
      <div><dt>Source (UTM)</dt><dd>{{ current.source || 'Unavailable' }}</dd></div>
      <div><dt>{{ current.country_label || 'Country' }}</dt><dd>{{ current.country || 'Unavailable' }}</dd><small>{{ current.country_basis }}</small></div>
      <div class="meeting"><dt>Meeting</dt><dd>{{ meetingTime(current.start_time) }} — {{ meetingTime(current.end_time) }}</dd><small>Invitee timezone: {{ current.timezone || 'Unavailable' }}. ISO meeting times are shown in Asia/Kolkata.</small></div>
    </dl>
    <h3 class="answers-title">Original questions & answers</h3>
    <ol class="answers">
      <li v-for="(qa,index) in current.questions" :key="index" :class="{'need-answer':qa===priority}">
        <div v-if="qa===priority" class="eyebrow">MAIN NEED · ORIGINAL ANSWER</div>
        <div class="question"><span class="question-number">{{ index+1 }}</span><h4>{{ displayQuestion(current.event_type,qa.question) }}</h4></div>
        <p><a v-if="websiteAnswerURL(qa.question,qa.answer)" :href="websiteAnswerURL(qa.question,qa.answer)" target="_blank" rel="noopener noreferrer">{{ qa.answer }}</a><template v-else>{{ qa.answer }}</template></p>
      </li>
    </ol>
    <section class="mail-history" aria-label="Email history and synchronization">
      <div class="panel-heading"><h3>Email conversation</h3><button v-if="currentMail?.can_sync" type="button" :disabled="syncing" @click="syncEmails">{{ syncing?'Synchronizing…':'Sync emails' }}</button></div>
      <p v-if="currentMail?.counts"><strong><span :class="{'sent-positive':currentMail.counts.sent > 0}">Recorded sent: {{ currentMail.counts.sent }}</span> · <span :class="{'received-zero':currentMail.last_sync && currentMail.counts.received === 0}">Recorded received: {{ currentMail.counts.received }}</span> · Total: {{ currentMail.counts.total }}</strong><br>
        Sent replies: {{ currentMail.counts.sent_replies }} · Received replies: {{ currentMail.counts.received_replies }} <span class="mail-scope">(thread headers / linked parent only; scoped history)</span></p>
      <p v-if="currentMail && !currentMail.last_sync" class="mail-scope">Sync incomplete / not run. Counts cover recorded messages only; received-history completeness is unknown.</p>
      <details class="mail-scope"><summary>Sync scope & result</summary><p>{{ currentMail?.scope || 'Not synchronized yet. Sync reads Inbox + Sent for this lead, last 7 IST calendar days only.' }}</p><p v-if="currentMail?.last_sync">Last sync: {{ currentMail.last_sync }} · {{ currentMail.result }}</p><p v-if="currentMail?.counts?.without_reply_headers">{{ currentMail.counts.without_reply_headers }} sent message(s) have no reply-linkage headers and are not counted as confirmed replies.</p></details>
      <p v-if="syncMessage" role="status">{{ syncMessage }}</p>
      <p v-if="mail.loading">Loading linked email history…</p>
      <template v-else-if="currentMail?.messages?.length">
        <p class="last-conversation"><strong>Last conversation:</strong> {{ direction(currentMail.messages[0]) }} · {{ currentMail.messages[0].communication_date }}<br>{{ currentMail.messages[0].subject }}</p>
        <details v-for="message in currentMail.messages" :key="message.name" class="message">
          <summary><strong>{{ direction(message) }}</strong> · {{ message.communication_date }} — {{ message.subject }}</summary>
          <p class="mail-scope">{{ message.custom_history_source || 'Native CRM email record' }}</p>
          <HtmlControl :html="message.content" />
        </details>
      </template>
      <p v-else>No linked email messages in the synchronized scope. This does not establish lifetime contact history.</p>
    </section>

    <details v-if="bookings.length>1" class="history">
      <summary>Earlier bookings ({{ bookings.length-1 }})</summary>
      <article v-for="(booking,idx) in bookings.slice(1)" :key="idx">
        <h3>{{ booking.event_type }}</h3><p>{{ booking.booking_status }} · {{ meetingTime(booking.start_time) }}</p>
        <ol class="answers"><li v-for="(qa,n) in booking.questions" :key="n"><h4>{{ n+1 }}. {{ qa.question }}</h4><p><a v-if="websiteAnswerURL(qa.question,qa.answer)" :href="websiteAnswerURL(qa.question,qa.answer)" target="_blank" rel="noopener noreferrer">{{ qa.answer }}</a><template v-else>{{ qa.answer }}</template></p></li></ol>
      </article>
    </details>
  </section>
</template>
<script setup>
import { computed, ref, watch, nextTick } from 'vue'
import { displayQuestion, websiteAnswerURL } from '@/utils/whiteLabelChoices.mjs'
import { createResource, call } from 'frappe-ui'
import HtmlControl from '@/components/Controls/HtmlControl.vue'
const props=defineProps({doc:{type:Object,required:true},leadId:{type:String,required:true}})
const emit=defineEmits(['activity','synced'])
const syncing=ref(false),syncMessage=ref('')
const mail=createResource({url:'softtrix_calendly.mail_history.get_history'})
const currentMail=computed(()=>mail.data?.lead===props.leadId?mail.data:null)
watch(currentMail,(value)=>{if(value?.summary && props.doc.name===props.leadId)Object.assign(props.doc,value.summary)})
watch(()=>props.leadId,(lead)=>{syncMessage.value='';if(lead)mail.submit({lead})},{immediate:true})
function direction(message){return message.sent_or_received==='Sent'?(message.confirmed_sent?'Sent':'Outgoing (send unverified)'):'Received'}
async function syncEmails(){
  if(syncing.value)return
  const lead=props.leadId;syncing.value=true;syncMessage.value=''
  try{const result=await call('softtrix_calendly.mail_history.sync_lead',{lead});
    if(lead!==props.leadId)return
    syncMessage.value=result.message;await mail.submit({lead});emit('synced')
  }catch{if(lead===props.leadId)syncMessage.value='Sync could not complete. No sending was requested.'}
  finally{syncing.value=false}
}
const bookings=computed(()=>{if(props.doc.name!==props.leadId)return [];try {const data=JSON.parse(props.doc.custom_calendly_main_data || '[]'); return Array.isArray(data)?data:[]}catch{return []}})
const current=computed(()=>bookings.value[0] || {})
const panel=ref(null)
let openedLead=null
// Once per opened lead only. Task/email refreshes and explicit activity jumps
// must not pull the user back to the top of the booking.
watch([()=>props.doc.name,()=>bookings.value.length],async ([name,count])=>{
  if (!name || !count || name===openedLead) return
  openedLead=name
  await nextTick()
  requestAnimationFrame(()=>panel.value?.parentElement?.scrollTo({top:0,behavior:'instant'}))
},{immediate:true})
const priority=computed(()=>(current.value.questions || []).find(q=>/improve/i.test(q.question || '')))
const safeWebsite=computed(()=>{try {const url=new URL(props.doc.website);return ['http:','https:'].includes(url.protocol)?url.href:null}catch{return null}})
function meetingTime(value){
  if (!value) return 'Unavailable'
  if (!/^\d{4}-\d{2}-\d{2}T/.test(value)) return value
  const date=new Date(value); if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('en-IN',{dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Kolkata'}).format(date)
}
</script>
<style scoped>
.calendly-main{margin:20px;padding:24px;border:1px solid #dce4ea;border-radius:12px;background:#fff;color:#172b3a;flex-shrink:0;overflow-wrap:anywhere}
.panel-heading{display:flex;justify-content:space-between;align-items:flex-start;gap:16px}.eyebrow{font-size:11px;font-weight:700;letter-spacing:.08em;color:#526b7c}
h2{font-size:22px;line-height:1.35;font-weight:650;margin-top:6px}.panel-heading button{border:1px solid #cfdae2;border-radius:6px;padding:7px 10px;font-size:12px;white-space:nowrap;background:#f7fafc}
.facts{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px 24px;margin:24px 0}.facts dt{color:#617383;font-size:12px;margin-bottom:4px}.facts dd{font-size:14px;line-height:1.5;font-weight:550;white-space:pre-wrap}.facts small{display:block;color:#697b88;line-height:1.4;margin-top:4px;font-size:11px}.facts a{color:#145c8d;text-decoration:underline}.meeting{grid-column:1/-1}
.priority{padding:18px;background:#eef7f8;border-left:4px solid #287d87;border-radius:6px;margin:22px 0}.priority h3{font-weight:600;font-size:14px;margin:8px 0}.priority p{font-size:18px;line-height:1.6;white-space:pre-wrap}
.answers-title{font-size:17px;font-weight:650;margin:26px 0 12px}.answers{list-style:none;padding:0;margin:0}.answers li{padding:18px 0;border-top:1px solid #e5ebef}.question{display:flex;gap:10px;align-items:flex-start}.question-number{border-radius:50%;background:#eef2f5;min-width:24px;text-align:center;font-size:12px;line-height:24px}.answers h4{font-size:14px;line-height:1.6;font-weight:650;white-space:pre-wrap}.answers p{font-size:15px;line-height:1.7;margin:8px 0 0 34px;white-space:pre-wrap}.need-answer{background:#f7fbfb}.history{margin-top:20px}.history summary{cursor:pointer;font-weight:600}.history article{margin-top:18px}
.mail-history{margin:20px 0;padding:18px;border:1px solid #dce4ea;border-radius:8px}.mail-history h3{font-size:17px;font-weight:650}.mail-scope{font-size:12px;color:#617383;line-height:1.5;margin:8px 0}.last-conversation{font-size:14px;line-height:1.7;margin:14px 0;white-space:pre-wrap}.message{padding:12px 0;border-top:1px solid #e5ebef}.message summary{cursor:pointer;line-height:1.6;white-space:pre-wrap}.message :deep(.html-control){margin-top:16px;overflow-wrap:anywhere}
@media(max-width:1000px){.facts{grid-template-columns:repeat(2,minmax(0,1fr))}.panel-heading{flex-direction:column}.calendly-main{margin:12px;padding:18px}}@media(max-width:600px){.facts{grid-template-columns:1fr}}
.sent-positive{color:#16703b}.received-zero{color:#b42318}
</style>

