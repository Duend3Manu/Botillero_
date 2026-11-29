# BoTillero 2.0 — Resumen General

Documento único de referencia: qué es, cómo funciona, comandos, arranque y todo lo que se mejoró.

---

## 1. Qué es

Bot de WhatsApp con cerebro en Python (FastAPI), puente en Node.js (Baileys), automatización en n8n y una oficina virtual 3D de monitoreo. Mantiene comandos de servicios chilenos (clima, metro, sismos, farmacias, indicadores, fútbol), administración de grupos, resúmenes con IA y alertas.

---

## 2. Arquitectura (4 pilares)

| Pilar | Tecnología | Puerto | Rol |
|---|---|---|---|
| `brain/` | Python + FastAPI | `8000` | Cerebro: comandos, SQLite, IA Gemini, monitoreo, `/api/v1/*` protegido |
| `bridge-wa/` | Node.js + Baileys | `3001` | Puente WhatsApp: sesión QR, mensajes, audios, admin de grupos |
| `automation/` | n8n (Docker) | `5678` | Orquestación de tareas programadas vía HTTP |
| `office-3d/` | Three.js | `/office/` | Oficina virtual isométrica + tablero en vivo |

Además: `brain/scripts/python/` contiene los scripts que ejecuta el cerebro (fútbol, clima, horóscopo, etc.).

---

## 3. Flujo de un mensaje

1. Llega un mensaje a WhatsApp → **`bridge-wa`** lo captura (`messages.upsert`).
2. El bridge hace `POST /api/v1/whatsapp/events` al **cerebro** con el header `X-Botillero-Token` y datos del evento (`chat_id`, `sender_id`, `text`, `is_group`, `mentioned_ids`…).
3. El **cerebro** (`app/api/v1/whatsapp.py`):
   - Registra el mensaje en el contador del grupo.
   - Lo guarda en el buffer de `!recap`.
   - Lo cachea 5 min para detectar ediciones/eliminaciones.
   - Llama a `route_command_full` → `command_router`.
4. El cerebro responde `{reply_text, media_path, action, action_payload}`.
5. El **bridge** aplica la respuesta:
   - `audio` → envía nota de voz.
   - `tag_all` → menciona a todos.
   - `kick` / `ban_temp` / `add_participant` → valida admin y ejecuta.
   - `reply_text` → responde texto.

---

## 4. Enrutamiento de comandos

- `parse_command(text)` normaliza prefijo (`!` o `/`), comando y argumentos, y resuelve **aliases**.
- `route_command_full`: maneja comandos con efectos especiales (`!recap`, `!cumpleaños`, `!audios`, `!chiste`, `!todos`, `!kick`, `!agregar`, `!ban`).
- `route_command`: resuelve el resto. Puede:
  - Responder en Python (`!ping`, `!menu`, `!ayuda`, `!clima`, `!sismos`, `!pat`, `!num`…).
  - Llamar a un **servicio** (`state_service`, `utility_service`, `extras_service`, `ai_service`…).
  - Ejecutar un **script** de `brain/scripts/python/` (`SIMPLE_SCRIPT_MAP`) vía `script_runner` (subprocess, timeout 30 s, registra `job_runs` y actualiza el agente Dev).

---

## 5. Comandos disponibles

**⚙️ Servicios**
`!clima [ciudad]` · `!valores` · `!feriados` · `!far [comuna]` · `!metro` · `!sismos` · `!sec` · `!transbank` · `!ping`

**🔎 Información**
`!noticias` · `!streaming` · `!pat [patente]` · `!num [teléfono]` · `!whois [dominio/ip]` · `!nic [dominio.cl]` · `!random` · `!analiza [url]` · `!id`

**⚽ Fútbol**
`!tabla` · `!partidos` · `!prox` · `!liga` · `!cliga` · `!clasi` · `!tclasi`

**🔮 Entretenimiento**
`!horoscopo [signo]` · `!chino [signo]` · `!chiste` · `!audios`

**📋 Grupo y estado**
`!contador` · `!actividad [nombre|número|@mención]` · `!ticket [texto]` · `!caso [texto]` · `!cumpleaños` · `!recap` · `!todos [mensaje]` · `!ia [texto]`

**🛠️ Admin de grupo**
`!kick` · `!agregar [número]` · `!ban [min]` · `!s` (sticker) · `!toimg` (sticker a imagen)

**🎉 Extras**
`!18` · `!navidad` · `!añonuevo` · `!menu` · `!ayuda [comando]`

**Aliases útiles:** `!selecciontabla`→`!tclasi`, `!seleccionpartidos`→`!clasi`, `!grupos`→`!cliga`, `!ligatabla`→`!tabla`, `!ligapartidos`→`!prox`, `!patente`→`!pat`, `!tel`→`!num`, `!precio`/`!desc`→`!oferta`.

---

## 6. Base de datos (SQLite, modo WAL)

`messages.db` en la raíz. Solo el cerebro Python escribe.

| Tabla | Uso |
|---|---|
| `messages` | Caché 5 min para detectar edición/eliminación |
| `message_counters` | Contador y última actividad por usuario/grupo |
| `tickets` / `casos` | Tickets y base de casos |
| `birthdays` | Cumpleaños |
| `scheduled_tasks` | Tareas programadas (desbaneos, etc.) |
| `job_runs` | Historial de ejecuciones de scripts/tareas |
| `incidents` | Incidentes con anti-spam de alertas (30 min) |
| `agent_states` / `office_events` | Estado y eventos de los agentes (oficina 3D) |
| `recap_messages` | Buffer persistente para `!recap` |
| `api_usage` | Control de uso de APIs |

