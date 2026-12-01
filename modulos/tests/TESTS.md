# Módulo `tests`

El flujo de los Tests Semanales: mandar la pregunta de la semana, evaluar lo
que responden los alumnos y resumir cómo le fue al curso.

## Qué hace y qué no

**Sí:** decidir a quién le toca qué pregunta según su grupo, armar el correo,
interpretar la evaluación que devuelve el modelo y coordinar el registro.

**No:** hablar SMTP/IMAP (eso es `mail`), llamar a la API (eso es `ia`), ni
escribir CSV a mano (eso es `datos`). Este módulo **sí** puede importar a los
tres: es un flujo, y orquestar es justamente su trabajo.

## Los pasos

| Archivo | Qué hace |
|---|---|
| `enviar.py` | Manda la pregunta de la semana a quien todavía no la tiene |
| `evaluar.py` | Lee las respuestas del buzón, las evalúa y devuelve el feedback |
| `feedback.py` | Manda las correcciones que el docente aprobó en Tests › Revisar |
| `resumen.py` | Resume cómo le fue al curso esa semana |
| `chequeo.py` | Dice qué pasaría al evaluar, **sin enviar nada** |
| `tardias.py` | Lista las respuestas que llegaron después del cierre, **sin enviar nada** |
| `tutoria.py` | Responde las dudas del alumno sobre su corrección. **No cambia la nota.** |
| `reconstruir.py` | Rearma el historial leyendo el buzón, cuando el registro local se perdió |
| `experimento.py` | Reevalúa respuestas viejas con otro prompt, para comparar. **No manda nada** |

Auxiliares: `preguntas.py` (lee `preguntas.csv`), `storage.py` (el formato
viejo, en retirada), `ia_prompts.py` (los prompts de este flujo),
`correccion.py` (lee la corrección y calcula la nota, ver abajo),
`corregir_rubrica.py` (corrige con las rúbricas aprobadas; lo usan `evaluar` y
`probar_rubrica`), `decisiones.py` (lo que decidió el docente en la revisión),
`respuestas.py` (con qué se reconoce en el buzón una respuesta a la instancia),
`buzon.py` (de qué alumno es cada correo y qué quedó fuera de la evaluación),
`asignados.py` (lo que el equipo asignó a mano en la página, y las direcciones
que valen para todo el semestre),
`config.py` (proxy al config del subproyecto, donde está el `.env`).

## La corrección y la nota

Hay dos formatos de corrección y `correccion.py` los distingue por el
contenido. En el viejo (2026-2 y anteriores) el modelo escribe un HTML con
`NOTA FINAL`, y esa es la nota. En el nuevo el prompt pide JSON: el modelo
devuelve el puntaje de cada pregunta (0; 0,5; 1; 2 o 3) y no escribe nota. El
código valida cada puntaje, calcula el logro (puntos sobre el máximo) y lo pasa
por la escala del semestre (`escala_notas.json`, `modulos/escala.py`). Un
puntaje fuera de la rúbrica deja la corrección sin nota y por revisar: no sale
ningún correo con ella.

`ia_prompts.py` pide `json_mode` a la API solo cuando el prompt dice «JSON».
Un semestre con el prompt viejo sigue igual que siempre.

`correo_muestra` (configuracion.json) decide qué números ve el alumno:
`nota`, `puntajes` o `nada`. La nota se registra igual en los tres casos.
El equipo docente ve siempre la corrección completa (`texto_docente`).

La escala se cambia desde Configuración › Semestre › Notas y correo, con el trabajo
`datos.escala` (modulos/datos/DATOS.md). Las notas de Tests ya registradas se
recalculan con la escala nueva; cada evaluación queda con la escala con que se
calculó (`escala=` en Versiones).

`web/public/correccion.js` es la gemela para la página y
`pruebas/correccion.py` compara las dos sobre los mismos casos.

## Corregir con rúbrica

