"""
La corrección real con rúbrica: evaluar con `"correccion": "rubrica"` en
configuracion.json (modulos/tests/corregir_rubrica.py).

Una instancia con sus rúbricas aprobadas se corrige con ellas y entra al mismo
circuito que una con la pauta: log, correo según correo_muestra, notas.csv,
revisión y feedback, sábana. Una con una rúbrica sin aprobar no se corrige: no
hay respaldo con la pauta. El modelo es falso y no sale ningún correo.
Alumnos, preguntas y rúbricas inventados sobre la plantilla (el repo es público).
"""

import contextlib
import csv
import io
import json
import re
import sys
from fractions import Fraction
from unittest.mock import patch

sys.path.insert(0, ".")
sys.path.insert(0, "pruebas")
from comun import (CIERRE_ABIERTO, check, puntajes_ia, resultado, respuestas_falsas,  # noqa: E402
                   semestre_desechable, sin_red, titulo)

CABECERA = ("Instancia,Tipo,Numero,Estado,Envio,Cierre,Revision,Tema,Fecha de Entrega,"
            "Control P1,Control P2,Control P3,Control Pauta P1,Control Pauta P2,Control Pauta P3,"
            "Tratamiento P1,Tratamiento P2,Tratamiento P3,Tratamiento Pauta P1,Tratamiento Pauta P2,Tratamiento Pauta P3")
OPORTUNIDAD = "¿Qué es el costo de oportunidad?"
HUNDIDO = "Da un ejemplo de costo hundido y explica por qué no cambia la decisión."
INSTANCIAS = {
    # Sin tratamiento: los dos grupos reciben P1 y P2.
    1: {"Control P1": OPORTUNIDAD, "Control Pauta P1": "Lo que se deja de ganar por la mejor alternativa.",
        "Control P2": HUNDIDO, "Control Pauta P2": "Un gasto que no se recupera; no cambia lo que conviene hacer."},
    2: {"Control P1": "¿Qué mueve la curva de demanda?", "Control Pauta P1": "Ingreso, gustos, precios relacionados."},
    3: {"Control P1": "¿Qué es un bien público?", "Control Pauta P1": "No rival y no excluible."},
}
ALUMNOS = [("Ana Prueba", "control"), ("Beto Ensayo", "tratamiento"), ("Caro Ejemplo", "control"),
           ("Dani Muestra", "control"), ("Eli Modelo", "control"), ("Fran Caso", "control")]
CORREOS = {n.split()[0].lower(): f"{n.lower().replace(' ', '.')}@correo.test" for n, _ in ALUMNOS}
# Los niveles que pone el modelo falso, por pregunta. En P1 no aplica la
# aplicación a casos (la pregunta no pide uno) y la originalidad no va a la
# nota: P1 vale 3 (4 y 4), P2 4/3 (2, 3 y 2), logro 13/18 y nota 6,2.
NIVELES = {OPORTUNIDAD: {"precision_conceptual": 4, "solidez_argumental": 4, "originalidad": 3},
           HUNDIDO: {"precision_conceptual": 2, "aplicacion_ejemplos": 3, "solidez_argumental": 2, "originalidad": 3}}


def _escribir_preguntas(tmp, cambios=None):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CABECERA.split(","), lineterminator="\n")
    w.writeheader()
    for i, columnas in INSTANCIAS.items():
        w.writerow({"Instancia": str(i), "Tipo": "Control", "Numero": str(i), "Estado": "confirmada",
                    "Envio": "2026-11-23T10:15:00-03:00", "Cierre": CIERRE_ABIERTO, "Tema": "Costos",
                    **columnas, **((cambios or {}).get(i) or {})})
    (tmp / "tests_semanales" / "data" / "preguntas.csv").write_text(buf.getvalue(), encoding="utf-8")


def _silencio(funcion, *a, **k) -> str:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        funcion(*a, **k)
    return buf.getvalue()


