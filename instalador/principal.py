"""
Los seis comandos de instalar.py: instalar, actualizar, estado, credenciales, acceso y
cuestionario.

El orden de `instalar` sale de qué necesita cada pieza:
  1. las preguntas: el cuestionario de qué quiere hacer el profesor
     (instalador/cuestionario.py) y los datos de cada cuenta, cada uno
     comprobado apenas se responde;
  2. Cloudflare: el subdominio (que da la dirección del sitio), la base y el
     bucket, y las migraciones;
  3. el motor en Google Cloud, que necesita la dirección del sitio;
  4. Access, y recién ahí se publica el sitio, que necesita la dirección del
     motor y los datos de Access;
  5. la plantilla de semestre, por la API del sitio ya publicado.
Cada paso revisa lo que ya existe: si algo falla a mitad, se corrige y se corre
de nuevo el mismo comando.
"""

from __future__ import annotations

import argparse
import imaplib
import json
import os
import re
import secrets
import smtplib
import subprocess
import sys
import textwrap
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from modulos import manual as _manual
from modulos.semestre.gestion import firma_por_defecto

from . import cloudflare as cfl
from . import config_nube, cuestionario, gcp, validar
from .desmontar import desmontar
from .cloudflare import Cloudflare
from .comun import ANCHO, RAIZ, WEB, Ejecutor, Entorno, Falla, Preguntador, paso

DEFECTO_REGION = "us-central1"


@dataclass
class Contexto:
    ej: Ejecutor
    env: Entorno
    preg: Preguntador
    escribir: object = print
    smtp: object = smtplib.SMTP
    imap: object = imaplib.IMAP4_SSL
    esperar: object = time.sleep
    # Lo que se fue sabiendo en esta corrida (no siempre va al .env).
    datos: dict = field(default_factory=dict)
    # Lo que cambia cuando corre desde el enlace de instalación (instalador/enlace/):
    # `enlace` cambia lo que se dice de la terminal y del .env; `cuenta_google` es
    # la cuenta del permiso de una hora con que entró la persona (gcloud no tiene
    # sesión propia), y `entregar(nombre, contenido)` le pasa un archivo a la
    # página en vez de escribirlo al lado del .env.
    enlace: bool = False
    cuenta_google: str = ""
    entregar: object = None
    # La versión del código con que corre (el commit). El enlace la sabe por
    # ENLACE_VERSION; en la terminal sale de git (version_actual).
    version: str = ""


# La clave de «¿Sigo de todos modos?» para el enlace de instalación.
SEGUIR = "seguir_sin_comprobar"


# ---------------------------------------------------------------- preguntas


def _valor(ctx: Contexto, clave: str, texto: str, *, secreto: bool = False, defecto: str = "",
           revisar=None, normalizar=None, de_nuevo: bool = False) -> str:
    """El valor de `clave`: el del .env si ya está y es válido, o se pregunta.

    `revisar` devuelve un mensaje de error o None. Con `de_nuevo`, se pregunta
    aunque haya valor, ofreciendo el actual (Enter lo deja igual).
    """
    actual = ctx.env.get(clave)
    if actual and not de_nuevo:
        error = revisar(actual) if revisar else None
        if not error:
            ctx.escribir(f"  {texto}: {'(ya guardada)' if secreto else actual}")
            return actual
        ctx.escribir(f"  ✗ {clave} en el .env no sirve: {error}")
    if de_nuevo and actual:
        texto += " (Enter para dejarla igual)" if secreto else ""
        defecto = actual
    while True:
        v = ctx.preg.pedir(texto, defecto=defecto, secreto=secreto, clave=clave)
        v = normalizar(v) if normalizar else v.strip()
        error = revisar(v) if revisar else None
        if not error:
            ctx.env.set(clave, v)
            return v
        ctx.escribir(f"  ✗ {error}")


def _comprobar(ctx: Contexto, que: str, preguntar, probar) -> tuple:
    """Pregunta y comprueba en vuelta hasta que sirva.

    `preguntar(de_nuevo)` devuelve los valores; `probar(*valores)` devuelve
    (ok, mensaje). Si no se pudo comprobar (ok None), se ofrece seguir igual.
    """
    de_nuevo = False
    while True:
        valores = preguntar(de_nuevo)
        if ctx.ej.simular:
            ctx.escribir(f"  [simular] no compruebo {que}")
            return valores
        ok, mensaje = probar(*valores)
        if ok:
            ctx.escribir(f"  ✓ {mensaje}")
            return valores
        ctx.escribir(f"  ✗ {mensaje}")
        if ok is None and ctx.preg.si_no("No se pudo comprobar. ¿Continuar de todos modos?", clave=SEGUIR):
            return valores
        de_nuevo = True


def preguntar_curso(ctx: Contexto) -> None:
    paso("El curso", ctx.escribir)
    ctx.datos["curso"] = _valor(ctx, "CURSO", "Código del curso, como lo verán los alumnos (ej. IN3401)",
                                revisar=validar.error_codigo, normalizar=lambda v: v.strip().upper())
    ctx.datos["nombre"] = _valor(ctx, "NOMBRE_CURSO", "Nombre del curso (ej. Economía de la Empresa)",
                                 revisar=validar.error_nombre)
    # Los correos los manda el sistema: por defecto firma el equipo, no una persona.
    ctx.datos["firma"] = _valor(ctx, "FIRMA", "Firma de los correos automáticos",
                                defecto=firma_por_defecto(ctx.datos["curso"]), revisar=validar.error_nombre)


def preguntar_cuestionario(ctx: Contexto, de_nuevo: bool = False) -> cuestionario.Perfil:
    paso("Qué quiere hacer con la plataforma", ctx.escribir)
    return cuestionario.preguntar(ctx.preg, ctx.env, ctx.escribir, de_nuevo=de_nuevo,
                                  como_cambiar="" if ctx.enlace else "python instalar.py cuestionario")


def preguntar_correo(ctx: Contexto, de_nuevo: bool = False) -> None:
    paso("El correo del curso (envía las preguntas y recibe las respuestas)", ctx.escribir)

    if de_nuevo or not ctx.env.get("CORREO_APP_PASSWORD"):
        ctx.escribir("  La contraseña de aplicación se crea en https://myaccount.google.com/apppasswords")
        ctx.escribir("  con la sesión del correo del curso (pide la verificación en dos pasos activada).")
        ctx.escribir(f"  Póngale de nombre «Curso {ctx.env.get('CURSO').upper()}» y copie las 16 letras.")

    def preguntar(otra_vez):
        correo = _valor(ctx, "CORREO_REMITENTE", "Correo del curso (Gmail o Google Workspace)",
                        revisar=validar.error_correo, normalizar=lambda v: v.strip().lower(),
                        de_nuevo=otra_vez or de_nuevo)
        clave = _valor(ctx, "CORREO_APP_PASSWORD",
                       "Contraseña de aplicación de ese correo (las 16 letras; los espacios no importan)",
                       secreto=True, normalizar=lambda v: v.replace(" ", "").strip(),
                       de_nuevo=otra_vez or de_nuevo)
        return correo, clave

    _comprobar(ctx, "el correo", preguntar,
               lambda c, k: validar.probar_correo(c, k, smtp=ctx.smtp, imap=ctx.imap))


def preguntar_openai(ctx: Contexto, de_nuevo: bool = False) -> None:
    paso("OpenAI (corrige las respuestas)", ctx.escribir)
    if de_nuevo or not ctx.env.get("OPENAI_API_KEY"):
        ctx.escribir("  La clave se crea en https://platform.openai.com/api-keys («Create new secret key»).")
        ctx.escribir("  La cuenta necesita saldo: https://platform.openai.com/settings/organization/billing")

    def preguntar(otra_vez):
        return (_valor(ctx, "OPENAI_API_KEY", "Clave de la API de OpenAI (sk-...)", secreto=True,
                       de_nuevo=otra_vez or de_nuevo),)

    _comprobar(ctx, "la clave de OpenAI", preguntar, lambda k: validar.probar_openai(k, ctx.ej))


