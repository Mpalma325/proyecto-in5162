"""
El manual de usuario (modulos/manual.py, docs/manual/ y la página /ayuda): el
encabezado de cada sección, qué secciones ve cada combinación de MODULOS, la
exportación en markdown y en HTML, que web/public/manual.js esté al día, que
la página elija lo mismo que Python, el enlace del menú y el manual que deja
el instalador. Sin red.
"""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, ".")
sys.path.insert(0, "pruebas")
from comun import check, resultado, titulo  # noqa: E402

from instalador import cuestionario  # noqa: E402
from instalador.comun import Ejecutor, Entorno, Preguntador  # noqa: E402
from instalador.principal import Contexto, guardar_manual  # noqa: E402
from modulos import manual as M  # noqa: E402

RAIZ = M.RAIZ
# Módulos que el manual documenta antes de que el sitio los tenga (llegan en
# otra rama). Mientras modulos.js no los conozca, sus secciones no se muestran.
PENDIENTES: set[str] = set()

todas = M.secciones()
conocidos = M.modulos_del_sitio()
ids = [m.id for m in conocidos]


def archivos(valor, sitio=None):
    return [s.archivo for s in M.elegir(valor, todas, conocidos if sitio is None else sitio)]


def de(modulo):
    return {s.archivo for s in todas if modulo in s.modulos}


siempre = {s.archivo for s in todas if not s.modulos}

# ---------------------------------------------------------------- 1
titulo("1. Las fuentes de docs/manual/")
check("hay secciones, en el orden de su número", len(todas) >= 20
      and [s.archivo for s in todas] == sorted(s.archivo for s in todas), len(todas))
check("cada una con un módulo que el sitio conoce, o «siempre»",
      all(set(s.modulos) <= set(ids) | PENDIENTES for s in todas),
      [(s.archivo, s.modulos) for s in todas if not set(s.modulos) <= set(ids) | PENDIENTES])
check("cada módulo del sitio tiene al menos una sección", all(de(m) for m in ids), [m for m in ids if not de(m)])
check("títulos distintos", len({s.titulo for s in todas}) == len(todas))
check("los módulos de modulos.js son los del instalador, en el mismo orden", ids == list(cuestionario.MODULOS),
      (ids, list(cuestionario.MODULOS)))
check("dudas_funcionamiento.md queda fuera del manual",
      (M.CARPETA / "dudas_funcionamiento.md").exists() and all(not s.archivo.startswith("dudas") for s in todas))
check("los comentarios para quien mantiene el manual no quedan en el cuerpo", all("<!--" not in s.cuerpo for s in todas))

with tempfile.TemporaryDirectory() as d:
    malas = {"sin_encabezado": "Texto sin encabezado.\n",
             "sin_modulos": "---\ntitulo: Algo\n---\nTexto.\n",
             "modulos_raros": "---\ntitulo: Algo\nmodulos: Tests y Tareas\n---\nTexto.\n"}
    rechazadas = []
    for nombre, texto in malas.items():
        p = Path(d) / f"900_{nombre}.md"
        p.write_text(texto, encoding="utf-8")
        try:
            M.leer_seccion(p)
        except M.ManualError:
            rechazadas.append(nombre)
    check("un encabezado sin «---», sin módulos o con módulos mal escritos se rechaza",
          rechazadas == list(malas), rechazadas)
    (Path(d) / "010_bien.md").write_text("---\ntitulo: Bien\nmodulos: tests, tareas\n---\nTexto.\n", encoding="utf-8")
    (Path(d) / "notas.md").write_text("no es una sección\n", encoding="utf-8")
    for p in Path(d).glob("900_*"):
        p.unlink()
    leidas = M.secciones(Path(d))
    check("solo los NNN_nombre.md son secciones, y «tests, tareas» son dos módulos",
          [(s.archivo, s.modulos) for s in leidas] == [("010_bien.md", ("tests", "tareas"))], leidas)

