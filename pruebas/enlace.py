"""
El enlace de instalación (instalador/enlace), sin nube y sin red.

Corre el instalador de verdad contra la nube inventada de instalador/enlace/
falso.py: preguntas en vivo, detener y retomar, el permiso de Google que vence
y se renueva, que las claves no aparezcan en el avance y se borren, la revisión
de los datos del formulario, la guía como ayuda de cada paso y la API HTTP con
sus defensas. Nombres, correos y claves son inventados: el repositorio es público.
"""

import json
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, ".")
sys.path.insert(0, "pruebas")
from comun import check, resultado, titulo

from instalador.comun import WEB, Falla
from instalador.enlace import falso, guia, google, servicio, trabajos
from instalador.enlace.trabajos import ErrorPedido, Gestor, Opciones, revisar_valores
from instalador.remoto import EntornoMemoria, PreguntadorRemoto, _para_la_pagina

CUENTA = falso.CUENTA_GOOGLE
CLAVE_BUENA = "sk-prueba-buena-0123456789"
VALORES = {"NOMBRE_CURSO": "Taller de Datos", "CORREO_REMITENTE": "curso.enlace@gmail.com",
           "CORREO_APP_PASSWORD": "abcd efgh ijkl mnop", "OPENAI_API_KEY": CLAVE_BUENA,
           "CLOUDFLARE_API_TOKEN": "cf-token-de-prueba-0123", "ACCESO_CORREOS": "profesor@ejemplo.cl"}
TEXTOS = {"usos": "tests"}


def gestor(**op) -> tuple[Gestor, falso.NubeFalsa]:
    nube = falso.NubeFalsa(pausa=0, client_id="cliente-de-prueba")
    base = dict(client_id="cliente-de-prueba", falso=True, minimo_para_empezar=60, margen_gcloud=60)
    return Gestor(Opciones(**{**base, **op}), nube=nube), nube


def entrar(g: Gestor, segundos: float = 3600, cuenta: str = CUENTA):
    datos = g.entrar(falso.token_falso(segundos, cuenta))
    return g.sesion(datos["sesion"])


def esperar(g, ses, tid, *, hasta=("listo", "error", "detenido", "permiso_vencido"), pregunta=True,
            estado=None, limite=60.0) -> dict:
    """El avance cuando el trabajo llega a uno de `hasta`, o hace una pregunta
    nueva (si `pregunta`): la ya respondida sigue a la vista hasta que el hilo
    toma la respuesta, así que se espera una de número mayor."""
    ya = g.trabajos[tid].n_pregunta if tid in g.trabajos and g.trabajos[tid].pregunta is not None \
        and g.trabajos[tid].respuesta is not None else 0
    fin = time.time() + limite
    while time.time() < fin:
        a = g.avance(ses, tid, 0)
        nueva = a["pregunta"] and a["pregunta"]["id"] > ya
        if a["estado"] in hasta or (pregunta and nueva) or (estado and a["estado"] == estado):
            return a
        time.sleep(0.02)
    return g.avance(ses, tid, 0)


def textos(a: dict) -> str:
    return "\n".join(e["texto"] for e in a["eventos"])


def config_libre(curso: str) -> bool:
    return not (WEB / f"wrangler.{curso.lower()}.toml").exists()


# ---------------------------------------------------------------- 1
titulo("1. EntornoMemoria y PreguntadorRemoto")

env = EntornoMemoria({"CURSO": "ABC1", "OPENAI_API_KEY": "sk-secreta-123456", "VACIO": ""})
check("EntornoMemoria no tiene archivo", env.ruta is None)
check("guarda los valores dados, sin los vacíos", env.get("CURSO") == "ABC1" and not env.get("VACIO"))
check("claves() da solo las secretas", env.claves() == ["sk-secreta-123456"])
env.olvidar_claves()
check("olvidar_claves() borra las secretas y deja lo demás",
      not env.get("OPENAI_API_KEY") and env.get("CURSO") == "ABC1")

