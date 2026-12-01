# Módulo `tareas`

El flujo de las Tareas de código: a partir del HTML que entrega cada grupo,
genera **una pregunta distinta por integrante** sobre la parte del trabajo que
le tocó, se la envía, recolecta la respuesta y la corrige.

La pregunta es personalizada a propósito: así un alumno no puede responder
copiándole a un compañero, porque a cada uno le preguntan por otro fragmento.

## Qué hace y qué no

**Sí:** limpiar el HTML entregado, extraer el código y la tabla de roles, armar
el prompt que genera las preguntas, emparejar nombres con correos y coordinar
el registro.

**No:** hablar SMTP/IMAP, llamar a la API ni escribir CSV a mano. Como flujo,
sí importa a `mail`, `ia` y `datos`.

## Los pasos

| Archivo | Qué hace |
|---|---|
| `chequeo.py` | Dice qué pasaría al generar, sin llamar al modelo |
| `generar.py` | Lee los HTML y genera pregunta + pauta por integrante |
| `enviar.py` | Manda cada pregunta a su alumno |
| `recolectar.py` | Busca las respuestas en el buzón, por Message-ID |
| `corregir.py` | Corrige y manda el feedback |

Auxiliares: `limpieza_html.py` (extrae secciones del entregable),
`alumnos.py` (empareja nombres del HTML con correos del roster),
`storage.py` (el `feedback_T*.csv`), `asignacion.py` (qué pregunta le toca a
cada uno cuando el grupo no declaró roles), `ia_prompts.py`, `config.py`.

## Cómo se ejecuta

Desde la raíz del proyecto:

```
python -m modulos.tareas.chequeo T1
python -m modulos.tareas.generar T1
python -m modulos.tareas.enviar T1 --minutos 25
python -m modulos.tareas.recolectar T1
python -m modulos.tareas.corregir T1 --no-enviar
python -m modulos.tareas.feedback T1
```

`enviar` calcula el plazo al empezar (o desde `--desde`, la hora de un envío
programado) y lo escribe en el correo a través de `{plazo}` y `{minutos}` en
`correo_pregunta.md`. También lo guarda por alumno en `feedback_<T>.csv`, y con
eso `recolectar` avisa quién respondió tarde y `corregir` lo deja fuera salvo
que se lo elija con `--solo` (con `--sin-tarde` queda fuera igual). `recolectar`
también acepta `--solo`, para buscar solo las respuestas de un envío a un grupo
chico. "Hasta las 10:25" incluye todo ese minuto.

Una nota cuenta cuando sale el correo con el feedback. `corregir` deja la
propuesta del modelo en el log (evento `correccion`, con el JSON completo),
marca `Corregido` en `notas.csv` y copia nota, comentario, marca de IA y
justificación a `feedback_<T>.csv`, con `feedback_pendiente`. Sin
`--no-enviar` manda el correo enseguida; con `--no-enviar` la corrección espera
revisión. En la página se leen y se editan, y `feedback` manda lo que quedó
escrito. Quien manda (`corregir` o `feedback`), después de que el correo sale,
registra el evento `evaluacion` (Message-ID, nota y comentario enviados; en
`Detalle`, quién lo revisó y qué cambió) y recién entonces la nota. La marca
de IA y la justificación nunca van al correo del alumno.

El correo con la corrección responde al de la pregunta (`In-Reply-To` y
`References`) con el mismo asunto y «Re: », para que quede en el hilo de la
pregunta y la respuesta. El Message-ID sale del último `envio` del log, que
no se pierde si `feedback_<T>.csv` no se guardó; si el log no lo tiene, de la
columna `message_id`. Tras una segunda oportunidad responde a esa pregunta,
con su asunto. Sin ninguno de los dos sale aparte, como «Revisión de tu
respuesta».

`feedback` decide con el log quién espera su correo (la última `correccion`
sin `evaluacion` posterior), porque `feedback_<T>.csv` lo escriben también la
página y puede quedar atrasado: no reenvía lo que el log dice que salió y copia
al CSV la corrección que el log tiene y el CSV no. Las filas de 2026-2 no
tienen `correccion`; para esas decide `feedback_pendiente`, salvo que el log ya
tenga su evento `feedback` de entonces.

La nota que cuenta es la de `notas.csv`: la leen Resultados, la sábana, el
reporte y la segunda oportunidad. La columna `nota` de `feedback_<T>.csv` es la
propuesta mientras espera revisión y, después, la que salió en el correo. Si
un trabajo manda correos y su `feedback_<T>.csv` no se guarda (otro lo cambió
en la nube mientras corría y el etag lo rechazó), la fila queda sin nota ni
comentario aunque el alumno los recibió. `corregir` y `feedback` la completan
al empezar con la nota y el comentario de su `evaluacion` con Message-ID, sin
pisar lo que alguien escribió. En la T2 de 2026-2 quedaron 28 filas sin nota
ni comentario; son de antes del Message-ID y se quedan como están: su nota
está en `notas.csv` y su comentario, en el `EvaluacionIA` de su `evaluacion`
en el log.

