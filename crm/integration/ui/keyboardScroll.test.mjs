import assert from 'node:assert/strict'
import {shouldFocusLeadContent} from './keyboardScroll.mjs'
const click={button:0,target:{closest:()=>null}}
assert.equal(shouldFocusLeadContent(click,'CRM Lead'),true)
for(const flag of ['ctrlKey','metaKey','altKey','shiftKey','defaultPrevented'])assert.equal(shouldFocusLeadContent({...click,[flag]:true},'CRM Lead'),false)
assert.equal(shouldFocusLeadContent({...click,target:{closest:()=>({})}},'CRM Lead'),false)
assert.equal(shouldFocusLeadContent(click,'CRM Deal'),false)
assert.equal(shouldFocusLeadContent({...click,button:2},'CRM Lead'),false)
console.log('Content focus respects editable controls, other records and shortcuts')