def preguntar_cloudflare(ctx: Contexto, de_nuevo: bool = False, cuenta_fija: bool = False) -> None:
    """El token de Cloudflare, comprobado. Con `cuenta_fija` (el mantenimiento de
    un curso que ya existe) la cuenta es la del curso: un token de otra cuenta
    se rechaza en vez de cambiarla."""
    paso("Cloudflare (el sitio, la base de datos y quién entra)", ctx.escribir)
    enlace = de_nuevo or not ctx.env.get("CLOUDFLARE_API_TOKEN")
    otra_vez = False
    while True:
        if enlace:
            ctx.escribir("  Abra este enlace con la sesión de Cloudflare del curso iniciada. Es el")
            ctx.escribir("  formulario del token con los permisos ya marcados:")
            ctx.escribir(f"  {validar.enlace_token_cf(ctx.env.get('CURSO') or 'curso')}")
            ctx.escribir("  Baje hasta el final, haga clic en «Continue to summary», luego en")
            ctx.escribir("  «Create Token», y copie el token (Cloudflare lo muestra una sola vez).")
            enlace = False
        token = _valor(ctx, "CLOUDFLARE_API_TOKEN", "Token de la API de Cloudflare", secreto=True,
                       de_nuevo=otra_vez or de_nuevo)
        if not ctx.ej.simular:
            # Antes de buscar la cuenta: con un token mal copiado, la lista de
            # cuentas falla y se terminaría preguntando el Account ID.
            activo, motivo = validar.verificar_token_cf(token, ctx.env.get("CLOUDFLARE_ACCOUNT_ID"), ctx.ej)
            if activo is False:
                ctx.escribir(f"  ✗ {motivo}")
                otra_vez = enlace = True
                continue
        cuenta = elegir_cuenta_cf(ctx, token, de_nuevo=(otra_vez or de_nuevo) and not cuenta_fija)
        de_nuevo = False
        if ctx.ej.simular:
            ctx.escribir("  [simular] no compruebo el token de Cloudflare")
            return
        ok, mensaje, detalle = validar.probar_cloudflare(token, cuenta, ctx.ej)
        if ok is False and not detalle["faltan"] and False in (detalle["r2"], detalle["zero_trust"]):
            # El token sirve; falta activar algo en la cuenta. Se vuelve a
            # revisar con los mismos datos, sin preguntarlos de nuevo.
            activar_en_cloudflare(ctx, token, cuenta, detalle)
            otra_vez = False
            continue
        if ok:
            ctx.escribir(f"  ✓ {mensaje}")
            return
        if cuenta_fija and "no encuentro la cuenta" in mensaje:
            mensaje = (f"El token no alcanza la cuenta de Cloudflare del curso ({cuenta}). Créelo con la "
                       "sesión de esa cuenta.")
        ctx.escribir(f"  ✗ {mensaje}")
        if ok is None and ctx.preg.si_no("No se pudo comprobar. ¿Continuar de todos modos?", clave=SEGUIR):
            return
        otra_vez = True
        enlace = bool(detalle["faltan"])  # un token nuevo desde el enlace trae los cinco


def elegir_cuenta_cf(ctx: Contexto, token: str, de_nuevo: bool = False) -> str:
    """La cuenta de Cloudflare: la que alcanza el token si es una sola; si son
    varias, se elige de una lista; y si la API no responde, se pregunta."""
    actual = ctx.env.get("CLOUDFLARE_ACCOUNT_ID")
    if actual and not de_nuevo and not validar.error_cuenta_cf(actual):
        return actual
    cuentas = validar.cuentas_cf(token, ctx.ej)
    if cuentas and len(cuentas) == 1:
        elegida = cuentas[0]
    elif cuentas:
        ctx.escribir("  El token alcanza a varias cuentas de Cloudflare:")
        for i, c in enumerate(cuentas, 1):
            ctx.escribir(f"    {i}. {c['name']} ({c['id']})")
        while True:
            r = ctx.preg.pedir("¿Cuál es la del curso? (el número)", clave="CLOUDFLARE_CUENTA",
                               opciones=[(str(i), f"{c['name']} ({c['id']})")
                                         for i, c in enumerate(cuentas, 1)]).strip()
            if r.isdigit() and 1 <= int(r) <= len(cuentas):
                elegida = cuentas[int(r) - 1]
                break
            ctx.escribir(f"  ✗ Un número del 1 al {len(cuentas)}.")
    else:
        if not (actual and not validar.error_cuenta_cf(actual)):
            ctx.escribir("  No se pudo leer la cuenta con el token. El Account ID son las 32 letras y números")
            ctx.escribir("  que siguen a dash.cloudflare.com/ en la barra de direcciones del panel.")
        return _valor(ctx, "CLOUDFLARE_ACCOUNT_ID", "Account ID de Cloudflare",
                      revisar=validar.error_cuenta_cf, normalizar=lambda v: v.strip().lower(),
                      de_nuevo=de_nuevo)
    ctx.env.set("CLOUDFLARE_ACCOUNT_ID", elegida["id"])
    ctx.escribir(f"  ✓ cuenta de Cloudflare: {elegida['name']} ({elegida['id']})")
    return elegida["id"]


def activar_en_cloudflare(ctx: Contexto, token: str, cuenta: str, detalle: dict) -> None:
    """Zero Trust se activa por la API si se puede. R2 no tiene API para
    activarse (pide aceptar condiciones y un medio de pago): se da el enlace."""
    if detalle["zero_trust"] is False:
        dominio, motivo = Cloudflare(ctx.ej, token, cuenta).crear_zero_trust(ctx.env.get("CURSO"))
        if dominio:
            ctx.escribir(f"  + Zero Trust activado: el equipo inicia sesión en {dominio}")
        else:
            ctx.escribir(f"  ✗ No se pudo activar Zero Trust desde aquí ({motivo}).")
            ctx.escribir(f"    Actívelo en {validar.enlace_zero_trust(cuenta)}: elija un nombre de equipo")
            ctx.escribir("    y el plan Free. Cloudflare puede pedir una tarjeta aunque no cobre.")
            ctx.preg.esperar("Presione Enter cuando esté activado", clave="ZERO_TRUST")
    if detalle["r2"] is False:
        ctx.escribir("  Falta activar R2, donde quedan los archivos de cada semestre. Actívelo")
        ctx.escribir(f"  con el plan gratuito en {validar.enlace_r2(cuenta)}")
        ctx.escribir("  Cloudflare puede pedir una tarjeta aunque no cobre. No cree ningún bucket.")
        ctx.preg.esperar("Presione Enter cuando esté activado", clave="R2")


def preguntar_google(ctx: Contexto) -> None:
    paso("Google Cloud (el motor)", ctx.escribir)
    if ctx.cuenta_google:
        # Desde el enlace gcloud no tiene sesión: usa el permiso de una hora de la página.
        ctx.escribir(f"  ✓ Google Cloud con el permiso de {ctx.cuenta_google}")
    elif not ctx.ej.simular:
        ok, mensaje = validar.probar_gcloud_sesion(ctx.ej)
        if not ok:
            raise Falla(mensaje)
        ctx.escribir(f"  ✓ gcloud con la sesión de {mensaje}")

    proyecto = elegir_proyecto(ctx)
    activar_facturacion(ctx, proyecto)
    if not ctx.env.get("GCP_PRESUPUESTO"):
        ok, detalle = gcp.crear_presupuesto(ctx.ej, proyecto, ctx.env.get("CURSO"))
        if ok:
            ctx.env.set("GCP_PRESUPUESTO", "si")
            ctx.escribir(f"  + alerta de presupuesto {detalle}: avisa por correo, no corta el gasto")
        else:
            ctx.escribir(f"  ✗ No se pudo crear la alerta de presupuesto ({detalle}).")
            ctx.escribir("    No es obligatoria. Si la quiere, créela en "
                         "https://console.cloud.google.com/billing/budgets")
    if validar.error_region(ctx.env.get("GCP_REGION") or ""):
        ctx.env.set("GCP_REGION", DEFECTO_REGION)
    if ctx.enlace:
        ctx.escribir(f"  Región: {ctx.env.get('GCP_REGION')} (entra en la capa gratuita)")
    else:
        ctx.escribir(f"  Región: {ctx.env.get('GCP_REGION')} (entra en la capa gratuita; para usar otra, "
                     "cambie GCP_REGION en el .env antes de instalar)")


def elegir_proyecto(ctx: Contexto) -> str:
    """El proyecto del motor: el que ya está en el .env, uno que la persona creó,
    o uno nuevo que crea el instalador (lo que pasa si solo presiona Enter)."""
    c = ctx.env.get("CURSO").lower()
    proyecto = ctx.env.get("GCP_PROYECTO")
    if proyecto and not validar.error_proyecto(proyecto):
        ctx.escribir(f"  Id del proyecto de Google Cloud: {proyecto}")
    else:
        proyecto = ""
        if ctx.enlace:
            ctx.escribir("  El motor va en un proyecto de Google Cloud solo para este curso.")
        else:
            ctx.escribir("  El motor va en un proyecto de Google Cloud solo para este curso. Si ya")
            ctx.escribir("  creó uno, escriba su id; si no, presione Enter y la instalación lo crea.")
    sugerido = f"{c}-cursos"
    while True:
        if not proyecto:
            proyecto = ctx.preg.pedir("Id del proyecto de Google Cloud", defecto=sugerido,
                                      clave="GCP_PROYECTO").strip().lower()
            error = validar.error_proyecto(proyecto)
            if error:
                ctx.escribir(f"  ✗ {error}")
                proyecto = ""
                continue
        if gcp.proyecto_existe(ctx.ej, proyecto):
            ctx.escribir(f"  ✓ el proyecto {proyecto} existe")
            break
        ok, motivo = gcp.crear_proyecto(ctx.ej, proyecto, f"{c.upper()} cursos")
        if ok:
            ctx.escribir(f"  + proyecto {proyecto}")
            break
        # El id es único entre todos los proyectos de Google: puede ser de otra persona.
        ctx.escribir(f"  ✗ Google no creó el proyecto {proyecto} ({motivo or 'sin detalle'}).")
        sugerido = f"{c[:15]}-cursos-{secrets.token_hex(2)}"  # el id admite 30 caracteres
        proyecto = ""
    ctx.env.set("GCP_PROYECTO", proyecto)
    return proyecto


