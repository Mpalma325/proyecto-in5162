"""
Envío de la pregunta de una instancia de test (una semana, en el formato antiguo).

A cada alumno le llega la versión que le corresponde según su grupo. Quién
falta por recibirla lo dice `datos.notas`; el envío queda registrado ahí y en
el log.
"""

import html
import sys

from modulos import datos
from modulos.escala import leer as _leer_escala
from modulos.mail import enviar_correo, texto_html
from modulos.mail.vista import mostrar_correo

from . import config
from modulos.semestre import configuracion as _configuracion

from .preguntas import SemanaInfo, asunto as _asunto, cargar_semana, nombres_de
from modulos.progreso import avanzar

SEMILLA_GRUPOS = config.GRUPO_SEED


def _cargar_template_correo() -> str:
    return (config.PROMPTS / "correo_pregunta.md").read_text(encoding="utf-8")


def _enunciado_html(texto: str) -> str:
    """El enunciado tal como se escribió: «x<y» no abre una etiqueta que se
    coma el resto, y cada salto de línea se ve. La vista previa de la página
    hace lo mismo (enunciadoHtml en web/public/preguntas.js)."""
    texto = texto.replace("\r\n", "\n").replace("\r", "\n")
    return html.escape(texto, quote=False).replace("\n", "<br>\n")


def _construir_bloque_preguntas(preguntas: list[str], legado: bool = True) -> str:
    estilo = ('border-left: 3px solid #ccc; margin: 10px 0; '
              'padding-left: 12px; color: #555;')
    # «de la semana» solo en el formato antiguo: una instancia nueva no es una semana.
    de = " de la semana" if legado else ""
    if len(preguntas) == 1:
        return (f'<p>La pregunta{de} es:</p>\n'
                f'<blockquote style="{estilo}">\n  {_enunciado_html(preguntas[0])}\n</blockquote>')
    bloques = [f'<p>Las preguntas{de} son:</p>']
    for i, p in enumerate(preguntas, start=1):
        bloques.append(f'<blockquote style="{estilo}">\n  {i}. {_enunciado_html(p)}\n</blockquote>')
    return "\n".join(bloques)


def _construir_cuerpo(template: str, alumno: dict, info: SemanaInfo, escala=None) -> str:
    nombre_corto = alumno["Nombre"].split()[0] if alumno.get("Nombre") else "estudiante"
    grupo_info = info.para_grupo(alumno.get("Grupo"))
    if "{ESCALA}" in template:
        # «4,0 a 7,0», de escala_notas.json; los correos de 2026-2 no lo usan.
        template = template.replace("{ESCALA}", (escala or _leer_escala()).rango())
    # El nombre, el tema, la fecha y el título los escribe el docente en
    # alumnos.csv y preguntas.csv: van como texto, igual que el enunciado.
    return (
        template
        .replace("{NOMBRE}", texto_html(nombre_corto))
        .replace("{TEMA}", texto_html(info.tema))
        .replace("{FECHA_ENTREGA}", texto_html(info.fecha_entrega))
        .replace("{BLOQUE_PREGUNTAS}", _construir_bloque_preguntas(grupo_info.preguntas, info.legado))
        # El id no se muestra: {SEMANA} es el número visible («2» en «Control 2»),
        # que en el formato antiguo es la semana misma.
        .replace("{SEMANA}", str(info.numero))
        .replace("{TITULO}", texto_html(info.nombre))
    )


def _grupo(alumno: dict, info: SemanaInfo) -> "_configuracion.Grupo":
    """El grupo con que se le envía: el suyo o, si no tiene uno que exista, el primero."""
    return _configuracion.grupo_efectivo(alumno.get("Grupo"), info.grupos)


def _cuantos(alumnos: list[dict], grupos) -> str:
    """«Grupo 1: 12 · Grupo 2: 12 · Grupo 3: 11», contando a todos los que tienen grupo."""
    return " · ".join(f"{g.nombre}: {n}" for g, n in datos.alumnos.cuantos_por_grupo(alumnos, grupos))


def _construir_asunto(info: SemanaInfo) -> str:
    return _asunto(info)


def _sin_repetidos(alumnos: list[dict]) -> tuple[list[dict], list[str]]:
    """Una fila por correo (sin mayúsculas ni espacios en los bordes), y los
    correos que venían repetidos. Sin esto, el alumno recibe dos veces la pregunta.

    Vale la última fila de cada correo, como en la corrección y los reportes
    (un diccionario por correo): así recibe la versión del grupo con que
    después se le corrige.
    """
    por_correo: dict[str, dict] = {}
    repetidos: list[str] = []
    for a in alumnos:
        clave = a["Correo"].strip().lower()
        if clave in por_correo and clave not in repetidos:
            repetidos.append(clave)
        por_correo[clave] = a
    return list(por_correo.values()), repetidos


def _anunciar_semestre() -> str:
    """Deja en pantalla sobre qué semestre se está trabajando.

    El semestre activo se toma de un archivo, no del comando, así que sin
    esto no hay forma de notar que se está operando el equivocado.
    """
    from modulos import semestre as _sem
    sid = _sem.activo_o_error()
    print(f"[ENVIAR] semestre {sid}")
    return sid


