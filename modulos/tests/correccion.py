"""
La corrección de un test: leerla, calcular la nota y armar el bloque del correo.

Hay dos formatos y se distinguen por el contenido:

- Nuevo (semestres que estrenan el prompt JSON). El modelo devuelve puntajes
  por pregunta y no escribe nota:

      {"preguntas": [{"rotulo": "P1", "respuesta": "…", "puntaje": 2, "justificacion": "…"}],
       "originalidad": "Media", "justificacion_originalidad": "…", "retroalimentacion": "…"}

  El código valida cada puntaje contra la rúbrica (0; 0,5; 1; 2; 3, hasta el
  `puntaje_maximo_pregunta` de la escala), calcula el logro (suma sobre
  máximo × bloques) y la nota con la escala del semestre (modulos/escala.py).
  Si el modelo devolvió menos bloques que preguntas, lo dice en `avisos`.
- Viejo (2026-2 y anteriores): el HTML con `NOTA FINAL`, leído con el
  extractor de siempre. El logro es la inversa de la nota en la escala.
- Con rúbrica (configuracion.json `"correccion": "rubrica"`, ver
  corregir_rubrica.py). El modelo pone un nivel de 1 a 5 por criterio y
  pregunta, y el código guarda la corrección completa:

      {"metodo": "rubrica", "valores": {"1": 0, "2": 1, "3": 2, "4": 3, "5": 3},
       "preguntas": [{"rotulo": "P1", "rubrica": "P1", "criterios": [
           {"id": "precision_conceptual", "nombre": "Precisión conceptual", "en_nota": true,
            "nivel": 4, "racional": "…"},
           {"id": "aplicacion_ejemplos", "nombre": "…", "en_nota": true, "aplica": false, "motivo": "…"}]}],
       "originalidad": "Alta", "retroalimentacion": ""}

  Cada nivel vale su número en `valores` sobre el mayor (por defecto 0, 1,
  2, 3 y 3: el nivel 4, correcta y completa, ya tiene el máximo). El logro de
  una pregunta es el promedio en los criterios que aplican y van a la nota;
  el de la corrección, el promedio de las preguntas; la nota sale con la
  escala. Un criterio con `"aplica": false` no se evalúa ni cuenta.
  `puntajes` es lo de cada pregunta llevado a la escala de la pauta (logro ×
  `puntaje_maximo_pregunta`), sin redondear: "3;2.5;7/3".

  La originalidad sale del criterio `originalidad`: el nivel medio entre las
  preguntas, menos de 2,5 es Baja, de 2,5 a menos de 3,5 es Media y 3,5 o
  más es Alta. Los niveles 1 y 2 reproducen un referente (la respuesta del
  curso o la de un asistente de IA), el 3 agrega elaboración propia sobre lo
  canónico y el 4 y el 5 traen contribuciones propias sustantivas. Sin ese
  criterio, la originalidad queda vacía.

`armar_html` arma el bloque que va en {EVALUACION} según `correo_muestra`
(configuracion.json): `nota` (puntaje por pregunta y la calificación),
`puntajes` (solo el puntaje por pregunta) o `nada` (solo comentarios y
originalidad). La calificación lleva la etiqueta de la escala
(Escala.etiqueta): «NOTA FINAL: 6,0», «LOGRO: 67 %» o «PUNTAJE: 6,5 / 10»;
con `puntaje` no va el PUNTAJE TOTAL de las preguntas, que se confundiría con
él. El HTML viejo sale tal cual con `nota`; con lo demás se le quitan las
líneas con números. Con rúbrica, cada criterio que aplica sale con su nombre,
su nivel (salvo con `nada`) y el racional como comentario; con `nota`, además
la calificación. Sin criterio de originalidad no hay línea ORIGINALIDAD.

`partes` (correo_partes de configuracion.json, ya leído con
configuracion.opciones_de) oculta o renombra las partes del bloque: el título,
RESPUESTA, EVALUACIÓN, JUSTIFICACIÓN, PUNTAJE TOTAL, ORIGINALIDAD, su
justificación y RETROALIMENTACIÓN. Sin `partes` sale todo con los rótulos de
siempre. Los números siguen además a `muestra`: una EVALUACIÓN a la vista con
`nada` no sale. El HTML viejo no tiene partes que tocar y sale como siempre.

`texto_docente` es la corrección para el equipo docente: siempre con
puntajes y NOTA FINAL. Lo usan el resumen y Probar criterio.

La gemela para la página es web/public/correccion.js; pruebas/correccion.py
compara las dos sobre los mismos casos.
"""

from __future__ import annotations

import json
import math
import re
from fractions import Fraction

from modulos import escala as _escala

JSON = "json"
HTML = "html"

NOTA = "nota"
PUNTAJES = "puntajes"
NADA = "nada"
MUESTRAS = (NOTA, PUNTAJES, NADA)


# --------------------------------------------------------------- formato viejo

def _normalizar_html_gpt(html: str) -> str:
    html = html.strip()
    if html.startswith("```"):
        html = re.sub(r'^```(?:html)?\s*', '', html)
        html = re.sub(r'\s*```$', '', html)
    return html.strip()


