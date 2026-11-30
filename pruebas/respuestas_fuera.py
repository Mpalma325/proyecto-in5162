"""
Respuestas de un test que quedaban fuera sin que nadie lo supiera.

Dos casos (modulos/tests/buzon.py y asignados.py):
- la que alguien abrió en Gmail antes de evaluar: quedaba leída y la búsqueda
  de no leídos no la veía;
- la que no calzó con ningún alumno (escribió desde otra dirección sin
  responder el hilo).

Ahora evaluar y chequeo las listan en tests_semanales/cache/fuera_<id>.json, la
página las asigna en correos_asignados.csv y entran en la evaluación siguiente.

Corre evaluar, chequeo y enviar de verdad contra un buzón IMAP falso (con su
marca de leído) y el SMTP falso de comun.py. Alumnos, preguntas y correos
inventados, sobre la plantilla: el repo es público. Nada sale a la red.
"""

import csv
import email
import email.utils
import imaplib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))
from comun import (check, enviados, puntajes_ia, resultado, semestre_desechable,  # noqa: E402
                   sin_red, titulo)

RAIZ = Path(__file__).resolve().parent.parent
N = 7  # el id de la instancia; su nombre visible es «Control 2»

ALUMNOS = [
    ("Ana Soto", "ana@alumnos.test", "control"),
    ("Bruno Díaz", "bruno@alumnos.test", "tratamiento"),
    ("Carla Ruiz", "carla@alumnos.test", "control"),
    ("Diego Mora", "diego@alumnos.test", "tratamiento"),
    ("Eva Lagos", "eva@alumnos.test", "control"),
    ("Fabián Rojas", "fabian@alumnos.test", "tratamiento"),
    ("Gabriel Paz", "gabriel@alumnos.test", "control"),
]


# ---------------------------------------------------------------- el buzón falso

_MESES = {m: i for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct",
                                      "Nov", "Dec"), 1)}


class BuzonFalso:
    """Un INBOX con su marca de leído, que se usa como imaplib.IMAP4_SSL.

    Anota cada select, search, fetch y store. Como Gmail, un STORE con el
    buzón abierto en solo lectura falla, y un FETCH sin PEEK marca leído.
    """

    def __init__(self):
        self.mensajes: list[dict] = []
        self.registro: list[tuple] = []

    def agregar(self, remitente, asunto, texto, in_reply_to="", referencias="", leido=False, fecha=None) -> str:
        m = EmailMessage()
        m["From"] = remitente
        m["To"] = "curso@correo.test"
        m["Subject"] = asunto
        m["Message-ID"] = email.utils.make_msgid(domain="otro.test")
        if in_reply_to:
            m["In-Reply-To"] = in_reply_to
        if referencias:
            m["References"] = referencias
        fecha = fecha or datetime.now(timezone.utc)
        m["Date"] = email.utils.format_datetime(fecha)
        m.set_content(texto)
        self.mensajes.append({"raw": bytes(m), "leido": leido, "fecha": fecha, "mid": m["Message-ID"]})
        return m["Message-ID"]

    def leido(self, mid: str) -> bool:
        return next(x["leido"] for x in self.mensajes if x["mid"] == mid)

    def numero(self, mid: str) -> int:
        """El número de secuencia del correo en el buzón, como lo usa IMAP."""
        return next(i for i, x in enumerate(self.mensajes, 1) if x["mid"] == mid)

    def bajados(self, mid: str) -> set[str]:
        """Qué se bajó de ese correo: «cabeceras», «entero» o nada."""
        return {r[2] for r in self.registro if r[0] == "fetch" and r[1] == self.numero(mid)}

    def marcas(self) -> list[bool]:
        return [x["leido"] for x in self.mensajes]

    def __call__(self, host=None, port=None):
        return _Conexion(self)


