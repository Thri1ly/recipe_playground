# Dot-source with $root and $Dependencies set. The notebook checks tools only when starting.
param([switch]$Managed)
if (!$Dependencies) {
    $Dependencies=if (Test-Path -LiteralPath "$root/.venv/Scripts/python.exe") {
        $root
    } else { Join-Path (Split-Path $root -Parent) 'recipe-v1.4' }
}
$env:ROBOT_JAR=Join-Path $Dependencies '.tools/robot.jar'
if (!$Managed) {
    $py=(Resolve-Path -LiteralPath "$Dependencies/.venv/Scripts/python.exe").Path
    $env:ROBOT_JAR=(Resolve-Path -LiteralPath $env:ROBOT_JAR).Path
}
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$env:RECIPE_INFERENCE_FAST='1'
$env:TEMP=$env:TMP=(New-Item -ItemType Directory -Path "$root/.tools" -Force).FullName
