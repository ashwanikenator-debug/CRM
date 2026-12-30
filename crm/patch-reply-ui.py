from pathlib import Path
root=Path('/home/frappe/frappe-bench')
area=root/'apps/crm/frontend/src/components/Activities/EmailArea.vue'
text=area.read_text()
if 'softtrix_calendly.replies.get_reply_context' not in text:
    start=text.index('function reply(email, reply_all = false) {')
    end=text.index('  let repliedMessage =',start)
    replacement='''async function reply(email, reply_all = false) {
  const context = await call('softtrix_calendly.replies.get_reply_context', {communication: props.activity.name, reply_all})
  if (!context.ok) { toast.error(context.message || 'No external recipient found'); return }
  emailBox.openEmailBox()
  let editor = emailBox.editor
  let message = email.content
  editor.replyAddresses = context.reply_addresses
  editor.inReplyTo = context.in_reply_to
  editor.toEmails = context.to
  editor.subject = context.subject
  editor.cc = !!context.cc.length
  editor.bcc = false
  editor.ccEmails = context.cc
  editor.bccEmails = []
'''
    area.write_text(text[:start]+replacement+text[end:])
    (root/'.softtrix-member-build-needed').touch()
area=root/'apps/crm/frontend/src/components/CommunicationArea.vue'
text=area.read_text()
if 'softtrix_calendly.replies.get_reply_context' not in text:
    old='''function toggleEmailBox() {
  if (showCommentBox.value) {
    showCommentBox.value = false
  }
  showEmailBox.value = !showEmailBox.value
}'''
    new='''async function toggleEmailBox() {
  if (showEmailBox.value) { showEmailBox.value = false; return }
  const lead = doc.value.name
  const editor = newEmailEditor.value
  // Preserve restored or actively edited drafts; only initialize a fresh reply.
  if (props.doctype === 'CRM Lead' && !hasDraft.value && !editor.inReplyTo && editor.subject === subject.value) {
    const context = await call('softtrix_calendly.replies.get_reply_context', {lead})
    if (doc.value.name !== lead) return
    if (context.ok) {
      editor.inReplyTo = context.in_reply_to
      editor.subject = context.subject
      editor.toEmails = context.to
      editor.replyAddresses = context.reply_addresses
      editor.cc = editor.bcc = false
      editor.ccEmails = []; editor.bccEmails = []
    }
  }
  showCommentBox.value = false
  showEmailBox.value = true
}

function composeNewEmail() {
  if (hasDraft.value) { toast.info('Existing draft preserved. Discard it explicitly before starting a new email.'); openEmailBox(); return }
  const editor = newEmailEditor.value
  editor.inReplyTo = ''; editor.subject = subject.value
  editor.toEmails = doc.value.email ? [doc.value.email] : []
  editor.cc = editor.bcc = false; editor.ccEmails = []; editor.bccEmails = []
  openEmailBox()
}'''
    if old not in text: raise RuntimeError('Native composer changed; review reply patch')
    text=text.replace(old,new,1)
    marker="        @click=\"toggleEmailBox()\"\n      />"
    text=text.replace(marker,marker+'''\n      <Button variant="ghost" :label="__('New email')" @click="composeNewEmail()" />''',1)
    area.write_text(text); (root/'.softtrix-member-build-needed').touch()
