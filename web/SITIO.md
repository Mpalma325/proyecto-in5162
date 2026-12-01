# Sitio del curso

Una página web a la que se entra desde cualquier equipo o teléfono: Inicio (en qué va la semana, lo que requiere atención y el gasto en la API), Tests semanales, Tareas, Resultados (la reportería) y Configuración. Los botones corren los mismos scripts de `modulos/` que la línea de comandos; lo que cambia es dónde corren.

## Piezas

- **La página** (`public/`): HTML y JavaScript sin framework. La reportería corre `modulos/datos/agregaciones.py` en el navegador con Pyodide, así que calcula exactamente lo mismo que `modulos/datos/reportes.py`.
- **El Worker** (`src/index.ts`): la API. Guarda los trabajos y la reportería en D1, y los archivos de cada semestre en R2.
- **El motor** (`../motor/`): un servicio en Google Cloud Run que ejecuta los trabajos. Ver `motor/MOTOR.md`.

Cuando alguien aprieta "Evaluar", el Worker anota el trabajo y le avisa al motor. El motor baja el semestre desde R2 a una carpeta desechable, corre `python -m modulos.tests.evaluar`, va mandando la salida (que la página muestra en vivo) y al terminar sube los archivos que cambiaron y recalcula la reportería. Cerrar la pestaña no detiene nada.

## Dónde queda cada cosa

| Qué | Dónde |
|---|---|
| CSV, prompts y entregas de cada semestre | R2, con las mismas rutas que en disco: `semestres/2026-2/alumnos.csv` |
| La tabla de la reportería | D1, tabla `panel` |
| Los trabajos pedidos y su salida | D1, tabla `trabajos` |
| Modelo, temperatura, escala de notas de Tareas, grupos, nombre del remitente | D1, tabla `parametros`. El motor se los pasa a cada script como variables de entorno |
| La escala de notas de Tests | R2, `escala_notas.json` del semestre. Sin el archivo, 4,0 a 7,0 con un decimal |
| Quién cambió cada archivo, y la versión anterior | D1, tabla `ediciones`; las versiones en R2, bajo `historial/` |
| Clave de OpenAI, correo y su contraseña | Solo en el motor (Secret Manager). Nunca pasan por el sitio |

## Lo que protege al curso

- **Nadie entra sin Cloudflare Access.** El Worker verifica la firma del token que agrega Access (`src/acceso.ts`) contra las claves del equipo y la aplicación (`ACCESO_EQUIPO`, `ACCESO_AUD`). Si Access no está configurado, o esos dos datos faltan, no entrega datos: la página queda vacía, no abierta. `ACCESO=abierto` existe solo para desarrollo local.
- **Todo trabajo es de prueba salvo pedido explícito.** El Worker guarda `prueba: true` a menos que llegue `false` como booleano, y el motor agrega `--dry-run` en ese caso. Todo lo que manda correos reales pide confirmación antes de salir.
- **Los comandos los arma el motor.** La página elige un flujo de una lista cerrada (`FLUJOS`, igual en el Worker y en `motor/trabajo.py`) y el motor valida semana, tarea y nombres de archivo.
- **Desde la página solo se escriben los archivos que se editan a mano**: las listas de alumnos, las preguntas, los prompts, las entregas y la asignación de preguntas de tareas (`EDITABLES` en el Worker). Una entrega ya subida no se reemplaza. Los demás archivos solo los escriben los trabajos.
- **Toda escritura desde la página tiene que venir de la página.** El Worker rechaza cualquier pedido que no sea de lectura si su `Origin` no es el sitio: así una página ajena, abierta por alguien con sesión, no puede pedir un trabajo a su nombre. La cookie de Access va además con `SameSite=Lax`.
- **Nada se pisa sin saberlo.** Cada escritura lleva la versión que se leyó (`If-Match`); si en la nube cambió mientras tanto, el Worker responde 409 en vez de reemplazarla. Vale para el motor, la página y `subir`.
- **Historial.** Antes de reemplazar un archivo, el Worker guarda la versión anterior en R2 (`historial/`) y anota quién la cambió en la tabla `ediciones`. Se ve en Configuración › Semestre › Historial.
- **Dos tokens con lo mínimo.** `TOKEN_MOTOR` lo usa el motor para leer y escribir archivos y trabajos; no sirve para ver la reportería ni para pedir trabajos. `TOKEN_WEB` lo usa el Worker para avisarle al motor.

