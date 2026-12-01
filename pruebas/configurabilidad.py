"""
Las opciones del semestre (paquete 1 de configurabilidad), una por una: sin
su clave en configuracion.json todo queda como estaba, y con otro valor cambia
lo que dice. Las opciones son preguntas_por_test, limite_respuestas_tutoria,
tareas_atraso_tolerado, tareas_minimo_caracteres, correo_partes y los
criterios de las rúbricas (tests_semanales/criterios.json).

Al final, scripts/probar-opciones.mjs revisa que la página y el Worker lean y
validen lo mismo que el Python, con los datos que arma esta prueba.

Corre sobre una copia de la plantilla, sin red ni API: el modelo y el envío se
reemplazan.
"""

import contextlib
import csv
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, "pruebas")
from comun import check, correo_entrante, resultado, semestre_desechable, sin_red, titulo  # noqa: E402

# Credenciales de mentira para armar los correos: sin_red() los atrapa antes de salir.
os.environ.update({"CORREO_REMITENTE": "curso@ejemplo.cl", "CORREO_APP_PASSWORD": "x"})

RAIZ = Path(__file__).resolve().parent.parent
PROBAR = RAIZ / "web" / "scripts" / "probar-opciones.mjs"
ANA, BETO = "ana.opciones@ejemplo.cl", "beto.opciones@ejemplo.cl"


def salida_de(funcion, *args, **kwargs) -> str:
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        funcion(*args, **kwargs)
    return buffer.getvalue()


