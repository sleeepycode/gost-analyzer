# Requires images built by start.ps1. Run each suite without network access.
$ErrorActionPreference = 'Stop'
$root = (Get-Location).Path
$temp = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
python -m pip install --disable-pip-version-check --quiet --target "$temp/runner" 'pytest==8.3.5'
if ($LASTEXITCODE) { throw 'pytest setup failed' }
$failed = @()
foreach ($item in 'backend:api','doc-service:doc','ml-service:ml') {
    $service, $image = $item.Split(':')
    $extra = @()
    if ($image -eq 'ml') { $extra = @('-v',"$temp/runner:/runner:ro") }
    docker run --rm --network none -w /tmp -v "$root/${service}:/check:ro" -v "${temp}:/results" @extra -e PYTHONPATH=/check:/runner -e DATABASE_URL=sqlite:// -e STORAGE_DIR=/tmp/storage -e PROJECTS_DIR=/tmp/projects -e OUTPUT_DIR=/tmp/output -e INPUT_DIR=/tmp/input -e REPORT_DIR=/tmp/report "gost-qa-$image" python -B -m pytest -p no:cacheprovider -o addopts= -q /check/tests --disable-warnings "--junitxml=/results/$service.xml"
    if ($LASTEXITCODE) { $failed += $service }
}
Write-Output "JUnit: $temp"
if ($failed) { throw "Failed: $failed" }
