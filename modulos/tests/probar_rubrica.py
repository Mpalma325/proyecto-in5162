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
con la escala del semestre.
"""

import argparse
import csv
import json
import sys
from datetime import datetime
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from modulos import escala as _escala  # noqa: E402
from modulos import ia  # noqa: E402
from modulos.datos import reportes as _reportes  # noqa: E402

from . import config  # noqa: E402
from . import rubrica as R  # noqa: E402

N_DEFAULT = 10
# Nivel -> puntaje. criterios.json puede traer los suyos en "puntajes".
PUNTAJES = {"1": 0, "2": 1, "3": 2, "4": 3, "5": 3}
SEMILLA_DEFAULT = 19
COLUMNAS = ["Correo", "Nombre", "Grupo", "Test", "NotaAntes", "NotaRubrica", "Delta",
            "OriginalidadAntes", "OriginalidadRubrica", "Niveles", "Modelo",
            "TokensEntrada", "TokensSalida", "Respuesta", "Racionales"]

# El alumno contesta todas las preguntas en un correo y cada llamada ve una.
# Sin esto el modelo castiga el «contenido irrelevante», que es la otra respuesta.
PARCIAL = (
    "\n\nEVALUACIÓN PARCIAL: el test tenía {total} preguntas y el estudiante las "
    "contestó en un mismo correo, casi siempre numeradas. Estas eran:\n{lista}\n"
    "Evalúa solo su respuesta a la pregunta {numero}, la de <pregunta>, aunque no "
    "repita el nombre del concepto. Ignora el resto, sin descontar por ello."
)


def ruta_prompt() -> Path:
    propio = config.PROMPTS / "evaluar_rubrica.md"
    return propio if propio.exists() else R.BASE / "evaluar_rubrica.md"


def rubricas_para(instancia: int, grupo: str) -> list[tuple[str, dict]]:
    """Las rúbricas guardadas de las preguntas que recibió ese grupo, en orden P1, P2, P3.
    Levanta RubricaError si falta alguna."""
    grupo = "Tratamiento" if grupo.strip().lower() == "tratamiento" else "Control"
    items = R.preguntas_de(instancia)
    guardadas = R.leer_rubricas(instancia)["rubricas"]
    salida = []
    for clave, item in sorted(items.items(), key=lambda kv: kv[0][-1]):
        if grupo not in item["grupos"]:
            continue
        if clave not in guardadas:
            raise R.RubricaError(f"{clave} de la instancia {instancia} no tiene rúbrica: "
                                 f"genérala con python -m modulos.tests.rubrica {instancia}")
        salida.append((clave, guardadas[clave]))
    return salida


def mensaje(criterios: dict, guardada: dict, respuesta: str, otras: list[str] | None = None,
            numero: int = 1) -> str:
    """El mensaje para corregir una pregunta. `otras`: todas las preguntas del
    test en orden, cuando son varias; el alumno las contesta en un mismo correo."""
    definicion = {c["id"]: c for c in criterios["criterios"]}
    bloques = []
    for c in R.aplicables(guardada):
        d = definicion.get(c["id"], {})
        niveles = "\n".join(f"Nivel {n}: {c['niveles'][n]}" for n in R.NIVELES)
        bloques.append(f'<criterio id="{c["id"]}" nombre="{d.get("nombre", c["id"])}">\n'
                       + (f"Definición: {d['descripcion']}\n" if d.get("descripcion") else "")
                       + f"{niveles}\n</criterio>")
    ref = guardada["referentes"]
    referentes = (f"Núcleo: {ref['nucleo']}\n"
                  "Elementos requeridos:\n" + "\n".join(f"- {e}" for e in ref["elementos_requeridos"])
                  + f"\nRespuesta esperada: {ref['respuesta_canonica']}\n"
                  f"Respuesta típica de un asistente de IA: {ref['respuesta_modal_ia']}")
    return (
        "Evalúa la respuesta del estudiante con la rúbrica.\n\n"
        f"<pauta>\n{guardada.get('pauta') or '(sin pauta)'}\n</pauta>\n\n"
        "<rubrica>\n" + "\n".join(bloques) + "\n</rubrica>\n\n"
        f"<referentes>\n{referentes}\n</referentes>\n\n"
        f"<pregunta>\n{guardada['pregunta']}\n</pregunta>\n\n"
        f"<respuesta_del_estudiante>\n{respuesta.strip()}\n</respuesta_del_estudiante>\n\n"
        "Evalúa cada criterio por separado. En cada racional: evidencia con cita, "
        "«Corresponde al nivel N porque…» y qué faltaría para el nivel siguiente; "
        "el N del racional es el nivel que asignas. Responde solo con el objeto JSON."
        + (PARCIAL.format(numero=numero, total=len(otras),
                          lista="\n".join(f"{i}. {q}" for i, q in enumerate(otras, 1)))
           if otras and len(otras) > 1 else "")
    )


def validar(datos, ids: list[str]) -> tuple[dict | None, list[str]]:
    """({id: {"nivel": int, "racional": str}}, problemas)."""
    if not isinstance(datos, dict) or not isinstance(datos.get("criterios", datos.get("evaluaciones")), list):
        return None, ["falta la lista de criterios"]
    por_id = {}
    for x in datos.get("criterios", datos.get("evaluaciones")):
        if not isinstance(x, dict):
            continue
        cid = str(x.get("id") or x.get("dimension_id") or "").strip()
        nivel = x.get("nivel", x.get("nivel_asignado"))
        try:
            nivel = int(nivel)
        except (TypeError, ValueError):
            nivel = None
        por_id[cid] = {"nivel": nivel, "racional": str(x.get("racional", "")).strip()}
    problemas = [f"falta el criterio {i}" for i in ids if i not in por_id]
    problemas += [f"{i}: el nivel debe ser un entero de 1 a 5" for i in ids
                  if i in por_id and por_id[i]["nivel"] not in (1, 2, 3, 4, 5)]
    problemas += [f"{i}: falta el racional" for i in ids if i in por_id and len(por_id[i]["racional"]) < 20]
    if problemas:
        return None, problemas
    return {i: por_id[i] for i in ids}, []


def calificar(criterios: dict, guardada: dict, respuesta: str, otras: list[str] | None,
              numero: int, plantilla: str) -> tuple[dict, dict]:
    """Los niveles de una respuesta en una pregunta, y el consumo. Dos intentos.
    Los criterios que no aplican a la pregunta no se piden ni vuelven."""
    ids = [c["id"] for c in R.aplicables(guardada)]
    user = mensaje(criterios, guardada, respuesta, otras, numero)
    problemas: list[str] = []
    gasto = {"modelo": "", "entrada": 0, "salida": 0}
    for intento in (1, 2):
        texto = user if intento == 1 else user + R.REVISION.format(motivo="; ".join(problemas))
        r = ia.completar(plantilla, texto, json_mode=True, max_tokens=R.MAX_TOKENS)
        gasto["modelo"] = r.meta.get("modelo") or gasto["modelo"]
        gasto["entrada"] += r.meta.get("prompt_tokens") or 0
        gasto["salida"] += r.meta.get("completion_tokens") or 0
        try:
            niveles, problemas = validar(json.loads(r.texto), ids)
        except json.JSONDecodeError:
            niveles, problemas = None, ["la respuesta no es JSON válido"]
        if niveles is not None:
            return niveles, gasto
    raise R.RubricaError("El modelo no devolvió una evaluación válida: " + "; ".join(problemas))


def puntajes(criterios: dict) -> dict[int, Fraction]:
    """Lo que vale cada nivel, de 0 a 1. Por defecto el nivel 4 (correcta y
    completa) ya vale el máximo, como la respuesta completa en la pauta."""
    crudo = criterios.get("puntajes") or PUNTAJES
    tope = max(crudo.values())
    return {int(n): Fraction(v) / tope for n, v in crudo.items()}


def logro(por_pregunta: list[dict], criterios: dict) -> Fraction | None:
    """Promedio, entre preguntas, del promedio de lo que vale cada nivel en los criterios que van a la nota."""
    en_nota = {c["id"] for c in criterios["criterios"] if c.get("en_nota", True)}
    vale = puntajes(criterios)
    valores = []
    for niveles in por_pregunta:
        usados = [vale[v["nivel"]] for cid, v in niveles.items() if cid in en_nota]
        if not usados:
            return None
        valores.append(sum(usados) / len(usados))
    return sum(valores) / len(valores) if valores else None


def originalidad(por_pregunta: list[dict]) -> int | None:
    """El nivel medio de originalidad, si la rúbrica tiene ese criterio."""
    niveles = [n["originalidad"]["nivel"] for n in por_pregunta if "originalidad" in n]
    return round(sum(niveles) / len(niveles)) if niveles else None


def compacto(claves: list[str], por_pregunta: list[dict], ids: list[str] | None = None) -> str:
    """«P1 3/4/2/2 · P2 4/–/3/2»: los niveles en el orden de los criterios; «–» si
    el criterio no aplica a esa pregunta."""
    def fila(n: dict) -> str:
        orden = ids or list(n)
        return "/".join(str(n[i]["nivel"]) if i in n else "–" for i in orden)
    return " · ".join(f"{c.split()[-1]} {fila(n)}" for c, n in zip(claves, por_pregunta))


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
