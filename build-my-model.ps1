$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$promptPath = Join-Path $PSScriptRoot "prompts\system.txt"
if (-not (Test-Path $promptPath)) {
    throw "Missing prompts\system.txt"
}

$systemPrompt = Get-Content $promptPath -Raw -Encoding UTF8
if ($systemPrompt.Contains('"""')) {
    throw 'The system prompt cannot contain three consecutive double quotes.'
}

$modelText = @"
FROM llama3.2:3b
PARAMETER temperature 0.7
PARAMETER num_ctx 4096
SYSTEM """$($systemPrompt.TrimEnd())
"""
"@
$modelPath = Join-Path $PSScriptRoot "Modelfile"
[System.IO.File]::WriteAllText($modelPath, $modelText, [System.Text.UTF8Encoding]::new($false))

& ollama create teddy-local -f $modelPath
if ($LASTEXITCODE -ne 0) {
    throw "Could not build teddy-local."
}
Write-Host "Built teddy-local from prompts\system.txt"
