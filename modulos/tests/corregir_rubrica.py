"""
Corregir una respuesta de Tests con las rúbricas de su instancia.

Lo usan `evaluar` (la corrección real, cuando configuracion.json dice
`"correccion": "rubrica"`) y `probar_rubrica` (el ensayo sobre respuestas ya
corregidas). Las rúbricas las genera `rubrica.py` y las aprueba el docente.

Cada pregunta se corrige en una llamada: el modelo pone un nivel de 1 a 5 y un
racional por criterio que aplica (evaluar_rubrica.md, el del semestre o el
base). Si la respuesta no pasa la validación se pide una segunda vez con el
problema; si tampoco, levanta RubricaError.

El semestre puede pedir dos pasadas más (configuracion.json, pasadas.py):
verificar cada racional (citas literales y el nivel que nombra) y escribir un
comentario enfocado por alumno. Lo que la verificación no resuelve deja la
corrección esperando revisión.

El resultado es la corrección con rúbrica que lee correccion.py (ahí está el
formato, cómo se calcula la nota y de dónde sale la originalidad). En evaluar
entra al mismo circuito que una corrección con la pauta: evento `correccion`
en el log, revisión en Tests › Revisar, feedback, notas.csv y sábana.

Una instancia se corrige con rúbrica solo si todas las preguntas que recibió
cada grupo tienen su rúbrica aprobada (o editada) y al día: misma pregunta,
misma pauta y mismos criterios que cuando se generó. Si falta algo, la
instancia no se corrige: `preparar` la deja `bloqueada` y dice qué falta y
dónde aprobarlo. No hay respaldo con la pauta: o se corrige con pauta o con
rúbrica, según configuracion.json.
"""

from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

from modulos import ia
from modulos.ia import versiones
from modulos.semestre import configuracion as _configuracion

from . import config
from . import correccion as _correccion
from . import pasadas as _pasadas
from . import rubrica as R

RubricaError = R.RubricaError
# Nivel -> puntaje. criterios.json puede traer los suyos en "puntajes".
PUNTAJES = _correccion.VALORES_NIVEL
APROBADAS = ("aprobada", "editada")

# El alumno contesta todas las preguntas en un correo y cada llamada ve una.
# Sin esto el modelo castiga el «contenido irrelevante», que es la otra respuesta.
PARCIAL = (
    "\n\nEVALUACIÓN PARCIAL: el test tenía {total} preguntas y el estudiante las "
    "contestó en un mismo correo, casi siempre numeradas. Estas eran:\n{lista}\n"
    "Evalúa solo su respuesta a la pregunta {numero}, la de <pregunta>, aunque no "
    "repita el nombre del concepto. Ignora el resto, sin descontar por ello."
)


def ruta_prompt() -> Path:
    propio = config.PROMPTS / "evaluar_rubrica.md"
    return propio if propio.exists() else R.BASE / "evaluar_rubrica.md"


def _grupo(grupo: str) -> str:
    """El prefijo del grupo con que se le envía (el primero si no tiene uno que exista)."""
    grupos = _configuracion.grupos()
    return _configuracion.grupo_efectivo(grupo, grupos).prefijo


def prefijos() -> list[str]:
    """Los prefijos de los grupos del semestre: Control y Tratamiento, o G1, G2…"""
    return [g.prefijo for g in _configuracion.grupos()]


def _del_grupo(items: dict, grupo: str) -> list[tuple[str, dict]]:
    """Las preguntas que recibió ese grupo, en orden P1, P2, P3."""
    return [(k, v) for k, v in sorted(items.items(), key=lambda kv: kv[0][-1]) if grupo in v["grupos"]]


def rubricas_para(instancia: int, grupo: str) -> list[tuple[str, dict]]:
    """Las rúbricas guardadas de las preguntas que recibió ese grupo, en orden P1, P2, P3.
    Levanta RubricaError si falta alguna."""
    guardadas = R.leer_rubricas(instancia)["rubricas"]
    salida = []
    for clave, _ in _del_grupo(R.preguntas_de(instancia), _grupo(grupo)):
        if clave not in guardadas:
            raise R.RubricaError(f"{clave} de la instancia {instancia} no tiene rúbrica: "
                                 f"genérala con python -m modulos.tests.rubrica {instancia}")
        salida.append((clave, guardadas[clave]))
    return salida


# ── Una pregunta ─────────────────────────────────────────────────────────────

