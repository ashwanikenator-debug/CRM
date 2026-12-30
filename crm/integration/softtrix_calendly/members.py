"""Explicit admin-only provisioning; never converts a pending invitation."""
from urllib.parse import urlsplit, urlunsplit
import ipaddress,secrets
import ssl,smtplib
from email.message import EmailMessage
from contextlib import suppress
import frappe
from frappe.rate_limiter import rate_limit

def public_base():
    base=(frappe.conf.get('member_public_base_url') or '').rstrip('/')
    url=urlsplit(base)
    if url.scheme!='https' or not url.hostname or url.username or url.query or url.fragment or url.path:
        return None
    if url.hostname in ('localhost','crm.localhost') or url.hostname.endswith('.trycloudflare.com'):
        return None
    try:
        if not ipaddress.ip_address(url.hostname).is_global: return None
    except ValueError:
        pass
    return base

def queue_setup(user,base):
    # Frappe stores the hashed token and invalidates it on password update.
    # Only the mail transport receives the link; it is never returned to the API.
    link=user._reset_password()
    path=urlsplit(link)
    link=base+urlunsplit(('', '',path.path,path.query,''))
    user.send_login_mail('Set up your Softtrix CRM account','softtrix_member_setup',{
        'link':link,'site_url':base,'login_url':base+'/login?redirect-to=%2Fcrm',
        'expiry_minutes':int(frappe.db.get_single_value('System Settings','reset_password_link_expiry_duration') or 0)//60})

def outgoing_account():
    configured=frappe.conf.get('member_setup_email_account')
    names=frappe.get_all('Email Account',filters={'enable_outgoing':1,**({'name':configured} if configured else {'default_outgoing':1})},pluck='name')
    return frappe.get_doc('Email Account',names[0]) if len(names)==1 else None

def readiness():
    base=public_base();account=outgoing_account()
    secure=bool(account and account.smtp_server and (account.use_tls or account.use_ssl_for_outgoing) and account.auth_method!='OAuth' and not account.get('no_smtp_authentication'))
    enabled=bool(frappe.utils.cint(frappe.conf.get('member_setup_email_enabled')))
    if not base:reason='A stable public HTTPS CRM URL is required for remote teammate access.'
    elif not secure:reason='Configure a default outgoing SMTP account with authenticated TLS before sending setup emails.'
    elif not enabled:reason='Member setup emails are paused. SMTP is configured; only this setup-email channel needs explicit activation. Other queued email stays paused.'
    else:reason='Only explicitly requested account-setup emails use this channel. General mail and its queue are unchanged.'
    return dict(can_email=bool(base and secure and enabled),public_base=base,smtp_configured=secure,channel_enabled=enabled,reason=reason,global_mail_muted=bool(frappe.conf.get('mute_emails')))

def make_setup_link(user,base):
    path=urlsplit(user._reset_password())
    return base+urlunsplit(('', '',path.path,path.query,''))

def expiry_minutes():
    return max(1,int(frappe.db.get_single_value('System Settings','reset_password_link_expiry_duration') or 3600)//60)

def verify_sender_connection():
    """Admin readiness check: TLS + AUTH + QUIT only, no MAIL/RCPT/DATA."""
    frappe.only_for('System Manager');connection=None
    if not readiness()['smtp_configured']:return {'ok':False,'message':'Authenticated TLS SMTP is not configured.'}
    try:
        config=outgoing_account().sendmail_config();context=ssl.create_default_context()
        port=int(config.get('port') or (465 if config.get('use_ssl') else 587))
        if config.get('use_ssl'):connection=smtplib.SMTP_SSL(config['server'],port,timeout=20,context=context)
        else:
            connection=smtplib.SMTP(config['server'],port,timeout=20);connection.ehlo();connection.starttls(context=context);connection.ehlo()
        connection.login(config['login'],config['password'])
        return {'ok':True,'message':'SMTP TLS and authentication verified. No email sent.'}
    except Exception:return {'ok':False,'message':'SMTP TLS/authentication could not be verified. No email sent.'}
    finally:
        if connection:
            with suppress(Exception):connection.quit()

def activate_setup_channel():
    """Deployment-only activation, after an authorized no-message SMTP readiness check."""
    frappe.only_for('System Manager')
    if not verify_sender_connection()['ok']:frappe.throw('SMTP TLS/authentication failed. Setup-mail channel remains disabled; no email sent.')
    from frappe.installer import update_site_config
    update_site_config('member_setup_email_enabled',1)
    print('Member-setup-only channel enabled after TLS/AUTH verification. No email sent; general mute and queue unchanged.')

def deliver_setup(user,credential,base):
    """Fixed template, one explicit recipient. Never processes or unmutes Email Queue."""
    if not readiness()['can_email']:return False
    account=outgoing_account();config=account.sendmail_config()
    if config.get('use_oauth') or not config.get('password'):return False
    login_url=base+'/login?redirect-to=%2Fcrm'
    message=EmailMessage();message['Subject']='Your Softtrix CRM account is ready'
    message['From']=account.email_id;message['To']=user.email
    message.set_content(f"Your Softtrix CRM account is ready.\nUsername: {user.name}\nLogin: {login_url}\nInitial password: {credential}\nYou can change your password from your account settings after signing in.")
    message.add_alternative(frappe.render_template('templates/emails/softtrix_member_credentials.html',dict(first_name=user.first_name,user=user.name,password=credential,login_url=login_url)),subtype='html')
    connection=None
    try:
        context=ssl.create_default_context();port=int(config.get('port') or (465 if config.get('use_ssl') else 587))
        if config.get('use_ssl'):connection=smtplib.SMTP_SSL(config['server'],port,timeout=20,context=context)
        elif config.get('use_tls'):
            connection=smtplib.SMTP(config['server'],port,timeout=20);connection.ehlo();connection.starttls(context=context);connection.ehlo()
        else:return False
        connection.login(config['login'],config['password'])
        return not connection.send_message(message,from_addr=account.email_id,to_addrs=[user.email])
    except Exception:return False  # Do not log credential, link, message or exception locals.
    finally:
        if connection:
            with suppress(Exception):connection.quit()

@frappe.whitelist(methods=['POST'])
@rate_limit(limit=10,seconds=300)
def issue_setup_link(email):
    frappe.only_for('System Manager')
    base=public_base()
    if not base:return {'ok':False,'message':'Configure a stable public HTTPS login URL before sharing a setup link.'}
    user=frappe.get_doc('User',email);roles={r.role for r in user.roles}
    if not user.enabled or user.name=='Administrator' or 'System Manager' in roles or 'Sales User' not in roles:frappe.throw('This action is for enabled CRM members, not administrators.',frappe.PermissionError)
    return dict(ok=True,username=user.name,setup_link=make_setup_link(user,base),expires_minutes=expiry_minutes(),message='Private setup link generated. Any previous setup link is now invalid. Share only with this member.')

def protect_response(response,request):
    if request.path in ('/crm_members','/update-password','/calendly_connect','/crm_email_automation','/crm_lead_dashboard','/crm_wishes') or request.path.startswith(('/api/method/softtrix_calendly.members.','/api/method/softtrix_calendly.connect.','/api/method/softtrix_calendly.automation.','/api/method/softtrix_calendly.category_templates.','/api/method/softtrix_calendly.lead_dashboard.','/api/method/softtrix_calendly.wishes.','/api/method/softtrix_calendly.wishes_ai.','/api/method/softtrix_calendly.wishes_media.')):
        response.headers['Cache-Control']='no-store, private';response.headers['Pragma']='no-cache';response.headers['Referrer-Policy']='no-referrer'
    elif request.path=='/crm' or request.path.startswith('/crm/'):
        response.headers['Cache-Control']='no-cache, must-revalidate'

@frappe.whitelist(methods=['POST'])
@rate_limit(limit=10,seconds=300)
def create_member(first_name,email,password=None,role='Sales User',send_setup=False,show_setup_link=False):
    frappe.only_for('System Manager')
    if role not in ('Sales User','Sales Manager'):
        return {'ok':False,'message':'Choose Sales User or Sales Manager. This flow does not create administrators.'}
    email=frappe.utils.validate_email_address(email.strip().lower(),throw=True)
    if not str(first_name).strip():
        return {'ok':False,'message':'Member name is required.'}
    error=password_error(password,(first_name,email))
    if error:return {'ok':False,'message':error}
    if frappe.db.exists('User',email):
        return {'ok':False,'message':'Account already exists. No role, password, or email was changed.'}
    if frappe.db.exists('CRM Invitation',{'email':email,'status':'Pending'}):
        return {'ok':False,'message':'A pending invitation exists. Review it separately; it has not been accepted, changed, or resent.'}
    send_setup=str(send_setup).lower() in ('true','1')
    base=public_base()
    if send_setup and not readiness()['can_email']:return {'ok':False,'message':readiness()['reason']}
    user=frappe.get_doc(dict(doctype='User',email=email,first_name=str(first_name).strip(),enabled=1,
        user_type='System User',default_app='crm',send_welcome_email=0,new_password=password))
    user.append('roles',{'role':'Sales User'})
    if role=='Sales Manager': user.append('roles',{'role':'Sales Manager'})
    user.insert(ignore_permissions=True)
    from frappe.utils import get_url
    result=dict(ok=True,username=user.name,login_url=base+'/login?redirect-to=%2Fcrm' if base else get_url('/login?redirect-to=%2Fcrm',allow_header_override=False),email_status='not_requested',message='CRM account created immediately with the password you entered. The member can change it later in account settings.')
    if send_setup:
        frappe.db.commit()  # Account and reset hash must exist before SMTP accepts the link.
        accepted=deliver_setup(user,password,base);result['email_status']='smtp_accepted' if accepted else 'not_confirmed'
        result['message']+=(' Setup email accepted by SMTP; inbox delivery is not confirmed.' if accepted else ' Email acceptance was not confirmed. The account exists; use manual sharing rather than repeating creation.')
    return result

def password_error(password,user_data=None):
    from frappe.auth import MAX_PASSWORD_SIZE
    from frappe.core.doctype.user.user import test_password_strength
    if not isinstance(password,str) or not password:return 'Enter an initial password or use Generate.'
    if len(password)>MAX_PASSWORD_SIZE:return 'Password exceeds the native maximum length.'
    feedback=test_password_strength(password,user_data=user_data).get('feedback')
    if feedback and not feedback.get('password_policy_validation_passed'):return 'Password does not meet the configured CRM password policy.'

@frappe.whitelist(methods=['POST'])
@rate_limit(limit=30,seconds=300)
def generate_password():
    frappe.only_for('System Manager')
    return {'password':secrets.token_urlsafe(24)}

@frappe.whitelist()
def list_members():
    frappe.only_for('System Manager')
    roles={}
    for row in frappe.get_all('Has Role',filters={'parenttype':'User','role':['in',['Sales User','Sales Manager','System Manager']]},fields=['parent','role']):roles.setdefault(row.parent,[]).append(row.role)
    from frappe.query_builder import Table
    auth=Table('__Auth')
    passwords=set(frappe.qb.from_(auth).select(auth.name).where((auth.doctype=='User')&(auth.fieldname=='password')&(auth.encrypted==0)).run(pluck=True))
    rows=[]
    for user in frappe.get_all('User',filters={'name':['in',list(roles) or ['']]},fields=['name','full_name','enabled','last_login'],order_by='full_name asc'):
        admin=user.name=='Administrator' or 'System Manager' in roles[user.name]
        manageable=not admin and user.name!=frappe.session.user
        rows.append(dict(username=user.name,full_name=user.full_name,roles=roles[user.name],status='Active' if user.enabled else 'Inactive',kind='user',last_login=user.last_login,password_set=user.name in passwords,can_set_password=manageable,can_change_status=manageable))
    for invite in frappe.get_all('CRM Invitation',filters={'status':'Pending'},fields=['name','email','role','status']):rows.append(dict(username=invite.email,full_name='',roles=[invite.role],status='Pending invitation',kind='invitation',password_set=False,can_set_password=False))
    return rows

@frappe.whitelist(methods=['POST'])
@rate_limit(limit=10,seconds=300)
def set_member_password(email,password,confirm_password):
    frappe.only_for('System Manager')
    user=frappe.get_doc('User',email);roles={r.role for r in user.roles}
    if user.name=='Administrator' or 'System Manager' in roles or not roles.intersection({'Sales User','Sales Manager'}):frappe.throw('Choose a CRM member. Administrator passwords are managed separately.',frappe.PermissionError)
    if password!=confirm_password:return {'ok':False,'message':'Passwords do not match. No password changed.'}
    error=password_error(password,(user.first_name,user.email))
    if error:return {'ok':False,'message':error}
    from frappe.utils.password import update_password
    update_password(user.name,password,logout_all_sessions=True)
    frappe.db.set_value('User',user.name,dict(reset_password_key='',last_password_reset_date=frappe.utils.today()))
    frappe.get_doc(dict(doctype='Comment',comment_type='Info',reference_doctype='User',reference_name=user.name,content='CRM administrator explicitly set a new password.')).insert(ignore_permissions=True)
    return dict(ok=True,username=user.name,message='New password set. Previous password and reset links are invalid. No email was sent.')

@frappe.whitelist(methods=['POST'])
@rate_limit(limit=20,seconds=300)
def set_member_status(email,enabled):
    frappe.only_for('System Manager')
    if enabled not in (0,1,'0','1',True,False):frappe.throw('Choose Activate or Deactivate.')
    user=frappe.get_doc('User',email);roles={r.role for r in user.roles}
    if user.name in ('Administrator','Guest',frappe.session.user) or 'System Manager' in roles or not roles.intersection({'Sales User','Sales Manager'}):frappe.throw('Protected accounts and administrators cannot be changed here.',frappe.PermissionError)
    user.enabled=int(enabled);user.save()
    if not user.enabled:
        from frappe.sessions import clear_sessions
        clear_sessions(user=user.name,keep_current=False,force=True)
    frappe.get_doc(dict(doctype='Comment',comment_type='Info',reference_doctype='User',reference_name=user.name,content='CRM administrator '+('activated' if user.enabled else 'deactivated')+' this account.')).insert(ignore_permissions=True)
    return dict(ok=True,message=('Account activated; existing password is unchanged.' if user.enabled else 'Account deactivated and active sessions revoked. Records and lead history are preserved.'))

def credential_checks():
    from unittest.mock import patch,MagicMock
    from frappe.utils.password import check_password
    original=frappe.session.user;before=frappe.db.count('User');queue_before=frappe.db.count('Email Queue')
    chosen=secrets.token_urlsafe(24);changed=secrets.token_urlsafe(24);email='chosen-fixture@example.invalid'
    try:
        frappe.set_user('Administrator')
        with patch.object(frappe.db,'commit'),patch(__name__+'.public_base',return_value='https://crm.example.invalid'):
            created=create_member('CHOSEN PASSWORD FIXTURE',email,password=chosen)
            assert created['ok'] and 'password' not in created and 'setup_link' not in created
            assert check_password(email,chosen)==email
            assert not frappe.db.get_value('User',email,'new_password')
            assert not create_member('Duplicate',email,password=chosen)['ok']
            assert not create_member('Admin','admin-fixture@example.invalid',password=chosen,role='System Manager')['ok']
            with patch('frappe.core.doctype.user.user.test_password_strength',return_value={'feedback':{'password_policy_validation_passed':False}}):
                assert not create_member('Policy','policy-fixture@example.invalid',password=chosen)['ok']
                assert not frappe.db.exists('User','policy-fixture@example.invalid')
            assert not set_member_password(email,changed,chosen)['ok'] and check_password(email,chosen)==email
            assert set_member_password(email,changed,changed)['ok'] and check_password(email,changed)==email
            try:check_password(email,chosen)
            except frappe.AuthenticationError:pass
            else:raise AssertionError('Previous password still valid')
            sid='fixture-'+secrets.token_hex(12)
            frappe.db.sql('insert into `tabSessions` (sid,user,sessiondata,lastupdate) values (%s,%s,%s,%s)',(sid,email,'{}',frappe.utils.now_datetime()))
            assert set_member_status(email,0)['ok'] and not frappe.db.get_value('User',email,'enabled')
            assert not frappe.db.exists('Sessions',{'sid':sid})
            assert set_member_status(email,1)['ok'] and check_password(email,changed)==email
            rows=list_members();assert any(r['username']==email and r['status']=='Active' and r['password_set'] for r in rows)
            from crm.fcrm.doctype.crm_invitation.crm_invitation import CRMInvitation
            with patch.object(CRMInvitation,'invite_via_email'):
                invitation=frappe.get_doc(dict(doctype='CRM Invitation',email='pending-fixture@example.invalid',role='System Manager')).insert(ignore_permissions=True)
                assert not create_member('Pending',invitation.email,password=chosen)['ok']
                assert any(r['username']==invitation.email and r['status']=='Pending invitation' and not r['can_set_password'] for r in list_members())
            for operation in [lambda:set_member_status('Administrator',0),lambda:set_member_password('Administrator',changed,changed)]:
                try:operation()
                except frappe.PermissionError:pass
                else:raise AssertionError('Protected administrator changed')
            fake=MagicMock();fake.email_id='sender@example.invalid';fake.sendmail_config.return_value=dict(server='smtp.example.invalid',port=587,login='sender@example.invalid',password='fixture-only',use_tls=1,use_ssl=0)
            smtp=MagicMock();smtp.send_message.return_value={}
            with patch(__name__+'.readiness',return_value={'can_email':True}),patch(__name__+'.outgoing_account',return_value=fake),patch('smtplib.SMTP',return_value=smtp):
                sent=create_member('MAIL FIXTURE','mail-fixture@example.invalid',password=chosen,send_setup=True)
                assert sent['email_status']=='smtp_accepted' and 'password' not in sent
                assert smtp.send_message.call_args.kwargs['to_addrs']==['mail-fixture@example.invalid']
                assert chosen in smtp.send_message.call_args.args[0].get_body(preferencelist=('plain',)).get_content()
                assert smtp.starttls.call_args.kwargs['context'].verify_mode==ssl.CERT_REQUIRED
        frappe.set_user('Guest')
        for operation in [list_members,generate_password,lambda:set_member_status(email,0),lambda:set_member_password(email,changed,changed)]:
            try:operation()
            except frappe.PermissionError:pass
            else:raise AssertionError('Guest member access allowed')
    finally:frappe.db.rollback();frappe.set_user(original)
    assert frappe.db.count('User')==before and frappe.db.count('Email Queue')==queue_before
    print('PASS chosen-password native auth/policy/hash, explicit reset, active/inactive/session revocation, pending/duplicate/protected/Guest guards, recipient-only mocked credentials email; fixtures rolled back')

def install():
    # Bound native password-reset validity; this applies to Frappe reset links.
    current=int(frappe.db.get_single_value('System Settings','reset_password_link_expiry_duration') or 0)
    if not current or current>3600:
        frappe.db.set_single_value('System Settings','reset_password_link_expiry_duration',3600)
    frappe.db.commit()

def legacy_link_checks():
    from unittest.mock import patch
    from urllib.parse import parse_qs
    from frappe.core.doctype.user.user import User,_get_user_for_update_password
    original_user=frappe.session.user
    before=frappe.db.count('User')
    captured=[]
    try:
        frappe.set_user('Administrator')
        with patch.object(User,'send_login_mail',lambda self,*args,**kwargs: captured.append(args)):
            result=create_member('SOFTTRIX TEST ONLY','member-fixture@example.invalid')
            assert result['ok'] and frappe.db.exists('User','member-fixture@example.invalid')
            user=frappe.get_doc('User','member-fixture@example.invalid')
            assert user.enabled and 'Sales User' in [r.role for r in user.roles]
            assert 'System Manager' not in [r.role for r in user.roles]
            assert not captured
            assert not create_member('Duplicate','member-fixture@example.invalid')['ok']
            queue_setup(user,'https://crm.example.invalid')
            assert len(captured)==1
            link=captured[0][2]['link']; key=parse_qs(urlsplit(link).query)['key'][0]
            assert _get_user_for_update_password(key,None).user==user.name
            assert frappe.db.get_value('User',user.name,'reset_password_key')!=key
            from datetime import timedelta
            frappe.db.set_value('User',user.name,'last_reset_password_key_generated_on',frappe.utils.now_datetime()-timedelta(hours=2))
            assert _get_user_for_update_password(key,None).message
            frappe.db.set_value('User',user.name,'reset_password_key','')
            assert _get_user_for_update_password(key,None).message
            assert 'key=' not in str(result)
            assert not create_member('Admin','admin-fixture@example.invalid','System Manager')['ok']
            from crm.fcrm.doctype.crm_invitation.crm_invitation import CRMInvitation
            with patch.object(CRMInvitation,'invite_via_email',lambda self: None):
                invite=frappe.get_doc(dict(doctype='CRM Invitation',email='pending-fixture@example.invalid',role='System Manager')).insert(ignore_permissions=True)
                assert not create_member('Pending','pending-fixture@example.invalid')['ok']
                assert frappe.db.get_value('CRM Invitation',invite.name,'status')=='Pending'
                assert not frappe.db.exists('User','pending-fixture@example.invalid')
        frappe.set_user('Guest')
        try:
            create_member('Blocked','blocked-fixture@example.invalid')
            raise AssertionError('Guest allowed')
        except frappe.PermissionError: pass
    finally:
        frappe.db.rollback(); frappe.set_user(original_user)
    assert frappe.db.count('User')==before
    print('PASS member creation: immediate account, non-admin role, duplicates, mocked email only, hashed single-use reset token, Guest denied; all test users rolled back')

def legacy_access_checks():
    from unittest.mock import patch,MagicMock
    from urllib.parse import parse_qs
    from frappe.core.doctype.user.user import _get_user_for_update_password
    original=frappe.session.user;before=frappe.db.count('User');queue_before=frappe.db.count('Email Queue');base='https://crm.example.invalid'
    try:
        frappe.set_user('Administrator')
        with patch(__name__+'.public_base',return_value=base):
            result=create_member('PRIVATE LINK FIXTURE','copy-fixture@example.invalid',show_setup_link=True)
            assert result['ok'] and result['login_url'].startswith(base)
            key=parse_qs(urlsplit(result['setup_link']).query)['key'][0]
            assert _get_user_for_update_password(key,None).user==result['username']
            replacement=issue_setup_link(result['username'])
            assert replacement['ok'] and _get_user_for_update_password(key,None).message
            fake=MagicMock();fake.email_id='sender@example.invalid';fake.sendmail_config.return_value=dict(server='smtp.example.invalid',port=587,login='sender@example.invalid',password='fixture-only',use_tls=1,use_ssl=0)
            smtp=MagicMock();smtp.send_message.return_value={}
            with patch(__name__+'.readiness',return_value=dict(can_email=True,smtp_configured=True)),patch(__name__+'.outgoing_account',return_value=fake),patch('smtplib.SMTP',return_value=smtp),patch.object(frappe.db,'commit'):
                sent=create_member('SMTP FIXTURE','smtp-fixture@example.invalid',send_setup=True)
                assert sent['email_status']=='smtp_accepted' and 'setup_link' not in sent
                assert smtp.send_message.call_args.kwargs['to_addrs']==['smtp-fixture@example.invalid']
                context=smtp.starttls.call_args.kwargs['context'];assert context.check_hostname and context.verify_mode==ssl.CERT_REQUIRED
                assert not create_member('Duplicate','smtp-fixture@example.invalid',send_setup=True)['ok']
                assert smtp.send_message.call_count==1
                assert verify_sender_connection()['ok'] and smtp.send_message.call_count==1
        frappe.set_user('Guest')
        try:issue_setup_link('copy-fixture@example.invalid')
        except frappe.PermissionError:pass
        else:raise AssertionError('Guest private-link access allowed')
    finally:frappe.db.rollback();frappe.set_user(original)
    assert frappe.db.count('User')==before and frappe.db.count('Email Queue')==queue_before
    print('PASS explicit private copy, previous-token invalidation, fixed-recipient TLS SMTP intercepted, no duplicate sends, auth-only readiness, Guest denied; all fixtures rolled back')

def checks():
    return credential_checks()

def access_checks():
    return credential_checks()


