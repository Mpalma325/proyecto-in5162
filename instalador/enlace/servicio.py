"""
El servicio del enlace de instalación: la página, la guía y la API.

    python -m instalador.enlace.servicio --falso            # en el PC, con la nube inventada
    python -m instalador.enlace.servicio --falso --pausa 1  # lo mismo, con esperas como las reales
    python -m instalador.enlace.servicio --falso --sin-ejemplo  # sin el curso DEMO1 ya instalado

En Cloud Run (instalador/enlace/desplegar.ps1) corre sin --falso y lee
ENLACE_CLIENT_ID, el id del cliente OAuth con que la página pide el permiso
de Google. Sin él no arranca: aceptaría tokens pedidos por cualquier otra
aplicación.

    GET  /                                  la página
    GET  /guia                              la guía de instalación entera
    GET  /estatico/<archivo>                enlace.js, enlace.css y el video de la portada
    GET  /api/config                        el cliente OAuth y si es la nube inventada
    GET  /api/ayudas                        las secciones de la guía de cada paso
    GET  /api/sesion                        la cuenta, cuánto le queda al permiso y sus instalaciones
    POST /api/cuestionario                 las preguntas que aplican y sus errores
    POST /api/validar                       el formato de cada dato (no prueba nada)
    POST /api/sesion                        entra con el token de Google
    POST /api/sesion/token                  renueva el token (la misma cuenta)
    POST /api/comprobar/<correo|openai|cloudflare>
    POST /api/trabajos                      empieza la instalación
    GET  /api/trabajos/<id>?desde=N         el avance desde el evento N
    POST /api/trabajos/<id>/<respuesta|retomar|detener|olvidar|borrar-respaldo>
    GET  /api/trabajos/<id>/manual          el manual del curso
    GET  /api/trabajos/<id>/respaldo        el respaldo de desmontar (.zip)
    GET  /api/cursos[?de_nuevo=1]           los cursos instalados en los proyectos de la cuenta
    POST /api/cursos                        los cursos de un proyecto dado ({"proyecto"})
    POST /api/mantener                      corre una operación de mantenimiento sobre un curso
    GET  /salud

La sesión viaja en el encabezado X-Sesion, nunca en la dirección ni en una
cookie. Los POST piden además X-Enlace: 1 y JSON: un formulario de otro sitio
no puede mandar eso sin que el navegador pregunte antes (CORS), y este
servicio nunca lo autoriza. El registro anota método, ruta sin consulta y
código: ningún cuerpo, ninguna clave.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from .. import cuestionario, validar
from modulos.semestre.gestion import firma_por_defecto
from . import guia as _guia
from .trabajos import ErrorPedido, Gestor, Opciones, revisar_valores

ESTATICO = Path(__file__).resolve().parent / "estatico"
ARCHIVOS = {"enlace.js": "text/javascript; charset=utf-8", "enlace.css": "text/css; charset=utf-8",
            "demo.jpg": "image/jpeg"}
# El video de la portada (instalador/enlace/demo/video.js). Va por partes
# (Range): Safari no reproduce un video sin eso, y así se puede adelantar.
VIDEO = ESTATICO / "demo.mp4"
# El video y su imagen no cambian entre despliegues de la misma versión.
CACHE_VIDEO = "public, max-age=3600"
MAX_CUERPO = 64 * 1024
GSI = "https://accounts.google.com/gsi/"
CSP = ("default-src 'self'; "
       f"script-src 'self' {GSI}client; "
       f"style-src 'self' {GSI}style; "
       f"frame-src {GSI}; "
       f"connect-src 'self' {GSI}; "
       "img-src 'self' data:; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'; object-src 'none'")


class Limite:
    """Cuántas veces por ventana de tiempo, por clave (la IP)."""

    def __init__(self, veces: int, segundos: float):
        self.veces, self.segundos = veces, segundos
        self.usos: dict[str, list[float]] = {}
        self.candado = threading.Lock()

    def pasa(self, clave: str) -> bool:
        ahora = time.time()
        with self.candado:
            usos = [t for t in self.usos.get(clave, []) if ahora - t < self.segundos]
            if len(usos) >= self.veces:
                self.usos[clave] = usos
                return False
            usos.append(ahora)
            self.usos[clave] = usos
            if len(self.usos) > 10000:  # que no crezca sin fin con IP distintas
                self.usos = {k: v for k, v in self.usos.items() if v and ahora - v[-1] < self.segundos}
            return True


class Servicio:
    """Lo que comparten todos los pedidos: el gestor, la guía ya convertida y la configuración."""

    def __init__(self, gestor: Gestor, *, client_id: str, falso: bool, nube=None, seguro: bool = False):
        self.gestor = gestor
        self.client_id = client_id
        self.falso = falso
        self.nube = nube
        self.seguro = seguro
        g = _guia.Guia()
        self.guia_html = g.pagina()
        self.ayudas = g.ayudas()
        self.problemas_guia = g.revisar()
        self.limite_sesion = Limite(30, 600)
        self.limite_validar = Limite(600, 600)


def _ip(manejador) -> str:
    # En Cloud Run la IP de quien pide es la primera de X-Forwarded-For.
    reenviada = manejador.headers.get("X-Forwarded-For", "")
    return reenviada.split(",")[0].strip() or manejador.client_address[0]


class Manejador(BaseHTTPRequestHandler):
    server_version = "enlace-instalacion"
    sys_version = ""
    servicio: Servicio = None  # lo pone crear_servidor

    # ------------------------------------------------------------ respuestas

    def _encabezados(self, tipo: str, largo: int, cache: str = "no-store") -> None:
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(largo))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        # El origen basta para Google; ninguna dirección de esta página lleva datos.
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Content-Security-Policy", CSP)
        # La ventana de Google que da el permiso le avisa a esta página.
        self.send_header("Cross-Origin-Opener-Policy", "same-origin-allow-popups")
        self.send_header("X-Frame-Options", "DENY")
        if self.servicio.seguro:
            self.send_header("Strict-Transport-Security", "max-age=31536000")

    def _json(self, estado: int, datos) -> None:
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(estado)
        self._encabezados("application/json; charset=utf-8", len(cuerpo))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _texto(self, estado: int, contenido: str | bytes, tipo: str, extra: dict | None = None,
               cache: str = "no-store") -> None:
        cuerpo = contenido.encode("utf-8") if isinstance(contenido, str) else contenido
        self.send_response(estado)
        self._encabezados(tipo, len(cuerpo), cache)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(cuerpo)

    def _video(self) -> None:
        """El video entero, o la parte que pide Range («bytes=a-b», «bytes=a-» o «bytes=-n»)."""
        datos = VIDEO.read_bytes()
        total = len(datos)
        pedido = re.fullmatch(r"bytes=(\d*)-(\d*)", (self.headers.get("Range") or "").strip())
        if pedido and not any(pedido.groups()):
            pedido = None
        inicio, fin = 0, total - 1
        if pedido:
            desde, hasta = pedido.groups()
            if desde:
                inicio = int(desde)
                fin = min(int(hasta), total - 1) if hasta else total - 1
            else:
                inicio = max(0, total - int(hasta))
            if inicio > fin:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{total}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
        parte = datos[inicio:fin + 1]
        self.send_response(206 if pedido else 200)
        self._encabezados("video/mp4", len(parte), CACHE_VIDEO)
        self.send_header("Accept-Ranges", "bytes")
        if pedido:
            self.send_header("Content-Range", f"bytes {inicio}-{fin}/{total}")
        self.end_headers()
        self.wfile.write(parte)

    def _error(self, e: ErrorPedido) -> None:
        self._json(e.estado, {"error": e.mensaje, **e.datos})

    # ------------------------------------------------------------ pedidos

    def _cuerpo(self) -> dict:
        if self.headers.get("X-Enlace") != "1":
            raise ErrorPedido(403, "Pedido sin el encabezado de la página.")
        if not (self.headers.get("Content-Type") or "").startswith("application/json"):
            raise ErrorPedido(415, "Se espera JSON.")
        origen = self.headers.get("Origin")
        if origen and urlsplit(origen).netloc != self.headers.get("Host", ""):
            raise ErrorPedido(403, "Pedido desde otro sitio.")
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            largo = -1
        if largo < 0 or largo > MAX_CUERPO:
            raise ErrorPedido(413, "Pedido demasiado grande.")
        try:
            datos = json.loads(self.rfile.read(largo) or b"{}")
        except (ValueError, UnicodeDecodeError):
            raise ErrorPedido(400, "JSON inválido.")
        if not isinstance(datos, dict):
            raise ErrorPedido(400, "Se espera un objeto JSON.")
        return datos

    def _sesion(self):
        return self.servicio.gestor.sesion(self.headers.get("X-Sesion", ""))

    def do_GET(self):  # noqa: N802
        ruta, _, consulta = self.path.partition("?")
        s = self.servicio
        try:
            if ruta == "/":
                self._texto(200, (ESTATICO / "index.html").read_bytes(), "text/html; charset=utf-8")
            elif ruta == "/guia":
                self._texto(200, s.guia_html, "text/html; charset=utf-8")
            elif ruta == "/estatico/demo.mp4":
                self._video()
            elif ruta.startswith("/estatico/") and ruta[10:] in ARCHIVOS:
                cache = CACHE_VIDEO if ruta.endswith(".jpg") else "no-store"
                self._texto(200, (ESTATICO / ruta[10:]).read_bytes(), ARCHIVOS[ruta[10:]], cache=cache)
            elif ruta == "/salud":
                # La versión es el commit que desplegó desplegar.ps1.
                self._json(200, {"ok": True, "version": os.environ.get("ENLACE_VERSION", "")})
            elif ruta == "/api/config":
                self._json(200, {"client_id": s.client_id, "prueba": s.falso,
                                 "alcances": " ".join(_alcances()), "dominios": list(s.gestor.op.dominios),
                                 "minimo_para_empezar": s.gestor.op.minimo_para_empezar,
                                 "version": s.gestor.op.version})
            elif ruta == "/api/ayudas":
                self._json(200, s.ayudas)
            elif ruta == "/api/sesion":
                self._json(200, s.gestor.datos_sesion(self._sesion()))
            elif ruta == "/api/cursos":
                de_nuevo = (parse_qs(consulta).get("de_nuevo") or ["0"])[0] == "1"
                self._json(200, s.gestor.buscar_cursos(self._sesion(), de_nuevo=de_nuevo))
            elif ruta == "/api/prueba/token" and s.falso:
                from .falso import token_falso
                minutos = float((parse_qs(consulta).get("minutos") or ["60"])[0])
                self._json(200, {"token": token_falso(max(0.2, min(minutos, 60)) * 60)})
            elif m := re.fullmatch(r"/api/trabajos/([A-Za-z0-9_-]{8,40})", ruta):
                desde = (parse_qs(consulta).get("desde") or ["0"])[0]
                self._json(200, s.gestor.avance(self._sesion(), m.group(1), int(desde) if desde.isdigit() else 0))
            elif m := re.fullmatch(r"/api/trabajos/([A-Za-z0-9_-]{8,40})/manual", ruta):
                nombre, contenido = s.gestor.manual(self._sesion(), m.group(1))
                self._texto(200, contenido, "text/html; charset=utf-8",
                            {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(nombre)}"})
            elif m := re.fullmatch(r"/api/trabajos/([A-Za-z0-9_-]{8,40})/respaldo", ruta):
                nombre, contenido = s.gestor.respaldo(self._sesion(), m.group(1))
                self._texto(200, contenido, "application/zip",
                            {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(nombre)}"})
            else:
                self._json(404, {"error": "No existe esa dirección."})
        except ErrorPedido as e:
            self._error(e)

    def do_POST(self):  # noqa: N802
        ruta = self.path.partition("?")[0]
        s, g = self.servicio, self.servicio.gestor
        try:
            datos = self._cuerpo()
            if ruta == "/api/cuestionario":
                if not s.limite_validar.pasa(_ip(self)):
                    raise ErrorPedido(429, "Demasiados pedidos seguidos. Espere un minuto.")
                textos = datos.get("textos") or {}
                respuestas, filas = cuestionario.revisar_textos(textos if isinstance(textos, dict) else {})
                self._json(200, {"filas": filas, "completo": not any(f["error"] for f in filas)})
            elif ruta == "/api/validar":
                if not s.limite_validar.pasa(_ip(self)):
                    raise ErrorPedido(429, "Demasiados pedidos seguidos. Espere un minuto.")
                self._json(200, _validar(datos))
            elif ruta == "/api/sesion":
                if not s.limite_sesion.pasa(_ip(self)):
                    raise ErrorPedido(429, "Demasiados intentos de entrar. Espere unos minutos.")
                self._json(200, g.entrar(str(datos.get("token", ""))))
            elif ruta == "/api/sesion/token":
                self._json(200, g.renovar(self.headers.get("X-Sesion", ""), str(datos.get("token", ""))))
            elif m := re.fullmatch(r"/api/comprobar/(correo|openai|cloudflare)", ruta):
                self._json(200, g.comprobar(self._sesion(), m.group(1), datos.get("valores") or {}))
            elif ruta == "/api/trabajos":
                self._json(200, g.empezar(self._sesion(), datos.get("valores") or {}, datos.get("textos")))
            elif ruta == "/api/cursos":
                self._json(200, g.buscar_cursos(self._sesion(), proyecto=str(datos.get("proyecto") or "")))
            elif ruta == "/api/mantener":
                textos = datos.get("textos")
                self._json(200, g.mantener(self._sesion(), str(datos.get("comando") or ""),
                                           str(datos.get("curso") or ""), str(datos.get("proyecto") or ""),
                                           _objeto(datos, "valores"), _objeto(datos, "respuestas"),
                                           textos if isinstance(textos, dict) else None))
            elif m := re.fullmatch(r"/api/trabajos/([A-Za-z0-9_-]{8,40})/"
                                   r"(respuesta|retomar|detener|olvidar|borrar-respaldo)", ruta):
                sesion, tid, que = self._sesion(), m.group(1), m.group(2)
                if que == "respuesta":
                    self._json(200, g.responder(sesion, tid, datos.get("pregunta"), datos.get("texto")))
                elif que == "retomar":
                    self._json(200, g.retomar(sesion, tid, datos.get("valores") or {}, datos.get("textos")))
                elif que == "detener":
                    self._json(200, g.detener(sesion, tid))
                elif que == "borrar-respaldo":
                    self._json(200, g.borrar_respaldo(sesion, tid))
                else:
                    self._json(200, g.olvidar(sesion, tid))
            else:
                self._json(404, {"error": "No existe esa dirección."})
        except ErrorPedido as e:
            self._error(e)

    def log_message(self, formato, *args):
        # Sin consulta ni cuerpo: ahí no hay claves, pero tampoco hace falta guardarlas.
        ruta = self.path.partition("?")[0] if hasattr(self, "path") else ""
        codigo = args[1] if len(args) > 1 else ""
        sys.stderr.write(f"[enlace] {getattr(self, 'command', '')} {ruta} -> {codigo}\n")


def _alcances():
    from .google import ALCANCES
    return ALCANCES


def _objeto(datos: dict, clave: str) -> dict:
    valor = datos.get(clave)
    if valor is None:
        return {}
    if not isinstance(valor, dict):
        raise ErrorPedido(400, f"{clave} tiene que ser un objeto.")
    return valor


def _validar(datos: dict) -> dict:
    """El formato de lo que se ha escrito, y lo que se deriva de ello: la firma
    por defecto, el id del proyecto que se creará y el enlace del token."""
    valores = datos.get("valores") or {}
    if not isinstance(valores, dict):
        raise ErrorPedido(400, "valores tiene que ser un objeto.")
    salida, errores, _ = revisar_valores({k: v for k, v in valores.items() if v not in (None, "")}, None,
                                         completo=False)
    curso = salida.get("CURSO", "")
    return {
        "errores": errores,
        "firma": firma_por_defecto(curso) if curso else "",
        "proyecto": f"{curso.lower()}-cursos" if curso else "",
        "enlace_token": validar.enlace_token_cf(curso or "curso"),
        "sitio": f"https://{curso.lower()}.{curso.lower()}-cursos.workers.dev" if curso else "",
    }


def crear_servidor(servicio: Servicio, host: str, puerto: int) -> ThreadingHTTPServer:
    manejador = type("ManejadorEnlace", (Manejador,), {"servicio": servicio})
    servidor = ThreadingHTTPServer((host, puerto), manejador)
    servidor.daemon_threads = True

    def limpiar():
        while True:
            time.sleep(300)
            servicio.gestor.purgar()

    threading.Thread(target=limpiar, daemon=True, name="purgar").start()
    return servidor


def leer_dominios(texto: str) -> tuple[str, ...]:
    """ENLACE_DOMINIOS: «uchile.cl» o «uchile.cl, otra.cl»; con o sin @."""
    dominios = []
    for d in texto.replace(";", ",").split(","):
        d = d.strip().lower().lstrip("@")
        if d and not re.fullmatch(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+", d):
            raise SystemExit(f"ENLACE_DOMINIOS: «{d}» no parece un dominio.")
        if d and d not in dominios:
            dominios.append(d)
    return tuple(dominios)


def armar(falso: bool, pausa: float = 0.0, client_id: str = "", dominios: tuple[str, ...] = (),
          ejemplo: bool = True) -> Servicio:
    if falso:
        from .falso import NubeFalsa
        nube = NubeFalsa(pausa=pausa, client_id="cliente-de-prueba")
        # Un curso ya instalado (DEMO1), para recorrer el mantenimiento sin instalar antes.
        # Sin él (--sin-ejemplo), la cuenta empieza vacía, como la de un profesor nuevo.
        if ejemplo:
            nube.sembrar()
        # Con la nube inventada el permiso puede durar minutos: se piden márgenes cortos.
        op = Opciones(client_id="cliente-de-prueba", falso=True, pausa=pausa, minimo_para_empezar=60,
                      margen_gcloud=60, espera_permiso=600, dominios=dominios, version="prueba")
        return Servicio(Gestor(op, nube=nube), client_id="", falso=True, nube=nube)
    if not client_id:
        raise SystemExit("Falta ENLACE_CLIENT_ID: el id del cliente OAuth de la página "
                         "(docs/instalador.md, «El enlace de instalación»).")
    op = Opciones(client_id=client_id, dominios=dominios, version=os.environ.get("ENLACE_VERSION", "").strip())
    return Servicio(Gestor(op), client_id=client_id, falso=False, seguro=True)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m instalador.enlace.servicio",
                                description="El enlace de instalación: página, guía y API.")
    p.add_argument("--falso", action="store_true",
                   help="con la nube inventada de falso.py: nada sale del equipo")
    p.add_argument("--pausa", type=float, default=0.3,
                   help="con --falso, cuánto se parecen las esperas a las reales (1 = parecidas, 0 = ninguna)")
    p.add_argument("--sin-ejemplo", action="store_true",
                   help="con --falso, sin el curso DEMO1 ya instalado: la cuenta empieza vacía")
    p.add_argument("--puerto", type=int, default=int(os.environ.get("PORT", "8095")))
    args = p.parse_args(argv)
    servicio = armar(args.falso, args.pausa, os.environ.get("ENLACE_CLIENT_ID", "").strip(),
                     leer_dominios(os.environ.get("ENLACE_DOMINIOS", "")), ejemplo=not args.sin_ejemplo)
    for problema in servicio.problemas_guia:
        print(f"[enlace] guía: {problema}", file=sys.stderr)
    # En Cloud Run (que define PORT) se escucha en todas las interfaces; en el PC, solo en el equipo.
    host = "0.0.0.0" if os.environ.get("PORT") and not args.falso else "127.0.0.1"
    servidor = crear_servidor(servicio, host, args.puerto)
    print(f"[enlace] escuchando en http://{host}:{args.puerto}  "
          f"{'NUBE INVENTADA: nada sale del equipo' if args.falso else 'nube real'}", flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
