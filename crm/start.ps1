$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    docker compose run --rm --no-deps --user root frappe chown frappe:frappe /home/frappe/frappe-bench
    if ($LASTEXITCODE -ne 0) { throw 'Volume ownership setup failed' }
    docker compose up -d
    if ($LASTEXITCODE -ne 0) { throw 'CRM startup failed' }
} finally { Pop-Location }