check("«Presione Enter cuando...» pasa a «Cuando..., haga clic en «Seguir»»",
      _para_la_pagina("Presione Enter cuando esté activado") == "Cuando esté activado, haga clic en «Seguir»")
check("«(Enter para dejarla igual)» pasa a «(en blanco, queda la misma)»",
      "(en blanco, queda la misma)" in _para_la_pagina("Clave (Enter para dejarla igual):"))
check("«presione Enter» dentro de una frase pasa a «haga clic en «Seguir»»",
      _para_la_pagina("cargue saldo y presione Enter para probar") == "cargue saldo y haga clic en «Seguir» para probar")

hechas = []


def consultar(p):
    hechas.append(p)
    return {"texto": "Taller", "una": "2", "si_no": "s", "espera": "", "cuestionario": "x"}[p["tipo"]]


pr = PreguntadorRemoto(consultar, respuestas={"CURSO": "abc9"})
check("una respuesta sabida se usa sin preguntar", pr.pedir("Código", clave="CURSO") == "abc9" and not hechas)
check("y se usa una sola vez", pr.pedir("Código", clave="CURSO") == "Taller" and len(hechas) == 1)
pr.anotar("  ✗ Gmail rechazó la contraseña: presione Enter para reintentar")
pr.pedir("Contraseña", clave="CORREO_APP_PASSWORD", secreto=True)
check("la pregunta lleva el último ✗ como error, con palabras de la página",
      hechas[-1]["error"] == "Gmail rechazó la contraseña: haga clic en «Seguir» para reintentar")
check("una pregunta secreta no manda valor por defecto", hechas[-1]["secreto"] and hechas[-1]["defecto"] == "")
pr.anotar("=== Otra etapa")
pr.pedir("Nombre")
check("una línea === limpia el error", hechas[-1]["error"] == "")
check("elegir devuelve el índice de la opción", pr.elegir("¿Cuál?", [("a", ""), ("b", "")]) == [1])
check("si_no entiende «s»", pr.si_no("¿Sigo?") is True)
pr.esperar("Presione Enter cuando esté listo")
check("esperar pregunta con tipo «espera» y texto de la página",
      hechas[-1]["tipo"] == "espera" and "«Seguir»" in hechas[-1]["texto"])

errores = []
pr2 = PreguntadorRemoto(lambda p: (errores.append(p["error"]), "1,9" if len(errores) == 1 else "1")[1])
check("elegir rechaza un número fuera de rango y pregunta de nuevo",
      pr2.elegir("¿Cuál?", [("a", ""), ("b", "")]) == [0] and "Elija una" in errores[1])
try:
    PreguntadorRemoto(None).pedir("Algo")
    check("sin consultar, una pregunta sin respuesta es una Falla", False)
except Falla as e:
    check("sin consultar, una pregunta sin respuesta es una Falla", "Falta una respuesta" in str(e))

# ---------------------------------------------------------------- 2
titulo("2. Una instalación completa con la nube inventada")

g, nube = gestor()
ses = entrar(g)
check("entrar da la cuenta del permiso", ses.cuenta == CUENTA)
curso = "ENLPRU1"
check(f"no hay web/wrangler.{curso.lower()}.toml antes de la prueba", config_libre(curso))
antes = [c["curso"] for c in g.buscar_cursos(ses)["cursos"]]
tid = g.empezar(ses, {**VALORES, "CURSO": curso}, TEXTOS)["trabajo"]
a = esperar(g, ses, tid)
todo = textos(a)
despues = [c["curso"] for c in g.buscar_cursos(ses)["cursos"]]
check("«Sus cursos» lo muestra apenas termina, sin «Buscar de nuevo» (la lista guardada se olvida)",
      curso not in antes and curso in despues, f"antes {antes}, después {despues}")
check("termina en «listo»", a["estado"] == "listo", a["estado"] + "\n" + todo[-1500:])
check("pasa por el motor en Google Cloud y por la publicación",
      "Construyendo y desplegando el motor" in todo and "Publicando el sitio" in todo)
