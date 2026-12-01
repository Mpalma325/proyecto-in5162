"""
instalar.py sin nube y sin red.

Los programas (gcloud, npx, node, git) y los pedidos HTTP pasan por el
Ejecutor del instalador; acá se reemplazan por respuestas inventadas, y el SMTP
por una clase falsa. Se revisa:
- que cada credencial se compruebe sin efectos (el SMTP inicia sesión y sale,
  sin mandar nada);
- que volver a correr no cree lo que ya existe;
- que --simular no corra nada y muestre todos los comandos;
- que la configuración de wrangler de un curso no arrastre datos de IN5162;
- que la plantilla de semestre no nombre a IN5162 y quede con el curso nuevo;
- que motor/desplegar.ps1 y el instalador creen lo mismo.
Nombres, correos y claves son inventados: el repositorio es público.
"""

import csv
import imaplib
import io
import json
import os
import re
import smtplib
import string
import subprocess
import sys
import tempfile
import urllib.error
from pathlib import Path

sys.path.insert(0, ".")
sys.path.insert(0, "pruebas")
from comun import check, resultado, titulo

from instalador import cloudflare as cfl
from instalador import gcp, plantilla, validar
from instalador.comun import Ejecutor, Entorno, Falla, Preguntador
from instalador.principal import Contexto, main, preparar_cloudflare

RAIZ = Path(".").resolve()
CUENTA = "0123456789abcdef0123456789abcdef"
SECRETOS_FALSOS = ("clave-correo-falsa", "sk-falsa-de-prueba", "token-cf-falso")


# ---------------------------------------------------------------- dobles


class Respuesta:
    def __init__(self, estado, datos):
        self.status, self._datos = estado, datos

    def read(self):
        return self._datos

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Red:
    """urlopen falso: [(método, regex de la URL, estado, cuerpo)], la primera que calce."""

    def __init__(self, rutas):
        self.rutas = rutas
        self.pedidos = []

    def __call__(self, req, timeout=None):
        self.pedidos.append((req.get_method(), req.full_url, req.data, dict(req.header_items())))
        for metodo, patron, estado, cuerpo in self.rutas:
            if metodo == req.get_method() and re.search(patron, req.full_url):
                datos = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode()
                if estado >= 400:
                    raise urllib.error.HTTPError(req.full_url, estado, "x", {}, io.BytesIO(datos))
                return Respuesta(estado, datos)
        raise urllib.error.URLError("la prueba no conoce esta URL")

    def hubo(self, metodo, patron):
        return any(m == metodo and re.search(patron, u) for m, u, _, _ in self.pedidos)


class Procesos:
    """subprocess.run falso: [(regex del comando, código, stdout)], la primera que calce.
    Lo que no calza termina bien y sin salida."""

    def __init__(self, respuestas=()):
        self.respuestas = list(respuestas)
        self.llamadas = []  # (línea, entrada)

    def __call__(self, cmd, **kw):
        linea = " ".join([Path(cmd[0]).stem, *map(str, cmd[1:])])
        self.llamadas.append((linea, kw.get("input")))
        for patron, codigo, salida in self.respuestas:
            if re.search(patron, linea):
                return subprocess.CompletedProcess(cmd, codigo, salida, "")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    def hubo(self, patron):
        return any(re.search(patron, l) for l, _ in self.llamadas)


class RedPorTurnos(Red):
    """Como Red, pero una ruta puede responder distinto cada vez (la última respuesta se repite)."""

    def __init__(self, turnos, fijas=()):
        super().__init__(list(fijas))
        self.turnos = turnos  # {(método, regex): [(estado, cuerpo), ...]}

    def __call__(self, req, timeout=None):
        for (metodo, patron), respuestas in self.turnos.items():
            if metodo == req.get_method() and re.search(patron, req.full_url):
                estado, cuerpo = respuestas.pop(0) if len(respuestas) > 1 else respuestas[0]
                self.rutas.insert(0, (metodo, patron, estado, cuerpo))
                try:
                    return super().__call__(req, timeout)
                finally:
                    self.rutas.pop(0)
        return super().__call__(req, timeout)


class ProcesosPorTurnos(Procesos):
    """Como Procesos, pero un comando puede responder distinto cada vez."""

    def __init__(self, turnos, fijas=()):
        super().__init__(fijas)
        self.turnos = turnos  # {regex: [(código, salida), ...]}

    def __call__(self, cmd, **kw):
        linea = " ".join([Path(cmd[0]).stem, *map(str, cmd[1:])])
        for patron, respuestas in self.turnos.items():
            if re.search(patron, linea):
                self.llamadas.append((linea, kw.get("input")))
                codigo, salida = respuestas.pop(0) if len(respuestas) > 1 else respuestas[0]
                return subprocess.CompletedProcess(cmd, codigo, salida, "")
        return super().__call__(cmd, **kw)


def prohibido(*a, **k):
    raise AssertionError("en simulación no se corre ni se pide nada")


class SmtpFalso:
    ultima = None

    def __init__(self, host, puerto, timeout=None):
        self.llamadas = [("conectar", host, puerto)]
        SmtpFalso.ultima = self

    def ehlo(self):
        self.llamadas.append("ehlo")

    def starttls(self, context=None):
        self.llamadas.append("starttls")

    def login(self, usuario, clave):
        self.llamadas.append("login")
        if clave != "buena":
            raise smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted")

    def quit(self):
        self.llamadas.append("quit")

    def sendmail(self, *a, **k):
        self.llamadas.append("sendmail")

    def send_message(self, *a, **k):
        self.llamadas.append("send_message")


class ImapFalso:
    """IMAP4_SSL falso. `rechaza` es la clave que el IMAP no acepta aunque el SMTP sí."""
    ultima = None
    rechaza = "solo-smtp"

    def __init__(self, host, puerto, timeout=None):
        self.llamadas = [("conectar", host, puerto)]
        ImapFalso.ultima = self

    def login(self, usuario, clave):
        self.llamadas.append("login")
        if clave == ImapFalso.rechaza:
            raise imaplib.IMAP4.error(b"[AUTHENTICATIONFAILED] Invalid credentials (Failure)")

    def logout(self):
        self.llamadas.append("logout")

    def select(self, *a, **k):
        self.llamadas.append("select")


class SmtpQueAceptaTodo(SmtpFalso):
    def login(self, usuario, clave):
        self.llamadas.append("login")


def preguntador(respuestas):
    cola = list(respuestas)
    salida = []

    def leer(texto):
        salida.append(texto)
        if not cola:
            raise EOFError
        return cola.pop(0)

    return Preguntador(leer=leer, leer_secreto=leer, escribir=salida.append), cola


def cf_ok(resultado_):
    return {"success": True, "errors": [], "result": resultado_}


def cf_error(codigo, mensaje="error"):
    return {"success": False, "errors": [{"code": codigo, "message": mensaje}], "result": None}


# ---------------------------------------------------------------- 1. formato

titulo("1. los datos se revisan al escribirlos")
check("IN3401 sirve como código", validar.error_codigo("IN3401") is None)
check("in5162 no: ya está instalado a mano", validar.error_codigo("in5162") is not None)
check("un código con espacios no", validar.error_codigo("IN 34") is not None)
correos, err = validar.lista_correos("Profe@Ejemplo.cl, ayudante@ejemplo.cl;profe@ejemplo.cl")
check("lista de correos: minúsculas, sin repetidos, coma o punto y coma",
      correos == ["profe@ejemplo.cl", "ayudante@ejemplo.cl"] and err is None, correos)
check("un correo mal escrito se rechaza", validar.lista_correos("profe@, otro@ejemplo.cl")[1] is not None)
check("región us-central1 sí, 'chile' no",
      validar.error_region("us-central1") is None and validar.error_region("chile") is not None)
check("id de proyecto vs nombre del proyecto",
      validar.error_proyecto("curso-motor-123") is None and validar.error_proyecto("Mi Proyecto") is not None)
check("account id de Cloudflare: 32 hexadecimales",
      validar.error_cuenta_cf(CUENTA) is None and validar.error_cuenta_cf("abc") is not None)
check("nombre del curso y firma: no vacíos y sin llaves (los correos usan str.format)",
      validar.error_nombre("Investigación & Desarrollo") is None and validar.error_nombre("  ") is not None
      and validar.error_nombre("Curso {2027}") is not None)

# ---------------------------------------------------------------- 2. correo

titulo("2. el correo se prueba iniciando sesión en SMTP e IMAP, sin mandar ni leer nada")
ok, msg = validar.probar_correo("curso@ejemplo.cl", "buena", smtp=SmtpFalso, imap=ImapFalso)
ll = SmtpFalso.ultima.llamadas
li = ImapFalso.ultima.llamadas
check("con la clave buena, ok, y nombra los dos servidores",
      ok is True and "smtp.gmail.com" in msg and "imap.gmail.com" in msg, msg)
check("STARTTLS antes del login, y QUIT al final",
      ll.index("starttls") < ll.index("login") and ll[-1] == "quit", ll)
check("no se manda ningún mensaje", "sendmail" not in ll and "send_message" not in ll, ll)
check("va a smtp.gmail.com:587", ll[0] == ("conectar", "smtp.gmail.com", 587), ll[0])
check("IMAP: imap.gmail.com:993, login y LOGOUT, sin abrir el buzón",
      li == [("conectar", "imap.gmail.com", 993), "login", "logout"], li)
ImapFalso.ultima = None
ok, msg = validar.probar_correo("curso@ejemplo.cl", "mala", smtp=SmtpFalso, imap=ImapFalso)
check("SMTP rechaza: dice que es la contraseña de aplicación y que falló el envío (SMTP)",
      ok is False and "aplicación" in msg and "SMTP" in msg and SmtpFalso.ultima.llamadas[-1] == "quit", msg)
check("si el SMTP rechaza, el IMAP ni se intenta", ImapFalso.ultima is None)
ok, msg = validar.probar_correo("curso@ejemplo.cl", ImapFalso.rechaza, smtp=SmtpQueAceptaTodo, imap=ImapFalso)
check("SMTP sí e IMAP no: dice que falló la lectura (IMAP), con lo que respondió Gmail",
      ok is False and "IMAP" in msg and "AUTHENTICATIONFAILED" in msg and "b'" not in msg
      and ImapFalso.ultima.llamadas[-1] == "logout", msg)


def smtp_caido(*a, **k):
    raise OSError("sin red")


ok, msg = validar.probar_correo("curso@ejemplo.cl", "buena", smtp=smtp_caido, imap=ImapFalso)
check("sin conexión no se sabe (None), no es un rechazo", ok is None and "SMTP" in msg, msg)
ok, msg = validar.probar_correo("curso@ejemplo.cl", "buena", smtp=SmtpFalso, imap=smtp_caido)
check("IMAP sin conexión: tampoco se sabe, y dice que es el IMAP", ok is None and "IMAP" in msg, msg)

# ---------------------------------------------------------------- 3. OpenAI

titulo("3. la clave de OpenAI se prueba con una respuesta corta")
COMPLETION = {"id": "x", "choices": [{"message": {"content": "ok"}, "finish_reason": "length"}],
              "usage": {"prompt_tokens": 9, "completion_tokens": 1}}
red = Red([("POST", r"api\.openai\.com/v1/chat/completions$", 200, COMPLETION)])
ok, msg = validar.probar_openai("sk-falsa-de-prueba", Ejecutor(abrir=red))
check("clave buena y con saldo", ok is True and "saldo" in msg, msg)
pedido = json.loads(red.pedidos[0][2]) if red.pedidos else {}
check("un solo POST a chat/completions, con la clave en Authorization",
      len(red.pedidos) == 1 and red.pedidos[0][0] == "POST"
      and red.pedidos[0][3].get("Authorization") == "Bearer sk-falsa-de-prueba", red.pedidos)
check("con el modelo por defecto y pocos tokens de salida",
      pedido.get("model") == "gpt-5.4-mini" and pedido.get("max_completion_tokens") == 16, pedido)
TOPE = {"error": {"message": "Could not finish the message because max_tokens or model output limit was reached. "
                             "Please try again with higher max_tokens.", "type": "invalid_request_error"}}
red = Red([("POST", r"/v1/chat/completions$", 400, TOPE)])
ok, msg = validar.probar_openai("sk-falsa-de-prueba", Ejecutor(abrir=red))
check("el modelo gasta el tope razonando (400 max_tokens): la clave y el saldo están bien",
      ok is True and "saldo" in msg, msg)
SIN_SALDO = {"error": {"message": "You exceeded your current quota, please check your plan and billing details.",
                       "type": "insufficient_quota", "code": "insufficient_quota"}}
red = Red([("POST", r"/v1/chat/completions$", 429, SIN_SALDO)])
ok, msg = validar.probar_openai("sk-sin-saldo", Ejecutor(abrir=red))
check("cuenta sin saldo (429 insufficient_quota): rechazo que dice dónde cargar saldo",
      ok is False and "saldo" in msg and "billing" in msg, msg)
red = Red([("POST", r"/v1/chat/completions$", 429,
            {"error": {"message": "Rate limit reached", "type": "requests", "code": "rate_limit_exceeded"}})])
ok, msg = validar.probar_openai("sk-x", Ejecutor(abrir=red))
check("429 por demasiadas llamadas: no se sabe (None), espera y reintenta",
      ok is None and "429" in msg and "minuto" in msg, msg)
red = Red([("POST", r"/v1/chat/completions$", 401,
            {"error": {"message": "Incorrect API key provided", "code": "invalid_api_key"}})])
ok, msg = validar.probar_openai("sk-mala", Ejecutor(abrir=red))
check("clave mala (401): rechazo claro", ok is False and "rechazó" in msg and "api-keys" in msg, msg)
red = Red([("POST", r"/v1/chat/completions$", 401,
            {"error": {"message": "You have insufficient permissions for this operation. Missing scopes: "
                                  "model.request.", "type": "invalid_request_error"}})])
ok, msg = validar.probar_openai("sk-restringida", Ejecutor(abrir=red))
check("clave con permisos restringidos: pide una con «Permissions» en «All»",
      ok is False and "Permissions" in msg and "All" in msg, msg)
red = Red([("POST", r"/v1/chat/completions$", 404,
            {"error": {"message": "The model `gpt-5.4-mini` does not exist", "code": "model_not_found"}})])
ok, msg = validar.probar_openai("sk-x", Ejecutor(abrir=red))
check("sin el modelo por defecto: sirve, con aviso de dónde cambiarlo y de que el saldo no se vio",
      ok is True and "gpt-5.4-mini" in msg and "Configuración › IA › Parámetros" in msg
      and "saldo" in msg, msg)

# ---------------------------------------------------------------- 4. Cloudflare

titulo("4. el token de Cloudflare: válido y con los permisos que se usan")
A = rf"/accounts/{CUENTA}"
base_cf = [
    ("GET", r"/user/tokens/verify$", 200, cf_ok({"status": "active"})),
    ("GET", A + r"/workers/subdomain$", 200, cf_ok({"subdomain": "miscursos"})),
    ("GET", A + r"/d1/database$", 200, cf_ok([])),
    ("GET", A + r"/r2/buckets$", 200, cf_ok({"buckets": []})),
    ("GET", A + r"/access/apps$", 200, cf_ok([])),
    ("GET", A + r"/access/organizations$", 200, cf_ok({"auth_domain": "equipo.cloudflareaccess.com"})),
]
red = Red(base_cf)
ok, msg, det = validar.probar_cloudflare("token-cf-falso", CUENTA, Ejecutor(abrir=red))
check("con todo, ok", ok is True, msg)
check("solo consultas (GET)", all(m == "GET" for m, *_ in red.pedidos), red.pedidos)
red = Red([("GET", A + r"/d1/database$", 403, cf_error(10000, "Authentication error"))] + base_cf)
ok, msg, det = validar.probar_cloudflare("token-cf-falso", CUENTA, Ejecutor(abrir=red))
check("sin permiso de D1: lo nombra", ok is False and "D1: Edit" in msg, msg)
red = Red([("GET", A + r"/access/organizations$", 404, cf_error(9999))] + base_cf)
ok, msg, det = validar.probar_cloudflare("token-cf-falso", CUENTA, Ejecutor(abrir=red))
check("Zero Trust sin activar: lo dice", ok is False and "Zero Trust" in msg, msg)
red = Red([("GET", A + r"/r2/buckets$", 403, cf_error(10042, "Please enable R2"))] + base_cf)
ok, msg, det = validar.probar_cloudflare("token-cf-falso", CUENTA, Ejecutor(abrir=red))
check("R2 sin activar: lo dice", ok is False and "R2" in msg, msg)
red = Red([("GET", A + r"/workers/subdomain$", 503, cf_error(10013, "unavailable"))] + base_cf)
ok, msg, det = validar.probar_cloudflare("token-cf-falso", CUENTA, Ejecutor(abrir=red))
check("un 503 al revisar un permiso: no se sabe (None), no «falta el permiso»",
      ok is None and "Workers Scripts" in msg, msg)
