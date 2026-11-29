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


# Catálogo de comandos: comando -> (emoji, argumentos, descripción)
COMMAND_CATALOG: Dict[str, Tuple[str, str, str]] = {
    "ping": ("🔧", "", "Estado del bot"),
    "menu": ("📋", "", "Ver este menú"),
    "ayuda": ("❓", "[comando]", "Detalle de un comando"),
    "clima": ("🌤️", "[ciudad]", "Pronóstico del tiempo"),
    "valores": ("💵", "", "UF, dólar y otros indicadores"),
    "feriados": ("🎉", "", "Próximos feriados"),
    "far": ("💊", "[comuna]", "Farmacias de turno"),
    "metro": ("🚇", "", "Estado del Metro"),
    "sismos": ("🌋", "", "Últimos sismos"),
    "sec": ("⚡", "", "Cortes de energía"),
    "transbank": ("💳", "", "Estado de Transbank"),
    "noticias": ("📰", "", "Noticias nacionales"),
    "streaming": ("🍿", "", "Tendencias de streaming"),
    "pat": ("🚘", "[patente]", "Consultar vehículo"),
    "num": ("📱", "[teléfono]", "Consultar número"),
    "whois": ("🌐", "[dominio/ip]", "Consulta de red"),
    "nic": ("🇨🇱", "[dominio.cl]", "Dominio NIC Chile"),
    "random": ("🎲", "", "Dato curioso"),
    "analiza": ("🔗", "[url]", "Analizar un enlace"),
    "id": ("🆔", "", "ID de este chat"),
    "tabla": ("🏆", "", "Tabla de posiciones"),
    "partidos": ("📅", "", "Resumen de la fecha"),
    "prox": ("📆", "", "Próximos partidos"),
    "liga": ("🏆", "", "Partidos Copa de la Liga"),
    "cliga": ("🏆", "", "Grupos Copa de la Liga"),
    "clasi": ("🇨🇱", "", "Partidos de clasificatorias"),
    "tclasi": ("🏅", "", "Tabla de clasificatorias"),
    "horoscopo": ("🔮", "[signo]", "Horóscopo"),
    "chino": ("🔮", "[signo]", "Horóscopo chino"),
    "chiste": ("😂", "", "Chiste aleatorio"),
    "audios": ("🎵", "", "Lista de comandos de audio"),
    "contador": ("📊", "", "Ranking de mensajes del grupo"),
    "actividad": ("👀", "[nombre|número]", "Última actividad de un usuario"),
    "ticket": ("🎫", "[texto]", "Gestionar tickets"),
    "caso": ("📁", "[texto]", "Buscar casos"),
    "cumpleaños": ("🎂", "", "Gestionar cumpleaños"),
    "recap": ("📝", "", "Resumen de la conversación"),
    "todos": ("📣", "[mensaje]", "Mencionar a todos (admins)"),
    "ia": ("🤖", "[texto]", "Consultar a la IA"),
    "18": ("🔞", "", "Cuenta regresiva +18"),
    "navidad": ("🎄", "", "Cuenta regresiva Navidad"),
    "añonuevo": ("🎆", "", "Cuenta regresiva Año Nuevo"),
}

MENU_SECTIONS: List[Tuple[str, List[str]]] = [
    ("⚙️ *SERVICIOS*", ["clima", "valores", "feriados", "far", "metro", "sismos", "sec", "transbank", "ping"]),
    ("🔎 *INFORMACIÓN*", ["noticias", "streaming", "pat", "num", "whois", "nic", "random", "analiza", "id"]),
    ("⚽ *FÚTBOL*", ["tabla", "partidos", "prox", "liga", "cliga", "clasi", "tclasi"]),
    ("🎉 *ENTRETENIMIENTO*", ["horoscopo", "chino", "chiste", "audios"]),
    ("📋 *GRUPO Y ESTADO*", ["contador", "actividad", "ticket", "caso", "cumpleaños", "recap", "todos", "ia"]),
]


def build_menu() -> str:
    """Construye el menú completo a partir del catálogo de comandos."""
    lines = ["🤖 *BOTILLERO 2.0 — COMANDOS ACTIVOS*\n"]
    for section, commands in MENU_SECTIONS:
        lines.append(section)
        for cmd in commands:
            icon, args, desc = COMMAND_CATALOG.get(cmd, ("", "", ""))
            arg_str = f" {args}" if args else ""
            lines.append(f"{icon} `!{cmd}{arg_str}` → {desc}")
        lines.append("")
    lines.append("💡 Usa `!ayuda <comando>` para más detalle.")
    return "\n".join(lines)


def command_help(command: str) -> Optional[str]:
    """Devuelve la ayuda detallada de un comando concreto."""
    entry = COMMAND_CATALOG.get(command)
    if not entry:
        return None
    icon, args, desc = entry
    arg_str = f" {args}" if args else ""
    return f"{icon} *!{command}{arg_str}*\n{desc}"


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


async def _run_and_format(script_name: str, args: List[str], fallback: str) -> str:
    try:
        result = await script_runner.run_script(script_name, args)
    except FileNotFoundError:
        return f"⚠️ El script `{script_name}` no está disponible."
    if result.code != 0 or not result.stdout:
        return fallback
    return result.stdout


async def route_command_full(
    text: str,
    chat_id: str = "",
    sender_id: str = "",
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

    reply = await route_command(text, chat_id=chat_id)
    return CommandResult(reply_text=reply) if reply is not None else None


async def route_command(text: str, chat_id: str = "") -> Optional[str]:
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
        return state_service.get_last_activity(chat_id, args)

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
        target = args.split()[0] if args else ""
        if not target:
            return "Por favor, indica un dominio o IP. Ej: `!whois google.cl`"
        return await _run_and_format(
            "net_analyzer.py",
            [target],
            "⚠️ No pude analizar ese dominio o IP.",
        )

    return None