## Lo que se muestra: MODULOS

El parámetro `MODULOS` (tabla `parametros`) guarda las partes del sitio que usa el curso, separadas por coma. Sin el parámetro, o vacío, se ve todo, como en IN5162. El instalador lo llena con los usos del cuestionario, y se cambia en Configuración › General › Módulos activos. Ocultar nunca borra datos ni archivos y no cambia lo que hacen los trabajos: solo deja de mostrar.

| Módulo | Si está apagado, no se ve |
|---|---|
| `tests` | Tests en el menú; el grupo Tests de Configuración (Preguntas, Corrección y Notas y correo); en Inicio, la instancia en curso, sus avisos y el buscador de alumnos |
| `tareas` | Tareas en el menú; el grupo Tareas de Configuración, con la escala de Tareas |
| `seguimiento` | El avance de Resultados › Curso; el paso Resumen de Tests |
| `analisis` | Originalidad y Correlaciones, plegadas al final de Resultados › Curso (sin `seguimiento`, Curso muestra solo esas dos, abiertas) |
| `experimento` | Resultados › Grupos, el filtro por grupo y la sección de grupos de Configuración › General |
| `criterio` | Configuración › IA › Probar criterio |
| `rubricas` | Configuración › Tests › Rúbricas y Criterios |

`criterio` y `rubricas` no se prenden a mano: van con la corrección del semestre (`correccion` en `configuracion.json`). Con pauta se ve Probar criterio y no Rúbricas; con rúbrica, al revés, diga lo que diga `MODULOS` (`conCorreccion` en `public/modulos.js`). Módulos activos no tiene casilla para ellos y, al guardar, los deja en la lista como estaban.

Los cinco últimos trabajan sobre Tests: sin `tests` no se ven aunque estén en la lista. Alumnos e Historial están en el grupo Semestre de Configuración y se ven siempre (Alumnos la usan también las tareas). Resultados › Alumnos, con los ajustes de nota, y Descargar datos no dependen de ningún módulo: ahí se ve y se ajusta cada nota. Resultados va por nivel (Alumnos, Grupos y Curso); lo que falta atender está en Tests: las respuestas sin nota en Evaluar respuestas, las correcciones por aprobar en Revisar y las dudas en Responder dudas. Las direcciones de antes (`#Pendientes`, `#Dudas`, `#Originalidad`, `#Correlaciones`, `#Ajustes`) llevan a su lugar nuevo (`irAOtraPagina` y `SECCIONES_DE_ANTES` en `public/app.js`). Una dirección directa a algo apagado (`/tareas`, `/resultados#Grupos`) muestra un aviso con el enlace a Parámetros. En Parámetros, la tutoría automática y el reparto en grupos siguen a la vista mientras estén encendidos, aunque su módulo esté apagado, para que se puedan apagar.

La lógica está en `public/modulos.js`, sin pantalla; `scripts/probar-modulos.mjs` la prueba junto con la validación del Worker.

El manual de usuario sigue la misma regla. Sus secciones están en `docs/manual/`, cada una con los módulos a los que pertenece, y `python -m modulos.manual --sitio` las convierte en `public/manual.js`. La página `/ayuda` (enlace «Ayuda» de la barra) muestra las secciones de los módulos a la vista y, con una casilla, también las apagadas. Después de editar `docs/manual/` hay que regenerar `manual.js`: `pruebas/manual.py` falla si quedó atrasado.

## Revisar antes de enviar, instancia por instancia

