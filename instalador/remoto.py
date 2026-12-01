"""
El instalador sin terminal: lo que usa el enlace de instalación (instalador/enlace/).

Corre los mismos comandos de instalador/principal.py, con tres cambios:

- el .env vive en la memoria de la instalación (`EntornoMemoria`): empieza con
  las respuestas de la página y se va llenando con lo que el instalador anota,
  igual que el archivo. Nunca se escribe en disco;
- las preguntas las responde la página (`PreguntadorRemoto`). Las que ya se
  respondieron en el formulario están en el .env y el instalador no las
  vuelve a hacer, como cuando se corre de nuevo en la terminal. Las que
  aparecen en el camino (una contraseña que Gmail rechazó, «active R2 y
  siga», el id de proyecto que ya era de otro) se le pasan a `consultar`,
  que espera la respuesta de la página;
- el avance sale por `avance(tipo, texto)`: «linea» para lo que el instalador
  escribe y «programa» para la salida de gcloud, wrangler y npm.

    from instalador import remoto
    codigo, env = remoto.correr("instalar", {"CURSO": "ABC123", ...}, avance, consultar=...)

Sin `consultar`, una pregunta que falta es una Falla: sirve para correr con
todas las respuestas dadas, sin nadie al otro lado.
"""

from __future__ import annotations

import imaplib
import re
import smtplib
import time
from argparse import Namespace

from .comun import Ejecutor, Entorno, Falla, limpiar_pegado, sin_repetir

# Las variables del .env que son claves: no salen en el avance y se borran de la
# memoria al terminar.
SECRETAS = ("CORREO_APP_PASSWORD", "OPENAI_API_KEY", "CLOUDFLARE_API_TOKEN", "WEB_TOKEN", "TOKEN_WEB")


class Detenida(Falla):
    """La persona detuvo la instalación desde la página."""


class PermisoVencido(Falla):
    """Venció el permiso de una hora que dio Google a la página."""


class EntornoMemoria(Entorno):
    """El .env de una instalación desde el enlace: las mismas operaciones que
    Entorno, en memoria. No tiene archivo (`ruta` es None) y no guarda nada."""

    def __init__(self, valores: dict | None = None):
        self.ruta = None
        self.simular = False
        self.lineas: list[str] = []
        for clave, valor in (valores or {}).items():
            if valor not in (None, ""):
                self.set(clave, str(valor))

    def _guardar(self) -> None:
        pass

    def sin_claves(self) -> dict[str, str]:
        return {k: v for k, v in self.valores().items() if k not in SECRETAS}

    def claves(self) -> list[str]:
        """Los valores de las claves, para tacharlos si aparecen en el avance."""
        return [v for k, v in self.valores().items() if k in SECRETAS and v]

    def olvidar_claves(self) -> None:
        self.lineas = [linea for linea in self.lineas
                       if linea.split("=", 1)[0].strip() not in SECRETAS]


def _para_la_pagina(texto: str) -> str:
    """Lo que la terminal dice con Enter, dicho para la página: ahí cada
    pregunta tiene un botón «Seguir», y dejar un campo en blanco es lo que en
    la terminal era Enter sin escribir nada."""
    m = re.fullmatch(r"Presione Enter cuando (.+)", texto)
    if m:
        return f"Cuando {m.group(1)}, haga clic en «Seguir»"
    return (texto.replace("(Enter para dejarla igual)", "(en blanco, queda la misma)")
            .replace("(Enter para volver a intentar)", "(en blanco, vuelvo a intentar)")
            .replace("presione Enter dos veces: la primera responde que no a seguir sin comprobar y la "
                     "segunda deja la misma clave, que se prueba de nuevo",
                     "responda «No» a seguir sin comprobar y deje la clave en blanco: se prueba de nuevo "
                     "la misma")
            .replace("presione Enter", "haga clic en «Seguir»")
            .replace("Presione Enter", "Haga clic en «Seguir»"))


