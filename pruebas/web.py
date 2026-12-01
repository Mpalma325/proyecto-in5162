"""
El sitio web calcula exactamente lo mismo que reportes.py.

La página no reimplementa las métricas: corre modulos/datos/agregaciones.py con
Pyodide, a través de un puente escrito en app.js. Acá se ejecuta ese mismo
puente con Python normal, sobre los semestres reales, y se compara carácter por
carácter contra lo que calcula reportes.py. No usa red ni navegador.

Los tres problemas que motivaron esto aparecieron al construir el sitio:
- JavaScript serializa 7.0 como 7, y la página mostraba "7" donde Python
  muestra "7.0".
- El orden de los alumnos empatados en nota dependía del orden de las filas de
  entrada, y la base de datos las devuelve en otro orden que los CSV.
- El Worker devolvía las columnas en otro orden, y el CSV descargado salía con
  las columnas cambiadas.

También revisa que la página de datos guarde los CSV sin alterarlos, y que las
listas que se repiten entre el Worker, el motor y la página no se desalineen.
"""

import ast
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, ".")
sys.path.insert(0, "pruebas")
from comun import check, resultado, titulo

from modulos import semestre
from modulos.datos import reportes

RAIZ = Path(".")
AGREGACIONES = RAIZ / "modulos" / "datos" / "agregaciones.py"
APP_JS = RAIZ / "web" / "public" / "app.js"
WORKER = RAIZ / "web" / "src" / "index.ts"

FUNCIONES = ("resumen", "por_item", "por_grupo", "por_alumno", "distribucion_notas",
             "distribucion_originalidad", "originalidad_por_item", "originalidad_vs_nota",
             "correlacion_originalidad_nota", "sin_responder", "pendientes_de_evaluar",
             "correlaciones_por_alumno", "correlaciones_por_respuesta")


def como_javascript(filas):
    """Lo que llega a la página: JSON que pasó por JavaScript, que no distingue 7 de 7.0."""
    def js(v):
        return int(v) if isinstance(v, float) and v.is_integer() else v
    return json.dumps([{k: js(v) for k, v in f.items()} for f in filas], ensure_ascii=False)


titulo("1. agregaciones.py no depende de nada del proyecto")
arbol = ast.parse(AGREGACIONES.read_text(encoding="utf-8"))
propios = [n for n in ast.walk(arbol) if isinstance(n, ast.ImportFrom)
           and (n.level > 0 or (n.module or "").startswith("modulos"))]
check("sin imports del proyecto (si no, la página no carga)", not propios,
      [ast.unparse(n) for n in propios])

titulo("2. el puente de la página reproduce reportes.py")
ns = {}
exec(AGREGACIONES.read_text(encoding="utf-8"), ns)
puente = re.search(r"const PUENTE = `(.*?)`;", APP_JS.read_text(encoding="utf-8"), re.S)
check("app.js trae el puente de Python", bool(puente))
exec(puente.group(1), ns)

for sem in [s for s in semestre.listar() if not s.startswith("_")]:
    local = reportes.panel(sem)
    if not local:
        continue
    meta = json.loads(ns["_cargar"](como_javascript(local)))
    ns["_filtrar"](json.dumps(meta["items"]), json.dumps(meta["grupos"]))
    esperado = reportes.filtrar([f for f in local if f.get("EnRoster")],
                                items=meta["items"], grupos=meta["grupos"])
    distintas = [fn for fn in FUNCIONES
                 if ns["_calc"](fn) != json.dumps(getattr(reportes, fn)(esperado), ensure_ascii=False)]
    check(f"{sem}: las {len(FUNCIONES)} funciones dan lo mismo", not distintas, distintas)
    fichas = [c for c in {f["Correo"] for f in esperado}
              if ns["_ficha"](c) != json.dumps(reportes.ficha(c, esperado), ensure_ascii=False)]
    check(f"{sem}: las fichas de alumno dan lo mismo", not fichas, fichas[:3])

titulo("3. el orden de las filas de entrada no cambia el resultado")
sem = [s for s in semestre.listar() if not s.startswith("_")][-1]
local = reportes.panel(sem)
meta = json.loads(ns["_cargar"](como_javascript(local)))
ns["_filtrar"]("[]", "[]")
a = ns["_calc"]("por_alumno")
ns["_cargar"](como_javascript(list(reversed(local))))
ns["_filtrar"]("[]", "[]")
check("por_alumno sale igual con las filas al revés", ns["_calc"]("por_alumno") == a)

titulo("4. al hacer clic, la lista tiene exactamente lo que cuenta la barra")
for sem in [s for s in semestre.listar() if not s.startswith("_")]:
    local = reportes.panel(sem)
    if not local:
        continue
    ns["_cargar"](como_javascript(local))
    ns["_filtrar"]("[]", "[]")
    lista = lambda **c: json.loads(ns["_casillas"](json.dumps(c)))
    dist = json.loads(ns["_calc"]("distribucion_notas"))
    malas = [d["Etiqueta"] for d in dist
             if len(lista(tramo=d["Tramo"], estado="evaluada")) != d["Alumnos"]]
    check(f"{sem}: cada tramo de nota abre tantos alumnos como dice su barra", not malas, malas)
    orig = json.loads(ns["_calc"]("distribucion_originalidad"))
    malas = [d["Originalidad"] for d in orig
             if len(lista(originalidad=d["Originalidad"])) != d["Evaluaciones"]]
    check(f"{sem}: cada categoría de originalidad abre lo que cuenta", not malas, malas)
    r = json.loads(ns["_calc"]("resumen"))
    check(f"{sem}: 'sin responder' abre {r['SinResponder']}",
          len(lista(estado="sin_responder")) == r["SinResponder"])
    check(f"{sem}: 'sin nota' abre {r['PendientesEvaluar']}",
          len(lista(estado="sin_nota")) == r["PendientesEvaluar"])
    check(f"{sem}: 'evaluadas' abre {r['Evaluados']}",
          len(lista(estado="evaluada")) == r["Evaluados"])
    semana_ok = all(len(lista(item=x["Item"])) == x["Casillas"]
                    for x in json.loads(ns["_calc"]("por_item")))
    check(f"{sem}: cada semana abre sus casillas", semana_ok)

titulo("4b. por revisar y descartadas no son pendientes de evaluar ni notas")
sem = [s for s in semestre.listar() if not s.startswith("_")][-1]
local = [dict(f) for f in reportes.panel(sem)]
con_nota = [f for f in local if f.get("EnRoster") and f["Nota"] is not None][:3]
if len(con_nota) == 3:
    for f, marca in zip(con_nota, ("PorRevisar", "PorRevisar", "Descartada")):
        f.update({"Nota": None, "NotaTexto": "", marca: True})
    ns["_cargar"](como_javascript(local))
    ns["_filtrar"]("[]", "[]")
    lista = lambda **c: json.loads(ns["_casillas"](json.dumps(c)))
    r = json.loads(ns["_calc"]("resumen"))
    esperado = reportes.filtrar([f for f in local if f.get("EnRoster")])
    check("el indicador cuenta 2 por revisar", r["PorRevisar"] == 2, r.get("PorRevisar"))
    check("'por revisar' abre lo que cuenta el indicador", len(lista(estado="por_revisar")) == r["PorRevisar"])
    check("'sin nota' sigue abriendo lo que cuenta PendientesEvaluar, sin las por revisar ni la descartada",
          len(lista(estado="sin_nota")) == r["PendientesEvaluar"]
          and not any(c["Correo"] == f["Correo"] and c["Item"] == f["Item"]
                      for c in lista(estado="sin_nota") for f in con_nota))
    check("pendientes_de_evaluar de Python coincide",
          len(reportes.pendientes_de_evaluar(esperado)) == r["PendientesEvaluar"]
          and len(reportes.por_revisar(esperado)) == 2)
else:
    print("  (el semestre no tiene tres notas: no se prueba)")

titulo("5. el Worker devuelve las columnas en el orden de Python")
columnas_ts = re.search(r"const COLUMNAS = \[(.*?)\]", WORKER.read_text(encoding="utf-8"), re.S)
orden_ts = re.findall(r'"([A-Za-z]+)"', columnas_ts.group(1)) if columnas_ts else []
check("mismo orden que reportes.panel()", orden_ts == list(local[0].keys()),
      f"{orden_ts} vs {list(local[0].keys())}")
booleanas_ts = re.search(r"const BOOLEANAS = new Set\(\[(.*?)\]\)", WORKER.read_text(encoding="utf-8"), re.S)
booleanas_ts = set(re.findall(r'"([A-Za-z]+)"', booleanas_ts.group(1))) if booleanas_ts else set()
booleanas_py = {c for c, v in local[0].items() if isinstance(v, bool)}
check("BOOLEANAS son justo las que en Python son bool", booleanas_ts == booleanas_py,
      f"{sorted(booleanas_ts)} vs {sorted(booleanas_py)}")
migraciones = sorted((RAIZ / "web" / "migrations").glob("*.sql"))
esquema = migraciones[0].read_text(encoding="utf-8")
tabla = re.search(r"CREATE TABLE IF NOT EXISTS panel \((.*?)\n\);", esquema, re.S)
en_tabla = re.findall(r"^\s+([A-Za-z]+)\s+(?:TEXT|INTEGER|REAL)", tabla.group(1), re.M) if tabla else []
# Las columnas que se sumaron después de la 0001 llegan con ALTER TABLE, en orden.
alter = [c for m in migraciones[1:]
         for c in re.findall(r"^ALTER TABLE panel ADD COLUMN (\w+) \w+;$", m.read_text(encoding="utf-8"), re.M)]
check("la tabla panel (0001 + ALTER de las migraciones) tiene cada columna, en el mismo orden",
      [c for c in en_tabla + alter if c not in ("semestre", "Correo", "Item")]
      == [c for c in orden_ts if c not in ("Correo", "Item")]
      and {"Correo", "Item"} <= set(en_tabla), en_tabla + alter)
check("las cuatro columnas nuevas llegan con una migración, una por sentencia",
      alter == ["Logro", "NotaModelo", "PorRevisar", "Descartada"] == orden_ts[-4:], alter)

