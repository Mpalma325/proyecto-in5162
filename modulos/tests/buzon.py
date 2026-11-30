"""
Cómo se empareja un correo del buzón con un alumno, y qué respuestas quedan fuera.

evaluar.py toma los correos sin leer que responden a la instancia
(respuestas.py) y los empareja con alumnos.csv: por el hilo (el In-Reply-To
apunta al envío de un alumno), por el remitente o por CorreosAlternativos. Dos
casos quedaban fuera sin que nadie se enterara:

- La respuesta que alguien abrió en Gmail antes de evaluar: queda leída y la
  búsqueda de no leídos no la ve.
- La que no calza con ningún alumno: escribió desde otra dirección sin
  responder el hilo, o su correo cambió en alumnos.csv después del envío.

Este módulo las encuentra (`leidas`, y `fila_fuera` para las sin alumno que
evaluar ve pasar) y las deja en `tests_semanales/cache/fuera_<id>.json`
(`guardar_fuera`). La página las muestra en Tests › Evaluar respuestas y ahí se
asignan a un alumno (asignados.py). Lo asignado entra en la evaluación
siguiente, leído o no.

Las leídas sin asignar no se evalúan solas: pudo abrirlas alguien que decidió
no evaluarlas, y evaluar manda el feedback y deja la nota. Se avisan con
nombre. Una leída no cuenta como perdida si su Message-ID ya está en el log, si
contesta un feedback (es una duda: la atiende la tutoría) o si el alumno ya
tiene su respuesta registrada (el log de 2026-2 no guardaba el Message-ID de
las respuestas).

Nada de esto marca ni desmarca correos: la tutoría usa «sin leer» como señal de
duda pendiente.
"""

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from modulos import datos as _datos
from modulos import semestre as _semestre
from modulos.datos import esquema as _esquema

from . import asignados as _asignados
from . import respuestas as _respuestas
from .asignados import NINGUNO, sin_angulos


def mapa_correos(filas_alumnos: list[dict]) -> dict:
    """Correo -> alumno, incluyendo los alternativos.

    Algunos alumnos responden desde una cuenta distinta a la que tienen
    registrada. Para esos casos se puede agregar una columna
    "CorreosAlternativos" en alumnos.csv, con los correos separados por ";".
    Sin esa columna todo funciona igual que antes.
    """
    mapa = {}
    for f in filas_alumnos:
        principal = f.get("Correo", "").strip().lower()
        if principal:
            mapa[principal] = f
        for alt in (f.get("CorreosAlternativos") or "").split(";"):
            alt = alt.strip().lower()
            if alt:
                mapa[alt] = f
    return mapa


def identificar_alumno(corr_recibido: dict, semana: int, filas_alumnos: list[dict],
                       asignados: dict | None = None) -> dict | None:
    """El alumno de un correo: el asignado a mano, el del hilo o el del remitente.

    `asignados` es lo de asignados.leer(semana); sin pasarlo, se lee el archivo.
    Lo asignado a mano manda. Si ese alumno ya no está en la lista, se sigue
    como si no se hubiera asignado.
    """
    correos_a_alumno = mapa_correos(filas_alumnos)

    if asignados is None:
        asignados = _asignados.leer(semana)
    elegido = asignados.get(sin_angulos(corr_recibido.get("message_id")))
    if elegido and elegido != NINGUNO and elegido in correos_a_alumno:
        return correos_a_alumno[elegido]

    irt = corr_recibido.get("in_reply_to", "").strip()
    if irt:
        correo_match = _datos.log.correo_de_message_id(irt, _datos.TESTS, semana)
        if correo_match and correo_match.lower() in correos_a_alumno:
            return correos_a_alumno[correo_match.lower()]

    remitente = corr_recibido.get("remitente", "").lower()
    if remitente in correos_a_alumno:
        return correos_a_alumno[remitente]

    return None


def es_repregunta(corr: dict) -> bool:
    """Si el correo contesta a un feedback nuestro en vez de a la pregunta.

    Se decide por el In-Reply-To: si apunta al Message-ID de una evaluación o de
    una tutoría que ya mandamos, el alumno está preguntando sobre su corrección.
    Solo funciona para feedback enviado después de que se empezó a guardar ese
    id; lo anterior no es distinguible y sigue tratándose como respuesta.
    """
    irt = (corr.get("in_reply_to") or "").strip()
    if not irt:
        return False
    origen = _datos.log.fila_por_message_id(irt, eventos=_esquema.DEL_AGENTE, flujo=_datos.TESTS)
    return origen is not None


def respuestas_registradas() -> set[str]:
    """Los Message-ID de los correos de alumnos que ya se procesaron.

    Son los de cada 'respuesta' de tests del log, también las que llegaron
    duplicadas. Se lee el log una sola vez por corrida, no una por correo.
    """
    return {sin_angulos(f.get("MessageId"))
            for f in _datos.log.leer(flujo=_datos.TESTS, evento="respuesta")
            if sin_angulos(f.get("MessageId"))}


def _ids_del_log() -> set[str]:
    """Todos los Message-ID que el log de tests conoce: lo que mandamos y lo que ya se procesó."""
    return {sin_angulos(f.get("MessageId")) for f in _datos.log.leer(flujo=_datos.TESTS)
            if sin_angulos(f.get("MessageId"))}


