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
$guard = [System.Threading.Mutex]::new($false, 'Global\HiveOllamaResident')
$locked = $false
$server = $null
try {
    try {
        $locked = $guard.WaitOne(0)
    } catch [System.Threading.AbandonedMutexException] {
        $locked = $true
    }
    if (-not $locked) { throw 'Hive already manages an Ollama service on this PC.' }
    $services = @(Get-CimInstance Win32_Process -Filter "Name='ollama.exe'" | Where-Object {
        -not $_.CommandLine -or $_.CommandLine -match '^\s*(?:"[^"]+"|\S+)\s+"?serve"?(?:\s|$)'
    })
    if ($services.Count) {
        throw "An Ollama server already exists (PID $($services.ProcessId -join ', ')). Use the running service instead of starting another."
    }
    if (Get-NetTCPConnection -LocalPort $ports.ollama -State Listen -ErrorAction SilentlyContinue) {
        throw "The configured Ollama port $($ports.ollama) is already occupied."
    }
    $env:OLLAMA_MODELS = $Models
    $env:OLLAMA_HOST = "127.0.0.1:$($ports.ollama)"
    $env:OLLAMA_FLASH_ATTENTION = [string][int]$resident.flash_attention
    $env:OLLAMA_KV_CACHE_TYPE = $resident.kv_cache
    $env:OLLAMA_KEEP_ALIVE = [string]$profileData.warmup.keep_alive
    $env:OLLAMA_NUM_PARALLEL = [string]$resident.parallel
    $env:OLLAMA_CONTEXT_LENGTH = [string]$profileData.warmup.options.num_ctx
    $base = 'http://' + $env:OLLAMA_HOST
    $server = Start-Process -FilePath $Ollama -ArgumentList 'serve' -WindowStyle Hidden -PassThru
    $ready = $false
    for ($attempt = 0; $attempt -lt $resident.startup_attempts; $attempt++) {
        if ($server.HasExited) { throw 'Ollama failed to start.' }
        try {
            $null = Invoke-RestMethod "$base/api/version" -TimeoutSec $resident.probe_timeout
            $ready = $true
            break
        } catch { Start-Sleep -Milliseconds $resident.startup_interval_ms }
    }
    if (-not $ready -or -not (Get-NetTCPConnection -LocalPort $ports.ollama -State Listen -OwningProcess $server.Id -ErrorAction SilentlyContinue)) {
        throw 'The new Ollama process did not acquire the configured listener.'
    }
    $null = Invoke-RestMethod "$base/api/generate" -Method Post -ContentType application/json -Body $body -TimeoutSec $profileData.timeout
    $server.WaitForExit()
    exit 1
} finally {
    if ($server -and -not $server.HasExited) { $server.Kill() }
    if ($locked) { $guard.ReleaseMutex() }
    $guard.Dispose()
}