---

## 7. Seguridad

- Todos los endpoints sensibles exigen la cabecera `X-Botillero-Token`.
- Comparación en tiempo constante (`secrets.compare_digest`).
- Son públicos: `/health` (cerebro), `/health` (bridge) y `/healthz` (n8n).
- **Token único** en el `.env` de la raíz; el `docker-compose` lo hereda (no hay copias).

---

## 8. Configuración (`.env` en la raíz)

```env
BOTILLERO_INTERNAL_TOKEN=...      # clave interna (generada)
NOTIFICATION_GROUP_ID=            # ID del grupo de alertas (pendiente)
GEMINI_API_KEY=...                # IA para !ia y !recap
WEATHER_API_KEY=...               # !clima
VIRUSTOTAL_API_KEY=...            # !analiza
# Opcional:
BOTILLERO_INTERNAL_SCHEDULER=false  # true = scheduler interno (respaldo de n8n)
BOTILLERO_N8N_URL=http://127.0.0.1:5678
```

---

## 9. Cómo arrancar

### Opción A — Local (sin Docker; sirve para escanear el QR ya)
```powershell
cd c:\bots\botillero
powershell -ExecutionPolicy Bypass -File .\scripts\start-v2-dev.ps1
```
1. Escanea el QR que sale en la ventana de `bridge-wa`.
2. Abre `http://127.0.0.1:8000/office/` e ingresa el token.

### Opción B — Pila completa con Docker
```powershell
cd c:\bots\botillero
docker compose up -d --build
docker compose logs -f bridge   # aquí aparece el QR
```
Cerebro `8000` · Puente `3001` · n8n `5678` · Oficina `8000/office/`. Apagar: `docker compose down`.

### Opción C — Solo n8n (cerebro en local)
```powershell
cd c:\bots\botillero\automation
docker compose up -d
```

---

## 10. Tareas programadas

| Tarea | Frecuencia | Qué hace |
|---|---|---|
| `metro_check` | cada 5 min | Revisa el estado del Metro y alerta si hay cierre |
| `transbank_check` | cada 10 min | Revisa caídas de Transbank |
| `daily_backup` | diario ~03:00 | Respaldo de SQLite (poda los antiguos) |

- **n8n** las ejecuta llamando a `/api/v1/tasks/run/{tarea}` (el workflow usa `$env.BOTILLERO_BRAIN_URL`).
- **Scheduler interno** (respaldo): con `BOTILLERO_INTERNAL_SCHEDULER=true` el cerebro las corre solo, sin depender de n8n.

---

## 11. Oficina 3D

- `http://127.0.0.1:8000/office/`
- Consulta `/api/v1/office/state` y `/api/v1/monitor/incidents` cada 4 s.
- 6 agentes (Director, Dev, Monitor, Projects, Automation, Supervisor) con estado real: el **Dev** refleja la última ejecución de scripts, el **Monitor** los incidentes.
- Permite resolver incidentes y lanzar respaldo desde el panel.

---

## 12. Pruebas y CI

```powershell
# Suite completa (pytest + sintaxis del bridge)
powershell -ExecutionPolicy Bypass -File .\scripts\check-v2.ps1
```
- **55 tests** `pytest` en `brain/tests/` (aislados con SQLite temporal, nunca tocan la BD real).
- `npm run check` valida la sintaxis del bridge.
- **CI**: `.github/workflows/ci.yml` corre ambos en cada push/PR.

---

## 13. Mejoras implementadas (resumen)

**Funcionalidad**
- Comandos de fútbol `!liga`, `!cliga`, `!tclasi`, `!clasi` (ESPN + campeonatochileno.cl).
- Menú completo (catálogo de ~40 comandos) y `!ayuda`.
- `!actividad` con menciones (`@usuario`).
- `!recap` persistente en SQLite (sobrevive reinicios).
- Scheduler interno como respaldo de n8n.
- Endpoint de salud de la pila `/api/v1/monitor/stack`.
- Oficina 3D viva (Dev refleja scripts).

**Infra / calidad**
- Scripts movidos a `brain/scripts/python/` (cerebro autocontenido).
- `docker-compose.yml` de la pila completa (brain + bridge + n8n).
- CI con GitHub Actions.
- Tests aislados de la BD real.
- `check-v2.ps1` ahora falla de verdad si pytest falla.
- Catálogo de comandos separado (`command_catalog.py`).
- Dependencias de scripts declaradas en `brain/requirements.txt`.
- `playwright` opcional (arregla `!random`/`!streaming`).
- Token único para todos los pilares (un solo `.env`).

---

## 14. Pendientes / recordatorios

- **`NOTIFICATION_GROUP_ID`**: vacío; las alertas no se envían hasta poner el ID del grupo.
- **Docker Desktop**: no está instalado (hace falta para n8n / pila Docker). Requiere instalación manual con permisos de administrador.
- **Rotar claves** expuestas (Gemini / Weather / Virustotal) cuando corresponda.
- Rama activa: `v2-arquitectura` (main queda como respaldo estable).
