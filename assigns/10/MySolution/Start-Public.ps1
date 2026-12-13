param(
    [switch]$Check,
    [string]$RuntimeDirectory = (Join-Path $env:LOCALAPPDATA 'LambdaStudio-final'),
    [int]$Port = 8010
)

$ErrorActionPreference = 'Stop'
$assignmentDirectory = Split-Path -Parent $PSScriptRoot
$dependencyDirectory = Join-Path $RuntimeDirectory 'tools/dependencies'
$tunnelExecutable = Join-Path $RuntimeDirectory 'tools/cloudflared.exe'
$databaseFile = Join-Path $RuntimeDirectory 'library.sqlite'
$stateFile = Join-Path $RuntimeDirectory 'deployment.json'
$pythonExecutable = @(Get-Command python -CommandType Application -ErrorAction Stop)[0].Source

if (!(Test-Path -LiteralPath $dependencyDirectory) -or !(Test-Path -LiteralPath $tunnelExecutable)) {
    throw 'Saved deployment tools are missing. Ask Codex to read RESTART-GUIDE.md and reinstall them. Do not replace the database.'
}
if (!(Test-Path -LiteralPath $databaseFile)) {
    throw 'Existing database not found in this runtime directory. Check RESTART-GUIDE.md before creating a new empty database.'
}

$previousPythonPath = $env:PYTHONPATH
try {
    $env:PYTHONPATH = $dependencyDirectory
    if ($previousPythonPath) { $env:PYTHONPATH += [IO.Path]::PathSeparator + $previousPythonPath }
    & $pythonExecutable -B -c "import sys, flask, argon2, waitress; assert sys.version_info >= (3, 12); print('Deployment imports: OK')"
    if ($LASTEXITCODE -ne 0) { throw 'Deployment dependency check failed.' }

    Write-Output "Preserving database: $databaseFile"
    if ($Check) {
        Write-Output 'Restart prerequisites: OK. No services were started or stopped.'
        if (Test-Path -LiteralPath $stateFile) {
            $state = Get-Content -LiteralPath $stateFile -Raw | ConvertFrom-Json
            Write-Output "Last recorded URL (check availability before using): $($state.origin)"
        }
        return
    }

    $probe = New-Object Net.Sockets.TcpClient
    $portInUse = $false
    try { $probe.Connect('127.0.0.1', $Port); $portInUse = $true }
    catch { $portInUse = $false }
    finally { $probe.Dispose() }

    if ($portInUse) {
        if (Test-Path -LiteralPath $stateFile) {
            $state = Get-Content -LiteralPath $stateFile -Raw | ConvertFrom-Json
            try {
                $health = Invoke-RestMethod -Uri "$($state.origin)/api/v1/health" -TimeoutSec 10
                if ($health.status -eq 'ok') {
                    Write-Output "The existing deployment is responding: $($state.origin)"
                    Write-Output 'No duplicate server was started. Keep the existing server and tunnel running.'
                    return
                }
            } catch { }
        }
        throw "Port $Port is occupied but the recorded public site did not respond. Ask Codex to inspect the assignment-specific server/tunnel processes using RESTART-GUIDE.md. No process was stopped."
    }

    Push-Location -LiteralPath $assignmentDirectory
    try {
        Write-Output 'Starting a new tunnel. Its public URL may differ from the previous one.'
        Write-Output 'Leave this PowerShell window open while hosting. Ctrl+C stops this deployment.'
        & $pythonExecutable -B -m MySolution.deploy --cloudflared $tunnelExecutable --runtime $RuntimeDirectory --port $Port
        if ($LASTEXITCODE -ne 0) { throw 'Deployment stopped. Read the message above or ask Codex for help.' }
    } finally { Pop-Location }
} finally {
    $env:PYTHONPATH = $previousPythonPath
}