red = Red([("GET", A + r"/workers/subdomain$", 403, cf_error(10000, "Authentication error")),
           ("GET", A + r"/workers/scripts$", 200, cf_ok([]))] + base_cf)
ok, msg, det = validar.probar_cloudflare("token-cf-falso", CUENTA, Ejecutor(abrir=red))
check("sin Workers Scripts: lo nombra aunque la lista de scripts responda 200 vacía",
      ok is False and "Workers Scripts: Edit" in msg, msg)
red = Red([("GET", A + r"/workers/subdomain$", 404, cf_error(10007, "not found"))] + base_cf)
ok, msg, det = validar.probar_cloudflare("token-cf-falso", CUENTA, Ejecutor(abrir=red))
check("cuenta sin subdominio todavía: el permiso de Workers está", ok is True, msg)
red = Red([("GET", r"/tokens/verify$", 401, cf_error(1000, "Invalid API Token"))])
ok, msg, det = validar.probar_cloudflare("malo", CUENTA, Ejecutor(abrir=red))
check("token inválido: rechazo", ok is False and "token" in msg.lower(), msg)
check("prueba también el verify de tokens de cuenta",
      red.hubo("GET", A + r"/tokens/verify$"), red.pedidos)

# ---------------------------------------------------------------- 5. Google Cloud

titulo("5. el proyecto de Google Cloud: existe y tiene facturación")
p = Procesos([(r"^gcloud projects describe", 0, "123456789\n"), (r"billing projects describe", 0, "True\n")])
ok, msg = validar.probar_proyecto("curso-motor", Ejecutor(correr_proceso=p))
check("existe y factura", ok is True, msg)
check("solo describe (nada que cambie)", all("describe" in l for l, _ in p.llamadas), p.llamadas)
p = Procesos([(r"^gcloud projects describe", 0, "123\n"), (r"billing", 0, "False\n")])
ok, msg = validar.probar_proyecto("curso-motor", Ejecutor(correr_proceso=p))
check("sin facturación: dice dónde activarla", ok is False and "billing" in msg, msg)
p = Procesos([(r"^gcloud projects describe", 1, "")])
ok, msg = validar.probar_proyecto("curso-motor", Ejecutor(correr_proceso=p))
check("proyecto inexistente", ok is False and "No encuentro" in msg, msg)

# ---------------------------------------------------------------- 6. motor idempotente

titulo("6. el motor: lo que ya existe no se vuelve a crear")
VALORES = {"OPENAI_API_KEY": "sk-falsa-de-prueba", "CORREO_REMITENTE": "curso@ejemplo.cl",
           "CORREO_APP_PASSWORD": "abcd efgh ijkl mnop", "WEB_TOKEN": "t-motor", "TOKEN_WEB": "t-web"}
m = gcp.Motor("ZZ9999", "curso-motor", "us-central1", "https://zz9999.sub.workers.dev")
URL = "https://zz9999-motor-abc.a.run.app"
secretos_actuales = {"zz9999-openai": "sk-falsa-de-prueba", "zz9999-correo-remitente": "curso@ejemplo.cl",
                     "zz9999-correo-clave": "abcdefghijklmnop", "zz9999-token-motor": "t-motor",
                     "zz9999-token-web": "t-web"}
todo_existe = Procesos(
    [(rf"secrets versions access latest --secret {n} ", 0, v) for n, v in secretos_actuales.items()]
    + [(r"^gcloud projects describe", 0, "123456789\n"), (r"run services describe", 0, URL + "\n")])
url = gcp.desplegar_motor(Ejecutor(correr_proceso=todo_existe), m, VALORES, escribir=lambda *a: None,
                          esperar=lambda s: None)
check("devuelve la dirección del motor", url == URL, url)
for patron, que in [(r"queues create", "colas"), (r"service-accounts create", "cuenta de servicio"),
                    (r"secrets create", "secretos"), (r"versions add", "versiones de secretos"),
                    (r"repositories create", "repositorio"), (r"services update", "segunda revisión")]:
    check(f"no crea {que} que ya existen", not todo_existe.hubo(patron),
          [l for l, _ in todo_existe.llamadas if re.search(patron, l)])
check("despliega con la cuenta propia y su dirección ya puesta",
      todo_existe.hubo(r"run deploy zz9999-motor .*--service-account=zz9999-motor@curso-motor\.iam"
                       r"\.gserviceaccount\.com.*MOTOR_URL_PUBLICA=" + re.escape(URL)))
check("permisos por secreto (5) y por cola (2), no a nivel de proyecto",
      sum(bool(re.search(r"secrets add-iam-policy-binding zz9999-", l)) for l, _ in todo_existe.llamadas) == 5
      and sum(bool(re.search(r"queues add-iam-policy-binding", l)) for l, _ in todo_existe.llamadas) == 2
      and not todo_existe.hubo(r"projects add-iam-policy-binding .*secretAccessor"))
check("no quita roles de la cuenta por defecto (solo los muestra)",
      not todo_existe.hubo(r"remove-iam-policy-binding"))

nada = Procesos([(r"^gcloud projects describe", 0, "123\n"), (r"describe", 1, "")])
# El primer describe del servicio (antes de desplegar) falla; el segundo da la URL.
llamadas_run = {"n": 0}


def describe_servicio(cmd, **kw):
    linea = " ".join([Path(cmd[0]).stem, *cmd[1:]])
    if "run services describe" in linea:
        llamadas_run["n"] += 1
        return subprocess.CompletedProcess(cmd, 1 if llamadas_run["n"] == 1 else 0,
                                           "" if llamadas_run["n"] == 1 else URL, "")
    return nada(cmd, **kw)


esperas = []
gcp.desplegar_motor(Ejecutor(correr_proceso=describe_servicio), m, VALORES, escribir=lambda *a: None,
                    esperar=esperas.append)
check("desde cero: crea las 2 colas, de a 1 y de a 3, sin reintentos",
      nada.hubo(r"queues create zz9999-trabajos .*--max-concurrent-dispatches=1 --max-attempts=1")
      and nada.hubo(r"queues create zz9999-simulaciones .*--max-concurrent-dispatches=3 --max-attempts=1"))
check("crea la cuenta zz9999-motor y espera a que IAM la vea",
      nada.hubo(r"service-accounts create zz9999-motor") and esperas == [15], esperas)
check("crea los 5 secretos", sum("secrets create" in l for l, _ in nada.llamadas) == 5)
check("las claves van por la entrada estándar, nunca en la línea de comandos",
      all(v not in l for l, _ in nada.llamadas for v in VALORES.values())
      and any(e == "sk-falsa-de-prueba" for _, e in nada.llamadas))
check("la contraseña de aplicación se guarda sin espacios",
      any(e == "abcdefghijklmnop" for _, e in nada.llamadas))
check("crea el repositorio de imágenes y le pone la limpieza",
      nada.hubo(r"repositories create cloud-run-source-deploy") and nada.hubo(r"set-cleanup-policies"))
check("primer despliegue: después anota su dirección", nada.hubo(r"services update zz9999-motor .*MOTOR_URL_PUBLICA="))

cambio = Procesos([(r"secrets versions access latest --secret zz9999-openai ", 0, "sk-vieja"),
                   (r"secrets versions list zz9999-openai", 0, "projects/x/secrets/zz9999-openai/versions/3\n"
                                                          "projects/x/secrets/zz9999-openai/versions/2\n")])
estado = gcp.guardar_secreto(Ejecutor(correr_proceso=cambio), "curso-motor", "zz9999-openai", "sk-nueva")
check("clave cambiada: versión nueva y se destruye la anterior",
      estado == "actualizado" and cambio.hubo(r"versions add zz9999-openai")
      and cambio.hubo(r"versions destroy projects/x/secrets/zz9999-openai/versions/2")
      and not cambio.hubo(r"versions destroy .*versions/3"), cambio.llamadas)

# ---------------------------------------------------------------- 7. desplegar.ps1

titulo("7. desplegar.ps1 (IN5162) y el instalador crean lo mismo")
ps1 = (RAIZ / "motor" / "desplegar.ps1").read_text(encoding="utf-8")
vars_ps1 = re.search(r'\$variables = "([^"]+)"', ps1).group(1)
nombres_ps1 = set(re.findall(r"([A-Z_]+)=", vars_ps1))
nombres_py = set(re.findall(r"([A-Z_]+)=", m.variables()))
check("las mismas variables de entorno del motor", nombres_ps1 == nombres_py, (nombres_ps1, nombres_py))
secretos_ps1 = set(re.findall(r'"\$c-([a-z-]+)"', ps1)) - {"motor", "trabajos", "simulaciones"}
check("los mismos 5 secretos", secretos_ps1 == set(gcp.SECRETOS), secretos_ps1)
run_ps1 = set(re.findall(r"([A-Z_]+)=\$c-([a-z-]+):latest", ps1))
check("cada variable lee el mismo secreto", run_ps1 == set(gcp.VARIABLES_SECRETAS.items()), run_ps1)
check("mismas colas y límites",
      "--max-concurrent-dispatches 1 --max-attempts 1" in ps1 and "--max-concurrent-dispatches 3 --max-attempts 1" in ps1
      and '"$c-trabajos"' in ps1 and '"$c-simulaciones"' in ps1)
opciones = lambda t: set(re.findall(r"--(memory|cpu|timeout|concurrency|max-instances)[ =]([0-9A-Za-z]+)", t))  # noqa: E731
check("mismos recursos de Cloud Run", opciones(ps1) == opciones((RAIZ / "instalador" / "gcp.py").read_text(encoding="utf-8")))

# ---------------------------------------------------------------- 8. Cloudflare idempotente

titulo("8. Cloudflare: subdominio, base y bucket solo si faltan")
with tempfile.TemporaryDirectory() as tmp:
    env = Entorno(Path(tmp) / ".env")
    env.set("CURSO", "ZZ9999")
    red = Red([("GET", A + r"/workers/subdomain$", 200, cf_ok({"subdomain": "miscursos"})),
               ("GET", A + r"/d1/database\?name=zz9999$", 200, cf_ok([{"name": "zz9999", "uuid": "uuid-1"}])),
               ("GET", A + r"/r2/buckets/zz9999-semestres$", 200, cf_ok({"name": "zz9999-semestres"}))])
    ej = Ejecutor(abrir=red, escribir=lambda *a: None)
    preg, _ = preguntador([])
    ctx = Contexto(ej=ej, env=env, preg=preg, escribir=lambda *a: None)
    preparar_cloudflare(ctx, cfl.Cloudflare(ej, "token-cf-falso", CUENTA))
    check("todo existe: ningún POST ni PUT", all(mt == "GET" for mt, *_ in red.pedidos), red.pedidos)
    check("WEB_URL sale del subdominio", env.get("WEB_URL") == "https://zz9999.miscursos.workers.dev")
    check("el id de la base queda en el .env", env.get("CLOUDFLARE_D1_ID") == "uuid-1")

    red = Red([("GET", A + r"/workers/subdomain$", 404, cf_error(10007, "not found")),
               ("PUT", A + r"/workers/subdomain$", 200, cf_ok({"subdomain": "zz9999-cursos"})),
               ("GET", A + r"/d1/database\?name=", 200, cf_ok([])),
               ("POST", A + r"/d1/database$", 200, cf_ok({"uuid": "uuid-nuevo", "name": "zz9999"})),
               ("GET", A + r"/r2/buckets/", 404, cf_error(10006, "The specified bucket does not exist")),
               ("POST", A + r"/r2/buckets$", 200, cf_ok({}))])
    ej = Ejecutor(abrir=red, escribir=lambda *a: None)
    preg, cola = preguntador([])
    ctx = Contexto(ej=ej, env=env, preg=preg, escribir=lambda *a: None)
    preparar_cloudflare(ctx, cfl.Cloudflare(ej, "token-cf-falso", CUENTA))
    check("cuenta nueva: registra el subdominio del curso sin preguntar", red.hubo("PUT", r"/workers/subdomain$")
          and json.loads(next(d for mt, u, d, _ in red.pedidos if mt == "PUT")) == {"subdomain": "zz9999-cursos"})
    check("crea la base y el bucket", red.hubo("POST", r"/d1/database$") and red.hubo("POST", r"/r2/buckets$"))
    check("y anota el id nuevo", env.get("CLOUDFLARE_D1_ID") == "uuid-nuevo")

    tomado = RedPorTurnos({("PUT", A + r"/workers/subdomain$"): [
        (400, cf_error(10032, "subdomain unavailable")), (200, cf_ok({"subdomain": "otro-nombre"}))]},
        [r for r in red.rutas if r[0] != "PUT"])
    ej = Ejecutor(abrir=tomado, escribir=lambda *a: None)
    preg, cola = preguntador(["otro-nombre"])
    ctx = Contexto(ej=ej, env=env, preg=preg, escribir=lambda *a: None)
    preparar_cloudflare(ctx, cfl.Cloudflare(ej, "token-cf-falso", CUENTA))
    check("si el subdominio del curso está tomado: recién ahí pregunta otro",
          not cola and env.get("WEB_URL") == "https://zz9999.otro-nombre.workers.dev", env.get("WEB_URL"))

    # Un 5xx o un permiso que falta no es «no existe»: leerlo así crearía un duplicado.
    caida = Red([("GET", A + r"/(d1/database|workers/scripts|access/apps)", 503, cf_error(10013, "unavailable")),
                 ("GET", A + r"/workers/subdomain$", 200, cf_ok({"subdomain": "miscursos"}))])
    cf_caido = cfl.Cloudflare(Ejecutor(abrir=caida, escribir=lambda *a: None), "token-cf-falso", CUENTA)
    for nombre_, llamada in (("la lista de bases D1", lambda: cf_caido.id_d1("zz9999")),
                             ("la lista de Workers", lambda: cf_caido.worker_existe("zz9999")),
                             ("las apps de Access", lambda: cf_caido.app_access("zz9999.miscursos.workers.dev"))):
        try:
            r = llamada()
            check(f"{nombre_} con 503: error, no «no existe»", False, r)
        except Falla as e:
            check(f"{nombre_} con 503: error, no «no existe»", "10013" in str(e), str(e))
    ej = Ejecutor(abrir=caida, escribir=lambda *a: None)
    preg, _ = preguntador([])
    try:
        preparar_cloudflare(Contexto(ej=ej, env=env, preg=preg, escribir=lambda *a: None),
                            cfl.Cloudflare(ej, "token-cf-falso", CUENTA))
        check("con D1 caída, preparar_cloudflare se detiene sin crear nada", False)
    except Falla:
        check("con D1 caída, preparar_cloudflare se detiene sin crear nada",
              not any(m == "POST" for m, *_ in caida.pedidos), caida.pedidos)
    vacia = Red([("GET", A + r"/workers/scripts$", 200, cf_ok([{"id": "otro"}])),
                 ("GET", A + r"/access/apps$", 200, cf_ok([{"domain": "otro.workers.dev"}]))])
    cf_vacio = cfl.Cloudflare(Ejecutor(abrir=vacia), "token-cf-falso", CUENTA)
    check("una lista que responde bien y no lo trae sí es «no existe»",
          cf_vacio.worker_existe("zz9999") is False and cf_vacio.app_access("zz9999.x.workers.dev") is None)

# ---------------------------------------------------------------- 9. wrangler.<curso>.toml

titulo("9. la configuración de wrangler del curso no arrastra datos de IN5162")
base = cfl.BASE_WRANGLER.read_text(encoding="utf-8")
valores = {"name": "zz9999", "database_name": "zz9999", "database_id": "uuid-1",
           "bucket_name": "zz9999-semestres", "CURSO": "ZZ9999",
           "ACCESO_EQUIPO": "equipo.cloudflareaccess.com", "ACCESO_AUD": "aud-1",
           "MOTOR_URL": URL}
toml = cfl.generar_wrangler(base, valores)
leido = cfl.leer_vars(toml)
check("cada valor del curso quedó", all(leido.get(k) == v for k, v in valores.items()),
      {k: leido.get(k) for k in valores})
