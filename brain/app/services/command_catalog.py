"""Catálogo de comandos y generación de menú/ayuda de BoTillero 2.0."""

from typing import Dict, List, Optional, Tuple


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
    "par": ("⚽", "[vivo]", "Partidos próximos o en vivo (sin cuotas)"),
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
    "18": ("🔞", "", "Cuenta regresiva +18"),
    "navidad": ("🎄", "", "Cuenta regresiva Navidad"),
    "añonuevo": ("🎆", "", "Cuenta regresiva Año Nuevo"),
}

MENU_SECTIONS: List[Tuple[str, List[str]]] = [
    ("⚙️ *SERVICIOS*", ["clima", "valores", "feriados", "far", "metro", "sismos", "sec", "transbank", "ping"]),
    ("🔎 *INFORMACIÓN*", ["noticias", "streaming", "pat", "num", "whois", "nic", "random", "analiza", "id"]),
    (
        "⚽ *FÚTBOL*",
        ["tabla", "partidos", "par", "prox", "liga", "cliga", "clasi", "tclasi"],
    ),
    ("🎉 *ENTRETENIMIENTO*", ["horoscopo", "chino", "chiste", "audios"]),
    ("📋 *GRUPO Y ESTADO*", ["contador", "actividad", "ticket", "caso", "cumpleaños", "recap", "todos"]),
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
