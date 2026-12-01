"""
El manual de usuario con lo que un curso tiene encendido.

Las fuentes están en docs/manual/: una sección por archivo `NNN_nombre.md`,
en el orden del número, con un encabezado

    ---
    titulo: Enviar las preguntas
    modulos: tests
    ---

`modulos` es «siempre» o ids de MODULOS (web/public/modulos.js) separados por
coma: la sección se muestra si alguno está a la vista, con la misma regla que
el sitio (seMuestra: encendido y, si trabaja sobre Tests, con Tests). Un id que
modulos.js todavía no conoce no se muestra. Los comentarios <!-- --> son notas
para quien mantiene el manual y no salen.

La página /ayuda filtra en el navegador las secciones de web/public/manual.js,
que se genera con --sitio; pruebas/manual.py revisa que esté al día y que la
página y este módulo elijan lo mismo. El instalador deja el manual del
profesor en HTML al lado del .env.

Uso:
    python -m modulos.manual                              # todo, en markdown
    python -m modulos.manual --modulos tests,seguimiento  # solo lo de esos módulos
    python -m modulos.manual --modulos tareas --html manual.html --curso IN3401
    python -m modulos.manual --sitio                      # reescribe web/public/manual.js
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CARPETA = RAIZ / "docs" / "manual"
MODULOS_JS = RAIZ / "web" / "public" / "modulos.js"
SITIO_JS = RAIZ / "web" / "public" / "manual.js"

SIEMPRE = "siempre"
_ARCHIVO = re.compile(r"^\d{3}_[a-z0-9_]+\.md$")
_COMENTARIO = re.compile(r"<!--.*?-->", re.DOTALL)


class ManualError(ValueError):
    pass


@dataclass(frozen=True)
class Seccion:
    archivo: str
    titulo: str
    modulos: tuple[str, ...]  # vacío: siempre
    cuerpo: str               # el markdown, sin encabezado ni comentarios


@dataclass(frozen=True)
class Modulo:
    id: str
    nombre: str
    requiere: str | None


# ---------------------------------------------------------------- fuentes

def leer_seccion(p: Path) -> Seccion:
    texto = p.read_text(encoding="utf-8").replace("\r\n", "\n")
    m = re.match(r"---\n(.*?)\n---\n", texto, re.DOTALL)
    if not m:
        raise ManualError(f"{p.name}: falta el encabezado entre líneas ---")
    campos = {}
    for linea in m.group(1).splitlines():
        clave, dos_puntos, valor = linea.partition(":")
        if not dos_puntos:
            raise ManualError(f"{p.name}: línea del encabezado sin «clave: valor»: {linea!r}")
        campos[clave.strip()] = valor.strip()
    titulo, modulos = campos.get("titulo", ""), campos.get("modulos", "")
    if not titulo or not modulos:
        raise ManualError(f"{p.name}: el encabezado necesita «titulo» y «modulos»")
    ids = () if modulos == SIEMPRE else tuple(x.strip() for x in modulos.split(","))
    if any(not re.fullmatch(r"[a-z]+", x) for x in ids):
        raise ManualError(f"{p.name}: «modulos» es «siempre» o ids separados por coma: {modulos!r}")
    cuerpo = _COMENTARIO.sub("", texto[m.end():]).strip() + "\n"
    return Seccion(p.name, titulo, ids, cuerpo)


def secciones(carpeta: Path = CARPETA) -> list[Seccion]:
    """Las secciones, en orden. Lo que no se llama NNN_nombre.md (las dudas) no es del manual."""
    return [leer_seccion(p) for p in sorted(carpeta.iterdir()) if _ARCHIVO.match(p.name)]


def modulos_del_sitio(ruta: Path = MODULOS_JS) -> list[Modulo]:
    """MODULOS de modulos.js: la lista que también usa la página."""
    fuente = ruta.read_text(encoding="utf-8")
    m = re.search(r"export const MODULOS = \[(.*?)\n\];", fuente, re.DOTALL)
    if not m:
        raise ManualError(f"No encontré MODULOS en {ruta.name}")
    salida = []
    for bloque in re.split(r"\{\s*(?=id:)", m.group(1))[1:]:
        campo = lambda c: (re.search(rf'\b{c}:\s*"([^"]*)"', bloque) or [None, None])[1]  # noqa: E731
        salida.append(Modulo(campo("id"), campo("nombre"), campo("requiere")))
    return salida


# ---------------------------------------------------------------- qué se muestra (gemelas de modulos.js)

def leer_modulos(valor: str | None, conocidos: list[Modulo]) -> set[str]:
    """leerModulos: el valor de MODULOS como conjunto de ids. Vacío o sin valor: todos."""
    ids = [m.id for m in conocidos]
    lista = [x.strip() for x in str(valor or "").split(",") if x.strip()]
    return {x for x in lista if x in ids} if lista else set(ids)


def se_muestra(activos: set[str], id_: str, conocidos: list[Modulo]) -> bool:
    """seMuestra, más una regla del manual: un id que el sitio no conoce no se muestra."""
    m = next((x for x in conocidos if x.id == id_), None)
    return m is not None and id_ in activos and (not m.requiere or m.requiere in activos)


def visible(s: Seccion, activos: set[str], conocidos: list[Modulo]) -> bool:
    return not s.modulos or any(se_muestra(activos, x, conocidos) for x in s.modulos)


def elegir(valor: str | None, todas: list[Seccion] | None = None,
           conocidos: list[Modulo] | None = None) -> list[Seccion]:
    """Las secciones que ve un curso con MODULOS = `valor`."""
    conocidos = modulos_del_sitio() if conocidos is None else conocidos
    activos = leer_modulos(valor, conocidos)
    return [s for s in (secciones() if todas is None else todas) if visible(s, activos, conocidos)]


# ---------------------------------------------------------------- markdown a HTML

def _en_linea(texto: str) -> str:
    """`código` y **negrita**; el resto, escapado."""
    partes = texto.split("`")
    salida = []
    for i, parte in enumerate(partes):
        if i % 2:
            salida.append(f"<code>{html.escape(parte, quote=False)}</code>")
        else:
            salida.append(re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(parte, quote=False)))
    return "".join(salida)


def _celdas(linea: str) -> list[str]:
    """«| a | b |» → ["a", "b"]."""
    return [c.strip() for c in linea.strip().strip("|").split("|")]


def _tabla(filas: list[str]) -> str:
    """Una tabla con | : la primera fila es el encabezado y la segunda, la de guiones."""
    cabeza = _celdas(filas[0])
    guiones = len(filas) > 1 and set(filas[1].strip()) <= set("|-: ")
    cuerpo = filas[2:] if guiones else filas[1:]
    th ="".join(f"<th>{_en_linea(c)}</th>" for c in cabeza)
    tr = "".join("<tr>" + "".join(f"<td>{_en_linea(c)}</td>" for c in _celdas(f)) + "</tr>" for f in cuerpo)
    return f'<div class="tabla-envoltura"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


def a_html(md: str, bajar: int = 1) -> str:
    """El subconjunto de markdown que usan las secciones: títulos (bajados `bajar`
    niveles: el ## de una sección queda bajo el título de la sección), párrafos,
    listas con - o 1., tablas con |, bloques ``` y, en línea, `código` y **negrita**."""
    lineas = _COMENTARIO.sub("", md).replace("\r\n", "\n").split("\n")
    salida: list[str] = []
    i = 0
    while i < len(lineas):
        linea = lineas[i]
        if not linea.strip():
            i += 1
            continue
        if linea.startswith("```"):
            fin = next((j for j in range(i + 1, len(lineas)) if lineas[j].startswith("```")), len(lineas))
            codigo = html.escape("\n".join(lineas[i + 1:fin]), quote=False)
            salida.append(f"<pre><code>{codigo}</code></pre>")
            i = fin + 1
            continue
        if linea.startswith("|"):
            fin = next((j for j in range(i, len(lineas)) if not lineas[j].startswith("|")), len(lineas))
            salida.append(_tabla(lineas[i:fin]))
            i = fin
            continue
        titulo = re.match(r"(#{1,6}) (.+)", linea)
        if titulo:
            n = min(6, len(titulo.group(1)) + bajar)
            salida.append(f"<h{n}>{_en_linea(titulo.group(2).strip())}</h{n}>")
            i += 1
            continue
        marca = re.match(r"(- |\d+\. )", linea)
        if marca:
            etiqueta = "ol" if marca.group(1)[0].isdigit() else "ul"
            patron = r"\d+\. " if etiqueta == "ol" else r"- "
            items: list[str] = []
            while i < len(lineas) and lineas[i].strip():
                actual = lineas[i]
                inicio = re.match(patron, actual)
                if inicio:
                    items.append(actual[inicio.end():].strip())
                elif items:
                    items[-1] += " " + actual.strip()  # la línea sigue el ítem anterior
                i += 1
            salida.append(f"<{etiqueta}>" + "".join(f"<li>{_en_linea(t)}</li>" for t in items) + f"</{etiqueta}>")
            continue
        parrafo = []
        while i < len(lineas) and lineas[i].strip() and not re.match(r"(#{1,6} |- |\d+\. |```|\|)", lineas[i]):
            parrafo.append(lineas[i].strip())
            i += 1
        salida.append(f"<p>{_en_linea(' '.join(parrafo))}</p>")
    return "\n".join(salida)


def ancla(s: Seccion) -> str:
    return "s-" + s.archivo.removesuffix(".md")


# ---------------------------------------------------------------- salidas

def _nombres(valor: str | None, conocidos: list[Modulo]) -> str:
    activos = leer_modulos(valor, conocidos)
    return ", ".join(m.nombre for m in conocidos if se_muestra(activos, m.id, conocidos))


def a_markdown(elegidas: list[Seccion], curso: str = "", modulos: str = "") -> str:
    cabeza = f"# Manual de usuario{f' — {curso}' if curso else ''}\n\n"
    if modulos:
        cabeza += f"Con lo que el curso tiene encendido: {modulos}.\n\n"
    cuerpos = []
    for s in elegidas:
        # Los ## de la sección bajan a ###, bajo el título de la sección.
        cuerpo = re.sub(r"^(#{1,5}) ", r"#\1 ", s.cuerpo, flags=re.MULTILINE)
        cuerpos.append(f"## {s.titulo}\n\n{cuerpo}")
    return cabeza + "\n".join(cuerpos)


_ESTILO = """
:root { --fondo: #fbfbfa; --texto: #1c1b1a; --tenue: #6b6866; --linea: #e4e1dd; --caja: #ffffff; --acento: #1a5490; }
@media (prefers-color-scheme: dark) { :root {
  --fondo: #191817; --texto: #eceae7; --tenue: #9a9693; --linea: #332f2c; --caja: #211f1e; --acento: #7aa9dd; } }
body { margin: 0; background: var(--fondo); color: var(--texto);
  font: 15px/1.55 ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 760px; margin: 0 auto; padding: 24px 16px 64px; }
h1 { font-size: 26px; margin: 0 0 8px; }
h2 { font-size: 20px; margin: 36px 0 10px; padding-top: 12px; border-top: 1px solid var(--linea); }
h3 { font-size: 17px; margin: 22px 0 8px; }
h4 { font-size: 15px; margin: 18px 0 6px; }
a { color: var(--acento); }
code { font-size: 13px; background: var(--caja); border: 1px solid var(--linea); border-radius: 4px; padding: 0 4px; }
pre { background: var(--caja); border: 1px solid var(--linea); border-radius: 8px; padding: 10px 12px; overflow-x: auto; }
pre code { border: 0; padding: 0; }
.tabla-envoltura { overflow-x: auto; margin: 10px 0; }
table { border-collapse: collapse; font-size: 14px; }
th, td { text-align: left; vertical-align: top; padding: 6px 10px; border-bottom: 1px solid var(--linea); }
th { font-weight: 600; color: var(--tenue); }
.tenue { color: var(--tenue); font-size: 13px; }
.indice { columns: 2 220px; padding-left: 20px; }
@media print { h2 { break-after: avoid; } .indice { columns: 1; } }
"""


def pagina_html(elegidas: list[Seccion], curso: str = "", modulos: str = "") -> str:
    """El manual como una página suelta, para guardarla o imprimirla."""
    titulo = f"Manual de usuario{f' — {curso}' if curso else ''}"
    indice = "".join(f'<li><a href="#{ancla(s)}">{html.escape(s.titulo)}</a></li>' for s in elegidas)
    cuerpo = "\n".join(f'<section id="{ancla(s)}">\n<h2>{html.escape(s.titulo)}</h2>\n{a_html(s.cuerpo)}\n</section>'
                       for s in elegidas)
    encendido = (f'<p class="tenue">Con lo que el curso tiene encendido: {html.escape(modulos)}. '
                 "Lo demás se prende en Configuración › La IA › Parámetros.</p>") if modulos else ""
    return ("<!doctype html>\n<html lang=\"es\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            f"<title>{html.escape(titulo)}</title>\n<style>{_ESTILO}</style>\n</head>\n<body>\n<main>\n"
            f"<h1>{html.escape(titulo)}</h1>\n{encendido}\n<ol class=\"indice\">{indice}</ol>\n{cuerpo}\n"
            "</main>\n</body>\n</html>\n")


def exportar(valor: str | None, formato: str = "html", curso: str = "") -> str:
    """El manual de un curso con MODULOS = `valor`, en «html» o «md»."""
    conocidos = modulos_del_sitio()
    elegidas = elegir(valor, conocidos=conocidos)
    nombres = _nombres(valor, conocidos)
    return pagina_html(elegidas, curso, nombres) if formato == "html" else a_markdown(elegidas, curso, nombres)


def js_del_sitio(todas: list[Seccion]) -> str:
    """web/public/manual.js: todas las secciones, con su HTML. La página elige cuáles mostrar."""
    filas = []
    for s in todas:
        filas.append("  {\n"
                     f"    archivo: {json.dumps(s.archivo)},\n"
                     f"    titulo: {json.dumps(s.titulo, ensure_ascii=False)},\n"
                     f"    modulos: {json.dumps(list(s.modulos))},\n"
                     f"    html: {json.dumps(a_html(s.cuerpo), ensure_ascii=False)},\n"
                     "  },")
    return ("// Generado con `python -m modulos.manual --sitio` desde docs/manual/. No se edita a mano:\n"
            "// pruebas/manual.py revisa que esté al día. Lo muestra ayuda.js (la página /ayuda).\n"
            "export const SECCIONES = [\n" + "\n".join(filas) + "\n];\n")


# ---------------------------------------------------------------- línea de comandos

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m modulos.manual",
                                description="Arma el manual de usuario con los módulos de un curso.")
    p.add_argument("--modulos", default=None,
                   help="ids separados por coma, como el parámetro MODULOS (vacío o sin la opción: todos)")
    p.add_argument("--html", metavar="ARCHIVO", help="escribe el manual en HTML en ese archivo")
    p.add_argument("--md", metavar="ARCHIVO", help="escribe el manual en markdown en ese archivo")
    p.add_argument("--curso", default="", help="el código del curso, para el título")
    p.add_argument("--sitio", action="store_true", help="reescribe web/public/manual.js")
    a = p.parse_args(argv)
    try:
        if a.sitio:
            SITIO_JS.write_text(js_del_sitio(secciones()), encoding="utf-8", newline="\n")
            print(f"Escribí {SITIO_JS.relative_to(RAIZ)}.")
            return 0
        conocidos = {m.id for m in modulos_del_sitio()}
        desconocidos = [x for x in (a.modulos or "").split(",") if x.strip() and x.strip() not in conocidos]
        if desconocidos:
            print(f"⚠ Módulos que el sitio no conoce, se ignoran: {', '.join(desconocidos)}", file=sys.stderr)
        if a.html:
            Path(a.html).write_text(exportar(a.modulos, "html", a.curso), encoding="utf-8")
            print(f"Escribí {a.html}.")
        if a.md:
            Path(a.md).write_text(exportar(a.modulos, "md", a.curso), encoding="utf-8")
            print(f"Escribí {a.md}.")
        if not a.html and not a.md:
            sys.stdout.write(exportar(a.modulos, "md", a.curso))
    except ManualError as e:
        print(f"✗ {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
