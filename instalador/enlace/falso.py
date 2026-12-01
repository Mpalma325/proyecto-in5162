"""
Una nube inventada para recorrer el enlace de instalación sin tocar nada real.

Reemplaza lo que el instalador usa para salir del equipo: `subprocess.run`
(gcloud, npx wrangler, node, npm), `urlopen` (Cloudflare, OpenAI, el sitio
publicado y el tokeninfo de Google) y las clases de SMTP e IMAP. Guarda lo que
se va «creando», así que una segunda corrida encuentra lo que dejó la primera,
como la nube de verdad.

Algunos valores hacen fallar a propósito, para ver en la página los caminos
que no son el feliz (son los de docs/guia_instalacion/06_problemas.md):

- una contraseña de aplicación que contiene «rechaz»: Gmail la rechaza;
- la clave de OpenAI «sk-sin-saldo»: la cuenta no tiene saldo;
- un token de Cloudflare que no empieza con «cf-»: Cloudflare no lo reconoce;
- un token que contiene «sin-r2»: R2 sin activar (se activa al seguir);
- un token que contiene «sin-zt»: Zero Trust sin activar y sin poder activarlo por la API;
- un proyecto que empieza con «tomado»: el id ya es de otra persona;
- un proyecto que empieza con «sin-facturacion»: la cuenta no tiene cuenta de
  facturación hasta que se le dice que siga.

El permiso de Google es un texto «falso.<vence>.<azar>»: el tokeninfo falso lo
acepta mientras no pase <vence>, y gcloud falso responde UNAUTHENTICATED,
como el de verdad, si el archivo del token tiene uno vencido.
"""

from __future__ import annotations

import io
import json
import re
import secrets
import smtplib
import imaplib
import subprocess
import threading
import time
import urllib.error
import urllib.parse
from pathlib import Path

from ..validar import CF_API, OPENAI_API
from .google import TOKENINFO, ALCANCES

CUENTA_GOOGLE = "profesor@ejemplo.cl"
CUENTA_CF = "0123456789abcdef0123456789abcdef"
FACTURACION = ("01A2B3-C4D5E6-F7A8B9", "Mi cuenta de facturación")


def token_falso(segundos: float, cuenta: str = CUENTA_GOOGLE) -> str:
    """Un permiso de Google inventado que vence en `segundos`."""
    return f"falso.{int(time.time() + segundos)}.{secrets.token_hex(6)}.{cuenta}"


def _vence(token: str) -> float | None:
    m = re.fullmatch(r"falso\.(\d+)\.[0-9a-f]+\.(.+)", (token or "").strip())
    return float(m.group(1)) if m else None


