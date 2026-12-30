$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    docker compose -f compose.yaml -f compose.webhook.yaml up -d
    if ($LASTEXITCODE -ne 0) { throw 'Webhook services failed to start' }
    $found = $null
    for ($attempt=0; $attempt -lt 30; $attempt++) {
        $logs = docker compose -f compose.yaml -f compose.webhook.yaml logs calendly-tunnel 2>&1 | Out-String
        $urls = [regex]::Matches($logs,'https://[a-z0-9-]+\.trycloudflare\.com')
        if ($urls.Count) { $found=$urls[$urls.Count-1].Value; break }
        Start-Sleep -Seconds 2
    }
    if (-not $found) { throw 'Tunnel URL not available yet; inspect calendly-tunnel logs' }
    $callback = $found + '/webhooks/calendly'
    docker compose exec -T -w /home/frappe/frappe-bench frappe bench --site crm.localhost set-config calendly_callback_url $callback
    Write-Output "Callback: $callback"
    Write-Output 'Authorize at http://127.0.0.1:8000/calendly_connect . If the tunnel hostname changed, a new Calendly subscription is required.'
} finally { Pop-Location }
