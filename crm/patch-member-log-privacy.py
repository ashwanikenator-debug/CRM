"""Production reset-link route: never write its query token to nginx request/error logs."""
from pathlib import Path
p=Path('/templates/nginx/frappe.conf.template')
if p.exists():
    t=p.read_text()
    if '# softtrix-private-password-setup' not in t:
        marker='\tlocation @webserver {'
        assert marker in t
        private='''	# softtrix-private-password-setup
	location = /update-password {
		access_log off;
		error_log /dev/null crit;
		proxy_http_version 1.1;
		proxy_set_header X-Forwarded-For $remote_addr;
		proxy_set_header X-Forwarded-Proto $proxy_x_forwarded_proto;
		proxy_set_header X-Frappe-Site-Name $frappe_site;
		proxy_set_header Host $host;
		proxy_redirect off;
		proxy_pass http://backend-server;
	}

'''
        p.write_text(t.replace(marker,private+marker,1))
