"""
Quiénes son los alumnos del semestre.

Refleja el archivo que sube el profesor (nombre y correo). El sistema solo le
agrega el grupo cuando lo asigna por primera vez. No se reescribe en cada
operación: el estado del curso vive en notas.csv, así este archivo no se toca
y no hay riesgo de perder datos al sobrescribirlo.

Es uno solo para todo el curso: antes había dos, uno para tests
(Nombre,Correo,Grupo) y otro para tareas (nombre,correo), con los mismos
alumnos escritos distinto.

La columna Grupo lleva la clave del grupo: en un semestre con la lista de
grupos (configuracion.json), `g1`, `g2`…; en uno de antes, `control` o
`tratamiento`. También vale el nombre del grupo, escrito a mano.
"""

import random

from . import _csv
from . import migracion as _migracion
from . import notas as _notas
from .esquema import ALUMNOS, COLUMNAS_ALUMNOS, TESTS

# Los dos grupos de un semestre sin la lista de grupos (2026-2 y antes).
CONTROL = "control"
TRATAMIENTO = "tratamiento"


def _grupos(semestre_id: str | None = None) -> tuple:
    from modulos.semestre import configuracion
    return configuracion.grupos(semestre_id)


def _es_legado(grupos) -> bool:
    from modulos.semestre import configuracion
    return grupos is None or configuracion.es_legado(grupos)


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
    """La clave del grupo con que se le envía (el primero si no tiene uno que exista)."""
    from modulos.semestre import configuracion
    fila = por_correo(semestre_id).get(correo.strip().lower())
    grupos = _grupos(semestre_id)
    if _es_legado(grupos):
        return (fila or {}).get("Grupo", "").strip().lower() or CONTROL
    return configuracion.grupo_efectivo((fila or {}).get("Grupo"), grupos).clave


def _correo(fila: dict) -> str:
    return (fila.get("Correo") or "").strip().lower()


def _grupo_efectivo(grupo: str | None, grupos=None) -> str:
    """El grupo con que se le envía, como se muestra en el aviso. En un
    semestre de antes, vacío es control, como en modulos/tests/enviar.py; con
    la lista de grupos, el nombre del suyo, o el del primero si no tiene uno
    que exista."""
    if _es_legado(grupos):
        return (grupo or "").strip().lower() or CONTROL
    from modulos.semestre import configuracion
    return configuracion.grupo_efectivo(grupo, grupos).nombre


def con_test_enviado(notas: list[dict]) -> set[str]:
    """Los correos que ya recibieron al menos un test (Enviado en notas.csv): su grupo no se cambia."""
    return {_correo(f) for f in notas if f.get("Flujo") == TESTS and (f.get("Enviado") or "").strip()}


def grupos_cambiados(antes: list[dict], despues: list[dict], notas: list[dict], grupos=None) -> list[str]:
    """Los cambios de grupo que no se permiten: los de quien ya recibió un test.

    Cambiarlo haría que Resultados lo cuente en el grupo nuevo también en los
    tests pasados, que recibió en la versión del otro. Antes del primer envío se
    cambia libremente. Devuelve «Ana Pérez (ana@x.cl, control → tratamiento)»
    por cada uno, en el orden de `despues`; con la lista de grupos (`grupos`,
    los del semestre), con sus nombres: «(ana@x.cl, Grupo 1 → Grupo 3)».
    Gemela de gruposCambiados (web/public/comun.js).
    """
    fijos = con_test_enviado(notas)
    previo = {_correo(f): _grupo_efectivo(f.get("Grupo"), grupos) for f in antes if _correo(f)}
    salida = []
    for f in despues:
        correo = _correo(f)
        if correo not in fijos or correo not in previo:
            continue
        nuevo = _grupo_efectivo(f.get("Grupo"), grupos)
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

    Con semilla fija para que sea reproducible: con la misma lista, el envío
    real asigna lo mismo que mostró la simulación. En un semestre de antes,
    mitad control y mitad tratamiento, como siempre. Con la lista de grupos,
    cada nuevo va a uno de los grupos con menos alumnos (`reparto`): los
    tamaños quedan a lo más a uno de distancia, salvo que ya vinieran más
    desparejos de lo que los nuevos alcanzan a emparejar. Con un solo grupo
    no se reparte nada.

    Quien ya recibió un test sin grupo (los grupos se prendieron después del
    primer envío) lo recibió en la versión del primer grupo (control), y
    queda en él: su grupo no cambia después del primer test
    (grupos_cambiados). Se reparten solo los demás.
    """
    grupos = _grupos(semestre_id)
    legado = _es_legado(grupos)
    filas = leer(semestre_id)
    if not legado and len(grupos) < 2:
        return filas, 0
    ya_recibieron = con_test_enviado(_notas.leer(semestre_id))
    sin_grupo = [f for f in filas if not f.get("Grupo", "").strip()]
    nuevos = []
    for fila in sin_grupo:
        if _correo(fila) in ya_recibieron:
            fila["Grupo"] = CONTROL if legado else grupos[0].clave
        else:
            nuevos.append(fila)
    if legado:
        mitad = len(nuevos) // 2
        asignaciones = [CONTROL] * mitad + [TRATAMIENTO] * (len(nuevos) - mitad)
    else:
        con_grupo = [f.get("Grupo") for f in filas if f.get("Grupo", "").strip()]
        asignaciones = reparto(len(nuevos), grupos, con_grupo)
    random.Random(semilla).shuffle(asignaciones)
    for fila, grupo in zip(nuevos, asignaciones):
        fila["Grupo"] = grupo
    return filas, len(sin_grupo)


def reparto(n: int, grupos, ya: list | None = None) -> list[str]:
    """Las claves de grupo para n alumnos nuevos, en el orden de la lista (se
    desordenan después): cada uno va al grupo con menos alumnos contando los
    que ya tienen (`ya`, los valores de su columna Grupo), y en un empate al
    primero de la lista."""
    from modulos.semestre import configuracion
    cuenta = {g.clave: 0 for g in grupos}
    for valor in ya or []:
        g = configuracion.resolver(valor, grupos)
        if g:
            cuenta[g.clave] += 1
    orden = list(cuenta)
    salida = []
    for _ in range(n):
        clave = min(orden, key=lambda c: cuenta[c])  # en un empate, min se queda con el primero
        cuenta[clave] += 1
        salida.append(clave)
    return sorted(salida, key=orden.index)


def cuantos_por_grupo(filas: list[dict], grupos) -> list[tuple]:
    """[(grupo, cuántos)] en el orden de la lista. Quien no tiene un grupo que exista no se cuenta."""
    from modulos.semestre import configuracion
    cuenta = {g.clave: 0 for g in grupos}
    for f in filas:
        g = configuracion.resolver(f.get("Grupo"), grupos)
        if g:
            cuenta[g.clave] += 1
    return [(g, cuenta[g.clave]) for g in grupos]


def asignar_grupos_faltantes(semilla: int, semestre_id: str | None = None) -> int:
    """Reparte los grupos entre quienes aún no tienen, y lo guarda (ver con_grupos).

    Solo toca a los que están sin asignar: el grupo de un alumno no cambia
    nunca una vez puesto, porque define qué versión de pregunta le tocó.

    Devuelve cuántos se asignaron.
    """
    filas, nuevos = con_grupos(semilla, semestre_id)
    if nuevos:
        escribir(filas, semestre_id)
    return nuevos