El correo de quien no calzó con la lista de alumnos se elige en el chequeo de
la página y queda en `entregas/<T>/correos_<T>.csv`; generar y enviar lo leen
de ahí. El chequeo también avisa a quien aparece en dos entregas, que recibe
una sola pregunta.

Un correo repetido en `alumnos.csv` cuenta una vez, con la última fila, como
en Tests: el chequeo y generar lo avisan, el roster no lo cuenta dos veces y
el nombre incompleto de la tabla de roles calza con esa persona (antes
calzaba con «dos» y quedaba sin correo). Si igual quedan dos filas de
`feedback_<T>.csv` con el mismo correo, el alumno recibe una pregunta
(`enviar`), se toma una respuesta (`recolectar`), se corrige una vez con la
fila de la pregunta que salió (`corregir`) y le llega un feedback (`feedback`).

Quien ya tiene su fila en `feedback_<T>.csv` con un correo (por ejemplo, porque
se emparejó a mano ahí) no sale sin correo: el chequeo toma ese correo y dice
que ya estaba en `feedback_<T>.csv`. La fila se busca en la misma entrega, por
el mismo nombre sin tildes ni mayúsculas, por uno parecido (el criterio de la
lista de alumnos) o, si falta un solo integrante y sobra una sola fila con un
correo que nadie del grupo usa, por descarte. Lo elegido en `correos_<T>.csv`
le gana a todo eso.

## Lo que llega de U-Cursos

La descarga es un zip con un comprimido por alumno adentro. Cada uno trae el
HTML renderizado, el `.Rmd`, los datos y a veces basura de macOS, y varios
grupos entregan su HTML con el mismo nombre. De eso se encarga
`web/public/datos.js` al subir el zip, con las mismas reglas que
`desempacar.py`: entra a los comprimidos anidados, prefija cada archivo
con el nombre del grupo para que no se pisen, guarda el `.Rmd` con el mismo
nombre base que su HTML y omite el enunciado que algunos grupos incluyen. Lo
que no reconoce lo informa en pantalla.

Algunos alumnos entregan `.rar`. No hay lector de rar en la biblioteca estándar,
así que se usa el `tar` de Windows, que trae libarchive y lee RAR4 y RAR5 sin
instalar nada. Va por ruta explícita a `System32`: si el PATH tiene primero el
`tar` de Git Bash, ese es GNU tar y no abre rar. En Linux se usa `bsdtar` (el
motor lo instala con `libarchive-tools`), y si no está, `unar` o `unrar`; si no
hay ninguno, la entrega se reporta en vez de perderse.

El navegador no abre `.rar`, así que la página los sube tal cual, con el nombre
que tendrá su HTML (`Grupo3.rar` → `Grupo3.html`). Los abre el chequeo (y
generar, si no hubo chequeo) con `desempacar_rars`; un `.rar` cuyo HTML ya
existe no se vuelve a abrir.

## Cuando el entregable no viene como se espera

En T1 de 2026-2, cuatro de trece entregas no calzaban con el template, y por eso
el paso 1 revisa antes de llamar al modelo.

Los ids de sección que genera RMarkdown dependen del encabezado que escribió el
grupo, así que `pregunta-1` no siempre existe: apareció como `desarrollo-p1`,
como `p1`, y hubo un grupo que reemplazó los títulos por los suyos. Se prueban
las tres formas, y cuando no hay ancla para la pregunta 1 se corta desde el
inicio del desarrollo.

La tabla de roles se busca por su caption, pero el caption también aparece
dentro del bloque de código cuando el grupo entrega con `echo=TRUE`. Buscando
desde la primera ocurrencia se agarra la tabla anterior, que es cualquier tabla
de resultados; por eso se recorren las ocurrencias desde la última y se valida
que la tabla encontrada tenga cara de tabla de roles antes de aceptarla.

Un grupo puede no llenar la tabla y dejar `Integrante 1`, o dejar una fila
`Null`. Los nombres del template se descartan uno a uno, sin botar al resto del
grupo. Cuando ninguno sirve, los integrantes salen del campo `author` del
documento, que RMarkdown deja en un `<meta>` del HTML.

También pasa que el HTML se renderizó antes de escribir el código y queda con
los comentarios del template mientras el trabajo está en el `.Rmd` de al lado.
Si el `.Rmd` trae más contenido, se usa ese.

Una entrega se salta, sin gastar API, cuando no se pudo recortar ninguna de las
cuatro preguntas, cuando suma menos de 8.000 caracteres, o cuando no hay forma
de saber quiénes son los integrantes. El mínimo es `tareas_minimo_caracteres`
de `configuracion.json` (de 0 a 100000; con 0 no se mira el largo), que se
cambia en Configuración › Tareas › Escala y tolerancias. Ahí mismo está
`tareas_atraso_tolerado`: los minutos que un envío programado puede atrasarse y
seguir contando el plazo desde la hora programada (5 por defecto, de 0 a 60).

## Antes de gastar la API