titulo("6. la página de datos guarda los CSV sin alterarlos")
# Abrir alumnos.csv o preguntas.csv en la página y guardarlo sin tocar nada
# tiene que dejar el archivo igual, byte a byte: mismo separador, mismos fines
# de línea, mismas comillas. Si no, cada guardado ensuciaría el historial.
if shutil.which("node"):
    editables = [p for s_ in semestre.listar() if not s_.startswith("_")
                 for p in (semestre.raiz(s_) / "alumnos.csv",
                           semestre.raiz(s_) / "tests_semanales" / "data" / "preguntas.csv",
                           semestre.raiz(s_) / "tareas" / "data" / "alumnos.csv") if p.exists()]
    csv_js = (RAIZ / "web" / "public" / "csv.js").resolve().as_uri()
    codigo = ("const { leerCsv, escribirCsv } = await import(process.argv[1]);"
              "const fs = await import('node:fs');"
              "for (const f of process.argv.slice(2)) {"
              "  const t = fs.readFileSync(f, 'utf8');"
              "  console.log(escribirCsv(leerCsv(t)) === t ? 'igual' : 'distinto', f); }")
    r = subprocess.run(["node", "--input-type=module", "-e", codigo, csv_js, *map(str, editables)],
                       capture_output=True, text=True, encoding="utf-8")
    distintos = [l for l in r.stdout.splitlines() if l.startswith("distinto")]
    check(f"{len(editables)} CSV editables quedan idénticos al guardarlos",
          r.returncode == 0 and editables and not distintos, (r.stderr or distintos)[:300])
    prueba = 'Nombre;Nota\r\n"Pérez; Ana";"6,5"\r\n"con ""comillas""\nen dos líneas";"7"\r\n'
    r = subprocess.run(["node", "--input-type=module", "-e",
                        "const m = await import(process.argv[1]); const d = m.leerCsv(process.argv[2]);"
                        "console.log(JSON.stringify([d.filas, m.escribirCsv(d) === process.argv[2]]))",
                        csv_js, prueba], capture_output=True, text=True, encoding="utf-8")
    filas, igual = json.loads(r.stdout) if r.returncode == 0 else ([], False)
    check("separador ;, comillas escapadas y saltos dentro de una celda",
          filas == [["Pérez; Ana", "6,5"], ['con "comillas"\nen dos líneas', "7"]] and igual, r.stdout[:300])
    # Lo que sube el profesor desde Excel: UTF-8 con BOM o cp1252, separado por ;.
    excel = "Nombre;Correo\r\nAna Pérez Muñoz;ana.prueba@correo.test\r\n"
    r = subprocess.run(["node", "--input-type=module", "-e",
                        "const m = await import(process.argv[1]);"
                        "const leer = (hex) => m.leerCsv(m.textoDeArchivo(Buffer.from(hex, 'hex')));"
                        "console.log(JSON.stringify(process.argv.slice(2).map((h) => {"
                        "  const d = leer(h); return [d.columnas, d.filas, d.formato.sep]; })))",
                        csv_js, excel.encode("utf-8-sig").hex(), excel.encode("cp1252").hex()],
                       capture_output=True, text=True, encoding="utf-8")
    leidos = json.loads(r.stdout) if r.returncode == 0 else []
    esperado = [["Nombre", "Correo"], [["Ana Pérez Muñoz", "ana.prueba@correo.test"]], ";"]
    check("un CSV de Excel subido desde la página (UTF-8 con BOM o cp1252) conserva tildes y ñ",
          leidos == [esperado, esperado], (r.stderr or r.stdout)[:300])
    # Encabezados con espacios o con el BOM pegado: la página los lee como el
    # Python (modulos/datos/_csv.py, lector), y guardar no los toca. Las mismas
    # variantes que pruebas/esquema_nuevo.py, 12b.
    from modulos.datos import _csv as _csv_datos
    fila_ana = "Ana Pérez Muñoz;ana.prueba@correo.test\r\n"
    variantes = {
        "« Correo », con espacios": ("Nombre ; Correo \r\n" + fila_ana).encode("utf-8"),
        "« Correo», en cp1252": ("Nombre; Correo\r\n" + fila_ana).encode("cp1252"),
        "BOM y espacio antes de Nombre": (" Nombre;Correo\r\n" + fila_ana).encode("utf-8-sig"),
        "BOM de UTF-8 en un archivo cp1252": b"\xef\xbb\xbf" + ("Nombre;Correo\r\n" + fila_ana).encode("cp1252"),
        "dos BOM seguidos": ("﻿Nombre;Correo\r\n" + fila_ana).encode("utf-8-sig"),
        "« Correo» entre comillas": ('"Nombre";" Correo"\r\n' + fila_ana).encode("utf-8"),
    }
    import tempfile as _tempfile_csv
    with _tempfile_csv.TemporaryDirectory() as _tmp_csv:
        en_python = {}
        for nombre, contenido in variantes.items():
            ruta = Path(_tmp_csv) / "alumnos.csv"
            ruta.write_bytes(contenido)
            en_python[nombre] = _csv_datos.lector(ruta).fieldnames
    codigo = ("const m = await import(process.argv[1]);"
              "const casos = JSON.parse(process.argv[2]);"
              "const salida = {};"
              "for (const [nombre, hex] of Object.entries(casos)) {"
              "  const texto = m.textoDeArchivo(Buffer.from(hex, 'hex'));"
              "  const d = m.leerCsv(texto);"
              "  const otra = { ...d, columnas: [...d.columnas, 'Grupo'], filas: d.filas.map((f) => [...f, 'x']) };"
              "  salida[nombre] = { columnas: d.columnas, correo: d.filas[0][d.columnas.indexOf('Correo')],"
              "    igual: m.escribirCsv(d) === texto, agregada: m.escribirCsv(otra).split(/\\r?\\n/)[0] }; }"
              "console.log(JSON.stringify(salida));")
    r = subprocess.run(["node", "--input-type=module", "-e", codigo, csv_js,
                        json.dumps({n: c.hex() for n, c in variantes.items()})],
                       capture_output=True, text=True, encoding="utf-8")
    en_js = json.loads(r.stdout) if r.returncode == 0 else {}
    for nombre, contenido in variantes.items():
        js = en_js.get(nombre, {})
        check(f"{nombre}: la página lee los encabezados como el Python y encuentra Correo",
              js.get("columnas") == en_python[nombre] == ["Nombre", "Correo"]
              and js.get("correo") == "ana.prueba@correo.test", (js, en_python[nombre], r.stderr[-300:]))
        check(f"{nombre}: guardar sin tocar nada deja el archivo igual", js.get("igual") is True, js)
    check("al agregar una columna, las que venían quedan como estaban escritas",
          en_js.get("« Correo », con espacios", {}).get("agregada") == "Nombre ; Correo ;Grupo"
          and en_js.get("« Correo» entre comillas", {}).get("agregada") == '"Nombre";" Correo";Grupo',
          {n: v.get("agregada") for n, v in en_js.items()})
else:
    print("  (sin node en el PATH: no se prueba csv.js)")

titulo("7. el Worker, el motor y la página hablan de lo mismo")
from motor import trabajo  # noqa: E402

ts = WORKER.read_text(encoding="utf-8")
flujos_ts = set(re.findall(r'"([a-z]+\.[a-z_]+)"', re.search(r"const FLUJOS = new Set\(\[(.*?)\]\)", ts, re.S).group(1)))
check("los flujos que acepta el Worker son los que ejecuta el motor",
      flujos_ts == set(trabajo.FLUJOS), f"{sorted(flujos_ts)} vs {sorted(trabajo.FLUJOS)}")
params_ts = set(re.findall(r"^  ([A-Z_]+): \(v\)", ts, re.M))
check("los parámetros que guarda el Worker son los que el motor pasa al script",
      params_ts == set(trabajo.PARAMETROS), f"{sorted(params_ts)} vs {sorted(trabajo.PARAMETROS)}")
datos_js = (RAIZ / "web" / "public" / "datos.js").read_text(encoding="utf-8")
defecto = dict(re.findall(r'([A-Z_]+): "([^"]*)"', re.search(r"const DEFECTO = \{(.*?)\};", datos_js, re.S).group(1)))
# La página muestra estos valores cuando nadie los cambió; tienen que ser los
# que config.py usa en ese caso. Se comparan como números cuando lo son.
# Se comparan con los valores por defecto escritos en config.py, no con los
# efectivos: el .env de quien corre la prueba puede haberlos cambiado.
fuente = (RAIZ / "modulos" / "config.py").read_text(encoding="utf-8")
en_config = dict(re.findall(r'(?:_env\.get|_flag)\("([A-Z_]+)", "([^"]*)"\)', fuente))
check("los valores por defecto de la página son los de config.py",
      set(defecto) == set(trabajo.PARAMETROS) and all(en_config.get(k) == v for k, v in defecto.items()),
      {k: (v, en_config.get(k)) for k, v in defecto.items() if en_config.get(k) != v})

# NOMBRE_REMITENTE va al encabezado From de cada correo: el Worker no deja
# guardar lo que lo rompería, y acepta el vacío que manda la página al borrarlo.
validador = re.search(r"^  NOMBRE_REMITENTE: (\(v\) => .*),$", ts, re.M)
check("el Worker valida NOMBRE_REMITENTE", validador is not None)
if validador and shutil.which("node"):
    casos = {"": True, "Coordinación IN5162": True, "Equipo IN5162, FCFM": True, "ñ" * 80: True,
             "x" * 81: False, " Coordinación": False, "Coordinación ": False, "Ana\nBcc: x@y.cl": False,
             "Ana\rB": False, "Ana\tB": False, "Equipo <x@y.cl>": False, 'Equipo "IN5162"': False}
    r = subprocess.run(["node", "-e", f"const f = {validador.group(1)};"
                        "console.log(JSON.stringify(JSON.parse(process.argv[1]).map((v) => f(v))))",
                        json.dumps(list(casos))], capture_output=True, text=True, encoding="utf-8")
    vistos = json.loads(r.stdout) if r.returncode == 0 else []
    check("NOMBRE_REMITENTE: vacío o de 1 a 80 caracteres, sin bordes en blanco, saltos de línea ni <>\"",
          vistos == list(casos.values()),
          (r.stderr or "")[-300:] or [k for k, v, o in zip(casos, casos.values(), vistos) if v != o])

titulo("7a. la página no muestra nodos como texto ('[object HTMLDivElement]')")
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-el.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("\t")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-el.mjs corre", False, r.stderr[-300:])

titulo("7a2. un correo en la salida de un trabajo se dibuja, no se ven sus etiquetas")
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-correos.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("	")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-correos.mjs corre", False, r.stderr[-300:])

titulo("7b. las rutas de archivos: nombres raros sí, salirse de la carpeta no")
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-rutas.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("\t")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-rutas.mjs corre", False, r.stderr[-300:])

titulo("7b2. el zip individual de U-Cursos deja la entrega con su nombre (datos.js)")
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-zip.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("\t")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-zip.mjs corre", False, r.stderr[-300:])

titulo("7b3. el Worker reintenta avisarle al motor")
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-motor.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("	")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-motor.mjs corre", False, r.stderr[-300:])

titulo("7b3b. la tutoría y la revisión de tardías corren a la hora de TUTORIA_HORA; la tutoría se apaga con TUTORIA_AUTOMATICA")
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-programado.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("\t")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-programado.mjs corre", False, r.stderr[-300:])

titulo("7b3c. MODULOS: el sitio muestra solo lo que el curso usa")
# Qué se ve con cada combinación y la validación del Worker: probar-modulos.mjs.
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-modulos.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("\t")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-modulos.mjs corre", False, r.stderr[-300:])
else:
    print("  (sin node en el PATH: no se prueba modulos.js)")
# La lista está en tres lugares: la página, el Worker y el cuestionario del instalador.
from instalador import cuestionario as _cuestionario  # noqa: E402

