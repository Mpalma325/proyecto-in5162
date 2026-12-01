"""
Responde las dudas que los alumnos mandan sobre su corrección, de Tests y de Tareas.

Un alumno recibe su nota y escribe de vuelta: por qué un 6 y no un 7, qué
tendría que haber puesto, qué efecto tienen los X en esa medición, o algún
concepto que le quedó dando vueltas. Esto lee esas dudas y las contesta.

Lee el buzón una vez y reparte por el In-Reply-To. Lo que contesta a un correo
nuestro de Tests (la corrección, una tutoría o el aviso de un ajuste) se
responde con las preguntas de la instancia. Lo que contesta al feedback de una
Tarea, con la pregunta que se le hizo en esa tarea (modulos/tareas/tutoria.py).
Las de Tareas se atienden solo con el módulo Tareas encendido (MODULOS) y sin
elegir una semana; si no, quedan sin leer.

Es opcional y va aparte del ciclo del curso: se corre cuando uno quiera, no
tiene fecha, y si nunca se corre no pasa nada. `evaluar` deja estos correos sin
leer justamente para que los recoja este comando.

**La nota nunca se modifica.** Acá se explica y se enseña; corregir de nuevo
sería otra cosa y no es lo que hace.

La duda que no responde (un correo sin texto, el tope de vueltas, una de Tareas
sin su pregunta, un error del modelo o del envío) queda sin leer, como antes, y
además en el log como 'espera': el sitio la muestra en Tests › Responder dudas como
«espera a una persona».

    python -m modulos.tests.tutoria            # Tests (todas las semanas) y Tareas
    python -m modulos.tests.tutoria 4          # solo la semana 4 de Tests
    python -m modulos.tests.tutoria --dry-run  # muestra qué contestaría
"""

import sys
from collections import Counter

from modulos import datos as _datos
from modulos import ia
from modulos import rebotes as _rebotes
from modulos.datos import esquema as _esquema
from modulos.semestre import configuracion as _configuracion
from modulos.mail import buscar_no_leidos, enviar_correo, marcar_leidos

from . import config
from .evaluar import _normalizar_html_gpt
from .ia_prompts import responder_duda
from .preguntas import cargar_semana
from modulos.progreso import avanzar

# Tope de vueltas por alumno y semana (o tarea). La conversación es para
# resolver una duda, no para negociar la nota indefinidamente; pasado esto
# conviene que intervenga una persona. Es el valor por defecto: cada semestre
# lo cambia con limite_respuestas_tutoria (configuracion.json), que la página
# llama «Límite de respuestas por conversación». Vale para Tests y Tareas.
MAX_RONDAS = 4

TESTS, TAREAS = _datos.TESTS, _datos.TAREAS

# Los correos nuestros a los que un alumno puede contestar con una duda. El
# `feedback` es el de las tareas de 2026-2: no guardaba Message-ID, así que no
# calza con nada, pero tampoco estorba.
_ORIGENES = {TESTS: _esquema.DEL_AGENTE, TAREAS: _esquema.DEL_AGENTE + ("feedback",)}


def _anunciar_semestre() -> str:
    from modulos import semestre as _sem
    sid = _sem.activo_o_error()
    print(f"[TUTORIA] semestre {sid}")
    return sid


def _indice() -> dict:
    """{(flujo, Message-ID sin < >): el evento que lo produjo}, leyendo el log una vez."""
    indice = {}
    for fila in _datos.log.leer():
        flujo = fila.get("Flujo")
        mid = (fila.get("MessageId") or "").strip().strip("<>")
        if mid and fila.get("Evento") in _ORIGENES.get(flujo, ()):
            indice.setdefault((flujo, mid), fila)
    return indice


