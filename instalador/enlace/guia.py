"""
La guía de instalación (docs/guia_instalacion/) dentro del enlace.

La página no repite la guía: la toma de los mismos archivos, así que lo que se
corrige en la guía se corrige en la página. Hay dos usos:

- `/guia`: la guía entera, en una página con índice (`pagina()`);
- la ayuda de cada paso del enlace: las secciones marcadas con un comentario
  justo antes de su título, que no se ve al leer el markdown:

      <!-- enlace: correo -->
      ## 2.1 El correo del curso

  La sección va desde ese título hasta el siguiente del mismo nivel o mayor.
  Una sección puede servir a varios pasos (`<!-- enlace: correo, avance -->`)
  y un paso puede tener varias secciones, en el orden de la guía.

    python -m instalador.enlace.guia --revisar    # qué sección ayuda a cada paso

El markdown es el subconjunto que usa la guía: títulos, párrafos, listas
(numeradas o no) con bloques anidados por sangría, bloques ```, tablas con |,
y en línea `código`, **negrita**, *cursiva* y [enlaces](...).
"""

from __future__ import annotations

import argparse
import html
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from ..comun import RAIZ

CARPETA = RAIZ / "docs" / "guia_instalacion"
PRINCIPAL = "03_instalar.md"  # la página de la guía que sigue los pasos del enlace
# Los pasos de la página (estatico/enlace.js), en orden, y después el
# mantenimiento: la página de un curso instalado y cada una de sus operaciones.
PASOS = ("inicio", "google", "curso", "cuestionario", "correo", "openai", "cloudflare", "proyecto",
         "equipo", "revisar", "avance", "final",
         "mantener", "op_estado", "op_actualizar", "op_acceso", "op_credenciales", "op_cuestionario",
         "op_desmontar")
_MARCA = re.compile(r"^<!--\s*enlace:\s*([a-z_,\s]+?)\s*-->\s*$")
_TITULO = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_ITEM = re.compile(r"^(\s*)([-*]|\d+\.)\s+")
# Las secciones escritas para la terminal llevan, en la ayuda de la página,
# cómo se traduce lo que dicen a los botones del enlace.
_DE_TERMINAL = re.compile(r"presione Enter|corra de nuevo|Ctrl\+C|responda `s`|vuelva a la terminal", re.I)
NOTA_TERMINAL = ('<p class="nota">Esta sección vale también para la terminal. En esta página, «presione Enter» '
                 'es «Seguir», responder <code>s</code> es «Sí», «corra de nuevo» es «Retomar» y Ctrl+C es '
                 '«Detener la instalación».</p>')


