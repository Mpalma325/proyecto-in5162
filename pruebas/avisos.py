"""
Los avisos sobre alumnos y preguntas que no bloquean nada.

1. Reconocer un rebote (modulos/mail/rebotes.py): Gmail, Outlook, Postfix y
   Exim; un aviso de demora, un acuse de lectura o una respuesta no lo son.
2. buscar_rebotes con un buzón falso: solo lectura, con PEEK, sin marcar nada,
   y el correo entero solo de los que parecen rebote.
3. La lectura de respuestas salta los rebotes, aunque cuelguen del hilo.
4. modulos/rebotes.py sobre una copia de la plantilla: guarda solo los de
   alumnos, acumula, se va al corregir la dirección y nunca hace fallar al
   trabajo. Tareas deja su propio archivo (recolectar).
5. Preguntas repetidas entre instancias: aviso en la validación de Python.
6. El grupo de quien ya recibió un test no cambia: grupos_cambiados,
   con_grupos y la subida desde el PC (modulos/web/subir.py).
7. Las gemelas de la página dan lo mismo (web/scripts/probar-avisos.mjs).

Todo sin red: el buzón es falso y no se manda ningún correo.
"""

import contextlib
import csv
import email
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, ".")
sys.path.insert(0, "pruebas")
from comun import check, resultado, semestre_desechable, titulo  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
CREDS = {"remitente": "curso@correo.test", "password": "x"}


# ---------------------------------------------------------------- correos de muestra

def gmail(correo, fecha="Mon, 23 Nov 2026 10:00:00 -0300", accion="failed", estado="5.1.1", asunto="Failure"):
    """El rebote de Gmail: cuelga del hilo del envío y trae el informe y el original."""
    return f"""From: Mail Delivery Subsystem <mailer-daemon@googlemail.com>
To: curso@correo.test
Subject: Delivery Status Notification ({asunto})
Date: {fecha}
Message-ID: <rebote-{correo}@mx.google.com>
In-Reply-To: <envio-1@in5162.local>
References: <envio-1@in5162.local>
MIME-Version: 1.0
Content-Type: multipart/report; boundary="b1"; report-type=delivery-status

--b1
Content-Type: text/plain; charset="UTF-8"

No se encontro la direccion.

--b1
Content-Type: message/delivery-status

Reporting-MTA: dns; googlemail.com
Arrival-Date: Mon, 23 Nov 2026 05:00:00 -0800 (PST)

Final-Recipient: rfc822; {correo}
Action: {accion}
Status: {estado}
Diagnostic-Code: smtp; 550-5.1.1 The email account that you tried to reach does
 not exist.

--b1
Content-Type: message/rfc822

From: Curso <curso@correo.test>
To: {correo}
Subject: Control 2: Costos
Message-ID: <envio-1@in5162.local>

Hola.
--b1--
"""


OUTLOOK = """From: postmaster@outlook.com
To: curso@correo.test
Subject: Undeliverable: Control 2: Costos
Date: Tue, 24 Nov 2026 09:30:00 +0000
MIME-Version: 1.0
Content-Type: multipart/report; report-type=delivery-status; boundary="b2"

--b2
Content-Type: text/plain

Delivery has failed to these recipients or groups.

--b2
Content-Type: message/delivery-status

Reporting-MTA: dns;AM0PR01MB1234.prod.outlook.com
Arrival-Date: Tue, 24 Nov 2026 09:29:58 +0000

Original-Recipient: rfc822;Bruno.Diaz@Ejemplo.cl
Final-Recipient: rfc822;Bruno.Diaz@Ejemplo.cl
Action: failed
Status: 5.1.10
Diagnostic-Code: smtp;550 5.1.10 RESOLVER.ADR.RecipientNotFound; Recipient not found

--b2
Content-Type: text/rfc822-headers

From: Curso <curso@correo.test>
To: Bruno.Diaz@Ejemplo.cl
Subject: Control 2: Costos

--b2--
"""

# Postfix: un destinatario falló y otro solo se demora.
POSTFIX = """From: MAILER-DAEMON@mx.ejemplo.cl (Mail Delivery System)
To: curso@correo.test
Subject: Undelivered Mail Returned to Sender
Date: Wed, 25 Nov 2026 08:00:00 -0300
MIME-Version: 1.0
Content-Type: multipart/report; report-type=delivery-status; boundary="b3"

--b3
Content-Type: text/plain

This is the mail system at host mx.ejemplo.cl.

--b3
Content-Type: message/delivery-status

Reporting-MTA: dns; mx.ejemplo.cl

Final-Recipient: rfc822; carla.munoz@ejemplo.cl
Original-Recipient: rfc822;carla.munoz@ejemplo.cl
Action: failed
Status: 5.1.1

Final-Recipient: rfc822; dario@ejemplo.cl
Action: delayed
Status: 4.4.1

--b3--
"""

# Exim: sin informe, con X-Failed-Recipients.
EXIM = """From: Mail Delivery System <Mailer-Daemon@mx.ejemplo.cl>
To: curso@correo.test
Subject: Mail delivery failed: returning message to sender
Date: Wed, 25 Nov 2026 09:00:00 -0300
X-Failed-Recipients: dario@ejemplo.cl
Content-Type: text/plain

A message that you sent could not be delivered.
"""

