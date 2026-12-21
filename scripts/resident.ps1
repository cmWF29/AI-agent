param(
    [Parameter(Mandatory)] [string]$Ollama,
    [Parameter(Mandatory)] [string]$Models
)
$ErrorActionPreference = 'Stop'
$env:OLLAMA_MODELS = $Models
$env:OLLAMA_HOST = '127.0.0.1:11434'
if (-not (Get-NetTCPConnection -LocalPort 11434 -State Listen -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath $Ollama -ArgumentList 'serve' -WindowStyle Hidden
}
$env:OLLAMA_HOST = '127.0.0.1:11435'
$env:OLLAMA_FLASH_ATTENTION = '1'
$env:OLLAMA_KV_CACHE_TYPE = 'q8_0'
$env:OLLAMA_KEEP_ALIVE = '-1'
$env:OLLAMA_NUM_PARALLEL = '2'
$env:OLLAMA_CONTEXT_LENGTH = '16384'
$base = 'http://' + $env:OLLAMA_HOST
if (Get-NetTCPConnection -LocalPort 11435 -State Listen -ErrorAction SilentlyContinue) {
    throw 'The Hive inference port is already occupied.'
}
$server = Start-Process -FilePath $Ollama -ArgumentList 'serve' -WindowStyle Hidden -PassThru
try {
    for ($attempt = 0; $attempt -lt 60; $attempt++) {
        if ($server.HasExited) { throw 'Ollama failed to start.' }
        try {
            $null = Invoke-RestMethod "$base/api/version" -TimeoutSec 2
            break
        } catch { Start-Sleep -Milliseconds 500 }
    }
    $body = @{model='gpt-oss:20b';keep_alive=-1;stream=$false;options=@{num_ctx=16384;num_batch=704}}
    $null = Invoke-RestMethod "$base/api/generate" -Method Post -ContentType application/json -Body ($body | ConvertTo-Json) -TimeoutSec 300
    $server.WaitForExit()
    exit 1
} finally {
    if (-not $server.HasExited) { $server.Kill() }
}
