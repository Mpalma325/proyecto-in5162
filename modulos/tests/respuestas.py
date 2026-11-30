"""
Con qué se reconocen en el buzón las respuestas a una instancia de test.

En el formato antiguo (2026-2), por «Módulo N» en el asunto, como siempre. En
los semestres nuevos, por el Message-ID de la pregunta que se le mandó a cada
alumno (el evento `envio` del log), y por el nombre visible («Control 2») en
el asunto si el correo no responde a ningún envío conocido. El buzón no sabe
del log: el flujo le pasa los ids (modulos/mail/lectura.py).

Las respuestas ya leídas (alguien las abrió en Gmail) se buscan solo por el
hilo, en los dos formatos: `leidas`.
"""

from datetime import datetime, timedelta

from modulos import datos
from modulos.mail import buscar_respuestas_leidas

from .preguntas import SemanaInfo


def _envios(semana: int) -> tuple[set, set, object]:
    """Los Message-ID de los envíos de esta instancia, los de las demás y el día del primero."""
    propios, ajenos, fechas = set(), set(), []
    for e in datos.log.leer(flujo=datos.TESTS, evento="envio"):
        mid = (e.get("MessageId") or "").strip()
        if not mid:
            continue
        if str(e.get("Item", "")).strip() == str(semana):
            propios.add(mid)
            try:
                fechas.append(datetime.fromisoformat((e.get("Timestamp") or "").strip()).date())
            except ValueError:
                pass
        else:
            ajenos.add(mid)
    return propios, ajenos, min(fechas) if fechas else None


def criterio(info: SemanaInfo) -> dict:
    """Los argumentos extra de buscar_respuestas_semana para esta instancia ({} en el formato antiguo)."""
    if info.legado:
        return {}
    propios, ajenos, _ = _envios(info.semana)
    return {"nombre": info.nombre, "propios": propios, "ajenos": ajenos}


def leidas(info: SemanaInfo) -> list[dict]:
    """Los correos ya leídos que responden por hilo al envío de esta instancia.

    Desde el día antes del primer envío (por la zona horaria del servidor).
    Sin envíos con Message-ID no hay con qué reconocerlos: lista vacía.
    """
    propios, ajenos, primero = _envios(info.semana)
    if not propios:
        return []
    return buscar_respuestas_leidas(propios, ajenos, desde=primero - timedelta(days=1) if primero else None)
