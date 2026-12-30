import {Capacitor,CapacitorHttp,CapacitorCookies} from '@capacitor/core';
import {ORIGIN,endpoint,extractCSRF} from './security.mjs';
export class CRMClient{
 constructor(transport=null){this.transport=transport;this.csrf=null;this.user=null;this.onExpired=()=>{}}
 async request(path,{method='GET',data}={}){
  if(!this.transport&&!Capacitor.isNativePlatform())throw Error('Live CRM is available in the native test app only. Browser preview is demo-only; no cross-origin proxy or weakened CORS.');
  const headers={Accept:'application/json'};if(method!=='GET'){headers['Content-Type']='application/json';if(this.csrf)headers['X-Frappe-CSRF-Token']=this.csrf;else if(path!=='/api/method/login')throw Error('Secure session required before writing.')}
  const result=await (this.transport||CapacitorHttp.request)({url:endpoint(path),method,headers,data,connectTimeout:15000,readTimeout:20000,responseType:path==='/crm'?'text':'json'});
  if(result.status===401){this.csrf=null;this.user=null;this.onExpired();throw Error('Session expired. Sign in again; no automatic retry.')}
  if(result.status===403)throw Error('Your CRM role does not permit this action, or the secure request was rejected. No automatic retry.');
  if(result.status<200||result.status>=300)throw Error('CRM request failed ('+result.status+'). No automatic retry.');return result.data;
 }
 async login(email,password){await this.request('/api/method/login',{method:'POST',data:{usr:email,pwd:password}});try{const user=await this.call('frappe.auth.get_logged_user');if(!user||user==='Guest')throw Error('Sign-in was not confirmed');const page=await this.request('/crm');this.csrf=extractCSRF(String(page));this.user=user;return user}catch(error){await this.clearLocal();throw error}}
 async resume(){try{const user=await this.call('frappe.auth.get_logged_user');if(!user||user==='Guest')throw Error('Not signed in');this.csrf=extractCSRF(String(await this.request('/crm')));this.user=user;return user}catch(error){this.csrf=null;this.user=null;this.onExpired();throw Error('Session could not be revalidated. Customer data was cleared; sign in again.')}}
 async clearLocal(){this.csrf=null;this.user=null;if(Capacitor.isNativePlatform())await CapacitorCookies.clearCookies({url:ORIGIN})}
 async logout(){let failure;try{await this.call('logout',{},'POST')}catch(error){failure=error}finally{await this.clearLocal()}if(failure)throw Error('Local session cleared. Server logout could not be confirmed; revoke this session from CRM.')}
 async call(method,args={},verb='GET'){const path='/api/method/'+method;const response=await this.request(path+(verb==='GET'?'?'+new URLSearchParams(Object.fromEntries(Object.entries(args).map(([k,v])=>[k,typeof v==='object'?JSON.stringify(v):v]))):''),{method:verb,data:verb==='POST'?args:undefined});return response.message}
 async list(type,fields=['name'],filters={}){const q=new URLSearchParams({fields:JSON.stringify(fields),filters:JSON.stringify(filters),limit_page_length:'50',order_by:'modified desc'});return (await this.request('/api/resource/'+encodeURIComponent(type)+'?'+q)).data}
 async doc(type,name){return (await this.request('/api/resource/'+encodeURIComponent(type)+'/'+encodeURIComponent(name))).data}
 async update(type,name,data){return(await this.request('/api/resource/'+encodeURIComponent(type)+'/'+encodeURIComponent(name),{method:'PUT',data})).data}
 async create(type,data){return(await this.request('/api/resource/'+encodeURIComponent(type),{method:'POST',data})).data}
}
