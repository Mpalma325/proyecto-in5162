"""
Rúbricas de Tests generadas desde criterios (modulos/tests/rubrica.py): los
criterios base, el prompt, la validación de lo que devuelve el modelo, el
segundo intento, las huellas y lo que se guarda. El modelo es falso: ninguna
llamada sale a la red. Corre sobre una copia desechable del semestre con un
preguntas.csv inventado.
"""

import copy
import io
import json
import sys
from contextlib import redirect_stdout
from fractions import Fraction
from unittest.mock import patch

sys.path.insert(0, ".")
sys.path.insert(0, "pruebas")
from comun import check, resultado, semestre_desechable, titulo  # noqa: E402

CABECERA = ("Instancia,Tipo,Numero,Estado,Envio,Cierre,Revision,Tema,Fecha de Entrega,"
            "Control P1,Control P2,Control P3,Control Pauta P1,Control Pauta P2,Control Pauta P3,"
            "Tratamiento P1,Tratamiento P2,Tratamiento P3,Tratamiento Pauta P1,Tratamiento Pauta P2,Tratamiento Pauta P3")
FILAS = [
    # 1: sin tratamiento, dos preguntas: comparten clave P1 y P2.
    '1,Test,1,confirmada,,,,Costos,,"¿Qué es el costo de oportunidad?","Da un ejemplo de costo hundido.",,'
    '"Lo que se deja de ganar por la mejor alternativa.","Un gasto que no se recupera.",,,,,,,',
    # 2: control y tratamiento distintos en P1.
    '2,Test,2,confirmada,,,,Demanda,,"¿Qué mueve la curva de demanda?",,,"Ingreso, gustos, precios relacionados.",,,'
    '"¿Qué mueve la demanda a lo largo de la curva?",,,"Solo el precio del bien.",,',
]


def salida_valida(criterios, niveles=5, quitar=None, extra=None):
    crit = [{"id": c["id"], "niveles": {str(n): f"Descripción concreta del nivel {n} para {c['id']}."
                                         for n in range(1, niveles + 1)}}
            for c in criterios["criterios"] if c["id"] != quitar]
    if extra:
        crit.append({"id": extra, "niveles": {str(n): "x" * 20 for n in range(1, 6)}})
    return {"referentes": {"nucleo": "El costo de oportunidad es la mejor alternativa perdida.",
                           "elementos_requeridos": ["alternativa", "la mejor"],
                           "respuesta_canonica": "Es el valor de la mejor alternativa a la que se renuncia al elegir.",
                           "respuesta_modal_ia": "Define, enumera tres ejemplos genéricos y concluye con una frase."},
            "criterios": crit}


