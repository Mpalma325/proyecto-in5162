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

Para recorrer el mantenimiento sin instalar antes, `sembrar()` deja un curso
ya instalado (DEMO1, en el proyecto demo1-cursos) con su configuración
guardada, archivos en el bucket y la base. El servicio en modo de prueba lo
siembra al arrancar. Para el mantenimiento también hay valores que fallan:

- un token de Cloudflare que contiene «otra-cuenta»: alcanza solo otra cuenta,
  no la del curso;
- un token que contiene «no-borra»: Cloudflare rechaza borrar la base, así que
  el desmontaje deja lo de Google para el próximo intento;
- un curso cuyo bucket tiene un archivo «roto»: el respaldo falla y no se
  borra nada (DEMO1 no lo tiene; las pruebas lo agregan).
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

from .. import config_nube, cuestionario, gcp
from ..validar import CF_API, OPENAI_API
from .google import TOKENINFO, ALCANCES

CUENTA_GOOGLE = "profesor@ejemplo.cl"
CUENTA_CF = "0123456789abcdef0123456789abcdef"
OTRA_CUENTA_CF = "fedcba9876543210fedcba9876543210"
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
        # De cada secreto: su proyecto y sus etiquetas (con ellas el enlace busca los cursos).
        self.secretos_info: dict[str, dict] = {}
        self.cuentas_servicio: set[str] = set()
        self.repositorios: set[str] = set()
        self.servicios: dict[str, str] = {}
        self.presupuestos: list[dict] = []
        self.facturacion_pedida = False
        # Cloudflare
        self.subdominio: str | None = None
        self.bases: dict[str, str] = {}
        self.buckets: set[str] = set()
        self.objetos: dict[str, dict[str, bytes]] = {}  # bucket -> {clave: contenido}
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

    # ------------------------------------------------------------ un curso ya instalado

    def sembrar(self, curso: str = "DEMO1", correos: str = "profesor@ejemplo.cl,ayudante@ejemplo.cl") -> dict:
        """Deja `curso` como lo deja una instalación terminada: el proyecto
        <curso>-cursos con el motor y sus secretos, la configuración guardada,
        y en Cloudflare el sitio, Access, la base y el bucket con archivos.
        Devuelve la configuración guardada (sus valores)."""
        c = curso.lower()
        proyecto = f"{c}-cursos"
        web = f"https://{c}.{self.subdominio or proyecto}.workers.dev"
        m = gcp.Motor(curso, proyecto, "us-central1", web)
        with self._candado:
            self.subdominio = self.subdominio or proyecto
            self.proyectos[proyecto] = {"facturacion": FACTURACION[0], "numero": "100000000777", "estado": "ACTIVE"}
            self.colas |= {m.cola, m.cola_simulaciones}
            self.cuentas_servicio.add(m.cuenta)
            self.repositorios.add(gcp.REPOSITORIO)
            self.servicios[m.servicio] = f"https://{m.servicio}-abc123xyz-uc.a.run.app"
            self.presupuestos.append({"name": f"billingAccounts/{FACTURACION[0]}/budgets/{c}",
                                      "displayName": f"{curso.upper()} motor",
                                      "budgetFilter": {"projects": ["projects/100000000777"]}})
            claves = {"openai": "sk-demo-guardada-0123456789", "correo-remitente": f"curso.{c}@gmail.com",
                      "correo-clave": "demoabcdefghijkl", "token-motor": secrets.token_urlsafe(24),
                      "token-web": secrets.token_urlsafe(24)}
            for corto in gcp.SECRETOS:
                self._secreto(m.secreto(corto), claves[corto], proyecto)
            self.bases[c] = f"{secrets.token_hex(4)}-0000-4000-8000-{secrets.token_hex(6)}"
            self.buckets.add(f"{c}-semestres")
            self.objetos[f"{c}-semestres"] = {
                "_template/configuracion.json": b'{"curso": "' + curso.upper().encode() + b'"}\n',
                "2027-1/alumnos.csv": "Nombre,Correo\nAna Pérez,ana@ejemplo.cl\nLuis Soto,luis@ejemplo.cl\n".encode(),
                "2027-1/escala_notas.json": b'{"minima": 1.0, "maxima": 7.0}\n',
            }
            self.workers.add(c)
            self.organizacion = self.organizacion or f"{c}-curso.cloudflareaccess.com"
            host = urllib.parse.urlsplit(web).netloc
            for nombre, dominio in ((f"{curso.upper()} sitio", host), (f"{curso.upper()} motor", f"{host}/api/motor"),
                                    (f"{curso.upper()} subir", f"{host}/api/subir")):
                self.apps.append({"id": secrets.token_hex(8), "name": nombre, "domain": dominio})
            self.plantilla.setdefault("configuracion.json", b"{}")
            _, filas = cuestionario.revisar_textos({"usos": "tests"})
            valores = {
                "CURSO": curso.upper(), "NOMBRE_CURSO": "Curso de demostración", "FIRMA": f"Equipo {curso.upper()}",
                "CORREO_REMITENTE": claves["correo-remitente"], "CLOUDFLARE_ACCOUNT_ID": CUENTA_CF,
                "CLOUDFLARE_D1_ID": self.bases[c], "WEB_URL": web, "GCP_PROYECTO": proyecto,
                "GCP_REGION": "us-central1", "MOTOR_URL": self.servicios[m.servicio],
                "ACCESO_EQUIPO": self.organizacion, "ACCESO_AUD": "aud" + "0" * 61, "ACCESO_CORREOS": correos,
                **{cuestionario.PREFIJO + f["clave"].upper(): f["valor"] for f in filas if not f["error"]},
            }
            self._secreto(config_nube.nombre(curso), config_nube.contenido(valores, "a1b2c3d"), proyecto,
                          {config_nube.ETIQUETA: "config"})
        return valores

    def _secreto(self, nombre: str, valor: str, proyecto: str, etiquetas: dict | None = None) -> None:
        self.secretos[nombre] = [valor]
        self.secretos_info[nombre] = {"proyecto": proyecto, "etiquetas": dict(etiquetas or {})}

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
        if l.startswith("auth list"):
            return 0, f"{CUENTA_GOOGLE}\n", ""
        if l.startswith("projects describe "):
            p = args[2]
            if p not in self.proyectos:
                return 1, "", (f"ERROR: (gcloud.projects.describe) The project ID [{p}] was not found, "
                               "or you do not have permission to access it.\n")
            if "projectNumber" in l:
                return 0, self.proyectos[p]["numero"] + "\n", ""
            return 0, self.proyectos[p].get("estado", "ACTIVE") + "\n", ""
        if l.startswith("projects list"):
            return 0, "".join(f"{p}\n" for p, d in sorted(self.proyectos.items())
                              if d.get("estado", "ACTIVE") == "ACTIVE"), ""
        if l.startswith("projects delete "):
            p = args[2]
            if p not in self.proyectos:
                return no_existe(p)
            self._dormir(1)
            self.proyectos[p]["estado"] = "DELETE_REQUESTED"
            # Lo que vive en el proyecto deja de verse con él.
            for nombre in [n for n, i in self.secretos_info.items() if i["proyecto"] == p]:
                self.secretos.pop(nombre, None)
                self.secretos_info.pop(nombre, None)
            return 0, "", f"Deleted [https://cloudresourcemanager.googleapis.com/v1/projects/{p}].\n"
        if l.startswith("projects create "):
            p = args[2]
            self._dormir(1.5)
            if p.startswith("tomado") or p in self.proyectos:
                return 1, "", ("ERROR: (gcloud.projects.create) Project creation failed. The project ID "
                               "you specified is already in use by another project. Please try an "
                               "alternative ID.\n")
            self.proyectos[p] = {"facturacion": "", "numero": str(100000000000 + len(self.proyectos)),
                                 "estado": "ACTIVE"}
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
            if "--format=json" in args:
                return 0, json.dumps(self.presupuestos), ""
            return 0, "".join(f"{b['displayName']}\n" for b in self.presupuestos), ""
        if l.startswith("billing budgets create"):
            proyecto = opcion("filter-projects").removeprefix("projects/")
            numero = self.proyectos.get(proyecto, {}).get("numero", proyecto)
            self.presupuestos.append({"name": f"billingAccounts/{opcion('billing-account')}/budgets/"
                                              f"{secrets.token_hex(4)}",
                                      "displayName": opcion("display-name"),
                                      "budgetFilter": {"projects": [f"projects/{numero}"]}})
            return 0, "", "Created budget.\n"
        if l.startswith("billing budgets delete "):
            self.presupuestos = [b for b in self.presupuestos if b["name"] != args[3]]
            return 0, "", f"Deleted budget [{args[3]}].\n"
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
        if l.startswith("secrets list"):
            proyecto, filtro = opcion("project"), opcion("filter")
            m = re.fullmatch(r"labels\.([a-z0-9_-]+)=([a-z0-9_-]+)", filtro)
            return 0, "".join(f"{n}\n" for n, i in sorted(self.secretos_info.items())
                              if i["proyecto"] == proyecto and n in self.secretos
                              and (not m or i["etiquetas"].get(m.group(1)) == m.group(2))), ""
        if l.startswith("secrets delete "):
            if args[2] not in self.secretos:
                return no_existe(args[2])
            self.secretos.pop(args[2])
            self.secretos_info.pop(args[2], None)
            return 0, "", f"Deleted secret [{args[2]}].\n"
        if l.startswith("secrets create "):
            etiquetas = dict(x.split("=", 1) for x in opcion("labels").split(",") if "=" in x)
            self._secreto(args[2], entrada or "", opcion("project"), etiquetas)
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
        if args[:2] == ["d1", "export"]:
            base = args[2]
            if base not in self.bases:
                return 1, "", f"✘ [ERROR] Couldn't find DB with name '{base}'\n"
            salida = next((a.split("=", 1)[1] for a in args if a.startswith("--output=")), "")
            self._dormir(1)
            Path(salida).write_text(f"-- copia inventada de la base {base}\nCREATE TABLE alumnos (correo TEXT);\n"
                                    "INSERT INTO alumnos VALUES ('ana@ejemplo.cl');\n", encoding="utf-8")
            return 0, f"🌀 Exporting...\n🌀 Downloading SQL to {salida}\n🎉 Done!\n", ""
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
                self.apps.append({"id": secrets.token_hex(8), "name": nombre, "domain": dominio})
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
        if url.endswith("/salud") and any(url == f"{u}/salud" for u in self.servicios.values()):
            return 200, {"ok": True}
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
        cuenta = OTRA_CUENTA_CF if "otra-cuenta" in token else CUENTA_CF
        if ruta.startswith("/accounts?"):
            return ok([{"id": cuenta, "name": "Curso.abc123@gmail.com's Account" if cuenta == CUENTA_CF
                        else "Otra cuenta"}])
        m = re.match(r"/accounts/([0-9a-f]{32})(/[^?]*)(\?.*)?$", ruta)
        if not m:
            return error(404, 7003, "Could not route")
        if m.group(1) != cuenta:
            return error(404, 7003, "Could not route to /accounts, perhaps your object identifier is invalid?")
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
        if m2 := re.fullmatch(r"/workers/scripts/([^/]+)", resto):
            if metodo == "DELETE":
                if m2.group(1) not in self.workers:
                    return error(404, 10007, "workers.api.error.script_not_found")
                self.workers.discard(m2.group(1))
                return ok(None)
        if m2 := re.fullmatch(r"/access/apps/([^/]+)", resto):
            if metodo == "DELETE":
                antes = len(self.apps)
                self.apps = [a for a in self.apps if a.get("id") != m2.group(1)]
                return ok({"id": m2.group(1)}) if len(self.apps) < antes else error(404, 12130, "app not found")
        if m2 := re.fullmatch(r"/d1/database/([^/]+)", resto):
            if metodo == "DELETE":
                if "no-borra" in token:
                    return error(403, 7500, "Not allowed to delete this database")
                nombre = next((n for n, u in self.bases.items() if u == m2.group(1)), None)
                if nombre is None:
                    return error(404, 7404, "database not found")
                del self.bases[nombre]
                return ok(None)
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
            partes = resto.split("/", 5)  # ["", "r2", "buckets", <bucket>, "objects", <clave>]
            nombre = urllib.parse.unquote(partes[3])
            if nombre not in self.buckets:
                return error(404, 10006, "bucket not found")
            objetos = self.objetos.setdefault(nombre, {})
            if len(partes) == 5 and partes[4] == "objects":
                return 200, {"success": True, "errors": [], "result": [{"key": k} for k in sorted(objetos)],
                             "result_info": {"is_truncated": False}}
            if len(partes) == 6 and partes[4] == "objects":
                clave = urllib.parse.unquote(partes[5])
                if clave not in objetos:
                    return error(404, 10007, "object not found")
                if metodo == "DELETE":
                    del objetos[clave]
                    return ok(None)
                if "roto" in clave:
                    return 500, b"error inventado al leer el archivo"
                return 200, objetos[clave]
            if metodo == "DELETE":
                if objetos:
                    return error(409, 10008, "The bucket you tried to delete is not empty")
                self.buckets.discard(nombre)
                self.objetos.pop(nombre, None)
                return ok(None)
            return ok({"name": nombre})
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
