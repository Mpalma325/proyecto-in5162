"""
Cómo se empareja un correo del buzón con un alumno, y qué respuestas quedan fuera.

evaluar.py toma los correos sin leer que responden a la instancia
(respuestas.py) y los empareja con alumnos.csv: por lo asignado a mano, por el
hilo (el In-Reply-To o el References apunta a la pregunta que se le mandó a un
alumno en esa instancia), por el remitente o CorreosAlternativos, y por las
direcciones que la página dejó para todo el semestre (asignados.alias). Dos
casos quedaban fuera sin que nadie se enterara:

- La respuesta que alguien abrió en Gmail antes de evaluar: queda leída y la
  búsqueda de no leídos no la ve.
- La que no calza con ningún alumno: escribió desde otra dirección sin
  responder el hilo, o su correo cambió en alumnos.csv después del envío.

Este módulo busca además las leídas (`leidas`). La que responde al hilo de la
pregunta de su alumno entra en la evaluación sola, como una sin leer. Las demás
leídas, y las sin alumno que evaluar ve pasar (`fila_fuera`), quedan en
`tests_semanales/cache/fuera_<id>.json` (`guardar_fuera`). La página las
muestra en Tests › Evaluar respuestas y ahí se asignan a un alumno
(asignados.py). Lo asignado entra en la evaluación siguiente, leído o no.

Una leída no cuenta como perdida si su Message-ID ya está en el log, si
contesta un feedback (es una duda: la atiende la tutoría) o si el alumno ya
tiene su respuesta registrada (el log de 2026-2 no guardaba el Message-ID de
las respuestas). Una leída que responde al hilo de una pregunta pero viene de
la dirección de otro alumno no entra sola: queda fuera, con el alumno del hilo.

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
from modulos.mail.lectura import ids_de_cabeceras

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


def envios(semana: int | str) -> dict[str, str]:
    """La pregunta que se le mandó a cada alumno en esa instancia: {Message-ID sin ángulos: su correo}."""
    return {sin_angulos(f.get("MessageId")): (f.get("Correo") or "").strip().lower()
            for f in _datos.log.leer(flujo=_datos.TESTS, item=str(semana), evento="envio")
            if sin_angulos(f.get("MessageId"))}


def alumno_del_hilo(corr: dict, semana: int | str, envios_: dict | None = None) -> str:
    """El correo del alumno a cuya pregunta responde, por In-Reply-To o References; "" si a ninguna.

    Manda el padre directo: el In-Reply-To primero y después References, del
    más reciente al más antiguo. `envios_` es lo de envios(semana); sin
    pasarlo, se lee el log.
    """
    envios_ = envios(semana) if envios_ is None else envios_
    for mid in ids_de_cabeceras(corr):
        correo = envios_.get(sin_angulos(mid))
        if correo:
            return correo
    return ""


def _del_remitente(corr: dict, correos_a_alumno: dict, alias: dict) -> dict | None:
    """El alumno por la dirección que escribió: la de alumnos.csv o una que vale para todo el semestre."""
    remitente = (corr.get("remitente") or "").strip().lower()
    if remitente in correos_a_alumno:
        return correos_a_alumno[remitente]
    return correos_a_alumno.get(alias.get(remitente, ""))


def identificar_alumno(corr_recibido: dict, semana: int, filas_alumnos: list[dict],
                       asignados: dict | None = None, alias: dict | None = None,
                       envios_: dict | None = None) -> dict | None:
    """El alumno de un correo: el asignado a mano, el del hilo o el del remitente.

    `asignados` es lo de asignados.leer(semana) y `alias`, lo de
    asignados.alias(); sin pasarlos, se lee el archivo. Lo asignado a mano
    manda. Si ese alumno ya no está en la lista, se sigue como si no se hubiera
    asignado. Después, la pregunta a la que responde el hilo (In-Reply-To o
    References); después, la dirección: primero alumnos.csv y al final las
    direcciones que la página dejó para todo el semestre.
    """
    correos_a_alumno = mapa_correos(filas_alumnos)

    if asignados is None:
        asignados = _asignados.leer(semana)
    elegido = asignados.get(sin_angulos(corr_recibido.get("message_id")))
    if elegido and elegido != NINGUNO and elegido in correos_a_alumno:
        return correos_a_alumno[elegido]

    del_hilo = alumno_del_hilo(corr_recibido, semana, envios_)
    if del_hilo and del_hilo in correos_a_alumno:
        return correos_a_alumno[del_hilo]

    return _del_remitente(corr_recibido, correos_a_alumno, _asignados.alias() if alias is None else alias)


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


def fila_fuera(corr: dict, alumno: dict | None = None, remitente_conocido: bool = False) -> dict:
    """Lo que la página muestra de una respuesta que quedó fuera.

    `alumno`, si se sabe de quién es (una leída que calzó por el hilo); vacío si
    no calzó con nadie. `remitente_conocido`: si la dirección ya es de un alumno
    (en alumnos.csv o para todo el semestre). Si no lo es, asignar la respuesta
    en la página deja esa dirección para todo el semestre.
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
        "remitente_conocido": bool(remitente_conocido),
        "respuesta": (corr.get("texto") or "").strip()[:3000],
    }


