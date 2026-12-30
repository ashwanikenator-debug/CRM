import hashlib
import hmac
import json
import time
from pathlib import Path
import requests

def run():
    conf=json.loads(Path('sites/crm.localhost/site_config.json').read_text())
    raw=b'{"event":"unsupported","payload":{}}'
    stamp=str(int(time.time()))
    signature=hmac.new(conf['calendly_signing_key'].encode(),stamp.encode()+b'.'+raw,hashlib.sha256).hexdigest()
    for base in ('http://127.0.0.1:8000/api/method/softtrix_calendly.api.webhook', 'http://webhook-gateway:8080/webhooks/calendly'):
        headers={'Content-Type':'application/json','Host':'crm.localhost'}
        r=requests.post(base,headers=headers,data=raw,timeout=15)
        assert r.status_code==401, (r.status_code,r.text[:200])
        headers['Calendly-Webhook-Signature']=f't={stamp},v1={signature}'
        r=requests.post(base,headers=headers,data=raw,timeout=15)
        assert r.status_code==400, (r.status_code,r.text[:200])
        print('PASS signed/unsigned HTTP boundary: '+base)
    base=conf.get('calendly_callback_url')
    if base:
        r=requests.post(base,headers={'Content-Type':'application/json'},data=raw,timeout=20)
        assert r.status_code==401, (r.status_code,r.text[:200])
        r=requests.post(base,headers={'Content-Type':'application/json','Calendly-Webhook-Signature':f't={stamp},v1={signature}'},data=raw,timeout=20)
        assert r.status_code==400, (r.status_code,r.text[:200])
        root=base.rsplit('/webhooks/',1)[0]
        assert requests.get(root+'/login',timeout=20).status_code==404
        print('PASS public HTTPS signature boundary and blocked admin route')
