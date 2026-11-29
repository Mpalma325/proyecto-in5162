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

sys.exit(resultado())
