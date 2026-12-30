export const WHITE_LABEL_EVENT='Free White Label SEO Consultation for Agencies';
export const SUPPORT_QUESTION='Where does your agency need support?';
export const SUPPORT_CHOICES=Object.freeze(['Lead Generation','White Label SEO Delivery','Both']);
export function verifiedChoices(event,question){return event===WHITE_LABEL_EVENT&&question===SUPPORT_QUESTION?[...SUPPORT_CHOICES]:[]}
export function displayQuestion(event,question){return verifiedChoices(event,question).length?question+' ('+SUPPORT_CHOICES.join(' / ')+')':question}
export function verifiedCalendlyHTML(source){
 if(typeof DOMParser==='undefined'||!source.includes(WHITE_LABEL_EVENT)||!source.includes(SUPPORT_QUESTION))return source;
 const doc=new DOMParser().parseFromString(source,'text/html');let changed=false;
 for(const article of doc.querySelectorAll('article')){
  if(article.querySelector('h3')?.textContent!==WHITE_LABEL_EVENT)continue;
  for(const li of article.querySelectorAll('li')){
   if(li.querySelector('p')?.textContent!==SUPPORT_QUESTION||li.querySelector('[data-verified-choices]'))continue;
   li.querySelector('p').textContent=displayQuestion(WHITE_LABEL_EVENT,SUPPORT_QUESTION);changed=true;
  }
 }
 return changed?doc.body.innerHTML:source;
}