_publico = RAIZ / "web" / "public"
_modulos_js = (_publico / "modulos.js").read_text(encoding="utf-8")
_en_pagina = re.findall(r'\{ id: "([a-z]+)", nombre: "([^"]+)"', _modulos_js)
_en_worker = re.findall(r'"([a-z]+)"', re.search(r"const MODULOS = \[(.*?)\];", ts, re.S).group(1))
check("los módulos de la página, el Worker y el cuestionario son los mismos, en el mismo orden",
      [i for i, _ in _en_pagina] == _en_worker == list(_cuestionario.MODULOS), (_en_pagina, _en_worker))
check("y con los mismos nombres en la página y en el instalador",
      dict(_en_pagina) == _cuestionario.MODULOS, (_en_pagina, _cuestionario.MODULOS))
# Cada pestaña que modulos.js oculta existe con ese id en su página: si alguien
# la renombra, dejaría de ocultarse sin que nadie lo note.
_bloque = re.search(r"export const PESTANAS = \{(.*?)\n\};", _modulos_js, re.S).group(1)
# Una pestaña puede depender de uno (Grupos: "experimento") o de alguno de varios
# (Curso: ["seguimiento", "analisis"]).
_por_pagina = {pag: [(pid, mod) for pid, uno, varios in re.findall(r'(\w+): (?:"([a-z]+)"|\[([^\]]*)\])', cuerpo)
                     for mod in ([uno] if uno else re.findall(r'"([a-z]+)"', varios))]
               for pag, cuerpo in re.findall(r"^  (\w+): \{(.*?)\}", _bloque, re.S | re.M)}
_ids_de = {
    "datos": set(re.findall(r'^\s+\["(\w+)", "', re.search(r"const SECCIONES = \[(.*?)\n\];", datos_js, re.S).group(1),
                            re.M)),
    "resultados": set(re.findall(r'\{ id: "(\w+)"', (_publico / "app.js").read_text(encoding="utf-8"))),
    "tests": set(re.findall(r'^\s+id: "(\w+)"', (_publico / "tests.js").read_text(encoding="utf-8"), re.M)),
}
_perdidas = [(pag, pid) for pag, pares in _por_pagina.items() for pid, _ in pares if pid not in _ids_de.get(pag, ())]
check("cada pestaña que se oculta existe con ese id en Configuración, Resultados y Tests",
      set(_por_pagina) == set(_ids_de) and all(_por_pagina.values()) and not _perdidas, (_por_pagina, _perdidas))
check("y cada una depende de un módulo que existe",
      all(mod in _cuestionario.MODULOS for pares in _por_pagina.values() for _, mod in pares), _por_pagina)
check("Tests y Tareas apagados muestran el aviso con el enlace, no un error",
      'avisoApagado("tests")' in (_publico / "tests.js").read_text(encoding="utf-8")
      and 'avisoApagado("tareas")' in (_publico / "tareas.js").read_text(encoding="utf-8")
      and "DONDE_SE_ACTIVAN" in (_publico / "comun.js").read_text(encoding="utf-8"))

titulo("7b4. cada historial pide solo sus trabajos, con «Ver más»")
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-trabajos.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("	")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-trabajos.mjs corre", False, r.stderr[-300:])

