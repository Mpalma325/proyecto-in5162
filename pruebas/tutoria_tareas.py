"""
La tutoría responde también las dudas sobre el feedback de Tareas, sin red ni API.

Corre sobre una copia de 2026-2, que no trae tareas/prompts/tutoria.md y usa el
de la plantilla. Se siembra un feedback_T9.csv con alumnos inventados y se
registra la revisión que recibieron, con su Message-ID, como la deja
corregir.mandar_feedback. Las reglas son las de Tests: la nota no se toca,
cuatro vueltas por alumno y tarea, y en el log `repregunta` y `tutoria`.
"""

import contextlib
import csv
import io
import sys
from unittest.mock import patch

sys.path.insert(0, "pruebas")
from comun import check, correo_entrante, enviados, mensajes, resultado, semestre_desechable, sin_red, titulo

CAMPOS = ["tarea", "grupo_archivo", "alumno_nombre", "alumno_correo", "pregunta_tarea", "pregunta",
          "pauta", "motivo_sin_pregunta", "message_id", "plazo", "nota", "comentario"]
ANA, BETO, CARO = "ana.tutoria@ejemplo.cl", "beto.tutoria@ejemplo.cl", "caro.tutoria@ejemplo.cl"
PREGUNTA = "¿Por qué usaron un join y no un merge en la parte 2?"
PAUTA = "Debe explicar que el join une por el índice."
LARGA = "Usamos join porque " + "x" * 5000
COMENTARIO = "Bien la idea; faltó decir que une por el índice."


