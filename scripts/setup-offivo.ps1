# Clona la oficina offivo (fork de oficina-agentes-3d) en ./offivo si no existe.
# Uso:  .\scripts\setup-offivo.ps1
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$target = Join-Path $root "offivo"

if (Test-Path (Join-Path $target "server.py")) {
    Write-Host "offivo ya está clonado en $target" -ForegroundColor Green
    exit 0
}

git clone --depth 1 https://github.com/HaaaZHaaaZ/oficina-agentes-3d.git $target

# Archivos que el cerebro mantiene actualizados (deben existir antes del up).
$dataDir = Join-Path $root "offivo_data"
New-Item -ItemType Directory -Force -Path $dataDir | Out-Null
foreach ($name in @("agents.json", "data.json")) {
    $p = Join-Path $dataDir $name
    if (-not (Test-Path $p)) { Set-Content -Path $p -Value "{}" -Encoding UTF8 }
}

Write-Host ""
Write-Host "Listo. Para levantar la oficina offivo:" -ForegroundColor Cyan
Write-Host "  docker compose --profile offivo up -d --build"
Write-Host "Luego abrí: http://127.0.0.1:9502"
Write-Host "(El cerebro escribe offivo_data/agents.json cada 5 s con tus agentes.)"
