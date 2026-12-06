"""Despachador de comandos de BoTillero 2.0 en Python."""

import random
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple
from app.services import (
    admin_service,
    audio_service,
    birthday_service,
    extras_service,
    groq_service,
    recap_service,
    script_runner,
    security_scan_service,
    state_service,
    status_service,
    utility_service,
)
from app.services.command_catalog import build_menu, command_help
from app.config import PROJECT_ROOT, settings


@dataclass
class CommandResult:
    reply_text: Optional[str] = None
    media_path: Optional[str] = None
    media_paths: Optional[List[str]] = None
    media_type: Optional[str] = None
    reaction: Optional[str] = None
    action: Optional[str] = None
    action_payload: Optional[Dict[str, Any]] = None

COMMAND_START_RE = re.compile(r"^\s*([!/])([a-zA-Z0-9_áéíóúñÁÉÍÓÚÑ18]+)(?:\s+(.*))?$", re.DOTALL)
COMMAND_IN_PHRASE_RE = re.compile(r"(?:^|\s)(!)([a-zA-Z0-9_áéíóúñÁÉÍÓÚÑ18]+)(?:\s+(.*))?$", re.DOTALL)
BOT_MENTION_RE = re.compile(r"\b(bot|boot|bott|bbot)\b", re.IGNORECASE)
BOT_MENTION_RESPONSES = (
'Dejame piola',
    '¿Qué weá querí?',
    'Callao',
    '¿Que onda compadre? ¿como estai? ¿te vine a molestar yo a ti? dejame piola, tranquilo ¿Que wea queri?',
    'Jajaja, ya te cache, puro picarte a choro no más, anda a webiar al paloma pulgón qliao.',
    'Lo siento, pero mis circuitos de humor están sobrecargados en este momento. ¡Beep boop! 😄',
    'Te diré lo que el profesor Rossa dijo una vez: "¿Por qué no te vay a webiar a otro lado?"',
    '¡Error 404: Sentido del humor no encontrado! 😅',
    'No soy un bot, soy una IA con estilo. 😎',
    '¡Atención, soy un bot de respuesta automática! Pero no puedo hacer café... aún. ☕',
    'Eso es lo que un bot diría. 🤖',
    '¡Oh no, me has descubierto! Soy un bot maestro del disfraz. 😁',
    'Parece que llegó el comediante del grupo. 🤣',
    'El humor está de moda, y tú eres el líder. 😄👑',
    'Con ese humor, podrías competir en el festival de Viña del Mar. 🎤😄',
    'Voy a sacar mi caja de risa. Dame un momento... cric cric cric ♫ja ja ja ja jaaaa♫',
    'Meruane estaría orgulloso de ti. ¡Sigues haciendo reír! 😄',
    'Jajajaja, ya llegó el payaso al grupo, avisa para la otra. 😄',
    '♫♫♫♫ Yo tomo licor, yo tomo cerveza 🍻 Y me gustan las chicas y la cumbia me divierte y me excita.. ♫♫♫♫♫',
    'A cantar: ♫♫♫ Yoooo tomo vino y cerveza 🍺 (Pisco y ron) para olvidarme de ella (Maraca culia), Tomo y me pongo loco (hasta los cocos), Loco de la cabeza (Esta cabeza) ♫♫♫',
    '♫♫♫ Me fui pal baile y me emborraché,miré una chica y me enamoré,era tan bella, era tan bella,la quería comer ♫♫♫',
    'Compa, ¿qué le parece esa morra?, La que anda bailando sola, me gusta pa mí, Bella, ella sabe que está buena , Que todos andan mirándola cómo baila ♫♫♫♫♫♫',
    'jajajaja, ya empezaste con tus amariconadas 🏳️‍🌈',
    '♫♫♫ Tú sabes como soy Me gusta ser así, Me gusta la mujer y le cervecita 🍻 No te sientas mal, no te vas a enojar Amigo nada más de la cervecita ♫♫♫♫♫',
    '♫♫♫ Y dice.... No me quiero ir a dormir, quiero seguir bailando, quiero seguir tomando, 🍷 vino hasta morir, No me quiero ir a dormir, quiero seguir tomando 🍷 , Quiero seguir bailando, cumbia hasta morir♫♫♫',
    '¿Bot? Te inyecto malware en tiempo real, wn.',
    'Llámame bot otra vez y te hago un rootkit en el alma, qliao.',
    '¿Bot? Te hago un SQL injection que ni te das cuenta, wn.',
    'Sigue llamándome bot y te lanzo un ataque de fuerza bruta hasta en tus sueños, qliao.',
    '¿Bot? Te corrompo todos tus datos y te dejo llorando, wn.',
    'Bot tu madre. Te hago un exploit que te deja offline, qliao.',
    '¿Bot? Te instalo un ransomware y te dejo en bancarrota, wn.',
    'Vuelve a llamarme bot y te hago un man-in-the-middle en tu vida, qliao.',
    'Llamarme bot es lo único que puedes hacer, con tus hacks de pacotilla, wn.',
    'Una vez más me llamas bot y te meto en un loop de autenticación infinita, qliao.',
    '¿Bot? Ctm, te hago un rm -rf / en los recuerdos y te reinicio de fábrica, gil.',
    'Sigue weando y el próximo pantallazo azul va a tener mi firma, perkin.',
    'Mi antivirus te tiene en la lista negra por ser terrible fome.',
    'Te compilo la vida, pero con puros errores y warnings, pa que te cueste.',
    'Me deci bot y te meto un DDoS al refri pa que se te eche a perder el pollo, wn.',
    '¿Bot? Ojalá tu internet ande más lento que VTR en día de lluvia.',
    'Ando con menos paciencia que el Chino Ríos en una conferencia.',
    '¿Y vo creí que soy la Teletón? ¿Que te ayudo 24/7? No po, wn.',
    'Estoy procesando... lo poco y na\' que me importa. Lol.',
    'Wena, te ganaste el Copihue de Oro al comentario más inútil. ¡Un aplauso! 👏',
    'Le poní más color que la Doctora Polo, wn.',
    'Jajaja, qué chistoso. Me río en binario: 01101000 01100001 01101000 01100001.'
)
_bot_mention_responses_remaining: List[str] = []
_last_bot_mention_response: Optional[str] = None


