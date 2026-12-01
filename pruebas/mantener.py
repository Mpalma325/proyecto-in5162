"""
El mantenimiento de un curso sin terminal, sin nube y sin red.

La configuración que no es clave queda guardada en el proyecto del curso
(instalador/config_nube.py): se revisa que nunca lleve una clave, que el
enlace encuentre los cursos de una cuenta y que la terminal rehaga el .env con
ella. Después se corre cada operación del enlace (estado, actualizar, acceso,
credenciales, cuestionario, desmontar) contra la nube inventada de
instalador/enlace/falso.py, con el curso DEMO1 que siembra, y la API HTTP que
las expone. Nombres, correos y claves son inventados: el repositorio es público.
"""

import io
import json
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, ".")
sys.path.insert(0, "pruebas")
from comun import check, resultado, titulo

from instalador import config_nube
from instalador.comun import WEB, Ejecutor, Entorno, Falla, Preguntador
from instalador.enlace import falso, google, guia, servicio
from instalador.enlace.trabajos import ErrorPedido, Gestor, Opciones
from instalador.principal import Contexto, main

CUENTA = falso.CUENTA_GOOGLE
TOKEN_CF = "cf-token-de-prueba-0123"
VALORES = {"NOMBRE_CURSO": "Taller de Datos", "CORREO_REMITENTE": "curso.mant@gmail.com",
           "CORREO_APP_PASSWORD": "abcd efgh ijkl mnop", "OPENAI_API_KEY": "sk-prueba-buena-0123456789",
           "CLOUDFLARE_API_TOKEN": TOKEN_CF, "ACCESO_CORREOS": "profesor@ejemplo.cl"}
CLAVES = ("sk-prueba-buena-0123456789", "abcdefghijklmnop", "abcd efgh ijkl mnop", TOKEN_CF,
          "sk-demo-guardada-0123456789", "demoabcdefghijkl")


def gestor(**op) -> tuple[Gestor, falso.NubeFalsa]:
    nube = falso.NubeFalsa(pausa=0, client_id="cliente-de-prueba")
    base = dict(client_id="cliente-de-prueba", falso=True, minimo_para_empezar=60, margen_gcloud=60,
                version="v-prueba")
    return Gestor(Opciones(**{**base, **op}), nube=nube), nube


def entrar(g: Gestor, segundos: float = 3600):
    return g.sesion(g.entrar(falso.token_falso(segundos, CUENTA))["sesion"])


def esperar(g, ses, tid, limite=60.0) -> dict:
    """El avance cuando el trabajo termina o hace una pregunta que no se ha respondido."""
    fin = time.time() + limite
    while time.time() < fin:
        a = g.avance(ses, tid, 0)
        t = g.trabajos[tid]
        if a["estado"] not in ("corriendo", "pregunta", "permiso") or (a["pregunta"] and t.respuesta is None):
            return a
        time.sleep(0.02)
    return g.avance(ses, tid, 0)


def textos(a: dict) -> str:
    return "\n".join(e["texto"] for e in a["eventos"])


def guardada(nube, curso: str) -> dict:
    return json.loads(nube.secretos[config_nube.nombre(curso)][-1])


def sin_config(curso: str) -> bool:
    return not (WEB / f"wrangler.{curso.lower()}.toml").exists()


def ejecutor(nube, salida=None):
    gc = google.SesionGcloud(falso.token_falso(3600))
    ej = Ejecutor(correr_proceso=nube.correr, abrir=nube.abrir, entorno=gc.entorno(),
                  escribir=(salida.append if salida is not None else lambda *a: None))
    return ej, gc


for c in ("DEMO1", "MANT2", "MANT3", "MANT4"):
    if not sin_config(c):
        print(f"Existe web/wrangler.{c.lower()}.toml: la prueba no lo toca. Bórrelo o cambie el curso.")
        sys.exit(1)

# ---------------------------------------------------------------- 1
titulo("1. La configuración guardada: nunca una clave")

