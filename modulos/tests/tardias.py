"""
Las respuestas de un test que llegan después del cierre de su instancia.

La evaluación regular (evaluar.py, también la que corre sola al cierre) no las
corrige: las deja como están en el buzón y las anota en
`tests_semanales/cache/tardias_<id>.json`. La página las muestra en Tests ›
Evaluar respuestas, «Respuestas tardías» (web/public/tardias.js), con el
alumno, la hora de llegada y cuánto tarde llegó. Ahí el docente elige:

- «Corregir ahora»: un tests.evaluar con `tardias: true` y los correos
  elegidos (`evaluar --tardias --solo ...`), que corrige solo esas;
- programarlas: el mismo trabajo con `a_las`, como el evaluar del cierre;
- «No corregir»: queda en `tests_semanales/data/tardias.csv`
  (Instancia, Alumno, Decision) y la lista lo muestra. Se deshace en la página.

Qué es tardía: la primera respuesta de un alumno todavía sin corrección cuya
fecha (la del correo) es posterior al Cierre de la instancia. Si ese alumno
manda otra, espera con la primera. Si su primera respuesta llegó a tiempo, la
de después del cierre es una repetida y sigue el camino de siempre (el aviso
de duplicado). El formato antiguo (2026-2) no tiene Cierre: nada es tardío.

Al corregirla, su 'respuesta' en el log lleva `tardia; atraso_min=N` en el
Detalle (datos.log.es_tardia), para que Resultados la distinga.

La lista la escriben evaluar (también al simular), chequeo y este módulo, que
revisa el buzón de las instancias ya cerradas sin tocar nada (no marca ni
desmarca correos). El sitio lo pide solo, una vez al día (web/src/index.ts,
programado()):

    python -m modulos.tests.tardias        # todas las instancias cerradas
    python -m modulos.tests.tardias 7      # solo la instancia 7
"""

import csv
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

from modulos import datos as _datos
from modulos import semestre as _semestre
from modulos.mail import buscar_respuestas_semana

from . import asignados as _asignados
from . import buzon as _buzon
from . import config
from .preguntas import SemanaInfo, instancias, leer_archivo
from .respuestas import criterio as _criterio

COLUMNAS = ["Instancia", "Alumno", "Decision"]
NO_CORREGIR = "no corregir"


def ruta(instancia: int | str) -> Path:
    return _semestre.raiz() / "tests_semanales" / "cache" / f"tardias_{instancia}.json"


def ruta_decisiones() -> Path:
    return config.DATA / "tardias.csv"


