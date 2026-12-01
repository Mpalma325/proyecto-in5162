"""
Lo que usan todos los pasos del instalador: correr programas, hablar con APIs,
leer y escribir el .env y hacer preguntas.

Todo lo que sale de este equipo pasa por `Ejecutor`. Así `--simular` puede
mostrar cada comando y cada pedido en vez de hacerlo, y las pruebas pueden
reemplazar `subprocess.run` y `urlopen` sin tocar la red.
"""

from __future__ import annotations

import getpass
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import textwrap
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
WEB = RAIZ / "web"
ENV = RAIZ / ".env"
# Cloudflare rechaza con 403 (error 1010) el agente por defecto de urllib.
AGENTE = "instalador-curso/1.0"
# Errores de Google que se pasan solos y se reintentan (ver Ejecutor.correr):
# la cuota por minuto que gcloud comparte entre todos sus usuarios, y el rol de
# dueño de un proyecto recién creado, que tarda un minuto en regir.
MARCAS_PASAJERAS = ("RESOURCE_EXHAUSTED", "RATE_LIMIT_EXCEEDED", "Quota exceeded", "USER_PROJECT_DENIED")
REINTENTOS_PASAJEROS = 4
# El ancho de las explicaciones del cuestionario: cabe en la terminal de Cloud Shell.
ANCHO = 78


class Falla(Exception):
    """Un paso no se pudo completar. El mensaje dice qué hacer."""


@dataclass
class Resultado:
    codigo: int
    salida: str = ""
    error: str = ""

    @property
    def ok(self) -> bool:
        return self.codigo == 0


def texto_comando(cmd) -> str:
    return " ".join(shlex.quote(str(p)) for p in cmd)


