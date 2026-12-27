param(
    [ValidateSet('start','status','stop','restart')][string]$Action='status',
    [string]$Dependencies
)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
& "$root/corpus/demo.ps1" -Action $Action -Port 8744 -Dependencies $Dependencies