class _Conexion:
    def __init__(self, buzon: BuzonFalso):
        self.b = buzon
        self.solo_lectura = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def login(self, *a):
        return "OK", [b"ok"]

    def select(self, buzon="INBOX", readonly=False):
        self.solo_lectura = readonly
        self.b.registro.append(("select", readonly))
        return "OK", [str(len(self.b.mensajes)).encode()]

    def search(self, charset, criterio):
        self.b.registro.append(("search", criterio, self.solo_lectura))
        partes = criterio.split()
        desde = None
        if "SINCE" in partes:
            d, mes, a = partes[partes.index("SINCE") + 1].split("-")
            desde = datetime(int(a), _MESES[mes], int(d), tzinfo=timezone.utc)
        ids = []
        for i, m in enumerate(self.b.mensajes, 1):
            if "UNSEEN" in partes and m["leido"]:
                continue
            if "SEEN" in partes and not m["leido"]:
                continue
            if desde and m["fecha"] < desde:
                continue
            ids.append(str(i).encode())
        return "OK", [b" ".join(ids)]

    def fetch(self, ids, que):
        ids = ids.decode() if isinstance(ids, bytes) else str(ids)
        partes = []
        for n in ids.split(","):
            m = self.b.mensajes[int(n) - 1]
            if "HEADER.FIELDS" in que:
                msg = email.message_from_bytes(m["raw"])
                cab = "".join(f"{k}: {msg[k]}\r\n" for k in ("Subject", "In-Reply-To", "References") if msg[k])
                self.b.registro.append(("fetch", int(n), "cabeceras"))
                partes += [(f"{n} (BODY[HEADER.FIELDS (SUBJECT IN-REPLY-TO REFERENCES)] {{{len(cab)}}}".encode(),
                            (cab + "\r\n").encode()), b")"]
            else:
                if "PEEK" not in que:
                    m["leido"] = True
                self.b.registro.append(("fetch", int(n), "entero"))
                partes += [(f"{n} (BODY[] {{{len(m['raw'])}}}".encode(), m["raw"]), b")"]
        return "OK", partes

    def store(self, uid, accion, marca):
        uid = uid.decode() if isinstance(uid, bytes) else str(uid)
        self.b.registro.append(("store", uid, self.solo_lectura))
        if self.solo_lectura:
            raise imaplib.IMAP4.error("STORE illegal in read-only state")
        self.b.mensajes[int(uid) - 1]["leido"] = True
        return "OK", [b""]

    def logout(self):
        return "BYE", [b""]

    def close(self):
        return "OK", [b""]


# ---------------------------------------------------------------- el semestre inventado

def _preparar(tmp: Path) -> None:
    (tmp / "alumnos.csv").write_text("Nombre,Correo,Grupo\n" + "".join(f"{n},{c},{g}\n" for n, c, g in ALUMNOS),
                                     encoding="utf-8")
    cabecera = (tmp / "tests_semanales" / "data" / "preguntas.csv").read_text(encoding="utf-8").splitlines()[0]
    fila = {"Instancia": str(N), "Tipo": "Control", "Numero": "2", "Estado": "confirmada",
            "Envio": "2026-11-23T10:15:00-03:00", "Cierre": "2026-11-30T10:15:00-03:00", "Revision": "auto",
            "Tema": "Logit anidado", "Control P1": "¿Qué resuelve un logit anidado?", "Control Pauta P1": "Las IIA.",
            "Tratamiento P1": "¿Y un multinomial?", "Tratamiento Pauta P1": "IIA."}
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cabecera.split(","), lineterminator="\n")
    w.writeheader()
    w.writerow(fila)
    (tmp / "tests_semanales" / "data" / "preguntas.csv").write_text(buf.getvalue(), encoding="utf-8")
    (tmp / "configuracion.json").write_text(json.dumps({"revision": "auto", "correo_muestra": "nota"}), encoding="utf-8")