def _pendientes() -> dict[str, list[tuple[dict, dict]]]:
    """Correos sin leer que contestan a un correo nuestro, por flujo.

    Devuelve {flujo: [(correo entrante, evento que lo originó)]}. El
    emparejamiento es por In-Reply-To contra el MessageId de una 'evaluacion',
    una 'tutoria' o un 'ajuste' avisado; por eso solo se reconocen los correos
    enviados desde que ese id se guarda. Una duda de Tests no la puede atender
    la tutoría de Tareas ni al revés: las preguntas son otras.
    """
    salida = {TESTS: [], TAREAS: []}
    no_leidos = buscar_no_leidos()
    indice = _indice() if no_leidos else {}
    for corr in no_leidos:
        irt = (corr.get("in_reply_to") or "").strip().strip("<>")
        for flujo in (TESTS, TAREAS):
            origen = indice.get((flujo, irt)) if irt else None
            if origen:
                salida[flujo].append((corr, origen))
                break
    return salida


def _tutoria_tareas():
    """modulos.tareas.tutoria, cargado recién cuando hay dudas de Tareas.

    Cargarlo configura el modelo con los valores de Tareas (modulos/tareas/
    __init__.py); acá se vuelven a poner los de Tests, que siguen respondiendo.
    La de Tareas pasa su tope de tokens en cada llamada.
    """
    from modulos.tareas import tutoria as tutoria_tareas
    ia.configurar(config.cargar_api_key, config.MODELO, config.TEMPERATURA, config.MAX_TOKENS)
    return tutoria_tareas


def _plural(n: int, uno: str, varios: str) -> str:
    return f"{n} {uno if n == 1 else varios}"


def _cuenta(c: Counter, dry_run: bool, limite: int = MAX_RONDAS) -> str:
    """«2 respondidas · 1 fallida · 1 en el límite de 4 respuestas»."""
    partes = [f"{c['simulada']} por responder" if dry_run
              else _plural(c["respondida"], "respondida", "respondidas")]
    if c["fallida"]:
        partes.append(_plural(c["fallida"], "fallida", "fallidas"))
    if c["tope"]:
        partes.append(f"{c['tope']} en el límite de {limite} respuestas")
    if c["saltada"]:
        partes.append(_plural(c["saltada"], "saltada", "saltadas"))
    return " · ".join(partes)


def _sin_angulos(mid) -> str:
    return (mid or "").strip().strip("<>")


def _espera(corr: dict, flujo: str, item: str, correo: str, consulta: str, motivo: str) -> None:
    """Deja en el log una duda que la IA no respondió: espera a una persona.

    Es lo que el sitio muestra en Tests › Responder dudas y cuenta en Inicio. El
    correo queda sin leer y vuelve en la corrida siguiente: se anota una sola
    vez por correo (por su Message-ID o, sin él, por el texto). Si después se
    responde, queda su 'repregunta' con el mismo Message-ID y el sitio la da
    por respondida. Va sin Ronda: así no gasta vueltas del alumno.
    """
    mid = _sin_angulos(corr.get("message_id"))
    for f in _datos.log.leer(flujo=flujo, item=item, evento="espera"):
        if (f.get("Correo") or "").strip().lower() != correo:
            continue
        if (mid and _sin_angulos(f.get("MessageId")) == mid) or (
                not mid and (f.get("Respuesta") or "").strip() == consulta):
            return
    _datos.log.registrar("espera", flujo, item, correo,
                         MessageId=corr.get("message_id", ""),
                         RespondeA=corr.get("in_reply_to", ""),
                         Respuesta=consulta, Detalle=motivo)


def _responder_test(item: str, alumno: dict, nombre: str, consulta: str, historial: list[dict]):
    evaluacion = next(
        (h.get("EvaluacionIA", "") for h in reversed(historial)
         if h.get("Evento") == "evaluacion"), "")
    respuesta_original = next(
        (h.get("Respuesta", "") for h in historial
         if h.get("Evento") == "respuesta"), "")
    info = cargar_semana(int(item))
    gi = info.para_grupo(alumno.get("Grupo"))
    return responder_duda(
        gi.preguntas, gi.pautas, respuesta_original, evaluacion,
        consulta, nombre, historial=historial,
    )


