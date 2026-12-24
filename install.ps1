$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

Write-Host "==> Setting up yt-dlp Studio..." -ForegroundColor Cyan

# 1. Python virtual environment
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "-> Creating Python virtual environment (.venv)..."
    python -m venv .venv
}

Write-Host "-> Installing Python dependencies (PySide6, Pillow)..."
& ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt

# 2. Local bin/ folder for portable auxiliary binaries
New-Item -ItemType Directory -Force -Path "bin" | Out-Null

# Ensure yt-dlp.exe is available
$ytdlpFound = (Test-Path "bin\yt-dlp.exe") -or (Test-Path "yt-dlp.exe") -or (Test-Path "$HOME\yt-dlp.exe") -or (Get-Command yt-dlp -ErrorAction SilentlyContinue)
if (-not $ytdlpFound) {
    Write-Host "-> Downloading official yt-dlp.exe to .\bin\yt-dlp.exe..."
    Invoke-WebRequest -Uri "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe" -OutFile "bin\yt-dlp.exe"
}

# Ensure a JavaScript runtime (Deno) is available for YouTube EJS challenges
$jsFound = (Test-Path "bin\deno.exe") -or (Get-Command deno -ErrorAction SilentlyContinue) -or (Get-Command node -ErrorAction SilentlyContinue)
if (-not $jsFound) {
    Write-Host "-> Downloading portable Deno runtime to .\bin\deno.exe (for YouTube JS challenges)..."
    $denoZip = Join-Path $env:TEMP "deno_win64.zip"
    Invoke-WebRequest -Uri "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip" -OutFile $denoZip
    Expand-Archive -Path $denoZip -DestinationPath "bin" -Force
    Remove-Item $denoZip -Force -ErrorAction SilentlyContinue
}

# 3. Generate custom icon, UI SVGs, and Desktop / Start Menu shortcuts
Write-Host "-> Generating app icon and Windows shortcuts..."
& ".venv\Scripts\python.exe" "setup_shortcut.py"

Write-Host ""
Write-Host "Setup complete! Launch 'yt-dlp Studio' from your Desktop or Start Menu." -ForegroundColor Green