def cierre_de(info: SemanaInfo) -> datetime | None:
    """La hora de cierre de la instancia, con zona; None en el formato antiguo o sin Cierre."""
    if info.legado or not (info.cierre or "").strip():
        return None
    try:
        d = datetime.fromisoformat(info.cierre.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.astimezone()


def _fecha(corr: dict) -> datetime | None:
    f = corr.get("fecha")
    if not isinstance(f, datetime):
        return None
    return f if f.tzinfo else f.astimezone()


def atraso_min(corr: dict, cierre: datetime | None) -> int | None:
    """Cuántos minutos después del cierre llegó (al menos 1); None si llegó a tiempo o no se sabe."""
    f = _fecha(corr)
    if cierre is None or f is None or f <= cierre:
        return None
    return max(1, math.ceil((f - cierre).total_seconds() / 60))


def texto_atraso(minutos: int) -> str:
    """«25 min», «3 h 10 min», «2 d 4 h»."""
    if minutos < 60:
        return f"{minutos} min"
    horas, mins = divmod(minutos, 60)
    if horas < 24:
        return f"{horas} h" + (f" {mins} min" if mins else "")
    dias, horas = divmod(horas, 24)
    return f"{dias} d" + (f" {horas} h" if horas else "")


def marca(minutos: int) -> str:
    """El Detalle de la 'respuesta' de una tardía corregida."""
    return f"{_datos.log.TARDIA}; atraso_min={minutos}"


def fila(corr: dict, alumno: dict, minutos: int) -> dict:
    """Lo que la página muestra de una respuesta tardía."""
    fecha = corr.get("fecha")
    return {
        "message_id": (corr.get("message_id") or "").strip(),
        "alumno": (alumno.get("Correo") or "").strip().lower(),
        "nombre": alumno.get("Nombre", ""),
        "fecha": fecha.isoformat() if hasattr(fecha, "isoformat") else str(fecha or ""),
        "atraso_min": minutos,
        "atraso": texto_atraso(minutos),
        "leida": bool(corr.get("leida")),
        "respuesta": (corr.get("texto") or "").strip()[:3000],
    }


class Plazo:
    """Decide, correo por correo y en orden de llegada, cuáles llegaron después del cierre.

    Lo usan evaluar, chequeo y revisar(), con el mismo criterio: la primera
    respuesta de cada alumno sin corrección decide. `es_tardia` se llama con
    cada correo de un alumno ya identificado.
    """

    def __init__(self, info: SemanaInfo):
        self.cierre = cierre_de(info)
        self._tardias: dict[str, dict] = {}
        self._a_tiempo: set[str] = set()
        self._hechas: set[str] = set()

    def es_tardia(self, corr: dict, alumno: dict, corregido: bool) -> bool:
        """Si el correo queda con las tardías. `corregido`: si el alumno ya tiene su corrección."""
        if self.cierre is None:
            return False
        correo = (alumno.get("Correo") or "").strip().lower()
        if correo in self._tardias:
            return True  # una segunda respuesta espera con la primera
        if corregido or correo in self._a_tiempo:
            return False
        minutos = atraso_min(corr, self.cierre)
        if minutos is None:
            self._a_tiempo.add(correo)
            return False
        self._tardias[correo] = fila(corr, alumno, minutos)
        return True

    def atraso(self, correo: str) -> int | None:
        f = self._tardias.get(correo.strip().lower())
        return f["atraso_min"] if f else None

    def hecha(self, correo: str) -> None:
        """La tardía de ese alumno se corrigió en esta corrida: ya no está pendiente."""
        self._hechas.add(correo.strip().lower())

    @property
    def lista(self) -> list[dict]:
        """Las pendientes, por hora de llegada."""
        return sorted((f for c, f in self._tardias.items() if c not in self._hechas), key=lambda f: f["fecha"])


# ---------------------------------------------------------------- lo que decidió el docente

def no_corregir(instancia: int | str) -> set[str]:
    """Los alumnos de esa instancia cuya tardía el docente decidió no corregir."""
    path = ruta_decisiones()
    if not path.exists():
        return set()
    with path.open(encoding="utf-8-sig", newline="") as f:
        return {(x.get("Alumno") or "").strip().lower() for x in csv.DictReader(f)
                if str(x.get("Instancia") or "").strip() == str(instancia)
                and (x.get("Decision") or "").strip().lower() == NO_CORREGIR
                and "@" in (x.get("Alumno") or "")}


def escribir_decisiones(filas: list[dict]) -> Path:
    """Reescribe tardias.csv (lo usan las pruebas; la página escribe el suyo)."""
    path = ruta_decisiones()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS, extrasaction="ignore")
        w.writeheader()
        for x in filas:
            w.writerow({c: x.get(c, "") for c in COLUMNAS})
    return path


# ---------------------------------------------------------------- la lista para la página