titulo("7c. el editor de preguntas por semana escribe solo esa fila, muestra el correo real y busca")
# Preguntas inventadas: el repo es público. Casos que rompen un CSV a mano:
# comas, comillas y saltos de línea dentro de una celda, una semana sin
# Tratamiento (se le manda lo de Control) y una fila en blanco al final.
if shutil.which("node"):
    import csv as _csv
    import io as _io
    import tempfile as _tempfile

    from modulos.mail import texto_html as _texto_html
    from modulos.tests import enviar as _enviar
    from modulos.tests.preguntas import _parsear_fila

    columnas = ["Semana", "Tema", "Fecha de Entrega"] + [
        f"{g} {'Pauta ' if pauta else ''}P{i}"
        for g in ("Control", "Tratamiento") for i in (1, 2, 3) for pauta in (False, True)]
    columnas = columnas[:3] + sorted(columnas[3:], key=lambda c: (c.split()[0] != "Control", "Pauta" in c, c[-1]))

    def _fila(semana, tema, fecha, control, tratamiento):
        f = {"Semana": semana, "Tema": tema, "Fecha de Entrega": fecha}
        for grupo, preguntas in (("Control", control), ("Tratamiento", tratamiento)):
            for i, (p, pauta) in enumerate(preguntas, 1):
                f[f"{grupo} P{i}"], f[f"{grupo} Pauta P{i}"] = p, pauta
        return f

    comun = ("¿Por qué se estima con una grilla, y no \"dentro\" de la verosimilitud?", "Por complejidad numérica.")
    filas = [
        _fila("1", "Regresión", "lunes 10/08, 10:15", [comun, ("Explique, con un ejemplo:\nla lealtad.", "Costos de cambio.")],
              [comun, ("¿Qué resuelve un logit anidado?", "Correlación dentro del nido.")]),
        _fila("2", "Sin grupos", "", [("Una sola pregunta.", "Una pauta.")], []),
        # «x<y» pegado a una letra: como HTML se comía el resto del enunciado.
        # Tema y fecha escritos por el docente, con «<», «&» y un «$&» que JS tomaría por patrón.
        _fila("3", "Costos & <beneficios> $&", "viernes <10:15>",
              [("A", "a"), ("B si x<y & a>b", "b"), ("C <b>sin negrita</b>", "c")],
              [("A", "a"), ("B si x<y & a>b", "b"), ("C <b>sin negrita</b>", "c")]),
        _fila("", "", "", [], []),
    ]
    buf = _io.StringIO()
    escritor = _csv.DictWriter(buf, fieldnames=columnas, lineterminator="\n")
    escritor.writeheader()
    escritor.writerows([{c: f.get(c, "") for c in columnas} for f in filas])

    plantilla = ("<p>Hola {NOMBRE},</p><p>Videos de \"{TEMA}\". Entrega: <b>{FECHA_ENTREGA}</b>.</p>\n"
                 "  {BLOQUE_PREGUNTAS}\n<p>Módulo {SEMANA}. Nota de {ESCALA}.</p>")
    correos = {}
    for f in filas[:3]:
        info = _parsear_fila({c: f.get(c, "") for c in columnas}, int(f["Semana"]))
        correos[f["Semana"]] = {g: _enviar._construir_cuerpo(plantilla, {"Nombre": "Ana Pérez", "Grupo": g}, info)
                                for g in ("control", "tratamiento")}
    check("el correo muestra «x<y» y la etiqueta escrita, y corta la línea con <br>",
          "B si x&lt;y &amp; a&gt;b" in correos["3"]["control"] and "C &lt;b&gt;sin negrita&lt;/b&gt;" in
          correos["3"]["control"] and "Explique, con un ejemplo:<br>\nla lealtad." in correos["1"]["control"],
          correos["3"]["control"][-300:])
    check("el tema y la fecha del docente van como texto, igual que el enunciado",
          'Videos de "Costos &amp; &lt;beneficios&gt; $&amp;". Entrega: <b>viernes &lt;10:15&gt;</b>.'
          in correos["3"]["control"], correos["3"]["control"][:200])
    _con_signos = {"Nombre": "Ana<b> Pérez", "Grupo": "control"}
    _info_1 = _parsear_fila({c: filas[0].get(c, "") for c in columnas}, 1)
    check("un nombre de alumnos.csv con «<» no abre una etiqueta en el saludo",
          _enviar._construir_cuerpo(plantilla, _con_signos, _info_1).startswith("<p>Hola Ana&lt;b&gt;,</p>"),
          _enviar._construir_cuerpo(plantilla, _con_signos, _info_1)[:60])
    # Lo que enviar.py hace con cada enunciado; la página tiene que hacer lo mismo.
    enunciados = {t: _enviar._enunciado_html(t) for t in
                  ("x<y", "a&b", "a&amp;b", "<b>negrita</b>", "Dos\nlíneas", "Excel\r\nWindows", "Mac\rantiguo",
                   'Con "comillas" y \'apóstrofos\'', "Sin nada raro.")}
    esperado = {"plantilla": plantilla, "semanas": [1, 2, 3], "sin_tratamiento": [2], "correos": correos,
                "iguales": {"1": [True, False], "2": [True], "3": [True, True, True]}, "enunciados": enunciados,
                "textos": {t: _texto_html(t) for t in ("x<y", "a&b", "a&amp;b", "<b>Ana</b>", 'Con "comillas"',
                                                        "O'Higgins", "$& y $1", "", "Sin nada raro.")}}

    with _tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "preguntas.csv").write_text(buf.getvalue(), encoding="utf-8", newline="")
        (Path(tmp) / "esperado.json").write_text(json.dumps(esperado, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-preguntas.mjs"),
                            str(Path(tmp) / "preguntas.csv"), str(Path(tmp) / "esperado.json")],
                           capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("\t")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-preguntas.mjs corre", False, r.stderr[-300:])
else:
    print("  (sin node en el PATH: no se prueba preguntas.js)")

titulo("7c2. instancias: nombre, fechas, confirmar y programar, y lo que queda fijo al enviar")
# Una fila del formato nuevo (columna Instancia), inventada. El asunto, el
# cuerpo y la fecha de entrega los calcula el Python que de verdad envía.
if shutil.which("node"):
    import tempfile as _tempfile

    from modulos.tests import enviar as _enviar
    from modulos.tests import preguntas as _preguntas

    _fila_nueva = {"Instancia": "6", "Tipo": "Control", "Numero": "2", "Estado": "confirmada",
                   "Envio": "2026-11-23T10:15:00-03:00", "Cierre": "2026-11-30T10:15:00-03:00",
                   "Tema": "Logit anidado", "Fecha de Entrega": "lunes 30/11/2026, 10:15",
                   "Control P1": "¿Qué resuelve un logit anidado?", "Control Pauta P1": "Correlación en el nido.",
                   "Control P2": "Dé un ejemplo, con \"comillas\".", "Control Pauta P2": "Uno cualquiera.",
                   "Tratamiento P1": "¿Y uno multinomial?", "Tratamiento Pauta P1": "IIA."}
    _info = _preguntas._parsear_fila(_fila_nueva, 6)
    _plantilla = ("<p>Hola {NOMBRE},</p><p>{TITULO} · \"{TEMA}\". Entrega: <b>{FECHA_ENTREGA}</b>.</p>\n"
                  "  {BLOQUE_PREGUNTAS}\n<p>Número {SEMANA}</p>")
    _esperado = {
        "plantilla": _plantilla, "fila": _fila_nueva, "asunto": _enviar._construir_asunto(_info),
        "cuerpo": {g: _enviar._construir_cuerpo(_plantilla, {"Nombre": "Ana Pérez", "Grupo": g}, _info)
                   for g in ("control", "tratamiento")},
        "fechas": {iso: _preguntas.texto_fecha(iso) for iso in
                   ("2026-11-23T10:15:00-03:00", "2026-07-06T09:05:00-04:00", "2026-11-29T23:59:00-03:00",
                    "2026-11-19T13:15:00Z")},
    }
    check("el asunto nuevo es «Control 2: tema»", _esperado["asunto"] == "Control 2: Logit anidado", _esperado["asunto"])
    check("el correo nuevo no dice «de la semana» y usa el número visible, no el id",
          "de la semana" not in _esperado["cuerpo"]["control"] and "Número 2" in _esperado["cuerpo"]["control"]
          and "Control 2 ·" in _esperado["cuerpo"]["control"], _esperado["cuerpo"]["control"])
    with _tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "esperado.json").write_text(json.dumps(_esperado, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-instancias.mjs"),
                            str(Path(tmp) / "esperado.json")],
                           capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("\t")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-instancias.mjs corre", False, r.stderr[-300:])
else:
    print("  (sin node en el PATH: no se prueban las instancias de preguntas.js)")

titulo("7c2b. el horario por defecto: con qué fechas parte una instancia nueva")
# La clave `horario` de configuracion.json la usa solo la página
# (web/public/horario.js). El Python la ignora: con ella, el modo de respaldo
# y lo que muestra el correo son los mismos que sin ella.
import tempfile as _tempfile_h
from unittest.mock import patch as _patch_h

from modulos.semestre import configuracion as _configuracion_h

_horario_h = {"envio": {"dia": "viernes", "hora": "12:00"}, "cierre": {"dia": "lunes", "hora": "10:15"}}
with _tempfile_h.TemporaryDirectory() as _tmp_h, _patch_h("modulos.semestre.raiz", return_value=Path(_tmp_h)):
    _leidos_h = []
    for _extra_h in ({}, {"horario": _horario_h}, {"horario": None}, {"horario": "cualquier cosa"}):
        (Path(_tmp_h) / "configuracion.json").write_text(
            json.dumps({"revision": "auto", "correo_muestra": "puntajes", **_extra_h}, ensure_ascii=False), encoding="utf-8")
        _leidos_h.append((_configuracion_h.modo_revision(), _configuracion_h.correo_muestra(), _configuracion_h.modo_de("")))
check("configuracion.py ignora la clave horario (con, sin, null o rota da lo mismo)",
      len(set(_leidos_h)) == 1 and _leidos_h[0] == ("auto", "puntajes", "auto"), _leidos_h)
_plantilla_conf_h = json.loads((RAIZ / "semestres" / "_template" / "configuracion.json").read_text(encoding="utf-8"))
check("la plantilla parte sin horario por defecto (\"horario\": null)",
      "horario" in _plantilla_conf_h and _plantilla_conf_h["horario"] is None, _plantilla_conf_h)
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-horario.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("\t")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-horario.mjs corre", False, r.stderr[-300:])
else:
    print("  (sin node en el PATH: no se prueba el horario de horario.js)")

titulo("7c3. trabajos programados a más de 30 días: esperan en D1 y el cron los encola")
# Cloud Tasks no acepta más de 30 días; una instancia se confirma con su
# cierre a meses. Sin red: el código del Worker sobre una D1 de mentira.
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-programados.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("\t")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-programados.mjs corre", False, r.stderr[-300:])
else:
    print("  (sin node en el PATH: no se prueba el Worker)")

titulo("7c4. subir --plantilla: reemplaza lo distinto con su etag y no toca semestres")
# Un sitio de mentira en memoria: nada sale del PC.
import hashlib as _hashlib
import tempfile as _tempfile2

from modulos import semestre as _semestre_mod
from modulos.web import subir as _subir

with _tempfile2.TemporaryDirectory() as tmp:
    _raiz_plantilla = Path(tmp) / "_template"
    (_raiz_plantilla / "tests_semanales" / "data").mkdir(parents=True)
    (_raiz_plantilla / "tests_semanales" / "data" / "preguntas.csv").write_text("Instancia,Tipo\n", encoding="utf-8")
    (_raiz_plantilla / "igual.md").write_text("igual", encoding="utf-8")
    (_raiz_plantilla / "nuevo.md").write_text("nuevo", encoding="utf-8")
    _nube = {"tests_semanales/data/preguntas.csv": "etag-viejo",
             "igual.md": _hashlib.md5(b"igual").hexdigest()}
    _pedidos = []
    _cuerpos = {}
    _datos_del_curso_real = _semestre_mod.datos_del_curso

    def _pedir_falso(metodo, ruta, token, cuerpo=None, extra=None, tipo=""):
        _pedidos.append((metodo, ruta, dict(extra or {})))
        _cuerpos[ruta] = cuerpo
        if metodo == "GET" and ruta == "motor/archivos/_template":
            return json.dumps([{"ruta": k, "etag": f'"{v}"'} for k, v in _nube.items()]).encode()
        if metodo == "PUT":
            return b"{}"
        raise AssertionError(f"pedido inesperado: {metodo} {ruta}")

    _pedir_real, _raiz_real = _subir._pedir, _semestre_mod.raiz
    _subir._pedir = _pedir_falso
    _semestre_mod.raiz = lambda sid: _raiz_plantilla if sid == "_template" else _raiz_real(sid)
    import contextlib as _contextlib
    import io as _io2
    try:
        # El avance («_template: 2/3 archivos») no se mezcla con los resultados.
        with _contextlib.redirect_stdout(_io2.StringIO()):
            simulado = _subir.subir_plantilla("token-falso", simular=True)
        check("--simular dice qué reemplazaría y qué agregaría, sin subir nada",
              simulado["reemplazados"] == ["tests_semanales/data/preguntas.csv"] and simulado["nuevos"] == ["nuevo.md"]
              and not [p for p in _pedidos if p[0] == "PUT"], simulado)
        _pedidos.clear()
        with _contextlib.redirect_stdout(_io2.StringIO()):
            _subir.subir_plantilla("token-falso")
        _puts = {p[1]: p[2] for p in _pedidos if p[0] == "PUT"}
        check("reemplaza el distinto con If-Match del etag que leyó",
              _puts.get("motor/archivo/_template/tests_semanales/data/preguntas.csv", {}).get("If-Match") == "etag-viejo",
              _puts)
        check("sube el nuevo solo si no existe (If-None-Match)",
              _puts.get("motor/archivo/_template/nuevo.md", {}).get("If-None-Match") == "*", _puts)
        check("el igual no se sube", "motor/archivo/_template/igual.md" not in _puts, _puts)
        check("no pide nada de otros semestres ni sube reportería",
              all("_template" in p[1] for p in _pedidos) and not any(p[1].startswith("subir/") for p in _pedidos),
              _pedidos)

        # La plantilla del repositorio trae marcas: sube llena o no sube.
        (_raiz_plantilla / "firma.md").write_text("Saludos, «NOMBRE_CURSO» · «FIRMA»", encoding="utf-8")
        _semestre_mod.datos_del_curso = lambda: {"CURSO": "ABC123"}
        _pedidos.clear()
        try:
            with _contextlib.redirect_stdout(_io2.StringIO()):
                _subir.subir_plantilla("token-falso")
            _sin_dato = False
        except ValueError:
            _sin_dato = True
        check("sin NOMBRE_CURSO no sube nada: falla antes del primer PUT",
              _sin_dato and not [p for p in _pedidos if p[0] == "PUT"], _pedidos)
        _semestre_mod.datos_del_curso = lambda: {"CURSO": "ABC123", "NOMBRE_CURSO": "Taller", "FIRMA": "Equipo ABC123"}
        _pedidos.clear()
        _cuerpos.clear()
        with _contextlib.redirect_stdout(_io2.StringIO()):
            _subir.subir_plantilla("token-falso")
        check("con los datos, la firma sube llena",
              _cuerpos.get("motor/archivo/_template/firma.md") == "Saludos, Taller · Equipo ABC123".encode(), _cuerpos)
    finally:
        _subir._pedir, _semestre_mod.raiz = _pedir_real, _raiz_real
        _semestre_mod.datos_del_curso = _datos_del_curso_real

titulo("7c2. Ajustes de nota (Resultados › Alumnos): las notas cambiadas a mano, con la anterior y cuánto cambió")
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-ajustes.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("	")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-ajustes.mjs corre", False, r.stderr[-300:])
    # El formato del Detalle que lee la página es el que escribe ajustar.py.
    _fuente_ajustar = (RAIZ / "modulos" / "datos" / "ajustar.py").read_text(encoding="utf-8")
    check("ajustar.py sigue escribiendo «motivo (antes: …; por …)», que lee ajustes.js",
          'Detalle=f"{motivo} (antes: {nota_antes or \'sin nota\'}; por {por}"' in _fuente_ajustar
          and '"; avisado por correo"' in _fuente_ajustar)
else:
    print("  (sin node en el PATH: no se prueba ajustes.js)")

titulo("7c3. Tareas › Puntajes: el puntaje de cada alumno, en orden alfabético, y su CSV")
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-puntajes.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("	")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-puntajes.mjs corre", False, r.stderr[-300:])
else:
    print("  (sin node en el PATH: no se prueba puntajes.js)")

titulo("7d. la sábana se vuelve a armar sola cuando cambió algo de lo que lee")
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-sabana.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("	")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-sabana.mjs corre", False, r.stderr[-300:])
    # Cada columna que arma modulos/sabana.py dice qué trae al pasar el mouse.
    from modulos import sabana as _sabana
    r = subprocess.run(["node", "--input-type=module", "-e",
                        "const m = await import(process.argv[1]); console.log(JSON.stringify(m.DESCRIPCION))",
                        (RAIZ / "web" / "public" / "sabana.js").resolve().as_uri()],
                       capture_output=True, text=True, encoding="utf-8")
    descripciones = json.loads(r.stdout) if r.returncode == 0 else {}
    sin_descripcion = [c for c in _sabana.COLUMNAS if not (descripciones.get(c) or "").strip()]
    check(f"las {len(_sabana.COLUMNAS)} columnas de la sábana tienen su descripción", r.returncode == 0 and not sin_descripcion,
          sin_descripcion or r.stderr[-300:])
    sobran = sorted(set(descripciones) - set(_sabana.COLUMNAS))
    check("y no se describen columnas que la sábana no tiene", not sobran, sobran)

titulo("7d1. confirmar antes de algo real: un diálogo en la página, no el confirm del navegador")
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-confirmar.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("\t")
        if nombre:
            check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-confirmar.mjs corre", False, r.stderr[-300:])

titulo("7d2. probar criterio: costo estimado, versiones por semana y comparación")
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-criterio.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("	")
        if nombre:
            check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-criterio.mjs corre", False, r.stderr[-300:])

titulo("7d3. versiones anteriores de un prompt: cuáles hay, dónde se usó cada una y qué cambia")
# La huella la calcula el Python de verdad: si cambia cómo se normaliza el
# texto, la página dejaría de reconocer cuál es la versión vigente.
if shutil.which("node"):
    from modulos.ia import versiones as _versiones
    texto_prueba = "  Criterio de la semana\r\nNOTA FINAL: 1 a 7, ñandú\r\n\r\n"
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-historial.mjs"),
                        texto_prueba, _versiones.huella(texto_prueba)],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("	")
        if nombre:
            check(nombre, estado == "OK", linea)
    # Si el script se cae a mitad de camino ya imprimió algunos OK: sin "todo OK" al final, falla.
    if r.returncode or "todo OK" not in r.stdout:
        check("probar-historial.mjs termina sin errores", False, r.stderr[-300:] or r.stdout[-300:])

