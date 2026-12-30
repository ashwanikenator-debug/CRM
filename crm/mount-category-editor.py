from pathlib import Path
root=Path(__file__).parent
p=root/'integration/softtrix_calendly/www/crm_email_automation.html'
s=p.read_text(encoding='utf-8')
assert 'section.dataset.rule=rule.name' in s
if 'function renderCategoryEditor(' not in s:
    anchor="$('pause').onclick="
    assert anchor in s
    s=s.replace(anchor,(root/'integration/ui/category-editor.js').read_text(encoding='utf-8')+'\n'+anchor,1)
if 'renderCategoryEditor(data.category_template);' not in s:
    anchor="$('jobs').replaceChildren();"
    assert anchor in s
    s=s.replace(anchor,'renderCategoryEditor(data.category_template);'+anchor,1)
s=s.replace("node('summary','Edit email and timing',edit)","node('summary',rule.kind==='Welcome'?'Default email · Edit (other categories)':'Edit email and timing',edit)")
p.write_text(s,encoding='utf-8')