def _quitar_message_id_respuesta(tmp: Path, correo: str) -> None:
    """Como en el log de 2026-2: la respuesta de ese alumno quedó registrada sin su Message-ID."""
    p = tmp / "log_envios.csv"
    with p.open(encoding="utf-8-sig", newline="") as f:
        lector = csv.DictReader(f)
        campos, filas = lector.fieldnames, list(lector)
    for x in filas:
        if x.get("Evento") == "respuesta" and x.get("Correo", "").lower() == correo:
            x["MessageId"] = ""
    with p.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)


def _callado(funcion, *a, **k) -> str:
    buf = io.StringIO()
    with redirect_stdout(buf):
        funcion(*a, **k)
    return buf.getvalue()


with semestre_desechable(base="_template", sid="_tmp_fuera") as (sid, tmp), sin_red():
    _preparar(tmp)
    from modulos import datos
    from modulos.mail import lectura
    from modulos.tests import asignados, buzon, chequeo, enviar, evaluar

    buz = BuzonFalso()
    corregidos: list[str] = []

    def evaluar_(**k) -> str:
        """Una corrida de evaluar con el modelo falso; anota a quién corrigió."""
        def modelo(*a, **kw):
            corregidos.append(a[2] if len(a) > 2 else kw.get("respuesta_alumno", ""))
            return puntajes_ia(2)
        with patch("imaplib.IMAP4_SSL", buz), patch("modulos.tests.evaluar.evaluar_respuesta", side_effect=modelo):
            return _callado(evaluar.main, N, **k)

    def chequeo_() -> str:
        with patch("imaplib.IMAP4_SSL", buz):
            return _callado(chequeo.main, N)

    def fuera_json() -> dict:
        return json.loads(buzon.ruta_fuera(N).read_text(encoding="utf-8"))

    def eventos(evento: str, correo: str) -> list[dict]:
        return [e for e in datos.log.leer(sid, flujo=datos.TESTS, item=str(N), evento=evento)
                if e["Correo"].lower() == correo]

    titulo("1. el envío deja el Message-ID de cada pregunta")
    _callado(enviar.main, N, dry_run=False)
    envio = {e["Correo"].lower(): e["MessageId"] for e in datos.log.leer(sid, flujo=datos.TESTS, item=str(N),
                                                                         evento="envio")}
    check("una pregunta por alumno, cada una con su Message-ID",
          sorted(envio) == sorted(c for _, c, _ in ALUMNOS) and all(envio.values()), envio)

    # Lo que llegó: tres respuestas sin leer, una que alguien abrió en Gmail,
    # una desde otra dirección por el hilo, una sin hilo desde otra dirección,
    # un boletín que nombra «Control 2», ruido leído y una leída sin alumno.
    ana = buz.agregar("Ana Soto <ana@alumnos.test>", "Re: Control 2: Logit anidado", "Respuesta de Ana, leída en Gmail.",
                      in_reply_to=envio["ana@alumnos.test"], referencias=envio["ana@alumnos.test"], leido=True)
    bruno = buz.agregar("bruno@alumnos.test", "Re: Control 2: Logit anidado", "Respuesta de Bruno.",
                        in_reply_to=envio["bruno@alumnos.test"])
    carla = buz.agregar("carla@alumnos.test", "otro asunto", "Respuesta de Carla, con el asunto cambiado.",
                        in_reply_to=envio["carla@alumnos.test"])
    diego = buz.agregar("diego@alumnos.test", "Re: Control 2", "Respuesta de Diego.",
                        in_reply_to=envio["diego@alumnos.test"])
    eva = buz.agregar("eva.personal@otro.test", "Re: Control 2", "Respuesta de Eva desde su cuenta personal.",
                      in_reply_to=envio["eva@alumnos.test"])
    pepe = buz.agregar("pepe@otro.test", "Control 2", "Soy Gabriel, escribo desde el correo de mi hermano.")
    boletin = buz.agregar("boletin@noticias.test", "Novedades del Control 2 de calidad", "Suscríbete.")
    ruido = buz.agregar("ana@alumnos.test", "Re: Control 2: Logit anidado", "Una consulta sin hilo, ya leída.", leido=True)
    fabian = buz.agregar("fabian.casa@otro.test", "respuesta", "Respuesta de Fabián desde su casa.",
                         in_reply_to="<algo-que-no-conocemos@otro.test>",
                         referencias=f"{envio['fabian@alumnos.test']} <algo-que-no-conocemos@otro.test>", leido=True)
    antiguo = buz.agregar("ana@alumnos.test", "Re: Control 2: Logit anidado", "De hace un mes, leído.",
                          in_reply_to=envio["ana@alumnos.test"], leido=True,
                          fecha=datetime.now(timezone.utc) - timedelta(days=40))

    titulo("2. chequeo: lista lo que quedaría fuera, sin tocar el buzón")
    marcas = buz.marcas()
    salida = chequeo_()
    f = fuera_json()
    por_mid = {x["message_id"]: x for x in f["fuera"]}
    check("la leída de Ana, el de otra dirección sin hilo, el boletín y la leída de Fabián: nada más",
          set(por_mid) == {ana, pepe, boletin, fabian}, sorted(por_mid))
    check("la de Ana va con su nombre: es suya por el hilo", por_mid.get(ana, {}).get("alumno") == "ana@alumnos.test"
          and por_mid[ana]["nombre"] == "Ana Soto" and por_mid[ana]["leida"], por_mid.get(ana))
    check("la de Fabián calza por References con su envío, pero no con un alumno: sin alumno y leída",
          por_mid.get(fabian, {}).get("alumno") == "" and por_mid[fabian]["leida"], por_mid.get(fabian))
    check("lo que la página muestra: remitente, asunto, fecha y la respuesta",
          por_mid.get(pepe, {}).get("remitente") == "pepe@otro.test" and por_mid[pepe]["asunto"] == "Control 2"
          and por_mid[pepe]["fecha"][:4].isdigit() and "Soy Gabriel" in por_mid[pepe]["respuesta"], por_mid.get(pepe))
    check("el JSON dice que las leídas se revisaron", f["leidas"] == "revisadas" and f["instancia"] == N, f)
    check("la salida las nombra y dice dónde se asignan",
          "Fuera de la evaluación: 4 (3 sin alumno, 1 leídas en Gmail)" in salida
          and "Tests › Evaluar respuestas" in salida and "Ana Soto" in salida and "pepe@otro.test" in salida, salida[-900:])
    check("cuenta como a evaluar solo las sin leer de alumnos (Bruno, Carla, Diego, Eva)",
          re.search(r"SE VAN A EVALUAR\s+4", salida) is not None, salida[-900:])
    check("chequeo no marca nada", buz.marcas() == marcas and not any(r[0] == "store" for r in buz.registro))
    check("las leídas se buscan con el buzón en solo lectura",
          all(r[2] for r in buz.registro if r[0] == "search" and r[1].startswith("SEEN")), buz.registro)
    primer = min(datetime.fromisoformat(e["Timestamp"]).date()
                 for e in datos.log.leer(sid, flujo=datos.TESTS, item=str(N), evento="envio"))
    esperado = f"SEEN SINCE {lectura._fecha_imap(primer - timedelta(days=1))}"
    check("desde el día antes del primer envío, con el mes en inglés", ("search", esperado, True) in buz.registro,
          [r for r in buz.registro if r[0] == "search"])
    check("de lo leído, primero las cabeceras; el correo entero, solo si responde al envío",
          buz.bajados(ruido) == {"cabeceras"} and buz.bajados(ana) == {"cabeceras", "entero"},
          (buz.bajados(ruido), buz.bajados(ana)))
    check("lo leído hace más de un mes ni se mira", antiguo not in por_mid and buz.bajados(antiguo) == set())

    titulo("3. simular: las leídas sin asignar no entran; la lista queda igual")
    buzon.ruta_fuera(N).unlink()
    buz.registro.clear()
    salida = evaluar_(dry_run=True)
    candidatos = json.loads(next((tmp / "tests_semanales" / "cache").glob(f"candidatos_{N}*.json")).read_text("utf-8"))
    check("candidatos: Bruno, Carla, Diego y Eva (por el hilo, aunque escribió de otra dirección)",
          sorted(c["correo"] for c in candidatos)
          == ["bruno@alumnos.test", "carla@alumnos.test", "diego@alumnos.test", "eva@alumnos.test"], candidatos)
    check("ninguno viene asignado a mano ni leído", not any(c["a_mano"] or c["leida"] for c in candidatos))
    check("simular también deja la lista de fuera", set(x["message_id"] for x in fuera_json()["fuera"])
          == {ana, pepe, boletin, fabian})
    check("simular no marca nada", not any(r[0] == "store" for r in buz.registro))

    titulo("4. evaluar de verdad: corrige las sin leer y avisa lo que quedó fuera")
    enviados.clear()
    corregidos.clear()
    salida = evaluar_()
    check("feedback a Bruno, Carla, Diego y Eva (a su dirección del curso), a nadie más",
          sorted(e.lower() for e in enviados)
          == ["bruno@alumnos.test", "carla@alumnos.test", "diego@alumnos.test", "eva@alumnos.test"], enviados)
    check("la de Ana no se corrige sola: alguien la abrió en Gmail", not any("Ana" in c for c in corregidos), corregidos)
    check("quedan leídas las cuatro corregidas", all(buz.leido(m) for m in (bruno, carla, diego, eva)))
    check("lo que no se corrigió queda como estaba: sin leer el de otra dirección y el boletín",
          not buz.leido(pepe) and not buz.leido(boletin))
    check("y nada se marcó con el buzón en solo lectura",
          not any(r[0] == "store" and r[2] for r in buz.registro), [r for r in buz.registro if r[0] == "store"])
    check("la salida avisa las cuatro fuera, con nombre",
          "Fuera de la evaluación: 4" in salida and "Ana Soto" in salida and "leída en Gmail, sin evaluar" in salida,
          salida[-900:])
    check("el sin alumno aparece también en el conteo de siempre", "Sin identificar: 2" in salida, salida[-600:])

    titulo("5. lo que no cuenta como perdido")
    fb_bruno = eventos("evaluacion", "bruno@alumnos.test")[-1]["MessageId"]
    fb_carla = eventos("evaluacion", "carla@alumnos.test")[-1]["MessageId"]
    duda_leida = buz.agregar("bruno@alumnos.test", "Re: Corrección Control 2", "¿Por qué un 2?", in_reply_to=fb_bruno,
                             referencias=f"{envio['bruno@alumnos.test']} {fb_bruno}", leido=True)
    duda = buz.agregar("carla@alumnos.test", "Re: Corrección Control 2", "No entendí la nota.", in_reply_to=fb_carla,
                       referencias=f"{envio['carla@alumnos.test']} {fb_carla}")
    _quitar_message_id_respuesta(tmp, "diego@alumnos.test")
    salida = chequeo_()
    lista = {x["message_id"] for x in fuera_json()["fuera"]}
    check("ni la duda leída de Bruno (la atiende la tutoría) ni la de Diego (su respuesta ya está registrada, "
          "aunque el log antiguo no guardó su Message-ID)", lista == {ana, pepe, boletin, fabian}, lista)
    check("la duda sin leer de Carla sigue sin leer", not buz.leido(duda))

    titulo("6. asignar en la página: entra en la evaluación siguiente")
    asignados.escribir([
        {"Instancia": str(N), "MessageId": ana, "Remitente": "ana@alumnos.test", "Alumno": "ana@alumnos.test"},
        {"Instancia": str(N), "MessageId": pepe.strip("<>"), "Remitente": "pepe@otro.test", "Alumno": "Gabriel@Alumnos.test"},
        {"Instancia": str(N), "MessageId": boletin, "Remitente": "boletin@noticias.test", "Alumno": "ninguno"},
        {"Instancia": str(N), "MessageId": fabian, "Remitente": "fabian.casa@otro.test", "Alumno": "fabian@alumnos.test"},
        {"Instancia": "3", "MessageId": bruno, "Remitente": "bruno@alumnos.test", "Alumno": "carla@alumnos.test"},
    ])
    leidos = asignados.leer(N)
    check("asignados.leer: los de esta instancia, sin ángulos y en minúsculas",
          leidos == {ana.strip("<>"): "ana@alumnos.test", pepe.strip("<>"): "gabriel@alumnos.test",
                     boletin.strip("<>"): "ninguno", fabian.strip("<>"): "fabian@alumnos.test"}, leidos)
    salida = chequeo_()
    check("chequeo: ya nada queda fuera", fuera_json()["fuera"] == [] and "Fuera de la evaluación" not in salida,
          salida[-800:])
    check("chequeo: cuenta las leídas asignadas y las que van a evaluarse",
          "leídas en Gmail, asignadas a mano: 2" in salida and re.search(r"SE VAN A EVALUAR\s+3", salida), salida[-900:])

    buz.registro.clear()
    salida = evaluar_(dry_run=True)
    ruta = max((tmp / "tests_semanales" / "cache").glob(f"candidatos_{N}*.json"), key=lambda p: p.stat().st_mtime)
    candidatos = {c["correo"]: c for c in json.loads(ruta.read_text("utf-8"))}
    check("al simular: Ana, Gabriel y Fabián, marcados como asignados a mano",
          sorted(candidatos) == ["ana@alumnos.test", "fabian@alumnos.test", "gabriel@alumnos.test"]
          and all(c["a_mano"] for c in candidatos.values()), candidatos)
    check("y se sabe cuáles estaban leídas", candidatos["ana@alumnos.test"]["leida"]
          and candidatos["fabian@alumnos.test"]["leida"] and not candidatos["gabriel@alumnos.test"]["leida"])

    enviados.clear()
    corregidos.clear()
    salida = evaluar_(solo={"ana@alumnos.test", "gabriel@alumnos.test"})
    check("evaluar solo las elegidas: feedback a Ana y a Gabriel (a su dirección del curso, no a la de pepe)",
          sorted(e.lower() for e in enviados) == ["ana@alumnos.test", "gabriel@alumnos.test"], enviados)
    check("se corrigió lo que escribieron", any("leída en Gmail" in c for c in corregidos)
          and any("hermano" in c for c in corregidos), corregidos)
    check("la nota queda a nombre de Gabriel", (datos.notas.estado("gabriel@alumnos.test", datos.TESTS, str(N), sid)
                                                or {}).get("Nota"), datos.notas.estado("gabriel@alumnos.test",
                                                                                       datos.TESTS, str(N), sid))
    check("el correo de pepe queda leído; el boletín, sin leer y sin aviso",
          buz.leido(pepe) and not buz.leido(boletin) and "boletin" not in salida, salida[-600:])
    check("la salida dice cuántas leídas entraron y cuántas se descartaron a mano",
          "2 leída(s) en Gmail entran porque se asignaron a mano." in salida
          and "«no es de un alumno»: 1" in salida, salida[:900])
    check("la duda de Carla sigue sin leer", not buz.leido(duda))

    enviados.clear()
    salida = evaluar_()
    check("la siguiente corrida evalúa a Fabián", [e.lower() for e in enviados] == ["fabian@alumnos.test"], enviados)
    enviados.clear()
    salida = evaluar_()
    check("y la siguiente ya no manda nada", enviados == [], enviados)
    check("ni deja nada fuera", fuera_json()["fuera"] == [], fuera_json())
    check("la duda de Carla sigue sin leer para la tutoría; la de Bruno, leída como estaba",
          not buz.leido(duda) and buz.leido(duda_leida))

    titulo("7. si el buzón falla al revisar las leídas, la evaluación sigue")
    nueva = buz.agregar("carla@alumnos.test", "Re: Control 2", "Otra vez yo.", in_reply_to=envio["carla@alumnos.test"])

    def falla(*a, **k):
        raise TimeoutError("el servidor no respondió")
    with patch("modulos.tests.respuestas.buscar_respuestas_leidas", side_effect=falla):
        enviados.clear()
        salida = evaluar_()
    check("avisa que no pudo revisar las leídas", "⚠ No pude revisar las respuestas ya leídas en Gmail: TimeoutError"
          in salida, salida[-600:])
    check("y procesa las sin leer igual (a Carla le llega el «ya respondiste»)",
          [e.lower() for e in enviados] == ["carla@alumnos.test"] and buz.leido(nueva), enviados)
    check("el JSON lo dice", fuera_json()["leidas"].startswith("no se pudieron revisar: TimeoutError"), fuera_json())

    titulo("8. sin envíos con Message-ID no hay con qué buscar entre las leídas")
    from modulos.tests import respuestas
    from modulos.tests.preguntas import cargar_semana
    with patch("modulos.tests.respuestas._envios", return_value=(set(), set(), None)), \
         patch("imaplib.IMAP4_SSL", side_effect=AssertionError("no debía abrir el buzón")):
        check("lista vacía, sin abrir el buzón", respuestas.leidas(cargar_semana(N)) == [])
    with patch("imaplib.IMAP4_SSL", side_effect=AssertionError("no debía abrir el buzón")):
        lectura.marcar_leidos([f"{lectura.PREFIJO_LEIDO}3", f"{lectura.PREFIJO_LEIDO}4"])
        check("marcar_leidos salta las que vienen de las leídas, sin abrir el buzón", True)
    check("_fecha_imap no depende del idioma del sistema",
          lectura._fecha_imap(datetime(2026, 3, 2)) == "02-Mar-2026")

    titulo("9. la página escribe el CSV que lee asignados.py")
    if shutil.which("node"):
        previo = asignados.ruta().read_text(encoding="utf-8")
        cambios = [{"messageId": ana, "remitente": "ana@alumnos.test", "alumno": ""},
                   {"messageId": "<nuevo-1@otro.test>", "remitente": "x, y@otro.test", "alumno": "carla@alumnos.test"},
                   {"messageId": boletin, "remitente": "boletin@noticias.test", "alumno": "ninguno"}]
        with tempfile.TemporaryDirectory() as t:
            cruce = Path(t) / "cruce.json"
            salida_csv = Path(t) / "asignados.csv"
            cruce.write_text(json.dumps({"previo": previo, "instancia": N, "cambios": cambios, "salida": str(salida_csv),
                                         "leido_python": asignados.leer(N)}, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-fuera.mjs"), str(cruce)],
                               capture_output=True, text=True, encoding="utf-8")
            for linea in (r.stdout or "").splitlines():
                estado, _, nombre = linea.partition("\t")
                check(f"fuera.js: {nombre}", estado == "OK", linea)
            if r.returncode and not r.stdout:
                check("probar-fuera.mjs corre", False, r.stderr[-400:])
            if salida_csv.exists():
                shutil.copy(salida_csv, asignados.ruta())
                leidos = asignados.leer(N)
                check("asignados.leer lee lo que escribió la página: quitó a Ana, agregó la nueva, dejó el resto",
                      leidos == {pepe.strip("<>"): "gabriel@alumnos.test", boletin.strip("<>"): "ninguno",
                                 fabian.strip("<>"): "fabian@alumnos.test", "nuevo-1@otro.test": "carla@alumnos.test"},
                      leidos)
                check("y la fila de otra instancia sigue", asignados.leer(3) == {bruno.strip("<>"): "carla@alumnos.test"})
            else:
                check("probar-fuera.mjs escribió el CSV", False, r.stderr[-400:])
    else:
        print("  (sin node en el PATH: no se prueba fuera.js)")

sys.exit(resultado())
