"""
La configuración de un curso, guardada en su proyecto de Google Cloud.

`instalar` va anotando en el .env lo que sabe del curso: el código, la
dirección del sitio, el id de la base, los datos de Access, las respuestas
del cuestionario. Quien instaló con el enlace no tiene ese archivo, y los
comandos de mantenimiento lo necesitan. Por eso, al terminar de instalar y
después de cada comando que cambia algo, lo que no es clave se guarda también
en Secret Manager, en el proyecto del curso:

    <curso>-config   {"valores": {...}, "version": "<commit>"}
                     con la etiqueta plataforma-cursos=config

Con eso:
- el enlace encuentra los cursos de una persona: lista sus proyectos y, en
  cada uno, los secretos con esa etiqueta (`buscar`);
- un comando de la terminal sin .env lo reconstruye
  (principal.traer_configuracion).

Secret Manager porque el instalador ya lo activa y lo usa en ese proyecto (no
hay que crear nada nuevo), porque lo leen solo las cuentas con permiso sobre
los secretos del proyecto y porque está donde vive el motor: si se borra el
proyecto, la configuración se va con él. El proyecto no lleva etiqueta propia:
`gcloud projects update` solo cambia el nombre (las etiquetas de proyecto
están en gcloud alpha), así que la búsqueda revisa los proyectos uno a uno.

Las claves no van en ese JSON. Las del motor ya están en sus propios secretos
(<curso>-openai, <curso>-correo-clave, <curso>-token-motor...) y se leen de ahí
cuando un comando las necesita (`claves_del_motor`). El token de Cloudflare no
se guarda en ninguna parte: se pide cada vez.
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

from . import gcp
from .comun import Ejecutor, Falla
from .cuestionario import PREFIJO
from .remoto import SECRETAS

ETIQUETA = "plataforma-cursos"
# Lo que se guarda. Una lista de lo que entra, no de lo que sale: una variable
# nueva del .env no viaja por accidente.
GUARDADAS = ("CURSO", "NOMBRE_CURSO", "FIRMA", "CORREO_REMITENTE", "CLOUDFLARE_ACCOUNT_ID",
             "CLOUDFLARE_D1_ID", "WEB_URL", "GCP_PROYECTO", "GCP_REGION", "GCP_PRESUPUESTO",
             "MOTOR_URL", "ACCESO_EQUIPO", "ACCESO_AUD", "ACCESO_CORREOS")
# Cuántos proyectos se revisan al buscar, y cuántos a la vez.
MAX_PROYECTOS = 40
HILOS = 6


def nombre(curso: str) -> str:
    return f"{curso.lower()}-config"


def _g(*args: str) -> list[str]:
    return ["gcloud", *args]


def para_guardar(valores: dict) -> dict[str, str]:
    """Los valores del .env que van a la nube: los de GUARDADAS y las respuestas
    del cuestionario. Nunca una clave."""
    return {k: str(v) for k, v in valores.items()
            if v and k not in SECRETAS and (k in GUARDADAS or k.startswith(PREFIJO))}


def contenido(valores: dict, version: str = "") -> str:
    # Ordenado y sin fecha: si nada cambió, Secret Manager no guarda otra versión.
    return json.dumps({"valores": para_guardar(valores), "version": version}, ensure_ascii=False,
                      sort_keys=True)


def guardar(ej: Ejecutor, valores: dict, version: str = "") -> tuple[bool, str]:
    """(ok, "creado"/"actualizado"/"igual" o el motivo si no se pudo)."""
    curso, proyecto = valores.get("CURSO", ""), valores.get("GCP_PROYECTO", "")
    if not curso or not proyecto:
        return False, "falta el código del curso o el id del proyecto"
    try:
        return True, gcp.guardar_secreto(ej, proyecto, nombre(curso), contenido(valores, version),
                                         etiquetas={ETIQUETA: "config"})
    except Falla as e:
        lineas = [x for x in str(e).splitlines() if x.strip()]
        return False, (lineas[-1] if lineas else "sin detalle")[:300]


def _desde_json(texto: str) -> dict | None:
    try:
        datos = json.loads(texto)
    except ValueError:
        return None
    if not isinstance(datos, dict) or not isinstance(datos.get("valores"), dict):
        return None
    valores = {str(k): str(v) for k, v in datos["valores"].items()
               if isinstance(v, (str, int, float)) and str(k) not in SECRETAS}
    return {"valores": valores, "version": str(datos.get("version") or "")}


def leer(ej: Ejecutor, proyecto: str, curso: str) -> dict | None:
    """{"curso", "proyecto", "valores", "version"} o None si no está o no sirve."""
    r = ej.correr(_g("secrets", "versions", "access", "latest", "--secret", nombre(curso),
                     "--project", proyecto), lectura=True, puede_fallar=True)
    datos = _desde_json(r.salida) if r.ok else None
    if not datos or datos["valores"].get("CURSO", "").upper() != curso.upper():
        return None
    return {"curso": curso.upper(), "proyecto": proyecto, **datos}


def cursos_del_proyecto(ej: Ejecutor, proyecto: str) -> list[dict]:
    """Los cursos con su configuración guardada en un proyecto. Un proyecto sin
    Secret Manager, o donde la cuenta no puede leer, no tiene ninguno."""
    r = ej.correr(_g("secrets", "list", "--project", proyecto, f"--filter=labels.{ETIQUETA}=config",
                     "--format=value(name.basename())"), lectura=True, puede_fallar=True)
    if not r.ok:
        return []
    cursos = []
    for linea in sorted({x.strip() for x in r.salida.splitlines()}):
        if linea.endswith("-config") and len(linea) > len("-config"):
            datos = leer(ej, proyecto, linea[:-len("-config")])
            if datos:
                cursos.append(datos)
    return cursos


def proyectos(ej: Ejecutor) -> tuple[list[str] | None, str]:
    """Los proyectos activos que ve la cuenta, y el error si gcloud falló."""
    r = ej.correr(_g("projects", "list", "--format=value(projectId)"), lectura=True, puede_fallar=True)
    if not r.ok:
        return None, gcp._error(r)
    return [x.strip() for x in r.salida.splitlines() if x.strip()], ""


def buscar(ej: Ejecutor, maximo: int = MAX_PROYECTOS, hilos: int = HILOS) -> dict:
    """{"cursos": [...], "aviso": ""}: los cursos instalados en los proyectos de la
    cuenta. Los proyectos con el nombre que les pone el instalador
    (<curso>-cursos…) se revisan primero."""
    lista, error = proyectos(ej)
    if lista is None:
        raise Falla(f"No se pudieron listar sus proyectos de Google Cloud ({error or 'sin detalle'}).")
    lista.sort(key=lambda p: (0 if "-cursos" in p else 1, p))
    aviso = ""
    if len(lista) > maximo:
        aviso = (f"Su cuenta ve {len(lista)} proyectos y se revisaron {maximo}, empezando por los que terminan en "
                 "-cursos. Si el curso no aparece, escriba el id de su proyecto.")
        lista = lista[:maximo]
    with ThreadPoolExecutor(max_workers=max(1, hilos)) as grupo:
        por_proyecto = list(grupo.map(lambda p: cursos_del_proyecto(ej, p), lista))
    cursos = [c for grupo_ in por_proyecto for c in grupo_]
    cursos.sort(key=lambda c: (c["curso"], c["proyecto"]))
    return {"cursos": cursos, "aviso": aviso}


def claves_del_motor(ej: Ejecutor, proyecto: str, curso: str, claves) -> dict[str, str]:
    """Las variables del .env pedidas en `claves` que el motor guarda en Secret
    Manager (gcp.SECRETOS), leídas de ahí. Las que no están, no vienen."""
    salida = {}
    for corto, clave in gcp.SECRETOS.items():
        if clave not in claves or clave in salida:
            continue
        r = ej.correr(_g("secrets", "versions", "access", "latest", "--secret", f"{curso.lower()}-{corto}",
                         "--project", proyecto), lectura=True, puede_fallar=True)
        if r.ok and r.salida.strip():
            salida[clave] = r.salida.rstrip("\r\n")
    return salida
