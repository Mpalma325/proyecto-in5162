"""
Desmontar un curso: borra en Cloudflare y en Google Cloud lo que el instalador
creó para él, y nada más.

    python3 instalar.py desmontar             # respalda, muestra la lista y pide el nombre del curso
    python3 instalar.py desmontar --simular   # solo muestra qué haría

1. Respaldo. Baja todos los archivos del bucket del curso y exporta la base D1
   a respaldos/desmontar/<CURSO>-<fecha>/ (git ignora esa carpeta: tiene datos
   de alumnos). Desde el enlace de instalación no hay carpeta: el respaldo se
   arma como un .zip en memoria y la página lo ofrece para descargar; el
   servicio no acepta la confirmación hasta que se descargó. Si el respaldo
   falla, no se borra nada.
2. Lista. Lo que existe y es de este curso, según los nombres que deja el
   instalador: el Worker <curso>, las aplicaciones de Access del dominio del
   sitio, la base D1 <curso>, el bucket <curso>-semestres, la alerta de
   presupuesto «<CURSO> motor» y el proyecto de Google Cloud. Lo de otro curso
   en la misma cuenta no aparece: varios cursos pueden compartir la cuenta de
   Cloudflare y el equipo de Access.
3. Confirmación. Hay que escribir el nombre del curso. Si el proyecto de Google
   no tiene el nombre que le pone el instalador (<curso>-cursos…), puede tener
   otras cosas: se pregunta aparte y hay que escribir su id.
4. Borrado, en orden: el Worker primero (el sitio deja de responder), después
   Access, la base y el bucket, y al final la alerta y el proyecto. Si algo de
   Cloudflare no se pudo borrar, lo de Google queda: el proyecto guarda la
   configuración del curso (instalador/config_nube.py), que el enlace necesita
   para encontrarlo e intentar de nuevo. Un proyecto borrado queda apagado 30
   días y se recupera con `gcloud projects undelete`; lo de Cloudflare no se
   recupera.

No toca el equipo de Zero Trust, la cuenta de facturación, el token de
Cloudflare ni la clave de OpenAI: si ya no sirven, se borran a mano. El .env
queda donde está. Se puede correr de nuevo: lo que ya no existe se salta.
El curso base del repositorio (el `name` de web/wrangler.toml) no se desmonta
con esto.
"""

from __future__ import annotations

import io
import json
import shutil
import tempfile
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from .cloudflare import BASE_WRANGLER, host, leer_vars, nombre_config
from .comun import RAIZ, WEB, Falla, paso
from .validar import CF_API

CARPETA_RESPALDOS = RAIZ / "respaldos" / "desmontar"


@dataclass
class Recurso:
    """Una cosa que se va a borrar: qué es (para la lista) y cómo se borra."""
    tipo: str
    nombre: str
    borrar: object  # () -> (ok, detalle)
    aparte: bool = False  # el proyecto de Google con otro nombre: se confirma por separado
    google: bool = False  # se borra solo si lo de Cloudflare se borró entero


@dataclass
class Plan:
    recursos: list[Recurso] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- Cloudflare


