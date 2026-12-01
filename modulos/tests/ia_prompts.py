"""
Llamadas al modelo para Tests Semanales.

La conexión con OpenAI vive en modulos/ia; acá quedan solo los prompts y el
armado de los mensajes, que es lo propio de este flujo.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from modulos import ia  # noqa: E402
from modulos.ia import versiones  # noqa: E402

from . import config  # noqa: E402
from .correccion import pide_json  # noqa: E402

ia.configurar(config.cargar_api_key, config.MODELO, config.TEMPERATURA, config.MAX_TOKENS)


def _bloque(items: list[str]) -> str:
    return "\n".join(f"P{i+1}. {p}" for i, p in enumerate(items))


def _versiones(prompt: str, preguntas: list[str], pautas: list[str], meta: dict) -> str:
    pauta = versiones.pauta(config.PROMPTS.parent, preguntas, pautas)
    return versiones.juntar(prompt, pauta, versiones.parametros(meta))


def evaluar_respuesta(preguntas: list[str], pautas: list[str],
                      respuesta_alumno: str,
                      plantilla: str | None = None) -> ia.Texto:
    """Corrige una respuesta con el prompt de evaluación del semestre.

    `plantilla` deja pasar otro prompt en vez del que está en disco, sin tocar
    el archivo del semestre. Lo usa `experimento.py` para reevaluar respuestas
    viejas con un prompt candidato; el flujo del curso nunca la pasa.
    """
    if plantilla is None:
        ruta = config.PROMPTS / "evaluar_respuesta.md"
        plantilla = ruta.read_text(encoding="utf-8")
        version = versiones.anotar(ruta, plantilla)
    else:
        version = f"candidato@{versiones.huella(plantilla)}"
    system_prompt = (
        plantilla
        .replace("{{PREGUNTAS}}", _bloque(preguntas))
        .replace("{{PAUTAS}}", _bloque(pautas))
    )

    user_msg = (
        "[RESPUESTA ESTUDIANTE]\n"
        "<<<INICIO_RESPUESTA>>>\n"
        f"{respuesta_alumno}\n"
        "<<<FIN_RESPUESTA>>>"
    )

    # El prompt del formato nuevo pide JSON con puntajes: se le pide al modelo
    # en modo JSON, como hace Tareas. El de siempre (HTML con NOTA FINAL), no.
    if pide_json(plantilla):
        resp = ia.completar(system_prompt, user_msg, json_mode=True)
    else:
        resp = ia.completar(system_prompt, user_msg)
    resp.meta["versiones"] = _versiones(version, preguntas, pautas, resp.meta)
    return resp.con_meta()


def bloque_ajuste(turno: dict) -> str:
    """Un cambio de nota a mano, contado al modelo de la tutoría.

    Sin esto el modelo solo veía la corrección original: si un alumno preguntaba
    «¿por qué un 7?» después de un ajuste, explicaba la nota anterior. El
    Detalle del evento es «motivo (antes: 5,5; por …; avisado por correo)»;
    quién lo hizo no se le pasa al modelo.
    """
    detalle = (turno.get("Detalle") or "").strip()
    m = re.match(r"^(.*?)\s*\(antes:\s*([^;)]*)", detalle)
    motivo, antes = (m.group(1).strip(), m.group(2).strip()) if m else (detalle, "")
    if motivo.lower() in ("", "sin motivo indicado"):
        motivo = ""
    nota = (turno.get("Nota") or "").strip()
    return (
        "=== AJUSTE DE NOTA DEL EQUIPO DOCENTE ===\n"
        f"El equipo docente revisó otra vez la corrección y la nota quedó en {nota}"
        + (f" (antes {antes})" if antes else "") + ".\n"
        + (f"Motivo registrado: {motivo}\n" if motivo
           else "No se registró el motivo del cambio.\n")
        + "Esta es la nota vigente. La corrección de arriba es la original: no la uses para "
          "justificar la nota vigente ni digas que la nota es otra. Si el estudiante pregunta "
          "por qué cambió y no hay motivo registrado, dile que el equipo docente revisó su "
          "respuesta y que puede escribirles para conocer el detalle; no inventes razones."
    )


def responder_duda(preguntas: list[str], pautas: list[str], respuesta_alumno: str,
                   evaluacion_html: str, consulta: str, nombre: str,
                   historial: list[dict] | None = None) -> ia.Texto:
    """Contesta la duda de un alumno sobre su corrección. No toca la nota.

    Recibe todo el contexto —la pregunta, la pauta, lo que respondió y lo que se
    le corrigió— porque sin eso el modelo no puede explicar por qué le faltó
    puntaje. El `historial` son las vueltas anteriores, si las hubo.
    """
    ruta = config.PROMPTS / "tutoria.md"
    plantilla = ruta.read_text(encoding="utf-8")
    version = versiones.anotar(ruta, plantilla)
    system_prompt = plantilla.replace("{NOMBRE}", (nombre or "").split()[0] if nombre else "")

    partes = [
        f"=== PREGUNTA DE LA SEMANA ===\n{_bloque(preguntas)}",
        f"=== PAUTA ESPERADA ===\n{_bloque(pautas)}",
        f"=== LO QUE RESPONDIÓ EL ESTUDIANTE ===\n{respuesta_alumno}",
        f"=== LA CORRECCIÓN QUE SE LE ENVIÓ ===\n{evaluacion_html}",
    ]
    for turno in historial or []:
        if turno.get("Evento") == "ajuste":
            partes.append(bloque_ajuste(turno))
            continue
        # La respuesta original también es del estudiante: antes salía rotulada
        # como del ayudante.
        quien = "ESTUDIANTE" if turno.get("Evento") in ("respuesta", "repregunta") else "AYUDANTE"
        texto = turno.get("Respuesta") or turno.get("EvaluacionIA") or ""
        if texto.strip():
            partes.append(f"=== {quien} (ronda {turno.get('Ronda', '?')}) ===\n{texto}")

    partes.append(
        "=== CONSULTA ACTUAL DEL ESTUDIANTE ===\n"
        "<<<INICIO_MENSAJE>>>\n"
        f"{consulta}\n"
        "<<<FIN_MENSAJE>>>"
    )
    resp = ia.completar(system_prompt, "\n\n".join(partes))
    resp.meta["versiones"] = _versiones(version, preguntas, pautas, resp.meta)
    return resp.con_meta()


def generar_resumen(versiones, grupos, evaluaciones: list[str]) -> str:
    """Una llamada con todas las correcciones de la instancia.

    `versiones` es SemanaInfo.distintas(): cada versión de las preguntas con
    los grupos que la reciben; `grupos`, todos los del semestre. Van todas,
    rotuladas, y cada corrección dice de qué grupo es, para que el resumen no
    mezcle preguntas de un grupo con respuestas de otro.
    """
    from modulos.semestre import configuracion as _configuracion

    system_prompt = (config.PROMPTS / "resumen_respuestas.md").read_text(encoding="utf-8")

    def seccion(titulo: str, items: list[str]) -> str:
        return f"=== {titulo} ===\n{_bloque(items)}\n\n"

    if len(versiones) == 1:
        version = versiones[0][1]
        todos = "los dos grupos" if len(grupos) == 2 else "todos los grupos"
        bloques = (seccion(f"PREGUNTAS (las mismas para {todos})", version.preguntas)
                   + seccion("PAUTAS", version.pautas))
    elif _configuracion.es_legado(grupos):
        # Como siempre: «PREGUNTAS DEL GRUPO CONTROL», «… TRATAMIENTO».
        bloques = "".join(seccion(f"PREGUNTAS DEL GRUPO {gs[0].nombre.upper()}", v.preguntas)
                          + seccion(f"PAUTAS DEL GRUPO {gs[0].nombre.upper()}", v.pautas) for gs, v in versiones)
    else:
        def quienes(gs) -> str:
            nombres = [g.nombre for g in gs]
            return nombres[0] if len(nombres) == 1 else f"{', '.join(nombres[:-1])} y {nombres[-1]}"
        bloques = "".join(seccion(f"PREGUNTAS DE {quienes(gs)}", v.preguntas)
                          + seccion(f"PAUTAS DE {quienes(gs)}", v.pautas) for gs, v in versiones)
    user_msg = (
        bloques
        + "=== CORRECCIONES DE TODOS LOS ESTUDIANTES (cada una dice su grupo) ===\n"
        + "\n\n---\n\n".join(evaluaciones)
    )

    # el resumen usa valores propios, distintos a los de la evaluación
    return ia.completar(system_prompt, user_msg, temperatura=0.3, max_tokens=2000).texto
