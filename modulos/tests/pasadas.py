"""
Las pasadas extra de la corrección con rúbrica. El semestre las prende en
configuracion.json (configuracion.pasadas); sin las claves no corre ninguna y
la corrección es la de siempre: una llamada por pregunta.

- `verificar_correccion`: después de que el modelo pone los niveles, el código
  revisa cada racional (`revisar_racionales`):
    · que cada cita entre comillas («», “” o "") de tres palabras o más esté
      en la respuesta, la pregunta, la pauta, los referentes o los niveles de
      la rúbrica, comparando sin mayúsculas, tildes ni signos;
    · que «Corresponde al nivel N» diga el nivel asignado y que «Para el nivel
      M faltaría…» hable del siguiente.
  Si algo falla se pide una corrección más, con los problemas (como la
  revisión de la estructura, rubrica.REVISION). Se queda la que tenga menos
  problemas; si queda alguno, va a `verificacion` en la corrección: la página
  lo muestra como aviso en Tests › Revisar y la corrección no sale sola
  aunque la instancia esté en automático.

- `comentario_enfocado`: con los niveles de todas las preguntas, el código
  elige una fortaleza y una mejora del propio alumno (`foco`, por los
  cuartiles de sus niveles) y una pasada más escribe un comentario corto
  sobre ellas, con citas de la respuesta (comentario_enfocado.md, el del
  semestre o el base). El código lo revisa (`revisar_comentario`: citas
  literales, que no hable de notas, niveles ni rúbrica, y el largo) y, si
  falla, pide otro una vez. Va en `retroalimentacion`, al final del correo,
  y se edita en Tests › Revisar como la de la pauta.

Llamadas por respuesta con K preguntas: K como siempre; con la verificación,
una más por pregunta solo si su racional tiene un problema; con el
comentario, una más por respuesta (dos si el primero no pasa la revisión).

El diseño viene del verificador y del plan de retroalimentación de Sócrates,
con permiso de su autor; el código es propio.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from modulos import ia

from . import config
from . import correccion as _correccion
from . import rubrica as R

# Una cita de menos palabras («el costo», «sí») puede estar en cualquier parte: no se revisa.
MIN_PALABRAS = 3
MAX_PALABRAS_COMENTARIO = 165
MAX_TOKENS_COMENTARIO = 2000

_CITA = re.compile(r"«([^»]+)»|“([^”]+)”|\"([^\"]+)\"")
# Lo que el modelo usa para saltarse un trozo dentro de una cita.
_ELIPSIS = re.compile(r"\s*(?:\[\s*(?:\.\.\.|…)\s*\]|\(\s*(?:\.\.\.|…)\s*\)|\.\.\.|…)\s*")
_CORRESPONDE = re.compile(r"\bcorresponde (?:al|a un) nivel (\d+)\b")
# Solo «Para el nivel M faltaría…»: «para el nivel 3 basta» no dice cuál es el siguiente.
_SIGUIENTE = re.compile(r"\bpara (?:alcanzar |llegar a |subir a |pasar a )?(?:el |un )?nivel (\d+) (?:le |te )?falt")
# Lo que el comentario no dice: el alumno no ve números ni la maquinaria de la corrección.
_PROHIBIDO = (
    (re.compile(r"\b(?:tu|la|una|su|de|esta) nota\b|\bnota final\b"), "habla de la nota"),
    (re.compile(r"\bcalificacion"), "habla de la calificación"),
    (re.compile(r"\bpuntaje"), "habla del puntaje"),
    (re.compile(r"\bnivel(?:es)? \d"), "nombra un nivel"),
    (re.compile(r"\brubrica"), "nombra la rúbrica"),
    (re.compile(r"\brespuesta (?:canonica|esperada|modelo|tipica)\b"), "nombra la respuesta de referencia"),
    (re.compile(r"\bchatgpt\b|\basistente de (?:ia|inteligencia artificial)\b"), "habla de asistentes de IA"),
)


# ── Comparar textos ──────────────────────────────────────────────────────────

def normalizar(texto) -> str:
    """Minúsculas, sin tildes, sin signos y con un espacio entre palabras."""
    t = unicodedata.normalize("NFD", str(texto or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w]+", " ", t).split())


def citas(texto: str) -> list[str]:
    """Las citas entre comillas de tres palabras o más; una cita con «…» cuenta como sus trozos."""
    salida = []
    for m in _CITA.finditer(texto or ""):
        cita = next(g for g in m.groups() if g is not None)
        for trozo in _ELIPSIS.split(cita):
            if len(normalizar(trozo).split()) >= MIN_PALABRAS:
                salida.append(trozo.strip())
    return salida


def citas_ajenas(texto: str, fuentes: list[str]) -> list[str]:
    """Las citas de `texto` que no están en ninguna de las `fuentes`."""
    normalizadas = [normalizar(f) for f in fuentes if f]
    return [c for c in citas(texto) if not any(normalizar(c) in f for f in normalizadas)]


def _corta(cita: str, largo: int = 80) -> str:
    return cita if len(cita) <= largo else cita[:largo - 1].rstrip() + "…"


# ── La verificación de cada racional ─────────────────────────────────────────

def fuentes_de(guardada: dict, respuesta: str) -> list[str]:
    """Dónde puede estar lo que cita un racional: la respuesta y lo que el modelo tenía a la vista."""
    ref = guardada.get("referentes") or {}
    fuentes = [respuesta, guardada.get("pregunta", ""), guardada.get("pauta") or "",
               ref.get("nucleo", ""), ref.get("respuesta_canonica", ""), ref.get("respuesta_modal_ia", ""),
               *(ref.get("elementos_requeridos") or [])]
    for c in R.aplicables(guardada):
        fuentes.extend((c.get("niveles") or {}).values())
    return [str(f) for f in fuentes if f]


def revisar_racional(cid: str, nivel: int, racional: str, fuentes: list[str]) -> list[str]:
    """Los problemas del racional de un criterio, dichos para el modelo; vacío si está bien."""
    problemas = []
    texto = normalizar(racional)
    for n in {int(x) for x in _CORRESPONDE.findall(texto)}:
        if n != nivel:
            problemas.append(f"en {cid}, el racional dice «nivel {n}» y el nivel asignado es {nivel}: "
                             "el nivel y el racional tienen que coincidir")
    for m in {int(x) for x in _SIGUIENTE.findall(texto)}:
        if nivel == 5:
            problemas.append(f"en {cid}, el nivel es 5 y el racional dice qué falta para el nivel {m}: "
                             "en el nivel 5 no hay siguiente")
        elif m != nivel + 1:
            problemas.append(f"en {cid}, el nivel asignado es {nivel} y el racional dice qué falta para el "
                             f"nivel {m}: tiene que ser el {nivel + 1}")
    for c in citas_ajenas(racional, fuentes):
        problemas.append(f"en {cid}, la cita «{_corta(c)}» no está en la respuesta del estudiante: "
                         "copia el fragmento tal cual o, si la evidencia es una ausencia, di qué falta")
    return problemas


def revisar_racionales(niveles: dict, fuentes: list[str]) -> list[str]:
    """Los problemas de todos los criterios de una pregunta ({id: {"nivel", "racional"}})."""
    return [p for cid, v in niveles.items() for p in revisar_racional(cid, v["nivel"], v["racional"], fuentes)]


# ── El foco del comentario ───────────────────────────────────────────────────

def cuartiles(valores: list[float]) -> tuple[float, float, float]:
    """Q1, mediana y Q3 con interpolación lineal entre los datos (método inclusivo)."""
    s = sorted(valores)
    n = len(s)

    def q(p: float) -> float:
        pos = (n - 1) * p
        bajo = int(pos)
        alto = min(bajo + 1, n - 1)
        return s[bajo] + (s[alto] - s[bajo]) * (pos - bajo)

    return q(0.25), q(0.5), q(0.75)


def celdas(preguntas: list[dict]) -> list[dict]:
    """Cada criterio evaluado de cada pregunta (los bloques de corregir_rubrica.bloque), en orden."""
    salida = []
    for numero, p in enumerate(preguntas, 1):
        for x in p["criterios"]:
            if x.get("aplica", True) and isinstance(x.get("nivel"), int):
                salida.append({"numero": numero, "rotulo": p["rotulo"], "id": x["id"], "nombre": x["nombre"],
                               "nivel": x["nivel"], "racional": x.get("racional", "")})
    return salida


def foco(lista: list[dict]) -> tuple[dict | None, dict | None]:
    """(fortaleza, mejora) entre las celdas del alumno, comparándolo consigo mismo.

    Fortaleza: la celda más alta entre las que están en el cuartil superior y
    sobre la mediana; con menos de tres celdas o todas iguales, la primera con
    el nivel más alto si es 4 o 5. Mejora: la más baja entre las del cuartil
    inferior y bajo la mediana; si no hay, la más baja bajo 5 que no sea la
    fortaleza. En un empate gana la primera (P1 antes que P2, y el orden de
    los criterios)."""
    if not lista:
        return None, None
    niveles = [c["nivel"] for c in lista]
    q1, mediana, q3 = cuartiles(niveles)
    fortaleza = None
    if len(lista) >= 3 and max(niveles) > min(niveles):
        altas = [c for c in lista if c["nivel"] >= q3 and c["nivel"] > mediana]
        fortaleza = max(altas, key=lambda c: c["nivel"]) if altas else None
    if fortaleza is None and max(niveles) >= 4:
        fortaleza = next(c for c in lista if c["nivel"] == max(niveles))
    bajas = ([c for c in lista if c["nivel"] <= q1 and c["nivel"] < mediana]
             or [c for c in lista if c["nivel"] < 5 and c is not fortaleza])
    mejora = min(bajas, key=lambda c: c["nivel"]) if bajas else None
    return fortaleza, mejora


# ── El comentario ────────────────────────────────────────────────────────────

def ruta_prompt_comentario() -> Path:
    propio = config.PROMPTS / "comentario_enfocado.md"
    return propio if propio.exists() else R.BASE / "comentario_enfocado.md"


def mensaje_comentario(preguntas: list[str], respuesta: str, fortaleza: dict | None, mejora: dict | None) -> str:
    """El mensaje para escribir el comentario: las preguntas, la respuesta y el foco ya elegido."""
    def foco_xml(etiqueta: str, c: dict | None) -> str:
        if c is None:
            return ""
        return (f'<{etiqueta} pregunta="{c["numero"]}" criterio="{c["nombre"]}">\n'
                f"{_correccion.sin_niveles(c['racional'])}\n</{etiqueta}>\n\n")
    lista = "\n".join(f'<pregunta numero="{i}">\n{q}\n</pregunta>' for i, q in enumerate(preguntas, 1))
    return ("Escribe el comentario para este estudiante.\n\n"
            f"<preguntas>\n{lista}\n</preguntas>\n\n"
            f"<respuesta_del_estudiante>\n{respuesta.strip()}\n</respuesta_del_estudiante>\n\n"
            + foco_xml("fortaleza", fortaleza) + foco_xml("mejora", mejora)
            + "Responde solo con el objeto JSON.")


def revisar_comentario(texto: str, fuentes: list[str]) -> list[str]:
    """Los problemas del comentario, dichos para el modelo; vacío si está bien."""
    if len(texto.split()) < 20:
        return ["el comentario está vacío o es demasiado corto"]
    problemas = []
    for c in citas_ajenas(texto, fuentes):
        problemas.append(f"la cita «{_corta(c)}» no está en la respuesta del estudiante: copia el fragmento tal cual")
    normal = normalizar(texto)
    problemas += [f"el comentario {motivo}: no lo menciones" for patron, motivo in _PROHIBIDO if patron.search(normal)]
    palabras = len(texto.split())
    if palabras > MAX_PALABRAS_COMENTARIO:
        problemas.append(f"el comentario tiene {palabras} palabras: debe tener entre 80 y 150")
    return problemas


def _leer_comentario(texto: str) -> str:
    try:
        datos = json.loads(texto)
    except json.JSONDecodeError:
        return ""
    valor = datos.get("comentario") if isinstance(datos, dict) else None
    return " ".join(str(valor).split()) if isinstance(valor, str) else ""


def comentar(preguntas: list[str], respuesta: str, bloques: list[dict], plantilla: str) -> tuple[str, list[str], dict]:
    """(comentario, lo que quedó mal, consumo). Dos intentos; se queda el que tenga menos problemas.

    Si el modelo falla las dos veces, el comentario queda vacío y lo dice:
    la corrección sigue sin él."""
    fortaleza, mejora = foco(celdas(bloques))
    user = mensaje_comentario(preguntas, respuesta, fortaleza, mejora)
    fuentes = [respuesta, *preguntas]
    gasto = {"modelo": "", "entrada": 0, "salida": 0, "meta": {}}
    mejor: tuple[str, list[str]] | None = None
    problemas: list[str] = []
    for intento in (1, 2):
        texto_user = user if intento == 1 else user + R.REVISION.format(motivo="; ".join(problemas))
        try:
            r = ia.completar(plantilla, texto_user, json_mode=True, max_tokens=MAX_TOKENS_COMENTARIO)
        except Exception as e:  # noqa: BLE001 — sin comentario la corrección sirve igual
            problemas = [f"el modelo falló: {e}"]
            continue
        gasto["modelo"] = r.meta.get("modelo") or gasto["modelo"]
        gasto["entrada"] += r.meta.get("prompt_tokens") or 0
        gasto["salida"] += r.meta.get("completion_tokens") or 0
        gasto["meta"] = r.meta
        comentario = _leer_comentario(r.texto)
        problemas = (revisar_comentario(comentario, fuentes) if comentario
                     else ["la respuesta no trae el comentario en JSON"])
        if comentario and (mejor is None or len(problemas) < len(mejor[1])):
            mejor = (comentario, problemas)
        if not problemas:
            break
    if mejor is None:
        return "", [f"no se pudo escribir el comentario ({'; '.join(problemas)})"], gasto
    return mejor[0], [f"comentario: {p}" for p in mejor[1]], gasto