env = {"CURSO": "ABC1", "NOMBRE_CURSO": "Curso", "WEB_URL": "https://abc1.x.workers.dev", "GCP_PROYECTO": "abc1-cursos",
       "OPENAI_API_KEY": "sk-no-debe-ir", "CORREO_APP_PASSWORD": "clave", "CLOUDFLARE_API_TOKEN": "cf-no",
       "WEB_TOKEN": "t1", "TOKEN_WEB": "t2", "CUESTIONARIO_USOS": "tests", "OTRA_VARIABLE": "x", "VACIA": ""}
dentro = config_nube.para_guardar(env)
check("lleva lo que dice dónde está cada pieza y las respuestas del cuestionario",
      dentro.get("WEB_URL") and dentro.get("CUESTIONARIO_USOS") == "tests", dentro)
check("no lleva ninguna clave, ni variables que no están en la lista",
      not any(k in dentro for k in ("OPENAI_API_KEY", "CORREO_APP_PASSWORD", "CLOUDFLARE_API_TOKEN", "WEB_TOKEN",
                                    "TOKEN_WEB", "OTRA_VARIABLE", "VACIA")), dentro)
check("el contenido es el mismo si nada cambió (ordenado y sin fecha)",
      config_nube.contenido(env, "v1") == config_nube.contenido(dict(reversed(list(env.items()))), "v1"))

nube = falso.NubeFalsa()
nube.proyectos["abc1-cursos"] = {"numero": "1", "facturacion": "", "estado": "ACTIVE"}
ej, gc = ejecutor(nube)
ok, detalle = config_nube.guardar(ej, env, "v1")
check("guardar la crea con la etiqueta con que se busca",
      ok and detalle == "creado" and nube.secretos_info["abc1-config"]["etiquetas"] == {"plataforma-cursos": "config"},
      (ok, detalle, nube.secretos_info.get("abc1-config")))
check("sin una clave en lo guardado", not any(v in nube.secretos["abc1-config"][-1] for v in
                                              ("sk-no-debe-ir", "clave", "cf-no", "t1", "t2")))
check("guardarla otra vez sin cambios no crea otra versión",
      config_nube.guardar(ej, env, "v1") == (True, "igual") and len(nube.secretos["abc1-config"]) == 1)
check("con un cambio agrega una versión",
      config_nube.guardar(ej, {**env, "NOMBRE_CURSO": "Otro"}, "v1") == (True, "actualizado"))
check("leer la devuelve con el proyecto y la versión",
      (config_nube.leer(ej, "abc1-cursos", "abc1") or {}).get("valores", {}).get("NOMBRE_CURSO") == "Otro")
check("leer con otro curso no la confunde", config_nube.leer(ej, "abc1-cursos", "abc2") is None)
nube.secretos["abc1-config"].append('{"valores": {"CURSO": "ABC1", "OPENAI_API_KEY": "sk-colada"}, "version": ""}')
check("si alguien metió una clave en el secreto, leer no la trae",
      "OPENAI_API_KEY" not in config_nube.leer(ej, "abc1-cursos", "ABC1")["valores"])
check("guardar sin curso o sin proyecto no corre nada", config_nube.guardar(ej, {"CURSO": "X"})[0] is False)
gc.cerrar()

nube = falso.NubeFalsa()
for i in range(8):
    nube.proyectos[f"proyecto-{i:02d}"] = {"numero": str(i), "facturacion": "", "estado": "ACTIVE"}
nube.sembrar("DEMO1")
ej, gc = ejecutor(nube)
r = config_nube.buscar(ej, maximo=3)
check("buscar revisa primero los proyectos <curso>-cursos y avisa si no revisó todos",
      [c["curso"] for c in r["cursos"]] == ["DEMO1"] and "se revisaron 3" in r["aviso"], r)
