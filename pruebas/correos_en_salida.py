"""
Cada correo, simulado o enviado, queda en la salida del trabajo en una línea.

La página dibuja esa línea como el correo que recibe el alumno. Si el cuerpo
se partiera en varias líneas o se perdiera un acento, la página volvería a
mostrar etiquetas HTML sueltas. Nombres y correos inventados: el repo es público.
"""

import email
import email.policy
import email.utils
import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stdout
from unittest.mock import MagicMock, patch

sys.path.insert(0, ".")
sys.path.insert(0, "pruebas")
from comun import check, resultado, titulo  # noqa: E402

from modulos.mail import envio  # noqa: E402
from modulos.mail.vista import MARCA, mostrar_correo  # noqa: E402

CUERPO = '<div style="color:#333">\n<p>Hola Ana,</p>\n<blockquote>¿Qué es la densidad?</blockquote>\n</div>'


def salida(f, *args, motor=True, **kwargs):
    entorno = {"IN5162_TRABAJO": "abc"} if motor else {}
    buf = io.StringIO()
    with patch.dict(os.environ, entorno, clear=False), redirect_stdout(buf):
        if not motor:
            os.environ.pop("IN5162_TRABAJO", None)
        f(*args, **kwargs)
    return buf.getvalue()


titulo("1. en el motor, un correo es una sola línea marcada que se lee de vuelta igual")
texto = salida(mostrar_correo, "ana.perez@ejemplo.cl", "Módulo 3: Bayes", CUERPO, html=True, nombre="Ana Pérez")
lineas = texto.splitlines()
check("una sola línea", len(lineas) == 1, lineas)
check("empieza con la marca", lineas[0].startswith(MARCA), lineas[0][:40])
datos = json.loads(lineas[0][len(MARCA):])
check("el cuerpo vuelve idéntico, con saltos y acentos", datos["cuerpo"] == CUERPO, datos["cuerpo"])
check("lleva asunto, destinatario y nombre",
      (datos["asunto"], datos["para"], datos["nombre"]) == ("Módulo 3: Bayes", "ana.perez@ejemplo.cl", "Ana Pérez"))
check("una simulación no figura como enviada", datos["enviado"] is False and datos["html"] is True)

titulo("2. en la consola se lee como texto, sin la marca")
texto = salida(mostrar_correo, "ana.perez@ejemplo.cl", "Asunto X", "Hola", motor=False)
check("sin marca", MARCA not in texto, texto)
check("con asunto y cuerpo", "Asunto: Asunto X" in texto and "Hola" in texto, texto)

titulo("3. un envío real queda en la salida del motor, con el remitente")
smtp = MagicMock()
with patch.object(envio.smtplib, "SMTP", return_value=smtp), \
        patch.object(envio.credenciales, "obtener", return_value={"remitente": "curso@ejemplo.cl", "password": "x"}):
    texto = salida(envio.enviar_correo, "ana.perez@ejemplo.cl", "Re: Módulo 3", CUERPO, html=True)
    consola = salida(envio.enviar_correo, "ana.perez@ejemplo.cl", "Re: Módulo 3", CUERPO, html=True, motor=False)
marcadas = [l for l in texto.splitlines() if l.startswith(MARCA)]
check("se envió por SMTP", smtp.__enter__.return_value.send_message.called)
check("deja una línea de correo", len(marcadas) == 1, texto)
datos = json.loads(marcadas[0][len(MARCA):]) if marcadas else {}
check("marcado como enviado, con remitente", datos.get("enviado") is True and datos.get("de") == "curso@ejemplo.cl", datos)
check("en la consola, un envío real no imprime el cuerpo", consola == "", consola)
enviado = smtp.__enter__.return_value.send_message.call_args.args[0]
check("sin NOMBRE_REMITENTE, el From es la dirección sola, como antes",
      enviado["From"] == "curso@ejemplo.cl", enviado["From"])

titulo("4. con NOMBRE_REMITENTE, el alumno ve el nombre y el encabezado va codificado")