with semestre_desechable(base="_template", sid="_tmp_opciones") as (sid, tmp), sin_red():
    from modulos.semestre import configuracion

    ARCHIVO = tmp / "configuracion.json"
    PLANTILLA = ARCHIVO.read_text(encoding="utf-8")

    def con(**claves):
        """configuracion.json de la plantilla con esas claves (None la quita)."""
        datos = json.loads(PLANTILLA)
        for k, v in claves.items():
            if v is None:
                datos.pop(k, None)
            else:
                datos[k] = v
        ARCHIVO.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")

    # ------------------------------------------------------------ los valores por defecto
    titulo("0. sin las claves, los valores de siempre")
    POR_DEFECTO = {"preguntas_por_test": 3, "limite_respuestas_tutoria": 4, "tareas_atraso_tolerado": 5,
                   "tareas_minimo_caracteres": 8000}
    valores, problemas = configuracion.opciones_de(None)
    check("sin archivo: 3 preguntas, 4 respuestas, 5 minutos y 8000 caracteres",
          {k: valores[k] for k in POR_DEFECTO} == POR_DEFECTO and not problemas, valores)
    check("sin archivo: el correo con todas sus partes y los rótulos de siempre",
          all(p == {"mostrar": True, "rotulo": ""} for p in valores["correo_partes"].values())
          and set(valores["correo_partes"]) == set(configuracion.PARTES_CORREO))
    check("la plantilla no trae ninguna de las claves nuevas",
          not set(json.loads(PLANTILLA)) & (set(POR_DEFECTO) | {"correo_partes"}))
    check("con la plantilla, lo mismo",
          (configuracion.preguntas_por_test(), configuracion.limite_respuestas_tutoria(),
           configuracion.tareas_atraso_tolerado(), configuracion.tareas_minimo_caracteres()) == (3, 4, 5, 8000))
    con(preguntas_por_test="12", limite_respuestas_tutoria=True, tareas_atraso_tolerado=-1,
        tareas_minimo_caracteres=4000.0)
    _avisos = salida_de(lambda: print(configuracion.preguntas_por_test(), configuracion.limite_respuestas_tutoria(),
                                      configuracion.tareas_atraso_tolerado(), configuracion.tareas_minimo_caracteres()))
    check("lo que no se entiende rige como el de defecto, con aviso; un 4000.0 vale 4000",
          _avisos.strip().splitlines()[-1] == "3 4 5 4000" and _avisos.count("⚠") == 3, _avisos)
    con()

    # ------------------------------------------------------------ 3. preguntas por test
    titulo("1. preguntas por test (preguntas_por_test)")
    from modulos.tests import preguntas, rubrica

    cabecera = (["Instancia", "Tipo", "Numero", "Estado", "Envio", "Cierre", "Revision", "Tema", "Fecha de Entrega"]
                + [f"Control P{i}" for i in range(1, 5)] + [f"Control Pauta P{i}" for i in range(1, 5)]
                + [f"Tratamiento P{i}" for i in range(1, 4)] + [f"Tratamiento Pauta P{i}" for i in range(1, 4)])
    fila = (["1", "Control", "1", "confirmada", "", "", "", "Modelos de elección", ""]
            + [f"¿Pregunta {i} del control?" for i in range(1, 5)] + [f"Pauta de la pregunta {i}." for i in range(1, 5)]
            + [""] * 6)
    buffer = io.StringIO()
    csv.writer(buffer, lineterminator="\n").writerows([cabecera, fila])
    TEXTO_PREGUNTAS = buffer.getvalue()
    (tmp / "tests_semanales" / "data" / "preguntas.csv").write_text(TEXTO_PREGUNTAS, encoding="utf-8")

    archivo = preguntas.leer_archivo()
    info = preguntas.cargar_semana(1, avisos=[])
    check("sin la clave: se leen 3 preguntas, como hoy", archivo.n_preguntas == 3 and info.n_preguntas == 3,
          info.preguntas)
    check("y la P4 escrita se avisa: no se envía", any("tiene P4" in p and "no se envía" in p for p in archivo.problemas),
          archivo.problemas)
    sale_3 = rubrica.preguntas_de(1)
    check("las rúbricas: P1 a P3", sorted(sale_3) == ["P1", "P2", "P3"], sorted(sale_3))
    con(preguntas_por_test=4)
    archivo = preguntas.leer_archivo()
    info = preguntas.cargar_semana(1, avisos=[])
    check("con 4: se leen las 4, sin aviso", archivo.n_preguntas == 4 and info.n_preguntas == 4
          and not any("P4" in p for p in archivo.problemas), (info.preguntas, archivo.problemas))
    sale_4 = rubrica.preguntas_de(1)
    check("las rúbricas: P1 a P4", sorted(sale_4) == ["P1", "P2", "P3", "P4"], sorted(sale_4))
    con()

    # ------------------------------------------------------------ 4. límite de respuestas
    titulo("2. límite de respuestas por conversación (limite_respuestas_tutoria)")
    from modulos import datos
    from modulos.tests import tutoria

    for correo in (ANA, BETO):
        datos.log.registrar("evaluacion", datos.TESTS, "3", correo, sid, MessageId=f"<ev-3-{correo}>",
                            Nota="6,0", EvaluacionIA="<p>Bien.</p>")
        for n in (1, 2):
            datos.log.registrar("repregunta", datos.TESTS, "3", correo, sid, Ronda=n,
                                MessageId=f"<d{n}-{correo}>", Respuesta=f"Duda {n}")
            datos.log.registrar("tutoria", datos.TESTS, "3", correo, sid, Ronda=n, RespondeA=f"<d{n}-{correo}>",
                                MessageId=f"<t{n}-{correo}>", EvaluacionIA=f"<p>Respuesta {n}</p>")

    def correr(correos):
        marcados = []
        with patch("modulos.config.MODULOS", "tests"), \
             patch("modulos.tests.tutoria.buscar_no_leidos", return_value=correos), \
             patch("modulos.tests.tutoria.marcar_leidos", side_effect=marcados.extend), \
             patch("modulos.tests.tutoria._responder_test", return_value="<p>Te explico.</p>"):
            return salida_de(tutoria.main, None, dry_run=False), marcados

    tercera_ana = correo_entrante(ANA, 3, "Una tercera duda.", in_reply_to=f"<t2-{ANA}>", uid="801")
    salida, marcados = correr([tercera_ana])
    check("sin la clave: con 2 respuestas dadas, responde la tercera (el tope es 4, como hoy)",
          "ya lleva" not in salida and datos.log.ultima_ronda(ANA, datos.TESTS, "3") == 3
          and "Límite de respuestas" not in salida, salida)
    con(limite_respuestas_tutoria=2)
    tercera_beto = correo_entrante(BETO, 3, "Una tercera duda.", in_reply_to=f"<t2-{BETO}>", uid="802")
    salida, marcados = correr([tercera_beto])
    check("con 2: la tercera ya no se responde y queda para una persona",
          "ya recibió 2 respuestas" in salida and marcados == []
          and datos.log.ultima_ronda(BETO, datos.TESTS, "3") == 2, salida)
    check("y la corrida dice el límite del semestre", "Límite de respuestas por conversación: 2." in salida, salida)
    con()

    # ------------------------------------------------------------ 5. tolerancias de Tareas
    titulo("3. tolerancias de Tareas (tareas_atraso_tolerado, tareas_minimo_caracteres)")
    from modulos.tareas import enviar as enviar_tareas, limpieza_html

    ahora = datetime(2026, 12, 1, 10, 7, tzinfo=timezone.utc)
    inicio, aviso = enviar_tareas.inicio_del_plazo("2026-12-01T10:00:00Z", ahora)
    check("sin la clave: 7 minutos tarde es más que los 5 de siempre, el plazo corre desde ahora",
          inicio == ahora and "7 minutos" in aviso, (inicio, aviso))
    inicio, aviso = enviar_tareas.inicio_del_plazo("2026-12-01T10:04:00Z", ahora)
    check("sin la clave: 3 minutos tarde, desde la hora programada",
          inicio == datetime(2026, 12, 1, 10, 4, tzinfo=timezone.utc) and aviso == "", (inicio, aviso))
    con(tareas_atraso_tolerado=10)
    inicio, aviso = enviar_tareas.inicio_del_plazo("2026-12-01T10:00:00Z", ahora)
    check("con 10: 7 minutos tarde sigue contando desde la hora programada",
          inicio == datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc) and aviso == "", (inicio, aviso))
    con(tareas_atraso_tolerado=0)
    inicio, aviso = enviar_tareas.inicio_del_plazo("2026-12-01T10:06:30Z", ahora)
    check("con 0: cualquier atraso cuenta desde ahora", inicio == ahora and aviso, (inicio, aviso))
    con()

    secciones = {f"p{n}": "x" * 1500 for n in (1, 2, 3, 4)}
    casi_vacia = lambda motivos: [m for m in motivos if "casi vacía" in m]  # noqa: E731
    check("sin la clave: 6000 caracteres es casi vacía (bajo 8000), con el mensaje de siempre",
          casi_vacia(limpieza_html.revisar_entrega(secciones))
          == ["entrega casi vacía (6000 caracteres en las cuatro preguntas)"],
          limpieza_html.revisar_entrega(secciones))
    con(tareas_minimo_caracteres=5000)
    check("con 5000: la misma entrega ya no es casi vacía", not casi_vacia(limpieza_html.revisar_entrega(secciones)))
    con(tareas_minimo_caracteres=0)
    check("con 0: ni una entrega cortísima", not casi_vacia(limpieza_html.revisar_entrega({f"p{n}": "y" for n in (1, 2, 3, 4)})))
    check("y una sin ninguna pregunta recortada se sigue saltando",
          any("ninguna de las cuatro" in m for m in limpieza_html.revisar_entrega({})))
    con()

    # ------------------------------------------------------------ 2. partes del correo
    titulo("4. partes del correo de corrección (correo_partes)")
    from modulos.tests import correccion

    PAUTA = json.dumps({
        "preguntas": [{"rotulo": "P1", "respuesta": "Mi respuesta <uno>.", "puntaje": 3, "justificacion": "Bien."},
                      {"rotulo": "P2", "respuesta": "Otra.", "puntaje": 2, "justificacion": "Falta el porqué."}],
        "originalidad": "Media", "justificacion_originalidad": "Usa sus palabras.",
        "retroalimentacion": "Sigue así."}, ensure_ascii=False)
    RUBRICA = json.dumps({
        "metodo": "rubrica", "preguntas": [{"rotulo": "P1", "rubrica": "P1", "criterios": [
            {"id": "precision_conceptual", "nombre": "Precisión conceptual", "en_nota": True, "nivel": 4,
             "racional": "Correcta y completa."},
            {"id": "originalidad", "nombre": "Originalidad", "en_nota": False, "nivel": 3, "racional": "Propia."}]}],
        "justificacion_originalidad": "Elabora.", "retroalimentacion": "Bien."}, ensure_ascii=False)
    pauta, rub = correccion.leer(PAUTA), correccion.leer(RUBRICA)
    hoy_pauta, hoy_rub = correccion.armar_html(pauta), correccion.armar_html(rub)
    partes = configuracion.correo_partes()
    check("sin la clave: el bloque con pauta sale igual que hoy", correccion.armar_html(pauta, partes=partes) == hoy_pauta)
    check("sin la clave: el bloque con rúbrica sale igual que hoy", correccion.armar_html(rub, partes=partes) == hoy_rub)
    check("y trae todas las partes", all(r in hoy_pauta for r in ("EVALUACIÓN SEGÚN PAUTA", "RESPUESTA:",
                                                                      "PUNTAJE TOTAL:", "RETROALIMENTACIÓN:")))
    OTRAS = {"respuesta": {"mostrar": False}, "retroalimentacion": {"rotulo": "Comentarios del equipo"},
             "titulo": {"rotulo": "Tu corrección"}, "justificacion_originalidad": {"mostrar": False}}
    con(correo_partes=OTRAS)
    partes = configuracion.correo_partes()
    otro = correccion.armar_html(pauta, partes=partes)
    check("con otras: sin la respuesta ni la justificación de la originalidad, con los rótulos nuevos",
          "RESPUESTA:" not in otro and "Mi respuesta" not in otro and "JUSTIFICACIÓN ORIGINALIDAD" not in otro
          and "<b>Comentarios del equipo:</b>" in otro and "<strong>Tu corrección</strong>" in otro
          and "NOTA FINAL" in otro, otro)
    check("con otras, también con rúbrica", "<strong>Tu corrección</strong>" in correccion.armar_html(rub, partes=partes)
          and "Comentarios del equipo" in correccion.armar_html(rub, partes=partes))
    con(correo_partes={"retroalimentacion": {"rotulo": "<script>"}, "otra": {}})
    _avisos = salida_de(lambda: print(configuracion.correo_partes()["retroalimentacion"]))
    check("un rótulo con < > o una parte que no existe: rige lo de siempre, con aviso",
          "{'mostrar': True, 'rotulo': ''}" in _avisos and _avisos.count("⚠") == 2, _avisos)
    con()

    correos = []
    for nombre_c, texto in (("con pauta", PAUTA), ("con rúbrica", RUBRICA)):
        c = correccion.leer(texto)
        for muestra in ("nota", "puntajes", "nada"):
            for nombre_p, p in (("sin partes", None), ("con otras", OTRAS),
                                ("todo oculto", {k: {"mostrar": False} for k in configuracion.PARTES_CORREO})):
                correos.append({"nombre": f"{nombre_c}, {muestra}, {nombre_p}", "texto": texto, "muestra": muestra,
                                "partes": p, "html": correccion.armar_html(c, muestra, None, p)})

    # ------------------------------------------------------------ 1. criterios de las rúbricas
    titulo("5. criterios de las rúbricas (tests_semanales/criterios.json)")
    base = json.loads((rubrica.BASE / "criterios.json").read_text(encoding="utf-8"))
    check("sin criterios propios, el semestre usa los de la plataforma", rubrica.ruta_criterios() == rubrica.BASE / "criterios.json")
    ts = (RAIZ / "web" / "src" / "index.ts").read_text(encoding="utf-8")
    _editables = re.findall(r"^  /(\^.*\$)/,$", re.search(r"const EDITABLES = \[(.*?)\n\];", ts, re.S).group(1), re.M)
    _editable = lambda ruta: any(re.search(p.replace("\\/", "/"), ruta) for p in _editables)  # noqa: E731
    check("el sitio deja guardar tests_semanales/criterios.json, y nada parecido",
          _editable("tests_semanales/criterios.json") and not _editable("tests_semanales/criterios.json.bak")
          and not _editable("criterios.json") and not _editable("tests_semanales/prompts/criterios.json"))
    check("el sitio valida configuracion.json al guardarlo", "problemasOpciones(" in ts and "ARCHIVO_OPCIONES" in ts)

    def cambiado(**cambios):
        d = json.loads(json.dumps(base))
        for k, v in cambios.items():
            if v is None:
                d["criterios"][0].pop(k, None)
            else:
                d["criterios"][0][k] = v
        return d

    casos = [
        ("los de la plataforma", base),
        ("sin criterios", {"criterios": []}),
        ("sin lista", {"extension": "parrafo"}),
        ("extensión desconocida", {**base, "extension": "pagina"}),
        ("sin id", cambiado(id="  ")),
        ("id repetido", {**base, "criterios": base["criterios"] + base["criterios"][:1]}),
        ("descripción corta", cambiado(descripcion="Corta.")),
        ("sin descripción", cambiado(descripcion=None)),
        ("un nivel de menos", cambiado(niveles={k: "Un nivel con texto suficiente." for k in "1234"})),
        ("un nivel corto", cambiado(niveles={**base["criterios"][0]["niveles"], "3": "corto"})),
        ("condición corta", cambiado(condicion="Si aplica.")),
        ("condición vacía", cambiado(condicion="")),
        ("un criterio que no es objeto", {**base, "criterios": base["criterios"] + ["texto"]}),
        ("no es objeto", ["criterios"]),
    ]
    criterios_casos = [{"nombre": n, "datos": d, "problemas": rubrica.validar_criterios(d) if isinstance(d, dict)
                        else ["no hay criterios"]} for n, d in casos]
    check("validar_criterios acepta los de la plataforma y rechaza lo demás",
          not criterios_casos[0]["problemas"] and all(c["problemas"] for c in criterios_casos[1:]),
          [c["problemas"] for c in criterios_casos])
    con_ext = lambda d: {**d, "extension": d.get("extension", "parrafo")}  # noqa: E731
    huellas = [{"nombre": n, "datos": con_ext(d), "huella": rubrica.huella_criterios(con_ext(d))} for n, d in (
        ("de la plataforma", base), ("con otro nombre", cambiado(nombre="Otro nombre")),
        ("con otra descripción", cambiado(descripcion=base["criterios"][0]["descripcion"] + " Y algo más.")),
        ("con otro largo", {**base, "extension": "parrafos"}))]
    check("cambiar el nombre no cambia la huella; la descripción y el largo, sí",
          huellas[0]["huella"] == huellas[1]["huella"] != huellas[2]["huella"] != huellas[3]["huella"])

    opciones_casos = []
    for nombre_o, d in (
            ("sin archivo", None), ("la plantilla", json.loads(PLANTILLA)),
            ("con valores válidos", {"preguntas_por_test": 5, "limite_respuestas_tutoria": "6", "tareas_atraso_tolerado": 0,
                                     "tareas_minimo_caracteres": 100000.0}),
            ("fuera de rango", {"preguntas_por_test": 10, "limite_respuestas_tutoria": 0, "tareas_atraso_tolerado": 61,
                                "tareas_minimo_caracteres": 100001}),
            ("con tipos raros", {"preguntas_por_test": True, "limite_respuestas_tutoria": "cuatro",
                                 "tareas_atraso_tolerado": 2.5, "tareas_minimo_caracteres": [8000]}),
            ("con null", {"preguntas_por_test": None, "correo_partes": None}),
            ("con partes", {"correo_partes": OTRAS}),
            ("con partes raras", {"correo_partes": {"titulo": {"mostrar": "no", "rotulo": "a" * 61},
                                                    "respuesta": "oculta", "firma": {}}}),
            ("con partes que no son objeto", {"correo_partes": ["titulo"]}),
            ("con rótulo con salto", {"correo_partes": {"titulo": {"rotulo": "Tu\ncorrección"}}}),
    ):
        v, p = configuracion.opciones_de(d)
        opciones_casos.append({"nombre": nombre_o, "datos": d, "valores": v, "problemas": p})

    esperado = {
        "opciones": opciones_casos,
        "por_defecto": configuracion.opciones_de(None)[0],
        "plantilla": PLANTILLA,
        "correos": correos,
        "preguntas": {"texto": TEXTO_PREGUNTAS, "casos": [
            {"n": 3, "instancia": 1, "sale": sale_3, "cuantas": 3},
            {"n": 4, "instancia": 1, "sale": sale_4, "cuantas": 4}]},
        "criterios": criterios_casos,
        "huellas_criterios": huellas,
        "criterios_base": base,
    }

    titulo("6. la página y el Worker leen lo mismo (scripts/probar-opciones.mjs)")
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "esperado.json").write_text(json.dumps(esperado, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run(["node", str(PROBAR), str(Path(t) / "esperado.json"), str(Path(t) / "salida.json")],
                           capture_output=True, text=True, encoding="utf-8")
        desde_js = json.loads((Path(t) / "salida.json").read_text(encoding="utf-8")) \
            if (Path(t) / "salida.json").exists() else None
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("\t")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-opciones.mjs corre", False, r.stderr[-600:])
    elif r.returncode and r.stderr.strip():
        check("probar-opciones.mjs termina sin errores", False, r.stderr[-600:])

    titulo("7. lo que guarda el editor de criterios lo usa rubrica.py")
    if desde_js:
        propios = tmp / "tests_semanales" / "criterios.json"
        propios.write_text(json.dumps(desde_js["criterios_editados"], ensure_ascii=False, indent=2), encoding="utf-8")
        leidos = rubrica.leer_criterios()
        check("con criterios propios, el semestre usa los suyos", rubrica.ruta_criterios() == propios)
        check("rubrica.py los acepta, con el criterio nuevo y los ids de antes",
              [c["id"] for c in leidos["criterios"]]
              == [base["criterios"][0]["id"]] + [c["id"] for c in base["criterios"][2:]] + ["uso_de_evidencia"],
              [c["id"] for c in leidos["criterios"]])
        check("la huella cambia (las rúbricas de antes quedan desactualizadas)",
              rubrica.huella_criterios(leidos) != rubrica.huella_criterios(con_ext(base)))
        check("en_nota y las demás claves quedan como estaban",
              leidos["criterios"][-2].get("en_nota") is base["criterios"][-1].get("en_nota")
              and leidos.get("_nota") == base.get("_nota"))
    else:
        check("probar-opciones.mjs deja los criterios editados", False, r.stderr[-300:])

sys.exit(resultado())
