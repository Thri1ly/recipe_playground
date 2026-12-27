param(
    [ValidateSet('start','stop','restart','status')][string]$Action='start',
    [ValidateRange(1024,65535)][int]$Port=8731,
    [switch]$Demo,
    [string]$Dependencies=$PSScriptRoot
)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$base="http://127.0.0.1:$Port"
$folder=if ($Demo) { ".tools/demo-$Port" } else { 'user_kb' }
$state=Join-Path $folder "server-$Port.json"
$py=Join-Path $Dependencies '.venv/Scripts/python.exe'
function Get-NotebookSession {
    try { Invoke-RestMethod -Uri "$base/api/session" -TimeoutSec 3 -NoProxy } catch { $null }
}
function Get-NotebookProcess {
    if (!(Test-Path -LiteralPath $state)) {return}
    $info=Get-NotebookSession
    if (!$info -or $info.app -ne 'recipe-v13' -or !(Test-Path -LiteralPath $state)) {return}
    $mark=Get-Content -LiteralPath $state -Raw | ConvertFrom-Json
    $proc=Get-Process -Id $info.pid -ErrorAction SilentlyContinue
    if ($proc -and $mark.pid -eq $proc.Id -and $mark.started -eq $proc.StartTime.ToFileTimeUtc().ToString()) {return $proc}
}
$current=Get-NotebookProcess
if ($Action -in 'restart','stop') {
    if ($current) {
        Stop-Process -InputObject $current
        $current.WaitForExit(8000) | Out-Null
        if (!$current.HasExited) {throw 'Stop failed'}
        Remove-Item -LiteralPath $state
        "Stopped PID $($current.Id)"
        $current=$null
    } elseif (Get-NotebookSession) {throw 'Unmanaged process on port. Refusing to stop.'}
    if ($Action -eq 'stop') {return}
}
if ($current) {"$base/ PID $($current.Id)"; return}
if ($Action -eq 'status') {'Not running'; return}
if (!(Test-Path -LiteralPath $py)) {throw 'Install .venv first (v13/README.md)'}
$portable=Test-Path -LiteralPath "$PSScriptRoot/.tools/java/bin/java.exe"
if ($portable -or !$env:ROBOT_JAR) {$env:ROBOT_JAR=Join-Path $Dependencies '.tools/robot.jar'}
if ((Get-FileHash $env:ROBOT_JAR).Hash -ne '53cd275c8e4c0dad1fc2c1c34174876795cd7d6b6926e1444adcbb0cb3c7ab26') {throw 'Wrong ROBOT jar'}
if (!$portable) {Get-Command java -ErrorAction Stop | Out-Null}
if (Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue) {throw "Port $Port occupied"}
$env:PYTHONUTF8='1'
New-Item -ItemType Directory -Force -Path $folder | Out-Null
$proc=Start-Process -FilePath $py -ArgumentList '-B','-m','v13.web','--port',$Port,'--kb',$folder -WindowStyle Hidden -WorkingDirectory $PSScriptRoot -PassThru -RedirectStandardError "$folder/server-$Port.log"
for ($i=0;$i -lt 45;$i++) {
    Start-Sleep -Milliseconds 400
    if ($proc.HasExited) {break}
    $info=Get-NotebookSession
    if ($info -and $info.app -eq 'recipe-v13') {
        $live=Get-CimInstance Win32_Process -Filter "ProcessId=$($info.pid)"
        if ($info.pid -ne $proc.Id -and $live.ParentProcessId -ne $proc.Id) {throw 'Unrelated PID'}
        $started=(Get-Process -Id $info.pid).StartTime.ToFileTimeUtc().ToString()
        @{pid=$info.pid;started=$started;port=$Port} | ConvertTo-Json | Set-Content -LiteralPath $state
        "$base/ PID $($info.pid)"
        return
    }
}
throw "Startup failed. See $folder/server-$Port.log"
