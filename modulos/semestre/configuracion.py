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
- `verificar_correccion` y `comentario_enfocado` (opcionales, false): las
  pasadas extra de la corrección con rúbrica (modulos/tests/pasadas.py).
  La primera revisa que cada racional cite la respuesta tal cual y nombre el
  nivel que asigna, y pide otra corrección si no; la segunda escribe un
  comentario por alumno con una fortaleza y una mejora elegidas entre sus
  propios niveles. Con la pauta no hacen nada. Ver `pasadas`.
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

Las opciones de abajo son todas opcionales. Sin la clave rige el valor por
defecto, que es lo que el sistema hacía antes de que existiera la opción: un
semestre que no las tiene (2026-2) no cambia en nada. Un valor que no se
entiende se avisa en la salida del trabajo y rige el de defecto. Ver
`OPCIONES` y `opciones_de`.

- `preguntas_por_test` (opcional, 3): cuántas preguntas puede tener una
  instancia de Tests, de 1 a 9. Son las columnas `G1 P1`… `G1 Pauta P9` de
  preguntas.csv que se leen (modulos/tests/preguntas.py). Lo que haya en una
  columna más allá del número no se envía, y se avisa.
- `limite_respuestas_tutoria` (opcional, 4): cuántas veces responde la
  tutoría a un mismo alumno sobre una misma instancia de Tests o tarea, de 1
  a 20 (modulos/tests/tutoria.py). Pasado eso, la duda espera a una persona.
- `tareas_atraso_tolerado` (opcional, 5): minutos que un envío programado de
  Tareas puede salir tarde y seguir contando el plazo desde la hora
  programada, de 0 a 60 (modulos/tareas/enviar.py).
- `tareas_minimo_caracteres` (opcional, 8000): bajo esto, sumando las cuatro
  secciones, una entrega de Tareas se trata como vacía y no se le generan
  preguntas, de 0 a 100000 (modulos/tareas/limpieza_html.py).
- `correo_partes` (opcional): qué partes del correo de corrección de Tests se
  muestran y con qué rótulo, por ejemplo
  `{"respuesta": {"mostrar": false}, "retroalimentacion": {"rotulo": "Comentarios"}}`.
  Una parte que no está se muestra con su rótulo de siempre. Vale para las
  correcciones en JSON (pauta y rúbrica); el HTML de antes sale como lo
  escribió la IA. Ver `PARTES_CORREO` y modulos/tests/correccion.py.

Los criterios de las rúbricas no van acá: tienen su archivo,
`tests_semanales/criterios.json` (modulos/tests/rubrica.py), que la página
edita en Configuración › Tests › Criterios.

La escribe solo la página (Configuración › Tests › Notas y correo, que ya no muestra el
modo: se elige en cada instancia; la corrección, en Configuración › Tests). Un semestre sin el archivo (2026-2 y
anteriores) sigue como siempre: `auto` y `nota`. Los semestres nuevos lo
traen de la plantilla, con `revisar` de respaldo.

Gemela de la lectura: web/public/configuracion.js (leerConfiguracion y
opcionesDe); pruebas/configurabilidad.py compara las dos.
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


# Las pasadas extra de la corrección con rúbrica, en el orden de la página.
PASADAS = ("verificar_correccion", "comentario_enfocado")


def pasadas_de(datos: dict | None) -> tuple[dict[str, bool], list[str]]:
    """({pasada: prendida}, problemas). Solo `true` prende una pasada: sin la
    clave o con otro valor, apagada, como antes de que existieran."""
    datos = datos if isinstance(datos, dict) else {}
    valores, problemas = {}, []
    for clave in PASADAS:
        valor = datos.get(clave)
        if valor is not None and not isinstance(valor, bool):
            problemas.append(f"{clave} «{valor}» no es true ni false: queda apagada")
        valores[clave] = valor is True
    return valores, problemas


def pasadas(semestre_id: str | None = None) -> dict[str, bool]:
    """Qué pasadas extra hace la corrección con rúbrica. Sin archivo o sin las claves, ninguna."""
    try:
        datos = leer(semestre_id)
    except RuntimeError:
        datos = None
    valores, problemas = pasadas_de(datos)
    for p in problemas:
        print(f"⚠ {ARCHIVO}: {p}.")
    return valores


# ---------------------------------------------------------------- las opciones del semestre
# Gemelas en web/public/configuracion.js (OPCIONES, opcionesDe); el Worker
# valida lo mismo al guardar (web/src/configuracion.ts).

# clave -> (por defecto, mínimo, máximo). El de defecto es lo de siempre.
OPCIONES = {
    "preguntas_por_test": (3, 1, 9),
    "limite_respuestas_tutoria": (4, 1, 20),
    "tareas_atraso_tolerado": (5, 0, 60),
    "tareas_minimo_caracteres": (8000, 0, 100000),
}
MAX_PREGUNTAS_POR_TEST = OPCIONES["preguntas_por_test"][2]

# Las partes del correo de corrección que se pueden ocultar o renombrar, con
# su rótulo de siempre. El del título depende de con qué se corrige.
PARTES_CORREO = {
    "titulo": "",  # «EVALUACIÓN SEGÚN PAUTA» o «EVALUACIÓN SEGÚN RÚBRICA»
    "respuesta": "RESPUESTA",
    "evaluacion": "EVALUACIÓN",
    "justificacion": "JUSTIFICACIÓN",
    "puntaje_total": "PUNTAJE TOTAL",
    "originalidad": "ORIGINALIDAD",
    "justificacion_originalidad": "JUSTIFICACIÓN ORIGINALIDAD",
    "retroalimentacion": "RETROALIMENTACIÓN",
}
MAX_ROTULO = 60


