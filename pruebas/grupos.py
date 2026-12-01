"""
N grupos con nombre (configuracion.json, clave `grupos`).

1. La lista: cómo se lee, qué se arregla, cómo se reconoce el grupo de un alumno.
2. Un semestre nuevo parte con dos grupos con nombre.
3. preguntas.csv con columnas por grupo: el que no tiene versión propia recibe
   la del primero.
4. El reparto: parejo, con semilla fija, y la simulación no guarda.
5. El grupo de quien ya recibió un test no cambia, con nombres.
6. Un semestre de antes (sin la lista) sigue igual: control y tratamiento.
"""

import contextlib
import csv
import io
import json
import shutil
import sys

sys.path.insert(0, ".")
sys.path.insert(0, "pruebas")
from comun import check, resultado, semestre_desechable, sin_red, titulo  # noqa: E402

CUATRO = ["Azul", "Rojo", "Verde", "Gris"]


def escribir_config(tmp, **datos):
    ruta = tmp / "configuracion.json"
    previo = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
    ruta.write_text(json.dumps({**previo, **datos}, ensure_ascii=False), encoding="utf-8")


def escribir_csv(ruta, columnas, filas):
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columnas)
        w.writeheader()
        for fila in filas:
            w.writerow(fila)


def callado(fn, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = fn(*a, **k)
    return r, buf.getvalue()


COLUMNAS_INSTANCIA = ["Instancia", "Tipo", "Numero", "Estado", "Envio", "Cierre", "Revision", "Tema",
                      "Fecha de Entrega"]


def columnas_grupo(prefijo):
    return ([f"{prefijo} P{i}" for i in (1, 2, 3)] + [f"{prefijo} Pauta P{i}" for i in (1, 2, 3)])


# ------------------------------------------------------------------ 1. la lista
titulo("1. la lista de grupos")
from modulos.semestre import configuracion as C  # noqa: E402

check("sin la clave son los dos de antes", C.grupos_de(None) == C.LEGADO and C.grupos_de({}) == C.LEGADO
      and C.es_legado(C.grupos_de({"revision": "auto"})))
g4 = C.grupos_de({"grupos": CUATRO})
check("con la clave, uno por nombre: clave g1…, columnas G1…, el nombre como se escribió",
      [(g.clave, g.prefijo, g.nombre) for g in g4]
      == [("g1", "G1", "Azul"), ("g2", "G2", "Rojo"), ("g3", "G3", "Verde"), ("g4", "G4", "Gris")], g4)
check("dos grupos con nombre no son los de antes", not C.es_legado(C.grupos_de({"grupos": ["Control", "Tratamiento"]})))
uno, _ = callado(C.grupos_de, {"grupos": []})
check("una lista vacía da un grupo", [g.nombre for g in uno] == ["Grupo 1"])
muchos, salida = callado(C.grupos_de, {"grupos": [f"G{i}" for i in range(60)]})
check("pasado el 50 no se leen más, y se avisa", len(muchos) == 50 and "50" in salida, (len(muchos), salida))
check("un nombre vacío queda «Grupo N»; los espacios de más se van",
      [g.nombre for g in C.grupos_de({"grupos": ["  Azul   claro ", "", None]})] == ["Azul claro", "Grupo 2", "Grupo 3"])
check("los nombres por defecto", C.nombres_por_defecto(3) == ["Grupo 1", "Grupo 2", "Grupo 3"])
check("el grupo de un alumno: la clave o el nombre, sin mayúsculas ni espacios",
      [C.resolver(v, g4).clave if C.resolver(v, g4) else None for v in ("g3", "G3", " verde ", "VERDE", "", None, "control", "g9")]
      == ["g3", "g3", "g3", "g3", None, None, None, None])
check("sin un grupo que exista, recibe la del primero", C.grupo_efectivo("nada", g4).clave == "g1"
      and C.grupo_efectivo("", g4).clave == "g1")
check("de antes: control y tratamiento como siempre",
      C.resolver("Tratamiento", C.LEGADO).clave == "tratamiento" and C.grupo_efectivo("", C.LEGADO).clave == "control")
check("las columnas de antes pasan a ser las de G1 y G2",
      C.cabecera_con_grupos(["Instancia", "Control P1", "Control Pauta P3", "Tratamiento P2", "Tratamiento Pauta P1"])
      == ["Instancia", "G1 P1", "G1 Pauta P3", "G2 P2", "G2 Pauta P1"])
check("y una que ya tiene G1 no se toca",
      C.cabecera_con_grupos(["G1 P1", "Control P1"]) == ["G1 P1", "Control P1"])

# ------------------------------------------------------- 2. un semestre nuevo
titulo("2. un semestre nuevo parte con dos grupos con nombre")
from modulos import semestre as S  # noqa: E402

nuevo = "_tmp_grupos_nuevo"
shutil.rmtree(S.SEMESTRES_DIR / nuevo, ignore_errors=True)
try:
    S.crear(nuevo)
    raiz = S.SEMESTRES_DIR / nuevo
    conf = json.loads((raiz / "configuracion.json").read_text(encoding="utf-8"))
    check("configuracion.json trae «Grupo 1» y «Grupo 2»", conf.get("grupos") == ["Grupo 1", "Grupo 2"], conf)
    plantilla = json.loads((S.TEMPLATE_DIR / "configuracion.json").read_text(encoding="utf-8"))
    check("y el resto como en la plantilla", {k: v for k, v in conf.items() if k != "grupos"} == plantilla)
    cab = next(csv.reader(io.StringIO((raiz / "tests_semanales/data/preguntas.csv").read_text(encoding="utf-8"))))
    check("preguntas.csv con las columnas de G1 y G2, sin Control ni Tratamiento",
          "G1 P1" in cab and "G2 Pauta P3" in cab and not any(c.startswith(("Control", "Tratamiento")) for c in cab), cab)
    check("la plantilla del repositorio no cambia",
          "grupos" not in plantilla
          and "Control P1" in (S.TEMPLATE_DIR / "tests_semanales/data/preguntas.csv").read_text(encoding="utf-8"))
finally:
    shutil.rmtree(S.SEMESTRES_DIR / nuevo, ignore_errors=True)

# ------------------------------------------------------------- 3. preguntas
with semestre_desechable(sid="_tmp_grupos") as (sid, tmp):
    from modulos import datos
    from modulos.semestre import configuracion as C
    from modulos.tests import preguntas as P

    titulo("3. preguntas.csv con columnas por grupo")
    escribir_config(tmp, grupos=CUATRO)
    ruta = tmp / "tests_semanales" / "data" / "preguntas.csv"
    columnas = COLUMNAS_INSTANCIA + columnas_grupo("G1") + columnas_grupo("G2") + columnas_grupo("G3")
    base = {"Tipo": "Control", "Estado": "confirmada", "Cierre": "2030-01-10T10:15:00-03:00", "Tema": "Tema"}
    escribir_csv(ruta, columnas, [
        {**base, "Instancia": "1", "Numero": "1", "G1 P1": "Pregunta común", "G1 Pauta P1": "Pauta común",
         "G3 P1": "Pregunta verde", "G3 P2": "Otra verde", "G3 Pauta P1": "Pauta verde"},
        {**base, "Instancia": "2", "Numero": "2", "G1 P1": "Solo una"},
        {**base, "Instancia": "3", "Numero": "3", "G2 P1": "Sin la del primero"},
    ])
    info = P.cargar_semana(1)
    check("cada grupo con versión propia recibe la suya",
          info.para_grupo("g3").preguntas == ["Pregunta verde", "Otra verde"]
          and info.para_grupo("Verde").pautas[0] == "Pauta verde")
    check("el que no tiene versión propia recibe la del primero",
          info.para_grupo("g2").preguntas == ["Pregunta común"] and info.para_grupo("g4").preguntas == ["Pregunta común"]
          and not info.propia(C.grupos()[1]) and info.propia(C.grupos()[2]))
    check("sin grupo, o con uno que no existe, la del primero",
          info.para_grupo("").preguntas == ["Pregunta común"] and info.para_grupo("control").preguntas == ["Pregunta común"])
    distintas = info.distintas()
    check("las versiones distintas, con los grupos que la reciben",
          [([g.nombre for g in gs], v.preguntas) for gs, v in distintas]
          == [(["Azul", "Rojo", "Gris"], ["Pregunta común"]), (["Verde"], ["Pregunta verde", "Otra verde"])], distintas)
    check("cuántas preguntas recibe cada uno, para la salida de un trabajo",
          P.contar_preguntas(info) == "Azul, Rojo y Gris: 1 · Verde: 2", P.contar_preguntas(info))
    check("la del primer grupo es la de la instancia", info.preguntas == ["Pregunta común"] and info.n_preguntas == 1)
    info3 = P.cargar_semana(3)
    check("una instancia con preguntas solo de otro grupo: el primero queda sin preguntas, como antes",
          info3.preguntas == [] and info3.para_grupo("g2").preguntas == ["Sin la del primero"])
    check("una sola versión para todos", len(P.cargar_semana(2).distintas()) == 1)

    # La misma pregunta en dos instancias, en cualquier grupo.
    escribir_csv(ruta, columnas, [
        {**base, "Instancia": "1", "Numero": "1", "G1 P1": "Uno", "G3 P1": "Repetida"},
        {**base, "Instancia": "2", "Numero": "2", "G2 P1": "Repetida", "G1 P1": "Dos"},
    ])
    archivo = P.leer_archivo(ruta)
    check("la pregunta repetida en otro grupo y otra instancia se avisa",
          any("Repetida" in p for p in archivo.problemas), archivo.problemas)

    # Un preguntas.csv con las columnas de antes (el ejemplo de la plantilla) en un semestre con grupos.
    escribir_csv(ruta, COLUMNAS_INSTANCIA + columnas_grupo("Control") + columnas_grupo("Tratamiento"),
                 [{**base, "Instancia": "1", "Numero": "1", "Control P1": "Vieja", "Tratamiento P1": "Otra"}])
    archivo = P.leer_archivo(ruta)
    vieja = P.cargar_semana(1)
    check("las columnas de antes en un semestre con grupos se leen: Control es g1 y Tratamiento g2",
          archivo.problemas == [] and vieja.para_grupo("g1").preguntas == ["Vieja"]
          and vieja.para_grupo("Rojo").preguntas == ["Otra"] and vieja.para_grupo("g3").preguntas == ["Vieja"],
          (archivo.problemas, vieja.versiones))
    con_lista = (tmp / "configuracion.json").read_text(encoding="utf-8")
    (tmp / "configuracion.json").write_text(
        json.dumps({k: v for k, v in json.loads(con_lista).items() if k != "grupos"}), encoding="utf-8")
    vieja = P.cargar_semana(1)
    check("y en un semestre sin la lista, como siempre",
          vieja.para_grupo("tratamiento").preguntas == ["Otra"] and vieja.grupos == C.LEGADO, vieja.versiones)
    (tmp / "configuracion.json").write_text(con_lista, encoding="utf-8")

    # ------------------------------------------------------------ 3b. rúbricas
    titulo("3b. las rúbricas: una por pregunta distinta, con los grupos que la reciben")
    from modulos.tests import corregir_rubrica as CR
    from modulos.tests import rubrica as R
    escribir_csv(ruta, columnas, [
        {**base, "Instancia": "1", "Numero": "1", "G1 P1": "Común", "G1 Pauta P1": "Pauta", "G1 P2": "Segunda",
         "G2 P1": "Común", "G2 Pauta P1": "Pauta", "G2 P2": "Segunda", "G3 P1": "Verde", "G3 P2": "Segunda"}])
    items = R.preguntas_de(1)
    check("la que todos reciben es P2; las de P1 van con el prefijo del primero que la recibe",
          {k: v["grupos"] for k, v in items.items()}
          == {"G1 P1": ["G1", "G2", "G4"], "G3 P1": ["G3"], "P2": ["G1", "G2", "G3", "G4"]}, items)
    check("las preguntas de un grupo, en orden", [k for k, _ in CR._del_grupo(items, "G3")] == ["G3 P1", "P2"])
    check("el grupo de un alumno da el prefijo de sus rúbricas; sin grupo, el primero",
          [CR._grupo(v) for v in ("g3", "Verde", "", "control")] == ["G3", "G3", "G1", "G1"])
    with contextlib.redirect_stdout(io.StringIO()):
        check("generar una pregunta de un grupo, por su nombre o su prefijo",
              R.generar(1, pregunta=1, grupo="Verde", dry_run=True) == {"G3 P1": "se generaría"}
              and R.generar(1, pregunta=1, grupo="G4", dry_run=True) == {"G1 P1": "se generaría"})
        try:
            R.generar(1, pregunta=1, grupo="Morado", dry_run=True)
            check("un grupo que no es del semestre no se acepta", False)
        except R.RubricaError:
            check("un grupo que no es del semestre no se acepta", True)

    # ------------------------------------------------------------ 4. reparto
    titulo("4. el reparto en N grupos")
    from modulos.datos import alumnos as A
    A.leer(sid)  # la migración de 2026-2, si toca, corre antes de escribir
    gente = [{"Nombre": f"Alumno {i}", "Correo": f"a{i}@x.cl", "Grupo": ""} for i in range(1, 12)]
    A.escribir(gente, sid)
    filas, n = A.con_grupos(7, sid)
    cuenta = dict((g.nombre, k) for g, k in A.cuantos_por_grupo(filas, C.grupos(sid)))
    check("los 11 quedan con grupo, y los tamaños a lo más a uno de distancia",
          n == 11 and sum(cuenta.values()) == 11 and max(cuenta.values()) - min(cuenta.values()) <= 1, cuenta)
    check("en un empate, los primeros grupos reciben uno más", list(cuenta.values()) == [3, 3, 3, 2], cuenta)
    check("en la columna va la clave", {f["Grupo"] for f in filas} == {"g1", "g2", "g3", "g4"})
    check("la simulación no guarda nada", all(not f["Grupo"] for f in A.leer(sid)))
    filas2, _ = A.con_grupos(7, sid)
    check("con la misma semilla, el mismo reparto", [f["Grupo"] for f in filas] == [f["Grupo"] for f in filas2])
    filas3, _ = A.con_grupos(8, sid)
    check("con otra semilla, otro orden", [f["Grupo"] for f in filas] != [f["Grupo"] for f in filas3])
    check("el envío real guarda lo mismo que mostró la simulación",
          A.asignar_grupos_faltantes(7, sid) == 11 and [f["Grupo"] for f in A.leer(sid)] == [f["Grupo"] for f in filas])

    # Llegan tres más: van a los grupos más chicos.
    actuales = A.leer(sid)
    A.escribir(actuales + [{"Nombre": f"Tarde {i}", "Correo": f"t{i}@x.cl", "Grupo": ""} for i in range(3)], sid)
    filas, n = A.con_grupos(7, sid)
    cuenta = [k for _, k in A.cuantos_por_grupo(filas, C.grupos(sid))]
    check("los que llegan tarde emparejan los grupos", n == 3 and cuenta == [4, 4, 3, 3], cuenta)
    check("y a los que ya tenían grupo no se les toca",
          [f["Grupo"] for f in filas[:11]] == [f["Grupo"] for f in actuales])
    check("reparto: cada nuevo al grupo con menos", A.reparto(5, C.grupos(sid), ["g1", "g1", "Rojo"])
          == ["g2", "g3", "g3", "g4", "g4"])

    # Quien ya recibió un test sin grupo queda en el primero.
    A.escribir([{"Nombre": "Ya", "Correo": "ya@x.cl", "Grupo": ""},
                {"Nombre": "Otro", "Correo": "otro@x.cl", "Grupo": ""}], sid)
    datos.notas.marcar_enviado("ya@x.cl", datos.TESTS, "1", cuando="2026-11-20T10:15:00-03:00", semestre_id=sid)
    filas, n = A.con_grupos(7, sid)
    por = {f["Correo"]: f["Grupo"] for f in filas}
    check("quien recibió un test sin grupo queda en el primero; el otro va a otro grupo",
          por["ya@x.cl"] == "g1" and por["otro@x.cl"] == "g2", por)

    # Un solo grupo: no se reparte.
    escribir_config(tmp, grupos=["Único"])
    A.escribir([{"Nombre": "Ana", "Correo": "ana@x.cl", "Grupo": ""}], sid)
    filas, n = A.con_grupos(7, sid)
    check("con un solo grupo no se reparte nada", n == 0 and filas[0]["Grupo"] == "", (n, filas))
    escribir_config(tmp, grupos=CUATRO)

    # La simulación del envío muestra el reparto.
    titulo("4b. la simulación del envío muestra cómo quedarían")
    from modulos.tests import config as config_tests
    from modulos.tests import enviar
    escribir_csv(ruta, columnas, [
        {**base, "Instancia": "1", "Numero": "1", "G1 P1": "Pregunta común", "G3 P1": "Pregunta verde"}])
    A.escribir([{"Nombre": f"Alumno {i}", "Correo": f"a{i}@x.cl", "Grupo": ""} for i in range(1, 9)], sid)
    with sin_red(), contextlib.redirect_stdout(io.StringIO()) as buf:
        config_tests.GRUPO_CONTROL_TRATAMIENTO = True
        r = enviar.main(1, dry_run=True)
    salida = buf.getvalue()
    check("dice cuántos quedarían en cada grupo, con sus nombres",
          "Quedarían así: Azul: 2 · Rojo: 2 · Verde: 2 · Gris: 2" in salida, salida[:600])
    check("muestra una vez cada versión, con los grupos que la reciben",
          "Preguntas Azul, Rojo y Gris:" in salida and "Preguntas Verde:" in salida, salida[:900])
    check("y no guardó los grupos", all(not f["Grupo"] for f in A.leer(sid)))

    # ------------------------------------------------- 5. grupos que cambian
    titulo("5. el grupo de quien ya recibió un test no cambia")
    grupos = C.grupos(sid)
    antes = [{"Nombre": "Ana", "Correo": "a@x.cl", "Grupo": "g1"},
             {"Nombre": "Eva", "Correo": "e@x.cl", "Grupo": "g3"},
             {"Nombre": "Iván", "Correo": "i@x.cl", "Grupo": ""}]
    despues = [{"Nombre": "Ana", "Correo": "a@x.cl", "Grupo": "Azul"},
               {"Nombre": "Eva", "Correo": "e@x.cl", "Grupo": "g4"},
               {"Nombre": "Iván", "Correo": "i@x.cl", "Grupo": "g1"}]
    notas = [{"Correo": c, "Flujo": "test", "Item": "1", "Enviado": "2026-11-20T10:15:00-03:00"}
             for c in ("a@x.cl", "e@x.cl", "i@x.cl")]
    cambiados = A.grupos_cambiados(antes, despues, notas, grupos)
    check("escribir el nombre en vez de la clave no es un cambio; vacío es el primero; se muestra con nombres",
          cambiados == ["Eva (e@x.cl, Verde → Gris)"], cambiados)

    # ----------------------------------------------------- 6. panel y nombres
    titulo("6. el panel lleva la clave del grupo")
    from modulos.datos import reportes
    check("con la lista, la clave aunque se haya escrito el nombre; lo que no es grupo queda como está",
          [reportes._grupo(v, grupos) for v in ("Verde", "g2", "", "control")] == ["g3", "g2", "", "control"])
    check("de antes, en minúsculas como siempre",
          [reportes._grupo(v, C.LEGADO) for v in ("Tratamiento", "", "otro")] == ["tratamiento", "", "otro"])

# ------------------------------------------------- 7. un semestre de antes
with semestre_desechable(sid="_tmp_grupos_antes") as (sid, tmp):
    from modulos.datos import alumnos as A
    from modulos.semestre import configuracion as C
    from modulos.tests import preguntas as P

    titulo("7. un semestre sin la lista sigue con control y tratamiento")
    check("2026-2 no tiene la lista", C.es_legado(C.grupos(sid)))
    info = P.cargar_semana(1)
    check("las preguntas de control y tratamiento, como siempre",
          info.para_grupo("tratamiento").preguntas and info.para_grupo("control").preguntas == info.preguntas)
    check("cuántas: control=N tratamiento=M", P.contar_preguntas(info).startswith("control="), P.contar_preguntas(info))
    A.leer(sid)
    A.escribir([{"Nombre": f"A{i}", "Correo": f"a{i}@x.cl", "Grupo": ""} for i in range(5)], sid)
    filas, n = A.con_grupos(7, sid)
    check("el reparto de siempre: mitad y mitad, con tratamiento uno más si son impares",
          sorted(f["Grupo"] for f in filas) == ["control"] * 2 + ["tratamiento"] * 3)

# ---------------------------------------------------- 8. resultados por grupo
titulo("8. Resultados: el resumen por grupo y las correlaciones")
from modulos.datos import agregaciones as G  # noqa: E402


def casilla(correo, grupo, item, nota, respondio=True):
    return {"Correo": correo, "Nombre": correo, "Grupo": grupo, "EnRoster": True, "Item": item, "Enviado": True,
            "EnvioRegistrado": True, "Respondio": respondio, "Nota": nota, "Originalidad": "media",
            "Respuesta": "una respuesta de varias palabras", "FechaEnvio": "", "FechaRespuesta": ""}


filas = [casilla("a@x", "Azul", "1", 6.0), casilla("a@x", "Azul", "2", 5.0), casilla("b@x", "Azul", "1", 7.0),
         casilla("c@x", "Rojo", "1", 4.0), casilla("c@x", "Rojo", "2", None, respondio=False),
         casilla("d@x", "Verde", "1", 5.5)]
resumen = {f["Grupo"]: f for f in G.resumen_por_grupo(filas)}
check("una fila por grupo: alumnos, notas, media y desviación estándar",
      (resumen["Azul"]["Alumnos"], resumen["Azul"]["Evaluados"], resumen["Azul"]["NotaMedia"],
       resumen["Azul"]["Desviacion"]) == (2, 3, 6.0, 1.0), resumen["Azul"])
check("con una sola nota no hay desviación; la tasa de respuesta, como en por_grupo",
      resumen["Verde"]["Desviacion"] is None and resumen["Rojo"]["TasaRespuesta"] == 50.0, resumen)
check("el filtro de grupos no distingue mayúsculas (en la página llega el nombre)",
      len(G.filtrar(filas, grupos=["azul"])) == 3 and len(G.filtrar(filas, grupos=["Rojo"])) == 2)
check("con N grupos no hay variable Tratamiento en las correlaciones",
      all(p["Tratamiento"] is None for p in G.variables_por_alumno(filas))
      and "Tratamiento" not in [v["Campo"] for v in G.correlaciones_por_alumno(filas)["Variables"]])
dos = [casilla("a@x", "control", "1", 5.0), casilla("b@x", "tratamiento", "1", 6.0),
       casilla("c@x", "control", "1", 4.0), casilla("d@x", "tratamiento", "1", 6.5)]
check("con control y tratamiento, Tratamiento vale 0 o 1 como siempre",
      sorted(p["Tratamiento"] for p in G.variables_por_alumno(dos)) == [0, 0, 1, 1]
      and "Tratamiento" in [v["Campo"] for v in G.correlaciones_por_alumno(dos)["Variables"]])
tres = dos + [casilla("e@x", "Otro", "1", 5.0)]
check("y si en el corte hay otro grupo además de esos dos, no",
      all(p["Tratamiento"] is None for p in G.variables_por_respuesta(tres)))

# --------------------------------------------------- 9. la página: preguntas.js
titulo("9. el editor de preguntas de la página lee y escribe lo mismo que el Python")
import subprocess  # noqa: E402
import tempfile  # noqa: E402
from pathlib import Path  # noqa: E402

if shutil.which("node"):
    from modulos.tests import preguntas as P  # noqa: E402

    conf = {"grupos": CUATRO}
    grupos = C.grupos_de(conf)
    texto = "\r\n".join([
        "Instancia,Tipo,Numero,Estado,Tema,G1 P1,G1 P2,G1 Pauta P1,G1 Pauta P2,G2 P1,G2 P2,G2 Pauta P1,G2 Pauta P2,"
        "G3 P1,G3 P2,G3 Pauta P1,G3 Pauta P2",
        '1,Test,1,confirmada,Tema,"¿Común?","¿Segunda?","Pauta común",,"¿Común?","¿Segunda?","Pauta común",,'
        '"¿Verde?","¿Segunda?",,',
        '2,Test,2,confirmada,Tema,"¿Sola?",,,,,,,,,,,',
        '3,Test,3,confirmada,Tema,,,,,,,,,"¿Solo verde?",,,',
    ]) + "\r\n"
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "preguntas.csv"
        ruta.write_text(texto, encoding="utf-8", newline="")
        archivo = P.leer_archivo(ruta, grupos)
        infos = {n: P._parsear_fila(f, n, legado=False, grupos=grupos) for n, f in archivo.filas.items()}
        recibe = {n: {g.clave: info.para_grupo(g.clave).preguntas for g in grupos} for n, info in infos.items()}
        # El Worker al crear un semestre (web/src/grupos.ts) contra con_grupos_al_crear.
        from modulos.semestre.gestion import con_grupos_al_crear  # noqa: E402
        plantilla = Path("semestres/_template")
        casos = [(f"la plantilla: {r}", r, (plantilla / r).read_text(encoding="utf-8-sig"))
                 for r in ("configuracion.json", "tests_semanales/data/preguntas.csv",
                           "tests_semanales/data/preguntas.example.csv") if (plantilla / r).exists()]
        casos += [
            ("configuracion.json vacío", "configuracion.json", ""),
            ("configuracion.json que no se entiende", "configuracion.json", "no es json"),
            ("configuracion.json que es una lista", "configuracion.json", "[1, 2]"),
            ("configuracion.json que ya tiene grupos", "configuracion.json", '{"grupos": ["A"]}'),
            ("preguntas.csv con BOM y CRLF", "tests_semanales/data/preguntas.csv",
             "﻿Instancia,Control P1,Tratamiento Pauta P3\r\n1,a,b\r\n"),
            ("preguntas.csv con G1 ya puesto", "tests_semanales/data/preguntas.csv", "Instancia,G1 P1,Control P2\n"),
            ("preguntas.csv con una columna entre comillas", "tests_semanales/data/preguntas.csv",
             'Instancia,"Tema, largo",Control P1\n1,x,y\n'),
            ("otro archivo no se toca", "alumnos.csv", "Nombre,Control P1\n"),
        ]
        al_crear = [{"nombre": n, "ruta": r, "texto": t, "python": con_grupos_al_crear(r, t.lstrip("﻿"))}
                    for n, r, t in casos]
        # El ejemplo de la plantilla, con las columnas de antes, subido a un semestre con grupos.
        de_antes = []
        antes = columnas_grupo("Control") + columnas_grupo("Tratamiento")
        for formato, ids, fila in (
                ("Instancia", ["Instancia", "Tipo", "Numero", "Estado", "Envio", "Cierre", "Tema", "Fecha de Entrega"],
                 ["1", "Test", "1", "confirmada", "", "", "Tema", ""]),
                ("Semana", ["Semana", "Tema", "Fecha de Entrega"], ["1", "Tema", "lunes 16/03/2027, 10:15"])):
            celdas = {"Control P1": "¿Control?", "Control Pauta P1": "Pauta c", "Control P2": "¿Igual?",
                      "Tratamiento P1": "¿Tratamiento?", "Tratamiento Pauta P1": "Pauta t", "Tratamiento P2": "¿Igual?"}
            buf = io.StringIO()
            csv.writer(buf, lineterminator="\n").writerows([ids + antes, fila + [celdas.get(c, "") for c in antes]])
            p = Path(carpeta) / f"de_antes_{formato}.csv"
            p.write_text(buf.getvalue(), encoding="utf-8")
            a = P.leer_archivo(p, grupos)
            de_antes.append({"nombre": formato, "texto": buf.getvalue(), "problemas": a.problemas, "recibe": {
                n: {g.clave: P._parsear_fila(f, n, legado=a.legado, grupos=grupos).para_grupo(g.clave).preguntas
                    for g in grupos} for n, f in a.filas.items()}})
            check(f"el ejemplo de antes ({formato}) en un semestre con grupos: Tratamiento es g2, sin avisos",
                  de_antes[-1]["recibe"].get(1, {}).get("g2") == ["¿Tratamiento?", "¿Igual?"] and not a.problemas,
                  de_antes[-1])
        (Path(carpeta) / "esperado.json").write_text(
            json.dumps({"texto": texto, "conf": conf, "recibe": recibe, "alCrear": al_crear, "deAntes": de_antes},
                       ensure_ascii=False),
            encoding="utf-8")
        salida = Path(carpeta) / "salida.csv"
        r = subprocess.run(["node", "web/scripts/probar-grupos.mjs", str(Path(carpeta) / "esperado.json"), str(salida)],
                           capture_output=True, text=True, encoding="utf-8")
        for linea in (r.stdout or "").splitlines():
            estado, _, nombre = linea.partition("\t")
            check(nombre, estado == "OK", linea)
        if r.returncode or not r.stdout:
            check("probar-grupos.mjs corre", False, (r.stderr or "")[-600:])
        if salida.exists():
            escrito = P.leer_archivo(salida, grupos)
            info = P._parsear_fila(escrito.filas[1], 1, legado=False, grupos=grupos)
            check("lo que escribió la página, leído por el Python: Gris recibe su versión de la P1",
                  info.para_grupo("g4").preguntas == ["¿Gris?", "¿Segunda?"]
                  and info.para_grupo("g2").preguntas == ["¿Común?", "¿Segunda?"]
                  and info.para_grupo("g3").preguntas == ["¿Verde?", "¿Segunda?"], info.versiones)
else:
    print("  (sin node en el PATH: no se prueba preguntas.js)")

sys.exit(resultado())
