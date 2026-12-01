"""
Qué pasaría al generar las preguntas de una tarea, sin llamar al modelo.

Recorre las entregas y dice, para cada grupo: si se pudieron recortar las cuatro
preguntas, de dónde salen los integrantes, cuáles no resuelven a un correo y con
qué candidatos, y qué se va a saltar y por qué. Al final cruza contra el roster
para mostrar quién del curso queda sin pregunta.

    python -m modulos.tareas.chequeo T1

Solo lee: no llama a la API, no escribe archivos y no manda correos. Se puede
correr las veces que haga falta mientras se arreglan las entregas.
"""

import sys

from modulos import datos

from . import asignacion as _asignacion
from . import contexto as _contexto
from . import config, storage
from .desempacar import desempacar_rars
from .alumnos import (_normalizar, aviso_dos_correos, aviso_repetidos, cargar_alumnos, buscar_correo, dos_correos,
                      una_por_correo)
from .generar import _leer_entrega, _asignar_preguntas, identicos
from .limpieza_html import minimo_contenido, revisar_entrega, extraer_tabla_roles, nombres_de_tabla


def _integrantes_de(secciones: dict, autores: list[str]) -> tuple[list[str], str]:
    """Los nombres del grupo y de dónde salieron."""
    nombres = nombres_de_tabla(extraer_tabla_roles(secciones.get("roles_html", "")))
    if nombres:
        return nombres, "tabla de roles"
    return autores, "campo author del documento"


def _correo_de(fila: dict) -> str:
    return (fila.get("alumno_correo") or "").strip().lower()


def _en_feedback(filas: list[dict], nombres: list[str]) -> tuple[dict[str, str], list[dict]]:
    """El correo que cada integrante ya tiene en feedback_<T>.csv, y las filas que no calzaron.

    `filas` son las de esta entrega. Una fila sirve a un solo integrante. El
    nombre de la fila es el que devolvió el modelo al generar, que puede venir
    sin tildes o con un apellido menos que la tabla, o el que escribió quien la
    emparejó a mano. Se busca primero el mismo nombre sin tildes, mayúsculas ni
    espacios de más, y después uno parecido con el criterio de la lista de
    alumnos (buscar_correo, entre las filas de la entrega).
    """
    libres = [f for f in filas if _correo_de(f)]
    por_nombre: dict[str, str] = {}

    def tomar(nombre: str, fila: dict) -> None:
        por_nombre[nombre] = _correo_de(fila)
        libres.remove(fila)

    for nombre in nombres:
        fila = next((f for f in libres if _normalizar(f.get("alumno_nombre", "")) == _normalizar(nombre)), None)
        if fila:
            tomar(nombre, fila)
    for nombre in nombres:
        if nombre in por_nombre or not libres:
            continue
        correo, _ = buscar_correo(nombre, [{"nombre": f.get("alumno_nombre", ""), "correo": _correo_de(f)}
                                           for f in libres])
        fila = next((f for f in libres if _correo_de(f) == correo), None) if correo else None
        if fila:
            tomar(nombre, fila)
    return por_nombre, libres


