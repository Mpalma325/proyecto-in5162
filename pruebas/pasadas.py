"""
Las pasadas extra de la corrección con rúbrica (modulos/tests/pasadas.py):
verificar cada racional y escribir un comentario enfocado.

Primero lo determinista (comparar citas, el nivel que nombra el racional, el
foco por cuartiles, la revisión del comentario); después la corrección entera
de una respuesta con un modelo falso: cuántas llamadas hace con cada pasada,
qué le pide de nuevo y qué deja para el docente. Sin red ni gasto de API.
Preguntas y respuestas inventadas.
"""

import json
import re
import sys
from unittest.mock import patch

sys.path.insert(0, ".")
sys.path.insert(0, "pruebas")
from comun import check, resultado, titulo  # noqa: E402

from modulos import ia  # noqa: E402
from modulos.semestre import configuracion as K  # noqa: E402
from modulos.tests import correccion as C  # noqa: E402
from modulos.tests import corregir_rubrica as CR  # noqa: E402
from modulos.tests import pasadas as P  # noqa: E402
from modulos.tests import rubrica as R  # noqa: E402

titulo("1. comparar citas")
check("normalizar quita mayúsculas, tildes y signos", P.normalizar("¡Él SUBE, el  precio!") == "el sube el precio")
check("solo cuentan las citas de tres palabras o más",
      P.citas("dice «el precio sube mucho» y «sí» y “la demanda cae” y \"no\"")
      == ["el precio sube mucho", "la demanda cae"])
check("una cita con «…» cuenta como sus trozos",
      P.citas("«el precio … baja la demanda total»") == ["baja la demanda total"]
      and P.citas("«sube el precio (...) cae la venta»") == ["sube el precio", "cae la venta"])
RESPUESTA = ("1) El costo de oportunidad es lo que dejas de ganar por la mejor alternativa, por ejemplo estudiar "
             "en vez de trabajar.\n2) Un costo hundido es la entrada al cine: ya la pagaste y no vuelve.")
check("una cita con otra puntuación o sin tildes está en la respuesta",
      P.citas_ajenas("«lo que dejas de ganar por la mejor alternativa» y «Ya la pagaste, y no vuelve»", [RESPUESTA]) == [])
check("una cita inventada no está", P.citas_ajenas("«el beneficio marginal es creciente»", [RESPUESTA])
      == ["el beneficio marginal es creciente"])

titulo("2. el racional y su nivel")
BIEN = ("La respuesta dice «lo que dejas de ganar por la mejor alternativa». Corresponde al nivel 3 porque "
        "define bien el concepto. Para el nivel 4 faltaría explicar por qué importa en la decisión.")
check("un racional que cita la respuesta y nombra su nivel está bien", P.revisar_racional("p", 3, BIEN, [RESPUESTA]) == [])
problemas = P.revisar_racional("p", 4, BIEN, [RESPUESTA])
check("si dice otro nivel que el asignado, se dice", len(problemas) == 2 and "«nivel 3»" in problemas[0]
      and "tiene que ser el 5" in problemas[1], problemas)
check("en el nivel 5 no hay siguiente",
      any("no hay siguiente" in x for x in P.revisar_racional("p", 5, "Corresponde al nivel 5. Para el nivel 6 faltaría algo.", [])))
check("«para el nivel 3 basta» con nivel 3 no es un problema",
      P.revisar_racional("p", 3, "Corresponde al nivel 3 porque sí; para el nivel 3 basta con eso.", []) == [])
check("una cita inventada se dice, con el criterio",
      P.revisar_racional("solidez", 2, "Escribe «el beneficio marginal es creciente».", [RESPUESTA])[0].startswith(
          "en solidez, la cita «el beneficio marginal es creciente» no está"))

titulo("3. el foco del comentario")
check("los cuartiles son los inclusivos", P.cuartiles([1, 2, 3, 4]) == (1.75, 2.5, 3.25))


def celdas(*niveles):
    return [{"numero": 1, "rotulo": "P1", "id": f"c{i}", "nombre": f"C{i}", "nivel": n, "racional": ""}
            for i, n in enumerate(niveles)]


f, m = P.foco(celdas(4, 4, 2, 3, 5, 1))
check("la fortaleza es la más alta del cuartil de arriba y la mejora la más baja del de abajo",
      (f["id"], m["id"]) == ("c4", "c5"), (f, m))
f, m = P.foco(celdas(3, 3, 3))
check("todo en 3: sin fortaleza, la mejora es la primera", f is None and m["id"] == "c0")
f, m = P.foco(celdas(4, 4, 4, 4))
check("todo en 4: la fortaleza es la primera y la mejora otra", (f["id"], m["id"]) == ("c0", "c1"))
f, m = P.foco(celdas(5, 5))
check("todo en 5: fortaleza y ninguna mejora", f["id"] == "c0" and m is None)
check("sin celdas, nada", P.foco([]) == (None, None))

