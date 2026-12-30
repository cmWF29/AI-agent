param(
    [Parameter(Mandatory)] [string]$Ollama,
    [Parameter(Mandatory)] [string]$Models,
    [string]$Python = 'python',
    [string]$LocalData
)
$ErrorActionPreference = 'Stop'
$guard = [System.Threading.Mutex]::new($false, 'Global\HiveOllamaResident')
$locked = $false
$children = [System.Collections.Generic.List[System.Diagnostics.Process]]::new()
$handles = [System.Collections.Generic.List[System.Threading.WaitHandle]]::new()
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
    if ($LocalData) {
        if (-not (Test-Path -LiteralPath $LocalData -PathType Container)) {
            throw 'Specify the existing private Hive data directory.'
        }
        $env:AI_NEW_DATA = (Resolve-Path -LiteralPath $LocalData).ProviderPath
    }
    $settings = & $Python -B (Join-Path $PSScriptRoot 'pc_model.py') --resident $Ollama $Models
    if ($LASTEXITCODE -ne 0) { throw 'Check the resident configuration, chat manifest and pinned reranker weights.' }
    $profileData = $settings | ConvertFrom-Json
    $ports = $profileData.ports
    $resident = $profileData.resident
    $listeners = @($ports.ollama, $ports.reranker)
    if ($profileData.native) { $listeners += $ports.native, $ports.decoder }
    $conflict = Get-NetTCPConnection -LocalPort $listeners -State Listen -ErrorAction SilentlyContinue
    if ($conflict) { throw "A PC inference port is occupied: $($conflict.LocalPort)." }

    function Start-HiveResidentChild([string]$Executable, [string]$Arguments, [int]$Port, [string]$Probe) {
        $child = Start-Process -FilePath $Executable -ArgumentList $Arguments -WindowStyle Hidden -PassThru
        $children.Add($child)
        $wait = [System.Threading.ManualResetEvent]::new($false)
        $wait.SafeWaitHandle = [Microsoft.Win32.SafeHandles.SafeWaitHandle]::new($child.Handle, $false)
        $handles.Add($wait)
        $ready = $false
        for ($attempt = 0; $attempt -lt $resident.startup_attempts; $attempt++) {
            if ($child.HasExited) { throw "The resident process for port $Port exited during startup." }
            try {
                $null = Invoke-RestMethod "http://127.0.0.1:$Port/$Probe" -TimeoutSec $resident.probe_timeout
                $ready = $true
                break
            } catch { Start-Sleep -Milliseconds $resident.startup_interval_ms }
        }
        if (-not $ready -or -not (Get-NetTCPConnection -LocalPort $Port -State Listen -OwningProcess $child.Id -ErrorAction SilentlyContinue)) {
            throw "The new resident process did not acquire port $Port."
        }
    }
    function Start-HiveModelServer($Server, [int]$Port) {
        $savedPath = $env:PATH
        $savedBackend = $env:GGML_BACKEND_PATH
        try {
            if ($Server.backend) {
                $env:PATH = $Server.accelerator + ';' + (Split-Path -Parent $Server.binary) + ';' + $savedPath
                $env:GGML_BACKEND_PATH = $Server.backend
            }
            Start-HiveResidentChild $Server.binary $Server.arguments $Port 'health'
            if ($Server.model_path) {
                $loaded = Invoke-RestMethod "http://127.0.0.1:$Port/props" -TimeoutSec $resident.probe_timeout
                if ($loaded.model_path -ne $Server.model_path -or $loaded.model_alias -cne $Server.model_alias) {
                    throw "The rank server on port $Port did not load the verified GGUF. Check its model path and alias."
                }
            }
        } finally {
            $env:PATH = $savedPath
            $env:GGML_BACKEND_PATH = $savedBackend
        }
    }
    $env:OLLAMA_MODELS = $Models
    $env:OLLAMA_HOST = "127.0.0.1:$($ports.ollama)"
    $env:OLLAMA_FLASH_ATTENTION = [string][int]$resident.flash_attention
    $env:OLLAMA_KV_CACHE_TYPE = $resident.kv_cache
    $env:OLLAMA_KEEP_ALIVE = [string]$profileData.warmup.keep_alive
    $env:OLLAMA_NUM_PARALLEL = [string]$resident.parallel
    $env:OLLAMA_CONTEXT_LENGTH = [string]$profileData.warmup.options.num_ctx
    # Wait for ranking allocations before the larger decoder measures free VRAM.
    Start-HiveModelServer $profileData.rank_server $ports.reranker
    Start-HiveResidentChild $Ollama 'serve' $ports.ollama 'api/version'
    if ($profileData.native) {
        Start-HiveModelServer $profileData.decoder $ports.decoder
        $adapter = Join-Path $PSScriptRoot 'native_chat.py'
        Start-HiveResidentChild $Python ('-B "' + $adapter + '"') $ports.native 'health'
    } else {
        $body = $profileData.warmup | ConvertTo-Json
        $null = Invoke-RestMethod "http://$env:OLLAMA_HOST/api/generate" -Method Post -ContentType application/json -Body $body -TimeoutSec $profileData.timeout
    }
    $first = [System.Threading.WaitHandle]::WaitAny($handles.ToArray())
    throw "Resident process $($children[$first].Id) exited. Restart HiveResident."
} finally {
    foreach ($handle in $handles) {
        try { $handle.Dispose() } catch { Write-Warning $_.Exception.Message }
    }
    foreach ($child in $children) {
        try {
            if (-not $child.HasExited) {
                $child.Kill()
                $child.WaitForExit()
            }
        } catch { Write-Warning $_.Exception.Message }
        try { $child.Dispose() } catch { Write-Warning $_.Exception.Message }
    }
    try {
        if ($locked) { $guard.ReleaseMutex() }
    } finally {
        $guard.Dispose()
    }
}
