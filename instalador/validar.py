"""
Validación de cada dato apenas se escribe: no se manda ningún correo ni se
crea nada. Lo único que se gasta es una respuesta corta de OpenAI, la
única forma de saber si la cuenta tiene saldo.

Cada `probar_*` devuelve (ok, mensaje). `ok` es None cuando no se pudo saber
(sin conexión, o una API que no respondió) y la decisión queda para quien llama.
"""

from __future__ import annotations

import imaplib
import json
import re
import smtplib
import socket
import ssl
from urllib.parse import quote

from .comun import Ejecutor

CODIGO = re.compile(r"^[A-Za-z][A-Za-z0-9-]{1,20}$")
CORREO = re.compile(r"^[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+$")
REGION = re.compile(r"^[a-z]+-[a-z]+[0-9]+$")
PROYECTO = re.compile(r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$")
CUENTA_CF = re.compile(r"^[0-9a-f]{32}$")
SUBDOMINIO = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
# Una clave pegada donde va un nombre: una sola «palabra» larga de letras,
# números, _ y - (tokens de Cloudflare, claves sk-… de OpenAI).
PARECE_CLAVE = re.compile(r"^[A-Za-z0-9_-]{30,}$")

CF_API = "https://api.cloudflare.com/client/v4"
OPENAI_API = "https://api.openai.com/v1"
# El modelo que usa config.py si nadie lo cambia en Configuración › IA › Modelo y tutoría.
MODELO_POR_DEFECTO = "gpt-5.4-mini"
# Dónde se cambia cada cosa en el sitio (web/public/datos.js, SECCIONES).
GENERAL = "Configuración › General"
MODELO = "Configuración › IA › Modelo y tutoría"


# ---------------------------------------------------------------- formato


def error_codigo(codigo: str) -> str | None:
    if not CODIGO.match(codigo or ""):
        return "Solo letras, números y guiones, empezando por una letra (ej. IN3401)."
    if codigo.lower() == "in5162":
        return ("IN5162 ya está instalado manualmente y se actualiza con motor/desplegar.ps1 y "
                "npm run deploy. Este instalador es para cursos nuevos.")
    return None


def error_nombre(nombre: str) -> str | None:
    """Nombre del curso o firma de los correos: van en los prompts y en los correos."""
    if not (nombre or "").strip():
        return "No puede quedar vacío: va en los prompts y en los correos."
    if "{" in nombre or "}" in nombre:
        return "Sin llaves { }: los correos las usan para sus campos."
    if PARECE_CLAVE.match(nombre.strip()):
        return "Parece una clave o un token, no un nombre: eso va más adelante, donde se pide."
    return None


def error_correo(correo: str) -> str | None:
    return None if CORREO.match(correo or "") else "No parece un correo (nombre@dominio.cl)."


def lista_correos(texto: str) -> tuple[list[str], str | None]:
    correos = [c.strip().lower() for c in re.split(r"[,;\s]+", texto or "") if c.strip()]
    malos = [c for c in correos if not CORREO.match(c)]
    if not correos:
        return [], "Escriba al menos un correo."
    if malos:
        return [], f"No parecen correos: {', '.join(malos)}"
    return list(dict.fromkeys(correos)), None


def error_region(region: str) -> str | None:
    return None if REGION.match(region or "") else "Una región de Google Cloud, como us-central1."


def error_proyecto(proyecto: str) -> str | None:
    if PROYECTO.match(proyecto or ""):
        return None
    return ("El id del proyecto (no el nombre): 6 a 30 minúsculas, números y guiones, "
            "como aparece en console.cloud.google.com.")


def error_cuenta_cf(cuenta: str) -> str | None:
    if CUENTA_CF.match(cuenta or ""):
        return None
    return ("El Account ID son 32 letras y números. Está en la barra de direcciones de "
            "dash.cloudflare.com, justo después de dash.cloudflare.com/.")


# ---------------------------------------------------------------- correo


SMTP_HOST, SMTP_PUERTO = "smtp.gmail.com", 587
IMAP_HOST, IMAP_PUERTO = "imap.gmail.com", 993


def probar_correo(correo: str, clave: str, *, smtp=smtplib.SMTP,
                  imap=imaplib.IMAP4_SSL) -> tuple[bool | None, str]:
    """Inicia sesión en los dos servidores que usa el sistema y sale: SMTP para
    mandar las preguntas e IMAP para leer las respuestas. No manda ni lee nada.
    El mensaje dice cuál de los dos falló."""
    ok, mensaje = _probar_smtp(correo, clave, smtp)
    if not ok:
        return ok, mensaje
    ok, mensaje = _probar_imap(correo, clave, imap)
    if not ok:
        return ok, mensaje
    return True, f"{correo} inició sesión en {SMTP_HOST} (envío) y en {IMAP_HOST} (lectura)."


def _probar_smtp(correo: str, clave: str, smtp) -> tuple[bool | None, str]:
    """STARTTLS, login y QUIT."""
    try:
        s = smtp(SMTP_HOST, SMTP_PUERTO, timeout=20)
    except (OSError, smtplib.SMTPException) as e:
        return None, (f"No se pudo conectar a {SMTP_HOST}:{SMTP_PUERTO}, el servidor de envío "
                      f"(SMTP) ({e}). ¿Hay conexión?")
    try:
        s.ehlo()
        s.starttls(context=ssl.create_default_context())
        s.ehlo()
        s.login(correo, clave)
        return True, ""
    except smtplib.SMTPAuthenticationError:
        return False, ("Gmail rechazó el correo o la contraseña de aplicación al iniciar sesión "
                       f"para enviar (SMTP, {SMTP_HOST}). Revise que la cuenta tenga verificación "
                       "en dos pasos y que la contraseña sea una de aplicación "
                       "(myaccount.google.com/apppasswords), no la de siempre.")
    except (OSError, smtplib.SMTPException, socket.timeout) as e:
        return None, f"El servidor de envío (SMTP, {SMTP_HOST}) cortó la conexión ({e})."
    finally:
        try:
            s.quit()
        except Exception:
            pass


def _probar_imap(correo: str, clave: str, imap) -> tuple[bool | None, str]:
    """Login y LOGOUT por IMAP con SSL, que es como el sistema lee el buzón."""
    try:
        m = imap(IMAP_HOST, IMAP_PUERTO, timeout=20)
    except (OSError, imaplib.IMAP4.error) as e:
        return None, (f"El envío (SMTP) funcionó, pero no se pudo conectar a {IMAP_HOST}:{IMAP_PUERTO}, "
                      f"el servidor de lectura (IMAP) ({e}). ¿Hay conexión?")
    try:
        m.login(correo, clave)
        return True, ""
    except imaplib.IMAP4.error as e:
        detalle = e.args[0].decode("utf-8", "replace") if e.args and isinstance(e.args[0], bytes) else str(e)
        return False, ("Gmail aceptó la contraseña para enviar (SMTP), pero rechazó el inicio de sesión "
                       f"para leer el buzón (IMAP, {IMAP_HOST}): {detalle}. El sistema lee por IMAP las "
                       "respuestas de los alumnos. Si el correo es de Google Workspace (por ejemplo, de "
                       "una universidad), el administrador puede tener IMAP desactivado: use una cuenta "
                       "@gmail.com.")
    except (OSError, socket.timeout) as e:
        return None, f"El servidor de lectura (IMAP, {IMAP_HOST}) cortó la conexión ({e})."
    finally:
        try:
            m.logout()
        except Exception:
            pass


# ---------------------------------------------------------------- OpenAI


# Lo que OpenAI responde cuando la cuenta no tiene saldo o no tiene la facturación activa.
SIN_SALDO = ("insufficient_quota", "billing_not_active")


# Pocos tokens: alcanza para saber si la clave sirve y si hay saldo.
TOKENS_PRUEBA_OPENAI = 16


def probar_openai(clave: str, ej: Ejecutor, modelo: str = MODELO_POR_DEFECTO) -> tuple[bool | None, str]:
    """Pide al modelo por defecto una respuesta corta, como las llamadas del
    sistema (chat/completions). Listar los modelos funciona igual con saldo
    cero; esta llamada no, y cuesta una fracción de centavo."""
    estado, cuerpo = ej.pedir("POST", f"{OPENAI_API}/chat/completions", token=clave, lectura=False,
                              datos={"model": modelo, "max_completion_tokens": TOKENS_PRUEBA_OPENAI,
                                     "messages": [{"role": "user", "content": "Responde solo: ok"}]},
                              tiempo=60)
    codigo, mensaje = _error_openai(cuerpo)
    # Un modelo que razona puede gastar el tope antes de contestar: OpenAI responde
    # 400, pero ya aceptó la clave y el saldo (se vio con gpt-5.4-mini y tope 1).
    tope = estado == 400 and re.search(r"max_tokens|output limit", mensaje, re.I)
    if estado == 200 or tope:
        return True, f"La clave de OpenAI sirve y la cuenta tiene saldo (una respuesta corta de {modelo})."
    if estado == 0:
        return None, f"No se pudo conectar a OpenAI ({cuerpo})."
    if codigo in SIN_SALDO:
        return False, ("La clave sirve, pero la cuenta de OpenAI no tiene saldo (insufficient_quota). "
                       "Cargue saldo en platform.openai.com/settings/organization/billing y presione "
                       "Enter para probar de nuevo; un pago recién hecho puede tardar unos minutos en "
                       "verse.")
    if estado in (401, 403) and re.search(r"scope|permission", mensaje, re.I):
        return False, ("La clave no tiene permiso para usar los modelos (" + mensaje[:120] + "). Cree "
                       "otra en platform.openai.com/api-keys con «Permissions» en «All» y péguela.")
    if estado == 401:
        return False, ("OpenAI rechazó la clave (401). Se copió incompleta o se borró: cree otra en "
                       "platform.openai.com/api-keys y péguela.")
    if estado == 429:
        return None, ("OpenAI respondió 429: demasiadas llamadas seguidas con esta clave. Espere un "
                      "minuto y presione Enter dos veces: la primera responde que no a seguir sin "
                      "comprobar y la segunda deja la misma clave, que se prueba de nuevo.")
    if estado == 404 and codigo == "model_not_found":
        return True, (f"La clave sirve, pero la cuenta no tiene el modelo {modelo}, que es el que se usa "
                      "por defecto, así que no se pudo comprobar el saldo. Después de instalar, elija otro "
                      f"modelo en {MODELO} y revise el saldo en platform.openai.com.")
    if estado == 403:
        return False, (f"OpenAI no deja usar esta clave (403: {mensaje[:160]}). Revise en "
                       "platform.openai.com que la cuenta y el proyecto de la clave estén activos.")
    return None, f"OpenAI respondió {estado}: {mensaje[:200]}"


def _error_openai(cuerpo) -> tuple[str, str]:
    """(código, mensaje) del error que devuelve OpenAI; vacíos si no hay."""
    error = cuerpo.get("error") if isinstance(cuerpo, dict) else None
    if not isinstance(error, dict):
        return "", ""
    return str(error.get("code") or error.get("type") or ""), str(error.get("message") or "")


# ---------------------------------------------------------------- Cloudflare

# Lo que el instalador necesita del token, y una consulta que lo prueba sin
# cambiar nada. Una consulta prueba que el permiso existe; que sea "Edit" y no
# solo "Read" no se puede saber sin escribir.
PERMISOS_CF = [
    # No /workers/scripts: sin el permiso responde 200 con la lista vacía (se
    # vio con un token real el 21/11/2026). El subdominio sí responde 10000.
    ("Workers Scripts: Edit", "/workers/subdomain"),
    ("D1: Edit", "/d1/database"),
    ("Workers R2 Storage: Edit", "/r2/buckets"),
    ("Access: Apps and Policies: Edit", "/access/apps"),
    ("Access: Organizations, Identity Providers, and Groups: Edit", "/access/organizations"),
]
# Los mismos cinco, con los nombres cortos que acepta el enlace que abre el
# formulario del token ya llenado (developers.cloudflare.com, «token template»).
# Una clave que el panel no reconoce se descarta sin aviso; por eso
# probar_cloudflare igual revisa los cinco permisos uno por uno.
CLAVES_TOKEN_CF = ("workers_scripts", "d1", "workers_r2", "access", "access_acct")
# Y uno de lectura que no se exige: sin él, GET /accounts responde la lista
# vacía (visto con un token real) y el instalador tiene que preguntar la cuenta.
LECTURA_TOKEN_CF = ("account_settings",)


def enlace_token_cf(curso: str) -> str:
    """El formulario «Create Token» de Cloudflare con los permisos marcados."""
    permisos = json.dumps([{"key": k, "type": "edit"} for k in CLAVES_TOKEN_CF]
                          + [{"key": k, "type": "read"} for k in LECTURA_TOKEN_CF], separators=(",", ":"))
    return ("https://dash.cloudflare.com/profile/api-tokens?permissionGroupKeys="
            + quote(permisos, safe="") + "&accountId=%2A&zoneId=all&name="
            + quote(f"Instalador {curso.upper()}", safe=""))


def enlace_r2(cuenta: str) -> str:
    return f"https://dash.cloudflare.com/{cuenta}/r2/overview"


def enlace_zero_trust(cuenta: str) -> str:
    return f"https://one.dash.cloudflare.com/{cuenta}/"


def cuentas_cf(token: str, ej: Ejecutor) -> list[dict] | None:
    """Las cuentas que alcanza el token, [{"id", "name"}], o None si no se pudo saber."""
    estado, cuerpo = ej.pedir("GET", f"{CF_API}/accounts?per_page=50", token=token,
                              simulado=(200, {"success": True, "result": [
                                  {"id": "0" * 32, "name": "Cuenta del curso"}]}))
    if estado != 200 or not isinstance(cuerpo, dict) or not cuerpo.get("success"):
        return None
    return [{"id": c.get("id", ""), "name": c.get("name", "")} for c in cuerpo.get("result") or []
            if isinstance(c, dict) and CUENTA_CF.match(c.get("id", ""))]


def _errores_cf(cuerpo) -> list[dict]:
    return (cuerpo.get("errors") or []) if isinstance(cuerpo, dict) else []


def _codigos_cf(cuerpo) -> set[int]:
    return {e.get("code") for e in _errores_cf(cuerpo) if isinstance(e, dict)}


def verificar_token_cf(token: str, cuenta: str, ej: Ejecutor) -> tuple[bool | None, str]:
    """(True, "") si Cloudflare reconoce el token y está activo; (False, motivo)
    si no; (None, motivo) si no hubo respuesta. Sin cuenta, solo se reconocen
    los tokens de una persona, que son los que crea el enlace del instalador."""
    estado, cuerpo = ej.pedir("GET", f"{CF_API}/user/tokens/verify", token=token)
    if estado != 200 and CUENTA_CF.match(cuenta or ""):
        # Los tokens que pertenecen a la cuenta (no a una persona) se verifican aparte.
        estado, cuerpo = ej.pedir("GET", f"{CF_API}/accounts/{cuenta}/tokens/verify", token=token)
    if estado == 0:
        return None, f"No se pudo conectar a Cloudflare ({cuerpo})."
    activo = isinstance(cuerpo, dict) and cuerpo.get("success") and \
        (cuerpo.get("result") or {}).get("status") == "active"
    if not activo:
        return False, ("Cloudflare no reconoce el token o no está activo. Revise que lo haya "
                       "copiado entero, o cree otro con el enlace.")
    return True, ""


def probar_cloudflare(token: str, cuenta: str, ej: Ejecutor) -> tuple[bool | None, str, dict]:
    """Verifica el token y que alcance a cada cosa que el instalador toca.

    Devuelve (ok, mensaje, detalle). detalle["zero_trust"] dice si Zero Trust
    está activado (sin él, Access no se puede configurar).
    """
    detalle = {"faltan": [], "zero_trust": None, "r2": None}
    activo, motivo = verificar_token_cf(token, cuenta, ej)
    if not activo:
        return activo, motivo, detalle

    no_alcanza = 0
    sin_respuesta = []
    for permiso, ruta in PERMISOS_CF:
        estado, cuerpo = ej.pedir("GET", f"{CF_API}/accounts/{cuenta}{ruta}", token=token)
        codigos = _codigos_cf(cuerpo)
        if estado == 200 and isinstance(cuerpo, dict) and cuerpo.get("success"):
            if ruta == "/access/organizations":
                detalle["zero_trust"] = bool((cuerpo.get("result") or {}).get("auth_domain"))
            if ruta == "/r2/buckets":
                detalle["r2"] = True
            continue
        if 7003 in codigos or 7000 in codigos:
            no_alcanza += 1
        elif ruta == "/workers/subdomain" and (estado == 404 or 10007 in codigos):
            continue  # el permiso está; la cuenta todavía no tiene subdominio
        elif ruta == "/r2/buckets" and 10042 in codigos:
            # R2 se activa una vez en el panel (plan gratuito).
            detalle["r2"] = False
        elif ruta == "/access/organizations" and estado == 404:
            detalle["zero_trust"] = False
        elif estado in (401, 403) or 10000 in codigos or 9109 in codigos:
            detalle["faltan"].append(permiso)
        elif estado == 0 or estado >= 500:
            # Cloudflare no respondió: no se sabe si el permiso está.
            sin_respuesta.append(permiso)
        else:
            no_alcanza += 1
    if no_alcanza == len(PERMISOS_CF):
        return False, ("El token es válido pero no encuentro la cuenta "
                       f"{cuenta}. Revise el Account ID."), detalle
    if detalle["faltan"]:
        return False, ("Al token le faltan permisos: " + "; ".join(detalle["faltan"]) +
                       ". Edítelo en My Profile → API Tokens y agréguelos (sobre esta cuenta)."), detalle
    avisos = []
    if detalle["r2"] is False:
        avisos.append(f"R2 no está activado: actívelo en {enlace_r2(cuenta)} (plan gratuito) "
                      "antes de seguir")
    if detalle["zero_trust"] is False:
        avisos.append(f"Zero Trust no está activado: actívelo en {enlace_zero_trust(cuenta)} con el "
                      "plan Free; sin él nadie podrá entrar al sitio")
    if avisos:
        return False, ". ".join(avisos) + ".", detalle
    if sin_respuesta:
        return None, ("Cloudflare no respondió al revisar: " + "; ".join(sin_respuesta) +
                      ". No se pudieron comprobar esos permisos."), detalle
    return True, "El token de Cloudflare sirve y tiene los permisos que hacen falta.", detalle


# ---------------------------------------------------------------- Google Cloud


def probar_gcloud_sesion(ej: Ejecutor) -> tuple[bool | None, str]:
    r = ej.correr(["gcloud", "auth", "list", "--filter=status:ACTIVE", "--format=value(account)"],
                  lectura=True, puede_fallar=True, simulado="profesor@ejemplo.cl")
    cuenta = r.salida.strip().splitlines()[0] if r.ok and r.salida.strip() else ""
    if not cuenta:
        return False, ("gcloud no tiene una sesión iniciada. En Cloud Shell viene iniciada; "
                       "si no, corra: gcloud auth login")
    return True, cuenta


def probar_proyecto(proyecto: str, ej: Ejecutor) -> tuple[bool | None, str]:
    """El proyecto existe, se puede usar y tiene la facturación activada."""
    r = ej.correr(["gcloud", "projects", "describe", proyecto, "--format=value(projectNumber)"],
                  lectura=True, puede_fallar=True, simulado="000000000000")
    if not r.ok or not r.salida.strip():
        return False, (f"No encuentro el proyecto {proyecto}, o su cuenta no tiene acceso. Revise "
                       "el id en console.cloud.google.com (arriba, al lado del logo).")
    r = ej.correr(["gcloud", "billing", "projects", "describe", proyecto,
                   "--format=value(billingEnabled)"], lectura=True, puede_fallar=True,
                  simulado="True")
    if r.ok and r.salida.strip() == "True":
        return True, f"El proyecto {proyecto} existe y tiene la facturación activada."
    if r.ok:
        return False, (f"El proyecto {proyecto} no tiene la facturación activada. Actívela en "
                       f"console.cloud.google.com/billing/linkedaccount?project={proyecto}.")
    return None, ("No se pudo revisar la facturación del proyecto "
                  f"({(r.error or r.salida).strip()[:200]}).")