titulo("4. la revisión del comentario")
COMENTARIO = ("En la pregunta 1 definiste bien el concepto cuando escribes «lo que dejas de ganar por la mejor "
              "alternativa», y el ejemplo de estudiar o trabajar lo aterriza. En la pregunta 2 se nota que "
              "entiendes la idea, pero falta decir por qué la entrada ya pagada no debería pesar en la decisión de "
              "quedarte o irte del cine.")
check("un comentario con citas literales y sin números está bien", P.revisar_comentario(COMENTARIO, [RESPUESTA]) == [])
check("«se nota que» no es hablar de la nota", "se nota que" in COMENTARIO)
check("hablar de la nota, el nivel o la rúbrica no pasa",
      len(P.revisar_comentario(COMENTARIO + " Tu nota es buena, nivel 4 de la rúbrica.", [RESPUESTA])) == 3)
check("una cita inventada no pasa",
      any("no está" in x for x in P.revisar_comentario(COMENTARIO + " Dices «el beneficio es creciente siempre».",
                                                       [RESPUESTA])))
check("demasiado largo no pasa", any("palabras" in x for x in P.revisar_comentario(COMENTARIO * 4, [RESPUESTA])))
check("vacío no pasa", P.revisar_comentario("", [RESPUESTA]) == ["el comentario está vacío o es demasiado corto"])

titulo("5. configuracion.json")
check("sin las claves, ninguna pasada", K.pasadas_de(None) == ({"verificar_correccion": False,
                                                               "comentario_enfocado": False}, []))
valores, problemas = K.pasadas_de({"verificar_correccion": True, "comentario_enfocado": "si"})
check("solo true prende; otro valor se avisa y queda apagada",
      valores == {"verificar_correccion": True, "comentario_enfocado": False} and len(problemas) == 1, problemas)

titulo("6. la corrección de una respuesta, con el modelo falso")
CRITERIOS = R.leer_criterios(R.BASE / "criterios.json")
IDS = [c["id"] for c in CRITERIOS["criterios"]]


def guardada(pregunta):
    return {"pregunta": pregunta, "pauta": "La pauta.", "estado": "aprobada",
            "referentes": {"nucleo": "El núcleo.", "elementos_requeridos": ["un elemento"],
                           "respuesta_canonica": "La respuesta del curso.", "respuesta_modal_ia": "La típica."},
            "criterios": [{"id": i, "niveles": {str(n): f"Nivel {n} de {i}." for n in range(1, 6)}} for i in IDS]}


LISTA = [("Control P1", guardada("¿Qué es el costo de oportunidad?")),
         ("Control P2", guardada("¿Qué es un costo hundido?"))]
# Los niveles que pone el modelo, por pregunta: P1 alto, P2 bajo.
NIVELES = {"¿Qué es el costo de oportunidad?": [4, 4, 3, 3], "¿Qué es un costo hundido?": [2, 1, 2, 3]}
CITA_BUENA = "«lo que dejas de ganar por la mejor alternativa»"
CITA_MALA = "«el beneficio marginal es creciente»"
llamadas: list[str] = []
plan_modelo: dict = {}


def racional(nivel, cita=CITA_BUENA, dice=None):
    return f"Escribe {cita}. Corresponde al nivel {dice or nivel} porque lo muestra. Para el nivel {nivel + 1} faltaría más."


def completar_falso(system, user, **k):
    llamadas.append(user)
    if user.startswith("Escribe el comentario"):
        textos = plan_modelo.get("comentarios") or [COMENTARIO]
        texto = textos[min(sum(u.startswith("Escribe el comentario") for u in llamadas) - 1, len(textos) - 1)]
        if isinstance(texto, Exception):
            raise texto
        return ia.Respuesta(json.dumps({"comentario": texto}, ensure_ascii=False),
                            {"modelo": "falso", "prompt_tokens": 10, "completion_tokens": 5})
    pregunta = re.search(r"<pregunta>\n(.*?)\n</pregunta>", user, re.S).group(1)
    revision = "REVISIÓN DE TU RESPUESTA ANTERIOR" in user
    niveles = NIVELES[pregunta]
    malos = plan_modelo.get("malos_en_revision" if revision else "malos", {})
    criterios = []
    for cid, n in zip(IDS, niveles):
        if cid in malos.get(pregunta, ()):
            criterios.append({"id": cid, "nivel": n, "racional": racional(n, CITA_MALA, dice=n + 1)})
        else:
            criterios.append({"id": cid, "nivel": n, "racional": racional(n)})
    return ia.Respuesta(json.dumps({"criterios": criterios}, ensure_ascii=False),
                        {"modelo": "falso", "prompt_tokens": 100, "completion_tokens": 50})


