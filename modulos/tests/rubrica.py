"""
Rúbricas de Tests generadas desde criterios (paso 1: generar, sin corregir con ellas).

Cada criterio es una dimensión con cinco niveles abstractos (criterios.json).
La IA los proyecta sobre una pregunta y su pauta: cinco niveles concretos por
criterio más los referentes de la pregunta (núcleo, elementos requeridos,
respuesta esperada y respuesta típica de IA). El diseño viene del «anclador»
de Sócrates.

Lo que se genera queda como propuesta en <flujo>/rubricas/<instancia>.json,
con las huellas de lo que se usó: si después cambia la pregunta, la pauta o los
criterios, la rúbrica figura como desactualizada. La corrección no la usa todavía.

Un criterio con «condicion» (p. ej. aplicación a casos) puede quedar marcado
"aplica": false en una pregunta que no la cumple: no lleva niveles, no se
evalúa y no entra a la nota de esa pregunta.

Uso:
    python -m modulos.tests.rubrica 3                 # las preguntas sin rúbrica o desactualizadas
    python -m modulos.tests.rubrica 3 --pregunta 2    # solo P2, aunque ya tenga
    python -m modulos.tests.rubrica 3 --pregunta 2 --grupo G3
                                                      # solo la P2 que recibe el grupo 3 (o Tratamiento,
                                                      # en un semestre de antes), si no es la de todos
    python -m modulos.tests.rubrica 3 --forzar        # todas de nuevo
    python -m modulos.tests.rubrica 3 --dry-run       # muestra qué haría, sin llamar al modelo
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from modulos import ia  # noqa: E402
from modulos.ia import versiones  # noqa: E402

from . import config, preguntas  # noqa: E402

ia.configurar(config.cargar_api_key, config.MODELO, config.TEMPERATURA, config.MAX_TOKENS)

BASE = Path(__file__).resolve().parent / "rubrica_base"
FLUJO = config.PROMPTS.parent
NIVELES = ("1", "2", "3", "4", "5")
EXTENSIONES = {
    "lineas": "tres a cinco líneas de texto",
    "parrafo": "un párrafo de unas ocho a doce líneas",
    "parrafos": "dos a cuatro párrafos",
}
MAX_TOKENS = 8000
# Los grupos de un semestre de antes. Uno con la lista de grupos usa los suyos
# (G1, G2…): ver preguntas_de.
GRUPOS = ("Control", "Tratamiento")


class RubricaError(ValueError):
    pass


# ── Criterios ────────────────────────────────────────────────────────────────

def ruta_criterios() -> Path:
    """La del semestre si existe; si no, la base que trae el sistema."""
    propia = FLUJO / "criterios.json"
    return propia if propia.exists() else BASE / "criterios.json"


def validar_criterios(datos: dict) -> list[str]:
    problemas = []
    lista = datos.get("criterios") if isinstance(datos, dict) else None
    if not isinstance(lista, list) or not lista:
        return ["no hay criterios"]
    if datos.get("extension", "parrafo") not in EXTENSIONES:
        problemas.append(f"extension debe ser {', '.join(EXTENSIONES)}")
    vistos = set()
    for i, c in enumerate(lista, 1):
        cid = str(c.get("id", "")).strip() if isinstance(c, dict) else ""
        nombre = cid or f"criterio {i}"
        if not cid:
            problemas.append(f"{nombre}: falta el id")
        elif cid in vistos:
            problemas.append(f"{nombre}: id repetido")
        vistos.add(cid)
        if not isinstance(c, dict):
            continue
        if len(str(c.get("descripcion", "")).strip()) < 15:
            problemas.append(f"{nombre}: la descripción es muy corta")
        niveles = c.get("niveles")
        if not isinstance(niveles, dict) or set(niveles) != set(NIVELES):
            problemas.append(f"{nombre}: necesita los niveles 1 a 5")
        elif any(len(str(niveles[n]).strip()) < 10 for n in NIVELES):
            problemas.append(f"{nombre}: algún nivel está vacío o muy corto")
        if "condicion" in c and len(str(c["condicion"]).strip()) < 15:
            problemas.append(f"{nombre}: la condición está vacía o es muy corta")
    return problemas


def condicional(criterio: dict) -> bool:
    """Si el criterio puede no aplicar a una pregunta (tiene «condicion»)."""
    return bool(str(criterio.get("condicion", "")).strip())


def aplicables(guardada: dict) -> list[dict]:
    """Los criterios de una rúbrica guardada que se evalúan en esa pregunta."""
    return [c for c in guardada["criterios"] if c.get("aplica", True)]


def leer_criterios(ruta: Path | None = None) -> dict:
    ruta = ruta or ruta_criterios()
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise RubricaError(f"No pude leer {ruta.name}: {e}") from e
    problemas = validar_criterios(datos)
    if problemas:
        raise RubricaError(f"{ruta.name}: " + "; ".join(problemas))
    datos.setdefault("extension", "parrafo")
    return datos


def huella_criterios(criterios: dict) -> str:
    util = {"extension": criterios.get("extension"),
            "criterios": [{k: c.get(k) for k in ("id", "descripcion", "niveles", "guia", "condicion")}
                          for c in criterios["criterios"]]}
    return versiones.huella(json.dumps(util, ensure_ascii=False, sort_keys=True))


# ── Prompt ───────────────────────────────────────────────────────────────────

def ruta_prompt() -> Path:
    propio = config.PROMPTS / "generar_rubrica.md"
    return propio if propio.exists() else BASE / "generar_rubrica.md"


def prompt_sistema(criterios: dict, plantilla: str | None = None) -> str:
    plantilla = plantilla if plantilla is not None else ruta_prompt().read_text(encoding="utf-8")
    return plantilla.replace("{{EXTENSION}}", EXTENSIONES[criterios.get("extension", "parrafo")])


def mensaje_usuario(criterios: dict, pregunta: str, pauta: str) -> str:
    bloques = []
    for c in criterios["criterios"]:
        niveles = "\n".join(f"- Nivel {n}: {c['niveles'][n]}" for n in NIVELES)
        guia = c.get("guia") or []
        guia = "\n".join(f"- {g}" for g in guia) if isinstance(guia, list) else f"- {guia}"
        bloques.append(
            f'<criterio id="{c["id"]}" nombre="{c.get("nombre", c["id"])}">\n'
            f"Definición: {c['descripcion']}\n"
            f"Niveles abstractos de referencia:\n{niveles}\n"
            + (f"Guía:\n{guia}\n" if c.get("guia") else "")
            + (f"Condición: {c['condicion'].strip()}\n" if condicional(c) else "")
            + "</criterio>"
        )
    con_condicion = [c["id"] for c in criterios["criterios"] if condicional(c)]
    return (
        "Proyecta los criterios sobre la pregunta, con la pauta del docente como referencia.\n\n"
        f"<pauta>\n{pauta.strip() or '(sin pauta)'}\n</pauta>\n\n"
        "<criterios>\n" + "\n".join(bloques) + "\n</criterios>\n\n"
        f"<pregunta>\n{pregunta.strip()}\n</pregunta>\n\n"
        "Escribe los referentes y, para cada criterio, exactamente los niveles 1 al 5, "
        "acumulativos, con la definición propia de cada criterio y siguiendo su guía. "
        + (f"Antes, decide si esta pregunta cumple la condición de {', '.join(con_condicion)}: "
           "si no la cumple, ese criterio va con \"aplica\": false y un \"motivo\", sin niveles. "
           if con_condicion else "")
        + "Conserva los ids tal como aparecen arriba. Responde solo con el objeto JSON."
    )


REVISION = (
    "\n\nREVISIÓN DE TU RESPUESTA ANTERIOR\n"
    "Al revisar tu respuesta anterior se encontró este problema: {motivo}\n"
    "Responde de nuevo con el objeto completo, corrigiendo ese problema y "
    "manteniendo lo que estaba bien."
)


# ── Validación de lo que devuelve el modelo ──────────────────────────────────

def _niveles(crudo) -> dict | None:
    """Acepta {"1": "..."} o [{"nivel": 1, "descripcion": "..."}] o ["...", ...]."""
    if isinstance(crudo, dict):
        return {str(k).strip(): str(v).strip() for k, v in crudo.items()}
    if isinstance(crudo, list):
        if all(isinstance(x, dict) for x in crudo):
            return {str(x.get("nivel", "")).strip(): str(
                x.get("descripcion") or x.get("descripcion_contextualizada") or "").strip() for x in crudo}
        if all(isinstance(x, str) for x in crudo):
            return {str(i): x.strip() for i, x in enumerate(crudo, 1)}
    return None


def validar_salida(datos, criterios: dict) -> tuple[dict | None, list[str]]:
    """(rúbrica normalizada, problemas). Con problemas, la rúbrica es None."""
    if not isinstance(datos, dict):
        return None, ["la respuesta no es un objeto JSON"]
    problemas = []
    ref = datos.get("referentes")
    if not isinstance(ref, dict):
        problemas.append("faltan los referentes")
        ref = {}
    nucleo = str(ref.get("nucleo", "")).strip()
    elementos = ref.get("elementos_requeridos")
    elementos = [str(e).strip() for e in elementos if str(e).strip()] if isinstance(elementos, list) else []
    canonica = str(ref.get("respuesta_canonica", "")).strip()
    modal = ref.get("respuesta_modal_ia", "")
    modal = "; ".join(str(x).strip() for x in modal) if isinstance(modal, list) else str(modal).strip()
    if len(nucleo) < 10:
        problemas.append("referentes.nucleo está vacío o muy corto")
    if not elementos:
        problemas.append("referentes.elementos_requeridos está vacío")
    if len(canonica) < 20:
        problemas.append("referentes.respuesta_canonica está vacía o muy corta")
    if len(modal) < 20:
        problemas.append("referentes.respuesta_modal_ia está vacía o muy corta")

    crudos = datos.get("criterios", datos.get("dimensiones"))
    por_id, no_aplica = {}, {}
    if isinstance(crudos, list):
        for x in crudos:
            if isinstance(x, dict):
                cid = str(x.get("id") or x.get("dimension_id") or "").strip()
                aplica = x.get("aplica", True)
                if isinstance(aplica, str):
                    aplica = aplica.strip().lower() not in ("false", "no", "0")
                if aplica is False:
                    no_aplica[cid] = str(x.get("motivo", "")).strip()
                else:
                    por_id[cid] = _niveles(x.get("niveles"))
    else:
        problemas.append("falta la lista de criterios")
    definicion = {c["id"]: c for c in criterios["criterios"]}
    esperados = list(definicion)
    sobran = [i for i in [*por_id, *no_aplica] if i not in esperados]
    if sobran:
        problemas.append(f"criterios que no existen: {', '.join(sobran)}")
    salida = []
    for cid in esperados:
        if cid in no_aplica:
            if not condicional(definicion[cid]):
                problemas.append(f"{cid}: no tiene condición, así que siempre aplica y necesita los niveles 1 a 5")
            elif len(no_aplica[cid]) < 10:
                problemas.append(f"{cid}: falta el motivo de por qué no aplica")
            else:
                salida.append({"id": cid, "aplica": False, "motivo": no_aplica[cid]})
            continue
        niveles = por_id.get(cid)
        if niveles is None:
            problemas.append(f"falta el criterio {cid}")
            continue
        if set(niveles) != set(NIVELES):
            problemas.append(f"{cid}: debe tener exactamente los niveles 1 a 5 (tiene {', '.join(sorted(niveles)) or 'ninguno'})")
            continue
        cortos = [n for n in NIVELES if len(niveles[n]) < 15]
        if cortos:
            problemas.append(f"{cid}: nivel {', '.join(cortos)} vacío o muy corto")
            continue
        salida.append({"id": cid, **({"aplica": True} if condicional(definicion[cid]) else {}),
                       "niveles": {n: niveles[n] for n in NIVELES}})
    if problemas:
        return None, problemas
    return {"referentes": {"nucleo": nucleo, "elementos_requeridos": elementos,
                           "respuesta_canonica": canonica, "respuesta_modal_ia": modal},
            "criterios": salida}, []


# ── Generación ───────────────────────────────────────────────────────────────

def generar_una(criterios: dict, pregunta: str, pauta: str, plantilla: str | None = None) -> dict:
    """Una rúbrica para una pregunta. Si la primera respuesta falla la validación,
    pide una segunda con el problema; si esa también falla, levanta RubricaError."""
    system = prompt_sistema(criterios, plantilla)
    user = mensaje_usuario(criterios, pregunta, pauta)
    problemas: list[str] = []
    for intento in (1, 2):
        mensaje = user if intento == 1 else user + REVISION.format(motivo="; ".join(problemas))
        r = ia.completar(system, mensaje, max_tokens=MAX_TOKENS, json_mode=True)
        try:
            datos = json.loads(r.texto)
        except json.JSONDecodeError:
            datos, problemas = None, ["la respuesta no es JSON válido"]
        else:
            rubrica, problemas = validar_salida(datos, criterios)
            if rubrica is not None:
                rubrica["modelo"] = r.meta.get("modelo")
                rubrica["intentos"] = intento
                return rubrica
    raise RubricaError("El modelo no devolvió una rúbrica válida: " + "; ".join(problemas))


def preguntas_de(instancia: int) -> dict[str, dict]:
    """{clave: {"grupos", "pregunta", "pauta"}}, una por pregunta distinta.

    `grupos` son los prefijos de las columnas de los grupos que la reciben
    («Control», «Tratamiento» en un semestre de antes; «G1», «G3» con la lista
    de grupos). El grupo sin versión propia recibe la del primero. Si todos los
    grupos reciben la misma pregunta con la misma pauta, la clave es «P1»; si
    no, cada texto distinto va con el prefijo del primer grupo que lo recibe:
    «Control P1» y «Tratamiento P1», o «G1 P1» (para G1, G2 y G4) y «G3 P1».
    Gemela de preguntasDe (web/public/rubrica.js).
    """
    archivo = preguntas.leer_archivo()
    if instancia not in archivo.filas:
        raise RubricaError(f"La instancia {instancia} no existe en preguntas.csv.")
    fila = archivo.filas[instancia]
    grupos = [g.prefijo for g in archivo.grupos]
    numeros = range(1, archivo.n_preguntas + 1)
    propia = {g: any((fila.get(f"{g} P{i}") or "").strip() for i in numeros) for g in grupos}
    salida = {}
    for i in numeros:
        textos = {}
        for g in grupos:
            fuente = g if g == grupos[0] or propia[g] else grupos[0]
            p = (fila.get(f"{fuente} P{i}") or "").strip()
            if p:
                textos[g] = (p, (fila.get(f"{fuente} Pauta P{i}") or "").strip())
        distintos: dict[tuple, list[str]] = {}
        for g, texto in textos.items():
            distintos.setdefault(texto, []).append(g)
        if len(distintos) == 1 and len(textos) == len(grupos):
            (p, pa), = distintos
            salida[f"P{i}"] = {"grupos": list(grupos), "pregunta": p, "pauta": pa}
        else:
            for (p, pa), gs in distintos.items():
                salida[f"{gs[0]} P{i}"] = {"grupos": gs, "pregunta": p, "pauta": pa}
    if not salida:
        raise RubricaError(f"La instancia {instancia} no tiene preguntas.")
    return salida


def prefijo_de(grupo) -> str | None:
    """El prefijo de columnas de un grupo escrito como se quiera: «G3», «g3», su
    nombre, o «Tratamiento» en un semestre de antes. None si no es ninguno."""
    from modulos.semestre import configuracion
    g = configuracion.resolver(grupo, configuracion.grupos())
    return g.prefijo if g else None


def ruta_rubricas(instancia: int) -> Path:
    return FLUJO / "rubricas" / f"{instancia}.json"


def leer_rubricas(instancia: int) -> dict:
    ruta = ruta_rubricas(instancia)
    if not ruta.exists():
        return {"instancia": instancia, "rubricas": {}}
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    datos.setdefault("rubricas", {})
    return datos


def huellas(item: dict, criterios: dict) -> dict:
    return {"pregunta": versiones.huella(item["pregunta"]), "pauta": versiones.huella(item["pauta"]),
            "criterios": huella_criterios(criterios)}


def desactualizada(guardada: dict, item: dict, criterios: dict) -> list[str]:
    """Qué cambió desde que se generó: pregunta, pauta o criterios."""
    antes = guardada.get("huellas", {})
    ahora = huellas(item, criterios)
    return [k for k in ahora if antes.get(k) != ahora[k]]


def generar(instancia: int, pregunta: int | None = None, forzar: bool = False,
            dry_run: bool = False, grupo: str | None = None) -> dict:
    """Genera las rúbricas que faltan (o la pedida) y las guarda como propuesta.
    Devuelve {clave: "generada" | "al día" | "fallo: ..." | "se generaría"}.

    Con `pregunta`, esa pregunta aunque ya tenga rúbrica: todas sus versiones
    si los grupos reciben textos distintos, o solo la que recibe `grupo` (su
    prefijo, «G3» o «Tratamiento», o su nombre).
    """
    criterios = leer_criterios()
    items = preguntas_de(instancia)
    if grupo is not None and pregunta is None:
        raise RubricaError("Para elegir el grupo hay que decir la pregunta.")
    if grupo is not None:
        prefijo = prefijo_de(grupo)
        if prefijo is None:
            raise RubricaError(f"«{grupo}» no es un grupo de este semestre.")
        grupo = prefijo
    if pregunta is not None:
        items = {k: v for k, v in items.items() if k.endswith(f"P{pregunta}")
                 and (grupo is None or grupo in v["grupos"])}
        if not items:
            raise RubricaError(f"La instancia {instancia} no tiene P{pregunta}"
                               + (f" para {grupo}." if grupo else "."))
    datos = leer_rubricas(instancia)
    plantilla = ruta_prompt().read_text(encoding="utf-8")
    version = versiones.huella(plantilla)
    resultado = {}
    for clave, item in items.items():
        guardada = datos["rubricas"].get(clave)
        if guardada and not forzar and pregunta is None:
            cambios = desactualizada(guardada, item, criterios)
            if not cambios:
                resultado[clave] = "al día"
                continue
            # Una que el docente ya aprobó o editó no se pisa sola: hay que pedirla.
            if guardada.get("estado") in ("aprobada", "editada"):
                resultado[clave] = f"desactualizada ({', '.join(cambios)}), {guardada['estado']}: no se tocó"
                continue
        if dry_run:
            resultado[clave] = "se generaría"
            continue
        try:
            rubrica = generar_una(criterios, item["pregunta"], item["pauta"], plantilla)
        except RubricaError as e:
            resultado[clave] = f"fallo: {e}"
            continue
        datos["rubricas"][clave] = {
            "estado": "propuesta",
            "grupos": item["grupos"],
            "pregunta": item["pregunta"],
            "pauta": item["pauta"],
            "huellas": huellas(item, criterios),
            "prompt": f"generar_rubrica.md@{version}",
            "generada": datetime.now().isoformat(timespec="seconds"),
            **rubrica,
        }
        resultado[clave] = "generada"
    # Las claves que ya no corresponden (p. ej. dos grupos se igualaron) se borran.
    if pregunta is None and not dry_run:
        for clave in [k for k in datos["rubricas"] if k not in items]:
            del datos["rubricas"][clave]
    if not dry_run and any(v == "generada" for v in resultado.values()):
        versiones.guardar(FLUJO, "generar_rubrica.md", plantilla)
        ruta = ruta_rubricas(instancia)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        tmp = ruta.with_suffix(".tmp")
        tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(ruta)
    return resultado


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Genera rúbricas de una instancia de Tests desde los criterios.")
    ap.add_argument("instancia", type=int)
    ap.add_argument("--pregunta", type=int, choices=range(1, 10), metavar="1-9")
    ap.add_argument("--grupo", help="con --pregunta: solo la versión que recibe ese grupo "
                                    "(G3, o Control y Tratamiento en un semestre de antes)")
    ap.add_argument("--forzar", action="store_true", help="genera todas de nuevo")
    ap.add_argument("--dry-run", action="store_true", help="no llama al modelo ni escribe")
    a = ap.parse_args(argv)
    try:
        resultado = generar(a.instancia, a.pregunta, a.forzar, a.dry_run, a.grupo)
    except RubricaError as e:
        print(f"✗ {e}")
        return 1
    for clave, estado in resultado.items():
        print(f"  {clave}: {estado}")
    fallos = sum(v.startswith("fallo") for v in resultado.values())
    if not a.dry_run:
        print(f"→ {ruta_rubricas(a.instancia)}")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