def revisar(tarea: str) -> dict:
    """El chequeo completo de una tarea, como datos. La impresión va aparte."""
    alumnos = cargar_alumnos()
    elegido = _asignacion.leer(tarea)
    correos = _asignacion.leer_correos(tarea)
    entregas_dir = config.ENTREGAS / tarea
    # La página sube los .rar sin abrir: se abren acá, y sus HTML quedan como
    # una entrega más (el motor los guarda en la nube).
    desempacados, rar_omitidos = desempacar_rars(entregas_dir)
    archivos = sorted(entregas_dir.glob("*.html"))
    # Las filas que generar ya dejó, por entrega. Un correo que está ahí ya se
    # usó o se va a usar: en T2 de 2026-2 uno se emparejó a mano en ese archivo
    # antes de que existiera correos_<T>.csv, y el chequeo lo seguía marcando
    # sin correo.
    feedback: dict[str, list[dict]] = {}
    for f in storage.leer_csv(tarea):
        feedback.setdefault(f.get("grupo_archivo", ""), []).append(f)

    repetidos = identicos(archivos)
    minimo = minimo_contenido()
    grupos = []
    for path in archivos:
        secciones, autores, fuente = _leer_entrega(path)
        if path.name in repetidos:
            # Mismo contenido que otra entrega: generar la salta, así que sus
            # integrantes no cuentan como si aparecieran en dos entregas.
            grupos.append({"archivo": path.name, "fuente": fuente,
                           "secciones": {n: len(secciones.get(f"p{n}", "")) for n in (1, 2, 3, 4)},
                           "origen_integrantes": "", "integrantes": [], "asignacion": {}, "a_mano": [],
                           "bloqueo": [], "sin_roles": False, "identico_a": repetidos[path.name]})
            continue
        motivos = revisar_entrega(secciones, minimo)
        sin_roles = [m for m in motivos if "roles" in m]
        nombres, origen = _integrantes_de(secciones, autores)

        bloqueo = [m for m in motivos if m not in sin_roles]
        if sin_roles and not nombres:
            bloqueo.append("tampoco se pudo saber quiénes son los integrantes")

        # Qué correo manda: el elegido en el chequeo (correos_<T>.csv), el que la
        # fila del integrante ya tiene en feedback_<T>.csv, el de la lista de
        # alumnos y, al final, la fila de la entrega que quedó sin dueño.
        ya_en_feedback, sin_pareja = _en_feedback(feedback.get(path.name, []), nombres)
        integrantes = []
        for nombre in nombres:
            a_mano = _asignacion.correo_elegido(correos, path.name, nombre)
            de_lista, candidatos = buscar_correo(nombre, alumnos)
            ya = ya_en_feedback.get(nombre, "")
            correo = a_mano or ya or de_lista or ""
            integrantes.append({
                "nombre": nombre,
                "correo": correo,
                "correo_a_mano": bool(a_mano),
                # Solo cuando la lista no lo da: después de generar, todos
                # tienen su fila y no hay nada que avisar.
                "correo_en_feedback": bool(ya and not a_mano and ya != (de_lista or "").lower()),
                "candidatos": [(a["nombre"], a["correo"], round(s, 2))
                               for a, s in candidatos[:3]] if not correo else [],
            })
        # El emparejado a mano en feedback_<T>.csv pudo quedar con otro nombre
        # (el de la lista, por ejemplo). Si falta un solo integrante y queda una
        # sola fila de la entrega con un correo que nadie del grupo usa, es él.
        faltan = [i for i in integrantes if not i["correo"]]
        usados = {i["correo"].lower() for i in integrantes if i["correo"]}
        sobran = sorted({_correo_de(f) for f in sin_pareja} - usados)
        if len(faltan) == 1 and len(sobran) == 1:
            faltan[0].update(correo=sobran[0], correo_en_feedback=True, candidatos=[])

        asignacion = {}
        if sin_roles and nombres and not bloqueo:
            asignacion = _asignacion.aplicar(
                _asignar_preguntas(nombres, path.name), elegido, path.name)

        grupos.append({
            "archivo": path.name,
            "fuente": fuente,
            "secciones": {n: len(secciones.get(f"p{n}", "")) for n in (1, 2, 3, 4)},
            "origen_integrantes": origen,
            "integrantes": integrantes,
            "asignacion": asignacion,
            "a_mano": [n for n in asignacion if (path.name, n) in elegido],
            "bloqueo": bloqueo,
            "sin_roles": bool(sin_roles) and not bloqueo,
        })

    con_correo = {i["correo"].lower()
                  for g in grupos if not g["bloqueo"]
                  for i in g["integrantes"] if i["correo"]}

    # Un alumno con dos correos en la tarea: el de su entrega y el de otra, o
    # uno distinto en feedback_<T>.csv. Se avisa aquí y en Inicio.
    dos = dos_correos(
        [{"nombre": i["nombre"], "correo": i["correo"], "archivo": g["archivo"]}
         for g in grupos if not g["bloqueo"] for i in g["integrantes"]]
        + [{"nombre": f.get("alumno_nombre", ""), "correo": _correo_de(f), "archivo": f.get("grupo_archivo", "")}
           for filas_ in feedback.values() for f in filas_])

    # Alguien que aparece en dos entregas recibiría dos preguntas. Pasó en T2 de
    # 2026-2: un alumno subió una versión propia además de la de su grupo.
    donde: dict[str, list[str]] = {}
    for g in grupos:
        if g["bloqueo"]:
            continue
        for i in g["integrantes"]:
            if i["correo"]:
                donde.setdefault(i["correo"].lower(), []).append(g["archivo"])
    nombre_de = {a["correo"].lower(): a["nombre"] for a in alumnos}
    duplicados = [{"correo": c, "nombre": nombre_de.get(c, c), "archivos": archivos_}
                  for c, archivos_ in sorted(donde.items()) if len(archivos_) > 1]
    # Un correo repetido en alumnos.csv es una persona: no se lista dos veces.
    # Las filas sin correo siguen apareciendo, porque nunca van a recibir nada.
    filas_lista = datos.alumnos.leer()
    con_su_correo, repetidos_en_lista = una_por_correo(filas_lista)
    roster = ([(a.get("Nombre", ""), a["Correo"].strip().lower()) for a in con_su_correo]
              + [(a.get("Nombre", ""), "") for a in filas_lista if not (a.get("Correo") or "").strip()])
    sin_entrega = [n for n, c in roster if c not in con_correo]

    return {
        "tarea": tarea,
        "carpeta": entregas_dir,
        "grupos": grupos,
        "sin_entrega": sin_entrega,
        "duplicados": duplicados,
        "repetidos_en_lista": repetidos_en_lista,
        "dos_correos": dos,
        "identicos": [{"archivo": r, "igual_a": q} for r, q in repetidos.items()],
        "desempacados": desempacados,
        "rar_omitidos": rar_omitidos,
        "total_roster": len(roster),
        "contexto": _contexto.resumen(),
    }