def enviar_como(nombre):
    """El mensaje que llega al SMTP y la línea de la salida, con ese nombre de remitente."""
    smtp = MagicMock()
    creds = {"remitente": "curso@ejemplo.cl", "password": "x", "nombre": nombre}
    with patch.object(envio.smtplib, "SMTP", return_value=smtp), \
            patch.object(envio.credenciales, "obtener", return_value=creds):
        texto = salida(envio.enviar_correo, "ana.perez@ejemplo.cl", "Re: Módulo 3", CUERPO, html=True)
    msg = smtp.__enter__.return_value.send_message.call_args.args[0]
    linea = next((json.loads(l[len(MARCA):]) for l in texto.splitlines() if l.startswith(MARCA)), {})
    return msg, linea, smtp.__enter__.return_value


def de_vuelta(msg):
    """El From como lo lee un cliente de correo: el mensaje serializado y leído de nuevo."""
    crudo = msg.as_bytes()
    leido = email.message_from_bytes(crudo, policy=email.policy.default)["From"].addresses[0]
    return crudo, leido.display_name, leido.addr_spec


msg, linea, servidor = enviar_como("Coordinación IN5162 FCFM")
crudo, nombre, direccion = de_vuelta(msg)
check("el From lleva el nombre con su tilde y la dirección",
      (nombre, direccion) == ("Coordinación IN5162 FCFM", "curso@ejemplo.cl"), (nombre, direccion))
check("el encabezado sale en ASCII (RFC 2047), sin la tilde cruda",
      crudo.isascii() and b"=?utf-8?" in crudo.split(b"\nTo:")[0], crudo[:300])
check("la sesión SMTP sigue usando solo la dirección", servidor.login.call_args.args[0] == "curso@ejemplo.cl",
      servidor.login.call_args)
check("smtplib saca de él la dirección del sobre",
      email.utils.getaddresses([msg["From"]])[0][1] == "curso@ejemplo.cl", msg["From"])
check("la salida del motor muestra el nombre legible",
      linea.get("de") == "Coordinación IN5162 FCFM <curso@ejemplo.cl>", linea.get("de"))

largo = "Coordinación Ñuñoa " * 4 + "Pérez"
msg, _, _ = enviar_como(largo)
check("un nombre largo con tildes vuelve igual", de_vuelta(msg)[1:] == (largo, "curso@ejemplo.cl"), de_vuelta(msg)[1:])
msg, _, _ = enviar_como("Equipo IN5162, FCFM")
check("una coma no parte la dirección en dos", de_vuelta(msg)[1:] == ("Equipo IN5162, FCFM", "curso@ejemplo.cl"),
      msg["From"])
msg, _, _ = enviar_como("Ana\r\nBcc: otro@ejemplo.cl")
crudo, nombre, _ = de_vuelta(msg)
check("un salto de línea en el nombre no agrega encabezados",
      b"\nBcc:" not in crudo and msg["Bcc"] is None and "\n" not in msg["From"], crudo[:300])
msg, linea, _ = enviar_como("   ")
check("un nombre en blanco es como no tenerlo",
      msg["From"] == "curso@ejemplo.cl" and linea.get("de") == "curso@ejemplo.cl", (msg["From"], linea))

titulo("5. config.py toma NOMBRE_REMITENTE del entorno (como lo pasa el motor), también vacío")


def nombre_en_config(**entorno):
    r = subprocess.run([sys.executable, "-c", "from modulos import config; "
                        "print(repr(config.cargar_correo_config()['nombre']))"],
                       env={**os.environ, "IN5162_SEMESTRE": "_template", "CORREO_REMITENTE": "curso@ejemplo.cl",
                            "CORREO_APP_PASSWORD": "x", "PYTHONIOENCODING": "utf-8", **entorno},
                       capture_output=True, text=True, encoding="utf-8",
                       cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return r.stdout.strip() or r.stderr[-300:]


check("el nombre llega a las credenciales del correo",
      nombre_en_config(NOMBRE_REMITENTE=" Coordinación IN5162 ") == "'Coordinación IN5162'",
      nombre_en_config(NOMBRE_REMITENTE=" Coordinación IN5162 "))
check("vacío, queda vacío (el motor lo manda así cuando se borra en la página)",
      nombre_en_config(NOMBRE_REMITENTE="") == "''", nombre_en_config(NOMBRE_REMITENTE=""))

sys.exit(resultado())
