"""
Envío de correo por SMTP.

Unifica las dos versiones que existían: la de tests (HTML y respuesta en hilo
vía In-Reply-To) y la de tareas (texto plano). El parámetro `html` viene en
False por defecto, que es como lo llamaba tareas; tests siempre lo pasa en True
de forma explícita.
"""

import html
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, make_msgid

from . import credenciales
from .vista import en_motor, mostrar_correo


def texto_html(valor) -> str:
    """Un dato del docente o del alumno (nombre, tema, fecha, motivo) dentro de un correo HTML.

    Se ve como se escribió: «x<y» no abre una etiqueta que se coma el resto y
    «a&b» no se lee como una entidad. Las comillas quedan como están, porque
    estos datos van en el texto y no dentro de un atributo. La página hace lo
    mismo en sus vistas previas (textoHtml en web/public/comun.js).
    """
    return html.escape(str(valor), quote=False)


def remitente_visible(c: dict) -> tuple[str, str]:
    """El encabezado From y cómo se muestra en la salida del trabajo.

    Con un nombre en `c["nombre"]`, el alumno ve «Coordinación IN5162» en vez
    de la dirección sola. `formataddr` lo codifica (RFC 2047) si trae tildes y
    lo pone entre comillas si trae una coma. Los saltos de línea se vuelven
    espacios: un nombre no puede agregar encabezados al correo. Sin nombre,
    queda la dirección sola, como siempre.
    """
    nombre = " ".join((c.get("nombre") or "").split())
    if not nombre:
        return c["remitente"], c["remitente"]
    return formataddr((nombre, c["remitente"])), f"{nombre} <{c['remitente']}>"


def enviar_correo(destinatario: str, asunto: str, cuerpo: str,
                  html: bool = False, in_reply_to: str | None = None,
                  creds: dict | None = None) -> str:
    """Envía un correo y devuelve el Message-ID generado.

    El Message-ID se guarda para poder reconocer después la respuesta del
    alumno, que llega con ese valor en su header In-Reply-To.
    """
    c = credenciales.obtener(creds)
    message_id = make_msgid(domain=credenciales.MSGID_DOMINIO)
    de, de_legible = remitente_visible(c)

    msg = MIMEMultipart("alternative")
    msg["From"] = de
    msg["To"] = destinatario
    msg["Subject"] = asunto
    msg["Message-ID"] = message_id

    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
        msg["References"] = in_reply_to

    msg.attach(MIMEText(cuerpo, "html" if html else "plain", "utf-8"))

    with smtplib.SMTP(credenciales.SMTP_HOST, credenciales.SMTP_PORT) as servidor:
        servidor.starttls()
        servidor.login(c["remitente"], c["password"])
        servidor.send_message(msg)

    # En el motor, lo enviado queda en la salida del trabajo y la página lo
    # muestra como le llegó al alumno. En la consola no: serían cuerpos enteros.
    if en_motor():
        mostrar_correo(destinatario, asunto, cuerpo, html=html, remitente=de_legible, enviado=True)
    return message_id
