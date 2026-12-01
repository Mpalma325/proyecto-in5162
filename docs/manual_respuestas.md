# Respuestas al borrador del manual de usuario

Borrador revisado: «Manual de Usuario», versión 1.0 del 08/11/2026. Código revisado: rama `master`, commit `449b555` (29/11/2026). Las rutas son relativas a la raíz del repositorio y las líneas son las de ese commit. «No lo verifiqué» marca lo que saqué de leer el código sin probarlo en el sitio. Las marcas «PONER FIGURA» quedan fuera.

Mientras escribía entraron seis commits más (hasta `54376a4`), que este documento no cubre: un horario por defecto de los Tests en Configuración › Semestre › Notas y correo, que propone el Envío y el Cierre de cada instancia nueva y agrega «Llenar fechas con el horario» en Preguntas (`web/SITIO.md`, sección «El horario de los Tests»), y rúbricas generadas desde criterios, con su prueba sobre respuestas ya corregidas. Con esos commits se corren las líneas de varios archivos citados (`web/public/datos.js`, `web/public/preguntas.js`, `web/SITIO.md`, `modulos/tests/TESTS.md`); para ubicar lo citado, usar `git show 449b555:<ruta>`.

Nota del 01/12/2026: desde entonces cambiaron tres cosas que este documento responde de otra forma. La instalación se hace con el enlace de instalación, una página que no pide terminal ni Cloud Shell (`docs/guia_instalacion/03_instalar.md`; la terminal quedó en la página 7). Cada semestre puede usar hasta 9 preguntas por instancia (`preguntas_por_test` en Configuración › Semestre › Notas y correo). Y el tope de la tutoría se llama «Límite de respuestas por conversación» y se cambia por semestre. Las referencias de línea a la guía de instalación son las de `449b555` y ya no coinciden. Desde `280fe6d` el mantenimiento también se hace en el enlace, sin terminal: quien instaló vuelve a abrirlo, entra con la misma cuenta de Google y en «Sus cursos» › «Mantener» revisa el estado, actualiza, cambia quién entra o una clave, responde de nuevo el cuestionario o desmonta el curso (`docs/guia_instalacion/05_mantenimiento.md`, secciones 5.1 a 5.7). Donde una respuesta dice `python3 instalar.py acceso`, `credenciales`, `estado`, `actualizar` o `cuestionario`, esa es la vía de la terminal (sección 5.8) y el enlace hace lo mismo. Responder de nuevo el cuestionario ahora reemplaza en la plantilla, además de `configuracion.json` y `escala_notas.json`, los correos de la pregunta y de la corrección de Tests (sección 5.6), lo que corrige la última frase de P51.

Actualización del 30/11/2026: cuatro arreglos posteriores cambian varias respuestas, y quedaron corregidas aquí. `52a27dd` recorta los encabezados de los dos CSV y les quita el BOM (P10); `6c3593c` hace que un semestre sin instancias diga que faltan (P28); `3d3b617` manda el enunciado como texto (P17, P18); `29a2b6c` manda una sola vez la pregunta a un correo repetido y hace que «Guardar cambios» revise alumnos.csv (P13, P57). Las líneas citadas siguen siendo las de `449b555`. Actualización del 01/12/2026: desde `9378dbf` un semestre nuevo tiene de 1 a 50 grupos con nombre en vez de control y tratamiento, y quedaron corregidas P11, P14 y P58; los semestres de 2026-2 y anteriores siguen con Control y Tratamiento. El manual ya convertido, al día con el código y armado según los módulos del curso, está en `docs/manual/`; lo que queda por decidir, en `docs/manual/dudas_funcionamiento.md`.

Las secciones se nombran con el número que tienen en el borrador. Las preguntas frecuentes 12.1.3 a 12.1.9 aparecen ahí como 10.1.3 a 10.1.9; las cito como 12.1.x y pongo entre paréntesis el número del borrador.

## Parte 1. Respuestas a lo pendiente

### Portada

**P1.** «Nombre: Manual de Usuario de (NOMBRE)», y «SISTEMA» en todo el texto.

No sale del código: lo decide el equipo. El sitio no tiene nombre de producto. Cada página se titula con el código del curso, por ejemplo «IN5162 — Inicio» (`web/public/index.html:6`), y en otra instalación el código de ese curso reemplaza a «IN5162» (`web/public/comun.js:94-103`).

### 1.5 Conocimiento previo requerido

**P2.** «En caso de no haber trabajado con archivos CSV, la sección (AQUÍ VA EL NUMERO) explica cómo crearlos y exportarlos paso a paso.»

Es la 4.5, «Cómo guardar y exportar correctamente», que también está por redactar (P20). «¿Qué es un archivo CSV?» está en 12.1.2.

### 2.1 Requisitos del equipo/navegador

**P3.** «POR REDACTAR.»

- Un navegador de escritorio actualizado. El sitio usa módulos de JavaScript y la ventana `<dialog>` para las confirmaciones (`web/public/comun.js:40-58`), y Resultados ejecuta Python dentro del navegador con Pyodide, que necesita WebAssembly (`web/public/resultados.html:11-17`). No verifiqué versiones mínimas ni navegadores concretos.
- Un firewall institucional debe dejar pasar la dirección del sitio (`*.workers.dev`), la de inicio de sesión de Cloudflare (`<equipo>.cloudflareaccess.com`, `docs/guia_instalacion/02_cuentas_y_claves.md:95-98`) y las dos de donde Resultados baja sus librerías, `cdn.jsdelivr.net` y `cdnjs.cloudflare.com` (`web/public/_headers:16`).
- Resultados baja Pyodide la primera vez que se abre, así que en una conexión lenta tarda. No lo medí.
- La hoja de estilos reacomoda la página bajo 860, 720 y 480 píxeles de ancho (`web/public/estilos.css:279`, `:38`, `:625`). No lo probé en un celular.
- No hay nada que instalar (P21).

### 3.5 Datos que el sistema procesa

**P4.** «El detalle de cómo se almacenan y protegen estos datos se explica en la sección (NUMERO)»

11.1, «Privacidad, seguridad y protección de datos» (la primera de las dos 11.1). El contenido está en P52.

### 3.7 Estados posibles de un correo

**P5.** «La sección NUMERO explica cómo hacer seguimiento.»

Corresponde a «Correos que no llegan» (12.1.5; en el borrador, 10.1.5). En el sistema el seguimiento se hace en dos lugares. La ficha del alumno, en Resultados › Alumnos, dice por instancia «sin responder», «respondió, sin evaluar», «corregida, esperando revisión», «descartada, sin feedback» o la nota (`web/public/app.js:1114-1116`). La salida de cada trabajo, que se abre desde «Últimos trabajos» al pie de Tests, marca cada alumno con ✓, o con ✗ y el error (`modulos/tests/enviar.py:149-153`; `web/public/comun.js:917-938`). La tabla de estados de 3.7 no calza con el código: ver la parte 2.

### 4.1 Preparación de archivos de entrada

**P6.** «Si desconoce qué es un archivo CSV revisar la sección NUMERO.»

12.1.2, «¿Qué es un archivo CSV?», y 4.5 para exportarlo.

### 4.2 Reglas generales de los archivos

**P7.** «Separador [Coma (,) / Punto y coma (;)]. Debe ser el mismo en todo el archivo»

Sirven los dos. El sistema detecta el separador en la primera línea y, al guardar desde el sitio, conserva el que traía el archivo (`modulos/datos/_csv.py:30-39`; `web/public/csv.js:26`).

**P8.** «Elimine las columnas que no use y que no estén en la lista del sistema [o déjelas: el sistema las ignora]»

Pueden quedar. Las columnas que el sistema no usa se conservan al guardar y no afectan nada (`modulos/datos/_csv.py:61-64`). Las filas en blanco de preguntas.csv se saltan (`modulos/tests/preguntas.py:145-148`).

**P9.** «Tamaño máximo [Número] filas y [X] MB por archivo»

El código no pone límite de filas ni de tamaño: el sitio guarda lo que recibe (`web/src/index.ts:289-327`). Cloudflare limita el tamaño de cada pedido al sitio; no verifiqué cuánto es en el plan de la instalación. Los límites que sí existen están en el contenido: hasta 3 preguntas por grupo en cada instancia (`web/public/preguntas.js:46`) e ids de instancia de 1 a 999 (`modulos/tests/preguntas.py:28`).

**P10.** «el sistema distingue/no distingue (Confirmar con Marcelo) en los nombres de la columnas. "Correo" y "correo" se consideran (o no?) distintos.»

Los distingue: «Correo» funciona y «correo» no. Los encabezados se leen con sus mayúsculas, tildes y espacios internos (`modulos/datos/_csv.py:42-47`; `modulos/datos/alumnos.py:33-46`). Desde `52a27dd`, los dos archivos quitan los espacios al inicio y al final de cada encabezado y el BOM pegado al primero, así que « Correo» se reconoce como «Correo» (`_encabezado` en `modulos/datos/_csv.py`).

La fila «Nombres de columna» de la tabla 4.2 está mal: los nombres reales llevan mayúscula inicial y varios tienen espacios («Fecha de Entrega», «Control P1»), y no existe ninguna columna `id_pregunta`. El orden de las columnas no importa, porque se leen por nombre.

### 4.3 CSV Estudiantes

**P11.** «RELLENAR CON DATOS DE PLANTILLA — Columna/Descripción/Tipo de dato/Obligatoria»