def main(semana: int, dry_run: bool = False) -> int:
    """Devuelve 0, o 1 si se pidió mandar de verdad una instancia en borrador."""
    _anunciar_semestre()
    info = cargar_semana(semana)
    if info.borrador:
        if not dry_run:
            # El motor también lo frena aquí: un envío programado que llega a su
            # hora después de que alguien volvió la instancia a borrador.
            print(f"✗ {info.nombre} está en borrador: confírmala en Configuración › Preguntas "
                  "antes de enviarla. No se mandó nada.")
            return 1
        print(f"({info.nombre} está en borrador: se puede simular, pero no enviar hasta confirmarla.)")

    if config.GRUPO_CONTROL_TRATAMIENTO and dry_run:
        # La simulación muestra los grupos que tocarían, sin guardarlos: el
        # motor sube todo archivo que el trabajo cambia, y el grupo de un
        # alumno no se cambia una vez puesto. Lo fija el primer envío real.
        alumnos, nuevos = datos.alumnos.con_grupos(SEMILLA_GRUPOS)
        if nuevos:
            print(f"Asignaría grupo a {nuevos} alumno(s) nuevo(s); la simulación no lo guarda.")
            if not _configuracion.es_legado(info.grupos):
                print("Quedarían así: " + _cuantos(alumnos, info.grupos))
    elif config.GRUPO_CONTROL_TRATAMIENTO:
        nuevos = datos.alumnos.asignar_grupos_faltantes(SEMILLA_GRUPOS)
        alumnos = datos.alumnos.leer()
        if nuevos:
            print(f"Asigné grupo a {nuevos} alumno(s) nuevo(s).")
            if not _configuracion.es_legado(info.grupos):
                print("Quedaron así: " + _cuantos(alumnos, info.grupos))
    else:
        alumnos = datos.alumnos.leer()

    alumnos, repetidos = _sin_repetidos([a for a in alumnos if a.get("Correo", "").strip()])
    if repetidos:
        print(f"⚠ Correo repetido en alumnos.csv, se envía una vez (vale la última fila): {', '.join(repetidos)}")
    # pendientes_de_envio devuelve los correos como vienen; se comparan
    # normalizados, o quien tiene «Ana@…» o un espacio en alumnos.csv no recibía nada.
    faltan = {c.strip().lower() for c in datos.notas.pendientes_de_envio(
        [a["Correo"] for a in alumnos], datos.TESTS, semana)}
    pendientes = [a for a in alumnos if a["Correo"].strip().lower() in faltan]

    if not pendientes:
        print("Nada por enviar.")
        return 0

    template = _cargar_template_correo()
    asunto = _construir_asunto(info)

    if dry_run:
        # Una vez cada versión, con los grupos que la reciben. En un semestre
        # de antes, control y tratamiento aunque reciban lo mismo, como siempre.
        if _configuracion.es_legado(info.grupos):
            versiones = [([g], info.para_grupo(g.clave)) for g in info.grupos]
            rotulo = lambda gs: gs[0].clave.upper()  # noqa: E731
        else:
            versiones = info.distintas()
            rotulo = lambda gs: nombres_de(gs, corto=True)  # noqa: E731
        for gs, gi in versiones:
            print(f"Preguntas {rotulo(gs)}:")
            for i, p in enumerate(gi.preguntas, 1):
                print(f"  P{i}: {p[:200]}{'...' if len(p) > 200 else ''}")
        for gs, _ in versiones:
            claves = {g.clave for g in gs}
            ej = next((a for a in pendientes if _grupo(a, info).clave in claves), None)
            if ej:
                print(f"\nEjemplo {rotulo(gs)} — {ej.get('Nombre')} → {ej.get('Correo')}")
                mostrar_correo(ej["Correo"].strip(), asunto, _construir_cuerpo(template, ej, info),
                               html=True, nombre=ej.get("Nombre", ""))
        # Se recorre igual, sin mandar nada, para que la página muestre la barra.
        for _ in avanzar(pendientes, "correos"):
            pass
        print(f"\nSe enviaría a {len(pendientes)} alumno(s).")
        return 0

    enviados = fallidos = 0
    for alumno in avanzar(pendientes, "correos"):
        correo = alumno["Correo"].strip()
        grupo = (alumno.get("Grupo", "control").strip().lower() if _configuracion.es_legado(info.grupos)
                 else _grupo(alumno, info).nombre)
        try:
            cuerpo = _construir_cuerpo(template, alumno, info)
            message_id = enviar_correo(correo, asunto, cuerpo, html=True)

            # se registra apenas sale el correo: si el proceso muere en el
            # siguiente alumno, este no puede quedar sin constancia de envío
            datos.notas.marcar_enviado(correo, datos.TESTS, semana)
            datos.log.registrar("envio", datos.TESTS, semana, correo,
                                MessageId=message_id)
            enviados += 1
            print(f"✓ {alumno.get('Nombre', '?'):30s} [{grupo}] → {correo}")
        except Exception as e:
            fallidos += 1
            datos.log.registrar("error", datos.TESTS, semana, correo, Detalle=str(e))
            print(f"✗ {alumno.get('Nombre', '?'):30s} [{grupo}] → {correo}: {e}")

    print(f"\n{enviados} enviado(s), {fallidos} fallido(s)")
    return 0


def _parsear_args() -> tuple[int, bool]:
    args = sys.argv[1:]
    semana, dry_run = None, False
    for a in args:
        if a.lower() == "--dry-run":
            dry_run = True
        elif a.isdigit():
            semana = int(a)
    if semana is None:
        try:
            semana = int(input("¿Semana? → ").strip())
        except (ValueError, EOFError):
            print("Semana inválida.")
            sys.exit(1)
    return semana, dry_run


if __name__ == "__main__":
    sys.exit(main(*_parsear_args()))
