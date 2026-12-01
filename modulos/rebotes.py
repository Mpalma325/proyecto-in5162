"""
Los correos de alumnos que rebotan, para avisarlo en Inicio.

Un correo a una dirección que no existe sale como enviado, y el rebote llega
después al buzón del curso. No se registra en notas.csv ni en el log: se deja
una lista para la página, que en Inicio dice «El correo de Ana Pérez
(ana@x.cl) rebota: corrígelo en Alumnos».

Lo corren los trabajos que ya leen el buzón: «Revisar el buzón» y la respuesta
a dudas en Tests (tests.chequeo y tests.tutoria, que el sitio corre todos los
días), y la recolección en Tareas. Cada flujo deja su archivo,
`tests_semanales/cache/rebotes.json` y `tareas/cache/rebotes.json`, porque el
motor baja y sube solo los archivos del flujo del trabajo; Inicio junta los
dos. Se escribe solo si la lista cambió.

Se busca desde el día antes del primer envío del semestre (notas.csv), entre
los leídos y los no leídos, sin marcar nada (modulos/mail/rebotes.py). Cada
rebote se guarda por dirección y solo si es de alguien de alumnos.csv. La lista
se acumula: el aviso sigue aunque el rebote se archive en Gmail, y se va cuando
esa dirección deja de estar en alumnos.csv, es decir, cuando se corrige.
`vigentes` hace ese filtro; su gemela es `rebotesVigentes` (web/public/avisos.js),
que lo aplica al dibujar, así que corregir la dirección quita el aviso enseguida.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

from modulos import datos as _datos
from modulos import mail
from modulos import semestre as _semestre

ARCHIVO = "rebotes.json"
CARPETAS = {"tests": "tests_semanales", "tareas": "tareas"}
CAMPOS = ("correo", "nombre", "fecha", "asunto", "motivo")


def ruta(flujo: str, semestre_id: str | None = None) -> Path:
    return _semestre.raiz(semestre_id) / CARPETAS[flujo] / "cache" / ARCHIVO


def leer(flujo: str, semestre_id: str | None = None) -> list[dict]:
    """Los rebotes guardados por ese flujo ([] sin archivo o si no se entiende)."""
    p = ruta(flujo, semestre_id)
    try:
        lista = json.loads(p.read_text(encoding="utf-8")).get("rebotes", [])
    except (OSError, ValueError, AttributeError):
        return []
    return [r for r in lista if isinstance(r, dict)]


def vigentes(rebotes: list[dict], alumnos: list[dict]) -> list[dict]:
    """Los rebotes cuya dirección sigue en alumnos.csv: uno por dirección, el último.

    El nombre es el de alumnos.csv hoy. Ordenados del más reciente al más
    antiguo y, con la misma fecha, por dirección. Gemela de rebotesVigentes
    (web/public/avisos.js).
    """
    nombres = {}
    for f in alumnos:
        correo = (f.get("Correo") or "").strip().lower()
        if correo:
            nombres[correo] = (f.get("Nombre") or "").strip()
    ultimo: dict[str, dict] = {}
    for r in rebotes:
        correo = str(r.get("correo") or "").strip().lower()
        if correo not in nombres:
            continue
        if correo not in ultimo or str(r.get("fecha") or "") > str(ultimo[correo].get("fecha") or ""):
            ultimo[correo] = r
    salida = [{"correo": c, "nombre": nombres[c] or c, "fecha": str(r.get("fecha") or ""),
               "asunto": str(r.get("asunto") or ""), "motivo": str(r.get("motivo") or "")}
              for c, r in ultimo.items()]
    salida.sort(key=lambda r: r["correo"])
    salida.sort(key=lambda r: r["fecha"], reverse=True)
    return salida


def _desde(semestre_id: str | None = None):
    """El día antes del primer envío del semestre, o None si todavía no se envió nada."""
    dias = []
    for f in _datos.notas.leer(semestre_id):
        enviado = (f.get("Enviado") or "").strip()
        try:
            dias.append(datetime.fromisoformat(enviado.replace("Z", "+00:00")).date())
        except ValueError:
            continue
    return min(dias) - timedelta(days=1) if dias else None


def texto(r: dict) -> str:
    """«El correo de Ana Pérez (ana@x.cl) rebota: corrígelo en Alumnos.»"""
    return f"El correo de {r['nombre']} ({r['correo']}) rebota: corrígelo en Alumnos."


def revisar(flujo: str, semestre_id: str | None = None) -> list[dict] | None:
    """Busca los rebotes, deja al día el archivo del flujo y devuelve los vigentes.

    Nunca hace fallar al trabajo que la llama: si el buzón no responde, lo dice
    en una línea y devuelve None, y el archivo queda como estaba.
    """
    destino = ruta(flujo, semestre_id)
    try:
        alumnos = _datos.alumnos.leer(semestre_id)
        previos = leer(flujo, semestre_id)
        desde = _desde(semestre_id)
        # Sin envíos no hay nada que pueda rebotar: ni se abre el buzón.
        hallados = mail.buscar_rebotes(desde) if desde else []
    except Exception as e:  # noqa: BLE001
        print(f"⚠ No pude revisar si rebotó algún correo: {type(e).__name__}: {e}")
        return None
    nuevos = [{"correo": d, "fecha": r.get("fecha", ""), "asunto": r.get("asunto", ""), "motivo": r.get("motivo", "")}
              for r in hallados for d in r.get("direcciones", [])]
    lista = vigentes(previos + nuevos, alumnos)
    if lista != [{k: str(r.get(k) or "") for k in CAMPOS} for r in previos] and (lista or destino.exists()):
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps({"rebotes": lista}, ensure_ascii=False, indent=1), encoding="utf-8")
    if lista:
        print(f"⚠ {'Un correo de alumno rebota' if len(lista) == 1 else f'{len(lista)} correos de alumnos rebotan'}"
              " (aviso en Inicio):")
        for r in lista:
            print(f"   {texto(r)}")
    return lista