r = a["resumen"] or {}
check("el resumen trae sitio, motor, proyecto y equipo",
      all(r.get(k) for k in ("sitio", "motor", "proyecto", "equipo")), json.dumps(r, ensure_ascii=False))
check("el proyecto propuesto es <curso>-cursos", r.get("proyecto") == f"{curso.lower()}-cursos")
check("hay pasos de «Lo que sigue»", bool(r.get("pasos")))
nombre, html_manual = g.manual(ses, tid)
check("el manual se entrega a la página y no se escribe", nombre.endswith(".html") and "<html" in html_manual.lower())
check("ninguna clave aparece en el avance",
      not any(v in todo for v in (CLAVE_BUENA, "abcdefghijklmnop", "abcd efgh ijkl mnop", VALORES["CLOUDFLARE_API_TOKEN"])))
check("ni el permiso de Google", ses.token not in todo)
t = g.trabajos[tid]
check("al terminar se borran las claves del trabajo", t.env.claves() == [])
check(f"web/wrangler.{curso.lower()}.toml no queda", config_libre(curso))
check("la carpeta de gcloud del trabajo se borró", t.gcloud is None)

# Instalar de nuevo el mismo curso, como dice la guía (5.1, «Si el curso no aparece»): no duplica.
tid2 = g.empezar(ses, {**VALORES, "CURSO": curso, "OPENAI_API_KEY": "sk-otra-clave-0123456789"}, TEXTOS)["trabajo"]
a2 = esperar(g, ses, tid2)
todo2 = textos(a2)
check("instalar de nuevo el mismo curso termina en «listo»", a2["estado"] == "listo", todo2[-1500:])
check("y no crea de nuevo la base ni el bucket", "+ base D1" not in todo2 and "+ bucket" not in todo2)
check("guarda la clave nueva de OpenAI en Secret Manager", f"{curso.lower()}-openai: actualizado" in todo2, todo2[-3000:])

# ---------------------------------------------------------------- 3
titulo("3. Preguntas en vivo, detener y retomar")

g, nube = gestor()
ses = entrar(g)
curso = "ENLPRU2"
tid = g.empezar(ses, {**VALORES, "CURSO": curso, "OPENAI_API_KEY": "sk-sin-saldo",
                      "GCP_PROYECTO": "sin-facturacion-enl2"}, TEXTOS)["trabajo"]
a = esperar(g, ses, tid)
p = a["pregunta"] or {}
check("una cuenta de OpenAI sin saldo se pregunta en vivo", p.get("clave") == "OPENAI_API_KEY", json.dumps(p, ensure_ascii=False)[:300])
check("la pregunta trae el error con palabras de la página", "«Seguir»" in (p.get("error") or "") + (p.get("texto") or ""))
check("y es secreta", p.get("secreto") is True)
try:
    g.responder(ses, tid, p.get("id", 0) + 99, "x")
    check("responder otra pregunta da 409", False)
except ErrorPedido as e:
    check("responder otra pregunta da 409", e.estado == 409)
g.responder(ses, tid, p["id"], CLAVE_BUENA)
a = esperar(g, ses, tid)
p2 = a["pregunta"] or {}
check("sin cuenta de facturación, la instalación espera con «Seguir»", p2.get("tipo") == "espera", json.dumps(p2, ensure_ascii=False)[:300])
check("la clave corregida no aparece en el avance", CLAVE_BUENA not in textos(a))
g.detener(ses, tid)
a = esperar(g, ses, tid, pregunta=False)
check("«Detener» la deja en «detenido»", a["estado"] == "detenido", a["estado"])
check("con el motivo en el avance", "Instalación detenida desde la página." in textos(a))
check(f"web/wrangler.{curso.lower()}.toml no queda al detener", config_libre(curso))
# Retomar con el formulario como estaba (con la clave sin saldo): vale la corrección de la pregunta.
g.retomar(ses, tid, {**VALORES, "CURSO": curso, "OPENAI_API_KEY": "sk-sin-saldo",
                     "GCP_PROYECTO": "sin-facturacion-enl2"}, TEXTOS)
