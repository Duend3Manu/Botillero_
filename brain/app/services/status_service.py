"""Métricas de ejecución para el comando ping."""

import ctypes
import logging
import os
import platform
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Set, Tuple

from app.config import settings

logger = logging.getLogger(__name__)

BUILD_TIMESTAMP_PATH = Path("/app/.botillero-build-timestamp")
PROCESS_STARTED_AT = time.monotonic()
BYTES_PER_GIB = 1024 ** 3
MESSAGES_PROCESSED = 0
COMMANDS_EXECUTED = 0
UNIQUE_USERS: Set[str] = set()


def record_message(sender_id: str, is_command: bool) -> None:
    global MESSAGES_PROCESSED, COMMANDS_EXECUTED

    MESSAGES_PROCESSED += 1
    if is_command:
        COMMANDS_EXECUTED += 1
    if sender_id:
        UNIQUE_USERS.add(sender_id)


def _read_text(path: Path) -> Optional[str]:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return None


def _read_system_memory() -> Optional[Tuple[int, int]]:
    meminfo = _read_text(Path("/proc/meminfo"))
    if not meminfo:
        return None

    values = {}
    for line in meminfo.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1].isdigit():
            values[parts[0].rstrip(":")] = int(parts[1]) * 1024

    total = values.get("MemTotal")
    available = values.get("MemAvailable", values.get("MemFree"))
    if total is None or available is None or total <= 0:
        return None
    return max(0, total - available), total


