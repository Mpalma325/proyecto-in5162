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

El mantenimiento usa lo mismo. `buscar_cursos` encuentra los cursos de la
cuenta por la configuración que cada instalación deja en su proyecto
(instalador/config_nube.py), y `mantener` corre uno de los comandos de
mantenimiento de principal.py (estado, actualizar, acceso, credenciales,
cuestionario, desmontar) como un Trabajo más. Esos trabajos no se retoman: se
corren de nuevo, y sus claves se borran al terminar, bien o mal. El respaldo
de `desmontar` (un .zip) queda en la memoria del trabajo hasta que la página
pide borrarlo o hasta la limpieza de las 2 horas; mientras no se haya
descargado, el servicio no acepta la confirmación de borrar.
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
from .. import config_nube, cuestionario, remoto, validar
from ..comun import WEB, Ejecutor, Falla, limpiar_pegado, sin_repetir
from ..desmontar import CONFIRMAR, CONFIRMAR_PROYECTO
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
    # El commit del enlace (ENLACE_VERSION): queda en la configuración guardada de cada curso.
    version: str = ""
    # Cuánto vale la lista de cursos de una cuenta antes de buscarlos de nuevo.
    cache_cursos: float = 10 * 60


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
    # El mantenimiento: qué comando corre, lo que deja para la página y el respaldo de desmontar.
    comando: str = "instalar"
    datos: dict = field(default_factory=dict)
    respaldo: tuple[str, bytes] | None = None
    respaldo_hecho: bool = False
    respaldo_bajado: bool = False

    @property
    def activo(self) -> bool:
        return self.estado in ("corriendo", "pregunta", "permiso")

    @property
    def de_mantencion(self) -> bool:
        return self.comando != "instalar"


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
# Los comandos de mantenimiento que corre el enlace, y los que necesitan el
# token de Cloudflare (estado lo usa si viene; credenciales, solo para cambiarlo).
OPERACIONES = ("estado", "actualizar", "acceso", "credenciales", "cuestionario", "desmontar")
CON_CLOUDFLARE = ("actualizar", "acceso", "cuestionario", "desmontar")
FIN = {"instalar": ("Instalación terminada.", "La instalación se detuvo."),
       "estado": ("Revisión terminada.", "La revisión no pudo terminar."),
       "actualizar": ("Actualización terminada.", "La actualización se detuvo."),
       "acceso": ("Lista de acceso cambiada.", "El cambio de acceso se detuvo."),
       "credenciales": ("Credencial cambiada.", "El cambio de credencial se detuvo."),
       "cuestionario": ("Respuestas aplicadas.", "El cuestionario se detuvo."),
       "desmontar": ("Desmontaje terminado.", "El desmontaje se detuvo.")}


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
        self.cursos: dict[str, str] = {}   # curso -> trabajo que lo está instalando o manteniendo
        self.encontrados: dict[str, tuple[float, dict]] = {}  # cuenta -> (cuándo, buscar_cursos)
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
        return [{"id": t.id, "curso": t.curso, "estado": t.estado, "comando": t.comando}
                for t in sorted(self.trabajos.values(), key=lambda t: -t.tocado) if t.cuenta == cuenta]

    def _trabajo(self, sesion: Sesion, trabajo_id: str) -> Trabajo:
        t = self.trabajos.get(trabajo_id or "")
        if not t or t.cuenta != sesion.cuenta:
            raise ErrorPedido(404, "No encuentro esa instalación. Si pasaron más de dos horas, se borró.")
        return t

    def _contar(self, sesion: Sesion) -> None:
        """Las comprobaciones y búsquedas de una sesión: cada una corre programas o pide a la red."""
        ahora = time.time()
        with self.cond:
            sesion.comprobaciones = [t for t in sesion.comprobaciones if ahora - t < 3600]
            if len(sesion.comprobaciones) >= self.op.comprobaciones_por_hora:
                raise ErrorPedido(429, "Demasiadas comprobaciones seguidas. Espere unos minutos.")
            sesion.comprobaciones.append(ahora)

    # ------------------------------------------------------------ los cursos de la cuenta

    def buscar_cursos(self, sesion: Sesion, proyecto: str = "", de_nuevo: bool = False) -> dict:
        """{"cursos": [...], "aviso"}: los cursos instalados en los proyectos de la
        cuenta, con su configuración guardada (sin claves). Con `proyecto`, solo
        ese. La lista de la cuenta se guarda unos minutos."""
        proyecto = (proyecto or "").strip().lower()
        if proyecto and validar.error_proyecto(proyecto):
            raise ErrorPedido(400, validar.error_proyecto(proyecto))
        with self.cond:
            guardada = self.encontrados.get(sesion.cuenta)
        if not proyecto and not de_nuevo and guardada and time.time() - guardada[0] < self.op.cache_cursos:
            return guardada[1]
        if sesion.vence - time.time() < 60:
            raise ErrorPedido(409, "Venció el permiso de Google. Renuévelo y busque de nuevo.", renovar=True)
        self._contar(sesion)
        gc = google.SesionGcloud(sesion.token)
        try:
            ej = Ejecutor(correr_proceso=self.correr_proceso, abrir=self.abrir, entorno=gc.entorno(),
                          escribir=lambda *a: None)
            if proyecto:
                hallados = {"cursos": config_nube.cursos_del_proyecto(ej, proyecto), "aviso": ""}
                if not hallados["cursos"]:
                    hallados["aviso"] = (f"No se encontró la configuración de ningún curso en {proyecto}. Revise el id, "
                                         "y que esta cuenta tenga permiso sobre ese proyecto.")
            else:
                hallados = config_nube.buscar(ej)
        except Falla as e:
            if google.parece_vencido(str(e)):
                raise ErrorPedido(401, "Google rechazó el permiso: venció o se revocó. Entre de nuevo.")
            raise ErrorPedido(502, str(e))
        finally:
            gc.cerrar()
        salida = {"cursos": [self._para_la_pagina(c) for c in hallados["cursos"]], "aviso": hallados["aviso"]}
        if not proyecto:
            with self.cond:
                self.encontrados[sesion.cuenta] = (time.time(), salida)
        return salida

    @staticmethod
    def _para_la_pagina(c: dict) -> dict:
        """Lo que la página muestra de un curso: nada de esto es clave."""
        v = c["valores"]
        prefijo = cuestionario.PREFIJO
        return {"curso": c["curso"], "proyecto": c["proyecto"], "version": c["version"],
                "nombre": v.get("NOMBRE_CURSO", ""), "sitio": v.get("WEB_URL", ""), "motor": v.get("MOTOR_URL", ""),
                "correo": v.get("CORREO_REMITENTE", ""), "cuenta_cf": v.get("CLOUDFLARE_ACCOUNT_ID", ""),
                "entran": validar.lista_correos(v.get("ACCESO_CORREOS", ""))[0],
                "textos": {k[len(prefijo):].lower(): x for k, x in v.items() if k.startswith(prefijo)}}

    def _olvidar_cursos(self, cuenta: str) -> None:
        with self.cond:
            self.encontrados.pop(cuenta, None)

    # ------------------------------------------------------------ mantener un curso

    def mantener(self, sesion: Sesion, comando: str, curso: str, proyecto: str, valores: dict | None,
                 respuestas: dict | None, textos: dict | None = None) -> dict:
        """Corre un comando de mantenimiento sobre un curso de la cuenta.

        `valores` va al .env del trabajo (solo el token de Cloudflare);
        `respuestas`, a las preguntas del comando por su clave (la lista de
        correos, la credencial y su valor nuevo); `textos`, al cuestionario.
        Las confirmaciones de desmontar nunca vienen de antemano."""
        if comando not in OPERACIONES:
            raise ErrorPedido(404, "No conozco esa operación.")
        curso = str(curso or "").strip().upper()
        proyecto = str(proyecto or "").strip().lower()
        if validar.error_codigo(curso) or validar.error_proyecto(proyecto):
            raise ErrorPedido(400, "Falta el curso o su proyecto. Vuelva a la lista de sus cursos.")
        env_valores, errores, _ = revisar_valores(
            {k: v for k, v in (valores or {}).items() if k == "CLOUDFLARE_API_TOKEN"}, None, completo=False)
        sabidas, errores_r = self._respuestas(comando, respuestas or {}, textos)
        errores.update(errores_r)
        token_en = "respuestas" if sabidas.get("credencial") == "3" else "valores"
        if comando in CON_CLOUDFLARE and token_en == "valores" and not env_valores.get("CLOUDFLARE_API_TOKEN"):
            errores.setdefault("CLOUDFLARE_API_TOKEN", "Pegue un token de Cloudflare de la cuenta del curso.")
        if errores:
            raise ErrorPedido(400, "Hay datos que corregir.", errores=errores)
        t = Trabajo(id=secrets.token_urlsafe(12), cuenta=sesion.cuenta, curso=curso,
                    env=EntornoMemoria({"CURSO": curso, "GCP_PROYECTO": proyecto}), comando=comando)
        t.enviados = _huellas(env_valores)
        with self.cond:
            self._puede_correr(sesion, t)
            self.trabajos[t.id] = t
            self._lanzar(sesion, t, env_valores, sabidas)
        return {"trabajo": t.id}

    @staticmethod
    def _respuestas(comando: str, respuestas: dict, textos: dict | None) -> tuple[dict, dict]:
        """(respuestas por clave para PreguntadorRemoto, errores por clave)."""
        sabidas, errores = {}, {}
        permitidas = {"acceso": ("ACCESO_CORREOS",),
                      "credenciales": ("credencial", "CORREO_REMITENTE", "CORREO_APP_PASSWORD", "OPENAI_API_KEY",
                                       "CLOUDFLARE_API_TOKEN")}.get(comando, ())
        for clave, valor in respuestas.items():
            if clave in (CONFIRMAR, CONFIRMAR_PROYECTO) or clave not in permitidas:
                errores[clave] = "No se esperaba este dato."
                continue
            valor = str(valor or "")
            if clave == "credencial":
                if valor not in ("1", "2", "3"):
                    errores[clave] = "Elija qué credencial cambiar."
                else:
                    sabidas[clave] = valor
                continue
            valor = NORMALIZAR[clave](valor)
            if not valor:
                continue
            error = REVISAR[clave](valor)
            if error:
                errores[clave] = error
            else:
                sabidas[clave] = valor
        if comando == "credenciales":
            que = sabidas.get("credencial")
            necesarias = {"1": ("CORREO_REMITENTE", "CORREO_APP_PASSWORD"), "2": ("OPENAI_API_KEY",),
                          "3": ("CLOUDFLARE_API_TOKEN",)}.get(que, ())
            if not que and "credencial" not in errores:
                errores["credencial"] = "Elija qué credencial cambiar."
            for clave in necesarias:
                if clave not in sabidas and clave not in errores:
                    errores[clave] = "Falta este dato."
            # Solo lo de la credencial elegida: lo demás se lee de Secret Manager.
            sabidas = {k: v for k, v in sabidas.items() if k == "credencial" or k in necesarias}
        if comando == "acceso" and "ACCESO_CORREOS" not in sabidas and "ACCESO_CORREOS" not in errores:
            errores["ACCESO_CORREOS"] = "Escriba la lista completa de quienes deben entrar."
        if comando == "cuestionario":
            _, filas = cuestionario.revisar_textos(textos if isinstance(textos, dict) else {})
            for fila in filas:
                if fila["error"]:
                    errores[cuestionario.PREFIJO + fila["clave"].upper()] = fila["error"]
                else:
                    # La pregunta del instalador valida de nuevo el mismo texto: «» es el valor por defecto.
                    sabidas[fila["clave"]] = fila["texto_recibido"]
        return sabidas, errores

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
                                   ("El token sirve, pero no se pudo leer la cuenta. La instalación le pedirá el "
                                    "Account ID.")}
            ok, mensaje, detalle = validar.probar_cloudflare(token, cuentas[0]["id"], ej)
            if ok is False and detalle["zero_trust"] is False and detalle["r2"] is not False and not detalle["faltan"]:
                # Lo único que falta es Zero Trust, y la instalación intenta activarlo
                # (principal.activar_en_cloudflare): no es un error del token. Pasa en
                # toda cuenta nueva de Cloudflare.
                ok, mensaje = None, ("El token sirve y tiene los permisos que hacen falta. Zero Trust todavía no "
                                     "está activado en esta cuenta: la instalación intentará activarlo y, si no "
                                     "puede, le dará el enlace para hacerlo en el panel.")
            return {"ok": ok, "mensaje": mensaje, "cuenta": cuentas[0],
                    "r2": detalle["r2"], "zero_trust": detalle["zero_trust"],
                    "enlace_r2": validar.enlace_r2(cuentas[0]["id"]),
                    "enlace_zero_trust": validar.enlace_zero_trust(cuentas[0]["id"])}
        raise ErrorPedido(404, "Esa comprobación no existe.")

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
        if t.de_mantencion:
            raise ErrorPedido(409, "Esta operación no se retoma: córrala de nuevo desde la página del curso.")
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
            raise ErrorPedido(409, f"Ya hay una instalación u operación de {t.curso} corriendo. Espere a que "
                                   "termine.")
        if any(x.activo and x.cuenta == sesion.cuenta and x.id != t.id for x in self.trabajos.values()):
            raise ErrorPedido(409, "Ya tiene una instalación u operación corriendo. Espere a que termine.")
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
                                name=f"{t.comando}-{t.curso}")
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
                t.comando, valores, lambda tipo, texto: self._evento(t, tipo, texto),
                consultar=lambda p: self._consultar(t, p), respuestas=respuestas, ej=t.ej,
                cuenta_google=t.cuenta, entregar=lambda nombre, contenido: self._entregar(t, nombre, contenido),
                smtp=self.smtp, imap=self.imap, esperar=self.esperar, env=t.env, version=self.op.version,
                datos=t.datos)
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
            # `estado` sale con 1 si falta algo: la revisión igual terminó si dejó sus filas.
            if codigo == 0 or (t.comando == "estado" and t.datos.get("estado")):
                t.estado = "listo"
                t.resumen = self._resumen(t)
                t.env.olvidar_claves()
            else:
                t.estado = t.motivo or "error"
                if t.de_mantencion:
                    # No se retoma: las claves no hacen falta después.
                    t.env.olvidar_claves()
                    t.resumen = self._resumen(t)
            t.pregunta = None
            t.tocado = time.time()
            if self.cursos.get(t.curso) == t.id:
                del self.cursos[t.curso]
            bien, mal = FIN.get(t.comando, FIN["instalar"])
            self._evento(t, "estado", {"listo": bien,
                                       "permiso_vencido": "Se detuvo: venció el permiso de Google.",
                                       "detenido": "Instalación detenida." if t.comando == "instalar"
                                       else "Operación detenida."}.get(t.estado, mal))
            self.cond.notify_all()
        if t.comando != "estado":
            # La configuración guardada pudo cambiar, el curso ya no existe o, tras
            # instalar, hay uno nuevo: «Sus cursos» tiene que buscar de nuevo.
            self._olvidar_cursos(t.cuenta)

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
            self._evento(t, "aviso", "Permiso renovado: la instalación continúa.")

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

    def _entregar(self, t: Trabajo, nombre: str, contenido) -> None:
        if nombre.endswith(".zip"):
            # El respaldo de desmontar: desde ahora, la confirmación espera la descarga.
            with self.cond:
                t.respaldo, t.respaldo_hecho, t.respaldo_bajado = (nombre, bytes(contenido)), True, False
            return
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
        if t.de_mantencion:
            return {"comando": t.comando, "filas": t.datos.get("estado"), "sitio": env.get("WEB_URL"),
                    "entran": validar.lista_correos(env.get("ACCESO_CORREOS"))[0],
                    "desmontado": bool(t.datos.get("desmontado")),
                    "manual": t.manual[0] if t.manual else None}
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
            if t.pregunta.get("clave") in (CONFIRMAR, CONFIRMAR_PROYECTO) and t.respaldo_hecho \
                    and not t.respaldo_bajado:
                raise ErrorPedido(409, "Descargue primero el respaldo: después de borrar es la única copia de "
                                       "los datos del curso.", respaldo=True)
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
            t.respaldo = None
            self.trabajos.pop(t.id, None)
        return {"ok": True}

    def avance(self, sesion: Sesion, trabajo_id: str, desde: int = 0) -> dict:
        t = self._trabajo(sesion, trabajo_id)
        with self.cond:
            eventos = [e for e in t.eventos if e["n"] > desde][:800]
            return {"estado": t.estado, "curso": t.curso, "eventos": eventos, "n": t.n,
                    "pregunta": t.pregunta, "resumen": t.resumen, "comando": t.comando,
                    "quedan": int(sesion.vence - time.time()), "corridas": t.corridas,
                    "respaldo": t.respaldo[0] if t.respaldo else None, "respaldo_bajado": t.respaldo_bajado,
                    "faltan": [k for k in OBLIGATORIAS if not t.env.get(k)]
                    if not t.activo and not t.de_mantencion else []}

    def manual(self, sesion: Sesion, trabajo_id: str) -> tuple[str, str]:
        t = self._trabajo(sesion, trabajo_id)
        if not t.manual:
            raise ErrorPedido(404, "El manual todavía no está.")
        return t.manual

    def respaldo(self, sesion: Sesion, trabajo_id: str) -> tuple[str, bytes]:
        """El .zip de desmontar. Bajarlo es lo que habilita la confirmación."""
        t = self._trabajo(sesion, trabajo_id)
        with self.cond:
            if not t.respaldo:
                raise ErrorPedido(404, "Este trabajo no tiene un respaldo, o ya se borró.")
            t.respaldo_bajado = True
            t.tocado = time.time()
            return t.respaldo

    def borrar_respaldo(self, sesion: Sesion, trabajo_id: str) -> dict:
        t = self._trabajo(sesion, trabajo_id)
        with self.cond:
            t.respaldo = None
        return {"ok": True}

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
                    t.respaldo = None
                    del self.trabajos[tid]
            for cuenta, (cuando, _) in list(self.encontrados.items()):
                if ahora - cuando > self.op.cache_cursos:
                    del self.encontrados[cuenta]
