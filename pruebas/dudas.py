"""
Las dudas que la tutoría no responde quedan en el log como 'espera', y el sitio las lee.

Corre sobre una copia de la plantilla, sin red ni API: el modelo y el envío se
reemplazan. Lo que no responde (un correo sin texto, el tope de vueltas, una de
Tareas sin su pregunta o sin prompt, un error del modelo o del envío) sigue sin
leer como antes, y además deja un 'espera' con el motivo, una sola vez por
correo y sin Ronda. Al final, public/dudas.js lee ese mismo log
(scripts/probar-dudas.mjs) y tiene que ver lo mismo: qué se respondió y qué
espera a una persona.
"""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, "pruebas")
from comun import check, correo_entrante, enviados, resultado, semestre_desechable, sin_red, titulo

# Credenciales de mentira para armar el correo: sin_red() lo atrapa antes de
# salir. Así la prueba no depende de que haya un .env.
os.environ.update({"CORREO_REMITENTE": "curso@ejemplo.cl", "CORREO_APP_PASSWORD": "x"})

RAIZ = Path(__file__).resolve().parent.parent
PROBAR = RAIZ / "web" / "scripts" / "probar-dudas.mjs"
ANA, BETO, CARO, DANI = (f"{n}.dudas@ejemplo.cl" for n in ("ana", "beto", "caro", "dani"))


def salida_de(funcion, *args, **kwargs) -> str:
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        funcion(*args, **kwargs)
    return buffer.getvalue()