nube.proyectos["abc9-cursos"] = {"numero": "9", "facturacion": "", "estado": "ACTIVE"}
r = config_nube.buscar(ej)
check("un proyecto sin cursos no aparece", [c["proyecto"] for c in r["cursos"]] == ["demo1-cursos"], r)
claves = config_nube.claves_del_motor(ej, "demo1-cursos", "DEMO1", ("WEB_TOKEN", "OPENAI_API_KEY"))
check("las claves del motor se leen de sus propios secretos", set(claves) == {"WEB_TOKEN", "OPENAI_API_KEY"}, claves)
gc.cerrar()

# ---------------------------------------------------------------- 2
titulo("2. Instalar desde el enlace deja la configuración, y el enlace encuentra el curso")

g, nube = gestor()
ses = entrar(g)
tid = g.empezar(ses, {**VALORES, "CURSO": "MANT2"}, {"usos": "tests"})["trabajo"]
a = esperar(g, ses, tid)
todo = textos(a)
check("la instalación termina", a["estado"] == "listo", todo[-1500:])
check("guarda la configuración al final", "mant2-config: creado" in todo, todo[-800:])
v = guardada(nube, "MANT2")
check("con lo que dice dónde está cada pieza y la versión del enlace",
      v["valores"].get("WEB_URL") and v["valores"].get("ACCESO_AUD") and v["valores"].get("CUESTIONARIO_USOS")
      and v["version"] == "v-prueba", v)
check("sin ninguna clave", not any(x in json.dumps(v) for x in CLAVES))
cursos = g.buscar_cursos(ses)["cursos"]
check("buscar_cursos lo encuentra, con lo que la página muestra",
      [(c["curso"], c["proyecto"]) for c in cursos] == [("MANT2", "mant2-cursos")]
      and cursos[0]["entran"] == ["profesor@ejemplo.cl"] and cursos[0]["textos"].get("usos") == "tests", cursos)
check("y nada de lo que la página recibe es una clave", not any(x in json.dumps(cursos) for x in CLAVES))
check("buscar un proyecto sin cursos lo dice", "No se encontró" in g.buscar_cursos(ses, proyecto="otro-proyecto")["aviso"])

# ---------------------------------------------------------------- 3
titulo("3. Las operaciones del enlace sobre un curso instalado (DEMO1)")

g, nube = gestor()
nube.sembrar("DEMO1")
ses = entrar(g)
cursos = g.buscar_cursos(ses)["cursos"]
check("el curso sembrado aparece", [c["curso"] for c in cursos] == ["DEMO1"], cursos)


def mantener(comando, valores=None, respuestas=None, textos_=None, curso="DEMO1", proyecto=None):
    tid = g.mantener(ses, comando, curso, proyecto or f"{curso.lower()}-cursos", valores, respuestas,
                     textos_)["trabajo"]
    return tid, esperar(g, ses, tid)


tid, a = mantener("estado")
todo = textos(a)
filas = {f["nombre"]: f for f in (a["resumen"] or {}).get("filas") or []}
check("estado sin token: termina y deja sus filas para la página", a["estado"] == "listo" and filas, todo[-1500:])
check("lee la configuración guardada del curso", "La configuración del curso, desde Google Cloud" in todo)
check("sin el token, Cloudflare queda «?» y lo dice",
      filas.get("Cloudflare", {}).get("ok") is None and "sin el token" in filas.get("Cloudflare", {}).get("detalle", ""))
check("revisa los secretos y el motor", filas.get("secreto demo1-openai", {}).get("ok") is True
      and filas.get("motor responde", {}).get("ok") is True, list(filas))
check("ninguna clave en el avance", not any(x in todo for x in CLAVES))
check("al terminar, el trabajo no guarda claves", g.trabajos[tid].env.claves() == [])
check(f"web/wrangler.demo1.toml no queda", sin_config("DEMO1"))

tid, a = mantener("estado", {"CLOUDFLARE_API_TOKEN": TOKEN_CF})
filas = {f["nombre"]: f for f in (a["resumen"] or {}).get("filas") or []}
check("estado con token: revisa también Cloudflare y todo está en su lugar",
      a["estado"] == "listo" and filas.get("sitio publicado", {}).get("ok") is True
      and not [n for n, f in filas.items() if f["ok"] is False], filas)

