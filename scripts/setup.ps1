param([switch]$SkipModels)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$upstreamRoot = Join-Path $projectRoot 'upstream\SolidworksMCP'
$revision = '38468b32890a9fc4c4aeec50fa97f679496c4524'
Set-Location -LiteralPath $projectRoot
if (-not (Test-Path -LiteralPath (Join-Path $upstreamRoot '.git'))) {
    $oldSmudge = $env:GIT_LFS_SKIP_SMUDGE
    try {
        $env:GIT_LFS_SKIP_SMUDGE = '1'
        git clone --no-checkout https://github.com/czuryk/SolidworksMCP.git $upstreamRoot
        if ($LASTEXITCODE -ne 0) { throw 'Upstream clone failed' }
        git -C $upstreamRoot checkout --detach $revision
        if ($LASTEXITCODE -ne 0) { throw 'Pinned revision checkout failed' }
    } finally {
        $env:GIT_LFS_SKIP_SMUDGE = $oldSmudge
    }
}
$actualRevision = git -C $upstreamRoot rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $actualRevision -ne $revision) {
    throw "Upstream HEAD must be $revision; preserve local changes and review manually"
}
if (-not $SkipModels) {
    git -C $upstreamRoot lfs pull
    if ($LASTEXITCODE -ne 0) { throw 'Git LFS model download failed' }
}
$pythonExe = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonExe)) {
    py -3.12 -m venv (Join-Path $projectRoot '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 x64 is required to create the isolated environment' }
}
uv pip sync --python $pythonExe (Join-Path $projectRoot 'requirements.lock.txt')
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
Write-Output 'Setup complete. Run .venv\Scripts\python.exe scripts\baseline.py --live'
