"""Offline, no-network checks for the draft-only Wishes contract."""
import ast,html,importlib.util,json,sys,types,unittest
from pathlib import Path
p=Path(__file__).parent/'integration/softtrix_calendly/wishes.py'
class WishesTests(unittest.TestCase):
 def test_no_delivery_capability(self):
  s=p.read_text(encoding='utf-8');tree=ast.parse(s)
  names={n.name for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
  self.assertTrue({'get_state','save_campaign','preview_campaign'}<=names)
  self.assertFalse({'send_campaign','deliver_one','stop_campaign'}&names)
  for node in ast.walk(tree):
   if isinstance(node,ast.Attribute):self.assertNotIn(node.attr,('enqueue','smtp_send','sendmail','send_message'))
 def test_validation_escaping_audience(self):
  fake=types.ModuleType('frappe');fake.whitelist=lambda *a,**k:lambda f:f
  fake.throw=lambda s:(_ for _ in ()).throw(ValueError(s));fake.only_for=lambda r:None
  fake.utils=types.SimpleNamespace(validate_email_address=lambda s,throw=False:'@' in s)
  fake.db=types.SimpleNamespace(exists=lambda *a:False,get_value=lambda *a:'')
  leads={'a':types.SimpleNamespace(email='one@example.invalid',first_name='<Alex>',check_permission=lambda r:None),'b':types.SimpleNamespace(email='one@example.invalid',first_name='Other',check_permission=lambda r:None),'c':types.SimpleNamespace(email='',first_name='',check_permission=lambda r:None)}
  fake.get_doc=lambda dt,n:leads[n];sys.modules['frappe']=fake
  package=types.ModuleType('softtrix_calendly');package.automation=types.SimpleNamespace(SETTINGS='settings',clean_signature=lambda s:s);sys.modules['softtrix_calendly']=package
  spec=importlib.util.spec_from_file_location('wishes_contract',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
  eligible,excluded=m.recipients(['a','b','c','a']);self.assertEqual(len(eligible),1);self.assertEqual(len(excluded),2)
  content=m.render(types.SimpleNamespace(subject='Hi {{first_name}}',body='<script>alert(1)</script> {{first_name}}',include_signature=False),eligible[0]);self.assertNotIn('<script>',content['html']);self.assertIn('&lt;Alex&gt;',content['html']);self.assertIn('sending is not enabled',content['plain'])
  for subject,body in [('bad\nheader','ok'),('ok','{{unknown}}')]:
   with self.assertRaises(ValueError):m.validate(subject,body)
if __name__=='__main__':unittest.main()