Cada instancia de Tests tiene el interruptor «Revisar las correcciones antes
de enviarlas». Está en Configuración › Tests › Preguntas, donde se guarda con
el resto de la instancia, y en Tests › Evaluar y Tests › Revisar, donde se
guarda al apretarlo. Encendido, las correcciones esperan en Tests › Revisar;
apagado, el feedback sale apenas la corrección queda lista. Va en la columna
`Revision` de `preguntas.csv` (`revisar` o `auto`). Una fila sin valor toma la
clave `revision` de `configuracion.json`, y sin ese archivo es automático,
como 2026-2. `modoInstancia` (`configuracion.js`) es la gemela de
`configuracion.modo_de`.

Los trabajos leen el modo al correr: cambiarlo después de confirmar vale para
lo que se corrija desde ese momento. Pasar a automático pregunta antes y dice
cuántas correcciones esperan; esas no salen solas y se aprueban en Revisar,
que tiene «Aprobar todas». Una instancia nueva parte con el modo de la última
creada, y la primera del semestre parte revisando.

## Respuestas fuera de la evaluación

Debajo del formulario de Tests › Evaluar, `public/fuera.js` muestra, para la
instancia elegida, lo que llegó y no entró en la evaluación: las respuestas sin
alumno y las leídas en Gmail que no responden al hilo de la pregunta de su
alumno (remitente, asunto, fecha y el texto). Las leídas que sí responden a ese
hilo se evalúan solas y no aparecen. Lo lee de
`tests_semanales/cache/fuera_<id>.json`, que dejan evaluar, la simulación y
«Revisar el buzón» (el trabajo `tests.chequeo`, que no manda nada). Cada una se
asigna a un alumno o se marca «No es de un alumno»; «Guardar lo asignado»
escribe `tests_semanales/data/correos_asignados.csv` con su etag, releído justo
antes para no pisar lo que otro asignó. Lo asignado entra en la evaluación
siguiente.

Asignar la respuesta de una dirección que no es de ningún alumno agrega, en el
mismo guardado, una fila `semestre` sin Message-ID: esa dirección cuenta como
del alumno en todas las instancias. La fila lo avisa antes de guardar, y el
panel lista esas direcciones con «Deshacer», que borra la fila.
`scripts/probar-fuera.mjs` prueba el panel, y `pruebas/respuestas_fuera.py` el
recorrido completo con un buzón falso.

## Respuestas tardías

Debajo, `public/tardias.js` lista lo que llegó después del Cierre de la
instancia (solo en el formato nuevo): alumno, hora de llegada y cuánto tarde.
Lo lee de `tests_semanales/cache/tardias_<id>.json`, que dejan evaluar,
«Revisar el buzón» y el trabajo `tests.tardias`; el cron lo pide una vez al
día, a la hora de TUTORIA_HORA, si el curso usa Tests y preguntas.csv tiene la
columna Cierre (`revisarTardias()` en `src/index.ts`). Se marcan filas y se
elige: «Corregir ahora» pide un `tests.evaluar` real con `tardias: true` y
`solo`; «Programar» pide el mismo trabajo con `a_las`, y la fila queda
«programada» con «Cancelar»; «No corregir» escribe
`tests_semanales/data/tardias.csv` (en `EDITABLES`) con su etag, y la fila
ofrece «Deshacer». Un cambio de cierre (`reprogramarCierre` en
`public/preguntas.js`) no cancela estas correcciones. `scripts/probar-tardias.mjs`
prueba el panel, y `pruebas/tardias.py` el recorrido completo.

## Avisos sobre los alumnos en Inicio

«Requiere atención» parte con lo que sale de los correos de los alumnos
(`public/avisos.js`, que `inicio.js` llama en `avisosAlumnos`):

- Un correo que rebota: «El correo de Ana Pérez (ana@x.cl) rebota: corrígelo
  en Alumnos». Lo leen de `tests_semanales/cache/rebotes.json` y
  `tareas/cache/rebotes.json`, que deja `modulos/rebotes.py` cuando corren
  «Revisar el buzón», la respuesta a dudas de Tests y la recolección de
  Tareas. Se filtra con alumnos.csv al dibujar (`rebotesVigentes`): al
  corregir la dirección, el aviso se va.
