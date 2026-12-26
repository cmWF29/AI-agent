param(
    [string]$Config = $(if ($env:AI_NEW_NODE_CONFIG) { $env:AI_NEW_NODE_CONFIG } else { 'E:\AI\hive-node-win.yaml' }),
    [string]$StoreUrl = $(if ($env:AI_NEW_STORE_URL) { $env:AI_NEW_STORE_URL } else { 'https://104.168.148.112:8788' }),
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Config)) { throw "Node config not found: $Config" }
if (-not $StoreUrl) { throw 'Set AI_NEW_STORE_URL or pass -StoreUrl.' }
Remove-Item Env:AI_NEW_DATA -ErrorAction SilentlyContinue
$env:AI_NEW_NODE_CONFIG = $Config
$env:AI_NEW_STORE_URL = $StoreUrl
$pin = "$Config.sha256"
if (-not $env:AI_NEW_STORE_TLS_SHA256 -and (Test-Path -LiteralPath $pin -PathType Leaf)) {
    $env:AI_NEW_STORE_TLS_SHA256 = (Get-Content -LiteralPath $pin -Raw).Trim()
    if (-not $env:AI_NEW_STORE_TLS_SHA256) { throw "Empty certificate fingerprint: $pin" }
}
Set-Location (Split-Path -Parent $PSScriptRoot)
& $Python -u -B agent_start.py
exit $LASTEXITCODE
