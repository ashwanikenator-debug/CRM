// Header initialization only. Deliberately never reads or writes message content.
export function initializeReply(editor, context, { hasDraft = false, explicit = false } = {}) {
  if (!context?.ok) return false
  if (!explicit && (hasDraft || editor.inReplyTo)) return false
  editor.inReplyTo = context.in_reply_to
  editor.subject = context.subject
  editor.toEmails = [...context.to]
  editor.replyAddresses = [...context.reply_addresses]
  editor.cc = editor.bcc = false
  editor.ccEmails = []
  editor.bccEmails = []
  return true
}
