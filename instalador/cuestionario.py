"""
El cuestionario del instalador: qué quiere hacer el profesor con la plataforma.

Está escrito como datos. Cada pregunta tiene un tipo (una opción, varias,
número, porcentaje, hora o texto corto), sus límites y cuándo se pregunta, y
tres funciones bastan para mostrarla en cualquier interfaz:

- `aplica(pregunta, respuestas)`: si se pregunta, según lo ya respondido;
- `ficha(pregunta, respuestas)`: lo que hay que mostrar, como un diccionario
  que se puede pasar a JSON, con el valor por defecto ya calculado y los
  textos que dependen de otras respuestas (`VARIANTES`) ya elegidos;
- `validar(pregunta, texto, respuestas)`: el valor normalizado, o el error.

La terminal (`Preguntador.responder`, en instalador/comun.py) usa solo eso.
Una interfaz gráfica puede hacer lo mismo con `describir()` y `validar()`.
Ninguna respuesta es texto libre que interprete la IA: las opciones son
cerradas y los números y las horas se validan aquí.

Las respuestas quedan en el .env (CUESTIONARIO_*) y se traducen en:
- parámetros del sitio (tabla `parametros` de D1): qué partes del sitio se
  muestran (MODULOS), la tutoría diaria y su hora, el reparto en grupos del
  experimento y el rango de notas de Tareas;
- la plantilla de semestre: `configuracion.json` (con qué se corrige: pauta
  o rúbrica, y con el experimento, cuántos grupos tiene cada semestre al
  crearse), `escala_notas.json` (con cómo se llama el número: nota,
  porcentaje o puntaje) y los correos de la pregunta y de la corrección (sin
  nota, no prometen una);
- la lista de «Lo que sigue» al final de la instalación.

Todo se cambia después en la página. Los semestres que ya existen no cambian:
cada uno guarda su configuración.

Antes de prometer algo en una pregunta hay que comprobarlo en el código: el
texto es lo que el profesor va a esperar del sistema.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from modulos import escala as _escala
from modulos.semestre import configuracion as _configuracion

from .plantilla import PLANTILLA

PREFIJO = "CUESTIONARIO_"
PARAMETROS = "Configuración › IA › Parámetros"

# Los tipos de pregunta.
UNA = "una"
VARIAS = "varias"
NUMERO = "numero"
PORCENTAJE = "porcentaje"
HORA = "hora"
TEXTO = "texto"
TIPOS = (UNA, VARIAS, NUMERO, PORCENTAJE, HORA, TEXTO)


@dataclass(frozen=True)
class Opcion:
    clave: str
    titulo: str
    detalle: str = ""


@dataclass(frozen=True)
class Condicion:
    """Lo que tiene que valer una respuesta anterior. Una pregunta que no se
    hizo (porque no tocaba) no cumple ninguna condición."""
    clave: str
    en: tuple[str, ...] = ()         # la respuesta, o una de ellas si son varias, está aquí
    mayor_que: float | None = None   # la respuesta es un número mayor que este

    def cumple(self, respuestas: dict) -> bool:
        valor = respuestas.get(self.clave)
        if valor in (None, "", ()):
            return False
        if self.en:
            valores = valor if isinstance(valor, tuple) else (valor,)
            return any(v in self.en for v in valores)
        if self.mayor_que is not None:
            return Decimal(str(valor)) > Decimal(str(self.mayor_que))
        return True

    def como_dict(self) -> dict:
        return {"clave": self.clave, "en": list(self.en), "mayor_que": self.mayor_que}


@dataclass(frozen=True)
class Pregunta:
    clave: str                      # va al .env como CUESTIONARIO_<CLAVE>
    tipo: str
    texto: str
    corto: str                      # cómo se nombra en el resumen
    nota: str = ""                  # lo que conviene saber antes de responder
    opciones: tuple[Opcion, ...] = ()
    defecto: str = ""               # lo que toma Enter, ya normalizado ("": no hay)
    minimo: float | None = None
    maximo: float | None = None
    decimales: int = 0              # los que acepta un número
    unidad: str = ""
    largo: int = 80                 # el máximo de un texto corto
    sobre: str = ""                 # el número tiene que ser mayor que esta respuesta
    bajo: str = ""                  # y menor que esta otra
    en_punto: bool = False          # una hora sin minutos (18:00)
    # Se pregunta si se cumple alguno de los grupos (todas las condiciones del
    # grupo). Vacío: siempre.
    cuando: tuple[tuple[Condicion, ...], ...] = ()

    def opcion(self, clave: str) -> Opcion | None:
        return next((o for o in self.opciones if o.clave == clave), None)


def usa(*usos: str) -> Condicion:
    return Condicion("usos", en=usos)


def es(clave: str, *valores: str) -> Condicion:
    return Condicion(clave, en=valores)


# Hay que marcar al menos uno de estos.
BASE = ("tests", "tareas")
# Los que trabajan sobre las respuestas de Tests (requiere: "tests" en web/public/modulos.js).
SOBRE_TESTS = ("seguimiento", "analisis", "experimento")

PREGUNTAS: tuple[Pregunta, ...] = (
    Pregunta(
        "usos", VARIAS, "¿Qué quiere hacer con la plataforma? Puede marcar varias.", "Qué va a usar",
        opciones=(
            Opcion("tests", "Tests por correo",
                   "Usted envía preguntas al correo de cada alumno y la IA corrige las respuestas. Después "
                   "elige si llevan nota y cómo se corrigen."),
            Opcion("tareas", "Tareas grupales",
                   "Cada integrante recibe una pregunta sobre la entrega de su grupo y la IA corrige su respuesta."),
            Opcion("seguimiento", "Seguir el avance",
                   "El resumen del curso en Resultados y un resumen de cada test escrito por la IA."),
            Opcion("analisis", "Analizar las respuestas",
                   "Originalidad de cada respuesta, correlaciones y descarga de los datos."),
            Opcion("experimento", "Experimento con grupos",
                   "El curso se divide al azar en grupos, que pueden recibir versiones distintas de la pregunta."),
        ),
        nota="No lee archivos adjuntos ni se conecta con otras plataformas: la lista de alumnos y las "
             f"entregas se suben desde la página. Lo que no marque queda oculto y se activa en {PARAMETROS}.",
    ),
    Pregunta(
        "con_nota", UNA, "En Tests, ¿llevan nota?", "Nota",
        opciones=(
            Opcion("si", "Con nota", "El sistema calcula la calificación con la escala que elija."),
            Opcion("no", "Sin nota",
                   "Para estudiar cómo responde un grupo: cada persona recibe solo comentarios y usted ve el "
                   "logro y el análisis en Resultados."),
        ),
        defecto="si", cuando=((usa("tests"),),),
    ),
    Pregunta(
        "correccion", UNA, "En Tests, ¿cómo se corrigen las respuestas?", "Corrección",
        opciones=(
            Opcion("pauta", "Con pauta", "La IA pone de 0 a 3 puntos a cada pregunta según su pauta."),
            Opcion("rubrica", "Con rúbrica",
                   "La IA califica cada criterio en cinco niveles con la rúbrica de la pregunta. Una instancia "
                   "con alguna rúbrica sin aprobar no se corrige."),
        ),
        nota="Una u otra, nunca las dos. Se cambia en Configuración › Tests › Corrección.",
        defecto="pauta", cuando=((usa("tests"),),),
    ),
    Pregunta(
        "autor_rubrica", UNA, "¿Quién escribe la rúbrica de cada pregunta?", "Rúbricas",
        opciones=(
            Opcion("ia", "La genera la IA y usted la revisa", "Usted la aprueba tal cual o la cambia antes."),
            Opcion("docente", "La escribe usted", "En Configuración › Tests › Rúbricas, con «Escribir manualmente»."),
        ),
        defecto="ia", cuando=((es("correccion", "rubrica"),),),
    ),
    Pregunta(
        "pasadas", UNA, "Con rúbrica, ¿cuántas veces pasa la IA por cada respuesta?", "Pasadas de la IA",
        opciones=(
            Opcion("una", "Una vez",
                   "La IA corrige cada pregunta en una llamada: un nivel y un racional por criterio."),
            Opcion("revisada", "Una vez, y el sistema revisa la corrección",
                   "El sistema comprueba que las citas del racional estén tal cual en la respuesta y que el "
                   "nivel que nombra sea el que asigna. Si algo falla, la IA corrige de nuevo con el problema a "
                   "la vista; si sigue, la corrección espera su revisión con un aviso."),
            Opcion("comentario", "Revisada, y además un comentario enfocado",
                   "Otra pasada escribe para cada alumno un comentario corto con una fortaleza y una mejora, "
                   "elegidas entre sus propios criterios más altos y más bajos, con citas de su respuesta que el "
                   "sistema comprueba. Va al final del correo."),
        ),
        nota="Cada pasada extra es una llamada más a la IA. Se cambia en Configuración › Tests › Corrección.",
        defecto="revisada", cuando=((es("correccion", "rubrica"),),),
    ),
    Pregunta(
        "revision", UNA, "En Tests, ¿quién decide cuándo le llega la corrección al alumno?", "Correcciones",
        opciones=(
            Opcion("revisar", "Yo apruebo cada corrección",
                   "Las correcciones esperan en Tests › Revisar. Ahí lee cada una, la cambia si "
                   "hace falta y decide si se envía: ninguna corrección llega al alumno sin su "
                   "visto bueno."),
            Opcion("primero", "Apruebo las primeras semanas y después las suelto",
                   "Parte igual que la anterior. Cuando confíe en la pauta, en Configuración › "
                   "Tests › Preguntas cambia las semanas que siguen a «el feedback se envía automáticamente»."),
            Opcion("auto", "Salen solas",
                   "El alumno recibe su corrección apenas la IA termina. Usted las ve después en "
                   "Resultados, y puede corregir una nota manualmente, con aviso al alumno."),
        ),
        nota="Cada semana puede tener su propio modo: lo que elija aquí es el punto de partida.",
        defecto="revisar", cuando=((usa("tests"),),),
    ),
    Pregunta(
        "calificacion", UNA, "En Tests, ¿cómo se califica?", "Calificación",
        opciones=(
            Opcion("nota", "Con nota", "Usted elige la nota mínima, la máxima y la exigencia."),
            Opcion("porcentaje", "Con porcentaje", "De 0 a 100, según el puntaje logrado."),
            Opcion("puntaje", "Con puntaje", "De 0 al puntaje máximo que elija, según lo logrado."),
        ),
        nota="La IA califica cada pregunta y el sistema calcula la calificación con esta escala.",
        defecto="nota", cuando=((es("con_nota", "si"),),),
    ),
    Pregunta("nota_min", NUMERO, "Nota mínima", "Nota mínima", defecto="1.0", minimo=0, maximo=1000,
             decimales=1, cuando=((es("calificacion", "nota"),), (usa("tareas"),))),
    Pregunta("nota_max", NUMERO, "Nota máxima", "Nota máxima", defecto="7.0", minimo=0, maximo=1000,
             decimales=1, sobre="nota_min", cuando=((es("calificacion", "nota"),), (usa("tareas"),))),
    Pregunta("exigencia", PORCENTAJE, "Exigencia", "Exigencia", unidad="%", defecto="60", minimo=0, maximo=99,
             nota="El porcentaje del puntaje con que se llega a la nota de aprobación. Con 0 la nota sube "
                  "pareja de la mínima a la máxima.",
             cuando=((es("calificacion", "nota"),),)),
    Pregunta("aprobacion", NUMERO, "Nota de aprobación", "Nota de aprobación", decimales=1,
             sobre="nota_min", bajo="nota_max",
             cuando=((es("calificacion", "nota"), Condicion("exigencia", mayor_que=0)),)),
    Pregunta("puntaje_max", NUMERO, "Puntaje máximo", "Puntaje máximo", defecto="10", minimo=1, maximo=1000,
             cuando=((es("calificacion", "puntaje"),),)),
    Pregunta(
        "correo", UNA, "En Tests, ¿qué números ve el alumno en el correo de su corrección?", "El correo muestra",
        opciones=(
            Opcion("nota", "El puntaje de cada pregunta, el total y la calificación"),
            Opcion("puntajes", "Solo el puntaje de cada pregunta"),
            Opcion("nada", "Ningún número", "Solo los comentarios."),
        ),
        nota="La calificación se calcula y se guarda igual: esto decide solo lo que dice el correo.",
        defecto="nota", cuando=((es("con_nota", "si"),),),
    ),
    # Estos textos son los de Tests. Con Tareas cambian (_tutoria_segun_usos).
    Pregunta(
        "tutoria", UNA, "Si un alumno responde preguntando por su corrección, ¿qué hace la tutoría?", "Tutoría",
        opciones=(
            Opcion("diaria", "Responde sola una vez al día, a la hora que elija",
                   "Contesta con la pauta, la respuesta del alumno y la corrección a la vista."),
            Opcion("manual", "Responde cuando yo la lance", "Desde Tests › Responder dudas."),
            Opcion("nunca", "No la voy a usar",
                   "Las dudas quedan en el correo del curso para que las responda usted."),
        ),
        nota="La tutoría nunca cambia una nota, y deja de responder a las 4 vueltas con un alumno en el mismo test.",
        defecto="manual", cuando=((usa("tests"),), (usa("tareas"),)),
    ),
    Pregunta("tutoria_hora", HORA, "¿A qué hora responde? (hora de Chile)", "Hora de la tutoría",
             defecto="18:00", en_punto=True, cuando=((es("tutoria", "diaria"),),)),
    Pregunta("n_grupos", NUMERO, "En el experimento, ¿en cuántos grupos se divide el curso?", "Grupos",
             defecto=str(_configuracion.GRUPOS_AL_CREAR), minimo=2, maximo=_configuracion.MAX_GRUPOS,
             nota="Parten como «Grupo 1», «Grupo 2»… Los nombres y el número se cambian en cada semestre, en "
                  f"{PARAMETROS} › Grupos.",
             cuando=((usa("experimento"),),)),
)
POR_CLAVE = {p.clave: p for p in PREGUNTAS}

# Las partes del sitio que se ocultan si no se usan (parámetro MODULOS), con el
# nombre de Configuración › IA › Parámetros › Módulos activos
# (web/public/modulos.js), en el orden del sitio. Sin el parámetro el sitio
# muestra todo, como IN5162.
MODULOS = {"tests": "Tests por correo", "tareas": "Tareas grupales", "seguimiento": "Seguir el avance",
           "analisis": "Analizar las respuestas", "experimento": "Experimento con grupos",
           "criterio": "Afinar la pauta", "rubricas": "Rúbricas por criterio"}
# Qué partes del sitio prende cada uso.
MODULOS_DE_USO = {
    "tests": ("tests",),
    "tareas": ("tareas",),
    "seguimiento": ("seguimiento",),
    "analisis": ("analisis",),
    "experimento": ("experimento",),
}
# Con Tests, la herramienta de la forma de corregir: afinar la pauta (Probar
# criterio) o las rúbricas. Nadie la marca; en el sitio va con la corrección
# del semestre (conCorreccion en web/public/modulos.js).
MODULOS_DE_CORRECCION = {"pauta": "criterio", "rubrica": "rubricas"}
# Sin nota, el seguimiento y el análisis: es lo que se mira.
MODULOS_SIN_NOTA = ("seguimiento", "analisis")

# Sin nota los correos de la plantilla no prometen una. Cada frase tiene que
# estar tal cual en la plantilla: pruebas/instalador.py lo revisa.
SIN_NOTA = {
    "tests_semanales/prompts/correo_pregunta.md": (
        ("que te pondrá una nota preliminar en la escala de {ESCALA} y que evaluará",
         "que te mandará comentarios sobre ellas y que evaluará"),
    ),
}
# Con un correo sin números, la encuesta del final tampoco pide uno.
SIN_NUMEROS = {
    "tests_semanales/prompts/correo_correccion.md": (
        ("cuéntanos del 1 al 7 qué te pareció esta corrección", "cuéntanos qué te pareció esta corrección"),
    ),
}

# ---------------------------------------------------------------- reglas


def _lista(nombres: list[str], y: str = "y") -> str:
    return nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + f" {y} " + nombres[-1]


def _titulo_uso(clave: str) -> str:
    return POR_CLAVE["usos"].opcion(clave).titulo


def _revisar_usos(usos, respuestas) -> str | None:
    marcados = set(usos)
    sueltos = [_titulo_uso(u) for u in SOBRE_TESTS if u in marcados]
    if sueltos and "tests" not in marcados:
        verbo = "trabaja" if len(sueltos) == 1 else "trabajan"
        return (f"{_lista(sueltos)} {verbo} sobre las respuestas de los tests: marque también "
                f"{_titulo_uso('tests')}.")
    if not marcados & set(BASE):
        return f"Marque {_lista([_titulo_uso(u) for u in BASE], 'o')}: lo demás trabaja sobre sus respuestas."
    return None


def _revisar_nota_min(valor, respuestas) -> str | None:
    # NOTA_MIN de Tareas: lo que acepta el Worker (PARAMETROS en web/src/index.ts).
    if "tareas" in respuestas.get("usos", ()) and not Decimal("1") <= Decimal(valor) <= Decimal("6.9"):
        return "En Tareas la nota mínima va de 1,0 a 6,9."
    return None


def _revisar_nota_max(valor, respuestas) -> str | None:
    if "tareas" in respuestas.get("usos", ()) and Decimal(valor) > 10:
        return "En Tareas la nota máxima llega hasta 10,0."
    return None


# Reglas que dependen de otras respuestas y no caben en los campos de Pregunta.
REGLAS = {"usos": _revisar_usos, "nota_min": _revisar_nota_min, "nota_max": _revisar_nota_max}


def _aprobacion_por_defecto(respuestas) -> str:
    """La nota del medio: 4,0 entre 1,0 y 7,0."""
    try:
        medio = (Decimal(respuestas["nota_min"]) + Decimal(respuestas["nota_max"])) / 2
    except (KeyError, InvalidOperation):
        return "4.0"
    return str(medio.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


# Valores por defecto que salen de otras respuestas.
DEFECTOS = {"aprobacion": _aprobacion_por_defecto}


def _tutoria_segun_usos(pregunta: Pregunta, respuestas: dict) -> Pregunta:
    """La tutoría responde las dudas sobre la corrección de Tests y, si el curso
    usa Tareas, también las del feedback de cada tarea: el mismo trabajo
    (modulos/tests/tutoria.py), con el mismo tope de vueltas. Con Tests se
    lanza desde Tests › Responder dudas; sin Tests, desde Tareas (web/public/
    tareas.js). Las claves de las opciones no cambian: solo los textos."""
    usos = respuestas.get("usos", ())
    if "tareas" not in usos:
        return pregunta
    diaria, manual, nunca = pregunta.opciones
    if "tests" in usos:
        return replace(
            pregunta,
            texto="Si un alumno responde preguntando por su corrección en Tests o por el feedback de su tarea, "
                  "¿qué hace la tutoría?",
            opciones=(diaria, replace(manual, detalle="Desde Tests › Responder dudas, que atiende también "
                                                      "las de Tareas."), nunca),
            nota="La tutoría nunca cambia una nota, y deja de responder a las 4 vueltas con un alumno en el "
                 "mismo test o la misma tarea.")
    return replace(
        pregunta,
        texto="Si un alumno responde preguntando por el feedback de su tarea, ¿qué hace la tutoría?",
        opciones=(replace(diaria, detalle="Contesta con la pregunta, su pauta, la respuesta del alumno y el "
                                          "feedback a la vista."),
                  replace(manual, detalle="Desde Tareas › Responder dudas."), nunca),
        nota="La tutoría nunca cambia una nota, y deja de responder a las 4 vueltas con un alumno en la "
             "misma tarea.")


# Textos que dependen de otras respuestas.
VARIANTES = {"tutoria": _tutoria_segun_usos}

# ---------------------------------------------------------------- lo que usa una interfaz


def vigente(pregunta: Pregunta, respuestas: dict) -> Pregunta:
    """La pregunta con los textos que tocan según lo ya respondido."""
    adaptar = VARIANTES.get(pregunta.clave)
    return adaptar(pregunta, respuestas) if adaptar else pregunta


def aplica(pregunta: Pregunta, respuestas: dict) -> bool:
    """Si la pregunta se hace, con lo ya respondido."""
    return not pregunta.cuando or any(all(c.cumple(respuestas) for c in grupo) for grupo in pregunta.cuando)


def defecto(pregunta: Pregunta, respuestas: dict) -> str:
    """Lo que toma Enter, normalizado (como se guarda)."""
    calcular = DEFECTOS.get(pregunta.clave)
    return calcular(respuestas) if calcular else pregunta.defecto


def mostrar(pregunta: Pregunta, valor, unidad: bool = True) -> str:
    """Un valor como lo lee una persona: «1,0», «60 %», el título de la opción."""
    if valor in (None, "", ()):
        return ""
    if pregunta.tipo == UNA:
        o = pregunta.opcion(valor)
        return o.titulo if o else str(valor)
    if pregunta.tipo == VARIAS:
        return "; ".join(pregunta.opcion(v).titulo for v in valor)
    if pregunta.tipo in (NUMERO, PORCENTAJE):
        return str(valor).replace(".", ",") + (f" {pregunta.unidad}" if unidad and pregunta.unidad else "")
    return str(valor)


def ficha(pregunta: Pregunta, respuestas: dict | None = None) -> dict:
    """Lo que una interfaz necesita para mostrar la pregunta, sin objetos de Python.

    `defecto` va como se guarda («1.0») y `defecto_texto` como se escribe
    («1,0»); `validar` acepta los dos."""
    respuestas = respuestas or {}
    pregunta = vigente(pregunta, respuestas)
    d = defecto(pregunta, respuestas)
    return {
        "clave": pregunta.clave, "tipo": pregunta.tipo, "texto": pregunta.texto, "corto": pregunta.corto,
        "nota": pregunta.nota,
        "opciones": [{"clave": o.clave, "titulo": o.titulo, "detalle": o.detalle} for o in pregunta.opciones],
        "defecto": d, "defecto_texto": mostrar(pregunta, d, unidad=False) if pregunta.tipo not in (UNA, VARIAS) else d,
        "minimo": pregunta.minimo, "maximo": pregunta.maximo, "decimales": pregunta.decimales,
        "unidad": pregunta.unidad, "largo": pregunta.largo if pregunta.tipo == TEXTO else None,
        "sobre": pregunta.sobre or None, "bajo": pregunta.bajo or None, "en_punto": pregunta.en_punto,
        "cuando": [[c.como_dict() for c in grupo] for grupo in pregunta.cuando],
        "aplica": aplica(pregunta, respuestas),
    }


def describir(respuestas: dict | None = None) -> list[dict]:
    """El cuestionario entero, como datos: lo que muestra una interfaz gráfica."""
    return [ficha(p, respuestas) for p in PREGUNTAS]


def _numero_texto(x: Decimal, decimales: int) -> str:
    return f"{x:.{decimales}f}".replace(".", ",")


def validar(pregunta: Pregunta, texto, respuestas: dict | None = None) -> tuple[object, str | None]:
    """(valor normalizado, None) o (None, error). Vacío toma el valor por defecto.

    Los valores normalizados son los que se guardan: la clave de la opción
    (una), una tupla de claves en el orden de las opciones (varias), el
    número con punto y sus decimales («1.0», «60»), la hora «18:00» o el texto.
    """
    respuestas = respuestas or {}
    if isinstance(texto, (list, tuple)):
        texto = ",".join(texto)
    texto = str(texto or "").strip() or defecto(pregunta, respuestas)
    if not texto:
        return None, ("Marque al menos una." if pregunta.tipo == VARIAS else
                      "Elija una." if pregunta.tipo == UNA else "Falta este dato.")
    valor, error = _VALIDAR[pregunta.tipo](pregunta, texto, respuestas)
    if error:
        return None, error
    regla = REGLAS.get(pregunta.clave)
    error = regla(valor, respuestas) if regla else None
    return (None, error) if error else (valor, None)


def _validar_una(p: Pregunta, texto: str, respuestas: dict):
    if p.opcion(texto):
        return texto, None
    return None, f"Elija una de estas: {', '.join(o.clave for o in p.opciones)}."


def _validar_varias(p: Pregunta, texto: str, respuestas: dict):
    claves = {c.strip() for c in texto.split(",") if c.strip()}
    malas = [c for c in claves if not p.opcion(c)]
    if malas:
        return None, f"No conozco {', '.join(sorted(malas))}."
    return tuple(o.clave for o in p.opciones if o.clave in claves), None


def _validar_numero(p: Pregunta, texto: str, respuestas: dict):
    limpio = texto.removesuffix("%").strip() if p.tipo == PORCENTAJE else texto
    # isascii: «٣».isdigit() también es True.
    if not limpio.isascii() or not re.fullmatch(r"-?\d+(?:[.,]\d+)?", limpio):
        ejemplo = defecto(p, respuestas) or "4"
        return None, f"Escriba un número, como {ejemplo.replace('.', ',')}."
    x = Decimal(limpio.replace(",", "."))
    paso = Decimal(1).scaleb(-p.decimales)
    if x != x.quantize(paso):
        return None, "Sin decimales." if p.decimales == 0 else (
            "Con un decimal como máximo." if p.decimales == 1 else f"Con {p.decimales} decimales como máximo.")
    x = x.quantize(paso)
    minimo = None if p.minimo is None else Decimal(str(p.minimo))
    maximo = None if p.maximo is None else Decimal(str(p.maximo))
    if (minimo is not None and x < minimo) or (maximo is not None and x > maximo):
        u = f" {p.unidad}" if p.unidad else ""
        if minimo is None or maximo is None:
            return None, (f"Como mínimo {_numero_texto(minimo, p.decimales)}{u}." if maximo is None
                          else f"Como máximo {_numero_texto(maximo, p.decimales)}{u}.")
        return None, f"Va de {_numero_texto(minimo, p.decimales)} a {_numero_texto(maximo, p.decimales)}{u}."
    for otra, mayor in ((p.sobre, True), (p.bajo, False)):
        ref = respuestas.get(otra) if otra else None
        if ref in (None, ""):
            continue
        ref = Decimal(str(ref))
        if (x <= ref) if mayor else (x >= ref):
            return None, (f"Tiene que ser {'mayor' if mayor else 'menor'} que la "
                          f"{POR_CLAVE[otra].corto.lower()} ({_numero_texto(ref, POR_CLAVE[otra].decimales)}).")
    return f"{x:.{p.decimales}f}", None


def _validar_hora(p: Pregunta, texto: str, respuestas: dict):
    m = re.fullmatch(r"(\d{1,2})(?:[:.](\d{2}))?\s*(?:h|hrs?\.?)?", texto.lower())
    if not m or not texto.isascii() or int(m.group(1)) > 23 or int(m.group(2) or 0) > 59:
        return None, "Escriba una hora del día, como 18:00."
    if p.en_punto and int(m.group(2) or 0):
        return None, "Solo horas en punto, como 18:00."
    return f"{int(m.group(1)):02d}:{int(m.group(2) or 0):02d}", None


def _validar_texto(p: Pregunta, texto: str, respuestas: dict):
    if len(texto) > p.largo:
        return None, f"Hasta {p.largo} caracteres."
    if any(ord(c) < 32 or ord(c) == 127 for c in texto):
        return None, "Sin saltos de línea ni caracteres de control."
    return texto, None


_VALIDAR = {UNA: _validar_una, VARIAS: _validar_varias, NUMERO: _validar_numero,
            PORCENTAJE: _validar_numero, HORA: _validar_hora, TEXTO: _validar_texto}


def al_env(valor) -> str:
    return ",".join(valor) if isinstance(valor, tuple) else str(valor or "")


# ---------------------------------------------------------------- las respuestas


class Perfil:
    """Las respuestas, y lo que significan para la instalación."""

    def __init__(self, respuestas: dict):
        self.respuestas = respuestas

    @classmethod
    def desde_env(cls, env) -> Perfil | None:
        """Las respuestas guardadas, o None si falta alguna o alguna no sirve."""
        respuestas: dict = {}
        for p in PREGUNTAS:
            if not aplica(p, respuestas):
                continue
            texto = env.get(PREFIJO + p.clave.upper())
            if not texto:
                return None
            valor, error = validar(p, texto, respuestas)
            if error:
                return None
            respuestas[p.clave] = valor
        return cls(respuestas)

    def guardar(self, env) -> None:
        for p in PREGUNTAS:
            if p.clave in self.respuestas or env.get(PREFIJO + p.clave.upper()):
                env.set(PREFIJO + p.clave.upper(), al_env(self.respuestas.get(p.clave)))

    def usa(self, uso: str) -> bool:
        return uso in self.respuestas.get("usos", ())

    def una(self, clave: str) -> str:
        return str(self.respuestas.get(clave) or "")

    def _decimal(self, clave: str) -> Decimal:
        return Decimal(self.una(clave))

    def sin_nota(self) -> bool:
        """Tests sin nota: el logro en porcentaje, que la persona no ve."""
        return self.usa("tests") and self.una("con_nota") == "no"

    def correccion(self) -> str:
        """pauta o rubrica (configuracion.json, «correccion»)."""
        return "rubrica" if self.una("correccion") == "rubrica" else "pauta"

    def pasadas(self) -> list[str]:
        """Las pasadas extra que se prenden en configuracion.json (solo con rúbrica)."""
        if self.correccion() != "rubrica":
            return []
        return {"revisada": ["verificar_correccion"],
                "comentario": ["verificar_correccion", "comentario_enfocado"]}.get(self.una("pasadas"), [])

    # ---------------------------------------------------- lo que configura

    def modulos(self) -> list[str]:
        """Las partes del sitio que se ven, en el orden del sitio."""
        prendidos = {m for u in self.respuestas.get("usos", ()) for m in MODULOS_DE_USO[u]}
        if self.usa("tests"):
            prendidos.add(MODULOS_DE_CORRECCION[self.correccion()])
            if self.sin_nota():
                prendidos.update(MODULOS_SIN_NOTA)
        return [m for m in MODULOS if m in prendidos]

    def calificacion(self) -> str:
        """nota, porcentaje o puntaje. Sin nota, el logro queda en porcentaje: el alumno no lo ve."""
        return "porcentaje" if self.sin_nota() else self.una("calificacion")

    def escala(self) -> dict:
        """escala_notas.json de Tests (modulos/escala.py)."""
        cal = self.calificacion()
        e = {"tipo": _escala.LINEAL, "minima": 0.0, "maxima": 100.0, "decimales": 0,
             "aprobacion": None, "exigencia": None, "puntaje_maximo_pregunta": 3, "calificacion": cal}
        if cal == "nota":
            e.update(minima=float(self._decimal("nota_min")), maxima=float(self._decimal("nota_max")), decimales=1)
            if self.una("exigencia") and self._decimal("exigencia") > 0:
                e.update(tipo=_escala.DOS_TRAMOS, aprobacion=float(self._decimal("aprobacion")),
                         exigencia=float(self._decimal("exigencia") / 100))
        elif cal == "puntaje":
            e.update(maxima=float(self._decimal("puntaje_max")), decimales=1)
        _escala.desde_dict(e)  # ValueError si no sirve: validar() lo evita
        return e

    def parametros(self) -> dict[str, str]:
        """Los parámetros del sitio (tabla `parametros` de D1). MODULOS deja a
        la vista solo lo que se marcó; ocultar no borra nada."""
        diaria = self.una("tutoria") == "diaria"
        p = {"MODULOS": ",".join(self.modulos()), "TUTORIA_AUTOMATICA": "true" if diaria else "false"}
        if diaria:
            p["TUTORIA_HORA"] = self.una("tutoria_hora")
        p["GRUPO_CONTROL_TRATAMIENTO"] = "true" if self.usa("experimento") else "false"
        if self.usa("tareas"):
            p["NOTA_MIN"] = self.una("nota_min")
            p["NOTA_MAX"] = self.una("nota_max")
        return p

    def archivos(self) -> dict[str, bytes]:
        """Los archivos de la plantilla que salen de las respuestas. Los
        correos van siempre, con o sin cambios: si el profesor pasa de
        «sin nota» a Tests, `cuestionario` devuelve el texto de siempre."""
        if not self.usa("tests"):
            return {}
        muestra = "nada" if self.sin_nota() else self.una("correo")
        configuracion = {**_leer_json("configuracion.json"),
                         "revision": "auto" if self.una("revision") == "auto" else "revisar",
                         "correo_muestra": muestra, "correccion": self.correccion()}
        # Las pasadas extra de la rúbrica: apagadas no se escriben (sin la clave, lo de siempre).
        for clave in _configuracion.PASADAS:
            configuracion.pop(clave, None)
        configuracion.update({clave: True for clave in self.pasadas()})
        # Con el experimento, cada semestre nuevo parte con los grupos pedidos;
        # sin él, con los dos de siempre (con_grupos_al_crear, al subir la plantilla).
        if self.usa("experimento") and self.una("n_grupos"):
            configuracion["grupos"] = _configuracion.nombres_por_defecto(int(self.una("n_grupos")))
        salida = {"configuracion.json": _json(configuracion), "escala_notas.json": _json(self.escala())}
        cambios = {**(SIN_NOTA if self.sin_nota() else {}), **(SIN_NUMEROS if muestra == "nada" else {})}
        for ruta in (*SIN_NOTA, *SIN_NUMEROS):
            texto = (PLANTILLA / ruta).read_text(encoding="utf-8").replace("\r\n", "\n")
            for viejo, nuevo in cambios.get(ruta, ()):
                texto = texto.replace(viejo, nuevo)
            salida[ruta] = texto.encode("utf-8")
        return salida

    # ---------------------------------------------------- lo que se muestra

    def resumen(self) -> list[str]:
        return [f"{POR_CLAVE[clave].corto}: {mostrar(POR_CLAVE[clave], valor)}"
                for clave, valor in self.respuestas.items()]

    def guia(self) -> list[str]:
        """«Lo que sigue», según lo que eligió."""
        tests = "tests" in self.modulos()
        # Sin Tests, el grupo de Alumnos se llama «Semestre» (web/public/modulos.js).
        grupo = "Tests" if tests else "Semestre"
        pasos = ["Entrar (llega un código al correo), abrir Configuración y crear el semestre con "
                 "«Nuevo semestre…»: queda activo.",
                 f"Subir la lista de alumnos (columnas Nombre y Correo) en Configuración › {grupo} › Alumnos."]
        if tests:
            pasos.append("Escribir las preguntas en Configuración › Tests › Preguntas y revisar la pauta y los "
                         "correos en Configuración › IA › Prompts.")
        if self.sin_nota():
            pasos.append("Cada respuesta queda con su porcentaje de logro en Resultados. La persona no lo ve: "
                         "recibe solo comentarios.")
        if self.usa("experimento"):
            n = self.una("n_grupos") or str(_configuracion.GRUPOS_AL_CREAR)
            pasos.append(f"Ponerles nombre a los {n} grupos en {PARAMETROS} › Grupos y escribir en "
                         "Configuración › Tests › Preguntas la versión de cada grupo que reciba una distinta: "
                         "el que no tiene la suya recibe la del primero. El reparto se fija con el primer "
                         "envío real.")
        if self.usa("tareas"):
            pasos.append("Subir las entregas de cada tarea en Configuración › Tareas › Entregas y mirar el "
                         "chequeo en Tareas antes de generar las preguntas.")
        pasos.append("Probar en modo prueba antes del primer envío real.")
        if self.una("revision") in ("revisar", "primero"):
            pasos.append("Después de cada corrección, aprobar en Tests › Revisar lo que sale.")
        tutoria = self.una("tutoria")
        if tutoria == "diaria":
            pasos.append(f"La tutoría responde sola cada día a las {self.una('tutoria_hora')} (hora de Chile). "
                         f"La hora y el interruptor están en {PARAMETROS}.")
        elif tutoria == "manual":
            # Sin Tests, el botón está en Tareas (web/public/tareas.js).
            if not tests:
                pasos.append("Para responder las dudas de los alumnos sobre el feedback de sus tareas: "
                             "Tareas › Responder dudas.")
            elif self.usa("tareas"):
                pasos.append("Para responder las dudas de los alumnos: Tests › Responder dudas, que atiende "
                             "también las de Tareas.")
            else:
                pasos.append("Para responder las dudas de los alumnos: Tests › Responder dudas.")
        # Resultados va por nivel: Alumnos, Grupos y Curso. Originalidad y
        # Correlaciones van plegadas dentro de Curso (web/public/app.js).
        ver = []
        if self.usa("seguimiento") or self.sin_nota():
            ver.append("Alumnos y Curso")
        if self.usa("analisis") or self.sin_nota():
            ver.append("Originalidad y Correlaciones, dentro de Curso, y Descargar datos")
        if self.usa("experimento"):
            ver.append("Grupos")
        if ver:
            pasos.append(f"Lo que quiere seguir está en Resultados: {'; '.join(ver)}.")
        if tests and self.correccion() == "pauta":
            pasos.append("Para probar una pauta nueva sobre respuestas ya corregidas: Configuración › IA › "
                         "Probar criterio.")
        elif tests:
            pasos.append("Escribir la rúbrica de cada pregunta en Configuración › Tests › Rúbricas, con «Escribir "
                         "manualmente»." if self.una("autor_rubrica") == "docente" else
                         "Generar las rúbricas de cada instancia en Configuración › Tests › Rúbricas y aprobarlas.")
            pasos.append("Una instancia con alguna rúbrica sin aprobar no se corrige, y Inicio dice cuál falta. "
                         "Para corregir con pauta: Configuración › Tests › Corrección.")
        # Probar criterio y Rúbricas no tienen casilla: van con la corrección.
        if any(m not in self.modulos() for m in MODULOS if m not in MODULOS_DE_CORRECCION.values()):
            pasos.append("Lo que no marcó no aparece en el sitio. Se activa en Configuración › IA › "
                         "Parámetros › Módulos activos.")
        return pasos


def _leer_json(ruta: str) -> dict:
    return json.loads((PLANTILLA / ruta).read_text(encoding="utf-8-sig") or "{}")


def _json(datos: dict) -> bytes:
    return (json.dumps(datos, ensure_ascii=False) + "\n").encode("utf-8")


def revisar_textos(textos: dict) -> tuple[dict, list[dict]]:
    """Todo el cuestionario respondido de una vez, como lo manda una página:
    {clave: texto} de las preguntas que la persona tocó. Las que no tocó toman
    su valor por defecto, como con Enter.

    Devuelve (respuestas normalizadas de las que sirvieron, una fila por
    pregunta que aplica: su ficha, el texto recibido y el error o None). Las
    respuestas están completas si ninguna fila tiene error: con ellas se arma
    el Perfil, igual que en la terminal."""
    respuestas: dict = {}
    filas = []
    for p in PREGUNTAS:
        if not aplica(p, respuestas):
            continue
        texto = textos.get(p.clave)
        if isinstance(texto, (list, tuple)):
            texto = ",".join(map(str, texto))
        texto = "" if texto is None else str(texto)
        fila = {**ficha(p, respuestas), "texto_recibido": texto}
        valor, error = validar(p, texto, respuestas)
        if error is None:
            respuestas[p.clave] = valor
            fila["valor"] = al_env(valor)
        fila["error"] = error
        filas.append(fila)
    return respuestas, filas


def preguntar(preg, env, escribir, de_nuevo: bool = False,
              como_cambiar: str = "python instalar.py cuestionario") -> Perfil:
    """Las respuestas del .env o, si faltan (o con `de_nuevo`), el cuestionario.
    `como_cambiar` es el comando que se nombra para responder de nuevo (el
    enlace de instalación no nombra ninguno: se cambian en la página)."""
    guardado = Perfil.desde_env(env)
    if guardado and not de_nuevo:
        escribir(f"  Ya respondido (para cambiarlo: {como_cambiar}):" if como_cambiar else "  Sus respuestas:")
        for linea in guardado.resumen():
            escribir(f"    {linea}")
        return guardado
    escribir("Unas preguntas sobre qué quiere hacer. Enter acepta lo que está entre corchetes.")
    escribir("Todo se cambia después en la página.")
    respuestas: dict = {}
    for p in PREGUNTAS:
        if not aplica(p, respuestas):
            continue
        respuestas[p.clave] = preg.responder(ficha(p, respuestas),
                                             lambda texto, p=p: validar(p, texto, respuestas))
    perfil = Perfil(respuestas)
    perfil.guardar(env)
    return perfil