def mensaje(criterios: dict, guardada: dict, respuesta: str, otras: list[str] | None = None,
            numero: int = 1) -> str:
    """El mensaje para corregir una pregunta. `otras`: todas las preguntas del
    test en orden, cuando son varias; el alumno las contesta en un mismo correo."""
    definicion = {c["id"]: c for c in criterios["criterios"]}
    bloques = []
    for c in R.aplicables(guardada):
        d = definicion.get(c["id"], {})
        niveles = "\n".join(f"Nivel {n}: {c['niveles'][n]}" for n in R.NIVELES)
        bloques.append(f'<criterio id="{c["id"]}" nombre="{d.get("nombre", c["id"])}">\n'
                       + (f"Definición: {d['descripcion']}\n" if d.get("descripcion") else "")
                       + f"{niveles}\n</criterio>")
    ref = guardada["referentes"]
    referentes = (f"Núcleo: {ref['nucleo']}\n"
                  "Elementos requeridos:\n" + "\n".join(f"- {e}" for e in ref["elementos_requeridos"])
                  + f"\nRespuesta esperada: {ref['respuesta_canonica']}\n"
                  f"Respuesta típica de un asistente de IA: {ref['respuesta_modal_ia']}")
    return (
        "Evalúa la respuesta del estudiante con la rúbrica.\n\n"
        f"<pauta>\n{guardada.get('pauta') or '(sin pauta)'}\n</pauta>\n\n"
        "<rubrica>\n" + "\n".join(bloques) + "\n</rubrica>\n\n"
        f"<referentes>\n{referentes}\n</referentes>\n\n"
        f"<pregunta>\n{guardada['pregunta']}\n</pregunta>\n\n"
        f"<respuesta_del_estudiante>\n{respuesta.strip()}\n</respuesta_del_estudiante>\n\n"
        "Evalúa cada criterio por separado. En cada racional: evidencia con cita, "
        "«Corresponde al nivel N porque…» y qué faltaría para el nivel siguiente; "
        "el N del racional es el nivel que asignas. Responde solo con el objeto JSON."
        + (PARCIAL.format(numero=numero, total=len(otras),
                          lista="\n".join(f"{i}. {q}" for i, q in enumerate(otras, 1)))
           if otras and len(otras) > 1 else "")
    )


def validar(datos, ids: list[str]) -> tuple[dict | None, list[str]]:
    """({id: {"nivel": int, "racional": str}}, problemas)."""
    if not isinstance(datos, dict) or not isinstance(datos.get("criterios", datos.get("evaluaciones")), list):
        return None, ["falta la lista de criterios"]
    por_id = {}
    for x in datos.get("criterios", datos.get("evaluaciones")):
        if not isinstance(x, dict):
            continue
        cid = str(x.get("id") or x.get("dimension_id") or "").strip()
        nivel = x.get("nivel", x.get("nivel_asignado"))
        try:
            nivel = int(nivel)
        except (TypeError, ValueError):
            nivel = None
        por_id[cid] = {"nivel": nivel, "racional": str(x.get("racional", "")).strip()}
    problemas = [f"falta el criterio {i}" for i in ids if i not in por_id]
    problemas += [f"{i}: el nivel debe ser un entero de 1 a 5" for i in ids
                  if i in por_id and por_id[i]["nivel"] not in (1, 2, 3, 4, 5)]
    problemas += [f"{i}: falta el racional" for i in ids if i in por_id and len(por_id[i]["racional"]) < 20]
    if problemas:
        return None, problemas
    return {i: por_id[i] for i in ids}, []


def calificar(criterios: dict, guardada: dict, respuesta: str, otras: list[str] | None,
              numero: int, plantilla: str) -> tuple[dict, dict]:
    """Los niveles de una respuesta en una pregunta, y el consumo. Dos intentos.
    Los criterios que no aplican a la pregunta no se piden ni vuelven.

    El consumo es {"modelo", "entrada", "salida", "meta"}: los tokens de los dos
    intentos y la metadata de la última llamada (sus parámetros van a Versiones).
    """
    ids = [c["id"] for c in R.aplicables(guardada)]
    user = mensaje(criterios, guardada, respuesta, otras, numero)
    problemas: list[str] = []
    gasto = {"modelo": "", "entrada": 0, "salida": 0, "meta": {}}
    for intento in (1, 2):
        texto = user if intento == 1 else user + R.REVISION.format(motivo="; ".join(problemas))
        r = ia.completar(plantilla, texto, json_mode=True, max_tokens=R.MAX_TOKENS)
        gasto["modelo"] = r.meta.get("modelo") or gasto["modelo"]
        gasto["entrada"] += r.meta.get("prompt_tokens") or 0
        gasto["salida"] += r.meta.get("completion_tokens") or 0
        gasto["meta"] = r.meta
        try:
            niveles, problemas = validar(json.loads(r.texto), ids)
        except json.JSONDecodeError:
            niveles, problemas = None, ["la respuesta no es JSON válido"]
        if niveles is not None:
            return niveles, gasto
    raise R.RubricaError("El modelo no devolvió una evaluación válida: " + "; ".join(problemas))


