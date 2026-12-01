"""
Verifica que todo esté listo para evaluar una semana, sin enviar nada.

Correr esto antes de `evaluar_respuestas` da el panorama completo: si las
credenciales sirven, cuántas respuestas hay esperando, a quiénes ya se les
puso nota y cuánto va a costar la corrida.

    python -m modulos.tests.chequeo 4

No manda nada ni toca ningún correo: no marca ni desmarca. Lo único que
escribe son tres listas: lo que quedó fuera de la evaluación (respuestas sin
alumno o leídas que no responden al hilo de su pregunta), que la página muestra
en Tests › Evaluar respuestas para asignarlas (buzon.py); lo que llegó después
del cierre, para decidir cuándo se corrige (tardias.py), y los correos de
alumnos que rebotaron, para el aviso de Inicio (modulos/rebotes.py).
"""

import sys

from modulos import datos
from modulos import rebotes as _rebotes

from . import config
from . import corregir_rubrica as _corregir_rubrica
from modulos.mail import buscar_respuestas_semana
from . import asignados as _asignados
from . import buzon as _buzon
from . import tardias as _tardias
from modulos.semestre import configuracion as _configuracion
from .preguntas import cargar_semana
from .respuestas import criterio as _criterio_respuestas


def _anunciar_semestre() -> str:
    """Deja en pantalla sobre qué semestre se está trabajando.

    El semestre activo se toma de un archivo, no del comando, así que sin
    esto no hay forma de notar que se está operando el equivocado.
    """
    from modulos import semestre as _sem
    sid = _sem.activo_o_error()
    print(f"[CHEQUEO] semestre {sid}")
    return sid


