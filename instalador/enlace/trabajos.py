"""
Las instalaciones que corren desde el enlace.

Una `Sesion` es una persona que entró con Google: su cuenta, el token de una
hora y cuándo vence. Un `Trabajo` es una instalación: corre
instalador/remoto.py en un hilo, con el .env en memoria, y va dejando su
avance en una lista numerada que la página lee cada segundo (`avance`).
Cuando el instalador pregunta algo que el formulario no traía, el hilo se
queda esperando la respuesta de la página.

Lo que se guarda y dónde:
- las claves (correo, OpenAI, Cloudflare) viven en el .env en memoria del
  trabajo. No se escriben en disco, no salen en el avance (se tachan si
  aparecen) y se borran cuando la instalación termina bien, cuando la persona
  pide borrarlas o a las 2 horas sin uso;
- el token de Google vive en la sesión y, mientras corre gcloud, en un
  archivo de la carpeta temporal de esa instalación (google.SesionGcloud), que
  se borra cuando el hilo termina. En Cloud Run esa carpeta está en memoria.

Si el permiso de Google está por vencer, el trabajo se detiene antes del
próximo gcloud y espera a que la página lo renueve. Si vence igual (gcloud
responde UNAUTHENTICATED), el trabajo termina en «permiso_vencido» y
«Retomar» lo corre de nuevo con el mismo .env: el instalador encuentra lo que
ya creó y sigue.

Todo vive en la memoria de una sola instancia (Cloud Run con
--max-instances=1). Si la instancia se reinicia, las instalaciones en curso
se pierden; volver a correrla desde la página es seguro, porque el instalador
no duplica lo que existe.
"""

from __future__ import annotations

import hashlib
import imaplib
import secrets
import smtplib
import subprocess
import threading
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .. import cloudflare as cfl
from .. import cuestionario, remoto, validar
from ..comun import WEB, Ejecutor, Falla, limpiar_pegado, sin_repetir
from ..remoto import EntornoMemoria
from modulos.semestre.gestion import firma_por_defecto
from . import google


@dataclass
class Opciones:
    client_id: str = ""
    # Los dominios de las cuentas que admite (vacío: todas). Con la app OAuth
    # «Interna» de la organización, Google ya deja fuera a las demás.
    dominios: tuple[str, ...] = ()
    # Con la nube inventada de falso.py: nada sale del equipo.
    falso: bool = False
    pausa: float = 0.0
    # El permiso de Google dura una hora: para empezar se piden 20 minutos, y
    # antes de cada gcloud, 10 (lo que tarda en construir el motor).
    minimo_para_empezar: float = 20 * 60
    margen_gcloud: float = 10 * 60
    espera_respuesta: float = 30 * 60
    espera_permiso: float = 30 * 60
    simultaneas: int = 3
    olvido: float = 2 * 3600
    max_eventos: int = 8000
    comprobaciones_por_hora: int = 30


class ErrorPedido(Exception):
    """Un pedido de la página que no se puede atender: va como respuesta HTTP."""

    def __init__(self, estado: int, mensaje: str, **datos):
        super().__init__(mensaje)
        self.estado = estado
        self.mensaje = mensaje
        self.datos = datos


@dataclass
class Sesion:
    id: str
    cuenta: str
    token: str
    vence: float
    usada: float
    comprobaciones: list[float] = field(default_factory=list)


@dataclass
class Trabajo:
    id: str
    cuenta: str
    curso: str
    env: EntornoMemoria
    estado: str = "corriendo"   # corriendo, pregunta, permiso, listo, error, permiso_vencido, detenido
    eventos: list[dict] = field(default_factory=list)
    n: int = 0
    pregunta: dict | None = None
    respuesta: str | None = None
    n_pregunta: int = 0
    detener: bool = False
    motivo: str = ""
    vence: float = 0.0          # el del token con que corre
    token: str = ""
    gcloud: google.SesionGcloud | None = None
    ej: Ejecutor | None = None
    manual: tuple[str, str] | None = None
    resumen: dict | None = None
    respuestas_secretas: list[str] = field(default_factory=list)
    enviados: dict[str, str] = field(default_factory=dict)  # huella de lo último que mandó la página
    corridas: int = 0
    tocado: float = field(default_factory=time.time)

    @property
    def activo(self) -> bool:
        return self.estado in ("corriendo", "pregunta", "permiso")


