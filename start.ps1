[CmdletBinding()]
param(
    [int]$Port = 7860,
    [switch]$Headless
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$venvPython = Join-Path $root '.venv\Scripts\python.exe'
if (Test-Path -LiteralPath $venvPython) {
    $python = $venvPython
} else {
    $command = Get-Command python -ErrorAction SilentlyContinue
    if (-not $command) {
        throw 'Python was not found. Install Python 3.12 and create .venv first.'
    }
    $python = $command.Source
    Write-Warning 'Using system Python because .venv was not found.'
}

$headlessValue = if ($Headless) { 'true' } else { 'false' }
& $python -m streamlit run src/main.py --server.port $Port --server.headless $headlessValue --browser.gatherUsageStats false

exit $LASTEXITCODE

