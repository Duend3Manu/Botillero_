# BoTillero 2.0 — Guía de Operación (Windows)

BoTillero 2.0 separa el sistema en cuatro pilares independientes comunicados por API HTTP local con token interno (`X-Botillero-Token`):

1. **`brain/` (Python + FastAPI, puerto `8000`)**: Cerebro central, comandos, scripts Python, IA Gemini, base de datos SQLite (`messages.db` en modo `WAL`), monitoreo e historial de incidentes.
2. **`bridge-wa/` (Node.js + Baileys, puerto `3001`)**: Puente exclusivo de WhatsApp (sesión QR, mensajes, audios, menciones, eventos de edición/eliminación y bienvenida).
3. **`automation/` (n8n en Docker Desktop, puerto `5678`)**: Orquestación de tareas programadas y flujos con persistencia en el volumen `botillero_n8n_data`.
4. **`office-3d/` (Three.js, servido en `/office/`)**: Oficina virtual isométrica y tablero de control conectados en tiempo real a FastAPI.

---

## 1. Configuración inicial (`.env`)

Asegúrate de tener estas variables en tu archivo `.env` (en la raíz `c:\bots\botillero\.env`):

```env
BOTILLERO_BRAIN_HOST=127.0.0.1
BOTILLERO_BRAIN_PORT=8000
BOTILLERO_INTERNAL_TOKEN=pon-aqui-tu-clave-secreta
NOTIFICATION_GROUP_ID=1234567890@g.us
GEMINI_API_KEY=tu-api-key
WEATHER_API_KEY=tu-api-key
VIRUSTOTAL_API_KEY=tu-api-key
# Opcional: scheduler interno como respaldo de n8n (true/false)
BOTILLERO_INTERNAL_SCHEDULER=false
```

---

## 2. Arrancar BoTillero 2.0 en Windows

### Opción rápida (FastAPI + Puente WhatsApp)
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-v2-dev.ps1
```

### Opción manual (ventanas separadas)
- **Cerebro FastAPI:**
  ```powershell
  cd c:\bots\botillero\brain
  ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
  ```
- **Puente WhatsApp (Baileys):**
  ```powershell
  cd c:\bots\botillero\bridge-wa
  npm start
  ```
  *(La primera vez mostrará un QR en consola para vincular WhatsApp; la sesión queda guardada en `bridge-wa/auth_info/`).*
  Los comandos muestran una reacción de espera y una confirmación; los audios se envían como archivos de audio y mencionar `bot` activa una respuesta del asistente.
  Los comandos `!ping` y `/ping` muestran el estado del bot, WhatsApp, RAM, CPU, disco, sistema operativo, tráfico, tiempo desde cada reinicio y antigüedad de la imagen Docker. El ánimo cambia según el uso de memoria y el tiempo activo/desde la actualización.

---

## 3. Ver la Oficina Virtual 3D

Con FastAPI encendido, abre en tu navegador:
- **http://127.0.0.1:8000/office/**

Ingresa tu `BOTILLERO_INTERNAL_TOKEN` arriba a la derecha y presiona **Conectar**.

También puedes revisar la salud de toda la pila en `http://127.0.0.1:8000/api/v1/monitor/stack` (enviando la cabecera `X-Botillero-Token`).

---

## 4. Levantar n8n (Docker Desktop)

1. Abre **Docker Desktop** en Windows.
2. Ejecuta:
   ```powershell
   cd c:\bots\botillero\automation
   docker compose up -d
   ```
3. Entra a **http://localhost:5678** e importa la plantilla `automation/workflows/botillero_monitoreo.json`.

> El `docker-compose.yml` lee el `.env` de la raíz del proyecto (una sola fuente de secretos, incluido `BOTILLERO_INTERNAL_TOKEN`), así que no necesitas mantener un `.env` aparte en `automation/`.

---

## 4b. Pila completa con Docker (opcional)

Para levantar TODA la pila (cerebro + puente + n8n) en contenedores:

```powershell
cd c:\bots\botillero
docker compose up -d --build
# Abre el QR de WhatsApp en el navegador:
start http://localhost:3001/qr
# También puedes verlo en los logs:
docker compose logs -f bridge
```

- Cerebro: `http://127.0.0.1:8000` · Puente: `3001` · n8n: `5678` · Oficina: `http://127.0.0.1:8000/office/`.
- Se montan como volúmenes: `messages.db`, `backups/`, `mp3/`, `signos/`, `chistes/`, `config/`, `src/data/` y la sesión de WhatsApp (`bridge-wa/auth_info/`).
- Para apagar: `docker compose down`.

---

## 5. Pruebas automatizadas y respaldo

- **Ejecutar pruebas de Python:**
  ```powershell
  cd c:\bots\botillero\brain
  ..\.venv\Scripts\python.exe -m pytest -v
  ```
- **Verificar sintaxis del puente Node.js:**
  ```powershell
  cd c:\bots\botillero\bridge-wa
  npm run check
  ```
- **Migración idempotente de JSON antiguos a SQLite:**
  ```powershell
  cd c:\bots\botillero\brain
  ..\.venv\Scripts\python.exe -m app.db.migrate_legacy
  ```