def _huellas(valores: dict) -> dict[str, str]:
    """Huella de cada valor, para saber en «Retomar» qué cambió sin guardar las claves dos veces."""
    return {k: hashlib.sha256(str(v).encode()).hexdigest() for k, v in valores.items()}


# Lo que la página puede mandar, y cómo se revisa y normaliza cada valor.
def _clave(v: str) -> str:
    return sin_repetir(limpiar_pegado(v))


NORMALIZAR = {
    "CURSO": lambda v: v.strip().upper(),
    "NOMBRE_CURSO": lambda v: v.strip(),
    "FIRMA": lambda v: v.strip(),
    "CORREO_REMITENTE": lambda v: v.strip().lower(),
    "CORREO_APP_PASSWORD": lambda v: _clave(v).replace(" ", ""),
    "OPENAI_API_KEY": _clave,
    "CLOUDFLARE_API_TOKEN": _clave,
    "GCP_PROYECTO": lambda v: v.strip().lower(),
    "ACCESO_CORREOS": lambda v: ",".join(validar.lista_correos(v)[0]) or v.strip(),
}


def _error_clave(v: str) -> str | None:
    if len(v) > 400 or any(c.isspace() for c in v):
        return "No parece una clave: tiene espacios o es demasiado larga."
    return None


REVISAR = {
    "CURSO": validar.error_codigo,
    "NOMBRE_CURSO": validar.error_nombre,
    "FIRMA": validar.error_nombre,
    "CORREO_REMITENTE": validar.error_correo,
    "CORREO_APP_PASSWORD": _error_clave,
    "OPENAI_API_KEY": _error_clave,
    "CLOUDFLARE_API_TOKEN": _error_clave,
    "GCP_PROYECTO": validar.error_proyecto,
    "ACCESO_CORREOS": lambda v: validar.lista_correos(v)[1],
}
OBLIGATORIAS = ("CURSO", "NOMBRE_CURSO", "CORREO_REMITENTE", "CORREO_APP_PASSWORD", "OPENAI_API_KEY",
                "CLOUDFLARE_API_TOKEN", "ACCESO_CORREOS")


def revisar_valores(valores: dict, textos: dict | None, *, completo: bool,
                    ya: dict | None = None) -> tuple[dict, dict, list[dict]]:
    """(valores para el .env, errores por clave, filas del cuestionario).

    `completo` exige las obligatorias, salvo las que ya están en `ya` (el .env
    de una instalación que se retoma). El cuestionario va en `textos`
    ({clave: texto}); None si la página no lo manda."""
    ya = ya or {}
    salida, errores = {}, {}
    for clave, valor in (valores or {}).items():
        if clave not in NORMALIZAR:
            errores[clave] = "No se esperaba este dato."
            continue
        valor = NORMALIZAR[clave](str(valor or ""))
        if not valor:
            continue
        error = REVISAR[clave](valor)
        if error:
            errores[clave] = error
        else:
            salida[clave] = valor
    if completo:
        for clave in OBLIGATORIAS:
            if clave not in salida and clave not in errores and not ya.get(clave):
                errores[clave] = "Falta este dato."
    filas: list[dict] = []
    if textos is not None:
        _, filas = cuestionario.revisar_textos(textos)
        for fila in filas:
            if fila["error"]:
                errores[cuestionario.PREFIJO + fila["clave"].upper()] = fila["error"]
            else:
                salida[cuestionario.PREFIJO + fila["clave"].upper()] = fila["valor"]
    elif completo and not cuestionario.Perfil.desde_env(_Dict(ya)):
        errores["cuestionario"] = "Falta responder qué quiere hacer con la plataforma."
    if completo and "FIRMA" not in salida and not ya.get("FIRMA") and "CURSO" in salida:
        salida["FIRMA"] = firma_por_defecto(salida["CURSO"])
    return salida, errores, filas


class _Dict:
    """Un dict con .get, como Entorno, para Perfil.desde_env."""

    def __init__(self, d):
        self.d = d

    def get(self, clave, defecto=""):
        return self.d.get(clave, defecto)


