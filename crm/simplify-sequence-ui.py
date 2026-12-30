from pathlib import Path
p=Path(__file__).parent/'integration/softtrix_calendly/www/crm_email_automation.html'
s=p.read_text(encoding='utf-8')
s=s.replace('<h1>Email automation</h1>','<h1>Booking email sequence</h1>')
s=s.replace("node('h2',rule.name+' · '+(rule.enabled?'Enabled':'DRAFT / OFF'),section);", "node('h2',({'First email':'1 · Booking confirmation','2h reminder':'2 · Two hours before the call','1h reminder':'3 · One hour before — only if no reply'}[rule.name]||rule.name)+' · '+(rule.enabled?'ON':'OFF'),section);node('p',rule.name==='First email'?'When: a real Calendly booking arrives. Once per booking; reschedules do not repeat it.':rule.name==='2h reminder'?'When: two hours before the meeting. Confirm availability and show the join link.':'When: one hour before the meeting, only after the two-hour email was sent and a verified thread reply check finds no reply. Any prospect reply stops this email; unavailable reply checks block it.',section);")
s=s.replace("node('h3','1 · Edit content and timing',form);", "const edit=node('details',null,form);node('summary','Edit email and timing',edit);")
s=s.replace("node('label','Subject',form)","node('label','Subject',edit)").replace("node('label','Body',form)","node('label','Body',edit)").replace("node('label','Minutes before meeting',form)","node('label','Minutes before meeting',edit)")
s=s.replace("{{time_before}}. Booking details and signature are appended to the first email.',form)","{{time_before}}. Booking details and signature are appended to the first email.',edit)")
s=s.replace("'Save draft — keep OFF',form)","'Save draft — keep OFF',edit)")
s=s.replace("node('h3','2 · Preview a real booking',form);",'').replace("node('h3','3 · Approve and enable future bookings',form);",'')
start=s.index("const row=node('div',null,form);")
end=s.index("const values=()=>",start)
s=s[:start]+"const enabled={checked:!!rule.enabled},approved={checked:!!rule.approved};let previewed=false;const apply=node('button',rule.enabled?'Turn OFF':'Turn ON for future bookings',form);apply.type='button';\n"+s[end:]
s=s.replace("apply.onclick=()=>{perform(async()=>{", "apply.onclick=()=>{if(!rule.enabled&&!previewed){$('result').textContent='Preview this email before turning it ON.';return}if(!confirm(rule.enabled?'Turn this step OFF?':'Turn this step ON for future bookings? Existing bookings will not be enrolled.'))return;enabled.checked=!rule.enabled;approved.checked=enabled.checked||!!rule.approved;perform(async()=>{")
s=s.replace("output.replaceChildren();node('p','PREVIEW ONLY", "previewed=!result.missing.length;output.replaceChildren();node('p','PREVIEW ONLY")
s=s.replace("Rule saved. Pending work for this rule was canceled; no historical enrollment.","Step updated. No email sent; existing bookings were not enrolled.")
s=s.replace('<section><h2>Execution history</h2>','<details class="sequence-log"><summary>Delivery history and diagnostics</summary><section><h2>Execution history</h2>').replace('<p id="empty"></p></section>','<p id="empty"></p></section></details>')
s=s.replace('<h2>Gary’s signature</h2>','<h2>Signature</h2>')
p.write_text(s,encoding='utf-8')
