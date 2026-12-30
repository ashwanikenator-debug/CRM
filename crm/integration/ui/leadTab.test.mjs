import assert from 'node:assert/strict'
import {leadTab} from './leadTab.mjs'
const tabs=['data','activity','emails','comments','calls','tasks','notes','attachments','recordings'].map(value=>({value}))
assert.equal(leadTab('',tabs),'data')
assert.equal(leadTab('#activity',tabs),'activity')
assert.equal(leadTab('#emails',tabs),'emails')
assert.equal(leadTab('#recordings',tabs),'recordings')
assert.equal(leadTab('#unknown',tabs),'data')
// A new lead without a hash cannot inherit the previous lead's Activity selection.
assert.equal(leadTab('',tabs),'data')
console.log('Lead tab defaults and explicit navigation passed')
