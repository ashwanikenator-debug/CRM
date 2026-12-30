"""Preserve imported References ancestry in native reply MIME construction."""
from pathlib import Path
p=Path('/home/frappe/frappe-bench/apps/frappe/frappe/email/doctype/email_queue/email_queue.py')
text=p.read_text()
marker='\t\tif references:\n\t\t\tmail.set_header("References", " ".join(references))'
replacement='''\t\tif references:
\t\t\t# softtrix-imported-reference-chain; direct In-Reply-To stays unchanged.
\t\t\tif self.in_reply_to and frappe.db.has_column("Communication", "custom_original_references"):
\t\t\t\tfrom softtrix_calendly.replies import reference_chain
\t\t\t\treferences = reference_chain(self.in_reply_to, references)
\t\t\tmail.set_header("References", " ".join(references))'''
if 'softtrix-imported-reference-chain' not in text:
    if marker not in text: raise RuntimeError('Native MIME thread builder changed; review patch')
    p.write_text(text.replace(marker,replacement,1))