titulo("7d4. traer precios: fuentes, búsqueda por nombre y filas que no se pisan")
# Sin red: las fuentes son copias recortadas dentro del script.
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-precios.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("\t")
        if nombre:
            check(nombre, estado == "OK", linea)
    if r.returncode or "todo OK" not in r.stdout:
        check("probar-precios.mjs termina sin errores", False, r.stderr[-300:] or r.stdout[-300:])

titulo("7d5. rúbricas: la página calcula lo mismo que rubrica.py y probar_rubrica.py")
# rubrica.js repite preguntas_de, las huellas y lo que acepta rubrica.py, y el
# resumen de probar_rubrica.py. Con los mismos datos tienen que dar lo mismo:
# si no, la página marcaría desactualizada una rúbrica al día, o al revés.
# Preguntas y nombres inventados.
_rubricas_js = (RAIZ / "web" / "public" / "rubricas.js").read_text(encoding="utf-8")
_editables = re.findall(r"^  /(\^.*\$)/,$", re.search(r"const EDITABLES = \[(.*?)\n\];", ts, re.S).group(1), re.M)
_editable = lambda ruta: any(re.search(p.replace("\\/", "/"), ruta) for p in _editables)  # noqa: E731
check("la página puede guardar las rúbricas de una instancia y nada más de esa carpeta",
      _editable("tests_semanales/rubricas/3.json") and _editable("tests_semanales/rubricas/120.json")
      and not any(_editable(r) for r in ("tests_semanales/rubricas/0.json", "tests_semanales/rubricas/3.json.tmp",
                                         "tests_semanales/rubricas/x/3.json",
                                         "tests_semanales/data/probar_rubrica_3_20261130-101500.csv")),
      _editables)
check("y los criterios del semestre (el editor de criterios), solo ese archivo",
      _editable("tests_semanales/criterios.json")
      and not any(_editable(r) for r in ("tests_semanales/criterios.json.tmp", "tests_semanales/x/criterios.json",
                                         "criterios.json")),
      _editables)
check("Corrección y Rúbricas están en Configuración › Tests, después de Preguntas",
      re.search(r'\["preguntas", "Preguntas", vistaPreguntas\],\n\s+\["correccion", "Corrección", vistaCorreccion\],'
                r'\n\s+\["rubricas", "Rúbricas"', datos_js) is not None)
check("las pestañas de Configuración siguen la corrección del semestre, y Notas y correo ya no la elige",
      "seccionesConfiguracion(SECCIONES, activosVista())" in datos_js
      and 'pestanaVisible(activosVista(), "datos", sub)' in datos_js
      and "correccion = semestre ? (await cargarConfiguracion(semestre)" in datos_js
      and "const nuevo = { ...base, correccion: valor };" in datos_js and "cambiaCorreccion" not in datos_js)
check("Generar y Probar piden los trabajos reales (prueba: false), nunca otro flujo",
      'pedirTrabajo(semestre, flujo, { ...argumentoInstancia(), ...argumentos, prueba: false })' in _rubricas_js
      and set(re.findall(r'correr\("([a-z_.]+)"', _rubricas_js)) == {"tests.rubrica", "tests.probar_rubrica"})
_copiar = (RAIZ / "web" / "scripts" / "copiar-py.mjs").read_text(encoding="utf-8")
check("npm run preparar copia los criterios base a public/py/criterios.json, donde los lee la página",
      '"rubrica_base", "criterios.json"), "criterios.json"]' in _copiar
      and 'CRITERIOS_BASE = "/py/criterios.json"' in (RAIZ / "web" / "public" / "rubrica.js").read_text(encoding="utf-8"))
