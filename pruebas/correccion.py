"""
La corrección de un test: modulos/tests/correccion.py y su gemela de la página,
web/public/correccion.js.

1. Lo que hace el Python: leer el JSON nuevo o el HTML viejo, validar los
   puntajes contra la rúbrica, calcular logro y nota con la escala, armar el
   bloque del correo según correo_muestra y el texto para el docente. También
   la corrección con rúbrica (niveles por criterio, 3b).
2. Python y JS dan lo mismo con las mismas entradas, en cinco escalas. El caso
   principal es `nota` (puntajes y nota en el correo), que es lo que trae la
   plantilla de un semestre nuevo; `puntajes` y `nada` van después.
3. De punta a punta: evaluar con la corrección en JSON, sobre una copia de
   2026-2 con escala y configuración propias, sin red y sin correos reales.
"""

import contextlib
import csv
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, ".")
sys.path.insert(0, "pruebas")
from comun import (check, enviados, puntajes_ia, resultado, respuestas_falsas,  # noqa: E402
                   semestre_desechable, sin_red, titulo)

from modulos import escala as E  # noqa: E402
from modulos.tests import correccion as C  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent

titulo("1. leer y calcular")
c = C.leer(puntajes_ia(3, 2), E.POR_DEFECTO, 2)
check("JSON con 3 y 2 sobre 3: logro 5/6, nota 6,5 en 4–7",
      (c["formato"], c["puntajes"], c["logro"], c["nota"]) == (C.JSON, "3;2", "0.8333", "6,5"), c)
check("sin problemas ni avisos", c["problemas"] == [] and c["avisos"] == [], c)
check("trae respuesta, justificación, originalidad y retroalimentación",
      c["preguntas"][0]["respuesta"] == "Lo que respondió a P1." and c["originalidad"] == "Media"
      and c["retroalimentacion"] == "Bien encaminado.")
check("el JSON envuelto en ```json``` también se lee",
      C.leer("```json\n" + puntajes_ia(3, 3) + "\n```")["nota"] == "7,0")
check("0,5 y 0: el empate 4,25 redondea hacia arriba (4,3)", C.leer(puntajes_ia(0.5, 0))["nota"] == "4,3")
dos = E.Escala(decimales=2)
check("con dos decimales queda 4,25", C.leer(puntajes_ia(0.5, 0), dos)["nota"] == "4,25")
check("los puntajes se aceptan como número o texto, con coma o punto",
      C.leer(puntajes_ia("2,0", "0.5", 3.0))["puntajes"] == "2;0.5;3")
mala = C.leer(puntajes_ia(3, 1.5))
check("1,5 no está en la rúbrica: sin nota y con el problema dicho",
      (mala["nota"], mala["puntajes"], mala["logro"]) == ("", "", "")
      and mala["problemas"] == ["P2: el puntaje «1.5» no está en la rúbrica (0; 0,5; 1; 2; 3)."], mala)
for nombre, valor in (("un booleano", True), ("vacío", None), ("una lista", [3]), ("un 4", 4), ("texto", "tres")):
    check(f"puntaje inválido: {nombre}", C.leer(puntajes_ia(valor))["problemas"] != [])
check("sin preguntas: «La corrección no trae preguntas.»",
      C.leer('{"preguntas": []}')["problemas"] == ["La corrección no trae preguntas."])
menos = C.leer(puntajes_ia(3), E.POR_DEFECTO, 3)
check("un bloque para tres preguntas: avisa y la nota sale sobre un bloque",
      menos["nota"] == "7,0" and menos["avisos"] == ["La IA devolvió 1 bloque para 3 preguntas: puede haber juntado "
                                                       "preguntas. La nota se calculó sobre 1 bloque."], menos)
check("tres bloques para una pregunta también avisa",
      C.leer(puntajes_ia(3, 3, 3), E.POR_DEFECTO, 1)["avisos"] == ["La IA devolvió 3 bloques para 1 pregunta."])
viejo = C.leer("<p>Bien.</p><p><b>NOTA FINAL:</b> 6,5</p><p><b>ORIGINALIDAD:</b> Alta</p>")
check("el HTML viejo: su NOTA FINAL, su originalidad y el logro de la inversa",
      (viejo["formato"], viejo["nota"], viejo["originalidad"], viejo["logro"]) == (C.HTML, "6,5", "Alta", "0.8333"))
cortado = C.leer('{"preguntas": [{"rotulo": "P1", "puntaje": 3}], "originalidad": "Alta", "retroalimen')
check("un JSON cortado (límite de tokens): sin nota, sin HTML crudo y con el problema dicho",
      (cortado["formato"], cortado["nota"], cortado["html"], cortado["problemas"]) == (C.JSON, "", "", [C.JSON_ILEGIBLE]),
      cortado)
check("un JSON sin «preguntas» tampoco tiene nota", C.leer('{"nota": 7}')["problemas"] == [C.JSON_ILEGIBLE])
from modulos.tests import decisiones as D  # noqa: E402
for muestra in (C.NOTA, C.PUNTAJES, C.NADA):
    j = D.juntar({"EvaluacionIA": '{"originalidad": "Alta", "retroalimentacion": "sacaste 3 de 3"}', "Nota": ""},
                 None, muestra=muestra)
    check(f"con {muestra}, juntar no deja salir el JSON crudo", j["problemas"] and "sacaste" not in j["html"], j)
check("con otra escala, otra nota: 3 y 2 en 1–7 es 6,0",
      C.leer(puntajes_ia(3, 2), E.Escala(minima=1))["nota"] == "6,0")