# El repositorio es público: nada de correos de alumnos reales.
textos = "\n".join(p.read_text(encoding="utf-8") for p in sorted(M.CARPETA.glob("*.md")))
textos += M.SITIO_JS.read_text(encoding="utf-8")
correos = set(re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", textos))
check("los únicos correos del manual son de ejemplo", all(c.endswith("@ejemplo.cl") for c in correos), correos)

# ---------------------------------------------------------------- 2
titulo("2. Qué secciones ve cada curso")
combinaciones = ["", "tests", "tareas", "tests,tareas", "tareas,analisis", "tests,seguimiento,criterio",
                 "tests,experimento", "tareas,seguimiento,experimento", "tests,rubricas", "tareas,rubricas"]
sobre_tests = de("seguimiento") | de("analisis") | de("experimento") | de("criterio") | de("rubricas")
check("lo que es de siempre sale con cualquier combinación",
      all(siempre <= set(archivos(v)) for v in combinaciones))
solo_tests = set(archivos("tests"))
check("solo Tests: todo lo de Tests y nada de Tareas ni de los módulos que se marcan aparte",
      de("tests") <= solo_tests and not solo_tests & (de("tareas") | sobre_tests),
      sorted(solo_tests - siempre))
solo_tareas = set(archivos("tareas"))
check("solo Tareas: lo de Tareas, sin nada de Tests (tampoco «Inicio con Tests»)",
      de("tareas") <= solo_tareas and not solo_tareas & de("tests") and "031_inicio_tests.md" not in solo_tareas,
      sorted(solo_tareas - siempre))
check("lo que trabaja sobre Tests no sale sin Tests, aunque esté marcado",
      not set(archivos("tareas,seguimiento,experimento,rubricas")) & sobre_tests)
check("cada módulo agrega sus secciones",
      de("seguimiento") <= set(archivos("tests,seguimiento,criterio")) and de("criterio") <= set(archivos("tests,criterio"))
      and de("experimento") <= set(archivos("tests,experimento")) and de("analisis") <= set(archivos("tests,analisis"))
      and de("rubricas") <= set(archivos("tests,rubricas")))
sin_pendientes = [s.archivo for s in todas if not s.modulos or set(s.modulos) & set(ids)]
check("MODULOS vacío (como IN5162): todas, salvo las de módulos que el sitio todavía no tiene",
      archivos("") == sin_pendientes, sorted(set(sin_pendientes) ^ set(archivos(""))))
check("un nombre que el sitio no conoce en MODULOS se ignora", archivos("tests,foros") == archivos("tests"))
check("la sección de rúbricas sale con Tests y rúbricas, y no sin una de las dos",
      "080_rubricas.md" in archivos("tests,rubricas") and "080_rubricas.md" not in archivos("tareas,rubricas")
      and "080_rubricas.md" not in archivos("tests"))
# Una sección de un módulo que modulos.js aún no tiene (como fue rúbricas mientras llegaba aparte).
futura = M.Seccion("990_foros.md", "Foros", ("foros",), "Texto.")
check("la sección de un módulo que el sitio no conoce no sale, ni con MODULOS vacío ni nombrándolo",
      "990_foros.md" not in [s.archivo for v in ("", "tests,foros") for s in M.elegir(v, todas + [futura], conocidos)])
con_foros = conocidos + [M.Modulo("foros", "Foros", "tests")]
check("cuando modulos.js lo agrega, sale como los demás",
      "990_foros.md" in [s.archivo for s in M.elegir("tests,foros", todas + [futura], con_foros)]
      and "990_foros.md" not in [s.archivo for s in M.elegir("tareas,foros", todas + [futura], con_foros)])

# ---------------------------------------------------------------- 3
titulo("3. Exportar")
md = M.exportar("tareas", "md", "ZZ9999")
check("markdown: título con el curso y lo encendido", md.startswith("# Manual de usuario — ZZ9999\n")
      and "Con lo que el curso tiene encendido: Tareas grupales." in md, md[:200])
check("markdown: cada sección visible con su título, y ninguna de Tests",
      all(f"\n## {s.titulo}\n" in md for s in todas if s.archivo in solo_tareas)
      and "## Enviar las preguntas" not in md and "## Escribir las preguntas" not in md)
check("markdown: los ## de una sección bajan a ###, bajo su título",
      "\n### Preparar la tarea\n" in md and "\n## Preparar la tarea\n" not in md)
check("markdown: sin comentarios de mantención", "<!--" not in md)

pagina = M.exportar("tests,seguimiento", "html", "ZZ9999")
visibles = [s for s in todas if s.archivo in set(archivos("tests,seguimiento"))]
check("HTML: una página suelta, con título, índice y una sección por cada visible",
      pagina.startswith("<!doctype html>") and "<title>Manual de usuario — ZZ9999</title>" in pagina
      and pagina.count('<section id="s-') == len(visibles)
      and all(f'<a href="#{M.ancla(s)}">' in pagina for s in visibles))
check("HTML: dice qué está encendido y no trae lo apagado",
      "Tests por correo, Seguir el avance" in pagina and "Cómo funciona una tarea" not in pagina
      and "Grupos control y tratamiento" not in pagina)
check("HTML: sin comentarios de mantención", "<!--" not in pagina)

casos_html = [
    ("párrafo de dos líneas", "Una línea\ny otra.", "<p>Una línea y otra.</p>"),
    ("título bajado un nivel", "## Uno", "<h3>Uno</h3>"),
    ("lista con una línea que sigue el ítem", "- a\n  sigue\n- **b**", "<ul><li>a sigue</li><li><strong>b</strong></li></ul>"),
    ("lista numerada", "1. uno\n2. dos", "<ol><li>uno</li><li>dos</li></ol>"),
    ("lo escrito se escapa, también en código", "x<y y `<b>`", "<p>x&lt;y y <code>&lt;b&gt;</code></p>"),
    ("bloque de código", "```\nNombre,Correo\n<a>\n```", "<pre><code>Nombre,Correo\n&lt;a&gt;</code></pre>"),
    ("un comentario no sale", "Antes <!-- nota\nlarga --> después", "<p>Antes  después</p>"),
    ("tabla, con la fila de guiones y formato en las celdas", "Antes:\n| A | B |\n|---|---|\n| `x<y` | **z** |\nDespués.",
     '<p>Antes:</p>\n<div class="tabla-envoltura"><table><thead><tr><th>A</th><th>B</th></tr></thead>'
     "<tbody><tr><td><code>x&lt;y</code></td><td><strong>z</strong></td></tr></tbody></table></div>\n<p>Después.</p>"),
]
for nombre, entrada, esperado in casos_html:
    check(f"a_html: {nombre}", M.a_html(entrada) == esperado, M.a_html(entrada))

with tempfile.TemporaryDirectory() as d:
    destino_html, destino_md = Path(d) / "m.html", Path(d) / "m.md"
    r = subprocess.run([sys.executable, "-m", "modulos.manual", "--modulos", "tareas", "--curso", "ZZ9999",
                        "--html", str(destino_html), "--md", str(destino_md)],
                       cwd=RAIZ, capture_output=True, text=True, encoding="utf-8")
    check("el comando escribe el HTML y el markdown que arma exportar()",
          r.returncode == 0 and destino_html.read_text(encoding="utf-8") == M.exportar("tareas", "html", "ZZ9999")
          and destino_md.read_text(encoding="utf-8") == M.exportar("tareas", "md", "ZZ9999"), r.stderr[-300:])
    r = subprocess.run([sys.executable, "-m", "modulos.manual", "--modulos", "tests,foros"],
                       cwd=RAIZ, capture_output=True, text=True, encoding="utf-8")
    check("sin archivo, el markdown va a la salida; un módulo desconocido se avisa y se ignora",
          r.returncode == 0 and r.stdout == M.exportar("tests", "md") and "foros" in r.stderr, r.stderr[-300:])

# ---------------------------------------------------------------- 4
titulo("4. La página /ayuda")
check("web/public/manual.js está al día con docs/manual/ (python -m modulos.manual --sitio)",
      M.SITIO_JS.read_text(encoding="utf-8") == M.js_del_sitio(todas))
ayuda = (RAIZ / "web" / "public" / "ayuda.html").read_text(encoding="utf-8")
check("ayuda.html carga ayuda.js y tiene dónde va el menú",
      '<script type="module" src="/ayuda.js"></script>' in ayuda and '<div id="nav"></div>' in ayuda)
comun = (RAIZ / "web" / "public" / "comun.js").read_text(encoding="utf-8")
cuerpo_nav = comun[comun.find("export function navegacion()"):comun.find("export function mostrarSegunModulos")]
check("el menú de todas las páginas lleva a /ayuda", 'href: "/ayuda"' in cuerpo_nav and '"Ayuda")' in cuerpo_nav)

if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-manual.mjs"), *combinaciones],
                       cwd=RAIZ / "web", capture_output=True, text=True, encoding="utf-8")
    vistas = {}
    for linea in r.stdout.splitlines():
        partes = linea.split("\t")
        if partes[0] == "VISIBLES":
            vistas[partes[1]] = [x for x in partes[2].split(",") if x]
        elif partes[0] in ("OK", "FALLA"):
            check(partes[1], partes[0] == "OK", linea)
    check("probar-manual.mjs corre", r.returncode == 0 and len(vistas) == len(combinaciones), r.stderr[-300:])
    distintas = [v for v in combinaciones if vistas.get(v) != archivos(v)]
    check("la página y modulos/manual.py eligen las mismas secciones con cada MODULOS", not distintas,
          [(v, vistas.get(v), archivos(v)) for v in distintas[:2]])
