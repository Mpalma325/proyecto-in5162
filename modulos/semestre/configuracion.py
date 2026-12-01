"""
La configuración de un semestre: `configuracion.json`, en su raíz.

    {"revision": "revisar", "correo_muestra": "nota"}

- `revision`: el modo de respaldo de Tests, para las instancias que no dicen
  el suyo. Cada instancia lo elige en la columna `Revision` de preguntas.csv
  (`auto`: corregir y mandar el feedback en el mismo trabajo; `revisar`:
  corregir y dejar la corrección para que el docente la revise). Ver
  `modo_instancia`.
- `correo_muestra`: qué números ve el alumno en el correo de Tests: `nota`
  (el puntaje de cada pregunta, el total y la NOTA FINAL), `puntajes` (sin el
  total ni la nota) o `nada` (solo los comentarios). La nota se calcula y se
  registra igual; esto decide solo el correo (modulos/tests/correccion.py).
- `correccion` (opcional): con qué se corrige Tests, `pauta` (lo de siempre)
  o `rubrica` (las rúbricas aprobadas de cada pregunta,
  modulos/tests/corregir_rubrica.py). Ausente, `pauta`. Con `rubrica`, una
  instancia cuyas rúbricas no están todas aprobadas y al día no se corrige:
  el trabajo dice qué falta y dónde aprobarlo. La página lo elige en
  Configuración › Tests › Corrección, y si el semestre no tiene el archivo lo
  crea con lo que regía sin él (`auto` y `nota`).
- `horario` (opcional): con qué Envío y Cierre parte una instancia nueva de
  Tests, por ejemplo `{"envio": {"dia": "viernes", "hora": "12:00"},
  "cierre": {"dia": "lunes", "hora": "10:15"}}`. Lo usa solo la página
  (web/public/horario.js); acá no se lee, porque los trabajos corren con las
  fechas que quedaron en preguntas.csv al confirmar.
- `grupos` (opcional): los nombres de los grupos del semestre, en orden, de
  1 a 50: `["Grupo 1", "Grupo 2"]`. El lugar en la lista es lo que no cambia:
  el grupo 3 se escribe `g3` en la columna Grupo de alumnos.csv y sus
  preguntas van en las columnas `G3 P1`, `G3 Pauta P1`… de preguntas.csv. El
  nombre se puede cambiar cuando se quiera. Sin la clave (2026-2 y antes) son
  los dos grupos de antes, `control` y `tratamiento`, con sus columnas
  `Control P1` y `Tratamiento P1`. Ver `grupos`.

La escribe solo la página (Configuración › Semestre, que ya no muestra el
modo: se elige en cada instancia; la corrección, en Configuración › Tests). Un semestre sin el archivo (2026-2 y
anteriores) sigue como siempre: `auto` y `nota`. Los semestres nuevos lo
traen de la plantilla, con `revisar` de respaldo.
"""

import json
import re
from dataclasses import dataclass

ARCHIVO = "configuracion.json"

AUTO = "auto"
REVISAR = "revisar"
MODOS = (AUTO, REVISAR)
MUESTRAS = ("nota", "puntajes", "nada")
PAUTA = "pauta"
RUBRICA = "rubrica"
CORRECCIONES = (PAUTA, RUBRICA)


def leer(semestre_id: str | None = None) -> dict | None:
    """El contenido del archivo, o None si el semestre no lo tiene.

    Un archivo que no se puede leer cuenta como {"revision": "revisar"}: ante
    la duda, nada sale sin que el docente lo vea.
    """
    from modulos import semestre as _semestre

    ruta = _semestre.raiz(semestre_id) / ARCHIVO
    if not ruta.exists():
        return None
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8-sig") or "{}")
    except json.JSONDecodeError as e:
        print(f"⚠ {ARCHIVO} no es JSON válido ({e}): se trabaja en modo revisión.")
        return {"revision": REVISAR}
    if not isinstance(datos, dict):
        print(f"⚠ {ARCHIVO} no es un objeto JSON: se trabaja en modo revisión.")
        return {"revision": REVISAR}
    return datos


