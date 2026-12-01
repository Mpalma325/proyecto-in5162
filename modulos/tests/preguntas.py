"""
Las preguntas de cada instancia de test, leídas de `tests_semanales/data/preguntas.csv`.

El archivo viene en dos formatos, y se distinguen por la columna del id:

- `Semana` (2026-2 y antes): cada fila es una semana ya confirmada. Se llama
  «Semana N», el correo lleva el asunto «… Módulo N: tema» y el texto «La
  pregunta de la semana es». Las columnas nuevas no se usan.
- `Instancia` (semestres nuevos, lo escribe la página): un id entero que el
  docente no ve, más `Tipo` y `Numero` («Control 2»), `Estado` (borrador o
  confirmada), `Envio` y `Cierre` (fecha y hora ISO con zona). El asunto es
  «Control 2: tema». La columna opcional `Revision` (`auto` o `revisar`) dice
  si las correcciones de esa instancia salen solas o esperan al docente;
  vacía o ausente, manda configuracion.json (configuracion.modo_de).

Con las dos columnas a la vez el archivo es un error: no se sabe cuál manda.
El id es el `Item` de notas.csv, del log y del panel en los dos formatos.

Cada grupo del semestre (configuracion.grupos) tiene sus columnas, con su
prefijo: `G1 P1`, `G1 Pauta P1`… hasta `G1 Pauta P3`, y lo mismo con `G2`,
`G3`… En un semestre sin la lista de grupos son `Control P1` y
`Tratamiento P1`, como siempre. Un grupo sin ninguna pregunta en sus
columnas no tiene versión propia en esa instancia: recibe la del primero.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from modulos.datos import lector_csv
from modulos.semestre import configuracion as _configuracion

from . import config

ID_VALIDO = re.compile(r"[1-9][0-9]{0,2}")
COLUMNAS_INSTANCIA = ("Instancia", "Tipo", "Numero", "Estado", "Envio", "Cierre")
TIPO_LEGADO = "Semana"
TIPO_POR_DEFECTO = "Instancia"
_DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


class PreguntasError(ValueError):
    """preguntas.csv no se puede usar como está. Es ValueError: quien ya atrapaba eso, sigue."""


@dataclass
class GrupoPreguntas:
    preguntas: list[str]   # solo las no vacías
    pautas: list[str]      # alineadas con las preguntas

    @property
    def n_preguntas(self) -> int:
        return len(self.preguntas)


@dataclass
class SemanaInfo:
    """Una instancia de test. `semana` es el id (columna Instancia o Semana).

    `versiones` tiene, por clave de grupo, la versión del primer grupo y la
    de cada grupo con versión propia. Los demás reciben la del primero
    (`para_grupo`).
    """
    semana: int
    tema: str
    fecha_entrega: str
    versiones: dict[str, GrupoPreguntas]
    grupos: tuple = field(default=_configuracion.LEGADO)
    tipo: str = TIPO_LEGADO
    numero: int | None = None
    estado: str = "confirmada"
    envio: str = ""
    cierre: str = ""
    legado: bool = True
    revision: str = ""      # la columna Revision tal cual; vacía: el respaldo del semestre

    def __post_init__(self):
        if self.numero is None:
            self.numero = self.semana

    @property
    def instancia(self) -> int:
        return self.semana

    @property
    def nombre(self) -> str:
        """Lo que ve el docente y el alumno: «Control 2», o «Semana 4» en el formato antiguo."""
        return f"{self.tipo} {self.numero}"

    @property
    def borrador(self) -> bool:
        return self.estado == "borrador"

    @property
    def primera(self) -> GrupoPreguntas:
        """La versión del primer grupo: la que recibe quien no tiene versión propia."""
        return self.versiones[self.grupos[0].clave]

    @property
    def preguntas(self) -> list[str]:
        return self.primera.preguntas

    @property
    def pautas(self) -> list[str]:
        return self.primera.pautas

    @property
    def n_preguntas(self) -> int:
        return self.primera.n_preguntas

    def para_grupo(self, grupo) -> GrupoPreguntas:
        """Lo que recibe un alumno con ese valor en la columna Grupo de
        alumnos.csv (la clave o el nombre). Sin grupo, con uno que no existe o
        con uno sin versión propia, la del primer grupo."""
        g = _configuracion.grupo_efectivo(grupo, self.grupos)
        return self.versiones.get(g.clave, self.primera)

    def propia(self, grupo: "_configuracion.Grupo") -> bool:
        """Si ese grupo tiene su propia versión en esta instancia (el primero siempre la tiene)."""
        return grupo.clave in self.versiones

    def distintas(self) -> list[tuple[list, GrupoPreguntas]]:
        """Las versiones que se mandan, cada una con los grupos que la reciben,
        en el orden de los grupos. Dos grupos con el mismo texto van juntos."""
        salida: list[tuple[list, GrupoPreguntas]] = []
        for g in self.grupos:
            version = self.para_grupo(g.clave)
            for grupos, otra in salida:
                if otra == version:
                    grupos.append(g)
                    break
            else:
                salida.append(([g], version))
        return salida


@dataclass
class ArchivoPreguntas:
    columna: str                 # "Instancia" o "Semana"
    filas: dict[int, dict]       # id -> fila limpia, en el orden del archivo
    problemas: list[str]         # filas que no se pudieron leer; se avisan, no paran nada
    repetidos: set[int]
    grupos: tuple = field(default=_configuracion.LEGADO)  # los del semestre, con los que se lee

    @property
    def legado(self) -> bool:
        return self.columna == "Semana"


def _limpia(fila: dict) -> dict:
    return {(k or "").strip(): (v or "").strip() for k, v in fila.items() if k is not None}


def leer_archivo(ruta: Path | None = None, grupos: tuple | None = None) -> ArchivoPreguntas:
    """Las filas de preguntas.csv por id, con lo que no se pudo leer aparte.

    Sin archivo, o con solo la cabecera, no hay instancias (no es un error).
    Un id inválido («4a», «0», «1000») o repetido se informa en `problemas` y
    la fila no se usa. Un archivo con `Semana` e `Instancia` a la vez levanta
    PreguntasError.

    `grupos` son los del semestre (configuracion.grupos); sin ellos, los del
    semestre activo.
    """
    ruta = ruta or config.PREGUNTAS_CSV
    grupos = tuple(grupos or _configuracion.grupos())
    if not Path(ruta).exists():
        return ArchivoPreguntas("Instancia", {}, [], set(), grupos)
    # Coma o punto y coma, UTF-8 o cp1252: puede venir de una planilla.
    lector = lector_csv(ruta)
    columnas = [(c or "").strip() for c in (lector.fieldnames or [])]
    filas = [_limpia(x) for x in lector]
    if "Semana" in columnas and "Instancia" in columnas:
        raise PreguntasError("preguntas.csv tiene las columnas Semana e Instancia a la vez: "
                             "deja solo una (Instancia en los semestres nuevos).")
    if not columnas:
        return ArchivoPreguntas("Instancia", {}, [], set(), grupos)
    if "Semana" not in columnas and "Instancia" not in columnas:
        raise PreguntasError("preguntas.csv no tiene la columna del id (Instancia, o Semana en el formato antiguo).")
    columna = "Instancia" if "Instancia" in columnas else "Semana"

    por_id: dict[int, dict] = {}
    problemas, repetidos = [], set()
    for n, fila in enumerate(filas, start=2):
        crudo = fila.get(columna, "")
        if not crudo:
            if any(fila.values()):
                problemas.append(f"la fila {n} no tiene {columna}: no se usa")
            continue  # una fila en blanco al final es normal
        if not ID_VALIDO.fullmatch(crudo):
            problemas.append(f"la fila {n} tiene {columna} «{crudo}», que no es un número de 1 a 999: no se usa")
            continue
        i = int(crudo)
        if i in por_id:
            repetidos.add(i)
            problemas.append(f"{columna} {i} está repetida (fila {n})")
            continue
        por_id[i] = fila
    if columna == "Instancia":
        problemas.extend(_nombres_repetidos(por_id))
    problemas.extend(_columnas_de_antes(columnas, grupos))
    problemas.extend(preguntas_repetidas(por_id, legado=columna == "Semana", grupos=grupos))
    return ArchivoPreguntas(columna, por_id, problemas, repetidos, grupos)


def columnas_de(grupo: "_configuracion.Grupo") -> list[str]:
    """Las seis columnas de un grupo, en el orden de la plantilla: «G2 P1», «G2 P2», «G2 P3», «G2 Pauta P1»…"""
    return ([f"{grupo.prefijo} P{i}" for i in (1, 2, 3)]
            + [f"{grupo.prefijo} Pauta P{i}" for i in (1, 2, 3)])


def _columnas_de_antes(columnas: list[str], grupos: tuple) -> list[str]:
    """Un semestre con la lista de grupos y un preguntas.csv con las columnas
    de antes (Control y Tratamiento) y sin las del primer grupo: no se lee
    ninguna pregunta. Se avisa con lo que hay que hacer."""
    if _configuracion.es_legado(grupos) or any(c in columnas for c in columnas_de(grupos[0])):
        return []
    if not any(c in columnas for g in _configuracion.LEGADO for c in columnas_de(g)):
        return []
    return [f"tiene las columnas de antes (Control P1, Tratamiento P1…) y el semestre usa grupos con nombre: "
            f"cámbiales el nombre a {grupos[0].prefijo} P1, {grupos[0].prefijo} Pauta P1… "
            "(Control es el grupo 1 y Tratamiento, el 2)"]


def _comparable(texto: str) -> str:
    """El enunciado para comparar: sin tildes, mayúsculas, signos ni espacios de más."""
    # Como normalizar() de web/public/comun.js: NFD y sin los diacríticos combinantes.
    sin_tildes = re.sub("[̀-ͯ]", "", unicodedata.normalize("NFD", texto or ""))
    return " ".join(re.sub(r"[^\w\s]", " ", sin_tildes.lower()).split())


def _nombre_fila(fila: dict, i: int, legado: bool) -> str:
    if legado:
        return f"Semana {i}"
    return f"{(fila.get('Tipo') or TIPO_POR_DEFECTO).strip()} {_numero(fila.get('Numero', ''), i)}"


def preguntas_repetidas(por_id: dict[int, dict], legado: bool = False, grupos: tuple | None = None) -> list[str]:
    """La misma pregunta en dos instancias o más: «Control 2 y Control 5 repiten una pregunta: «…».».

    Se compara el enunciado de cada pregunta de todos los grupos sin tildes,
    mayúsculas, signos ni espacios de más. Dentro de una misma instancia no
    cuenta (los grupos suelen recibir lo mismo). Es un aviso: las dos
    instancias se usan igual. `grupos`: los del semestre activo si no vienen.
    Gemela de preguntasRepetidas (web/public/preguntas.js).
    """
    grupos = tuple(grupos or _configuracion.grupos())
    donde: dict[str, list[int]] = {}
    original: dict[str, str] = {}
    for i in sorted(por_id):
        for grupo in (g.prefijo for g in grupos):
            for n in (1, 2, 3):
                texto = (por_id[i].get(f"{grupo} P{n}") or "").strip()
                clave = _comparable(texto)
                if not clave:
                    continue
                original.setdefault(clave, " ".join(texto.split()))
                ids = donde.setdefault(clave, [])
                if i not in ids:
                    ids.append(i)
    avisos = []
    for clave, ids in donde.items():
        if len(ids) < 2:
            continue
        nombres = [_nombre_fila(por_id[i], i, legado) for i in ids]
        lista = nombres[0] if len(nombres) == 1 else f"{', '.join(nombres[:-1])} y {nombres[-1]}"
        texto = original[clave]
        corto = texto if len(texto) <= 80 else texto[:80].rstrip() + "…"
        avisos.append(f"{lista} repiten una pregunta: «{corto}»")
    return avisos


def _nombres_repetidos(por_id: dict[int, dict]) -> list[str]:
    """Dos instancias con el mismo Tipo y Número: se llaman igual en la página y en el asunto.

    Las dos filas se siguen usando (tienen ids distintos), pero el alumno no
    distingue los correos y la página muestra dos «Control 2». Se avisa.
    """
    vistos: dict[tuple[str, int], int] = {}
    problemas = []
    for i, fila in por_id.items():
        tipo = (fila.get("Tipo") or TIPO_POR_DEFECTO).strip()
        clave = (" ".join(tipo.split()).casefold(), _numero(fila.get("Numero", ""), i))
        if clave in vistos:
            problemas.append(f"{tipo} {clave[1]} aparece dos veces (ids {vistos[clave]} y {i}): "
                             "cambia el número de una de las dos")
        else:
            vistos[clave] = i
    return problemas


def texto_fecha(iso: str) -> str:
    """'2026-10-19T10:15:00-03:00' -> 'lunes 19/10/2026, 10:15', en la hora que trae escrita.

    Es lo que el correo muestra como fecha de entrega cuando la fila no la trae
    escrita, y lo mismo que escribe la página (preguntas.js, textoFecha).
    """
    try:
        d = datetime.fromisoformat(str(iso).strip().replace("Z", "+00:00"))
    except ValueError:
        return ""
    return f"{_DIAS[d.weekday()]} {d:%d/%m/%Y}, {d.hour}:{d:%M}"


def _numero(texto: str, defecto: int) -> int:
    return int(texto) if ID_VALIDO.fullmatch(texto or "") else defecto


def _estado(texto: str) -> str:
    # Vacío es confirmada, como dice el diseño (1.1). Un valor que no se
    # entiende se trata como borrador: así no sale nada que nadie confirmó.
    t = (texto or "").strip().lower()
    return "confirmada" if t in ("", "confirmada") else "borrador"


def instancias(ruta: Path | None = None, avisar: bool = False) -> dict[int, "SemanaInfo"]:
    """Todas las instancias que se pueden leer, por id. Las filas sin preguntas no entran."""
    archivo = leer_archivo(ruta)
    if avisar:
        for p in archivo.problemas:
            print(f"  ⚠ preguntas.csv: {p}")
    salida = {}
    for i, fila in archivo.filas.items():
        try:
            salida[i] = _parsear_fila(fila, i, legado=archivo.legado, grupos=archivo.grupos)
        except ValueError:
            pass
    return salida


def cargar_semana(semana: int, avisos: list[str] | None = None) -> SemanaInfo:
    """La instancia con ese id. Levanta PreguntasError (un ValueError) si no se puede usar.

    Los problemas del archivo se imprimen; con `avisos` (una lista) se agregan
    ahí, para que quien llama los imprima después de su primera línea.
    """
    archivo = leer_archivo()
    for p in archivo.problemas:
        if avisos is None:
            print(f"  ⚠ preguntas.csv: {p}")
        else:
            avisos.append(f"  ⚠ preguntas.csv: {p}")
    if semana in archivo.repetidos:
        raise PreguntasError(f"El id {semana} está repetido en preguntas.csv: no sé cuál fila usar.")
    if semana not in archivo.filas:
        if not archivo.filas:
            raise PreguntasError("Todavía no hay tests en preguntas.csv: créalos en Configuración › Preguntas.")
        if archivo.legado:
            raise PreguntasError(
                f"No encontré la semana {semana} en {config.PREGUNTAS_CSV}. "
                f"Verifica que la columna 'Semana' tenga el número exacto."
            )
        raise PreguntasError(f"La instancia {semana} no existe en preguntas.csv; créala en Configuración › Preguntas.")
    return _parsear_fila(archivo.filas[semana], semana, legado=archivo.legado, grupos=archivo.grupos)


def nombres_de(grupos, corto: bool = False) -> str:
    """«Grupo 1», «Grupo 1 y Grupo 3», «Grupo 1, Grupo 2 y Grupo 4». Con `corto`,
    pasados tres: «Grupo 1 y 33 más»."""
    nombres = [g.nombre for g in grupos]
    if corto and len(nombres) > 3:
        return f"{nombres[0]} y {len(nombres) - 1} más"
    return nombres[0] if len(nombres) == 1 else f"{', '.join(nombres[:-1])} y {nombres[-1]}"


def rotulo_grupo(info: SemanaInfo, valor) -> str:
    """Cómo se nombra el grupo de un alumno en la salida de un trabajo: en
    un semestre de antes, lo que dice su columna Grupo en minúsculas
    («control», «tratamiento»), como siempre; con la lista de grupos, el
    nombre del grupo con que se le envía."""
    if _configuracion.es_legado(info.grupos):
        return (valor or "control").strip().lower()
    return _configuracion.grupo_efectivo(valor, info.grupos).nombre


def contar_preguntas(info: SemanaInfo) -> str:
    """Cuántas preguntas recibe cada grupo, para la salida de un trabajo.

    En un semestre de antes, «control=2 tratamiento=2», como siempre. Con la
    lista de grupos, una entrada por versión: «Grupo 1 y 33 más: 2 · Grupo 5: 3».
    """
    if _configuracion.es_legado(info.grupos):
        return " ".join(f"{g.clave}={info.para_grupo(g.clave).n_preguntas}" for g in info.grupos)
    return " · ".join(f"{nombres_de(gs, corto=True)}: {v.n_preguntas}" for gs, v in info.distintas())


def asunto(info: SemanaInfo) -> str:
    """El asunto del correo de la pregunta. Es también con lo que se reconocen las respuestas."""
    if info.legado:
        return f"Evaluación de Progreso Individual Módulo {info.semana}: {info.tema}"
    return f"{info.nombre}: {info.tema}" if info.tema else info.nombre


def _extraer_grupo(fila: dict, prefijo: str) -> GrupoPreguntas:
    preguntas = []
    pautas = []
    for i in (1, 2, 3):
        p = (fila.get(f"{prefijo} P{i}") or "").strip()
        pa = (fila.get(f"{prefijo} Pauta P{i}") or "").strip()
        if p:
            preguntas.append(p)
            pautas.append(pa)
    return GrupoPreguntas(preguntas=preguntas, pautas=pautas)


def _parsear_fila(fila: dict, semana: int, legado: bool | None = None, grupos: tuple | None = None) -> SemanaInfo:
    fila_limpia = {(k or "").strip(): (v or "").strip() for k, v in fila.items()}
    if legado is None:
        legado = "Instancia" not in fila_limpia
    grupos = tuple(grupos or _configuracion.grupos())

    tema = fila_limpia.get("Tema", "").strip()
    fecha = fila_limpia.get("Fecha de Entrega", "").strip()

    # El primer grupo va siempre; los demás, solo si tienen alguna pregunta propia.
    leidas = [(g, _extraer_grupo(fila_limpia, g.prefijo)) for g in grupos]
    if all(v.n_preguntas == 0 for _, v in leidas):
        if legado:
            raise ValueError(f"La semana {semana} no tiene ninguna pregunta definida.")
        tipo = fila_limpia.get("Tipo") or TIPO_POR_DEFECTO
        raise ValueError(f"{tipo} {_numero(fila_limpia.get('Numero', ''), semana)} no tiene ninguna pregunta definida.")
    versiones = {g.clave: v for k, (g, v) in enumerate(leidas) if k == 0 or v.n_preguntas}

    if legado:
        return SemanaInfo(semana=semana, tema=tema, fecha_entrega=fecha, versiones=versiones, grupos=grupos)

    cierre = fila_limpia.get("Cierre", "")
    return SemanaInfo(
        semana=semana,
        tema=tema,
        # Manda el cierre (es también la hora de la evaluación); la columna Fecha
        # de Entrega, que la página escribe a partir de él, queda de respaldo.
        fecha_entrega=texto_fecha(cierre) or fecha,
        versiones=versiones,
        grupos=grupos,
        tipo=fila_limpia.get("Tipo") or TIPO_POR_DEFECTO,
        numero=_numero(fila_limpia.get("Numero", ""), semana),
        estado=_estado(fila_limpia.get("Estado", "")),
        envio=fila_limpia.get("Envio", ""),
        cierre=cierre,
        legado=False,
        revision=fila_limpia.get("Revision", ""),
    )