def activar_facturacion(ctx: Contexto, proyecto: str) -> None:
    """Vincula el proyecto a la cuenta de facturación. Crear esa cuenta (con la
    tarjeta) es lo único que queda para el navegador."""
    while not gcp.facturacion_activa(ctx.ej, proyecto):
        cuentas, error = gcp.cuentas_facturacion(ctx.ej)
        if cuentas is None:
            # Que gcloud falle no quiere decir que no haya cuentas: no se manda a crear otra.
            ctx.escribir(f"  ✗ No se pudieron listar las cuentas de facturación ({error or 'sin detalle'}).")
            ctx.escribir("    Su id está en console.cloud.google.com/billing (tiene la forma XXXXXX-XXXXXX-XXXXXX).")
            r = ctx.preg.pedir("Id de la cuenta de facturación (Enter para volver a intentar)",
                               clave="GCP_FACTURACION").strip().upper()
            if not r:
                continue
            if not gcp.ID_FACTURACION.match(r):
                ctx.escribir("  ✗ El id tiene tres grupos de 6 letras o números separados por guiones.")
                continue
            cuentas = [(r, "")]
        if not cuentas:
            ctx.escribir("  Google Cloud pide una cuenta de facturación con tarjeta, aunque el uso de un")
            ctx.escribir("  curso quede dentro de la capa gratuita. Créela con la cuenta del curso en")
            ctx.escribir(f"  {gcp.ENLACE_CREAR_FACTURACION}")
            ctx.preg.esperar("Presione Enter cuando esté creada", clave="GCP_FACTURACION")
            continue
        if len(cuentas) == 1:
            cuenta, nombre = cuentas[0]
        else:
            ctx.escribir("  Hay varias cuentas de facturación:")
            for i, (cid, cnombre) in enumerate(cuentas, 1):
                ctx.escribir(f"    {i}. {cnombre} ({cid})")
            r = ctx.preg.pedir("¿Con cuál se paga este curso? (el número)", clave="GCP_FACTURACION",
                               opciones=[(str(i), f"{cnombre} ({cid})")
                                         for i, (cid, cnombre) in enumerate(cuentas, 1)]).strip()
            if not (r.isdigit() and 1 <= int(r) <= len(cuentas)):
                ctx.escribir(f"  ✗ Un número del 1 al {len(cuentas)}.")
                continue
            cuenta, nombre = cuentas[int(r) - 1]
        ok, motivo = gcp.vincular_facturacion(ctx.ej, proyecto, cuenta)
        if ok:
            ctx.escribir(f"  + facturación: {proyecto} quedó con la cuenta «{nombre or cuenta}»")
            if not ctx.ej.simular and not gcp.facturacion_activa(ctx.ej, proyecto):
                # Sin esta salida, una consulta que falla volvería a vincular sin fin.
                ctx.escribir("  No se pudo confirmar que la facturación quedó activa; la instalación continúa. Si el motor")
                ctx.escribir("  no se puede construir, revísela en console.cloud.google.com/billing.")
            return
        ctx.escribir(f"  ✗ No se pudo vincular la facturación ({motivo or 'sin detalle'}). Vincúlela en")
        ctx.escribir(f"    https://console.cloud.google.com/billing/linkedaccount?project={proyecto}")
        ctx.preg.esperar("Presione Enter cuando esté vinculada", clave="GCP_FACTURACION")
    ctx.escribir(f"  ✓ {proyecto} tiene la facturación activada")


def preguntar_equipo(ctx: Contexto) -> list[str]:
    paso("Quién puede entrar al sitio", ctx.escribir)
    ctx.escribir("  Entran con un código que les llega al correo. Todos tienen el mismo acceso,")
    ctx.escribir("  que incluye enviar correos a los alumnos.")
    texto = _valor(ctx, "ACCESO_CORREOS", "Correos del equipo docente, separados por coma",
                   revisar=lambda v: validar.lista_correos(v)[1],
                   normalizar=lambda v: ",".join(validar.lista_correos(v)[0]) or v)
    return validar.lista_correos(texto)[0]


def pedir_equipo_nuevo(ctx: Contexto) -> list[str]:
    """La lista nueva de correos, con la actual como valor por defecto. No la
    guarda: el .env cambia recién cuando Access quedó con ella."""
    actual = ",".join(validar.lista_correos(ctx.env.get("ACCESO_CORREOS"))[0])
    if actual:
        ctx.escribir(f"  Hoy entran: {actual.replace(',', ', ')}")
    ctx.escribir("  La lista nueva reemplaza a la actual: quien no esté en ella deja de entrar.")
    while True:
        texto = ctx.preg.pedir("Correos del equipo docente, separados por coma", defecto=actual,
                               clave="ACCESO_CORREOS")
        correos, error = validar.lista_correos(texto)
        if not error:
            return correos
        ctx.escribir(f"  ✗ {error}")


def tokens_internos(ctx: Contexto) -> None:
    """Los dos tokens entre el sitio y el motor. Se crean una vez y los dos los
    leen del .env: el motor desde Secret Manager, el sitio como secretos."""
    for clave in ("WEB_TOKEN", "TOKEN_WEB"):
        if not ctx.env.get(clave):
            ctx.env.set(clave, secrets.token_urlsafe(32))


# ---------------------------------------------------------------- programas


def revisar_programas(ctx: Contexto, git: bool = False) -> None:
    paso("Revisando los programas", ctx.escribir)
    r = ctx.ej.correr(["node", "--version"], lectura=True, puede_fallar=True, simulado="v22.0.0")
    if _version_mayor(r.salida if r.ok else "") < 22:
        antes = r.salida.strip() if r.ok else "sin Node"
        ctx.escribir(f"  Node.js {antes}: wrangler pide 22 o más. Lo instalo con nvm (un minuto)...")
        r = instalar_node_22(ctx)
        if _version_mayor(r.salida if r.ok else "") < 22:
            raise Falla("No se pudo instalar Node.js 22. En Cloud Shell: nvm install 22 && nvm use 22, "
                        "y corra de nuevo.")
        ctx.escribir(f"  + Node {r.salida.strip()}, instalado con nvm")
    for programa in (["npx", "--version"], ["gcloud", "--version"]) + ((["git", "--version"],) if git else ()):
        if not ctx.ej.correr(programa, lectura=True, puede_fallar=True, simulado="ok").ok:
            raise Falla(f"Falta {programa[0]}. Cloud Shell lo trae; si corre en otro equipo, instálelo.")
    ctx.escribir(f"  ✓ Python {sys.version.split()[0]}, Node {r.salida.strip()}, npx y gcloud")


def _version_mayor(texto: str) -> int:
    try:
        return int(texto.strip().lstrip("v").split(".")[0])
    except ValueError:
        return 0


def instalar_node_22(ctx: Contexto):
    """Instala Node 22 con nvm, que Cloud Shell trae, y lo pone primero en el PATH
    de este proceso: así npx y wrangler lo usan sin abrir otra terminal. Devuelve
    el resultado de `node --version` ya con ese PATH."""
    carpetas = [os.environ.get("NVM_DIR", ""), str(Path.home() / ".nvm"), "/usr/local/nvm"]
    nvm = next((d for d in carpetas if d and (Path(d) / "nvm.sh").exists()), None)
    if not nvm or ctx.ej.simular:
        return ctx.ej.correr(["node", "--version"], lectura=True, puede_fallar=True, simulado="v22.0.0")
    r = ctx.ej.correr(["bash", "-c", f'. "{nvm}/nvm.sh" && nvm install 22 >&2 '
                                     "&& nvm alias default 22 >&2 && nvm which 22"], puede_fallar=True)
    ruta = r.salida.strip().splitlines()[-1] if r.ok and r.salida.strip() else ""
    if ruta:
        os.environ["PATH"] = str(Path(ruta).parent) + os.pathsep + os.environ.get("PATH", "")
    return ctx.ej.correr(["node", "--version"], lectura=True, puede_fallar=True)


