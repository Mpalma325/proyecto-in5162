"""
El permiso de Google con que corre una instalación desde el enlace.

La página pide con Google Identity Services un token de acceso de una hora
con dos alcances: cloud-platform (lo que usa gcloud) y userinfo.email (para
saber de quién es). El token llega al servicio y se comprueba en Google
(tokeninfo) antes de usarlo: que sea para nuestro cliente OAuth, que traiga
cloud-platform y que no haya vencido.

gcloud no inicia sesión: cada instalación tiene su propia carpeta de
configuración (CLOUDSDK_CONFIG) y el token en un archivo que solo lee el
servicio (CLOUDSDK_AUTH_ACCESS_TOKEN_FILE). Renovar el permiso es reescribir
ese archivo: el próximo gcloud ya usa el token nuevo. Al terminar, la carpeta
se borra.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import stat
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from ..comun import AGENTE, Falla

TOKENINFO = "https://oauth2.googleapis.com/tokeninfo"
ALCANCE_CLOUD = "https://www.googleapis.com/auth/cloud-platform"
ALCANCE_CORREO = "https://www.googleapis.com/auth/userinfo.email"
ALCANCES = (ALCANCE_CLOUD, ALCANCE_CORREO)


class PermisoInvalido(Falla):
    """Google no acepta el token, o no sirve para instalar."""


@dataclass
class Permiso:
    cuenta: str
    vence: float                 # segundos desde 1970, como time.time()
    alcances: set = field(default_factory=set)

    def quedan(self, ahora: float | None = None) -> float:
        return self.vence - (time.time() if ahora is None else ahora)


def de_los_dominios(cuenta: str, dominios) -> bool:
    """Si la cuenta es de uno de los dominios o de un subdominio suyo (sin dominios, toda cuenta sirve)."""
    dominio = cuenta.rpartition("@")[2].lower()
    return not dominios or any(dominio == d or dominio.endswith("." + d) for d in dominios)


def comprobar(token: str, client_id: str, *, dominios=(), abrir=urllib.request.urlopen,
              ahora=time.time) -> Permiso:
    """Pregunta a Google por el token. El token va en el cuerpo del POST, nunca
    en la dirección: así no queda en ningún registro de servidores."""
    token = (token or "").strip()
    if not token or len(token) > 4096 or any(c.isspace() for c in token):
        raise PermisoInvalido("Falta el permiso de Google.")
    datos = urllib.parse.urlencode({"access_token": token}).encode()
    req = urllib.request.Request(TOKENINFO, data=datos, method="POST", headers={
        "User-Agent": AGENTE, "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with abrir(req, timeout=15) as r:
            info = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        with contextlib.suppress(Exception):
            e.read()
        raise PermisoInvalido("Google no reconoce el permiso o ya venció. Entre de nuevo con Google.")
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        raise Falla(f"No pude consultar a Google por el permiso ({getattr(e, 'reason', e)}).")
    if client_id and client_id not in (info.get("aud"), info.get("azp")):
        # Un token que otra aplicación pidió no se acepta aunque sea válido.
        raise PermisoInvalido("El permiso no es para esta página. Entre de nuevo con Google.")
    alcances = set(str(info.get("scope", "")).split())
    if ALCANCE_CLOUD not in alcances:
        raise PermisoInvalido(
            "Google dio el permiso sin «Ver, editar, configurar y borrar sus datos de Google Cloud». "
            "Sin él no se puede crear el motor. Entre de nuevo con Google y deje marcada esa casilla.")
    cuenta = str(info.get("email") or "").strip().lower()
    if not cuenta or str(info.get("email_verified", "true")).lower() not in ("true", "1"):
        raise PermisoInvalido("Google no dijo de qué cuenta es el permiso. Entre de nuevo con Google.")
    if not de_los_dominios(cuenta, dominios):
        # La app OAuth interna ya deja fuera a las otras cuentas; esto lo repite
        # en el servicio por si la app cambia de tipo sin que cambie el enlace.
        admitidas = " o ".join("@" + d for d in dominios)
        raise PermisoInvalido(f"El enlace admite solo cuentas {admitidas}, y entró con {cuenta}. "
                              f"Entre de nuevo con su cuenta {admitidas}.")
    try:
        segundos = int(info.get("expires_in") or 0)
    except ValueError:
        segundos = 0
    if segundos <= 0:
        raise PermisoInvalido("El permiso de Google ya venció. Entre de nuevo con Google.")
    return Permiso(cuenta=cuenta, vence=ahora() + segundos, alcances=alcances)


class SesionGcloud:
    """La carpeta de gcloud de una instalación y su archivo con el token."""

    def __init__(self, token: str, base: str | None = None):
        self.carpeta = Path(tempfile.mkdtemp(prefix="gcloud-", dir=base))
        with contextlib.suppress(OSError):
            os.chmod(self.carpeta, stat.S_IRWXU)
        (self.carpeta / "config").mkdir()
        self.archivo = self.carpeta / "token"
        self.renovar(token)

    def renovar(self, token: str) -> None:
        """Escribe el token nuevo de una vez (archivo temporal y reemplazo):
        un gcloud que arranca justo ahora lee el viejo o el nuevo, nunca medio."""
        fd, tmp = tempfile.mkstemp(dir=self.carpeta)
        try:
            with contextlib.suppress(OSError):
                os.chmod(tmp, stat.S_IRUSR | stat.S_IWUSR)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(token)
            os.replace(tmp, self.archivo)
        except BaseException:
            with contextlib.suppress(OSError):
                os.remove(tmp)
            raise

    def entorno(self) -> dict[str, str]:
        return {
            "CLOUDSDK_CONFIG": str(self.carpeta / "config"),
            "CLOUDSDK_AUTH_ACCESS_TOKEN_FILE": str(self.archivo),
            "CLOUDSDK_CORE_DISABLE_PROMPTS": "1",
            # Sin esto gcloud ofrece mandar estadísticas de uso y puede preguntar.
            "CLOUDSDK_CORE_DISABLE_USAGE_REPORTING": "1",
        }

    def cerrar(self) -> None:
        shutil.rmtree(self.carpeta, ignore_errors=True)


# Lo que escribe gcloud cuando el token ya no sirve. Visto el 01/12/2026 con
# gcloud 586 y un token inventado: «UNAUTHENTICATED: Request had invalid
# authentication credentials». Las otras dos son las de un token vencido en
# versiones anteriores (no verificado con un token vencido de verdad).
MARCAS_VENCIDO = ("UNAUTHENTICATED", "invalid authentication credentials",
                  "There was a problem refreshing your current auth tokens")


def parece_vencido(texto: str) -> bool:
    return any(m in (texto or "") for m in MARCAS_VENCIDO)
