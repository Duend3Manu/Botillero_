# Verifica sintaxis del puente Baileys y ejecuta todas las pruebas de FastAPI
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

Write-Host "1/2 Verificando sintaxis de bridge-wa..." -ForegroundColor Cyan
Push-Location "$root\bridge-wa"
npm run check
if ($LASTEXITCODE -ne 0) { Pop-Location; Write-Host "❌ Falló npm run check" -ForegroundColor Red; exit 1 }
node --check src/media-stickers.js
if ($LASTEXITCODE -ne 0) { Pop-Location; Write-Host "❌ Falló node --check media-stickers" -ForegroundColor Red; exit 1 }
Pop-Location

Write-Host "2/2 Ejecutando suite pytest en brain/..." -ForegroundColor Cyan
Push-Location "$root\brain"
..\.venv\Scripts\python.exe -m pytest -v
$pytestExit = $LASTEXITCODE
Pop-Location
if ($pytestExit -ne 0) { Write-Host "❌ Falló la suite pytest (exit $pytestExit)" -ForegroundColor Red; exit $pytestExit }

Write-Host "✅ BoTillero 2.0 verificado correctamente." -ForegroundColor Green