de_in5162 = {k: v for k, v in cfl.leer_vars(base).items() if k in cfl.CAMPOS_WRANGLER}
check("ningún valor de IN5162 sobrevive", not any(f'"{v}"' in toml for v in de_in5162.values() if v), de_in5162)
check("conserva el cron, las migraciones y Access obligatorio",
      'crons = ["0 * * * *"]' in toml and 'migrations_dir = "migrations"' in toml
      and 'ACCESO = "cloudflare"' in toml)
check("el archivo es por curso y git lo ignora",
      cfl.nombre_config("ZZ9999") == "wrangler.zz9999.toml"
      and "wrangler.*.toml" in (RAIZ / "web" / ".gitignore").read_text(encoding="utf-8"))
try:
    cfl.generar_wrangler(base.replace('bucket_name = "', 'bucket = "'), valores)
    check("si wrangler.toml cambia de forma, falla en vez de adivinar", False)
except Falla:
    check("si wrangler.toml cambia de forma, falla en vez de adivinar", True)
try:
    cfl.generar_wrangler(base, {**valores, "CURSO": 'X"Y'})
    check("un valor con comillas no rompe el TOML", False)
except Falla:
    check("un valor con comillas no rompe el TOML", True)

# Si el archivo ya existe, la base y Access no se pisan.
with tempfile.TemporaryDirectory() as tmp:
    carpeta = Path(tmp)
    ej = Ejecutor(escribir=lambda *a: None)
    ruta, conservados = cfl.escribir_config(ej, "ZZ9999", valores, carpeta)
    check("la primera vez se escribe tal cual", conservados == {} and cfl.leer_vars(
        ruta.read_text(encoding="utf-8"))["database_id"] == "uuid-1")
    sin_access = {**valores, "ACCESO_EQUIPO": "", "ACCESO_AUD": ""}
    ruta, conservados = cfl.escribir_config(ej, "ZZ9999", sin_access, carpeta)
    leido = cfl.leer_vars(ruta.read_text(encoding="utf-8"))
    check("si el .env perdió Access, se conserva el del archivo y se devuelve al .env",
          leido["ACCESO_AUD"] == "aud-1" and leido["ACCESO_EQUIPO"] == "equipo.cloudflareaccess.com"
          and conservados == {"ACCESO_AUD": "aud-1", "ACCESO_EQUIPO": "equipo.cloudflareaccess.com"}, conservados)
    antes = ruta.read_text(encoding="utf-8")
    for clave, previo, otro in (("database_id", "uuid-1", "uuid-otra"), ("ACCESO_AUD", "aud-1", "aud-otro")):
        try:
            cfl.escribir_config(ej, "ZZ9999", {**valores, clave: otro}, carpeta)
            check(f"{clave} distinto del archivo: se detiene", False)
        except Falla as e:
            check(f"{clave} distinto del archivo: se detiene, dice cuál y no toca el archivo",
                  all(s in str(e) for s in (clave, previo, otro))
                  and ruta.read_text(encoding="utf-8") == antes, str(e))
    # Por el instalador: lo recuperado vuelve al .env.
    import instalador.cloudflare as modulo_cf  # noqa: E402
    import instalador.principal as modulo_principal  # noqa: E402

    env = Entorno(carpeta / ".env")
    for k, v in {"CURSO": "ZZ9999", "CLOUDFLARE_D1_ID": "uuid-1", "MOTOR_URL": URL}.items():
        env.set(k, v)
    escribir_original = modulo_cf.escribir_config
    modulo_cf.escribir_config = lambda ej_, curso, vals: escribir_original(ej_, curso, vals, carpeta)
    try:
        preg, _ = preguntador([])
        modulo_principal._config(Contexto(ej=ej, env=env, preg=preg, escribir=lambda *a: None))
    finally:
        modulo_cf.escribir_config = escribir_original
    check("instalar.py devuelve al .env los datos de Access recuperados",
          env.get("ACCESO_AUD") == "aud-1" and env.get("ACCESO_EQUIPO") == "equipo.cloudflareaccess.com")

# ---------------------------------------------------------------- 10. plantilla

titulo("10. la plantilla de semestre es neutra y queda con el curso nuevo")
PROHIBIDO = re.compile(r"IN5162|Ingenier[ií]a (en|de) Marketing|FCFM|uchile|grupos de 3|ChatGPT|ggplot|\bcódigo R\b", re.I)
crudos = {p.relative_to(plantilla.PLANTILLA).as_posix(): p.read_text(encoding="utf-8")
          for p in plantilla.PLANTILLA.rglob("*") if p.is_file() and p.suffix in (".md", ".csv")}
menciones = {r: PROHIBIDO.findall(t) for r, t in crudos.items() if PROHIBIDO.search(t)}
check(f"ningún archivo de la plantilla ({len(crudos)}) nombra a IN5162 ni su contexto", not menciones, menciones)
from modulos.semestre.gestion import firma_por_defecto as gestion_firma  # noqa: E402

datos_curso = {"CURSO": "ZZ9999", "NOMBRE_CURSO": "Curso de Prueba", "FIRMA": "Equipo docente ZZ9999"}
archivos = dict(plantilla.archivos(datos_curso))
textos = {r: d.decode("utf-8") for r, d in archivos.items() if r.endswith((".md", ".csv"))}
check("no queda ninguna marca «...» sin llenar", not any("«" in t for t in textos.values()),
      [r for r, t in textos.items() if "«" in t])
check("los prompts de corrección y tutoría nombran al curso",
      all("ZZ9999 (Curso de Prueba)" in textos[r] for r in (
          "tests_semanales/prompts/evaluar_respuesta.md", "tests_semanales/prompts/tutoria.md",
          "tareas/prompts/corregir_respuesta.md", "tareas/prompts/generar_preguntas.md")))
check("los correos firman con la FIRMA del curso, no con una persona",
      "Saludos,\nEquipo docente ZZ9999" in textos["tareas/prompts/correo_pregunta.md"]
      and "Saludos,<br>Equipo docente ZZ9999</p>" in textos["tests_semanales/prompts/correo_pregunta.md"])
check("sin FIRMA, el curso firma «Equipo <código>»", gestion_firma("zz9999") == "Equipo ZZ9999")
campos = lambda t: {c for _, c, _, _ in string.Formatter().parse(t) if c}  # noqa: E731
formato = ["tareas/prompts/correo_pregunta.md", "tareas/prompts/correo_feedback.md",
           "tareas/prompts/correo_segunda_oportunidad.md"]
check("los correos que se llenan con str.format no ganan campos nuevos",
      all(campos(textos[r]) == campos(crudos[r]) for r in formato),
      {r: campos(textos[r]) ^ campos(crudos[r]) for r in formato})
check("y se pueden llenar", all(textos[r].format(**{c: "x" for c in campos(textos[r])}) for r in formato))
check("los .gitkeep viajan (R2 no tiene carpetas vacías)", "tareas/data/entregas/.gitkeep" in archivos)
check("CRLF de un clon en Windows se sube como LF", not any("\r" in t for t in textos.values()))
filas = list(csv.DictReader(io.StringIO(textos["alumnos.example.csv"])))
check("el ejemplo de alumnos usa las columnas que lee el código (Nombre, Correo)",
      filas and set(filas[0]) == {"Nombre", "Correo"}, filas[:1])
check("los ejemplos viejos (nombre,correo, en tareas/ y tests_semanales/) ya no están",
      not any(r.endswith("data/alumnos.example.csv") for r in archivos))
preguntas = list(csv.DictReader(io.StringIO(textos["tests_semanales/data/preguntas.example.csv"])))
check("el ejemplo de preguntas tiene todas sus columnas bien cerradas",
      preguntas and all(None not in f and len(f) == 15 for f in preguntas), preguntas[:1])
try:
    plantilla.renderizar("Hola «OTRA»", datos_curso)
    check("una marca desconocida es un error", False)
except ValueError:
    check("una marca desconocida es un error", True)

# El semestre que se crea en el PC (la app) llena las mismas marcas.
from modulos.semestre import gestion  # noqa: E402

originales = (gestion.PROJECT_ROOT, gestion.SEMESTRES_DIR)
del_entorno = {k: os.environ.pop(k) for k in gestion.MARCAS if k in os.environ}
with tempfile.TemporaryDirectory() as tmp:
    gestion.PROJECT_ROOT, gestion.SEMESTRES_DIR = Path(tmp), Path(tmp) / "semestres"
    gestion.SEMESTRES_DIR.mkdir()
    (Path(tmp) / ".env").write_text("CURSO=ZZ9999\n", encoding="utf-8")
    try:
        gestion.crear("2099-1")
        check("en el PC, sin NOMBRE_CURSO en el .env: no crea el semestre", False)
    except ValueError as e:
        check("en el PC, sin NOMBRE_CURSO en el .env: no crea el semestre y dice qué falta",
              "NOMBRE_CURSO" in str(e) and not (gestion.SEMESTRES_DIR / "2099-1").exists(), str(e))
    (Path(tmp) / ".env").write_text("CURSO=ZZ9999\nNOMBRE_CURSO=Curso de Prueba\n", encoding="utf-8")
    gestion.crear("2099-0")
    sin_firma = (gestion.SEMESTRES_DIR / "2099-0" / "tareas" / "prompts" / "correo_pregunta.md").read_text(
        encoding="utf-8")
    check("en el PC, sin FIRMA en el .env: crea el semestre y los correos firman «Equipo ZZ9999»",
          "Saludos,\nEquipo ZZ9999" in sin_firma and "«" not in sin_firma, sin_firma[-120:])
    (Path(tmp) / ".env").write_text("CURSO=ZZ9999\nNOMBRE_CURSO=Curso de Prueba\nFIRMA=Equipo docente ZZ9999\n",
                                    encoding="utf-8")
    gestion.crear("2099-1")
    creado = gestion.SEMESTRES_DIR / "2099-1"
    textos_pc = {p.relative_to(creado).as_posix(): p.read_text(encoding="utf-8")
                 for p in creado.rglob("*") if p.suffix in (".md", ".csv")}
    check("en el PC, con los datos: ninguna marca sin llenar", not any("«" in t for t in textos_pc.values()))
    check("y queda igual que lo que instalar.py sube al sitio",
          textos_pc == {r: t for r, t in textos.items()}, set(textos_pc) ^ set(textos))
gestion.PROJECT_ROOT, gestion.SEMESTRES_DIR = originales
os.environ.update(del_entorno)

# IN5162 sube la plantilla desde el PC con modulos.web.subir --archivos.
from modulos.web import subir  # noqa: E402

ruta_eval = "tests_semanales/prompts/evaluar_respuesta.md"
check("subir.py también sube la plantilla llena, igual que instalar.py",
      subir._contenido("_template", plantilla.PLANTILLA / ruta_eval, datos_curso) == archivos[ruta_eval])
check("y los archivos de un semestre los sube tal cual",
      subir._contenido("2099-1", plantilla.PLANTILLA / ruta_eval, None)
      == (plantilla.PLANTILLA / ruta_eval).read_bytes())
with tempfile.TemporaryDirectory() as tmp:
    sin_marcas, con_marcas = Path(tmp) / "resumen.md", Path(tmp) / "firma.md"
    sin_marcas.write_bytes("Resumen de la semana\r\n{RESPUESTAS}\r\n".encode("utf-8"))
    con_marcas.write_bytes("Saludos,\r\n«FIRMA»\r\n".encode("utf-8"))
    check("un archivo de la plantilla sin marcas sube byte a byte (su MD5 sigue calzando con R2)",
          subir._contenido("_template", sin_marcas, datos_curso) == sin_marcas.read_bytes())
    check("uno con marcas sube lleno",
          subir._contenido("_template", con_marcas, datos_curso)
          == "Saludos,\nEquipo docente ZZ9999\n".encode("utf-8"))

# Los correos de tests_semanales son HTML: el nombre va escapado. Los de tareas, texto.
raro = {"CURSO": "ZZ9999", "NOMBRE_CURSO": "Investigación & Desarrollo", "FIRMA": "Ana <Bea> & Co."}
html_ = dict(plantilla.archivos(raro))
correo_html = html_["tests_semanales/prompts/correo_pregunta.md"].decode("utf-8")
correo_txt = html_["tareas/prompts/correo_pregunta.md"].decode("utf-8")
check("en un correo HTML, & < > del nombre van escapados",
      "<br>Ana &lt;Bea&gt; &amp; Co.</p>" in correo_html and "<Bea>" not in correo_html,
      correo_html[-200:])
check("en los archivos de texto (correos y prompts de tareas) van tal cual",
      "Saludos,\nAna <Bea> & Co." in correo_txt
      and "Investigación & Desarrollo" in html_["tareas/prompts/corregir_respuesta.md"].decode("utf-8"))
try:
    plantilla.renderizar("Saludos, «FIRMA»", {**datos_curso, "FIRMA": "Ana {x}"})
    check("un nombre con llaves no se mete en un correo que se llena con str.format", False)
except ValueError:
    check("un nombre con llaves no se mete en un correo que se llena con str.format", True)

# ---------------------------------------------------------------- 11. .env

titulo("11. el .env se reescribe sin perder lo que había")
with tempfile.TemporaryDirectory() as tmp:
    ruta = Path(tmp) / ".env"
    ruta.write_text("# comentario\nMODELO=gpt-5.4-mini\nCURSO=VIEJO\n", encoding="utf-8")
    env = Entorno(ruta)
    env.set("CURSO", "ZZ9999")
    env.set("NOMBRE_CURSO", "Curso de Prueba")
    texto = ruta.read_text(encoding="utf-8")
    check("cambia la clave, agrega la nueva, conserva comentario y orden",
          texto.splitlines() == ["# comentario", "MODELO=gpt-5.4-mini", "CURSO=ZZ9999",
                                 "NOMBRE_CURSO=Curso de Prueba"], texto)
    sim = Entorno(ruta, simular=True)
    sim.set("CURSO", "OTRO")
    check("en simulación no escribe", Entorno(ruta).get("CURSO") == "ZZ9999" and sim.get("CURSO") == "OTRO")

# ---------------------------------------------------------------- 12. --simular

titulo("12. --simular no corre nada y muestra todo lo que haría")
# Sin Account ID (sale del token), región (us-central1) ni subdominio (el del
# curso): solo Enter en el proyecto, que se crea.
# Cuestionario: Tests, Tareas y el experimento (1,2,5); Enter en las otras once
# (nota, corrección, revisión, calificación, nota mínima y máxima, exigencia,
# aprobación, correo, tutoría y cuántos grupos).
RESPUESTAS = ["zz9999", "Curso de Prueba", "", "1,2,5", *[""] * 11, "curso@ejemplo.cl", "clave-correo-falsa",
              "sk-falsa-de-prueba", "token-cf-falso", "",
              "profe@ejemplo.cl, ayudante@ejemplo.cl"]
