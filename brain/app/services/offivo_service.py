"""Puente BoTillero -> oficina offivo (escritura de agents.json)."""

import json
from pathlib import Path
from typing import Optional

from app.config import settings
from app.db.database import db_session, init_db

# Puestos de la escena offivo (meeting/left/center/right/right2).
AGENT_HOMES = {
    "director": "meeting",
    "dev": "left",
    "monitor": "center",
    "projects": "right",
    "automation": "right2",
    "supervisor": "meeting",
}

AGENT_META = {
    "director": ("BoTillero", "Director General", "👑", "#F59E0B"),
    "dev": ("Dev", "Desarrollo", "💻", "#10B981"),
    "monitor": ("Monitor", "Monitoreo", "📡", "#06B6D4"),
    "projects": ("Projects", "Proyectos", "📁", "#8B5CF6"),
    "automation": ("Automation", "Automatización", "⚙️", "#EC4899"),
    "supervisor": ("Supervisor", "Supervisión", "🛡️", "#EF4444"),
}


def build_agents() -> list[dict]:
    """Arma los agentes en el formato que espera la oficina offivo."""
    init_db()
    with db_session() as conn:
        agents = [
            dict(r)
            for r in conn.execute(
                "SELECT agent_id, display_name, status, current_task FROM agent_states"
            ).fetchall()
        ]
        events = [
            dict(r)
            for r in conn.execute(
                "SELECT agent_id, summary FROM office_events ORDER BY created_at DESC LIMIT 40"
            ).fetchall()
        ]
        jobs = conn.execute("SELECT COUNT(*) FROM job_runs").fetchone()[0]

    events_by_agent: dict[str, list[str]] = {}
    for ev in events:
        events_by_agent.setdefault(ev["agent_id"], []).append(ev["summary"])

    payload: list[dict] = []
    for agent in agents:
        agent_id = agent["agent_id"]
        name, role, emoji, color = AGENT_META.get(
            agent_id, (agent["display_name"], agent["display_name"], "🤖", "#8B5CF6")
        )
        task = agent.get("current_task") or "Sin tarea"
        working = agent["status"] == "working"
        payload.append(
            {
                "id": agent_id,
                "name": name,
                "role": role,
                "emoji": emoji,
                "color": color,
                "home": AGENT_HOMES.get(agent_id, "center"),
                "status": agent["status"],
                "task": task,
                "tasks": [task],
                "output": events_by_agent.get(agent_id, [])[:4],
                "stats": {
                    "tasksDone": jobs,
                    "active": 1 if working else 0,
                    "hours": 0,
                },
                "mood": 0.9 if working else 0.7,
                "typing": working,
                "position": None,
            }
        )
    return payload


def write_agents_file(path: Optional[Path] = None) -> int:
    """Escribe agents.json para offivo y devuelve cuántos agentes."""
    target = Path(path or settings.offivo_agents_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    agents = build_agents()
    target.write_text(json.dumps(agents, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(agents)
