[CmdletBinding()]
param(
    [string]$ChatModel = "llama3.2:3b",
    [string]$EmbedModel = "nomic-embed-text"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Find-Ollama {
    $command = Get-Command ollama -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }

    $commonPath = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
    if (Test-Path $commonPath) {
        $env:PATH = "$(Split-Path $commonPath);$env:PATH"
        return $commonPath
    }
    return $null
}

$ollama = Find-Ollama
if (-not $ollama) {
    Write-Host "Ollama is not installed. Downloading the official installer script..."
    $installerScript = Join-Path $env:TEMP "ollama-install.ps1"
    Invoke-WebRequest -UseBasicParsing "https://ollama.com/install.ps1" -OutFile $installerScript
    & $installerScript
    Remove-Item $installerScript -Force -ErrorAction SilentlyContinue
    $ollama = Find-Ollama
    if (-not $ollama) {
        throw "Ollama installation finished, but ollama.exe was not found. Reopen PowerShell and rerun SETUP.ps1."
    }
}

Write-Host "Using $(& $ollama --version)"

# Start the desktop server if it is not already answering locally.
try {
    Invoke-RestMethod "http://localhost:11434/api/version" -TimeoutSec 2 | Out-Null
} catch {
    Start-Process -FilePath $ollama -ArgumentList "serve" -WindowStyle Hidden
    $ready = $false
    foreach ($attempt in 1..30) {
        Start-Sleep -Seconds 1
        try {
            Invoke-RestMethod "http://localhost:11434/api/version" -TimeoutSec 2 | Out-Null
            $ready = $true
            break
        } catch { }
    }
    if (-not $ready) { throw "Ollama did not start on http://localhost:11434." }
}

Write-Host "Downloading chat model $ChatModel..."
& $ollama pull $ChatModel
if ($LASTEXITCODE -ne 0) { throw "Could not pull $ChatModel." }

Write-Host "Downloading document embedding model $EmbedModel..."
& $ollama pull $EmbedModel
if ($LASTEXITCODE -ne 0) { throw "Could not pull $EmbedModel." }

Write-Host "Building the teddy-local model..."
& $ollama create teddy-local -f (Join-Path $PSScriptRoot "Modelfile")
if ($LASTEXITCODE -ne 0) { throw "Could not build teddy-local." }

Write-Host "Running a local API check..."
$body = @{
    model = $ChatModel
    prompt = "Reply with exactly: Local AI ready"
    stream = $false
} | ConvertTo-Json
$request = @{
    Uri = "http://localhost:11434/api/generate"
    Method = "Post"
    ContentType = "application/json"
    Body = $body
    TimeoutSec = 300
}
$response = Invoke-RestMethod @request
Write-Host $response.response
Write-Host "Setup complete. Run .\START-CHAT.bat or python .\chat.py --model teddy-local"