with tempfile.TemporaryDirectory() as tmp:
    ruta_env = Path(tmp) / ".env"
    salida = []
    ej = Ejecutor(simular=True, correr_proceso=prohibido, abrir=prohibido, escribir=salida.append)
    preg, cola = preguntador(RESPUESTAS)
    ctx = Contexto(ej=ej, env=Entorno(ruta_env, simular=True), preg=preg, escribir=salida.append,
                   smtp=prohibido, imap=prohibido)
    antes = sorted(p.name for p in (RAIZ / "web").iterdir())
    codigo = main(["--simular"], ctx)
    texto = "\n".join(map(str, salida))
    reg = "\n".join(ej.registro)
    check("termina bien", codigo == 0, texto[-1500:])
    check("contestó todas las preguntas", not cola, cola)
    check("no escribió el .env", not ruta_env.exists())
    check("no escribió wrangler.zz9999.toml", sorted(p.name for p in (RAIZ / "web").iterdir()) == antes)
    esperados = [
        r"PUT .*/accounts/[0-9a-f]{32}/workers/subdomain",
        r"POST .*/d1/database$", r"POST .*/r2/buckets$",
        r"npx wrangler d1 migrations apply DB --remote --config wrangler\.zz9999\.toml",
        r"POST .*/d1/database/.*/query",
        r"gcloud services enable run\.googleapis\.com",
        r"gcloud tasks queues create zz9999-trabajos", r"gcloud tasks queues create zz9999-simulaciones",
        r"gcloud secrets create zz9999-openai --data-file=-",
        r"gcloud iam service-accounts create zz9999-motor",
        r"gcloud run deploy zz9999-motor --source \.",
        r"node scripts/acceso\.mjs --config wrangler\.zz9999\.toml profe@ejemplo\.cl ayudante@ejemplo\.cl",
        r"npx wrangler deploy --secrets-file .* --config wrangler\.zz9999\.toml",
        r"PUT https://zz9999\.zz9999-cursos\.workers\.dev/api/motor/archivo/_template/tests_semanales/prompts/evaluar_respuesta\.md",
    ]
    for patron in esperados:
        check(f"muestra: {patron[:70]}", re.search(patron, reg, re.M), "")
    orden = [reg.find(s) for s in ("migrations apply", "run deploy", "acceso.mjs", "wrangler deploy", "_template/")]
    check("en orden: base, motor, Access, sitio, plantilla", orden == sorted(orden) and -1 not in orden, orden)
    check("nunca wrangler login ni --remote fuera de las migraciones",
          "wrangler login" not in reg and reg.count("--remote") == 1)
    check("las claves no aparecen en la salida ni en los comandos",
          not any(s in texto or s in reg for s in SECRETOS_FALSOS))
    check("un proyecto nuevo: nada que quitarle a la cuenta por defecto, ni se muestra ni se corre",
          "remove-iam-policy-binding" not in texto + reg)
    for patron in (r"gcloud projects create zz9999-cursos", r"gcloud billing projects link zz9999-cursos",
                   r"gcloud billing budgets create .*--filter-projects=projects/zz9999-cursos",
                   r"GET .*/accounts\?per_page=50"):
        check(f"muestra: {patron[:70]}", re.search(patron, reg, re.M), "")
    check("muestra el enlace del token con los permisos marcados",
          "dash.cloudflare.com/profile/api-tokens?permissionGroupKeys=" in texto)
    check("la cuenta de Cloudflare sale del token, sin preguntarla",
          "cuenta de Cloudflare: Cuenta del curso" in texto)
    check("la región queda en us-central1 sin preguntarla", "Región: us-central1" in texto)
    check("la tutoría automática parte apagada",
          re.search(r"POST .*/query", reg) and "tutoría automática desactivada" in texto)
    check("el cuestionario va antes de las cuentas y queda en los parámetros",
          -1 < texto.find("=== Qué quiere hacer con la plataforma") < texto.find("=== El correo del curso")
          and "los alumnos se reparten al azar en los grupos del semestre" in texto
          and "nota mínima de Tareas: 1.0" in texto, texto[:3000])
    check("la plantilla sube la escala y la configuración que salen del cuestionario",
          re.search(r"PUT .*/_template/escala_notas\.json", reg) and re.search(r"PUT .*/_template/configuracion\.json", reg))
    check("«Lo que sigue» habla de lo que eligió: Tareas y los grupos con su versión de la pregunta",
          "Configuración › Tareas › Entregas" in " ".join(texto.split())
          and "Ponerles nombre a los 2 grupos" in " ".join(texto.split()))
    check("el sitio muestra solo lo marcado (Tests, Tareas y el experimento) y dice dónde se prende lo demás",
          "el sitio muestra: Tests por correo, Tareas grupales, Experimento con grupos, Afinar la pauta "
          "(lo demás se activa en "
          "Configuración › IA › Parámetros)" in texto
          and "Parámetros › Módulos activos" in " ".join(texto.split()), texto[-2500:])

# ---------------------------------------------------------------- 13. actualizar, estado, credenciales

titulo("13. actualizar, estado y credenciales")
COMPLETO = {"CURSO": "ZZ9999", "NOMBRE_CURSO": "Curso de Prueba", "FIRMA": "Equipo ZZ9999",
            "CLOUDFLARE_API_TOKEN": "token-cf-falso", "CLOUDFLARE_ACCOUNT_ID": CUENTA,
            "CLOUDFLARE_D1_ID": "uuid-1", "WEB_URL": "https://zz9999.miscursos.workers.dev",
            "WEB_TOKEN": "t-motor", "TOKEN_WEB": "t-web", "GCP_PROYECTO": "curso-motor",
            "GCP_REGION": "us-central1", "MOTOR_URL": URL, "ACCESO_EQUIPO": "equipo.cloudflareaccess.com",
            "ACCESO_AUD": "aud-1", "OPENAI_API_KEY": "sk-falsa-de-prueba",
            "CORREO_REMITENTE": "curso@ejemplo.cl", "CORREO_APP_PASSWORD": "clave-correo-falsa"}


def contexto_simulado(valores, respuestas=()):
    tmp = tempfile.mkdtemp()
    ruta = Path(tmp) / ".env"
    ruta.write_text("".join(f"{k}={v}\n" for k, v in valores.items()), encoding="utf-8")
    salida = []
    ej = Ejecutor(simular=True, correr_proceso=prohibido, abrir=prohibido, escribir=salida.append)
    preg, cola = preguntador(respuestas)
    return Contexto(ej=ej, env=Entorno(ruta, simular=True), preg=preg, escribir=salida.append,
                    smtp=prohibido, imap=prohibido), salida


ctx, salida = contexto_simulado({"CURSO": "ZZ9999"})
check("actualizar sin instalación completa: se niega y dice qué falta",
      main(["actualizar", "--simular"], ctx) == 1 and any("CLOUDFLARE_D1_ID" in str(s) for s in salida))
ctx, salida = contexto_simulado(COMPLETO)
codigo = main(["actualizar", "--simular"], ctx)
reg = "\n".join(ctx.ej.registro)
check("actualizar: trae el código, migra, despliega motor y sitio",
      codigo == 0 and all(s in reg for s in ("git pull --ff-only", "npm ci", "d1 migrations apply",
                                              "gcloud run deploy", "wrangler deploy")), reg[-800:])
check("actualizar no vuelve a configurar Access ni apaga la tutoría",
      "acceso.mjs" not in reg and "/query" not in reg)
ctx, salida = contexto_simulado(COMPLETO)
codigo = main(["estado", "--simular"], ctx)
check("estado solo consulta: ningún create, deploy ni PUT",
      not re.search(r" create | deploy |^PUT |^POST .*/(d1/database|r2/buckets)$|remove-iam",
                    "\n".join(ctx.ej.registro), re.M), ctx.ej.registro)
# Sin simular: Cloudflare responde 503 al listar Workers. Eso es «?», no «falta».
with tempfile.TemporaryDirectory() as tmp:
    env = Entorno(Path(tmp) / ".env")
    for k in ("CURSO", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID", "WEB_URL"):
        env.set(k, COMPLETO[k])
    red = Red([
        ("GET", A + r"/workers/scripts$", 503, cf_error(10013, "unavailable")),
        ("GET", A + r"/d1/database\?name=zz9999$", 200, cf_ok([{"name": "zz9999", "uuid": "uuid-1"}])),
        ("GET", A + r"/r2/buckets/zz9999-semestres$", 200, cf_ok({"name": "zz9999-semestres"})),
        ("GET", A + r"/access/apps$", 200, cf_ok([{"domain": "zz9999.miscursos.workers.dev"}]))] + base_cf)
    salida = []
    preg, _ = preguntador([])
    ctx = Contexto(ej=Ejecutor(abrir=red, correr_proceso=prohibido, escribir=salida.append), env=env,
                   preg=preg, escribir=salida.append)
    main(["estado"], ctx)
    lineas = [str(s) for s in salida]
    check("estado con un 503 de Cloudflare: marca «?» y sigue con lo demás",
          any(s.startswith("  ? sitio publicado") and "10013" in s for s in lineas)
          and any(s.startswith("  ✓ Access configurado") for s in lineas), lineas)


def estado_con(rutas_http, valores):
    """Corre `estado` sin simular, con gcloud y la red falsos. Devuelve las líneas."""
    with tempfile.TemporaryDirectory() as tmp:
        env = Entorno(Path(tmp) / ".env")
        for k, v in valores.items():
            env.set(k, v)
        gcloud = Procesos([(r"^gcloud projects describe", 0, "123456789\n"),
                           (r"billing projects describe", 0, "True\n"),
                           (r"run services describe", 0, URL + "\n")])
        salida = []
        preg, _ = preguntador([])
        ctx = Contexto(ej=Ejecutor(abrir=Red(rutas_http), correr_proceso=gcloud, escribir=salida.append),
                       env=env, preg=preg, escribir=salida.append)
        main(["estado"], ctx)
        return [str(s) for s in salida]


SIN_CF = {k: COMPLETO[k] for k in ("CURSO", "GCP_PROYECTO", "GCP_REGION", "WEB_URL", "WEB_TOKEN")}
SALUD = {"ok": True, "flujos": ["datos.panel", "tests.enviar", "tests.evaluar"]}
PLANTILLA = [{"ruta": "alumnos.example.csv"}, {"ruta": "tests_semanales/prompts/tutoria.md"}]
lineas = estado_con([("GET", re.escape(URL) + r"/salud$", 200, SALUD),
                     ("GET", r"/api/motor/archivos/_template$", 200, PLANTILLA)], SIN_CF)
check("motor en pie: muestra el código HTTP, no el cuerpo",
      "  ✓ motor responde  (HTTP 200)" in lineas, [s for s in lineas if "motor responde" in s])
check("plantilla en el sitio: código HTTP y cantidad de archivos",
      "  ✓ plantilla de semestre en el sitio  (HTTP 200, 2 archivos)" in lineas,
      [s for s in lineas if "plantilla" in s])
falta = next((s for s in lineas if ".env completo" in s), "")
claves = re.findall(r"\b[A-Z][A-Z0-9_]{3,}\b", falta)
check("cada clave que falta aparece una vez (TOKEN_WEB también es un secreto del motor)",
      falta.startswith("  ✗ .env completo") and "TOKEN_WEB" in claves and "OPENAI_API_KEY" in claves
      and len(claves) == len(set(claves)), falta)
sin_tokens = {k: v for k, v in COMPLETO.items() if k not in ("WEB_TOKEN", "TOKEN_WEB")}
ctx, salida = contexto_simulado(sin_tokens)
main(["actualizar", "--simular"], ctx)
aviso = next((str(s) for s in salida if "Al .env le falta" in str(s)), "")
check("actualizar sin los tokens: los nombra una vez cada uno",
      aviso.count("WEB_TOKEN") == 1 and aviso.count("TOKEN_WEB") == 1, aviso)
PROHIBIDO_HTML = (b'<html><head><title>403 Forbidden</title><style>body{color:red}</style></head><body>'
                  b'<h1>Error: Forbidden</h1><h2>Your client does not have permission to get URL '
                  b'<code>/salud</code> from this server.</h2></body></html>')
lineas = estado_con([("GET", re.escape(URL) + r"/salud$", 403, PROHIBIDO_HTML),
                     ("GET", r"/api/motor/archivos/_template$", 401, {"error": "Falta el token del motor."})],
                    SIN_CF)
motor = next((s for s in lineas if "motor responde" in s), "")
check("motor que responde 403: el código y un extracto corto del texto, sin HTML",
      motor.startswith("  ✗ motor responde  (HTTP 403: ") and "Forbidden" in motor and "<" not in motor
      and "color:red" not in motor and len(motor) < 160, motor)
check("plantilla con 401: el código y el motivo",
      "  ✗ plantilla de semestre en el sitio  (HTTP 401: {\"error\": \"Falta el token del motor.\"})" in lineas,
      [s for s in lineas if "plantilla" in s])
ctx, salida = contexto_simulado(COMPLETO, ["2", "sk-otra-falsa"])
codigo = main(["credenciales", "--simular"], ctx)
reg = "\n".join(ctx.ej.registro)
check("credenciales: guarda la clave nueva y reinicia el motor sin reconstruirlo",
      codigo == 0 and "secrets create zz9999-openai" in reg and "run services update zz9999-motor" in reg
      and "run deploy" not in reg and "sk-otra-falsa" not in reg, reg)

# ---------------------------------------------------------------- 14. acceso.mjs

titulo("14. acceso.mjs ya no cae en la cuenta de IN5162")
fuente = (RAIZ / "web" / "scripts" / "acceso.mjs").read_text(encoding="utf-8")
check("no tiene ninguna cuenta ni dirección fija",
      not re.search(r"[0-9a-f]{32}", fuente) and "in5162-web.workers.dev" not in fuente)
r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "acceso.mjs"), "--config",
                    "wrangler.no-existe.toml", "profe@ejemplo.cl"], capture_output=True, text=True,
                   encoding="utf-8")
check("con --config de un archivo que no existe, se detiene antes de tocar la red",
      r.returncode != 0 and "No existe" in r.stderr, r.stderr[-300:])

# ---------------------------------------------------------------- 15. acceso

titulo("15. acceso cambia quién entra sin reinstalar")
EQUIPO = {**COMPLETO, "ACCESO_CORREOS": "profe@ejemplo.cl,ayudante@ejemplo.cl"}

ctx, salida = contexto_simulado(EQUIPO, ["profe@ejemplo.cl, Nuevo@Ejemplo.cl"])
codigo = main(["acceso", "--simular"], ctx)
reg = "\n".join(ctx.ej.registro)
check("--simular: muestra acceso.mjs con la lista nueva, en minúsculas",
      codigo == 0 and "node scripts/acceso.mjs --config wrangler.zz9999.toml profe@ejemplo.cl nuevo@ejemplo.cl"
      in reg, reg[-600:])
# El único secreto que toca es la configuración guardada (zz9999-config), con la lista nueva.
check("--simular: no corre nada (ni motor, ni secretos, ni publicación) y no escribe el .env",
      not re.search(r"run deploy|secrets (?!.*zz9999-config)|wrangler deploy|/query", reg)
      and Entorno(ctx.env.ruta).get("ACCESO_CORREOS") == EQUIPO["ACCESO_CORREOS"], reg)
check("muestra quiénes entran hoy", any("Hoy entran: profe@ejemplo.cl, ayudante@ejemplo.cl" in str(s) for s in salida))

ctx, salida = contexto_simulado(EQUIPO, [""])
main(["acceso", "--simular"], ctx)
check("Enter deja la lista igual (y Access se vuelve a dejar con ella)",
      "acceso.mjs --config wrangler.zz9999.toml profe@ejemplo.cl ayudante@ejemplo.cl" in "\n".join(ctx.ej.registro))

ctx, salida = contexto_simulado({"CURSO": "ZZ9999", "ACCESO_CORREOS": "profe@ejemplo.cl"}, ["otro@ejemplo.cl"])
check("sin instalación completa: se niega", main(["acceso", "--simular"], ctx) == 1
      and "acceso.mjs" not in "\n".join(ctx.ej.registro))


def correr_acceso(respuestas, procesos, carpeta=None):
    """`acceso` sin simular, con node y npm falsos y la configuración en una carpeta temporal."""
    carpeta = carpeta or Path(tempfile.mkdtemp())
    env = Entorno(carpeta / ".env")
    for k, v in EQUIPO.items():
        env.set(k, v)
    salida = []
    preg, cola = preguntador(respuestas)
    ctx = Contexto(ej=Ejecutor(correr_proceso=procesos, abrir=prohibido, escribir=salida.append), env=env,
                   preg=preg, escribir=salida.append)
    original = modulo_cf.escribir_config
    modulo_cf.escribir_config = lambda ej_, curso, vals: original(ej_, curso, vals, carpeta)
    try:
        codigo = main(["acceso"], ctx)
    finally:
        modulo_cf.escribir_config = original
    return codigo, Entorno(carpeta / ".env"), [str(s) for s in salida], carpeta


NODE = (r"^node --version", 0, "v22.12.0\n")
p = Procesos([NODE])
codigo, env, lineas, _ = correr_acceso(["profe@", "profe@ejemplo.cl, nuevo@ejemplo.cl"], p)
check("un correo mal escrito se vuelve a pedir", any("No parecen correos: profe@" in s for s in lineas), lineas)
check("corre acceso.mjs con la lista nueva y la guarda en el .env",
      codigo == 0 and p.hubo(r"node scripts/acceso\.mjs --config wrangler\.zz9999\.toml profe@ejemplo\.cl "
                             r"nuevo@ejemplo\.cl$")
      and env.get("ACCESO_CORREOS") == "profe@ejemplo.cl,nuevo@ejemplo.cl", (codigo, p.llamadas, lineas[-5:]))
check("Access mantuvo la aplicación: no vuelve a publicar el sitio ni toca el motor",
      not p.hubo(r"wrangler deploy|npm run preparar|gcloud run|gcloud secrets (?!.*zz9999-config)")
      and any("no necesita publicarse" in s for s in lineas), p.llamadas)
check("deja la lista nueva en la configuración guardada del curso",
      any(c.startswith("gcloud secrets versions add zz9999-config") and e and
          '"ACCESO_CORREOS": "profe@ejemplo.cl,nuevo@ejemplo.cl"' in e and "OPENAI" not in e
          for c, e in p.llamadas), p.llamadas)