a = esperar(g, ses, tid)
preguntas = []
while a["pregunta"] and len(preguntas) < 5:
    preguntas.append(a["pregunta"].get("clave") or a["pregunta"].get("tipo"))
    g.responder(ses, tid, a["pregunta"]["id"], "")
    a = esperar(g, ses, tid)
check("retomar termina en «listo»", a["estado"] == "listo", a["estado"] + textos(a)[-1500:])
check("y no vuelve a preguntar la clave corregida en vivo", "OPENAI_API_KEY" not in preguntas, str(preguntas))
check("el avance dice que se retomó", "Retomando la instalación" in textos(a))
check("cuenta dos corridas", a["corridas"] == 2)
try:
    g.retomar(ses, tid, {**VALORES, "CURSO": curso}, TEXTOS)
    check("no se retoma una instalación terminada", False)
except ErrorPedido as e:
    check("no se retoma una instalación terminada", e.estado == 409)

# Una instalación por cuenta a la vez.
tid = g.empezar(ses, {**VALORES, "CURSO": "ENLPRU3", "OPENAI_API_KEY": "sk-sin-saldo"}, TEXTOS)["trabajo"]
esperar(g, ses, tid)
try:
    g.empezar(ses, {**VALORES, "CURSO": "ENLPRU4"}, TEXTOS)
    check("una segunda instalación de la misma cuenta da 409", False)
except ErrorPedido as e:
    check("una segunda instalación de la misma cuenta da 409", e.estado == 409 and "corriendo" in e.mensaje)
try:
    g.olvidar(ses, tid)
    check("no se olvida una instalación que corre", False)
except ErrorPedido as e:
    check("no se olvida una instalación que corre", e.estado == 409)
g.detener(ses, tid)
esperar(g, ses, tid, pregunta=False)
g.olvidar(ses, tid)
try:
    g.avance(ses, tid, 0)
    check("«olvidar» borra la instalación del servicio", False)
except ErrorPedido as e:
    check("«olvidar» borra la instalación del servicio", e.estado == 404)

# Otra cuenta no ve la instalación.
otra = entrar(g, cuenta="otra@ejemplo.cl")
tid = g.empezar(ses, {**VALORES, "CURSO": "ENLPRU5", "OPENAI_API_KEY": "sk-sin-saldo"}, TEXTOS)["trabajo"]
esperar(g, ses, tid)
try:
    g.avance(otra, tid, 0)
    check("otra cuenta no ve la instalación", False)
except ErrorPedido as e:
    check("otra cuenta no ve la instalación", e.estado == 404)
g.detener(ses, tid)
esperar(g, ses, tid, pregunta=False)

# ---------------------------------------------------------------- 4
titulo("4. El permiso de Google: pausa, renovación y permiso vencido")

g, nube = gestor(minimo_para_empezar=10, margen_gcloud=1000, espera_permiso=30)
ses = entrar(g, segundos=120)
tid = g.empezar(ses, {**VALORES, "CURSO": "ENLPRU6"}, TEXTOS)["trabajo"]
a = esperar(g, ses, tid, estado="permiso")
check("con poco permiso, se pausa antes de gcloud", a["estado"] == "permiso", a["estado"])
check("y lo dice en el avance", "renuévelo para seguir" in textos(a))
try:
    g.renovar(ses.id, falso.token_falso(3600, "otra@ejemplo.cl"))
    check("renovar con otra cuenta se rechaza", False)
except ErrorPedido as e:
    check("renovar con otra cuenta se rechaza", e.estado == 403)
g.renovar(ses.id, falso.token_falso(3600))
a = esperar(g, ses, tid)
check("al renovar, sigue sola hasta «listo»", a["estado"] == "listo", a["estado"] + textos(a)[-800:])
check("«Permiso renovado: la instalación continúa.»", "Permiso renovado: la instalación continúa." in textos(a))

