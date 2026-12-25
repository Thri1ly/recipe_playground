$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:PYTHONUTF8 = '1'
$env:PATH = "$PWD\.tools;$PWD\.venv\Scripts;$env:PATH"
if (!(Test-Path .venv\Scripts\python.exe)) {
  uv venv --python 3.12.13 --seed .venv
  if ($LASTEXITCODE) { throw 'venv' }
}
python -m pip install -r requirements.txt
if ($LASTEXITCODE) { throw 'dependencies' }
java -version
if ($LASTEXITCODE) { throw 'Java required for full evaluation' }
New-Item .tools -ItemType Directory -Force | Out-Null
if (!(Test-Path .tools\robot.jar)) {
  curl.exe -fLsS --retry 3 https://github.com/ontodev/robot/releases/download/v1.9.11/robot.jar -o .tools/robot.jar
}
if ((Get-FileHash .tools\robot.jar).Hash -ne '53cd275c8e4c0dad1fc2c1c34174876795cd7d6b6926e1444adcbb0cb3c7ab26') {throw 'ROBOT digest mismatch'}
  '@java -Xmx3g -jar "%~dp0robot.jar" %*' | Set-Content -Encoding ascii .tools/robot.cmd
robot validate-profile --help
if ($LASTEXITCODE) {throw 'ROBOT preflight'}
function Invoke-RecipeStage([string]$File, [string[]]$Flags) {
  python "scripts/$File.py" @Flags
  if ($LASTEXITCODE -ne 0) { throw $File }
}
Invoke-RecipeStage 00_sample_corpus
Invoke-RecipeStage 01_extract_terms
foreach ($phase in 'pilot','full') {
  $flags = @()
  if ($phase -eq 'pilot') {$flags = @('--pilot')}
  Invoke-RecipeStage 02_build_tbox $flags
  Invoke-RecipeStage 03_build_abox $flags
  python scripts/04_run_evaluation.py @flags
  $rc = $LASTEXITCODE
  if ($rc -notin @(0,2)) {throw "Evaluation failed in $phase"}
}
exit $rc