class PreguntadorRemoto:
    """Las preguntas del instalador, respondidas desde la página.

    `respuestas` son las que se saben de antes, por clave; cada una se usa una
    vez. Lo demás va a `consultar(pregunta)`, un diccionario que se pasa a JSON
    ({tipo, clave, texto, error, ...}), que devuelve el texto de la respuesta.
    `error` es la última línea con ✗ que escribió el instalador antes de
    preguntar: por qué se pregunta de nuevo. Quien arma el Contexto le pasa a
    `anotar` todo lo que se escribe."""

    def __init__(self, consultar=None, escribir=print, respuestas: dict | None = None):
        self._consultar = consultar
        self.escribir = escribir
        self.respuestas = dict(respuestas or {})
        self.ultimo_error = ""

    def anotar(self, texto) -> None:
        for linea in str(texto).splitlines():
            s = linea.strip()
            if s.startswith("==="):
                self.ultimo_error = ""
            elif s.startswith("✗"):
                self.ultimo_error = s.lstrip("✗").strip()

    def _preguntar(self, **pregunta) -> str:
        error, self.ultimo_error = _para_la_pagina(self.ultimo_error), ""
        if self._consultar is None:
            raise Falla(f"Falta una respuesta: {pregunta.get('texto')}" + (f" ({error})" if error else ""))
        respuesta = self._consultar({"error": error, **pregunta})
        return "" if respuesta is None else str(respuesta)

    def _sabida(self, clave: str):
        return self.respuestas.pop(clave) if clave and clave in self.respuestas else None

    def pedir(self, texto: str, *, defecto: str = "", secreto: bool = False, clave: str = "",
              opciones: list[tuple[str, str]] | None = None) -> str:
        sabida = self._sabida(clave)
        while True:
            if sabida is not None:
                valor, sabida = sabida, None
            else:
                valor = self._preguntar(tipo="texto", clave=clave, texto=_para_la_pagina(texto),
                                        defecto="" if secreto else defecto, con_defecto=bool(defecto),
                                        secreto=secreto,
                                        opciones=[{"valor": v, "titulo": t} for v, t in opciones or []])
            valor = limpiar_pegado(str(valor))
            if secreto and valor:
                valor = sin_repetir(valor)
            valor = valor or defecto
            if valor:
                return valor
            self.ultimo_error = "Falta este dato."

    def esperar(self, texto: str = "Presione Enter cuando esté listo", *, clave: str = "") -> None:
        if self._sabida(clave) is None:
            self._preguntar(tipo="espera", clave=clave, texto=_para_la_pagina(texto))

    def si_no(self, texto: str, defecto: bool = False, *, clave: str = "") -> bool:
        r = self._sabida(clave)
        if r is None:
            r = self._preguntar(tipo="si_no", clave=clave, texto=texto, defecto="si" if defecto else "no")
        r = str(r).strip().lower()
        return defecto if not r else r[0] in "sy"

    def elegir(self, texto: str, opciones: list[tuple[str, str]], *, multiple: bool = False,
               defecto: int | None = None, nota: str = "", revisar=None, clave: str = "") -> list[int]:
        n = len(opciones)
        sabida = self._sabida(clave)
        while True:
            if sabida is not None:
                r, sabida = str(sabida), None
            else:
                r = self._preguntar(tipo="varias" if multiple else "una", clave=clave, texto=texto, nota=nota,
                                    opciones=[{"valor": str(i), "titulo": t, "detalle": d}
                                              for i, (t, d) in enumerate(opciones, 1)],
                                    defecto=str(defecto + 1) if defecto is not None else "")
            partes = [x for x in re.split(r"[\s,;]+", r) if x] or (
                [str(defecto + 1)] if defecto is not None else [])
            if (partes and all(x.isascii() and x.isdigit() and 1 <= int(x) <= n for x in partes)
                    and (multiple or len(partes) == 1)):
                elegidas = sorted({int(x) - 1 for x in partes})
                error = revisar(elegidas) if revisar else None
                if not error:
                    return elegidas
            else:
                error = f"Elija {'una o más' if multiple else 'una'} de las alternativas."
            self.ultimo_error = error

    def responder(self, ficha: dict, validar):
        """Una pregunta del cuestionario (instalador/cuestionario.py): la página
        la muestra con la misma ficha y la respuesta se valida aquí."""
        sabida = self._sabida(ficha["clave"])
        while True:
            if sabida is not None:
                texto, sabida = sabida, None
            else:
                texto = self._preguntar(tipo="cuestionario", clave=ficha["clave"], texto=ficha["texto"],
                                        ficha=ficha)
            valor, error = validar(texto)
            if not error:
                return valor
            self.ultimo_error = error


def correr(comando: str, valores: dict, avance, *, consultar=None, respuestas: dict | None = None,
           ej: Ejecutor | None = None, cuenta_google: str = "", entregar=None,
           smtp=smtplib.SMTP, imap=imaplib.IMAP4_SSL, esperar=time.sleep,
           env: EntornoMemoria | None = None, version: str = "",
           datos: dict | None = None) -> tuple[int, EntornoMemoria]:
    """Corre `comando` (instalar, estado...) sin terminal.

    `valores` se agregan al .env en memoria (`env`, nuevo si no se da: para
    retomar se pasa el de la corrida anterior, que sabe lo que ya se hizo).
    `avance(tipo, texto)` recibe «linea» y «programa». `version` es el commit
    del enlace (queda en la configuración guardada del curso) y `datos`, si se
    da, recibe lo que el comando deja para la página (las filas de `estado`).
    Devuelve el código de salida y el .env como quedó."""
    from . import principal

    env = env if env is not None else EntornoMemoria()
    for clave, valor in valores.items():
        if valor not in (None, ""):
            env.set(clave, str(valor))
    preg = PreguntadorRemoto(consultar, respuestas=respuestas)

    def escribir(texto="") -> None:
        texto = _para_la_pagina(str(texto))
        preg.anotar(texto)
        avance("linea", texto)

    preg.escribir = escribir
    if ej is None:
        ej = Ejecutor()
    ej.escribir = escribir
    if ej.transmitir is None:
        ej.transmitir = lambda linea: avance("programa", linea)
    ctx = principal.Contexto(ej=ej, env=env, preg=preg, escribir=escribir, smtp=smtp, imap=imap,
                             esperar=esperar, enlace=True, cuenta_google=cuenta_google, entregar=entregar,
                             version=version, datos=datos if datos is not None else {})
    codigo = principal.correr(ctx, Namespace(accion=comando, simular=ej.simular, sin_git=True))
    return codigo, env
