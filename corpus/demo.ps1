param(
    [ValidateSet('start','status','stop','restart')][string]$Action='status',
    [ValidateSet(8744,8745,8746,8747,18745,18746,18747,18748,18749,18750,18751,18752)][int]$Port=8747,
    [string]$Dependencies
)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
. "$root/v14/environment.ps1" -Managed
$state=Join-Path $root ".tools/demo-$port/server-$port.json"
$owners=@(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)
if ($owners.Count) {
    if (!(Test-Path -LiteralPath $state)) { throw "Port $port is in use" }
    $mark=Get-Content -LiteralPath $state -Raw | ConvertFrom-Json
    $proc=Get-Process -Id $mark.pid
    if ($owners.Count -ne 1 -or $owners[0].LocalAddress -ne '127.0.0.1' -or
        $owners[0].OwningProcess -ne $proc.Id -or $proc.StartTime.ToFileTimeUtc().ToString() -ne $mark.started) {
        throw "Port $port owner mismatch"
    }
} elseif ($Action -eq 'stop') { 'Not running'; return }
& "$root/notebook.ps1" -Action $Action -Demo -Port $port -Dependencies $Dependencies