- «Ojo:» con un correo repetido en alumnos.csv, y con un alumno que en la
  última tarea revisada (el `tareas/cache/chequeo_T<n>.json` más nuevo) quedó
  con dos correos. El chequeo de Tareas muestra los mismos textos.

Ninguno bloquea nada. En Configuración › Alumnos, la columna Grupo de quien
ya recibió un test (Enviado en notas.csv) queda bloqueada, con el motivo a la
vista, y guardar un cambio de grupo así se rechaza (`gruposCambiados` en
`comun.js`; su gemela, `datos.alumnos.grupos_cambiados`, la usa también
`modulos.web.subir`). En Configuración › Preguntas, un enunciado que ya está
en otra instancia lleva la etiqueta «pregunta repetida» y el aviso «La
pregunta N ya está en Control 5». `scripts/probar-avisos.mjs` compara las
gemelas con el Python (`pruebas/avisos.py`).

Los grupos del semestre son `grupos` de `configuracion.json` (`grupos.js`,
gemela de `modulos/semestre/configuracion.py`). Se editan en General ›
Grupos, en la sección del semestre elegido: cuántos y sus nombres; se quitan
al final y nunca uno con alumnos o con su versión de alguna pregunta
(`problemasCambioGrupos`). Un semestre sin la clave sigue con control y
tratamiento y no se convierte desde la página. Al crear un semestre, el
Worker le pone dos grupos con nombre a lo que copia de la plantilla
(`src/grupos.ts`, gemela de `con_grupos_al_crear`). `scripts/probar-grupos.mjs`
compara el editor de preguntas, esas reglas y la conversión con el Python
(`pruebas/grupos.py`).

## Las dudas de los alumnos

Tests › Responder dudas lista, debajo del botón, lo que los alumnos
preguntaron al contestar su corrección, de Tests y de Tareas, y lo que les
respondió la tutoría (`public/vista-dudas.js`; en un curso sin Tests va en
Tareas › Responder dudas): alumno, instancia o tarea, fecha, la duda, la
respuesta de la IA (en un `vistaCorreo`, como la corrección) y el estado,
«respondida por la IA» o «espera a una persona» con el motivo. Va de lo más
reciente a lo más antiguo, con botones por estado. `#tutoria/espera` abre las
que esperan y `#tutoria/<correo>` las de un alumno. La ficha del alumno, en
Resultados › Alumnos, muestra dentro de cada instancia sus dudas sobre esa
corrección, y arriba cuántas tiene, con el enlace a las suyas.

Todo sale de `log_envios.csv`, el mismo de los ajustes de nota (`public/dudas.js`):
cada `repregunta` con su `tutoria` de la misma Ronda es una respondida, y cada
`espera` sin una `repregunta` posterior con su Message-ID, una que espera. El
evento `espera` lo deja la tutoría cuando no responde (`modulos/datos/DATOS.md`).
Nadie marca una duda como atendida: se responde desde el correo del curso.

Inicio baja el log después de dibujar el resto: «La IA respondió N dudas desde
ayer» (las últimas 24 horas) con el enlace a la lista y, en «Requiere atención»,
«N dudas de los últimos 7 días esperan a una persona». Más atrás no se avisa,
porque sin la marca de atendida el aviso quedaría para siempre; siguen en
la lista. `scripts/probar-dudas.mjs` prueba `dudas.js`, y `pruebas/dudas.py` el
recorrido completo.

## El horario de los Tests

Se fija en Configuración › Tests › Notas y correo: día y hora de
envío y de cierre, por ejemplo viernes a las 12:00 y lunes a las 10:15, o «Sin
horario por defecto». Va en la clave `horario` de `configuracion.json`; sin la
clave, o con `null` (la plantilla), cada instancia nueva parte con Envío y
Cierre vacíos. Solo lo lee la página (`public/horario.js`).