try:
    g.mantener(ses, "actualizar", "DEMO1", "demo1-cursos", {}, {})
    check("actualizar sin token: lo pide antes de empezar", False)
except ErrorPedido as e:
    check("actualizar sin token: lo pide antes de empezar", "CLOUDFLARE_API_TOKEN" in e.datos.get("errores", {}))
for malo in ({"CONFIRMAR": "DEMO1"}, {"CONFIRMAR_PROYECTO": "demo1-cursos"}):
    try:
        g.mantener(ses, "desmontar", "DEMO1", "demo1-cursos", {"CLOUDFLARE_API_TOKEN": TOKEN_CF}, malo)
        check(f"la confirmación no se acepta de antemano ({list(malo)[0]})", False)
    except ErrorPedido as e:
        check(f"la confirmación no se acepta de antemano ({list(malo)[0]})", e.estado == 400)
try:
    g.mantener(ses, "borrar_todo", "DEMO1", "demo1-cursos", {}, {})
    check("una operación desconocida da 404", False)
except ErrorPedido as e:
    check("una operación desconocida da 404", e.estado == 404)

tid, a = mantener("actualizar", {"CLOUDFLARE_API_TOKEN": TOKEN_CF})
todo = textos(a)
check("actualizar termina", a["estado"] == "listo", todo[-1500:])
check("construye el motor y publica el sitio con la versión del enlace",
      "Construyendo y desplegando el motor" in todo and "Publicando el sitio" in todo and "(v-prueba)" in todo)
check("los secretos del motor quedan iguales (los leyó de Secret Manager)",
      "demo1-openai: igual" in todo and len(nube.secretos["demo1-openai"]) == 1, todo[-3000:])
check("la configuración guardada queda con la versión nueva", guardada(nube, "DEMO1")["version"] == "v-prueba")
check("no se retoma", a["estado"] == "listo")
try:
    g.retomar(ses, tid, {}, None)
    check("una operación de mantenimiento no se retoma", False)
except ErrorPedido as e:
    check("una operación de mantenimiento no se retoma", e.estado == 409)

tid, a = mantener("acceso", {"CLOUDFLARE_API_TOKEN": TOKEN_CF},
                  {"ACCESO_CORREOS": "profesor@ejemplo.cl, Nueva@Ejemplo.cl"})
todo = textos(a)
check("acceso termina con la lista nueva", a["estado"] == "listo" and "nueva@ejemplo.cl" in todo, todo[-1500:])
check("la lista nueva queda en la configuración guardada",
      guardada(nube, "DEMO1")["valores"]["ACCESO_CORREOS"] == "profesor@ejemplo.cl,nueva@ejemplo.cl")
check("y la página la ve al buscar de nuevo (la lista de cursos se refresca)",
      g.buscar_cursos(ses)["cursos"][0]["entran"] == ["profesor@ejemplo.cl", "nueva@ejemplo.cl"])
try:
    g.mantener(ses, "acceso", "DEMO1", "demo1-cursos", {"CLOUDFLARE_API_TOKEN": TOKEN_CF},
               {"ACCESO_CORREOS": "profesor@"})
    check("un correo mal escrito se rechaza antes de empezar", False)
except ErrorPedido as e:
    check("un correo mal escrito se rechaza antes de empezar", "ACCESO_CORREOS" in e.datos.get("errores", {}))

tid, a = mantener("credenciales", None, {"credencial": "2", "OPENAI_API_KEY": "sk-nueva-clave-0123456789"})
todo = textos(a)
check("credenciales: la clave nueva de OpenAI queda en Secret Manager",
      a["estado"] == "listo" and nube.secretos["demo1-openai"][-1] == "sk-nueva-clave-0123456789", todo[-1500:])
check("las otras quedan iguales", "demo1-correo-clave: igual" in todo, todo[-1500:])
check("y reinicia el motor", nube.hubo(r"run services update demo1-motor"))
check("la clave nueva no aparece en el avance", "sk-nueva-clave-0123456789" not in todo)
try:
    g.mantener(ses, "credenciales", "DEMO1", "demo1-cursos", None, {"credencial": "1"})
    check("credenciales sin el valor nuevo: lo pide antes de empezar", False)