check("y en la del 60 %, 5,8 (5,75 hacia arriba)",
      C.leer(puntajes_ia(3, 2), E.Escala(tipo="dos_tramos", minima=1, aprobacion=4, exigencia=0.6))["nota"] == "5,8")

titulo("2. el bloque del correo según correo_muestra")
html = C.armar_html(c, C.NOTA)
check("nota: cada pregunta con su EVALUACIÓN x / 3, PUNTAJE TOTAL y NOTA FINAL",
      "<b>EVALUACIÓN:</b> 3 / 3 puntos" in html and "<b>PUNTAJE TOTAL:</b> 5 de 6 puntos" in html
      and "<b>NOTA FINAL:</b> 6,5" in html and "<u>P2.</u>" in html, html)
html = C.armar_html(c, C.PUNTAJES)
check("puntajes: las EVALUACIÓN quedan; sin total ni nota",
      "EVALUACIÓN:" in html and "PUNTAJE TOTAL" not in html and "NOTA FINAL" not in html, html)
html = C.armar_html(c, C.NADA)
check("nada: sin ningún número", not any(x in html for x in ("EVALUACIÓN:", "PUNTAJE TOTAL", "NOTA FINAL")), html)
uno = C.leer(puntajes_ia(2))
check("con una sola pregunta no hay rótulo ni total",
      "<u>" not in C.armar_html(uno, C.NOTA) and "PUNTAJE TOTAL" not in C.armar_html(uno, C.NOTA))
raro = C.leer(json.dumps({"preguntas": [{"respuesta": "a < b & \"c\"\nfin", "puntaje": 3}]}))
check("lo del alumno se escapa y los saltos pasan a <br>",
      "a &lt; b &amp; &quot;c&quot;<br>\nfin" in C.armar_html(raro, C.NOTA), C.armar_html(raro, C.NOTA))
check("sin nota (puntaje inválido) no hay NOTA FINAL aunque la muestra sea nota",
      "NOTA FINAL" not in C.armar_html(mala, C.NOTA))
legado = "<p>P1.<br><b>EVALUACIÓN:</b> 3/3<br>bien</p><p><b>PUNTAJE TOTAL:</b> 6<br><b>NOTA FINAL:</b> 6,5</p>"
check("el HTML viejo con nota sale tal cual", C.armar_html(C.leer(legado), C.NOTA) == legado)
check("el HTML viejo con puntajes pierde total y nota",
      C.armar_html(C.leer(legado), C.PUNTAJES) == "<p>P1.<br><b>EVALUACIÓN:</b> 3/3<br>bien</p>")
check("y con nada, también las EVALUACIÓN", C.armar_html(C.leer(legado), C.NADA) == "<p>P1.<br>bien</p>")
docente = C.texto_docente(mala)
check("para el docente siempre hay NOTA FINAL (o «sin nota») y los avisos",
      "NOTA FINAL: sin nota" in docente and "AVISO: P2: el puntaje" in docente, docente)
check("pide_json: el prompt con JSON y «\"puntaje\"»",
      C.pide_json('Devuelve JSON: {"puntaje": 3}') and not C.pide_json("Termina con NOTA FINAL:")
      and not C.pide_json("Escribe en JSON la nota"))
plantilla = (RAIZ / "semestres" / "_template" / "tests_semanales" / "prompts" / "evaluar_respuesta.md").read_text(
    encoding="utf-8")
check("el prompt de la plantilla pide JSON", C.pide_json(plantilla))
check("y el modelo pone puntajes: no calcula ni escribe la nota",
      "No calcules la nota" in plantilla and '"puntaje"' in plantilla)

titulo("2b. la etiqueta del número sigue la escala")


def _lanza(f) -> bool:
    try:
        f()
    except ValueError:
        return True
    return False


POR_LOGRO = E.Escala(minima=0, maxima=100, decimales=0, calificacion="porcentaje")
POR_PUNTAJE = E.Escala(minima=0, maxima=10, decimales=1, calificacion="puntaje")
check("nota: «NOTA FINAL: 6,0»", E.POR_DEFECTO.etiqueta("6,0") == ("NOTA FINAL", "6,0"))
check("porcentaje: «LOGRO: 67 %»", POR_LOGRO.etiqueta("67") == ("LOGRO", "67 %"))
check("puntaje: «PUNTAJE: 6,5 / 10»", POR_PUNTAJE.etiqueta("6,5") == ("PUNTAJE", "6,5 / 10"))
c_logro = C.leer(puntajes_ia(3, 2), POR_LOGRO, 2)
html = C.armar_html(c_logro, C.NOTA, POR_LOGRO)
check("con porcentaje el correo dice LOGRO, con el total de puntos y sin NOTA FINAL",
      "<b>LOGRO:</b> 83 %" in html and "<b>PUNTAJE TOTAL:</b> 5 de 6 puntos" in html and "NOTA FINAL" not in html, html)
c_puntaje = C.leer(puntajes_ia(3, 2), POR_PUNTAJE, 2)
html = C.armar_html(c_puntaje, C.NOTA, POR_PUNTAJE)
check("con puntaje dice «PUNTAJE: 8,3 / 10», sin el PUNTAJE TOTAL de las preguntas que lo confundiría",
      "<b>PUNTAJE:</b> 8,3 / 10" in html and "PUNTAJE TOTAL" not in html and "NOTA FINAL" not in html, html)
check("y con puntajes o nada no hay etiqueta final",
      not any(x in C.armar_html(c_puntaje, m, POR_PUNTAJE) for m in (C.PUNTAJES, C.NADA) for x in ("PUNTAJE:", "LOGRO")))