try:
    gestor(minimo_para_empezar=1200)[0].empezar(entrar(g, segundos=300), {**VALORES, "CURSO": "ENLPRU7"}, TEXTOS)
    check("sin 20 minutos de permiso no se empieza", False)
except ErrorPedido as e:
    check("sin 20 minutos de permiso no se empieza", e.estado in (401, 409))

# Google rechaza el token a mitad de camino (revocado): gcloud responde UNAUTHENTICATED.
g, nube = gestor()
ses = entrar(g)
tid = g.empezar(ses, {**VALORES, "CURSO": "ENLPRU8", "OPENAI_API_KEY": "sk-sin-saldo"}, TEXTOS)["trabajo"]
a = esperar(g, ses, tid)
t = g.trabajos[tid]
t.gcloud.renovar(falso.token_falso(-30))  # el archivo queda con un token vencido; el servicio no lo sabe
g.responder(ses, tid, a["pregunta"]["id"], CLAVE_BUENA)
a = esperar(g, ses, tid)
check("UNAUTHENTICATED de gcloud deja la instalación en «permiso_vencido»", a["estado"] == "permiso_vencido",
      a["estado"] + textos(a)[-800:])
check("y dice que se renueve y se use «Retomar»", "Renuévelo y use «Retomar»" in textos(a))
g.renovar(ses.id, falso.token_falso(3600))
g.retomar(ses, tid, {**VALORES, "CURSO": "ENLPRU8", "OPENAI_API_KEY": "sk-sin-saldo"}, TEXTOS)
a = esperar(g, ses, tid)
check("después de renovar, «Retomar» termina", a["estado"] == "listo", a["estado"] + textos(a)[-800:])

# ---------------------------------------------------------------- 5
titulo("5. Limpieza y cuentas admitidas")

g, nube = gestor()
ses = entrar(g)
tid = g.empezar(ses, {**VALORES, "CURSO": "ENLPRU9"}, TEXTOS)["trabajo"]
esperar(g, ses, tid)
g.purgar(time.time() + 60)
check("purgar no borra lo reciente", tid in g.trabajos and ses.id in g.sesiones)
g.purgar(time.time() + g.op.olvido + 10)
check("purgar borra instalaciones y sesiones sin uso hace más de dos horas",
      tid not in g.trabajos and ses.id not in g.sesiones)

g, nube = gestor(dominios=("uchile.cl",))
try:
    entrar(g, cuenta="profesor@ejemplo.cl")
    check("con ENLACE_DOMINIOS, otra cuenta no entra", False)
except ErrorPedido as e:
    check("con ENLACE_DOMINIOS, otra cuenta no entra", e.estado == 401 and "@uchile.cl" in e.mensaje, e.mensaje)
check("una cuenta del dominio entra", entrar(g, cuenta="profe@uchile.cl").cuenta == "profe@uchile.cl")
check("y una de un subdominio", entrar(g, cuenta="profe@u.uchile.cl").cuenta == "profe@u.uchile.cl")
check("de_los_dominios no confunde un dominio que solo termina igual",
      not google.de_los_dominios("x@nouchile.cl", ("uchile.cl",)))
check("leer_dominios acepta comas, espacios y @", servicio.leer_dominios(" @uchile.cl, otra.cl ") == ("uchile.cl", "otra.cl"))
try:
    gestor()[0].entrar(falso.token_falso(-5))
    check("un permiso vencido no entra", False)
except ErrorPedido as e:
    check("un permiso vencido no entra", e.estado == 401)

# ---------------------------------------------------------------- 6
titulo("6. Los datos del formulario")

