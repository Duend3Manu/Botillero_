# Verifica sintaxis del puente Baileys y ejecuta todas las pruebas de FastAPI
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

Write-Host "1/2 Verificando sintaxis de bridge-wa..." -ForegroundColor Cyan
Push-Location "$root\bridge-wa"
npm run check
node --check src/media-stickers.js
Pop-Location

Write-Host "2/2 Ejecutando suite pytest en brain/..." -ForegroundColor Cyan
Push-Location "$root\brain"
..\.venv\Scripts\python.exe -m pytest -v
Pop-Location

Write-Host "✅ BoTillero 2.0 verificado correctamente." -ForegroundColor Green
