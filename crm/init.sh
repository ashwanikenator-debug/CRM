#!/bin/bash
set -e
printf '[client]
skip-ssl
' > /home/frappe/.my.cnf

python3 /workspace/patch-entry.py
if [ -f "/home/frappe/frappe-bench/.softtrix-ready" ]; then
    echo "Bench already exists, skipping init"
    cd frappe-bench
    bash /workspace/install-integration.sh
    exec bench start
else
    echo "Creating new bench..."
fi

if [ ! -f frappe-bench/Procfile ]; then
bench init --ignore-exist --python python3.12 --no-rollback --skip-redis-config-generation frappe-bench --frappe-branch version-15
fi

cd frappe-bench

# Use containers instead of localhost
bench set-mariadb-host mariadb
bench set-redis-cache-host redis://redis:6379
bench set-redis-queue-host redis://redis:6379
bench set-redis-socketio-host redis://redis:6379

# Remove redis, watch from Procfile
sed -i '/redis/d' ./Procfile
sed -i '/watch/d' ./Procfile

if [ ! -d apps/crm ]; then bench get-app https://github.com/frappe/crm --branch version-15; fi

if [ ! -f sites/crm.localhost/.site-created ]; then
bench new-site crm.localhost --force \
    --mariadb-root-password "$DB_PASSWORD" \
    --admin-password "$ADMIN_PASSWORD" \
    --no-mariadb-socket
touch sites/crm.localhost/.site-created
fi

bench --site crm.localhost install-app crm
bench --site crm.localhost set-config developer_mode 1
bench --site crm.localhost set-config mute_emails 1
bench --site crm.localhost set-config server_script_enabled 1
bench --site crm.localhost clear-cache
bench use crm.localhost
python3 /workspace/patch-entry.py
bash /workspace/install-integration.sh
touch .softtrix-ready

bench start