"""Catálogo y resolución de audios locales en mp3/."""

from pathlib import Path
from typing import Dict, List, Optional, Tuple
from app.config import PROJECT_ROOT

AUDIO_ALIASES = {
    "aonde": "donde",
    "cancion": "botillero",
    "himno": "urss",
    "himnoe": "urssespañol",
    "dolor": "doler",
    "onichan": "onishan",
    "oniichan": "onishan",
    "mpenca": "muypenca",
    "tomar2": "notomar",
    "vaquero": "weko_malo",
    "yque": "yqm",
}

AUDIO_VARIANTS = {
    "martes": ("martes", "martes1"),
}

_LAUGH_AUDIO_COMMANDS = (
    "11", "aonde", "aurora", "aweonao", "callate", "callense", "cell",
    "chao", "chaoctm", "chipi", "comunista1", "comunista2", "ctm", "doler",
    "estoy", "falso", "frio", "hermosilla", "idea", "idea2", "jose", "jueves",
    "lunes", "macabeo", "manualdeuso", "marino", "martes", "mataron",
    "material", "miercoles", "mpenca", "muerte", "muerte2", "muerte3",
    "muerte4", "muerte5", "nada", "nocreo", "nohayplata", "noinsultes",
    "onichan", "oniichan", "pago", "papito", "pedro", "pela", "piscola",
    "precio", "promo", "queeseso", "quepaso", "rico", "rivera", "romeo",
    "shesaid", "suceso", "tomar", "tomar2", "venganza", "viernes", "viernes2",
    "watona", "where", "whisper", "whololo", "yamete", "yque",
)

AUDIO_REACTIONS = {command: "😂" for command in _LAUGH_AUDIO_COMMANDS}
AUDIO_REACTIONS.update({
    "caballo": "🏳️‍🌈",
    "cancion": "🎵",
    "dolor": "🏳️‍🌈",
    "himno": "🇷🇺",
    "himnoe": "🇷🇺",
    "neme": "🏳️‍🌈",
    "rata": "🐁",
    "rata2": "🐁",
    "tigre": "🐯",
    "vaquero": "🏳️‍🌈",
    "weko": "🏳️‍🌈",
})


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
    commands = set(audios)
    commands.update(
        alias for alias, target in AUDIO_ALIASES.items() if target in audios
    )
    names = "\n".join(f"• `!{name}`" for name in sorted(commands))
    return f"🎵 *AUDIOS DISPONIBLES ({len(commands)})*\n\n{names}"


def find_audio_paths(command: str, mp3_dir: Optional[Path] = None) -> List[str]:
    """Devuelve los archivos asociados al comando de audio, si existen."""
    audios = _scan_audios(mp3_dir)
    normalized = command.lower()
    targets: Tuple[str, ...] = AUDIO_VARIANTS.get(
        normalized,
        (AUDIO_ALIASES.get(normalized, normalized),),
    )
    return [str(audios[target]) for target in targets if target in audios]


def find_audio_path(command: str, mp3_dir: Optional[Path] = None) -> Optional[str]:
    """Devuelve la ruta absoluta al archivo de audio si el comando existe."""
    paths = find_audio_paths(command, mp3_dir)
    return paths[0] if paths else None


def get_audio_reaction(command: str) -> str:
    """Devuelve la reacción tradicional asociada al comando de audio."""
    return AUDIO_REACTIONS.get(command.lower(), "✅")