with semestre_desechable(base="_template", sid="_tmp_corregir_rubrica") as (sid, tmp), sin_red():
    (tmp / "alumnos.csv").write_text("Nombre,Correo,Grupo\n" + "".join(
        f"{n},{CORREOS[n.split()[0].lower()]},{g}\n" for n, g in ALUMNOS), encoding="utf-8")
    _escribir_preguntas(tmp)

    from modulos import datos, ia
    from modulos.tests import correccion as C
    from modulos.tests import corregir_rubrica as CR
    from modulos.tests import decisiones as D
    from modulos.tests import evaluar, feedback
    from modulos.tests import rubrica as R

    llamadas = []

    def completar_falso(system, user, **k):
        """El modelo: genera rúbricas, o pone los niveles de NIVELES (a Eli, un 9 que no vale)."""
        pregunta = re.search(r"<pregunta>\n(.*?)\n</pregunta>", user, re.S).group(1)
        if "<respuesta_del_estudiante>" not in user:
            criterios = [{"id": c["id"], "niveles": {str(n): f"Descripción del nivel {n} en {c['id']} para esta pregunta."
                                                     for n in range(1, 6)}}
                         for c in R.leer_criterios()["criterios"]]
            if pregunta == OPORTUNIDAD:
                criterios[1] = {"id": "aplicacion_ejemplos", "aplica": False,
                                "motivo": "La pregunta pide una definición, no un caso."}
            texto = {"referentes": {"nucleo": "La mejor alternativa a la que se renuncia.",
                                    "elementos_requeridos": ["alternativa"],
                                    "respuesta_canonica": "Es el valor de la mejor alternativa a la que se renuncia.",
                                    "respuesta_modal_ia": "Define, da tres ejemplos genéricos y concluye."},
                     "criterios": criterios}
        else:
            correo = re.search(r"Respuesta de (\S+) con", user).group(1)
            ids = re.findall(r'<criterio id="([^"]+)"', user)
            llamadas.append((correo, pregunta, ids))
            texto = {"criterios": [{"id": i, "nivel": 9 if correo == CORREOS["eli"] else NIVELES[pregunta][i],
                                    "racional": f"«cita de {correo}» Corresponde al nivel {NIVELES[pregunta][i]} "
                                                "porque la respuesta lo muestra."} for i in ids]}
        return ia.Respuesta(texto=json.dumps(texto, ensure_ascii=False),
                            meta={"modelo": "modelo-falso", "prompt_tokens": 100, "completion_tokens": 50})

    def configurar(revision="auto", muestra=C.NOTA, correccion="rubrica"):
        (tmp / "configuracion.json").write_text(json.dumps(
            {"revision": revision, "correo_muestra": muestra, **({"correccion": correccion} if correccion else {})}),
            encoding="utf-8")

    def eventos(evento, quien, item=1):
        return [e for e in datos.log.leer(sid, flujo=datos.TESTS, item=str(item), evento=evento)
                if e["Correo"] == CORREOS[quien]]

    def nota_de(quien, item=1):
        return datos.notas.estado(CORREOS[quien], datos.TESTS, str(item), sid) or {}

    cuerpos: dict[str, str] = {}

    def _enviar(correo, asunto, cuerpo, **k):
        cuerpos[correo] = cuerpo
        return f"<fb-{len(cuerpos)}@correo.test>"

    devuelto: list = []
    leidos: list = []

    def correr(item, quienes, dry_run=False, pauta=None):
        """evaluar.main con las respuestas de `quienes`; la pauta la «corrige» con `pauta`.
        Devuelve (salida, llamadas a la pauta). En `devuelto` quedan lo que devolvió
        main y las veces que se leyó el buzón; en `leidos`, lo que se marcó leído."""
        cuerpos.clear()
        llamadas.clear()
        leidos.clear()
        lista = [CORREOS[q] for q in quienes]
        desde = list(CORREOS.values()).index(lista[0])
        with patch("modulos.tests.evaluar.buscar_respuestas_semana",
                   return_value=respuestas_falsas(list(CORREOS.values()), item, desde=desde, cantidad=len(lista),
                                                  message_ids=True)) as buzon, \
             patch("modulos.tests.evaluar.evaluar_respuesta", return_value=pauta or puntajes_ia(3, 2)) as con_pauta, \
             patch("modulos.tests.feedback.enviar_correo", side_effect=_enviar), \
             patch("modulos.mail.marcar_leidos", side_effect=lambda uids: leidos.extend(uids)):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                devuelto[:] = [evaluar.main(item, dry_run=dry_run)]
            salida = buf.getvalue()
        devuelto.append(buzon.call_count)
        return salida, con_pauta.call_count

    with patch.object(ia, "completar", completar_falso):
        # Las rúbricas: las de 1 aprobadas; la de 2, propuesta; la 3 sin rúbrica.
        _silencio(R.generar, 1)
        _silencio(R.generar, 2)
        ruta = R.ruta_rubricas(1)
        guardadas = json.loads(ruta.read_text(encoding="utf-8"))
        for g in guardadas["rubricas"].values():
            g["estado"] = "aprobada"
        ruta.write_text(json.dumps(guardadas, ensure_ascii=False), encoding="utf-8")
        usados = tmp / "tests_semanales" / "prompts_usados"
        antes = sorted(p.name for p in usados.glob("*")) if usados.exists() else []

        titulo("1. el plan: con rúbrica solo si todas están aprobadas y al día")
        configurar()
        plan = CR.preparar(1, prueba=True)
        check("la instancia 1 se corrige con rúbrica, y lo dice",
              plan.con_rubrica and plan.avisos == ["Se corrige con rúbrica: P1, P2."] and plan.detalle == ["metodo=rubrica"],
              plan.avisos)
        plan = CR.preparar(2, prueba=True)
        check("la 2 tiene la rúbrica propuesta: queda frenada, sin pauta de respaldo, y dice qué falta",
              plan.bloqueada and not plan.con_rubrica and plan.metodo == "rubrica" and plan.avisos[0] == CR.BLOQUEADA
              and "   · P1: la rúbrica está propuesta, sin aprobar" in plan.avisos
              and plan.faltas == ["P1: la rúbrica está propuesta, sin aprobar"], plan.avisos)
        check("y dice dónde aprobarlas", "Configuración › Tests › Rúbricas" in plan.avisos[-1], plan.avisos)
        check("la 3 no tiene rúbrica", CR.faltantes(3, R.leer_criterios()) == ["P1: no tiene rúbrica"],
              CR.faltantes(3, R.leer_criterios()))
        configurar(correccion=None)
        plan = CR.preparar(1)
        check("sin la clave correccion, con la pauta y sin nada nuevo en el Detalle",
              (plan.con_rubrica, plan.bloqueada, plan.detalle, plan.avisos) == (False, False, [], []))
        configurar(correccion="rubricas")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            plan = CR.preparar(1)
        check("un valor que no se entiende: con la pauta, y lo avisa",
              not plan.con_rubrica and "no se entiende" in buf.getvalue(), buf.getvalue())

        titulo("2. la simulación dice con qué corregiría y no guarda nada")
        configurar()
        salida, con_pauta = correr(1, ["fran"], dry_run=True)
        despues = sorted(p.name for p in usados.glob("*")) if usados.exists() else []
        check("dice «Se corrige con rúbrica»", "Se corrige con rúbrica: P1, P2." in salida, salida[-500:])
        check("no llama al modelo, no manda ni registra nada",
              (llamadas, con_pauta, cuerpos, eventos("correccion", "fran")) == ([], 0, {}, []))
        check("y no guarda versiones de las rúbricas", despues == antes, set(despues) - set(antes))

        titulo("3. con rúbrica, de punta a punta (automático, con nota)")
        salida, con_pauta = correr(1, ["ana"])
        corr = (eventos("correccion", "ana") or [{}])[-1]
        ev = (eventos("evaluacion", "ana") or [{}])[-1]
        nota = nota_de("ana")
        cuerpo = cuerpos.get(CORREOS["ana"], "")
        check("no se usa la pauta; una llamada por pregunta", con_pauta == 0 and len(llamadas) == 2, llamadas)
        check("en P1 no se pide el criterio que no aplica",
              [ids for _, _, ids in llamadas] == [["precision_conceptual", "solidez_argumental", "originalidad"],
                                                  ["precision_conceptual", "aplicacion_ejemplos", "solidez_argumental",
                                                   "originalidad"]], [ids for _, _, ids in llamadas])
        check("la corrección queda en el log con el método, puntajes, logro, nota y originalidad",
              (corr.get("Detalle"), corr.get("Puntajes"), corr.get("Logro"), corr.get("Nota"), corr.get("Originalidad"))
              == ("modo=auto; metodo=rubrica", "3;4/3", "0.7222", "6,2", "Media"), corr)
        check("con los tokens de las dos llamadas y el modelo",
              (corr.get("TokensEntrada"), corr.get("TokensSalida"), corr.get("Modelo")) == ("200", "100", "modelo-falso"),
              {k: corr.get(k) for k in ("TokensEntrada", "TokensSalida", "Modelo")})
        check("Versiones anota el prompt, las rúbricas y los criterios",
              all(f"{x}@" in corr.get("Versiones", "") for x in ("evaluar_rubrica.md", "rubrica_1.json", "criterios.json")),
              corr.get("Versiones"))
        guardada = C.leer(corr.get("EvaluacionIA", ""))
        p1 = {x["id"]: x for x in guardada["preguntas"][0]["criterios"]} if guardada["preguntas"] else {}
        check("EvaluacionIA guarda los niveles y racionales de cada criterio (para auditar)",
              guardada.get("metodo") == C.RUBRICA and p1.get("precision_conceptual", {}).get("nivel") == 4
              and "Corresponde al nivel 4" in p1.get("precision_conceptual", {}).get("racional", ""), guardada)
        check("el criterio que no aplica queda marcado y no cuenta: P1 vale 3",
              p1.get("aplicacion_ejemplos", {}).get("aplica") is False and guardada["preguntas"][0]["puntaje"] == "3",
              p1.get("aplicacion_ejemplos"))
        check("el correo: cada criterio con nivel y racional, y la NOTA FINAL",
              "EVALUACIÓN SEGÚN RÚBRICA" in cuerpo and "<b>Precisión conceptual</b> · nivel 4 de 5" in cuerpo
              and "<b>NOTA FINAL:</b> 6,2" in cuerpo and "<b>ORIGINALIDAD:</b> Media" in cuerpo, cuerpo[-1500:])
        check("el criterio que no aplica sale solo en P2",
              cuerpo.count("<b>Aplicación a casos y ejemplificación</b>") == 1, cuerpo)
        check("reconstruir lee del correo la nota y la originalidad",
              C.extraer_nota_y_originalidad(cuerpo) == ("6,2", "Media"), C.extraer_nota_y_originalidad(cuerpo))
        check("notas.csv: nota, logro y originalidad",
              (nota.get("Nota"), nota.get("Logro"), nota.get("Originalidad")) == ("6,2", "0.7222", "Media"), nota)
        check("la evaluacion: lo que salió, con puntajes y la escala",
              (ev.get("Puntajes"), ev.get("Logro"), ev.get("Detalle")) == ("3;4/3", "0.7222", "auto")
              and ev.get("Versiones", "").endswith("escala=4-7/1") and ev.get("EvaluacionIA") in cuerpo, ev)
        check("los puntajes exactos dan el mismo logro al recalcular la escala",
              C.logro_exacto(ev.get("Puntajes")) == Fraction(13, 18))
        historial = datos.log.conversacion(CORREOS["ana"], datos.TESTS, "1")
        para_tutoria = next((h.get("EvaluacionIA", "") for h in reversed(historial) if h.get("Evento") == "evaluacion"), "")
        check("la tutoría recibe la corrección con rúbrica que se mandó", "EVALUACIÓN SEGÚN RÚBRICA" in para_tutoria)
        check("las versiones quedan guardadas para auditar",
              any(n.startswith("rubrica_1@") for n in (p.name for p in usados.glob("*"))))

        titulo("4. lo que ve el alumno según correo_muestra")
        configurar(muestra=C.PUNTAJES)
        correr(1, ["beto"])
        cuerpo = cuerpos.get(CORREOS["beto"], "")
        check("puntajes (Beto, de tratamiento, con las mismas rúbricas): niveles sin NOTA FINAL",
              "nivel 4 de 5" in cuerpo and "NOTA FINAL" not in cuerpo, cuerpo[-800:])
        check("la nota queda registrada igual", nota_de("beto").get("Nota") == "6,2", nota_de("beto"))
        configurar(muestra=C.NADA)
        correr(1, ["caro"])
        cuerpo = cuerpos.get(CORREOS["caro"], "")
        check("nada: ni niveles ni nota, con el racional",
              "nivel 4 de 5" not in cuerpo and "NOTA FINAL" not in cuerpo and "«cita de" in cuerpo, cuerpo[-800:])
        check("nada: el racional tampoco dice el nivel",
              "Corresponde al nivel" not in cuerpo and "Para el nivel" not in cuerpo, cuerpo[-800:])
        check("sin_niveles saca el número y deja la explicación",
              C.sin_niveles("«x» Corresponde al nivel 3 porque define bien. Para el nivel 4 faltaría un ejemplo.")
              == "«x» Define bien. Para mejorar, faltaría un ejemplo."
              and C.sin_niveles("«x». Corresponde al nivel 5.") == "«x».",
              C.sin_niveles("«x» Corresponde al nivel 3 porque define bien. Para el nivel 4 faltaría un ejemplo."))
        check("y la nota también se registra", nota_de("caro").get("Nota") == "6,2", nota_de("caro"))

        titulo("5. revisar: el docente sube un nivel y la nota se recalcula al enviar")
        configurar(revision="revisar")
        correr(1, ["dani"])
        corr = (eventos("correccion", "dani") or [{}])[-1]
        check("queda por revisar, sin correo", not cuerpos and datos.notas.esta_por_revisar(nota_de("dani"))
              and corr.get("Detalle") == "modo=revisar; metodo=rubrica", (cuerpos, corr.get("Detalle")))
        decision = {"estado": "enviar", "base": corr.get("Timestamp"), "niveles": [{}, {"precision_conceptual": 4}],
                    "racionales": [{}, {"precision_conceptual": "«cita» Corresponde al nivel 4 porque define bien."}],
                    "por": "profe@correo.test", "cuando": "2026-11-30T12:00:00-03:00"}
        D.ruta(1).parent.mkdir(parents=True, exist_ok=True)
        D.ruta(1).write_text(json.dumps({CORREOS["dani"]: decision}), encoding="utf-8")
        cuerpos.clear()
        with patch("modulos.tests.feedback.enviar_correo", side_effect=_enviar):
            _silencio(feedback.main, 1)
        cuerpo = cuerpos.get(CORREOS["dani"], "")
        ev = (eventos("evaluacion", "dani") or [{}])[-1]
        nota = nota_de("dani")
        check("sale con la nota recalculada (P2 pasa a 2: 6,5) y el racional nuevo",
              "<b>NOTA FINAL:</b> 6,5" in cuerpo and "porque define bien" in cuerpo, cuerpo[-1200:])
        check("notas.csv queda igual que lo que salió",
              (nota.get("Nota"), nota.get("Logro"), ev.get("Nota"), ev.get("Puntajes")) == ("6,5", "0.8333", "6,5", "3;2"),
              (nota, ev.get("Puntajes")))
        check("el Detalle dice quién y qué cambió (niveles antes y después)",
              ev.get("Detalle") == "revisado por profe@correo.test; niveles P1 4/–/4/3 · P2 2/3/2/3 → "
              "P1 4/–/4/3 · P2 4/3/2/3; racionales", ev.get("Detalle"))
        check("la revisión (decisiones.juntar) da la misma nota que notas.csv",
              D.juntar(corr, decision)["nota"] == nota.get("Nota"))

        titulo("6. si la rúbrica no da una evaluación válida, la respuesta queda para la próxima corrida")
        configurar()
        salida, con_pauta = correr(1, ["eli", "fran"])
        check("dos intentos con la rúbrica y nunca la pauta",
              len([x for x in llamadas if x[0] == CORREOS["eli"]]) == 2 and con_pauta == 0, (llamadas, con_pauta))
        check("no queda nada registrado de Eli: ni corrección ni respuesta, ni por revisar",
              (eventos("correccion", "eli"), eventos("respuesta", "eli")) == ([], [])
              and not datos.notas.esta_por_revisar(nota_de("eli")), nota_de("eli"))
        check("su correo no se marca leído; el de Fran sí, y a Fran le llega su corrección",
              len(leidos) == 1 and CORREOS["eli"] not in cuerpos and CORREOS["fran"] in cuerpos,
              (leidos, list(cuerpos)))
        check("la salida lo dice como un error del modelo", "✗ Eli Modelo:" in salida and "Fallidos: 1" in salida,
              salida[-600:])

        titulo("7. una instancia con una rúbrica sin aprobar no se corrige")
        salida, con_pauta = correr(2, ["fran"], pauta=puntajes_ia(3))
        check("dice qué falta y dónde aprobarlo", CR.BLOQUEADA in salida
              and "· P1: la rúbrica está propuesta, sin aprobar" in salida
              and "Configuración › Tests › Rúbricas" in salida, salida[:800])
        check("no corrige con nada, no lee el buzón ni manda correos, y devuelve 1",
              con_pauta == 0 and not llamadas and not cuerpos and not leidos and devuelto == [1, 0]
              and eventos("correccion", "fran", 2) == [], (con_pauta, llamadas, devuelto))
        salida, con_pauta = correr(2, ["fran"], dry_run=True)
        check("la simulación también se frena", devuelto == [1, 0] and CR.BLOQUEADA in salida, devuelto)
        configurar(correccion="pauta")
        salida, con_pauta = correr(3, ["fran"], pauta=puntajes_ia(3))
        check("con pauta, la 3 (sin rúbrica) se corrige como siempre y sin método en el Detalle",
              con_pauta == 1 and not llamadas and "EVALUACIÓN SEGÚN PAUTA" in cuerpos.get(CORREOS["fran"], "")
              and (eventos("correccion", "fran", 3) or [{}])[-1].get("Detalle") == "modo=auto",
              (eventos("correccion", "fran", 3) or [{}])[-1].get("Detalle"))

        titulo("8. la sábana dice con qué se corrigió")
        from modulos import sabana
        filas = {(f["Correo"], str(f["Item"])): f for f in sabana.construir(sid)}
        ana, dani, fran = (filas.get((CORREOS[q], i), {}) for q, i in (("ana", "1"), ("dani", "1"), ("fran", "3")))
        check("con rúbrica: el método y los niveles del modelo",
              (ana.get("MetodoCorreccion"), ana.get("NivelesRubrica")) == ("rubrica", "P1 4/–/4/3 · P2 2/3/2/3"),
              {k: ana.get(k) for k in ("MetodoCorreccion", "NivelesRubrica")})
        check("la revisada: editada, con la nota que salió",
              (dani.get("Editada"), dani.get("NotaEnviada"), dani.get("NotaDelModelo")) == ("sí", "6,5", "6,2"),
              {k: dani.get(k) for k in ("Editada", "NotaEnviada", "NotaDelModelo")})
        check("con la pauta: «pauta» y sin niveles",
              (fran.get("MetodoCorreccion"), fran.get("NivelesRubrica")) == ("pauta", ""),
              {k: fran.get(k) for k in ("MetodoCorreccion", "NivelesRubrica")})

        titulo("9. una rúbrica editada vale; una desactualizada no")
        configurar()
        guardadas = json.loads(ruta.read_text(encoding="utf-8"))
        guardadas["rubricas"]["P1"]["estado"] = "editada"
        ruta.write_text(json.dumps(guardadas, ensure_ascii=False), encoding="utf-8")
        check("editada cuenta como aprobada", CR.preparar(1, prueba=True).con_rubrica)
        _escribir_preguntas(tmp, {1: {"Control Pauta P2": "Otra pauta."}})
        check("si cambia la pauta, la rúbrica queda desactualizada y la instancia, frenada",
              CR.faltantes(1, R.leer_criterios()) == ["P2: la rúbrica está desactualizada (cambió la pauta)"]
              and CR.preparar(1, prueba=True).bloqueada, CR.faltantes(1, R.leer_criterios()))

sys.exit(resultado())