class Cuenta:
    """Pedidos a la API de Cloudflare de la cuenta del curso."""

    def __init__(self, ej, token: str, cuenta: str):
        self.ej, self.token, self.cuenta = ej, token, cuenta

    def pedir(self, metodo: str, ruta: str, *, lectura: bool = True, crudo: bool = False):
        return self.ej.pedir(metodo, f"{CF_API}/accounts/{self.cuenta}{ruta}", token=self.token,
                             lectura=lectura, crudo=crudo,
                             simulado=None if lectura or metodo != "DELETE" else (200, {"success": True}))

    def lista(self, ruta: str, que: str) -> list:
        estado, cuerpo = self.pedir("GET", ruta)
        if not (isinstance(cuerpo, dict) and cuerpo.get("success")):
            if self.ej.simular:
                return []
            raise Falla(f"No se pudo obtener la lista de {que} en Cloudflare (respondió {estado}).")
        r = cuerpo.get("result") or []
        return r.get("buckets", []) if isinstance(r, dict) else r

    def borrar(self, ruta: str) -> tuple[bool, str]:
        estado, cuerpo = self.pedir("DELETE", ruta, lectura=False)
        if isinstance(cuerpo, dict) and cuerpo.get("success"):
            return True, ""
        if estado == 404:
            return True, "ya no estaba"
        errores = cuerpo.get("errors") if isinstance(cuerpo, dict) else None
        return False, "; ".join(f"{e.get('code')}: {e.get('message')}" for e in errores or []) or f"HTTP {estado}"

    def objetos(self, bucket: str) -> list[str]:
        claves, cursor = [], ""
        while True:
            q = "?per_page=1000" + (f"&cursor={quote(cursor)}" if cursor else "")
            estado, cuerpo = self.pedir("GET", f"/r2/buckets/{bucket}/objects{q}")
            if not (isinstance(cuerpo, dict) and cuerpo.get("success")):
                if self.ej.simular:
                    return claves
                raise Falla(f"No se pudieron listar los archivos del bucket {bucket} (respondió {estado}).")
            claves += [o["key"] for o in cuerpo.get("result") or []]
            info = cuerpo.get("result_info") or {}
            cursor = info.get("cursor") or ""
            if not info.get("is_truncated") or not cursor:
                return claves

    def vaciar_y_borrar_bucket(self, bucket: str) -> tuple[bool, str]:
        malos = [k for k in self.objetos(bucket)
                 if not self.borrar(f"/r2/buckets/{bucket}/objects/{quote(k, safe='')}")[0]]
        if malos:
            return False, f"no se pudieron eliminar {len(malos)} archivo(s), por ejemplo {malos[0]}"
        return self.borrar(f"/r2/buckets/{bucket}")


def _mostrar(ruta: Path) -> str:
    """La ruta como se le muestra a la persona: relativa a la carpeta del sistema si se puede."""
    try:
        return ruta.relative_to(RAIZ).as_posix()
    except ValueError:
        return str(ruta)


def _ruta_segura(clave: str) -> bool:
    partes = clave.split("/")
    return not clave.startswith("/") and all(p not in ("", ".", "..") and ":" not in p and "\\" not in p
                                             for p in partes)


# ---------------------------------------------------------------- Google


def _g(*args: str) -> list[str]:
    return ["gcloud", *args]


def _presupuestos(ej, proyecto: str, curso: str) -> tuple[str, list[str]]:
    """(cuenta de facturación, nombres de las alertas «<CURSO> motor» de este proyecto)."""
    r = ej.correr(_g("billing", "projects", "describe", proyecto, "--format=value(billingAccountName)"),
                  lectura=True, puede_fallar=True, simulado="billingAccounts/000000-AAAAAA-BBBBBB")
    cuenta = r.salida.strip().rsplit("/", 1)[-1] if r.ok else ""
    if not cuenta:
        return "", []
    numero = ej.correr(_g("projects", "describe", proyecto, "--format=value(projectNumber)"),
                       lectura=True, puede_fallar=True, simulado="123456789").salida.strip()
    r = ej.correr(_g("billing", "budgets", "list", f"--billing-account={cuenta}", "--format=json"),
                  lectura=True, puede_fallar=True, simulado="[]")
    try:
        lista = json.loads(r.salida or "[]") if r.ok else []
    except ValueError:
        lista = []
    nombre = f"{curso.upper()} motor"
    return cuenta, [b["name"] for b in lista
                    if b.get("displayName") == nombre
                    and f"projects/{numero}" in ((b.get("budgetFilter") or {}).get("projects") or [])]


def _proyecto_vivo(ej, proyecto: str) -> bool:
    r = ej.correr(_g("projects", "describe", proyecto, "--format=value(lifecycleState)"),
                  lectura=True, puede_fallar=True, simulado="ACTIVE")
    return r.ok and r.salida.strip() == "ACTIVE"


def _hecho(r) -> tuple[bool, str]:
    return r.ok, "" if r.ok else (r.error or r.salida).strip()[-300:]


# ---------------------------------------------------------------- el plan


def curso_base() -> str:
    """El curso que publica el repositorio con web/wrangler.toml (IN5162): ese no se desmonta."""
    try:
        return leer_vars(BASE_WRANGLER.read_text(encoding="utf-8")).get("name", "").lower()
    except OSError:
        return ""


