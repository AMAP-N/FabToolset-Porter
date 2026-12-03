param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$PassThruArgs
)

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$porterPy = Join-Path $scriptDir "porter.py"

$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    $pythonCmd = Get-Command py -ErrorAction SilentlyContinue
}
if (-not $pythonCmd) {
    Write-Error "Python executable not found in PATH."
    exit 1
}

& $pythonCmd.Source $porterPy @PassThruArgs
exit $LASTEXITCODE