# ── La nota ──────────────────────────────────────────────────────────────────

def puntajes(criterios: dict) -> dict[int, Fraction]:
    """Lo que vale cada nivel, de 0 a 1. Por defecto el nivel 4 (correcta y
    completa) ya vale el máximo, como la respuesta completa en la pauta."""
    return _correccion.valores_nivel(criterios.get("puntajes") or PUNTAJES)


def logro(por_pregunta: list[dict], criterios: dict) -> Fraction | None:
    """Promedio, entre preguntas, del promedio de lo que vale cada nivel en los criterios que van a la nota."""
    en_nota = {c["id"] for c in criterios["criterios"] if c.get("en_nota", True)}
    vale = puntajes(criterios)
    valores = []
    for niveles in por_pregunta:
        usados = [vale[v["nivel"]] for cid, v in niveles.items() if cid in en_nota]
        if not usados:
            return None
        valores.append(sum(usados) / len(usados))
    return sum(valores) / len(valores) if valores else None


def originalidad(por_pregunta: list[dict]) -> int | None:
    """El nivel medio de originalidad, si la rúbrica tiene ese criterio."""
    niveles = [n["originalidad"]["nivel"] for n in por_pregunta if "originalidad" in n]
    return round(sum(niveles) / len(niveles)) if niveles else None


def compacto(claves: list[str], por_pregunta: list[dict], ids: list[str] | None = None) -> str:
    """«P1 3/4/2/2 · P2 4/–/3/2»: los niveles en el orden de los criterios; «–» si
    el criterio no aplica a esa pregunta."""
    def fila(n: dict) -> str:
        orden = ids or list(n)
        return "/".join(str(n[i]["nivel"]) if i in n else "–" for i in orden)
    return " · ".join(f"{c.split()[-1]} {fila(n)}" for c, n in zip(claves, por_pregunta))


# ── Una respuesta completa ───────────────────────────────────────────────────

def bloque(clave: str, guardada: dict, niveles: dict, criterios: dict) -> dict:
    """Una pregunta de la corrección con rúbrica, como la guarda el log (ver correccion.py)."""
    definicion = {c["id"]: c for c in criterios["criterios"]}
    salida = []
    for c in guardada["criterios"]:
        d = definicion.get(c["id"], {})
        base = {"id": c["id"], "nombre": d.get("nombre") or c["id"], "en_nota": d.get("en_nota", True) is not False}
        if c.get("aplica", True):
            salida.append({**base, "nivel": niveles[c["id"]]["nivel"], "racional": niveles[c["id"]]["racional"]})
        else:
            salida.append({**base, "aplica": False, "motivo": c.get("motivo", "")})
    return {"rotulo": clave.split()[-1], "rubrica": clave, "criterios": salida}


def _sumar(total: dict, g: dict) -> dict:
    """El consumo de dos tramos: los tokens se suman y la metadata es la de la última llamada."""
    return {"modelo": g["modelo"] or total["modelo"], "entrada": total["entrada"] + g["entrada"],
            "salida": total["salida"] + g["salida"], "meta": g["meta"] or total["meta"]}


def _sin_gasto() -> dict:
    return {"modelo": "", "entrada": 0, "salida": 0, "meta": {}}


def verificar(criterios: dict, guardada: dict, respuesta: str, otras: list[str] | None, numero: int,
              plantilla: str, niveles: dict) -> tuple[dict, list[str], dict]:
    """La pasada de verificación de una pregunta ya calificada (pasadas.py).

    Devuelve (los niveles con que se queda, lo que quedó mal, el consumo de la
    pasada extra). Si los racionales están bien no llama al modelo. Si no,
    pide una corrección más con los problemas y se queda con la que tenga
    menos; si el modelo falla, con la primera."""
    fuentes = _pasadas.fuentes_de(guardada, respuesta)
    problemas = _pasadas.revisar_racionales(niveles, fuentes)
    gasto = _sin_gasto()
    if not problemas:
        return niveles, [], gasto
    ids = list(niveles)
    user = mensaje(criterios, guardada, respuesta, otras, numero) + R.REVISION.format(motivo="; ".join(problemas))
    try:
        r = ia.completar(plantilla, user, json_mode=True, max_tokens=R.MAX_TOKENS)
    except Exception:  # noqa: BLE001 — la primera corrección sirve; queda el aviso
        return niveles, problemas, gasto
    gasto = {"modelo": r.meta.get("modelo") or "", "entrada": r.meta.get("prompt_tokens") or 0,
             "salida": r.meta.get("completion_tokens") or 0, "meta": r.meta}
    try:
        nuevos, _ = validar(json.loads(r.texto), ids)
    except json.JSONDecodeError:
        nuevos = None
    if nuevos is not None:
        otros = _pasadas.revisar_racionales(nuevos, fuentes)
        if len(otros) < len(problemas):
            return nuevos, otros, gasto
    return niveles, problemas, gasto


