"""
El chequeo de Tareas con entregas de verdad: lo que antes se arreglaba a mano.

- Un integrante que no calzó con la lista de alumnos, y su correo elegido en
  el chequeo (correos_<T>.csv), que después usa generar.
- Un alumno que aparece en dos entregas: se avisa y recibe una sola pregunta.
- Un .rar subido sin abrir: el chequeo lo abre y su HTML pasa a ser una entrega.

No hay red ni API: el chequeo no llama al modelo, y generar se prueba con el
modelo reemplazado.
"""

import csv
import io
import sys
from contextlib import redirect_stdout
from unittest.mock import patch

sys.path.insert(0, "pruebas")
from comun import check, resultado, semestre_desechable, titulo  # noqa: E402
from entregas_zip import _rar  # noqa: E402

RELLENO = "<p>" + "Se estima el modelo con lm() sobre las ventas por semana. " * 50 + "</p>"


def entrega(autores: str) -> bytes:
    """Una entrega sin tabla de roles: los integrantes salen del encabezado."""
    cuerpo = "".join(f"<p>### Pregunta {n}</p>{RELLENO}<pre><code>modelo_{n} &lt;- lm(y ~ x)</code></pre>"
                     for n in (1, 2, 3, 4))
    return (f'<html><head><title>T9</title></head><body><h4 class="author">{autores}</h4>'
            f"{cuerpo}</body></html>").encode()