| Columna | Descripción | Tipo | Obligatoria |
|---|---|---|---|
| Nombre | Nombre completo. El saludo usa la primera palabra: «Hola Ana,» | Texto | Sí. Sin nombre, el saludo dice «Hola estudiante,» |
| Correo | Dirección a la que llegan las preguntas. Con ella se reconoce la respuesta | Texto | Sí. Sin correo, el alumno no recibe nada |
| Grupo | El número del grupo (`g1`, `g2`…) o su nombre; `control` o `tratamiento` en un semestre de 2026-2 o anterior. Si está vacía, la llena el primer envío real | Texto | No |
| CorreosAlternativos | Otras direcciones del alumno, separadas por «;», para reconocer respuestas enviadas desde otra cuenta | Texto | No |

Fuentes: `modulos/datos/esquema.py:18`, `modulos/tests/enviar.py:42`, `:104`, `modulos/datos/alumnos.py:49-82`, `modulos/tests/evaluar.py:43-60`.

**P12.** «La plantilla se encuentra disponible en Anexo NUMERO» (alumnos)

El número de anexo lo pone quien arme el manual. La plantilla del repositorio es `semestres/_template/alumnos.example.csv`, con las columnas Nombre y Correo. En el sitio, Configuración › Tests › Alumnos tiene «Descargar CSV» para bajar la lista cargada (`web/public/datos.js:157-259`).

### 4.3.1 Reglas específicas

**P13.** «Si un estudiante aparece dos veces, recibirá dos correos? (Confirmar con Marcelo)»

No, desde `29a2b6c`. Si dos filas tienen el mismo correo (sin distinguir mayúsculas ni espacios), el envío manda la pregunta una vez, vale la última fila y la salida avisa «⚠ Correo repetido en alumnos.csv, se envía una vez (vale la última fila)» (`_sin_repetidos` en `modulos/tests/enviar.py`). Además, en Configuración › Tests › Alumnos, «Guardar cambios» no guarda una lista sin la columna Correo, con filas sin correo o con correos repetidos, y dice qué filas revisar (`problemasAlumnos` en `web/public/comun.js`). Un archivo así solo llega por otro camino, por ejemplo subido por el administrador.

### 4.4 CSV de preguntas

**P14.** «RELLENAR CON DATOS DE PLANTILLA — Columna/Descripción/Tipo de dato/Obligatoria» (preguntas)

Una fila es una instancia (un test, un control, una evaluación) con hasta tres preguntas por grupo. Lo normal es armarla en Configuración › Tests › Preguntas, que escribe estas columnas sola. A mano conviene tocar solo los textos.

| Columna | Descripción | Tipo | Obligatoria |
|---|---|---|---|
| Instancia | Id de 1 a 999. Correlativo; un id usado no se vuelve a usar | Entero | Sí |
| Tipo | Control, Test, Evaluación, Instancia u otro texto | Texto | No. Vacía: «Instancia» |
| Numero | El número que ven los alumnos: el «2» de «Control 2» | Entero | No. Vacía: el id |
| Estado | `borrador` o `confirmada` | Texto | No. Vacía: confirmada; un valor desconocido: borrador |
| Envio | Fecha y hora de envío con la zona de Santiago, por ejemplo `2026-10-19T10:15:00-03:00` | Fecha | No |
| Cierre | Fecha y hora de cierre, mismo formato. El correo la muestra como fecha de entrega | Fecha | No |
| Revision | `auto` (corrige y manda el feedback) o `revisar` (deja las correcciones en Tests › Revisar) | Texto | No |
| Tema | Va en el asunto y en el correo | Texto | No |
| Fecha de Entrega | Texto libre que se usa si Cierre está vacía | Texto | No |
| G1 P1 a P3 | Enunciados del primer grupo | Texto | Al menos una pregunta en algún grupo |
| G1 Pauta P1 a P3 | Pauta de cada pregunta; solo la ve la IA | Texto | No, pero el editor avisa si falta |
| G2 P1 a P3 y G2 Pauta P1 a P3, y así hasta el último grupo | La versión propia de ese grupo, si la tiene | Texto | No. Vacías o ausentes: el grupo recibe las del primero |

Fuentes: `web/public/preguntas.js:50-59`, `:463-478`; `modulos/tests/preguntas.py:28-31`, `:199-203`, `:254-287`. Las columnas por grupo son de `9378dbf` (`SemanaInfo.para_grupo` en `modulos/tests/preguntas.py`). Un semestre de 2026-2 o anterior sigue con `Control P1` a `Tratamiento Pauta P3`, y en uno con grupos esas columnas se leen como las de G1 y G2 (`cabecera_con_grupos` en `modulos/semestre/configuracion.py`). El formato antiguo, con `Semana` en lugar de `Instancia` y sin las columnas nuevas, se sigue leyendo; un archivo con las dos columnas da error (`modulos/tests/preguntas.py:132-134`).

**P15.** «La plantilla se encuentra disponible en Anexo NUMERO» (preguntas)

`semestres/_template/tests_semanales/data/preguntas.csv`, que trae solo el encabezado del formato nuevo. El `preguntas.example.csv` de la misma carpeta sigue en el formato antiguo, con `Semana`: un semestre que parta de él queda con semanas en vez de instancias.

### 4.4.1 Reglas de redacción de las preguntas

**P16.** «Longitud recomendada: hasta [500] caracteres. Los enunciados muy largos pueden verse mal en el correo o ser truncados.»

El código no corta el enunciado ni limita su largo: va completo al correo (`modulos/tests/enviar.py:27-38`). La simulación abrevia a 200 caracteres la lista de preguntas que imprime, pero el correo de ejemplo que muestra va entero (`modulos/tests/enviar.py:116-128`). Un largo recomendado sería una decisión de redacción; el código no da un número.

**P17.** «Saltos de línea dentro de una celda: permitidos, pero pueden afectar el formato del correo. [Indicar cómo los trata tu sistema.]»

Se respetan. Desde `3d3b617` el enunciado va al correo como texto: cada salto de línea se convierte en un corte de línea y el resto se escapa (`_enunciado_html` en `modulos/tests/enviar.py`). La «Vista previa del correo» del editor hace lo mismo (`enunciadoHtml` en `web/public/preguntas.js`), y `pruebas/web.py` compara las dos. Un `<br>` escrito a mano ya no corta la línea: se ve tal cual.

**P18.** «[Indicar si el sistema admite formato especial, como LaTeX o imágenes.]»

No admite LaTeX: el texto llega sin convertir. Tampoco hay cómo agregar imágenes (P19). Los símbolos sí llegan como se escribieron: desde `3d3b617` el enunciado se escapa, así que «x<y» se ve tal cual y no borra el resto de la frase.

**P19.** «[Indicar si el sistema permite adjuntos y cómo.]»

No permite adjuntos. Cada correo lleva una sola parte de texto y no hay campo para archivos (`modulos/mail/envio.py:19-40`).

### 4.5 Cómo guardar y exportar correctamente

**P20.** «REDACTAR»

El texto debe pedir lo que el sistema acepta:

- Codificación UTF-8, con o sin BOM, o Windows-1252 (`modulos/datos/_csv.py:22-27`; `web/public/csv.js:13-19`). Windows-1252 es la que usa Excel en Windows al guardar «CSV (delimitado por comas)», así que esa opción y «CSV UTF-8» deberían servir las dos. No lo verifiqué en cada versión de Excel.
- Separador coma o punto y coma (P7).
- Extensión `.csv`: el selector de archivos no ofrece otra (`web/public/datos.js:238`).

Los nombres de los menús de Excel, Google Sheets y LibreOffice no salen del código, y no los verifiqué. Hay además un camino sin exportar: Alumnos y Preguntas se editan directo en el navegador, con «+ Agregar fila» y «+ Nueva instancia» (`web/public/datos.js:230-235`; `web/public/preguntas.js:975-986`).

### 5.1 Instalación y acceso

**P21.** «REDACTAR porque no sé si seguirá siendo así»

Sigue así. El docente entra con el navegador y no instala nada. Quien administra instala la plataforma una vez con `python3 instalar.py` en Cloud Shell, que también se usa desde el navegador, y aplica las versiones nuevas con `python3 instalar.py actualizar` (`docs/guia_instalacion/05_mantenimiento.md:3-12`, `:31-46`). Las actualizaciones no le piden nada al docente.

### 5.2 Primer inicio de sesión

**P22.** «Abra su navegador e ingrese a [dirección del sistema].»

Depende de la instalación. Es una dirección gratuita de Cloudflare con la forma `https://<curso>.<cuenta>.workers.dev` (`docs/guia_instalacion/02_cuentas_y_claves.md:65`; ejemplo en `docs/guia_instalacion/05_mantenimiento.md:116`). La de este curso la tiene el administrador.

**P23.** «Recibirá un mensaje de [remitente del sistema] con su contraseña.»

Lo manda Cloudflare Access, no la cuenta del curso. La instalación configura un solo método de entrada, «Código al correo», que envía un código de un solo uso (`web/scripts/acceso.mjs:96-99`). El remitente exacto y cuánto dura el código los define Cloudflare; no los verifiqué. En todo el manual conviene decir «código» donde dice «contraseña».

**P24.** «Copie la contraseña y péguela en el campo [Contraseña] del sistema» y «Haga clic en [Ingresar].»

Esa pantalla es de Cloudflare, en `<equipo>.cloudflareaccess.com` (`docs/guia_instalacion/02_cuentas_y_claves.md:95-98`), y sus rótulos no están en el código del proyecto. No los verifiqué: hay que copiarlos de la pantalla real, la misma que sirve para las figuras.

