"""Offline mocks only: no AI API, SMTP, uploads or customer database."""
import importlib.util,io,itertools,json,sys,types,unittest
from pathlib import Path
from unittest.mock import patch,Mock
ROOT=Path(__file__).parent/'integration/softtrix_calendly'
class WishesFeatures(unittest.TestCase):
 def setUp(self):
  self.allowed=True;self.rows={};self.ids=itertools.count();fake=types.ModuleType('frappe');fake.local=types.SimpleNamespace(form_dict={});fake.whitelist=lambda *a,**k:lambda f:f
  fake.throw=lambda message:(_ for _ in ()).throw(ValueError(message))
  def admin(role):
   if not self.allowed:raise PermissionError('Denied')
  fake.only_for=admin;fake.generate_hash=lambda length=12:'fixture-'+str(next(self.ids));fake.get_all=lambda dt,**kw:list(self.rows.values());fake.utils=types.SimpleNamespace(validate_email_address=lambda v,throw=False:'@' in v)
  rows=self.rows
  class Doc(types.SimpleNamespace):
   def check_permission(self,p):admin('System Manager')
   def insert(self):rows[self.name]=self;return self
   def save(self):rows[self.name]=self;return self
  fake.get_doc=lambda *args:Doc(**args[0]) if isinstance(args[0],dict) else self.rows[args[1]]
  fake.db=types.SimpleNamespace(exists=lambda *a,**k:False,get_value=lambda *a,**k:None)
  sys.modules['frappe']=fake;sys.modules['frappe.rate_limiter']=types.SimpleNamespace(rate_limit=lambda **k:lambda f:f)
  sys.modules['frappe.utils.file_manager']=types.SimpleNamespace(save_file=Mock(),get_max_file_size=lambda:10485760)
  package=types.ModuleType('softtrix_calendly');package.automation=types.SimpleNamespace(SETTINGS='settings',clean_signature=lambda x:x);sys.modules['softtrix_calendly']=package
  self.w=self.load('wishes');package.wishes=self.w;self.ai=self.load('wishes_ai');self.media=self.load('wishes_media');self.fake=fake
 def load(self,name):
  spec=importlib.util.spec_from_file_location('softtrix_calendly.'+name,ROOT/(name+'.py'));module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module);return module
 def test_occasions_idempotent_rename_and_legacy_preservation(self):
  one=self.w.save_occasion('  Diwali   Wishes  ');two=self.w.save_occasion('diwali wishes');self.assertEqual(one['name'],two['name']);self.assertTrue(two['existing']);self.assertEqual(len(self.rows),1)
  renamed=self.w.save_occasion('Holiday greetings',one['name']);self.assertEqual(renamed['label'],'Holiday greetings');self.assertEqual(self.w.selected_occasion('Old saved occasion','Old saved occasion'),'Old saved occasion')
  self.w.save_occasion('Another')
  with self.assertRaises(ValueError):self.w.save_occasion('another',one['name'])
  for bad in ['', 'X'*81,'Bad\nname']:
   with self.assertRaises(ValueError):self.w.save_occasion(bad)
  self.allowed=False
  with self.assertRaises(PermissionError):self.w.save_occasion('Guest')
 def test_video_extension_mime_magic_size(self):
  mp4=b'\x00\x00\x00\x18ftypisom'+b'fixture-only'
  name,mime=self.media.validate_upload('../../fixture.mp4',mp4,'video/mp4',100);self.assertNotIn('/',name);self.assertEqual(mime,'video/mp4')
  for name,data,mime,maximum in [('bad.exe',mp4,'video/mp4',100),('bad.mp4',b'not-video','video/mp4',100),('bad.mp4',mp4,'text/html',100),('bad.mp4',mp4,'video/mp4',5),('bad.mp4',b'0000ftypavifmore','video/mp4',100)]:
   with self.assertRaises(ValueError):self.media.validate_upload(name,data,mime,maximum)
  self.allowed=False
  with self.assertRaises(PermissionError):self.media.draft('not-owned','write')
 def test_ai_payload_contains_only_writing_material_and_no_audience(self):
  payload=self.ai.input_payload('New Year','A short warm greeting','Keep {{first_name}}','improve');body=json.loads(payload['input']);self.assertEqual(set(body),{'occasion','instructions','mode','current_draft'});self.assertFalse(payload['store']);self.assertEqual(payload['max_output_tokens'],800)
  with self.assertRaises(ValueError):self.ai.input_payload('New Year','x'*1001,'','generate')
  self.allowed=False
  with self.assertRaises(PermissionError):self.ai.draft_message('New Year','Hi')
 def test_real_adapter_is_mocked_and_errors_do_not_echo_key(self):
  response=Mock(status_code=200);response.json.return_value={'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'Hi {{first_name}}, Happy New Year!'}]}]}
  with patch.object(self.ai.requests,'post',return_value=response) as post:
   text=self.ai.request_draft('fixture-only-key','fixture-model',self.ai.input_payload('New Year','Warm','', 'generate'));self.assertIn('Happy New Year',text);self.assertEqual(post.call_count,1);self.assertEqual(post.call_args.args[0],'https://api.openai.com/v1/responses');self.assertFalse(post.call_args.kwargs['allow_redirects'])
  response.status_code=401
  with patch.object(self.ai.requests,'post',return_value=response):
   with self.assertRaises(ValueError) as error:self.ai.request_draft('fixture-only-key','fixture-model',{})
   self.assertNotIn('fixture-only-key',str(error.exception))
if __name__=='__main__':unittest.main()