Una instancia nueva parte con el envío del horario de la semana siguiente a la
de la anterior, y el primer cierre después de ese envío. La semana de la
anterior es la de su envío del horario más cercano: si se movió del viernes al
jueves, la siguiente sigue en su viernes normal. Si esa fecha ya cerró, toma la
primera que todavía no cierra; sin anterior con envío, el próximo envío desde
ahora. Las cuentas van en hora de pared de Santiago, así que el cambio de hora
de septiembre y abril no corre las 12:00. Cambiar las fechas de una instancia
vale solo para ella, y un borrador no programa nada hasta confirmarlo. En
Configuración › Preguntas, «Llenar fechas con el horario» completa lo que les
falta a los borradores con la misma regla, sin tocar las fechas que ya están.

## La escala de notas de Tests

Se cambia en Configuración › Tests › Notas y correo, y solo en un semestre con
`configuracion.json`; en los otros la página dice que usa la configuración de
antes. «Ver qué cambia» pide `datos.escala` en modo prueba y muestra cuántas
notas cambian, la media antes y después y las que quedan fijas. «Guardar y
recalcular» se habilita después de simular esa misma escala. Si alguna nota
que cambia ya le llegó al alumno con número, la confirmación pide escribir el
id del semestre. El trabajo no manda correos.

La salida de `datos.escala` termina con una línea `@@escala {…}` que la página
lee para la confirmación; `sinProgreso` (comun.js) la oculta, igual que las de
`@@progreso`.

## Las opciones del semestre en configuracion.json

Cinco claves opcionales; sin ellas todo funciona como antes de existir:

| Clave | Por defecto | Rango | Dónde se cambia |
|---|---|---|---|
| `preguntas_por_test` | 3 | 1 a 9 | Tests › Notas y correo |
| `limite_respuestas_tutoria` | 4 | 1 a 20 | IA › Modelo y tutoría, junto a la tutoría |
| `tareas_atraso_tolerado` | 5 (minutos) | 0 a 60 | Tareas › Escala y tolerancias |
| `tareas_minimo_caracteres` | 8000 | 0 a 100000 | Tareas › Escala y tolerancias |
| `correo_partes` | todas, con su rótulo | `{parte: {mostrar, rotulo}}` | Tests › Notas y correo |

`modulos/semestre/configuracion.py` las lee (`OPCIONES`, `opciones_de`,
`correo_partes`) y `public/configuracion.js` es su gemela (`opcionesDe`,
`conOpcion`, `partesParaGuardar`): un valor que no se entiende rige con el de
defecto y se avisa con el mismo texto en los dos lados. El Worker rechaza al
guardar un `configuracion.json` con una de estas claves mal escrita o fuera de rango
(`src/configuracion.ts`, `problemasOpciones`). La página no escribe una clave
igual a su valor por defecto, y las secciones que escriben el archivo en una
misma pestaña comparten el objeto leído (`confDelSemestre` en `datos.js`) para
no pisarse.

`preguntas_por_test` no baja de la pregunta más alta que ya usa alguna
instancia (`maxPreguntasUsadas`). `correo_partes` vale solo para las
correcciones en JSON; las de 2026-2, en HTML, salen como siempre. La vista
previa arma el bloque con `armarHtml` y una corrección inventada
(`correccionDeEjemplo` en `public/correccion.js`). `scripts/probar-opciones.mjs`
compara cada gemela con Python, y `pruebas/configurabilidad.py` prueba que sin
la clave todo queda como antes y que con otro valor cambia.

Resultados, el ajuste de notas, Tests › Revisar y Probar criterio leen
`escala_notas.json`: los ejes, los tramos de los histogramas y la validación de
una nota salen de la escala. `public/escala.js` y `public/correccion.js` son
las gemelas de `modulos/escala.py` y `modulos/tests/correccion.py`; calculan
con enteros (BigInt) para dar el mismo redondeo que Python.

## Las rúbricas de Tests

