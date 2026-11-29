# Estado del Proyecto — BoTillero 2.0

Documento de continuidad para retomar el proyecto sin perder decisiones, arquitectura ni pendientes.

---

## 1. Arquitectura Implementada (4 Pilares)

1. **`brain/` (Python + FastAPI, puerto `8000`)**: Cerebro central, SQLite (`messages.db` en modo `WAL`), migración de datos, ejecución de scripts Python, IA Gemini, autosupervisión y API `/api/v1/*` protegida con `X-Botillero-Token`.
2. **`bridge-wa/` (Node.js + Baileys, puerto `3001`)**: Puente exclusivo de WhatsApp (sesión QR, mensajes, audios, stickers `!s`/`!toimg`, `!todos`, `edit`/`delete`, bienvenida y admin de grupos).
3. **`automation/` (n8n en Docker Desktop, puerto `5678`)**: `docker-compose.yml` con volumen persistente `botillero_n8n_data` + plantilla `workflows/botillero_monitoreo.json`.
4. **`office-3d/` (Three.js, servido en `/office/`)**: Oficina virtual isométrica y tablero de control conectados en vivo a `/api/v1/office/state`.

---

## 2. Terminado y Probado

- Respaldo previo de `messages.db` en `backups/`.
- Migración real de `ticket.json` (1), `casos.json` (97) y `message_counters.json` (63) a `messages.db` (`brain/app/db/migrate_legacy.py`).
- Comandos activos en Python/Baileys:
  - `!ping`, `!menu`, `!ayuda`, `!feriados`, `!valores`, `!metro`, `!transbank`, `!random`, `!streaming`, `!tabla`, `!partidos`, `!prox`, `!horoscopo`, `!chino`, `!whois`
  - `!sismos`, `!far`, `!clima`, `!sec`, `!analiza`
  - `!nic`, `!oferta`, `!kast`
  - `!contador`, `!actividad`, `!ticket`, `!caso`, `!ia`, `!recap`, `!cumpleaños`, `!audios` + `mp3/`
  - `!todos`, `!s`, `!toimg`, `!kick`, `!agregar`, `!ban`, detección de mensajes editados/eliminados y bienvenida grupal.
  - `!chiste`, `!noticias`, `!pat`, `!num`, `!id`, `!18`, `!navidad`, `!añonuevo`.
  - `!liga`, `!cliga`, `!tclasi`, `!clasi` (fútbol: Copa de la Liga y Clasificatorias Sudamericanas).
- Motor de tareas (`/api/v1/tasks/run/{task_name}`, `/api/v1/tasks/due`) + anti-spam de alertas (30 min en `incidents`).
- Scheduler interno opcional (respaldo de n8n): `BOTILLERO_INTERNAL_SCHEDULER=true` (`scheduler_service.py`).
- Salud agregada de la pila en `/api/v1/monitor/stack` (cerebro + puente WhatsApp + n8n).
- `!recap` persistente en SQLite (`recap_messages`) y `!actividad` con menciones (@usuario).
- Oficina 3D viva: el agente Dev refleja las últimas ejecuciones de scripts.
- Suite de pruebas aislada con SQLite temporal (`brain/tests/conftest.py`); nunca toca el `messages.db` real.
- CI con GitHub Actions (`.github/workflows/ci.yml`): pytest + `npm run check`.
- Scripts Python movidos a `brain/scripts/python/` (cerebro autocontenido; `script_runner` los resuelve desde ahí).
- `docker-compose.yml` raíz para la pila completa (brain + bridge + n8n) con volúmenes persistentes.
- **Pruebas:** `55/55` tests `pytest` en `brain/tests/` y `npm run check` en `bridge-wa/` pasando.
- **Guía operativa:** [README_V2.md](README_V2.md) y [start-v2-dev.ps1](scripts/start-v2-dev.ps1).

---

## 3. Decisiones Técnicas Tomadas

- `main` se mantiene intacta como respaldo estable; el desarrollo 2.0 va en la rama `v2-arquitectura`.
- Python (`brain/`) es el único dueño de escrituras en `messages.db`.
- Betano (`betano.py`, `betano_envivo.py`) fue eliminado y descartado del alcance.
- FastAPI sirve `office-3d/` directamente en `/office/`.

---

## 4. Pendiente por Hacer (Fase 7 — Puesta en Marcha)

1. **En tu terminal PowerShell (guardar progreso en Git):**
   - `git checkout -b v2-arquitectura`
   - `git add .`
   - `git commit -m "feat: arquitectura BoTillero 2.0 (FastAPI, Baileys, n8n, Oficina 3D)"`
2. **Prueba en vivo local:**
   - Agregar `BOTILLERO_INTERNAL_TOKEN` y `NOTIFICATION_GROUP_ID` a `.env`.
   - Ejecutar `.\scripts\start-v2-dev.ps1`, escanear QR en `bridge-wa` y abrir `http://127.0.0.1:8000/office/`.
3. **Automatización n8n:**
   - Instalar **Docker Desktop** en Windows.
   - Ejecutar `cd automation; docker compose up -d` e importar `automation/workflows/botillero_monitoreo.json`.
4. **Opcionales futuros:** ✅ completados
   - Comandos de fútbol (`!liga`, `!cliga`, `!tclasi`, `!clasi`): implementados con ESPN (clasificatorias) y campeonatochileno.cl (Copa de la Liga).
   - Comandos menores (`!pat`, `!num`, `!noticias`, `!oferta`, `!nic`, `!chiste`, `!kast`, `!id`): ya estaban migrados en el cerebro Python.
