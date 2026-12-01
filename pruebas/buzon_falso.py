"""
Un buzón IMAP falso, con su marca de leído, para las pruebas de Tests.

Se usa en lugar de imaplib.IMAP4_SSL (patch("imaplib.IMAP4_SSL", buz)). Lo usan
respuestas_fuera.py y tardias.py: no es una prueba y no va en todas.py.
"""

import email
import email.utils
import imaplib
from datetime import datetime, timezone
from email.message import EmailMessage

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