def dependencias_web(ctx: Contexto, siempre: bool = False) -> None:
    if siempre or not (WEB / "node_modules" / ".bin").exists():
        paso("Instalando las dependencias del sitio (npm ci)", ctx.escribir)
        ctx.ej.correr(["npm", "ci", "--no-audit", "--no-fund"], cwd=WEB, mostrar=True)


# ---------------------------------------------------------------- piezas


def _cf(ctx: Contexto) -> Cloudflare:
    return Cloudflare(ctx.ej, ctx.env.get("CLOUDFLARE_API_TOKEN"), ctx.env.get("CLOUDFLARE_ACCOUNT_ID"))


def _valores_wrangler(ctx: Contexto) -> dict[str, str]:
    c = ctx.env.get("CURSO").lower()
    return {
        "name": c, "database_name": c, "database_id": ctx.env.get("CLOUDFLARE_D1_ID"),
        "bucket_name": f"{c}-semestres", "CURSO": ctx.env.get("CURSO").upper(),
        "ACCESO_EQUIPO": ctx.env.get("ACCESO_EQUIPO"), "ACCESO_AUD": ctx.env.get("ACCESO_AUD"),
        "MOTOR_URL": ctx.env.get("MOTOR_URL"),
    }


def _config(ctx: Contexto) -> Path:
    """web/wrangler.<curso>.toml al día con el .env. Lo que el archivo tenía y el
    .env no (el id de la base, los datos de Access) vuelve al .env."""
    config, conservados = cfl.escribir_config(ctx.ej, ctx.env.get("CURSO"), _valores_wrangler(ctx))
    for clave, valor in conservados.items():
        ctx.env.set(clave, valor)
        ctx.escribir(f"  ✓ {clave} recuperado de web/{config.name}")
    return config


def _motor(ctx: Contexto) -> gcp.Motor:
    return gcp.Motor(ctx.env.get("CURSO"), ctx.env.get("GCP_PROYECTO"), ctx.env.get("GCP_REGION"),
                     ctx.env.get("WEB_URL"))


def preparar_cloudflare(ctx: Contexto, cf: Cloudflare) -> None:
    """El subdominio de workers.dev, la base D1 y el bucket R2, si faltan."""
    c = ctx.env.get("CURSO").lower()
    paso("Cloudflare: dirección del sitio, base de datos y archivos", ctx.escribir)
    sub = cf.subdominio()
    if not sub:
        # La cuenta es del curso: el subdominio sale del código, sin preguntar.
        # Solo si Cloudflare lo rechaza (es único entre todas las cuentas) se pide otro.
        ok, detalle = cf.registrar_subdominio(f"{c}-cursos")
        if ok:
            sub = f"{c}-cursos"
        else:
            ctx.escribir(f"  ✗ Cloudflare no aceptó el subdominio {c}-cursos ({detalle}). Es parte")
            ctx.escribir(f"  de la dirección del sitio: https://{c}.<subdominio>.workers.dev")
    while not sub:
        pedido = ctx.preg.pedir("Subdominio (minúsculas, números y guiones)",
                                defecto=f"{c}-cursos-{secrets.token_hex(2)}",
                                clave="CLOUDFLARE_SUBDOMINIO").strip().lower()
        if not validar.SUBDOMINIO.match(pedido):
            ctx.escribir("  ✗ Solo minúsculas, números y guiones.")
            continue
        ok, detalle = cf.registrar_subdominio(pedido)
        if ok:
            sub = pedido
            break
        ctx.escribir(f"  ✗ Cloudflare no lo aceptó ({detalle}). Pruebe con otro.")
    web_url = f"https://{c}.{sub}.workers.dev"
    ctx.env.set("WEB_URL", web_url)
    ctx.escribir(f"  ✓ el sitio quedará en {web_url}")

    base = cf.id_d1(c)
    if base:
        ctx.escribir(f"  ✓ base D1 {c} ya existe")
    else:
        base = cf.crear_d1(c)
        ctx.escribir(f"  + base D1 {c}")
    ctx.env.set("CLOUDFLARE_D1_ID", base)

    if cf.bucket_existe(f"{c}-semestres"):
        ctx.escribir(f"  ✓ bucket {c}-semestres ya existe")
    else:
        cf.crear_bucket(f"{c}-semestres")
        ctx.escribir(f"  + bucket {c}-semestres")


def migrar_base(ctx: Contexto, cf: Cloudflare) -> None:
    paso("Base de datos: migraciones pendientes", ctx.escribir)
    config = _config(ctx)
    cf.aplicar_migraciones(config)


def aplicar_parametros(ctx: Contexto, cf: Cloudflare, perfil: cuestionario.Perfil,
                       reemplazar: bool = False) -> None:
    """Los parámetros del sitio que salen del cuestionario.

    Al instalar no pisan lo que el profesor ya cambió en la página (INSERT OR
    IGNORE): correr de nuevo el instalador no le devuelve, por ejemplo, la
    tutoría que apagó. Con `reemplazar` (el comando cuestionario), sí. Sin
    respuesta que diga otra cosa, la tutoría diaria queda apagada: manda
    correos reales.

    Al instalar va además NOMBRE_REMITENTE, «Coordinación <código>», que no
    es una respuesta del cuestionario y por eso no se reemplaza nunca.
    """
    valores = perfil.parametros()
    remitente = remitente_por_defecto(ctx.env.get("CURSO"))
    if remitente and not reemplazar:
        # No sale del cuestionario: se propone al instalar y el comando
        # cuestionario no lo toca, así no pisa el que se puso en la página.
        valores["NOMBRE_REMITENTE"] = remitente
    ahora = datetime.now(timezone.utc).isoformat()
    filas = ", ".join("(?, ?, ?, 'instalador')" for _ in valores)
    sql = (f"INSERT {'' if reemplazar else 'OR IGNORE '}INTO parametros "
           f"(clave, valor, actualizado, por) VALUES {filas}")
    if reemplazar:
        sql += (" ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor, "
                "actualizado = excluded.actualizado, por = excluded.por")
    cf.consulta_d1(ctx.env.get("CLOUDFLARE_D1_ID"), sql,
                   [x for clave, valor in valores.items() for x in (clave, valor, ahora)])
    for clave, valor in valores.items():
        ctx.escribir(f"  ✓ {_parametro_en_palabras(clave, valor)}")
    if not reemplazar:
        ctx.escribir(f"  (si ya los había cambiado en {validar.PARAMETROS}, quedan como los dejó)")


def remitente_por_defecto(curso: str | None) -> str:
    """«Coordinación IN3401»: como se ven en la bandeja los correos automáticos,
    igual que los que el equipo escribe a mano. Sin código del curso, nada."""
    curso = (curso or "").strip().upper()
    return f"Coordinación {curso}" if curso else ""


def _parametro_en_palabras(clave: str, valor: str) -> str:
    si = valor == "true"
    if clave == "MODULOS":
        nombres = [cuestionario.MODULOS[m] for m in valor.split(",") if m in cuestionario.MODULOS]
        if len(nombres) == len(cuestionario.MODULOS):
            return "el sitio muestra todo"
        return f"el sitio muestra: {', '.join(nombres)} (lo demás se activa en {validar.PARAMETROS})"
    if clave == "NOMBRE_REMITENTE":
        return f"los correos automáticos llegan a nombre de «{valor}»"
    if clave == "TUTORIA_AUTOMATICA":
        return ("tutoría automática activada" if si else
                f"tutoría automática desactivada (se activa en {validar.PARAMETROS})")
    if clave == "TUTORIA_HORA":
        return f"la tutoría responde cada día a las {valor} (hora de Chile)"
    if clave == "GRUPO_CONTROL_TRATAMIENTO":
        return ("los alumnos se reparten al azar en los grupos del semestre" if si
                else "un solo grupo: todos reciben la misma pregunta")
    if clave == "NOTA_MIN":
        return f"nota mínima de Tareas: {valor}"
    if clave == "NOTA_MAX":
        return f"nota máxima de Tareas: {valor}"
    return f"{clave} = {valor}"


def desplegar_motor(ctx: Contexto) -> str:
    valores = ctx.env.valores()
    url = gcp.desplegar_motor(ctx.ej, _motor(ctx), valores, escribir=ctx.escribir, esperar=ctx.esperar)
    ctx.env.set("MOTOR_URL", url)
    ctx.escribir(f"  ✓ motor en {url}")
    return url


