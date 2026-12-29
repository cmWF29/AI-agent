[CmdletBinding(DefaultParameterSetName = 'Local')]
param(
    [Parameter(Mandatory, ParameterSetName = 'Local')] [string]$LocalData,
    [Parameter(Mandatory, ParameterSetName = 'Remote')] [string]$StoreUrl,
    [string]$Config,
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$guard = $null
$locked = $false
try {
    if ($PSCmdlet.ParameterSetName -eq 'Local') {
        $guard = [System.Threading.Mutex]::new($false, 'Global\HiveLocalConsole')
        try { $locked = $guard.WaitOne(0) }
        catch [System.Threading.AbandonedMutexException] { $locked = $true }
        if (-not $locked) { throw 'Hive already manages a local console on this PC.' }
        if (-not (Test-Path -LiteralPath $LocalData -PathType Container)) {
            throw 'Specify the existing private Hive data directory.'
        }
        Remove-Item Env:AI_NEW_STORE_URL, Env:AI_NEW_STORE_TOKEN, Env:AI_NEW_STORE_TLS_SHA256,
            Env:AI_NEW_NODE_CONFIG, Env:AI_NEW_NODE_TOKEN, Env:AI_NEW_NODE_ID, Env:AI_NEW_NODE_NAME,
            Env:AI_NEW_NODE_ENDPOINT, Env:AI_NEW_PORT, Env:AI_NEW_LLM_BASE_URL -ErrorAction SilentlyContinue
        $env:AI_NEW_DATA = (Resolve-Path -LiteralPath $LocalData).ProviderPath
        $env:AI_NEW_WEB_RELAY = '1'
    } else {
        if (-not $Config) { $Config = $env:AI_NEW_NODE_CONFIG }
        if (-not $Config) { throw 'Pass -Config or set AI_NEW_NODE_CONFIG for a remote worker.' }
        Remove-Item Env:AI_NEW_DATA, Env:AI_NEW_WEB_RELAY, Env:AI_NEW_PORT, Env:AI_NEW_LLM_BASE_URL,
            Env:AI_NEW_NODE_ID, Env:AI_NEW_NODE_NAME, Env:AI_NEW_NODE_ENDPOINT -ErrorAction SilentlyContinue
        $env:AI_NEW_STORE_URL = $StoreUrl
        $pin = "$Config.sha256"
        if (-not $env:AI_NEW_STORE_TLS_SHA256 -and (Test-Path -LiteralPath $pin -PathType Leaf)) {
            $env:AI_NEW_STORE_TLS_SHA256 = (Get-Content -LiteralPath $pin -Raw).Trim()
            if (-not $env:AI_NEW_STORE_TLS_SHA256) { throw "Empty certificate fingerprint: $pin" }
        }
    }
    if ($Config) {
        if (-not (Test-Path -LiteralPath $Config -PathType Leaf)) { throw "Node config not found: $Config" }
        $env:AI_NEW_NODE_CONFIG = (Resolve-Path -LiteralPath $Config).ProviderPath
    }
    Set-Location (Split-Path -Parent $PSScriptRoot)
    & $Python -u -B agent_start.py
    exit $LASTEXITCODE
} finally {
    if ($locked) { $guard.ReleaseMutex() }
    if ($guard) { $guard.Dispose() }
}