# Sin informe ni cabecera: solo las cabeceras del original.
SOLO_ORIGINAL = """From: postmaster@ejemplo.cl
To: curso@correo.test
Subject: Undeliverable: Control 2
Date: Wed, 25 Nov 2026 10:00:00 -0300
MIME-Version: 1.0
Content-Type: multipart/mixed; boundary="b4"

--b4
Content-Type: text/plain

No se pudo entregar.

--b4
Content-Type: text/rfc822-headers

From: Curso <curso@correo.test>
To: Elena Soto <Elena@Ejemplo.cl>
Subject: Control 2: Costos

--b4--
"""

ACUSE = """From: Ana Perez <ana.perez@ejemplo.cl>
To: curso@correo.test
Subject: Leido: Control 2: Costos
Date: Mon, 23 Nov 2026 11:00:00 -0300
MIME-Version: 1.0
Content-Type: multipart/report; report-type=disposition-notification; boundary="b5"

--b5
Content-Type: text/plain

Se leyo el mensaje.

--b5--
"""

RESPUESTA = """From: Ana Perez <ana.perez@ejemplo.cl>
To: curso@correo.test
Subject: Re: Control 2: Costos
Date: Mon, 23 Nov 2026 12:00:00 -0300
Message-ID: <respuesta-ana@correo.test>
In-Reply-To: <envio-1@in5162.local>
References: <envio-1@in5162.local>
Content-Type: text/plain; charset="UTF-8"

El costo marginal es lo que cuesta producir una unidad mas.
"""

EN_CASTELLANO = """From: Sistema de correo <avisos@ejemplo.cl>
To: curso@correo.test
Subject: =?UTF-8?Q?Notificaci=C3=B3n_de_estado_de_entrega_=28error=29?=
Content-Type: text/plain

No se pudo entregar.
"""

RFC2231 = """From: avisos@ejemplo.cl
Subject: Aviso
Content-Type: multipart/report; report-type*=us-ascii''delivery-status; boundary="b6"

--b6--
"""


def msg(texto):
    return email.message_from_bytes(texto.encode("utf-8"))


class BuzonFalso:
    """Un IMAP falso. Se usa como imaplib.IMAP4_SSL: llamarlo devuelve el mismo buzón.

    Anota cada llamada; `leidos` son los índices (desde 1) con la marca de leído.
    """

    def __init__(self, correos, leidos=()):
        self.correos = [c.encode("utf-8") if isinstance(c, str) else c for c in correos]
        self.leidos = set(leidos)
        self.llamadas = []

    def __call__(self, *a, **k):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def login(self, *a):
        return "OK", [b""]

    def select(self, buzon="INBOX", readonly=False):
        self.llamadas.append(("select", readonly))
        return "OK", [str(len(self.correos)).encode()]

    def search(self, charset, criterio):
        self.llamadas.append(("search", criterio))
        ids = range(1, len(self.correos) + 1)
        if criterio.startswith("UNSEEN"):
            ids = [i for i in ids if i not in self.leidos]
        elif criterio.startswith("SEEN"):
            ids = [i for i in ids if i in self.leidos]
        return "OK", [" ".join(map(str, ids)).encode()]

    def fetch(self, ids, que):
        self.llamadas.append(("fetch", ids, que))
        salida = []
        for i in (ids if isinstance(ids, bytes) else str(ids).encode()).split(b","):
            crudo = self.correos[int(i) - 1]
            campos = re.search(r"HEADER\.FIELDS \(([^)]*)\)", que)
            if campos:
                pedidos = campos.group(1).lower().split()
                m = email.message_from_bytes(crudo)
                cab = ("".join(f"{k}: {v}\r\n" for k, v in m.items() if k.lower() in pedidos) + "\r\n").encode()
                salida += [(i + b" (BODY[HEADER.FIELDS] {%d}" % len(cab), cab), b")"]
            else:
                salida += [(i + b" (BODY[] {%d}" % len(crudo), crudo), b")"]
        return "OK", salida

    def store(self, *a):
        self.llamadas.append(("store",) + a)
        return "OK", []

    def completos(self):
        """Los ids que se bajaron enteros."""
        return [ll[1] for ll in self.llamadas if ll[0] == "fetch" and "HEADER" not in ll[2]]


# ---------------------------------------------------------------- 1. reconocer un rebote
titulo("1. reconocer un rebote")
from modulos import mail  # noqa: E402
from modulos.mail import lectura  # noqa: E402
from modulos.mail import rebotes as R  # noqa: E402

r = R.leer_rebote(msg(gmail("Ana.Perez@Ejemplo.cl")))
check("Gmail: la dirección en minúsculas, la fecha en UTC, el asunto del original y el motivo",
      r == {"direcciones": ["ana.perez@ejemplo.cl"], "fecha": "2026-11-23T13:00:00+00:00",
            "asunto": "Control 2: Costos",
            "motivo": "smtp; 550-5.1.1 The email account that you tried to reach does not exist.",
            "message_id": "<rebote-Ana.Perez@Ejemplo.cl@mx.google.com>"}, r)
