"""
Los rebotes: el aviso que deja el servidor de correo cuando un mensaje no llegó.

Gmail lo manda desde mailer-daemon@googlemail.com, con el asunto «Delivery
Status Notification (Failure)», y lo cuelga del hilo del correo original
(In-Reply-To). Para la lectura de respuestas eso lo hacía pasar por la
respuesta del alumno: lectura.py los salta con `es_rebote`, y aquí se leen
aparte para saber qué dirección falló.

    mail.buscar_rebotes(desde=fecha)   # [{direcciones, fecha, asunto, motivo, message_id}]

Abre el buzón en solo lectura y baja con PEEK: no marca nada, ni los rebotes ni
los demás correos. Primero baja tres cabeceras de cada correo (de a 200) y el
correo entero solo de los que parecen rebote.

No sabe de alumnos: devuelve las direcciones que fallaron, y el flujo las busca
en su lista (modulos/rebotes.py).
"""

import email
import email.utils
import imaplib
import re
from datetime import datetime, timezone
from email.utils import getaddresses, parseaddr

from . import credenciales
from .limpieza import _decodificar_header

# Quién manda los rebotes: «MAILER-DAEMON@…» (Gmail, Postfix, Exim) o «postmaster@…» (Outlook).
_REMITENTE = re.compile(r"^(mailer-daemon|postmaster)@", re.IGNORECASE)
# Los asuntos de los rebotes de los servidores más usados, en inglés y en castellano.
_ASUNTO = re.compile(
    r"delivery status notification|undeliverable|undelivered mail|mail delivery (failed|failure|subsystem)"
    r"|returned mail|delivery failure|failure notice|no se puede entregar|no se pudo entregar"
    r"|notificaci[oó]n de estado de (la )?entrega",
    re.IGNORECASE)
# Un aviso de demora no es un rebote: el servidor sigue intentando.
_DEMORA = re.compile(r"\b(delay|delayed|retrasad|warning|demorad)", re.IGNORECASE)
_CORREO = re.compile(r"[^\s<>@,;:\"()\[\]]+@[^\s<>@,;:\"()\[\]]+\.[^\s<>@,;:\"()\[\]]+")


def _es_rebote(remitente: str, asunto: str, tipo: str, informe: str | None) -> bool:
    if tipo == "multipart/report":
        # report-type=disposition-notification es un acuse de lectura, no un rebote.
        return (informe or "delivery-status").lower() == "delivery-status"
    return bool(_REMITENTE.match(remitente.strip()) or _ASUNTO.search(asunto or ""))


def es_rebote(msg: email.message.Message) -> bool:
    """Si el correo es el aviso de que un mensaje no llegó.

    Basta con las cabeceras From, Subject y Content-Type: sirve con el correo
    entero o con solo esas tres.
    """
    _, remitente = parseaddr(msg.get("From", ""))
    informe = msg.get_param("report-type")
    if isinstance(informe, tuple):  # un parámetro con la codificación de RFC 2231
        informe = email.utils.collapse_rfc2231_value(informe)
    return _es_rebote(remitente, _decodificar_header(msg.get("Subject", "")), msg.get_content_type(), informe)


def _direccion(valor: str) -> str:
    """«rfc822; Ana@X.cl» -> «ana@x.cl»."""
    valor = (valor or "").split(";", 1)[-1]
    encontrada = _CORREO.search(valor)
    return encontrada.group(0).strip(".").lower() if encontrada else ""


def _informe(msg) -> list[dict] | None:
    """Los destinatarios del informe de entrega (message/delivery-status), o None si no trae."""
    for parte in msg.walk():
        if parte.get_content_type() != "message/delivery-status":
            continue
        bloques = parte.get_payload()
        if not isinstance(bloques, list):
            return []
        salida = []
        for b in bloques:
            direcciones = [_direccion(b.get(c, "")) for c in ("Original-Recipient", "Final-Recipient")]
            direcciones = [d for d in dict.fromkeys(direcciones) if d]
            if not direcciones:
                continue  # el bloque del servidor (Reporting-MTA), sin destinatario
            salida.append({
                "direcciones": direcciones,
                "accion": (b.get("Action") or "").strip().lower(),
                "estado": (b.get("Status") or "").strip(),
                "motivo": " ".join((b.get("Diagnostic-Code") or "").split()),
            })
        return salida
    return None


def _original(msg):
    """Las cabeceras del correo que rebotó, si el rebote las trae."""
    for parte in msg.walk():
        tipo = parte.get_content_type()
        if tipo == "message/rfc822":
            adentro = parte.get_payload()
            return adentro[0] if isinstance(adentro, list) and adentro else None
        if tipo == "text/rfc822-headers":
            crudo = parte.get_payload(decode=True) or b""
            return email.message_from_bytes(crudo)
    return None