def fila_fuera(corr: dict, alumno: dict | None = None) -> dict:
    """Lo que la página muestra de una respuesta que quedó fuera.

    `alumno`, si se sabe de quién es (una leída que calzó por el hilo); vacío si
    no calzó con nadie.
    """
    fecha = corr.get("fecha")
    return {
        "message_id": (corr.get("message_id") or "").strip(),
        "remitente": (corr.get("remitente") or "").strip().lower(),
        "asunto": corr.get("asunto") or "",
        "fecha": fecha.isoformat() if hasattr(fecha, "isoformat") else str(fecha or ""),
        "leida": bool(corr.get("leida")),
        "alumno": (alumno or {}).get("Correo", "").strip().lower(),
        "nombre": (alumno or {}).get("Nombre", ""),
        "respuesta": (corr.get("texto") or "").strip()[:3000],
    }


@dataclass
class Leidas:
    """Lo que hay entre los leídos de una instancia."""
    incluidas: list[dict] = field(default_factory=list)  # asignadas a mano: entran en la evaluación
    fuera: list[dict] = field(default_factory=list)      # sin evaluar ni asignar, como fila_fuera()
    error: str = ""                                      # si no se pudo revisar el buzón


def leidas(info, filas: list[dict], asignados: dict) -> Leidas:
    """Las respuestas ya leídas de esta instancia que no se han procesado.

    Nunca levanta excepción: si el buzón falla, lo dice en `error` y la
    evaluación sigue con las no leídas, como antes.
    """
    resultado = Leidas()
    try:
        correos = _respuestas.leidas(info)
    except Exception as e:  # noqa: BLE001
        resultado.error = f"{type(e).__name__}: {e}"
        return resultado
    if not correos:
        return resultado

    conocidos = _ids_del_log()
    estados = {e["Correo"].strip().lower(): e
               for e in _datos.notas.leer(flujo=_datos.TESTS, item=info.semana)}
    for corr in correos:
        mid = sin_angulos(corr.get("message_id"))
        if mid and mid in conocidos:
            continue  # ya procesada, o es un correo nuestro
        if es_repregunta(corr):
            continue  # una duda sobre el feedback: la atiende la tutoría
        elegido = asignados.get(mid)
        if elegido == NINGUNO:
            continue
        alumno = identificar_alumno(corr, info.semana, filas, asignados)
        if alumno and elegido:
            resultado.incluidas.append(corr)
            continue
        if alumno:
            estado = estados.get(alumno.get("Correo", "").strip().lower()) or {}
            if (estado.get("Respondio") or "").strip() or _datos.notas.esta_corregida(estado):
                continue  # su respuesta ya está registrada
        resultado.fuera.append(fila_fuera(corr, alumno))
    return resultado


def _orden(corr: dict) -> datetime:
    f = corr.get("fecha")
    if not isinstance(f, datetime):
        return datetime.min.replace(tzinfo=timezone.utc)
    return f if f.tzinfo else f.replace(tzinfo=timezone.utc)


def juntar(no_leidas: list[dict], incluidas: list[dict]) -> list[dict]:
    """Las sin leer y las leídas asignadas a mano, por fecha: la primera respuesta es la que cuenta."""
    if not incluidas:
        return no_leidas
    return sorted([*no_leidas, *incluidas], key=_orden)


def ruta_fuera(item: int | str) -> Path:
    return _semestre.raiz() / "tests_semanales" / "cache" / f"fuera_{item}.json"


def guardar_fuera(item: int | str, fuera: list[dict], error_leidas: str = "") -> Path:
    """Deja para la página lo que quedó fuera de la evaluación de esa instancia.

    Lo escriben evaluar (también al simular) y chequeo; vale lo último que miró
    el buzón. `leidas` dice si se pudieron revisar las leídas.
    """
    destino = ruta_fuera(item)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps({
        "instancia": int(item),
        "revisado": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "leidas": "no se pudieron revisar: " + error_leidas if error_leidas else "revisadas",
        "fuera": fuera,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return destino


def describir(fila: dict) -> str:
    """Una línea para la salida de un trabajo: quién o desde dónde, cuándo y qué pasó."""
    cuando = fila.get("fecha", "")[:16].replace("T", " ")
    if fila.get("alumno"):
        return f"{fila.get('nombre') or fila['alumno']} ({cuando}): leída en Gmail, sin evaluar"
    marca = ", leída en Gmail" if fila.get("leida") else ""
    return f"{fila.get('remitente') or '?'} ({cuando}{marca}): no calzó con ningún alumno · «{fila.get('asunto', '')[:60]}»"


def avisar(fuera: list[dict], error_leidas: str = "") -> None:
    """El bloque de la salida que dice qué quedó fuera y dónde se recupera."""
    if error_leidas:
        print(f"⚠ No pude revisar las respuestas ya leídas en Gmail: {error_leidas}")
    if not fuera:
        return
    leidas_ = sum(1 for f in fuera if f.get("alumno"))
    sin_alumno = len(fuera) - leidas_
    partes = [f"{sin_alumno} sin alumno" if sin_alumno else "", f"{leidas_} leídas en Gmail" if leidas_ else ""]
    print(f"\nFuera de la evaluación: {len(fuera)} ({', '.join(p for p in partes if p)}). "
          "Se asignan a un alumno en Tests › Evaluar respuestas.")
    for f in fuera:
        print(f"  ⚠ {describir(f)}")
