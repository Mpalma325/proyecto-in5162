"""
Cloudflare: el sitio (un Worker), su base D1, sus archivos en R2 y Access.

Los recursos se consultan y crean con la API de Cloudflare, que responde JSON
estable; wrangler se usa solo para lo que hace mejor: aplicar las migraciones
de la base y publicar el Worker. Nunca `wrangler login`: en Cloud Shell la
vuelta del navegador no llega, así que todo va con CLOUDFLARE_API_TOKEN.

La configuración de wrangler de cada instalación es un archivo aparte,
web/wrangler.<curso>.toml, generado desde web/wrangler.toml (el de IN5162, que
no se toca). Vive en web/ para que las rutas relativas (src/, public/,
migrations/) sigan valiendo, y git lo ignora.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import secrets
import stat
import tempfile
import time
from pathlib import Path
from urllib.parse import quote, urlsplit

from . import plantilla
from .comun import WEB, Ejecutor, Falla
from .validar import CF_API

BASE_WRANGLER = WEB / "wrangler.toml"
# Las claves de web/wrangler.toml que cambian en cada instalación.
CAMPOS_WRANGLER = ("name", "database_name", "database_id", "bucket_name",
                   "CURSO", "ACCESO_EQUIPO", "ACCESO_AUD", "MOTOR_URL")
ENCABEZADO = (
    "# Generado por instalar.py a partir de wrangler.toml. No se edita a mano:\n"
    "# `python3 instalar.py actualizar` lo vuelve a escribir con los datos del .env.\n\n"
)


def nombre_config(curso: str) -> str:
    return f"wrangler.{curso.lower()}.toml"


def _toml_texto(valor: str) -> str:
    if any(c in valor for c in '"\\\n\r'):
        raise Falla(f"Valor inválido para wrangler.toml: {valor!r}")
    return f'"{valor}"'


def generar_wrangler(base: str, valores: dict[str, str]) -> str:
    """El wrangler.toml de esta instalación: el de IN5162 con los valores propios.

    Cada clave tiene que aparecer exactamente una vez en la base; si alguien la
    renombra, es mejor fallar acá que publicar un sitio con datos de IN5162.
    """
    texto = base.replace("\r\n", "\n")
    for clave in CAMPOS_WRANGLER:
        patron = re.compile(rf'^{re.escape(clave)} = ".*"$', re.M)
        if len(patron.findall(texto)) != 1:
            raise Falla(f"web/wrangler.toml cambió: no encuentro una sola línea «{clave} = ...». "
                        "Hay que actualizar instalador/cloudflare.py.")
        linea = f"{clave} = {_toml_texto(valores.get(clave, ''))}"
        texto = patron.sub(lambda m: linea, texto)
    return ENCABEZADO + texto


def leer_vars(texto: str) -> dict[str, str]:
    """Los `CLAVE = "valor"` de un wrangler.toml (sin interpretar secciones)."""
    return dict(re.findall(r'^([A-Za-z_]+) = "([^"]*)"$', texto, re.M))


# Valores del archivo que apuntan a recursos que ya existen (database_id) o que
# escribió acceso.mjs (ACCESO_*), con su clave en el .env. Si el .env no los
# tiene, se conservan; si dice otra cosa, el instalador se detiene: pisarlos
# dejaría el sitio sin su base o sin Access.
PROTEGIDOS = {"database_id": "CLOUDFLARE_D1_ID", "ACCESO_EQUIPO": "ACCESO_EQUIPO",
              "ACCESO_AUD": "ACCESO_AUD"}


def fusionar_config(existente: str, valores: dict[str, str],
                    nombre: str = "wrangler.toml") -> tuple[dict[str, str], dict[str, str]]:
    """(valores a escribir, valores conservados del archivo, con su clave del .env)."""
    previos = leer_vars(existente)
    finales, conservados = dict(valores), {}
    for clave, clave_env in PROTEGIDOS.items():
        antes, ahora = previos.get(clave, ""), (valores.get(clave) or "")
        if not antes or antes == ahora:
            continue
        if not ahora:
            finales[clave] = antes
            conservados[clave_env] = antes
            continue
        raise Falla(f'web/{nombre} tiene {clave} = "{antes}", y en el .env {clave_env} es "{ahora}". '
                    "No se reemplaza: el sitio quedaría apuntando a otro recurso. Si el .env está bien, "
                    f"borre web/{nombre} y corra de nuevo; si el archivo está bien, copie ese "
                    f"valor a {clave_env} en el .env.")
    return finales, conservados


def escribir_config(ej: Ejecutor, curso: str, valores: dict[str, str],
                    carpeta: Path = WEB) -> tuple[Path, dict[str, str]]:
    """Escribe web/wrangler.<curso>.toml. Devuelve la ruta y lo que se conservó del
    archivo anterior ({clave del .env: valor}), para devolverlo al .env."""
    destino = carpeta / nombre_config(curso)
    conservados: dict[str, str] = {}
    if destino.exists():
        valores, conservados = fusionar_config(destino.read_text(encoding="utf-8"), valores,
                                               destino.name)
    texto = generar_wrangler(BASE_WRANGLER.read_text(encoding="utf-8"), valores)
    if ej.simular:
        ej.escribir(f"  [simular] escribiría web/{destino.name}")
    else:
        destino.write_text(texto, encoding="utf-8")
    return destino, conservados


@contextlib.contextmanager
def archivo_temporal(ej: Ejecutor, contenido: str, sufijo: str = ".json"):
    """Un archivo que solo lee su dueño y se borra al salir. En simulación no se crea."""
    if ej.simular:
        yield "<archivo-temporal>"
        return
    fd, ruta = tempfile.mkstemp(suffix=sufijo)
    try:
        os.chmod(ruta, stat.S_IRUSR | stat.S_IWUSR)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(contenido)
        yield ruta
    finally:
        with contextlib.suppress(OSError):
            os.remove(ruta)


# Lo que responde en simulación una lista de la API: vacía, como en una cuenta nueva.
VACIO = (200, {"success": True, "result": []})


class Cloudflare:
    def __init__(self, ej: Ejecutor, token: str, cuenta: str):
        self.ej = ej
        self.token = token
        self.cuenta = cuenta

    def entorno_wrangler(self) -> dict[str, str]:
        return {"CLOUDFLARE_API_TOKEN": self.token, "CLOUDFLARE_ACCOUNT_ID": self.cuenta,
                "WRANGLER_SEND_METRICS": "false"}

    # ------------------------------------------------------------ API

    def _api(self, metodo: str, ruta: str, datos=None, *, lectura: bool = True, simulado=None):
        return self.ej.pedir(metodo, f"{CF_API}/accounts/{self.cuenta}{ruta}", token=self.token,
                             datos=datos, lectura=lectura, simulado=simulado)

    @staticmethod
    def _ok(cuerpo) -> bool:
        return isinstance(cuerpo, dict) and bool(cuerpo.get("success"))

    @staticmethod
    def _codigos(cuerpo) -> set:
        errores = (cuerpo.get("errors") or []) if isinstance(cuerpo, dict) else []
        return {e.get("code") for e in errores if isinstance(e, dict)}

    @staticmethod
    def _texto_error(estado, cuerpo) -> str:
        if isinstance(cuerpo, dict) and cuerpo.get("errors"):
            return "; ".join(f"{e.get('code')}: {e.get('message')}" for e in cuerpo["errors"])
        return f"respondió {estado} {str(cuerpo)[:200]}"

    def crear_zero_trust(self, curso: str) -> tuple[str | None, str]:
        """Activa Zero Trust (la organización de Access) con un nombre de equipo libre.

        Devuelve (dominio de inicio de sesión, motivo si no se pudo). El nombre
        del equipo es único entre todas las cuentas de Cloudflare: si el código
        del curso ya está tomado, se prueba con otros dos. No probado contra una
        cuenta nueva: si la API pide antes elegir el plan en el panel, el
        instalador manda al panel.
        """
        c = curso.lower()
        motivo = ""
        for equipo in (c, f"{c}-curso", f"{c}-{secrets.token_hex(2)}"):
            dominio = f"{equipo}.cloudflareaccess.com"
            estado, cuerpo = self._api("POST", "/access/organizations",
                                       {"name": curso.upper(), "auth_domain": dominio}, lectura=False,
                                       simulado=(200, {"success": True, "result": {"auth_domain": dominio}}))
            if self._ok(cuerpo):
                return dominio, ""
            motivo = self._texto_error(estado, cuerpo)
        # Puede que ya estuviera creada y Cloudflare tardara en mostrarla: los
        # POST fallan por eso y la lectura de ahora sí la encuentra.
        _, cuerpo = self._api("GET", "/access/organizations")
        if self._ok(cuerpo) and (cuerpo.get("result") or {}).get("auth_domain"):
            return cuerpo["result"]["auth_domain"], ""
        return None, motivo

    def subdominio(self) -> str | None:
        """El subdominio de workers.dev de la cuenta, o None si todavía no tiene."""
        estado, cuerpo = self._api("GET", "/workers/subdomain")
        if self._ok(cuerpo):
            return (cuerpo.get("result") or {}).get("subdomain") or None
        if estado == 404 or 10007 in self._codigos(cuerpo):
            return None
        raise Falla(f"No se pudo leer el subdominio de workers.dev: {self._texto_error(estado, cuerpo)}")

    def registrar_subdominio(self, nombre: str) -> tuple[bool, str]:
        estado, cuerpo = self._api("PUT", "/workers/subdomain", {"subdomain": nombre}, lectura=False,
                                   simulado=(200, {"success": True, "result": {"subdomain": nombre}}))
        if self._ok(cuerpo):
            return True, nombre
        return False, self._texto_error(estado, cuerpo)

    def id_d1(self, nombre: str) -> str | None:
        estado, cuerpo = self._api("GET", f"/d1/database?name={quote(nombre)}", simulado=VACIO)
        if self._ok(cuerpo):
            for base in cuerpo.get("result") or []:
                if base.get("name") == nombre:
                    return base.get("uuid")
            return None
        raise Falla(f"No se pudieron listar las bases D1: {self._texto_error(estado, cuerpo)}")

    def crear_d1(self, nombre: str) -> str:
        estado, cuerpo = self._api("POST", "/d1/database", {"name": nombre}, lectura=False,
                                   simulado=(200, {"success": True,
                                                   "result": {"uuid": "<id-de-la-base>", "name": nombre}}))
        if not self._ok(cuerpo):
            raise Falla(f"No se pudo crear la base D1 {nombre}: {self._texto_error(estado, cuerpo)}")
        return cuerpo["result"]["uuid"]

    def bucket_existe(self, nombre: str) -> bool:
        estado, cuerpo = self._api("GET", f"/r2/buckets/{quote(nombre)}")
        if self._ok(cuerpo):
            return True
        if estado == 404 or 10006 in self._codigos(cuerpo):
            return False
        raise Falla(f"No se pudo consultar el bucket {nombre}: {self._texto_error(estado, cuerpo)}")

    def crear_bucket(self, nombre: str) -> None:
        estado, cuerpo = self._api("POST", "/r2/buckets", {"name": nombre}, lectura=False)
        if not self._ok(cuerpo):
            raise Falla(f"No se pudo crear el bucket {nombre}: {self._texto_error(estado, cuerpo)}")

    def consulta_d1(self, base_id: str, sql: str, params: list | None = None,
                    lectura: bool = False) -> list[dict]:
        estado, cuerpo = self._api("POST", f"/d1/database/{base_id}/query",
                                   {"sql": sql, "params": params or []}, lectura=lectura,
                                   simulado=(200, {"success": True, "result": [{"results": []}]}))
        if not self._ok(cuerpo):
            raise Falla(f"La consulta a D1 falló: {self._texto_error(estado, cuerpo)}")
        resultado = cuerpo.get("result") or [{}]
        return resultado[0].get("results") or []

    # Ausente es solo lo que una respuesta exitosa no trae. Un 5xx o un permiso
    # que falta es un error: leído como «no existe», llevaría a crear un duplicado.

    def worker_existe(self, nombre: str) -> bool:
        estado, cuerpo = self._api("GET", "/workers/scripts", simulado=VACIO)
        if not self._ok(cuerpo):
            raise Falla(f"No se pudieron listar los Workers: {self._texto_error(estado, cuerpo)}")
        return any(s.get("id") == nombre for s in cuerpo.get("result") or [])

    def app_access(self, dominio: str) -> dict | None:
        estado, cuerpo = self._api("GET", "/access/apps", simulado=VACIO)
        if not self._ok(cuerpo):
            raise Falla(f"No se pudieron listar las aplicaciones de Access: {self._texto_error(estado, cuerpo)}")
        return next((a for a in cuerpo.get("result") or [] if a.get("domain") == dominio), None)

    # ------------------------------------------------------------ wrangler

    def wrangler(self, *args: str, config: Path, mostrar: bool = True, **kw):
        return self.ej.correr(["npx", "wrangler", *args, "--config", config.name], cwd=WEB,
                              env=self.entorno_wrangler(), mostrar=mostrar, **kw)

    def aplicar_migraciones(self, config: Path) -> None:
        self.wrangler("d1", "migrations", "apply", "DB", "--remote", config=config)

    def migraciones_pendientes(self, config: Path) -> bool | None:
        r = self.wrangler("d1", "migrations", "list", "DB", "--remote", config=config,
                          mostrar=False, lectura=True, puede_fallar=True)
        if not r.ok:
            return None
        return "No migrations to apply" not in r.salida

    def publicar(self, config: Path, secretos: dict[str, str]) -> None:
        """Publica el sitio. Los tokens van en un archivo temporal (--secrets-file):
        así sirve también la primera vez, cuando el Worker todavía no existe."""
        self.ej.correr(["npm", "run", "preparar"], cwd=WEB, mostrar=True)
        with archivo_temporal(self.ej, json.dumps(secretos)) as ruta:
            self.wrangler("deploy", "--secrets-file", str(ruta), config=config)

    def configurar_access(self, config: Path, correos: list[str], web_url: str) -> dict[str, str]:
        """Corre scripts/acceso.mjs sobre la config de esta instalación y devuelve
        ACCESO_EQUIPO y ACCESO_AUD tal como quedaron escritos en ella."""
        self.ej.correr(["node", "scripts/acceso.mjs", "--config", config.name, *correos], cwd=WEB,
                       env={**self.entorno_wrangler(), "WEB_URL": web_url}, mostrar=True)
        if self.ej.simular:
            return {"ACCESO_EQUIPO": "<equipo>.cloudflareaccess.com", "ACCESO_AUD": "<aud>"}
        datos = leer_vars(config.read_text(encoding="utf-8"))
        return {"ACCESO_EQUIPO": datos.get("ACCESO_EQUIPO", ""), "ACCESO_AUD": datos.get("ACCESO_AUD", "")}


# ---------------------------------------------------------------- plantilla


def subir_plantilla(ej: Ejecutor, web_url: str, token: str, valores: dict[str, str],
                    intentos: int = 6, espera: float = 20, reemplazos: dict[str, bytes] | None = None,
                    pisar: bool = False) -> dict[str, list[str]]:
    """Sube a R2, por la API del sitio, los archivos de la plantilla que allá no están.

    No reemplaza: si el profesor ya cambió un prompt de la plantilla desde la
    página, eso se queda. La excepción son los `reemplazos` con `pisar`: los
    archivos que salen del cuestionario cuando el profesor lo responde de nuevo
    (el sitio guarda la versión anterior en el historial). Un subdominio de
    workers.dev recién creado puede tardar unos minutos en responder, por eso
    los reintentos.
    """
    reemplazos = reemplazos or {}
    base = web_url.rstrip("/")
    for intento in range(intentos):
        estado, lista = ej.pedir("GET", f"{base}/api/motor/archivos/_template", token=token,
                                 simulado=(200, []))
        if estado == 200 and isinstance(lista, list):
            break
        if estado in (401, 403):
            raise Falla(f"El sitio rechazó el token del motor ({estado}). ¿Se publicó con los "
                        "secretos? Corra de nuevo el instalador.")
        if intento < intentos - 1:
            ej.escribir(f"  El sitio todavía no responde ({estado}); nuevo intento en {int(espera)} s...")
            time.sleep(espera)
    else:
        raise Falla(f"El sitio {base} no responde. Si se acaba de crear, espere unos minutos y "
                    "corra de nuevo el instalador: retoma desde aquí.")
    hay = {a.get("ruta") for a in lista if isinstance(a, dict)}
    r = {"nuevos": [], "ya_estaban": [], "fallidos": []}
    r["reemplazados"] = []
    for ruta, datos in plantilla.archivos(valores, reemplazos=reemplazos):
        reemplazar = pisar and ruta in reemplazos and ruta in hay
        if ruta in hay and not reemplazar:
            r["ya_estaban"].append(ruta)
            continue
        destino = "/".join(quote(p) for p in ruta.split("/"))
        cabeceras = {"X-In5162-Origen": "instalador"}
        if not reemplazar:
            cabeceras["If-None-Match"] = "*"
        estado, cuerpo = ej.pedir("PUT", f"{base}/api/motor/archivo/_template/{destino}", token=token,
                                  datos=datos, lectura=False, cabeceras=cabeceras)
        if estado in (200, 201):
            r["reemplazados" if reemplazar else "nuevos"].append(ruta)
        elif estado == 409:
            r["ya_estaban"].append(ruta)
        else:
            r["fallidos"].append(f"{ruta} ({estado})")
    return r


def host(url: str) -> str:
    return urlsplit(url).netloc
