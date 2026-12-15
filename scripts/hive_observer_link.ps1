param(
    [Parameter(Mandatory)][string]$Entry,
    [Parameter(Mandatory)][string]$Data,
    [Parameter(Mandatory)][string]$Project,
    [Parameter(Mandatory)][string]$Python
)
$ErrorActionPreference = 'Stop'
$scriptPath = Join-Path $PSScriptRoot 'hive_observer.py'
$sshPath = (Get-Command ssh.exe).Source
$arguments = @('-N', '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
    '-o', 'ExitOnForwardFailure=yes', '-o', 'ConnectTimeout=10',
    '-o', 'ServerAliveInterval=20', '-o', 'ServerAliveCountMax=3',
    '-R', '127.0.0.1:18796:127.0.0.1:8796', $Entry)
$link = $null
$viewer = $null
try {
    while ($true) {
        $listener = Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 8796 -State Listen -ErrorAction SilentlyContinue
        if (-not $listener -and (-not $viewer -or $viewer.HasExited)) {
            $viewer = Start-Process -FilePath $Python -ArgumentList @('-B', '-u', ('"{0}"' -f $scriptPath),
                '--data', ('"{0}"' -f $Data), '--project', ('"{0}"' -f $Project)) -WindowStyle Hidden -PassThru
        }
        if ($listener) {
            $process = Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess)"
            if ($process.CommandLine -notmatch 'hive_observer\.py' -or
                -not $process.CommandLine.Contains($Project) -or
                -not $process.CommandLine.Replace('\','/').Contains($Data.Replace('\','/'))) {
                throw 'Port 8796 does not belong to the selected observer.'
            }
            if (-not $link -or $link.HasExited) {
                $link = Start-Process -FilePath $sshPath -ArgumentList $arguments -WindowStyle Hidden -PassThru
            }
        }
        Start-Sleep -Seconds 5
    }
} finally {
    if ($link -and -not $link.HasExited) { Stop-Process -InputObject $link }
    if ($viewer -and -not $viewer.HasExited) { Stop-Process -InputObject $viewer }
}