Configuración › Tests › Rúbricas muestra, por instancia, el estado de la
rúbrica de cada pregunta (sin rúbrica, propuesta, aprobada o editada) y si
cambió la pregunta, la pauta o los criterios desde que se generó. Lee y escribe
`tests_semanales/rubricas/<instancia>.json`, el mismo archivo de
`modulos/tests/rubrica.py`; `public/rubrica.js` es su gemela (claves, huellas y
validación) y `scripts/probar-rubricas.mjs` las compara. Generar y Probar piden
`tests.rubrica` y `tests.probar_rubrica`; la tabla de la prueba sale del último
`probar_rubrica_<instancia>_*.csv`. Los criterios son los del semestre o, sin
ellos, la copia que `npm run preparar` deja en `public/py/criterios.json`.

Configuración › Tests › Criterios (`public/criterios-rubrica.js`) edita
`tests_semanales/criterios.json` del semestre; sin ese archivo muestra los de
la plataforma, y el primer Guardar los deja como propios. Guarda con el etag
leído (`if-match`, o `if-none-match: *` si no existía) y con detalle para el
Historial. `validarCriterios`, `idNuevo`, `textoCambiosCriterios` y
`rubricasQueCambian` están en `public/rubrica.js`, gemelas de
`validar_criterios` y `huella_criterios`. «Ver qué cambia» pide la lista de
archivos de nuevo, lee cada `rubricas/<instancia>.json` y compara la huella de
los criterios de antes y de después: cuáles quedan desactualizadas y cuáles
vuelven a quedar al día. El nombre y `en_nota` no entran en la huella;
`en_nota` no se edita en pantalla y se guarda como estaba.

Guardar desde el editor deja la rúbrica «editada», que cuenta como aprobada.
«Escribir a mano» abre el editor en blanco, con los criterios de ahora, y
queda editada al guardarla. Aprobar o editar una desactualizada toma la
pregunta y la pauta de ahora; si cambiaron los criterios, hay que generarla de
nuevo. Nada se regenera solo. «Generar de nuevo» en una pregunta con versiones
distintas por grupo manda `grupo` (el prefijo de la clave: `G3`, o `Control`
y `Tratamiento` en un semestre de antes) y genera solo esa.

Configuración › Tests › Corrección guarda `correccion` (`pauta` o `rubrica`)
en `configuracion.json`; sin la clave es `pauta`. Si el semestre no tiene el
archivo, lo crea con `revision: auto` y `correo_muestra: nota`, que es lo que
regía sin él. Con rúbrica no hay respaldo con la pauta: una instancia a la que
le falta alguna rúbrica aprobada y al día no se corrige, `tests.evaluar` queda
fallido sin leer el buzón, e Inicio dice qué falta con el enlace a Rúbricas.

## En el PC, para desarrollar

Se necesita `web/.dev.vars` (no se sube a git):

```
ACCESO=abierto
TOKEN_MOTOR=<un valor cualquiera>
TOKEN_WEB=<otro valor>
```

```bash
# en web/
npm install
npm run db:local        # crea las tablas en la base local (aplica migrations/)
npm run dev             # el sitio, en http://127.0.0.1:8787

# en la raíz, con los mismos tokens: el motor local
TOKEN_MOTOR=... TOKEN_WEB=... python -m motor.servidor

# copiar los semestres del disco al R2 local (WEB_TOKEN = TOKEN_MOTOR)
python -m modulos.web.subir --archivos
```

Todo queda en `web/.wrangler/`, en el PC. El motor local trabaja sobre copias y no toca `semestres/`.

## Publicarlo

Así se publicó IN5162, a mano. Un curso nuevo usa `python3 instalar.py` desde Google Cloud Shell, que hace todo esto (ver `docs/instalador.md`).

Son pasos que se hacen una vez. Todos quedan dentro de los planes gratuitos de Cloudflare y de Google Cloud con el uso del curso, pero Google pide una tarjeta: conviene crear una alerta de presupuesto de 1 dólar.

1. **Cloudflare.** En `web/`:
   ```bash
   npx wrangler login
   npx wrangler d1 create in5162                  # copiar el id a wrangler.toml
   npx wrangler d1 migrations apply DB --remote  # las tablas: migrations/
   npx wrangler r2 bucket create in5162-semestres
   ```