check("una escala sin la clave es de nota; una calificación desconocida no se acepta",
      E.desde_dict({"minima": 1.0}).calificacion == "nota" and _lanza(lambda: E.desde_dict({"calificacion": "letras"})))

titulo("3. lo que cambia el docente en Revisar")
nueva, cambios = C.aplicar(c, {"puntajes": ["3", "3"]})
check("subir un puntaje recalcula la nota: 3;2 → 3;3 da 7,0",
      nueva["nota"] == "7,0" and cambios == ["puntajes 3;2 → 3;3"], (nueva["nota"], cambios))
nueva, cambios = C.aplicar(c, {"originalidad": "Alta", "retroalimentacion": "Otra cosa."})
check("originalidad y retroalimentación quedan en los cambios",
      cambios == ["originalidad Media → Alta", "retroalimentación"] and nueva["nota"] == "6,5", cambios)
nueva, _ = C.aplicar(c, {"puntajes": ["1.5", None]})
check("un puntaje fuera de la rúbrica deja la corrección sin nota", nueva["nota"] == "" and nueva["problemas"])
manual = C.desde_decision({"puntajes": ["3", "0.5"], "justificaciones": ["a", "b"], "originalidad": "Baja"}, 2)
check("la corrección a mano del docente, con puntajes: 3 y 0,5 dan 5,8",
      manual["nota"] == "5,8" and manual["preguntas"][1]["justificacion"] == "b", manual["nota"])
check("a mano con un puntaje vacío no tiene nota", C.desde_decision({"puntajes": ["3", ""]}, 2)["nota"] == "")

# Los criterios de la base, con un nombre de originalidad que empieza como la
# etiqueta ORIGINALIDAD: del correo (el extractor no debe confundirlos).
CRITERIOS = (("precision_conceptual", "Precisión conceptual", True),
             ("aplicacion_ejemplos", "Aplicación a casos", True),
             ("solidez_argumental", "Solidez del argumento", True),
             ("originalidad", "Originalidad: elaboración propia", False))


def niveles_ia(*preguntas, valores=None, retro=""):
    """La corrección con rúbrica: por pregunta, el nivel de cada criterio en
    el orden de CRITERIOS (None: no aplica a esa pregunta)."""
    def criterio(cid, nombre, en_nota, n):
        base = {"id": cid, "nombre": nombre, "en_nota": en_nota}
        if n is None:
            return {**base, "aplica": False, "motivo": "La pregunta no pide un caso."}
        return {**base, "nivel": n, "racional": f"«cita» Corresponde al nivel {n} en {nombre}."}
    return json.dumps({"metodo": "rubrica", **({"valores": valores} if valores else {}),
                       "preguntas": [{"rotulo": f"P{i}", "rubrica": f"P{i}",
                                      "criterios": [criterio(*c, n) for c, n in zip(CRITERIOS, niveles)]}
                                     for i, niveles in enumerate(preguntas, 1)],
                       "originalidad": "", "retroalimentacion": retro}, ensure_ascii=False)


titulo("3b. con rúbrica")
RUB = niveles_ia([4, None, 4, 3], [2, 3, 2, 3])
# Sin el criterio de originalidad (una rúbrica propia que no lo trae).
SIN_ORIGINALIDAD = json.dumps({"metodo": "rubrica", "preguntas": [{"rotulo": "P1", "rubrica": "P1", "criterios": [
    {"id": "precision_conceptual", "nombre": "Precisión conceptual", "en_nota": True, "nivel": 4, "racional": "Bien."}]}],
    "originalidad": "", "retroalimentacion": ""}, ensure_ascii=False)
r = C.leer(RUB, E.POR_DEFECTO, 2)
check("P1 vale 3 (4 y 4, la originalidad no va a la nota) y P2 4/3 (2, 3 y 2): logro 13/18, nota 6,2",
      (r["metodo"], r["puntajes"], r["logro"], r["nota"], r["problemas"]) == (C.RUBRICA, "3;4/3", "0.7222", "6,2", []), r)
check("el logro exacto de «3;4/3» es 13/18 (lo que usa el recálculo de escala)",
      C.logro_exacto(r["puntajes"]) == Fraction(13, 18))
check("la originalidad sale del nivel medio del criterio (3 y 3): Media", r["originalidad"] == "Media", r["originalidad"])
check("niveles compactos: «P1 4/–/4/3 · P2 2/3/2/3»", C.niveles_compactos(r) == "P1 4/–/4/3 · P2 2/3/2/3",
      C.niveles_compactos(r))
check("un criterio que no aplica no cuenta: con aplicación en 1, P1 baja a 2 (logro 2/3) y la nota a 6,0",
      (C.leer(niveles_ia([4, None, 4, 3]))["nota"], C.leer(niveles_ia([4, 1, 4, 3]))["nota"]) == ("7,0", "6,0"))
check("la originalidad no cambia la nota, solo la originalidad",
      [(x["nota"], x["originalidad"]) for x in (C.leer(niveles_ia([4, None, 4, n])) for n in (1, 2, 3, 4, 5))]
      == [("7,0", "Baja"), ("7,0", "Baja"), ("7,0", "Media"), ("7,0", "Alta"), ("7,0", "Alta")])
check("originalidad de nivel medio: bajo 2,5 Baja, de 2,5 a menos de 3,5 Media, desde 3,5 Alta",
      [C.originalidad_de_nivel(s, n) for s, n in ((4, 2), (5, 2), (6, 2), (7, 2), (3, 1))]
      == ["Baja", "Media", "Media", "Alta", "Media"])
mal = C.leer(niveles_ia([6, None, 4, 3]))
check("un nivel 6: sin nota y con el problema dicho",
      (mal["nota"], mal["problemas"]) == ("", ["P1: el nivel «6» de Precisión conceptual no es un entero de 1 a 5."]),
      mal["problemas"])
