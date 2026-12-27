param(
    [ValidateRange(1024,65535)][int]$Port=8756,
    [string]$Dependencies
)
$ErrorActionPreference='Stop'
$root=Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
. "$root/v14/environment.ps1"
Set-Location -LiteralPath $root
& $py -m v14.prep.demo --port $Port
exit $LASTEXITCODE