with semestre_desechable(sid="_tmp_rubrica") as (sid, tmp):
    (tmp / "tests_semanales" / "data" / "preguntas.csv").write_text(
        CABECERA + "\n" + "\n".join(FILAS) + "\n", encoding="utf-8")
    (tmp / "tests_semanales" / "rubricas").mkdir(exist_ok=True)
    for f in (tmp / "tests_semanales" / "rubricas").glob("*"):
        f.unlink()
    (tmp / "tests_semanales" / "criterios.json").unlink(missing_ok=True)

    from modulos import ia
    from modulos.tests import rubrica as R

    llamadas = []
    respuestas = []

    def completar_falso(system, user, **k):
        llamadas.append({"system": system, "user": user, **k})
        texto = respuestas.pop(0) if respuestas else json.dumps(salida_valida(R.leer_criterios()))
        return ia.Respuesta(texto=texto if isinstance(texto, str) else json.dumps(texto),
                            meta={"modelo": "modelo-falso"})

    def correr(*a, **k):
        with patch.object(R.ia, "completar", completar_falso), redirect_stdout(io.StringIO()):
            return R.generar(*a, **k)

    titulo("1. criterios")
    base = R.leer_criterios()
    ids = [c["id"] for c in base["criterios"]]
    check("la base trae las cuatro dimensiones de Sócrates",
          ids == ["precision_conceptual", "aplicacion_ejemplos", "solidez_argumental", "originalidad"], ids)
    check("originalidad se evalúa pero no va a la nota",
          [c["en_nota"] for c in base["criterios"]] == [True, True, True, False])
    check("cada criterio trae su guía", all(c.get("guia") for c in base["criterios"]))
    check("sin criterios.json en el semestre, se usa la base", R.ruta_criterios() == R.BASE / "criterios.json")
    malo = copy.deepcopy(base)
    malo["criterios"][1]["id"] = malo["criterios"][0]["id"]
    del malo["criterios"][2]["niveles"]["5"]
    malo["extension"] = "novela"
    problemas = R.validar_criterios(malo)
    check("un id repetido se avisa", any("repetido" in p for p in problemas), problemas)
    check("un criterio sin nivel 5 se avisa", any("niveles 1 a 5" in p for p in problemas), problemas)
    check("una extensión que no existe se avisa", any("extension" in p for p in problemas), problemas)
    check("un archivo sin criterios se avisa", R.validar_criterios({"criterios": []}) == ["no hay criterios"])
    propio = copy.deepcopy(base)
    propio["criterios"] = propio["criterios"][:2]
    propio["extension"] = "lineas"
    (tmp / "tests_semanales" / "criterios.json").write_text(json.dumps(propio, ensure_ascii=False), encoding="utf-8")
    check("con criterios.json en el semestre, se usa ese", len(R.leer_criterios()["criterios"]) == 2)
    (tmp / "tests_semanales" / "criterios.json").unlink()

    titulo("2. prompt")
    sistema = R.prompt_sistema(base)
    check("la extensión se reemplaza", "{{" not in sistema and R.EXTENSIONES["parrafo"] in sistema)
    check("con extensión «lineas» dice tres a cinco líneas",
          "tres a cinco líneas" in R.prompt_sistema({**base, "extension": "lineas"}))
    usuario = R.mensaje_usuario(base, "¿Qué es el costo de oportunidad?", "La mejor alternativa perdida.")
    check("el mensaje lleva la pauta y la pregunta",
          "<pauta>\nLa mejor alternativa perdida.\n</pauta>" in usuario and "<pregunta>\n¿Qué es" in usuario)
    check("el mensaje lleva cada criterio con su guía",
          all(f'id="{i}"' in usuario for i in ids) and usuario.count("Guía:") == 4)
    check("sin pauta, lo dice", "(sin pauta)" in R.mensaje_usuario(base, "¿Algo?", ""))

    titulo("3. validación de la salida")
    ok, prob = R.validar_salida(salida_valida(base), base)
    check("una salida completa pasa", ok is not None and not prob, prob)
    check("queda en el orden de los criterios", [c["id"] for c in ok["criterios"]] == ids)
    lista = salida_valida(base)
    lista["criterios"][0]["niveles"] = [{"nivel": n, "descripcion_contextualizada": f"Nivel {n} en forma de lista."}
                                        for n in range(1, 6)]
    ok2, prob2 = R.validar_salida(lista, base)
    check("acepta los niveles como lista (formato de Sócrates)", ok2 is not None, prob2)
    _, prob = R.validar_salida(salida_valida(base, niveles=4), base)
    check("cuatro niveles no pasa", any("exactamente los niveles 1 a 5" in p for p in prob), prob)
    _, prob = R.validar_salida(salida_valida(base, quitar="originalidad"), base)
    check("un criterio faltante no pasa", any("falta el criterio originalidad" in p for p in prob), prob)
    _, prob = R.validar_salida(salida_valida(base, extra="inventado"), base)
    check("un criterio que no existe no pasa", any("inventado" in p for p in prob), prob)
    sin_ref = salida_valida(base)
    sin_ref["referentes"]["elementos_requeridos"] = []
    sin_ref["referentes"]["nucleo"] = ""
    _, prob = R.validar_salida(sin_ref, base)
    check("referentes vacíos no pasan", len(prob) == 2, prob)
    check("algo que no es objeto no pasa", R.validar_salida([1, 2], base)[0] is None)

    titulo("4. generar una instancia")
    r = correr(1)
    guardado = json.loads(R.ruta_rubricas(1).read_text(encoding="utf-8"))
    check("sin tratamiento, P1 y P2 se generan una vez cada una", r == {"P1": "generada", "P2": "generada"}, r)
    check("dos llamadas, en modo JSON", len(llamadas) == 2 and all(c["json_mode"] for c in llamadas))
    check("con el máximo de tokens de las rúbricas", all(c["max_tokens"] == R.MAX_TOKENS for c in llamadas))
    p1 = guardado["rubricas"]["P1"]
    check("queda como propuesta, para ambos grupos",
          p1["estado"] == "propuesta" and p1["grupos"] == ["Control", "Tratamiento"])
    check("guarda pregunta, pauta, referentes y los cinco niveles",
          p1["pregunta"].startswith("¿Qué es el costo") and p1["referentes"]["nucleo"]
          and all(len(c["niveles"]) == 5 for c in p1["criterios"]))
    check("guarda las huellas, el modelo y la versión del prompt",
          set(p1["huellas"]) == {"pregunta", "pauta", "criterios"} and p1["modelo"] == "modelo-falso"
          and p1["prompt"].startswith("generar_rubrica.md@"))
    check("deja la versión del prompt en prompts_usados",
          any((tmp / "tests_semanales" / "prompts_usados").glob("generar_rubrica@*.md")))

    llamadas.clear()
    r = correr(1)
    check("otra vez sin cambios: no llama al modelo", r == {"P1": "al día", "P2": "al día"} and not llamadas, r)

    titulo("5. control y tratamiento distintos")
    r = correr(2)
    check("van por separado", r == {"Control P1": "generada", "Tratamiento P1": "generada"}, r)
    g2 = json.loads(R.ruta_rubricas(2).read_text(encoding="utf-8"))["rubricas"]
    check("cada una con su pregunta", g2["Tratamiento P1"]["pregunta"].endswith("a lo largo de la curva?")
          and g2["Tratamiento P1"]["grupos"] == ["Tratamiento"])
    g2["Tratamiento P1"]["estado"] = "aprobada"
    R.ruta_rubricas(2).write_text(json.dumps({"instancia": 2, "rubricas": g2}, ensure_ascii=False), encoding="utf-8")
    llamadas.clear()
    r = correr(2, pregunta=1, grupo="Control")
    g2 = json.loads(R.ruta_rubricas(2).read_text(encoding="utf-8"))["rubricas"]
    check("«Generar de nuevo» en Control P1 genera solo esa: Tratamiento P1 queda aprobada",
          r == {"Control P1": "generada"} and len(llamadas) == 1 and g2["Tratamiento P1"]["estado"] == "aprobada", r)
    r = correr(1, pregunta=1, grupo="Tratamiento", dry_run=True)
    check("con una pregunta común a los dos grupos, el grupo la elige igual", r == {"P1": "se generaría"}, r)
    try:
        correr(2, grupo="Control")
        check("el grupo sin la pregunta no se acepta", False)
    except R.RubricaError:
        check("el grupo sin la pregunta no se acepta", True)

    titulo("6. segundo intento")
    llamadas.clear()
    respuestas[:] = [salida_valida(base, niveles=4), salida_valida(base)]
    r = correr(1, pregunta=1)
    p1 = json.loads(R.ruta_rubricas(1).read_text(encoding="utf-8"))["rubricas"]["P1"]
    check("con cuatro niveles, pide de nuevo y guarda la segunda", r == {"P1": "generada"} and p1["intentos"] == 2, r)
    check("el segundo pedido lleva el problema encontrado",
          len(llamadas) == 2 and "REVISIÓN DE TU RESPUESTA ANTERIOR" in llamadas[1]["user"]
          and "exactamente los niveles 1 a 5" in llamadas[1]["user"])
    llamadas.clear()
    respuestas[:] = ["esto no es json", salida_valida(base, quitar="originalidad")]
    antes = R.ruta_rubricas(1).read_text(encoding="utf-8")
    r = correr(1, pregunta=2)
    check("si falla dos veces, no guarda nada", r["P2"].startswith("fallo:") and len(llamadas) == 2
          and R.ruta_rubricas(1).read_text(encoding="utf-8") == antes, r)

    titulo("7. desactualizadas")
    datos = json.loads(R.ruta_rubricas(1).read_text(encoding="utf-8"))
    datos["rubricas"]["P2"]["estado"] = "aprobada"
    R.ruta_rubricas(1).write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    csv = tmp / "tests_semanales" / "data" / "preguntas.csv"
    csv.write_text(csv.read_text(encoding="utf-8").replace("Lo que se deja de ganar", "Lo que se pierde")
                   .replace("Un gasto que no se recupera.", "Un gasto ya hecho que no se recupera."),
                   encoding="utf-8")
    llamadas.clear()
    r = correr(1)
    check("cambió la pauta de una propuesta: se genera de nuevo", r["P1"] == "generada", r)
    check("cambió la pauta de una aprobada: no se toca sola",
          r["P2"].startswith("desactualizada (pauta), aprobada") and len(llamadas) == 1, r)
    r = correr(1, pregunta=2)
    p2 = json.loads(R.ruta_rubricas(1).read_text(encoding="utf-8"))["rubricas"]["P2"]
    check("pedida con --pregunta, se genera y vuelve a propuesta", r == {"P2": "generada"} and p2["estado"] == "propuesta", r)

    titulo("8. dry-run y línea de comandos")
    llamadas.clear()
    R.ruta_rubricas(3).unlink(missing_ok=True)
    r = correr(2, forzar=True, dry_run=True)
    check("--dry-run no llama ni escribe", set(r.values()) == {"se generaría"} and not llamadas, r)
    with patch.object(R.ia, "completar", completar_falso), redirect_stdout(io.StringIO()) as out:
        codigo = R.main(["9"])
    check("una instancia que no existe sale con error", codigo == 1 and "no existe" in out.getvalue(), out.getvalue())
    with patch.object(R.ia, "completar", completar_falso), redirect_stdout(io.StringIO()) as out:
        codigo = R.main(["1", "--forzar"])
    check("--forzar genera todas y sale con 0", codigo == 0 and out.getvalue().count("generada") == 2, out.getvalue())

    titulo("9. corregir con la rúbrica (probar_rubrica)")
    from modulos.tests import probar_rubrica as P
    rub = R.leer_rubricas(1)["rubricas"]
    ids_rub = [c["id"] for c in rub["P1"]["criterios"]]

    def evaluacion(niveles, sin=None):
        return {"criterios": [{"id": i, "racional": f"Dice «algo». Corresponde al nivel {n} porque sí.", "nivel": n}
                              for i, n in zip(ids_rub, niveles) if i != sin]}

    ok, prob = P.validar(evaluacion([3, 4, 2, 5]), ids_rub)
    check("una evaluación completa pasa", ok is not None and ok["aplicacion_ejemplos"]["nivel"] == 4, prob)
    _, prob = P.validar(evaluacion([3, 4, 2, 6]), ids_rub)
    check("un nivel 6 no pasa", any("entero de 1 a 5" in p for p in prob), prob)
    _, prob = P.validar(evaluacion([3, 4, 2, 5], sin="solidez_argumental"), ids_rub)
    check("un criterio faltante no pasa", prob == ["falta el criterio solidez_argumental"], prob)
    sm = {"criterios": [{"dimension_id": i, "racional": "Evidencia citada, Corresponde al nivel 2.", "nivel_asignado": "2"}
                        for i in ids_rub]}
    check("acepta los nombres de Sócrates (dimension_id, nivel_asignado)", P.validar(sm, ids_rub)[0] is not None)

    def niv(*n):
        return {i: {"nivel": x, "racional": ""} for i, x in zip(ids_rub, n)}

    check("todo en 1 es logro 0; todo en 4 o 5, logro 1",
          P.logro([niv(1, 1, 1, 1)], base) == 0 and P.logro([niv(4, 4, 4, 1)], base) == 1
          and P.logro([niv(5, 5, 5, 5)], base) == 1)
    check("los puntajes se pueden cambiar en criterios.json",
          P.logro([niv(4, 4, 4, 1)], {**base, "puntajes": {"1": 0, "2": 1, "3": 2, "4": 3, "5": 4}}) == Fraction(3, 4))
    check("originalidad no entra en la nota", P.logro([niv(5, 5, 5, 1)], base) == 1)
    check("el logro promedia criterios y preguntas", P.logro([niv(2, 2, 2, 1), niv(5, 5, 5, 1)], base) == Fraction(2, 3))
    check("la originalidad es el nivel medio", P.originalidad([niv(1, 1, 1, 2), niv(1, 1, 1, 4)]) == 3)
    check("los niveles se escriben compactos", P.compacto(["P1", "Control P2"], [niv(3, 4, 2, 2), niv(1, 1, 1, 1)])
          == "P1 3/4/2/2 · P2 1/1/1/1")
    parcial = P.mensaje(base, rub["P2"], "resp", ["Primera pregunta", "Segunda pregunta"], 2)
    check("con varias preguntas, dice cuál evaluar y lista todas",
          "EVALUACIÓN PARCIAL" in parcial and "respuesta a la pregunta 2" in parcial
          and "1. Primera pregunta\n2. Segunda pregunta" in parcial
          and "EVALUACIÓN PARCIAL" not in P.mensaje(base, rub["P1"], "resp", ["Una sola"], 1))
    msg = P.mensaje(base, rub["P1"], "Mi respuesta", ["a", "b"], 1)
    check("el mensaje lleva pauta, referentes, niveles y la respuesta",
          "<pauta>" in msg and "Núcleo:" in msg and "Nivel 5:" in msg and "Mi respuesta" in msg)
    check("las rúbricas del grupo, en orden", [c for c, _ in P.rubricas_para(1, "tratamiento")] == ["P1", "P2"])
    try:
        P.rubricas_para(3, "control")
        check("sin rúbrica, avisa", False)
    except R.RubricaError as e:
        check("sin rúbrica, avisa", "no existe" in str(e) or "no tiene rúbrica" in str(e), e)

    llamadas.clear()
    respuestas[:] = [evaluacion([3, 4, 2, 6]), evaluacion([3, 4, 2, 5])]
    with patch.object(R.ia, "completar", completar_falso):
        niveles, gasto = P.calificar(base, rub["P1"], "resp", None, 1, "SISTEMA")
    check("con un nivel inválido, pide de nuevo", len(llamadas) == 2 and niveles["originalidad"]["nivel"] == 5
          and "REVISIÓN" in llamadas[1]["user"])

    llamadas.clear()
    respuestas[:] = [evaluacion([4, 4, 4, 3])] * 200
    salida_csv = tmp / "prueba_rubrica.csv"
    with patch.object(R.ia, "completar", completar_falso), redirect_stdout(io.StringIO()) as out:
        codigo = P.main(["1", "-n", "3", "--salida", str(salida_csv)])
    import csv as _csv
    filas_csv = list(_csv.DictReader(salida_csv.open(encoding="utf-8-sig"))) if salida_csv.exists() else []
    check("prueba 3 respuestas reales, una llamada por pregunta",
          codigo == 0 and len(filas_csv) == 3 and len(llamadas) == 3 * 2, (codigo, len(filas_csv), len(llamadas), out.getvalue()[-300:]))
    check("todo en 4 da la nota máxima", all(f["NotaRubrica"] == "7,0" for f in filas_csv),
          [f["NotaRubrica"] for f in filas_csv])
    check("el CSV trae niveles y racionales", filas_csv and filas_csv[0]["Niveles"] == "P1 4/4/4/3 · P2 4/4/4/3"
          and "Corresponde al nivel" in filas_csv[0]["Racionales"])
    llamadas.clear()
    with patch.object(R.ia, "completar", completar_falso), redirect_stdout(io.StringIO()):
        codigo = P.main(["1", "--dry-run"])
    check("--dry-run no llama", codigo == 0 and not llamadas)

    titulo("10. criterios con condición («no aplica»)")
    check("solo aplicación a casos trae condición",
          [R.condicional(c) for c in base["criterios"]] == [False, True, False, False])
    corta = copy.deepcopy(base)
    corta["criterios"][1]["condicion"] = "corta"
    check("una condición muy corta se avisa", any("condición" in p for p in R.validar_criterios(corta)))
    otra = copy.deepcopy(base)
    otra["criterios"][1]["condicion"] = "Aplica solo si la pregunta trae un caso numérico."
    check("cambiar la condición cambia la huella de los criterios",
          R.huella_criterios(otra) != R.huella_criterios(base))
    usuario = R.mensaje_usuario(base, "¿Qué es el costo de oportunidad?", "")
    check("el mensaje lleva la condición y pide decidir si aplica",
          usuario.count("Condición:") == 1 and "condición de aplicacion_ejemplos" in usuario
          and '"aplica": false' in usuario)
    sin_cond = {**base, "criterios": [c for c in base["criterios"] if not R.condicional(c)]}
    check("sin criterios con condición, no lo pide",
          '"aplica"' not in R.mensaje_usuario(sin_cond, "¿Algo?", ""))

    def no_aplica(criterios, cid="aplicacion_ejemplos", motivo="La pregunta solo pide definir el concepto.", valor=False):
        s = salida_valida(criterios)
        for c in s["criterios"]:
            if c["id"] == cid:
                c.clear()
                c.update({"id": cid, "aplica": valor, "motivo": motivo})
        return s

    ok, prob = R.validar_salida(no_aplica(base), base)
    apl = next(c for c in ok["criterios"] if c["id"] == "aplicacion_ejemplos") if ok else {}
    check("«no aplica» con motivo pasa, sin niveles",
          ok is not None and apl.get("aplica") is False and "niveles" not in apl and apl.get("motivo"), prob)
    check("los que aplican siguen con sus cinco niveles",
          ok and all(len(c["niveles"]) == 5 for c in ok["criterios"] if c.get("aplica", True)))
    check("acepta «false» como texto", R.validar_salida(no_aplica(base, valor="false"), base)[0] is not None)
    _, prob = R.validar_salida(no_aplica(base, motivo=""), base)
    check("«no aplica» sin motivo no pasa", any("motivo" in p for p in prob), prob)
    _, prob = R.validar_salida(no_aplica(base, cid="precision_conceptual"), base)
    check("un criterio sin condición no puede quedar «no aplica»",
          any("precision_conceptual: no tiene condición" in p for p in prob), prob)
    ok, _ = R.validar_salida(salida_valida(base), base)
    check("si aplica, queda marcado «aplica»: true",
          next(c for c in ok["criterios"] if c["id"] == "aplicacion_ejemplos").get("aplica") is True)

    respuestas[:] = [no_aplica(base)]
    r = correr(1, pregunta=1)
    rub = R.leer_rubricas(1)["rubricas"]
    check("se guarda la rúbrica con el criterio «no aplica»", r == {"P1": "generada"}
          and [c["id"] for c in R.aplicables(rub["P1"])] == ["precision_conceptual", "solidez_argumental", "originalidad"], r)
    msg = P.mensaje(base, rub["P1"], "Mi respuesta")
    check("al corregir, el criterio que no aplica no se manda",
          'id="aplicacion_ejemplos"' not in msg and 'id="precision_conceptual"' in msg)
    llamadas.clear()
    respuestas[:] = [evaluacion([4, 1, 4, 3])]
    with patch.object(R.ia, "completar", completar_falso):
        niveles, _ = P.calificar(base, rub["P1"], "resp", None, 1, "SISTEMA")
    check("y no vuelve en los niveles, aunque el modelo lo mande",
          "aplicacion_ejemplos" not in niveles and len(llamadas) == 1, niveles)
    check("la nota no lo cuenta: 4 en los otros dos es logro 1", P.logro([niveles], base) == 1)
    check("en el resumen aparece como «–»",
          P.compacto(["P1"], [niveles], ids) == "P1 4/–/4/3")

    llamadas.clear()
    respuestas[:] = [evaluacion([4, 1, 4, 3])] * 200
    with patch.object(R.ia, "completar", completar_falso), redirect_stdout(io.StringIO()) as out:
        codigo = P.main(["1", "-n", "3", "--salida", str(salida_csv)])
    filas_csv = list(_csv.DictReader(salida_csv.open(encoding="utf-8-sig"))) if salida_csv.exists() else []
    check("de punta a punta: P1 sin aplicación, P2 con aplicación en 1",
          codigo == 0 and filas_csv and filas_csv[0]["Niveles"] == "P1 4/–/4/3 · P2 4/1/4/3",
          [f["Niveles"] for f in filas_csv])
    # P1 logro 1; P2 (4, 1, 4) = (1 + 0 + 1) / 3. Promedio 5/6.
    from modulos import escala as _escala
    esc = _escala.leer(sid)
    esperada = esc.texto(esc.nota(Fraction(5, 6)))
    check(f"la nota promedia P1 sin el criterio y P2 con él ({esperada})",
          filas_csv and all(f["NotaRubrica"] == esperada for f in filas_csv),
          [f["NotaRubrica"] for f in filas_csv])

sys.exit(resultado())