class _Respuesta:
    def __init__(self, estado: int, datos: bytes):
        self.status = estado
        self._datos = datos

    def read(self):
        return self._datos

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class NubeFalsa:
    """`correr` reemplaza a subprocess.run, `abrir` a urlopen, y `smtp` e `imap`
    a smtplib.SMTP e imaplib.IMAP4_SSL. `pausa` multiplica las esperas que
    imitan cuánto tarda cada cosa (0 en las pruebas)."""

    def __init__(self, pausa: float = 0.0, client_id: str = "cliente-de-prueba"):
        self.pausa = pausa
        self.client_id = client_id
        self._candado = threading.Lock()
        self.registro: list[str] = []
        # Google Cloud
        self.proyectos: dict[str, dict] = {}
        self.colas: set[str] = set()
        self.secretos: dict[str, list[str]] = {}
        self.cuentas_servicio: set[str] = set()
        self.repositorios: set[str] = set()
        self.servicios: dict[str, str] = {}
        self.presupuestos: set[str] = set()
        self.facturacion_pedida = False
        # Cloudflare
        self.subdominio: str | None = None
        self.bases: dict[str, str] = {}
        self.buckets: set[str] = set()
        self.organizacion: str | None = None
        self.workers: set[str] = set()
        self.apps: list[dict] = []
        self.r2_activo: dict[str, bool] = {}
        self.consultas_zt: dict[str, int] = {}
        # El sitio publicado: la plantilla que se sube por su API.
        self.plantilla: dict[str, bytes] = {}
        nube = self

        class Smtp:
            def __init__(self, host, puerto, timeout=None):
                nube._anotar(f"smtp {host}:{puerto}")

            def ehlo(self):
                pass

            def starttls(self, context=None):
                pass

            def login(self, usuario, clave):
                nube._dormir(0.3)
                if "rechaz" in clave:
                    raise smtplib.SMTPAuthenticationError(535, b"5.7.8 Username and Password not accepted.")

            def quit(self):
                pass

        class Imap:
            def __init__(self, host, puerto, timeout=None):
                nube._anotar(f"imap {host}:{puerto}")

            def login(self, usuario, clave):
                nube._dormir(0.2)

            def logout(self):
                pass

        self.smtp = Smtp
        self.imap = Imap

    # ------------------------------------------------------------ apoyo

    def _anotar(self, texto: str) -> None:
        with self._candado:
            self.registro.append(texto)

    def _dormir(self, segundos: float) -> None:
        if self.pausa:
            time.sleep(segundos * self.pausa)

    def hubo(self, patron: str) -> bool:
        return any(re.search(patron, r) for r in self.registro)

    # ------------------------------------------------------------ programas

    def correr(self, cmd, cwd=None, env=None, input=None, **kw):
        programa = Path(str(cmd[0])).name.lower()
        for fin in (".cmd", ".exe", ".bat", ".ps1"):
            programa = programa.removesuffix(fin)
        args = [str(a) for a in cmd[1:]]
        linea = " ".join([programa, *args])
        self._anotar(linea)
        with self._candado:
            codigo, salida, error = self._programa(programa, args, linea, cwd, env or {}, input)
        return subprocess.CompletedProcess(cmd, codigo, salida, error)

    def _programa(self, programa, args, linea, cwd, env, entrada):
        if programa == "node" and args == ["--version"]:
            return 0, "v22.12.0\n", ""
        if programa == "npx" and args == ["--version"]:
            return 0, "10.9.0\n", ""
        if programa == "gcloud" and args == ["--version"]:
            return 0, "Google Cloud SDK 586.0.0\n", ""
        if programa == "npm" and args[:1] == ["ci"]:
            self._dormir(2)
            return 0, "added 87 packages in 2s\n", ""
        if programa == "npm" and args[:2] == ["run", "preparar"]:
            return 0, "agregaciones.py -> public/py/agregaciones.py\ncriterios.json -> public/py/criterios.json\n", ""
        if programa == "npx" and args[:1] == ["wrangler"]:
            return self._wrangler(args[1:], env)
        if programa == "node" and args[:1] == ["scripts/acceso.mjs"]:
            return self._acceso(args[1:], cwd, env)
        if programa == "gcloud":
            vence = _vence(self._leer(env.get("CLOUDSDK_AUTH_ACCESS_TOKEN_FILE")))
            if vence is None or vence < time.time():
                return 1, "", (f"ERROR: (gcloud.{'.'.join(args[:2])}) UNAUTHENTICATED: Request had invalid "
                               "authentication credentials. Expected OAuth 2 access token, login cookie or "
                               "other valid authentication credential.\n")
            return self._gcloud(args, " ".join(args), entrada)
        return 127, "", f"programa desconocido en la nube falsa: {linea}"

    @staticmethod
    def _leer(ruta) -> str:
        try:
            return Path(ruta).read_text(encoding="utf-8") if ruta else ""
        except OSError:
            return ""

    def _gcloud(self, args, l, entrada):  # noqa: C901 (una rama por comando, como la nube)
        def opcion(nombre):
            for i, a in enumerate(args):
                if a.startswith(f"--{nombre}="):
                    return a.split("=", 1)[1]
                if a == f"--{nombre}" and i + 1 < len(args):
                    return args[i + 1]
            return ""

        no_existe = lambda que: (1, "", f"ERROR: (gcloud) NOT_FOUND: {que} was not found\n")  # noqa: E731
        if l.startswith("projects describe "):
            p = args[2]
            if p not in self.proyectos:
                return 1, "", (f"ERROR: (gcloud.projects.describe) The project ID [{p}] was not found, "
                               "or you do not have permission to access it.\n")
            if "projectNumber" in l:
                return 0, self.proyectos[p]["numero"] + "\n", ""
            return 0, "ACTIVE\n", ""
        if l.startswith("projects create "):
            p = args[2]
            self._dormir(1.5)
            if p.startswith("tomado") or p in self.proyectos:
                return 1, "", ("ERROR: (gcloud.projects.create) Project creation failed. The project ID "
                               "you specified is already in use by another project. Please try an "
                               "alternative ID.\n")
            self.proyectos[p] = {"facturacion": "", "numero": str(100000000000 + len(self.proyectos))}
            return 0, "", f"Create in progress for [https://cloudresourcemanager.googleapis.com/v1/projects/{p}].\n"
        if l.startswith("projects get-iam-policy "):
            return 0, '{"bindings": []}\n', ""
        if l.startswith("projects add-iam-policy-binding "):
            return 0, "Updated IAM policy.\n", ""
        if l.startswith("billing accounts list"):
            sin = any(p.startswith("sin-facturacion") for p in self.proyectos)
            if sin and not self.facturacion_pedida:
                self.facturacion_pedida = True
                return 0, "", ""
            return 0, "\t".join(FACTURACION) + "\n", ""
        if l.startswith("billing accounts describe "):
            return 0, "CLP\n", ""
        if l.startswith("billing projects describe "):
            p = args[3]
            cuenta = self.proyectos.get(p, {}).get("facturacion", "")
            if "billingAccountName" in l:
                return 0, (f"billingAccounts/{cuenta}\n" if cuenta else "\n"), ""
            return 0, ("True\n" if cuenta else "False\n"), ""
        if l.startswith("billing projects link "):
            self.proyectos.setdefault(args[3], {"numero": "100000000099"})["facturacion"] = opcion("billing-account")
            return 0, "billingEnabled: true\n", ""
        if l.startswith("billing budgets list"):
            return 0, "".join(f"{n}\n" for n in sorted(self.presupuestos)), ""
        if l.startswith("billing budgets create"):
            self.presupuestos.add(opcion("display-name"))
            return 0, "", "Created budget.\n"
        if l.startswith("services enable"):
            self._dormir(1.5)
            return 0, "Operation finished successfully.\n", ""
        if l.startswith("tasks queues describe "):
            return (0, f"name: {args[3]}\n", "") if args[3] in self.colas else no_existe(args[3])
        if l.startswith("tasks queues create "):
            self.colas.add(args[3])
            return 0, "", f"Created queue [{args[3]}].\n"
        if "add-iam-policy-binding" in l:
            return 0, "Updated IAM policy.\n", ""
        if l.startswith("secrets describe "):
            return (0, f"name: {args[2]}\n", "") if args[2] in self.secretos else no_existe(args[2])
        if l.startswith("secrets create "):
            self.secretos[args[2]] = [entrada or ""]
            return 0, "", f"Created version [1] of the secret [{args[2]}].\n"
        if l.startswith("secrets versions access latest"):
            nombre = opcion("secret")
            return (0, self.secretos[nombre][-1], "") if nombre in self.secretos else no_existe(nombre)
        if l.startswith("secrets versions add "):
            self.secretos.setdefault(args[3], []).append(entrada or "")
            return 0, "", f"Created version [{len(self.secretos[args[3]])}] of the secret [{args[3]}].\n"
        if l.startswith("secrets versions list "):
            versiones = self.secretos.get(args[3], [])
            return 0, "".join(f"projects/x/secrets/{args[3]}/versions/{i}\n"
                              for i in range(len(versiones), 0, -1)), ""
        if l.startswith("secrets versions destroy "):
            return 0, "", "Destroyed version.\n"
        if l.startswith("iam service-accounts describe "):
            return (0, f"email: {args[3]}\n", "") if args[3] in self.cuentas_servicio else no_existe(args[3])
        if l.startswith("iam service-accounts create "):
            proyecto = opcion("project")
            self.cuentas_servicio.add(f"{args[3]}@{proyecto}.iam.gserviceaccount.com")
            return 0, "", f"Created service account [{args[3]}].\n"
        if l.startswith("artifacts repositories describe "):
            return (0, "format: DOCKER\n", "") if args[3] in self.repositorios else no_existe(args[3])
        if l.startswith("artifacts repositories create "):
            self.repositorios.add(args[3])
            return 0, "", f"Created repository [{args[3]}].\n"
        if l.startswith("artifacts repositories set-cleanup-policies "):
            return 0, "", "Updated cleanup policies.\n"
        if l.startswith("run services describe "):
            url = self.servicios.get(args[3])
            return (0, url + "\n", "") if url else no_existe(args[3])
        if l.startswith("run deploy "):
            servicio = args[2]
            self._dormir(4)
            self.servicios[servicio] = f"https://{servicio}-abc123xyz-uc.a.run.app"
            return 0, "", ("Building using Dockerfile and deploying container to Cloud Run service "
                           f"[{servicio}] in project [{opcion('project')}] region [{opcion('region')}]\n"
                           "Building and deploying new service...\n"
                           "  Uploading sources...done\n"
                           "  Building Container...done\n"
                           "  Creating Revision...done\n"
                           "  Routing traffic...done\n"
                           f"Done.\nService URL: {self.servicios[servicio]}\n")
        if l.startswith("run services update "):
            self._dormir(1)
            return 0, "", "Service updated.\n"
        return 0, "", ""

    def _wrangler(self, args, env):
        if env.get("CLOUDFLARE_API_TOKEN", "")[:3] != "cf-":
            return 1, "", "✘ [ERROR] Authentication error [code: 10000]\n"
        if args[:3] == ["d1", "migrations", "apply"]:
            self._dormir(1)
            return 0, ("Migrations to be applied:\n│ 0001_inicial.sql │\n"
                       "🌀 Executing on remote database DB:\n✅ 0001_inicial.sql\n"), ""
        if args[:3] == ["d1", "migrations", "list"]:
            return 0, "✅ No migrations to apply!\n", ""
        if args[:1] == ["deploy"]:
            self._dormir(2.5)
            config = args[args.index("--config") + 1] if "--config" in args else "wrangler.toml"
            nombre = config.removeprefix("wrangler.").removesuffix(".toml")
            self.workers.add(nombre)
            return 0, (f"Total Upload: 812.44 KiB / gzip: 190.12 KiB\nUploaded {nombre} (3.21 sec)\n"
                       f"Deployed {nombre} triggers (0.80 sec)\n  https://{nombre}.{self.subdominio}.workers.dev\n"), ""
        return 0, "", ""

    def _acceso(self, args, cwd, env):
        """scripts/acceso.mjs: crea las aplicaciones y escribe ACCESO_* en el toml."""
        config = args[args.index("--config") + 1]
        correos = [a for a in args[2:] if "@" in a]
        ruta = Path(cwd or ".") / config
        texto = ruta.read_text(encoding="utf-8")
        equipo = self.organizacion or "curso.cloudflareaccess.com"
        texto = re.sub(r'^ACCESO_EQUIPO = ".*"$', f'ACCESO_EQUIPO = "{equipo}"', texto, flags=re.M)
        texto = re.sub(r'^ACCESO_AUD = ".*"$', 'ACCESO_AUD = "aud' + "0" * 61 + '"', texto, flags=re.M)
        ruta.write_text(texto, encoding="utf-8")
        host = urllib.parse.urlsplit(env.get("WEB_URL", "")).netloc
        curso = re.search(r'^CURSO = "(.*)"$', texto, re.M).group(1)
        nuevas = [(f"{curso} sitio", host), (f"{curso} motor", f"{host}/api/motor"),
                  (f"{curso} subir", f"{host}/api/subir")]
        lineas = [f"Equipo de Access: {equipo}", "Agregado el inicio de sesión con código al correo."]
        for nombre, dominio in nuevas:
            ya = any(a["domain"] == dominio for a in self.apps)
            if not ya:
                self.apps.append({"name": nombre, "domain": dominio})
            lineas.append(f"{'Actualizada' if ya else 'Creada'}: {nombre} ({dominio})")
        lineas += ["", f"Pueden entrar: {', '.join(correos)}",
                   f"{config} actualizado. Falta publicar el sitio."]
        self._dormir(1)
        return 0, "\n".join(lineas) + "\n", ""

    # ------------------------------------------------------------ HTTP

    def abrir(self, req, timeout=None):
        metodo, url = req.get_method(), req.full_url
        self._anotar(f"{metodo} {url}")
        self._dormir(0.1)
        token = (req.get_header("Authorization") or "").removeprefix("Bearer ").strip()
        datos = req.data or b""
        with self._candado:
            estado, cuerpo = self._http(metodo, url, token, datos)
        crudo = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode("utf-8")
        if estado >= 400:
            raise urllib.error.HTTPError(url, estado, "error", {}, io.BytesIO(crudo))
        return _Respuesta(estado, crudo)

    def _http(self, metodo, url, token, datos):
        if url == TOKENINFO:
            recibido = urllib.parse.parse_qs(datos.decode())["access_token"][0]
            vence = _vence(recibido)
            if vence is None or vence < time.time():
                return 400, {"error": "invalid_token", "error_description": "Invalid Value"}
            return 200, {"aud": self.client_id, "azp": self.client_id, "scope": " ".join(ALCANCES),
                         "email": recibido.split(".", 3)[3], "email_verified": "true",
                         "expires_in": str(int(vence - time.time()))}
        if url.startswith(OPENAI_API):
            if token == "sk-sin-saldo":
                return 429, {"error": {"code": "insufficient_quota", "message": "You exceeded your current quota."}}
            if not token.startswith("sk-"):
                return 401, {"error": {"code": "invalid_api_key", "message": "Incorrect API key provided."}}
            return 200, {"choices": [{"message": {"content": "ok"}}]}
        if url.startswith(CF_API):
            return self._cloudflare(metodo, url[len(CF_API):], token, datos)
        if "/api/motor/archivos/_template" in url and metodo == "GET":
            if not self.workers:
                return 404, b"no existe"
            return 200, [{"ruta": r} for r in sorted(self.plantilla)]
        m = re.search(r"/api/motor/archivo/_template/(.+)$", url)
        if m and metodo == "PUT":
            ruta = urllib.parse.unquote(m.group(1))
            self.plantilla[ruta] = datos
            return 201, {"ok": True}
        return 404, b"la nube falsa no conoce esta direccion"

    def _cloudflare(self, metodo, ruta, token, datos):
        ok = lambda r: (200, {"success": True, "errors": [], "result": r})  # noqa: E731
        error = lambda estado, codigo, msg: (estado, {"success": False, "errors": [  # noqa: E731
            {"code": codigo, "message": msg}], "result": None})
        if not token.startswith("cf-"):
            return error(401, 1000, "Invalid API Token")
        if ruta == "/user/tokens/verify":
            return ok({"id": "t", "status": "active"})
        if ruta.startswith("/accounts?"):
            return ok([{"id": CUENTA_CF, "name": "Curso.abc123@gmail.com's Account"}])
        m = re.match(r"/accounts/([0-9a-f]{32})(/[^?]*)(\?.*)?$", ruta)
        if not m:
            return error(404, 7003, "Could not route")
        resto, consulta = m.group(2), m.group(3) or ""
        cuerpo = json.loads(datos.decode() or "{}") if datos else {}
        if resto == "/tokens/verify":
            return ok({"status": "active"})
        if resto == "/workers/subdomain":
            if metodo == "PUT":
                self.subdominio = cuerpo["subdomain"]
                return ok({"subdomain": self.subdominio})
            return ok({"subdomain": self.subdominio}) if self.subdominio else error(404, 10007, "no subdomain")
        if resto == "/workers/scripts":
            return ok([{"id": w} for w in sorted(self.workers)])
        if resto == "/d1/database":
            if metodo == "POST":
                self.bases[cuerpo["name"]] = f"{secrets.token_hex(4)}-0000-4000-8000-{secrets.token_hex(6)}"
                return ok({"uuid": self.bases[cuerpo["name"]], "name": cuerpo["name"]})
            nombre = urllib.parse.parse_qs(consulta.lstrip("?")).get("name", [None])[0]
            return ok([{"name": n, "uuid": u} for n, u in self.bases.items() if nombre in (None, n)])
        if re.fullmatch(r"/d1/database/[^/]+/query", resto):
            return ok([{"results": []}])
        if resto.startswith("/r2/buckets"):
            if "sin-r2" in token and not self.r2_activo.get(token):
                # La primera consulta ve R2 sin activar; después, activado (la persona siguió).
                self.r2_activo[token] = True
                return error(403, 10042, "Please enable R2 through the Cloudflare Dashboard.")
            if resto == "/r2/buckets":
                if metodo == "POST":
                    self.buckets.add(cuerpo["name"])
                    return ok({"name": cuerpo["name"]})
                return ok({"buckets": [{"name": b} for b in sorted(self.buckets)]})
            nombre = urllib.parse.unquote(resto.split("/", 3)[3])
            return ok({"name": nombre}) if nombre in self.buckets else error(404, 10006, "bucket not found")
        if resto == "/access/organizations":
            if metodo == "POST":
                if "sin-zt" in token:
                    return error(403, 10000, "Authentication error")
                self.organizacion = cuerpo["auth_domain"]
                return ok({"auth_domain": self.organizacion})
            if self.organizacion:
                return ok({"auth_domain": self.organizacion})
            if "sin-zt" in token:
                # La revisión del token y la lectura que sigue a los POST fallidos no
                # la encuentran; la siguiente, sí: la persona la activó en el panel.
                self.consultas_zt[token] = self.consultas_zt.get(token, 0) + 1
                if self.consultas_zt[token] > 2:
                    self.organizacion = "abc123-curso.cloudflareaccess.com"
                    return ok({"auth_domain": self.organizacion})
            return error(404, 9999, "organization not found")
        if resto == "/access/apps":
            return ok(list(self.apps))
        return ok([])