carpeta_aud = Path(tempfile.mkdtemp())
otro = Procesos([NODE])


def access_con_aud_nuevo(cmd, **kw):
    """acceso.mjs que deja otro ACCESO_AUD en la configuración, como si hubiera
    creado la aplicación de nuevo."""
    if "scripts/acceso.mjs" in map(str, cmd):
        ruta = carpeta_aud / "wrangler.zz9999.toml"
        ruta.write_text(ruta.read_text(encoding="utf-8").replace('ACCESO_AUD = "aud-1"', 'ACCESO_AUD = "aud-2"'),
                        encoding="utf-8")
    return otro(cmd, **kw)


codigo, env, lineas, _ = correr_acceso(["profe@ejemplo.cl"], access_con_aud_nuevo, carpeta_aud)
check("si Access cambió el AUD: lo guarda y vuelve a publicar el sitio con él",
      codigo == 0 and env.get("ACCESO_AUD") == "aud-2" and otro.hubo(r"npx wrangler deploy --secrets-file")
      and not otro.hubo(r"gcloud run"), (codigo, otro.llamadas, lineas[-5:]))

carpeta_falla = Path(tempfile.mkdtemp())
sin_deploy = Procesos([NODE, (r"wrangler deploy", 1, "error de wrangler")])


def access_nuevo_sin_publicar(cmd, **kw):
    """Access cambia el AUD, pero publicar el sitio falla."""
    if "scripts/acceso.mjs" in map(str, cmd):
        ruta = carpeta_falla / "wrangler.zz9999.toml"
        ruta.write_text(ruta.read_text(encoding="utf-8").replace('ACCESO_AUD = "aud-1"', 'ACCESO_AUD = "aud-2"'),
                        encoding="utf-8")
    return sin_deploy(cmd, **kw)


codigo, env, lineas, _ = correr_acceso(["profe@ejemplo.cl"], access_nuevo_sin_publicar, carpeta_falla)
check("si Access cambió y publicar falla: termina con error y dice que corra actualizar",
      codigo == 1 and sin_deploy.hubo(r"wrangler deploy")
      and any("python3 instalar.py actualizar" in s for s in lineas), (codigo, lineas[-6:]))

p = Procesos([NODE, (r"scripts/acceso\.mjs", 1, "")])
codigo, env, lineas, _ = correr_acceso(["solo@ejemplo.cl"], p)
check("si acceso.mjs falla, el .env sigue con la lista anterior",
      codigo == 1 and env.get("ACCESO_CORREOS") == EQUIPO["ACCESO_CORREOS"], (codigo, lineas[-4:]))

# ---------------------------------------------------------------- 16. lo que antes era a mano

titulo("16. lo que antes era a mano: token por enlace, cuenta, Zero Trust, proyecto, facturación, Node")
from urllib.parse import parse_qs, urlsplit  # noqa: E402

from instalador.principal import (_version_mayor, activar_facturacion, elegir_cuenta_cf,  # noqa: E402
                                  elegir_proyecto, preguntar_cloudflare, revisar_programas)


def contexto_real(valores, respuestas=(), red=None, procesos=None):
    """Un Contexto que sí «corre», contra la red y los programas falsos."""
    ruta = Path(tempfile.mkdtemp()) / ".env"
    ruta.write_text("".join(f"{k}={v}\n" for k, v in valores.items()), encoding="utf-8")
    salida = []
    ej = Ejecutor(correr_proceso=procesos or Procesos(), abrir=red or Red([]), escribir=salida.append)
    preg, cola = preguntador(respuestas)
    ctx = Contexto(ej=ej, env=Entorno(ruta), preg=preg, escribir=salida.append, esperar=lambda s: None,
                   smtp=prohibido, imap=prohibido)
    return ctx, salida, cola


enlace = validar.enlace_token_cf("zz9999")
q = parse_qs(urlsplit(enlace).query)
permisos = json.loads(q["permissionGroupKeys"][0])
check("el enlace del token abre el formulario con los cinco permisos en Edit y Account Settings en Read",
      enlace.startswith("https://dash.cloudflare.com/profile/api-tokens?")
      and [p["key"] for p in permisos if p["type"] == "edit"] == list(validar.CLAVES_TOKEN_CF)
      and [p["key"] for p in permisos if p["type"] == "read"] == ["account_settings"]
      and q["accountId"] == ["*"] and q["zoneId"] == ["all"] and q["name"] == ["Instalador ZZ9999"], enlace)
check("una clave del enlace por cada permiso que se revisa",
      len(validar.CLAVES_TOKEN_CF) == len(validar.PERMISOS_CF))

OTRA = "f" * 32
CUENTAS = r"/accounts\?per_page=50$"
red = Red([("GET", CUENTAS, 200, cf_ok([{"id": CUENTA, "name": "Curso"}]))])
ctx, salida, cola = contexto_real({"CURSO": "ZZ9999"}, [], red=red)
check("el token alcanza una sola cuenta: se usa sin preguntar",
      elegir_cuenta_cf(ctx, "t") == CUENTA and ctx.env.get("CLOUDFLARE_ACCOUNT_ID") == CUENTA
      and any("Curso" in s for s in salida), salida)
red = Red([("GET", CUENTAS, 200, cf_ok([{"id": CUENTA, "name": "Curso"}, {"id": OTRA, "name": "Personal"}]))])
ctx, salida, cola = contexto_real({"CURSO": "ZZ9999"}, ["9", "2"], red=red)
check("varias cuentas: se elige de la lista, y un número fuera de rango se pide de nuevo",
      elegir_cuenta_cf(ctx, "t") == OTRA and not cola and any("del 1 al 2" in s for s in salida), salida)
red = Red([("GET", CUENTAS, 403, cf_error(9109, "Unauthorized"))])
ctx, salida, cola = contexto_real({"CURSO": "ZZ9999"}, [CUENTA], red=red)
check("si no se pueden listar las cuentas: pregunta el Account ID",
      elegir_cuenta_cf(ctx, "t") == CUENTA and not cola)

ORG = A + r"/access/organizations$"
R2 = A + r"/r2/buckets$"
fijas = base_cf + [("GET", CUENTAS, 200, cf_ok([{"id": CUENTA, "name": "Curso"}]))]
red = RedPorTurnos({
    ("GET", ORG): [(404, cf_error(9999)), (200, cf_ok({"auth_domain": "zz9999-curso.cloudflareaccess.com"}))],
    ("POST", ORG): [(400, cf_error(12130, "auth_domain is taken")),
                    (200, cf_ok({"auth_domain": "zz9999-curso.cloudflareaccess.com"}))],
    ("GET", R2): [(403, cf_error(10042, "Please enable R2")), (200, cf_ok({"buckets": []}))],
}, fijas)
ctx, salida, cola = contexto_real({"CURSO": "ZZ9999"}, ["token-cf-falso", ""], red=red)
preguntar_cloudflare(ctx)
dominios = [json.loads(d)["auth_domain"] for m, u, d, _ in red.pedidos if m == "POST"]
check("cuenta nueva: activa Zero Trust por la API, con otro nombre si el primero está tomado",
      dominios == ["zz9999.cloudflareaccess.com", "zz9999-curso.cloudflareaccess.com"]
      and any("+ Zero Trust activado" in s for s in salida), (dominios, salida))
check("R2 sin activar: da el enlace directo, espera y vuelve a revisar sin pedir el token",
      any(validar.enlace_r2(CUENTA) in s for s in salida) and not cola
      and any("✓ El token de Cloudflare sirve" in s for s in salida), salida)
check("el enlace del token se muestra antes de pedirlo", any("permissionGroupKeys" in s for s in salida))

red = RedPorTurnos({
    ("GET", ORG): [(404, cf_error(9999)), (404, cf_error(9999)),
                   (200, cf_ok({"auth_domain": "equipo.cloudflareaccess.com"}))],
    ("POST", ORG): [(403, cf_error(10000, "Authentication error"))],
}, fijas)
ctx, salida, cola = contexto_real({"CURSO": "ZZ9999"}, ["token-cf-falso", ""], red=red)
preguntar_cloudflare(ctx)
check("si la API no activa Zero Trust: prueba tres nombres, da el enlace al panel y espera",
      sum(1 for m, *_ in red.pedidos if m == "POST") == 3 and not cola
      and any(validar.enlace_zero_trust(CUENTA) in s for s in salida), salida)

p = Procesos([(r"projects describe", 1, ""), (r"projects create zz9999-cursos --", 1, "")])
ctx, salida, cola = contexto_real({"CURSO": "ZZ9999"}, ["", ""], procesos=p)
proyecto = elegir_proyecto(ctx)
check("Enter crea el proyecto; si el id está tomado, propone otro y lo crea",
      re.fullmatch(r"zz9999-cursos-[0-9a-f]{4}", proyecto) and ctx.env.get("GCP_PROYECTO") == proyecto
      and p.hubo(rf"projects create {proyecto} --name=ZZ9999 cursos") and not cola, (proyecto, salida))
p = Procesos([(r"projects describe", 0, "123\n")])
ctx, salida, cola = contexto_real({"CURSO": "ZZ9999", "GCP_PROYECTO": "mi-proyecto-1"}, [], procesos=p)
check("con el proyecto en el .env: no pregunta ni crea",
      elegir_proyecto(ctx) == "mi-proyecto-1" and not p.hubo("projects create"))

p = ProcesosPorTurnos({r"billing projects describe": [(0, "False\n"), (0, "False\n"), (0, "True\n")],
                       r"billing accounts list": [(0, ""), (0, "0000-AAAA-BBBB\tCuenta del curso\n")]})
ctx, salida, cola = contexto_real({"CURSO": "ZZ9999"}, [""], procesos=p)
activar_facturacion(ctx, "zz9999-cursos")
check("sin cuenta de facturación: da el enlace para crearla, espera y después vincula",
      any(gcp.ENLACE_CREAR_FACTURACION in s for s in salida)
      and p.hubo(r"billing projects link zz9999-cursos --billing-account=0000-AAAA-BBBB") and not cola, salida)
p = ProcesosPorTurnos({r"billing projects describe": [(0, "False\n"), (0, "True\n")]},
                      [(r"billing accounts list", 0, "0000-AAAA\tUna\n1111-BBBB\tOtra\n")])
ctx, salida, cola = contexto_real({"CURSO": "ZZ9999"}, ["2"], procesos=p)
activar_facturacion(ctx, "zz9999-cursos")
check("varias cuentas de facturación: se elige", p.hubo(r"--billing-account=1111-BBBB") and not cola)
p = Procesos([(r"billing projects describe", 0, "True\n")])
ctx, salida, cola = contexto_real({"CURSO": "ZZ9999"}, [], procesos=p)
activar_facturacion(ctx, "zz9999-cursos")
check("con la facturación activa: no vincula nada", not p.hubo("billing projects link"))

p = Procesos([(r"billingAccountName", 0, "billingAccounts/0000-AAAA\n"), (r"budgets list", 0, ""),
              (r"currencyCode", 0, "CLP\n")])
ok, detalle = gcp.crear_presupuesto(Ejecutor(correr_proceso=p), "zz9999-cursos", "zz9999")
check("alerta de presupuesto: 1000 CLP solo sobre el proyecto del curso",
      ok and p.hubo(r"budgets create --billing-account=0000-AAAA --billing-project=zz9999-cursos "
                    r"--display-name=ZZ9999 motor --budget-amount=1000CLP "
                    r"--filter-projects=projects/zz9999-cursos"), (detalle, p.llamadas))
p = Procesos([(r"billingAccountName", 0, "billingAccounts/0000-AAAA\n"), (r"budgets list", 0, "ZZ9999 motor\n")])
ok, detalle = gcp.crear_presupuesto(Ejecutor(correr_proceso=p), "zz9999-cursos", "zz9999")
check("si la alerta ya existe: no crea otra", ok and not p.hubo("budgets create"), detalle)
p = Procesos([(r"billingAccountName", 0, "billingAccounts/0000-AAAA\n"), (r"currencyCode", 0, "CLP\n"),
              (r"budgets create", 1, "")])
ok, detalle = gcp.crear_presupuesto(Ejecutor(correr_proceso=p), "zz9999-cursos", "zz9999")
check("si Google no crea la alerta: avisa sin detener la instalación", ok is False and p.hubo("budgets create"))
p = Procesos([(r"billingAccountName", 0, "billingAccounts/0000-AAAA\n"), (r"currencyCode", 0, "JPY\n")])
ok, detalle = gcp.crear_presupuesto(Ejecutor(correr_proceso=p), "zz9999-cursos", "zz9999")
check("moneda sin monto definido: no crea la alerta y dice cuál es",
      ok is False and "JPY" in detalle and not p.hubo("budgets create"), detalle)

# Lo que encontró la revisión del 21/11.
red = RedPorTurnos({("GET", r"/user/tokens/verify$"): [(401, cf_error(1000, "Invalid API Token")),
                                                     (200, cf_ok({"status": "active"}))]}, fijas)
ctx, salida, cola = contexto_real({"CURSO": "ZZ9999"}, ["token-mal-copiado", "token-bueno"], red=red)
preguntar_cloudflare(ctx)
check("token mal copiado: lo pide otra vez con el enlace, sin preguntar el Account ID",
      ctx.env.get("CLOUDFLARE_API_TOKEN") == "token-bueno" and ctx.env.get("CLOUDFLARE_ACCOUNT_ID") == CUENTA
      and sum("permissionGroupKeys" in s for s in salida) == 2 and not cola, salida)

red = RedPorTurnos({("GET", ORG): [(404, cf_error(9999)),
                                   (200, cf_ok({"auth_domain": "zz9999.cloudflareaccess.com"}))],
                    ("POST", ORG): [(400, cf_error(12130, "already exists"))]}, fijas)
ctx, salida, cola = contexto_real({"CURSO": "ZZ9999"}, ["token-cf-falso"], red=red)
preguntar_cloudflare(ctx)
check("Zero Trust que ya existía (los POST fallan, la lectura lo encuentra): no manda al panel",
      any("+ Zero Trust activado: el equipo inicia sesión en zz9999.cloudflareaccess.com" in s for s in salida)
      and not any(validar.enlace_zero_trust(CUENTA) in s for s in salida) and not cola, salida)

p = ProcesosPorTurnos({r"billing projects describe": [(0, "False\n"), (0, "False\n"), (0, "True\n")],
                       r"billing accounts list": [(1, "")]})
ctx, salida, cola = contexto_real({"CURSO": "ZZ9999"}, ["no-es-un-id", "0a0a0a-1b1b1b-2c2c2c"], procesos=p)
activar_facturacion(ctx, "zz9999-cursos")
check("si gcloud no lista las cuentas de facturación: no manda a crear otra y acepta el id a mano",
      p.hubo(r"--billing-account=0A0A0A-1B1B1B-2C2C2C") and not cola
      and not any(gcp.ENLACE_CREAR_FACTURACION in s for s in salida)
      and any("tres grupos" in s for s in salida), salida)

p = Procesos([(r"projects describe zz9999-cursos --", 0, "DELETE_REQUESTED\n"),
              (r"projects create zz9999-cursos --", 1, "")])
ctx, salida, cola = contexto_real({"CURSO": "ZZ9999"}, ["", ""], procesos=p)
proyecto = elegir_proyecto(ctx)
check("un proyecto en camino a borrarse no se usa: se propone otro id",
      proyecto.startswith("zz9999-cursos-") and not cola, (proyecto, salida))
largo = "a" * 21
p = Procesos([(r"projects describe", 1, ""), (rf"projects create {largo}-cursos --", 1, "")])
ctx, salida, cola = contexto_real({"CURSO": largo.upper()}, ["", ""], procesos=p)
proyecto = elegir_proyecto(ctx)
check("con un código de 21 letras, el id propuesto de reemplazo cabe en 30 caracteres",
      validar.error_proyecto(proyecto) is None and proyecto != f"{largo}-cursos" and not cola, proyecto)

DEFECTO_SA = "serviceAccount:123-compute@developer.gserviceaccount.com"
politica = {"bindings": [{"role": "roles/editor", "members": [DEFECTO_SA]},
                         {"role": "roles/secretmanager.secretAccessor", "members": [DEFECTO_SA, "user:x@y.cl"]},
                         {"role": "roles/cloudtasks.enqueuer", "members": ["user:x@y.cl"]}]}
p = Procesos([(r"get-iam-policy", 0, json.dumps(politica))])
check("cuenta por defecto: solo se muestra el rol que de verdad tiene",
      gcp.roles_que_sobran(Ejecutor(correr_proceso=p), "pr", "123") == ["roles/secretmanager.secretAccessor"])
