"""Gestión centralizada de SQLite (modo WAL) para BoTillero 2.0."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator, Optional
from app.config import settings

INITIAL_AGENTS = [
    ("director", "Director General", "idle", "Supervisión general"),
    ("dev", "Agente Desarrollador", "idle", "En espera de análisis"),
    ("monitor", "Agente de Monitoreo", "idle", "Vigilando servicios"),
    ("projects", "Agente de Proyectos", "idle", "Tablero al día"),
    ("automation", "Agente de Automatización", "idle", "Esperando flujos n8n"),
    ("supervisor", "Agente Supervisor", "idle", "Listo para revisar reportes"),
]


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    """Abre una conexión SQLite configurada para concurrencia segura."""
    target = Path(db_path or settings.db_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    """Context manager transaccional que confirma o revierte cambios automáticamente."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _migrate_birthdays(conn: sqlite3.Connection) -> None:
    """Migra la tabla antigua (PK userId) al esquema por grupo con nick."""
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(birthdays)")}
    if "nick" in cols:
        return
    conn.execute("ALTER TABLE birthdays RENAME TO birthdays_old")
    conn.execute(
        """
        CREATE TABLE birthdays (
            userId TEXT NOT NULL,
            groupId TEXT NOT NULL DEFAULT '',
            nick TEXT NOT NULL DEFAULT '',
            day INTEGER,
            month INTEGER,
            year INTEGER,
            PRIMARY KEY (userId, groupId)
        )
        """
    )
    conn.execute(
        """
        INSERT OR IGNORE INTO birthdays (userId, groupId, nick, day, month, year)
        SELECT userId, COALESCE(groupId, ''), '', day, month, year FROM birthdays_old
        """
    )
    conn.execute("DROP TABLE birthdays_old")


def init_db(db_path: Optional[Path] = None) -> None:
    """Inicializa tablas compatibles con v1 y las nuevas tablas de BoTillero 2.0."""
    with db_session(db_path) as conn:
        conn.executescript(
            """
            -- Tablas existentes de BoTillero v1 (compatibilidad total)
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                body TEXT,
                timestamp INTEGER
            );
            CREATE INDEX IF NOT EXISTS idx_timestamp ON messages(timestamp);

            CREATE TABLE IF NOT EXISTS api_usage (
                service TEXT PRIMARY KEY,
                minute_count INTEGER DEFAULT 0,
                minute_reset INTEGER DEFAULT 0,
                day_count INTEGER DEFAULT 0,
                day_reset INTEGER DEFAULT 0,
                month_count INTEGER DEFAULT 0,
                month_reset INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS birthdays (
                userId TEXT NOT NULL,
                groupId TEXT NOT NULL DEFAULT '',
                nick TEXT NOT NULL DEFAULT '',
                day INTEGER,
                month INTEGER,
                year INTEGER,
                PRIMARY KEY (userId, groupId)
            );

            CREATE TABLE IF NOT EXISTS scheduled_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type TEXT NOT NULL,
                payload TEXT NOT NULL,
                run_at INTEGER NOT NULL,
                created_at INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_scheduled_tasks_run_at ON scheduled_tasks(run_at);

            -- Tablas migradas desde archivos JSON locales
            CREATE TABLE IF NOT EXISTS message_counters (
                group_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                name TEXT NOT NULL,
                count INTEGER NOT NULL DEFAULT 0,
                last_seen INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (group_id, user_id)
            );

            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                resolved INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                UNIQUE(text, created_at)
            );

            CREATE TABLE IF NOT EXISTS casos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                descripcion TEXT NOT NULL UNIQUE,
                enlace TEXT NOT NULL
            );

            -- Tablas nuevas de Monitoreo, Autosupervisión y Oficina 3D
            CREATE TABLE IF NOT EXISTS job_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_name TEXT NOT NULL,
                source TEXT NOT NULL,
                status TEXT NOT NULL,
                started_at INTEGER NOT NULL,
                finished_at INTEGER,
                duration_ms INTEGER,
                error_message TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_job_runs_name ON job_runs(job_name, started_at);

            CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                component TEXT NOT NULL,
                error_key TEXT NOT NULL UNIQUE,
                message TEXT NOT NULL,
                count INTEGER NOT NULL DEFAULT 1,
                first_seen INTEGER NOT NULL,
                last_seen INTEGER NOT NULL,
                last_notified_at INTEGER DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'open'
            );

            CREATE TABLE IF NOT EXISTS agent_states (
                agent_id TEXT PRIMARY KEY,
                display_name TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'idle',
                current_task TEXT,
                updated_at INTEGER NOT NULL DEFAULT (CAST(strftime('%s', 'now') AS INTEGER) * 1000)
            );

            CREATE TABLE IF NOT EXISTS office_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                agent_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                summary TEXT NOT NULL,
                created_at INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_office_events_created ON office_events(created_at DESC);

            -- Buffer persistente de mensajes para el resumen (!recap)
            CREATE TABLE IF NOT EXISTS recap_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id TEXT NOT NULL,
                sender_name TEXT NOT NULL,
                text TEXT NOT NULL,
                created_at INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_recap_chat ON recap_messages(chat_id, id);
            """
        )

        _migrate_birthdays(conn)

        conn.executemany(
            """
            INSERT OR IGNORE INTO agent_states (agent_id, display_name, status, current_task)
            VALUES (?, ?, ?, ?)
            """,
            INITIAL_AGENTS,
        )