Con `"correccion": "rubrica"` en `configuracion.json` (sin la clave, `pauta`),
`evaluar` corrige con las rúbricas que generó `rubrica.py` y aprobó el
docente. Lo resuelve `corregir_rubrica.preparar` al empezar la corrida, por
instancia: la rúbrica se usa solo si todas las preguntas que recibió cada grupo
tienen la suya aprobada (o editada) y al día con la pregunta, la pauta y
`criterios.json`. Si falta una, la instancia no se corrige: no se lee el buzón,
no sale nada, el trabajo termina fallido y la salida dice qué falta y que se
aprueba en Configuración › Tests › Rúbricas. Inicio lo muestra en «Requiere
atención». No hay respaldo con la pauta. `chequeo` dice con qué se va a
corregir y si la instancia está frenada.

El modelo pone un nivel de 1 a 5 y un racional por criterio que aplica, en una
llamada por pregunta. La nota la calcula el código: cada nivel vale 0, 1, 2, 3
o 3 sobre 3 (o los `puntajes` de `criterios.json`, si los trae), el logro de
una pregunta es el promedio en sus criterios que van a la nota y el de la
corrección, el promedio de las preguntas. Un criterio que no aplica a esa
pregunta no se evalúa ni cuenta. La originalidad sale del criterio
`originalidad`: con nivel medio bajo 2,5 es Baja, de 2,5 a menos de 3,5 Media,
y de 3,5 en adelante Alta. El detalle está en `correccion.py`.

Si el modelo no da una evaluación válida en sus dos intentos, esa respuesta
cuenta como un error del modelo, igual que con la pauta: queda sin leer en el
buzón y se corrige en la corrida siguiente.

El resultado sigue el mismo camino que una corrección con la pauta: evento
`correccion` (con `metodo=` en el Detalle y los niveles en EvaluacionIA),
Tests › Revisar (el docente cambia niveles y racionales, y la nota se
recalcula), feedback, `notas.csv`, sábana (`MetodoCorreccion`,
`NivelesRubrica`) y tutoría. En el correo sale cada criterio que aplica con su
nombre, el nivel si `correo_muestra` muestra números, y el racional; con `nota`,
además la `NOTA FINAL`.

## Revisar antes de enviar

Cada instancia dice si sus correcciones esperan al docente: la columna
`Revision` de `preguntas.csv`, con `revisar` o `auto`. Una fila sin valor toma
la clave `revision` de `configuracion.json`, y sin ese archivo es automático
(2026-2 no tiene la columna). Un valor que no se entiende cuenta como
`revisar`. Lo resuelve `configuracion.modo_de` (`modulos/semestre`).

`evaluar.py`, `feedback.py` y `chequeo.py` leen el modo de la instancia al
correr, también el evaluar programado al cierre, que no lleva modo en sus
argumentos. En `revisar` la corrección queda con `modo=revisar` y sin nota
hasta que el docente la aprueba y sale el correo; en `auto` la nota cuenta
cuando sale el correo. Si la instancia pasa a automático, lo que se corrija
desde entonces sale solo. Lo corregido antes sigue esperando en Revisar, y el
reintento automático no lo manda.

La clave `horario` de `configuracion.json` (con qué Envío y Cierre parte una
instancia nueva) la usa solo la página; acá se ignora. Lo que corre es lo que
quedó en `Envio` y `Cierre` al confirmar.

## Cómo se ejecuta

Desde la raíz del proyecto:

```
python -m modulos.tests.chequeo 4        # no manda nada
python -m modulos.tests.enviar 4
python -m modulos.tests.evaluar 4
python -m modulos.tests.resumen 4
python -m modulos.tests.experimento --prompt candidato.md -n 20
```

La app invoca exactamente estos mismos comandos como subprocesos, así que
correrlos a mano o desde la interfaz hace lo mismo.

## Las respuestas que quedan fuera

`evaluar` toma las respuestas sin leer. Dos casos quedaban fuera sin aviso: la
que alguien abrió en Gmail antes de evaluar, y la que no calza con ningún
alumno (escribió desde otra dirección sin responder el hilo). `buzon.py` busca
además las leídas que responden por hilo al envío de la instancia (solo por
In-Reply-To y References, con el buzón en solo lectura) y descarta las ya
registradas en el log, las dudas sobre el feedback y las de alumnos que ya
tienen su respuesta.