p = Procesos([(r"get-iam-policy", 1, "")])
check("si no se puede leer la política: se muestran los dos, como antes",
      gcp.roles_que_sobran(Ejecutor(correr_proceso=p), "pr", "123") == list(gcp.ROLES_QUE_SOBRAN))

llamadas_cuota = []


def cuota_agotada(cmd, **kw):
    """La primera vez, el 429 que da gcloud cuando se agota la cuota compartida."""
    llamadas_cuota.append(cmd)
    if len(llamadas_cuota) == 1:
        return subprocess.CompletedProcess(cmd, 1, "", "ERROR: ... 'status': 429 ... RESOURCE_EXHAUSTED")
    return subprocess.CompletedProcess(cmd, 0, "0A0A0A-1B1B1B-2C2C2C\tCuenta\n", "")


esperas = []
ej = Ejecutor(correr_proceso=cuota_agotada, escribir=lambda t: None)
ej.dormir = esperas.append
cuentas, _ = gcp.cuentas_facturacion(ej)
check("un 429 de cuota de gcloud se reintenta después de esperar",
      cuentas == [("0A0A0A-1B1B1B-2C2C2C", "Cuenta")] and len(llamadas_cuota) == 2 and esperas == [20],
      (cuentas, esperas))
ej = Ejecutor(correr_proceso=lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, "", "PERMISSION_DENIED"),
              escribir=lambda t: None)
ej.dormir = prohibido
check("otro error de gcloud no se reintenta", gcp.cuentas_facturacion(ej)[0] is None)
turno = []


def rol_recien_creado(cmd, **kw):
    """Lo que respondió Google un minuto después de crear el proyecto (21/11/2026)."""
    turno.append(cmd)
    if len(turno) < 3:
        return subprocess.CompletedProcess(cmd, 1, "", "ERROR: (gcloud.billing.budgets.list) ... "
                                           "reason: USER_PROJECT_DENIED")
    return subprocess.CompletedProcess(cmd, 0, "", "")


ej = Ejecutor(correr_proceso=rol_recien_creado, escribir=lambda t: None)
esperas = []
ej.dormir = esperas.append
check("el rol de dueño que todavía no rige (USER_PROJECT_DENIED) se reintenta",
      ej.correr(["gcloud", "billing", "budgets", "list"], puede_fallar=True).ok and esperas == [20, 40], esperas)
r = Ejecutor(correr_proceso=lambda c, **k: subprocess.CompletedProcess(
    c, 1, "", "WARNING: x\nERROR: (gcloud.projects.create) El id ya existe.\n  detalle: largo"))
check("el error de gcloud que se muestra es su línea ERROR:, no la cola",
      gcp.crear_proyecto(r, "p-1", "P")[1] == "ERROR: (gcloud.projects.create) El id ya existe.")

check("versión de Node: v22.1.0 → 22, vacío → 0", _version_mayor("v22.1.0\n") == 22 and _version_mayor("") == 0)
nvm = Path(tempfile.mkdtemp())
(nvm / "nvm.sh").write_text("", encoding="utf-8")
node22 = nvm / "versions" / "node" / "v22.1.0" / "bin" / "node"
p = ProcesosPorTurnos({r"^node --version": [(0, "v20.18.0\n"), (0, "v22.1.0\n")]},
                      [(r"^bash -c", 0, f"{node22}\n")])
ctx, salida, cola = contexto_real({"CURSO": "ZZ9999"}, [], procesos=p)
path_antes, nvm_antes = os.environ.get("PATH", ""), os.environ.get("NVM_DIR")
os.environ["NVM_DIR"] = str(nvm)
try:
    revisar_programas(ctx)
    check("Node 20 en Cloud Shell: instala 22 con nvm y lo pone primero en el PATH",
          p.hubo(r"nvm install 22") and os.environ["PATH"].startswith(str(node22.parent))
          and any("+ Node v22.1.0" in s for s in salida), salida)
finally:
    os.environ["PATH"] = path_antes
    if nvm_antes is None:
        os.environ.pop("NVM_DIR", None)
    else:
        os.environ["NVM_DIR"] = nvm_antes

# ---------------------------------------------------------------- 17. el cuestionario

titulo("17. el cuestionario: campos y alternativas, descritos como datos")
import sqlite3  # noqa: E402
from fractions import Fraction  # noqa: E402

from instalador import cuestionario  # noqa: E402
from instalador.principal import aplicar_parametros, remitente_por_defecto  # noqa: E402
from modulos import escala as modulo_escala  # noqa: E402


def preguntas_con(respuestas):
    cola, vista = list(respuestas), []

    def leer(texto):
        vista.append(texto)
        if not cola:
            raise EOFError
        return cola.pop(0)

    return Preguntador(leer=leer, escribir=vista.append), cola, vista


OPCIONES = [("Uno", "detalle uno"), ("Dos", "detalle dos"), ("Tres", "detalle tres")]
preg, cola, vista = preguntas_con([""])
check("Enter toma la alternativa por defecto, que se muestra entre corchetes",
      preg.elegir("¿?", OPCIONES, defecto=1) == [1] and any("(1 a 3) [2]" in v for v in vista), vista)
check("cada alternativa se muestra con su explicación",
      "  2. Dos" in vista and "     detalle dos" in vista, vista)
preg, cola, vista = preguntas_con(["texto libre", "4", "1,2", "²", "3"])
check("solo números: texto, fuera de rango, dos en una pregunta de una o un «²» se piden de nuevo",
      preg.elegir("¿?", OPCIONES) == [2] and not cola
      and sum("Escriba un número del 1 al 3." in v for v in vista) == 4, vista)
preg, cola, vista = preguntas_con(["", "3, 1 1"])
check("varias: sin defecto Enter no sirve; separadas por coma o espacio, sin repetir",
      preg.elegir("¿?", OPCIONES, multiple=True) == [0, 2] and not cola
      and any("uno o más números" in v for v in vista), vista)
preg, cola, vista = preguntas_con(["1"])
try:
    preg.elegir("¿?", OPCIONES, revisar=lambda e: "esa no")
    check("una entrada que se corta no deja la pregunta colgada", False)
except Falla:
    check("una entrada que se corta no deja la pregunta colgada", True)

C = cuestionario
P = C.POR_CLAVE
USOS = P["usos"]


def junto(vista):
    """Lo que se vio, en una línea: los errores largos se parten en varias."""
    return " ".join(" ".join(map(str, vista)).split())


def respuestas_con(**dadas):
    """Lo que deja el cuestionario con estas respuestas y Enter en el resto."""
    r = {}
    for p in C.PREGUNTAS:
        if not C.aplica(p, r):
            continue
        valor, error = C.validar(p, dadas.get(p.clave, ""), r)
        if error:
            raise AssertionError(f"{p.clave}: {error}")
        r[p.clave] = valor
    return r


def perfil_con(**dadas):
    return C.Perfil(respuestas_con(**dadas))


def responder(clave, entradas, respuestas=None):
    """Una pregunta en la terminal: (valor, lo que se vio, lo que sobró)."""
    respuestas = respuestas or {}
    p = P[clave]
    preg, cola, vista = preguntas_con(entradas)
    valor = preg.responder(C.ficha(p, respuestas), lambda t: C.validar(p, t, respuestas))
    return valor, vista, cola


# Cada tipo de pregunta en la terminal.
valor, vista, cola = responder("nota_max", ["abc", "0,5", "7,55", ""], {"nota_min": "1.0"})
check("número: pide de nuevo lo que no es número, lo que no supera la mínima y los decimales de más; "
      "Enter toma el valor por defecto",
      valor == "7.0" and not cola and "Nota máxima [7,0]: " in vista
      and "Escriba un número" in junto(vista) and "mayor que la nota mínima (1,0)" in junto(vista)
      and "Con un decimal como máximo." in junto(vista), vista)
valor, vista, cola = responder("exigencia", ["100", "55 %"])
check("porcentaje: muestra la unidad, acepta «55 %» y rechaza lo que pasa de 99",
      valor == "55" and not cola and "Exigencia (%) [60]: " in vista and "Va de 0 a 99 %." in junto(vista), vista)
valor, vista, cola = responder("tutoria_hora", ["25", "18:30", "medianoche", "8"])
check("hora: solo horas del día y en punto; «8» queda 08:00",
      valor == "08:00" and not cola and junto(vista).count("Escriba una hora del día") == 2
      and "Solo horas en punto" in junto(vista), vista)
corta = C.Pregunta("firma", C.TEXTO, "Firma", "Firma", largo=10)
preg, cola, vista = preguntas_con(["Equipo del curso X", "  Equipo\x01 X  "])
valor = preg.responder(C.ficha(corta), lambda t: C.validar(corta, t))
# En la terminal los caracteres de control se quitan al leer (limpiar_pegado);
# validar los sigue rechazando para lo que llegue por otro lado.
check("texto corto: con largo máximo, sin caracteres de control y sin espacios a los lados",
      valor == "Equipo X" and not cola and "Hasta 10 caracteres." in junto(vista)
      and "Sin saltos de línea" in str(C.validar(corta, "Eq\x01")), vista)
valor, vista, cola = responder("revision", [""])
check("una opción: Enter toma la de por defecto, que se muestra entre corchetes",
      valor == "revisar" and any("(1 a 3) [1]" in v for v in vista), vista)
valor, vista, cola = responder("usos", ["5", "1,5"])
check("varias: lo que trabaja sobre los tests pide Tests; se vuelve a pedir el número sin repetir la pregunta",
      valor == ("tests", "experimento") and not cola and "marque también Tests por correo" in junto(vista)
      and sum(str(v).startswith("¿Qué quiere hacer") for v in vista) == 1, vista)

# El cuestionario como datos, para una interfaz gráfica.
fichas = C.describir()
check("el cuestionario se describe como datos: JSON, con tipo, límites y alternativas solo donde las hay",
      json.loads(json.dumps(fichas, ensure_ascii=False)) == fichas
      and [f["clave"] for f in fichas] == [p.clave for p in C.PREGUNTAS]
      and all(f["tipo"] in C.TIPOS for f in fichas)
      and all(bool(f["opciones"]) == (f["tipo"] in (C.UNA, C.VARIAS)) for f in fichas), fichas)
check("los datos dicen cuándo se pregunta: la nota mínima, con nota o con Tareas",
      C.ficha(P["nota_min"])["cuando"] == [[{"clave": "calificacion", "en": ["nota"], "mayor_que": None}],
                                           [{"clave": "usos", "en": ["tareas"], "mayor_que": None}]]
      and not C.ficha(P["nota_min"])["aplica"]
      and C.ficha(P["nota_min"], {"usos": ("tareas",)})["aplica"])
check("campos donde hay un número o una hora, alternativas donde hay pocas, ningún texto libre",
      {p.tipo for p in C.PREGUNTAS} == {C.UNA, C.VARIAS, C.NUMERO, C.PORCENTAJE, C.HORA}
      and all(len(p.opciones) <= 7 for p in C.PREGUNTAS))
try:
    for combinacion in ({"usos": "tests"}, {"usos": "tests", "calificacion": "puntaje", "tutoria": "diaria"},
                        {"usos": "tests", "calificacion": "porcentaje"}, {"usos": "tests", "con_nota": "no"},
                        {"usos": "tests", "correccion": "rubrica"},
                        {"usos": "tests", "correccion": "rubrica", "autor_rubrica": "docente"},
                        {"usos": "tareas"}, {"usos": "tests,tareas,experimento"}):
        respuestas_con(**combinacion)
    check("con Enter en todo, cada valor por defecto pasa su propia validación", True)
except AssertionError as e:
    check("con Enter en todo, cada valor por defecto pasa su propia validación", False, str(e))
check("la nota de aprobación parte en la del medio, y la ficha la trae como se guarda y como se escribe",
      C.ficha(P["aprobacion"], {"nota_min": "1.0", "nota_max": "7.0"})["defecto_texto"] == "4,0"
      and C.ficha(P["aprobacion"], {"nota_min": "2.0", "nota_max": "7.0"})["defecto"] == "4.5"
      and C.ficha(P["aprobacion"], {"nota_min": "1.0", "nota_max": "6.0"})["defecto"] == "3.5")

textos_usos = " ".join(o.titulo + " " + o.detalle for o in USOS.opciones)
check("los usos se describen corto y en general: sin formatos de archivo, plataformas ni el curso de origen",
      all(len(o.detalle) <= 140 for o in USOS.opciones)
      and not any(s in textos_usos for s in ("Rmd", "U-Cursos", "IN5162")),
      [(o.clave, len(o.detalle)) for o in USOS.opciones])
check("el uso se llama «Tests por correo» y la primera pregunta dice lo que la plataforma no hace",
      USOS.opcion("tests").titulo == "Tests por correo" and USOS.nota.startswith("No lee archivos adjuntos"))
check("usos: hay que marcar algo, y lo que trabaja sobre los tests pide Tests",
      C.validar(USOS, "")[1] == "Marque al menos una."
      and "trabajan sobre las respuestas de los tests" in (C.validar(USOS, "analisis,experimento")[1] or "")
      and "Seguir el avance trabaja sobre" in (C.validar(USOS, "seguimiento,tareas")[1] or "")
      and C.validar(USOS, "tests,experimento") == (("tests", "experimento"), None)
      and C.validar(USOS, "tareas, tests") == (("tests", "tareas"), None))
check("usos: sin nota y la rúbrica ya no son usos (van dentro de Tests) y afinar la pauta no se marca",
      all((C.validar(USOS, f"tests,{u}")[1] or "").startswith("No conozco") for u in ("estudio", "rubricas", "criterio")))
check("dentro de Tests: ¿llevan nota?, ¿cómo se corrigen? y, con rúbrica, quién la escribe",
      [p.clave for p in C.PREGUNTAS][1:4] == ["con_nota", "correccion", "autor_rubrica"]
      and [o.titulo for o in P["con_nota"].opciones] == ["Con nota", "Sin nota"]
      and [o.titulo for o in P["correccion"].opciones] == ["Con pauta", "Con rúbrica"]
      and [o.titulo for o in P["autor_rubrica"].opciones] == ["La genera la IA y usted la revisa", "La escribe usted"]
      and not C.aplica(P["con_nota"], {"usos": ("tareas",)})
      and not C.aplica(P["autor_rubrica"], {"usos": ("tests",), "correccion": "pauta"})
      and C.aplica(P["autor_rubrica"], {"usos": ("tests",), "correccion": "rubrica"}))
check("sin nota no se pregunta cómo se califica ni qué números dice el correo",
      set(respuestas_con(usos="tests", con_nota="no")) == {"usos", "con_nota", "correccion", "revision", "tutoria"},
      respuestas_con(usos="tests", con_nota="no"))

# Lo que el cuestionario nombra del sitio tiene que existir con ese nombre.
js = "\n".join(f.read_text(encoding="utf-8") for f in (RAIZ / "web" / "public").glob("*.js"))
nombres = ["Revisar", "Responder dudas", "Notas y correo", "Probar criterio", "Entregas", "Alumnos",
           "Preguntas", "Prompts", "Parámetros", "Pendientes", "Originalidad", "Correlaciones",
           "Grupos", "Descargar datos", "Nuevo semestre", "el feedback se envía automáticamente", "Módulos activos", "Rúbricas",
           "Escribir manualmente", "Corrección"]
perfiles_guia = [perfil_con(usos="tests,tareas,seguimiento,analisis,experimento", tutoria="diaria"),
                 perfil_con(usos="tests", con_nota="no", correccion="rubrica", autor_rubrica="docente"),
                 perfil_con(usos="tests", correccion="rubrica"), perfil_con(usos="tareas")]
textos = " ".join(" ".join([f["texto"], f["nota"], *(o["titulo"] + " " + o["detalle"] for o in f["opciones"])])
                  for usos in (("tests",), ("tareas",), ("tests", "tareas"))
                  for f in C.describir({"usos": usos}))
textos += " " + " ".join(paso for pf in perfiles_guia for paso in pf.guia())
usados = [n for n in nombres if n in textos]
faltan = [n for n in usados if n not in js]
check("las pestañas y botones que nombra el cuestionario existen en el sitio",
      len(usados) >= 15 and {"Módulos activos", "Rúbricas", "Escribir manualmente", "Corrección"} <= set(usados)
      and not faltan,
      (usados, faltan))