def corregir(criterios: dict, lista: list[tuple[str, dict]], respuesta: str, plantilla: str,
             pasadas: dict | None = None, plantilla_comentario: str = "") -> tuple[dict, dict]:
    """Corrige una respuesta con las rúbricas de su grupo (`lista`, de rubricas_para).

    `pasadas`: las extra que pidió el semestre (configuracion.pasadas); sin
    ellas, una llamada por pregunta. Lo que la verificación no resolvió va en
    `verificacion` (la lectura lo vuelve aviso) y el comentario enfocado, en
    `retroalimentacion`.

    Devuelve (la corrección con rúbrica, el consumo sumado). Levanta
    RubricaError si alguna pregunta no se pudo evaluar.
    """
    pasadas = pasadas or {}
    otras = [g["pregunta"] for _, g in lista]
    preguntas, gasto, observaciones = [], _sin_gasto(), []
    for numero, (clave, guardada) in enumerate(lista, 1):
        niveles, g = calificar(criterios, guardada, respuesta, otras, numero, plantilla)
        gasto = _sumar(gasto, g)
        if pasadas.get("verificar_correccion"):
            niveles, quedan, g = verificar(criterios, guardada, respuesta, otras, numero, plantilla, niveles)
            gasto = _sumar(gasto, g)
            observaciones += [f"{clave.split()[-1]}: {q}" for q in quedan]
        preguntas.append(bloque(clave, guardada, niveles, criterios))
    datos = {"metodo": _correccion.RUBRICA, "valores": dict(criterios.get("puntajes") or PUNTAJES),
             "preguntas": preguntas, "originalidad": "", "retroalimentacion": ""}
    if pasadas.get("comentario_enfocado"):
        texto, quedan, g = _pasadas.comentar(otras, respuesta, preguntas, plantilla_comentario)
        gasto = _sumar(gasto, g)
        datos["retroalimentacion"] = texto
        observaciones += quedan
    if observaciones:
        datos["verificacion"] = observaciones
    # La originalidad la calcula la lectura, igual que en la página.
    datos["originalidad"] = _correccion.leer(json.dumps(datos, ensure_ascii=False))["originalidad"]
    return datos, gasto


# ── Una instancia, en evaluar ────────────────────────────────────────────────

def faltantes(instancia: int, criterios: dict) -> list[str]:
    """Lo que impide corregir la instancia con rúbrica; vacío si se puede."""
    try:
        items = R.preguntas_de(instancia)
    except R.RubricaError as e:
        return [str(e)]
    guardadas = R.leer_rubricas(instancia)["rubricas"]
    nombres = {"pregunta": "la pregunta", "pauta": "la pauta", "criterios": "los criterios"}
    faltas = []
    for clave, item in sorted(items.items(), key=lambda kv: (kv[0][-1], kv[0])):
        g = guardadas.get(clave)
        if not g:
            faltas.append(f"{clave}: no tiene rúbrica")
        elif g.get("estado") not in APROBADAS:
            faltas.append(f"{clave}: la rúbrica está {g.get('estado') or 'sin estado'}, sin aprobar")
        elif cambios := [nombres.get(c, c) for c in R.desactualizada(g, item, criterios)]:
            lista = ", ".join(cambios[:-1]) + " y " + cambios[-1] if len(cambios) > 1 else cambios[0]
            faltas.append(f"{clave}: la rúbrica está desactualizada (cambió {lista})")
    return faltas


BLOQUEADA = ("✗ No se corrige: este semestre corrige con rúbrica y falta aprobar alguna. "
             "No se corrigió ni se envió nada.")
DONDE_APROBAR = ("   Apruébalas en Configuración › Tests › Rúbricas. Las respuestas quedan en el buzón "
                 "y entran en la próxima corrida.")