except ErrorPedido as e:
    check("credenciales sin el valor nuevo: lo pide antes de empezar",
          {"CORREO_REMITENTE", "CORREO_APP_PASSWORD"} <= set(e.datos.get("errores", {})), e.datos)

tid, a = mantener("credenciales", None, {"credencial": "3", "CLOUDFLARE_API_TOKEN": "cf-de-otra-cuenta-0123"})
check("un token de otra cuenta de Cloudflare: pregunta de nuevo y dice por qué",
      a["estado"] == "pregunta" and a["pregunta"]["clave"] == "CLOUDFLARE_API_TOKEN"
      and "no alcanza la cuenta de Cloudflare del curso" in a["pregunta"]["error"], a["pregunta"])
check("la cuenta del curso no cambia", "otra-cuenta" not in json.dumps(guardada(nube, "DEMO1")))
g.responder(ses, tid, a["pregunta"]["id"], TOKEN_CF)
a = esperar(g, ses, tid)
check("con el token de la cuenta del curso termina y dice que no lo guarda",
      a["estado"] == "listo" and "no lo guarda" in textos(a), textos(a)[-800:])

tid, a = mantener("cuestionario", {"CLOUDFLARE_API_TOKEN": TOKEN_CF}, None, {"usos": "tests,tareas"})
todo = textos(a)
check("cuestionario: aplica las respuestas nuevas sin preguntar en vivo",
      a["estado"] == "listo" and a["corridas"] == 1 and not any(e["tipo"] == "pregunta" for e in a["eventos"]),
      todo[-1500:])
check("las respuestas nuevas quedan en la configuración guardada",
      guardada(nube, "DEMO1")["valores"]["CUESTIONARIO_USOS"] == "tests,tareas")
check("y entrega el manual del curso", (a["resumen"] or {}).get("manual", "").endswith(".html"))
try:
    g.mantener(ses, "cuestionario", "DEMO1", "demo1-cursos", {"CLOUDFLARE_API_TOKEN": TOKEN_CF}, None,
               {"usos": "nada-de-esto"})
    check("una respuesta que no sirve se rechaza antes de empezar", False)
except ErrorPedido as e:
    check("una respuesta que no sirve se rechaza antes de empezar", "CUESTIONARIO_USOS" in e.datos.get("errores", {}))

# ---------------------------------------------------------------- 4
titulo("4. Desmontar desde el enlace: respaldo descargado antes de confirmar")

tid, a = mantener("desmontar", {"CLOUDFLARE_API_TOKEN": TOKEN_CF})
todo = textos(a)
check("lista lo del curso, respalda y espera la confirmación",
      a["estado"] == "pregunta" and a["pregunta"]["clave"] == "CONFIRMAR" and a["respaldo"], todo[-1500:])
check("nada se borró todavía", not nube.hubo(r"^DELETE ") and not nube.hubo(r"projects delete"))
try:
    g.responder(ses, tid, a["pregunta"]["id"], "DEMO1")
    check("sin descargar el respaldo, la confirmación se rechaza", False)
except ErrorPedido as e:
    check("sin descargar el respaldo, la confirmación se rechaza", e.estado == 409 and e.datos.get("respaldo"))
nombre, contenido = g.respaldo(ses, tid)
z = zipfile.ZipFile(io.BytesIO(contenido))
nombres = z.namelist()
check("el respaldo es un .zip con los archivos del bucket y la base",
      nombre.endswith(".zip") and any(n.endswith("semestres/2027-1/alumnos.csv") for n in nombres)
      and any(n.endswith("demo1.sql") for n in nombres), nombres)
check("los archivos van tal cual", any(z.read(n).decode().startswith("Nombre,Correo\nAna Pérez")
                                       for n in nombres if n.endswith("alumnos.csv")))