def modo_revision(semestre_id: str | None = None) -> str:
    """El modo de respaldo del semestre: `auto` o `revisar`.

    Sin archivo, `auto` (como siempre, así 2026-2 no cambia). Con archivo pero
    sin la clave, `revisar`: ante la duda, nada sale sin que el docente lo vea.
    """
    datos = leer(semestre_id)
    if datos is None:
        return AUTO
    valor = str(datos.get("revision") or REVISAR).strip().lower()
    if valor not in MODOS:
        print(f"⚠ {ARCHIVO}: revision «{valor}» no se entiende (auto o revisar): se trabaja en modo revisión.")
        return REVISAR
    return valor


def modo_instancia(valor: str | None, respaldo: str) -> str:
    """El modo de una instancia de Tests a partir de su columna `Revision`.

    Orden: la columna (`auto` o `revisar`, sin importar mayúsculas ni espacios)
    y, si está vacía, `respaldo` (el de configuracion.json; sin archivo,
    `auto`). Un valor que no se entiende cuenta como `revisar`: ante la duda,
    nada sale sin que el docente lo vea.

    Gemela: `modoInstancia` en web/public/configuracion.js; pruebas/web.py
    compara las dos.
    """
    texto = " ".join(str(valor or "").split()).lower()
    if not texto:
        return respaldo
    if texto in MODOS:
        return texto
    print(f"⚠ preguntas.csv: Revision «{texto}» no se entiende (auto o revisar): se trabaja en modo revisión.")
    return REVISAR


def modo_de(revision: str | None, semestre_id: str | None = None) -> str:
    """El modo con que se corrige una instancia, leído al correr.

    `revision` es la columna `Revision` de su fila (SemanaInfo.revision).
    configuracion.json se lee solo si hace falta el respaldo.
    """
    respaldo = REVISAR if str(revision or "").strip() else modo_revision(semestre_id)
    return modo_instancia(revision, respaldo)


def correo_muestra(semestre_id: str | None = None) -> str:
    datos = leer(semestre_id) or {}
    valor = str(datos.get("correo_muestra") or "nota").strip().lower()
    return valor if valor in MUESTRAS else "nota"


def correccion(semestre_id: str | None = None) -> str:
    """Con qué se corrige Tests: `pauta` o `rubrica`.

    Sin archivo o sin la clave, `pauta`. Un valor que no se entiende también:
    con la pauta nadie queda sin corregir.
    """
    datos = leer(semestre_id) or {}
    valor = str(datos.get("correccion") or PAUTA).strip().lower()
    if valor not in CORRECCIONES:
        print(f"⚠ {ARCHIVO}: correccion «{valor}» no se entiende (pauta o rubrica): se corrige con la pauta.")
        return PAUTA
    return valor


def describir(modo: str) -> str:
    """Una línea para la salida de un trabajo."""
    if modo == AUTO:
        return "Modo automático: cada corrección se envía al alumno apenas queda lista."
    return ("Modo revisión: las correcciones quedan esperando en Tests › Revisar; "
            "el alumno no recibe nada hasta que se aprueben.")


# ---------------------------------------------------------------- los grupos
# Gemelos en web/public/grupos.js; pruebas/avisos.py compara los dos.

MAX_GRUPOS = 50
MAX_NOMBRE = 40


@dataclass(frozen=True)
class Grupo:
    """Un grupo del semestre.

    `clave` es lo que va en la columna Grupo de alumnos.csv y en el panel de
    Resultados (`g3`; en un semestre de antes, `control` o `tratamiento`).
    `prefijo` es el de sus columnas en preguntas.csv (`G3 P1`; antes,
    `Control P1`). `nombre` es lo que ve el docente, y se puede cambiar.
    """
    clave: str
    prefijo: str
    nombre: str


LEGADO = (Grupo("control", "Control", "Control"), Grupo("tratamiento", "Tratamiento", "Tratamiento"))


def nombres_por_defecto(n: int) -> list[str]:
    """«Grupo 1», «Grupo 2»…: los nombres con que parte una lista de n grupos."""
    return [f"Grupo {i}" for i in range(1, n + 1)]


def _nombre(valor, i: int) -> str:
    texto = " ".join(str(valor).split()) if isinstance(valor, (str, int, float)) else ""
    return texto[:MAX_NOMBRE] or f"Grupo {i}"