2. **El motor.** Con `gcloud` instalado y la sesión iniciada:
   ```powershell
   .\motor\desplegar.ps1 -Proyecto <id-del-proyecto> -WebUrl https://in5162.<subdominio>.workers.dev
   ```
   Al final imprime la dirección del motor y cómo leer los dos tokens.
3. **Conectar el sitio con el motor.** Poner la dirección en `MOTOR_URL` de `wrangler.toml` y cargar los tokens:
   ```bash
   npx wrangler secret put TOKEN_MOTOR
   npx wrangler secret put TOKEN_WEB
   npm run deploy
   ```
4. **Cloudflare Access.** Activar Zero Trust en one.dash.cloudflare.com (plan Free) y crear un token de API con los permisos *Access: Apps and Policies → Edit* y *Access: Organizations, Identity Providers, and Groups → Edit*. Pegarlo en el `.env` como `CLOUDFLARE_API_TOKEN` y, en `web/`:
   ```bash
   node scripts/acceso.mjs profe@uchile.cl ayudante@uchile.cl
   npm run deploy
   ```
   El script crea la aplicación con esa lista de correos (se entra con un código que llega al correo), deja una excepción para `/api/motor` y `/api/subir` (el motor no puede iniciar sesión en Access, y esas rutas ya exigen `TOKEN_MOTOR`) y anota en `wrangler.toml` los datos con que el Worker verifica la firma. Para cambiar la lista, se corre de nuevo con la lista completa. El script no está probado contra una cuenta real.
5. **Subir los semestres.** `python -m modulos.web.subir --archivos` con `WEB_URL` apuntando al sitio publicado. Esto sube a Cloudflare los datos de los alumnos: nombres, correos y respuestas. Desde ahí **la nube es la fuente**: `subir` solo agrega lo que allá no existe, y no reemplaza nada distinto salvo con `--forzar` (la versión reemplazada queda en el historial).

## Cambios a la base

Cada cambio es un archivo nuevo en `migrations/` (`0002_algo.sql`); los que ya están no se editan. `npx wrangler d1 migrations apply DB --remote` aplica los que falten y anota cuáles corrió en la tabla `d1_migrations`. `0001_inicial.sql` es lo que antes era `schema.sql`. La base de IN5162 se creó antes de las migraciones: el comando para marcarla como ya migrada está en `docs/instalador.md`.

## Respaldo

Con el sitio en uso, lo nuevo queda en la nube y `semestres/` en el PC se queda atrás.

```bash
python -m modulos.web.bajar 2026-2 --comparar   # qué difiere entre la nube y el PC
python -m modulos.web.bajar 2026-2              # copia completa en respaldos/web/<fecha>/
```

Nunca escribe en `semestres/`. Si se quiere poner al día la copia local, se copia a mano desde el respaldo.

## Costos

Con el uso del curso todo queda dentro de los planes gratuitos: Cloudflare (Workers, D1, R2 hasta 10 GB, Access hasta 50 personas) y Google Cloud (Cloud Run, Cloud Tasks, 6 versiones de secretos, 0,5 GB de imágenes). Para no pasarse, `desplegar.ps1` solo crea una versión nueva de un secreto si la clave cambió, y Artifact Registry guarda solo las 2 últimas imágenes del motor. El proyecto de Google tiene una alerta de presupuesto de 1.000 CLP. Lo único que se paga es OpenAI, como siempre.

## Pruebas

`python pruebas/web.py` comprueba que el puente de la reportería calcule lo mismo que `reportes.py`, que el editor de CSV guarde los archivos sin alterarlos, que solo entre quien trae un token de Access bien firmado y que el Worker, el motor y la página tengan las mismas listas de flujos y parámetros. `python pruebas/motor.py` corre el ciclo de un trabajo sin red. `python pruebas/correccion.py` compara `correccion.js` y `escala.js` con sus gemelas de Python sobre los mismos casos, con `scripts/probar-correccion.mjs`.