r = R.leer_rebote(msg(OUTLOOK))
check("Outlook (postmaster, Original-Recipient y Final-Recipient iguales): una dirección",
      r and r["direcciones"] == ["bruno.diaz@ejemplo.cl"] and r["asunto"] == "Control 2: Costos"
      and r["motivo"].startswith("smtp;550 5.1.10"), r)
r = R.leer_rebote(msg(POSTFIX))
check("Postfix con dos destinatarios: solo el que falló, no el que se demora",
      r and r["direcciones"] == ["carla.munoz@ejemplo.cl"] and r["motivo"] == "5.1.1", r)
check("un aviso de demora de Gmail parece rebote, pero no dice ninguna dirección fallida",
      R.es_rebote(msg(gmail("ana.perez@ejemplo.cl", accion="delayed", estado="4.4.1", asunto="Delay")))
      and R.leer_rebote(msg(gmail("ana.perez@ejemplo.cl", accion="delayed", estado="4.4.1", asunto="Delay"))) is None)
check("Exim sin informe: la cabecera X-Failed-Recipients",
      R.direcciones_fallidas(msg(EXIM)) == (["dario@ejemplo.cl"], ""), R.direcciones_fallidas(msg(EXIM)))
check("sin informe ni cabecera: el destinatario del original",
      R.direcciones_fallidas(msg(SOLO_ORIGINAL)) == (["elena@ejemplo.cl"], ""), R.direcciones_fallidas(msg(SOLO_ORIGINAL)))
check("un acuse de lectura (multipart/report de otro tipo) no es rebote", not R.es_rebote(msg(ACUSE)))
check("una respuesta del alumno en el mismo hilo no es rebote", not R.es_rebote(msg(RESPUESTA)))
check("el asunto en castellano, codificado, también se reconoce", R.es_rebote(msg(EN_CASTELLANO)))
check("report-type con la codificación de RFC 2231 también", R.es_rebote(msg(RFC2231)))
check("basta con las tres cabeceras (lo que se baja primero)",
      R.es_rebote(msg("From: MAILER-DAEMON@googlemail.com\r\nSubject: x\r\n\r\n"))
      and R.es_rebote(msg("From: alguien@x.cl\r\nSubject: Undeliverable: Control 2\r\n\r\n"))
      and not R.es_rebote(msg("From: alguien@x.cl\r\nSubject: Re: Control 2\r\n\r\n")))

# ---------------------------------------------------------------- 2. buscar_rebotes
titulo("2. buscar_rebotes: solo lectura, sin marcar nada")
mail.configurar(lambda: CREDS)
buzon = BuzonFalso([RESPUESTA, gmail("ana.perez@ejemplo.cl"), ACUSE, OUTLOOK,
                    gmail("ana.perez@ejemplo.cl", accion="delayed", estado="4.4.1", asunto="Delay"),
                    gmail("curso@correo.test")], leidos={1, 2})
with patch("imaplib.IMAP4_SSL", buzon):
    hallados = mail.buscar_rebotes(date(2026, 11, 19))
check("los dos rebotes, del más antiguo al más nuevo",
      [h["direcciones"] for h in hallados] == [["ana.perez@ejemplo.cl"], ["bruno.diaz@ejemplo.cl"]], hallados)
check("busca leídos y no leídos desde ese día", ("search", "SINCE 19-Nov-2026") in buzon.llamadas, buzon.llamadas)
check("abre el buzón en solo lectura", ("select", True) in buzon.llamadas and ("select", False) not in buzon.llamadas,
      buzon.llamadas)
check("no marca nada", not any(ll[0] == "store" for ll in buzon.llamadas), buzon.llamadas)
check("todo con PEEK", all("PEEK" in ll[2] for ll in buzon.llamadas if ll[0] == "fetch"), buzon.llamadas)
check("baja entero solo lo que parece rebote (ni la respuesta ni el acuse)",
      buzon.completos() == [b"2", b"4", b"5", b"6"], buzon.completos())
check("la dirección de la cuenta del curso no cuenta como fallida",
      all("curso@correo.test" not in h["direcciones"] for h in hallados))

# ---------------------------------------------------------------- 3. la lectura salta los rebotes
titulo("3. un rebote no pasa por la respuesta del alumno")
with patch("imaplib.IMAP4_SSL", BuzonFalso([RESPUESTA, gmail("ana.perez@ejemplo.cl")])):
    sin_leer = lectura.buscar_no_leidos()
check("buscar_no_leidos: solo la respuesta", [c["remitente"] for c in sin_leer] == ["ana.perez@ejemplo.cl"],
      [c["remitente"] for c in sin_leer])
with patch("imaplib.IMAP4_SSL", BuzonFalso([RESPUESTA, gmail("ana.perez@ejemplo.cl")], leidos={1, 2})):
    leidas = lectura.buscar_leidos(lambda c: True)
check("buscar_leidos: solo la respuesta", [c["remitente"] for c in leidas] == ["ana.perez@ejemplo.cl"],
      [c["remitente"] for c in leidas])
with patch("imaplib.IMAP4_SSL", BuzonFalso([RESPUESTA, gmail("ana.perez@ejemplo.cl")])):
    hilo = lectura.buscar_respuestas(["<envio-1@in5162.local>"])