base = {**VALORES, "CURSO": "abc123"}
salida, errores, _ = revisar_valores(base, TEXTOS, completo=True)
check("un formulario completo no tiene errores", not errores, str(errores))
check("el código se pasa a mayúsculas", salida["CURSO"] == "ABC123")
check("la contraseña de aplicación queda sin espacios", salida["CORREO_APP_PASSWORD"] == "abcdefghijklmnop")
check("sin firma, va la del equipo", salida.get("FIRMA") == "Equipo ABC123")
check("el cuestionario queda como CUESTIONARIO_*", any(k.startswith("CUESTIONARIO_") for k in salida))
_, errores, _ = revisar_valores({**base, "CURSO": "1abc"}, TEXTOS, completo=True)
check("un código que empieza con número es un error", "CURSO" in errores)
_, errores, _ = revisar_valores({**base, "OPENAI_API_KEY": ""}, TEXTOS, completo=True)
check("sin clave de OpenAI es un error", "OPENAI_API_KEY" in errores)
_, errores, _ = revisar_valores({**base, "OPENAI_API_KEY": ""}, TEXTOS, completo=True,
                                ya={"OPENAI_API_KEY": "sk-ya-guardada-0123"})
check("al retomar, una clave que el trabajo ya tiene puede venir en blanco", "OPENAI_API_KEY" not in errores, str(errores))
_, errores, _ = revisar_valores({**base, "NOMBRE_CURSO": "Taller {x}"}, TEXTOS, completo=True)
check("un nombre con llaves es un error", "NOMBRE_CURSO" in errores)

# ---------------------------------------------------------------- 6b
titulo("6b. «Comprobar» en el paso de Cloudflare")

g, nube = gestor()
ses = entrar(g)
r = g.comprobar(ses, "cloudflare", {"CLOUDFLARE_API_TOKEN": "cf-token-de-prueba-0123"})
check("una cuenta nueva, sin Zero Trust: aviso («?»), no error, porque la instalación intenta activarlo",
      r["ok"] is None and "intentará activarlo" in r["mensaje"] and r["zero_trust"] is False, json.dumps(r, ensure_ascii=False))
r = g.comprobar(ses, "cloudflare", {"CLOUDFLARE_API_TOKEN": "cf-token-sin-r2-0123"})
check("sin R2 sigue siendo error: se activa a mano en el panel",
      r["ok"] is False and "R2" in r["mensaje"] and r["r2"] is False, json.dumps(r, ensure_ascii=False))
r = g.comprobar(ses, "cloudflare", {"CLOUDFLARE_API_TOKEN": "token-que-no-es-de-cloudflare"})
check("un token que Cloudflare no reconoce es error", r["ok"] is False, json.dumps(r, ensure_ascii=False))
nube.sembrar()
r = g.comprobar(ses, "cloudflare", {"CLOUDFLARE_API_TOKEN": "cf-token-de-prueba-0123"})
check("con Zero Trust ya activado: ✓", r["ok"] is True, json.dumps(r, ensure_ascii=False))

# ---------------------------------------------------------------- 7
titulo("7. La guía en la página")

gu = guia.Guia()
check("las marcas de la guía están bien y cada paso tiene ayuda", gu.revisar() == [], "\n".join(gu.revisar()))
ayudas = gu.ayudas()
check("la primera ayuda de cada paso con sección en la página 3 es de esa página",
      all(v[0]["capitulo"] == guia.PRINCIPAL for k, v in ayudas.items()
          if any(s["capitulo"] == guia.PRINCIPAL for s in v)))
terminal = [s for v in ayudas.values() for s in v if guia.NOTA_TERMINAL in s["html"]]
check("las secciones escritas para la terminal llevan la nota de los botones", bool(terminal))
check("la sección del enlace en Problemas no la lleva",
      all(guia.NOTA_TERMINAL not in s["html"] for s in ayudas["google"] if s["titulo"].endswith("Al entrar con Google")))
check("una sección de nivel 3 lleva el título que la contiene",
      any(s["titulo"] == "2.1 El correo del curso › Crear la cuenta" for s in ayudas["inicio"]),
      str([s["titulo"] for s in ayudas["inicio"]]))
