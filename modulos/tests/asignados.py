"""
Las respuestas de un test que el equipo asignó a mano a un alumno.

Vive en `tests_semanales/data/correos_asignados.csv`, una fila por correo recibido:

    Instancia,MessageId,Remitente,Alumno

`Alumno` es el correo del alumno en alumnos.csv, o `ninguno` si el correo no es
de un alumno: no se evalúa y no se vuelve a mostrar. Lo escribe la página
(Tests › Evaluar respuestas, «Respuestas fuera de la evaluación»), como
correos_<T>.csv en Tareas. `Remitente` queda para quien lea el archivo.

Lo asignado entra en la evaluación siguiente de esa instancia aunque esté
leído en Gmail (buzon.py). Una fila cuyo alumno ya no está en la lista se
ignora: el correo vuelve a quedar fuera, y la página lo muestra de nuevo.
"""

import csv
from pathlib import Path

from . import config

COLUMNAS = ["Instancia", "MessageId", "Remitente", "Alumno"]
NINGUNO = "ninguno"


def ruta() -> Path:
    return config.DATA / "correos_asignados.csv"


def sin_angulos(message_id: str | None) -> str:
    return (message_id or "").strip().strip("<>")


def leer(instancia: int | str) -> dict[str, str]:
    """Lo asignado en esa instancia, como {Message-ID sin ángulos: correo del alumno o NINGUNO}.

    Vacío si el archivo no existe, que es lo normal: aparece la primera vez
    que alguien asigna algo.
    """
    path = ruta()
    if not path.exists():
        return {}
    elegido = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for fila in csv.DictReader(f):
            if str(fila.get("Instancia") or "").strip() != str(instancia):
                continue
            mid = sin_angulos(fila.get("MessageId"))
            alumno = (fila.get("Alumno") or "").strip().lower()
            if mid and (alumno == NINGUNO or "@" in alumno):
                elegido[mid] = alumno
    return elegido


def escribir(filas: list[dict]) -> Path:
    """Reescribe el archivo completo con esas filas (lo usan las pruebas; la página escribe el suyo)."""
    path = ruta()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=COLUMNAS, extrasaction="ignore")
        escritor.writeheader()
        for fila in filas:
            escritor.writerow({c: fila.get(c, "") for c in COLUMNAS})
    return path
