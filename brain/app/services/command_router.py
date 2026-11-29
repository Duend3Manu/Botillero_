"""Despachador de comandos de BoTillero 2.0 en Python."""

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple
from app.services import (
    admin_service,
    ai_service,
    audio_service,
    birthday_service,
    extras_service,
    recap_service,
    script_runner,
    security_scan_service,
    state_service,
    utility_service,
)
from app.services.command_catalog import build_menu, command_help
from app.config import PROJECT_ROOT


@dataclass
class CommandResult:
    reply_text: Optional[str] = None
    media_path: Optional[str] = None
    media_type: Optional[str] = None
    action: Optional[str] = None
    action_payload: Optional[Dict[str, Any]] = None

COMMAND_START_RE = re.compile(r"^\s*([!/])([a-zA-Z0-9_áéíóúñÁÉÍÓÚÑ18]+)(?:\s+(.*))?$", re.DOTALL)
COMMAND_IN_PHRASE_RE = re.compile(r"(?:^|\s)(!)([a-zA-Z0-9_áéíóúñÁÉÍÓÚÑ18]+)(?:\s+(.*))?$", re.DOTALL)

ALIASES: Dict[str, str] = {
    "ligatabla": "tabla",
    "ligapartidos": "prox",
    "selecciontabla": "tclasi",
    "seleccionpartidos": "clasi",
    "grupos": "cliga",
    "net": "whois",
    "dato": "random",
    "curiosidad": "random",
    "comandos": "menu",
    "ticketr": "ticket",
    "tickete": "ticket",
    "ecaso": "caso",
    "icaso": "caso",
    "sonidos": "audios",
    "resumen": "recap",
    "secrm": "sec",
    "expulsar": "ban",
    "eliminar": "kick",
    "patente": "pat",
    "tel": "num",
    "precio": "oferta",
    "desc": "oferta",
    "producto": "oferta",
}

SIMPLE_SCRIPT_MAP: Dict[str, Tuple[str, List[str]]] = {
    "feriados": ("feriados.py", []),
    "valores": ("valores.py", []),
    "metro": ("metro.py", []),
    "transbank": ("transbank.py", []),
    "trstatus": ("transbank.py", []),
    "random": ("random_info.py", []),
    "streaming": ("random_info.py", ["streaming"]),
    "tabla": ("table.py", []),
    "partidos": ("partidos.py", []),
    "prox": ("redgol_partidos.py", []),
    "tclasi": ("tclasi.py", []),
    "clasi": ("clasi.py", []),
    "cliga": ("cliga.py", []),
    "liga": ("liga.py", []),
}


def parse_command(text: str) -> Optional[Tuple[str, str]]:
    """Extrae (comando, argumentos) si el texto contiene un comando válido."""
    cleaned = text.strip()
    match = COMMAND_START_RE.match(cleaned)
    if not match:
        match = COMMAND_IN_PHRASE_RE.search(cleaned)
    if not match:
        return None
    command = match.group(2).lower()
    args = (match.group(3) or "").strip()
    return ALIASES.get(command, command), args


async def _run_and_format(
    script_name: str,
    args: List[str],
    fallback: str,
    timeout_seconds: int = 30,
) -> str:
    try:
        result = await script_runner.run_script(script_name, args, timeout_seconds=timeout_seconds)
    except FileNotFoundError:
        return f"⚠️ El script `{script_name}` no está disponible."
    if result.code != 0 or not result.stdout:
        return fallback
    return result.stdout


def _find_signo_image(signo: str) -> Optional[str]:
    """Busca la imagen local del signo (tradicional .jpg o chino .jpeg)."""
    try:
        from unidecode import unidecode

        key = unidecode(signo.lower()).strip()
    except Exception:
        key = signo.lower().strip()
    base = PROJECT_ROOT / "signos"
    for ext in (".jpg", ".jpeg", ".png"):
        path = base / f"{key}{ext}"
        if path.exists():
            return str(path)
    return None


def _normalize_target(value: str) -> str:
    """Convierte una URL completa en dominio (quita esquema, ruta, query y www)."""
    v = value.strip()
    if "://" in v:
        v = v.split("://", 1)[1]
    v = v.split("/", 1)[0]
    v = v.split("?", 1)[0]
    if v.lower().startswith("www."):
        v = v[4:]
    return v