def _next_bot_mention_response() -> str:
    global _bot_mention_responses_remaining, _last_bot_mention_response

    if not _bot_mention_responses_remaining:
        _bot_mention_responses_remaining = list(dict.fromkeys(BOT_MENTION_RESPONSES))
        random.shuffle(_bot_mention_responses_remaining)
        if (
            len(_bot_mention_responses_remaining) > 1
            and _bot_mention_responses_remaining[-1] == _last_bot_mention_response
        ):
            _bot_mention_responses_remaining[0], _bot_mention_responses_remaining[-1] = (
                _bot_mention_responses_remaining[-1],
                _bot_mention_responses_remaining[0],
            )

    response = _bot_mention_responses_remaining.pop()
    _last_bot_mention_response = response
    return response


ONCE_MENTION_RE = re.compile(r"\b(once|onse|11)\b", re.IGNORECASE)
ONCE_MENTION_RESPONSE = "Chupalo entonces! 😄"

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
    "patente": "pat",
    "año": "añonuevo",
    "anio": "añonuevo",
    "anonuevo": "añonuevo",
    "año nuevo": "añonuevo",
    "tel": "num",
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

GROQ_COMMANDS = {"metro", "tabla", "partidos", "prox", "tclasi", "clasi", "cliga", "liga"}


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
    sender_name: str = "",
    mentioned_ids: Optional[List[str]] = None,
    whatsapp_connected: Optional[bool] = None,
    bridge_uptime_seconds: Optional[float] = None,
) -> Optional[CommandResult]:
    """Interpreta un mensaje y devuelve texto y/o archivo multimedia."""
    parsed = parse_command(text)
    if not parsed:
        if BOT_MENTION_RE.search(text):
            return CommandResult(reply_text=_next_bot_mention_response(), reaction="🤡")
        if ONCE_MENTION_RE.search(text):
            return CommandResult(reply_text=ONCE_MENTION_RESPONSE, reaction="😂")
        return None

    command, args = parsed

    if command == "audios":
        return CommandResult(reply_text=audio_service.list_audios())

    if command == "chiste":
        joke_path = extras_service.get_random_joke_audio()
        if joke_path:
            return CommandResult(media_path=joke_path, media_type="audio")
        return CommandResult(reply_text="😂 No encontré chistes disponibles.")

    audio_paths = audio_service.find_audio_paths(command)
    if audio_paths:
        return CommandResult(
            media_path=audio_paths[0],
            media_paths=audio_paths,
            media_type="audio",
            reaction=audio_service.get_audio_reaction(command),
        )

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
            reply_text=birthday_service.handle_birthday_command(
                args, sender_id, chat_id, sender_name
            )
        )

    if command == "todos":
        if not chat_id.endswith("@g.us"):
            return CommandResult(reply_text="ℹ️ El comando `!todos` solo funciona en grupos.")
        msg = args.strip() or "📣 ¡Atención grupo!"
        return CommandResult(reply_text=msg, action="tag_all")

    if command == "agregar":
        if not chat_id.endswith("@g.us"):
            return CommandResult(reply_text="ℹ️ El comando `!agregar` solo funciona en grupos.")
        jid = admin_service.normalize_phone_jid(args)
        if not jid:
            return CommandResult(reply_text="Indica un número válido. Ej: `!agregar 56912345678`")
        return CommandResult(action="add_participant", action_payload={"participant": jid})

    reply = await route_command(
        text,
        chat_id=chat_id,
        mentioned_ids=mentioned_ids,
        whatsapp_connected=whatsapp_connected,
        bridge_uptime_seconds=bridge_uptime_seconds,
    )
    return CommandResult(reply_text=reply) if reply is not None else None


