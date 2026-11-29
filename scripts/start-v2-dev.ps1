# Inicia BoTillero 2.0 (Cerebro FastAPI + Puente Baileys) en ventanas separadas
$root = Split-Path -Parent $PSScriptRoot

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\brain'; ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\bridge-wa'; npm start"

Write-Host "FastAPI (http://127.0.0.1:8000) y bridge-wa (http://127.0.0.1:3001) iniciados." -ForegroundColor Green