def guardar(info: SemanaInfo, lista: list[dict], error_leidas: str = "") -> Path | None:
    """Deja para la página las tardías pendientes de esa instancia. Sin Cierre no escribe nada."""
    cierre = cierre_de(info)
    if cierre is None:
        return None
    destino = ruta(info.semana)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps({
        "instancia": int(info.semana),
        "cierre": cierre.isoformat(),
        "revisado": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "leidas": "no se pudieron revisar: " + error_leidas if error_leidas else "revisadas",
        "tardias": lista,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return destino


def avisar(lista: list[dict], decididas: set[str] = frozenset(), corrida_tardias: bool = False) -> None:
    """El bloque de la salida que dice qué llegó después del cierre y dónde se decide."""
    if not lista:
        return
    if corrida_tardias:
        print(f"\nTardías que quedan pendientes: {len(lista)}.")
    else:
        print(f"\nLlegaron después del cierre: {len(lista)}. Esta evaluación no las corrige: "
              "se deciden en Tests › Evaluar respuestas, «Respuestas tardías».")
    for f in lista:
        decision = " (no se corrige)" if f["alumno"] in decididas else ""
        print(f"  ⋯ {f['nombre'] or f['alumno']}: {f['atraso']} tarde{decision}")


def revisar(info: SemanaInfo, filas: list[dict]) -> tuple[list[dict], str]:
    """Las tardías pendientes de una instancia, mirando el buzón sin tocarlo (sin leer y leídas).

    Con el mismo criterio que evaluar: lo ya procesado, las dudas sobre el
    feedback, lo marcado «no es de un alumno» y lo que no calza con un alumno no
    cuentan. Devuelve (lista, error al revisar las leídas).
    """
    correos = buscar_respuestas_semana(info.semana, **_criterio(info))
    asignados = _asignados.leer(info.semana)
    alias = _asignados.alias()
    leidas = _buzon.leidas(info, filas, asignados, alias)
    registradas = _buzon.respuestas_registradas()
    envios = _buzon.envios(info.semana)
    estados = {e["Correo"].strip().lower(): e for e in _datos.notas.leer(flujo=_datos.TESTS, item=info.semana)}
    plazo = Plazo(info)
    for c in _buzon.juntar(correos, leidas.incluidas):
        mid = _buzon.sin_angulos(c.get("message_id"))
        if mid in registradas or _buzon.es_repregunta(c) or asignados.get(mid) == _asignados.NINGUNO:
            continue
        alumno = _buzon.identificar_alumno(c, info.semana, filas, asignados, alias, envios)
        if alumno:
            estado = estados.get(alumno.get("Correo", "").strip().lower())
            plazo.es_tardia(c, alumno, _datos.notas.esta_corregida(estado))
    return plazo.lista, leidas.error


def main(instancia: int | None = None, ahora: datetime | None = None) -> int:
    """Revisa el buzón de una instancia, o de todas las confirmadas que ya cerraron, y deja sus listas."""
    sid = _semestre.activo_o_error()
    print(f"[TARDIAS] semestre {sid}")
    if leer_archivo().legado:
        print("preguntas.csv tiene el formato antiguo (sin hora de cierre): ninguna respuesta es tardía.")
        return 0
    ahora = ahora or datetime.now(timezone.utc)
    todas = instancias()
    if instancia is not None and instancia not in todas:
        print(f"✗ La instancia {instancia} no existe en preguntas.csv.")
        return 1
    filas = [a for a in _datos.alumnos.leer() if a.get("Correo", "").strip()]
    revisadas = 0
    for n, info in sorted(todas.items()):
        if instancia is not None and n != instancia:
            continue
        cierre = cierre_de(info)
        motivo = ("está en borrador" if info.borrador else "no tiene hora de cierre" if cierre is None
                  else "todavía no cierra" if cierre > ahora else "no se ha enviado" if not _buzon.envios(n) else "")
        if motivo:
            if instancia is not None:
                print(f"{info.nombre} {motivo}: no hay tardías que revisar.")
            continue
        try:
            lista, error = revisar(info, filas)
        except Exception as e:  # noqa: BLE001
            print(f"✗ {info.nombre}: no pude revisar el buzón: {type(e).__name__}: {e}")
            continue
        guardar(info, lista, error)
        revisadas += 1
        decididas = no_corregir(n)
        pendientes = [f for f in lista if f["alumno"] not in decididas]
        print(f"{info.nombre}: {len(lista)} tardía(s)" + (f", {len(pendientes)} sin decidir" if lista else ""))
        for f in lista:
            print(f"  ⋯ {f['nombre'] or f['alumno']}: {f['atraso']} tarde"
                  + (" (no se corrige)" if f["alumno"] in decididas else ""))
        if error:
            print(f"  ⚠ No pude revisar las respuestas ya leídas en Gmail: {error}")
    if instancia is None:
        print(f"\nInstancias cerradas revisadas: {revisadas}.")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    if args and not args[0].isdigit():
        print("Uso: python -m modulos.tests.tardias [instancia]")
        sys.exit(1)
    sys.exit(main(int(args[0]) if args else None))