if shutil.which("node"):
    import copy as _copy
    import csv as _csv
    import io as _io
    import tempfile as _tempfile
    from unittest.mock import patch as _patch

    from modulos.tests import preguntas as _preguntas_csv
    from modulos.tests import probar_rubrica as _probar
    from modulos.tests import rubrica as _rubrica

    _CAB = ("Instancia,Tipo,Numero,Estado,Envio,Cierre,Revision,Tema,Fecha de Entrega,"
            "Control P1,Control P2,Control P3,Control Pauta P1,Control Pauta P2,Control Pauta P3,"
            "Tratamiento P1,Tratamiento P2,Tratamiento P3,Tratamiento Pauta P1,Tratamiento Pauta P2,Tratamiento Pauta P3")

    def _fila_preguntas(i, control=(), pautas=(), trat=(), pautas_trat=()):
        celdas = lambda xs: ['"' + x.replace('"', '""') + '"' if x else "" for x in (list(xs) + ["", "", ""])[:3]]  # noqa: E731
        return ",".join([str(i), "Test", str(i), "confirmada", "", "", "", "Tema", "",
                         *celdas(control), *celdas(pautas), *celdas(trat), *celdas(pautas_trat)])

    _nuevo = "\r\n".join([_CAB,
        # 1: sin tratamiento, dos preguntas: comparten P1 y P2.
        _fila_preguntas(1, ["¿Qué es el costo de oportunidad?", "Da un ejemplo de costo hundido."],
                        ["Lo que se deja por la mejor alternativa.", "Un gasto que no se recupera."]),
        # 2: P1 distinta en cada grupo; P2 solo en control.
        _fila_preguntas(2, ["¿Qué mueve la curva de demanda?", "¿Qué es un bien normal?"], ["Ingreso y gustos.", ""],
                        ["¿Qué mueve la demanda a lo largo de la curva?"], ["Solo el precio."]),
        # 3: los dos grupos con lo mismo.
        _fila_preguntas(3, ["¿Qué es la elasticidad?"], ["Sensibilidad al precio."],
                        ["¿Qué es la elasticidad?"], ["Sensibilidad al precio."]),
        # 4: tratamiento sin preguntas pero con una pauta: preguntas_de usa control (preguntas.js no).
        _fila_preguntas(4, ["¿Qué es un monopolio?"], ["Un solo oferente."], [], ["Pauta suelta de tratamiento."]),
        # 5: la misma pregunta con otra pauta: van separadas.
        _fila_preguntas(5, ["¿Qué es el excedente?"], ["Pauta A."], ["¿Qué es el excedente?"], ["Pauta B."]),
        # 6: bordes en blanco y un salto de línea dentro de la celda.
        _fila_preguntas(6, ["  Primera línea\r\nsegunda línea, con coma  "], ["  Pauta con \"comillas\" "]),
        # 7: sin preguntas.
        _fila_preguntas(7),
        # 1 repetida: vale la primera.
        _fila_preguntas(1, ["Otra pregunta que no se usa."]),
    ]) + "\r\n"
    # Formato antiguo: columna Semana, punto y coma y BOM, como lo deja Excel.
    _legado = "﻿" + "\n".join([
        "Semana;Tema;Fecha de Entrega;Control P1;Control Pauta P1;Control P2;Control Pauta P2;"
        "Tratamiento P1;Tratamiento Pauta P1;Tratamiento P2;Tratamiento Pauta P2",
        '4;Costos;;"¿Qué es un costo fijo?";"No varía con la producción.";;;;;;',
        '5;Mercado;;"¿Qué es el equilibrio?";"Oferta igual a demanda.";"¿Y un shock?";;"¿Qué es el equilibrio?";'
        '"Oferta igual a demanda.";"¿Y un choque de oferta?";',
    ]) + "\n"

    def _preguntas_de(texto, ids, grupos=None):
        salida = []
        with _tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "preguntas.csv"
            ruta.write_bytes(texto.encode("utf-8"))
            original = _preguntas_csv.leer_archivo
            with _patch.object(_rubrica.preguntas, "leer_archivo", lambda r=None: original(ruta, grupos)):
                for i in ids:
                    try:
                        sale = _rubrica.preguntas_de(i)
                    except _rubrica.RubricaError:
                        sale = {} if i in original(ruta).filas else None
                    salida.append({"instancia": i, "sale": sale})
        return salida

    # Con la lista de grupos (cuatro): G2 con su versión igual a la del primero, G3 distinta en P1,
    # G4 sin versión propia, y una instancia con preguntas solo de G3.
    from modulos.semestre import configuracion as _conf_grupos
    _cuatro = _conf_grupos.grupos_de({"grupos": ["Azul", "Rojo", "Verde", "Gris"]})
    _con_grupos = "\r\n".join([
        "Instancia,Tipo,Numero,Estado,Tema,G1 P1,G1 P2,G1 Pauta P1,G1 Pauta P2,G2 P1,G2 P2,G2 Pauta P1,G2 Pauta P2,"
        "G3 P1,G3 P2,G3 Pauta P1,G3 Pauta P2",
        '1,Test,1,confirmada,Tema,"¿Común?","¿Segunda?","Pauta común",,"¿Común?","¿Segunda?","Pauta común",,'
        '"¿Verde?","¿Segunda?","Pauta verde",',
        '2,Test,2,confirmada,Tema,"¿Sola?",,,,,,,,,,,',
        '3,Test,3,confirmada,Tema,,,,,,,,,"¿Solo G3?",,,',
    ]) + "\r\n"
    _pregs = [{"nombre": "preguntas.csv nuevo", "texto": _nuevo, "instancias": _preguntas_de(_nuevo, range(1, 9))},
              {"nombre": "preguntas.csv antiguo", "texto": _legado, "instancias": _preguntas_de(_legado, [4, 5, 6])},
              {"nombre": "preguntas.csv con cuatro grupos", "texto": _con_grupos, "grupos": [vars(g) for g in _cuatro],
               "instancias": _preguntas_de(_con_grupos, [1, 2, 3], _cuatro)}]
    check("con cuatro grupos: P1 distinta para G3, P2 de todos; los que no tienen versión reciben la del primero",
          {k: v["grupos"] for k, v in _pregs[2]["instancias"][0]["sale"].items()}
          == {"G1 P1": ["G1", "G2", "G4"], "G3 P1": ["G3"], "P2": ["G1", "G2", "G3", "G4"]}
          and list(_pregs[2]["instancias"][1]["sale"]) == ["P1"]
          and list(_pregs[2]["instancias"][2]["sale"]) == ["G3 P1"], _pregs[2])
    check("los casos de preguntas_de son los esperados (P1 y P2; Control y Tratamiento aparte; repetida y sin preguntas)",
          [list((x["sale"] or {}).keys()) if x["sale"] is not None else None for x in _pregs[0]["instancias"]]
          == [["P1", "P2"], ["Control P1", "Tratamiento P1", "Control P2"], ["P1"], ["P1"],
              ["Control P1", "Tratamiento P1"], ["P1"], [], None]
          and _pregs[0]["instancias"][5]["sale"]["P1"]["pregunta"] == "Primera línea\r\nsegunda línea, con coma"
          and list(_pregs[1]["instancias"][1]["sale"]) == ["P1", "Control P2", "Tratamiento P2"],
          _pregs)

    _base_crudo = json.loads(_rubrica.BASE.joinpath("criterios.json").read_text(encoding="utf-8"))
    _base = _rubrica.leer_criterios(_rubrica.BASE / "criterios.json")
    _items = [x["sale"][k] for p in _pregs for x in p["instancias"] if x["sale"] for k in x["sale"]]
    _items.append({"grupos": ["Control"], "pregunta": "  Con bordes y\r\nfin de Windows  ", "pauta": ""})
    # Criterios raros: sin extension, uno sin guía ni condición, comillas, barras, saltos, control y emoji.
    _raro = {"criterios": [
        {"id": "uno", "nombre": "Uno", "descripcion": "Dice \"algo\" con \\ barra,\ttab y\nsalto. ñandú 🦆",
         "niveles": {"5": "cinco 🦆", "1": "uno \u0001", "3": "tres", "2": "dos", "4": "cuatro"}, "en_nota": True},
        {"id": "dos", "descripcion": "Otra descripción larga.", "guia": ["a", "b"], "condicion": "Si pide un caso.",
         "niveles": {"1": "x", "2": "y", "3": "z", "4": "w", "5": "v"}, "puntajes": {"1": 0}}]}
    _raro_leido = {**_copy.deepcopy(_raro), "extension": "parrafo"}
    _valor_json = {"b": [1, None, True, "ñ \"\\\n"], "a": {"z": "🦆", "y": {}, "x": []}, "B": False}
    _decimales = [0.25, -0.25, 0.75, 1.25, -1.25, 0.35, 0.15, 2.45, -0.04, 0.0, 0.05, 1 / 3, 0.1 + 0.2, -0.55, 3.0]

    def _csv_prueba(deltas):
        buf = _io.StringIO()
        w = _csv.DictWriter(buf, fieldnames=_probar.COLUMNAS, lineterminator="\r\n")
        w.writeheader()
        for k, d in enumerate(deltas):
            w.writerow({"Correo": f"alumno{k}@correo.test", "Nombre": f"Alumno {k}", "Grupo": "control", "Test": "3",
                        "NotaAntes": 5.0, "NotaRubrica": "5,0", "Delta": d, "Niveles": "P1 3/4/2/2",
                        "Racionales": "[]", "Respuesta": "Una respuesta, con coma\ny salto."})
        filas = [x for x in deltas]
        validos = [x for x in filas if x is not None]
        medio = sum(validos) / len(validos)
        texto = (f"{len(filas)} probadas · Δ medio {medio:+.1f} · {sum(abs(x) <= 0.5 for x in validos)} a ±0,5 "
                 "de la nota anterior").replace(".", ",")
        return "﻿" + buf.getvalue(), texto

    _resumenes = []
    for nombre, deltas in [("empate en 0,25", [0.1, 0.4]), ("negativo con vacía", [-0.3, None, -1.2, 0.5]),
                           ("muchas", [0.1, 0.2, 0.3, -0.6, 0.0, 1.5, -0.1])]:
        csv_texto, texto = _csv_prueba(deltas)
        _resumenes.append({"nombre": nombre, "csv": csv_texto, "texto": texto})

    _salida_modelo = {"referentes": {"nucleo": "El costo de oportunidad es la mejor alternativa perdida.",
                                     "elementos_requeridos": ["alternativa", "la mejor"],
                                     "respuesta_canonica": "Es el valor de la mejor alternativa a la que se renuncia.",
                                     "respuesta_modal_ia": "Define, enumera tres ejemplos genéricos y concluye."},
                      "criterios": [{"id": c["id"], "niveles": {str(n): f"Descripción concreta del nivel {n} de {c['id']}."
                                                                for n in range(1, 6)}} for c in _base["criterios"]]}
    _valida, _problemas = _rubrica.validar_salida(_salida_modelo, _base)
    check("la rúbrica de ejemplo es válida para rubrica.py", _valida is not None, _problemas)

    def _variante(cambiar):
        v = _copy.deepcopy(_valida)
        cambiar(v)
        return v

    def _no_aplica(cid, motivo):
        def f(v):
            v["criterios"] = [{"id": cid, "aplica": False, "motivo": motivo} if c["id"] == cid else c
                              for c in v["criterios"]]
        return f

    _condicional = next(c["id"] for c in _base["criterios"] if _rubrica.condicional(c))
    _siempre = next(c["id"] for c in _base["criterios"] if not _rubrica.condicional(c))
    _variantes = [
        ("la del modelo", lambda v: None),
        ("un criterio con condición que no aplica, con motivo", _no_aplica(_condicional, "Solo pide definir el concepto.")),
        ("uno con condición que no aplica, sin motivo", _no_aplica(_condicional, "corto")),
        ("uno sin condición que no aplica", _no_aplica(_siempre, "Solo pide definir el concepto.")),
        ("el núcleo muy corto", lambda v: v["referentes"].update(nucleo="corto")),
        ("sin elementos requeridos", lambda v: v["referentes"].update(elementos_requeridos=["  "])),
        ("la respuesta esperada muy corta", lambda v: v["referentes"].update(respuesta_canonica="Muy corta.")),
        ("la respuesta típica de IA muy corta", lambda v: v["referentes"].update(respuesta_modal_ia="Corta.")),
        ("un nivel muy corto", lambda v: v["criterios"][0]["niveles"].update({"3": "corto"})),
        ("un nivel justo en el mínimo", lambda v: v["criterios"][0]["niveles"].update({"3": "x" * 15})),
    ]
    _validar = []
    for nombre, cambiar in _variantes:
        v = _variante(cambiar)
        _validar.append({"nombre": nombre, "rubrica": v, "valida": _rubrica.validar_salida(v, _base)[0] is not None})
    check("las variantes cubren lo que se acepta y lo que no",
          [x["valida"] for x in _validar] == [True, True, False, False, False, False, False, False, False, True],
          [x["valida"] for x in _validar])

    _esperado = {
        "preguntas": _pregs,
        "criterios_base": _base_crudo,
        "huellas": [{"item": it, "huellas": _rubrica.huellas(it, _base)} for it in _items],
        "huella_criterios": [{"nombre": "base", "criterios": _base_crudo, "huella": _rubrica.huella_criterios(_base)},
                             {"nombre": "sin extension, con comillas, saltos y emoji", "criterios": _raro,
                              "huella": _rubrica.huella_criterios(_raro_leido)}],
        "json": {"valor": _valor_json, "texto": json.dumps(_valor_json, ensure_ascii=False, sort_keys=True)},
        "decimales": [{"x": x, "texto": f"{x:+.1f}".replace(".", ",")} for x in _decimales],
        "resumenes": _resumenes,
        "validar": _validar,
        "valida": {"referentes": _valida["referentes"], "criterios": _valida["criterios"]},
    }
    with _tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "esperado.json").write_text(json.dumps(_esperado, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-rubricas.mjs"), str(Path(tmp) / "esperado.json"),
                            str(Path(tmp) / "salida.json")], capture_output=True, text=True, encoding="utf-8")
        _desde_js = json.loads((Path(tmp) / "salida.json").read_text(encoding="utf-8")) \
            if (Path(tmp) / "salida.json").exists() else None
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("\t")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-rubricas.mjs corre", False, r.stderr[-600:])
    elif r.returncode and r.stderr.strip():
        check("probar-rubricas.mjs termina sin errores", False, r.stderr[-600:])
    # Lo que la página guarda al editar lo tiene que leer el Python como lo dejó rubrica.py.
    if _desde_js:
        _ed = _desde_js["editada"]
        _norm, _probs = _rubrica.validar_salida(_ed, _base)
        check("una rúbrica editada en la página la acepta rubrica.py tal cual, con el criterio que no aplica",
              _norm is not None and _norm["criterios"] == _ed["criterios"]
              and any(c.get("aplica") is False for c in _ed["criterios"]), _probs)
        _msg = _probar.mensaje(_base, _ed, "Una respuesta inventada.")
        check("probar_rubrica corrige con ella sin pedir el criterio que no aplica",
              [c["id"] for c in _rubrica.aplicables(_ed)] == [c["id"] for c in _base["criterios"] if c["id"] != _condicional]
              and f'id="{_condicional}"' not in _msg and f'id="{_siempre}"' in _msg)
        _hoy = _rubrica.huellas({"pregunta": _ed["pregunta"], "pauta": _ed["pauta"]}, _base)
        check("y rubrica.py la ve al día: no la regenera sola (editada)",
              _ed["estado"] == "editada" and _rubrica.desactualizada(_ed, {"pregunta": _ed["pregunta"], "pauta": _ed["pauta"]},
                                                                     _base) == [] and _ed["huellas"] == _hoy)
        # Escrita a mano en la página: la corrección la usa como si la hubiera aprobado.
        _am = _desde_js.get("aMano") or {}
        _item_am = {"pregunta": _am.get("pregunta", ""), "pauta": _am.get("pauta", "")}
        check("una rúbrica escrita a mano la acepta rubrica.py, al día y como aprobada",
              _rubrica.validar_salida(_am, _base)[0] is not None and _am.get("estado") in ("aprobada", "editada")
              and _rubrica.desactualizada(_am, _item_am, _base) == [], _rubrica.validar_salida(_am, _base)[1])
else:
    print("  (sin node en el PATH: no se prueba rubrica.js)")

titulo("7e. editar un prompt avisa antes de guardar algo que haría fallar un envío")
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-prompts.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("	")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-prompts.mjs corre", False, r.stderr[-300:])

titulo("7f. el gasto en la API, en qué va el curso y la barra de avance")
# La línea de consumo y las de avance las escribe el Python de verdad: si cambia
# su forma sin cambiar el lector de la página, el costo o la barra dejan de verse
# sin que nadie lo note.
if shutil.which("node"):
    import contextlib
    import io
    from modulos import ia as _ia
    from modulos.progreso import avanzar
    linea = _ia.linea_consumo("gpt-prueba", 2, 4900, 1250)
    # La de hoy: con caché y con el US$ del momento.
    # (1368 x 0,75 + 6144 x 0,075 + 1830 x 4,5) / 1e6 = 0,0097218
    linea_cache = _ia.linea_consumo("gpt-prueba", 3, 7512, 1830, {"gpt-prueba": [0.75, 4.5, 0.075]}, 6144)
    check("la línea con caché dice cuántos tokens salieron de ella y el US$ del momento",
          "(6144 en caché)" in linea_cache and linea_cache.endswith(", US$ 0,009722."), linea_cache)
    avance = io.StringIO()
    with contextlib.redirect_stdout(avance):
        for _ in avanzar(["a", "b", "c"], "respuestas"):
            print("✓ una respuesta")
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-consumo.mjs"), linea, avance.getvalue(),
                        linea_cache],
                       capture_output=True, text=True, encoding="utf-8")
    for linea_salida in (r.stdout or "").splitlines():
        estado, _, nombre = linea_salida.partition("\t")
        check(nombre, estado == "OK", linea_salida)
    if r.returncode and not r.stdout:
        check("probar-consumo.mjs corre", False, r.stderr[-300:])

