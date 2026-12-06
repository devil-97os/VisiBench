param([ValidateSet('cpu','gpu')][string]$Device='gpu')
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
function dockerChecked { & docker @args; if ($LASTEXITCODE) { throw "Docker command failed (exit $LASTEXITCODE)" } }
dockerChecked build -t visibench:judge .
if ($Device -eq 'gpu') {
    docker run --rm --gpus all --entrypoint nvidia-smi visibench:judge -L
    if ($LASTEXITCODE) { Write-Warning 'Docker GPU access unavailable. Starting CPU mode.'; $Device='cpu' }
}
$env:VISIBENCH_DEVICE=$Device
dockerChecked build -t ai-api:latest -f deploy/Dockerfile.api .
$files=@('-f','compose.yaml','-f','compose.full.yaml')
if ($Device -eq 'gpu') {
    if (-not (docker image ls -q visibench:gpu-runtime)) { dockerChecked build -t visibench:gpu-runtime -f deploy/Dockerfile.ml . }
    $env:VISIBENCH_RUNTIME='visibench:gpu-runtime'
    $files+=@('-f','compose.gpu.yaml')
} else {
    if (-not (docker image ls -q visibench:cpu)) { dockerChecked build -t visibench:cpu -f Dockerfile.cpu . }
    $env:VISIBENCH_RUNTIME='visibench:cpu'
}
if ((Test-Path .env -PathType Leaf) -and (Test-Path experiments/gemini_diagnostic/experiment.json) -and (Test-Path experiments/groq_diagnostic/experiment.json)) {
    $files+=@('-f','compose.cloud.yaml')
}
dockerChecked compose @files up --build -d --wait