De esas leídas, la que responde al hilo de la pregunta que se le mandó a ese
alumno en esa instancia (su In-Reply-To o su References trae el Message-ID de
ese envío) se evalúa sola, como una sin leer. Si la escribió otro alumno desde
su propia dirección, queda fuera con el alumno del hilo: no se adivina de quién
es. Las demás leídas, junto con las sin alumno, van a
`tests_semanales/cache/fuera_<id>.json` y a la salida del trabajo, con nombre.
Lo escriben `evaluar` (también al simular) y `chequeo`. Una leída evaluada deja
su Message-ID en el log, y la corrida siguiente no la vuelve a tomar.

En Tests › Evaluar respuestas, «Respuestas fuera de la evaluación»
(`web/public/fuera.js`) las muestra y deja asignar cada una a un alumno, o
marcarla «No es de un alumno». Eso queda en
`tests_semanales/data/correos_asignados.csv` (Instancia, MessageId, Remitente,
Alumno), y lo asignado entra en la evaluación siguiente, leído o no. Si la
dirección no es de ningún alumno (ni en alumnos.csv ni ya asignada), la página
agrega una fila `semestre,,<dirección>,<alumno>`: desde ahí esa dirección es de
ese alumno en todas las instancias (`asignados.alias()`, después del hilo y de
alumnos.csv). El panel lista esas direcciones y «Deshacer» borra la fila; lo ya
evaluado no cambia. La tutoría no se toca: nada de esto marca ni desmarca
correos.

## Las respuestas tardías

Una respuesta es tardía si su fecha (el encabezado Date) es posterior al Cierre
de la instancia y su alumno todavía no tiene corrección. Cuenta la primera: si
el alumno manda otra, espera con ella. Si respondió a tiempo, lo que mande
después del cierre es una respuesta repetida y recibe el aviso de duplicado,
como siempre. El formato antiguo (columna Semana) no tiene Cierre y nada es
tardío.

La evaluación regular, también la programada al cierre, no las corrige ni las
marca leídas. `tardias.py` las deja en `tests_semanales/cache/tardias_<id>.json`
(alumno, hora de llegada, cuánto tarde); lo escriben `evaluar`, `chequeo` y
`python -m modulos.tests.tardias [instancia]`, que revisa las instancias
cerradas sin tocar el buzón. El sitio pide ese trabajo (`tests.tardias`) una
vez al día, a la hora de la tutoría.

En Tests › Evaluar respuestas, «Respuestas tardías» (`web/public/tardias.js`)
las lista. «Corregir ahora» pide `evaluar --tardias --solo ...`, que corrige
solo esas; «Programar» pide el mismo trabajo con `a_las`, y la fila lo muestra
con «Cancelar»; «No corregir» escribe `tests_semanales/data/tardias.csv`
(Instancia, Alumno, Decision) y se deshace ahí mismo. Elegir a un alumno a mano
manda sobre «No corregir». La respuesta corregida queda en el log con
`tardia; atraso_min=N` en el Detalle (`datos.log.es_tardia`).

## La tutoría

El alumno recibe su nota y escribe de vuelta preguntando por qué. Eso no es una
respuesta atrasada y no debe tratarse como tal: se reconoce porque su
`In-Reply-To` apunta al Message-ID de una evaluación o una tutoría nuestra.

Por eso `evaluar` guarda el Message-ID del feedback que envía. Antes lo
generaba y lo descartaba, y sin ese ancla una repregunta era indistinguible de
una respuesta fuera de plazo: el alumno recibía un "ya respondiste, no se te
puede evaluar en una segunda ocasión" y su texto se perdía.

`evaluar` detecta esos correos y los deja **sin leer** para que los recoja
`tutoria`, que corre aparte y cuando uno quiera.

Reglas que no hay que romper al tocarlo:

- **La nota no se modifica nunca.** El prompt lo prohíbe explícitamente y el
  flujo no llama a `notas.registrar_nota`. Si alguna vez se quisiera permitir
  recorregir, es otra funcionalidad y merece su propio comando.
