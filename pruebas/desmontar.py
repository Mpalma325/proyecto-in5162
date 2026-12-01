"""
`instalar.py desmontar` sin nube y sin red.

Se revisa que borre solo lo del curso (otro curso en la misma cuenta de
Cloudflare queda intacto), que respalde antes de borrar y que, si el respaldo
falla o la confirmación no coincide, no borre nada; que el Worker se borre
primero; que el curso base del repositorio no se pueda desmontar, y que un
proyecto de Google con otro nombre se pregunte aparte.
Nombres, correos y claves son inventados: el repositorio es público.
"""

import io
import json
import re
import subprocess
import sys
import tempfile
import urllib.error
from pathlib import Path

sys.path.insert(0, ".")
sys.path.insert(0, "pruebas")
from comun import check, resultado, titulo

from instalador import desmontar as D
from instalador.comun import Ejecutor, Entorno, Falla, Preguntador
from instalador.principal import Contexto

CUENTA = "0123456789abcdef0123456789abcdef"
A = rf"/accounts/{CUENTA}"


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
        self.rutas, self.pedidos = rutas, []

    def __call__(self, req, timeout=None):
        self.pedidos.append((req.get_method(), req.full_url))
        for metodo, patron, estado, cuerpo in self.rutas:
            if metodo == req.get_method() and re.search(patron, req.full_url):
                datos = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode()
                if estado >= 400:
                    raise urllib.error.HTTPError(req.full_url, estado, "x", {}, io.BytesIO(datos))
                return Respuesta(estado, datos)
        raise urllib.error.URLError("la prueba no conoce esta URL")

    def borrados(self):
        return [u.split(f"/accounts/{CUENTA}", 1)[-1] for m, u in self.pedidos if m == "DELETE"]


class Procesos:
    """subprocess.run falso: [(regex del comando, código, stdout)], la primera que calce."""

    def __init__(self, respuestas=()):
        self.respuestas, self.llamadas = list(respuestas), []

    def __call__(self, cmd, **kw):
        linea = " ".join([Path(cmd[0]).stem, *map(str, cmd[1:])])
        self.llamadas.append(linea)
        for patron, codigo, salida in self.respuestas:
            if re.search(patron, linea):
                return subprocess.CompletedProcess(cmd, codigo, salida, "")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    def hubo(self, patron):
        return [l for l in self.llamadas if re.search(patron, l)]


def ok(result):
    return {"success": True, "result": result}


def red_del_curso(objeto_falla=False):
    return Red([
        ("GET", A + r"/workers/scripts$", 200, ok([{"id": "cursoa"}, {"id": "in5162"}, {"id": "cursoab"}])),
        ("GET", A + r"/access/apps$", 200, ok([
            {"id": "app-sitio", "name": "CURSOA sitio", "domain": "cursoa.equipo.workers.dev"},
            {"id": "app-motor", "name": "CURSOA motor", "domain": "cursoa.equipo.workers.dev/api/motor"},
            {"id": "app-otro", "name": "IN5162 sitio", "domain": "in5162.equipo.workers.dev"},
            {"id": "app-parecido", "name": "CURSOAB sitio", "domain": "cursoab.equipo.workers.dev"},
        ])),
        ("GET", A + r"/d1/database$", 200, ok([{"uuid": "d1-a", "name": "cursoa"}, {"uuid": "d1-b", "name": "in5162"}])),
        ("GET", A + r"/r2/buckets$", 200, ok({"buckets": [{"name": "cursoa-semestres"}, {"name": "in5162-semestres"}]})),
        ("GET", A + r"/r2/buckets/cursoa-semestres/objects\?", 200,
         {"success": True, "result": [{"key": "2027-1/alumnos.csv"}, {"key": "2027-1/escala_notas.json"}],
          "result_info": {"is_truncated": False}}),
        ("GET", A + r"/r2/buckets/cursoa-semestres/objects/2027-1%2Fescala_notas\.json$",
         500 if objeto_falla else 200, b'{"minima": 1.0}'),
        ("GET", A + r"/r2/buckets/cursoa-semestres/objects/2027-1%2Falumnos\.csv$", 200, b"Nombre,Correo\nAna,a@x.cl\n"),
        ("DELETE", A + r"/", 200, {"success": True}),
    ])


