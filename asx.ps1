# One command for the whole AgentShield-X project.
#   .\asx.ps1 start    start everything and check readiness
#   .\asx.ps1 status   show what is running
#   .\asx.ps1 stop     stop only what start started
#   .\asx.ps1 check    run the full test / verify / scan pipeline
# If scripts are blocked: powershell -ExecutionPolicy Bypass -File .\asx.ps1 start
param(
    [Parameter(Position = 0)]
    [ValidateSet('start', 'status', 'stop', 'check')]
    [string]$Mode = 'status',
    [switch]$Force
)
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    Write-Output 'The project virtual environment (.venv) was not found.'
    exit 1
}
Set-Location -LiteralPath $PSScriptRoot
$arguments = @((Join-Path $PSScriptRoot 'scripts\asx.py'), $Mode)
if ($Force) { $arguments += '--force' }
& $python @arguments
exit $LASTEXITCODE
