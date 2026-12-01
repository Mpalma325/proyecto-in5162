"""
Respuestas de un test que llegan después del cierre (modulos/tests/tardias.py).

La evaluación regular no las corrige: quedan en
tests_semanales/cache/tardias_<id>.json y la página (web/public/tardias.js)
deja corregirlas ahora, programarlas o no corregirlas
(tests_semanales/data/tardias.csv). Al corregirlas, su 'respuesta' en el log
lleva «tardia; atraso_min=N».

Corre enviar, chequeo, evaluar y tardias de verdad contra el buzón IMAP falso
(buzon_falso.py) y el SMTP falso de comun.py. Alumnos, preguntas y correos
inventados, sobre la plantilla: el repo es público. Nada sale a la red.
"""

import csv
import dataclasses
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))
from buzon_falso import BuzonFalso  # noqa: E402
from comun import (check, enviados, puntajes_ia, resultado, semestre_desechable,  # noqa: E402
                   sin_red, titulo)

RAIZ = Path(__file__).resolve().parent.parent
N = 7       # «Control 2», ya cerrado
FUTURA = 8  # «Control 3», todavía abierto

ALUMNOS = [
    ("Ana Soto", "ana@alumnos.test", "control"),
    ("Bruno Díaz", "bruno@alumnos.test", "tratamiento"),
    ("Carla Ruiz", "carla@alumnos.test", "control"),
    ("Diego Mora", "diego@alumnos.test", "tratamiento"),
    ("Eva Lagos", "eva@alumnos.test", "control"),
    ("Gabriel Paz", "gabriel@alumnos.test", "tratamiento"),
]
_SANTIAGO = timezone(timedelta(hours=-3))
_AHORA = datetime.now(_SANTIAGO).replace(second=0, microsecond=0)
CIERRE = _AHORA - timedelta(hours=20)


def _preparar(tmp: Path) -> None:
    (tmp / "alumnos.csv").write_text("Nombre,Correo,Grupo\n" + "".join(f"{n},{c},{g}\n" for n, c, g in ALUMNOS),
                                     encoding="utf-8")
    cabecera = (tmp / "tests_semanales" / "data" / "preguntas.csv").read_text(encoding="utf-8").splitlines()[0]
    comun_ = {"Tipo": "Control", "Estado": "confirmada", "Revision": "auto", "Control P1": "¿Qué resuelve un logit?",
              "Control Pauta P1": "Las IIA.", "Tratamiento P1": "¿Y un multinomial?", "Tratamiento Pauta P1": "IIA."}
    filas = [
        {**comun_, "Instancia": str(N), "Numero": "2", "Tema": "Logit anidado",
         "Envio": (CIERRE - timedelta(days=2)).isoformat(), "Cierre": CIERRE.isoformat()},
        {**comun_, "Instancia": str(FUTURA), "Numero": "3", "Tema": "Probit",
         "Envio": (_AHORA + timedelta(days=1)).isoformat(), "Cierre": (_AHORA + timedelta(days=8)).isoformat()},
    ]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cabecera.split(","), lineterminator="\n")
    w.writeheader()
    w.writerows(filas)
    (tmp / "tests_semanales" / "data" / "preguntas.csv").write_text(buf.getvalue(), encoding="utf-8")
    (tmp / "configuracion.json").write_text(json.dumps({"revision": "auto", "correo_muestra": "nota"}), encoding="utf-8")


def _callado(funcion, *a, **k):
    buf = io.StringIO()
    with redirect_stdout(buf):
        r = funcion(*a, **k)
    return buf.getvalue(), r


