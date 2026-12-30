from pathlib import Path
p=Path(__file__).parent/'integration/softtrix_calendly/www/crm_email_automation.html'
s=p.read_text(encoding="utf-8")
s=s.replace("const form=node('form',null,section);","const form=node('form',null,section);node('h3','1 · Edit content and timing',form);")
s=s.replace("const row=node('div',null,form);","const save=node('button',rule.enabled?'Save content — keep current status':'Save draft — keep OFF',form);save.type='submit';node('h3','2 · Preview a real booking',form);node('p','Choose a booking above. Preview never sends an email.',form);const preview=node('button','Preview email — no sending',form);preview.type='button';const output=node('div',null,form);node('h3','3 · Approve and enable future bookings',form);const row=node('div',null,form);")
s=s.replace("const save=node('button','Save rule',form);save.type='submit';const preview=node('button','Preview selected booking',form);preview.type='button';const output=node('div',null,section);","const apply=node('button','Apply approval and ON / OFF',form);apply.type='button';node('p','Content saving keeps the current ON / OFF status. Only this explicit action applies the switches. Global STOP overrides every rule.',form);")
s=s.replace("form.onsubmit=event=>{event.preventDefault();perform(async()=>{","apply.onclick=()=>{perform(async()=>{")
s=s.replace("preview.onclick=()=>perform", "form.onsubmit=event=>{event.preventDefault();perform(async()=>{draw(await api('save_rule',{...values(),enabled:rule.enabled,approved:rule.approved}));$('result').textContent='Content saved. ON / OFF unchanged. No email sent.'})};\npreview.onclick=()=>perform")
s=s.replace("booking.lead+' · '+booking.meeting_name+' · '+booking.booking_status","(booking.display_label||booking.lead)+' · '+booking.booking_status")
s=s.replace('</style>', '.automation-admin h3{font-size:15px;font-weight:650;color:#126d72;margin:24px 0 12px;padding-top:14px;border-top:1px solid #dde7ed}.automation-admin form>button[type=button]{background:white;color:#126d72}.automation-admin .control{border-left:5px solid #126d72}.automation-admin section{box-shadow:0 2px 7px #20374a08}</style>')
p.write_text(s,encoding="utf-8")
