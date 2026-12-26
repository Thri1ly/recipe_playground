param(
    [Parameter(Mandatory)][string]$Python,
    [Parameter(Mandatory)][string]$Jar,
    [Parameter(Mandatory)][string]$Tree,
    [Parameter(Mandatory)][string]$OutputDirectory,
    [int]$Rounds=3
)
$ErrorActionPreference = 'Stop'
$Python = (Resolve-Path -LiteralPath $Python).Path
$env:ROBOT_JAR = (Resolve-Path -LiteralPath $Jar).Path
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$Tree = (Resolve-Path -LiteralPath $Tree).Path
$directory = (New-Item -ItemType Directory -Path $OutputDirectory).FullName
$env:TEMP = $env:TMP = (New-Item -ItemType Directory -Path "$directory/tmp").FullName
foreach ($round in 1..$Rounds) {
    $proc = Start-Process -FilePath $Python -ArgumentList "-B -m scripts.bench_ingest $round" -WorkingDirectory $Tree -WindowStyle Hidden -PassThru -Wait -RedirectStandardOutput "$directory/$round.jsonl" -RedirectStandardError "$directory/tmp/$round.err"
    if ($proc.ExitCode -ne 0) { throw "Round $round failed, see tmp/$round.err" }
}