pagina = gu.pagina()
check("la guía entera tiene índice y no muestra las marcas", 'class="indice"' in pagina and "<!--" not in pagina)
check("y trae las siete páginas", all(f'id="{guia.id_capitulo(c)}"' in pagina for c in gu.caps))

with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp) / "README.md").write_text("# Guía\n", encoding="utf-8")
    (Path(tmp) / "01_a.md").write_text(
        "# 1. A\n\n<!-- enlace: curso -->\nUn párrafo en vez de un título.\n\n"
        "<!-- enlace: inventado -->\n## Algo\n\n<!-- enlace: correo -->\n## Correo\n\nTexto <b>con</b> `código`, "
        "[la portada](README.md) y [Google](https://example.com).\n\n"
        "```\n<!-- enlace: openai -->\n```\n", encoding="utf-8")
    gp = guia.Guia(Path(tmp))
    problemas = gp.revisar()
    check("una marca que no está antes de un título es un problema", any("no está justo antes" in x for x in problemas))
    check("un paso desconocido es un problema", any("inventado" in x for x in problemas))
    check("una marca dentro de un bloque de código no cuenta", not gp.ayudas()["openai"])
    html_correo = gp.ayudas()["correo"][0]["html"]
    check("el HTML de la guía se escapa", "&lt;b&gt;" in html_correo and "<code>código</code>" in html_correo)
    check("un enlace a otra página de la guía va a /guia, en otra pestaña",
          'href="/guia#' in html_correo and 'target="_blank"' in html_correo, html_correo)
    check("la negrita alrededor de un código (los mensajes de Problemas) se ve como negrita",
          guia._en_linea("**`✗ Falló: *x*`** y *esto*", lambda t, d: t)
          == "<strong><code>✗ Falló: *x*</code></strong> y <em>esto</em>")
    check("un enlace de afuera se abre aparte y sin referencia",
          'href="https://example.com" target="_blank" rel="noopener"' in html_correo, html_correo)

# ---------------------------------------------------------------- 8
titulo("8. La API HTTP")

srv = servicio.armar(True, 0, dominios=())
http = servicio.crear_servidor(srv, "127.0.0.1", 0)
hilo = threading.Thread(target=http.serve_forever, daemon=True)
hilo.start()
BASE = f"http://127.0.0.1:{http.server_address[1]}"


def pedir(metodo, ruta, cuerpo=None, cabeceras=None):
    datos = None if cuerpo is None else json.dumps(cuerpo).encode()
    h = {"Content-Type": "application/json", "X-Enlace": "1", **(cabeceras or {})}
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, dict(r.headers), r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8")


estado, cab, cuerpo = pedir("GET", "/")
check("GET / responde la página", estado == 200 and "Instalar la plataforma" in cuerpo)
check("con Content-Security-Policy y X-Frame-Options",
      "accounts.google.com/gsi" in cab.get("Content-Security-Policy", "") and cab.get("X-Frame-Options") == "DENY")
check("la portada trae el video de demostración, con su imagen",
      'src="/estatico/demo.mp4"' in cuerpo and 'poster="/estatico/demo.jpg"' in cuerpo)


def pedir_bytes(ruta, cabeceras=None):
    req = urllib.request.Request(BASE + ruta, headers=cabeceras or {})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


video = servicio.VIDEO.read_bytes()
estado_v, cab_v, cuerpo_v = pedir_bytes("/estatico/demo.mp4")
check("GET /estatico/demo.mp4 da el video entero y dice que acepta partes",
      estado_v == 200 and cab_v.get("Content-Type") == "video/mp4" and cab_v.get("Accept-Ranges") == "bytes"
      and cuerpo_v == video, (estado_v, cab_v.get("Content-Type"), len(cuerpo_v)))