def _read_memory_stats() -> Optional[Tuple[int, int, str]]:
    cgroup_files = (
        (Path("/sys/fs/cgroup/memory.current"), Path("/sys/fs/cgroup/memory.max")),
        (
            Path("/sys/fs/cgroup/memory/memory.usage_in_bytes"),
            Path("/sys/fs/cgroup/memory/memory.limit_in_bytes"),
        ),
    )

    for usage_path, limit_path in cgroup_files:
        usage_text = _read_text(usage_path)
        if not usage_text or not usage_text.isdigit():
            continue

        usage = int(usage_text)
        limit_text = _read_text(limit_path)
        if limit_text and limit_text.isdigit():
            limit = int(limit_text)
            if usage >= 0 and limit >= usage and limit < 2 ** 60:
                return usage, limit, "contenedor"

        system_memory = _read_system_memory()
        if system_memory:
            return usage, system_memory[1], "contenedor"

    system_memory = _read_system_memory()
    if system_memory:
        return system_memory[0], system_memory[1], "sistema"
    if sys.platform == "win32":
        class MemoryStatusEx(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        status = MemoryStatusEx()
        status.dwLength = ctypes.sizeof(MemoryStatusEx)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return (
                status.ullTotalPhys - status.ullAvailPhys,
                status.ullTotalPhys,
                "sistema",
            )
    return None


def _read_cpu_load() -> Optional[Tuple[float, int]]:
    try:
        load_1m = os.getloadavg()[0]
    except (AttributeError, OSError):
        return None
    return max(0.0, load_1m), os.cpu_count() or 1


def _read_disk_usage() -> Optional[Tuple[int, int]]:
    try:
        usage = shutil.disk_usage(Path.cwd().anchor or "/")
    except OSError:
        return None
    return usage.used, usage.total


def get_system_stats() -> dict:
    """Devuelve RAM, CPU y disco actuales (para el panel del servidor)."""
    stats: dict = {}
    mem = _read_memory_stats()
    if mem:
        used, total, source = mem
        stats["ram"] = {
            "used": used,
            "total": total,
            "pct": round(used / total * 100, 1) if total else 0,
            "source": source,
        }
    cpu = _read_cpu_load()
    if cpu:
        load, cores = cpu
        stats["cpu"] = {
            "load": round(load, 2),
            "cores": cores,
            "pct": round(load / cores * 100, 1) if cores else 0,
        }
    disk = _read_disk_usage()
    if disk:
        used, total = disk
        stats["disk"] = {
            "used": used,
            "total": total,
            "pct": round(used / total * 100, 1) if total else 0,
        }
    return stats


def get_server_metrics() -> dict:
    """Métricas para el panel 'Servidor' de la oficina offivo."""
    try:
        load = [round(x, 2) for x in os.getloadavg()]
    except (AttributeError, OSError):
        load = []
    cpus = os.cpu_count() or 1

    mem = _read_memory_stats()
    mem_used = mem_total = 0
    if mem:
        mem_used, mem_total = mem[0], mem[1]

    swap_used = swap_total = 0
    meminfo = _read_text(Path("/proc/meminfo"))
    if meminfo:
        values = {}
        for line in meminfo.splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit():
                values[parts[0].rstrip(":")] = int(parts[1]) * 1024
        swap_total = values.get("SwapTotal", 0)
        swap_used = max(0, swap_total - values.get("SwapFree", 0))

    disk = _read_disk_usage()
    disk_used = disk_total = 0
    if disk:
        disk_used, disk_total = disk

    uptime = _read_system_uptime() or 0

    return {
        "load": load,
        "cpus": cpus,
        "mem_used_mb": round(mem_used / 1048576, 1),
        "mem_total_mb": round(mem_total / 1048576, 1),
        "swap_used_mb": round(swap_used / 1048576, 1),
        "swap_total_mb": round(swap_total / 1048576, 1),
        "disk_used_gb": round(disk_used / 1073741824, 1),
        "disk_total_gb": round(disk_total / 1073741824, 1),
        "uptime_h": round(uptime / 3600, 1),
        "containers": [],
    }


def _read_system_uptime() -> Optional[float]:
    if sys.platform == "win32":
        get_tick_count = ctypes.windll.kernel32.GetTickCount64
        get_tick_count.restype = ctypes.c_ulonglong
        return get_tick_count() / 1000

    value = _read_text(Path("/proc/uptime"))
    if not value:
        return None
    try:
        return max(0.0, float(value.split()[0]))
    except (IndexError, ValueError):
        logger.warning("No se pudo interpretar el tiempo activo del sistema.")
        return None


def _read_build_timestamp() -> Optional[datetime]:
    value = _read_text(BUILD_TIMESTAMP_PATH)
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        logger.warning("La fecha de build del bot no tiene un formato válido.")
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _format_bytes(value: int) -> str:
    return f"{value / BYTES_PER_GIB:.2f} GiB"


def _progress_bar(percentage: float) -> str:
    bounded_percentage = min(100.0, max(0.0, percentage))
    filled = round(bounded_percentage / 100 * 8)
    if percentage >= 90:
        color = "🔴"
    elif percentage >= 75:
        color = "🟡"
    else:
        color = "🟢"
    return f"{color} {'█' * filled}{'░' * (8 - filled)} {percentage:.1f}%"


def _format_duration(seconds: float) -> str:
    total_minutes = max(0, int(seconds // 60))
    days, remaining_minutes = divmod(total_minutes, 24 * 60)
    hours, minutes = divmod(remaining_minutes, 60)
    if days:
        day_label = "día" if days == 1 else "días"
        return f"{days} {day_label}, {hours} h"
    if hours:
        return f"{hours} h, {minutes} min"
    return f"{minutes} min"


def _get_mood(
    memory_percent: Optional[float],
    uptime_days: float,
    update_days: Optional[int],
) -> str:
    if (
        (memory_percent is not None and memory_percent >= 90)
        or uptime_days >= 30
        or (update_days is not None and update_days >= 90)
    ):
        return "🥵 Al límite; conviene revisar memoria, reiniciar o actualizar."
    if (
        (memory_percent is not None and memory_percent >= 75)
        or uptime_days >= 14
        or (update_days is not None and update_days >= 30)
    ):
        return "😮‍💨 Cansado; sería bueno darle una pausa o actualizarlo."
    if (
        (memory_percent is not None and memory_percent >= 60)
        or uptime_days >= 7
        or (update_days is not None and update_days >= 14)
    ):
        return "😐 Algo cansado, pero todavía funcionando bien."
    return "😊 De buen ánimo y funcionando con normalidad."


def _get_fatigue(uptime_days: float) -> str:
    if uptime_days >= 3:
        return "Llevo días activo; mis circuitos piden una pausa 🥱"
    if uptime_days >= 1:
        return "Ya llevo un día trabajando; me empieza a doler la caché 🤕"
    if uptime_days >= 0.5:
        return "Llevo medio día procesando mensajes; un descansito vendría bien 😮‍💨"
    return "¡Recién reiniciado, con energía! ☕"


def get_ping_status(
    whatsapp_connected: Optional[bool],
    now: Optional[datetime] = None,
    uptime_seconds: Optional[float] = None,
    bridge_uptime_seconds: Optional[float] = None,
) -> str:
    """Genera un resumen del estado del bot con métricas disponibles."""
    current_time = now or datetime.now(timezone.utc)
    if current_time.tzinfo is None:
        current_time = current_time.replace(tzinfo=timezone.utc)
    current_time = current_time.astimezone(timezone.utc)

    uptime = (
        max(0.0, uptime_seconds)
        if uptime_seconds is not None
        else max(0.0, time.monotonic() - PROCESS_STARTED_AT)
    )
    uptime_days = uptime / 86400
    bridge_uptime = (
        max(0.0, bridge_uptime_seconds)
        if bridge_uptime_seconds is not None
        else None
    )
    longest_uptime_days = max(
        uptime_days,
        bridge_uptime / 86400 if bridge_uptime is not None else 0.0,
    )

    memory = _read_memory_stats()
    if memory:
        used, total, memory_source = memory
        memory_percent = used / total * 100 if total > 0 else None
        memory_text = (
            f"{_format_bytes(used)} / {_format_bytes(total)} "
            f"({_progress_bar(memory_percent)}, {memory_source})"
            if memory_percent is not None
            else "No disponible"
        )
    else:
        memory_percent = None
        memory_text = "No disponible en este sistema"

    cpu_load = _read_cpu_load()
    if cpu_load:
        load_1m, cpu_count = cpu_load
        load_percent = load_1m / cpu_count * 100
        cpu_text = f"{load_1m:.2f} / {cpu_count} núcleos ({_progress_bar(load_percent)})"
    else:
        cpu_text = "No disponible en este sistema"

    disk = _read_disk_usage()
    if disk and disk[1] > 0:
        disk_used, disk_total = disk
        disk_percent = disk_used / disk_total * 100
        disk_text = (
            f"{_format_bytes(disk_used)} / {_format_bytes(disk_total)} "
            f"({_progress_bar(disk_percent)})"
        )
    else:
        disk_text = "No disponible en este sistema"

    build_time = _read_build_timestamp()
    update_days = None
    if build_time:
        update_days = max(0, int((current_time - build_time).total_seconds() // 86400))
        day_label = "día" if update_days == 1 else "días"
        update_text = f"hace {update_days} {day_label}"
    else:
        update_text = "No disponible"

    if whatsapp_connected is True:
        connection_text = "🟢 Conectado"
    elif whatsapp_connected is False:
        connection_text = "🔴 Desconectado"
    else:
        connection_text = "⚪ Sin información"

    system_name = f"{platform.system()} {platform.release()}".strip()
    runtime = "Docker" if Path("/.dockerenv").exists() else "host"
    os_text = f"{system_name} ({runtime})" if system_name else runtime
    system_uptime_label = "Kernel/VM Docker activo" if runtime == "Docker" else "Sistema encendido"
    system_uptime = _read_system_uptime()
    mood = _get_mood(memory_percent, longest_uptime_days, update_days)
    fatigue = _get_fatigue(longest_uptime_days)

    return "\n".join(
        [
            f"¡Hola! Soy *{settings.bot_name} {settings.api_version}* 🤖",
            "Estado: ✅ Operativo",
            f"🎭 Ánimo: {mood}",
            f"🔋 Cansancio: {fatigue}",
            "",
            "💻 *Rendimiento:*",
            f"🧠 RAM: {memory_text}",
            f"⚡ CPU (carga 1 min): {cpu_text}",
            f"💽 Disco: {disk_text}",
            "",
            "🌐 *Conexión:*",
            f"📱 WhatsApp: {connection_text}",
            "🧠 Cerebro: conectado (respuesta FastAPI recibida)",
            "",
            "📈 *Actividad:*",
            f"⏰ Cerebro sin reiniciar: {_format_duration(uptime)}",
            (
                f"🔌 Puente sin reiniciar: {_format_duration(bridge_uptime)}"
                if bridge_uptime is not None
                else "🔌 Puente sin reiniciar: No disponible"
            ),
            (
                f"🖥️ {system_uptime_label}: {_format_duration(system_uptime)}"
                if system_uptime is not None
                else f"🖥️ {system_uptime_label}: No disponible"
            ),
            f"🔄 Última actualización de imagen: {update_text}",
            f"📊 Tráfico desde reinicio: {MESSAGES_PROCESSED} mensajes | {COMMANDS_EXECUTED} comandos",
            f"👥 Usuarios únicos: {len(UNIQUE_USERS)}",
            f"⚙️ Sistema operativo: {os_text}",
        ]
    )