def configurar_access(ctx: Contexto, cf: Cloudflare, correos: list[str]) -> None:
    paso("Cloudflare Access: quién puede entrar", ctx.escribir)
    config = _config(ctx)
    datos = cf.configurar_access(config, correos, ctx.env.get("WEB_URL"))
    if not datos["ACCESO_EQUIPO"] or not datos["ACCESO_AUD"]:
        raise Falla("acceso.mjs terminó sin dejar ACCESO_EQUIPO y ACCESO_AUD.")
    for k, v in datos.items():
        ctx.env.set(k, v)


def publicar_sitio(ctx: Contexto, cf: Cloudflare) -> None:
    paso("Publicando el sitio", ctx.escribir)
    config = _config(ctx)
    cf.publicar(config, {"TOKEN_MOTOR": ctx.env.get("WEB_TOKEN"), "TOKEN_WEB": ctx.env.get("TOKEN_WEB")})


def subir_plantilla(ctx: Contexto, perfil: cuestionario.Perfil | None = None,
                    pisar: bool = False) -> None:
    """La plantilla de semestre, con las respuestas del cuestionario (las del
    .env si no vienen). Con `pisar` reemplaza los archivos del cuestionario
    aunque ya estén; el resto nunca se reemplaza."""
    paso("Plantilla de semestre, con el nombre del curso", ctx.escribir)
    perfil = perfil or cuestionario.Perfil.desde_env(ctx.env)
    valores = {"CURSO": ctx.env.get("CURSO").upper(), "NOMBRE_CURSO": ctx.env.get("NOMBRE_CURSO"),
               "FIRMA": ctx.env.get("FIRMA") or firma_por_defecto(ctx.env.get("CURSO"))}
    r = cfl.subir_plantilla(ctx.ej, ctx.env.get("WEB_URL"), ctx.env.get("WEB_TOKEN"), valores,
                            espera=0 if ctx.ej.simular else 20,
                            reemplazos=perfil.archivos() if perfil else None, pisar=pisar)
    ctx.escribir(f"  ✓ {len(r['nuevos'])} archivos nuevos, {len(r['ya_estaban'])} ya estaban "
                 "(esos no se modifican)")
    if r["reemplazados"]:
        ctx.escribir(f"  ✓ con sus respuestas: {', '.join(r['reemplazados'])} (la versión anterior "
                     "queda en el historial del sitio)")
    if r["fallidos"]:
        raise Falla("No se pudieron subir: " + ", ".join(r["fallidos"]))


# ---------------------------------------------------------------- la configuración en la nube