titulo("7g. el costo en el Python: precios, caché y la línea de consumo")
# El motor escribe el US$ de cada trabajo con estos precios; un precio malo no
# puede romper el trabajo, y sin precio la línea no inventa un costo.
from types import SimpleNamespace

from modulos import ia as _ia

check("leer_precios con [entrada, salida]: la caché se cobra como entrada",
      _ia.leer_precios('{"m": [1, 2]}') == {"m": (1.0, 2.0, 1.0)}, _ia.leer_precios('{"m": [1, 2]}'))
check("leer_precios con [entrada, salida, caché]",
      _ia.leer_precios('{"m": [1, 2, 0.1]}') == {"m": (1.0, 2.0, 0.1)}, _ia.leer_precios('{"m": [1, 2, 0.1]}'))
check("leer_precios descarta lo que no entiende y deja lo demás",
      _ia.leer_precios('{"ok": [1, 2], "neg": [1, -2], "uno": [1], "texto": ["1", 2], "bool": [true, 2], '
                       '"cuatro": [1, 2, 3, 4]}') == {"ok": (1.0, 2.0, 1.0)})
check("leer_precios con JSON inválido, vacío o que no es objeto: sin precios",
      _ia.leer_precios("{malo") == {} and _ia.leer_precios(None) == {} and _ia.leer_precios("[1, 2]") == {})
check("costo cobra la caché a su precio y el resto de la entrada al suyo",
      abs(_ia.costo(1_000_000, 1_000_000, 400_000, (1.0, 2.0, 0.1)) - (0.6 + 0.04 + 2.0)) < 1e-12)
check("costo: la caché nunca pasa de la entrada",
      abs(_ia.costo(100, 0, 500, (1.0, 2.0, 0.1)) - 100 * 0.1 / 1e6) < 1e-15)
check("en_cache: sin prompt_tokens_details (Ollama) es 0", _ia.en_cache(SimpleNamespace(prompt_tokens=10)) == 0)
check("en_cache: con un dict", _ia.en_cache(SimpleNamespace(prompt_tokens_details={"cached_tokens": 64})) == 64)
check("en_cache: con un objeto que trae cached_tokens",
      _ia.en_cache(SimpleNamespace(prompt_tokens_details=SimpleNamespace(cached_tokens=128))) == 128)
check("en_cache: None o un valor raro es 0",
      _ia.en_cache(SimpleNamespace(prompt_tokens_details=SimpleNamespace(cached_tokens=None))) == 0
      and _ia.en_cache(SimpleNamespace(prompt_tokens_details={"cached_tokens": True})) == 0)
sin_precio = _ia.linea_consumo("m", 1, 10, 5, {"otro": [1, 2]}, 4)
check("sin precio para el modelo, la línea no trae US$", "US$" not in sin_precio and "(4 en caché)" in sin_precio,
      sin_precio)
sin_cache = _ia.linea_consumo("m", 1, 10, 5, {"m": [1, 2]})
check("sin caché, la línea no la menciona", "caché" not in sin_cache and sin_cache.endswith(", US$ 0,000020."),
      sin_cache)

titulo("7h. las páginas traen una Content-Security-Policy")
# Sin ella, un texto que se cuele en la página (un correo, una respuesta de un
# alumno) podría correr como script. Cloudflare la aplica desde public/_headers.
_cabeceras = RAIZ / "web" / "public" / "_headers"
_csp = ""
if _cabeceras.exists():
    _lineas = _cabeceras.read_text(encoding="utf-8").splitlines()
    _todas = _lineas.index("/*") if "/*" in _lineas else len(_lineas)
    _csp = next((x.split(":", 1)[1].strip() for x in _lineas[_todas + 1:]
                 if x.strip().lower().startswith("content-security-policy:")), "")
check("public/_headers pone la CSP en todas las páginas (/*)", bool(_csp), _cabeceras)
_directivas = {d.split()[0]: d.split()[1:] for d in _csp.split(";") if d.strip()}
check("object-src 'none'", _directivas.get("object-src") == ["'none'"], _directivas.get("object-src"))
check("frame-ancestors 'none': ninguna otra página la puede enmarcar",
      _directivas.get("frame-ancestors") == ["'none'"], _directivas.get("frame-ancestors"))
check("base-uri 'self'", _directivas.get("base-uri") == ["'self'"], _directivas.get("base-uri"))
_scripts = _directivas.get("script-src", ["(falta)"])
check("script-src sin 'unsafe-inline' ni 'unsafe-eval' ni comodines",
      bool(_directivas.get("script-src")) and not {"'unsafe-inline'", "'unsafe-eval'", "*", "https:", "data:"} & set(_scripts),
      _scripts)
# Con un host entero (https://cdn.jsdelivr.net), cualquier paquete de ese CDN
# podría correr en el sitio: cada CDN va con la carpeta de la versión usada.
_externos = [s for d in ("script-src", "connect-src") for s in _directivas.get(d, []) if s.startswith("https://")]
check("script-src y connect-src: cada CDN con su carpeta, no el host entero",
      all(re.fullmatch(r"https://[^/]+/.+/", s) for s in _externos), _externos)
# Y cada script de un CDN que cargan las páginas cabe en esa lista (al subir de
# versión, hay que cambiar también _headers).
_permitidos = [s for s in _scripts if s.startswith("https://")]
for _fuente in sorted((RAIZ / "web" / "public").glob("*.html")) + [RAIZ / "web" / "public" / "datos.js"]:
    for _url in re.findall(r"""src[=:]\s*["'](https://[^"']+)""", _fuente.read_text(encoding="utf-8")):
        check(f"{_fuente.name}: la CSP permite {_url.split('/')[-1]}",
              any(_url.startswith(p) for p in _permitidos), _url)
# Un <script> en línea o un onclick= en el HTML dejaría de correr con esta CSP.
for _html in sorted((RAIZ / "web" / "public").glob("*.html")):
    _texto = _html.read_text(encoding="utf-8")
    check(f"{_html.name}: sin scripts en línea ni atributos on…=",
          not re.search(r"<script(?![^>]*\bsrc=)[^>]*>|\son[a-z]+\s*=", _texto, re.IGNORECASE), _html.name)