check("ningún criterio en la nota: sin nota", C.leer(niveles_ia([None, None, None, 3]))["problemas"]
      == ["P1: ningún criterio que aplica va a la nota."])
check("niveles como «4», 4 o 4.0 valen; True, 4.5, «4.0» y 0 no",
      [C.leer_nivel(v) for v in ("4", 4, 4.0, " 5 ", True, 4.5, "4.0", 0, None)] == [4, 4, 4, 5, None, None, None, None, None])
propios = C.leer(niveles_ia([4, None, 4, 3], valores={"1": 0, "2": 1, "3": 2, "4": 3, "5": 4}))
check("con valores propios (el 5 vale 4), el 4 vale 3/4: P1 2.25, nota 6,3",
      (propios["puntajes"], propios["nota"]) == ("2.25", "6,3"), propios["puntajes"])
check("valores que no se entienden: los de siempre",
      C.valores_nivel({"1": 0, "2": "x"}) == C.valores_nivel() == {1: 0, 2: Fraction(1, 3), 3: Fraction(2, 3), 4: 1, 5: 1})
html = C.armar_html(r, C.NOTA)
check("correo con nota: cada criterio con nivel y racional, y NOTA FINAL",
      "<b>Precisión conceptual</b> · nivel 4 de 5<br>\n«cita» Corresponde al nivel 4" in html
      and "<b>NOTA FINAL:</b> 6,2" in html and "<b>ORIGINALIDAD:</b> Media" in html, html)
check("el criterio que no aplica no sale en esa pregunta (solo en P2)", html.count("<b>Aplicación a casos</b>") == 1,
      html)
check("reconstruir lee la nota y la originalidad del correo, aunque un criterio se llame «Originalidad: …»",
      C.extraer_nota_y_originalidad(html) == ("6,2", "Media"), C.extraer_nota_y_originalidad(html))
html = C.armar_html(r, C.PUNTAJES)
check("correo con puntajes: los niveles sin NOTA FINAL", "nivel 4 de 5" in html and "NOTA FINAL" not in html, html)
html = C.armar_html(r, C.NADA)
check("correo con nada: sin niveles ni nota, con el racional",
      "nivel 4 de 5" not in html and "NOTA FINAL" not in html and "«cita»" in html, html)
check("con nada, el racional tampoco trae el número de nivel", not re.search(r"nivel \d", html), html)
docente = C.texto_docente(r)
check("para el docente: los niveles, el criterio que no aplica y la NOTA FINAL",
      "Precisión conceptual — nivel 4 de 5" in docente and "Aplicación a casos — no aplica: La pregunta no pide un caso."
      in docente and "NOTA FINAL: 6,2" in docente, docente)
nueva, cambios = C.aplicar(r, {"niveles": [{}, {"precision_conceptual": 4}]})
check("subir un nivel recalcula: P2 pasa a 2 y la nota a 6,5",
      (nueva["puntajes"], nueva["nota"], cambios) == ("3;2", "6,5", ["niveles P1 4/–/4/3 · P2 2/3/2/3 → P1 4/–/4/3 · P2 4/3/2/3"]),
      (nueva["puntajes"], nueva["nota"], cambios))
nueva, cambios = C.aplicar(r, {"niveles": [{"aplicacion_ejemplos": 1}]})
check("un nivel para un criterio que no aplica se ignora", (nueva["nota"], cambios) == ("6,2", []), cambios)
nueva, cambios = C.aplicar(r, {"niveles": [{"originalidad": 5}, {"originalidad": 4}]})
check("subir la originalidad la recalcula (Alta) sin cambiar la nota",
      (nueva["originalidad"], nueva["nota"]) == ("Alta", "6,2") and "originalidad Media → Alta" in cambios, cambios)
nueva, cambios = C.aplicar(r, {"niveles": [{"originalidad": 5}], "originalidad": "Baja"})
check("la originalidad que elige el docente manda", nueva["originalidad"] == "Baja", nueva["originalidad"])
nueva, cambios = C.aplicar(r, {"racionales": [{"precision_conceptual": " Otro racional. "}]})
check("cambiar un racional queda en los cambios",
      cambios == ["racionales"] and nueva["preguntas"][0]["criterios"][0]["racional"] == "Otro racional.", cambios)
nueva, _ = C.aplicar(r, {"niveles": [{"precision_conceptual": 9}]})
check("un nivel 9 deja la corrección sin nota", nueva["nota"] == "" and nueva["problemas"], nueva["problemas"])
sin_orig = C.leer(SIN_ORIGINALIDAD, E.POR_DEFECTO, 1)
check("sin criterio de originalidad: la originalidad queda vacía y el correo no trae la línea ORIGINALIDAD",
      sin_orig["originalidad"] == "" and sin_orig["nota"] == "7,0"
      and not any("ORIGINALIDAD" in C.armar_html(sin_orig, m) for m in C.MUESTRAS), C.armar_html(sin_orig, C.NOTA))
check("con rúbrica, la etiqueta también sigue la escala: «LOGRO: 72 %»",
      "<b>LOGRO:</b> 72 %" in C.armar_html(C.leer(RUB, POR_LOGRO, 2), C.NOTA, POR_LOGRO)
      and "<b>PUNTAJE:</b> 7,2 / 10" in C.armar_html(C.leer(RUB, POR_PUNTAJE, 2), C.NOTA, POR_PUNTAJE))