def corregir(pasadas, **plan):
    llamadas.clear()
    plan_modelo.clear()
    plan_modelo.update(plan)
    with patch.object(ia, "completar", completar_falso):
        datos, gasto = CR.corregir(CRITERIOS, LISTA, RESPUESTA, "SISTEMA", pasadas, "SISTEMA COMENTARIO")
    return datos, gasto


datos, gasto = corregir({})
check("sin pasadas: una llamada por pregunta, sin aviso ni comentario",
      len(llamadas) == 2 and "verificacion" not in datos and datos["retroalimentacion"] == "")
check("con racionales bien, la verificación no llama de nuevo",
      len(corregir({"verificar_correccion": True})[0]["preguntas"]) == 2 and len(llamadas) == 2)

P1 = "¿Qué es el costo de oportunidad?"
datos, gasto = corregir({"verificar_correccion": True}, malos={P1: ("solidez_argumental",)})
check("un racional con una cita inventada y otro nivel: una llamada más, con los problemas",
      len(llamadas) == 3 and "REVISIÓN DE TU RESPUESTA ANTERIOR" in llamadas[1]
      and "el beneficio marginal es creciente" in llamadas[1] and "solidez_argumental" in llamadas[1])
check("si la segunda está bien, se queda con ella y no hay aviso",
      "verificacion" not in datos
      and all("beneficio" not in x.get("racional", "") for p in datos["preguntas"] for x in p["criterios"]))
check("el consumo suma las tres llamadas", (gasto["entrada"], gasto["salida"]) == (300, 150), gasto)

datos, _ = corregir({"verificar_correccion": True}, malos={P1: ("solidez_argumental",)},
                    malos_en_revision={P1: ("solidez_argumental", "originalidad")})
check("si la segunda está peor, se queda con la primera y deja lo que falló",
      len(llamadas) == 3 and len(datos["verificacion"]) == 2
      and all(v.startswith("P1: en solidez_argumental") for v in datos["verificacion"]), datos.get("verificacion"))
leida = C.leer(json.dumps(datos, ensure_ascii=False), n_preguntas=2)
check("la lectura lo vuelve aviso: «Revisión automática: …»",
      len(leida["avisos"]) == 2 and leida["avisos"][0].startswith(C.AVISO_VERIFICACION) and leida["nota"], leida["avisos"])
check("el aviso no va al correo", "Revisión automática" not in C.armar_html(leida))

datos, gasto = corregir({"comentario_enfocado": True})
pedido = llamadas[-1]
check("el comentario es una llamada más, con las preguntas, la respuesta, la fortaleza y la mejora",
      len(llamadas) == 3 and pedido.startswith("Escribe el comentario") and RESPUESTA in pedido
      and '<fortaleza pregunta="1"' in pedido and '<mejora pregunta="2"' in pedido)
check("la mejora va sin el número de nivel", "<mejora" in pedido
      and "Corresponde al nivel" not in pedido.split("<mejora")[1])
check("el comentario queda en retroalimentacion y sale al final del correo",
      datos["retroalimentacion"] == COMENTARIO and "verificacion" not in datos
      and COMENTARIO in C.armar_html(C.leer(json.dumps(datos, ensure_ascii=False), n_preguntas=2)))

datos, _ = corregir({"comentario_enfocado": True}, comentarios=[COMENTARIO + " Tu nota es un 6.", COMENTARIO])
check("un comentario que habla de la nota se pide de nuevo, con el problema",
      len(llamadas) == 4 and "habla de la nota" in llamadas[3] and datos["retroalimentacion"] == COMENTARIO)
datos, _ = corregir({"comentario_enfocado": True}, comentarios=[COMENTARIO + " Tu nota es un 6."])
check("si sigue mal, queda el texto y el aviso para el docente",
      datos["retroalimentacion"].endswith("Tu nota es un 6.")
      and datos["verificacion"] == ["comentario: el comentario habla de la nota: no lo menciones"], datos.get("verificacion"))
datos, _ = corregir({"comentario_enfocado": True}, comentarios=[RuntimeError("se cayó")])
check("si el modelo falla, la corrección sale sin comentario y con el aviso",
      datos["retroalimentacion"] == "" and datos["verificacion"][0].startswith("no se pudo escribir el comentario")
      and len(datos["preguntas"]) == 2)

datos, _ = corregir({"verificar_correccion": True, "comentario_enfocado": True})
check("las dos juntas: K llamadas y una del comentario si todo está bien", len(llamadas) == 3)

sys.exit(resultado())