class Plan:
    """Con qué se corrige una instancia en esta corrida.

    `metodo` es `pauta` o `rubrica`; `pedido`, lo que dice configuracion.json.
    `bloqueada`: se pidió rúbrica y falta alguna aprobada y al día; la
    instancia no se corrige ni se manda nada. `faltas` dice qué falta y
    `avisos` son las líneas para la salida del trabajo.
    """

    def __init__(self, instancia: int, pedido: str, prueba: bool = False):
        self.instancia = instancia
        self.pedido = pedido
        self.metodo = _configuracion.PAUTA
        self.bloqueada = False
        self.faltas: list[str] = []
        self.avisos: list[str] = []
        self.criterios: dict | None = None
        self.grupos: dict[str, list[tuple[str, dict]]] = {}
        self.plantilla = ""
        self.pasadas: dict[str, bool] = {}
        self.plantilla_comentario = ""
        self._versiones = ""
        if pedido != _configuracion.RUBRICA:
            return
        self.metodo = _configuracion.RUBRICA
        try:
            self.criterios = R.leer_criterios()
            faltas = faltantes(instancia, self.criterios)
        except (R.RubricaError, OSError, json.JSONDecodeError) as e:
            faltas = [str(e)]
        if faltas:
            self.bloqueada = True
            self.faltas = faltas
            self.avisos = [BLOQUEADA, *(f"   · {f}" for f in faltas), DONDE_APROBAR]
            return
        self.grupos = {g: rubricas_para(instancia, g) for g in prefijos()}
        ruta = ruta_prompt()
        self.plantilla = ruta.read_text(encoding="utf-8")
        self.pasadas = _configuracion.pasadas()
        if self.pasadas.get("comentario_enfocado"):
            self.plantilla_comentario = _pasadas.ruta_prompt_comentario().read_text(encoding="utf-8")
        claves = sorted({c for lista in self.grupos.values() for c, _ in lista})
        extra = [n for k, n in (("verificar_correccion", "verificación de cada racional"),
                                ("comentario_enfocado", "comentario enfocado")) if self.pasadas.get(k)]
        self.avisos = [f"Se corrige con rúbrica: {', '.join(claves)}."
                       + (f" Con {' y '.join(extra)}." if extra else "")]
        if prueba:
            return
        # Con qué se corrigió: el prompt, las rúbricas y los criterios, guardados la primera vez.
        flujo = config.PROMPTS.parent
        rubricas = {c: g for lista in self.grupos.values() for c, g in lista}
        self._versiones = versiones.juntar(
            versiones.guardar(flujo, "evaluar_rubrica.md", self.plantilla),
            versiones.guardar(flujo, f"rubrica_{instancia}.json",
                              json.dumps(rubricas, ensure_ascii=False, indent=2, sort_keys=True) + "\n"),
            versiones.guardar(flujo, "criterios.json",
                              json.dumps(self.criterios, ensure_ascii=False, indent=2, sort_keys=True) + "\n"),
            *([versiones.guardar(flujo, "comentario_enfocado.md", self.plantilla_comentario)]
              if self.plantilla_comentario else []))

    @property
    def con_rubrica(self) -> bool:
        """Si se corrige con rúbrica. Una instancia bloqueada no se corrige con nada."""
        return self.metodo == _configuracion.RUBRICA and not self.bloqueada

    @property
    def detalle(self) -> list[str]:
        """Lo que va en el Detalle de la corrección: el método, si el semestre pidió rúbrica."""
        return [f"metodo={self.metodo}"] if self.pedido == _configuracion.RUBRICA else []

    def corregir(self, grupo: str, respuesta: str) -> ia.Texto:
        """La corrección con rúbrica de una respuesta, como texto con su metadata
        (modelo, tokens y versiones), igual que la de evaluar_respuesta.

        Si la verificación dejó algo sin resolver, meta["aviso"] lo dice: evaluar
        deja esa corrección esperando revisión aunque la instancia esté en automático."""
        datos, gasto = corregir(self.criterios, self.grupos[_grupo(grupo)], respuesta, self.plantilla,
                                self.pasadas, self.plantilla_comentario)
        meta = {"modelo": gasto["modelo"], "prompt_tokens": gasto["entrada"], "completion_tokens": gasto["salida"],
                "versiones": versiones.juntar(self._versiones, versiones.parametros(gasto["meta"]))}
        if datos.get("verificacion"):
            meta["aviso"] = "la revisión automática dejó observaciones: espera revisión"
        return ia.Texto(json.dumps(datos, ensure_ascii=False), meta)


def preparar(instancia: int, prueba: bool = False, semestre_id: str | None = None) -> Plan:
    """El plan de corrección de la instancia según configuracion.json. Con
    `prueba` no guarda versiones (una simulación no escribe nada)."""
    return Plan(instancia, _configuracion.correccion(semestre_id), prueba)
