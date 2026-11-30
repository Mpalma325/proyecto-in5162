"""
El cuestionario del instalador: qué quiere hacer el profesor con la plataforma.

Son preguntas de alternativas, sin texto libre. Cada alternativa explica qué
hace la plataforma si se elige, y cada pregunta termina con lo que no hace o
con lo que conviene saber: el cuestionario también sirve para conocer el
sistema antes de usarlo.

Las respuestas quedan en el .env (CUESTIONARIO_*) y se traducen en:
- parámetros del sitio (tabla `parametros` de D1): qué partes del sitio se
  muestran (MODULOS), la tutoría diaria, los dos grupos del experimento y el
  rango de notas de Tareas;
- la configuración con que nacen los semestres nuevos, en la plantilla:
  `configuracion.json` (quién aprueba las correcciones de Tests y qué números
  muestra el correo) y `escala_notas.json` (la escala de Tests);
- la lista de «Lo que sigue» al final de la instalación.

Todo se cambia después en la página. Los semestres que ya existen no cambian:
cada uno guarda su configuración.

Antes de prometer algo en una alternativa hay que comprobarlo en el código:
el texto de cada una es lo que el profesor va a esperar del sistema.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

PREFIJO = "CUESTIONARIO_"
PARAMETROS = "Configuración › La IA › Parámetros"


@dataclass(frozen=True)
class Opcion:
    clave: str
    titulo: str
    detalle: str


@dataclass(frozen=True)
class Pregunta:
    clave: str                       # va al .env como CUESTIONARIO_<CLAVE>
    texto: str
    opciones: tuple[Opcion, ...]
    nota: str = ""                   # lo que no hace, o lo que conviene saber
    multiple: bool = False
    defecto: str = ""                # la alternativa que toma Enter ("" = ninguna)
    requiere: tuple[str, ...] = ()   # se pregunta solo si «usos» tiene alguna de estas

    def opcion(self, clave: str) -> Opcion | None:
        return next((o for o in self.opciones if o.clave == clave), None)


PREGUNTAS: tuple[Pregunta, ...] = (
    Pregunta(
        "usos", "¿Qué quieres hacer con la plataforma? Puedes marcar varias.",
        (
            Opcion("tests", "Tests semanales por correo",
                   "Cada semana el sistema manda una o más preguntas al correo de cada alumno, "
                   "y el alumno contesta respondiendo ese correo. La IA corrige con la pauta que "
                   "escribes tú; la nota la calcula la escala del curso, no la IA."),
            Opcion("tareas", "Tareas grupales con una pregunta por integrante",
                   "Cada grupo entrega su informe en HTML, en el zip que se descarga de U-Cursos "
                   "(si trae el .Rmd, también se lee). El sistema escribe una pregunta distinta para cada integrante sobre "
                   "su parte del trabajo, se la manda con un plazo en minutos, recoge las "
                   "respuestas y las corrige."),
            Opcion("seguimiento", "Seguir el avance del curso",
                   "Resultados muestra las notas por alumno y por semana, el resumen del curso y "
                   "quién tiene respuestas pendientes. Además, puedes pedirle a la IA un resumen "
                   "de cada semana para el equipo, con lo que entendió el curso."),
            Opcion("analisis", "Analizar las respuestas",
                   "La IA clasifica la originalidad de cada respuesta de 1 a 5. Resultados la "
                   "cruza con las notas (correlaciones con intervalos de confianza del 95 %) y "
                   "deja descargar todos los datos en una planilla."),
            Opcion("experimento", "Un experimento con dos grupos",
                   "El curso se reparte al azar en control y tratamiento, mitad y mitad, y nadie "
                   "cambia de grupo en el semestre. Cada grupo puede recibir otra versión de la "
                   "pregunta, y Resultados compara los dos grupos."),
            Opcion("criterio", "Afinar la pauta con evidencia",
                   "Pruebas una pauta nueva sobre respuestas que ya corregiste y ves, una por una, "
                   "qué nota y qué originalidad les daría. No manda correos ni cambia notas, y "
                   "antes de correr dice cuánto va a costar."),
            Opcion("rubricas", "Corregir con rúbricas por criterio",
                   "La IA propone, para cada pregunta, una rúbrica con cinco niveles en cada criterio "
                   "(precisión, aplicación a casos, argumento y originalidad), a partir de la pregunta "
                   "y su pauta. Tú la editas, la apruebas y la pruebas sobre respuestas ya corregidas. "
                   "Si eliges corregir con rúbricas, cada instancia las usa cuando todas las suyas "
                   "están aprobadas; mientras tanto, se corrige con la pauta."),
        ),
        nota="Lo que no hace: no vigila a los alumnos mientras responden. Lee solo el texto de "
             "los correos; los archivos adjuntos no se leen. No se conecta sola con U-Cursos: "
             "la lista de alumnos y las entregas se suben desde la página. Lo que no marques "
             f"no aparece en el sitio; se prende cuando quieras en {PARAMETROS}.",
        multiple=True,
    ),
    Pregunta(
        "revision", "En Tests, ¿quién decide cuándo le llega la corrección al alumno?",
        (
            Opcion("revisar", "Yo apruebo cada corrección",
                   "Las correcciones esperan en Tests › Revisar. Ahí lees cada una, la cambias si "
                   "hace falta y decides si se envía: ninguna corrección llega al alumno sin tu "
                   "visto bueno."),
            Opcion("primero", "Apruebo las primeras semanas y después las suelto",
                   "Parte igual que la anterior. Cuando confíes en la pauta, en Configuración › "
                   "Tests › Preguntas cambias las semanas que siguen a «el feedback sale solo»."),
            Opcion("auto", "Salen solas",
                   "El alumno recibe su corrección apenas la IA termina. Tú las ves después en "
                   "Resultados, y puedes cambiar una nota a mano con aviso al alumno."),
        ),
        nota="Cada semana puede tener su propio modo: lo que elijas aquí es el punto de partida.",
        defecto="revisar", requiere=("tests",),
    ),
    Pregunta(
        "correo", "En Tests, ¿qué números ve el alumno en el correo de su corrección?",
        (
            Opcion("nota", "El puntaje de cada pregunta, el total y la nota",
                   "El correo trae los comentarios y todos los números."),
            Opcion("puntajes", "Solo el puntaje de cada pregunta",
                   "Los comentarios y el puntaje de cada pregunta, sin el total ni la nota final."),
            Opcion("nada", "Ningún número", "Solo los comentarios de la corrección."),
        ),
        nota="La nota se calcula y se guarda igual en los tres casos: esto decide solo lo que "
             "dice el correo.",
        defecto="nota", requiere=("tests",),
    ),
    Pregunta(
        "escala", "¿Con qué escala se ponen las notas?",
        (
            Opcion("60", "1,0 a 7,0 con 60 % de exigencia", "El 4,0 se alcanza con el 60 % del puntaje."),
            Opcion("50", "1,0 a 7,0 con 50 % de exigencia", "El 4,0 se alcanza con la mitad del puntaje."),
            Opcion("70", "1,0 a 7,0 con 70 % de exigencia", "El 4,0 se alcanza con el 70 % del puntaje."),
            Opcion("4a7", "4,0 a 7,0",
                   "Quien responde parte con 4,0 y sube con el puntaje. Es la que usa IN5162."),
        ),
        nota="En Tests la nota sale de los puntajes con esta escala. En Tareas la IA propone la "
             "nota entre la mínima y la máxima (la exigencia no se aplica). La de Tests se "
             f"cambia en Configuración › Semestre › Notas y correo; la de Tareas, en {PARAMETROS}.",
        defecto="60", requiere=("tests", "tareas"),
    ),
    Pregunta(
        "tutoria", "Si un alumno responde preguntando por su corrección, ¿qué hace la tutoría?",
        (
            Opcion("diaria", "Responde sola todos los días a las 18:00 (hora de Chile)",
                   "Lee esos correos y contesta con la pauta, la respuesta del alumno y la "
                   "corrección a la vista."),
            Opcion("manual", "Responde cuando yo la lance",
                   "La misma tutoría, pero corre solo cuando la pides en Tests › Responder dudas."),
            Opcion("nunca", "No la voy a usar",
                   "Las dudas quedan sin leer en el correo del curso, para que las respondas tú."),
        ),
        nota="La tutoría nunca cambia una nota, y corta a las 4 vueltas por alumno y semana.",
        defecto="manual", requiere=("tests",),
    ),
)
POR_CLAVE = {p.clave: p for p in PREGUNTAS}
BASE = ("tests", "tareas")

# Las partes del sitio que se ocultan si no se usan (parámetro MODULOS): una por
# uso, con el nombre de Configuración › La IA › Parámetros › Módulos activos
# (web/public/modulos.js). Sin el parámetro el sitio muestra todo, como IN5162.
MODULOS = {"tests": "Tests semanales", "tareas": "Tareas grupales", "seguimiento": "Seguir el avance",
           "analisis": "Analizar las respuestas", "experimento": "Experimento con dos grupos",
           "criterio": "Afinar la pauta", "rubricas": "Rúbricas por criterio"}

# La escala de Tests de cada alternativa, en el formato de modulos/escala.py.
ESCALAS = {
    "60": {"tipo": "dos_tramos", "minima": 1.0, "maxima": 7.0, "aprobacion": 4.0, "exigencia": 0.6},
    "50": {"tipo": "lineal", "minima": 1.0, "maxima": 7.0, "aprobacion": None, "exigencia": None},
    "70": {"tipo": "dos_tramos", "minima": 1.0, "maxima": 7.0, "aprobacion": 4.0, "exigencia": 0.7},
    "4a7": {"tipo": "lineal", "minima": 4.0, "maxima": 7.0, "aprobacion": None, "exigencia": None},
}


def _toca(pregunta: Pregunta, usos: tuple[str, ...]) -> bool:
    return not pregunta.requiere or any(u in usos for u in pregunta.requiere)


class Perfil:
    """Las respuestas, y lo que significan para la instalación."""

    def __init__(self, respuestas: dict[str, tuple[str, ...]]):
        self.respuestas = respuestas

    @classmethod
    def desde_env(cls, env) -> Perfil | None:
        """Las respuestas guardadas, o None si falta alguna o alguna no se entiende."""
        respuestas: dict[str, tuple[str, ...]] = {}
        for p in PREGUNTAS:
            if not _toca(p, respuestas.get("usos", ())):
                continue
            claves = tuple(c for c in env.get(PREFIJO + p.clave.upper()).split(",") if c)
            if not claves or not all(p.opcion(c) for c in claves) or (len(claves) > 1 and not p.multiple):
                return None
            respuestas[p.clave] = claves
        if not set(respuestas["usos"]) & set(BASE):
            return None
        return cls(respuestas)

    def guardar(self, env) -> None:
        for p in PREGUNTAS:
            env.set(PREFIJO + p.clave.upper(), ",".join(self.respuestas.get(p.clave, ())))

    def usa(self, clave: str) -> bool:
        return clave in self.respuestas.get("usos", ())

    def una(self, clave: str) -> str:
        return (self.respuestas.get(clave) or ("",))[0]

    # ---------------------------------------------------- lo que configura

    def parametros(self) -> dict[str, str]:
        """Los parámetros del sitio (tabla `parametros` de D1). MODULOS deja a
        la vista solo lo que se marcó; ocultar no borra nada."""
        p = {"MODULOS": ",".join(m for m in MODULOS if self.usa(m)),
             "TUTORIA_AUTOMATICA": "true" if self.una("tutoria") == "diaria" else "false",
             "GRUPO_CONTROL_TRATAMIENTO": "true" if self.usa("experimento") else "false"}
        if self.usa("tareas"):
            escala = ESCALAS[self.una("escala")]
            p["NOTA_MIN"] = f"{escala['minima']:.1f}"
            p["NOTA_MAX"] = f"{escala['maxima']:.1f}"
        return p

    def archivos(self) -> dict[str, bytes]:
        """Los archivos de la plantilla que salen de las respuestas."""
        if not self.usa("tests"):
            return {}
        configuracion = {"revision": "auto" if self.una("revision") == "auto" else "revisar",
                         "correo_muestra": self.una("correo")}
        escala = {**ESCALAS[self.una("escala")], "decimales": 1, "puntaje_maximo_pregunta": 3}
        return {"configuracion.json": _json(configuracion), "escala_notas.json": _json(escala)}

    # ---------------------------------------------------- lo que se muestra

    def resumen(self) -> list[str]:
        lineas = []
        for clave, claves in self.respuestas.items():
            p = POR_CLAVE[clave]
            titulos = [p.opcion(c).titulo for c in claves]
            lineas.append(f"{_corto(p)}: {'; '.join(titulos)}")
        return lineas

    def guia(self) -> list[str]:
        """«Lo que sigue», según lo que eligió."""
        # Sin Tests, el grupo de Alumnos se llama «Semestre» (web/public/modulos.js).
        grupo = "Tests" if self.usa("tests") else "Semestre"
        pasos = ["Entrar (llega un código al correo), abrir Configuración y crear el semestre con "
                 "«Nuevo semestre…»: queda activo.",
                 f"Subir la lista de alumnos (columnas Nombre y Correo) en Configuración › {grupo} › "
                 "Alumnos."]
        if self.usa("tests"):
            pasos.append("Escribir las preguntas de Tests en Configuración › Tests › Preguntas y revisar la "
                         "pauta en Configuración › La IA › Prompts: ahí está la política de "
                         "corrección del curso.")
        if self.usa("experimento"):
            pasos.append("Escribir en Configuración › Tests › Preguntas la versión de control y la de "
                         "tratamiento. El reparto en dos grupos se fija con el primer envío real.")
        if self.usa("tareas"):
            pasos.append("Subir las entregas de cada tarea en Configuración › Tareas › Entregas (el zip de "
                         "U-Cursos) y mirar el chequeo en Tareas antes de generar las preguntas.")
        pasos.append("Probar en modo prueba antes del primer envío real.")
        if self.una("revision") in ("revisar", "primero"):
            pasos.append("Después de cada corrección, aprobar en Tests › Revisar lo que sale.")
        tutoria = self.una("tutoria")
        if tutoria == "diaria":
            pasos.append(f"La tutoría responde sola a las 18:00; se apaga en {PARAMETROS}.")
        elif tutoria == "manual":
            pasos.append("Para responder las dudas de los alumnos: Tests › Responder dudas.")
        ver = []
        if self.usa("seguimiento"):
            ver.append("Alumnos, Curso y Pendientes")
        if self.usa("analisis"):
            ver.append("Originalidad, Correlaciones y Descargar datos")
        if self.usa("experimento"):
            ver.append("Grupos")
        if ver:
            pasos.append(f"Lo que quieres seguir está en Resultados: {'; '.join(ver)}.")
        if self.usa("criterio"):
            pasos.append("Para probar una pauta nueva: Configuración › La IA › Probar criterio.")
        if self.usa("rubricas"):
            pasos.append("Las rúbricas de cada instancia se generan, aprueban y prueban en Configuración › Tests › "
                         "Rúbricas. Para corregir con ellas, elige «Con la rúbrica» en Configuración › Semestre › "
                         "Notas y correo.")
        if not all(self.usa(m) for m in MODULOS):
            pasos.append("Lo que no marcaste no aparece en el sitio. Se prende en Configuración › La IA › "
                         "Parámetros › Módulos activos.")
        return pasos


def _corto(p: Pregunta) -> str:
    return {"usos": "Qué vas a usar", "revision": "Correcciones de Tests", "correo": "El correo muestra",
            "escala": "Escala", "tutoria": "Tutoría"}[p.clave]


def _sin_base(elegidas: list[int]) -> str | None:
    claves = {POR_CLAVE["usos"].opciones[i].clave for i in elegidas}
    if claves & set(BASE):
        return None
    return ("Resultados, el experimento, la pauta y las rúbricas trabajan sobre las respuestas de Tests "
            "o de Tareas: marca también la 1 o la 2.")


def _json(datos: dict) -> bytes:
    return (json.dumps(datos, ensure_ascii=False) + "\n").encode("utf-8")


def preguntar(preg, env, escribir, de_nuevo: bool = False) -> Perfil:
    """Las respuestas del .env o, si faltan (o con `de_nuevo`), el cuestionario."""
    guardado = Perfil.desde_env(env)
    if guardado and not de_nuevo:
        escribir("  Ya respondido (para cambiarlo: python instalar.py cuestionario):")
        for linea in guardado.resumen():
            escribir(f"    {linea}")
        return guardado
    escribir("Unas preguntas de alternativas sobre qué quieres hacer. Cada alternativa dice qué")
    escribir("hace la plataforma; elige lo que te sirva. Todo se cambia después en la página.")
    respuestas: dict[str, tuple[str, ...]] = {}
    for p in PREGUNTAS:
        if not _toca(p, respuestas.get("usos", ())):
            continue
        defecto = next((i for i, o in enumerate(p.opciones) if o.clave == p.defecto), None)
        elegidas = preg.elegir(p.texto, [(o.titulo, o.detalle) for o in p.opciones],
                               multiple=p.multiple, defecto=defecto, nota=p.nota,
                               revisar=_sin_base if p.clave == "usos" else None)
        respuestas[p.clave] = tuple(p.opciones[i].clave for i in elegidas)
    perfil = Perfil(respuestas)
    perfil.guardar(env)
    return perfil
