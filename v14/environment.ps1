# Shared by both foreground demos. Dot-source with $root and $Dependencies set.
if (!$Dependencies) {
    $Dependencies=if (Test-Path -LiteralPath "$root/.venv/Scripts/python.exe") {
        $root
    } else { Join-Path (Split-Path $root -Parent) 'recipe-v1.4' }
}
$py=(Resolve-Path -LiteralPath "$Dependencies/.venv/Scripts/python.exe").Path
$env:ROBOT_JAR=(Resolve-Path -LiteralPath "$Dependencies/.tools/robot.jar").Path
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$env:RECIPE_INFERENCE_FAST='1'
$env:TEMP=$env:TMP=(New-Item -ItemType Directory -Path "$root/.tools" -Force).FullName
