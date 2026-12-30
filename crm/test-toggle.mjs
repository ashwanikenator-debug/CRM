import fs from 'node:fs';import assert from 'node:assert/strict';
const source=fs.readFileSync(new URL('./integration/softtrix_calendly/www/crm_email_automation.html',import.meta.url),'utf8');
const code=source.slice(source.indexOf('apply.onclick=')+14,source.indexOf('form.onsubmit='));
async function run({missing=[],confirmValue=true,fail=false,enabled=false}){
 const calls=[],feedback={},button={textContent:enabled?'ON':'OFF'};let drawn=false,error;
 const api=async(name)=>{calls.push(name);if(fail)throw Error('Fixture request failed');return name==='preview'?{missing,subject:'Approved fixture subject'}:{rules:[{enabled:!enabled}]}};
 const perform=async action=>{try{await action()}catch(e){error=e}};
 const dollar=id=>id==='booking'?{selectedOptions:[{value:'fixture',dataset:{lead:'fixture'}}]}:{};
 const callback=new Function('perform','apply','feedback','rule','$','api','values','confirm','draw','return '+code)(perform,button,feedback,{enabled,approved:enabled},dollar,api,()=>({}),()=>confirmValue,()=>drawn=true);
 await callback();return{calls,drawn,error,feedback,button};
}
let result=await run({});assert.deepEqual(result.calls,['save_rule']);assert(result.drawn);assert.equal(result.button.textContent,'OFF');
result=await run({missing:['join_url'],confirmValue:false});assert.deepEqual(result.calls,['save_rule']);assert(result.drawn);
result=await run({fail:true});assert(!result.drawn&&result.error);
result=await run({enabled:true});assert.deepEqual(result.calls,['save_rule']);assert(result.drawn);
assert(source.includes("apply.setAttribute('role','switch')")&&source.includes("apply.setAttribute('aria-checked'"));
console.log('PASS isolated toggle flow: fresh ON without preview/modal, server-confirmed draw only, failure preserves state, OFF, native accessible switch; no network');