async def route_command(
    text: str,
    chat_id: str = "",
    mentioned_ids: Optional[List[str]] = None,
    whatsapp_connected: Optional[bool] = None,
    bridge_uptime_seconds: Optional[float] = None,
) -> Optional[str]:
    """Interpreta un mensaje y ejecuta el comando correspondiente en Python."""
    parsed = parse_command(text)
    if not parsed:
        return None

    command, args = parsed

    if command == "ping":
        return status_service.get_ping_status(whatsapp_connected, bridge_uptime_seconds=bridge_uptime_seconds)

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

    if command == "sec":
        is_rm = bool(re.search(r"(?:^|\s)[!/](?:secrm)\b", text, re.IGNORECASE))
        return await utility_service.get_sec("Metropolitana" if is_rm else None)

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

    if command == "par":
        if args and args.lower() not in {"vivo", "live"}:
            return "Usa `!par` para próximos partidos o `!par vivo` para ver los que están en juego."
        script_args = ["--live"] if args.lower() in {"vivo", "live"} else []
        return await _run_and_format(
            "partidos.py",
            script_args,
            "⚠️ No pude consultar los partidos en este momento.",
        )

    if command in SIMPLE_SCRIPT_MAP:
        script_name, fixed_args = SIMPLE_SCRIPT_MAP[command]
        text = await _run_and_format(
            script_name,
            fixed_args,
            f"⚠️ No pude ejecutar `!{command}` en este momento.",
        )
        if command in GROQ_COMMANDS and settings.groq_commands and not text.startswith("⚠️"):
            summary = await groq_service.summarize(text)
            if summary:
                text = f"{text}\n\n🤖 {summary}"
        return text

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
