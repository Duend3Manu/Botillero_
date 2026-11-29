"""Ejecutor seguro y controlado de scripts Python existentes."""

import asyncio
from dataclasses import dataclass
from pathlib import Path
import re
import sys
import time
from typing import List, Optional
from app.config import PROJECT_ROOT
from app.db.database import db_session, init_db
from app.services.monitor_service import set_agent_state

ALLOWED_SCRIPT_RE = re.compile(r"^[a-zA-Z0-9_.-]+\.py$")
_SEMAPHORE = asyncio.Semaphore(2)


@dataclass
class ScriptResult:
    code: int
    stdout: str
    stderr: str
    duration_ms: int


def _record_job_run(
    job_name: str,
    status: str,
    started_at: int,
    finished_at: int,
    duration_ms: int,
    error_message: Optional[str] = None,
) -> None:
    """Registra la ejecución en job_runs e incidentes si falló."""
    init_db()
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO job_runs (job_name, source, status, started_at, finished_at, duration_ms, error_message)
            VALUES (?, 'python_script', ?, ?, ?, ?, ?)
            """,
            (job_name, status, started_at, finished_at, duration_ms, error_message),
        )
        if status == "error" and error_message:
            error_key = f"script:{job_name}"
            conn.execute(
                """
                INSERT INTO incidents (component, error_key, message, count, first_seen, last_seen, status)
                VALUES ('script_runner', ?, ?, 1, ?, ?, 'open')
                ON CONFLICT(error_key) DO UPDATE SET
                    message = excluded.message,
                    count = incidents.count + 1,
                    last_seen = excluded.last_seen,
                    status = 'open'
                """,
                (error_key, error_message[:500], finished_at, finished_at),
            )

    # La oficina 3D muestra el agente Dev con la última ejecución de scripts.
    set_agent_state("dev", "idle" if status == "ok" else "error", f"{job_name} → {status}")


async def run_script(
    script_name: str,
    args: Optional[List[str]] = None,
    timeout_seconds: int = 30,
) -> ScriptResult:
    """Ejecuta un script de brain/scripts/python/ usando el .venv actual con límite de concurrencia."""
    if not ALLOWED_SCRIPT_RE.match(script_name):
        raise ValueError(f"Nombre de script inválido: {script_name}")

    script_path = Path(__file__).resolve().parents[2] / "scripts" / "python" / script_name
    if not script_path.exists():
        raise FileNotFoundError(f"No existe el script: {script_name}")

    cmd = [sys.executable, "-u", str(script_path), *(args or [])]
    started_at = int(time.time() * 1000)

    async with _SEMAPHORE:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=str(PROJECT_ROOT),
        )
        try:
            raw_out, raw_err = await asyncio.wait_for(
                proc.communicate(), timeout=timeout_seconds
            )
            code = proc.returncode if proc.returncode is not None else 1
        except asyncio.TimeoutError:
            proc.kill()
            await proc.communicate()
            finished_at = int(time.time() * 1000)
            duration_ms = finished_at - started_at
            _record_job_run(
                script_name,
                "error",
                started_at,
                finished_at,
                duration_ms,
                f"Timeout ({timeout_seconds}s)",
            )
            return ScriptResult(
                code=124,
                stdout="",
                stderr=f"Timeout excedido ({timeout_seconds}s)",
                duration_ms=duration_ms,
            )

    finished_at = int(time.time() * 1000)
    duration_ms = finished_at - started_at
    stdout = raw_out.decode("utf-8", errors="replace").strip()
    stderr = raw_err.decode("utf-8", errors="replace").strip()
    status = "ok" if code == 0 else "error"

    _record_job_run(
        script_name,
        status,
        started_at,
        finished_at,
        duration_ms,
        stderr if code != 0 else None,
    )
    return ScriptResult(code=code, stdout=stdout, stderr=stderr, duration_ms=duration_ms)