with semestre_desechable(base="_template", sid="_tmp_tardias") as (sid, tmp), sin_red():
    _preparar(tmp)
    from modulos import datos
    from modulos.tests import chequeo, enviar, evaluar, tardias
    from modulos.tests.preguntas import cargar_semana

    buz = BuzonFalso()
    corregidos: list[str] = []

    def evaluar_(**k) -> str:
        """Una corrida de evaluar con el modelo falso; anota qué corrigió."""
        def modelo(*a, **kw):
            corregidos.append(a[2] if len(a) > 2 else kw.get("respuesta_alumno", ""))
            return puntajes_ia(2)
        with patch("imaplib.IMAP4_SSL", buz), patch("modulos.tests.evaluar.evaluar_respuesta", side_effect=modelo):
            return _callado(evaluar.main, N, **k)[0]

    def chequeo_() -> str:
        with patch("imaplib.IMAP4_SSL", buz):
            return _callado(chequeo.main, N)[0]

    def tardias_(*a, **k) -> tuple[str, int]:
        with patch("imaplib.IMAP4_SSL", buz):
            return _callado(tardias.main, *a, **k)

    def lista() -> list[dict]:
        return json.loads(tardias.ruta(N).read_text(encoding="utf-8"))["tardias"]

    def respuesta_de(correo: str) -> dict | None:
        filas = [e for e in datos.log.leer(sid, flujo=datos.TESTS, item=str(N), evento="respuesta")
                 if e["Correo"].lower() == correo and e.get("Detalle") != "duplicado"]
        return filas[-1] if filas else None

    titulo("0. cuánto tarde, en palabras")
    check("minutos, horas y días", [tardias.texto_atraso(m) for m in (1, 25, 60, 190, 1440, 3120)]
          == ["1 min", "25 min", "1 h", "3 h 10 min", "1 d", "2 d 4 h"],
          [tardias.texto_atraso(m) for m in (1, 25, 60, 190, 1440, 3120)])
    c = datetime(2026, 11, 30, 10, 15, tzinfo=_SANTIAGO)
    check("un segundo después del cierre ya es 1 minuto tarde; a la hora justa, a tiempo",
          tardias.atraso_min({"fecha": c + timedelta(seconds=1)}, c) == 1
          and tardias.atraso_min({"fecha": c}, c) is None, tardias.atraso_min({"fecha": c + timedelta(seconds=1)}, c))
    check("la zona del correo cuenta", tardias.atraso_min({"fecha": datetime(2026, 11, 30, 13, 40, tzinfo=timezone.utc)},
                                                          c) == 25)
    check("sin fecha o sin cierre no hay atraso",
          tardias.atraso_min({}, c) is None and tardias.atraso_min({"fecha": c + timedelta(hours=1)}, None) is None)
    check("la marca del log", tardias.marca(25) == "tardia; atraso_min=25"
          and datos.log.es_tardia({"Evento": "respuesta", "Detalle": "tardia; atraso_min=25"})
          and not datos.log.es_tardia({"Evento": "respuesta", "Detalle": "duplicado"})
          and not datos.log.es_tardia({"Evento": "evaluacion", "Detalle": "tardia"}))
    info = cargar_semana(N)
    check("el cierre sale de preguntas.csv, con su zona", tardias.cierre_de(info) == CIERRE, tardias.cierre_de(info))
    check("el formato antiguo no tiene cierre: nada es tardío",
          tardias.cierre_de(dataclasses.replace(info, legado=True)) is None
          and tardias.Plazo(dataclasses.replace(info, legado=True)).es_tardia(
              {"fecha": _AHORA}, {"Correo": "ana@alumnos.test"}, False) is False)

    titulo("1. el envío deja el Message-ID de cada pregunta")
    _callado(enviar.main, N, dry_run=False)
    envio = {e["Correo"].lower(): e["MessageId"] for e in datos.log.leer(sid, flujo=datos.TESTS, item=str(N),
                                                                         evento="envio")}
    check("una pregunta por alumno", sorted(envio) == sorted(c for _, c, _ in ALUMNOS) and all(envio.values()), envio)

    def llega(remitente, alumno, texto, minutos, leido=False):
        """Una respuesta en el hilo de `alumno`, `minutos` después del cierre (negativo: antes)."""
        return buz.agregar(remitente, "Re: Control 2: Logit anidado", texto,
                           in_reply_to=envio.get(alumno, ""), leido=leido,
                           fecha=(CIERRE + timedelta(minutes=minutos)).astimezone(timezone.utc))

    ana = llega("ana@alumnos.test", "ana@alumnos.test", "Respuesta de Ana, a tiempo.", -120)
    bruno = llega("bruno@alumnos.test", "bruno@alumnos.test", "Respuesta de Bruno, tarde.", 25)
    carla = llega("carla@alumnos.test", "carla@alumnos.test", "Respuesta de Carla, tarde y leída.", 190, leido=True)
    diego1 = llega("diego@alumnos.test", "diego@alumnos.test", "Respuesta de Diego, a tiempo.", -60)
    diego2 = llega("diego@alumnos.test", "diego@alumnos.test", "Diego otra vez, después del cierre.", 120)
    eva1 = llega("eva@alumnos.test", "eva@alumnos.test", "Respuesta de Eva, tarde.", 60)
    eva2 = llega("eva@alumnos.test", "eva@alumnos.test", "Eva corrige su respuesta, más tarde.", 300)
    pepe = buz.agregar("pepe@otro.test", "Control 2", "Soy Gabriel, desde otra dirección.",
                       fecha=(CIERRE + timedelta(minutes=30)).astimezone(timezone.utc))

    titulo("2. chequeo: separa las tardías, sin tocar el buzón")
    marcas = buz.marcas()
    salida = chequeo_()
    f = json.loads(tardias.ruta(N).read_text(encoding="utf-8"))
    check("la lista: Bruno, Eva y Carla, por hora de llegada",
          [x["alumno"] for x in f["tardias"]] == ["bruno@alumnos.test", "eva@alumnos.test", "carla@alumnos.test"],
          f["tardias"])
    por = {x["alumno"]: x for x in f["tardias"]}
    check("con nombre, hora de llegada y cuánto tarde",
          por["bruno@alumnos.test"]["nombre"] == "Bruno Díaz" and por["bruno@alumnos.test"]["atraso"] == "25 min"
          and por["bruno@alumnos.test"]["atraso_min"] == 25 and por["carla@alumnos.test"]["atraso"] == "3 h 10 min"
          and datetime.fromisoformat(por["bruno@alumnos.test"]["fecha"]) == CIERRE + timedelta(minutes=25), por)
    check("la leída en Gmail también, y se sabe que estaba leída",
          por["carla@alumnos.test"]["leida"] and not por["bruno@alumnos.test"]["leida"])
    check("de Eva cuenta la primera; la segunda espera con ella",
          por["eva@alumnos.test"]["atraso"] == "1 h" and "Respuesta de Eva" in por["eva@alumnos.test"]["respuesta"])
    check("la segunda de Diego no es tardía: ya respondió a tiempo", "diego@alumnos.test" not in por)
    check("lo que no calza con un alumno no es tardío: queda fuera", "pepe@otro.test" not in json.dumps(f)
          and any(x["remitente"] == "pepe@otro.test" for x in
                  json.loads((tmp / "tests_semanales" / "cache" / f"fuera_{N}.json").read_text("utf-8"))["fuera"]))
    check("el JSON trae el cierre y que las leídas se revisaron",
          datetime.fromisoformat(f["cierre"]) == CIERRE and f["leidas"] == "revisadas" and f["instancia"] == N, f)
    check("la salida las cuenta aparte y dice dónde se deciden",
          re.search(r"después del cierre\s+3", salida) and "Llegaron después del cierre: 3." in salida
          and "«Respuestas tardías»" in salida and "Bruno Díaz: 25 min tarde" in salida, salida[-900:])
    check("chequeo no marca nada", buz.marcas() == marcas and not any(r[0] == "store" for r in buz.registro))

    titulo("3. tests.tardias: revisa las instancias cerradas y deja la lista")
    tardias.ruta(N).unlink()
    salida, codigo = tardias_()
    check("deja la misma lista", codigo == 0 and [x["alumno"] for x in lista()]
          == ["bruno@alumnos.test", "eva@alumnos.test", "carla@alumnos.test"], salida)
    check("y lo dice", "Control 2: 3 tardía(s), 3 sin decidir" in salida and "Instancias cerradas revisadas: 1." in salida,
          salida)
    check("la que no cierra todavía no se revisa", not tardias.ruta(FUTURA).exists())
    salida, codigo = tardias_(FUTURA)
    check("pedida a mano, lo explica", codigo == 0 and "Control 3 todavía no cierra" in salida, salida)
    salida, codigo = tardias_(99)
    check("una instancia que no existe es un error", codigo == 1 and "no existe" in salida, salida)
    check("revisar no marca nada", buz.marcas() == marcas and not any(r[0] == "store" for r in buz.registro))

    titulo("4. la evaluación regular no las corrige")
    enviados.clear()
    corregidos.clear()
    salida = evaluar_()
    check("feedback a Ana y Diego (y a Diego el aviso de duplicado), a nadie más",
          sorted(set(e.lower() for e in enviados)) == ["ana@alumnos.test", "diego@alumnos.test"], enviados)
    check("se corrigió lo de Ana y lo primero de Diego", sorted(corregidos) == ["Respuesta de Ana, a tiempo.",
                                                                              "Respuesta de Diego, a tiempo."],
          corregidos)
    check("las tardías quedan como estaban: sin leer las de Bruno y Eva, leída la de Carla",
          not buz.leido(bruno) and not buz.leido(eva1) and not buz.leido(eva2) and buz.leido(carla))
    check("y no se registran", respuesta_de("bruno@alumnos.test") is None and respuesta_de("carla@alumnos.test") is None
          and respuesta_de("eva@alumnos.test") is None)
    check("la respuesta a tiempo no lleva la marca", not datos.log.es_tardia(respuesta_de("ana@alumnos.test") or {}))
    check("la salida las nombra", "Llegaron después del cierre: 3. Esta evaluación no las corrige" in salida
          and "Eva Lagos: 1 h tarde" in salida, salida[-900:])
    check("la lista sigue con las tres", len(lista()) == 3, lista())
    enviados.clear()
    salida = evaluar_()
    check("otra evaluación regular tampoco las toca", enviados == [] and not buz.leido(bruno), enviados)

    titulo("5. «No corregir» y «Corregir ahora»")
    tardias.escribir_decisiones([{"Instancia": str(N), "Alumno": "Eva@Alumnos.test", "Decision": "no corregir"},
                                 {"Instancia": "3", "Alumno": "bruno@alumnos.test", "Decision": "no corregir"},
                                 {"Instancia": str(N), "Alumno": "carla@alumnos.test", "Decision": "otra cosa"}])
    check("tardias.no_corregir: los de esa instancia, en minúsculas",
          tardias.no_corregir(N) == {"eva@alumnos.test"} and tardias.no_corregir(3) == {"bruno@alumnos.test"},
          tardias.no_corregir(N))
    salida, _ = tardias_(N)
    check("tests.tardias lo muestra", "Control 2: 3 tardía(s), 2 sin decidir" in salida
          and "Eva Lagos: 1 h tarde (no se corrige)" in salida, salida)

    enviados.clear()
    corregidos.clear()
    marcas = buz.marcas()
    salida = evaluar_(dry_run=True, tardias=True)
    check("simular las tardías no manda ni marca nada", enviados == [] and buz.marcas() == marcas, enviados)

    salida = evaluar_(tardias=True)
    check("corregir las tardías: feedback a Bruno y Carla, no a Eva (se decidió no corregirla)",
          sorted(e.lower() for e in enviados) == ["bruno@alumnos.test", "carla@alumnos.test"], enviados)
    check("se corrigió lo que escribieron", sorted(corregidos) == ["Respuesta de Bruno, tarde.",
                                                                  "Respuesta de Carla, tarde y leída."], corregidos)
    check("la salida dice que es solo de tardías y por qué Eva no",
          "Solo las respuestas que llegaron después del cierre." in salida
          and "llegó tarde y se decidió no corregirla" in salida and "Tardías que quedan pendientes: 1." in salida,
          salida[-900:])
    rb, rc = respuesta_de("bruno@alumnos.test"), respuesta_de("carla@alumnos.test")
    check("en el log quedan marcadas como tardías, con cuánto tarde",
          rb and rb["Detalle"] == "tardia; atraso_min=25" and datos.log.es_tardia(rb)
          and rc and rc["Detalle"] == "tardia; atraso_min=190", (rb, rc))
    check("con su Message-ID", rb and rb["MessageId"].strip("<>") == bruno.strip("<>"), rb)
    check("y con nota", (datos.notas.estado("bruno@alumnos.test", datos.TESTS, str(N), sid) or {}).get("Nota"))
    check("la de Bruno queda leída; las de Eva, sin leer", buz.leido(bruno) and not buz.leido(eva1)
          and not buz.leido(eva2))
    check("la lista queda solo con Eva", [x["alumno"] for x in lista()] == ["eva@alumnos.test"], lista())
    check("Ana y Diego no recibieron nada en esta corrida (sus duplicados no son tardías)",
          not any(e.lower() in ("ana@alumnos.test", "diego@alumnos.test") for e in enviados))

    titulo("6. elegir a mano manda sobre «No corregir»")
    enviados.clear()
    corregidos.clear()
    salida = evaluar_(tardias=True, solo={"eva@alumnos.test"})
    check("se corrige la primera de Eva; a la segunda le llega el aviso de duplicado",
          corregidos == ["Respuesta de Eva, tarde."] and set(e.lower() for e in enviados) == {"eva@alumnos.test"}
          and buz.leido(eva1) and buz.leido(eva2), (corregidos, enviados))
    check("marcada con su atraso", (respuesta_de("eva@alumnos.test") or {}).get("Detalle") == "tardia; atraso_min=60",
          respuesta_de("eva@alumnos.test"))
    check("ya no quedan tardías", lista() == [], lista())

    titulo("7. después, todo tranquilo")
    enviados.clear()
    salida = evaluar_()
    check("la evaluación regular no manda nada", enviados == [], enviados)
    salida = chequeo_()
    check("chequeo no cuenta tardías", "después del cierre" not in salida, salida[-600:])
    salida, _ = tardias_(N)
    check("tests.tardias tampoco", "Control 2: 0 tardía(s)" in salida, salida)

    titulo("8. sin hora de cierre, evaluar --tardias no hace nada")
    with patch("modulos.tests.tardias.cierre_de", return_value=None):
        enviados.clear()
        salida = evaluar_(tardias=True)
    check("lo dice y no manda nada", "no tiene hora de cierre" in salida and enviados == [], salida[-400:])

    titulo("9. la página lee y escribe el tardias.csv que lee Python")
    if shutil.which("node"):
        previo = tardias.ruta_decisiones().read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as t:
            cruce = Path(t) / "cruce.json"
            salida_csv = Path(t) / "tardias.csv"
            cruce.write_text(json.dumps({
                "previo": previo, "instancia": N, "salida": str(salida_csv),
                "leido_python": sorted(tardias.no_corregir(N)), "leido_python_3": sorted(tardias.no_corregir(3)),
                "cambios": [{"alumno": "eva@alumnos.test", "decision": ""},
                            {"alumno": "Diego@Alumnos.test", "decision": "no corregir"}],
            }, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-tardias.mjs"), str(cruce)],
                               capture_output=True, text=True, encoding="utf-8")
            for linea in (r.stdout or "").splitlines():
                estado, _, nombre = linea.partition("\t")
                check(f"tardias.js: {nombre}", estado == "OK", linea)
            if r.returncode and not r.stdout:
                check("probar-tardias.mjs corre", False, r.stderr[-400:])
            if salida_csv.exists():
                shutil.copy(salida_csv, tardias.ruta_decisiones())
                check("tardias.no_corregir lee lo que escribió la página: quitó a Eva, agregó a Diego",
                      tardias.no_corregir(N) == {"diego@alumnos.test"}, tardias.no_corregir(N))
                check("y lo de otra instancia sigue", tardias.no_corregir(3) == {"bruno@alumnos.test"})
            else:
                check("probar-tardias.mjs escribió el CSV", False, r.stderr[-400:])
    else:
        print("  (sin node en el PATH: no se prueba tardias.js)")

sys.exit(resultado())