def _slug(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", sin_tildes.lower()).strip("-") or "seccion"


def capitulos(carpeta: Path = CARPETA) -> list[Path]:
    """README primero y después 01_…, 02_…, en orden."""
    numerados = sorted(p for p in carpeta.glob("[0-9][0-9]_*.md"))
    leeme = carpeta / "README.md"
    return ([leeme] if leeme.exists() else []) + numerados


def id_capitulo(p: Path) -> str:
    return "cap-" + p.stem.lower()


# ---------------------------------------------------------------- en línea


def _en_linea(texto: str, enlace) -> str:
    """`código`, **negrita**, *cursiva* y [texto](dirección); el resto, escapado."""
    # El código se aparta primero, para que **`un mensaje`** quede en negrita
    # y lo que está dentro del código no se lea como marcas.
    codigos: list[str] = []

    def apartar(m: re.Match) -> str:
        codigos.append(f"<code>{html.escape(m.group(1), quote=False)}</code>")
        return f"\x00{len(codigos) - 1}\x00"

    t = re.sub(r"`([^`]+)`", apartar, texto.replace("\x00", ""))
    t = html.escape(t, quote=False)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: enlace(m.group(1), html.unescape(m.group(2))), t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
    return re.sub(r"\x00(\d+)\x00", lambda m: codigos[int(m.group(1))], t)


# ---------------------------------------------------------------- bloques


def _sangria(linea: str) -> int:
    return len(linea) - len(linea.lstrip(" "))


def _quitar(linea: str, n: int) -> str:
    return linea[min(n, _sangria(linea)):]


def _empieza_bloque(linea: str) -> bool:
    s = linea.lstrip(" ")
    return bool(s.startswith("```") or s.startswith("|") or _TITULO.match(s) or _ITEM.match(linea))


@dataclass
class _Render:
    enlace: object
    titulo: object  # (nivel, texto) -> html

    def bloques(self, lineas: list[str]) -> str:
        salida: list[str] = []
        i = 0
        while i < len(lineas):
            linea = lineas[i]
            if not linea.strip():
                i += 1
                continue
            s = linea.lstrip(" ")
            if s.startswith("```"):
                base = _sangria(linea)
                fin = next((j for j in range(i + 1, len(lineas)) if lineas[j].strip().startswith("```")),
                           len(lineas))
                codigo = "\n".join(_quitar(x, base) for x in lineas[i + 1:fin])
                salida.append(f"<pre><code>{html.escape(codigo, quote=False)}</code></pre>")
                i = fin + 1
                continue
            if s.startswith("|"):
                fin = next((j for j in range(i, len(lineas)) if not lineas[j].lstrip().startswith("|")),
                           len(lineas))
                salida.append(self.tabla([x.strip() for x in lineas[i:fin]]))
                i = fin
                continue
            t = _TITULO.match(s)
            if t:
                salida.append(self.titulo(len(t.group(1)), t.group(2)))
                i += 1
                continue
            if _ITEM.match(linea):
                html_lista, i = self.lista(lineas, i)
                salida.append(html_lista)
                continue
            parrafo = []
            while i < len(lineas) and lineas[i].strip() and not (parrafo and _empieza_bloque(lineas[i])):
                parrafo.append(lineas[i].strip())
                i += 1
            salida.append(f"<p>{_en_linea(' '.join(parrafo), self.enlace)}</p>")
        return "\n".join(salida)

    def lista(self, lineas: list[str], i: int) -> tuple[str, int]:
        primera = _ITEM.match(lineas[i])
        base = len(primera.group(1))
        numerada = primera.group(2)[0].isdigit()
        items: list[list[str]] = []
        while i < len(lineas):
            m = _ITEM.match(lineas[i])
            if not m or len(m.group(1)) != base or m.group(2)[0].isdigit() != numerada:
                break
            ancho = m.end()
            contenido = [lineas[i][ancho:]]
            i += 1
            while i < len(lineas):
                linea = lineas[i]
                if not linea.strip():
                    # Una línea en blanco sigue el ítem si lo que viene después está sangrado.
                    j = next((k for k in range(i, len(lineas)) if lineas[k].strip()), len(lineas))
                    if j < len(lineas) and _sangria(lineas[j]) >= ancho:
                        contenido.extend([""] * (j - i))
                        i = j
                        continue
                    break
                if _sangria(linea) >= ancho:
                    contenido.append(_quitar(linea, ancho))
                elif contenido[-1].strip() and not _empieza_bloque(linea):
                    contenido.append(linea.strip())  # el párrafo del ítem sigue sin sangría
                else:
                    break
                i += 1
            items.append(contenido)
            # Un blanco entre ítems de la misma lista no la corta.
            j = i
            while j < len(lineas) and not lineas[j].strip():
                j += 1
            if j < len(lineas) and j > i:
                m = _ITEM.match(lineas[j])
                if m and len(m.group(1)) == base and m.group(2)[0].isdigit() == numerada:
                    i = j
        html_items = []
        for contenido in items:
            simple = all(x.strip() for x in contenido) and not any(_empieza_bloque(x) for x in contenido[1:])
            cuerpo = (_en_linea(" ".join(x.strip() for x in contenido), self.enlace) if simple
                      else self.bloques(contenido))
            html_items.append(f"<li>{cuerpo}</li>")
        if numerada:
            inicio = int(primera.group(2)[:-1])
            abre = f'<ol start="{inicio}">' if inicio != 1 else "<ol>"
            return abre + "".join(html_items) + "</ol>", i
        return "<ul>" + "".join(html_items) + "</ul>", i

    def tabla(self, filas: list[str]) -> str:
        celdas = lambda f: [c.strip() for c in f.strip().strip("|").split("|")]  # noqa: E731
        cabeza = celdas(filas[0])
        guiones = len(filas) > 1 and set(filas[1]) <= set("|-: ")
        cuerpo = filas[2:] if guiones else filas[1:]
        th = "".join(f"<th>{_en_linea(c, self.enlace)}</th>" for c in cabeza)
        tr = "".join("<tr>" + "".join(f"<td>{_en_linea(c, self.enlace)}</td>" for c in celdas(f)) + "</tr>"
                     for f in cuerpo)
        return f'<div class="tabla"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


# ---------------------------------------------------------------- la guía


@dataclass
class Seccion:
    capitulo: Path
    nivel: int
    titulo: str
    ancla: str
    pasos: list[str]
    lineas: list[str] = field(default_factory=list)
    padre: str = ""  # el título que la contiene, para las de nivel 3 o más («2.1 El correo del curso»)


class Guia:
    def __init__(self, carpeta: Path = CARPETA):
        self.carpeta = carpeta
        self.caps = capitulos(carpeta)
        self.nombres = {p.name: p for p in self.caps}
        self.anclas: dict[tuple[str, str], str] = {}
        self.secciones: list[Seccion] = []
        self.errores: list[str] = []
        self._leer()

    def _leer(self) -> None:
        usadas: set[str] = set()
        for cap in self.caps:
            lineas = cap.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
            pendientes: list[str] | None = None
            abiertas: list[Seccion] = []
            pila: list[tuple[int, str]] = []  # los títulos que contienen la línea actual
            en_codigo = False
            for n, linea in enumerate(lineas, 1):
                if linea.strip().startswith("```"):
                    en_codigo = not en_codigo
                t = None if en_codigo else _TITULO.match(linea)
                marca = None if en_codigo else _MARCA.match(linea.strip())
                if t:
                    nivel, texto = len(t.group(1)), t.group(2)
                    ancla = _slug(texto)
                    k = 2
                    while ancla in usadas:
                        ancla, k = f"{_slug(texto)}-{k}", k + 1
                    usadas.add(ancla)
                    self.anclas[(cap.name, texto)] = ancla
                    abiertas = [s for s in abiertas if s.nivel < nivel]
                    pila = [x for x in pila if x[0] < nivel]
                    padre = pila[-1][1] if pila and pila[-1][0] >= 2 else ""
                    pila.append((nivel, texto))
                    if pendientes:
                        s = Seccion(cap, nivel, texto, ancla, pendientes, padre=padre)
                        self.secciones.append(s)
                        abiertas.append(s)
                        pendientes = None
                        continue
                if pendientes is not None and linea.strip():
                    self.errores.append(f"{cap.name}:{n}: la marca «enlace» no está justo antes de un título")
                    pendientes = None
                if marca:
                    pasos = [p.strip() for p in marca.group(1).split(",") if p.strip()]
                    desconocidos = [p for p in pasos if p not in PASOS]
                    if desconocidos:
                        self.errores.append(f"{cap.name}:{n}: paso desconocido: {', '.join(desconocidos)}")
                    pendientes = [p for p in pasos if p in PASOS]
                    continue
                for s in abiertas:
                    s.lineas.append(linea)

    # ------------------------------------------------------------ enlaces

    def _enlace(self, base: str):
        """Cómo se escribe un enlace: a otro capítulo, a su lugar en /guia; afuera, en otra pestaña."""
        def enlace(texto: str, destino: str) -> str:
            archivo, _, fragmento = destino.partition("#")
            if archivo in self.nombres or (not archivo and fragmento):
                ancla = fragmento or id_capitulo(self.nombres[archivo])
                destino_html = html.escape(base + "#" + ancla)
                nueva = ' target="_blank"' if base else ""
                return f'<a href="{destino_html}"{nueva}>{texto}</a>'
            if re.match(r"https?://", destino):
                return f'<a href="{html.escape(destino)}" target="_blank" rel="noopener">{texto}</a>'
            return texto
        return enlace

    # ------------------------------------------------------------ salida

    def ayudas(self) -> dict[str, list[dict]]:
        """{paso: [{titulo, ancla, html}]}: la ayuda de cada paso, con los títulos
        bajados para que queden dentro del panel."""
        r = _Render(self._enlace("/guia"), None)
        salida: dict[str, list[dict]] = {p: [] for p in PASOS}
        # Primero la página que describe el enlace; después las demás, en el orden de la guía.
        for s in sorted(self.secciones, key=lambda s: s.capitulo.name != PRINCIPAL):
            r.titulo = lambda nivel, texto, s=s: (
                f"<h{min(6, nivel - s.nivel + 3)}>{_en_linea(texto, r.enlace)}</h{min(6, nivel - s.nivel + 3)}>")
            cuerpo = r.bloques(s.lineas)
            if _DE_TERMINAL.search("\n".join(s.lineas)):
                cuerpo = NOTA_TERMINAL + cuerpo
            for paso in s.pasos:
                titulo = f"{s.padre} › {s.titulo}" if s.padre else s.titulo
                salida[paso].append({"titulo": titulo, "ancla": s.ancla, "html": cuerpo,
                                     "capitulo": s.capitulo.name})
        return salida

    def cuerpo(self) -> tuple[str, str]:
        """(índice, cuerpo) de la guía entera."""
        indice, partes = [], []
        for cap in self.caps:
            md = cap.read_text(encoding="utf-8").replace("\r\n", "\n")
            md = re.sub(r"<!--.*?-->", "", md, flags=re.S)

            def titulo(nivel, texto, cap=cap):
                ancla = self.anclas.get((cap.name, texto), _slug(texto))
                if nivel <= 2:
                    indice.append((nivel, texto, ancla))
                return f'<h{nivel} id="{ancla}">{_en_linea(texto, self._enlace(""))}</h{nivel}>'

            r = _Render(self._enlace(""), titulo)
            partes.append(f'<section id="{id_capitulo(cap)}">{r.bloques(md.split(chr(10)))}</section>')
        lis = "".join(f'<li class="n{nivel}"><a href="#{ancla}">{html.escape(texto)}</a></li>'
                      for nivel, texto, ancla in indice)
        return f"<ol class=\"indice\">{lis}</ol>", "\n".join(partes)

    def pagina(self) -> str:
        indice, cuerpo = self.cuerpo()
        return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Guía de instalación</title>
<link rel="stylesheet" href="/estatico/enlace.css">
</head>
<body class="guia">
<header class="barra"><a href="/">Volver al enlace de instalación</a></header>
<main class="guia-completa">
<nav aria-label="Índice"><h2>Índice</h2>{indice}</nav>
<article>{cuerpo}</article>
</main>
</body>
</html>
"""

    def revisar(self) -> list[str]:
        """Los problemas de las marcas: pasos sin ayuda, marcas mal puestas."""
        problemas = list(self.errores)
        ayudas = self.ayudas()
        for paso in PASOS:
            if not ayudas[paso]:
                problemas.append(f"el paso «{paso}» no tiene ninguna sección de la guía")
        return problemas


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m instalador.enlace.guia",
                                description="La guía de instalación tal como la muestra el enlace.")
    p.add_argument("--revisar", action="store_true", help="qué sección ayuda a cada paso, y los problemas")
    p.add_argument("--html", metavar="ARCHIVO", help="escribe la guía entera en un archivo HTML")
    args = p.parse_args(argv)
    g = Guia()
    if args.html:
        Path(args.html).write_text(g.pagina(), encoding="utf-8")
    if args.revisar or not args.html:
        for paso, secciones in g.ayudas().items():
            print(f"{paso}:")
            for s in secciones:
                print(f"  {s['capitulo']} › {s['titulo']}")
        problemas = g.revisar()
        for x in problemas:
            print(f"✗ {x}")
        return 1 if problemas else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