with semestre_desechable(base="_template", sid="_tmp_chequeo_correos") as (sid, tmp):
    with (tmp / "alumnos.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Nombre", "Correo", "Grupo"])
        for nombre, correo in (("Ana María Pérez Soto", "ana@x.cl"), ("Bruno Díaz Lagos", "bruno@x.cl"),
                               ("Carla Rojas Mena", "carla@x.cl"), ("Daniel Fuentes Vera", "daniel@x.cl")):
            w.writerow([nombre, correo, ""])
    carpeta = tmp / "tareas" / "data" / "entregas" / "T9"
    carpeta.mkdir(parents=True)
    (carpeta / "T9-Grupo1.html").write_bytes(entrega("Ana María Pérez Soto, Bruno Díaz Lagos, Xiomara Q"))
    # Bruno subió además su propia versión (pasó en T2 de 2026-2).
    (carpeta / "T9-Bruno.html").write_bytes(entrega("Bruno Díaz Lagos"))
    (carpeta / "T9-Grupo3.rar").write_bytes(_rar({"tarea/informe.html": entrega("Carla Rojas Mena, Daniel Fuentes Vera")}))

    from modulos.tareas import asignacion, chequeo, generar, storage

    titulo("1. el chequeo abre los .rar y avisa lo que hay que resolver")
    informe = chequeo.revisar("T9")
    archivos = [g["archivo"] for g in informe["grupos"]]
    check("el .rar se abre y su HTML entra al chequeo",
          informe["desempacados"] == ["T9-Grupo3.html"] and "T9-Grupo3.html" in archivos, (informe["desempacados"], archivos))
    grupo1 = next(g for g in informe["grupos"] if g["archivo"] == "T9-Grupo1.html")
    xiomara = next(i for i in grupo1["integrantes"] if i["nombre"] == "Xiomara Q")
    check("quien no calza con la lista queda sin correo, para elegirlo",
          not grupo1["bloqueo"] and xiomara["correo"] == "" and not xiomara["correo_a_mano"], grupo1)
    check("el que aparece en dos entregas se avisa",
          [(d["correo"], d["archivos"]) for d in informe["duplicados"]]
          == [("bruno@x.cl", ["T9-Bruno.html", "T9-Grupo1.html"])], informe["duplicados"])

    titulo("2. el correo elegido a mano se ve en el chequeo y lo usa generar")
    asignacion.escribir_correos("T9", {("T9-Grupo1.html", "Xiomara Q"): "daniel@x.cl"})
    informe = chequeo.revisar("T9")
    check("un .rar ya abierto no se vuelve a abrir", informe["desempacados"] == [], informe["desempacados"])
    grupo1 = next(g for g in informe["grupos"] if g["archivo"] == "T9-Grupo1.html")
    xiomara = next(i for i in grupo1["integrantes"] if i["nombre"] == "Xiomara Q")
    check("el chequeo muestra el correo elegido a mano",
          xiomara["correo"] == "daniel@x.cl" and xiomara["correo_a_mano"], xiomara)
    # Elegir el correo de alguien que está en otra entrega también se avisa.
    check("un correo elegido a mano que ya estaba en otra entrega se avisa",
          ("daniel@x.cl", ["T9-Grupo1.html", "T9-Grupo3.html"])
          in [(d["correo"], d["archivos"]) for d in informe["duplicados"]], informe["duplicados"])

    def _preguntas(secciones, roles_html, asignacion, **_):
        """El modelo, reemplazado: una pregunta por integrante, en la parte asignada."""
        return {"integrantes": [{"nombre": n, "pregunta_tarea": parte, "pregunta": "¿Qué hace modelo_1?",
                                 "pauta": "Explica lm().", "motivo_sin_pregunta": None}
                                for n, parte in (asignacion or {}).items()]}

    with patch.object(generar, "generar_preguntas", side_effect=_preguntas):
        generar.main("T9", sorted(carpeta.glob("*.html")), interactivo=False)
    filas = storage.leer_csv("T9")
    por_nombre = {}
    for f in filas:
        por_nombre.setdefault(f["alumno_nombre"], []).append(f)
    check("generar usa el correo elegido a mano",
          [f["alumno_correo"] for f in por_nombre.get("Xiomara Q", [])] == ["daniel@x.cl"], por_nombre.get("Xiomara Q"))
    correos = [f["alumno_correo"] for f in filas if f["alumno_correo"]]
    check("nadie queda con dos preguntas", len(correos) == len(set(correos)), sorted(correos))

    titulo("3. tabla de roles con un solo nombre repetido y todo en «-»")
    # Quien entrega solo deja su nombre una vez y columnas de largo 3: R
    # recicla el nombre y la tabla sale con tres filas iguales (T2 de 2026-2).
    # Como la deja kable: el caption va dentro de la tabla. Con el caption en un
    # <p> aparte la tabla no se encontraba y los nombres salían del author.
    fila_roles = "<tr><td>Elena Vidal Araya</td><td>-</td><td>—</td><td></td><td>-</td></tr>"
    tabla = ("<table><caption><strong>Tabla 5:</strong> Roles de los Participantes</caption>"
             "<thead><tr><th>Integrante</th><th>P1</th><th>P2</th><th>P3</th><th>P4</th></tr></thead>"
             f"<tbody>{fila_roles * 3}</tbody></table>")
    sola = entrega("Elena Vidal Araya").replace(b"</body>", tabla.encode() + b"</body>")
    for v in carpeta.iterdir():
        v.unlink()
    (carpeta / "T9-Elena.html").write_bytes(sola)
    with (tmp / "alumnos.csv").open("a", encoding="utf-8", newline="") as f:
        csv.writer(f).writerow(["Elena Vidal Araya", "elena@x.cl", ""])

    informe = chequeo.revisar("T9")
    g = informe["grupos"][0]
    check("los integrantes salen de la tabla", g["origen_integrantes"] == "tabla de roles", g["origen_integrantes"])
    check("el chequeo la ve una sola vez", [i["nombre"] for i in g["integrantes"]] == ["Elena Vidal Araya"], g["integrantes"])
    check("y la trata como entrega sin roles", g["sin_roles"] and len(g["asignacion"]) == 1, g)
    check("no se avisa como duplicada", informe["duplicados"] == [], informe["duplicados"])

    def _tres(secciones, roles_html, asignacion, **_):
        """El modelo como lo vio en T2: una fila por cada fila de la tabla."""
        return {"integrantes": [{"nombre": "Elena Vidal Araya", "pregunta_tarea": f"P{n}",
                                 "pregunta": f"¿Qué hace modelo_{n}?", "pauta": "-", "motivo_sin_pregunta": None}
                                for n in (1, 2, 3)]}

    with patch.object(generar, "generar_preguntas", side_effect=_tres) as modelo:
        generar.main("T9", [carpeta / "T9-Elena.html"], interactivo=False)
    llamada = modelo.call_args_list[0]
    check("generar le pasa una sola pregunta asignada al modelo",
          llamada.args[2] is not None and list(llamada.args[2]) == ["Elena Vidal Araya"], llamada)
    check("y lo llama una sola vez", modelo.call_count == 1, modelo.call_count)
    filas = [f for f in storage.leer_csv("T9") if f["grupo_archivo"] == "T9-Elena.html"]
    check("queda una sola fila suya en feedback", len(filas) == 1, filas)

    # Si el modelo devuelve las tres copias sin pregunta, el rescate la ve una vez.
    storage.escribir_csv("T9", [])

    def _tres_vacias(secciones, roles_html, asignacion, **_):
        if roles_html == "":  # el rescate
            return {"integrantes": [{"nombre": n, "pregunta_tarea": p, "pregunta": "¿Qué hace modelo_2?",
                                     "pauta": "-"} for n, p in asignacion.items()]}
        return {"integrantes": [{"nombre": "Elena Vidal Araya", "pregunta_tarea": None, "pregunta": None,
                                 "pauta": None, "motivo_sin_pregunta": "-"}] * 3}

    salida = io.StringIO()
    with patch.object(generar, "generar_preguntas", side_effect=_tres_vacias) as modelo, redirect_stdout(salida):
        generar.main("T9", [carpeta / "T9-Elena.html"], interactivo=False)
    print(salida.getvalue())
    check("las tres copias sin pregunta se rescatan como una sola",
          modelo.call_count == 2 and "Sin pregunta por roles: Elena Vidal Araya." in salida.getvalue(),
          (modelo.call_count, [ln for ln in salida.getvalue().splitlines() if "Sin pregunta" in ln]))
    filas = [f for f in storage.leer_csv("T9") if f["grupo_archivo"] == "T9-Elena.html"]
    check("y queda una fila, con pregunta", len(filas) == 1 and filas[0]["pregunta"], filas)

    # Sin tabla y con el nombre repetido en el campo author pasa lo mismo.
    (carpeta / "T9-Elena.html").write_bytes(entrega("Elena Vidal Araya, elena  vidal araya"))
    g = chequeo.revisar("T9")["grupos"][0]
    check("un nombre repetido en el author cuenta una vez",
          [i["nombre"] for i in g["integrantes"]] == ["Elena Vidal Araya"], g["integrantes"])

    titulo("5. el correo que ya está en feedback_<T>.csv cuenta en el chequeo")
    # En T2 de 2026-2 uno se emparejó a mano en feedback_T2.csv antes de que
    # existiera correos_T2.csv, y el chequeo lo seguía marcando sin correo.
    (carpeta / "T9-Zoe.html").write_bytes(entrega("Zoe Quiroz"))
    storage.agregar_filas("T9", [{"tarea": "T9", "grupo_archivo": "T9-Zoe.html",
                                  "alumno_nombre": "Zoe  Quiroz", "alumno_correo": "zoe@x.cl"}])
    g = next(g for g in chequeo.revisar("T9")["grupos"] if g["archivo"] == "T9-Zoe.html")
    check("no aparece sin correo", g["integrantes"][0]["correo"] == "zoe@x.cl", g["integrantes"])
    check("y dice de dónde salió, sin hacerlo pasar por elegido en el chequeo",
          g["integrantes"][0]["correo_en_feedback"] and not g["integrantes"][0]["correo_a_mano"], g["integrantes"])

    # El nombre de la fila es el que copió el modelo, o el que escribió quien la
    # emparejó: sin tildes, con un apellido menos o con otro nombre.
    (carpeta / "T9-Oscar.html").write_bytes(entrega("Óscar Muñoz"))
    (carpeta / "T9-Hugo.html").write_bytes(entrega("Hugo Paz Lillo"))
    (carpeta / "T9-Wilma.html").write_bytes(entrega("Carla Rojas Mena, Wilma Nadie"))
    (carpeta / "T9-Dos.html").write_bytes(entrega("Ivo Uno, Jose Dos"))
    storage.agregar_filas("T9", [
        {"tarea": "T9", "grupo_archivo": "T9-Oscar.html", "alumno_nombre": "oscar munoz", "alumno_correo": "oscar@x.cl"},
        {"tarea": "T9", "grupo_archivo": "T9-Hugo.html", "alumno_nombre": "Hugo Paz", "alumno_correo": "Hugo@X.cl"},
        {"tarea": "T9", "grupo_archivo": "T9-Wilma.html", "alumno_nombre": "Carla Rojas Mena", "alumno_correo": "carla@x.cl"},
        {"tarea": "T9", "grupo_archivo": "T9-Wilma.html", "alumno_nombre": "Wilhelmina Otra", "alumno_correo": "wilma@x.cl"},
        {"tarea": "T9", "grupo_archivo": "T9-Dos.html", "alumno_nombre": "Persona A", "alumno_correo": "a@x.cl"},
        {"tarea": "T9", "grupo_archivo": "T9-Dos.html", "alumno_nombre": "Persona B", "alumno_correo": "b@x.cl"},
    ])
    informe = chequeo.revisar("T9")
    por_archivo = {g["archivo"]: {i["nombre"]: i for i in g["integrantes"]} for g in informe["grupos"]}
    oscar = por_archivo["T9-Oscar.html"]["Óscar Muñoz"]
    check("con tildes y mayúsculas distintas en la fila", oscar["correo"] == "oscar@x.cl" and oscar["correo_en_feedback"],
          oscar)
    hugo = por_archivo["T9-Hugo.html"]["Hugo Paz Lillo"]
    check("con un apellido menos en la fila (el criterio de la lista de alumnos)", hugo["correo"] == "hugo@x.cl", hugo)
    wilma, carla = por_archivo["T9-Wilma.html"]["Wilma Nadie"], por_archivo["T9-Wilma.html"]["Carla Rojas Mena"]
    check("el único integrante sin correo toma la única fila de su entrega que nadie usa",
          wilma["correo"] == "wilma@x.cl" and wilma["correo_en_feedback"] and wilma["candidatos"] == [], wilma)
    check("quien calza con la lista y tiene esa misma fila no se marca como sacado de feedback",
          carla["correo"] == "carla@x.cl" and not carla["correo_en_feedback"] and not carla["correo_a_mano"], carla)
    elena = next(g for g in informe["grupos"] if g["archivo"] == "T9-Elena.html")["integrantes"][0]
    check("después de generar, tener su fila no cambia cómo se ve el integrante",
          elena["correo"] == "elena@x.cl" and not elena["correo_en_feedback"] and not elena["correo_a_mano"], elena)
    dos = por_archivo["T9-Dos.html"]
    check("con dos sin correo y dos filas sin dueño no se adivina",
          all(i["correo"] == "" for i in dos.values()), dos)
    impreso = __import__("io").StringIO()
    with __import__("contextlib").redirect_stdout(impreso):
        chequeo.imprimir(informe)
    impreso = impreso.getvalue()
    check("la pantalla del chequeo dice que ya estaba en feedback_T9.csv y no lo pide a mano",
          "Wilma Nadie" in impreso and "wilma@x.cl (ya estaba en feedback_T9.csv)" in impreso
          and not any("Wilma Nadie" in l and "SIN CORREO" in l for l in impreso.splitlines()), impreso[-1500:])
    asignacion.escribir_correos("T9", {("T9-Oscar.html", "Óscar Muñoz"): "otro@x.cl"})
    oscar = next(g for g in chequeo.revisar("T9")["grupos"] if g["archivo"] == "T9-Oscar.html")["integrantes"][0]
    check("lo elegido en el chequeo (correos_<T>.csv) le gana a feedback_<T>.csv",
          oscar["correo"] == "otro@x.cl" and oscar["correo_a_mano"] and not oscar["correo_en_feedback"], oscar)

    titulo("4. agregar_filas no duplica dentro del mismo lote")
    fila = {"tarea": "T8", "grupo_archivo": "a.html", "alumno_nombre": "Elena Vidal Araya"}
    storage.agregar_filas("T8", [dict(fila), dict(fila), dict(fila)])
    check("entra una sola vez", len(storage.leer_csv("T8")) == 1, storage.leer_csv("T8"))

    titulo("6. el mismo archivo dos veces se genera una sola vez")
    # Pasó en la prueba del 19/11/2026: "Tarea1 (1).html" junto al original, y
    # la misma entrega subida por dos integrantes. Cada copia pagaba su llamada.
    carpeta6 = tmp / "tareas" / "data" / "entregas" / "T6"
    carpeta6.mkdir(parents=True)
    contenido = entrega("Carla Rojas Mena, Daniel Fuentes Vera")
    (carpeta6 / "Grupo4 (1).html").write_bytes(contenido)
    (carpeta6 / "Grupo4.html").write_bytes(contenido)
    (carpeta6 / "Rojas_Mena.html").write_bytes(contenido)
    (carpeta6 / "Rojas_Mena.Rmd").write_text("# Pregunta 1\nmodelo_1 <- lm(y ~ x)\n", encoding="utf-8")
    (carpeta6 / "Otro.html").write_bytes(entrega("Ana María Pérez Soto"))
    informe = chequeo.revisar("T6")
    check("el chequeo dice cuáles son copias y con cuál se queda (la que trae .Rmd)",
          sorted((i["archivo"], i["igual_a"]) for i in informe["identicos"])
          == [("Grupo4 (1).html", "Rojas_Mena.html"), ("Grupo4.html", "Rojas_Mena.html")], informe["identicos"])
    check("los integrantes de las copias no se avisan como si estuvieran en dos entregas",
          informe["duplicados"] == [], informe["duplicados"])
    texto_chequeo = __import__("io").StringIO()
    with __import__("contextlib").redirect_stdout(texto_chequeo):
        chequeo.imprimir(informe)
    check("y lo imprime", "mismo contenido que Rojas_Mena.html" in texto_chequeo.getvalue(), texto_chequeo.getvalue()[-600:])
    with patch.object(generar, "generar_preguntas", side_effect=_preguntas) as modelo:
        generar.main("T6", sorted(carpeta6.glob("*.html")), interactivo=False)
    check("generar llama al modelo una vez por contenido distinto", modelo.call_count == 2, modelo.call_count)
    check("las filas quedan con el archivo que se conservó",
          {f["grupo_archivo"] for f in storage.leer_csv("T6")} == {"Rojas_Mena.html", "Otro.html"},
          {f["grupo_archivo"] for f in storage.leer_csv("T6")})

    titulo("7. nombre y dos apellidos en la tabla, nombre y uno en la lista")
    from modulos.tareas.alumnos import buscar_correo
    lista = [{"nombre": "Ana Rojo", "correo": "ana@x.cl"}, {"nombre": "Leo Soto", "correo": "leo@x.cl"},
             {"nombre": "Ana Rojas", "correo": "anar@x.cl"}, {"nombre": "Rojo Soto", "correo": "rs@x.cl"}]
    check("el caso del informe: «Ana Rojo Soto» es Ana Rojo",
          buscar_correo("Ana Rojo Soto", lista)[0] == "ana@x.cl", buscar_correo("Ana Rojo Soto", lista))
    check("con tildes y mayúsculas distintas también",
          buscar_correo("ANA ROJO SOTÓ", lista)[0] == "ana@x.cl", buscar_correo("ANA ROJO SOTÓ", lista))
    check("un apellido igual con otro nombre no calza («Rojo Soto» no es «Ana Rojo Soto»)",
          buscar_correo("Luis Rojo Soto", lista)[0] is None, buscar_correo("Luis Rojo Soto", lista))
    check("si dos de la lista caben en el nombre de la tabla, no se elige",
          buscar_correo("Ana Rojo Soto", lista + [{"nombre": "Ana Soto", "correo": "anas@x.cl"}])[0] is None)
    check("un casi homónimo («Ana Rojas Vera») no toma a Ana Rojo",
          buscar_correo("Ana Rojas Vera", [lista[0], lista[1]])[0] is None,
          buscar_correo("Ana Rojas Vera", [lista[0], lista[1]]))
    check("lo de antes sigue: la tabla con menos apellidos que la lista",
          buscar_correo("Daniel Fuentes", [{"nombre": "Daniel Fuentes Vera", "correo": "daniel@x.cl"},
                                           {"nombre": "Dana Fuentes", "correo": "dana@x.cl"}])[0] == "daniel@x.cl")
    check("el nombre suelto sigue sin calzar solo", buscar_correo("Rojo", lista)[0] is None)

    titulo("8. un correo repetido en alumnos.csv cuenta una vez")
    # La misma alumna dos veces (pegada dos veces, con mayúsculas y un espacio
    # de más en la segunda). Antes, «Nina Rojas» calzaba con «dos» alumnas y
    # quedaba sin correo, y el chequeo la contaba dos veces en el roster.
    from modulos.tareas import alumnos as alumnos_tareas
    with (tmp / "alumnos.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Nombre", "Correo", "Grupo"])
        w.writerow(["Nina Antonia Paz Rojas", "nina@x.cl", ""])
        w.writerow(["Pedro Ulloa Vera", "pedro@x.cl", ""])
        w.writerow(["Nina Antonia Paz Rojas", " NINA@x.cl", ""])
        w.writerow(["Sin Correo Nadie", "", ""])
    lista = alumnos_tareas.cargar_alumnos()
    check("cargar_alumnos la deja una vez",
          [a["nombre"] for a in lista] == ["Nina Antonia Paz Rojas", "Pedro Ulloa Vera"], lista)
    check("y su nombre incompleto de la tabla de roles calza con ella",
          (buscar_correo("Nina Rojas", lista)[0] or "").strip().lower() == "nina@x.cl", buscar_correo("Nina Rojas", lista))
    check("los candidatos no la repiten",
          len({c["correo"].strip().lower() for c, _ in buscar_correo("Nina", lista)[1]})
          == len(buscar_correo("Nina", lista)[1]), buscar_correo("Nina", lista)[1])
    for v in carpeta.iterdir():
        v.unlink()
    (carpeta / "T9-Pedro.html").write_bytes(entrega("Pedro Ulloa Vera"))
    storage.escribir_csv("T9", [])
    informe = chequeo.revisar("T9")
    check("el chequeo cuenta a la alumna una vez en el roster (y a quien no tiene correo)",
          informe["total_roster"] == 3 and informe["sin_entrega"] == ["Nina Antonia Paz Rojas", "Sin Correo Nadie"],
          (informe["total_roster"], informe["sin_entrega"]))
    check("y avisa el correo repetido", informe["repetidos_en_lista"] == ["nina@x.cl"], informe["repetidos_en_lista"])
    impreso = io.StringIO()
    with redirect_stdout(impreso):
        chequeo.imprimir(informe)
    check("también en la pantalla", "nina@x.cl está repetido en la lista de alumnos: cuenta una vez, con la última fila."
          in impreso.getvalue(), impreso.getvalue()[:400])
    salida = io.StringIO()
    with patch.object(generar, "generar_preguntas", side_effect=_preguntas), redirect_stdout(salida):
        generar.main("T9", [carpeta / "T9-Pedro.html"], interactivo=False)
    check("generar también lo avisa, y cuenta los alumnos sin repetir",
          "⚠ Atención: nina@x.cl está repetido" in salida.getvalue() and "| 2 alumnos en CSV |" in salida.getvalue(),
          salida.getvalue()[:400])
    check("el correo repetido sale como «Ojo» en el chequeo",
          "⚠ Atención: nina@x.cl está repetido" in impreso.getvalue(), impreso.getvalue()[:400])

    titulo("9. un alumno con dos correos en una tarea: se avisa, no se bloquea")
    # Pedro tiene su entrega, que calza con la lista (pedro@x.cl), y en
    # feedback_T9.csv quedó una fila suya de otra entrega con otra dirección.
    storage.escribir_csv("T9", [
        {"tarea": "T9", "grupo_archivo": "T9-Pedro.html", "alumno_nombre": "Pedro Ulloa Vera",
         "alumno_correo": "pedro@x.cl", "pregunta_tarea": "P1", "pregunta": "¿Por qué lm()?"},
        {"tarea": "T9", "grupo_archivo": "T9-Viejo.html", "alumno_nombre": "pedro ulloa VERA",
         "alumno_correo": "pedro.ulloa@otro.cl", "pregunta_tarea": "P2", "pregunta": "¿Y el error?"}])
    informe = chequeo.revisar("T9")
    check("el chequeo lo encuentra, con sus dos correos y las dos entregas",
          informe["dos_correos"] == [{"nombre": "Pedro Ulloa Vera", "correos": ["pedro.ulloa@otro.cl", "pedro@x.cl"],
                                      "archivos": ["T9-Pedro.html", "T9-Viejo.html"]}], informe["dos_correos"])
    check("y no bloquea su entrega: sigue con su correo",
          [(g["archivo"], g["bloqueo"], [i["correo"] for i in g["integrantes"]]) for g in informe["grupos"]]
          == [("T9-Pedro.html", [], ["pedro@x.cl"])], informe["grupos"])
    impreso = io.StringIO()
    with redirect_stdout(impreso):
        chequeo.imprimir(informe)
    check("en la pantalla, como «Ojo»",
          "⚠ Atención: En T9, Pedro Ulloa Vera tiene dos correos: pedro.ulloa@otro.cl y pedro@x.cl "
          "(T9-Pedro.html y T9-Viejo.html)." in impreso.getvalue(), impreso.getvalue()[:600])
    storage.escribir_csv("T9", [])
    check("sin la fila vieja no hay aviso", chequeo.revisar("T9")["dos_correos"] == [])
    check("dos_correos junta por nombre sin tildes ni mayúsculas, y no cuenta filas sin correo",
          alumnos_tareas.dos_correos([{"nombre": "José Peña", "correo": "a@x.cl", "archivo": "G1.html"},
                                      {"nombre": "jose pena", "correo": "B@x.cl ", "archivo": "G2.html"},
                                      {"nombre": "José Peña", "correo": "", "archivo": "G3.html"},
                                      {"nombre": "Otra Persona", "correo": "o@x.cl", "archivo": "G1.html"},
                                      {"nombre": "Otra Persona", "correo": "o@x.cl", "archivo": "G4.html"}])
          == [{"nombre": "José Peña", "correos": ["a@x.cl", "b@x.cl"], "archivos": ["G1.html", "G2.html"]}])

sys.exit(resultado())