check("la copia de la base no quedó en una carpeta", not list(Path(tempfile.gettempdir()).glob("respaldo-*/demo1.sql")))
g.responder(ses, tid, a["pregunta"]["id"], "demo1")
a = esperar(g, ses, tid)
check("en minúsculas no coincide: no borra nada", a["estado"] == "error" and not nube.hubo(r"^DELETE "),
      textos(a)[-500:])

tid, a = mantener("desmontar", {"CLOUDFLARE_API_TOKEN": TOKEN_CF})
g.respaldo(ses, tid)
g.borrar_respaldo(ses, tid)
check("borrar el respaldo lo saca de la memoria", g.avance(ses, tid, 0)["respaldo"] is None)
g.responder(ses, tid, a["pregunta"]["id"], "DEMO1")
a = esperar(g, ses, tid)
todo = textos(a)
check("con la confirmación borra todo y termina", a["estado"] == "listo" and (a["resumen"] or {}).get("desmontado"),
      todo[-1500:])
check("el sitio, la base y el bucket ya no están",
      "demo1" not in nube.workers and "demo1" not in nube.bases and "demo1-semestres" not in nube.buckets)
check("el proyecto queda apagado", nube.proyectos["demo1-cursos"]["estado"] == "DELETE_REQUESTED")
check("el curso ya no aparece en la lista", g.buscar_cursos(ses)["cursos"] == [])

g, nube = gestor()
nube.sembrar("MANT3")
ses = entrar(g)
tid, a = mantener("desmontar", {"CLOUDFLARE_API_TOKEN": "cf-no-borra-0123"}, curso="MANT3")
g.respaldo(ses, tid)
g.responder(ses, tid, a["pregunta"]["id"], "MANT3")
a = esperar(g, ses, tid)
todo = textos(a)
check("si Cloudflare no borra la base, termina con error", a["estado"] == "error", todo[-1500:])
check("y deja el proyecto con la configuración para intentar de nuevo",
      nube.proyectos["mant3-cursos"]["estado"] == "ACTIVE" and "se mantiene hasta el próximo intento" in todo
      and [c["curso"] for c in g.buscar_cursos(ses, de_nuevo=True)["cursos"]] == ["MANT3"], todo[-1500:])
check("lo que sí se pudo borrar, se borró", "mant3" not in nube.workers)

nube.sembrar("MANT4")
nube.objetos["mant4-semestres"]["2027-1/roto.csv"] = b"x"
tid, a = mantener("desmontar", {"CLOUDFLARE_API_TOKEN": TOKEN_CF}, curso="MANT4")
check("si el respaldo falla, se detiene sin preguntar y sin borrar nada",
      a["estado"] == "error" and "No se eliminó nada" in textos(a) and "mant4" in nube.workers
      and not nube.hubo(r"DELETE .*mant4"), textos(a)[-800:])

# ---------------------------------------------------------------- 5
titulo("5. La terminal sin .env rehace la configuración desde Google Cloud")

nube = falso.NubeFalsa()
nube.sembrar("DEMO1")
carpeta = Path(tempfile.mkdtemp())
salida = []
ej, gc = ejecutor(nube, salida)
cola = ["s"]
ctx = Contexto(ej=ej, env=Entorno(carpeta / ".env"), preg=Preguntador(leer=lambda *_: cola.pop(0),
                                                                        escribir=salida.append),
               escribir=salida.append)
codigo = main(["estado"], ctx)
texto = "\n".join(map(str, salida))
env = Entorno(carpeta / ".env")
check("ofrece traerla, la encuentra en los proyectos de la sesión y la trae",
      env.get("CURSO") == "DEMO1" and env.get("WEB_URL") and env.get("CUESTIONARIO_USOS"), texto[-1500:])
check("trae solo la clave que el comando usa (el token del motor), ninguna otra",
      env.get("WEB_TOKEN") and not env.get("OPENAI_API_KEY") and not env.get("CORREO_APP_PASSWORD"))
