export const WHITE_LABEL_EVENT='Free White Label SEO Consultation for Agencies';
export const SUPPORT_QUESTION='Where does your agency need support?';
export const SUPPORT_CHOICES=Object.freeze(['Lead Generation','White Label SEO Delivery','Both']);
export function verifiedChoices(event,question){return event===WHITE_LABEL_EVENT&&question===SUPPORT_QUESTION?[...SUPPORT_CHOICES]:[]}
export function displayQuestion(event,question){return verifiedChoices(event,question).length?question+' ('+SUPPORT_CHOICES.join(' / ')+')':question}
export function websiteAnswerURL(question,answer){
 if(!/website|\burl\b/i.test(question||'')||typeof answer!=='string')return '';
 const value=answer.trim();if(!value||/\s/.test(value))return '';
 try{const url=new URL(value.includes('://')?value:'https://'+value);if(!['http:','https:'].includes(url.protocol)||url.username||url.password||!url.hostname.includes('.')||!/^[a-z0-9.-]+$/i.test(url.hostname))return '';return url.href}catch{return ''}
}
export function verifiedCalendlyHTML(source){
 if(typeof DOMParser==='undefined'||!source.includes('Original booking questions and answers'))return source;
 const doc=new DOMParser().parseFromString(source,'text/html');let changed=false;
 for(const article of doc.querySelectorAll('article')){
  for(const li of article.querySelectorAll('li')){const paragraphs=li.querySelectorAll('p');if(paragraphs.length<2)continue;const answer=paragraphs[1];if(answer.querySelector('a'))continue;const url=websiteAnswerURL(paragraphs[0].textContent,answer.textContent);if(url){const link=doc.createElement('a');link.href=url;link.target='_blank';link.rel='noopener noreferrer';link.textContent=answer.textContent;answer.replaceChildren(link);changed=true}}
  if(article.querySelector('h3')?.textContent!==WHITE_LABEL_EVENT)continue;
  for(const li of article.querySelectorAll('li')){
   if(li.querySelector('p')?.textContent!==SUPPORT_QUESTION||li.querySelector('[data-verified-choices]'))continue;
   li.querySelector('p').textContent=displayQuestion(WHITE_LABEL_EVENT,SUPPORT_QUESTION);changed=true;
  }
 }
 return changed?doc.body.innerHTML:source;
}