def version_actual(ctx: Contexto) -> str:
    """El commit con que corre: el del enlace, o el de la carpeta en la terminal."""
    if ctx.version or ctx.enlace or ctx.ej.simular:
        return ctx.version
    r = ctx.ej.correr(["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ, lectura=True, puede_fallar=True)
    return r.salida.strip() if r.ok else ""


def guardar_configuracion(ctx: Contexto, *, al_instalar: bool = False) -> None:
    """Lo que no es clave, en el secreto <curso>-config del proyecto del curso
    (instalador/config_nube.py): con eso el enlace encuentra el curso para
    mantenerlo, y otra carpeta de la terminal rehace el .env. En el enlace, si
    no se puede guardar, es una Falla: la próxima operación leería datos viejos."""
    curso = ctx.env.get("CURSO")
    paso("Guardando la configuración del curso en Google Cloud", ctx.escribir)
    ok, detalle = config_nube.guardar(ctx.ej, ctx.env.valores(), version_actual(ctx))
    if ok:
        ctx.escribir(f"  ✓ {config_nube.nombre(curso)}: {detalle} (sin claves; con esto se mantiene el curso "
                     "desde el enlace)")
        return
    if ctx.enlace and al_instalar:
        raise Falla(f"El curso quedó instalado, pero no se pudo guardar su configuración en Google Cloud ({detalle}). "
                    "Sin ella este enlace no lo encuentra para mantenerlo. Use «Retomar»: pasa de nuevo por cada "
                    "paso sin duplicar nada y lo intenta otra vez.")
    if ctx.enlace:
        raise Falla(f"El cambio quedó hecho, pero no se pudo guardar la configuración del curso en Google Cloud "
                    f"({detalle}). Corra «Actualizar»: la guarda de nuevo con lo que hay ahora.")
    ctx.escribir(f"  ✗ No se pudo guardar ({detalle}). El enlace no encontrará este curso para mantenerlo,")
    ctx.escribir("    o lo verá con datos de antes: corra  python3 instalar.py actualizar  para intentarlo otra vez.")


def traer_configuracion(ctx: Contexto, secretos=()) -> bool:
    """Trae al .env la configuración guardada del curso, sin pisar lo que ya
    tiene, y de Secret Manager las claves del motor nombradas en `secretos`.

    En el enlace, el curso y el proyecto vienen de la página. En la terminal
    se pregunta primero, y después se busca en los proyectos de la sesión de
    gcloud. Devuelve si la trajo."""
    if ctx.ej.simular:
        if not ctx.enlace:
            ctx.escribir("  [simular] el .env no tiene CURSO: aquí se ofrece traer la configuración guardada "
                         "en Google Cloud")
        return False
    if ctx.enlace:
        paso("La configuración del curso, desde Google Cloud", ctx.escribir)
        curso, proyecto = ctx.env.get("CURSO"), ctx.env.get("GCP_PROYECTO")
        elegido = config_nube.leer(ctx.ej, proyecto, curso) if curso and proyecto else None
        if not elegido:
            raise Falla(f"No se encontró la configuración de {curso or 'este curso'} en el proyecto "
                        f"{proyecto or '(sin id)'}. Vuelva a la lista de cursos y búsquelo de nuevo.")
    else:
        paso("El .env no tiene la configuración del curso", ctx.escribir)
        ctx.escribir("  Si el curso se instaló con el enlace o desde otra carpeta, su configuración está")
        ctx.escribir("  guardada en el proyecto de Google Cloud del curso.")
        if not ctx.preg.si_no("¿La traigo de ahí?", defecto=True, clave="TRAER_CONFIGURACION"):
            return False
        ok, mensaje = validar.probar_gcloud_sesion(ctx.ej)
        if not ok:
            raise Falla(mensaje)
        elegido = _elegir_configuracion(ctx)
        if not elegido:
            return False
    for clave, valor in elegido["valores"].items():
        if not ctx.env.get(clave):
            ctx.env.set(clave, valor)
    ctx.escribir(f"  ✓ {elegido['curso']}, del proyecto {elegido['proyecto']}"
                 + (f" (instalado con la versión {elegido['version']})" if elegido["version"] else ""))
    _traer_claves(ctx, secretos)
    return True


def _traer_claves(ctx: Contexto, secretos) -> None:
    """Las claves del motor nombradas en `secretos` que el .env no tiene, desde
    Secret Manager. En la terminal pasa cuando la configuración se trajo antes
    con un comando que no las usaba (`estado` solo trae el token del motor)."""
    curso, proyecto = ctx.env.get("CURSO"), ctx.env.get("GCP_PROYECTO")
    faltan = [k for k in secretos if not ctx.env.get(k)]
    if not faltan or not curso or not proyecto or ctx.ej.simular:
        return
    claves = config_nube.claves_del_motor(ctx.ej, proyecto, curso, faltan)
    for clave, valor in claves.items():
        ctx.env.set(clave, valor)
    if claves:
        ctx.escribir(f"  ✓ de Secret Manager: {', '.join(claves)}")


def _elegir_configuracion(ctx: Contexto) -> dict | None:
    """En la terminal: el curso de la sesión de gcloud (el del .env, si dice
    cuál), o el del proyecto que escriba la persona."""
    curso = ctx.env.get("CURSO").upper()
    try:
        cursos = config_nube.buscar(ctx.ej)["cursos"]
    except Falla as e:
        ctx.escribir(f"  ✗ {e}")
        cursos = []
    while True:
        if curso:
            cursos = [c for c in cursos if c["curso"] == curso]
        if len(cursos) == 1:
            return cursos[0]
        if cursos:
            ctx.escribir("  Encontré estos cursos:")
            for i, c in enumerate(cursos, 1):
                ctx.escribir(f"    {i}. {c['curso']} ({c['valores'].get('NOMBRE_CURSO', '')}), proyecto {c['proyecto']}")
            r = ctx.preg.pedir("¿Cuál? (el número)", clave="CURSO_GUARDADO",
                               opciones=[(str(i), f"{c['curso']}, proyecto {c['proyecto']}")
                                         for i, c in enumerate(cursos, 1)]).strip()
            if r.isdigit() and 1 <= int(r) <= len(cursos):
                return cursos[int(r) - 1]
            ctx.escribir(f"  ✗ Un número del 1 al {len(cursos)}.")
            continue
        ctx.escribir("  No se encontró la configuración en los proyectos de su sesión de gcloud.")
        proyecto = ctx.preg.pedir("Id del proyecto de Google Cloud del curso (escriba «no» para no traerla)",
                                  clave="GCP_PROYECTO").strip().lower()
        if proyecto in ("no", "n"):
            return None
        if validar.error_proyecto(proyecto):
            ctx.escribir(f"  ✗ {validar.error_proyecto(proyecto)}")
            continue
        cursos = config_nube.cursos_del_proyecto(ctx.ej, proyecto)


# Lo que no es clave y todo curso instalado tiene: con esto se sabe dónde está cada pieza.
BASE = ("CURSO", "NOMBRE_CURSO", "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_D1_ID", "WEB_URL", "GCP_PROYECTO",
        "GCP_REGION", "MOTOR_URL", "ACCESO_EQUIPO", "ACCESO_AUD")


def _preparar(ctx: Contexto, claves: tuple[str, ...], *, cloudflare: bool) -> None:
    """Antes de un comando de mantenimiento: lo que falta, desde la configuración
    guardada (en el enlace siempre; en la terminal, si el .env no tiene CURSO);
    que esté todo `claves`; y el token de Cloudflare si el comando lo usa, que
    en el enlace siempre se comprueba (lo pegó recién)."""
    secretos = [k for k in claves if k in gcp.SECRETOS.values()]
    if ctx.enlace or not ctx.env.get("CURSO"):
        traer_configuracion(ctx, secretos)
    else:
        _traer_claves(ctx, secretos)
    _exigir(ctx, tuple(k for k in claves if k != "CLOUDFLARE_API_TOKEN"))
    if cloudflare and (ctx.enlace or not ctx.env.get("CLOUDFLARE_API_TOKEN")):
        preguntar_cloudflare(ctx, cuenta_fija=True)


# ---------------------------------------------------------------- comandos


def instalar(ctx: Contexto, args) -> int:
    ctx.escribir("Instalación del sistema de tests y tareas para un curso nuevo.")
    ctx.escribir("Si algo falla, corríjalo y " + ("use «Retomar»: sigue donde quedó." if ctx.enlace
                                                 else "corra de nuevo: retoma donde quedó."))
    revisar_programas(ctx)
    preguntar_curso(ctx)
    perfil = preguntar_cuestionario(ctx)
    preguntar_correo(ctx)
    preguntar_openai(ctx)
    preguntar_cloudflare(ctx)
    preguntar_google(ctx)
    correos = preguntar_equipo(ctx)
    tokens_internos(ctx)

    dependencias_web(ctx)
    cf = _cf(ctx)
    preparar_cloudflare(ctx, cf)
    migrar_base(ctx, cf)
    paso("Parámetros del sitio, según el cuestionario", ctx.escribir)
    aplicar_parametros(ctx, cf, perfil)
    desplegar_motor(ctx)
    configurar_access(ctx, cf, correos)
    publicar_sitio(ctx, cf)
    subir_plantilla(ctx, perfil)
    guardar_configuracion(ctx, al_instalar=True)

    paso("Listo", ctx.escribir)
    ctx.escribir(f"Sitio:   {ctx.env.get('WEB_URL')}")
    ctx.escribir(f"Motor:   {ctx.env.get('MOTOR_URL')}")
    ctx.escribir(f"Entran:  {', '.join(correos)}")
    guardar_manual(ctx, perfil)
    m = _motor(ctx)
    numero = gcp.numero_proyecto(ctx.ej, m.proyecto)
    gcp.explicar_cuenta_por_defecto(m.proyecto, numero, ctx.escribir,
                                    gcp.roles_que_sobran(ctx.ej, m.proyecto, numero))
    pasos = perfil.guia()
    if not ctx.env.get("GCP_PRESUPUESTO"):
        pasos.append("Crear una alerta de presupuesto en console.cloud.google.com/billing/budgets.")
    mostrar_guia(ctx, pasos)
    return 0


def guardar_manual(ctx: Contexto, perfil: cuestionario.Perfil) -> None:
    """El manual del profesor con lo que eligió (modulos/manual.py), en HTML,
    al lado del .env. El mismo, al día con los módulos, está en <sitio>/ayuda."""
    curso = ctx.env.get("CURSO")
    nombre = f"manual_{(curso or 'curso').lower()}.html"
    web = ctx.env.get("WEB_URL")
    tambien = f" (también en {web.rstrip('/')}/ayuda)" if web else ""
    if ctx.ej.simular:
        ctx.escribir(f"Manual:  [simular] no escribo {nombre}")
        return
    contenido = _manual.exportar(perfil.parametros()["MODULOS"], "html", curso)
    if ctx.entregar:
        # Desde el enlace no hay carpeta: la página ofrece descargarlo.
        ctx.entregar(nombre, contenido)
        ctx.escribir(f"Manual:  {nombre}, para descargar desde esta página{tambien}")
        return
    destino = ctx.env.ruta.parent / nombre
    destino.write_text(contenido, encoding="utf-8")
    ctx.escribir(f"Manual:  {destino}{tambien}")


def mostrar_guia(ctx: Contexto, pasos: list[str]) -> None:
    ctx.escribir("\nLo que sigue, en el sitio:")
    for i, texto in enumerate(pasos, 1):
        for j, linea in enumerate(textwrap.wrap(texto, ANCHO - 6)):
            ctx.escribir(f"  {f'{i}.' if j == 0 else '':<3} {linea}")


def cuestionario_de_nuevo(ctx: Contexto, args) -> int:
    """Responde otra vez el cuestionario y, si el curso ya está instalado, lo aplica."""
    necesarias = (*BASE, "WEB_TOKEN", "CLOUDFLARE_API_TOKEN")
    if ctx.enlace:
        _preparar(ctx, necesarias, cloudflare=True)
    elif not ctx.env.get("CURSO"):
        # Antes de instalar también se puede responder: si no hay configuración
        # guardada, o la persona no la quiere traer, solo se guardan las respuestas.
        traer_configuracion(ctx, ("WEB_TOKEN",))
    perfil = preguntar_cuestionario(ctx, de_nuevo=True)
    if not ctx.enlace:
        if any(not ctx.env.get(k) for k in necesarias if k != "CLOUDFLARE_API_TOKEN"):
            ctx.escribir("\nRespuestas guardadas. Se aplican al instalar: python instalar.py")
            guardar_manual(ctx, perfil)
            return 0
        if not ctx.env.get("CLOUDFLARE_API_TOKEN"):
            preguntar_cloudflare(ctx, cuenta_fija=True)
    paso("Parámetros del sitio, según el cuestionario", ctx.escribir)
    aplicar_parametros(ctx, _cf(ctx), perfil, reemplazar=True)
    subir_plantilla(ctx, perfil, pisar=True)
    ctx.escribir("\nLos semestres nuevos nacen con estas respuestas. Los que ya existen no cambian:")
    ctx.escribir("su escala y su correo se cambian en Configuración › Semestre › Notas y correo, y")
    ctx.escribir("el modo de revisión de cada semana, en Configuración › Tests › Preguntas.")
    guardar_manual(ctx, perfil)
    guardar_configuracion(ctx)
    mostrar_guia(ctx, perfil.guia())
    return 0


def _exigir(ctx: Contexto, claves: tuple[str, ...]) -> None:
    faltan = [k for k in claves if not ctx.env.get(k)]
    if faltan and ctx.enlace:
        raise Falla("A la configuración guardada del curso le falta " + ", ".join(faltan) +
                    ". ¿Se terminó la instalación? Instálelo de nuevo desde este enlace con los mismos datos: "
                    "no duplica lo que ya existe.")
    if faltan:
        raise Falla("Al .env le falta " + ", ".join(faltan) +
                    ". ¿Se terminó la instalación? Corra: python3 instalar.py")


# Cada clave una vez: los tokens internos también están entre los secretos del motor.
INSTALADO = tuple(dict.fromkeys((
    "CURSO", "NOMBRE_CURSO", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID",
    "CLOUDFLARE_D1_ID", "WEB_URL", "WEB_TOKEN", "TOKEN_WEB", "GCP_PROYECTO", "GCP_REGION",
    "MOTOR_URL", "ACCESO_EQUIPO", "ACCESO_AUD", *gcp.SECRETOS.values())))


def actualizar(ctx: Contexto, args) -> int:
    _preparar(ctx, INSTALADO, cloudflare=True)
    if ctx.enlace:
        paso("La versión de este enlace", ctx.escribir)
        ctx.escribir(f"  Se publica el código del enlace{f' ({ctx.version})' if ctx.version else ''}: "
                     "el motor se construye de nuevo con él.")
    if not args.sin_git:
        paso("Trayendo la última versión del código", ctx.escribir)
        cambios = ctx.ej.correr(["git", "status", "--porcelain", "--untracked-files=no"], cwd=RAIZ,
                                lectura=True, simulado="")
        if cambios.salida.strip():
            raise Falla("Hay archivos del repositorio cambiados en este equipo; git no puede "
                        "traer la versión nueva encima:\n" + cambios.salida.rstrip() +
                        "\nSi no los cambió a propósito: git checkout -- . (los descarta)")
        antes = ctx.ej.correr(["git", "rev-parse", "HEAD"], cwd=RAIZ, lectura=True, simulado="a").salida
        ctx.ej.correr(["git", "pull", "--ff-only"], cwd=RAIZ, mostrar=True)
        despues = ctx.ej.correr(["git", "rev-parse", "HEAD"], cwd=RAIZ, lectura=True, simulado="a").salida
        if antes.strip() != despues.strip() and not ctx.ej.simular:
            # El instalador mismo pudo cambiar: el resto lo hace la versión nueva.
            ctx.escribir("  Código nuevo: se continúa con la versión recién descargada.")
            return subprocess.run([sys.executable, str(RAIZ / "instalar.py"), "actualizar",
                                   "--sin-git"]).returncode
    revisar_programas(ctx)
    # En el enlace las dependencias vienen en la imagen, y la carpeta web/ la
    # comparten las instalaciones que corren a la vez: npm ci no se repite.
    dependencias_web(ctx, siempre=not ctx.enlace)
    cf = _cf(ctx)
    migrar_base(ctx, cf)
    url_antes = ctx.env.get("MOTOR_URL")
    desplegar_motor(ctx)
    if ctx.env.get("MOTOR_URL") != url_antes:
        ctx.escribir("  La dirección del motor cambió; el sitio se publica con la nueva.")
    publicar_sitio(ctx, cf)
    subir_plantilla(ctx)
    guardar_configuracion(ctx)
    paso("Listo: sitio y motor con la última versión", ctx.escribir)
    return 0


def respuesta_http(estado_http: int, cuerpo, largo: int = 100) -> str:
    """Lo que `estado` muestra de un pedido: el código HTTP y, si no es 200, un
    extracto del cuerpo (el texto de una página HTML, sin etiquetas ni estilos)
    que diga por qué."""
    if estado_http == 0:
        return f"sin respuesta: {str(cuerpo)[:largo]}"
    if estado_http == 200:
        return "HTTP 200"
    if isinstance(cuerpo, (bytes, bytearray)):
        cuerpo = bytes(cuerpo).decode("utf-8", "replace")
    elif isinstance(cuerpo, (dict, list)):
        cuerpo = json.dumps(cuerpo, ensure_ascii=False)
    texto = re.sub(r"<(style|script)\b.*?</\1\s*>", " ", str(cuerpo or ""), flags=re.S | re.I)
    texto = " ".join(re.sub(r"<[^>]*>", " ", texto).split())
    if len(texto) > largo:
        texto = texto[:largo].rstrip() + "…"
    return f"HTTP {estado_http}: {texto}" if texto else f"HTTP {estado_http}"


def estado(ctx: Contexto, args) -> int:
    """Qué existe y qué falta. Solo consulta: no crea ni cambia nada en la nube.

    En el enlace el token de Cloudflare es opcional: sin él se revisa solo lo
    de Google Cloud y el sitio. Las filas quedan también en ctx.datos["estado"],
    para que la página las muestre."""
    filas: list[tuple[str, bool | None, str]] = []
    marca = lambda ok: "✓" if ok else ("?" if ok is None else "✗")  # noqa: E731
    actualice = "use «Actualizar»" if ctx.enlace else "corra: python3 instalar.py actualizar"

    if ctx.enlace or not ctx.env.get("CURSO"):
        traer_configuracion(ctx, ("WEB_TOKEN",))
    if ctx.enlace:
        # Las claves del motor no se traen para revisar: sus secretos se miran más abajo.
        faltan = [k for k in BASE if not ctx.env.get(k)]
        filas.append(("configuración guardada del curso", not faltan, f"falta {', '.join(faltan)}" if faltan else ""))
    else:
        faltan = [k for k in INSTALADO if not ctx.env.get(k)]
        filas.append((".env completo", not faltan, ", ".join(faltan) and f"falta {', '.join(faltan)}"))
    c = ctx.env.get("CURSO").lower()
    token, cuenta = ctx.env.get("CLOUDFLARE_API_TOKEN"), ctx.env.get("CLOUDFLARE_ACCOUNT_ID")
    if c and cuenta and not token and ctx.enlace:
        filas.append(("Cloudflare", None, "sin el token no se revisa"))
    if c and token and cuenta:
        cf = _cf(ctx)
        ok, mensaje, det = validar.probar_cloudflare(token, cuenta, ctx.ej)
        filas.append(("token de Cloudflare", ok, "" if ok else mensaje))
        if ok is not False:
            web = ctx.env.get("WEB_URL")
            for nombre, consulta, detalle in (
                    ("base D1", lambda: cf.id_d1(c) is not None, c),
                    ("bucket R2", lambda: cf.bucket_existe(f"{c}-semestres"), f"{c}-semestres"),
                    ("sitio publicado", lambda: cf.worker_existe(c), c),
                    ("Access configurado", lambda: bool(web) and cf.app_access(cfl.host(web)) is not None,
                     cfl.host(web) if web else "")):
                try:
                    filas.append((nombre, consulta(), detalle))
                except Falla as e:
                    # Cloudflare no respondió bien: no se sabe, que no es lo mismo que «falta».
                    filas.append((nombre, None, str(e)))
            config = WEB / cfl.nombre_config(c)
            if ctx.enlace and not config.exists() and not ctx.ej.simular:
                # El enlace no guarda la configuración de wrangler: sale de la del curso.
                config = _config(ctx)
            if config.exists() or ctx.ej.simular:
                pendientes = cf.migraciones_pendientes(config)
                filas.append(("migraciones de la base al día", None if pendientes is None else not pendientes,
                              "" if pendientes is not True else actualice))
            else:
                filas.append((f"web/{config.name}", False, actualice))
    p, r = ctx.env.get("GCP_PROYECTO"), ctx.env.get("GCP_REGION")
    if c and p and r:
        m = _motor(ctx)
        ok, mensaje = validar.probar_proyecto(p, ctx.ej)
        filas.append(("proyecto de Google Cloud", ok, "" if ok else mensaje))
        if ok is not False:
            for cola in (m.cola, m.cola_simulaciones):
                filas.append((f"cola {cola}", ctx.ej.existe(
                    ["gcloud", "tasks", "queues", "describe", cola, "--location", r, "--project", p]), ""))
            filas.append(("cuenta del motor", ctx.ej.existe(
                ["gcloud", "iam", "service-accounts", "describe", m.cuenta, "--project", p]), m.cuenta))
            for corto in gcp.SECRETOS:
                filas.append((f"secreto {m.secreto(corto)}", ctx.ej.existe(
                    ["gcloud", "secrets", "describe", m.secreto(corto), "--project", p]), ""))
            if not ctx.enlace:
                # En el enlace está, si no, no habría encontrado el curso.
                guardada = config_nube.nombre(c)
                filas.append((f"configuración guardada ({guardada})", ctx.ej.existe(
                    ["gcloud", "secrets", "describe", guardada, "--project", p]), "" if ctx.ej.simular else
                    "sin ella el enlace no encuentra el curso; " + actualice))
            url = ctx.ej.correr(["gcloud", "run", "services", "describe", m.servicio, "--region", r,
                                 "--project", p, "--format=value(status.url)"],
                                lectura=True, puede_fallar=True).salida.strip()
            filas.append(("motor desplegado", bool(url), url))
            if url:
                estado_http, cuerpo = ctx.ej.pedir("GET", f"{url}/salud")
                filas.append(("motor responde", estado_http == 200, respuesta_http(estado_http, cuerpo)))
    web, token_motor = ctx.env.get("WEB_URL"), ctx.env.get("WEB_TOKEN")
    if web and token_motor:
        estado_http, lista = ctx.ej.pedir("GET", f"{web}/api/motor/archivos/_template", token=token_motor)
        if estado_http == 200 and isinstance(lista, list):
            filas.append(("plantilla de semestre en el sitio", bool(lista), f"HTTP 200, {len(lista)} archivos"))
        else:
            filas.append(("plantilla de semestre en el sitio", False, respuesta_http(estado_http, lista)))

    paso("Estado de la instalación", ctx.escribir)
    for nombre, ok, detalle in filas:
        ctx.escribir(f"  {marca(ok)} {nombre}" + (f"  ({detalle})" if detalle else ""))
    ctx.datos["estado"] = [{"nombre": n, "ok": ok, "detalle": d} for n, ok, d in filas]
    malos = [f for f in filas if f[1] is False]
    if malos and ctx.enlace:
        ctx.escribir("\nFalta un componente. Si el curso quedó a medio instalar, instálelo de nuevo desde este enlace con "
                     "los mismos datos: se crea lo que falta y no se modifica lo existente.")
        return 1
    if malos:
        ctx.escribir("\nFalta un componente. `python3 instalar.py` crea lo que falta y no modifica lo existente.")
        return 1
    ctx.escribir("\nTodo en su lugar.")
    return 0


def credenciales(ctx: Contexto, args) -> int:
    """Cambiar una clave sin reinstalar. Reemplaza lo que antes era editar el
    .env y correr motor/desplegar.ps1 (que en Cloud Shell no hay cómo correr).

    Guarda de nuevo los tres secretos que vienen del .env (los que no
    cambiaron quedan «igual»), así que necesita los tres: en el enlace, y en la
    terminal sin .env, se leen de Secret Manager."""
    _preparar(ctx, (*BASE, "OPENAI_API_KEY", "CORREO_REMITENTE", "CORREO_APP_PASSWORD"), cloudflare=False)
    paso("Cambiar una credencial", ctx.escribir)
    ctx.escribir("  1. El correo del curso o su contraseña de aplicación")
    ctx.escribir("  2. La clave de OpenAI")
    ctx.escribir("  3. El token de Cloudflare")
    opcion = ctx.preg.pedir("¿Cuál? (1, 2 o 3)", clave="credencial").strip()
    if opcion == "1":
        preguntar_correo(ctx, de_nuevo=True)
    elif opcion == "2":
        preguntar_openai(ctx, de_nuevo=True)
    elif opcion == "3":
        # La cuenta es la del curso: un token de otra cuenta se rechaza.
        preguntar_cloudflare(ctx, de_nuevo=True, cuenta_fija=True)
        if ctx.enlace:
            ctx.escribir("  El token sirve para la cuenta del curso. Este enlace no lo guarda: lo pide cada vez que")
            ctx.escribir("  una operación lo necesita, y el sitio no lo usa. Borre el anterior en Cloudflare")
            ctx.escribir("  (My Profile › API Tokens) si ya no sirve.")
        else:
            ctx.escribir("  Guardado en el .env. Lo usan instalar y actualizar; el sitio no lo necesita.")
        return 0
    else:
        raise Falla("Elija 1, 2 o 3.")
    m = _motor(ctx)
    paso("Guardando en Secret Manager y reiniciando el motor", ctx.escribir)
    valores = ctx.env.valores()
    for corto, clave in gcp.SECRETOS.items():
        if clave in ("WEB_TOKEN", "TOKEN_WEB"):
            continue
        valor = valores[clave].replace(" ", "") if clave == "CORREO_APP_PASSWORD" else valores[clave]
        ctx.escribir(f"  {m.secreto(corto)}: {gcp.guardar_secreto(ctx.ej, m.proyecto, m.secreto(corto), valor)}")
    gcp.reiniciar_motor(ctx.ej, m)
    ctx.escribir("  ✓ el próximo trabajo ya usa la credencial nueva")
    if opcion == "1":
        # El correo del curso está también en la configuración guardada.
        guardar_configuracion(ctx)
    return 0


def acceso(ctx: Contexto, args) -> int:
    """Cambiar quién entra al sitio sin reinstalar. Corre acceso.mjs con la lista
    nueva, que reemplaza la política de la aplicación de Access, y la guarda en
    ACCESO_CORREOS. El sitio se publica de nuevo solo si Access cambió los datos
    con que el Worker verifica la sesión (ACCESO_EQUIPO, ACCESO_AUD).

    La configuración guardada en la nube se actualiza antes de publicar: si la
    publicación falla, «actualizar» (también el del enlace) publica con los
    datos nuevos de Access."""
    _preparar(ctx, (*BASE, "WEB_TOKEN", "TOKEN_WEB"), cloudflare=True)
    revisar_programas(ctx)
    paso("Cambiar quién entra al sitio", ctx.escribir)
    correos = pedir_equipo_nuevo(ctx)
    cf = _cf(ctx)
    antes = (ctx.env.get("ACCESO_EQUIPO"), ctx.env.get("ACCESO_AUD"))
    configurar_access(ctx, cf, correos)
    ctx.env.set("ACCESO_CORREOS", ",".join(correos))
    sin_guardar = None
    try:
        guardar_configuracion(ctx)
    except Falla as e:
        sin_guardar = e  # primero se publica, para que el sitio no quede con los datos de antes
    if ctx.ej.simular:
        ctx.escribir("  [simular] el sitio se publica de nuevo solo si cambian ACCESO_EQUIPO o ACCESO_AUD")
    elif (ctx.env.get("ACCESO_EQUIPO"), ctx.env.get("ACCESO_AUD")) != antes:
        ctx.escribir("  Access cambió los datos con que el sitio verifica la sesión: lo publico de nuevo.")
        try:
            dependencias_web(ctx)
            publicar_sitio(ctx, cf)
        except BaseException:
            # El .env ya tiene los datos nuevos de Access: repetir `acceso` no vería
            # la diferencia y no publicaría. `actualizar` publica con lo del .env.
            ctx.escribir("  ✗ Access ya cambió, pero el sitio no se publicó y sigue con los datos de antes.")
            ctx.escribir("    Nadie va a poder entrar hasta publicarlo: " + (
                "use «Actualizar»." if ctx.enlace else "corra  python3 instalar.py actualizar"))
            raise
    else:
        ctx.escribir("  ✓ el sitio no necesita publicarse de nuevo: Access mantuvo la misma aplicación")
    if sin_guardar:
        raise sin_guardar
    paso("Listo", ctx.escribir)
    ctx.escribir(f"Entran:  {', '.join(correos)}")
    ctx.escribir("Quien salió de la lista y tenía la sesión abierta puede seguir entrando hasta que")
    ctx.escribir("venza su sesión (24 horas).")
    return 0


def desmontar_curso(ctx: Contexto, args) -> int:
    """`desmontar` (instalador/desmontar.py) con lo que necesita: la
    configuración guardada si el .env no la tiene (en el enlace, siempre), el
    token de la cuenta del curso y, en el enlace, web/wrangler.<curso>.toml para
    exportar la base (sale de la configuración, como en `actualizar`)."""
    if ctx.enlace or not ctx.env.get("CURSO"):
        traer_configuracion(ctx)
    if ctx.env.get("CURSO") and (ctx.enlace or not ctx.env.get("CLOUDFLARE_API_TOKEN")):
        preguntar_cloudflare(ctx, cuenta_fija=True)
    if ctx.enlace and not ctx.ej.simular and ctx.env.get("CLOUDFLARE_D1_ID"):
        _config(ctx)
    return desmontar(ctx, args)


COMANDOS = {"instalar": instalar, "actualizar": actualizar, "estado": estado,
            "credenciales": credenciales, "acceso": acceso, "cuestionario": cuestionario_de_nuevo,
            "desmontar": desmontar_curso}


def leer_argumentos(argv: list[str] | None):
    p = argparse.ArgumentParser(
        prog="instalar.py",
        description="Instala, actualiza o revisa el sistema del curso en Cloudflare y Google Cloud.")
    p.add_argument("accion", nargs="?", default="instalar", choices=list(COMANDOS),
                   help="instalar (por defecto), actualizar, estado, credenciales, acceso, "
                        "cuestionario o desmontar")
    p.add_argument("--simular", action="store_true",
                   help="muestra cada comando y cada pedido en vez de hacerlo; no cambia nada")
    p.add_argument("--sin-git", action="store_true", help=argparse.SUPPRESS)
    return p.parse_args(argv)


def correr(ctx: Contexto, args) -> int:
    """Corre el comando `args.accion` con lo que pasa si falla. Lo usan la
    terminal (main) y el enlace de instalación, que arma su propio Contexto:
    respuestas desde la página (instalador/remoto.py) y avance por `escribir`."""
    if ctx.ej.simular:
        ctx.escribir("SIMULACIÓN: se muestran los comandos y pedidos; no se crea ni cambia nada.")
    try:
        return COMANDOS[args.accion](ctx, args)
    except Falla as e:
        ctx.escribir(f"\n✗ {e}")
        ctx.escribir("\nCuando esté corregido, " + ("use «Retomar»: sigue donde quedó." if ctx.enlace
                                                    else "corra de nuevo el mismo comando: retoma donde quedó."))
        return 1
    except KeyboardInterrupt:
        ctx.escribir("\nInterrumpido. Se puede correr de nuevo: retoma donde quedó.")
        return 130


def main(argv: list[str] | None = None, ctx: Contexto | None = None) -> int:
    args = leer_argumentos(argv)
    if ctx is None:
        ej = Ejecutor(simular=args.simular)
        ctx = Contexto(ej=ej, env=Entorno(simular=args.simular), preg=Preguntador())
    return correr(ctx, args)