estado_v, cab_v, cuerpo_v = pedir_bytes("/estatico/demo.mp4", {"Range": "bytes=0-99"})
check("con Range da esa parte (206 y Content-Range), como lo pide Safari",
      estado_v == 206 and cuerpo_v == video[:100] and cab_v.get("Content-Range") == f"bytes 0-99/{len(video)}",
      (estado_v, cab_v.get("Content-Range")))
estado_v, cab_v, cuerpo_v = pedir_bytes("/estatico/demo.mp4", {"Range": "bytes=-10"})
check("«bytes=-10» da los últimos 10", estado_v == 206 and cuerpo_v == video[-10:], estado_v)
estado_v, cab_v, cuerpo_v = pedir_bytes("/estatico/demo.mp4", {"Range": f"bytes={len(video)}-"})
check("un rango fuera del video da 416", estado_v == 416 and cab_v.get("Content-Range") == f"bytes */{len(video)}",
      estado_v)
estado_v, cab_v, cuerpo_v = pedir_bytes("/estatico/demo.jpg")
check("la imagen del video, como JPEG y guardable un rato",
      estado_v == 200 and cab_v.get("Content-Type") == "image/jpeg" and "max-age" in cab_v.get("Cache-Control", ""))
check("GET /guia responde la guía entera", pedir("GET", "/guia")[0] == 200)
check("GET /salud responde ok", json.loads(pedir("GET", "/salud")[2]).get("ok") is True)
conf = json.loads(pedir("GET", "/api/config")[2])
check("/api/config dice que es la prueba, los alcances y los dominios",
      conf["prueba"] is True and "cloud-platform" in conf["alcances"] and conf["dominios"] == [])
check("/api/ayudas trae los pasos de la instalación y del mantenimiento", set(json.loads(pedir("GET", "/api/ayudas")[2])) == set(guia.PASOS))
check("sin sesión, /api/sesion da 401", pedir("GET", "/api/sesion")[0] == 401)
check("sin sesión, un trabajo da 401", pedir("GET", "/api/trabajos/abcdefghijkl?desde=0")[0] == 401)
token = json.loads(pedir("GET", "/api/prueba/token?minutos=60")[2])["token"]
check("un POST sin X-Enlace da 403",
      pedir("POST", "/api/sesion", {"token": token}, {"X-Enlace": "0"})[0] == 403)
check("un POST desde otro sitio da 403",
      pedir("POST", "/api/sesion", {"token": token}, {"Origin": "https://otro.example"})[0] == 403)
check("un POST que no es JSON da 415",
      pedir("POST", "/api/sesion", {"token": token}, {"Content-Type": "text/plain"})[0] == 415)
estado, _, cuerpo = pedir("POST", "/api/sesion", {"token": token}, {"Origin": BASE})
datos = json.loads(cuerpo)
check("con el permiso, POST /api/sesion abre una sesión", estado == 200 and datos.get("cuenta") == CUENTA)
sid = {"X-Sesion": datos.get("sesion", "")}
check("y GET /api/sesion responde con esa sesión", pedir("GET", "/api/sesion", cabeceras=sid)[0] == 200)
estado, _, cuerpo = pedir("POST", "/api/validar", {"valores": {**VALORES, "CURSO": "1x"}}, sid)
check("/api/validar devuelve los errores por campo", estado == 200 and "CURSO" in json.loads(cuerpo).get("errores", {}))
check("un trabajo que no existe da 404", pedir("GET", "/api/trabajos/abcdefghijkl?desde=0", cabeceras=sid)[0] == 404)
http.shutdown()

real = servicio.crear_servidor(servicio.armar(False, 0, client_id="1-a.apps.googleusercontent.com"), "127.0.0.1", 0)
threading.Thread(target=real.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{real.server_address[1]}"
check("fuera de la prueba, /api/prueba/token no existe", pedir("GET", "/api/prueba/token?minutos=60")[0] == 404)
estado, cab, _ = pedir("GET", "/")
check("y la página va con HSTS", estado == 200 and "max-age" in cab.get("Strict-Transport-Security", ""))
real.shutdown()

resultado()