j = D.juntar({"EvaluacionIA": RUB, "Nota": "6,2"}, {"niveles": [{}, {"precision_conceptual": 4}]})
check("juntar con rúbrica: lo que sale lleva la nota recalculada y el cambio de niveles",
      j["nota"] == "6,5" and "<b>NOTA FINAL:</b> 6,5" in j["html"] and j["cambios"][0].startswith("niveles "), j["cambios"])


# --------------------------------------------------------------- Python contra JS

def _plano(v):
    if isinstance(v, Fraction):
        return str(v)
    if isinstance(v, (list, tuple)):
        return [_plano(x) for x in v]
    if isinstance(v, dict):
        # Como en JSON: las claves numéricas (los niveles) pasan a texto.
        return {str(k): _plano(x) for k, x in v.items()}
    return v


ESCALAS = {
    "4-7/1": E.POR_DEFECTO,
    "1-7/1": E.Escala(minima=1.0),
    "60 %": E.Escala(tipo="dos_tramos", minima=1.0, aprobacion=4.0, exigencia=0.6),
    "0-100/0": E.Escala(minima=0, maxima=100, decimales=0),
    "4-7/2": E.Escala(decimales=2),
    "porcentaje": E.Escala(minima=0, maxima=100, decimales=0, calificacion="porcentaje"),
    "puntaje 0-10": E.Escala(minima=0, maxima=10, decimales=1, calificacion="puntaje"),
}
TEXTOS = {
    "dos preguntas": (puntajes_ia(3, 2), 2),
    "el empate": (puntajes_ia(0.5, 0), 2),
    "una pregunta": (puntajes_ia(1), 1),
    "en ```json```": ("```json\n" + puntajes_ia(2, 3, 0.5) + "\n```", 3),
    "1,5 inválido": (puntajes_ia(3, 1.5), 2),
    "tipos raros": (json.dumps({"preguntas": [{"puntaje": "2,0"}, {"puntaje": 3.0}, {"puntaje": True},
                                              {"puntaje": None}, {"puntaje": [1]}, {}]}), 6),
    "sin preguntas": ('{"preguntas": []}', 2),
    "menos bloques": (puntajes_ia(2), 3),
    "más bloques": (puntajes_ia(2, 2, 2), 2),
    "escapes": (json.dumps({"preguntas": [{"rotulo": "P1.", "respuesta": "a < b & \"c\"\r\nfin", "puntaje": 3,
                                           "justificacion": "x > y"}, {"puntaje": 0}],
                            "originalidad": "Alta <b>", "justificacion_originalidad": "línea 1\nlínea 2",
                            "retroalimentacion": "Sigue así & mejora"}), 2),
    "HTML viejo": ("<p>Bien.</p>\n<p><b>EVALUACIÓN:</b> 3 / 3<br>\n<b>NOTA FINAL:</b> 6.5</p>\n"
                   "<p><b>ORIGINALIDAD:</b> Media. Algo más</p>", 1),
    "HTML en ```html```": ("```html\n<p>NOTA FINAL: 5,0</p>\n<p>PUNTAJE TOTAL: 3</p>\n```", 1),
    "texto sin nota": ("Hola, no sé qué pasó.", 1),
    "JSON sin preguntas": ('{"nota": 7}', 1),
    "JSON cortado": ('{"preguntas": [{"rotulo": "P1", "puntaje": 3}], "retroalimen', 1),
    "JSON cortado en ```json```": ('```json\n{"preguntas": [', 1),
    "vacío": ("", 1),
    "rúbrica": (RUB, 2),
    "rúbrica, una pregunta": (niveles_ia([3, 2, 1, 5], retro="Bien."), 1),
    "rúbrica con valores propios": (niveles_ia([4, None, 4, 3], [5, 5, 1, 1], valores={"1": 0, "2": "1", "3": 2.5,
                                                                                         "4": 3, "5": 4}), 2),
    "rúbrica con niveles inválidos": (niveles_ia([6, "x", True, 3], [4.0, "4", 2, None]), 2),
    "rúbrica sin criterios en la nota": (niveles_ia([None, None, None, 3]), 1),
    "rúbrica sin originalidad": (SIN_ORIGINALIDAD, 1),
    "rúbrica rara": (json.dumps({"metodo": "rubrica", "valores": [1], "preguntas": [
        {"criterios": [{"id": "a", "nivel": "4"}, "x", {"id": "b", "aplica": False}, {"nivel": 2, "en_nota": False}]},
        "no", {"rotulo": "P3.", "criterios": "nada"}], "originalidad": "Alta", "justificacion_originalidad": "J."}), 2),
    "rúbrica con escapes": (json.dumps({"metodo": "rubrica", "preguntas": [{"rotulo": "P1", "criterios": [
        {"id": "originalidad", "nombre": "Originalidad <propia> & más", "nivel": 2,
         "racional": "a < b\r\n«cita» & \"c\""}, {"id": "p", "nombre": "P", "nivel": 4, "racional": ""}]}],
        "retroalimentacion": "Sigue & mejora"}, ensure_ascii=False), 1),
    # Lo que la verificación automática no resolvió (pasadas.py) llega como aviso.
    "rúbrica con verificación": (json.dumps({**json.loads(niveles_ia([3, 2, 1, 5], retro="Comentario.")),
                                              "verificacion": ["P1: en precision_conceptual, la cita «x y z» no está",
                                                               "", 7, "comentario: el comentario habla de la nota"]},
                                             ensure_ascii=False), 1),
    "rúbrica con verificación rara": (json.dumps({**json.loads(niveles_ia([3, 2, 1, 5])), "verificacion": "texto"}), 1),
}
llamadas, esperado, nombres = [], [], []


def comparar(nombre: str, f: str, args: list, valor) -> None:
    llamadas.append({"f": f, "args": args})
    esperado.append(_plano(valor))
    nombres.append(nombre)


