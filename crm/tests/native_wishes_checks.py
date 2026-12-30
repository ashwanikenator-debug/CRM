"""Native framework fixtures only; all fixture data/password/files roll back."""
import os,json,hashlib,io
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,Mock
import frappe
from softtrix_calendly import wishes as w,wishes_ai as ai,wishes_media as media
os.chdir('/home/frappe/frappe-bench/sites');frappe.init(site=os.environ.get('SITE_NAME','crm.example.com'),sites_path='/home/frappe/frappe-bench/sites');frappe.connect();frappe.set_user('Administrator')
created_paths=[]
enqueue_patch=patch('frappe.enqueue',return_value=None);enqueue_doc_patch=patch('frappe.enqueue_doc',return_value=None)
enqueue_patch.start();enqueue_doc_patch.start()
def state():
 return dict(counts={d:frappe.db.count(d) for d in ['CRM Lead','Calendly Booking','Communication','Email Queue','Softtrix Email Job',w.C,w.O,'File']},rules=hashlib.sha256(json.dumps(frappe.get_all('Softtrix Email Rule',fields=['name','enabled','approved','subject','body','minutes_before'],order_by='name'),sort_keys=True,default=str).encode()).hexdigest(),paused=frappe.db.get_value('Softtrix Email Automation','main','paused'),mute=frappe.conf.mute_emails,scheduler=frappe.conf.pause_scheduler)
try:
 before=state();old_request=getattr(frappe.local,'request',None)
 assert not ai.readiness()['configured']
 occasion=w.save_occasion('  WISHES   ROLLBACK OCCASION  ')
 duplicate=w.save_occasion('wishes rollback occasion');assert occasion['name']==duplicate['name'] and duplicate['existing']
 one=w.save_campaign('WISHES EDITOR ROLLBACK FIXTURE',occasion['label'],'Fixture greeting','Hello {{first_name}}',[],0)
 w.save_occasion('WISHES RENAMED ROLLBACK OCCASION',occasion['name'])
 assert frappe.db.get_value(w.C,one['name'],'occasion')==occasion['label']
 w.save_campaign('WISHES EDITOR ROLLBACK FIXTURE',occasion['label'],'Fixture greeting','Hello {{first_name}}',[],0,campaign=one['name'])
 fake_key='sk-'+'fixtureonlynotarealkey'*3
 config=ai.save_config(model=ai.DEFAULT_MODEL,enabled=1,password=fake_key)
 assert config['configured'] and config['ready']
 encrypted=frappe.db.sql('select encrypted,password from `__Auth` where doctype=%s and name=%s and fieldname=%s',(w.S,'main','ai_api_key'),as_dict=True)
 assert encrypted and encrypted[0].encrypted==1 and encrypted[0].password!=fake_key
 assert frappe.get_doc(w.S,'main').get_password('ai_api_key')==fake_key
 assert fake_key not in json.dumps(w.get_state(),default=str)
 response=Mock(status_code=200);response.json.return_value={'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'Hi {{first_name}}, Happy New Year!'}]}]}
 with patch.object(ai.requests,'post',return_value=response) as post:
  text=ai.request_draft(fake_key,ai.DEFAULT_MODEL,ai.input_payload('New Year','A short greeting','','generate'));assert 'Happy New Year' in text and post.call_count==1
  assert post.call_args.kwargs['json']['store'] is False and 'selected_leads' not in post.call_args.kwargs['json']
 content=b'\x00\x00\x00\x18ftypisom'+('wishes-fixture-'+frappe.generate_hash(length=12)).encode()
 filename='wishes-fixture-'+frappe.generate_hash(length=12)+'.mp4'
 frappe.local.request=SimpleNamespace(files={'file':SimpleNamespace(filename=filename,content_type='video/mp4',stream=io.BytesIO(content))})
 attachment=media.upload_video(one['name']);file=frappe.get_doc('File',attachment['name']);created_paths.append(Path(file.get_full_path()).resolve())
 assert file.is_private and file.attached_to_doctype==w.C and file.attached_to_name==one['name'] and attachment['url'].startswith('/private/files/')
 assert frappe.db.get_value(w.C,one['name'],'video_file')==file.file_url
 media.remove_video(one['name']);assert not frappe.db.get_value(w.C,one['name'],'video_file') and frappe.db.exists('File',file.name)
 two=w.save_campaign('SECOND ROLLBACK FIXTURE','New Year','Fixture','Hello',[],0)
 frappe.db.set_value(w.C,two['name'],'video_file',file.file_url);assert media.details(two['name']) is None
 frappe.set_user('Guest')
 for method in [w.get_state,lambda:w.save_occasion('Guest denied'),lambda:ai.save_config(model=ai.DEFAULT_MODEL,enabled=0),lambda:media.remove_video(one['name']),lambda:frappe.get_doc('File',file.name).check_permission('read')]:
  try:method()
  except frappe.PermissionError:pass
  else:raise AssertionError('Guest unexpectedly allowed')
 frappe.set_user('Administrator');frappe.db.rollback();assert state()==before and not ai.readiness()['configured']
 print(json.dumps(dict(occasion_persistence_duplicate_rename_preserves_saved_draft=True,native_password_encrypted_readiness_verified=True,key_not_returned=True,ai_requests_mocked_only=True,private_file_upload_reference_and_remove_verified=True,cross_campaign_file_reference_rejected=True,guest_denied=True,all_fixtures_rolled_back=True,no_customer_or_rule_changes=True,ai_actual_configured=False,upload_limit_bytes=media.limits()['max_bytes'])))
finally:
 frappe.set_user('Administrator');frappe.db.rollback()
 private=Path(frappe.get_site_path('private','files')).resolve()
 for path in created_paths:
  assert path.parent==private and path.name.startswith('wishes-fixture-')
  if path.exists():path.unlink()
 frappe.local.request=locals().get('old_request');enqueue_doc_patch.stop();enqueue_patch.stop();frappe.destroy()
