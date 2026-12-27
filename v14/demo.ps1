param(
    [ValidateRange(1024,65535)][int]$Port=8754,
    [string]$Dependencies
)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
. "$root/v14/environment.ps1"
$kb=Join-Path $env:TEMP "balanced-demo-$Port"
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    throw "Port $Port is in use"
}
if (Test-Path -LiteralPath $kb) {
    $item=Get-Item -LiteralPath $kb
    if ($item.LinkType -or !(Test-Path -LiteralPath "$kb/.balanced-demo")) {
        throw "Refusing to reuse an unmarked directory: $kb"
    }
} else {
    New-Item -ItemType Directory -Path $kb | Out-Null
    New-Item -ItemType File -Path "$kb/.balanced-demo" | Out-Null
}
Set-Location -LiteralPath $root
Write-Host "http://127.0.0.1:$Port/#week   $kb"
& $py -m v13.web --port $Port --kb $kb
exit $LASTEXITCODE