**P25.** «Habrá una pantalla de bienvenida o aceptación de términos y condiciones cuando se ingrese por primera vez? Preguntar a Marcelo.»

No. Después del código se abre Inicio; el sitio no tiene pantalla de bienvenida ni de términos (`web/public/inicio.js:200-208`).

### 5.3 Qué verá al ingresar

**P26.** «Las dos primeras se explican a continuación y las otras dos en NUMEROS.»

5.3.4 y 5.3.5.

### 5.3.5 Gasto en la API

**P27.** «Dudas de alumnos tienen costo? Preguntar a Marcelo.»

Sí. Cada duda respondida es una llamada al modelo (`modulos/tests/tutoria.py:127-130`), y el gasto la muestra aparte como «Dudas de alumnos» (`web/public/inicio.js:99-105`). Simular las respuestas no llama al modelo (`modulos/tests/tutoria.py:118-121`). Con «Tutoría automática» prendida en Parámetros, las dudas se responden solas todos los días a las 18:00 y gastan sin que nadie apriete un botón (`web/public/datos.js:1146-1149`; `web/src/index.ts:572-597`).

El desglose tiene cinco líneas: Evaluaciones, Dudas de alumnos, Resúmenes, Pruebas de criterio y Tareas (`web/public/inicio.js:99-105`).

### 5.4.6 Si es su primer ingreso (ubicada dentro de 5.3)

**P28.** «Si el semestre aún no está creado o no se ha enviado ninguna pregunta semanal, la pantalla se verá más vacía (Preguntar ´como debería verse)»

Hay dos casos:

- Sin semestre activo, Inicio muestra solo el aviso «No hay un semestre activo. Elígelo o créalo en Configuración.» (`web/public/inicio.js:204-208`).
- Con un semestre recién creado y sin instancias, desde `6c3593c` la tarjeta dice «Todavía no hay instancias. Créalas en Configuración › Tests › Preguntas.», con el enlace (`textoSinPaso` en `web/public/ciclo.js`). Tests › Enviar dice «Todavía no hay instancias: créalas en Configuración › Preguntas.». «Requiere atención» no aparece porque no hay nada pendiente (`web/public/inicio.js:77`) y el gasto dice «Todavía no hay trabajos con consumo registrado.».

Lo saqué del código; no abrí un semestre vacío en el sitio.

### 5.4 Cómo verificar que el acceso funciona

**P29.** «Si alguno de estos puntos falla revise la sección NUMERO.»

5.6, «Problemas frecuentes».

**P30.** «Si el problema continua siga los pasos de la sección NUMERO.»

11.1, «Soporte y contacto» (la segunda 11.1), que también está por completar (P66 y P67).

### 5.5 Cerrar sesión y cuidar su acceso

**P31.** «Por seguridad, el sistema cierra la sesión tras (PREGUNTAR CUANTOS) minutos sin actividad.»

La sesión dura 24 horas desde que se entra, con o sin actividad. No hay cierre por inactividad (`web/scripts/acceso.mjs:107`; `docs/guia_instalacion/05_mantenimiento.md:126-132`). Cuando vence, el sitio avisa «Tu sesión no tiene acceso o venció. Recarga la página para volver a entrar.» (`web/public/comun.js:79-80`). «Cerrar sesión» la termina antes (`web/public/comun.js:153-154`).

**P32.** «Si cree que alguien accedió a su cuenta siga los pasos de la sección NUMERO.»

El borrador no tiene esa sección. Con lo que ofrece el sistema, el administrador saca ese correo de la lista con `python3 instalar.py acceso` y corta las sesiones abiertas en el panel de Cloudflare con «Revoke existing tokens» (`docs/guia_instalacion/05_mantenimiento.md:91-136`; la guía marca ese corte como no verificado). Para saber qué se hizo con la cuenta, Configuración › Registro › Historial dice quién cambió cada archivo (`web/public/datos.js:796-825`) y la columna «Quién» de «Últimos trabajos» dice quién pidió cada envío o corrección (`web/public/comun.js:932`, `:937`).

### 5.7 Solicitar acceso o cambios de usuario

**P33.** «Para solicitar un acceso nuevo, cambiar el correo autorizado o dar de baja a un usuario, escriba a PERSONA indicando:»

No sale del código: lo decide el equipo. El cambio lo hace quien tiene acceso a Cloud Shell del proyecto (`docs/guia_instalacion/05_mantenimiento.md:91-99`).

**P34.** «Preguntar a Marcelo qué se necesita.»

Solo el correo con que la persona va a entrar. La lista de Access guarda correos, sin nombre ni rol, y la lista nueva reemplaza a la anterior (`docs/guia_instalacion/05_mantenimiento.md:101-110`). Todos los que entran pueden hacer lo mismo: no encontré permisos distintos por persona, y el sitio solo anota quién hizo cada cosa (`web/src/index.ts:159-170`). Quien sale de la lista puede seguir entrando hasta que venza su sesión de 24 horas (`docs/guia_instalacion/05_mantenimiento.md:126-132`).

### 6.6 Tareas

**P35.** «REDACTAR DETALLE DEL PROCESO»

Preparación, en Configuración › Tareas:

- Entregas: se elige la tarea (T1, T2...), se suben los informes de los grupos (.zip, .html o .rar) y se aprieta «Procesar entregas» (`web/public/datos.js:419-428`).
- Contexto: material del curso para el modelo, en .html, .md, .txt, .R o .py (`web/public/datos.js:721-725`).
- Feedback: muestra el registro `feedback_<T>.csv` de cada tarea, que se crea al generar las preguntas (`web/public/datos.js:483-490`).

Ciclo, en la página Tareas (`web/public/tareas.js:31-69`):

1. Generar preguntas: el modelo lee el informe de cada grupo y escribe una pregunta y su pauta para cada integrante (`modulos/tareas/generar.py:1-14`). Gasta API. Si un integrante no calza con alumnos.csv, su correo se elige a mano (`web/public/tareas.js:8-11`).
2. Enviar preguntas: cada alumno recibe su pregunta con un plazo en minutos (20 por defecto, hasta 1440). Con «Programar para», el envío sale a esa hora y quedan agendadas la recolección, 2 minutos después del plazo, y la corrección, 3 minutos después, sin mandar el feedback (`web/public/tareas.js:914-918`, `:1038-1092`).
3. Recolectar respuestas: solo lee el buzón y se puede repetir (`web/public/tareas.js:37-41`).
4. Corregir: el modelo corrige. Viene marcada «Revisarlas antes de mandar el feedback», y las correcciones quedan abajo para leerlas, editarlas y mandarlas (`web/public/tareas.js:42-61`).

Aparte están «Segunda oportunidad», una pregunta nueva para quien no respondió dentro del plazo (`web/public/tareas.js:850`), y «Puntajes», de solo lectura. Las notas de Tareas usan su propia escala, en Configuración › La IA › Parámetros (`web/public/datos.js:1096-1164`).

### 6.8 El historial

**P36.** «REDACTAR (Y preguntar a Marcelo porque no quiero romperlo)»

Es de solo lectura: mirarlo no cambia nada. Lista los cambios que se hicieron desde el sitio a los archivos del semestre (alumnos, preguntas, prompts, configuración, entregas), con cuándo, qué, archivo, quién, antes y después, y se puede filtrar por archivo (`web/public/datos.js:796-825`). Muestra los últimos 300 (`web/src/index.ts:383-389`). Cada cambio guarda la versión anterior, que se baja con «Bajar versión anterior» (`web/src/index.ts:289-327`, `:391-403`). Para deshacer un cambio se baja esa versión y se vuelve a subir en su pestaña; el Historial no restaura solo.

El Historial no registra envíos ni correcciones. Eso está en «Últimos trabajos», al pie de Tests y de Tareas (`web/public/comun.js:917-938`).

### 6.9 Cuenta de correo remitente

**P37.** «PREGUNTAR BIEN COMO FUNCIONA ESO»

- Hay una sola cuenta por instalación, el Gmail del curso. Envía por SMTP (`smtp.gmail.com`, puerto 587) y lee las respuestas por IMAP, con una contraseña de aplicación de Google (`modulos/mail/credenciales.py:16-21`; `modulos/mail/envio.py:42-45`; `docs/guia_instalacion/02_cuentas_y_claves.md:26-37`).
- Todo sale de esa cuenta: preguntas, feedback, respuestas a dudas y avisos de ajuste. Los alumnos responden a ella, y el sistema reconoce cada respuesta por el hilo del correo o por la dirección del alumno (`modulos/tests/evaluar.py:63-76`).
- Las respuestas de Tests se buscan entre los correos no leídos del buzón (`modulos/mail/lectura.py:28-46`). Si alguien abre una respuesta en Gmail antes de evaluar, queda leída y la evaluación no la encuentra; hay que volver a marcarla como no leída. Lo deduje del código; no lo probé. Después de `449b555` esto cambió: la evaluación avisa por nombre las respuestas leídas que no evaluó, y Tests › Evaluar respuestas las muestra en «Respuestas fuera de la evaluación» para asignarlas a su alumno (`modulos/tests/TESTS.md`, «Las respuestas que quedan fuera»).
- La contraseña está en Secret Manager de Google Cloud. El sitio no la ve ni la cambia (`web/public/datos.js:1155-1162`; `web/SITIO.md:23`).
- La cambia el administrador con `python3 instalar.py credenciales`, opción 1 (`docs/guia_instalacion/05_mantenimiento.md:48-79`). Hace falta, por ejemplo, si se cambia la contraseña del Gmail, porque Google anula las contraseñas de aplicación (`docs/guia_instalacion/02_cuentas_y_claves.md:37`).
- Pasar a otra cuenta conviene solo entre semestres: las respuestas a correos mandados desde la cuenta anterior llegan a esa cuenta (`docs/guia_instalacion/05_mantenimiento.md:79`).
- Una cuenta institucional sirve solo si la organización permite contraseñas de aplicación e IMAP (`docs/guia_instalacion/02_cuentas_y_claves.md:35`).