class Ejecutor:
    """Corre programas y pedidos HTTP, o los muestra si `simular` es verdadero.

    En simulación nada sale del equipo. Una consulta (`lectura=True`) responde
    como si el recurso no existiera, salvo que se le dé un valor `simulado`; así
    la simulación muestra todo lo que haría una instalación desde cero.

    Lo que usa el enlace de instalación (instalador/enlace/), y la terminal no:
    - `entorno`: variables que se agregan a cada programa (la sesión de gcloud
      de quien instala, en una carpeta propia de esa instalación);
    - `antes(cmd)`: se llama antes de cada programa y cada pedido, y puede
      lanzar una Falla (instalación detenida, permiso de Google vencido);
    - `despues(cmd, resultado)`: se llama con el resultado de cada programa,
      antes de decidir si falló, y también puede lanzar una Falla (gcloud
      respondió que el permiso ya no sirve);
    - `transmitir(linea)`: recibe lo que escriben los programas que en la
      terminal se ven en pantalla (`mostrar`), línea a línea, mientras corren.
    """

    def __init__(self, simular: bool = False, escribir=print,
                 correr_proceso=subprocess.run, abrir=urllib.request.urlopen, *,
                 entorno: dict | None = None, antes=None, despues=None, transmitir=None):
        self.simular = simular
        self.escribir = escribir
        self._correr = correr_proceso
        self._abrir = abrir
        self.dormir = time.sleep
        self.entorno = dict(entorno or {})
        self.antes = antes
        self.despues = despues
        self.transmitir = transmitir
        # El programa que se está transmitiendo, para poder detenerlo.
        self._proceso = None
        # Cada comando y cada pedido, en orden. Lo leen las pruebas.
        self.registro: list[str] = []

    def detener(self) -> None:
        """Termina el programa que se está transmitiendo, si hay uno."""
        proceso = self._proceso
        if proceso is not None and proceso.poll() is None:
            proceso.terminate()

    # ------------------------------------------------------------ programas

    def correr(self, cmd: list[str], *, cwd: Path | None = None, entrada: str | None = None,
               env: dict | None = None, lectura: bool = False, simulado: str | None = None,
               mostrar: bool = False, puede_fallar: bool = False) -> Resultado:
        """Corre `cmd` y devuelve su resultado.

        - `entrada` va por la entrada estándar: así una clave nunca queda en la
          línea de comandos ni en el registro.
        - `mostrar` deja que la salida llegue a la pantalla mientras corre (los
          despliegues tardan minutos); si no, se captura.
        - Sin `puede_fallar`, un código distinto de cero es una Falla.
        """
        linea = texto_comando(cmd)
        if cwd and Path(cwd).resolve() != RAIZ:
            linea = f"(en {Path(cwd).resolve().relative_to(RAIZ).as_posix()}/) {linea}"
        if self.antes:
            self.antes(cmd)
        self.registro.append(linea)
        if self.simular:
            self.escribir(f"  [simular] $ {linea}")
            if lectura:
                return Resultado(0, simulado) if simulado is not None else Resultado(1)
            return Resultado(0, simulado or "")
        # En Windows gcloud y npx son .cmd: subprocess no los encuentra por nombre.
        programa = shutil.which(cmd[0]) or cmd[0]
        # gcloud está escrito en Python: en Windows, sin esto, escribe los acentos como «?».
        entorno = {"PYTHONIOENCODING": "utf-8", **os.environ, **self.entorno, **(env or {})}
        for intento in range(1, REINTENTOS_PASAJEROS + 1):
            try:
                if mostrar and self.transmitir:
                    resultado = self._transmitiendo([programa, *cmd[1:]], cwd, entorno, entrada)
                elif mostrar:
                    r = self._correr([programa, *cmd[1:]], cwd=cwd, env=entorno,
                                     input=entrada, text=True, encoding="utf-8", errors="replace",
                                     **({} if entrada is not None else {"stdin": subprocess.DEVNULL}))
                    resultado = Resultado(r.returncode)
                else:
                    r = self._correr([programa, *cmd[1:]], cwd=cwd, env=entorno,
                                     input=entrada, capture_output=True, text=True,
                                     encoding="utf-8", errors="replace",
                                     **({} if entrada is not None else {"stdin": subprocess.DEVNULL}))
                    resultado = Resultado(r.returncode, r.stdout or "", r.stderr or "")
            except FileNotFoundError:
                raise Falla(f"No se encontró el programa «{cmd[0]}». ¿Está instalado y en el PATH?")
            if self.despues:
                self.despues(cmd, resultado)
            if resultado.ok or intento == REINTENTOS_PASAJEROS or \
                    not any(m in resultado.error for m in MARCAS_PASAJERAS):
                break
            self.escribir(f"  Google respondió con un error pasajero (una cuota por minuto, o un permiso "
                          f"recién creado que todavía no rige); nuevo intento en {20 * intento} s...")
            self.dormir(20 * intento)
        if not resultado.ok and not puede_fallar:
            detalle = (resultado.error or resultado.salida).strip()[-1500:]
            raise Falla(f"Falló: {linea}" + (f"\n{detalle}" if detalle else ""))
        return resultado

    def _transmitiendo(self, cmd: list[str], cwd, entorno: dict, entrada: str | None) -> Resultado:
        """Un programa de los que se muestran, con su salida pasada línea a línea
        a `transmitir` mientras corre. Las últimas líneas quedan como `error`, para
        que una Falla diga por qué terminó mal.

        Con un `correr_proceso` de prueba (no subprocess.run) no hay proceso que
        leer en vivo: se corre capturando y las líneas se pasan al final."""
        ultimas: list[str] = []

        def pasar(texto: str) -> None:
            for parte in texto.splitlines():
                ultimas.append(parte)
                del ultimas[:-60]
                self.transmitir(parte)

        if self._correr is not subprocess.run:
            r = self._correr(cmd, cwd=cwd, env=entorno, input=entrada, capture_output=True, text=True,
                             encoding="utf-8", errors="replace",
                             **({} if entrada is not None else {"stdin": subprocess.DEVNULL}))
            pasar((r.stdout or "") + ("\n" if r.stdout and r.stderr else "") + (r.stderr or ""))
            return Resultado(r.returncode, "", "\n".join(ultimas))
        proceso = subprocess.Popen(cmd, cwd=cwd, env=entorno, text=True, encoding="utf-8", errors="replace",
                                   stdin=subprocess.PIPE if entrada is not None else subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self._proceso = proceso
        try:
            if entrada is not None:
                proceso.stdin.write(entrada)
                proceso.stdin.close()
            for linea in proceso.stdout:
                pasar(linea.rstrip("\r\n"))
            codigo = proceso.wait()
        finally:
            self._proceso = None
        return Resultado(codigo, "", "\n".join(ultimas))

    def existe(self, cmd: list[str], **kw) -> bool:
        """Si una consulta (un `describe`) termina bien. No muestra nada."""
        return self.correr(cmd, lectura=True, puede_fallar=True, **kw).ok

    # ------------------------------------------------------------ HTTP

    def pedir(self, metodo: str, url: str, *, token: str | None = None, datos=None,
              cabeceras: dict | None = None, lectura: bool = True, simulado=None,
              tiempo: float = 30, crudo: bool = False) -> tuple[int, object]:
        """Hace un pedido HTTP y devuelve (estado, cuerpo).

        El cuerpo viene como JSON si se puede leer así, si no como bytes; con
        `crudo`, siempre como bytes (un archivo que se respalda tal cual). Un 4xx
        o 5xx no es excepción: se devuelve con su estado. Si no hubo conexión,
        el estado es 0 y el cuerpo, el motivo.
        """
        if self.antes:
            self.antes(["http", metodo, url])
        self.registro.append(f"{metodo} {url}")
        if self.simular:
            self.escribir(f"  [simular] {metodo} {url}")
            if simulado is not None:
                return simulado
            return (404, None) if lectura else (200, {"success": True, "result": {}})
        h = {"User-Agent": AGENTE, **(cabeceras or {})}
        if token:
            h["Authorization"] = f"Bearer {token}"
        cuerpo = None
        if isinstance(datos, (dict, list)):
            cuerpo = json.dumps(datos).encode("utf-8")
            h.setdefault("Content-Type", "application/json")
        elif isinstance(datos, (bytes, bytearray)):
            cuerpo = bytes(datos)
            h.setdefault("Content-Type", "application/octet-stream")
        req = urllib.request.Request(url, data=cuerpo, method=metodo, headers=h)
        try:
            with self._abrir(req, timeout=tiempo) as r:
                datos = r.read()
                return r.status, datos if crudo else _cuerpo(datos)
        except urllib.error.HTTPError as e:
            return e.code, _cuerpo(e.read())
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            return 0, str(getattr(e, "reason", e))


def _cuerpo(datos: bytes):
    try:
        return json.loads(datos.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return datos


# ---------------------------------------------------------------- .env


class Entorno:
    """El .env de la raíz: lo leen modulos/config.py, el motor local y acceso.mjs.

    Se reescribe línea a línea, sin tocar comentarios ni el orden. En simulación
    los cambios quedan solo en memoria.
    """

    def __init__(self, ruta: Path = ENV, simular: bool = False):
        self.ruta = Path(ruta)
        self.simular = simular
        self.lineas: list[str] = (self.ruta.read_text(encoding="utf-8").splitlines()
                                  if self.ruta.exists() else [])

    def valores(self) -> dict[str, str]:
        datos = {}
        for linea in self.lineas:
            s = linea.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            datos[k.strip()] = v.strip().strip('"').strip("'")
        return datos

    def get(self, clave: str, defecto: str = "") -> str:
        return self.valores().get(clave, defecto)

    def set(self, clave: str, valor: str) -> None:
        if "\n" in valor or "\r" in valor:
            raise ValueError(f"{clave}: el valor no puede tener saltos de línea.")
        nueva = f"{clave}={valor}"
        for i, linea in enumerate(self.lineas):
            s = linea.strip()
            if not s.startswith("#") and "=" in s and s.split("=", 1)[0].strip() == clave:
                if self.lineas[i] == nueva:
                    return
                self.lineas[i] = nueva
                break
        else:
            self.lineas.append(nueva)
        self._guardar()

    def _guardar(self) -> None:
        if self.simular:
            return
        self.ruta.write_text("\n".join(self.lineas) + "\n", encoding="utf-8")
        try:
            # Tiene claves: que solo lo lea su dueño.
            os.chmod(self.ruta, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass


# ---------------------------------------------------------------- preguntas

# Al pegar, algunas terminales envuelven el texto con las marcas del «pegado
# entre corchetes» (ESC[200~ … ESC[201~) o mandan Ctrl+V como un carácter; en
# un campo oculto eso llega como parte de la clave. Se quita.
_PEGADO = re.compile(r"\x1b\[20[01]~|[\x00-\x1f\x7f]")


def limpiar_pegado(valor: str | None) -> str:
    """Lo escrito o pegado, sin marcas de pegado ni caracteres de control."""
    return _PEGADO.sub("", valor or "").strip()


def sin_repetir(valor: str) -> str:
    """Una clave pegada varias veces en un campo oculto (no se ve, así que se pega
    de nuevo) queda una sola vez."""
    for veces in range(2, 6):
        if len(valor) % veces == 0:
            parte = valor[:len(valor) // veces]
            if len(parte) >= 20 and parte * veces == valor:
                return parte
    return valor


class Preguntador:
    """Hace las preguntas en la terminal. Las pruebas le pasan una lista de respuestas.

    `clave` y `opciones` no se usan aquí: nombran el dato y sus alternativas
    para el enlace de instalación (instalador/remoto.py, PreguntadorRemoto),
    que muestra la pregunta en la página en vez de leerla de la terminal. La
    terminal ya escribió las alternativas antes de preguntar."""

    def __init__(self, leer=input, leer_secreto=getpass.getpass, escribir=print):
        self._leer = leer
        self._leer_secreto = leer_secreto
        self.escribir = escribir

    def pedir(self, texto: str, *, defecto: str = "", secreto: bool = False, clave: str = "",
              opciones: list[tuple[str, str]] | None = None) -> str:
        sufijo = f" [{defecto}]" if defecto and not secreto else ""
        while True:
            try:
                valor = (self._leer_secreto if secreto else self._leer)(f"{texto}{sufijo}: ")
            except EOFError:
                raise Falla("Se cortó la entrada antes de terminar las preguntas.")
            valor = limpiar_pegado(valor)
            if secreto and valor:
                valor = sin_repetir(valor)
                self.escribir(f"  (recibidos {len(valor)} caracteres)")
            valor = valor or defecto
            if valor:
                return valor
            self.escribir("  Falta este dato.")

    def esperar(self, texto: str = "Presione Enter cuando esté listo", *, clave: str = "") -> None:
        """Una pausa mientras la persona hace algo en el navegador."""
        try:
            self._leer(f"{texto}: ")
        except EOFError:
            raise Falla("Se cortó la entrada antes de terminar las preguntas.")

    def si_no(self, texto: str, defecto: bool = False, *, clave: str = "") -> bool:
        try:
            r = (self._leer(f"{texto} ({'S/n' if defecto else 's/N'}): ") or "").strip().lower()
        except EOFError:
            raise Falla("Se cortó la entrada antes de terminar las preguntas.")
        return defecto if not r else r[0] in "sy"

    def elegir(self, texto: str, opciones: list[tuple[str, str]], *, multiple: bool = False,
               defecto: int | None = None, nota: str = "", revisar=None) -> list[int]:
        """Una pregunta de alternativas: muestra cada una con su explicación y
        devuelve los índices elegidos (desde 0). Nunca acepta texto libre.

        `revisar(indices)` devuelve un mensaje si la combinación no sirve; se
        vuelve a pedir el número sin repetir la pregunta."""
        self.escribir("")
        self.escribir(texto)
        for i, (titulo, detalle) in enumerate(opciones, 1):
            self.escribir(f"  {i}. {titulo}")
            for linea in textwrap.wrap(detalle, ANCHO - 5):
                self.escribir(f"     {linea}")
        if nota:
            self.escribir("")
            for linea in textwrap.wrap(nota, ANCHO - 2):
                self.escribir(f"  {linea}")
        n = len(opciones)
        pedido = "Los números, separados por comas (ej. 1,3)" if multiple else f"El número (1 a {n})"
        sufijo = f" [{defecto + 1}]" if defecto is not None else ""
        while True:
            try:
                r = (self._leer(f"{pedido}{sufijo}: ") or "").strip()
            except EOFError:
                raise Falla("Se cortó la entrada antes de terminar las preguntas.")
            partes = [x for x in re.split(r"[\s,;]+", r) if x] or (
                [str(defecto + 1)] if defecto is not None else [])
            # isascii: «²».isdigit() es True, pero int("²") falla.
            if (partes and all(x.isascii() and x.isdigit() and 1 <= int(x) <= n for x in partes)
                    and (multiple or len(partes) == 1)):
                elegidas = sorted({int(x) - 1 for x in partes})
                error = revisar(elegidas) if revisar else None
                if not error:
                    return elegidas
            else:
                error = f"Escriba {'uno o más números' if multiple else 'un número'} del 1 al {n}."
            for i, linea in enumerate(textwrap.wrap(error, ANCHO - 4)):
                self.escribir(f"  {'✗' if i == 0 else ' '} {linea}")

    def responder(self, ficha: dict, validar):
        """Una pregunta del cuestionario, descrita como datos (`ficha` en
        instalador/cuestionario.py). `validar(texto)` devuelve (valor, error).

        Las de una opción o varias se responden con números, como `elegir`;
        las de número, porcentaje, hora o texto corto, escribiendo el valor,
        y se piden de nuevo hasta que sirvan. Devuelve el valor normalizado."""
        if ficha["tipo"] in ("una", "varias"):
            claves = [o["clave"] for o in ficha["opciones"]]
            elegido = {}

            def revisar(indices):
                elegido["valor"], error = validar(",".join(claves[i] for i in indices))
                return error

            self.elegir(ficha["texto"], [(o["titulo"], o["detalle"]) for o in ficha["opciones"]],
                        multiple=ficha["tipo"] == "varias", nota=ficha["nota"], revisar=revisar,
                        defecto=claves.index(ficha["defecto"]) if ficha["defecto"] in claves else None)
            return elegido["valor"]
        if ficha["nota"]:
            self.escribir("")
            for linea in textwrap.wrap(ficha["nota"], ANCHO - 2):
                self.escribir(f"  {linea}")
        texto = ficha["texto"] + (f" ({ficha['unidad']})" if ficha["unidad"] else "")
        while True:
            valor, error = validar(self.pedir(texto, defecto=ficha["defecto_texto"]))
            if not error:
                return valor
            for i, linea in enumerate(textwrap.wrap(error, ANCHO - 4)):
                self.escribir(f"  {'✗' if i == 0 else ' '} {linea}")


def paso(texto: str, escribir=print) -> None:
    escribir(f"\n=== {texto}")