async def route_command_full(
    text: str,
    chat_id: str = "",
    sender_id: str = "",
    mentioned_ids: Optional[List[str]] = None,
) -> Optional[CommandResult]:
    """Interpreta un mensaje y devuelve texto y/o archivo multimedia."""
    parsed = parse_command(text)
    if not parsed:
        return None

    command, args = parsed

    if command == "audios":
        return CommandResult(reply_text=audio_service.list_audios())

    if command == "chiste":
        joke_path = extras_service.get_random_joke_audio()
        if joke_path:
            return CommandResult(media_path=joke_path, media_type="audio")
        return CommandResult(reply_text="😂 No encontré chistes disponibles.")

    audio_path = audio_service.find_audio_path(command)
    if audio_path:
        return CommandResult(media_path=audio_path, media_type="audio")

    if command in {"horoscopo", "chino"}:
        signo = args.split()[0].lower() if args else ""
        if not signo:
            return CommandResult(
                reply_text=f"Por favor, escribe un signo. Ej: `!{command} aries`"
            )
        script_name = "horoscopo.py" if command == "horoscopo" else "horoscopoc.py"
        text = await _run_and_format(
            script_name,
            [signo],
            "Hoy el horóscopo se quedó mudo 😵‍💫. Intenta de nuevo más tarde.",
        )
        image = _find_signo_image(signo)
        return CommandResult(
            reply_text=text,
            media_path=image,
            media_type="image" if image else None,
        )

    if command == "recap":
        if not chat_id:
            return CommandResult(reply_text="ℹ️ Usa `!recap` dentro de un grupo.")
        return CommandResult(reply_text=await recap_service.summarize_chat(chat_id))

    if command == "cumpleaños":
        return CommandResult(
            reply_text=birthday_service.handle_birthday_command(args, sender_id, chat_id)
        )

    if command == "todos":
        if not chat_id.endswith("@g.us"):
            return CommandResult(reply_text="ℹ️ El comando `!todos` solo funciona en grupos.")
        msg = args.strip() or "📣 ¡Atención grupo!"
        return CommandResult(reply_text=msg, action="tag_all")

    if command == "kick":
        if not chat_id.endswith("@g.us"):
            return CommandResult(reply_text="ℹ️ El comando `!kick` solo funciona en grupos.")
        return CommandResult(action="kick")

    if command == "agregar":
        if not chat_id.endswith("@g.us"):
            return CommandResult(reply_text="ℹ️ El comando `!agregar` solo funciona en grupos.")
        jid = admin_service.normalize_phone_jid(args)
        if not jid:
            return CommandResult(reply_text="Indica un número válido. Ej: `!agregar 56912345678`")
        return CommandResult(action="add_participant", action_payload={"participant": jid})

    if command == "ban":
        if not chat_id.endswith("@g.us"):
            return CommandResult(reply_text="ℹ️ El comando `!ban` solo funciona en grupos.")
        first = args.split()[0] if args.strip() else ""
        if not first.isdigit() or int(first) <= 0:
            return CommandResult(reply_text="Indica los minutos. Ej: `!ban 10 @usuario`")
        return CommandResult(action="ban_temp", action_payload={"minutes": int(first)})

    reply = await route_command(text, chat_id=chat_id, mentioned_ids=mentioned_ids)
    return CommandResult(reply_text=reply) if reply is not None else None


async def route_command(
    text: str,
    chat_id: str = "",
    mentioned_ids: Optional[List[str]] = None,
) -> Optional[str]:
    """Interpreta un mensaje y ejecuta el comando correspondiente en Python."""
    parsed = parse_command(text)
    if not parsed:
        return None

    command, args = parsed

    if command == "ping":
        return "🏓 ¡Pong desde BoTillero 2.0 (FastAPI)!"

    if command == "menu":
        return build_menu()

    if command == "ayuda":
        target = args.split()[0].lower() if args else ""
        if not target:
            return build_menu()
        help_text = command_help(target)
        if help_text:
            return help_text
        return f"❌ No encontré ayuda para `{target}`. Usa `!menu`."

    if command == "sismos":
        return await utility_service.get_sismos()

    if command == "far":
        return await utility_service.get_farmacias(args)

    if command == "clima":
        return await utility_service.get_clima(args)

    if command == "contador":
        return state_service.get_group_ranking(chat_id) if chat_id else "ℹ️ Usa `!contador` dentro de un grupo."

    if command == "actividad":
        if not chat_id or not chat_id.endswith("@g.us"):
            return "ℹ️ El comando `!actividad` solo funciona en grupos."
        target = args
        if not target and mentioned_ids:
            target = mentioned_ids[0]
        return state_service.get_last_activity(chat_id, target)

    if command == "ticket":
        return state_service.handle_ticket_command(args)

    if command == "caso":
        return state_service.handle_caso_command(args)

    if command == "ia":
        return await ai_service.ask_gemini(args)

    if command == "sec":
        return await utility_service.get_sec()

    if command == "analiza":
        return await security_scan_service.analyze_url(args)

    if command in {"18", "navidad", "añonuevo"}:
        return extras_service.get_countdown(command)

    if command == "noticias":
        return await extras_service.get_news()

    if command == "pat":
        return await extras_service.get_patente(args)

    if command == "num":
        return await extras_service.get_phone_info(args)

    if command == "id":
        return f"ℹ️ El ID de este chat es:\n{chat_id}"

    if command == "nic":
        return await extras_service.get_nic_cl(args)

    if command == "kast":
        return await extras_service.get_kast()

    if command == "oferta":
        return await extras_service.get_deals(args)

    if command in SIMPLE_SCRIPT_MAP:
        script_name, fixed_args = SIMPLE_SCRIPT_MAP[command]
        return await _run_and_format(
            script_name,
            fixed_args,
            f"⚠️ No pude ejecutar `!{command}` en este momento.",
        )

    if command in {"horoscopo", "chino"}:
        signo = args.split()[0].lower() if args else ""
        if not signo:
            return f"Por favor, escribe un signo. Ej: `!{command} aries`"
        script_name = "horoscopo.py" if command == "horoscopo" else "horoscopoc.py"
        return await _run_and_format(
            script_name,
            [signo],
            "Hoy el horóscopo se quedó mudo 😵‍💫. Intenta de nuevo más tarde.",
        )

    if command == "whois":
        raw = args.split()[0] if args else ""
        if not raw:
            return "Por favor, indica un dominio o IP. Ej: `!whois google.cl`"
        target = _normalize_target(raw)
        return await _run_and_format(
            "net_analyzer.py",
            [target],
            "⚠️ No pude analizar ese dominio o IP.",
            timeout_seconds=45,
        )

    return None