### 6.10 Fechas y calendario

**P38.** «En Chile la hora cambia entre horario de invierno y de verano (HACE LA DISTINCIÓN?)»

Sí. Envío y Cierre se guardan con la zona America/Santiago y el desfase de ese día, -03:00 o -04:00, calculado con las reglas de cambio de hora (`web/public/preguntas.js:484-516`). La tutoría diaria usa la misma zona (`web/src/index.ts:587-589`), con dos horarios de cron para cubrir los dos desfases (`web/wrangler.toml:15`), y el motor corre con `TZ=America/Santiago` (`Dockerfile:19`).

No existe un ajuste «Zona horaria»: los campos dicen «(hora de Santiago)» y no se puede elegir otra (`web/public/preguntas.js:1279-1282`). Las fechas se fijan en Configuración › Tests › Preguntas; Inicio solo las muestra (parte 2, sección 6).

### 6.11 Qué puede modificar después

**P39.** «Banco de preguntas — Si — PREGUNTAR EFECTO»

Depende del estado de la instancia (`web/public/preguntas.js:1248-1321`, `:778-793`):

- En borrador se cambia todo.
- Confirmada y sin enviar: enunciados, pautas y cierre. Tipo y Envío piden volver a borrador, y eso cancela el envío y la evaluación programados (`web/public/preguntas.js:745-757`).
- Enviada: lo que ya salió no cambia en los correos de los alumnos. No se puede borrar la instancia, volverla a borrador ni cambiar tipo, número o tema. El cierre se puede mover y reprograma la evaluación (`web/public/preguntas.js:1147-1179`). Un cambio de pauta lo usa la corrección siguiente.

**P40.** «Grupo de un estudiante — No — PREGUNTAR»

Se puede: se edita la celda Grupo en Configuración › Tests › Alumnos y el sitio no lo impide (`web/public/datos.js:1503`). Desde el envío siguiente el alumno recibe las preguntas del grupo nuevo (`modulos/tests/enviar.py:43`), y Resultados lo cuenta en el grupo nuevo en todas las instancias, también las pasadas, porque toma el grupo de alumnos.csv (`modulos/datos/reportes.py:101`). En un experimento eso mezcla los grupos, así que en la tabla conviene poner «Se puede, pero no lo cambie una vez iniciado el semestre». El sistema nunca cambia por su cuenta un grupo ya puesto (`modulos/datos/alumnos.py:71-82`).

**P41.** «Cuenta remitente — PREGUNTAR»

Sí, desde el instalador y no desde el sitio, y conviene hacerlo entre semestres (P37).

### 7.1 Guía: Tests semanales

**P42.** «Resumen — Después de evaluar — [Genera un resumen de la semana]»

Hace una llamada al modelo con las correcciones de la instancia y deja un texto con fortalezas, dificultades recurrentes y recomendaciones, que se descarga como `resumen_semana_<id>.txt`. No manda correos y gasta API (`web/public/tests.js:91-98`; `modulos/tests/resumen.py:1-8`; `motor/trabajo.py:263-264`). Se puede generar de nuevo cuando se quiera.

### 7.4.5 Hacer el envío real

**P43.** «Si la conexión se interrumpe durante el envío, revise la sección NUMERO antes de volver a enviar.»

El envío corre en la nube y sigue aunque se corte la conexión o se cierre la página (`web/SITIO.md:11`). Al volver, «Últimos trabajos» muestra si terminó (`web/public/comun.js:917-938`). Cada correo queda registrado apenas sale (`modulos/tests/enviar.py:143-147`), y apretar de nuevo «Enviar preguntas» manda solo a quien todavía no la tiene (`web/public/tests.js:297-299`; `modulos/datos/notas.py:149-156`).

### 7.4.6 Confirmar que se envió

**P44.** «Si algún correo falló o rebotó, aparece una vez termina el envío. Revise la sección NUMERO para reenviar solo los fallidos.»

Los fallidos salen con ✗ y el error en la salida del trabajo, y el resumen final dice cuántos se enviaron y cuántos fallaron (`modulos/tests/enviar.py:150-155`). Para reenviarlos se aprieta otra vez «Enviar preguntas» en la misma instancia: quien lo recibió quedó registrado y no lo recibe de nuevo (P43). Los rebotes no aparecen, porque el sistema no los detecta (parte 2, sección 3).

### 7.5 Entre el envío y el cierre

**P45.** «Si cometió un error al indicar la hora de cierre revise la sección NUMERO.»

El cierre se cambia en Configuración › Tests › Preguntas, en el campo «Cierre» de la instancia, también después de enviada. Al guardar se reprograma la evaluación (`web/public/preguntas.js:1147-1179`, `:1279-1284`). Los correos ya enviados siguen mostrando la fecha anterior, así que hay que avisar a los alumnos.

### 7.8 Responder dudas

**P46.** «No me deja volver atrás para verlo directamente (Preguntar a Marcelo).»

Las pestañas de Tests cambian la dirección sin agregar una entrada al historial del navegador (`web/public/tests.js:126-132`). Por eso el botón Atrás sale de Tests en vez de volver a la pestaña anterior. «Responder dudas» está a la derecha de la barra, en el grupo «Cuando quieras» (`web/public/tests.js:247-262`), y se abre directo con `/tests#tutoria`. Para que Atrás funcione entre pestañas habría que cambiar `web/public/tests.js`.

**P47.** «REDACTAR» (Responder dudas)

- Atiende a los alumnos que contestan el correo de feedback de un test con una duda (`modulos/tests/TESTS.md:91-114`).
- «Simular respuestas» muestra a quién respondería, sin llamar al modelo (`modulos/tests/tutoria.py:118-121`). «Responder dudas» llama al modelo y manda cada respuesta por correo (`modulos/tests/tutoria.py:127-130`).
- La nota nunca cambia (`web/public/tests.js:101`; `modulos/tests/tutoria.py:156-157`).
- Hay hasta 4 rondas por alumno en cada instancia (`modulos/tests/tutoria.py:35`).
- Revisa todas las instancias a la vez; no se elige una (`web/public/tests.js:106`).
- No atiende respuestas a feedback de Tareas: esas quedan sin leer (`modulos/tests/tutoria.py:53-56`).
- Con «Tutoría automática» prendida corre sola cada día a las 18:00 (P27).
- El modelo recibe el nombre de pila del alumno (`modulos/tests/ia_prompts.py:69-94`).

### 7.9 Errores frecuentes y qué hacer

**P48.** «Envié la semana equivocada — El envío no se puede deshacer. Avise de inmediato a los estudiantes por otro medio y siga los pasos de la sección NUMERO»

10.1.5, el párrafo «Si detecta un error después de enviar». Desde el sistema no hay cómo retirar los correos. Si esa instancia tenía la evaluación programada, sigue programada; se puede anular en «Últimos trabajos» con «Cancelar» (`web/public/comun.js:768-787`).

**P49.** «¿¿¿¿Se puede enviar una aclaración desde el sistema.?????»

No. El sitio no tiene un correo libre al curso. Lo único que el docente manda a pedido es el aviso de ajuste de nota, alumno por alumno (`web/public/app.js:1166-1229`). La aclaración sale por el canal habitual o desde el Gmail del curso. En el segundo caso, si el asunto nombra la instancia («Control 2»), la respuesta de un alumno a ese correo se tomaría como su respuesta al test, porque el sistema también reconoce respuestas por el nombre de la instancia en el asunto (`modulos/mail/lectura.py:119-136`). No lo probé.

**P50.** «La simulación se queda cargando — Espere unos minutos. Si no avanza, recargue la página y revise la sección NUMERO»

«Últimos trabajos» muestra el estado de cada trabajo y se actualiza solo cada 3 segundos mientras haya alguno activo (`web/public/comun.js:909-916`). Recargar o cerrar la página no lo detiene. Uno en curso se puede «Detener»: para antes del alumno siguiente y lo hecho queda guardado (`web/public/comun.js:764-787`). Si queda en «pendiente» mucho rato, el motor no lo tomó; el administrador lo revisa con `python3 instalar.py estado`, en la línea «motor responde» (`docs/guia_instalacion/05_mantenimiento.md:81-89`).

### 8.1 Personalización de correos

**P51.** «PREGUNTAR vienen todos por defecto o el usuario puede armar una nueva base?»

Vienen por defecto y se pueden editar. Al crear un semestre se copian los textos de `semestres/_template/` (`web/public/datos.js:1213-1236`). Cada semestre tiene los suyos, y se editan en Configuración › La IA › Prompts (`web/public/datos.js:829-856`): siete de Tests (correo de la pregunta, criterio de evaluación, correo de corrección, de duplicado y de ajuste, tutoría y resumen) y cinco de Tareas. Cada cambio queda en el Historial con la versión anterior.

