"""
Lo que la tutoría necesita para responder una duda sobre el feedback de una Tarea.

El alumno recibe la revisión de su respuesta (el evento `evaluacion`, con su
Message-ID) y contesta ese correo con una duda. No corre sola: la tutoría de
Tests (modulos/tests/tutoria.py) lee el buzón una vez y reparte. Mismo trabajo
diario, mismo botón y mismas reglas: la nota no se toca, el mismo límite de
respuestas por alumno y tarea (cuatro, o limite_respuestas_tutoria de
configuracion.json), y en el log los mismos eventos (`repregunta` y `tutoria`, con
flujo tarea). Corre solo con el módulo Tareas encendido (MODULOS) y sin elegir
una instancia de Tests.

Lo que ve el modelo: la tarea y la parte del trabajo, la pregunta que se le hizo
y su pauta (de feedback_<TAREA>.csv, que la segunda oportunidad actualiza), lo
que respondió (del log, recortado), el correo de revisión que recibió, las
vueltas anteriores y los ajustes de nota. No ve la entrega del grupo: tampoco
la vio quien corrigió, y bajarla haría que el trabajo diario bajara todas las
entregas del semestre.
"""

from . import storage
from .corregir import _cargar_template_feedback, _construir_cuerpo_feedback
from .ia_prompts import prompt_tutoria, responder_duda

__all__ = ["SinContexto", "contexto", "filas_de", "prompt_tutoria", "responder"]


class SinContexto(ValueError):
    """Falta lo mínimo para responder: la pregunta que se le hizo."""


def _fila(filas: list[dict], correo: str) -> dict | None:
    """Su fila en feedback_<TAREA>.csv: la de la pregunta que salió, si tiene dos."""
    suyas = [f for f in filas if (f.get("alumno_correo") or "").strip().lower() == correo]
    suyas, _ = storage.una_por_correo(suyas)
    return next((f for f in suyas if (f.get("pregunta") or "").strip()), None)


def _evaluacion(origen: dict, historial: list[dict]) -> dict | None:
    """La revisión que recibió: la que contestó o, si contesta a una tutoría, la última enviada."""
    if origen.get("Evento") == "evaluacion":
        return origen
    evaluaciones = [h for h in historial if h.get("Evento") == "evaluacion"]
    enviadas = [h for h in evaluaciones if (h.get("MessageId") or "").strip()]
    return (enviadas or evaluaciones or [None])[-1]


def correo_revision(fila: dict, evaluacion: dict | None) -> str:
    """El correo de feedback como lo recibió, con la nota y el comentario que salieron.

    Se rearma con correo_feedback.md: así el modelo ve la nota como la vio el
    alumno (en 2026-2 era un ajuste en décimas, «+0,2»). La pregunta y la
    respuesta van en sus propios bloques. Si la plantilla no se puede usar, la
    nota y el comentario solos.
    """
    evaluacion = evaluacion or {}
    nota = (evaluacion.get("Nota") or "").strip()
    comentario = (evaluacion.get("EvaluacionIA") or "").strip()
    try:
        return _construir_cuerpo_feedback(_cargar_template_feedback(), {
            **fila, "nota": nota, "comentario": comentario,
            "pregunta": "(la pregunta de arriba)", "respuesta": "(su respuesta, arriba)"})
    except (KeyError, ValueError, IndexError, OSError):
        return f"Nota: {nota or 'sin nota'}\nComentario: {comentario or 'sin comentario'}"


def contexto(correo: str, tarea: str, origen: dict, historial: list[dict],
             filas: list[dict] | None = None) -> dict:
    """La fila del alumno, lo que respondió y el correo de revisión que recibió.

    `filas` es feedback_<TAREA>.csv ya leído, para no leerlo por cada correo.
    Levanta SinContexto si no está la pregunta que se le hizo: sin ella el
    modelo no tiene qué explicar.
    """
    correo = (correo or "").strip().lower()
    fila = _fila(storage.leer_csv(tarea) if filas is None else filas, correo)
    if fila is None:
        raise SinContexto(f"su pregunta no está en feedback_{tarea}.csv")
    respuestas = [h for h in historial if h.get("Evento") == "respuesta" and (h.get("Respuesta") or "").strip()]
    return {
        "fila": fila,
        # La última: tras una segunda oportunidad, la que se corrigió.
        "respuesta": respuestas[-1]["Respuesta"] if respuestas else "",
        "revision": correo_revision(fila, _evaluacion(origen, historial)),
    }


def responder(tarea: str, ctx: dict, consulta: str, nombre: str, historial: list[dict]):
    """La respuesta del modelo a la duda, con el contexto de `contexto()`."""
    return responder_duda(tarea, ctx["fila"], ctx["respuesta"], ctx["revision"], consulta, nombre,
                          historial=historial)


def filas_de(tarea: str, cache: dict) -> list[dict]:
    """feedback_<TAREA>.csv, leído una vez por corrida."""
    if tarea not in cache:
        cache[tarea] = storage.leer_csv(tarea)
    return cache[tarea]