def main(semana: int) -> int:
    print(f"=== Chequeo previo — semana {semana} ===\n")
    _anunciar_semestre()
    problemas = []

    # 1. credenciales y modelo
    try:
        creds = config.cargar_correo_config()
        print(f"  cuenta de correo   {creds['remitente']}")
        print(f"  modelo             {config.MODELO}")
    except Exception as e:
        print(f"  ✗ credenciales: {e}")
        return 1

    try:
        config.cargar_api_key()
        print("  API key de OpenAI  presente")
    except Exception as e:
        problemas.append(f"falta la API key: {e}")

    # 2. la semana existe y tiene preguntas
    try:
        info = cargar_semana(semana)
        print(f"  tema               {info.tema}")
        print(f"  preguntas          control={len(info.control.preguntas)} "
              f"tratamiento={len(info.tratamiento.preguntas)}")
        if not info.control.pautas or not any(info.control.pautas):
            problemas.append(f"la semana {semana} no tiene pautas de corrección")
    except Exception as e:
        print(f"  ✗ preguntas: {e}")
        return 1
    # El modo de esta instancia (columna Revision; vacía, configuracion.json).
    automatico = _configuracion.modo_de(info.revision) == _configuracion.AUTO
    print(f"  al corregir        {'el feedback sale solo' if automatico else 'esperan revisión en Tests › Revisar'}")
    # Con qué se corrige (configuracion.json `correccion`); con rúbrica, solo si están todas aprobadas.
    plan = _corregir_rubrica.preparar(semana, prueba=True)
    print(f"  se corrige con     {'la rúbrica' if plan.metodo == _configuracion.RUBRICA else 'la pauta'}")
    if plan.bloqueada:
        for aviso in plan.avisos:
            print(f"  {aviso}")
        problemas.append("falta aprobar rúbricas: la instancia no se corrige")

    # 3. el curso
    con_correo = [a for a in datos.alumnos.leer() if a.get("Correo", "").strip()]
    # Quien ya está corregido (con nota, por revisar o descartado) no se vuelve
    # a corregir: si escribe otra vez recibe el correo de duplicado.
    estados = {e["Correo"].strip().lower(): e for e in datos.notas.leer(flujo=datos.TESTS, item=semana)}

    def clase(correo: str) -> str:
        e = estados.get(correo) or {}
        if (e.get("Nota") or "").strip():
            return "con nota"
        if (e.get("Descartada") or "").strip():
            return "descartada"
        if (e.get("Corregido") or "").strip():
            return "por revisar"
        return ""

    clases = [clase(f["Correo"].strip().lower()) for f in con_correo]
    print(f"  alumnos             {len(con_correo)}")
    print(f"  ya tienen nota      {clases.count('con nota')}")
    if clases.count("por revisar") or clases.count("descartada"):
        print(f"  por revisar         {clases.count('por revisar')}")
        print(f"  descartadas         {clases.count('descartada')}")

    # 4. el buzón (solo lectura)
    print("\n  revisando el buzón...")
    try:
        correos = buscar_respuestas_semana(semana, **_criterio_respuestas(info))
    except Exception as e:
        print(f"  ✗ no pude leer el buzón: {e}")
        return 1

    # Lo mismo que hace evaluar con cada correo, sin mandar nada: lo ya
    # procesado y las dudas sobre el feedback no cuentan, el alumno sale de lo
    # asignado a mano en la página, del hilo o del remitente, y lo que llegó
    # después del cierre queda aparte (tardias.py).
    asignados = _asignados.leer(semana)
    alias = _asignados.alias()
    envios = _buzon.envios(semana)
    registradas = _buzon.respuestas_registradas()
    leidas = _buzon.leidas(info, con_correo, asignados, alias)
    fuera = list(leidas.fuera)
    plazo = _tardias.Plazo(info)
    de_alumnos, ya_procesados, repreguntas, descartados = [], 0, 0, 0
    for c in _buzon.juntar(correos, leidas.incluidas):
        if _buzon.sin_angulos(c.get("message_id")) in registradas:
            ya_procesados += 1
        elif _buzon.es_repregunta(c):
            repreguntas += 1
        elif asignados.get(_buzon.sin_angulos(c.get("message_id"))) == _asignados.NINGUNO:
            descartados += 1
        elif alumno := _buzon.identificar_alumno(c, semana, con_correo, asignados, alias, envios):
            if not plazo.es_tardia(c, alumno, clase(alumno["Correo"].strip().lower()) != ""):
                de_alumnos.append((c, alumno))
        else:
            fuera.append(_buzon.fila_fuera(c))
    por_clase: dict[str, list] = {"con nota": [], "por revisar": [], "descartada": [], "": []}
    for c, alumno in de_alumnos:
        por_clase[clase(alumno["Correo"].strip().lower())].append(c)
    a_evaluar = por_clase[""]

    print(f"  sin leer {f'del módulo {semana}' if info.legado else f'de {info.nombre}'}: {len(correos)}")
    if leidas.del_hilo:
        print(f"  leídas en Gmail que responden al hilo de su pregunta: {len(leidas.del_hilo)}")
    if leidas.asignadas:
        print(f"  leídas en Gmail, asignadas a mano: {len(leidas.asignadas)}")
    print(f"     de alumnos del curso   {len(de_alumnos)}")
    print(f"     ya tienen nota         {len(por_clase['con nota'])}  (se les avisa, no se re-evalúan)")
    print(f"     por revisar            {len(por_clase['por revisar'])}  (ídem: ya están corregidos)")
    print(f"     descartadas            {len(por_clase['descartada'])}  (ídem)")
    print(f"     SE VAN A EVALUAR       {len(a_evaluar)}")
    if ya_procesados:
        print(f"     ya procesadas antes    {ya_procesados}  (solo se marcan leídas)")
    if repreguntas:
        print(f"     dudas sobre el feedback {repreguntas}  (las atiende Responder dudas)")
    if descartados:
        print(f"     no son de un alumno    {descartados}  (marcadas así en la página)")
    if plazo.lista:
        print(f"     después del cierre     {len(plazo.lista)}  (no se evalúan: Respuestas tardías)")
    _buzon.avisar(fuera, leidas.error)
    _buzon.guardar_fuera(semana, fuera, leidas.error)
    _tardias.avisar(plazo.lista, _tardias.no_corregir(semana))
    _tardias.guardar(info, plazo.lista, leidas.error)
    # Los rebotes no son respuestas: quedan para el aviso de Inicio (modulos/rebotes.py).
    _rebotes.revisar("tests")

    vacias = [c for c in a_evaluar if not c.get("texto", "").strip()]
    if vacias:
        problemas.append(f"{len(vacias)} respuesta(s) quedaron vacías al limpiarlas; "
                         f"se van a saltar")

    # 5. veredicto
    print()
    if problemas:
        print("  Revisar antes de correr:")
        for p in problemas:
            print(f"    - {p}")
    if not a_evaluar:
        print("  Nada que evaluar: o no llegaron respuestas nuevas, o ya están todas corregidas.")
    elif plan.bloqueada:
        print(f"  {len(a_evaluar)} respuesta(s) esperan, pero no se corrigen hasta aprobar las rúbricas "
              "en Configuración › Tests › Rúbricas.")
    else:
        duplicados = len(de_alumnos) - len(a_evaluar)
        print(f"  Listo para evaluar {len(a_evaluar)} respuesta(s).")
        if automatico:
            print(f"  Eso manda {len(a_evaluar)} correo(s) de feedback y "
                  f"{duplicados} aviso(s) de 'ya respondiste'.")
        else:
            print(f"  Las correcciones quedan para revisar (no sale feedback todavía); "
                  f"salen {duplicados} aviso(s) de 'ya respondiste'.")
        print(f"\n  Para correrlo:  python -m modulos.tests.evaluar {semana}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2 or not sys.argv[1].isdigit():
        print("Uso: python -m modulos.tests.chequeo <semana>")
        sys.exit(1)
    sys.exit(main(int(sys.argv[1])))
