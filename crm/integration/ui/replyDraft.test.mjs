import assert from 'node:assert/strict'
import { initializeReply } from './replyDraft.mjs'
const context={ok:true,in_reply_to:'actual-parent',subject:'Re: Original subject',to:['prospect@example.invalid'],reply_addresses:['sales@example.invalid','prospect@example.invalid']}
// Independent mock keys: the real browser's shared persisted draft is never accessed.
const drafts=new Map([['restored-fixture',{body:'Existing draft stays exact',subject:'Old record subject',inReplyTo:''}],['fresh-fixture',{body:'',subject:'Default record subject',inReplyTo:''}]])
const fresh=drafts.get('fresh-fixture')
assert.equal(initializeReply(fresh,context),true)
assert.equal(fresh.subject,'Re: Original subject')
assert.equal(fresh.inReplyTo,'actual-parent')
assert.equal(fresh.body,'')
const restored=drafts.get('restored-fixture')
assert.equal(initializeReply(restored,context,{hasDraft:true}),false)
assert.equal(restored.subject,'Old record subject')
assert.equal(restored.body,'Existing draft stays exact')
assert.equal(initializeReply(restored,context,{hasDraft:true,explicit:true}),true)
assert.equal(restored.subject,'Re: Original subject')
assert.equal(restored.inReplyTo,'actual-parent')
assert.equal(restored.body,'Existing draft stays exact')
assert.deepEqual(restored.toEmails,['prospect@example.invalid'])
console.log('PASS independent fresh/restored states; automatic draft preservation; explicit subject/thread switch keeps body')