def grupos_de(datos: dict | None, avisar: bool = True) -> tuple[Grupo, ...]:
    """Los grupos según el contenido de configuracion.json (lo que devuelve `leer`).

    Sin archivo o sin la clave `grupos`, los dos de antes (LEGADO): así 2026-2
    y los anteriores siguen igual. Con la clave, uno por nombre, en ese orden.
    Lo que no se puede usar se avisa y se arregla sin parar nada: una lista
    vacía o que no es lista da un solo grupo, un nombre vacío queda «Grupo N»
    y pasado el 50 no se leen más.
    """
    if not isinstance(datos, dict) or "grupos" not in datos:
        return LEGADO
    lista = datos["grupos"]
    if not isinstance(lista, list) or not lista:
        if avisar:
            print(f"⚠ {ARCHIVO}: «grupos» no es una lista de nombres: se trabaja con un solo grupo.")
        lista = ["Grupo 1"]
    if len(lista) > MAX_GRUPOS:
        if avisar:
            print(f"⚠ {ARCHIVO}: hay {len(lista)} grupos y el máximo es {MAX_GRUPOS}: "
                  f"se usan los primeros {MAX_GRUPOS}.")
        lista = lista[:MAX_GRUPOS]
    return tuple(Grupo(f"g{i}", f"G{i}", _nombre(n, i)) for i, n in enumerate(lista, 1))


def grupos(semestre_id: str | None = None) -> tuple[Grupo, ...]:
    """Los grupos del semestre, en orden. El primero es el que recibe quien no tiene grupo."""
    return grupos_de(leer(semestre_id))


def es_legado(lista) -> bool:
    """Si son los dos grupos de antes (sin la clave `grupos` en configuracion.json)."""
    return tuple(lista) == LEGADO


def _comparable(texto) -> str:
    return " ".join(str(texto or "").split()).lower()


def resolver(valor, lista) -> Grupo | None:
    """El grupo que dice la columna Grupo de alumnos.csv, o None si está vacía o no es ninguno.

    Vale la clave (`g3`, `G3`; `control`, `tratamiento`) o el nombre, sin
    importar mayúsculas ni espacios de más: el docente puede escribir
    «Grupo 3» a mano. Gemela de resolverGrupo (web/public/grupos.js).
    """
    texto = _comparable(valor)
    if not texto:
        return None
    for g in lista:
        if texto == g.clave:
            return g
    for g in lista:
        if texto == _comparable(g.nombre):
            return g
    return None


def grupo_efectivo(valor, lista) -> Grupo:
    """El grupo con que se le envía: el suyo o, si no tiene uno que exista, el primero."""
    return resolver(valor, lista) or lista[0]


# Un semestre nuevo parte con dos grupos con nombre, aunque la plantilla sea
# de antes (sin la clave `grupos`, con las columnas Control y Tratamiento):
# lo hacen semestre.crear y, en el sitio, el Worker al crear el semestre
# (conGrupos en web/src/index.ts). Control pasa a ser el grupo 1 y
# Tratamiento el 2.
GRUPOS_AL_CREAR = 2
_COLUMNA_DE_ANTES = re.compile(r"(Control|Tratamiento)( Pauta)? P([1-3])")


def con_grupos(datos: dict, n: int = GRUPOS_AL_CREAR) -> dict:
    """configuracion.json con la lista de grupos; si ya la tiene, igual."""
    return datos if "grupos" in datos else {**datos, "grupos": nombres_por_defecto(n)}


def cabecera_con_grupos(columnas: list[str]) -> list[str]:
    """La cabecera de preguntas.csv con las columnas de antes renombradas:
    «Control P1» → «G1 P1», «Tratamiento Pauta P2» → «G2 Pauta P2». Si ya
    tiene las del grupo 1, no se toca."""
    if any(c.strip() in ("G1 P1", "G1 Pauta P1") for c in columnas):
        return list(columnas)

    def nueva(c: str) -> str:
        m = _COLUMNA_DE_ANTES.fullmatch(c.strip())
        if not m:
            return c
        return f"G{1 if m.group(1) == 'Control' else 2}{m.group(2) or ''} P{m.group(3)}"
    return [nueva(c) for c in columnas]