check("buscar_respuestas (Tareas): el rebote cuelga del hilo, pero no entra",
      [c["remitente"] for c in hilo.get("<envio-1@in5162.local>", [])] == ["ana.perez@ejemplo.cl"], hilo)


# ---------------------------------------------------------------- 4 a 7, sobre la plantilla
def escribir_alumnos(tmp, filas):
    with (tmp / "alumnos.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Nombre", "Correo", "Grupo"])
        w.writerows(filas)


def callado(funcion, *a, **k):
    salida = io.StringIO()
    with contextlib.redirect_stdout(salida):
        valor = funcion(*a, **k)
    return valor, salida.getvalue()


def json_de(p):
    return json.loads(p.read_text(encoding="utf-8"))["rebotes"]


ALUMNOS = [("Ana Pérez Soto", "ana.perez@ejemplo.cl", ""), ("Bruno Díaz Rojas", "Bruno.Diaz@ejemplo.cl", ""),
           ("Carla Muñoz Vega", "carla.munoz@ejemplo.cl", ""), ("Darío Vera Lagos", "dario@ejemplo.cl", "")]

with semestre_desechable(base="_template", sid="_tmp_avisos") as (sid, tmp):
    from modulos import datos, rebotes
    from modulos import mail as mail2
    mail2.configurar(lambda: CREDS)
    escribir_alumnos(tmp, ALUMNOS)
    archivo = rebotes.ruta("tests")

    titulo("4. el aviso de rebote en Inicio (modulos/rebotes.py)")
    sin_abrir = BuzonFalso([gmail("ana.perez@ejemplo.cl")])
    with patch("imaplib.IMAP4_SSL", sin_abrir):
        lista, _ = callado(rebotes.revisar, "tests")
    check("sin envíos no abre el buzón ni crea el archivo",
          lista == [] and sin_abrir.llamadas == [] and not archivo.exists(), (lista, sin_abrir.llamadas))

    datos.notas.marcar_enviado("ana.perez@ejemplo.cl", datos.TESTS, "1", cuando="2026-11-20T10:15:00-03:00")
    datos.notas.marcar_enviado("bruno.diaz@ejemplo.cl", datos.TESTS, "1", cuando="2026-11-21T10:15:00-03:00")
    buzon = BuzonFalso([RESPUESTA, gmail("ana.perez@ejemplo.cl"), gmail("nadie@ejemplo.cl"),
                        gmail("carla.munoz@ejemplo.cl", accion="delayed", estado="4.4.1", asunto="Delay")])
    with patch("imaplib.IMAP4_SSL", buzon):
        lista, impreso = callado(rebotes.revisar, "tests")
    check("guarda solo el de una dirección de alumnos.csv, con el nombre de la lista",
          [(r["correo"], r["nombre"]) for r in (lista or [])] == [("ana.perez@ejemplo.cl", "Ana Pérez Soto")], lista)
    check("busca desde el día antes del primer envío", ("search", "SINCE 19-Nov-2026") in buzon.llamadas,
          buzon.llamadas)
    check("el archivo del flujo queda con lo mismo", archivo.exists() and json_de(archivo) == lista,
          archivo.exists() and archivo.read_text(encoding="utf-8"))
    check("con la fecha, el asunto del envío y el motivo",
          lista and lista[0]["fecha"] == "2026-11-23T13:00:00+00:00" and lista[0]["asunto"] == "Control 2: Costos"
          and lista[0]["motivo"].startswith("smtp; 550"), lista)
    check("y lo dice en la salida del trabajo",
          "El correo de Ana Pérez Soto (ana.perez@ejemplo.cl) rebota: corrígelo en Alumnos." in impreso, impreso)

    # El de Ana se archivó en Gmail; llega uno de Bruno (con mayúsculas en alumnos.csv).
    with patch("imaplib.IMAP4_SSL", BuzonFalso([OUTLOOK])):
        lista, impreso = callado(rebotes.revisar, "tests")
    check("acumula: el de Ana sigue aunque ya no esté en el buzón; el más reciente primero",
          [r["correo"] for r in (lista or [])] == ["bruno.diaz@ejemplo.cl", "ana.perez@ejemplo.cl"], lista)
    check("«2 correos de alumnos rebotan»", "2 correos de alumnos rebotan" in impreso, impreso)
    antes = os.stat(archivo).st_mtime_ns, archivo.read_bytes()
    with patch("imaplib.IMAP4_SSL", BuzonFalso([OUTLOOK])):
        callado(rebotes.revisar, "tests")
    check("si no cambió nada, no reescribe el archivo (no dispara el recálculo del panel)",
          (os.stat(archivo).st_mtime_ns, archivo.read_bytes()) == antes)

    escribir_alumnos(tmp, [("Ana Pérez Soto", "ana.perez.soto@ejemplo.cl", "")] + ALUMNOS[1:])
    with patch("imaplib.IMAP4_SSL", BuzonFalso([])):
        lista, _ = callado(rebotes.revisar, "tests")
    check("al corregir la dirección de Ana, su aviso se va",
          [r["correo"] for r in (lista or [])] == ["bruno.diaz@ejemplo.cl"] and json_de(archivo) == lista, lista)
    check("vigentes filtra con la lista de hoy (lo mismo hace Inicio al dibujar)",
          rebotes.vigentes(json_de(archivo), [{"Nombre": "Otro", "Correo": "otro@x.cl"}]) == [])

    guardado = archivo.read_bytes()
    with patch("imaplib.IMAP4_SSL", side_effect=OSError("sin conexión")):
        lista, impreso = callado(rebotes.revisar, "tests")
    check("si el buzón no responde: None, una línea de aviso y el archivo como estaba",
          lista is None and "No pude revisar si rebotó algún correo" in impreso and archivo.read_bytes() == guardado,
          (lista, impreso))

    titulo("4b. Tareas deja su propio archivo, desde recolectar")
    from modulos.tareas import recolectar
    mail2.configurar(lambda: CREDS)
    with patch("imaplib.IMAP4_SSL", BuzonFalso([POSTFIX])):
        _, impreso = callado(recolectar.main, "T1")
    en_tareas = rebotes.leer("tareas")
    check("recolectar revisa los rebotes antes de buscar respuestas",
          [r["correo"] for r in en_tareas] == ["carla.munoz@ejemplo.cl"] and rebotes.ruta("tareas").parent.name == "cache"
          and rebotes.ruta("tareas").parent.parent.name == "tareas", (en_tareas, impreso))
    check("y no toca el de Tests", [r["correo"] for r in rebotes.leer("tests")] == ["bruno.diaz@ejemplo.cl"])

    # ------------------------------------------------------------ 5. preguntas repetidas
    titulo("5. la misma pregunta en dos instancias: aviso, no bloqueo")
    from modulos.tests import preguntas as P
    largo = ("Describe con un ejemplo propio cómo cambia el equilibrio del mercado cuando sube el precio "
             "de un insumo clave para la industria.")
    cabecera = ["Instancia", "Tipo", "Numero", "Estado", "Envio", "Cierre", "Revision", "Tema", "Fecha de Entrega",
                "Control P1", "Control P2", "Control P3", "Control Pauta P1", "Control Pauta P2", "Control Pauta P3",
                "Tratamiento P1", "Tratamiento P2", "Tratamiento P3",
                "Tratamiento Pauta P1", "Tratamiento Pauta P2", "Tratamiento Pauta P3"]

    def fila(i, tipo, numero, control=(), tratamiento=()):
        c = list(control) + [""] * (3 - len(control))
        t = list(tratamiento) + [""] * (3 - len(tratamiento))
        return [str(i), tipo, str(numero), "", "", "", "", f"Tema {i}", ""] + c + ["", "", ""] + t + ["", "", ""]

    filas_preguntas = [
        fila(1, "Control", 1, ["¿Qué es el costo marginal?"], ["¿Qué es el costo marginal?"]),
        fila(2, "Control", 2, ["Explica la elasticidad.", largo]),
        fila(3, "Control", 3, ["que es el COSTO  marginal"]),
        fila(4, "Test", 1, ["Otra cosa."], ["Una más.", "explica la elasticidad"]),
        fila(5, "Control", 4, [largo]),
        fila(6, "Control", 5, [largo.upper()]),
    ]
    destino = P.config.PREGUNTAS_CSV
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(cabecera)
        w.writerows(filas_preguntas)
    texto_nuevo = destino.read_text(encoding="utf-8")
    esperado = ["Control 1 y Control 3 repiten una pregunta: «¿Qué es el costo marginal?»",
                "Control 2 y Test 1 repiten una pregunta: «Explica la elasticidad.»",
                f"Control 2, Control 4 y Control 5 repiten una pregunta: «{largo[:80].rstrip()}…»"]
    leido = P.leer_archivo()
    check("leer_archivo lo pone en problemas (dentro de una instancia no cuenta)",
          [p for p in leido.problemas if "repiten" in p] == esperado, leido.problemas)
    check("las seis instancias se siguen usando", sorted(leido.filas) == [1, 2, 3, 4, 5, 6])
    avisos = []
    info = P.cargar_semana(3, avisos=avisos)
    check("cargar_semana avisa y carga la instancia igual",
          info.nombre == "Control 3" and "  ⚠ preguntas.csv: Control 1 y Control 3 repiten una pregunta: "
          "«¿Qué es el costo marginal?»" in avisos, (info.nombre, avisos))
    legado = {1: {"Control P1": "¿Qué es X?"}, 3: {"Tratamiento P2": "¿que es x"}}
    check("en el formato antiguo, «Semana 1 y Semana 3»",
          P.preguntas_repetidas(legado, legado=True) == ["Semana 1 y Semana 3 repiten una pregunta: «¿Qué es X?»"],
          P.preguntas_repetidas(legado, legado=True))
    check("sin repeticiones no hay aviso",
          P.preguntas_repetidas({1: {"Control P1": "A"}, 2: {"Control P1": "B"}}) == [])

    # ------------------------------------------------------------ 6. grupos
    titulo("6. el grupo de quien ya recibió un test no cambia")
    from modulos.datos import alumnos as A
    antes_g = [{"Nombre": "Ana", "Correo": "a@x.cl", "Grupo": "control"},
               {"Nombre": "Bruno", "Correo": "b@x.cl", "Grupo": ""},
               {"Nombre": "Carla", "Correo": "c@x.cl", "Grupo": "tratamiento"},
               {"Nombre": "Eva", "Correo": "e@x.cl", "Grupo": "tratamiento"}]
    despues_g = [{"Nombre": "Ana", "Correo": " A@x.cl", "Grupo": "Tratamiento"},
                 {"Nombre": "Bruno", "Correo": "b@x.cl", "Grupo": "control"},
                 {"Nombre": "Carla", "Correo": "c@x.cl", "Grupo": "control"},
                 {"Nombre": "", "Correo": "e@x.cl", "Grupo": ""},
                 {"Nombre": "Darío", "Correo": "d@x.cl", "Grupo": "tratamiento"}]
    notas_g = [{"Correo": "a@x.cl", "Flujo": "test", "Item": "1", "Enviado": "2026-11-20T10:15:00-03:00"},
               {"Correo": "b@x.cl", "Flujo": "test", "Item": "1", "Enviado": "2026-11-20T10:15:00-03:00"},
               {"Correo": "c@x.cl", "Flujo": "tarea", "Item": "T1", "Enviado": "2026-11-20T10:15:00-03:00"},
               {"Correo": "e@x.cl", "Flujo": "test", "Item": "1", "Enviado": "2026-11-20T10:15:00-03:00"},
               {"Correo": "d@x.cl", "Flujo": "test", "Item": "1", "Enviado": ""}]
    cambiados = A.grupos_cambiados(antes_g, despues_g, notas_g)
    check("Ana y Eva no pueden cambiar; vacío es control; una tarea no fija el grupo; Darío es nuevo",
          cambiados == ["Ana (a@x.cl, control → tratamiento)", "e@x.cl (e@x.cl, tratamiento → control)"], cambiados)
    check("el texto, en singular y en plural",
          A.texto_grupos_cambiados(cambiados[:1]) == "Ya recibió un test y su grupo no se cambia: "
          "Ana (a@x.cl, control → tratamiento)."
          and A.texto_grupos_cambiados(cambiados).startswith("Ya recibieron un test y su grupo no se cambia: Ana"))

    escribir_alumnos(tmp, ALUMNOS)
    for correo in ("carla.munoz@ejemplo.cl", "dario@ejemplo.cl"):
        datos.notas.marcar_enviado(correo, datos.TAREAS, "T1", cuando="2026-11-20T10:15:00-03:00")
    filas_g, nuevos = A.con_grupos(7)
    grupos = {f["Correo"].strip().lower(): f["Grupo"] for f in filas_g}
    check("con_grupos: quien recibió un test sin grupo queda en control (lo recibió así)",
          grupos["ana.perez@ejemplo.cl"] == "control" and grupos["bruno.diaz@ejemplo.cl"] == "control", grupos)
    check("y se reparten los demás (una tarea no cuenta)",
          sorted([grupos["carla.munoz@ejemplo.cl"], grupos["dario@ejemplo.cl"]]) == ["control", "tratamiento"]
          and nuevos == 4, (grupos, nuevos))

    titulo("6b. subir alumnos.csv desde el PC respeta la misma regla")
    from modulos.web import subir

    def csv_bytes(filas, columnas=("Nombre", "Correo", "Grupo")):
        s = io.StringIO()
        w = csv.writer(s)
        w.writerow(columnas)
        w.writerows(filas)
        return s.getvalue().encode("utf-8")

    nube_alumnos = csv_bytes([("Ana Pérez Soto", "ana.perez@ejemplo.cl", "control"),
                              ("Bruno Díaz Rojas", "bruno.diaz@ejemplo.cl", "tratamiento")])
    nube_notas = csv_bytes([("ana.perez@ejemplo.cl", "test", "1", "2026-11-20T10:15:00-03:00")],
                           ("Correo", "Flujo", "Item", "Enviado"))

    def pedir_falso(notas=nube_notas, codigo=404):
        llamadas = []

        def pedir(metodo, ruta, token, cuerpo=None, extra=None, tipo=None):
            llamadas.append((metodo, ruta))
            if ruta.endswith("/notas.csv"):
                if notas is None:
                    raise urllib.error.HTTPError(ruta, codigo, "no", {}, None)
                return notas
            if ruta.endswith("/alumnos.csv"):
                return nube_alumnos
            raise AssertionError(f"no debía pedir {metodo} {ruta}")
        return pedir, llamadas

    def subir_alumnos(local, **pedido):
        (tmp / "alumnos.csv").write_bytes(local)
        pedir, llamadas = pedir_falso(**pedido)
        nube = {"alumnos.csv": "etag-viejo"}
        with patch.object(subir, "_pedir", pedir), patch.object(subir, "_archivos_de", lambda s: [tmp / "alumnos.csv"]):
            r, _ = callado(subir._subir_carpeta, sid, "token", nube, forzar=True, simular=True)
        return r, llamadas

    r, llamadas = subir_alumnos(csv_bytes([("Ana Pérez Soto", "ana.perez@ejemplo.cl", "tratamiento"),
                                           ("Bruno Díaz Rojas", "bruno.diaz@ejemplo.cl", "control")]))
    check("ni con --forzar sube un alumnos.csv que le cambia el grupo a Ana (Bruno no ha recibido nada)",
          r["fallidos"] == ["alumnos.csv (Ya recibió un test y su grupo no se cambia: "
                            "Ana Pérez Soto (ana.perez@ejemplo.cl, control → tratamiento).)"]
          and r["reemplazados"] == [], r)
    check("lee notas.csv y alumnos.csv de la nube, sin escribir nada",
          all(m == "GET" for m, _ in llamadas) and len(llamadas) == 2, llamadas)
    r, _ = subir_alumnos(csv_bytes([("Ana María Pérez Soto", "ana.perez@ejemplo.cl", ""),
                                    ("Bruno Díaz Rojas", "bruno.diaz@ejemplo.cl", "control")]))
    check("cambiar otra cosa (y vacío, que es control) sí se sube", r["reemplazados"] == ["alumnos.csv"], r)
    r, _ = subir_alumnos(csv_bytes([("Ana Pérez Soto", "ana.perez@ejemplo.cl", "tratamiento")]), notas=None)
    check("sin notas.csv en la nube no se ha enviado nada: se sube", r["reemplazados"] == ["alumnos.csv"], r)
    r, _ = subir_alumnos(csv_bytes([("Ana Pérez Soto", "ana.perez@ejemplo.cl", "tratamiento")]), notas=None, codigo=500)
    check("si la nube falla, no se sube y lo dice",
          r["fallidos"] == ["alumnos.csv (no pude revisar los grupos en la nube: 500)"], r)

    # ------------------------------------------------------------ 7. gemelas
    titulo("7. las gemelas de la página dan lo mismo")
    from modulos.datos import _csv
    from modulos.semestre import configuracion as Cf
    from modulos.tareas import alumnos as TA
    # Los grupos (grupos.js): sin la clave, una lista, una vacía, nombres raros y más de 50.
    confs_g = [None, {"revision": "auto"}, {"grupos": ["Azul", "  Verde   claro ", "", "Rojo"]},
               {"grupos": []}, {"grupos": "Azul"}, {"grupos": [f"Equipo {i}" for i in range(55)]},
               {"grupos": ["x" * 60, 7, None, "Ñandú 🦆"]}]
    antes_n = [{"Nombre": "Ana", "Correo": "a@x.cl", "Grupo": "g1"},
               {"Nombre": "Eva", "Correo": "e@x.cl", "Grupo": "Verde claro"},
               {"Nombre": "Iván", "Correo": "i@x.cl", "Grupo": ""}]
    despues_n = [{"Nombre": "Ana", "Correo": "a@x.cl", "Grupo": "Azul"},
                 {"Nombre": "Eva", "Correo": "e@x.cl", "Grupo": "g4"},
                 {"Nombre": "Iván", "Correo": "i@x.cl", "Grupo": "G1"}]
    notas_n = [{"Correo": c, "Flujo": "test", "Item": "1", "Enviado": "2026-11-20T10:15:00-03:00"}
               for c in ("a@x.cl", "e@x.cl", "i@x.cl")]
    rebotes_g = [{"correo": "Ana.Perez@ejemplo.cl", "fecha": "2026-11-23T13:00:00+00:00", "asunto": "Control 2",
                  "motivo": "550"},
                 {"correo": "ana.perez@ejemplo.cl", "fecha": "2026-11-24T13:00:00+00:00", "asunto": "Control 3"},
                 {"correo": "bruno.diaz@ejemplo.cl", "fecha": "2026-11-24T13:00:00+00:00"},
                 {"correo": "zeta@ejemplo.cl", "fecha": "2026-11-24T13:00:00+00:00"},
                 {"correo": "carla.munoz@ejemplo.cl", "fecha": "2026-11-20T08:00:00+00:00"},
                 {"correo": "", "fecha": "2026-11-25T00:00:00+00:00"}]
    alumnos_g = [{"Nombre": " Ana Pérez ", "Correo": "ana.perez@ejemplo.cl"},
                 {"Nombre": "", "Correo": "Bruno.Diaz@ejemplo.cl "},
                 {"Nombre": "Carla", "Correo": "carla.munoz@ejemplo.cl"},
                 {"Nombre": "Ana Pérez", "Correo": "ANA.PEREZ@ejemplo.cl"},
                 {"Nombre": "Sin correo", "Correo": ""},
                 {"Nombre": "Bruno", "Correo": "bruno.diaz@ejemplo.cl"}]
    legado_csv = ("Semana,Tema,Control P1,Tratamiento P1\n1,A,¿Qué es X?,\n2,B,Otra,\n3,C,,¿que es x\n")
    p_legado = tmp / "legado.csv"
    p_legado.write_text(legado_csv, encoding="utf-8")
    con_bom = "﻿ Nombre ;Correo \nAna;a@x.cl\n"
    archivos_g = [{"ruta": "tareas/cache/chequeo_T1.json", "subido": "2026-11-20T10:00:00Z"},
                  {"ruta": "tareas/cache/chequeo_T2.json", "subido": "2026-11-25T10:00:00Z"},
                  {"ruta": "tareas/cache/rebotes.json", "subido": "2026-11-29T10:00:00Z"},
                  {"ruta": "tareas/cache/chequeo_T3.json.bak", "subido": "2026-11-29T10:00:00Z"}]
    casos = [
        ("rebotesVigentes", "avisos.rebotesVigentes", [rebotes_g, alumnos_g], rebotes.vigentes(rebotes_g, alumnos_g)),
        ("correosRepetidos", "avisos.correosRepetidos", [alumnos_g], TA.una_por_correo(alumnos_g)[1]),
        ("textoRepetidos, uno", "avisos.textoRepetidos", [["a@x.cl"]], TA.aviso_repetidos(["a@x.cl"])),
        ("textoRepetidos, tres", "avisos.textoRepetidos", [["a@x.cl", "b@x.cl", "c@x.cl"]],
         TA.aviso_repetidos(["a@x.cl", "b@x.cl", "c@x.cl"])),
        ("textoDosCorreos", "avisos.textoDosCorreos",
         ["T2", {"nombre": "Ana", "correos": ["a@x.cl", "b@x.cl"], "archivos": ["G1.html", "G3.html"]}],
         TA.aviso_dos_correos("T2", {"nombre": "Ana", "correos": ["a@x.cl", "b@x.cl"],
                                     "archivos": ["G1.html", "G3.html"]})),
        ("textoDosCorreos, tres sin archivos", "avisos.textoDosCorreos",
         ["T4", {"nombre": "Ana", "correos": ["a@x.cl", "b@x.cl", "c@x.cl"], "archivos": []}],
         TA.aviso_dos_correos("T4", {"nombre": "Ana", "correos": ["a@x.cl", "b@x.cl", "c@x.cl"], "archivos": []})),
        ("gruposCambiados", "comun.gruposCambiados", [antes_g, despues_g, notas_g], cambiados),
        ("textoGruposCambiados, uno", "comun.textoGruposCambiados", [cambiados[:1]],
         A.texto_grupos_cambiados(cambiados[:1])),
        ("textoGruposCambiados, dos", "comun.textoGruposCambiados", [cambiados], A.texto_grupos_cambiados(cambiados)),
        ("conTestEnviado", "comun.conTestEnviado", [notas_g], sorted(A.con_test_enviado(notas_g))),
        *[(f"gruposDe {json.dumps(conf, ensure_ascii=False)[:40]}", "grupos.gruposDe", [conf],
           [vars(g) for g in Cf.grupos_de(conf, avisar=False)]) for conf in confs_g],
        *[(f"resolverGrupo {valor!r}", "grupos.resolver", [valor, conf],
           (Cf.resolver(valor, Cf.grupos_de(conf)) or Cf.Grupo("", "", "")).clave or None)
          for valor in ("g3", " G2 ", "verde  claro", "VERDE CLARO", "Azul", "control", "", None, "g9")
          for conf in (confs_g[2], None)],
        ("gruposCambiados con la lista", "comun.gruposCambiadosConLista",
         [antes_n, despues_n, notas_n, confs_g[2]],
         A.grupos_cambiados(antes_n, despues_n, notas_n, Cf.grupos_de(confs_g[2]))),
        ("preguntasRepetidas", "preguntas.repetidas", [texto_nuevo],
         P.preguntas_repetidas(P.leer_archivo().filas)),
        ("preguntasRepetidas, formato antiguo", "preguntas.repetidas", [legado_csv],
         P.preguntas_repetidas(P.leer_archivo(p_legado).filas, legado=True)),
        ("filasDe recorta las columnas como el Python", "avisos.filasCsv", [con_bom],
         list(_csv.lector_bytes(con_bom.encode("utf-8")))),
    ]
    propias = [
        ("la etiqueta «pregunta repetida» en la lista de instancias", "preguntas.etiquetas", [texto_nuevo],
         lambda v: [n for n, avisos_n in v if "pregunta repetida" in avisos_n] == [1, 2, 3, 4, 5, 6]),
        ("otrasConLaPregunta: las demás instancias con ese enunciado", "preguntas.otrasConLaPregunta",
         [texto_nuevo, 1, "Que es el costo marginal"], lambda v: v == ["Control 3"]),
        ("ultimoChequeo: el chequeo de Tareas más reciente", "avisos.ultimoChequeo", [archivos_g],
         lambda v: v == {"ruta": "tareas/cache/chequeo_T2.json", "tarea": "T2"}),
        ("ultimoChequeo sin chequeos: null", "avisos.ultimoChequeo", [archivos_g[2:]], lambda v: v is None),
    ]
    with tempfile.TemporaryDirectory() as carpeta:
        llamadas_js = Path(carpeta) / "llamadas.json"
        llamadas_js.write_text(json.dumps([{"f": f, "args": a} for _, f, a, _ in casos + propias],
                                          ensure_ascii=False), encoding="utf-8")
        r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-avisos.mjs"), str(llamadas_js)],
                           capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        check("probar-avisos.mjs corre", False, r.stderr[-600:])
    else:
        salida_js = json.loads(r.stdout)
        for (nombre, _, _, esperado_py), res in zip(casos, salida_js):
            check(f"{nombre}: igual en Python y JS", res == {"ok": esperado_py}, (res, esperado_py))
        for (nombre, _, _, condicion), res in zip(propias, salida_js[len(casos):]):
            check(nombre, "ok" in res and condicion(res["ok"]), res)

sys.exit(resultado())