# Primero todo con `nota`, el caso principal; después las otras dos muestras.
for muestra in (C.NOTA, C.PUNTAJES, C.NADA):
    for ne, escala in ESCALAS.items():
        e = escala.como_dict()
        for nt, (texto, n) in TEXTOS.items():
            leida = C.leer(texto, escala, n)
            if muestra == C.NOTA:
                comparar(f"leer · {nt} · {ne}", "correccion.leer", [texto, e, n], leida)
                comparar(f"texto para el docente · {nt} · {ne}", "correccion.textoDocente", [leida, e],
                         C.texto_docente(leida, escala))
            comparar(f"correo con {muestra} · {nt} · {ne}", "correccion.armarHtml", [leida, muestra, e],
                     C.armar_html(leida, muestra, escala))
base = C.leer(TEXTOS["dos preguntas"][0])
for i, decision in enumerate(({}, {"puntajes": ["3", "3"]}, {"puntajes": ["1.5", None]}, {"puntajes": [2]},
                              {"justificaciones": ["Otra.", "Justificación de P2."]}, {"justificaciones": [5]},
                              {"originalidad": " Alta "}, {"originalidad": "Media"}, {"retroalimentacion": "Nueva."},
                              {"puntajes": ["0.5", "0,5"], "originalidad": "Baja", "retroalimentacion": "x"}), 1):
    for ne in ("4-7/1", "60 %"):
        nueva, cambios = C.aplicar(base, decision, ESCALAS[ne])
        comparar(f"aplicar {i} · {ne}", "correccion.aplicar", [base, decision, ESCALAS[ne].como_dict()],
                 {"correccion": nueva, "cambios": cambios})
base_rubrica = C.leer(RUB)
for i, decision in enumerate(({}, None, {"niveles": [{}, {"precision_conceptual": 4}]},
                              {"niveles": [{"precision_conceptual": "5", "aplicacion_ejemplos": 1}, {"solidez_argumental": ""}]},
                              {"niveles": [{"precision_conceptual": 9}]}, {"niveles": "x"}, {"niveles": [None, [4]]},
                              {"niveles": [{"originalidad": 5}, {"originalidad": 4}]},
                              {"niveles": [{"originalidad": 1}], "originalidad": " Alta "},
                              {"racionales": [{"precision_conceptual": " Otro. "}, {"aplicacion_ejemplos": 3}]},
                              {"racionales": [{"precision_conceptual": "«cita» Corresponde al nivel 4 en Precisión "
                                                                       "conceptual."}]},
                              {"retroalimentacion": "Nueva.", "originalidad": "Media"}), 1):
    for ne in ("4-7/1", "60 %"):
        nueva, cambios = C.aplicar(base_rubrica, decision, ESCALAS[ne])
        comparar(f"aplicar con rúbrica {i} · {ne}", "correccion.aplicar",
                 [base_rubrica, decision, ESCALAS[ne].como_dict()], {"correccion": nueva, "cambios": cambios})
for nt in ("rúbrica", "rúbrica con niveles inválidos", "rúbrica rara"):
    comparar(f"niveles compactos · {nt}", "correccion.nivelesCompactos", [C.leer(TEXTOS[nt][0])],
             C.niveles_compactos(C.leer(TEXTOS[nt][0])))
for suma, cuantos in ((4, 2), (5, 2), (6, 2), (7, 2), (3, 1), (14, 3)):
    comparar(f"originalidad de nivel {suma}/{cuantos}", "correccion.originalidadDeNivel", [suma, cuantos],
             C.originalidad_de_nivel(suma, cuantos))
for valor in ("4", 4, 4.5, " 5 ", "4.0", True, 0, 6, None, [4], "1"):
    comparar(f"leer nivel {valor!r}", "correccion.leerNivel", [valor], C.leer_nivel(valor))
for crudo in (None, {"1": 0, "2": 1, "3": 2, "4": 3, "5": 4}, {"1": "0", "2": "1,5", "3": 2.5, "4": 3, "5": 3},
              {"1": 0, "2": "x", "3": 2, "4": 3, "5": 3}, {"1": 0, "2": 0, "3": 0, "4": 0, "5": 0}, [1, 2], {"1": True}):
    comparar(f"valores de nivel {crudo!r}", "correccion.valoresNivel", [crudo], C.valores_nivel(crudo))
for i, (decision, n) in enumerate((({"puntajes": ["3", "2"], "justificaciones": ["a", "b"], "originalidad": "Media",
                                     "retroalimentacion": "r"}, 2), ({"puntajes": ["3", ""]}, 2), ({}, 2),
                                   ({"puntajes": [3, 0.5, "1"]}, 1), (None, 1)), 1):
    comparar(f"a mano {i}", "correccion.desdeDecision", [decision, n, E.POR_DEFECTO.como_dict()],
             C.desde_decision(decision, n, E.POR_DEFECTO))
for muestra in (C.NOTA, C.PUNTAJES, C.NADA):
    for i, h in enumerate((TEXTOS["HTML viejo"][0],
                           "<p><strong>PUNTAJE TOTAL:</strong> 5<br/>\n<strong>NOTA FINAL</strong>: 6,0<br></p>",
                           "<p>EVALUACION: 2<br>EVALUACIÓN: 3</p><p>nota final 5</p>"), 1):
        comparar(f"quitar números {i} · {muestra}", "correccion.quitarNumeros", [h, muestra], C.quitar_numeros(h, muestra))