check("y revisa el curso", "motor responde" in texto and "plantilla de semestre en el sitio" in texto, texto[-800:])
check("el .env dice que falta el token de Cloudflare (no está guardado en ninguna parte)",
      ".env completo" in texto and "CLOUDFLARE_API_TOKEN" in texto)

# El .env ya tiene CURSO: un comando que usa las claves del motor las lee de
# Secret Manager en vez de decir que faltan.
salida.clear()
cola = ["2"]
secretos = ["sk-prueba-buena-0123456789"]
ctx = Contexto(ej=ej, env=Entorno(carpeta / ".env"),
               preg=Preguntador(leer=lambda *_: cola.pop(0) if cola else "",
                                leer_secreto=lambda *_: secretos.pop(0) if secretos else "",
                                escribir=salida.append),
               escribir=salida.append)
codigo = main(["credenciales"], ctx)
texto = "\n".join(map(str, salida))
env = Entorno(carpeta / ".env")
check("después, credenciales en la misma carpeta trae de Secret Manager las claves que faltan",
      codigo == 0 and "de Secret Manager" in texto and "Al .env le falta" not in texto
      and env.get("CORREO_APP_PASSWORD") == "demoabcdefghijkl", texto[-1200:])
check("y guarda la clave nueva de OpenAI",
      nube.secretos["demo1-openai"][-1] == "sk-prueba-buena-0123456789", nube.secretos.get("demo1-openai"))
gc.cerrar()

# ---------------------------------------------------------------- 6
titulo("6. La API HTTP del mantenimiento y la ayuda de cada operación")

srv = servicio.armar(True, 0, dominios=())
http = servicio.crear_servidor(srv, "127.0.0.1", 0)
threading.Thread(target=http.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{http.server_address[1]}"


def pedir(metodo, ruta, cuerpo=None, cabeceras=None):
    datos = None if cuerpo is None else json.dumps(cuerpo).encode()
    h = {"Content-Type": "application/json", "X-Enlace": "1", **(cabeceras or {})}
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


token = json.loads(pedir("GET", "/api/prueba/token?minutos=60")[2])["token"]
sid = {"X-Sesion": json.loads(pedir("POST", "/api/sesion", {"token": token})[2])["sesion"]}
check("sin sesión, /api/cursos da 401", pedir("GET", "/api/cursos")[0] == 401)
estado, _, cuerpo = pedir("GET", "/api/cursos", cabeceras=sid)
check("el modo de prueba trae el curso DEMO1 ya instalado",
      estado == 200 and [c["curso"] for c in json.loads(cuerpo)["cursos"]] == ["DEMO1"], cuerpo[:300])
check("/api/config dice la versión del enlace", json.loads(pedir("GET", "/api/config")[2]).get("version") == "prueba")
estado, _, cuerpo = pedir("POST", "/api/mantener", {"comando": "estado", "curso": "DEMO1", "proyecto": "demo1-cursos",
                                                     "respuestas": "no"}, sid)
check("respuestas que no son un objeto dan 400", estado == 400)
estado, _, cuerpo = pedir("POST", "/api/mantener", {"comando": "estado", "curso": "DEMO1", "proyecto": "demo1-cursos"},
                          sid)
tid = json.loads(cuerpo).get("trabajo", "")
check("POST /api/mantener empieza la operación", estado == 200 and tid)
check("un trabajo sin respaldo no lo tiene", pedir("GET", f"/api/trabajos/{tid}/respaldo", cabeceras=sid)[0] == 404)
ayudas = json.loads(pedir("GET", "/api/ayudas")[2])
check("/api/ayudas trae la ayuda de cada operación",
      all(ayudas.get(p) for p in ("mantener", "op_estado", "op_actualizar", "op_acceso", "op_credenciales",
                                  "op_cuestionario", "op_desmontar")), sorted(k for k, v in ayudas.items() if v))
http.shutdown()

check("las marcas de la guía están bien y cada paso y operación tiene ayuda", guia.Guia().revisar() == [],
      guia.Guia().revisar())

resultado()