El correo de la pregunta usa los campos `{NOMBRE}`, `{TEMA}`, `{FECHA_ENTREGA}`, `{BLOQUE_PREGUNTAS}`, `{SEMANA}`, `{TITULO}` y `{ESCALA}` (`modulos/tests/enviar.py:41-57`); la firma va escrita en el texto. Agregar plantillas nuevas no sirve, porque el código busca cada archivo por su nombre (`modulos/tests/enviar.py:23-24`). No encontré cómo cambiar desde el sitio la plantilla con que nacen los semestres siguientes; `python3 instalar.py cuestionario` reemplaza solo `configuracion.json` y `escala_notas.json` (`docs/guia_instalacion/05_mantenimiento.md:144-149`).

### 11.1 Privacidad, seguridad y protección de datos

**P52.** «REDACTAR LAS GARANTÍAS DE PRIVACIDAD, SEGURIDAD Y PROTECCIÓN DE DATOS, PREGUNTAR A MARCELO.»

Las garantías formales (cuánto tiempo se guardan los datos, quién responde ante un incidente, qué se informa a los alumnos) no salen del código: lo decide el equipo. Los hechos que el texto puede usar:

- Los archivos de cada semestre (alumnos, preguntas, notas y el registro con las respuestas) están en Cloudflare R2, y el estado del sitio en Cloudflare D1 (`web/SITIO.md:17-22`, `:129`).
- Las claves del Gmail y de OpenAI están en Secret Manager de Google Cloud y nunca pasan por el sitio (`web/SITIO.md:23`).
- Entran solo los correos de la lista de Cloudflare Access, con un código al correo y sesiones de 24 horas (`web/scripts/acceso.mjs:96-107`). El sitio rechaza escrituras que no vengan de su propia página (`web/src/index.ts:839-845`).
- Lo que recibe OpenAI está en P64.
- Cada cambio de archivo queda registrado con quién lo hizo y la versión anterior (`web/src/index.ts:289-327`).
- No encontré un borrado automático de los datos de semestres pasados.

### 12.1.1 Acceso y cuenta

**P53.** «¿Necesito instalar algo para usar SISTEMA? No (PREGUNTAR)»

No (P21).

**P54.** «La sesión se cerró sola, ¿perdí lo que estaba haciendo? PREGUNTAR QUÉ PASA AQUI»

- Lo guardado sigue guardado, y los trabajos en curso siguen en la nube (`web/SITIO.md:11`).
- Una edición sin guardar sigue en la pantalla, pero al guardarla el sitio responde «Tu sesión no tiene acceso o venció. Recarga la página para volver a entrar.» (`web/public/comun.js:79-80`). Al recargar, la edición se pierde, así que conviene copiar el texto antes.
- Configuración avisa antes de salir de la página con cambios sin guardar (`web/public/datos.js:66`).

No lo probé con una sesión vencida.

### 12.1.2 Archivos CSV

**P55.** «¿Puedo cargar un archivo .xlsx directamente? PREGUNTAR»

No. El selector acepta solo .csv (`web/public/datos.js:238`) y el lector espera texto CSV (`modulos/datos/_csv.py:22-47`).

**P56.** «Revise la sección NUMERO y use las plantillas.»

4.2, 4.3 y 4.4. En esa misma respuesta sobra la causa «no está en UTF-8», porque el sistema también lee Windows-1252 (P20).

**P57.** «Sí, con la × al final de su fila en .»

Falta «Configuración › Tests › Alumnos». Después hay que guardar con «Guardar cambios» (`editorCsv` en `web/public/datos.js`).

### 12.1.3 Grupos, asignación y preguntas (10.1.3 en el borrador)

**P58.** «¿Puedo cambiar el número de preguntas por estudiante? PREGUNTAR SI SE PUEDE INDIVIDUALMENTE.»

Por estudiante, no. Cada instancia tiene de 1 a 3 preguntas y todos los alumnos de un grupo reciben las mismas (`web/public/preguntas.js:46`, `:1343`). Cada grupo puede tener su versión de una pregunta con «Distinta por grupo» y, con más de dos grupos, «Darle su versión»; el grupo sin versión propia recibe la del primero (`tarjetaConGrupos` en `web/public/preguntas.js`; `SemanaInfo.para_grupo` en `modulos/tests/preguntas.py`). En Tareas cada alumno recibe su propia pregunta, generada desde el informe de su grupo (`modulos/tareas/generar.py:1-14`).

**P59.** «¿Se pueden repetir preguntas entre semanas? PREGUNTAR SI LO DETECTA»

Se pueden repetir, y el sistema no lo detecta. Solo avisa cuando dos instancias tienen el mismo tipo y número, por ejemplo dos «Control 2» (`modulos/tests/preguntas.py:163-179`; `web/public/preguntas.js:800-815`). El buscador del editor de preguntas encuentra un texto en todas las instancias y sirve para revisarlo a mano (`web/public/preguntas.js:311-328`).

### 12.1.4 Envío de preguntas (10.1.4 en el borrador)

**P60.** «¿Puedo enviar las preguntas de una semana a solo un estudiante? PREGUNTAR.»

No hay opción para elegir alumnos: el envío de Tests va a todos los que todavía no tienen esa instancia (`motor/trabajo.py:65-79`; `modulos/tests/enviar.py:104-107`). Eso resuelve un caso: si se agrega un alumno a la lista después del envío, apretar de nuevo «Enviar preguntas» le llega solo a él (`web/public/tests.js:297-299`).

**P61.** «¿Puedo programar el envío para una hora determinada? PREGUNTAR CREO QUE POR AHORA NO.»

Sí. Al confirmar una instancia en Configuración › Tests › Preguntas, el sistema programa el envío para la hora de «Envío» y la evaluación para la de «Cierre» (`web/public/preguntas.js:713-736`; `web/src/index.ts:432-456`), con hasta 200 días de anticipación (`web/public/preguntas.js:541`). Volver a borrador cancela lo programado (`web/public/preguntas.js:745-757`), y «Confirmar y enviar ahora» manda de inmediato (`web/public/preguntas.js:1301-1311`). En Tareas, el paso 2 tiene «Programar para» (`web/public/tareas.js:1049-1054`).

**P62.** «¿Puedo adjuntar archivos al correo? PREGUNTAR CREO QUE POR AHORA NO.»

No (P19).

### 12.1.6 Respuestas de los estudiantes y evaluación (10.1.6 en el borrador)

**P63.** «La IA calificó mal una respuesta, ¿puedo corregir la nota? Si. PREGUNTAR PORQUE NO LO ESTOY ENCONTRANDO.»

Hay dos momentos:

- Antes de que salga el feedback, si la instancia está en modo de revisión: Tests › 3 · Revisar, «Editar» en la tarjeta del alumno, donde se cambian el puntaje de cada pregunta, la justificación, la originalidad y la retroalimentación. Después, «Aprobar» y «Enviar las aprobadas» (`web/public/revision.js:603-619`, `:730-755`, `:897-906`).
- Después del feedback: Resultados › Alumnos, ficha del alumno, la instancia, «Ajustar nota a mano». Pide la nota nueva y un motivo opcional; con «Avisarle al alumno por correo» le llega la nota nueva en el hilo del feedback (`web/public/app.js:1160-1229`). Los ajustes quedan listados en Resultados › Ajustes de nota (`web/public/app.js:40`, `:1269`). Sirve solo para Tests (`web/public/app.js:1203`); en Tareas la nota se edita en el paso 4, antes de mandar el feedback (`web/public/tareas.js:42-61`).

### 12.1.7 Inteligencia artificial (10.1.7 en el borrador)

**P64.** «¿Mis datos y los de los estudiantes se comparten con un proveedor externo? PREGUNTAR»

Sí. La IA es OpenAI, o un servidor compatible si la instalación lo configura (`modulos/ia/cliente.py:125-172`). Lo que recibe:

- Al corregir un test: los enunciados, las pautas y el texto de la respuesta, sin el nombre ni el correo del alumno (`modulos/tests/ia_prompts.py:31-66`). Si el alumno firma su respuesta, la firma va dentro del texto.
- Al responder una duda: lo mismo, más el nombre de pila (`modulos/tests/ia_prompts.py:69-94`).
- Al generar las preguntas de Tareas: el informe HTML del grupo, que trae la tabla de roles con los integrantes (`modulos/tareas/generar.py:1-14`).
- El resumen y Probar criterio mandan correcciones y respuestas ya guardadas (`modulos/tests/resumen.py:1-8`; `web/public/probar.js:1-7`).

Además, Cloudflare guarda los archivos y la base del sitio, Google Cloud corre el motor y guarda las claves, y Gmail transporta los correos (`web/SITIO.md:17-23`). Qué hace OpenAI con lo que recibe lo fijan sus condiciones; no lo verifiqué.

### 12.1.8 Costos y registro (10.1.8 en el borrador)

**P65.** «¿Quién paga ese costo? PREGUNTAR»

No sale del código: lo decide el equipo. Lo que está escrito: el gasto se cobra a la cuenta de OpenAI cuya clave está instalada, con saldo prepagado y sin recarga automática (`docs/guia_instalacion/02_cuentas_y_claves.md:39-48`). Cloudflare y Google Cloud quedan dentro de sus planes gratuitos con el uso de un curso, aunque Google exige una cuenta de facturación con tarjeta (`web/SITIO.md:148`; `docs/guia_instalacion/02_cuentas_y_claves.md:115-123`).

### 11.1 Soporte y contacto

**P66.** «En caso de tener un problema contactar a (MARCELO?)»

No sale del código: lo decide el equipo.

**P67.** «indicando (RELLENAR)»

