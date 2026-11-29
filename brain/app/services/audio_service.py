"""Catálogo y resolución de audios locales en mp3/."""

from pathlib import Path
from typing import Dict, Optional
from app.config import PROJECT_ROOT


def _scan_audios(mp3_dir: Optional[Path] = None) -> Dict[str, Path]:
    target = Path(mp3_dir or (PROJECT_ROOT / "mp3"))
    if not target.exists():
        return {}
    return {
        p.stem.lower(): p
        for p in sorted(target.iterdir())
        if p.is_file() and p.suffix.lower() in {".mp3", ".ogg"}
    }


def list_audios(mp3_dir: Optional[Path] = None) -> str:
    """Devuelve la lista formateada de comandos de audio disponibles."""
    audios = _scan_audios(mp3_dir)
    if not audios:
        return "🎵 No hay audios disponibles en `mp3/`."
    names = ", ".join(f"`!{name}`" for name in sorted(audios.keys()))
    return f"🎵 *AUDIOS DISPONIBLES ({len(audios)})*\n\n{names}"


def find_audio_path(command: str, mp3_dir: Optional[Path] = None) -> Optional[str]:
    """Devuelve la ruta absoluta al archivo de audio si el comando existe."""
    audios = _scan_audios(mp3_dir)
    found = audios.get(command.lower())
    return str(found) if found else None