def _atender(corr: dict, origen: dict, flujo: str, gente: dict, dry_run: bool,
             tareas=None, filas: dict | None = None, limite: int = MAX_RONDAS) -> str:
    """Una duda: la responde y la registra. Devuelve cómo terminó, para la cuenta.

    `tareas` es modulos.tareas.tutoria y `filas`, los feedback_<TAREA>.csv ya
    leídos; solo para las de Tareas. La que no responde queda en el log como
    'espera' (salvo en prueba), con el motivo. `limite`: cuántas veces se le
    responde como máximo en ese ítem (limite_respuestas_tutoria del semestre).
    """
    correo = (origen.get("Correo") or "").strip().lower()
    item = str(origen.get("Item"))
    alumno = gente.get(correo, {})
    nombre = alumno.get("Nombre") or correo
    consulta = (corr.get("texto") or "").strip()
    donde = f"semana {item}" if flujo == TESTS else item

    def espera(motivo: str) -> None:
        if not dry_run:
            _espera(corr, flujo, item, correo, consulta, motivo)

    if not consulta:
        print(f"  ⊘ {nombre} ({donde}): mensaje vacío, lo salto")
        espera("el correo no trae texto (puede venir solo un adjunto)")
        return "saltada"

    ronda = _datos.log.ultima_ronda(correo, flujo, item) + 1
    if ronda > limite:
        print(f"  ⊘ {nombre} ({donde}): ya recibió {limite} respuestas, "
              f"lo dejo para revisión humana")
        espera(f"ya recibió {limite} respuestas de la IA")
        return "tope"

    historial = _datos.log.conversacion(correo, flujo, item)
    ctx = None
    if flujo == TAREAS:
        try:
            ctx = tareas.contexto(correo, item, origen, historial, tareas.filas_de(item, filas))
        except tareas.SinContexto as e:
            print(f"  ⊘ {nombre} ({donde}): {e}; la dejo para revisión humana")
            espera(str(e))
            return "saltada"
        # Quien no está en la nómina de Tests tiene su nombre en el feedback.
        if not alumno.get("Nombre"):
            nombre = (ctx["fila"].get("alumno_nombre") or "").strip() or nombre

    if dry_run:
        print(f"  → {nombre} ({donde}, ronda {ronda}): "
              f"respondería a {len(consulta)} chars")
        return "simulada"

    try:
        if flujo == TESTS:
            html = _responder_test(item, alumno, nombre, consulta, historial)
        else:
            html = tareas.responder(item, ctx, consulta, nombre, historial)
    except Exception as e:  # noqa: BLE001
        print(f"  ✗ {nombre} ({donde}): error del modelo: {e}")
        _datos.log.registrar("error", flujo, item, correo,
                             Ronda=ronda, Detalle=f"tutoria: {e}")
        espera(f"error del modelo: {e}")
        return "fallida"

    meta = getattr(html, "meta", {}) or {}
    # Como en la corrección: a veces el modelo envuelve el HTML en ```html,
    # y así le llegaba al alumno.
    html = _normalizar_html_gpt(html)
    asunto = corr.get("asunto") or (f"Re: Módulo {item}" if flujo == TESTS else f"Re: {config.CURSO} {item}")
    if not asunto.lower().startswith("re:"):
        asunto = f"Re: {asunto}"

    try:
        id_respuesta = enviar_correo(
            correo, asunto, html, html=True,
            in_reply_to=corr.get("message_id") or None,
        )
    except Exception as e:  # noqa: BLE001
        print(f"  ✗ {nombre} ({donde}): modelo OK pero falló el envío: {e}")
        espera(f"falló el envío de la respuesta: {e}")
        return "fallida"

    # Se registran los dos lados de la vuelta. La nota no se toca: acá no
    # se llama a notas.registrar_nota a propósito.
    _datos.log.registrar("repregunta", flujo, item, correo,
                         Ronda=ronda, RespondeA=corr.get("in_reply_to", ""),
                         MessageId=corr.get("message_id", ""),
                         Respuesta=consulta)
    _datos.log.registrar("tutoria", flujo, item, correo,
                         Ronda=ronda, RespondeA=corr.get("message_id", ""),
                         MessageId=id_respuesta or "",
                         Modelo=meta.get("modelo") or config.MODELO,
                         Versiones=meta.get("versiones") or "",
                         TokensEntrada=meta.get("prompt_tokens") or "",
                         TokensSalida=meta.get("completion_tokens") or "",
                         EvaluacionIA=html)
    print(f"  ✓ {nombre} ({donde}, ronda {ronda}): respondida")
    return "respondida"