titulo("7i. Tests › Revisar: la página y tests.feedback deciden igual")
# revision.js repite las reglas de decisiones.py (qué corrección vale, qué nota
# y qué texto salen), el cuerpo del correo de feedback.py, el aviso de
# ajustar.py y la lectura de configuracion.py. Con los mismos datos, la página
# y el Python tienen que dar lo mismo. Nombres y correos inventados.
if shutil.which("node"):
    import tempfile as _tempfile
    from unittest.mock import patch as _patch

    from modulos import datos as _datos_mod
    from modulos.datos import ajustar as _ajustar
    from modulos.semestre import configuracion as _configuracion
    from modulos.tests import decisiones as _dec
    from modulos.tests import feedback as _fb

    def _fila(t, correo, evento, item="4", flujo="test", **extra):
        return {"Timestamp": t, "Flujo": flujo, "Item": item, "Correo": correo, "Evento": evento, "Detalle": "",
                "Modelo": "", "Nota": "", "EvaluacionIA": "", "Respuesta": "", **extra}

    _html = "<p>Bien</p><p><b>NOTA FINAL:</b> 5,5</p>"
    _log = [
        _fila("2026-11-02T09:00:01-03:00", "ana@correo.test", "respuesta", Respuesta="primera respuesta"),
        _fila("2026-11-02T09:00:02-03:00", "ana@correo.test", "correccion", Modelo="modelo-x", Nota="5,5",
              EvaluacionIA=_html, Detalle="modo=revisar"),
        _fila("2026-11-02T09:00:03-03:00", "ana@correo.test", "respuesta", Respuesta="otra respuesta",
              Detalle="duplicado"),
        _fila("2026-11-02T09:00:04-03:00", "beto@correo.test", "respuesta", Respuesta="r"),
        _fila("2026-11-02T09:00:05-03:00", "beto@correo.test", "correccion", Nota="6,0", Detalle="modo=auto"),
        _fila("2026-11-02T09:00:06-03:00", "beto@correo.test", "evaluacion", Nota="6,0"),
        _fila("2026-11-02T09:00:07-03:00", "caro@correo.test", "respuesta", Respuesta="r"),
        _fila("2026-11-02T09:00:08-03:00", "caro@correo.test", "correccion", Modelo="docente:profe@correo.test",
              Detalle="modo=revisar"),
        _fila("2026-11-02T09:00:09-03:00", "dani@correo.test", "respuesta", Respuesta="r"),
        _fila("2026-11-02T09:00:10-03:00", "dani@correo.test", "correccion", Nota="4,0", Detalle="modo=revisar"),
        _fila("2026-11-02T09:00:11-03:00", "dani@correo.test", "correccion", Nota="4,5", Detalle="modo=revisar"),
        _fila("2026-11-02T09:00:12-03:00", "eli@correo.test", "correccion", Nota="3,0", Detalle="modo=revisar"),
        _fila("2026-11-02T09:00:13-03:00", "eli@correo.test", "descarte", Detalle="otra pregunta; por profe"),
        _fila("2026-11-02T09:00:14-03:00", "fede@correo.test", "evaluacion", Nota="5,0"),
        _fila("2026-11-02T09:00:15-03:00", "gabi@correo.test", "correccion", Nota="6,5", Detalle="modo=revisar"),
        _fila("2026-11-02T09:00:16-03:00", "hugo@correo.test", "correccion", Nota="2,0", Detalle="modo=revisar"),
        _fila("2026-11-02T09:00:17-03:00", "Ivan@Correo.test", "correccion", Modelo="modelo-x", Nota="5,0",
              Detalle="modo=auto"),
        _fila("2026-11-02T09:00:18-03:00", "ana@correo.test", "correccion", item="5", Nota="6,5", Detalle="modo=auto"),
        _fila("2026-11-02T09:00:19-03:00", "ana@correo.test", "evaluacion", item="5", Nota="6,5"),
        _fila("2026-11-02T09:00:20-03:00", "zoe@correo.test", "correccion", flujo="tarea", Detalle="modo=revisar"),
    ]
    _decisiones_json = {
        "caro@correo.test": {"estado": "enviar", "base": "2026-11-02T09:00:08-03:00", "nota_legado": "5,5",
                             "html_legado": "<p>Hecha a mano</p>", "manual": True},
        "dani@correo.test": {"estado": "enviar", "base": "2026-11-02T09:00:10-03:00"},
        "gabi@correo.test": {"estado": "aprobada", "base": "2026-11-02T09:00:15-03:00"},
        "hugo@correo.test": {"estado": "descartada", "base": "2026-11-02T09:00:16-03:00",
                             "retroalimentacion": "respondió otra pregunta"},
    }
    _notas = [{"Correo": c, "Flujo": "test", "Item": i, "Nota": n, "Descartada": d, "Corregido": k}
              for c, i, n, d, k in [
                  ("ana@correo.test", "4", "", "", "2026-11-02"), ("beto@correo.test", "4", "6,0", "", "2026-11-02"),
                  ("caro@correo.test", "4", "", "", "2026-11-02"), ("dani@correo.test", "4", "", "", "2026-11-02"),
                  ("eli@correo.test", "4", "", "2026-11-02", "2026-11-02"),
                  ("gabi@correo.test", "4", "", "", "2026-11-02"), ("hugo@correo.test", "4", "", "", "2026-11-02"),
                  ("ivan@correo.test", "4", "", "", "2026-11-02"), ("ana@correo.test", "5", "6,5", "", "2026-11-02")]]
    _del_item = [f for f in _log if f["Flujo"] == "test" and f["Item"] == "4"]
    _por_correo = _dec.estado_por_correo(4, filas=_del_item)
    with _patch.object(_dec, "leer", return_value={c.lower(): d for c, d in _decisiones_json.items()}), \
         _patch.object(_dec, "estado_por_correo", return_value=_por_correo), \
         _patch.object(_datos_mod.notas, "leer", return_value=[f for f in _notas if f["Item"] == "4"]):
        _sel = _fb.seleccionar(4, "revisar")

    _juntar = [
        ({"EvaluacionIA": _html, "Nota": "5,5"}, None),
        ({"EvaluacionIA": _html, "Nota": "5,5"}, {"nota_legado": "6.0"}),
        ({"EvaluacionIA": _html, "Nota": "5,5"}, {"nota_legado": "5,5"}),
        ({"EvaluacionIA": _html, "Nota": "5,5"}, {"html_legado": "<p>Otro</p><p>NOTA FINAL: 4</p>", "nota_legado": "6,5"}),
        ({"EvaluacionIA": "", "Nota": ""}, {"nota_legado": "6,0", "html_legado": "<p>A mano</p>"}),
        ({"EvaluacionIA": "```html\n<p>NOTA FINAL: 3,0</p>\n```", "Nota": "3,0"}, {"html_legado": "   "}),
        ({"EvaluacionIA": _html, "Nota": "5,5"}, {"nota_legado": 6.5}),
        ({"EvaluacionIA": "<p>NOTA\nFINAL:</strong>\n<span class=\"n\">4.5</span> y NOTA FINAL: 2</p>", "Nota": "4,5"},
         {"nota_legado": "5"}),
    ]
    _plantilla = (RAIZ / "semestres" / "_template" / "tests_semanales" / "prompts" / "correo_correccion.md").read_text(
        encoding="utf-8")
    _cuerpos = [(None, _html, "Ana Pérez"), (_plantilla, "```html\n<p>x $& $1 {NOMBRE}</p>\n```", "Ana Pérez"),
                (_plantilla, _html, ""), ("{NOMBRE}{EVALUACION}{NOMBRE}", "  <p>y</p>  ", "  Luis   Soto "),
                ("<p>Hola {NOMBRE}:</p>{EVALUACION}", "<p>z</p>", "<b>Luis</b>& Soto")]
    _avisos = [(_ajustar.AVISO_POR_DEFECTO, "Ana Pérez", "6,5", ""),
               ("Hola {NOMBRE}, {NOTA} por {MOTIVO} $1 {NOMBRE}", "Luis", "5,0", "la firma"),
               ("{NOMBRE}", "", "4,0", ""),
               ("<p>Hola {NOMBRE}: {NOTA}. {MOTIVO}</p>", "Ana<i> Pérez", "6,0", "x<y & a>b $& <b>sí</b>")]
    check("el aviso de ajuste escribe el nombre y el motivo como texto",
          _ajustar.cuerpo_aviso(*_avisos[-1]) == "<p>Hola Ana&lt;i&gt;: 6,0. x&lt;y &amp; a&gt;b $&amp; &lt;b&gt;sí&lt;/b&gt;</p>",
          _ajustar.cuerpo_aviso(*_avisos[-1]))
    check("la corrección (HTML del modelo) entra tal cual y el nombre, como texto",
          _fb._construir_cuerpo_correccion(*_cuerpos[-1]) == "<p>Hola &lt;b&gt;Luis&lt;/b&gt;&amp;:</p><p>z</p>",
          _fb._construir_cuerpo_correccion(*_cuerpos[-1]))
    _vigentes =[({"base": "t2"}, {"Timestamp": "t2"}), ({"base": "t1"}, {"Timestamp": "t2"}), (None, {"Timestamp": "t2"}),
                 ({}, {"Timestamp": ""}), ({"estado": "enviar"}, {"Timestamp": ""}), ({"base": "t2"}, None)]
    _faltantes = [None, {"estado": "aprobada"}, {"estado": "enviar"}, {"estado": "enviar", "nota_legado": "6,5"},
                  {"estado": "enviar", "nota_legado": "6,5", "html_legado": " "},
                  {"estado": "enviar", "nota_legado": "6.55", "html_legado": "x"},
                  {"estado": "enviar", "nota_legado": 6.5, "html_legado": "x"},
                  {"estado": "enviar", "nota_legado": "6.5", "html_legado": "<p>x</p>"}]
    _textos_conf = [None, "", "{}", '{"revision": "revisar"}', '{"revision": "AUTO "}', '{"revision": "otra"}',
                    "no es json", "[]", '﻿{"revision": "auto", "correo_muestra": "Puntajes"}',
                    '{"correo_muestra": "rara"}', '{"revision": null, "correo_muestra": "nada"}']
    # La columna Revision de cada instancia, con cada configuracion.json de
    # respaldo: configuracion.modo_de y modoInstancia (configuracion.js) dan lo mismo.
    _revisiones = [None, "", "  ", "auto", "revisar", " AUTO ", "Revisar", "sí", "auto revisar"]
    _confs = []
    with _tempfile.TemporaryDirectory() as _tmp_conf:
        _ruta_conf = Path(_tmp_conf) / "configuracion.json"
        import contextlib as _contextlib
        import io as _io
        # Los textos que no se entienden imprimen un aviso: acá no hace falta verlo.
        with _patch("modulos.semestre.raiz", return_value=Path(_tmp_conf)), \
             _contextlib.redirect_stdout(_io.StringIO()):
            for _texto in _textos_conf:
                _ruta_conf.unlink(missing_ok=True)
                if _texto is not None:
                    _ruta_conf.write_text(_texto, encoding="utf-8")
                _confs.append({"texto": _texto, "modo": _configuracion.modo_revision(),
                               "muestra": _configuracion.correo_muestra(),
                               "instancias": [{"revision": _r, "modo": _configuracion.modo_de(_r)}
                                              for _r in _revisiones]})
    check("una instancia que dice su modo manda sobre configuracion.json; vacía, rige el archivo",
          [x["modo"] for x in _confs[0]["instancias"]] == ["auto", "auto", "auto", "auto", "revisar", "auto",
                                                          "revisar", "revisar", "revisar"]
          and [x["modo"] for x in _confs[3]["instancias"]][:4] == ["revisar", "revisar", "revisar", "auto"],
          [[x["modo"] for x in c["instancias"]] for c in _confs[:4]])

    def _sin_originalidad(d):
        # revision.juntar no devuelve la originalidad: la página la muestra aparte.
        return {k: d[k] for k in ("nota", "html", "cambios", "puntajes", "logro", "problemas")}

    _esperado = {
        "juntar": [{"correccion": c, "decision": d, "sale": _sin_originalidad(_dec.juntar(c, d))} for c, d in _juntar],
        "reescribir": [{"html": h, "nota": n, "sale": _dec.reescribir_nota_final(h, n)}
                       for h, n in [(_html, "6,0"), ("<p>sin la línea</p>", "6,0"),
                                    ("NOTA FINAL 4 y NOTA FINAL: 5", "7,0"), ("nota final:\n<b>\n3.5</b>", "4,0")]],
        "cuerpo": [{"plantilla": t, "html": h, "nombre": n, "sale": _fb._construir_cuerpo_correccion(t, h, n)}
                   for t, h, n in _cuerpos],
        "aviso": [{"plantilla": t, "nombre": n, "nota": x, "motivo": m, "sale": _ajustar.cuerpo_aviso(t, n, x, m)}
                  for t, n, x, m in _avisos],
        "aviso_por_defecto": _ajustar.AVISO_POR_DEFECTO,
        "vigente": [{"decision": d, "correccion": c, "sale": _dec.vigente(d, c)} for d, c in _vigentes],
        "faltante": [{"decision": d, "sale": _dec.faltante_manual(d)} for d in _faltantes],
        "configuracion": _confs,
        "log": _log,
        "notas": _notas,
        "decisiones_texto": json.dumps(_decisiones_json),
        "estado_por_correo": {c: {"base": e["correccion"]["Timestamp"], "cerrada": e["cerrada"],
                                  "respuesta": (e.get("respuesta") or {}).get("Timestamp")}
                              for c, e in _por_correo.items()},
        "seleccion": {"enviar": sorted(x["correo"] for x in _sel["enviar"]),
                      "descartar": sorted(x["correo"] for x in _sel["descartar"]),
                      "saltadas": sorted(c for c, _ in _sel["saltadas"])},
    }
    check("el trabajo manda la corrección a mano aprobada, registra el descarte y salta la decisión vieja",
          _esperado["seleccion"] == {"enviar": ["caro@correo.test"], "descartar": ["hugo@correo.test"],
                                     "saltadas": ["dani@correo.test"]} and _sel["esperando"] == 3,
          (_esperado["seleccion"], _sel["esperando"]))
    with _tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "esperado.json").write_text(json.dumps(_esperado, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-revision.mjs"), str(Path(tmp) / "esperado.json")],
                           capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("\t")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-revision.mjs corre", False, r.stderr[-600:])
    elif r.returncode and r.stderr.strip():
        check("probar-revision.mjs termina sin errores", False, r.stderr[-600:])
else:
    print("  (sin node en el PATH: no se prueba revision.js)")

titulo("8. solo entra quien trae un token de Access firmado")
# El Worker no confía en el encabezado de correo: verifica la firma del token.
# Se prueba con claves generadas en el momento, sin red.
if shutil.which("node"):
    r = subprocess.run(["node", str(RAIZ / "web" / "scripts" / "probar-acceso.mjs")],
                       capture_output=True, text=True, encoding="utf-8")
    for linea in (r.stdout or "").splitlines():
        estado, _, nombre = linea.partition("	")
        check(nombre, estado == "OK", linea)
    if r.returncode and not r.stdout:
        check("probar-acceso.mjs corre", False, r.stderr[-300:])
else:
    print("  (sin node en el PATH: no se prueba acceso.ts)")

sys.exit(resultado())