def procesos(proyecto="cursoa-cursos"):
    return Procesos([
        (rf"gcloud projects describe {proyecto} --format=value\(lifecycleState\)", 0, "ACTIVE\n"),
        (rf"gcloud projects describe {proyecto} --format=value\(projectNumber\)", 0, "111\n"),
        (rf"gcloud billing projects describe {proyecto}", 0, "billingAccounts/AAA-BBB-CCC\n"),
        (r"gcloud billing budgets list", 0, json.dumps([
            {"name": "billingAccounts/AAA-BBB-CCC/budgets/b-curso", "displayName": "CURSOA motor",
             "budgetFilter": {"projects": ["projects/111"]}},
            {"name": "billingAccounts/AAA-BBB-CCC/budgets/b-otro", "displayName": "IN5162 alerta",
             "budgetFilter": {"projects": ["projects/222"]}},
            {"name": "billingAccounts/AAA-BBB-CCC/budgets/b-mismo-nombre", "displayName": "CURSOA motor",
             "budgetFilter": {"projects": ["projects/333"]}},
        ])),
    ])


def contexto(tmp, red, proc, respuestas, curso="CURSOA", proyecto="cursoa-cursos"):
    env = Path(tmp) / ".env"
    env.write_text(f"CURSO={curso}\nCLOUDFLARE_API_TOKEN=token-cf-falso\nCLOUDFLARE_ACCOUNT_ID={CUENTA}\n"
                   f"WEB_URL=https://{curso.lower()}.equipo.workers.dev\nGCP_PROYECTO={proyecto}\n", encoding="utf-8")
    salida = []
    cola = list(respuestas)
    ctx = Contexto(ej=Ejecutor(abrir=red, correr_proceso=proc, escribir=salida.append),
                   env=Entorno(env), preg=Preguntador(leer=lambda *_: cola.pop(0), escribir=salida.append),
                   escribir=salida.append)
    return ctx, salida


tmp = tempfile.mkdtemp()
D.CARPETA_RESPALDOS = Path(tmp) / "respaldos"
# wrangler necesita la configuración del curso para exportar la base. web/ ignora
# wrangler.*.toml; la de prueba se borra al final.
CONFIG = D.WEB / "wrangler.cursoa.toml"
CONFIG_PREVIA = CONFIG.exists()
if not CONFIG_PREVIA:
    CONFIG.write_text('name = "cursoa"\n', encoding="utf-8")

titulo("1. con la confirmación: borra solo lo del curso, el Worker primero")
red, proc = red_del_curso(), procesos()
ctx, salida = contexto(tmp, red, proc, ["CURSOA"])
codigo = D.desmontar(ctx)
borrados = red.borrados()
check("termina bien", codigo == 0, "\n".join(map(str, salida)))
check("el Worker es lo primero que se borra", borrados and borrados[0] == "/workers/scripts/cursoa", borrados)
check("borra las dos aplicaciones de Access del sitio",
      "/access/apps/app-sitio" in borrados and "/access/apps/app-motor" in borrados, borrados)
check("no toca la de IN5162 ni la de un curso de nombre parecido",
      not any(x in b for b in borrados for x in ("app-otro", "app-parecido", "in5162", "cursoab")), borrados)
check("borra la base D1 del curso y no la otra", "/d1/database/d1-a" in borrados and "/d1/database/d1-b" not in borrados,
      borrados)
check("vacía el bucket y después lo borra",
      borrados.index("/r2/buckets/cursoa-semestres") > borrados.index(
          "/r2/buckets/cursoa-semestres/objects/2027-1%2Falumnos.csv"), borrados)
check("Cloudflare antes que Google", proc.hubo(r"budgets delete") and proc.hubo(r"projects delete cursoa-cursos"),
      proc.llamadas)
check("la alerta borrada es la del proyecto, no otra con el mismo nombre",
      proc.hubo(r"budgets delete billingAccounts/AAA-BBB-CCC/budgets/b-curso ")
      and not proc.hubo(r"b-mismo-nombre|b-otro"), proc.llamadas)