def extraer_nota_y_originalidad(html: str) -> tuple[str, str]:
    """La nota y la originalidad del HTML viejo (las líneas NOTA FINAL y ORIGINALIDAD)."""
    from bs4 import BeautifulSoup

    html = _normalizar_html_gpt(html)
    texto = BeautifulSoup(html, "html.parser").get_text("\n")

    nota = ""
    m = re.search(r'NOTA\s*FINAL\s*:?\s*([0-9]+(?:[.,][0-9]+)?)', texto, re.IGNORECASE)
    if m:
        nota = m.group(1).replace(".", ",")

    originalidad = ""
    # El ":" es obligatorio y debe ir al inicio de línea: si no, cualquier mención
    # de "originalidad" en el texto de retroalimentación se captura por error.
    # Primero la etiqueta en mayúsculas, como la escriben el prompt y el correo
    # armado: así no la tapa un criterio de rúbrica llamado «Originalidad: …».
    m = (re.search(r'^\s*ORIGINALIDAD\s*:\s*([^\n]+)', texto, re.MULTILINE)
         or re.search(r'^\s*ORIGINALIDAD\s*:\s*([^\n]+)', texto, re.IGNORECASE | re.MULTILINE))
    if m:
        valor = m.group(1).strip()
        for sep in ('.', '\n', '|', '<'):
            if sep in valor:
                valor = valor.split(sep)[0].strip()
        originalidad = valor

    return nota, originalidad


# Una línea con un número en el HTML viejo: la etiqueta (en negrita o no), su
# valor y el <br> que la cierra. Igual en correccion.js.
_LINEA_TOTALES = re.compile(
    r"(?:<(?:b|strong)>\s*)?(?:NOTA\s*FINAL|PUNTAJE\s*TOTAL)\s*:?\s*(?:</(?:b|strong)>)?[^<\n]*(?:<br\s*/?>)?\n?",
    re.IGNORECASE)
_LINEA_EVALUACION = re.compile(
    r"(?:<(?:b|strong)>\s*)?EVALUACI[OÓ]N\s*:\s*(?:</(?:b|strong)>)?[^<\n]*(?:<br\s*/?>)?\n?",
    re.IGNORECASE)
_PARRAFO_VACIO = re.compile(r"<p>\s*(?:<br\s*/?>\s*)*</p>\n?", re.IGNORECASE)


def quitar_numeros(html: str, muestra: str) -> str:
    """El HTML viejo sin los números que el semestre no muestra.

    `puntajes` quita PUNTAJE TOTAL y NOTA FINAL; `nada` quita además cada
    «EVALUACIÓN: x / 3». Con `nota` sale tal cual.
    """
    if muestra not in (PUNTAJES, NADA):
        return html
    salida = _LINEA_TOTALES.sub("", html)
    if muestra == NADA:
        salida = _LINEA_EVALUACION.sub("", salida)
    # Un <br> que quedó justo antes del cierre del párrafo, y los párrafos vacíos.
    salida = re.sub(r"<br\s*/?>\s*</p>", "</p>", salida, flags=re.IGNORECASE)
    return _PARRAFO_VACIO.sub("", salida)


# --------------------------------------------------------------- formato nuevo

JSON_ILEGIBLE = ("La IA devolvió un JSON incompleto o sin la lista de preguntas: no hay nota. "
                 "Vuelva a corregirla o corríjala manualmente.")


def _sin_cerco(texto) -> str:
    t = str(texto or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t)
        t = re.sub(r"\s*```$", "", t)
    return t


def parece_json(texto) -> bool:
    """Si el texto empieza como un objeto JSON, se entienda o no. El HTML viejo
    nunca empieza con «{»."""
    return _sin_cerco(texto).startswith("{")


def datos_json(texto) -> dict | None:
    """El objeto de una corrección del formato nuevo, o None si no lo es."""
    t = _sin_cerco(texto)
    if not t.startswith("{"):
        return None
    try:
        datos = json.loads(t)
    except ValueError:
        return None
    if isinstance(datos, dict) and isinstance(datos.get("preguntas"), list):
        return datos
    return None


def _coma(f: Fraction) -> str:
    """2 → "2"; 1/2 → "0,5". Para escribirle un puntaje a una persona."""
    return _punto(f).replace(".", ",")


def _punto(f: Fraction) -> str:
    """2 → "2"; 1/2 → "0.5". Como se guardan los puntajes en el log (Puntajes)."""
    if f.denominator == 1:
        return str(f.numerator)
    return repr(float(f))


def rubrica(escala: _escala.Escala) -> list[Fraction]:
    """Los puntajes que puede tener una pregunta: 0; 0,5; y los enteros hasta el máximo."""
    maximo = _escala._fraccion(escala.puntaje_maximo_pregunta)
    valores = [Fraction(0), Fraction(1, 2)] + [Fraction(i) for i in range(1, math.floor(maximo) + 1)]
    if maximo not in valores:
        valores.append(maximo)
    return [v for v in valores if v <= maximo]


def texto_rubrica(escala: _escala.Escala) -> str:
    return "; ".join(_coma(v) for v in rubrica(escala))


_NUMERO = re.compile(r"\d+(?:[.,]\d+)?")