def armar_plan(ctx, cf: Cuenta) -> Plan:
    env, ej = ctx.env, ctx.ej
    curso = env.get("CURSO")
    c = curso.lower()
    plan = Plan()

    if any(s.get("id") == c for s in cf.lista("/workers/scripts", "los Workers")):
        plan.recursos.append(Recurso("Worker (el sitio)", c, lambda: cf.borrar(f"/workers/scripts/{c}")))

    sitio = host(env.get("WEB_URL"))
    if sitio:
        for app in cf.lista("/access/apps", "las aplicaciones de Access"):
            dominio = app.get("domain") or ""
            if dominio == sitio or dominio.startswith(sitio + "/"):
                plan.recursos.append(Recurso("aplicación de Access", f"{app.get('name')} ({dominio})",
                                             lambda i=app["id"]: cf.borrar(f"/access/apps/{i}")))
    else:
        plan.avisos.append("El .env no tiene WEB_URL: no se buscan aplicaciones de Access.")

    for base in cf.lista("/d1/database", "las bases D1"):
        if base.get("name") == c:
            plan.recursos.append(Recurso("base D1", c, lambda i=base["uuid"]: cf.borrar(f"/d1/database/{i}")))

    bucket = f"{c}-semestres"
    if any(b.get("name") == bucket for b in cf.lista("/r2/buckets", "los buckets R2")):
        plan.recursos.append(Recurso("bucket R2 (los semestres)", bucket,
                                     lambda: cf.vaciar_y_borrar_bucket(bucket)))

    proyecto = env.get("GCP_PROYECTO")
    if proyecto and _proyecto_vivo(ej, proyecto):
        cuenta, alertas = _presupuestos(ej, proyecto, curso)
        for nombre in alertas:
            plan.recursos.append(Recurso("alerta de presupuesto", f"{curso.upper()} motor", lambda n=nombre: _hecho(
                ej.correr(_g("billing", "budgets", "delete", n, f"--billing-account={cuenta}", "--quiet"),
                          puede_fallar=True)), google=True))
        propio = proyecto.startswith(f"{c[:15]}-cursos")
        guardada = f"{c}-config"
        if not propio and ej.existe(_g("secrets", "describe", guardada, "--project", proyecto)):
            # Si el proyecto queda, que el enlace no siga mostrando un curso sin sitio.
            plan.recursos.append(Recurso(
                "configuración guardada del curso", f"{guardada} (en {proyecto})",
                lambda: _hecho(ej.correr(_g("secrets", "delete", guardada, "--project", proyecto, "--quiet"),
                                         puede_fallar=True)), google=True))
        plan.recursos.append(Recurso(
            "proyecto de Google Cloud (el motor)" if propio else "proyecto de Google Cloud, con todo lo que tenga",
            proyecto, lambda: _hecho(ej.correr(_g("projects", "delete", proyecto, "--quiet"), puede_fallar=True)),
            aparte=not propio, google=True))
    elif proyecto:
        plan.avisos.append(f"El proyecto {proyecto} ya no está activo en Google Cloud.")
    return plan


# ---------------------------------------------------------------- respaldo


class _Zip:
    """El respaldo del enlace: un .zip en memoria. Los archivos entran uno a uno,
    sin pasar por el disco (en Cloud Run el disco también es memoria)."""

    def __init__(self, raiz: str):
        self.raiz = raiz
        self.memoria = io.BytesIO()
        self.zip = zipfile.ZipFile(self.memoria, "w", zipfile.ZIP_DEFLATED)
        self.n = 0

    def poner(self, ruta: str, datos: bytes) -> None:
        self.zip.writestr(f"{self.raiz}/{ruta}", datos)
        self.n += 1

    def cerrar(self) -> bytes:
        self.zip.close()
        return self.memoria.getvalue()


