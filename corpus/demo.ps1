param(
    [ValidateSet('start','status','stop','restart')][string]$Action='status',
    [ValidateSet(8744,8745,8746,8747,18745,18746,18747,18748,18749,18750,18751,18752)][int]$Port=8747,
    [string]$Dependencies
)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
if (!$Dependencies) {
    $Dependencies=if (Test-Path -LiteralPath "$root/.venv/Scripts/python.exe") {
        $root
    } else { Join-Path (Split-Path $root -Parent) 'recipe-v1.4' }
}
$env:TEMP=$env:TMP=Join-Path $root ".tools"
New-Item -ItemType Directory -Path $env:TEMP -Force | Out-Null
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
$env:RECIPE_INFERENCE_FAST='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:ROBOT_JAR=Join-Path $Dependencies '.tools/robot.jar'
& "$root/notebook.ps1" -Action $Action -Demo -Port $port -Dependencies $Dependencies