def _fallo(r: dict) -> bool:
    """Un destinatario que no va a recibir el correo. «delayed» sigue intentando; 4.x.x es temporal."""
    if r["accion"]:
        return r["accion"] == "failed"
    return r["estado"].startswith("5")


def direcciones_fallidas(msg) -> tuple[list[str], str]:
    """Las direcciones que no recibieron el correo, en minúsculas y sin repetir, y el motivo.

    Primero el informe de entrega, que dice destinatario por destinatario si
    falló o solo se demora. Sin informe, la cabecera X-Failed-Recipients, y al
    final el destinatario del correo original adjunto. Un aviso de demora no
    devuelve ninguna.
    """
    informe = _informe(msg)
    if informe is not None:
        fallidos = [r for r in informe if _fallo(r)]
        direcciones = list(dict.fromkeys(d for r in fallidos for d in r["direcciones"]))
        motivo = next((r["motivo"] or r["estado"] for r in fallidos if r["motivo"] or r["estado"]), "")
        return direcciones, motivo[:200]
    if _DEMORA.search(_decodificar_header(msg.get("Subject", ""))):
        return [], ""
    cabecera = [d.lower() for _, d in getaddresses(msg.get_all("X-Failed-Recipients", [])) if "@" in d]
    if cabecera:
        return list(dict.fromkeys(cabecera)), ""
    original = _original(msg)
    if original is not None:
        destinos = getaddresses(original.get_all("To", []) + original.get_all("Cc", []))
        return list(dict.fromkeys(d.lower() for _, d in destinos if "@" in d)), ""
    return [], ""


def leer_rebote(msg) -> dict | None:
    """Un rebote como lo usan los flujos, o None si el correo no es un rebote o no dice qué falló."""
    if not es_rebote(msg):
        return None
    direcciones, motivo = direcciones_fallidas(msg)
    if not direcciones:
        return None
    try:
        fecha = email.utils.parsedate_to_datetime(msg.get("Date", ""))
    except (TypeError, ValueError):
        fecha = None
    if fecha is None:
        fecha = datetime.now(timezone.utc)
    elif fecha.tzinfo is None:
        fecha = fecha.replace(tzinfo=timezone.utc)
    original = _original(msg)
    return {
        "direcciones": direcciones,
        # En UTC: así ordenar el texto es ordenar por fecha.
        "fecha": fecha.astimezone(timezone.utc).isoformat(timespec="seconds"),
        # El asunto del correo que no llegó («Control 2: …», «Pregunta de T1»), si el rebote lo trae.
        "asunto": _decodificar_header(original.get("Subject", "")) if original is not None else "",
        "motivo": motivo,
        "message_id": (msg.get("Message-ID") or "").strip(),
    }


def buscar_rebotes(desde=None) -> list[dict]:
    """Los rebotes del INBOX, leídos o no, llegados desde `desde` (una fecha; sin ella, todos).

    Cada uno: {direcciones, fecha, asunto, motivo, message_id}. La dirección de
    la cuenta del curso no se cuenta como fallida aunque aparezca.
    """
    from .lectura import _fecha_imap

    creds = credenciales.obtener()
    propia = (creds.get("remitente") or "").strip().lower()
    resultado = []

    with imaplib.IMAP4_SSL(credenciales.IMAP_HOST, credenciales.IMAP_PORT) as imap:
        imap.login(creds["remitente"], creds["password"])
        imap.select("INBOX", readonly=True)

        criterio = "ALL" if desde is None else f"SINCE {_fecha_imap(desde)}"
        status, data = imap.search(None, criterio)
        if status != "OK" or not data or not data[0]:
            return resultado

        ids = data[0].split()
        elegidos = []
        for i in range(0, len(ids), 200):
            tanda = ids[i:i + 200]
            status, partes = imap.fetch(b",".join(tanda), "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT CONTENT-TYPE)])")
            if status != "OK" or not partes:
                continue
            for parte in partes:
                # Como en buscar_leidos: (b'12 (BODY[HEADER.FIELDS ...] {57}', b'From: ...'), y un b')'.
                if not isinstance(parte, tuple) or len(parte) < 2:
                    continue
                m = re.match(rb"\s*(\d+)\s", parte[0])
                if m and es_rebote(email.message_from_bytes(parte[1])):
                    elegidos.append(m.group(1))

        for msg_id in elegidos:
            status, partes = imap.fetch(msg_id, "(BODY.PEEK[])")
            if status != "OK" or not partes or not isinstance(partes[0], tuple):
                continue
            rebote = leer_rebote(email.message_from_bytes(partes[0][1]))
            if rebote is None:
                continue
            rebote["direcciones"] = [d for d in rebote["direcciones"] if d != propia]
            if rebote["direcciones"]:
                resultado.append(rebote)

    resultado.sort(key=lambda r: r["fecha"])
    return resultado
