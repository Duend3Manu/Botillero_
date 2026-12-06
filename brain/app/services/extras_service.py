"""Comandos extra migrados a Python: chistes, noticias, patente, teléfono y conteos."""

import asyncio
import json
from datetime import datetime
from pathlib import Path
import random
from typing import Optional
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup
import httpx
from app.config import PROJECT_ROOT

SANTIAGO_TZ = ZoneInfo("America/Santiago")


def get_random_joke_audio(chistes_dir: Optional[Path] = None) -> Optional[str]:
    """Devuelve la ruta de un chiste .mp3 aleatorio desde chistes/."""
    target = Path(chistes_dir or (PROJECT_ROOT / "chistes"))
    if not target.exists():
        return None
    files = [p for p in target.iterdir() if p.is_file() and p.suffix.lower() == ".mp3"]
    return str(random.choice(files)) if files else None


def get_countdown(command: str) -> str:
    """Calcula días restantes para 18 de septiembre, Navidad o Año Nuevo."""
    now = datetime.now(SANTIAGO_TZ)
    targets = {
        "18": (9, 18, "🇨🇱 ¡para el 18 de Septiembre!", "🇨🇱 ¡Feliz 18 de Septiembre! 🎉"),
        "navidad": (12, 25, "🎄 ¡para Navidad!", "🎄 ¡Feliz Navidad! 🎁"),
        "añonuevo": (1, 1, "🎆 ¡para Año Nuevo!", "🎆 ¡Feliz Año Nuevo! 🥳"),
    }
    month, day, label, greeting = targets[command]
    year = now.year
    target_dt = datetime(year, month, day, tzinfo=SANTIAGO_TZ)
    if target_dt.date() < now.date():
        target_dt = datetime(year + 1, month, day, tzinfo=SANTIAGO_TZ)
    days_left = (target_dt.date() - now.date()).days
    if days_left == 0:
        return greeting
    if days_left == 1:
        return f"⏳ ¡Falta *1* día {label}"
    return f"⏳ Faltan *{days_left}* días {label}"