def main(semana: int | None = None, dry_run: bool = False) -> None:
    _anunciar_semestre()
    # El sitio corre la tutoría todos los días: de paso se revisa si rebotó
    # algún correo, para el aviso de Inicio. No marca nada en el buzón.
    _rebotes.revisar("tests")

    pendientes = _pendientes()
    de_tests = [(c, o) for c, o in pendientes[TESTS]
                if semana is None or str(o.get("Item")) == str(semana)]
    de_tareas = pendientes[TAREAS]
    ambito = f"semana {semana}" if semana is not None else "todas las semanas"
    print(f"Dudas sobre el feedback de Tests ({ambito}): {len(de_tests)}")

    # Las de Tareas: con el módulo encendido y sin una semana elegida. Si no,
    # quedan sin leer para la corrida siguiente (o para Gmail).
    tareas = None
    con_tareas = semana is None and config.modulo_encendido("tareas")
    if con_tareas:
        print(f"Dudas sobre el feedback de Tareas: {len(de_tareas)}")
    elif de_tareas:
        motivo = (f"se eligió la semana {semana}" if config.modulo_encendido("tareas")
                  else "el módulo Tareas está apagado")
        print(f"{_plural(len(de_tareas), 'respuesta', 'respuestas')} al feedback de Tareas "
              f"{'queda' if len(de_tareas) == 1 else 'quedan'} sin leer: {motivo}.")
        de_tareas = []
    if de_tareas:
        tareas = _tutoria_tareas()
        try:
            tareas.prompt_tutoria()
        except (FileNotFoundError, ValueError) as e:
            print(f"✗ Tareas: {e}. {_plural(len(de_tareas), 'duda queda', 'dudas quedan')} sin leer.")
            if not dry_run:
                for corr, origen in de_tareas:
                    _espera(corr, TAREAS, str(origen.get("Item")), (origen.get("Correo") or "").strip().lower(),
                            (corr.get("texto") or "").strip(), str(e))
            de_tareas = []

    if not de_tests and not de_tareas:
        print("Nada que responder.")
        return

    gente = {a["Correo"].strip().lower(): a
             for a in _datos.alumnos.leer() if a.get("Correo", "").strip()}

    # El tope del semestre (configuracion.json); sin la clave, MAX_RONDAS.
    limite = _configuracion.limite_respuestas_tutoria()
    if limite != MAX_RONDAS:
        print(f"Límite de respuestas por conversación: {limite}.")
    cuentas = {TESTS: Counter(), TAREAS: Counter()}
    procesados = []
    filas: dict = {}
    todas = [(c, o, TESTS) for c, o in de_tests] + [(c, o, TAREAS) for c, o in de_tareas]
    for corr, origen, flujo in avanzar(todas, "dudas"):
        estado = _atender(corr, origen, flujo, gente, dry_run, tareas, filas, limite)
        cuentas[flujo][estado] += 1
        if estado == "respondida":
            procesados.append(corr["uid"])

    if procesados:
        try:
            marcar_leidos(procesados)
        except Exception as e:  # noqa: BLE001
            print(f"  ⚠ no pude marcar como leídos (el trabajo ya está guardado): {e}")

    # Lo de Tests y lo de Tareas, por separado.
    print(f"\nTests: {_cuenta(cuentas[TESTS], dry_run, limite)}")
    if con_tareas:
        print(f"Tareas: {_cuenta(cuentas[TAREAS], dry_run, limite)}")


def _parsear_args(argv: list[str]) -> tuple[int | None, bool]:
    semana, dry_run = None, False
    for a in argv:
        if a in ("--dry-run", "--dry", "-n"):
            dry_run = True
        elif a.isdigit():
            semana = int(a)
        else:
            print(f"Argumento desconocido: {a}")
            print(__doc__)
            raise SystemExit(2)
    return semana, dry_run


if __name__ == "__main__":
    _semana, _dry = _parsear_args(sys.argv[1:])
    main(_semana, _dry)