def leer_puntaje(valor, escala: _escala.Escala) -> Fraction | None:
    """El puntaje como fracción, o None si no es uno de la rúbrica."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float, str)):
        return None
    if isinstance(valor, float) and not math.isfinite(valor):
        return None
    texto = valor.strip() if isinstance(valor, str) else repr(valor)
    if not _NUMERO.fullmatch(texto):
        return None
    f = Fraction(texto.replace(",", "."))
    return f if f in rubrica(escala) else None

def _texto_valor(valor) -> str:
    """Cómo se muestra un puntaje que no se entiende, en el aviso."""
    if isinstance(valor, str):
        return valor.strip() or "vacío"
    if valor is None:
        return "vacío"
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor)


def _texto(v) -> str:
    return v.strip() if isinstance(v, str) else ""


def _plural(n: int, uno: str, varios: str) -> str:
    return f"{n} {uno if n == 1 else varios}"


def leer(texto, escala: _escala.Escala | None = None, n_preguntas: int | None = None) -> dict:
    """La corrección del modelo (JSON o HTML) como diccionario, con la nota calculada.

    {"formato", "preguntas", "originalidad", "justificacion_originalidad",
     "retroalimentacion", "html", "puntajes", "logro", "nota", "problemas", "avisos"}

    `puntajes` ("3;2;0.5"), `logro` ("0.8333") y `nota` ("6,5") quedan vacíos
    si algún puntaje no se entiende; `problemas` dice cuál. `avisos` trae lo
    que conviene mirar sin impedir la nota (menos bloques que preguntas).
    `html` es el texto viejo tal cual (vacío en el formato nuevo).
    """
    escala = escala or _escala.POR_DEFECTO
    datos = datos_json(texto)
    if datos is None and parece_json(texto):
        # Empieza como JSON pero no se entiende (cortado por el límite de tokens,
        # o sin «preguntas»). No es el HTML viejo: sin nota y con el problema
        # dicho, para que no salga solo ni le llegue el JSON crudo al alumno.
        return {
            "formato": JSON, "preguntas": [], "originalidad": "", "justificacion_originalidad": "",
            "retroalimentacion": "", "html": "", "puntajes": "", "logro": "", "nota": "",
            "problemas": [JSON_ILEGIBLE], "avisos": [],
        }
    if datos is None:
        crudo = str(texto or "")
        nota, originalidad = extraer_nota_y_originalidad(crudo) if crudo.strip() else ("", "")
        try:
            logro = escala.logro(nota) if nota else None
        except ValueError:
            logro = None
        return {
            "formato": HTML, "preguntas": [], "originalidad": originalidad,
            "justificacion_originalidad": "", "retroalimentacion": "", "html": crudo,
            "puntajes": "", "logro": _escala.texto_logro(logro) if logro is not None else "",
            "nota": nota, "problemas": [], "avisos": [],
        }
    if datos.get("metodo") == RUBRICA:
        return _leer_rubrica(datos, escala, n_preguntas)

    preguntas = []
    for i, p in enumerate(datos.get("preguntas") or [], 1):
        p = p if isinstance(p, dict) else {}
        puntaje = p.get("puntaje")
        preguntas.append({
            "rotulo": _texto(p.get("rotulo")) or f"P{i}",
            "respuesta": _texto(p.get("respuesta")),
            "puntaje": puntaje if isinstance(puntaje, (int, float, str)) and not isinstance(puntaje, bool) else "",
            "justificacion": _texto(p.get("justificacion")),
        })
    c = {
        "formato": JSON, "preguntas": preguntas,
        "originalidad": _texto(datos.get("originalidad")),
        "justificacion_originalidad": _texto(datos.get("justificacion_originalidad")),
        "retroalimentacion": _texto(datos.get("retroalimentacion")),
        "html": "", "puntajes": "", "logro": "", "nota": "", "problemas": [], "avisos": [],
    }
    return calcular(c, escala, n_preguntas)


def calcular(c: dict, escala: _escala.Escala | None = None, n_preguntas: int | None = None) -> dict:
    """Valida los puntajes de una corrección nueva y calcula logro y nota. Devuelve otra."""
    escala = escala or _escala.POR_DEFECTO
    if c.get("metodo") == RUBRICA:
        return _calcular_rubrica(c, escala, n_preguntas)
    c = {**c, "preguntas": [dict(p) for p in c["preguntas"]], "problemas": [], "avisos": []}
    if c["formato"] != JSON:
        return c
    puntajes = []
    for p in c["preguntas"]:
        f = leer_puntaje(p["puntaje"], escala)
        if f is None:
            c["problemas"].append(f"{p['rotulo']}: el puntaje «{_texto_valor(p['puntaje'])}» no está en la "
                                  f"rúbrica ({texto_rubrica(escala)}).")
        else:
            p["puntaje"] = _punto(f)
        puntajes.append(f)
    _avisar_bloques(c, n_preguntas)
    if c["problemas"]:
        c.update(puntajes="", logro="", nota="")
        return c
    logro = escala.logro_de(puntajes)
    c.update(puntajes=";".join(_punto(f) for f in puntajes), logro=_escala.texto_logro(logro),
             nota=escala.texto(escala.nota(logro)))
    return c


def _avisar_bloques(c: dict, n_preguntas: int | None) -> None:
    """Sin preguntas es un problema; menos o más bloques que preguntas, un aviso."""
    if not c["preguntas"]:
        c["problemas"].append("La corrección no trae preguntas.")
    if n_preguntas and len(c["preguntas"]) and len(c["preguntas"]) != n_preguntas:
        n = len(c["preguntas"])
        if n < n_preguntas:
            c["avisos"].append(f"La IA devolvió {_plural(n, 'bloque', 'bloques')} para {n_preguntas} preguntas: "
                               f"puede haber juntado preguntas. La nota se calculó sobre {_plural(n, 'bloque', 'bloques')}.")
        else:
            c["avisos"].append(f"La IA devolvió {n} bloques para {_plural(n_preguntas, 'pregunta', 'preguntas')}.")


# --------------------------------------------------------------- con rúbrica

RUBRICA = "rubrica"
# Lo que vale cada nivel, antes de llevarlo de 0 a 1. criterios.json puede traer
# otros en "puntajes"; la corrección guarda en "valores" los que usó.
VALORES_NIVEL = {"1": 0, "2": 1, "3": 2, "4": 3, "5": 3}
NIVELES = (1, 2, 3, 4, 5)
# El id del criterio del que sale la originalidad.
CRITERIO_ORIGINALIDAD = "originalidad"


def leer_nivel(valor) -> int | None:
    """El nivel como entero de 1 a 5, o None si no lo es. Acepta 4, 4.0 y "4"."""
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        n = valor
    elif isinstance(valor, float):
        if not valor.is_integer():
            return None
        n = int(valor)
    elif isinstance(valor, str) and re.fullmatch(r"\s*[1-5]\s*", valor):
        n = int(valor.strip())
    else:
        return None
    return n if n in NIVELES else None


def _valores_leidos(crudo) -> dict[int, Fraction] | None:
    if not isinstance(crudo, dict):
        return None
    salida = {}
    for n in NIVELES:
        v = crudo.get(str(n))
        if isinstance(v, bool) or not isinstance(v, (int, float, str)):
            return None
        if isinstance(v, float) and not math.isfinite(v):
            return None
        texto = v.strip() if isinstance(v, str) else repr(v)
        if not _NUMERO.fullmatch(texto):
            return None
        salida[n] = Fraction(texto.replace(",", "."))
    return salida if max(salida.values()) > 0 else None


def valores_nivel(crudo=None) -> dict[int, Fraction]:
    """Lo que vale cada nivel, de 0 a 1: su número sobre el mayor. Si `crudo`
    no trae los cinco niveles con números no negativos, VALORES_NIVEL."""
    valores = _valores_leidos(crudo) or _valores_leidos(VALORES_NIVEL)
    tope = max(valores.values())
    return {n: v / tope for n, v in valores.items()}


def originalidad_de_nivel(suma: int, cuantos: int) -> str:
    """El nivel medio de originalidad (suma / cuantos) como Baja, Media o Alta.

    Menos de 2,5 es Baja; de 2,5 a menos de 3,5, Media; 3,5 o más, Alta.
    """
    if 2 * suma < 5 * cuantos:
        return "Baja"
    if 2 * suma < 7 * cuantos:
        return "Media"
    return "Alta"


def _originalidad_rubrica(preguntas: list[dict]) -> str:
    niveles = [leer_nivel(x["nivel"]) for p in preguntas for x in p["criterios"]
               if x["id"] == CRITERIO_ORIGINALIDAD and x["aplica"]]
    niveles = [n for n in niveles if n is not None]
    return originalidad_de_nivel(sum(niveles), len(niveles)) if niveles else ""


def _exacto(f: Fraction) -> str:
    """Un puntaje sin redondear: 2 → "2"; 5/2 → "2.5"; 7/3 → "7/3"."""
    resto = f.denominator
    for primo in (2, 5):
        while resto % primo == 0:
            resto //= primo
    if resto != 1:
        return f"{f.numerator}/{f.denominator}"
    if f.denominator == 1:
        return str(f.numerator)
    cifras = 0
    while 10 ** cifras % f.denominator:
        cifras += 1
    texto = str(f.numerator * (10 ** cifras // f.denominator)).rjust(cifras + 1, "0")
    return (texto[:-cifras] + "." + texto[-cifras:]).rstrip("0").rstrip(".")


def _copiar_rubrica(c: dict) -> dict:
    return {**c, "preguntas": [{**p, "criterios": [dict(x) for x in p["criterios"]]} for p in c["preguntas"]]}


def _leer_rubrica(datos: dict, escala: _escala.Escala, n_preguntas: int | None) -> dict:
    preguntas = []
    for i, p in enumerate(datos.get("preguntas") or [], 1):
        p = p if isinstance(p, dict) else {}
        criterios = []
        for x in p.get("criterios") if isinstance(p.get("criterios"), list) else []:
            x = x if isinstance(x, dict) else {}
            cid = _texto(x.get("id"))
            aplica = x.get("aplica") is not False
            nivel = x.get("nivel")
            criterios.append({
                "id": cid, "nombre": _texto(x.get("nombre")) or cid,
                "en_nota": x.get("en_nota") is not False, "aplica": aplica,
                "nivel": nivel if aplica and isinstance(nivel, (int, float, str)) and not isinstance(nivel, bool) else "",
                "racional": _texto(x.get("racional")) if aplica else "",
                "motivo": "" if aplica else _texto(x.get("motivo")),
            })
        preguntas.append({"rotulo": _texto(p.get("rotulo")) or f"P{i}", "respuesta": "", "puntaje": "",
                          "justificacion": "", "criterios": criterios})
    valores = datos.get("valores")
    c = {
        "formato": JSON, "metodo": RUBRICA, "preguntas": preguntas,
        "valores": valores if isinstance(valores, dict) else dict(VALORES_NIVEL),
        "originalidad": _originalidad_rubrica(preguntas) or _texto(datos.get("originalidad")),
        "justificacion_originalidad": _texto(datos.get("justificacion_originalidad")),
        "retroalimentacion": _texto(datos.get("retroalimentacion")),
        "html": "", "puntajes": "", "logro": "", "nota": "", "problemas": [], "avisos": [],
    }
    c = calcular(c, escala, n_preguntas)
    # Lo que la verificación automática no resolvió (modulos/tests/pasadas.py): un
    # aviso, así la corrección espera la revisión y no se aprueba en bloque.
    c["avisos"] += [f"{AVISO_VERIFICACION}{v}" for v in _verificacion(datos)]
    return c


AVISO_VERIFICACION = "Revisión automática: "


def _verificacion(datos: dict) -> list[str]:
    lista = datos.get("verificacion")
    return [t for t in (_texto(v) for v in lista) if t] if isinstance(lista, list) else []


def _calcular_rubrica(c: dict, escala: _escala.Escala, n_preguntas: int | None) -> dict:
    """Valida los niveles y calcula puntajes, logro y nota. Devuelve otra."""
    c = {**_copiar_rubrica(c), "problemas": [], "avisos": []}
    vale = valores_nivel(c.get("valores"))
    maximo = _escala._fraccion(escala.puntaje_maximo_pregunta)
    logros = []
    for p in c["preguntas"]:
        usados, malos = [], False
        for x in p["criterios"]:
            if not x["aplica"]:
                continue
            n = leer_nivel(x["nivel"])
            if n is None:
                malos = True
                c["problemas"].append(f"{p['rotulo']}: el nivel «{_texto_valor(x['nivel'])}» de {x['nombre']} "
                                      "no es un entero de 1 a 5.")
                continue
            x["nivel"] = n
            if x["en_nota"]:
                usados.append(vale[n])
        if not usados and not malos:
            c["problemas"].append(f"{p['rotulo']}: ningún criterio que aplica va a la nota.")
        logro = sum(usados, Fraction(0)) / len(usados) if usados and not malos else None
        p["puntaje"] = _exacto(logro * maximo) if logro is not None else ""
        logros.append(logro)
    _avisar_bloques(c, n_preguntas)
    if c["problemas"]:
        c.update(puntajes="", logro="", nota="")
        return c
    logro = sum(logros, Fraction(0)) / len(logros)
    c.update(puntajes=";".join(p["puntaje"] for p in c["preguntas"]), logro=_escala.texto_logro(logro),
             nota=escala.texto(escala.nota(logro)))
    return c


def niveles_compactos(c: dict) -> str:
    """«P1 4/–/3/2 · P2 3/3/3/2»: el nivel de cada criterio; «–» si no aplica."""
    return " · ".join(f"{p['rotulo']} " + "/".join(_texto_valor(x["nivel"]) if x["aplica"] else "–"
                                                  for x in p["criterios"])
                      for p in c["preguntas"])


def logro_exacto(puntajes: str, escala: _escala.Escala | None = None) -> Fraction | None:
    """El logro exacto de una lista de puntajes como la guarda el log ("3;2;0.5"), o None."""
    escala = escala or _escala.POR_DEFECTO
    partes = [p for p in str(puntajes or "").split(";") if p.strip()]
    if not partes:
        return None
    try:
        return escala.logro_de(partes)
    except (ValueError, ZeroDivisionError):
        return None


# --------------------------------------------------------------- decisiones del docente

def aplicar(c: dict, decision: dict | None, escala: _escala.Escala | None = None) -> tuple[dict, list[str]]:
    """La corrección nueva con lo que el docente cambió en Revisar, y la lista de cambios.

    La decisión trae solo lo que cambió: `puntajes` y `justificaciones` (listas
    por pregunta), `originalidad`, `retroalimentacion`. Con rúbrica, en vez
    de puntajes y justificaciones, `niveles` y `racionales`: una lista por
    pregunta de {id del criterio: valor}.
    """
    if c.get("metodo") == RUBRICA:
        return _aplicar_rubrica(c, decision, escala)
    d = decision or {}
    nueva = {**c, "preguntas": [dict(p) for p in c["preguntas"]]}
    cambios = []
    antes = ";".join(_texto_valor(p["puntaje"]) for p in c["preguntas"])
    puntajes = d.get("puntajes")
    if isinstance(puntajes, list):
        for p, valor in zip(nueva["preguntas"], puntajes):
            if valor is not None and valor != "":
                p["puntaje"] = valor
    justificaciones = d.get("justificaciones")
    if isinstance(justificaciones, list):
        if any(isinstance(j, str) and j.strip() != p["justificacion"]
               for p, j in zip(nueva["preguntas"], justificaciones)):
            cambios.append("justificaciones")
        for p, j in zip(nueva["preguntas"], justificaciones):
            if isinstance(j, str):
                p["justificacion"] = j.strip()
    for campo, nombre in (("originalidad", "originalidad"), ("retroalimentacion", "retroalimentación")):
        valor = d.get(campo)
        if isinstance(valor, str) and valor.strip() and valor.strip() != c.get(campo, ""):
            if campo == "originalidad":
                cambios.append(f"originalidad {c.get(campo) or '—'} → {valor.strip()}")
            else:
                cambios.append(nombre)
            nueva[campo] = valor.strip()
    nueva = calcular(nueva, escala)
    despues = ";".join(_texto_valor(p["puntaje"]) for p in nueva["preguntas"])
    if despues != antes:
        cambios.insert(0, f"puntajes {antes} → {despues}")
    return nueva, cambios


def _por_criterio(lista, preguntas: list[dict]):
    """(criterio, valor) de lo que la decisión trae para los criterios que aplican."""
    if not isinstance(lista, list):
        return
    for p, cambio in zip(preguntas, lista):
        if isinstance(cambio, dict):
            for x in p["criterios"]:
                if x["aplica"] and x["id"] in cambio:
                    yield x, cambio[x["id"]]


def _aplicar_rubrica(c: dict, decision: dict | None, escala: _escala.Escala | None) -> tuple[dict, list[str]]:
    d = decision or {}
    nueva = _copiar_rubrica(c)
    cambios = []
    antes = niveles_compactos(c)
    for x, valor in _por_criterio(d.get("niveles"), nueva["preguntas"]):
        if valor is not None and valor != "":
            x["nivel"] = valor
    tocados = False
    for x, valor in _por_criterio(d.get("racionales"), nueva["preguntas"]):
        if isinstance(valor, str):
            tocados = tocados or valor.strip() != x["racional"]
            x["racional"] = valor.strip()
    if tocados:
        cambios.append("racionales")
    # La originalidad la elige el docente o sale de los niveles (que pudo cambiar).
    valor = d.get("originalidad")
    if isinstance(valor, str) and valor.strip():
        nueva["originalidad"] = valor.strip()
    else:
        nueva["originalidad"] = _originalidad_rubrica(nueva["preguntas"]) or c["originalidad"]
    if nueva["originalidad"] != c["originalidad"]:
        cambios.append(f"originalidad {c['originalidad'] or '—'} → {nueva['originalidad']}")
    valor = d.get("retroalimentacion")
    if isinstance(valor, str) and valor.strip() and valor.strip() != c.get("retroalimentacion", ""):
        cambios.append("retroalimentación")
        nueva["retroalimentacion"] = valor.strip()
    nueva = calcular(nueva, escala)
    despues = niveles_compactos(nueva)
    if despues != antes:
        cambios.insert(0, f"niveles {antes} → {despues}")
    return nueva, cambios


def desde_decision(decision: dict | None, n_preguntas: int, escala: _escala.Escala | None = None) -> dict:
    """La corrección que escribe el docente a mano en el formato nuevo («Las corrijo yo»)."""
    d = decision or {}
    puntajes = d.get("puntajes") if isinstance(d.get("puntajes"), list) else []
    justificaciones = d.get("justificaciones") if isinstance(d.get("justificaciones"), list) else []
    n = max(len(puntajes), n_preguntas or 0)
    c = {
        "formato": JSON,
        "preguntas": [{"rotulo": f"P{i + 1}", "respuesta": "",
                       "puntaje": puntajes[i] if i < len(puntajes) and puntajes[i] is not None else "",
                       "justificacion": _texto(justificaciones[i]) if i < len(justificaciones) else ""}
                      for i in range(n)],
        "originalidad": _texto(d.get("originalidad")), "justificacion_originalidad": "",
        "retroalimentacion": _texto(d.get("retroalimentacion")),
        "html": "", "puntajes": "", "logro": "", "nota": "", "problemas": [], "avisos": [],
    }
    return calcular(c, escala)


# --------------------------------------------------------------- armado

def _esc(texto: str) -> str:
    """Como `escapar` de la página: &, <, > y comillas dobles."""
    return (str(texto).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _con_saltos(texto: str) -> str:
    return "<br>\n".join(_esc(linea) for linea in str(texto).replace("\r\n", "\n").split("\n"))


def _rotulo(p: dict) -> str:
    r = p["rotulo"]
    return r if r.endswith(".") else f"{r}."


def _puntaje_coma(valor) -> str:
    t = _texto_valor(valor)
    return t.replace(".", ",") if _NUMERO.fullmatch(t) else t


def _maximo(escala: _escala.Escala) -> str:
    return _coma(_escala._fraccion(escala.puntaje_maximo_pregunta))


def _total(c: dict, escala: _escala.Escala) -> str:
    suma = sum(_escala._fraccion(p) for p in c["puntajes"].split(";"))
    maximo = _escala._fraccion(escala.puntaje_maximo_pregunta) * len(c["preguntas"])
    return f"{_coma(suma)} de {_coma(maximo)} puntos"


# El rótulo de siempre de cada parte del bloque (configuracion.PARTES_CORREO).
_ROTULOS = {
    "respuesta": "RESPUESTA", "evaluacion": "EVALUACIÓN", "justificacion": "JUSTIFICACIÓN",
    "puntaje_total": "PUNTAJE TOTAL", "originalidad": "ORIGINALIDAD",
    "justificacion_originalidad": "JUSTIFICACIÓN ORIGINALIDAD", "retroalimentacion": "RETROALIMENTACIÓN",
}


def _parte(partes: dict | None, parte: str, defecto: str | None = None) -> str | None:
    """El rótulo con que sale una parte, escapado; None si el semestre la oculta."""
    p = (partes or {}).get(parte) or {}
    if p.get("mostrar") is False:
        return None
    return _esc(p.get("rotulo") or defecto or _ROTULOS[parte])


def armar_html(c: dict, muestra: str = NOTA, escala: _escala.Escala | None = None,
               partes: dict | None = None) -> str:
    """El bloque que va en {EVALUACION} del correo, con los números que el semestre muestra.

    `partes`: correo_partes del semestre (configuracion.opciones_de); sin él, todo como siempre.
    """
    if c["formato"] != JSON:
        return c["html"] if muestra == NOTA else quitar_numeros(c["html"], muestra)
    escala = escala or _escala.POR_DEFECTO
    if c.get("metodo") == RUBRICA:
        return _armar_rubrica(c, muestra, escala, partes)
    varias = len(c["preguntas"]) > 1
    r = {k: _parte(partes, k) for k in _ROTULOS}
    titulo = _parte(partes, "titulo", "EVALUACIÓN SEGÚN PAUTA")
    bloques = [f"<p><strong>{titulo}</strong></p>"] if titulo else []
    for p in c["preguntas"]:
        lineas = [f"<u>{_esc(_rotulo(p))}</u>"] if varias else []
        if p["respuesta"] and r["respuesta"]:
            lineas.append(f"<b>{r['respuesta']}:</b> {_con_saltos(p['respuesta'])}")
        if muestra != NADA and r["evaluacion"]:
            lineas.append(f"<b>{r['evaluacion']}:</b> {_puntaje_coma(p['puntaje'])} / {_maximo(escala)} puntos")
        if p["justificacion"] and r["justificacion"]:
            lineas.append(f"<b>{r['justificacion']}:</b> {_con_saltos(p['justificacion'])}")
        if lineas:
            bloques.append("<p>" + "<br>\n".join(lineas) + "</p>")
    bloques.append("<hr>")
    if muestra == NOTA and c["nota"]:
        lineas = ([f"<b>{r['puntaje_total']}:</b> {_total(c, escala)}"]
                  if varias and escala.calificacion != _escala.PUNTAJE and r["puntaje_total"] else [])
        lineas.append(_linea_final(c, escala))
        bloques.append("<p>" + "<br>\n".join(lineas) + "</p>")
    return "\n".join(bloques + _cierre_html(c, r))


def _linea_final(c: dict, escala: _escala.Escala) -> str:
    """«<b>NOTA FINAL:</b> 6,0», «<b>LOGRO:</b> 67 %» o «<b>PUNTAJE:</b> 6,5 / 10», según la escala."""
    rotulo, valor = escala.etiqueta(c["nota"])
    return f"<b>{rotulo}:</b> {valor}"


def _cierre_html(c: dict, r: dict) -> list[str]:
    """Originalidad, su justificación y la retroalimentación, al final del bloque.

    `r`: el rótulo de cada parte, o None si no se muestra (_parte)."""
    partes = []
    if c["originalidad"] and r["originalidad"]:
        partes.append(f"<p><b>{r['originalidad']}:</b> {_esc(c['originalidad'])}</p>")
    if c["justificacion_originalidad"] and r["justificacion_originalidad"]:
        partes.append(f"<p><b>{r['justificacion_originalidad']}:</b> "
                      f"{_con_saltos(c['justificacion_originalidad'])}</p>")
    if c["retroalimentacion"] and r["retroalimentacion"]:
        partes.append(f"<p><b>{r['retroalimentacion']}:</b><br>\n{_con_saltos(c['retroalimentacion'])}</p>")
    return partes


_NIVEL_PORQUE = re.compile(r"Corresponde al nivel \d+\s*(?:de 5\s*)?(?:porque|,)\s*", re.IGNORECASE)
_NIVEL_SOLO = re.compile(r"\s*Corresponde al nivel \d+(?: de 5)?\s*\.", re.IGNORECASE)
_NIVEL_SIGUIENTE = re.compile(r"Para (?:alcanzar |llegar a )?el nivel \d+(?: de 5)?,?\s*", re.IGNORECASE)
_NIVEL_NUMERO = re.compile(r"\bnivel \d+(?: de 5)?", re.IGNORECASE)


def sin_niveles(racional: str) -> str:
    """El racional sin el número de nivel, para el correo con `nada`.

    El calificador escribe «Corresponde al nivel 3 porque…» y «Para el nivel 4
    faltaría…»: con `nada` el alumno no debe ver números, y el nombre del
    nivel se los daba igual.
    """
    texto = _NIVEL_SOLO.sub("", racional or "")
    texto = _NIVEL_SIGUIENTE.sub("Para mejorar, ", texto)
    partes = _NIVEL_PORQUE.split(texto)
    if len(partes) > 1:
        texto = partes[0] + "".join(p[:1].upper() + p[1:] for p in partes[1:])
    # Si el modelo lo dijo de otra forma, al menos sin el número.
    texto = _NIVEL_NUMERO.sub("nivel", texto)
    return re.sub(r"\s{2,}", " ", texto).strip()


def _armar_rubrica(c: dict, muestra: str, escala: _escala.Escala, opciones: dict | None = None) -> str:
    """Por pregunta, cada criterio que aplica: nombre, nivel (salvo con `nada`) y racional."""
    varias = len(c["preguntas"]) > 1
    titulo = _parte(opciones, "titulo", "EVALUACIÓN SEGÚN RÚBRICA")
    partes = [f"<p><strong>{titulo}</strong></p>"] if titulo else []
    for p in c["preguntas"]:
        if varias:
            partes.append(f"<p><u>{_esc(_rotulo(p))}</u></p>")
        for x in p["criterios"]:
            if not x["aplica"]:
                continue
            lineas = [f"<b>{_esc(x['nombre'])}</b>"
                      + (f" · nivel {_esc(_texto_valor(x['nivel']))} de 5" if muestra != NADA else "")]
            racional = sin_niveles(x["racional"]) if muestra == NADA else x["racional"]
            if racional:
                lineas.append(_con_saltos(racional))
            partes.append("<p>" + "<br>\n".join(lineas) + "</p>")
    partes.append("<hr>")
    if muestra == NOTA and c["nota"]:
        partes.append(f"<p>{_linea_final(c, escala)}</p>")
    return "\n".join(partes + _cierre_html(c, {k: _parte(opciones, k) for k in _ROTULOS}))


def _texto_docente_rubrica(c: dict) -> list[str]:
    lineas = ["EVALUACIÓN SEGÚN RÚBRICA"]
    for p in c["preguntas"]:
        lineas.append("")
        lineas.append(_rotulo(p))
        for x in p["criterios"]:
            if not x["aplica"]:
                lineas.append(f"{x['nombre']} — no aplica" + (f": {x['motivo']}" if x["motivo"] else ""))
                continue
            lineas.append(f"{x['nombre']} — nivel {_texto_valor(x['nivel'])} de 5")
            if x["racional"]:
                lineas.append(x["racional"])
    lineas.append("")
    return lineas


def texto_docente(c: dict, escala: _escala.Escala | None = None) -> str:
    """La corrección para el equipo docente: puntajes (o niveles), NOTA FINAL y originalidad, siempre.

    En el formato viejo es el HTML tal como lo dejó el modelo (sin ```html).
    """
    if c["formato"] != JSON:
        return _normalizar_html_gpt(c["html"])
    if c.get("metodo") == RUBRICA:
        return "\n".join(_texto_docente_rubrica(c) + _cierre_docente(c))
    escala = escala or _escala.POR_DEFECTO
    lineas = ["EVALUACIÓN SEGÚN PAUTA"]
    for p in c["preguntas"]:
        lineas.append("")
        lineas.append(_rotulo(p))
        if p["respuesta"]:
            lineas.append(f"RESPUESTA: {p['respuesta']}")
        lineas.append(f"EVALUACIÓN: {_puntaje_coma(p['puntaje'])} / {_maximo(escala)} puntos")
        if p["justificacion"]:
            lineas.append(f"JUSTIFICACIÓN: {p['justificacion']}")
    lineas.append("")
    if c["nota"] and len(c["preguntas"]) > 1:
        lineas.append(f"PUNTAJE TOTAL: {_total(c, escala)}")
    return "\n".join(lineas + _cierre_docente(c))


def _cierre_docente(c: dict) -> list[str]:
    lineas = [f"NOTA FINAL: {c['nota'] or 'sin nota'}"]
    if c["originalidad"]:
        lineas.append(f"ORIGINALIDAD: {c['originalidad']}")
    if c["justificacion_originalidad"]:
        lineas.append(f"JUSTIFICACIÓN ORIGINALIDAD: {c['justificacion_originalidad']}")
    if c["retroalimentacion"]:
        lineas.append(f"RETROALIMENTACIÓN: {c['retroalimentacion']}")
    for aviso in c["problemas"] + c["avisos"]:
        lineas.append(f"AVISO: {aviso}")
    return lineas


# --------------------------------------------------------------- el prompt

_PIDE_JSON = re.compile(r"\bJSON\b")


def pide_json(prompt: str | None) -> bool:
    """Si el prompt de corrección pide la salida en JSON (el formato nuevo).

    El prompt viejo pide HTML con NOTA FINAL; el nuevo declara la salida JSON
    con «"puntaje"». Se mira el texto: cada semestre conserva su prompt.
    """
    t = str(prompt or "")
    return bool(_PIDE_JSON.search(t)) and '"puntaje"' in t