@dataclass
class Leidas:
    """Lo que hay entre los leídos de una instancia."""
    asignadas: list[dict] = field(default_factory=list)  # asignadas a mano: entran en la evaluación
    del_hilo: list[dict] = field(default_factory=list)   # responden a la pregunta de su alumno: entran solas
    fuera: list[dict] = field(default_factory=list)      # sin evaluar ni asignar, como fila_fuera()
    error: str = ""                                      # si no se pudo revisar el buzón

    @property
    def incluidas(self) -> list[dict]:
        """Las que entran en la evaluación."""
        return [*self.asignadas, *self.del_hilo]


def leidas(info, filas: list[dict], asignados: dict, alias: dict | None = None) -> Leidas:
    """Las respuestas ya leídas de esta instancia que no se han procesado.

    Entran en la evaluación las asignadas a mano y las que responden al hilo de
    la pregunta que se le mandó a ese alumno en esta instancia (In-Reply-To o
    References), si no las escribió otro alumno. Las demás quedan fuera.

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
    alias = _asignados.alias() if alias is None else alias
    envios_ = envios(info.semana)
    correos_a_alumno = mapa_correos(filas)
    for corr in correos:
        mid = sin_angulos(corr.get("message_id"))
        if mid and mid in conocidos:
            continue  # ya procesada, o es un correo nuestro
        if es_repregunta(corr):
            continue  # una duda sobre el feedback: la atiende la tutoría
        elegido = asignados.get(mid)
        if elegido == NINGUNO:
            continue
        alumno = identificar_alumno(corr, info.semana, filas, asignados, alias, envios_)
        if alumno and elegido:
            resultado.asignadas.append(corr)
            continue
        por_remitente = _del_remitente(corr, correos_a_alumno, alias)
        if alumno:
            correo = alumno.get("Correo", "").strip().lower()
            estado = estados.get(correo) or {}
            if (estado.get("Respondio") or "").strip() or _datos.notas.esta_corregida(estado):
                continue  # su respuesta ya está registrada
            de_otro = por_remitente is not None and por_remitente.get("Correo", "").strip().lower() != correo
            if alumno_del_hilo(corr, info.semana, envios_) == correo and not de_otro:
                resultado.del_hilo.append(corr)
                continue
        resultado.fuera.append(fila_fuera(corr, alumno, por_remitente is not None))
    return resultado


def _orden(corr: dict) -> datetime:
    f = corr.get("fecha")
    if not isinstance(f, datetime):
        return datetime.min.replace(tzinfo=timezone.utc)
    return f if f.tzinfo else f.replace(tzinfo=timezone.utc)


def juntar(no_leidas: list[dict], incluidas: list[dict]) -> list[dict]:
    """Las sin leer y las leídas que entran, por fecha: la primera respuesta es la que cuenta.

    Un correo que alguien abrió en Gmail entre las dos búsquedas aparece en las
    dos: va una sola vez, la de las sin leer (se marca leído al procesarlo).
    """
    if not incluidas:
        return no_leidas
    vistos = {sin_angulos(c.get("message_id")) for c in no_leidas} - {""}
    nuevas = [c for c in incluidas if not sin_angulos(c.get("message_id")) or sin_angulos(c.get("message_id")) not in vistos]
    return sorted([*no_leidas, *nuevas], key=_orden)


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
