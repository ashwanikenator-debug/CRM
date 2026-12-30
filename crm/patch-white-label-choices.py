from pathlib import Path
import os
root=Path(os.environ.get('SOFTTRIX_BENCH','/home/frappe/frappe-bench'));src=root/'apps/crm/frontend/src'
(src/'utils/whiteLabelChoices.mjs').write_text((Path(__file__).parent/'integration/ui/whiteLabelChoices.mjs').read_text(encoding='utf-8'))
p=src/'components/Controls/HtmlControl.vue';text=p.read_text()
if 'verifiedCalendlyHTML' not in text:
 text=text.replace('<script setup>',"<script setup>\nimport { verifiedCalendlyHTML } from '@/utils/whiteLabelChoices.mjs'",1)
 assert 'return sanitizeHTML(props.html)' in text
 text=text.replace('return sanitizeHTML(props.html)','return sanitizeHTML(verifiedCalendlyHTML(props.html))');p.write_text(text)
p=src/'components/SofttrixCalendlyMain.vue';text=(Path(__file__).parent/'integration/ui/SofttrixCalendlyMain.vue').read_text(encoding='utf-8');p.write_text(text)

(root/'.softtrix-member-build-needed').touch()