async def get_news() -> str:
    """Obtiene titulares nacionales desde infoflow."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get("http://chile.infoflow.cloud/p.php/infoflow2017/noticias-nacionales")
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
            text = soup.get_text("\n").replace("editor-card", "").strip()
            return f"📰 *Noticias Nacionales - Última Hora:*\n\n{text[:3000]}"
    except Exception:
        return "Lo siento, no pude obtener las noticias en este momento."


async def get_patente(patente: str) -> str:
    """Consulta información vehicular por patente."""
    clean = patente.strip().upper()
    if not clean:
        return "Indica una patente. Ej: `!pat ABCD12`"

    data = None
    for attempt in range(5):
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    "https://infoflow.cloud/patlite.php",
                    params={"pat": clean},
                    headers={"User-Agent": "BotilleroBot/1.0"},
                )
                resp.raise_for_status()
                response_data = resp.json()
            if response_data and len(json.dumps(response_data, ensure_ascii=False)) > 10:
                data = response_data
                break
        except (httpx.HTTPError, ValueError):
            pass

        if attempt < 4:
            await asyncio.sleep(0.5)

    if data is None:
        return (
            "😕 Lo siento, el sistema está con alta demanda y no pude obtener "
            "los datos de la patente.\nPor favor, intenta nuevamente en unos minutos."
        )

    info = data.get("info") if isinstance(data, dict) else None
    vehicle = info.get("Respuesta") if isinstance(info, dict) else None
    if not (
        isinstance(data, dict)
        and data.get("valido") is True
        and isinstance(vehicle, dict)
    ):
        api_message = ""
        if isinstance(data, dict):
            api_message = data.get("mensaje") or data.get("message") or ""
        detail = f"\n_Detalle: {api_message}_" if api_message else ""
        return (
            "🚨 *Patente inválida o no encontrada*\n\n"
            f"La patente *{clean}* no fue encontrada en el sistema.{detail}\n\n"
            "🏍️ Si es una moto, agrega un '0' después de las letras. "
            "Ejemplo: `AB0123`.\n"
            "🚗 Para vehículos, la patente debe tener 6 caracteres "
            "(letras y números). Ejemplo: `ABC123`."
        )

    def format_value(value: object, fallback: str = "No disponible") -> str:
        return str(value).strip() if value and str(value).strip() else fallback

    owner_name = " ".join(str(vehicle.get("name") or "").split())
    identifier = ""
    if vehicle.get("numberOfIdentification") and vehicle.get("verifierDigit"):
        identifier = (
            f"{vehicle['numberOfIdentification']}-{vehicle['verifierDigit']}"
        )

    message = (
        "🚗 *Información de la Patente*\n"
        f"🔍 *Patente:* {format_value(vehicle.get('plate'), clean)}\n"
        f"🚙 *Marca:* {format_value(vehicle.get('brand'))}\n"
        f"🔧 *Modelo:* {format_value(vehicle.get('model'))}\n"
        f"📅 *Año:* {format_value(vehicle.get('year'))}\n"
        f"🎨 *Color:* {format_value(vehicle.get('color'))}\n"
        f"🔩 *Nro. Motor:* {format_value(vehicle.get('engine'))}\n"
        f"🔖 *Chassis:* {format_value(vehicle.get('chassis'))}\n"
        f"🔧 *Tipo:* {format_value(vehicle.get('typeDescription'))}\n"
        f"👤 *Nombre:* {format_value(owner_name)}\n"
        f"🪪 *RUT:* {format_value(identifier)}\n"
        f"📍 *Dirección:* {format_value(vehicle.get('DIRECCION'))}"
    )

    if vehicle.get("PRT_FECHA"):
        message += (
            "\n\n🛠️ *Revisión Técnica (PRT)*\n"
            f"📅 *Fecha PRT:* {format_value(vehicle.get('PRT_FECHA'))}\n"
            f"🏢 *Planta:* {format_value(vehicle.get('PRT_PLANTA'))}\n"
            f"⛽ *Combustible:* {format_value(vehicle.get('PRT_COMBUSTIBLE'))}\n"
            f"🛣️ *Kilometraje:* {format_value(vehicle.get('PRT_KILOMETRO'))}\n"
            f"📋 *Servicio:* {format_value(vehicle.get('PRT_SERVICIO'))}"
        )

    theft_info = vehicle.get("ROBO_IG")
    if isinstance(theft_info, dict) and theft_info.get("tiene_activa"):
        message += "\n\n🚨 *ALERTA: VEHÍCULO CON ENCARGO POR ROBO* 🚨"
        publications = theft_info.get("publicaciones")
        if isinstance(publications, list) and publications:
            first_publication = publications[0]
            if isinstance(first_publication, dict) and first_publication.get("url"):
                message += f"\n🔗 *Fuente:* {first_publication['url']}"
    elif isinstance(theft_info, dict) and theft_info.get("ok"):
        message += "\n\n✅ *Sin encargo por robo en redes sociales*"

    return message


async def get_phone_info(phone: str) -> str:
    """Consulta información asociada a un número telefónico."""
    clean = phone.strip()
    if not clean:
        return "Indica un número. Ej: `!num 912345678`"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                "https://celuzador.porsilapongo.cl/celuzadorApi.php",
                data={"tlfWA": clean},
                headers={"User-Agent": "CeludeitorAPI-TuCulitoSacaLlamaAUFAUF"},
            )
            resp.raise_for_status()
            data = resp.json()
        if data.get("estado") == "correcto":
            return f"ℹ️ *Información del número:*\n{data.get('data', '')}"
        return str(data.get("data") or "No se encontró información para ese número.")
    except Exception:
        return "⚠️ Hubo un error al consultar el número. Intenta más tarde."


async def get_nic_cl(domain: str) -> str:
    """Consulta información WHOIS directamente en whois.nic.cl (puerto 43)."""
    target = domain.strip().lower()
    if not target.endswith(".cl"):
        return "Indica un dominio `.cl`. Ej: `!nic google.cl`"

    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection("whois.nic.cl", 43), timeout=8.0
        )
        writer.write(f"{target}\r\n".encode("latin-1"))
        await writer.drain()
        raw = await asyncio.wait_for(reader.read(65536), timeout=8.0)
        writer.close()
        await writer.wait_closed()
        text = raw.decode("latin-1", errors="replace")
    except Exception:
        return f"😕 No pude conectar con `whois.nic.cl` para *{target}*."

    if "no existe" in text.lower():
        return f"El dominio *{target}* no se encuentra registrado en NIC Chile."

    fields = {}
    nameservers = []
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        k, v = key.strip(), val.strip()
        if k in {"Titular", "Agente Registrador", "Fecha de creación", "Fecha de expiración"}:
            fields[k] = v
        elif k.startswith("Servidor de Nombre") and v:
            nameservers.append(v)

    ns_block = "\n".join(f"- `{ns}`" for ns in nameservers) or "- Sin datos"
    return (
        f'🇨🇱 *Información de NIC Chile para "{target}"*\n\n'
        f"• *Titular:* {fields.get('Titular', 'N/D')}\n"
        f"• *Registrador:* {fields.get('Agente Registrador', 'N/D')}\n"
        f"• *Creación:* {fields.get('Fecha de creación', 'N/D')}\n"
        f"• *Expiración:* {fields.get('Fecha de expiración', 'N/D')}\n\n"
        f"*Servidores de Nombre (NS):*\n{ns_block}"
    )


async def get_kast() -> str:
    """Cuenta regresiva completa a 2030 + resumen de renuncias de renunciaskast.cl."""
    now = datetime.now(SANTIAGO_TZ)
    target = datetime(2030, 3, 11, 12, 0, tzinfo=SANTIAGO_TZ)

    if now >= target:
        remaining = "🎉 ¡Kast ya dejó la presidencia!\n\n"
    else:
        delta = target - now
        years, rem = divmod(delta.days, 365)
        months, days = divmod(rem, 30)
        hours, rem_s = divmod(delta.seconds, 3600)
        minutes = rem_s // 60
        parts = []
        if years:
            parts.append(f"{years} años")
        if months:
            parts.append(f"{months} meses")
        parts.append(f"{days} días, {hours} horas y {minutes} minutos")
        remaining = (
            f"⏳ Faltan {', '.join(parts)} para que Kast deje la presidencia.\n\n"
        )

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get("https://renunciaskast.cl/")
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")

        meta = soup.select_one(".tracker .meta")
        big = soup.select_one(".tracker .big")
        cap = soup.select_one(".tracker .cap")
        meta_text = meta.get_text(strip=True) if meta else ""
        total = big.get_text(strip=True) if big else "?"
        label = cap.get_text(strip=True) if cap else ""

        lines = [
            f"📊 *Resumen de renuncias* ({meta_text})"
            if meta_text
            else "📊 *Resumen de renuncias*"
        ]
        lines.append(f"Total: *{total}* {label}".strip())
        for div in soup.select(".tracker .strip > div"):
            num = div.select_one(".sn")
            lab = div.select_one(".sl")
            if num and lab:
                lines.append(f"🔸 {num.get_text(strip=True)} {lab.get_text(strip=True)}")
        return remaining + "\n".join(lines)
    except Exception:
        return remaining + "⚠️ No pude obtener el resumen de renuncias ahora."


async def get_deals(query: str) -> str:
    """Busca ofertas de tecnología en la API pública de SoloTodo."""
    clean = query.strip()
    if not clean:
        return "Indica un producto para buscar. Ej: `!oferta ssd 1tb`"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://publicapi.solotodo.com/products/browse/",
                params={"search": clean, "page_size": 5},
            )
            resp.raise_for_status()
            results = resp.json().get("results", [])
    except Exception:
        return "⚠️ No pude consultar ofertas en SoloTodo en este momento."

    lines = [f"🏷️ *OFERTAS PARA: {clean.upper()}*\n"]
    found = 0
    for bucket in results:
        entries = bucket.get("product_entries") or []
        if not entries:
            continue
        entry = entries[0]
        name = entry.get("product", {}).get("name", "Producto")[:60]
        prices = (entry.get("metadata", {}).get("prices_per_currency") or [{}])[0]
        offer = int(float(prices.get("offer_price") or 0))
        if offer < 1000:
            continue
        found += 1
        lines.append(f"• *{name}*: ${offer:,}".replace(",", "."))

    if not found:
        return f'❌ No encontré ofertas activas para "{clean}".'
    return "\n".join(lines)
