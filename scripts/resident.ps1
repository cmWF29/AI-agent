param(
    [Parameter(Mandatory)] [string]$Ollama,
    [Parameter(Mandatory)] [string]$Models,
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$settings = & $Python -B (Join-Path $PSScriptRoot 'pc_model.py') --settings
if ($LASTEXITCODE -ne 0) { throw 'Could not read the PC inference profile.' }
$profileData = $settings | ConvertFrom-Json
$ports = $profileData.ports
$resident = $profileData.resident
$body = $profileData.warmup | ConvertTo-Json -Depth 5
$env:OLLAMA_MODELS = $Models
$env:OLLAMA_HOST = "127.0.0.1:$($ports.embedding)"
if (-not (Get-NetTCPConnection -LocalPort $ports.embedding -State Listen -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath $Ollama -ArgumentList 'serve' -WindowStyle Hidden
}
$env:OLLAMA_HOST = "127.0.0.1:$($ports.chat)"
$env:OLLAMA_FLASH_ATTENTION = [string][int]$resident.flash_attention
$env:OLLAMA_KV_CACHE_TYPE = $resident.kv_cache
$env:OLLAMA_KEEP_ALIVE = [string]$profileData.warmup.keep_alive
$env:OLLAMA_NUM_PARALLEL = [string]$resident.parallel
$env:OLLAMA_CONTEXT_LENGTH = [string]$profileData.warmup.options.num_ctx
$base = 'http://' + $env:OLLAMA_HOST
if (Get-NetTCPConnection -LocalPort $ports.chat -State Listen -ErrorAction SilentlyContinue) {
    throw 'The Hive inference port is already occupied.'
}
$server = Start-Process -FilePath $Ollama -ArgumentList 'serve' -WindowStyle Hidden -PassThru
try {
    for ($attempt = 0; $attempt -lt $resident.startup_attempts; $attempt++) {
        if ($server.HasExited) { throw 'Ollama failed to start.' }
        try {
            $null = Invoke-RestMethod "$base/api/version" -TimeoutSec $resident.probe_timeout
            break
        } catch { Start-Sleep -Milliseconds $resident.startup_interval_ms }
    }
    $null = Invoke-RestMethod "$base/api/generate" -Method Post -ContentType application/json -Body $body -TimeoutSec $profileData.timeout
    $server.WaitForExit()
    exit 1
} finally {
    if (-not $server.HasExited) { $server.Kill() }
}