for ne, escala in ESCALAS.items():
    e = escala.como_dict()
    comparar(f"rúbrica · {ne}", "correccion.textoRubrica", [e], C.texto_rubrica(escala))
    comparar(f"describir · {ne}", "escala.describir", [e], escala.describir())
    comparar(f"rango · {ne}", "escala.rango", [e], escala.rango())
    for logro in ("0", "0.25", "0.5", "0.6", "0.75", "0.8333", "1"):
        comparar(f"nota del logro {logro} · {ne}", "escala.nota", [e, logro], escala.texto(escala.nota(logro)))
    for nota in ("1,0", "3,0", "4,0", "5,75", "6,5", "7,0", "83", "100"):
        comparar(f"inversa de {nota} · {ne}", "escala.logro", [e, nota], escala.logro(nota))
    for nota in ("6,25", "4,15", "82,5"):
        comparar(f"redondeo de {nota} · {ne}", "escala.texto", [e, nota], escala.texto(nota))
rubrica_2 = E.Escala(puntaje_maximo_pregunta=2)
comparar("rúbrica con máximo 2", "correccion.textoRubrica", [rubrica_2.como_dict()], C.texto_rubrica(rubrica_2))
comparar("con máximo 2, el 3 no vale", "correccion.leer", [puntajes_ia(3, 2), rubrica_2.como_dict(), 2],
         C.leer(puntajes_ia(3, 2), rubrica_2, 2))
for prompt in ("Devuelve JSON con {\"puntaje\": 3}", "Termina con NOTA FINAL:", "json \"puntaje\"", plantilla, None):
    comparar(f"pide JSON · {str(prompt)[:20]!r}", "correccion.pideJson", [prompt], C.pide_json(prompt))

# Revisar: lo que sale en el correo, con la decisión del docente encima.
from modulos.tests import decisiones as D  # noqa: E402

fila_modelo = {"EvaluacionIA": TEXTOS["dos preguntas"][0], "Nota": "", "Modelo": "modelo-x"}
fila_docente = {"EvaluacionIA": "", "Nota": "", "Modelo": "docente:profe@correo.test"}
fila_rubrica = {"EvaluacionIA": RUB, "Nota": "6,2", "Modelo": "modelo-x"}
for muestra in (C.NOTA, C.PUNTAJES, C.NADA):
    for ne in ("4-7/1", "1-7/1"):
        for i, (fila, decision) in enumerate(((fila_modelo, None), (fila_modelo, {"puntajes": ["2", "2"]}),
                                              (fila_modelo, {"puntajes": ["9", "2"]}),
                                              (fila_docente, {"puntajes": ["3", "0.5"], "justificaciones": ["a", "b"],
                                                              "retroalimentacion": "Hecha a mano."}),
                                              (fila_docente, {"puntajes": ["3", ""]}),
                                              (fila_rubrica, None),
                                              (fila_rubrica, {"niveles": [{}, {"precision_conceptual": 4}],
                                                              "racionales": [{"solidez_argumental": "Otro."}]}),
                                              (fila_rubrica, {"niveles": [{"originalidad": 5}], "originalidad": ""}),
                                              (fila_rubrica, {"niveles": [{"precision_conceptual": 9}]})), 1):
            sale = D.juntar(fila, decision, escala=ESCALAS[ne], muestra=muestra)
            comparar(f"juntar {i} · {muestra} · {ne}", "revision.juntar",
                     [fila, decision, {"escala": ESCALAS[ne].como_dict(), "muestra": muestra}],
                     {k: sale[k] for k in ("nota", "html", "cambios", "puntajes", "logro", "problemas")})
for decision in ({"estado": "enviar", "puntajes": ["3", "2"]}, {"estado": "enviar", "puntajes": ["3", None]},
                 {"estado": "enviar", "puntajes": []}):
    comparar(f"falta en la corrección a mano · {decision['puntajes']}", "revision.faltanteManual",
             [decision, E.POR_DEFECTO.como_dict()], D.faltante_manual(decision))

titulo("4. Python y la página dan lo mismo (el caso principal es «nota»)")
if not shutil.which("node"):
    print("  (sin node en el PATH: no se compara con correccion.js)")
