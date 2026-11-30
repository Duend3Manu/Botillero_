"""Pruebas del estado reportado por el comando ping."""

from datetime import datetime, timedelta, timezone

from app.services import status_service


def test_ping_status_reports_connection_resources_update_and_uptime(monkeypatch) -> None:
    now = datetime(2026, 11, 29, tzinfo=timezone.utc)
    monkeypatch.setattr(
        status_service,
        "_read_memory_stats",
        lambda: (5 * status_service.BYTES_PER_GIB, 10 * status_service.BYTES_PER_GIB, "contenedor"),
    )
    monkeypatch.setattr(
        status_service,
        "_read_build_timestamp",
        lambda: now - timedelta(days=15),
    )
    monkeypatch.setattr(status_service, "MESSAGES_PROCESSED", 5)
    monkeypatch.setattr(status_service, "COMMANDS_EXECUTED", 2)
    monkeypatch.setattr(status_service, "UNIQUE_USERS", {"user-1", "user-2"})
    monkeypatch.setattr(status_service, "_read_cpu_load", lambda: (1.0, 4))
    monkeypatch.setattr(
        status_service,
        "_read_disk_usage",
        lambda: (2 * status_service.BYTES_PER_GIB, 10 * status_service.BYTES_PER_GIB),
    )
    monkeypatch.setattr(status_service, "_read_system_uptime", lambda: 20 * 86400)

    reply = status_service.get_ping_status(
        whatsapp_connected=True,
        now=now,
        uptime_seconds=10 * 86400,
        bridge_uptime_seconds=8 * 86400,
    )

    assert "BoTillero 2.0.0" in reply
    assert "Estado: ✅ Operativo" in reply
    assert "📱 WhatsApp: 🟢 Conectado" in reply
    assert "Sistema operativo:" in reply
    assert "RAM: 5.00 GiB / 10.00 GiB (🟢" in reply
    assert "50.0%, contenedor" in reply
    assert "CPU (carga 1 min): 1.00 / 4 núcleos" in reply
    assert "Disco: 2.00 GiB / 10.00 GiB" in reply
    assert "Última actualización de imagen: hace 15 días" in reply
    assert "Cerebro sin reiniciar: 10 días, 0 h" in reply
    assert "Puente sin reiniciar: 8 días, 0 h" in reply
    assert "20 días, 0 h" in reply
    assert "Tráfico desde reinicio: 5 mensajes | 2 comandos" in reply
    assert "Usuarios únicos: 2" in reply
    assert "Ánimo: 😐 Algo cansado" in reply


def test_record_message_updates_runtime_statistics(monkeypatch) -> None:
    monkeypatch.setattr(status_service, "MESSAGES_PROCESSED", 0)
    monkeypatch.setattr(status_service, "COMMANDS_EXECUTED", 0)
    monkeypatch.setattr(status_service, "UNIQUE_USERS", set())

    status_service.record_message("user-1", is_command=True)
    status_service.record_message("user-1", is_command=False)
    status_service.record_message("user-2", is_command=True)

    assert status_service.MESSAGES_PROCESSED == 3
    assert status_service.COMMANDS_EXECUTED == 2
    assert status_service.UNIQUE_USERS == {"user-1", "user-2"}


def test_ping_mood_responds_to_high_memory_old_uptime_and_old_image() -> None:
    assert status_service._get_mood(90, 0, None).startswith("🥵")
    assert status_service._get_mood(None, 30, None).startswith("🥵")
    assert status_service._get_mood(None, 0, 90).startswith("🥵")