Lo que sirve para diagnosticar, según lo que muestra el sitio: el semestre activo, la página y la pestaña (la dirección las incluye, por ejemplo `/tests#evaluar`), la instancia, la hora, el mensaje de error tal como apareció y, si hubo un trabajo, su fila de «Últimos trabajos» (cuándo, qué, estado). Al hacer clic en la fila se abre la salida completa del trabajo, con el error (`web/public/comun.js:917-932`). Sin capturas que muestren nombres o correos de alumnos.

## Parte 2. Lo que cambió desde el borrador

### Lo que el borrador no cubre

El borrador es del 08/11. Después entraron funciones que el manual no menciona:

- Instancias en vez de semanas: preguntas.csv con las columnas Instancia, Tipo, Numero, Estado, Envio, Cierre y Revision (`web/public/preguntas.js:50-57`). El formato con `Semana` se sigue leyendo.
- Confirmar una instancia programa su envío y su evaluación (`web/public/preguntas.js:713-736`; `web/src/index.ts:432-456`).
- Revisión docente antes del feedback: Tests › 3 · Revisar (`web/public/revision.js:1-13`) y el modo de revisión de cada instancia (`web/public/preguntas.js:1291-1299`).
- Escala de notas y lo que muestra el correo de corrección, por semestre, en Configuración › Semestre › Notas y correo (`web/public/datos.js:1444-1495`; `modulos/escala.py:1-24`).
- Ajuste de nota a mano con aviso opcional, y la pestaña Resultados › Ajustes de nota (`web/public/app.js:1160-1229`, `:1269`).
- Probar criterio, ahora en Configuración › La IA (`web/public/tests.js:111-112`; `web/public/probar.js:1-7`).
- Tareas con envío programado, revisión antes del feedback y la pestaña Puntajes (`web/public/tareas.js:31-69`, `:1038-1092`).
- Resultados no tiene sección en el borrador. Sus pestañas son Alumnos, Curso, Originalidad, Grupos, Correlaciones, Pendientes, Ajustes de nota y Descargar datos (`web/public/app.js:38-41`).

### 1. Presentación (1.1 a 1.7)

- «envía y corrige correos personalizados mediante inteligencia artificial» (1.1), «Redacta un correo personalizado a cada estudiante» (1.2) y «Aunque la Inteligencia Artificial redacta los corroes» (1.7): el correo con la pregunta sale de una plantilla cuyos campos reemplaza el código, sin IA (`modulos/tests/enviar.py:41-57`; `semestres/_template/tests_semanales/prompts/correo_pregunta.md:1-19`). La IA corrige respuestas, responde dudas, hace el resumen, corre Probar criterio y, en Tareas, genera y corrige preguntas (`motor/trabajo.py:250-301`).
- «Asigna preguntas a cada estudiante según criterios configurados» (1.2): en Tests todos los alumnos de un grupo reciben las mismas preguntas de la instancia. Lo único que se asigna por alumno es el grupo (`modulos/datos/alumnos.py:54-68`).
- «Corregir errores en los archivos CSV» (1.6): el sistema no corrige datos; el docente los edita en Configuración (`web/public/datos.js:157-259`).
- A 1.2 le faltan programar envíos, revisar correcciones antes de mandarlas y ajustar notas.

### 2. Requisitos (2.2 a 2.4)

- «Evite cerrar o apagar el equipo mientras el envío está en curso» (2.2): los envíos y las correcciones corren en el motor, en la nube, y cerrar la pestaña o apagar el equipo no los detiene (`web/SITIO.md:11`).
- «Usuario entregado por el administrador» y «Aquí llegará la contraseña» (2.3): no hay usuario ni contraseña. Se entra con el correo autorizado y un código de un solo uso que manda Cloudflare (`web/scripts/acceso.mjs:96-99`).
- «Uso de correo institucional» (autorizaciones): la plataforma manda desde un Gmail con contraseña de aplicación. Una cuenta institucional sirve solo si la organización permite contraseñas de aplicación e IMAP (`docs/guia_instalacion/02_cuentas_y_claves.md:35`).

### 3. Funcionamiento (3.1 a 3.8)

Diagrama de 3.1 y pasos de 3.2:

- Falta el paso de confirmar la instancia en Configuración › Tests › Preguntas. Una instancia en borrador se puede simular y no se puede enviar (`modulos/tests/enviar.py:80-87`). Al confirmarla quedan programados el envío y la evaluación (P61).
- Paso 2, «El sistema asigna preguntas según estudiante de manera aleatoria»: lo aleatorio es el grupo. Se sortea en el primer envío real, mitad y mitad con una semilla fija, solo entre quienes no tienen grupo (`modulos/tests/enviar.py:89-102`; `modulos/datos/alumnos.py:54-82`). Las preguntas van por grupo.
- Paso 3, «La IA redacta el correo de cada alumno»: lo arma la plantilla (sección 1).
- Pasos 7 y 8: según el modo de la instancia, la evaluación manda el feedback de inmediato («Evaluar y mandar feedback») o deja las correcciones en Tests › 3 · Revisar hasta que el docente las apruebe y envíe («Corregir y dejar para revisión») (`web/public/tests.js:74-88`).
- Paso 0, «el CSV de alumnos y el CSV de estudiantes»: debe decir «y el CSV de preguntas».

3.3 y 3.4:

- «Generar el cuerpo de cada correo», «Mantener el tono y estilo» y «La redacción de cada correo» le dan a la IA un papel que no tiene en el envío de Tests.
- «Actualmente la IA no inventa preguntas nuevas» es falso en Tareas: el paso 1 genera una pregunta y su pauta para cada integrante (`modulos/tareas/generar.py:1-14`; `motor/trabajo.py:279-281`).
- «dos correos para un mismo tipo de alumno pueden tener redacciones con leves diferencias»: los correos con la pregunta son iguales salvo el nombre. La variación aparece en el feedback y en las respuestas a dudas.

3.5, tabla de datos:

- «Datos del curso (sección, curso, etc.)»: alumnos.csv no tiene esas columnas y los dos archivos no se vinculan entre sí. Sus columnas están en P11.
- «Tema, unidad o dificultad»: solo existe Tema.
- «Parámetros de envío — Criterios de asignación»: en preguntas.csv son Estado, Envio, Cierre y Revision (P14).
- «Configuración del usuario — Definir cantidad de preguntas, plantilla y fecha»: la cantidad y las fechas van en cada instancia; la plantilla, en Configuración › La IA › Prompts.
- Faltan el texto de las respuestas, las notas y la originalidad, que quedan en `notas.csv` y `log_envios.csv` del semestre (`modulos/datos/esquema.py:5-6`).

3.7, estados de un correo: el sistema no guarda para cada correo los estados Pendiente, Enviado, Fallido y Rebotado. Guarda, por alumno e instancia, enviado (con fecha), respondió, corregida esperando revisión, con nota o descartada (`web/public/app.js:1114-1116`; `web/public/ciclo.js:88-96`). Un envío que falla queda como evento «error» en el registro y con ✗ en la salida del trabajo (`modulos/tests/enviar.py:150-153`). Los rebotes no se detectan: llegan como un correo más al Gmail del curso. Los trabajos tienen sus propios estados, como pendiente, programado, corriendo, terminado, fallido y cancelado (`web/public/comun.js:789-794`).

3.8, glosario:

- «{nombre} o {pregunta}»: los campos van en mayúsculas, como `{NOMBRE}`, `{BLOQUE_PREGUNTAS}`, `{TEMA}` y `{FECHA_ENTREGA}` (P51).
- «Simulación: Mensaje enviado para verificar el resultado antes del envío masivo»: la simulación no manda ningún correo. Muestra en pantalla un correo de ejemplo por grupo y a cuántos alumnos se enviaría (`modulos/tests/enviar.py:116-133`).
- «IA: Componente que redacta el texto de los correos»: corrige y responde (sección 1).
- «Lote de envío»: en el sitio se llama trabajo.
- Faltan instancia, borrador y confirmada, pauta, modo de revisión, escala y ajuste de nota.

### 4. Archivos (4.1 a 4.7)