`chequeo` recorre las entregas y deja en pantalla lo mismo que haría `generar`,
pero sin llamar al modelo: cuánto se recortó de cada pregunta, de dónde salieron
los integrantes, quién no resuelve a un correo y con qué candidatos, qué se va a
saltar y por qué, y quién del roster queda sin pregunta. Como no cuesta nada, se
puede correr las veces que haga falta mientras se arreglan las entregas.

Ese mismo informe es lo primero que muestra la pestaña 1 de la app, antes del
botón de generar. El cálculo vive acá y la app solo lo dibuja, así que la
terminal y la pantalla no pueden discrepar.

En el listado de quién queda sin pregunta cae también el equipo docente, si está
en el roster. Hay que leer la lista, no contarla.

## Preguntas cuando no se sabe quién hizo qué

Sin tabla de roles no hay cómo saber qué le tocó a cada uno. En vez de dejar al
grupo sin preguntas, el flujo reparte P1 a P4 entre los integrantes y le indica
al modelo sobre cuál interrogar a cada uno. El reparto lo decide el flujo y no
el modelo, con el nombre del archivo como semilla, así que dos corridas sobre la
misma entrega asignan lo mismo.

Lo mismo corre para quien declaró solo interpretación o redacción en las cuatro
preguntas y quedaría sin nada que responder: se le asigna una pregunta en una
segunda pasada.

Lo que salga del sorteo se puede cambiar desde la pestaña 1, con un selector por integrante, y queda guardado en
`entregas/<TAREA>/asignacion_<TAREA>.csv`. `generar` lee ese archivo y lo pone
encima del sorteo: manda lo que esté ahí, y lo que no esté se reparte como
siempre. Un valor que no sea P1 a P4 se ignora y queda el sorteo. El archivo
aparece solo cuando alguien tocó la asignación, así que no existir es lo
normal.

## Cuidado

**`paso2` y `paso4` mandan correos reales.** Ambos aceptan `--dry-run`.

El emparejamiento de nombres del paso 1 usa similitud de texto y **se equivoca**
con nombres parecidos: ya pasó con dos alumnos que compartían el primer nombre.
Cuando no encuentra coincidencia clara lo deja en blanco y hay que resolverlo a
mano en el CSV antes del paso 2. No conviene bajarle el umbral para que "acierte
más": es peor mandarle la pregunta al alumno equivocado que dejarla pendiente.

Sobre el umbral hay una excepción que sí es segura. El caso más común es que el
alumno firme con su nombre y un apellido mientras el roster trae dos, lo que
deja la similitud entre 0,72 y 0,81: nueve de treinta y cinco en T1. Esos se
aceptan por contención, no por parecido: todos los tokens del nombre escrito
tienen que estar en el del roster, tienen que ser al menos dos, y ningún otro
alumno puede cumplir lo mismo. Pedir dos tokens deja fuera el apellido suelto,
que es justo donde el emparejamiento se equivoca, y la unicidad evita elegir
entre dos alumnos que comparten el primer nombre. En T1 quedó a mano un grupo
que firmó solo con apellidos, y uno de esos apellidos lo tenían dos alumnos
distintos.

La contención vale también al revés: la tabla trae nombre y dos apellidos y el
roster nombre y uno. Ahí se pide además que el primer nombre sea el mismo, y la
misma unicidad: si dos alumnos del roster caben en el nombre de la tabla, queda
a mano.

## Lo que se revisa después de generar

La tabla de roles la lee el código (`partes_declaradas`) y al modelo le llega
ya leída, como la lista de preguntas donde cada integrante declaró código. Con
el HTML de la tabla, el modelo a veces tomaba "Transformaciones" como P1 y
corría las columnas. Si igual devuelve una parte que el integrante no declaró,
se rehace una vez ofreciéndole sus partes; si sigue fuera, queda en `aviso`.

Las citas de código se comparan con el HTML y el .Rmd de la entrega: lo que va
entre comillas invertidas o en `<code>`, lo que tiene forma de código fuera de ellas
(`base_limpia`, `ll.sg2s`, `myparam[3]`) y la lista `codigo_citado` que pide el
prompt de `_template`. Una cita que no está en la entrega rehace la pregunta una
vez, y si sigue, queda en `aviso`. Al rehacer cualquiera de las dos, el modelo
recibe las preguntas que ya tiene el resto del grupo. Las preguntas con aviso se
listan al final de la salida de generar, y la página las deja abiertas en la
revisión antes de enviar.

El mismo HTML subido dos veces (o por dos integrantes) se genera una sola vez;
el chequeo lo muestra.

## Lo que se revisa al recolectar

`recolectar` mira todos los correos del alumno en el hilo. Los que llegaron
dentro del plazo se corrigen juntos, separados por una línea, y el plazo se mide
con el primero; los que llegaron después quedan fuera y anotados en `aviso`. Un
correo que trae solo la cita de la pregunta cuenta como vacío: el alumno sigue
sin respuesta, igual que con un correo en blanco. También quedan en `aviso` la
respuesta desde otra dirección (se acepta igual) y los adjuntos, que no se leen.

`enviar` no manda nada si `correo_pregunta.md` no usa `{plazo}` y trae una fecha
u hora escrita a mano que no es la de este envío.
