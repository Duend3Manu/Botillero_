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

Write-Host ""
Write-Host "Listo. Para levantar la oficina offivo:" -ForegroundColor Cyan
Write-Host "  docker compose --profile offivo up -d --build"
Write-Host "Luego abrí: http://127.0.0.1:9502"
Write-Host "(El cerebro escribe offivo_data/agents.json cada 5 s con tus agentes.)"