- Se corta a `MAX_RONDAS` (4) vueltas por alumno y semana, para que una duda no
  se convierta en una negociación indefinida. Cada semestre lo cambia con
  `limite_respuestas_tutoria` en `configuracion.json` (de 1 a 20), que la
  página llama «Límite de respuestas por conversación»; vale también para
  Tareas.
- Lo que no responde queda sin leer y en el log como `espera`, con el motivo:
  el sitio lo muestra en Tests › Responder dudas como «espera a una persona». Ese
  evento no lleva `Ronda` ni entra al historial del modelo.
- El modelo recibe la pregunta, la pauta, lo que respondió el alumno, la
  corrección que se le mandó y el historial. Sin ese contexto no puede explicar
  por qué le faltó puntaje.

## El ensayo de prompts

`experimento.py` contesta una pregunta que antes había que responder a ojo: si
se cambia el prompt de evaluación, ¿cómo se mueve lo que el modelo califica?

Toma N respuestas al azar entre las que ya tienen nota, las vuelve a pasar por
el modelo con un prompt candidato y compara casilla por casilla contra la nota
y la originalidad que propuso el modelo en su momento (`NotaAntes`). Si el
docente la cambió en la revisión o con un ajuste, la nota que quedó va al lado,
en `NotaFinal`. Las casillas que el docente corrigió a mano no entran en la
muestra. La muestra sale del mismo
`reportes.panel()` que alimenta los gráficos, así que "lo que se evaluó"
significa lo mismo acá que allá.

El muestreo va con semilla. Dos corridas con la misma semilla eligen las mismas
respuestas, que es lo que permite comparar dos prompts entre sí en vez de
comparar dos muestras distintas.

Las tres cosas que no hace, y que conviene dejar así:

- **No manda correos.** El alumno ya recibió su feedback; esto es un ensayo.
- **No toca `notas.csv`.** La nota comunicada es la que vale.
- **No escribe en el log.** El log es la historia del curso, y una prueba de
  laboratorio no es un evento del curso. El resultado va a un CSV propio,
  `experimento_<fecha>.csv`, en la carpeta de datos del semestre.

El prompt candidato se le pasa como archivo y llega a `evaluar_respuesta()` por
el parámetro `plantilla`. El archivo del semestre no se toca: la evaluación real
sigue usando el de siempre hasta que alguien lo edite a mano.

Si el prompt candidato no pide JSON y no menciona `NOTA FINAL:` ni
`ORIGINALIDAD:`, avisa antes de empezar. Sin esas etiquetas
`extraer_nota_y_originalidad` no encuentra nada y la comparación sale vacía
después de haber gastado la API. Con un prompt JSON la nota nueva la calcula
el código con la escala del semestre, igual que al corregir.

## Grupos

Los grupos del semestre salen de `configuracion.json`, clave `grupos`: la
lista de nombres, en orden (`modulos/semestre/configuracion.py`). El grupo 3
se escribe `g3` en la columna Grupo de `alumnos.csv` y sus preguntas van en
las columnas `G3 P1`, `G3 Pauta P1`… de `preguntas.csv`. Un grupo sin esas
columnas, o con ellas vacías en una instancia, recibe la versión del primero
(`SemanaInfo.para_grupo`). Sin la clave rigen los dos de antes, `control` y
`tratamiento`, con sus columnas `Control P1` y `Tratamiento P1`. Con la
clave, un archivo con esas columnas y sin las de `G1` (el ejemplo de la
plantilla) se lee con Control como `G1` y Tratamiento como `G2`
(`configuracion.cabecera_con_grupos`); la página lo guarda así.

## Cuidado

**`enviar` y `evaluar` mandan correos reales.** Para probar, usar `--dry-run` o
las pruebas de `pruebas/`, que mockean SMTP e IMAP.

Al evaluar, la nota se guarda **apenas se corrige a cada alumno**, no al final.
Es a propósito: si el proceso muere a mitad, el correo ya salió y la API ya se
gastó, así que perder esa nota obligaría a repetir todo. Si cambias eso, se
pierde esa garantía.

Para decidir a quién enviar se cruzan los dos esquemas de datos: basta que uno
diga "ya se envió" para no reenviar. Es deliberadamente conservador — un correo
repetido al alumno es peor que un envío de menos.