def respaldar(ctx, cf: Cuenta) -> Path | str | None:
    """Baja el bucket y exporta la base. Si algo falla, levanta Falla: no se borra nada.

    En la terminal escribe en CARPETA_RESPALDOS y devuelve la carpeta. Desde el
    enlace (ctx.enlace) arma un .zip, se lo entrega a la página con
    ctx.entregar y devuelve su nombre, o None si no había nada que respaldar."""
    env, ej = ctx.env, ctx.ej
    c = env.get("CURSO").lower()
    nombre = f"{env.get('CURSO')}-{datetime.now():%Y%m%d-%H%M}"
    destino = CARPETA_RESPALDOS / nombre
    enlace = getattr(ctx, "enlace", False)
    if enlace and not ctx.entregar:
        raise Falla("Esta página no puede recibir el respaldo. No se eliminó nada.")
    caja = _Zip(nombre) if enlace and not ej.simular else None
    bucket = f"{c}-semestres"
    claves = cf.objetos(bucket) if any(b.get("name") == bucket
                                        for b in cf.lista("/r2/buckets", "los buckets R2")) else []
    for i, clave in enumerate(claves, 1):
        if not _ruta_segura(clave):
            ctx.escribir(f"  ⊘ se omite una ruta no válida: {clave!r}")
            continue
        estado, datos = cf.pedir("GET", f"/r2/buckets/{bucket}/objects/{quote(clave, safe='')}", crudo=True)
        if estado != 200 or not isinstance(datos, (bytes, bytearray)):
            raise Falla(f"No se pudo descargar {clave} (respondió {estado}). No se eliminó nada.")
        if caja:
            caja.poner(f"semestres/{clave}", bytes(datos))
        elif not ej.simular:
            archivo = destino / "semestres" / clave
            archivo.parent.mkdir(parents=True, exist_ok=True)
            archivo.write_bytes(bytes(datos))
    ctx.escribir(f"  ✓ {len(claves)} archivo(s) del bucket {bucket}")

    if any(b.get("name") == c for b in cf.lista("/d1/database", "las bases D1")):
        config = WEB / nombre_config(env.get("CURSO"))
        if not config.exists() and not ej.simular:
            raise Falla(f"Falta {_mostrar(config)}, que wrangler necesita para exportar la base. " + (
                "Use «Actualizar» y después desmonte de nuevo. " if enlace else
                "Corra primero  python3 instalar.py actualizar  (lo vuelve a generar). ") + "No se eliminó nada.")
        # Desde el enlace, wrangler escribe en una carpeta temporal y el archivo pasa al .zip.
        temporal = Path(tempfile.mkdtemp(prefix="respaldo-")) if caja else None
        try:
            if temporal is None and not ej.simular:
                destino.mkdir(parents=True, exist_ok=True)
            salida = (temporal or destino) / f"{c}.sql"
            ej.correr(["npx", "wrangler", "d1", "export", c, "--remote", f"--output={salida}",
                       "--config", config.name], cwd=WEB,
                      env={"CLOUDFLARE_API_TOKEN": cf.token, "CLOUDFLARE_ACCOUNT_ID": cf.cuenta,
                           "WRANGLER_SEND_METRICS": "false"})
            if caja:
                if not salida.exists():
                    raise Falla("wrangler terminó sin dejar la copia de la base. No se eliminó nada.")
                caja.poner(f"{c}.sql", salida.read_bytes())
        finally:
            if temporal:
                shutil.rmtree(temporal, ignore_errors=True)
        ctx.escribir(f"  ✓ base {c} exportada")
    if not caja:
        return destino
    contenido = caja.cerrar()
    if not caja.n:
        return None
    ctx.entregar(f"{nombre}.zip", contenido)
    return f"{nombre}.zip"


# ---------------------------------------------------------------- el comando


# Las claves de las dos confirmaciones. El enlace nunca las responde de
# antemano: las escribe la persona cuando aparecen.
CONFIRMAR = "CONFIRMAR"
CONFIRMAR_PROYECTO = "CONFIRMAR_PROYECTO"


