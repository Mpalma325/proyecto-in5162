"""
Prueba las rúbricas de una instancia sobre respuestas que ya se corrigieron.

Toma respuestas de esa instancia, las corrige con la rúbrica (un nivel de 1 a 5
por criterio y pregunta, con su racional) y compara la nota que sale con la que
propuso el modelo en su momento. Sirve para revisar una rúbrica antes de
aprobarla.

    python -m modulos.tests.probar_rubrica 3            # 10 respuestas al azar
    python -m modulos.tests.probar_rubrica 3 -n 30
    python -m modulos.tests.probar_rubrica 3 --todas
    python -m modulos.tests.probar_rubrica 3 --dry-run  # la muestra, sin llamar al modelo

No manda correos, no toca notas.csv ni el log. El resultado queda en
<flujo>/data/probar_rubrica_<instancia>_<fecha>.csv.

La nota: cada nivel vale un puntaje (por defecto 0, 1, 2, 3 y 3: el nivel 4,
correcta y completa, ya tiene el máximo; criterios.json puede cambiarlos en
"puntajes"). Por pregunta se promedia en los criterios que van a la nota y que
aplican a esa pregunta; el logro es el promedio de las preguntas, llevado a nota
con la escala del semestre. Es la misma cuenta de la corrección real con
rúbrica (corregir_rubrica.py y correccion.py).
"""

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from modulos import escala as _escala  # noqa: E402
from modulos.datos import reportes as _reportes  # noqa: E402

from . import config  # noqa: E402
from . import rubrica as R  # noqa: E402
# Corregir con la rúbrica vive en corregir_rubrica.py, que usa también evaluar.
from .corregir_rubrica import (PARCIAL, PUNTAJES, calificar, compacto, logro, mensaje,  # noqa: E402,F401
                               originalidad, puntajes, rubricas_para, ruta_prompt, validar)

N_DEFAULT = 10
SEMILLA_DEFAULT = 19
COLUMNAS = ["Correo", "Nombre", "Grupo", "Test", "NotaAntes", "NotaRubrica", "Delta",
            "OriginalidadAntes", "OriginalidadRubrica", "Niveles", "Modelo",
            "TokensEntrada", "TokensSalida", "Respuesta", "Racionales"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Corrige respuestas ya evaluadas con la rúbrica y compara notas.")
    ap.add_argument("instancia", type=int)
    ap.add_argument("-n", type=int, default=N_DEFAULT, help=f"cuántas respuestas (por defecto {N_DEFAULT})")
    ap.add_argument("--todas", action="store_true")
    ap.add_argument("--semilla", type=int, default=SEMILLA_DEFAULT)
    ap.add_argument("--dry-run", action="store_true", help="muestra la muestra, sin llamar al modelo")
    ap.add_argument("--salida", type=Path)
    a = ap.parse_args(argv)

    from modulos import semestre as _sem
    from .experimento import candidatas, muestrear, nota_del_modelo

    sid = _sem.activo_o_error()
    try:
        criterios = R.leer_criterios()
        grupos = {g: rubricas_para(a.instancia, g) for g in R.GRUPOS}
    except R.RubricaError as e:
        print(f"✗ {e}")
        return 1
    escala = _escala.leer(sid)
    for clave, g in {c: g for lista in grupos.values() for c, g in lista}.items():
        if g.get("huellas", {}).get("criterios") != R.huella_criterios(criterios):
            print(f"⚠ {clave}: los criterios cambiaron desde que se generó la rúbrica")
        if g.get("estado") == "propuesta":
            print(f"· {clave}: rúbrica propuesta, sin aprobar")

    disponibles = candidatas(a.instancia)
    muestra = list(disponibles) if a.todas else muestrear(disponibles, a.n, a.semilla)
    print(f"Instancia {a.instancia} · {len(disponibles)} corregidas · {len(muestra)} a probar")
    if not muestra:
        return 0
    if a.dry_run:
        for f in muestra:
            print(f"  {f['Nombre'][:30]:30s} {f.get('NotaTexto') or '?'}")
        print("Sin llamar al modelo.")
        return 0

    plantilla = ruta_prompt().read_text(encoding="utf-8")
    salida = a.salida or config.DATA / f"probar_rubrica_{a.instancia}_{datetime.now():%Y%m%d-%H%M%S}.csv"
    filas, fallidas = [], 0
    for f in muestra:
        lista = grupos["Tratamiento" if f["Grupo"] == "tratamiento" else "Control"]
        por_pregunta, gasto_total = [], {"modelo": "", "entrada": 0, "salida": 0}
        try:
            otras = [g["pregunta"] for _, g in lista]
            for numero, (_, guardada) in enumerate(lista, 1):
                niveles, gasto = calificar(criterios, guardada, f["Respuesta"], otras, numero, plantilla)
                por_pregunta.append(niveles)
                gasto_total = {"modelo": gasto["modelo"], "entrada": gasto_total["entrada"] + gasto["entrada"],
                               "salida": gasto_total["salida"] + gasto["salida"]}
        except R.RubricaError as e:
            fallidas += 1
            print(f"✗ {f['Nombre'][:30]}: {e}")
            continue
        lg = logro(por_pregunta, criterios)
        nota = escala.texto(escala.nota(lg)) if lg is not None else ""
        antes = nota_del_modelo(f)
        nueva = _reportes.nota_a_float(nota)
        delta = round(nueva - antes, 1) if nueva is not None and antes is not None else None
        orig = originalidad(por_pregunta)
        niveles_txt = compacto([c for c, _ in lista], por_pregunta, [c["id"] for c in criterios["criterios"]])
        filas.append({
            "Correo": f["Correo"], "Nombre": f["Nombre"], "Grupo": f["Grupo"], "Test": f["Item"],
            "NotaAntes": antes, "NotaRubrica": nota, "Delta": delta,
            "OriginalidadAntes": f.get("Originalidad", ""),
            "OriginalidadRubrica": orig or "", "Niveles": niveles_txt,
            "Modelo": gasto_total["modelo"], "TokensEntrada": gasto_total["entrada"],
            "TokensSalida": gasto_total["salida"], "Respuesta": f["Respuesta"],
            "Racionales": json.dumps(por_pregunta, ensure_ascii=False),
        })
        signo = "" if delta is None else f"{delta:+.1f}".replace(".", ",")
        previa = "?" if antes is None else f"{antes:.1f}".replace(".", ",")
        print(f"  {f['Nombre'][:30]:30s} {previa:>4} → {nota:>4} {signo:>5}  {niveles_txt}")

    if filas:
        salida.parent.mkdir(parents=True, exist_ok=True)
        with salida.open("w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=COLUMNAS)
            w.writeheader()
            w.writerows(filas)
        deltas = [r["Delta"] for r in filas if r["Delta"] is not None]
        if deltas:
            medio = sum(deltas) / len(deltas)
            cerca = sum(abs(d) <= 0.5 for d in deltas)
            print(f"{len(filas)} probadas · Δ medio {medio:+.1f} · {cerca} a ±0,5 de la nota anterior"
                  .replace(".", ","))
        print(f"→ {salida}")
    if fallidas:
        print(f"{fallidas} sin evaluar")
    return 1 if fallidas and not filas else 0


if __name__ == "__main__":
    sys.exit(main())