def _es_gcloud(cmd) -> bool:
    return bool(cmd) and Path(str(cmd[0])).name.lower().startswith("gcloud")


class Gestor:
    def __init__(self, opciones: Opciones | None = None, *, nube=None,
                 abrir=urllib.request.urlopen, correr_proceso=subprocess.run,
                 smtp=smtplib.SMTP, imap=imaplib.IMAP4_SSL, esperar=time.sleep):
        self.op = opciones or Opciones()
        if nube is not None:
            abrir, correr_proceso, smtp, imap = nube.abrir, nube.correr, nube.smtp, nube.imap
            esperar = (lambda s: time.sleep(s * self.op.pausa)) if self.op.pausa else (lambda s: None)
        self.nube = nube
        self.abrir = abrir
        self.correr_proceso = correr_proceso
        self.smtp = smtp
        self.imap = imap
        self.esperar = esperar
        self.sesiones: dict[str, Sesion] = {}
        self.trabajos: dict[str, Trabajo] = {}
        self.cursos: dict[str, str] = {}   # curso -> trabajo que lo está instalando
        self.cond = threading.Condition()

    # ------------------------------------------------------------ sesiones

    def entrar(self, token: str) -> dict:
        permiso = self._permiso(token)
        sesion = Sesion(id=secrets.token_urlsafe(24), cuenta=permiso.cuenta, token=token,
                        vence=permiso.vence, usada=time.time())
        with self.cond:
            self.sesiones[sesion.id] = sesion
        return self.datos_sesion(sesion)

    def renovar(self, sesion_id: str, token: str) -> dict:
        sesion = self.sesion(sesion_id)
        permiso = self._permiso(token)
        if permiso.cuenta != sesion.cuenta:
            raise ErrorPedido(403, f"Entró con {permiso.cuenta}, pero la instalación es de {sesion.cuenta}. "
                                   f"Renueve el permiso con {sesion.cuenta}.")
        with self.cond:
            sesion.token, sesion.vence = token, permiso.vence
            for t in self.trabajos.values():
                if t.cuenta == sesion.cuenta:
                    t.token, t.vence = token, permiso.vence
                    if t.gcloud:
                        t.gcloud.renovar(token)
            self.cond.notify_all()
        return self.datos_sesion(sesion)

    def _permiso(self, token: str) -> google.Permiso:
        try:
            return google.comprobar(token, self.op.client_id, dominios=self.op.dominios, abrir=self.abrir)
        except google.PermisoInvalido as e:
            raise ErrorPedido(401, str(e))
        except Falla as e:
            raise ErrorPedido(502, str(e))

    def datos_sesion(self, sesion: Sesion) -> dict:
        return {"sesion": sesion.id, "cuenta": sesion.cuenta, "quedan": int(sesion.vence - time.time()),
                "trabajos": self._de_la_cuenta(sesion.cuenta)}

    def sesion(self, sesion_id: str) -> Sesion:
        with self.cond:
            sesion = self.sesiones.get(sesion_id or "")
            if not sesion:
                raise ErrorPedido(401, "La sesión venció o no existe. Entre de nuevo con Google.")
            sesion.usada = time.time()
            return sesion

    def _de_la_cuenta(self, cuenta: str) -> list[dict]:
        return [{"id": t.id, "curso": t.curso, "estado": t.estado}
                for t in sorted(self.trabajos.values(), key=lambda t: -t.tocado) if t.cuenta == cuenta]

    def _trabajo(self, sesion: Sesion, trabajo_id: str) -> Trabajo:
        t = self.trabajos.get(trabajo_id or "")
        if not t or t.cuenta != sesion.cuenta:
            raise ErrorPedido(404, "No encuentro esa instalación. Si pasaron más de dos horas, se borró.")
        return t

    # ------------------------------------------------------------ comprobar antes de instalar

    def comprobar(self, sesion: Sesion, que: str, datos: dict) -> dict:
        """Las mismas pruebas del instalador, para avisar en el formulario."""
        ahora = time.time()
        with self.cond:
            sesion.comprobaciones = [t for t in sesion.comprobaciones if ahora - t < 3600]
            if len(sesion.comprobaciones) >= self.op.comprobaciones_por_hora:
                raise ErrorPedido(429, "Demasiadas comprobaciones seguidas. Espere unos minutos.")
            sesion.comprobaciones.append(ahora)
        ej = Ejecutor(abrir=self.abrir, correr_proceso=self.correr_proceso, escribir=lambda *a: None)
        if que == "correo":
            valores, errores, _ = revisar_valores(
                {k: datos.get(k, "") for k in ("CORREO_REMITENTE", "CORREO_APP_PASSWORD")}, None, completo=False)
            if errores or len(valores) < 2:
                return {"ok": False, "mensaje": "Escriba el correo y la contraseña de aplicación.", "errores": errores}
            ok, mensaje = validar.probar_correo(valores["CORREO_REMITENTE"], valores["CORREO_APP_PASSWORD"],
                                                smtp=self.smtp, imap=self.imap)
            return {"ok": ok, "mensaje": mensaje}
        if que == "openai":
            clave = _clave(str(datos.get("OPENAI_API_KEY", "")))
            if not clave or _error_clave(clave):
                return {"ok": False, "mensaje": "Pegue la clave de OpenAI (empieza con sk-)."}
            ok, mensaje = validar.probar_openai(clave, ej)
            return {"ok": ok, "mensaje": mensaje}
        if que == "cloudflare":
            token = _clave(str(datos.get("CLOUDFLARE_API_TOKEN", "")))
            if not token or _error_clave(token):
                return {"ok": False, "mensaje": "Pegue el token de Cloudflare."}
            activo, motivo = validar.verificar_token_cf(token, "", ej)
            if not activo:
                return {"ok": activo, "mensaje": motivo}
            cuentas = validar.cuentas_cf(token, ej) or []
            if len(cuentas) != 1:
                return {"ok": None, "cuentas": cuentas,
                        "mensaje": ("El token sirve. Alcanza a varias cuentas de Cloudflare: la instalación "
                                    "le preguntará cuál es la del curso.") if cuentas else
                                   ("El token sirve, pero no pude ver la cuenta. La instalación le pedirá el "
                                    "Account ID.")}
            ok, mensaje, detalle = validar.probar_cloudflare(token, cuentas[0]["id"], ej)
            return {"ok": ok, "mensaje": mensaje, "cuenta": cuentas[0],
                    "r2": detalle["r2"], "zero_trust": detalle["zero_trust"],
                    "enlace_r2": validar.enlace_r2(cuentas[0]["id"]),
                    "enlace_zero_trust": validar.enlace_zero_trust(cuentas[0]["id"])}
        raise ErrorPedido(404, "No sé comprobar eso.")

    # ------------------------------------------------------------ empezar, retomar

    def empezar(self, sesion: Sesion, valores: dict, textos: dict | None) -> dict:
        env_valores, errores, filas = revisar_valores(valores, textos, completo=True)
        if errores:
            raise ErrorPedido(400, "Hay datos que corregir antes de instalar.", errores=errores, filas=filas)
        t = Trabajo(id=secrets.token_urlsafe(12), cuenta=sesion.cuenta, curso=env_valores["CURSO"],
                    env=EntornoMemoria())
        # Sin id de proyecto en el formulario, el instalador propone <curso>-cursos:
        # se acepta sin preguntar, como Enter en la terminal.
        respuestas = {} if env_valores.get("GCP_PROYECTO") else {"GCP_PROYECTO": ""}
        t.enviados = _huellas(env_valores)
        with self.cond:
            self._puede_correr(sesion, t)
            self.trabajos[t.id] = t
            self._lanzar(sesion, t, env_valores, respuestas)
        return {"trabajo": t.id}

    def retomar(self, sesion: Sesion, trabajo_id: str, valores: dict, textos: dict | None) -> dict:
        t = self._trabajo(sesion, trabajo_id)
        if t.activo:
            raise ErrorPedido(409, "La instalación sigue corriendo.")
        if t.estado == "listo":
            raise ErrorPedido(409, "La instalación ya terminó.")
        env_valores, errores, filas = revisar_valores(valores, textos, completo=True, ya=t.env.valores())
        env_valores.pop("CURSO", None)  # el curso de una instalación no cambia
        if errores:
            raise ErrorPedido(400, "Hay datos que corregir.", errores=errores, filas=filas)
        # Lo que la página manda igual que antes no se vuelve a aplicar: si el
        # profesor corrigió una clave en una pregunta de la instalación, esa
        # corrección vale más que el formulario, que no la conoce.
        huellas = _huellas(env_valores)
        nuevos = {k: v for k, v in env_valores.items() if t.enviados.get(k) != huellas[k]}
        t.enviados.update(huellas)
        env_valores = nuevos
        respuestas = {} if env_valores.get("GCP_PROYECTO") or t.env.get("GCP_PROYECTO") else {"GCP_PROYECTO": ""}
        with self.cond:
            self._puede_correr(sesion, t)
            self._lanzar(sesion, t, env_valores, respuestas)
        return {"trabajo": t.id}

    def _puede_correr(self, sesion: Sesion, t: Trabajo) -> None:
        """Con self.cond tomado."""
        if sesion.vence - time.time() < self.op.minimo_para_empezar:
            raise ErrorPedido(409, "Al permiso de Google le queda poco. Renuévelo antes de empezar.",
                              renovar=True)
        otro = self.cursos.get(t.curso)
        if otro and otro != t.id and self.trabajos.get(otro) and self.trabajos[otro].activo:
            raise ErrorPedido(409, f"Ya hay una instalación de {t.curso} corriendo.")
        if any(x.activo and x.cuenta == sesion.cuenta and x.id != t.id for x in self.trabajos.values()):
            raise ErrorPedido(409, "Ya tiene una instalación corriendo. Espere a que termine.")
        if sum(x.activo for x in self.trabajos.values()) >= self.op.simultaneas:
            raise ErrorPedido(503, "Hay varias instalaciones corriendo ahora. Pruebe de nuevo en unos minutos.")

    def _lanzar(self, sesion: Sesion, t: Trabajo, valores: dict, respuestas: dict) -> None:
        """Con self.cond tomado."""
        t.estado, t.motivo, t.detener, t.pregunta, t.respuesta = "corriendo", "", False, None, None
        t.token, t.vence = sesion.token, sesion.vence
        t.corridas += 1
        t.tocado = time.time()
        self.cursos[t.curso] = t.id
        if t.corridas > 1:
            self._evento(t, "estado", "Retomando la instalación: lo que ya existe no se vuelve a crear.")
        hilo = threading.Thread(target=self._correr, args=(t, valores, respuestas), daemon=True,
                                name=f"instalacion-{t.curso}")
        hilo.start()

    # ------------------------------------------------------------ el hilo de la instalación

    def _correr(self, t: Trabajo, valores: dict, respuestas: dict) -> None:
        config = WEB / cfl.nombre_config(t.curso)
        try:
            self._preparar_config(t, config)
            t.gcloud = google.SesionGcloud(t.token)
            t.ej = Ejecutor(correr_proceso=self.correr_proceso, abrir=self.abrir,
                            entorno=t.gcloud.entorno(), antes=lambda cmd: self._antes(t, cmd),
                            despues=lambda cmd, r: self._despues(t, cmd, r))
            codigo, _ = remoto.correr(
                "instalar", valores, lambda tipo, texto: self._evento(t, tipo, texto),
                consultar=lambda p: self._consultar(t, p), respuestas=respuestas, ej=t.ej,
                cuenta_google=t.cuenta, entregar=lambda nombre, contenido: self._entregar(t, nombre, contenido),
                smtp=self.smtp, imap=self.imap, esperar=self.esperar, env=t.env)
        except Falla as e:
            self._evento(t, "linea", f"\n✗ {e}")
            codigo = 1
        except Exception as e:  # noqa: BLE001 (lo que no sea Falla también tiene que llegar a la página)
            self._evento(t, "linea", f"\n✗ Error inesperado del servicio: {type(e).__name__}: {e}")
            codigo = 1
        finally:
            if t.gcloud:
                t.gcloud.cerrar()
                t.gcloud = None
            t.ej = None
            self._limpiar_config(config)
        with self.cond:
            if codigo == 0:
                t.estado = "listo"
                t.resumen = self._resumen(t)
                t.env.olvidar_claves()
            else:
                t.estado = t.motivo or "error"
            t.pregunta = None
            t.tocado = time.time()
            if self.cursos.get(t.curso) == t.id:
                del self.cursos[t.curso]
            self._evento(t, "estado", {"listo": "Instalación terminada.",
                                       "permiso_vencido": "Se detuvo: venció el permiso de Google.",
                                       "detenido": "Instalación detenida."}.get(t.estado, "La instalación se detuvo."))
            self.cond.notify_all()

    def _preparar_config(self, t: Trabajo, config: Path) -> None:
        """web/wrangler.<curso>.toml sale del .env en memoria. Uno que quedó de
        otra corrida de este servicio se borra (el .env manda). Con la nube
        inventada, en un PC, puede ser de una instalación real: no se toca."""
        if not config.exists():
            return
        if self.nube is not None:
            raise Falla(f"Ya existe web/{config.name}, quizá de una instalación real en este equipo. "
                        "En modo de prueba use otro código de curso.")
        config.unlink()

    def _limpiar_config(self, config: Path) -> None:
        try:
            config.unlink()
        except OSError:
            pass

    def _antes(self, t: Trabajo, cmd) -> None:
        if t.detener:
            t.motivo = "detenido"
            raise remoto.Detenida("Instalación detenida desde la página.")
        if not _es_gcloud(cmd):
            return
        with self.cond:
            if t.vence - time.time() >= self.op.margen_gcloud:
                return
            t.estado = "permiso"
            minutos = int((t.vence - time.time()) // 60)
            queda = ("ya venció" if t.vence <= time.time() else "le queda menos de un minuto" if minutos < 1
                     else "le queda 1 minuto" if minutos == 1 else f"le quedan {minutos} minutos")
            self._evento(t, "aviso", f"Al permiso de Google {queda}: renuévelo para seguir. "
                                     "La instalación espera.")
            limite = time.time() + self.op.espera_permiso
            while t.vence - time.time() < self.op.margen_gcloud:
                if t.detener:
                    t.motivo = "detenido"
                    raise remoto.Detenida("Instalación detenida desde la página.")
                if time.time() > limite:
                    t.motivo = "permiso_vencido"
                    raise remoto.PermisoVencido("Nadie renovó el permiso de Google. Renuévelo y use «Retomar»: "
                                                "sigue donde quedó.")
                self.cond.wait(timeout=2)
            t.estado = "corriendo"
            self._evento(t, "aviso", "Permiso renovado: sigo.")

    def _despues(self, t: Trabajo, cmd, resultado) -> None:
        if _es_gcloud(cmd) and not resultado.ok and google.parece_vencido(resultado.error or resultado.salida):
            t.motivo = "permiso_vencido"
            raise remoto.PermisoVencido("Google rechazó el permiso: venció o se revocó. Renuévelo y use "
                                        "«Retomar»: sigue donde quedó.")

    def _consultar(self, t: Trabajo, pregunta: dict) -> str:
        with self.cond:
            t.n_pregunta += 1
            t.pregunta = {**pregunta, "id": t.n_pregunta}
            t.respuesta = None
            t.estado = "pregunta"
            self._evento(t, "pregunta", pregunta.get("texto", ""))
            self.cond.notify_all()
            limite = time.time() + self.op.espera_respuesta
            while t.respuesta is None:
                if t.detener:
                    t.motivo = "detenido"
                    raise remoto.Detenida("Instalación detenida desde la página.")
                if time.time() > limite:
                    raise Falla("La pregunta quedó 30 minutos sin respuesta. Use «Retomar» para seguir.")
                self.cond.wait(timeout=2)
            respuesta, t.respuesta, t.pregunta = t.respuesta, None, None
            t.estado = "corriendo"
            if pregunta.get("secreto"):
                if respuesta:
                    t.respuestas_secretas.append(respuesta)
                self._evento(t, "respuesta", "(recibida)" if respuesta else "(en blanco)")
            else:
                self._evento(t, "respuesta", respuesta or "(en blanco)")
            return respuesta

    def _entregar(self, t: Trabajo, nombre: str, contenido: str) -> None:
        t.manual = (nombre, contenido)

    def _evento(self, t: Trabajo, tipo: str, texto: str) -> None:
        texto = str(texto)
        for secreto in t.env.claves() + t.respuestas_secretas + ([t.token] if t.token else []):
            if len(secreto) >= 8 and secreto in texto:
                texto = texto.replace(secreto, "••••")
        with self.cond:
            t.n += 1
            t.eventos.append({"n": t.n, "tipo": tipo, "texto": texto})
            if len(t.eventos) > self.op.max_eventos:
                # Se pierde lo más viejo de los programas, nunca las líneas del instalador.
                i = next((i for i, e in enumerate(t.eventos) if e["tipo"] == "programa"), 0)
                del t.eventos[i]
            t.tocado = time.time()
            self.cond.notify_all()

    def _resumen(self, t: Trabajo) -> dict:
        env = t.env
        perfil = cuestionario.Perfil.desde_env(env)
        pasos = perfil.guia() if perfil else []
        if not env.get("GCP_PRESUPUESTO"):
            pasos.append("Crear una alerta de presupuesto en console.cloud.google.com/billing/budgets.")
        return {"sitio": env.get("WEB_URL"), "motor": env.get("MOTOR_URL"),
                "entran": validar.lista_correos(env.get("ACCESO_CORREOS"))[0],
                "equipo": env.get("ACCESO_EQUIPO"), "proyecto": env.get("GCP_PROYECTO"),
                "manual": t.manual[0] if t.manual else None, "pasos": pasos}

    # ------------------------------------------------------------ desde la página

    def responder(self, sesion: Sesion, trabajo_id: str, pregunta_id, texto) -> dict:
        t = self._trabajo(sesion, trabajo_id)
        with self.cond:
            if not t.pregunta or str(t.pregunta["id"]) != str(pregunta_id):
                raise ErrorPedido(409, "Esa pregunta ya no está esperando respuesta.")
            if isinstance(texto, list):
                texto = ",".join(map(str, texto))
            texto = str(texto or "")
            if len(texto) > 2000:
                raise ErrorPedido(400, "La respuesta es demasiado larga.")
            t.respuesta = texto
            self.cond.notify_all()
        return {"ok": True}

    def detener(self, sesion: Sesion, trabajo_id: str) -> dict:
        t = self._trabajo(sesion, trabajo_id)
        with self.cond:
            if not t.activo:
                return {"ok": True}
            t.detener = True
            self.cond.notify_all()
        if t.ej:
            t.ej.detener()
        return {"ok": True}

    def olvidar(self, sesion: Sesion, trabajo_id: str) -> dict:
        t = self._trabajo(sesion, trabajo_id)
        if t.activo:
            raise ErrorPedido(409, "La instalación sigue corriendo: deténgala antes.")
        with self.cond:
            t.env.olvidar_claves()
            self.trabajos.pop(t.id, None)
        return {"ok": True}

    def avance(self, sesion: Sesion, trabajo_id: str, desde: int = 0) -> dict:
        t = self._trabajo(sesion, trabajo_id)
        with self.cond:
            eventos = [e for e in t.eventos if e["n"] > desde][:800]
            return {"estado": t.estado, "curso": t.curso, "eventos": eventos, "n": t.n,
                    "pregunta": t.pregunta, "resumen": t.resumen,
                    "quedan": int(sesion.vence - time.time()), "corridas": t.corridas,
                    "faltan": [k for k in OBLIGATORIAS if not t.env.get(k)] if not t.activo else []}

    def manual(self, sesion: Sesion, trabajo_id: str) -> tuple[str, str]:
        t = self._trabajo(sesion, trabajo_id)
        if not t.manual:
            raise ErrorPedido(404, "El manual todavía no está.")
        return t.manual

    # ------------------------------------------------------------ limpieza

    def purgar(self, ahora: float | None = None) -> None:
        """Borra las sesiones y las instalaciones sin uso hace más de `olvido`."""
        ahora = time.time() if ahora is None else ahora
        with self.cond:
            for sid, s in list(self.sesiones.items()):
                if ahora - s.usada > self.op.olvido:
                    del self.sesiones[sid]
            for tid, t in list(self.trabajos.items()):
                if not t.activo and ahora - t.tocado > self.op.olvido:
                    t.env.olvidar_claves()
                    t.token = ""
                    del self.trabajos[tid]
