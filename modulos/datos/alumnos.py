"""
Quiénes son los alumnos del semestre.

Refleja el archivo que sube el profesor (nombre y correo). El sistema solo le
agrega el grupo cuando lo asigna por primera vez. No se reescribe en cada
operación: el estado del curso vive en notas.csv, así este archivo no se toca
y no hay riesgo de perder datos al sobrescribirlo.

Es uno solo para todo el curso: antes había dos, uno para tests
(Nombre,Correo,Grupo) y otro para tareas (nombre,correo), con los mismos
alumnos escritos distinto.
"""

import random

from . import _csv
from . import migracion as _migracion
from . import notas as _notas
from .esquema import ALUMNOS, COLUMNAS_ALUMNOS, TESTS

CONTROL = "control"
TRATAMIENTO = "tratamiento"


def leer(semestre_id: str | None = None) -> list[dict]:
    _migracion.asegurar(semestre_id)
    return _csv.leer(ALUMNOS, semestre_id)


def escribir(filas: list[dict], semestre_id: str | None = None):
    return _csv.escribir(ALUMNOS, filas, COLUMNAS_ALUMNOS, semestre_id)


def correos(semestre_id: str | None = None) -> list[str]:
    return [
        f["Correo"].strip().lower()
        for f in leer(semestre_id)
        if f.get("Correo", "").strip()
    ]


def por_correo(semestre_id: str | None = None) -> dict:
    return {
        f["Correo"].strip().lower(): f
        for f in leer(semestre_id)
        if f.get("Correo", "").strip()
    }


def grupo_de(correo: str, semestre_id: str | None = None) -> str:
    fila = por_correo(semestre_id).get(correo.strip().lower())
    return (fila or {}).get("Grupo", "").strip().lower() or CONTROL


def _correo(fila: dict) -> str:
    return (fila.get("Correo") or "").strip().lower()


def _grupo_efectivo(grupo: str | None) -> str:
    """El grupo con que se le envía: vacío es control, como en modulos/tests/enviar.py."""
    return (grupo or "").strip().lower() or CONTROL


def con_test_enviado(notas: list[dict]) -> set[str]:
    """Los correos que ya recibieron al menos un test (Enviado en notas.csv): su grupo no se cambia."""
    return {_correo(f) for f in notas if f.get("Flujo") == TESTS and (f.get("Enviado") or "").strip()}


def grupos_cambiados(antes: list[dict], despues: list[dict], notas: list[dict]) -> list[str]:
    """Los cambios de grupo que no se permiten: los de quien ya recibió un test.

    Cambiarlo haría que Resultados lo cuente en el grupo nuevo también en los
    tests pasados, que recibió en la versión del otro. Antes del primer envío se
    cambia libremente. Devuelve «Ana Pérez (ana@x.cl, control → tratamiento)»
    por cada uno, en el orden de `despues`. Gemela de gruposCambiados
    (web/public/comun.js).
    """
    fijos = con_test_enviado(notas)
    previo = {_correo(f): _grupo_efectivo(f.get("Grupo")) for f in antes if _correo(f)}
    salida = []
    for f in despues:
        correo = _correo(f)
        if correo not in fijos or correo not in previo:
            continue
        nuevo = _grupo_efectivo(f.get("Grupo"))
        texto = f"{(f.get('Nombre') or '').strip() or correo} ({correo}, {previo[correo]} → {nuevo})"
        if nuevo != previo[correo] and texto not in salida:
            salida.append(texto)
    return salida


def texto_grupos_cambiados(lista: list[str]) -> str:
    """Lo mismo que textoGruposCambiados (web/public/comun.js)."""
    quienes = lista[0] if len(lista) == 1 else f"{', '.join(lista[:-1])} y {lista[-1]}"
    return f"Ya {'recibió' if len(lista) == 1 else 'recibieron'} un test y su grupo no se cambia: {quienes}."


def con_grupos(semilla: int, semestre_id: str | None = None) -> tuple[list[dict], int]:
    """Las filas de alumnos.csv con el grupo que les tocaría a quienes aún no
    tienen, y cuántos son. No guarda nada: es lo que usa una simulación.

    Mitad y mitad, y con semilla fija para que sea reproducible: con la misma
    lista, el envío real asigna lo mismo que mostró la simulación.

    Quien ya recibió un test sin grupo (los grupos se prendieron después del
    primer envío) lo recibió en la versión de control, y queda en control: su
    grupo no cambia después del primer test (grupos_cambiados). Se reparten
    solo los demás.
    """
    filas = leer(semestre_id)
    ya_recibieron = con_test_enviado(_notas.leer(semestre_id))
    sin_grupo = [f for f in filas if not f.get("Grupo", "").strip()]
    nuevos = []
    for fila in sin_grupo:
        if _correo(fila) in ya_recibieron:
            fila["Grupo"] = CONTROL
        else:
            nuevos.append(fila)
    mitad = len(nuevos) // 2
    asignaciones = [CONTROL] * mitad + [TRATAMIENTO] * (len(nuevos) - mitad)
    random.Random(semilla).shuffle(asignaciones)
    for fila, grupo in zip(nuevos, asignaciones):
        fila["Grupo"] = grupo
    return filas, len(sin_grupo)


def asignar_grupos_faltantes(semilla: int, semestre_id: str | None = None) -> int:
    """Reparte control/tratamiento entre quienes aún no tienen grupo, y lo guarda.

    Solo toca a los que están sin asignar: el grupo de un alumno no cambia
    nunca una vez puesto, porque define qué versión de pregunta le tocó.

    Devuelve cuántos se asignaron.
    """
    filas, nuevos = con_grupos(semilla, semestre_id)
    if nuevos:
        escribir(filas, semestre_id)
    return nuevos