# Al profesor se le habla de usted, como en el manual y la guía. Solo formas
# que no pueden ser de usted («elige» o «revisa» sí pueden: «usted la revisa»).
TUTEO = re.compile(r"\b(tú|tu|tus|quieres|puedes|tienes|eliges|elijas|marques|marcaste|apruebas|decides|confíes|"
                   r"respondas|cambias|lees|ves|vas|escribes|revisas)\b", re.I)
errores_cuestionario = " ".join(e for e in (
    C.validar(USOS, "")[1], C.validar(USOS, "experimento")[1], C.validar(USOS, "x")[1],
    C.validar(P["revision"], "x")[1], C.validar(P["nota_max"], "abc")[1],
    C.validar(P["tutoria_hora"], "25")[1]) if e)
tuteo = TUTEO.findall(" ".join([textos, errores_cuestionario, *(p.corto for p in C.PREGUNTAS)]))
check("el cuestionario, sus errores y «Lo que sigue» tratan de usted", not tuteo, tuteo)

# MODULOS: lo que se ve del sitio, con los nombres de la página.
worker_ts = (RAIZ / "web" / "src" / "index.ts").read_text(encoding="utf-8")
modulos_worker = re.findall(r'"([a-z]+)"', re.search(r"const MODULOS = \[(.*?)\];", worker_ts, re.S).group(1))
check("MODULOS son los del Worker, en su orden, y cada uno lo prende un uso o la forma de corregir",
      list(C.MODULOS) == modulos_worker
      and {m for ms in C.MODULOS_DE_USO.values() for m in ms} | set(C.MODULOS_DE_CORRECCION.values())
      == set(modulos_worker)
      and set(C.MODULOS_DE_USO) == {o.clave for o in USOS.opciones}, (list(C.MODULOS), modulos_worker))
check("con pauta, Tests trae «Afinar la pauta»; con rúbrica, las rúbricas; nadie las marca",
      perfil_con(usos="tests").parametros()["MODULOS"] == "tests,criterio"
      and perfil_con(usos="tests", correccion="rubrica").parametros()["MODULOS"] == "tests,rubricas")
check("sin nota prende Tests, el seguimiento y el análisis",
      perfil_con(usos="tests", con_nota="no").parametros()["MODULOS"] == "tests,seguimiento,analisis,criterio")
todo = perfil_con(usos="tests,tareas,seguimiento,analisis,experimento")
check("con todo marcado, MODULOS trae los cinco y Afinar la pauta, en orden, y la guía no habla de Módulos activos",
      todo.parametros()["MODULOS"] == "tests,tareas,seguimiento,analisis,experimento,criterio"
      and not any("Módulos activos" in paso for paso in todo.guia()), todo.parametros())
check("MODULOS sale en el orden del sitio aunque las respuestas vengan en otro (la regla del Worker)",
      C.Perfil({"usos": ("experimento", "tests")}).modulos() == ["tests", "experimento", "criterio"])
con_rubricas = perfil_con(usos="tests", correccion="rubrica")
guia_rubricas = " ".join(con_rubricas.guia())
guia_pauta = " ".join(perfil_con(usos="tests").guia())
check("con rúbrica, «Lo que sigue» dice dónde se generan, que sin aprobar no se corrige y cómo volver a la pauta",
      "Configuración › Tests › Rúbricas y aprobarlas" in guia_rubricas and "no se corrige" in guia_rubricas
      and "Configuración › Tests › Corrección" in guia_rubricas and "Probar criterio" not in guia_rubricas
      and "Rúbricas" not in guia_pauta and "Probar criterio" in guia_pauta, guia_rubricas)
check("si la escribe el docente, «Lo que sigue» lo manda a «Escribir manualmente»",
      "«Escribir manualmente»" in " ".join(perfil_con(usos="tests", correccion="rubrica", autor_rubrica="docente").guia()))
check("los semestres nuevos corrigen como se eligió: correccion en configuracion.json",
      json.loads(con_rubricas.archivos()["configuracion.json"]).get("correccion") == "rubrica"
      and json.loads(perfil_con(usos="tests").archivos()["configuracion.json"]).get("correccion") == "pauta")


def pasadas_de(**dadas):
    conf = json.loads(perfil_con(**dadas).archivos()["configuracion.json"])
    return {k: conf[k] for k in ("verificar_correccion", "comentario_enfocado") if k in conf}


check("con rúbrica se pregunta cuántas veces pasa la IA, después de quién la escribe, y parte revisada",
      [p.clave for p in C.PREGUNTAS][3:5] == ["autor_rubrica", "pasadas"]
      and [o.clave for o in P["pasadas"].opciones] == ["una", "revisada", "comentario"]
      and respuestas_con(usos="tests", correccion="rubrica")["pasadas"] == "revisada"
      and "pasadas" not in respuestas_con(usos="tests"))
check("las pasadas van a configuracion.json: revisada, con comentario, una vez (nada) y con pauta (nada)",
      pasadas_de(usos="tests", correccion="rubrica") == {"verificar_correccion": True}
      and pasadas_de(usos="tests", correccion="rubrica", pasadas="comentario")
      == {"verificar_correccion": True, "comentario_enfocado": True}
      and pasadas_de(usos="tests", correccion="rubrica", pasadas="una") == {}
      and pasadas_de(usos="tests") == {})


# La escala de Tests.
def escala_de(**dadas):
    pf = perfil_con(**dadas)
    datos = json.loads(pf.archivos()["escala_notas.json"])
    return pf, datos, modulo_escala.desde_dict(datos)


pf, datos, e = escala_de(usos="tests")
check("con nota y Enter en todo: de 1,0 a 7,0, exigencia 60 % y 4,0 al 60 %",
      pf.respuestas["calificacion"] == "nota" and datos["calificacion"] == "nota"
      and datos["tipo"] == modulo_escala.DOS_TRAMOS
      and datos["exigencia"] == 0.6 and e.nota(Fraction(3, 5)) == 4 and e.nota(1) == 7 and e.nota(0) == 1, datos)
pf, datos, e = escala_de(usos="tests", nota_min="10", nota_max="70", exigencia="50")
check("con nota: la mínima, la máxima y la exigencia son campos, y la aprobación parte en la del medio",
      pf.respuestas["aprobacion"] == "40.0" and e.nota(Fraction(1, 2)) == 40 and e.nota(1) == 70,
      (pf.respuestas, datos))
pf, datos, e = escala_de(usos="tests", exigencia="0")
check("con exigencia 0 no pregunta la aprobación y la escala es lineal",
      "aprobacion" not in pf.respuestas and datos["tipo"] == modulo_escala.LINEAL
      and e.nota(Fraction(1, 2)) == 4, datos)
pf, datos, e = escala_de(usos="tests", calificacion="porcentaje")
check("con porcentaje: de 0 a 100 sin decimales, sin preguntar notas, y el correo dice LOGRO",
      not {"nota_min", "nota_max", "exigencia"} & set(pf.respuestas) and datos["decimales"] == 0
      and e.etiqueta("50") == ("LOGRO", "50 %")
      and e.nota(Fraction(1, 2)) == 50 and e.nota(1) == 100, datos)
pf, datos, e = escala_de(usos="tests", calificacion="puntaje", puntaje_max="20")
check("con puntaje: de 0 al puntaje máximo elegido, y el correo dice PUNTAJE sobre ese máximo",
      pf.respuestas["puntaje_max"] == "20" and e.nota(1) == 20 and e.nota(Fraction(1, 4)) == 5
      and e.etiqueta("5,0") == ("PUNTAJE", "5,0 / 20"), datos)
pf, datos, e = escala_de(usos="tests", con_nota="no")
check("sin nota: no pregunta cómo se califica ni qué números dice el correo; el logro queda en porcentaje",
      not {"calificacion", "correo", "nota_min"} & set(pf.respuestas) and datos["maxima"] == 100
      and datos["calificacion"] == "porcentaje"
      and json.loads(pf.archivos()["configuracion.json"])["correo_muestra"] == "nada", pf.respuestas)
check("la máxima tiene que superar a la mínima y la aprobación quedar entre las dos",
      C.validar(P["nota_max"], "1,0", {"nota_min": "1.0"})[1] is not None
      and C.validar(P["aprobacion"], "7", {"nota_min": "1.0", "nota_max": "7.0"})[1] is not None
      and C.validar(P["aprobacion"], "1", {"nota_min": "1.0", "nota_max": "7.0"})[1] is not None
      and C.validar(P["aprobacion"], "3,5", {"nota_min": "1.0", "nota_max": "7.0"}) == ("3.5", None))
con_tareas = {"usos": ("tests", "tareas")}
check("con Tareas, la mínima y la máxima son también las de Tareas, con los límites del Worker",
      C.validar(P["nota_min"], "0,5", con_tareas)[1] == "En Tareas la nota mínima va de 1,0 a 6,9."
      and C.validar(P["nota_max"], "12", {**con_tareas, "nota_min": "1.0"})[1]
      == "En Tareas la nota máxima llega hasta 10,0."
      and C.validar(P["nota_min"], "0,5", {"usos": ("tests",), "calificacion": "nota"}) == ("0.5", None)
      and "NOTA_MIN: (v) => /^\\d+(\\.\\d+)?$/.test(v) && Number(v) >= 1 && Number(v) <= 6.9" in worker_ts)
check("solo Tareas: pregunta la nota mínima, la máxima y la tutoría, nada de Tests",
      respuestas_con(usos="tareas") == {"usos": ("tareas",), "nota_min": "1.0", "nota_max": "7.0",
                                        "tutoria": "manual"},
      respuestas_con(usos="tareas"))

# La tutoría: con Tests o con Tareas, con el texto de lo que atiende.
TUTORIA = P["tutoria"]
solo_tests, solo_tareas, las_dos = ({"usos": u} for u in (("tests",), ("tareas",), ("tests", "tareas")))
f_tests, f_tareas, f_las_dos = (C.ficha(TUTORIA, r) for r in (solo_tests, solo_tareas, las_dos))
detalles_tutoria = {f["texto"]: {o["clave"]: o["detalle"] for o in f["opciones"]} for f in (f_tests, f_tareas, f_las_dos)}
check("la tutoría se pregunta con Tests o con solo Tareas, y no sin ninguno",
      C.aplica(TUTORIA, solo_tests) and C.aplica(TUTORIA, solo_tareas) and C.aplica(TUTORIA, las_dos)
      and not C.aplica(TUTORIA, {}) and f_tareas["aplica"])
check("solo Tareas: la pregunta habla del feedback de la tarea y el botón está en Tareas",
      f_tareas["texto"] == "Si un alumno responde preguntando por el feedback de su tarea, ¿qué hace la tutoría?"
      and detalles_tutoria[f_tareas["texto"]]["manual"] == "Desde Tareas › Responder dudas."
      and "feedback" in detalles_tutoria[f_tareas["texto"]]["diaria"] and "misma tarea" in f_tareas["nota"]
      and "Tests" not in f_tareas["texto"] + f_tareas["nota"] + " ".join(detalles_tutoria[f_tareas["texto"]].values()),
      f_tareas)
check("solo Tests: la pregunta de siempre, desde Tests › Responder dudas",
      f_tests["texto"] == TUTORIA.texto and detalles_tutoria[f_tests["texto"]]["manual"] == "Desde Tests › Responder dudas."
      and "tarea" not in f_tests["texto"] + f_tests["nota"], f_tests)
check("con los dos: la corrección de Tests o el feedback de la tarea, desde Tests, que atiende las dos",
      "en Tests o por el feedback de su tarea" in f_las_dos["texto"]
      and "atiende también las de Tareas" in detalles_tutoria[f_las_dos["texto"]]["manual"]
      and "el mismo test o la misma tarea" in f_las_dos["nota"], f_las_dos)
check("las opciones son las mismas en los tres casos: cambia solo el texto",
      [o["clave"] for o in f_tareas["opciones"]] == [o["clave"] for o in f_tests["opciones"]]
      == [o["clave"] for o in f_las_dos["opciones"]] == ["diaria", "manual", "nunca"]
      and [o["titulo"] for o in f_tareas["opciones"]] == [o.titulo for o in TUTORIA.opciones]
      and f_tareas["defecto"] == "manual")
solo_tareas_diaria = perfil_con(usos="tareas", tutoria="diaria", tutoria_hora="7")
check("solo Tareas con tutoría diaria: queda encendida con su hora, igual que con Tests",
      solo_tareas_diaria.parametros() == {"MODULOS": "tareas", "TUTORIA_AUTOMATICA": "true", "TUTORIA_HORA": "07:00",
                                          "GRUPO_CONTROL_TRATAMIENTO": "false", "NOTA_MIN": "1.0", "NOTA_MAX": "7.0"}
      and "cada día a las 07:00" in " ".join(solo_tareas_diaria.guia()), solo_tareas_diaria.parametros())
guia_manual_tareas = " ".join(perfil_con(usos="tareas").guia())
guia_manual_las_dos = " ".join(perfil_con(usos="tests,tareas").guia())
check("«Lo que sigue» con la tutoría a mano: Tareas › Responder dudas sin Tests; con Tests, la de Tests",
      "feedback de sus tareas: Tareas › Responder dudas." in guia_manual_tareas
      and "Tests › Responder dudas" not in guia_manual_tareas
      and "Tests › Responder dudas, que atiende también las de Tareas." in guia_manual_las_dos
      and "Tareas › Responder dudas" not in guia_manual_las_dos
      and "Responder dudas" not in " ".join(perfil_con(usos="tareas", tutoria="nunca").guia()),
      (guia_manual_tareas, guia_manual_las_dos))
tareas_js = (RAIZ / "web" / "public" / "tareas.js").read_text(encoding="utf-8")
check("la pestaña Responder dudas de Tareas existe y se ve solo sin Tests",
      'titulo: "Responder dudas", flujo: "tests.tutoria"' in tareas_js
      and '...(conTests ? [] : [{ rotulo: "En cualquier momento", pestanas: [{ id: "tutoria", titulo: "Responder dudas" }] }])'
      in tareas_js)

# Los parámetros del sitio.
diaria = perfil_con(usos="tests,experimento", tutoria="diaria", tutoria_hora="20")
check("tutoría diaria: queda encendida, con la hora en punto como la valida el Worker",
      diaria.parametros() == {"MODULOS": "tests,experimento,criterio", "TUTORIA_AUTOMATICA": "true",
                              "TUTORIA_HORA": "20:00", "GRUPO_CONTROL_TRATAMIENTO": "true"}
      and "TUTORIA_HORA: (v) => horaEnPunto(v)" in worker_ts
      and "cada día a las 20:00" in " ".join(diaria.guia()), diaria.parametros())
check("con el experimento se pregunta en cuántos grupos (de 2 a 50, 2 con Enter); sin él, no",
      respuestas_con(usos="tests,experimento")["n_grupos"] == "2"
      and "n_grupos" not in respuestas_con(usos="tests")
      and C.validar(P["n_grupos"], "35", {"usos": ("tests", "experimento")}) == ("35", None)
      and C.validar(P["n_grupos"], "1", {})[1] == "Va de 2 a 50."
      and C.validar(P["n_grupos"], "51", {})[1] == "Va de 2 a 50."
      and C.validar(P["n_grupos"], "2,5", {})[1] == "Sin decimales.")
treinta_y_cinco = perfil_con(usos="tests,experimento", n_grupos="35")
grupos_35 = json.loads(treinta_y_cinco.archivos()["configuracion.json"]).get("grupos")
check("los semestres nuevos parten con esos grupos: «Grupo 1» a «Grupo 35» en configuracion.json",
      grupos_35 == [f"Grupo {i}" for i in range(1, 36)]
      and "los 35 grupos" in " ".join(treinta_y_cinco.guia())
      and "grupos" not in json.loads(perfil_con(usos="tests").archivos()["configuracion.json"]), grupos_35)
subido_35 = dict(plantilla.archivos(datos_curso, reemplazos=treinta_y_cinco.archivos()))
check("y al subir la plantilla no se pisan con los dos de siempre",
      json.loads(subido_35["configuracion.json"])["grupos"] == grupos_35
      and json.loads(dict(plantilla.archivos(datos_curso, reemplazos=perfil_con(usos="tests").archivos()))
                     ["configuracion.json"])["grupos"] == ["Grupo 1", "Grupo 2"])
check("tutoría manual o nunca: apagada y sin hora",
      all(perfil_con(usos="tests", tutoria=t).parametros() == {
          "MODULOS": "tests,criterio", "TUTORIA_AUTOMATICA": "false", "GRUPO_CONTROL_TRATAMIENTO": "false"}
          for t in ("manual", "nunca")))