- 4.1, «si un correo está mal escrito en el CSV el mensaje fallará al enviarse»: depende del error. Una dirección bien formada con un dominio inexistente sale como enviada y rebota después, y el sistema no se entera. No lo probé.
- 4.2: la codificación puede ser UTF-8 o Windows-1252 (P20); los nombres de columna y el orden están en P10. Las filas en blanco de preguntas.csv se saltan (`modulos/tests/preguntas.py:145-148`). Los espacios al inicio y al final de las celdas los quita el sistema en preguntas.csv y en el correo del alumno al enviar (`modulos/tests/preguntas.py:113-114`; `modulos/tests/enviar.py:104`, `:137`).
- 4.3.1 y 4.3.2, «El correo debe tener formato válido» y «Correo con espacios — Validación fallida»: el sitio no revisa el formato del correo, y los espacios de los extremos se quitan solos. Desde `29a2b6c`, «Guardar cambios» sí rechaza filas sin correo y correos repetidos (P13).
- 4.3.1 y 4.3.2, «Nombres e identificadores de estudiantes» y «Ceros iniciales perdidos»: alumnos.csv no tiene columna de identificador; al alumno lo identifica su correo.
- 4.3.2, «Email en vez de correo»: el nombre correcto es «Correo», con mayúscula.
- 4.4.1, «Una pregunta por fila, con un identificador distinto»: una fila es una instancia, con hasta tres preguntas por grupo y sus pautas (P14).
- 4.4.3, «Identificadores repetidos (P001 dos veces)»: el id es un número de 1 a 999. Una fila con id repetido o inválido no se usa y el sistema avisa (`modulos/tests/preguntas.py:149-156`).
- 4.4.3, «Texto muy largo — Correo truncado»: no se trunca (P16).
- 4.4.3, «Valores distintos entre archivos (1 vs. Sección 1) — Alumnos sin pregunta asignada»: no aplica, porque los archivos no se vinculan.
- 4.4.3, «Respuesta correcta incluida en el enunciado»: la respuesta esperada va en la columna de pauta, que solo ve la IA («Pauta (solo la ve la IA)», `web/public/preguntas.js:1019`).
- 4.4.2, «Esta asignación se realiza de manera aleatoria al cargar el CSV de estudiantes»: se hace en el primer envío real. Antes se puede fijar a mano con la columna Grupo, y se puede apagar en Parámetros, «Grupos» (`modulos/tests/enviar.py:89-102`; `web/public/datos.js:1139-1145`). La simulación muestra los grupos que tocarían, sin guardarlos.
- 4.7, validación al cargar: casi nada de la lista existe. preguntas.csv se revisa por columna del id ausente, columnas Semana e Instancia a la vez, ids inválidos o repetidos (`modulos/tests/preguntas.py:132-156`), dos instancias con el mismo tipo y número (`modulos/tests/preguntas.py:163-179`), preguntas vacías o sin pauta (`web/public/preguntas.js:405-418`) y cambios prohibidos en instancias ya enviadas (`web/public/preguntas.js:778-793`). En alumnos.csv, desde `29a2b6c`, «Guardar cambios» exige la columna Correo y rechaza filas sin correo y correos repetidos (`problemasAlumnos` en `web/public/comun.js`). El sistema no revisa tamaño, codificación, formato de los correos ni vínculo entre archivos.

### 5. Acceso e Inicio (5.1 a 5.7)

- 5.2: el flujo es el de Cloudflare Access. Se escribe el correo, llega un código y se pega (P23, P24). En todo el manual, «contraseña» debería ser «código».
- 5.3 y 5.3.3, «el semestre y la semana en curso»: con el formato nuevo la tarjeta dice «Próxima instancia» o «Abierta», nombra la instancia («Control 2») y muestra debajo su modo de revisión (`web/public/inicio.js:29-38`). No verifiqué los colores de las etapas.
- 5.3.1, barra superior: la opción se llama «Tests» (`web/public/comun.js:105-111`). Tareas genera preguntas a partir de los informes de los grupos, las envía, recolecta las respuestas y las corrige (P35). «Tema» pasa por sistema, claro y oscuro con cada clic (`web/public/comun.js:114-146`).
- 5.3.4, «si no hay pendientes la lista aparecerá vacia»: la sección desaparece (`web/public/inicio.js:77`). Cuando aparece, muestra respuestas sin nota, correcciones esperando revisión, trabajos fallidos y precios de API que faltan (`web/public/inicio.js:52-79`).
- 5.3.5, «Evaluaciones: El costo de enviar las preguntas y evaluar las respuestas»: enviar preguntas no llama al modelo y no cuesta. Hay cinco líneas de gasto (P27).
- 5.4, «Inicio, Test Semanales, Tareas, Resultados y Configuración»: la opción es «Tests».
- 5.5 y 5.6, «Tiempo de inactividad»: la sesión vence a las 24 horas (P31).
- 5.6, «No llega la contraseña» y «Contraseña incorrecta o vencida»: se refieren al código de Cloudflare, que se pide otra vez desde la misma pantalla. No verifiqué los textos de esa pantalla.

### 6. Configuración (6.1 a 6.11)

- 6.1 y 6.2, «Desde qué cuenta se envían los correos» como algo de Configuración: la cuenta remitente se fija en la instalación y no aparece en el sitio (P37).
- 6.3, «Están agrupadas en cuatro bloques»: son cinco, Tests (Alumnos, Preguntas), Tareas (Entregas, Feedback, Contexto), La IA (Prompts, Probar criterio, Parámetros), Semestre (Notas y correo) y Registro (Historial) (`web/public/datos.js:1501-1522`). El bloque se llama «Tests».
- 6.4, crear un semestre: «Nuevo semestre…», identificador (por ejemplo `2027-1`), «Crear y activar» y confirmar. El nuevo queda activo (`web/public/datos.js:1213-1236`).
- 6.4, cambiar de semestre: el semestre activo vale para todos los docentes y para las tareas programadas, como las respuestas a dudas, y el sitio lo advierte (`web/public/datos.js:1206-1212`). Para mirar otro semestre sin activarlo está el selector de Resultados (`web/public/app.js:1415-1424`). Cada trabajo programado corre sobre el semestre en que se programó (`motor/trabajo.py:353-357`).
- 6.5.1, pestaña Alumnos: la tabla muestra las columnas que trae el archivo, más «#» y la «×» (`web/public/datos.js:157-259`). Grupo aparece después del primer envío real, o antes si el archivo ya la trae. La lista se carga con «Reemplazar con un CSV…» o editando filas, y se guarda con «Guardar cambios», que no deja guardar filas sin correo ni correos repetidos. El reparto de grupos ocurre al enviar (sección 4, sobre 4.4.2).
- 6.5.2, «se necesita al menos tantas preguntas distintas como semanas distintas tenga el semestre»: no hay reparto desde un banco, porque cada instancia trae sus propias preguntas. La pestaña tiene dos vistas, «Por instancia» y «Tabla completa» (`web/public/datos.js:1273-1298`), con «+ Nueva instancia», «Confirmar», «Confirmar y enviar ahora», «Volver a borrador» y el modo de revisión de cada instancia (`web/public/preguntas.js:975-986`, `:1291-1321`).
- 6.7: la tabla repite la de Tareas. Debería describir Prompts (P51); Probar criterio, que vuelve a corregir respuestas ya corregidas con un criterio nuevo para comparar, sin mandar correos ni cambiar notas, con costo de API que estima antes (`web/public/probar.js:1-7`); y Parámetros: modelo, temperatura, máximo de tokens, escala de Tareas, grupos y su semilla, tutoría automática y precios de la API, que valen para todos los semestres (`web/public/datos.js:1096-1164`, `:1117`).
- Falta Semestre › Notas y correo: la escala de notas de Tests (lineal o de dos tramos; por defecto 4,0 a 7,0) y qué ve el alumno en el correo de corrección (`web/public/datos.js:1304`, `:1323-1434`, `:1444-1495`; `modulos/escala.py:1-24`). «Guardar y recalcular» cambia notas ya guardadas, y si alguna ya se comunicó el sitio pide escribir el id del semestre para confirmar.
- 6.10, «Las fechas de cada semana [...] aparecen en la pestaña "Semana en Curso" de la pantalla de inicio» y el ajuste «Zona horaria»: las fechas se fijan en Configuración › Tests › Preguntas, campos «Envío» y «Cierre» (hora de Santiago). Inicio y Tests solo las muestran, y no hay ajuste de zona horaria (P38).
- 6.11, «Lista de estudiantes — Quitar a un estudiante lo deja sin correos»: además, Resultados lo deja fuera por defecto, aunque sus datos siguen guardados (`modulos/datos/agregaciones.py:104-108`).

### 7. Ciclo de Tests (7.1 a 7.9)

- 7.1 y 7.2: cada instancia tiene su envío y su cierre, y puede haber varias abiertas a la vez (`web/public/inicio.js:29-31`), así que «La semana anterior ya se envió y se evaluó» no es requisito. Con la instancia confirmada, el envío y la evaluación corren solos a su hora (P61). Los pasos manuales de 7.4 y 7.6 sirven para adelantar, repetir o trabajar sin programar.
- 7.1, tabla, «Enviar preguntas — Asigna las preguntas, redacta los correos con IA y los envía»: sin IA.
- 7.3, pantalla de Tests: las pestañas son «1 · Enviar preguntas», «2 · Evaluar respuestas», «3 · Revisar», «4 · Resumen semana» y, aparte, «Responder dudas» (`web/public/tests.js:64-108`). Con el formato nuevo, el campo «Número de semana» es un selector «Instancia» (`web/public/tests.js:384-391`).
- 7.4.1, «se enviarán las preguntas de esa semana o no se realizará envío si ya fue enviado con anterioridad»: una instancia ya enviada se manda a quien todavía no la tiene, y si todos la tienen el trabajo dice «Nada por enviar» (`web/public/tests.js:297-299`; `modulos/tests/enviar.py:109-111`). Una instancia en borrador no se puede enviar (`web/public/tests.js:301-303`).
- 7.4.4, «Que el tono y la redacción sean adecuados. La IA puede cometer errores o cambiar levemente la redacción»: lo que se revisa es el texto de la plantilla y de las preguntas.
- 7.4.5, «no cierre la ventana ni apague el equipo mientras dura el envío»: no hace falta (sección 2). El envío real pide confirmación (`web/public/tests.js:449-454`).
- 7.4.6, «Si algún correo falló o rebotó»: los rebotes no se ven (sección 3).
- 7.5: falta una advertencia. Nadie debe abrir en el Gmail del curso las respuestas de los alumnos antes de evaluar, porque la evaluación busca los correos no leídos (`modulos/mail/lectura.py:28-46`). Si se abrieron, hay que marcarlas como no leídas. Después de `449b555`, una respuesta abierta aparece en Tests › Evaluar respuestas, «Respuestas fuera de la evaluación», y se asigna ahí a su alumno; lo mismo la que llegó desde otra dirección (P37).
- 7.6, «Una vez se llegó a la fecha limite asignada»: se puede evaluar antes; el sitio avisa que lo que llegue después queda para otra corrida (`web/public/tests.js:319-324`). Con la instancia confirmada, la evaluación corre sola al cierre.
- 7.6, botones: el real depende del modo, «Evaluar y mandar feedback» o «Corregir y dejar para revisión» (`web/public/tests.js:78`). Una segunda corrida corrige solo las respuestas nuevas (`web/public/tests.js:312-316`). Si un alumno responde dos veces, cuenta la primera y la segunda recibe un correo de duplicado (`modulos/tests/evaluar.py:268-304`).
- 7.6, falta el paso «3 · Revisar»: por cada alumno se puede «Editar», «Aprobar», «Aprobar y enviar», «Descartar…» o «Volver a lo de la IA», y al final «Aprobar todas» y «Enviar las aprobadas» (`web/public/revision.js:730-772`, `:852-906`).
- 7.7: la pestaña es «4 · Resumen semana» y el botón «Generar resumen». Llama al modelo y gasta API (P42).
- 7.9, «Intenté enviar una semana ya enviada — El sistema lo impide»: la manda a quien no la tiene (7.4.1).
- 7.9, «El enlace evaluar las respuestas no responde — La entrega aún no cierra»: no encontré un bloqueo por hora; antes del cierre el sitio solo avisa (`web/public/tests.js:319-324`). No lo verifiqué en el sitio.
- 7.9, «Una pregunta muestra caracteres extraños — El CSV de preguntas no estaba en UTF-8»: Windows-1252 también se lee bien (P20). Los caracteres raros vienen de otra codificación; no verifiqué cuáles.
- 7.9, «Desmarqué Solo simular por error»: el envío real pide confirmación en un diálogo antes de mandar (`web/public/tests.js:449-454`).