def desmontar(ctx, args=None) -> int:
    env = ctx.env
    enlace = getattr(ctx, "enlace", False)
    faltan = [k for k in ("CURSO", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID") if not env.get(k)]
    if faltan:
        raise Falla(("A la configuración guardada del curso le falta " if enlace else "Al .env le falta ")
                    + ", ".join(faltan) + ": no sé qué curso desmontar.")
    curso = env.get("CURSO")
    if curso.lower() == curso_base():
        raise Falla(f"{curso} es el curso base de este repositorio (web/wrangler.toml): no se desmonta "
                    "con este comando.")
    cf = Cuenta(ctx.ej, env.get("CLOUDFLARE_API_TOKEN"), env.get("CLOUDFLARE_ACCOUNT_ID"))

    paso(f"Lo que existe del curso {curso}", ctx.escribir)
    plan = armar_plan(ctx, cf)
    for aviso in plan.avisos:
        ctx.escribir(f"  · {aviso}")
    if not plan.recursos:
        ctx.escribir("  No queda nada de este curso en Cloudflare ni en Google Cloud.")
        return 0
    for r in plan.recursos:
        ctx.escribir(f"  - {r.tipo}: {r.nombre}")

    paso("Respaldo", ctx.escribir)
    destino = respaldar(ctx, cf)
    if enlace and destino:
        ctx.datos["respaldo"] = destino
        ctx.escribir(f"  Quedó en {destino}. Descárguelo desde esta página antes de confirmar: tiene los")
        ctx.escribir("  datos de los alumnos y, una vez eliminado el curso, es la única copia. Este servicio lo guarda")
        ctx.escribir("  hasta que usted lo elimine o pasen dos horas.")
    elif enlace:
        ctx.escribir("  No había archivos ni base que respaldar.")
    elif not ctx.ej.simular:
        ctx.escribir(f"  Quedó en {_mostrar(destino)}/")

    if ctx.ej.simular:
        paso("Simulación: aquí se pide escribir el código del curso y se eliminan los recursos de la lista", ctx.escribir)
        return 0
    paso("Confirmación", ctx.escribir)
    ctx.escribir("  Los recursos de Cloudflare se eliminan de forma permanente. El proyecto de Google")
    ctx.escribir("  Cloud queda desactivado durante 30 días y después se elimina automáticamente.")
    escrito = ctx.preg.pedir(f"Para eliminar todos los recursos de la lista, escriba {curso}", clave=CONFIRMAR).strip()
    if escrito != curso:
        ctx.escribir("  El código no coincide: no se eliminó nada.")
        return 1
    borrar = [r for r in plan.recursos if not r.aparte]
    for r in plan.recursos:
        if r.aparte:
            ctx.escribir(f"  El proyecto {r.nombre} no lo creó el instalador con su nombre de siempre: puede")
            ctx.escribir("  contener otros recursos además del motor, y se eliminarían todos.")
            # Enter devuelve «dejarlo»: pedir() no acepta una respuesta vacía.
            if ctx.preg.pedir(f"Para borrarlo igual, escriba {r.nombre}", defecto="dejarlo",
                              clave=CONFIRMAR_PROYECTO).strip() == r.nombre:
                borrar.append(r)
            else:
                ctx.escribir(f"  · {r.nombre} queda como está.")

    paso("Eliminando", ctx.escribir)
    fallas = 0
    for r in borrar:
        if r.google and fallas:
            ctx.escribir(f"  · {r.tipo}: {r.nombre} se mantiene hasta el próximo intento (falló la eliminación en Cloudflare)")
            continue
        ok, detalle = r.borrar()
        fallas += not ok
        ctx.escribir(f"  {'✓' if ok else '✗'} {r.tipo}: {r.nombre}" + (f" ({detalle})" if detalle else ""))
    if fallas:
        if enlace:
            ctx.escribir(f"\n{fallas} recurso(s) no se pudieron eliminar. Use «Desmontar» de nuevo: los que ya no")
            ctx.escribir("existen se omiten.")
        else:
            ctx.escribir(f"\n{fallas} recurso(s) no se pudieron eliminar. Corra de nuevo el mismo comando: los que ya")
            ctx.escribir("no existen se omiten.")
        return 1
    ctx.datos["desmontado"] = True
    paso("Listo", ctx.escribir)
    if enlace:
        ctx.escribir("Si ya no los necesita, elimine manualmente el token de Cloudflare (My Profile › API")
        ctx.escribir("Tokens) y la clave de OpenAI.")
        return 0
    ctx.escribir("Si ya no los necesita, elimine manualmente el token de Cloudflare (My Profile › API")
    ctx.escribir("Tokens), la clave de OpenAI y el archivo .env de esta carpeta.")
    return 0