respaldos = list(D.CARPETA_RESPALDOS.glob("CURSOA-*/semestres/2027-1/*"))
check("respaldó los archivos tal cual", sorted(p.name for p in respaldos) == ["alumnos.csv", "escala_notas.json"]
      and any(p.read_bytes() == b'{"minima": 1.0}' for p in respaldos), respaldos)
check("exportó la base con wrangler", proc.hubo(r"npx wrangler d1 export cursoa --remote --output=.*cursoa\.sql"),
      proc.llamadas)
check("antes de borrar, el respaldo", proc.llamadas.index(proc.hubo(r"d1 export")[0])
      < proc.llamadas.index(proc.hubo(r"budgets delete")[0]), proc.llamadas)

titulo("2. sin la confirmación exacta no se borra nada")
red, proc = red_del_curso(), procesos()
ctx, salida = contexto(tmp, red, proc, ["cursoa"])
codigo = D.desmontar(ctx)
check("minúsculas no valen: sale con 1", codigo == 1, salida)
check("ningún DELETE", red.borrados() == [], red.borrados())
check("ningún borrado en Google", not proc.hubo(r"delete"), proc.llamadas)

titulo("3. si el respaldo falla, no se borra nada")
red, proc = red_del_curso(objeto_falla=True), procesos()
ctx, salida = contexto(tmp, red, proc, ["CURSOA"])
try:
    D.desmontar(ctx)
    fallo = None
except Falla as e:
    fallo = str(e)
check("se detiene con un error que lo dice", fallo is not None and "No se eliminó nada" in fallo, fallo)
check("ningún DELETE", red.borrados() == [], red.borrados())

titulo("4. el curso base del repositorio no se desmonta")
red, proc = red_del_curso(), procesos("in5162-coordinacion")
ctx, salida = contexto(tmp, red, proc, ["IN5162"], curso="IN5162", proyecto="in5162-coordinacion")
try:
    D.desmontar(ctx)
    fallo = None
except Falla as e:
    fallo = str(e)
check("se niega antes de listar", fallo is not None and "curso base" in fallo and red.pedidos == [], fallo)

titulo("5. un proyecto de Google con otro nombre se pregunta aparte")
red, proc = red_del_curso(), procesos("proyecto-de-la-facultad")
ctx, salida = contexto(tmp, red, proc, ["CURSOA", ""], proyecto="proyecto-de-la-facultad")
codigo = D.desmontar(ctx)
texto = "\n".join(map(str, salida))
check("lo advierte", "puede\n" in texto.replace("puede ", "puede\n") and "otros recursos" in texto, texto)
check("con Enter el proyecto queda", not proc.hubo(r"projects delete"), proc.llamadas)
check("lo de Cloudflare sí se borra", "/workers/scripts/cursoa" in red.borrados(), red.borrados())

red, proc = red_del_curso(), procesos("proyecto-de-la-facultad")
ctx, salida = contexto(tmp, red, proc, ["CURSOA", "proyecto-de-la-facultad"], proyecto="proyecto-de-la-facultad")
D.desmontar(ctx)
check("escribiendo su id, se borra", proc.hubo(r"projects delete proyecto-de-la-facultad --quiet"), proc.llamadas)

titulo("6. si ya no queda nada, lo dice y no pide confirmación")
vacia = Red([("GET", A + r"/(workers/scripts|access/apps|d1/database)$", 200, ok([])),
             ("GET", A + r"/r2/buckets$", 200, ok({"buckets": []}))])
proc = Procesos([(r"lifecycleState", 0, "DELETE_REQUESTED\n")])
ctx, salida = contexto(tmp, vacia, proc, [])
check("sale con 0 sin preguntar", D.desmontar(ctx) == 0 and "No queda nada" in "\n".join(map(str, salida)), salida)

titulo("7. simular no pide ni corre nada que borre")
red, proc = red_del_curso(), procesos()
ctx, salida = contexto(tmp, red, proc, [])
ctx.ej.simular = True
D.desmontar(ctx)
check("ningún pedido real", red.pedidos == [] and proc.llamadas == [], (red.pedidos, proc.llamadas))

if not CONFIG_PREVIA:
    CONFIG.unlink(missing_ok=True)
sys.exit(resultado())
