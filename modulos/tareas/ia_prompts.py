"""
Llamadas al modelo para Tareas: generar las preguntas de comprensión y
responder las dudas sobre el feedback (la tutoría).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from modulos import ia
from modulos import semestre as _semestre
from modulos.ia import versiones

from . import config, contexto

ia.configurar(config.cargar_api_key, config.MODELO, config.TEMPERATURA, config.MAX_TOKENS)

# Cuánto de la respuesta del alumno ve la tutoría. Una respuesta de varios
# correos juntos (recolectar) o con la cita del hilo puede ser larga; lo que
# pregunta casi siempre está al principio.
TOPE_RESPUESTA = 4000


def _bloque_sin_roles(asignacion: dict) -> str:
    """
    Instrucciones para el grupo que no declaró quién hizo qué.

    Sin tabla de roles no hay cómo saber qué le tocó a cada uno, así que se le
    asigna a cada integrante una de las cuatro preguntas y se pregunta sobre esa.
    El reparto lo decide el flujo, no el modelo, para que sea reproducible.
    """
    lineas = "\n".join(f"- {nombre}: {pregunta}"
                       for nombre, pregunta in asignacion.items())
    return (
        "=== ESTE GRUPO NO DECLARÓ ROLES ===\n"
        "No hay tabla de roles utilizable, así que no se sabe qué parte hizo cada "
        "integrante. En vez de la tabla, se te indica abajo sobre qué pregunta "
        "interrogar a cada uno. Para cada integrante, toma el fragmento de código "
        "técnicamente más interesante de la pregunta que le fue asignada y formula "
        "ahí su pregunta de comprensión, con los mismos criterios de siempre.\n"
        "Como no hay información de roles, no marques a nadie con \"pregunta\": null "
        "por no haber contribuido: se asume que todos participaron del trabajo.\n\n"
        "Integrantes y pregunta asignada:\n" + lineas
    )


def _partes(valor) -> str:
    """"P2", o una lista ["P1", "P3"] como "P1 o P3 (elige una)"."""
    if isinstance(valor, (list, tuple)):
        if len(valor) == 1:
            return valor[0]
        return f"{', '.join(valor[:-1])} o {valor[-1]} (elige una)"
    return valor


def _bloque_rehacer(asignacion: dict, evitar: list[str] | None = None) -> str:
    """Instrucciones para rehacer la pregunta de algunos integrantes, sobre la parte que ya tenían."""
    lineas = "\n".join(f"- {nombre}: {_partes(pregunta)}" for nombre, pregunta in asignacion.items())
    bloque = (
        "=== REHACER UNA PREGUNTA ===\n"
        "Formula una pregunta nueva solo para estos integrantes, sobre la pregunta de la "
        "tarea indicada, con los mismos criterios de siempre. No marques a nadie con "
        "\"pregunta\": null.\n\n"
        "Integrantes y pregunta de la tarea:\n" + lineas
    )
    if evitar:
        # Sin esto, la pregunta rehecha cayó en el mismo split train/test que la
        # de un compañero (prueba del 19/11/2026).
        bloque += ("\n\nEstas preguntas ya se les hicieron a otros integrantes del grupo. La nueva "
                   "tiene que ser sobre otro fragmento de código, no una variante de ellas:\n- "
                   + "\n- ".join(evitar))
    return bloque


def _bloque_roles(declaradas: dict) -> str:
    """
    La tabla de roles ya leída: dónde declaró código cada integrante.

    Va en lugar del HTML de la tabla. El modelo a veces leía la columna
    "Transformaciones" como P1 y corría las demás; así no tiene que leerla.
    """
    lineas = "\n".join(f"- {nombre}: {', '.join(partes) if partes else 'ninguna'}"
                       for nombre, partes in declaradas.items())
    return (
        "=== TABLA DE ROLES (ya leída) ===\n"
        "La tabla de roles del grupo ya se leyó; no la tienes que interpretar. Abajo va, para "
        "cada integrante, en qué preguntas de la tarea declaró código. Formula su pregunta "
        "sobre una de ESAS preguntas y pon esa misma en \"pregunta_tarea\". Quien dice "
        "\"ninguna\" no declaró código: \"pregunta\": null y \"pauta\": null.\n\n"
        "Integrantes y preguntas donde declararon código:\n" + lineas
    )


def generar_preguntas(secciones: dict, roles_html: str,
                      asignacion: dict | None = None, nota: str = "",
                      rehacer: bool = False, declaradas: dict | None = None,
                      evitar: list[str] | None = None) -> dict:
    """
    Llama a la API de OpenAI con el system prompt + los insumos del grupo.
    Devuelve el dict parseado con las preguntas por integrante.

    `asignacion` es {nombre: "P1".."P4"} y reemplaza a la tabla de roles cuando
    el grupo no la llenó. Al rehacer, el valor puede ser una lista de partes.
    `declaradas` es la tabla de roles ya leída ({nombre: ["P1", "P3"]}): si
    viene, va en lugar del HTML. `evitar` son las preguntas que ya tienen los
    demás integrantes, para que la rehecha no se les parezca.
    """
    system_prompt = (config.PROMPTS / "generar_preguntas.md").read_text(encoding="utf-8")

    partes_user = []

    contexto_curso = contexto.cargar()
    if contexto_curso:
        partes_user.append(
            "=== CONTEXTO DEL CURSO (material de clases) ===\n"
            "(Úsalo solo para entender la entrega: el estilo, los métodos y las librerías "
            "esperadas. Si el grupo usa algo muy fuera de esto, puede ser señal de copia "
            "externa. Nunca saques de aquí la pregunta: todo nombre de variable, función u "
            "objeto que cites tiene que aparecer en el código del grupo.)\n\n"
            + contexto_curso
        )

    if asignacion and rehacer:
        partes_user.append(_bloque_rehacer(asignacion, evitar))
    elif asignacion:
        partes_user.append(_bloque_sin_roles(asignacion))
    elif declaradas:
        partes_user.append(_bloque_roles(declaradas))
    else:
        partes_user.append(f"=== TABLA DE ROLES (HTML) ===\n{roles_html}")
    partes_user.append(f"=== PREGUNTA 1 ===\n{secciones['p1']}")
    partes_user.append(f"=== PREGUNTA 2 ===\n{secciones['p2']}")
    partes_user.append(f"=== PREGUNTA 3 ===\n{secciones['p3']}")
    partes_user.append(f"=== PREGUNTA 4 ===\n{secciones['p4']}")
    if nota:
        partes_user.append(f"=== IMPORTANTE ===\n{nota}")

    user_msg = "\n\n".join(partes_user)

    resp = ia.completar(system_prompt, user_msg, json_mode=True)

    datos = resp.datos
    datos["_meta"] = resp.meta
    return datos


# ---------------------------------------------------------------- tutoría

def prompt_tutoria() -> str:
    """El prompt con que la tutoría responde las dudas sobre el feedback de una tarea.

    El del semestre, tareas/prompts/tutoria.md. Un semestre creado antes de que
    existiera (2026-2) no lo tiene y usa el de la plantilla, con los datos del
    curso en sus marcas, igual que si se hubiera copiado al crear el semestre.
    En el motor, la plantilla es la de la nube, que ya viene llena (la baja
    motor/trabajo.py). Levanta FileNotFoundError si no está en ninguna parte y
    ValueError si a la plantilla le falta un dato del curso.
    """
    propio = config.PROMPTS / "tutoria.md"
    if propio.exists():
        return propio.read_text(encoding="utf-8")
    base = _semestre.TEMPLATE_DIR / "tareas" / "prompts" / "tutoria.md"
    if not base.exists():
        raise FileNotFoundError("falta el prompt de la tutoría de Tareas (tareas/prompts/tutoria.md), "
                                "en el semestre y en la plantilla")
    return _semestre.llenar_marcas(base.read_text(encoding="utf-8"), _semestre.datos_del_curso())


def recortar(texto: str, tope: int = TOPE_RESPUESTA) -> str:
    """El texto hasta `tope` caracteres; si sobra, lo dice al final."""
    texto = (texto or "").strip()
    if len(texto) <= tope:
        return texto
    return f"{texto[:tope].rstrip()}\n[recortada: van {tope} de {len(texto)} caracteres]"


def responder_duda(tarea: str, fila: dict, respuesta_alumno: str, revision: str,
                   consulta: str, nombre: str, historial: list[dict] | None = None) -> ia.Texto:
    """Contesta la duda de un alumno sobre el feedback de su tarea. No toca la nota.

    `fila` es la suya en feedback_<TAREA>.csv: la parte de la tarea, la pregunta
    que se le hizo y su pauta. `revision` es el correo de feedback que recibió.
    El `historial` es la conversación del log: de ahí salen las vueltas
    anteriores y los ajustes de nota; la respuesta y la evaluación ya van en
    sus bloques.
    """
    # Se importa acá: tests.ia_prompts configura el modelo con los valores de
    # Tests al cargarse, y generar no tiene por qué cargarlo.
    from modulos.tests.ia_prompts import bloque_ajuste

    plantilla = prompt_tutoria()
    version = versiones.guardar(config.PROMPTS.parent, "tutoria.md", plantilla)
    nombre = (nombre or "").strip()
    system_prompt = plantilla.replace("{NOMBRE}", nombre.split()[0] if nombre else "")

    pregunta, pauta = (fila.get("pregunta") or "").strip(), (fila.get("pauta") or "").strip()
    parte = (fila.get("pregunta_tarea") or "").strip()
    partes = [
        f"=== TAREA ===\n{tarea}" + (f", parte {parte} del trabajo del grupo" if parte else ""),
        f"=== PREGUNTA QUE SE LE HIZO ===\n{pregunta}",
    ]
    if pauta:
        partes.append(f"=== PAUTA ESPERADA ===\n{pauta}")
    partes += [
        f"=== LO QUE RESPONDIÓ EL ESTUDIANTE ===\n{recortar(respuesta_alumno) or '(sin texto guardado)'}",
        f"=== EL CORREO DE REVISIÓN QUE RECIBIÓ ===\n{revision}",
    ]
    for turno in historial or []:
        if turno.get("Evento") == "ajuste":
            partes.append(bloque_ajuste(turno))
        elif turno.get("Evento") in ("repregunta", "tutoria"):
            quien = "ESTUDIANTE" if turno["Evento"] == "repregunta" else "AYUDANTE"
            texto = turno.get("Respuesta") or turno.get("EvaluacionIA") or ""
            if texto.strip():
                partes.append(f"=== {quien} (ronda {turno.get('Ronda', '?')}) ===\n{texto}")
    partes.append(
        "=== CONSULTA ACTUAL DEL ESTUDIANTE ===\n"
        "<<<INICIO_MENSAJE>>>\n"
        f"{consulta}\n"
        "<<<FIN_MENSAJE>>>"
    )
    # max_tokens explícito: el valor por defecto del modelo es el del último
    # flujo que lo configuró, y esta tutoría corre después de la de Tests.
    resp = ia.completar(system_prompt, "\n\n".join(partes), max_tokens=config.MAX_TOKENS)
    resp.meta["versiones"] = versiones.juntar(
        version, versiones.pauta(config.PROMPTS.parent, [pregunta], [pauta]), versiones.parametros(resp.meta))
    return resp.con_meta()