else:
    with tempfile.TemporaryDirectory() as tmp:
        ruta = Path(tmp) / "llamadas.json"
        ruta.write_text(json.dumps(llamadas, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-correccion.mjs"), str(ruta)],
                           capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        check("probar-correccion.mjs corre", False, r.stderr[-600:])
    else:
        hechos = json.loads(r.stdout)
        distintos = [(n, py, js) for n, py, js in zip(nombres, esperado, hechos) if js != {"ok": py}]
        check(f"las {len(llamadas)} llamadas dan lo mismo en Python y en JS", not distintos and len(hechos) == len(llamadas),
              distintos[:2])
        principal = [n for n in nombres if " con nota " in f" {n} " or n.startswith("leer")]
        check(f"incluye {len(principal)} casos con «nota» o de lectura, que van primero",
              len(principal) > 100 and nombres.index(principal[0]) == 0)


# --------------------------------------------------------------- de punta a punta

SEM = 4


def _vaciar_instancia(carpeta: Path, item: int) -> None:
    for nombre in ("notas.csv", "log_envios.csv"):
        p = carpeta / nombre
        if not p.exists():
            continue
        with p.open(encoding="utf-8-sig", newline="") as f:
            lector = csv.DictReader(f)
            campos, filas = lector.fieldnames, list(lector)
        filas = [x for x in filas if not (x.get("Flujo") == "test" and x.get("Item") == str(item))]
        with p.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=campos)
            w.writeheader()
            w.writerows(filas)


def _silencio(funcion, *a, **k) -> str:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        funcion(*a, **k)
    return buf.getvalue()


titulo("5. evaluar con la corrección en JSON, de punta a punta")
with semestre_desechable(sid="_tmp_correccion") as (sid, tmp), sin_red():
    _vaciar_instancia(tmp, SEM)
    from modulos import datos
    from modulos.tests import evaluar
    from modulos.tests import feedback  # noqa: F401  (evaluar lo usa al enviar)

    curso = datos.alumnos.correos(sid)

    def configurar(muestra: str) -> None:
        (tmp / "configuracion.json").write_text(json.dumps({"revision": "auto", "correo_muestra": muestra}),
                                                encoding="utf-8")

    def eventos(evento, correo):
        return [e for e in datos.log.leer(sid, flujo=datos.TESTS, item=str(SEM), evento=evento)
                if e["Correo"] == correo.lower()]

    def correr(desde: int, correccion: str) -> list[str]:
        cuerpos = []
        with patch("modulos.tests.evaluar.buscar_respuestas_semana",
                   return_value=respuestas_falsas(curso, SEM, desde=desde, cantidad=1, message_ids=True)), \
             patch("modulos.tests.evaluar.evaluar_respuesta", return_value=correccion), \
             patch("modulos.tests.feedback.enviar_correo",
                   side_effect=lambda *a, **k: (cuerpos.append(a[2]), f"<fb-{desde}@x>")[1]):
            _silencio(evaluar.main, SEM, dry_run=False)
        return cuerpos

    configurar(C.NOTA)
    cuerpos = correr(0, puntajes_ia(3, 2))
    nota = datos.notas.estado(curso[0], datos.TESTS, str(SEM), sid) or {}
    corr, ev = eventos("correccion", curso[0]), eventos("evaluacion", curso[0])
    check("con «nota»: el correo trae cada puntaje y NOTA FINAL 6,5",
          len(cuerpos) == 1 and "EVALUACIÓN:</b> 3 / 3 puntos" in cuerpos[0] and "NOTA FINAL:</b> 6,5" in cuerpos[0],
          cuerpos[:1])
    check("la corrección guarda puntajes y logro; la nota cuenta al salir el correo",
          corr and corr[-1]["Puntajes"] == "3;2" and corr[-1]["Logro"] == "0.8333"
          and (nota.get("Nota"), nota.get("Logro")) == ("6,5", "0.8333"), (corr[-1:], nota))
    check("la evaluacion anota la escala con que se calculó",
          ev and ev[-1]["Versiones"].endswith("escala=4-7/1") and ev[-1]["Puntajes"] == "3;2", ev[-1:])

    configurar(C.PUNTAJES)
    cuerpos = correr(1, puntajes_ia(3, 3))
    nota = datos.notas.estado(curso[1], datos.TESTS, str(SEM), sid) or {}
    check("con «puntajes»: el correo trae los puntajes y no la nota",
          cuerpos and "EVALUACIÓN:</b> 3 / 3 puntos" in cuerpos[0] and "NOTA FINAL" not in cuerpos[0], cuerpos[:1])
    check("pero la nota queda registrada igual (7,0)", nota.get("Nota") == "7,0", nota)

    configurar(C.NADA)
    cuerpos = correr(2, puntajes_ia(2, 2))
    check("con «nada»: ni puntajes ni nota",
          cuerpos and not any(x in cuerpos[0] for x in ("EVALUACIÓN:", "NOTA FINAL", "PUNTAJE TOTAL")), cuerpos[:1])

    configurar(C.NOTA)
    enviados.clear()
    cuerpos = correr(3, puntajes_ia(3, 1.5))
    corr = eventos("correccion", curso[3])
    nota = datos.notas.estado(curso[3], datos.TESTS, str(SEM), sid) or {}
    check("un puntaje fuera de la rúbrica: no sale el correo aunque el semestre sea automático",
          cuerpos == [] and enviados == [], cuerpos)
    check("queda por revisar, con el problema en el log",
          datos.notas.esta_por_revisar(nota) and corr and "modo=revisar" in corr[-1]["Detalle"], (nota, corr[-1:]))

    configurar(C.NADA)
    enviados.clear()
    cuerpos = correr(5, '{"preguntas": [{"rotulo": "P1", "puntaje": 3}], "originalidad": "Alta", "retroalimen')
    corr = eventos("correccion", curso[5])
    nota = datos.notas.estado(curso[5], datos.TESTS, str(SEM), sid) or {}
    check("un JSON cortado: no sale el correo (con el JSON crudo y sus puntajes) aunque sea automático",
          cuerpos == [] and enviados == [], cuerpos)
    check("queda por revisar, sin nota", datos.notas.esta_por_revisar(nota) and not nota.get("Nota"), nota)
    with patch("modulos.tests.evaluar.buscar_respuestas_semana", return_value=[]):
        _silencio(evaluar.main, SEM, dry_run=False)
    check("y el reintento automático tampoco lo manda", enviados == [], enviados)

    configurar(C.NOTA)
    (tmp / E.ARCHIVO).write_text(json.dumps({"minima": 1.0}), encoding="utf-8")
    cuerpos = correr(4, puntajes_ia(3, 2))
    nota = datos.notas.estado(curso[4], datos.TESTS, str(SEM), sid) or {}
    ev = eventos("evaluacion", curso[4])
    check("con escala_notas.json de 1 a 7, la misma corrección da 6,0",
          nota.get("Nota") == "6,0" and cuerpos and "NOTA FINAL:</b> 6,0" in cuerpos[0], (nota, cuerpos[:1]))
    check("y la evaluacion lo anota (escala=1-7/1)", ev and ev[-1]["Versiones"].endswith("escala=1-7/1"), ev[-1:])

sys.exit(resultado())