def _entero(datos: dict, clave: str, problemas: list[str]) -> int:
    """El valor de una opción entera, o el de defecto si no está o no se entiende."""
    defecto, minimo, maximo = OPCIONES[clave]
    valor = datos.get(clave)
    if valor is None:
        return defecto
    n = None
    if isinstance(valor, bool):
        n = None
    elif isinstance(valor, int):
        n = valor
    elif isinstance(valor, float) and valor.is_integer():
        n = int(valor)
    elif isinstance(valor, str) and re.fullmatch(r"\s*\d{1,6}\s*", valor):
        n = int(valor)
    if n is None or not minimo <= n <= maximo:
        problemas.append(f"{clave} «{valor}» no es un número entero de {minimo} a {maximo}: rige {defecto}")
        return defecto
    return n


def _rotulo(valor) -> str | None:
    """Un rótulo limpio (espacios de más fuera), o None si no sirve."""
    if not isinstance(valor, str):
        return None
    texto = " ".join(valor.split())
    return texto if len(texto) <= MAX_ROTULO and not re.search(r"[<>\u0000-\u001f]", texto) else None


def _partes(crudo, problemas: list[str]) -> dict[str, dict]:
    """{parte: {"mostrar": bool, "rotulo": str}} con todas las partes; "" es el rótulo de siempre."""
    salida = {p: {"mostrar": True, "rotulo": ""} for p in PARTES_CORREO}
    if crudo is None:
        return salida
    if not isinstance(crudo, dict):
        problemas.append("correo_partes no es un objeto: el correo sale con todas sus partes")
        return salida
    for parte, valor in crudo.items():
        if parte not in PARTES_CORREO:
            problemas.append(f"correo_partes: «{parte}» no es una parte del correo")
            continue
        if not isinstance(valor, dict):
            problemas.append(f"correo_partes.{parte} no es un objeto: se muestra como siempre")
            continue
        mostrar = valor.get("mostrar", True)
        if not isinstance(mostrar, bool):
            problemas.append(f"correo_partes.{parte}.mostrar no es true ni false: se muestra")
            mostrar = True
        rotulo = valor.get("rotulo", "")
        limpio = _rotulo(rotulo if rotulo is not None else "")
        if limpio is None:
            problemas.append(f"correo_partes.{parte}.rotulo no sirve (texto de hasta {MAX_ROTULO} "
                             "caracteres, sin < ni >): va el de siempre")
            limpio = ""
        salida[parte] = {"mostrar": mostrar, "rotulo": limpio}
    return salida


def opciones_de(datos: dict | None) -> tuple[dict, list[str]]:
    """Las opciones según el contenido de configuracion.json: ({clave: valor}, problemas).

    Sin archivo (None) o sin una clave, su valor por defecto. `problemas`
    dice qué no se entendió; lo que no se entiende toma el de defecto.
    Gemela de opcionesDe (web/public/configuracion.js).
    """
    datos = datos if isinstance(datos, dict) else {}
    problemas: list[str] = []
    valores: dict = {clave: _entero(datos, clave, problemas) for clave in OPCIONES}
    valores["correo_partes"] = _partes(datos.get("correo_partes"), problemas)
    return valores, problemas


def _opcion(clave: str, semestre_id: str | None):
    try:
        datos = leer(semestre_id)
    except RuntimeError:
        # Sin semestre activo (una herramienta o una prueba que lee un archivo
        # suelto): lo de siempre.
        datos = None
    valores, problemas = opciones_de(datos)
    for p in problemas:
        if p.startswith(clave):
            print(f"⚠ {ARCHIVO}: {p}.")
    return valores[clave]


def preguntas_por_test(semestre_id: str | None = None) -> int:
    """Cuántas preguntas puede tener una instancia de Tests. Sin la clave, 3."""
    return _opcion("preguntas_por_test", semestre_id)


def limite_respuestas_tutoria(semestre_id: str | None = None) -> int:
    """Cuántas veces responde la tutoría a un alumno por instancia o tarea. Sin la clave, 4."""
    return _opcion("limite_respuestas_tutoria", semestre_id)


def tareas_atraso_tolerado(semestre_id: str | None = None) -> int:
    """Minutos que un envío programado de Tareas puede atrasarse. Sin la clave, 5."""
    return _opcion("tareas_atraso_tolerado", semestre_id)


def tareas_minimo_caracteres(semestre_id: str | None = None) -> int:
    """Caracteres bajo los que una entrega de Tareas cuenta como vacía. Sin la clave, 8000."""
    return _opcion("tareas_minimo_caracteres", semestre_id)


def correo_partes(semestre_id: str | None = None) -> dict[str, dict]:
    """Qué partes del correo de corrección se muestran y con qué rótulo. Sin la clave, todas y como siempre."""
    return _opcion("correo_partes", semestre_id)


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
_COLUMNA_DE_ANTES = re.compile(r"(Control|Tratamiento)( Pauta)? P([1-9])")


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