# Los archivos de la plantilla.
pregunta = "tests_semanales/prompts/correo_pregunta.md"
correccion = "tests_semanales/prompts/correo_correccion.md"


def de_la_plantilla(ruta):
    return (plantilla.PLANTILLA / ruta).read_text(encoding="utf-8").replace("\r\n", "\n").encode("utf-8")


check("cada frase que cambia el cuestionario está tal cual en la plantilla",
      all(viejo.encode("utf-8") in de_la_plantilla(ruta)
          for cambios in (C.SIN_NOTA, C.SIN_NUMEROS) for ruta, pares in cambios.items() for viejo, _ in pares))
sin_nota = perfil_con(usos="tests", con_nota="no").archivos()
con_nota = perfil_con(usos="tests").archivos()
sin_numeros = perfil_con(usos="tests", correo="nada").archivos()
check("sin nota, el correo de la pregunta no promete una y la encuesta no pide un número",
      b"nota preliminar" not in sin_nota[pregunta] and "comentarios sobre ellas".encode() in sin_nota[pregunta]
      and b"del 1 al 7" not in sin_nota[correccion])
check("con nota los correos quedan como en la plantilla; con «ningún número» solo cambia la encuesta",
      con_nota[pregunta] == de_la_plantilla(pregunta) and con_nota[correccion] == de_la_plantilla(correccion)
      and sin_numeros[pregunta] == de_la_plantilla(pregunta) and b"del 1 al 7" not in sin_numeros[correccion])
config_plantilla = json.loads(de_la_plantilla("configuracion.json"))
check("«las primeras semanas» parte en revisión, «salen solas» es auto, y lo demás de la plantilla se conserva",
      json.loads(perfil_con(usos="tests", revision="primero").archivos()["configuracion.json"])["revision"]
      == "revisar"
      and json.loads(perfil_con(usos="tests", revision="auto", correo="puntajes").archivos()["configuracion.json"])
      == {**config_plantilla, "revision": "auto", "correo_muestra": "puntajes", "correccion": "pauta"})
VALORES_PLANTILLA = {"CURSO": "ZZ9999", "NOMBRE_CURSO": "Curso de Prueba", "FIRMA": "Equipo ZZ9999"}
llenos = dict(plantilla.archivos(VALORES_PLANTILLA, reemplazos=sin_nota))
check("los correos que cambia el cuestionario también se llenan con los datos del curso",
      not any(f"«{m}»" in llenos[r].decode("utf-8") for r in (pregunta, correccion) for m in plantilla.MARCAS)
      and "Equipo ZZ9999" in llenos[pregunta].decode("utf-8")
      and "comentarios sobre ellas" in llenos[pregunta].decode("utf-8"))

# En la terminal, de punta a punta.
env = Entorno(Path(tempfile.mkdtemp()) / ".env")
preg, cola, vista = preguntas_con(["4", "2", "", "", ""])
salida = []
perfil = C.preguntar(preg, env, salida.append)
check("solo Tareas: tras un error vuelve a pedir el número, y pregunta la nota mínima, la máxima y la tutoría",
      not cola and perfil.respuestas == {"usos": ("tareas",), "nota_min": "1.0", "nota_max": "7.0",
                                         "tutoria": "manual"}
      and "marque también" in junto(vista) and "Nota mínima [1,0]: " in vista
      and "preguntando por el feedback de su tarea" in junto(vista)
      and "Desde Tareas › Responder dudas." in junto(vista), (perfil.respuestas, vista))
check("las respuestas quedan en el .env",
      env.get("CUESTIONARIO_USOS") == "tareas" and env.get("CUESTIONARIO_NOTA_MIN") == "1.0"
      and env.get("CUESTIONARIO_TUTORIA") == "manual")
check("solo Tareas: el sitio muestra Tareas, tutoría automática apagada (a mano), un grupo y notas de Tareas "
      "de 1,0 a 7,0; la plantilla no cambia",
      perfil.parametros() == {"MODULOS": "tareas", "TUTORIA_AUTOMATICA": "false", "GRUPO_CONTROL_TRATAMIENTO": "false",
                              "NOTA_MIN": "1.0", "NOTA_MAX": "7.0"} and perfil.archivos() == {},
      perfil.parametros())
guia_tareas = " ".join(perfil.guia())
check("solo Tareas: la lista de alumnos está en Configuración › Semestre › Alumnos y lo demás se prende en "
      "Módulos activos",
      "Configuración › Semestre › Alumnos" in guia_tareas and "Parámetros › Módulos activos" in guia_tareas, guia_tareas)
preg, cola, vista = preguntas_con([])
salida = []
otra = C.preguntar(preg, Entorno(env.ruta), salida.append)
check("al correr de nuevo no vuelve a preguntar: muestra lo respondido",
      otra.respuestas == perfil.respuestas and not vista
      and any("Ya respondido" in s for s in salida) and any("Tareas grupales" in s for s in salida), salida)
preg, cola, vista = preguntas_con(["1", "1", "1", "3", "2", "3", "1", "20"])
otra = C.preguntar(preg, Entorno(env.ruta), [].append, de_nuevo=True)
check("con de_nuevo pregunta todo otra vez",
      not cola and otra.respuestas == {"usos": ("tests",), "con_nota": "si", "correccion": "pauta",
                                       "revision": "auto", "calificacion": "porcentaje", "correo": "nada",
                                       "tutoria": "diaria", "tutoria_hora": "20:00"},
      otra.respuestas)
env2 = Entorno(env.ruta)
check("lo que ya no se pregunta se borra del .env, y lo guardado se lee igual",
      not env2.get("CUESTIONARIO_NOTA_MIN") and env2.get("CUESTIONARIO_TUTORIA_HORA") == "20:00"
      and C.Perfil.desde_env(env2).respuestas == otra.respuestas)
env2.set("CUESTIONARIO_TUTORIA_HORA", "18:30")
check("una respuesta del .env que no sirve obliga a responder de nuevo", C.Perfil.desde_env(env2) is None)
antiguo = Entorno(Path(tempfile.mkdtemp()) / ".env")
for clave, valor in (("USOS", "tareas"), ("NOTA_MIN", "1.0"), ("NOTA_MAX", "7.0")):
    antiguo.set(C.PREFIJO + clave, valor)
check("un .env de solo Tareas de cuando no se preguntaba la tutoría obliga a responder de nuevo",
      C.Perfil.desde_env(antiguo) is None)


def perfil_tests(**cambios):
    return perfil_con(usos="tests", **cambios)


class D1Falsa:
    def __init__(self):
        self.consultas = []

    def consulta_d1(self, base, sql, params=None, lectura=False):
        self.consultas.append((sql, params))
        return []


ctx, salida, cola = contexto_real({"CLOUDFLARE_D1_ID": "uuid-1"})
d1 = D1Falsa()
aplicar_parametros(ctx, d1, perfil)
aplicar_parametros(ctx, d1, perfil_tests(tutoria="diaria"), reemplazar=True)
(sql_instalar, p_instalar), (sql_cambiar, p_cambiar) = d1.consultas
check("al instalar: INSERT OR IGNORE con una fila por parámetro; el comando cuestionario reemplaza",
      sql_instalar.startswith("INSERT OR IGNORE") and "ON CONFLICT" not in sql_instalar
      and p_instalar[0::3] == ["MODULOS", "TUTORIA_AUTOMATICA", "GRUPO_CONTROL_TRATAMIENTO", "NOTA_MIN", "NOTA_MAX"]
      and "ON CONFLICT(clave) DO UPDATE" in sql_cambiar
      and p_cambiar[0::3] == ["MODULOS", "TUTORIA_AUTOMATICA", "TUTORIA_HORA", "GRUPO_CONTROL_TRATAMIENTO"],
      d1.consultas)
check("y la hora de la tutoría la dice en palabras",
      any("la tutoría responde cada día a las 18:00 (hora de Chile)" in s for s in salida), salida)
base = sqlite3.connect(":memory:")
base.execute("CREATE TABLE parametros (clave TEXT PRIMARY KEY, valor TEXT NOT NULL, "
             "actualizado TEXT NOT NULL, por TEXT)")
base.execute("INSERT INTO parametros VALUES ('TUTORIA_AUTOMATICA', 'true', 'antes', 'profe@x.cl')")
base.execute("INSERT INTO parametros VALUES ('MODULOS', 'tareas,tests', 'antes', 'profe@x.cl')")
base.execute(sql_instalar, p_instalar)
antes = dict(base.execute("SELECT clave, valor FROM parametros"))
base.execute(sql_cambiar, p_cambiar)
despues = dict(base.execute("SELECT clave, valor FROM parametros"))
check("en SQLite: instalar no pisa la tutoría ni los módulos que el profesor prendió; el cuestionario sí los cambia",
      antes["TUTORIA_AUTOMATICA"] == "true" and antes["NOTA_MIN"] == "1.0" and antes["MODULOS"] == "tareas,tests"
      and despues["TUTORIA_AUTOMATICA"] == "true" and despues["TUTORIA_HORA"] == "18:00"
      and despues["GRUPO_CONTROL_TRATAMIENTO"] == "false" and despues["MODULOS"] == "tests,criterio",
      (antes, despues))
base = sqlite3.connect(":memory:")
base.execute("CREATE TABLE parametros (clave TEXT PRIMARY KEY, valor TEXT NOT NULL, "
             "actualizado TEXT NOT NULL, por TEXT)")
base.execute(sql_instalar, p_instalar)
check("en SQLite: en una base nueva, instalar deja MODULOS con lo marcado",
      dict(base.execute("SELECT clave, valor FROM parametros"))["MODULOS"] == "tareas")

# El nombre del remitente sale del código del curso: al instalar se propone y
# después manda lo que se puso en la página.
ctx, salida, cola = contexto_real({"CLOUDFLARE_D1_ID": "uuid-1", "CURSO": "zz9999"})
d1 = D1Falsa()
aplicar_parametros(ctx, d1, perfil)
aplicar_parametros(ctx, d1, perfil_tests(tutoria="diaria"), reemplazar=True)
(sql_instalar, p_instalar), (sql_cambiar, p_cambiar) = d1.consultas
remitente_al_instalar = dict(zip(p_instalar[0::3], p_instalar[1::3])).get("NOMBRE_REMITENTE")
check("al instalar, NOMBRE_REMITENTE queda en «Coordinación» y el código del curso, con INSERT OR IGNORE",
      remitente_al_instalar == "Coordinación ZZ9999" and sql_instalar.startswith("INSERT OR IGNORE"),
      (sql_instalar, p_instalar))
check("el comando cuestionario no lo toca", "NOMBRE_REMITENTE" not in p_cambiar[0::3], p_cambiar)
check("y lo dice en palabras", any("a nombre de «Coordinación ZZ9999»" in s for s in salida), salida)
base = sqlite3.connect(":memory:")
base.execute("CREATE TABLE parametros (clave TEXT PRIMARY KEY, valor TEXT NOT NULL, "
             "actualizado TEXT NOT NULL, por TEXT)")
base.execute("INSERT INTO parametros VALUES ('NOMBRE_REMITENTE', 'Equipo docente', 'antes', 'profe@x.cl')")
base.execute(sql_instalar, p_instalar)
check("en SQLite: reinstalar no pisa el nombre que se puso en la página",
      dict(base.execute("SELECT clave, valor FROM parametros"))["NOMBRE_REMITENTE"] == "Equipo docente")
check("sin código del curso no se inventa un nombre",
      remitente_por_defecto("") == "" and remitente_por_defecto(None) == ""
      and remitente_por_defecto(" in3401 ") == "Coordinación IN3401")

archivos_cuestionario = perfil_tests(correo="nada").archivos()


def subir_con(pisar):
    red = Red([("GET", r"/api/motor/archivos/_template$", 200,
                [{"ruta": "configuracion.json"}, {"ruta": "tests_semanales/prompts/tutoria.md"}]),
               ("PUT", r"/api/motor/archivo/_template/", 201, {"ok": True})])
    r = cfl.subir_plantilla(Ejecutor(abrir=red, escribir=lambda *a: None), "https://zz.workers.dev", "t",
                            VALORES_PLANTILLA, espera=0, reemplazos=archivos_cuestionario, pisar=pisar)
    puts = {u.rsplit("/_template/", 1)[1]: (d, {k.lower(): v for k, v in h.items()})
            for m, u, d, h in red.pedidos if m == "PUT"}
    return r, puts


r, puts = subir_con(pisar=False)
check("al instalar: la escala nueva sube; configuracion.json que ya estaba no se toca",
      "escala_notas.json" in puts and "configuracion.json" not in puts
      and puts["escala_notas.json"][1].get("if-none-match") == "*"
      and "configuracion.json" in r["ya_estaban"], sorted(puts))
r, puts = subir_con(pisar=True)
check("el comando cuestionario reemplaza configuracion.json (sin If-None-Match) y nada más de lo que estaba",
      r["reemplazados"] == ["configuracion.json"] and "if-none-match" not in puts["configuracion.json"][1]
      and json.loads(puts["configuracion.json"][0]) == {**config_plantilla, "revision": "revisar",
                                                         "correo_muestra": "nada", "correccion": "pauta",
                                                         "grupos": ["Grupo 1", "Grupo 2"]}
      and "tests_semanales/prompts/tutoria.md" not in puts, r)
rutas = [ruta for ruta, _ in plantilla.archivos(VALORES_PLANTILLA, reemplazos=archivos_cuestionario)]
check("la plantilla con reemplazos: configuracion.json una vez y escala_notas.json agregado, en orden",
      rutas.count("configuracion.json") == 1 and "escala_notas.json" in rutas and rutas == sorted(rutas))

# Tests con nota y pauta (Enter), que se corrija sola, con puntaje (Enter: 10), correo sin números y sin tutoría.
ctx, salida = contexto_simulado({"CURSO": "ZZ9999"}, ["1", "", "", "3", "3", "", "3", "3"])
codigo = main(["cuestionario", "--simular"], ctx)
check("cuestionario sin instalar: guarda las respuestas y no pide nada a la nube",
      codigo == 0 and ctx.env.get("CUESTIONARIO_USOS") == "tests" and ctx.env.get("CUESTIONARIO_PUNTAJE_MAX") == "10"
      and not ctx.ej.registro and any("Se aplican al instalar" in str(s) for s in salida), salida)
# Tests y seguimiento, con nota y pauta (Enter), primeras semanas en revisión, nota con Enter, solo
# puntajes, tutoría a las 19:00.
ctx, salida = contexto_simulado(COMPLETO, ["1,3", "", "", "2", "1", "", "", "", "", "2", "1", "19"])
codigo = main(["cuestionario", "--simular"], ctx)
reg = "\n".join(ctx.ej.registro)
texto = "\n".join(map(str, salida))
check("cuestionario con el curso instalado: cambia los parámetros y la plantilla de los semestres nuevos",
      codigo == 0 and re.search(r"POST .*/query", reg)
      and re.search(r"PUT .*/_template/configuracion\.json", reg)
      and "la tutoría responde cada día a las 19:00 (hora de Chile)" in texto
      and "Los semestres nuevos nacen con estas respuestas" in texto, reg[-600:] + texto[-1200:])

titulo("lo pegado en un campo oculto llega limpio")
from instalador.comun import limpiar_pegado  # noqa: E402
check("quita las marcas del pegado entre corchetes",
      limpiar_pegado("\x1b[200~abc_123-XYZ\x1b[201~") == "abc_123-XYZ")
check("Ctrl+V como carácter no cuenta como valor", limpiar_pegado("\x16") == "")
preg = Preguntador(leer=lambda _t: "", leer_secreto=lambda _t: "\x1b[200~tok-1\x1b[201~\r\n", escribir=lambda *_a: None)
check("pedir un secreto pegado devuelve solo el secreto", preg.pedir("Token", secreto=True) == "tok-1")
dichos = []
preg = Preguntador(leer=lambda _t: "", leer_secreto=lambda _t: "cfut_" + "x1Y2z3" * 8 * 1 + "cfut_" + "x1Y2z3" * 8,
                   escribir=lambda *a: dichos.append(" ".join(map(str, a))))
check("un token pegado dos veces queda una vez, y se dice cuántos caracteres llegaron",
      preg.pedir("Token", secreto=True) == "cfut_" + "x1Y2z3" * 8 and any("recibidos 53 caracteres" in d for d in dichos),
      dichos)
check("la firma rechaza algo que parece un token",
      validar.error_nombre("cfut_" + "a1B2" * 10) is not None and validar.error_nombre("Equipo PRUEBA1") is None)

sys.exit(resultado())