def sembrar(tmp):
    salidas = tmp / "tareas" / "data" / "salidas"
    salidas.mkdir(parents=True, exist_ok=True)
    with (salidas / "feedback_T9.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        for nombre, correo in (("Ana Pérez", ANA), ("Beto Soto", BETO)):
            w.writerow({**{k: "" for k in CAMPOS}, "tarea": "T9", "grupo_archivo": "g1.html",
                        "alumno_nombre": nombre, "alumno_correo": correo, "pregunta_tarea": "P2",
                        "pregunta": PREGUNTA, "pauta": PAUTA, "nota": "0.2", "comentario": COMENTARIO})


def salida_de(funcion, *args, **kwargs) -> str:
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        funcion(*args, **kwargs)
    return buffer.getvalue()


with semestre_desechable(sid="_tmp_tutoria_tareas") as (sid, tmp), sin_red():
    sembrar(tmp)
    from modulos import config as config_general
    from modulos import datos
    from modulos import semestre as _semestre
    from modulos.ia.cliente import Respuesta
    from modulos.tareas import config as config_tareas
    from modulos.tareas import ia_prompts as ia_tareas
    from modulos.tests import tutoria

    titulo("1. qué módulos están encendidos (gemela de leerModulos)")
    for valor, esperado in (("", True), ("tests", False), ("tests,tareas", True), (" tareas , analisis", True),
                            ("seguimiento", False)):
        with patch("modulos.config.MODULOS", valor):
            check(f"MODULOS «{valor}»: Tareas {'encendido' if esperado else 'apagado'}",
                  config_general.modulo_encendido("tareas") is esperado)

    titulo("2. un semestre sin el prompt usa el de la plantilla, con los datos del curso")
    propio = tmp / "tareas" / "prompts" / "tutoria.md"
    check("2026-2 no lo tiene", not propio.exists())
    texto = ia_tareas.prompt_tutoria()
    check("sin marcas por llenar", "«CURSO»" not in texto and "«NOMBRE_CURSO»" not in texto, texto[:200])
    check("con el curso", config_general.CURSO in texto, config_general.CURSO)
    check("y la regla de la nota", "LA NOTA NO SE MODIFICA" in texto)
    check("recortar deja un texto corto igual", ia_tareas.recortar("hola") == "hola")
    check("y uno largo lo corta y lo dice",
          ia_tareas.recortar("x" * 50, 10) == "xxxxxxxxxx\n[recortada: van 10 de 50 caracteres]")

    # La revisión que recibió cada uno, como la deja corregir.mandar_feedback.
    for correo in (ANA, BETO, CARO):
        datos.log.registrar("respuesta", datos.TAREAS, "T9", correo, sid, Respuesta=LARGA)
        datos.log.registrar("evaluacion", datos.TAREAS, "T9", correo, sid, MessageId=f"<fb-T9-{correo}>",
                            Nota="0.2", EvaluacionIA=COMENTARIO)
        datos.notas.registrar_nota(correo, datos.TAREAS, "T9", "0.2", semestre_id=sid)
    evaluaciones = len(datos.log.leer(sid, evento="evaluacion"))

    llamadas = []

    def modelo(texto="```html\n<p>Hola Ana, el join une por el índice.</p>\n```"):
        def completar(system, user, **k):
            llamadas.append((system, user, k))
            return Respuesta(texto, {"modelo": "modelo-falso", "prompt_tokens": 10, "completion_tokens": 5})
        return patch.object(ia_tareas.ia, "completar", side_effect=completar)

    def correr(correos, semana=None, dry_run=False, modulos=""):
        marcados = []
        with patch("modulos.config.MODULOS", modulos), \
             patch("modulos.tests.tutoria.buscar_no_leidos", return_value=correos), \
             patch("modulos.tests.tutoria.marcar_leidos", side_effect=marcados.extend):
            salida = salida_de(tutoria.main, semana, dry_run=dry_run)
        return salida, marcados

    duda = correo_entrante(ANA, "T9", "¿Por qué me faltó? Pensé que join y merge eran lo mismo.",
                           in_reply_to=f"<fb-T9-{ANA}>", uid="801")

    titulo("3. en prueba dice qué respondería y no escribe nada")
    log_antes = len(datos.log.leer(sid))
    enviados.clear()
    with modelo():
        salida, marcados = correr([duda], dry_run=True)
    check("la cuenta la duda de Tareas", "Dudas sobre el feedback de Tareas: 1" in salida, salida)
    check("dice a quién y en qué vuelta, con el nombre del feedback",
          "→ Ana Pérez (T9, ronda 1): respondería" in salida, salida)
    check("resumen por separado", "Tests: 0 por responder" in salida and "Tareas: 1 por responder" in salida, salida)
    check("sin llamar al modelo ni mandar correo", llamadas == [] and enviados == [], (llamadas, enviados))
    check("sin tocar el log ni marcar leído", len(datos.log.leer(sid)) == log_antes and marcados == [])
    check("ni guardar la versión del prompt", not (tmp / "tareas" / "prompts_usados").exists()
          or not list((tmp / "tareas" / "prompts_usados").glob("tutoria@*")))

    titulo("4. la responde, con el contexto de su tarea")
    with modelo():
        salida, marcados = correr([duda])
    check("le respondió a ella", enviados == [ANA], enviados)
    m = mensajes[-1] if mensajes else {}
    check("en el hilo de su duda", m and m["In-Reply-To"] == duda["message_id"], m and m["In-Reply-To"])
    check("con el asunto de su correo", m and m["Subject"].startswith("Re: "), m and m["Subject"])
    check("la marca leída", marcados == [duda["uid"]], marcados)
    check("llamó al modelo una vez", len(llamadas) == 1, len(llamadas))
    system, user, k = llamadas[0]
    check("el prompt la saluda por su nombre de pila", "Hola Ana," in system and "{NOMBRE}" not in system)
    check("con el tope de tokens de Tareas", k.get("max_tokens") == config_tareas.MAX_TOKENS, k)
    check("la tarea y la parte", "=== TAREA ===\nT9, parte P2 del trabajo del grupo" in user, user[:300])
    check("la pregunta y la pauta", PREGUNTA in user and f"=== PAUTA ESPERADA ===\n{PAUTA}" in user)
    check("lo que respondió, recortado", "Usamos join porque" in user
          and "[recortada: van 4000 de" in user and "x" * 4500 not in user)
    check("el correo de revisión con su comentario",
          "=== EL CORREO DE REVISIÓN QUE RECIBIÓ ===" in user and COMENTARIO in user)
    check("la consulta entre las marcas", "<<<INICIO_MENSAJE>>>\n¿Por qué me faltó?" in user)
    rep = datos.log.leer(sid, evento="repregunta", item="T9")
    tut = datos.log.leer(sid, evento="tutoria", item="T9")
    check("queda la repregunta, de Tareas y ronda 1",
          len(rep) == 1 and rep[0]["Flujo"] == datos.TAREAS and rep[0]["Ronda"] == "1", rep)
    check("y la tutoría, sin las marcas ``` del modelo",
          len(tut) == 1 and tut[0]["Flujo"] == datos.TAREAS
          and tut[0]["EvaluacionIA"] == "<p>Hola Ana, el join une por el índice.</p>", tut)
    check("con modelo, tokens y la versión del prompt",
          tut and tut[0]["Modelo"] == "modelo-falso" and tut[0]["TokensEntrada"] == "10"
          and "tutoria.md@" in tut[0]["Versiones"], tut and tut[0]["Versiones"])
    usados = list((tmp / "tareas" / "prompts_usados").glob("tutoria@*.md"))
    check("la versión queda en tareas/prompts_usados del semestre", len(usados) == 1, usados)
    check("y no en la plantilla", not (_semestre.TEMPLATE_DIR / "tareas" / "prompts_usados").exists())
    check("LA NOTA NO CAMBIA", datos.notas.estado(ANA, datos.TAREAS, "T9", sid)["Nota"] == "0.2",
          datos.notas.estado(ANA, datos.TAREAS, "T9", sid))
    check("ni se suma una evaluación", len(datos.log.leer(sid, evento="evaluacion")) == evaluaciones)
    check("resumen por separado", "Tests: 0 respondidas" in salida and "Tareas: 1 respondida" in salida, salida)

    titulo("5. una segunda vuelta, con lo anterior y un ajuste de nota")
    datos.log.registrar("ajuste", datos.TAREAS, "T9", ANA, sid, Nota="0.4",
                        Detalle="la respuesta estaba completa (antes: 0.2; por equipo@ejemplo.cl)")
    duda2 = correo_entrante(ANA, "T9", "Gracias. ¿Y por qué me subieron?",
                            in_reply_to=tut[0]["MessageId"], uid="802")
    llamadas.clear()
    with modelo("<p>Se revisó otra vez.</p>"):
        salida, _ = correr([duda2])
    user = llamadas[0][1] if llamadas else ""
    check("es la ronda 2", "(T9, ronda 2): respondida" in salida, salida)
    check("el modelo ve la vuelta anterior", "=== ESTUDIANTE (ronda 1) ===" in user
          and "=== AYUDANTE (ronda 1) ===\n<p>Hola Ana" in user, user[-800:])
    check("y la revisión original", COMENTARIO in user)
    check("y el ajuste, sin quién lo hizo", "quedó en 0.4 (antes 0.2)" in user
          and "Motivo registrado: la respuesta estaba completa" in user and "equipo@ejemplo.cl" not in user)

    titulo("6. se corta después de cuatro respuestas")
    ultimo = datos.log.leer(sid, evento="tutoria", item="T9")[-1]["MessageId"]
    for n in range(3, tutoria.MAX_RONDAS + 2):
        d = correo_entrante(ANA, "T9", f"Otra duda ({n})", in_reply_to=ultimo, uid=f"8{n:02d}")
        with modelo("<p>ok</p>"):
            salida, marcados = correr([d])
        ultimo = datos.log.leer(sid, evento="tutoria", item="T9")[-1]["MessageId"]
    tutorias = datos.log.leer(sid, evento="tutoria", item="T9")
    check(f"no pasa de {tutoria.MAX_RONDAS}", len(tutorias) == tutoria.MAX_RONDAS, len(tutorias))
    check("la última la deja para una persona, sin marcarla",
          f"ya recibió {tutoria.MAX_RONDAS} respuestas" in salida and marcados == [], (salida, marcados))
    check("y lo cuenta", f"Tareas: 0 respondidas · 1 en el límite de {tutoria.MAX_RONDAS} respuestas" in salida,
          salida)
    check("la nota sigue igual", datos.notas.estado(ANA, datos.TAREAS, "T9", sid)["Nota"] == "0.2")

    titulo("7. sin su pregunta en el feedback, la deja sin leer")
    d = correo_entrante(CARO, "T9", "¿Por qué?", in_reply_to=f"<fb-T9-{CARO}>", uid="830")
    enviados.clear()
    llamadas.clear()
    with modelo():
        salida, marcados = correr([d])
    check("no llama al modelo ni responde", llamadas == [] and enviados == [], (llamadas, enviados))
    check("dice por qué", "su pregunta no está en feedback_T9.csv" in salida, salida)
    check("y no la marca", marcados == [], marcados)

    titulo("8. si el modelo falla, queda el error y el correo sin leer")
    d = correo_entrante(BETO, "T9", "¿Qué faltó?", in_reply_to=f"<fb-T9-{BETO}>", uid="840")
    errores = len(datos.log.leer(sid, evento="error"))
    with patch.object(ia_tareas.ia, "completar", side_effect=RuntimeError("sin cuota")):
        salida, marcados = correr([d])
    nuevos = datos.log.leer(sid, evento="error")[errores:]
    check("lo dice y lo cuenta", "error del modelo: sin cuota" in salida and "1 fallida" in salida, salida)
    check("el error queda en el log, de Tareas",
          len(nuevos) == 1 and nuevos[0]["Flujo"] == datos.TAREAS and nuevos[0]["Item"] == "T9", nuevos)
    check("sin marcarlo", marcados == [], marcados)

    titulo("9. sin el prompt en el semestre ni en la plantilla, las de Tareas quedan sin leer")
    llamadas.clear()
    with modelo(), patch("modulos.semestre.TEMPLATE_DIR", tmp / "no-existe"):
        salida, marcados = correr([d])
    check("lo dice", "✗ Tareas: falta el prompt" in salida and "1 duda queda sin leer" in salida, salida)
    check("sin llamar al modelo ni marcar", llamadas == [] and marcados == [], (llamadas, marcados))

    titulo("10. con su propio prompt, el semestre usa ese")
    propio.write_text("Prompt propio del semestre. Hola {NOMBRE}.", encoding="utf-8")
    with modelo("<p>Faltó el índice.</p>"):
        salida, marcados = correr([d])
    check("responde con el del semestre", llamadas and llamadas[-1][0] == "Prompt propio del semestre. Hola Beto.",
          llamadas and llamadas[-1][0][:80])
    check("y lo marca", marcados == [d["uid"]], marcados)

    titulo("11. una de Tests y una de Tareas en la misma corrida")
    datos.log.registrar("evaluacion", datos.TESTS, "5", BETO, sid, MessageId="<fb-test-5-beto@correo.test>",
                        Nota="6,0", EvaluacionIA="<p>Bien.</p>")
    de_test = correo_entrante(BETO, 5, "¿Y en el test?", in_reply_to="<fb-test-5-beto@correo.test>", uid="850")
    de_tarea = correo_entrante(BETO, "T9", "Una más.", in_reply_to=datos.log.leer(
        sid, evento="tutoria", item="T9")[-1]["MessageId"], uid="851")
    enviados.clear()
    with modelo("<p>tarea</p>"), \
         patch("modulos.tests.tutoria._responder_test", return_value="<p>test</p>") as de_tests:
        salida, marcados = correr([de_test, de_tarea])
    check("responde las dos", len(enviados) == 2 and sorted(marcados) == sorted([b"850", b"851"]),
          (enviados, marcados))
    check("cada una con lo suyo", de_tests.call_count == 1 and llamadas[-1][1].count("Una más.") == 1)
    check("cuenta las dos por separado", "Dudas sobre el feedback de Tests (todas las semanas): 1" in salida
          and "Tests: 1 respondida" in salida and "Tareas: 1 respondida" in salida, salida)
    ult = {(t["Flujo"], t["Item"]) for t in datos.log.leer(sid, evento="tutoria") if t["Correo"] == BETO}
    check("cada tutoría con su flujo", ult == {(datos.TESTS, "5"), (datos.TAREAS, "T9")}, ult)
    check("las notas no cambian", datos.notas.estado(BETO, datos.TAREAS, "T9", sid)["Nota"] == "0.2")

sys.exit(resultado())