def imprimir(informe: dict) -> int:
    """Deja el chequeo en pantalla. Devuelve cuántas cosas piden intervención."""
    from modulos import semestre as _sem

    print(f"=== Chequeo previo — {informe['tarea']} ===")
    print(f"[CHEQUEO] semestre {_sem.activo_o_error()}")
    print(f"Entregas en {informe['carpeta']}")
    print(_contexto.describir(informe["contexto"]) + "\n")

    # Lo que puede mandarle dos correos a un alumno, o contarlo mal: va primero.
    if informe.get("repetidos_en_lista"):
        print(f"⚠ Atención: {aviso_repetidos(informe['repetidos_en_lista'])}\n")
    for d in informe.get("dos_correos", []):
        print(f"⚠ Atención: {aviso_dos_correos(informe['tarea'], d)}\n")
    if informe.get("desempacados"):
        print(f"Abrí los .rar: {', '.join(informe['desempacados'])}\n")
    for o in informe.get("rar_omitidos", []):
        print(f"⚠ {o}")

    if not informe["grupos"]:
        print("No hay HTMLs en esa carpeta. Súbelos desde la app, en "
              "Configuración › Tareas › Entregas.")
        return 1

    pendientes = 0
    a_generar = 0

    for g in informe["grupos"]:
        print(f"[{g['archivo']}]")
        if g["fuente"] != g["archivo"]:
            print(f"  el HTML viene sin código: se lee {g['fuente']}")
        cortes = "  ".join(f"p{n}={c}" for n, c in g["secciones"].items())
        print(f"  secciones: {cortes}")

        if g.get("identico_a"):
            print(f"  ⊘ mismo contenido que {g['identico_a']}: se genera una sola vez, con ese archivo\n")
            continue

        if g["bloqueo"]:
            print("  ✗ SE VA A SALTAR — no se llama al modelo:")
            for m in g["bloqueo"]:
                print(f"      - {m}")
            pendientes += 1
            print()
            continue

        print(f"  integrantes según: {g['origen_integrantes']}")
        if g["sin_roles"]:
            print("  ⚠  Sin tabla de roles: se reparten las preguntas. "
                  "Revisa la asignación antes de generar.")

        for i in g["integrantes"]:
            asignada = g["asignacion"].get(i["nombre"], "")
            marca = "*" if i["nombre"] in g["a_mano"] else ""
            etiqueta = f" [{asignada}{marca}]" if asignada else ""
            if i["correo"]:
                elegido = (" (elegido a mano)" if i.get("correo_a_mano") else
                           f" (ya estaba en feedback_{informe['tarea']}.csv)" if i.get("correo_en_feedback")
                           else "")
                print(f"    ✓ {i['nombre']:28s}{etiqueta:6s} → {i['correo']}{elegido}")
                a_generar += 1
            else:
                print(f"    ⚠ {i['nombre']:28s}{etiqueta:6s} → SIN CORREO, hay que elegirlo a mano")
                for nombre, correo, sim in i["candidatos"]:
                    print(f"        candidato: {nombre:30s} {correo:34s} (parecido {sim})")
                if not i["candidatos"]:
                    print("        (ningún candidato razonable en el roster)")
                pendientes += 1
        print()

    for d in informe.get("duplicados", []):
        print(f"⚠ {d['nombre']} aparece en {len(d['archivos'])} entregas: "
              f"{', '.join(d['archivos'])}. Recibe una sola pregunta, la de la primera.")
        pendientes += 1
    pendientes += len(informe.get("dos_correos", []))

    print("-" * 60)
    print(f"Preguntas que se generarían ahora: {a_generar}")
    print(f"Grupos que se saltarían: {sum(1 for g in informe['grupos'] if g['bloqueo'])}")
    if informe.get("identicos"):
        print(f"Archivos repetidos (mismo contenido, no se pagan dos veces): {len(informe['identicos'])}")
    print(f"Cosas que piden intervención: {pendientes}")

    print(f"\nDel roster ({informe['total_roster']} personas), quedan sin pregunta "
          f"{len(informe['sin_entrega'])}:")
    for nombre in informe["sin_entrega"]:
        print(f"   - {nombre}")
    print("\n(Incluye al equipo docente si está en el roster: revisa la lista, "
          "no todos son alumnos que no entregaron.)")

    return pendientes


def main(tarea: str) -> int:
    return imprimir(revisar(tarea))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    tarea = args[0].upper() if args else config.TAREA_DEFAULT
    sys.exit(0 if main(tarea) == 0 else 0)