### 9 y 10. Buenas prácticas y uso de la IA

- 9.1, «Revise el número de semana, la hora de cierre de la entrega y la zona horaria»: no hay ajuste de zona horaria.
- 9.1, «Use una cuenta de correo institucional»: ver sección 2.
- 9.1, «No cierre la ventana ni apague el equipo durante un envío»: ver sección 2.
- 9.1, «Revise las evaluaciones antes de enviarlas»: hoy se hace dentro del sistema, con el modo de revisión de la instancia y Tests › 3 · Revisar.
- 10.1.1, «SISTEMA usa inteligencia artificial para redactar los correos»: ver sección 1.
- 10.1.3, «No inventa preguntas nuevas: solo usa las del banco cargado»: falso en Tareas (sección 3).
- 10.1.4, «Las respuestas que no pudo calificar aparecen en Requiere atención»: si la salida del modelo trae problemas, la corrección queda esperando revisión aun en modo automático (`modulos/tests/evaluar.py:345-347`), y Requiere atención la cuenta entre las correcciones por revisar (`web/public/inicio.js:52-79`).
- 10.1.5, «corrija la evaluación y comuníquelo»: con «Ajustar nota a mano» y su aviso por correo (P63).

### 12. Preguntas frecuentes

- 12.1.1, «Si, es completamente funcional en PC, celular o Tablet»: la página se adapta a pantallas angostas (P3), pero no lo probé en un celular. Resultados baja Pyodide y puede andar lento en un teléfono; no lo medí.
- 12.1.1, «No me llega la contraseña» y «La contraseña dice que es incorrecta o está vencida»: es el código de Cloudflare (P23).
- 12.1.2, «Las causas más comunes son: el archivo no está en formato CSV, no está en UTF-8»: también acepta Windows-1252.
- 12.1.2, «Cargué el CSV equivocado»: además de cargarlo de nuevo, el Historial guarda la versión anterior (P36).
- 12.1.2, «¿Cuántas preguntas necesito cargar? Al menos las suficientes para todas las semanas, sin repetir»: no hay mínimo. Las instancias se pueden crear a medida que avanza el semestre, y cada una necesita sus preguntas antes de confirmarla (`web/public/preguntas.js:687-700`).
- 12.1.3 (10.1.3), «¿Puedo elegir en qué grupo queda cada estudiante? No»: sí, con la columna Grupo antes del primer envío real (`modulos/datos/alumnos.py:54-82`).
- 12.1.3, «el estado del envío en Historial»: el Historial no registra envíos. El estado por alumno está en su ficha de Resultados y en la salida del trabajo (P5).
- 12.1.4 (10.1.4), «¿Qué pasa si intento enviar una semana ya enviada? El sistema no realizará ninguna acción»: ver 7.4.1 en la sección 7.
- 12.1.4, «Algunos correos fallaron, ¿cómo los reenvío sin duplicar al resto?»: volviendo a apretar «Enviar preguntas» en la misma instancia (P44).
- 12.1.5 (10.1.5), «¿Qué significa "Rebotado"?»: el sistema no tiene ese estado (sección 3).
- 12.1.6 (10.1.6), «Respuestas tardías no son consideradas en la revisión»: la evaluación toma toda respuesta sin leer a esa instancia, llegue cuando llegue, y una que llega después de evaluar queda para la corrida siguiente (`modulos/mail/lectura.py:139-150`; `web/public/tests.js:319-321`). Hoy el sistema no filtra respuestas tardías.
- 12.1.6, «¿Puedo cambiar la hora de cierre? No formalmente»: sí (P45).
- 12.1.6, «¿La IA corrige sola, sin que yo revise? Si»: depende del modo de la instancia. «auto» manda el feedback sin revisión y «revisar» espera al docente (`web/public/preguntas.js:1291-1299`). La plantilla de semestres nuevos trae «revisar» (`semestres/_template/configuracion.json:1`).
- 12.1.6, «¿Qué significa "X respuestas sin nota"? Son respuestas que el sistema no pudo calificar por entrega tardía u otro motivo»: son respuestas recibidas que nadie ha corregido todavía (`modulos/datos/agregaciones.py:76-77`; `web/public/ciclo.js:95`).
- 12.1.6, «Sí, en Configuración, Prompts, según permisos»: no hay permisos por persona (P34). Probar criterio está en Configuración › La IA.
- 12.1.6, «los estudiantes reciben la evaluación de su respuesta junto con su puntaje asignado y su evaluación de originalidad»: depende de lo que el semestre elija en Configuración › Semestre › Notas y correo: puntajes y nota, solo puntajes, o solo comentarios y originalidad (`web/public/datos.js:1304`).
- 12.1.6, «Un estudiante reclama por su nota [...] corrija la nota»: con «Ajustar nota a mano» (P63).
- 12.1.7 (10.1.7), «¿La IA redacta cada correo desde cero?» y «¿Por qué dos correos del mismo grupo tienen redacciones distintas?»: el correo con la pregunta es una plantilla y sale igual para todo el grupo, salvo el nombre. La variación ocurre en el feedback y en las respuestas a dudas.
- 12.1.7, «¿La IA puede inventar preguntas? No en esta versión»: sí, en Tareas.
- 12.1.8 (10.1.8), «Se desglosa en evaluaciones y dudas de alumnos»: son cinco líneas (P27).
- 12.1.8, «Revise el Historial para ver qué lo causó» y «¿Dónde veo qué se envió y cuándo? En el Historial»: el Historial registra cambios de archivos. El gasto de cada trabajo está en la columna «API» de «Últimos trabajos», en Tests y en Tareas (`web/public/comun.js:931`, `:937`), y lo enviado, en esa misma tabla y en la ficha de cada alumno.
- 12.1.9 (10.1.9), «¿Puedo ver semestres anteriores? Sí, con el selector Semestre activo»: ese selector cambia el semestre de todos. Para mirar uno anterior está el selector de Resultados (sección 6, sobre 6.4).
- 12.1.9, «¿Puedo trabajar con dos cursos a la vez? Si, cada curso debe tener su respectivo semestre»: cada instalación es de un curso, con un semestre activo para todo el equipo (`web/public/datos.js:1206-1212`), una cuenta de correo y el código del curso en el título (`web/public/comun.js:94-103`). Dos cursos necesitan dos instalaciones.
- 12.1.9, «Solicítelo al administrador con su nombre y correo autorizado»: basta el correo (P34).

### Numeración y referencias

- Hay dos secciones 11.1, Privacidad y Soporte.
- Las preguntas frecuentes 12.1.3 a 12.1.9 están numeradas 10.1.3 a 10.1.9 y repiten números de la sección 10.
- «5.4.6 Si es su primer ingreso» está entre 5.3.5 y 5.4.
- 4.3.2 remite a «5.3.1» y a «5.5»; deberían ser 4.3 y 4.5.
- 6.7 repite la tabla de 6.6.
- Erratas vistas de paso: «corroes» (1.7), «no las compara» (2.3), «dor archivos» (2.4), «cargen» (4.1), «aleactoria» (6.5.1), «ajustos» (6.7), «ocmpleta» (5.4), «Enviar las preguntar» (7.1).

### Cosas del código que el manual no debería presentar como normales

Cuatro de los problemas que había aquí ya se arreglaron: semestre sin instancias (`6c3593c`), correo repetido en alumnos.csv (`29a2b6c`), enunciado como texto (`3d3b617`) y encabezados recortados y sin BOM (`52a27dd`). Las respuestas de arriba están al día. Queda:

- La guía de instalación todavía describe el formato antiguo de preguntas, con «Semana», «Por semana» y las 15 columnas, y recomienda partir de `preguntas.example.csv` (`docs/guia_instalacion/04_primer_semestre.md:57-84`). `docs/guia_instalacion/05_mantenimiento.md:35` nombra la página «Tests semanales», que en la barra se llama «Tests».