else:
    check("node está instalado (para probar ayuda.js)", False)

# ---------------------------------------------------------------- 5
titulo("5. El instalador deja el manual del profesor")
perfil = cuestionario.Perfil({"usos": ("tareas",), "escala": ("60",)})
with tempfile.TemporaryDirectory() as d:
    env = Entorno(Path(d) / ".env")
    env.set("CURSO", "ZZ9999")
    env.set("WEB_URL", "https://zz9999.ejemplo.workers.dev")
    salida = []
    guardar_manual(Contexto(ej=Ejecutor(simular=True), env=env, preg=Preguntador(), escribir=salida.append), perfil)
    check("con --simular no escribe nada", not (Path(d) / "manual_zz9999.html").exists()
          and any("[simular]" in s for s in salida), salida)
    salida = []
    guardar_manual(Contexto(ej=Ejecutor(), env=env, preg=Preguntador(), escribir=salida.append), perfil)
    dejado = Path(d) / "manual_zz9999.html"
    check("deja manual_<curso>.html al lado del .env, con lo que eligió el profesor",
          dejado.exists() and dejado.read_text(encoding="utf-8") == M.exportar("tareas", "html", "ZZ9999"))
    check("y dice dónde está, también en el sitio",
          any(str(dejado) in s and "https://zz9999.ejemplo.workers.dev/ayuda" in s for s in salida), salida)
fuente = (RAIZ / "instalador" / "principal.py").read_text(encoding="utf-8")
check("instalar y cuestionario lo dejan", fuente.count("guardar_manual(ctx, perfil)") == 3)
check(".gitignore no deja subir esos manuales",
      "/manual_*.html" in (RAIZ / ".gitignore").read_text(encoding="utf-8"))

sys.exit(resultado())