with semestre_desechable(base="_template", sid="_tmp_dudas") as (sid, tmp), sin_red():
    from modulos import datos
    from modulos.tests import tutoria

    for correo in (ANA, BETO, CARO, DANI):
        datos.log.registrar("evaluacion", datos.TESTS, "3", correo, sid, MessageId=f"<ev-3-{correo}>",
                            Nota="6,0", EvaluacionIA="<p>Bien.</p>")

    def correr(correos, dry_run=False, modulos="tests", modelo=None, envio=None):
        """Una corrida de la tutoría con esos correos sin leer. Devuelve la salida y lo que marcó leído."""
        marcados = []
        responder = patch("modulos.tests.tutoria._responder_test",
                          **({"side_effect": modelo} if modelo else {"return_value": "<p>Te explico.</p>"}))
        enviar = (patch("modulos.tests.tutoria.enviar_correo", side_effect=envio) if envio
                  else contextlib.nullcontext())
        with patch("modulos.config.MODULOS", modulos), \
             patch("modulos.tests.tutoria.buscar_no_leidos", return_value=correos), \
             patch("modulos.tests.tutoria.marcar_leidos", side_effect=marcados.extend), responder, enviar:
            salida = salida_de(tutoria.main, None, dry_run=dry_run)
        return salida, marcados

    esperas = lambda **k: datos.log.leer(sid, evento="espera", **k)  # noqa: E731

    titulo("1. el evento existe en el esquema")
    check("'espera' está en EVENTOS", "espera" in datos.esquema.EVENTOS)
    check("y no es un mensaje del alumno para el historial del modelo",
          "espera" not in datos.esquema.DEL_ALUMNO and "espera" not in datos.esquema.DEL_AGENTE)

    titulo("2. un correo sin texto: en prueba no escribe; en real, espera")
    vacio = correo_entrante(ANA, 3, "   ", in_reply_to=f"<ev-3-{ANA}>", uid="701")
    salida, marcados = correr([vacio], dry_run=True)
    check("en prueba lo dice y no anota nada", "mensaje vacío" in salida and esperas() == [], salida)
    enviados.clear()
    salida, marcados = correr([vacio])
    e = esperas()
    check("queda un 'espera' de Tests con el motivo",
          len(e) == 1 and e[0]["Flujo"] == datos.TESTS and e[0]["Item"] == "3" and e[0]["Correo"] == ANA
          and e[0]["Detalle"] == "el correo no trae texto (puede venir solo un adjunto)", e)
    check("con el Message-ID de su correo y a qué contestaba", e and e[0]["MessageId"] == vacio["message_id"]
          and e[0]["RespondeA"] == f"<ev-3-{ANA}>", e)
    check("sin Ronda", e and e[0]["Ronda"] == "", e)
    check("no responde ni lo marca leído, como antes", enviados == [] and marcados == [], (enviados, marcados))
    correr([vacio])
    check("al día siguiente el mismo correo no se anota otra vez", len(esperas()) == 1, esperas())

    titulo("3. un error del modelo: el error de siempre y además espera")
    duda_beto = correo_entrante(BETO, 3, "¿Por qué un 6?", in_reply_to=f"<ev-3-{BETO}>", uid="702")
    errores = len(datos.log.leer(sid, evento="error"))
    salida, marcados = correr([duda_beto], modelo=RuntimeError("sin cuota"))
    nuevos = datos.log.leer(sid, evento="error")[errores:]
    e = esperas(item="3")
    eb = [f for f in e if f["Correo"] == BETO]
    check("el 'error' sigue como antes", len(nuevos) == 1 and nuevos[0]["Detalle"] == "tutoria: sin cuota", nuevos)
    check("y queda en espera con el texto y el motivo", len(eb) == 1 and eb[0]["Respuesta"] == "¿Por qué un 6?"
          and eb[0]["Detalle"] == "error del modelo: sin cuota", eb)
    check("sin marcarlo leído", marcados == [], marcados)
    ronda_antes = datos.log.ultima_ronda(BETO, datos.TESTS, "3")
    correr([duda_beto], modelo=RuntimeError("sin cuota"))
    check("si vuelve a fallar, sigue siendo una", len([f for f in esperas() if f["Correo"] == BETO]) == 1)
    check("el 'espera' no gasta vueltas: solo los errores, como antes",
          datos.log.ultima_ronda(BETO, datos.TESTS, "3") == ronda_antes + 1, datos.log.ultima_ronda(BETO, datos.TESTS, "3"))
    check("ni entra al historial del modelo",
          all(f["Evento"] != "espera" for f in datos.log.conversacion(BETO, datos.TESTS, "3", sid)))
    enviados.clear()
    salida, marcados = correr([duda_beto])
    rep = [f for f in datos.log.leer(sid, evento="repregunta") if f["Correo"] == BETO]
    check("cuando el modelo vuelve, la responde y la marca", enviados == [BETO] and marcados == [duda_beto["uid"]],
          (enviados, marcados))
    check("su repregunta trae el mismo Message-ID que el 'espera'",
          len(rep) == 1 and rep[0]["MessageId"] == duda_beto["message_id"], rep)

    titulo("4. falla el envío: espera")
    duda_caro = correo_entrante(CARO, 3, "No entiendo la P2.", in_reply_to=f"<ev-3-{CARO}>", uid="703")
    salida, marcados = correr([duda_caro], envio=RuntimeError("smtp caído"))
    ec = [f for f in esperas() if f["Correo"] == CARO]
    check("lo dice", "falló el envío: smtp caído" in salida, salida)
    check("queda en espera con el motivo", len(ec) == 1 and ec[0]["Detalle"] == "falló el envío de la respuesta: smtp caído", ec)
    check("sin repregunta ni tutoría", not [f for f in datos.log.leer(sid) if f["Correo"] == CARO
                                           and f["Evento"] in ("repregunta", "tutoria")])

    titulo("5. el tope de vueltas: espera, y las vueltas no cambian")
    for n in range(1, tutoria.MAX_RONDAS + 1):
        datos.log.registrar("repregunta", datos.TESTS, "3", DANI, sid, Ronda=n, MessageId=f"<d{n}@correo.test>",
                            Respuesta=f"Duda {n}")
        datos.log.registrar("tutoria", datos.TESTS, "3", DANI, sid, Ronda=n, RespondeA=f"<d{n}@correo.test>",
                            MessageId=f"<t{n}@curso.test>", EvaluacionIA=f"<p>Respuesta {n}</p>")
    otra = correo_entrante(DANI, 3, "Una más, por favor.", in_reply_to=f"<t{tutoria.MAX_RONDAS}@curso.test>", uid="704")
    salida, _ = correr([otra], dry_run=True)
    check("en prueba no anota", not [f for f in esperas() if f["Correo"] == DANI])
    salida, marcados = correr([otra])
    ed = [f for f in esperas() if f["Correo"] == DANI]
    check("lo deja para una persona, como antes", f"ya recibió {tutoria.MAX_RONDAS} respuestas" in salida and marcados == [],
          (salida, marcados))
    check("y queda en espera", len(ed) == 1 and ed[0]["Detalle"] == f"ya recibió {tutoria.MAX_RONDAS} respuestas de la IA", ed)
    check("las vueltas siguen en el tope", datos.log.ultima_ronda(DANI, datos.TESTS, "3") == tutoria.MAX_RONDAS)

    titulo("6. Tareas: sin su pregunta y sin prompt, espera")
    datos.log.registrar("evaluacion", datos.TAREAS, "T9", ANA, sid, MessageId=f"<fb-T9-{ANA}>", Nota="0.2",
                        EvaluacionIA="Bien.")
    datos.log.registrar("evaluacion", datos.TAREAS, "T9", BETO, sid, MessageId=f"<fb-T9-{BETO}>", Nota="0.2",
                        EvaluacionIA="Bien.")
    de_tarea = correo_entrante(ANA, "T9", "¿Por qué el join?", in_reply_to=f"<fb-T9-{ANA}>", uid="705")
    salida, marcados = correr([de_tarea], modulos="tests")
    check("con Tareas apagado queda sin leer y no se anota", "el módulo Tareas está apagado" in salida
          and not esperas(flujo=datos.TAREAS), salida)
    salida, marcados = correr([de_tarea], modulos="")
    et = esperas(flujo=datos.TAREAS)
    check("sin su pregunta en feedback_T9.csv: espera, de Tareas",
          len(et) == 1 and et[0]["Item"] == "T9" and et[0]["Detalle"] == "su pregunta no está en feedback_T9.csv", et)
    (tmp / "tareas" / "prompts" / "tutoria.md").unlink(missing_ok=True)
    sin_prompt = correo_entrante(BETO, "T9", "¿Y la parte 2?", in_reply_to=f"<fb-T9-{BETO}>", uid="706")
    with patch("modulos.semestre.TEMPLATE_DIR", tmp / "no-existe"):
        salida, marcados = correr([sin_prompt], modulos="")
    eb = [f for f in esperas(flujo=datos.TAREAS) if f["Correo"] == BETO]
    check("sin prompt: lo dice, queda sin leer y en espera", "falta el prompt" in salida and marcados == []
          and len(eb) == 1 and eb[0]["Detalle"].startswith("falta el prompt de la tutoría de Tareas"), (salida, eb))

    titulo("7. lo que ve el sitio con este log (public/dudas.js)")
    if shutil.which("node"):
        log = tmp / datos.esquema.LOG
        r = subprocess.run(["node", str(PROBAR), str(log)], capture_output=True, text=True, encoding="utf-8")
        visto = json.loads(r.stdout) if r.returncode == 0 and r.stdout else {}
        lista = visto.get("lista", [])
        por = sorted((d["Correo"], d["Flujo"], d["Item"], d["Estado"]) for d in lista)
        esperado = sorted([(ANA, "test", "3", "espera"), (CARO, "test", "3", "espera"), (DANI, "test", "3", "espera"),
                           (ANA, "tarea", "T9", "espera"), (BETO, "tarea", "T9", "espera"),
                           (BETO, "test", "3", "respondida")]
                          + [(DANI, "test", "3", "respondida")] * tutoria.MAX_RONDAS)
        check("cada duda con su estado: la de Beto que falló y después se respondió ya no espera", por == esperado,
              r.stderr[-300:] or por)
        beto = next((d for d in lista if d["Correo"] == BETO and d["Flujo"] == "test"), {})
        check("la respondida trae lo que preguntó y lo que mandó la IA",
              beto.get("Duda") == "¿Por qué un 6?" and beto.get("Respuesta") == "<p>Te explico.</p>", beto)
        caro = next((d for d in lista if d["Correo"] == CARO), {})
        check("la que espera, el motivo", caro.get("Motivo") == "falló el envío de la respuesta: smtp caído", caro)
        check("Inicio: todo pasó recién", visto.get("resumen") == {"respondidasDesdeAyer": 1 + tutoria.MAX_RONDAS,
                                                                   "esperan": 5}, visto.get("resumen"))
    else:
        print("  (sin node en el PATH: no se prueba dudas.js con este log)")

titulo("8. public/dudas.js con un log armado a mano (scripts/probar-dudas.mjs)")
if shutil.which("node"):
    r = subprocess.run(["node", str(PROBAR)], capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("\t")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-dudas.mjs corre", False, r.stderr[-300:])
else:
    print("  (sin node en el PATH: no se prueba dudas.js)")

sys.exit(resultado())
