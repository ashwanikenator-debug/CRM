from pathlib import Path
root=Path('/home/frappe/frappe-bench')
source=Path('/workspace/integration/ui/replyDraft.mjs').read_text()
target=root/'apps/crm/frontend/src/utils/softtrixReplyDraft.mjs'
changed=not target.exists() or target.read_text()!=source
if changed: target.write_text(source)
p=root/'apps/crm/frontend/src/components/CommunicationArea.vue'
text=p.read_text()
if 'softtrix-reply-draft-notice' not in text:
    marker='    <EmailEditor\n      ref="newEmailEditor"'
    banner='''    <div v-if="doctype === 'CRM Lead'" class="mx-4 my-2 rounded border p-3 text-sm" data-softtrix-reply-draft-notice>
      <p>{{ replyModeMessage || 'Existing composer content is preserved. Choose the latest email thread explicitly if needed.' }}</p>
      <button type="button" class="mt-2 underline" :disabled="switchingReply" @click="replyToLatestKeepingBody()">{{ switchingReply ? 'Loading thread…' : 'Reply to latest email — keep draft body' }}</button>
    </div>
'''
    if marker not in text: raise RuntimeError('Composer editor mount changed; review draft notice patch')
    text=text.replace(marker,banner+marker,1)
    text=text.replace('<script setup>','<script setup>\nimport { initializeReply } from \'@/utils/softtrixReplyDraft.mjs\'',1)
    start=text.index('async function toggleEmailBox() {')
    end=text.index('\nfunction composeNewEmail()',start)
    replacement='''const replyModeMessage = ref('')
const switchingReply = ref(false)

async function toggleEmailBox() {
  if (showEmailBox.value) { showEmailBox.value = false; return }
  const lead = doc.value.name
  const editor = newEmailEditor.value
  if (props.doctype === 'CRM Lead') {
    const context = await call('softtrix_calendly.replies.get_reply_context', {lead})
    if (doc.value.name !== lead) return
    const initialized = initializeReply(editor, context, {hasDraft: hasDraft.value})
    replyModeMessage.value = initialized
      ? 'Replying to the latest recorded email. Original subject and thread selected.'
      : context.ok
        ? 'Existing saved or edited draft / chosen reply preserved. Its subject and thread were not automatically replaced.'
        : 'No recorded email thread is available. This is a new email.'
  }
  showCommentBox.value = false
  showEmailBox.value = true
}

async function replyToLatestKeepingBody() {
  if (switchingReply.value) return
  const lead = doc.value.name
  switchingReply.value = true
  try {
    const context = await call('softtrix_calendly.replies.get_reply_context', {lead})
    if (doc.value.name !== lead) return
    if (initializeReply(newEmailEditor.value, context, {hasDraft: hasDraft.value, explicit: true})) {
      replyModeMessage.value = 'Subject, recipients and reply thread updated to the latest email. Your draft body was kept unchanged.'
    } else {
      replyModeMessage.value = context.message || 'No external email thread is available.'
    }
  } catch {
    replyModeMessage.value = 'Could not load the latest thread. Your draft was not changed.'
  } finally { switchingReply.value = false }
}
'''
    text=text[:start]+replacement+text[end:]
    p.write_text(text);changed=True
if changed: (root/'.softtrix-member-build-needed').touch()
