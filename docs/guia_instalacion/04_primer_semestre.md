# 4. Primer semestre

Todo lo de esta página se hace en el sitio, con la sesión iniciada (página 3, sección 3.13). La página «Configuración» tiene arriba el semestre activo y, debajo, pestañas agrupadas: «Tests» (Alumnos, Preguntas, Corrección y, si el semestre corrige con rúbrica, Rúbricas), «Tareas» (Entregas, Feedback, Contexto), «IA» (Prompts, Probar criterio si el semestre corrige con pauta, Parámetros), «Semestre» (Notas y correo) y «Registro» (Historial). El instalador y esta guía nombran cada pestaña con esa ruta, por ejemplo Configuración › IA › Parámetros. Las pestañas de lo que no marcó en el cuestionario no aparecen: sin Tareas no está el grupo «Tareas», y sin Tests el grupo de Alumnos se llama «Semestre» y no están Preguntas ni Notas y correo.

## 4.1 Revisar los parámetros

Los parámetros valen para todos los semestres. Conviene fijarlos antes del primer envío, incluso del primer envío simulado.

1. Abra «Configuración» y la pestaña «Parámetros» (grupo «IA»).
2. **Grupos.** El interruptor «Repartir a los alumnos en grupos» viene activado si en el cuestionario marcó el experimento. Con él, cada alumno queda al azar en uno de los grupos del semestre y recibe la versión de la pregunta de su grupo. Debajo, en «Grupos de» y el nombre del semestre, se elige cuántos grupos son (de 1 a 50) y cómo se llaman. Si el curso va a mandar la misma pregunta a todos, apague el interruptor y haga clic en «Guardar» de esa sección. Decídalo ahora: el primer envío real asigna los grupos, y el grupo de un alumno no cambia después. La simulación solo dice a cuántos alumnos les asignaría grupo.
3. **Tutoría automática.** El interruptor «Responder dudas todos los días» viene desactivado, salvo que en el cuestionario haya elegido que la tutoría responda automáticamente. Activado, cada día a la hora del campo «Hora» (hora de Santiago; 18:00 si no la cambió) el sistema responde por correo las dudas de los alumnos sobre su corrección, de Tests y, si el curso usa Tareas, también sobre el feedback de cada tarea. Déjelo desactivado hasta terminar la sección 4.8.
4. **Modelo.** Por defecto, `gpt-5.4-mini`. El campo sugiere una lista de modelos conocidos. Si el instalador avisó que la cuenta no tiene ese modelo, elija o escriba otro que su cuenta de OpenAI tenga disponible y haga clic en «Guardar».
5. **Precios de la API.** Sin precios, la página Inicio muestra el consumo en tokens. Para verlo en dólares, escriba los precios del modelo en US$ por millón de tokens, como los publica OpenAI, y haga clic en «Guardar».

## 4.2 Crear el semestre

1. Abra «Configuración». Sin semestres, la página muestra «Todavía no hay ningún semestre: crea el primero.» y la sección «Nuevo semestre…» abierta.
2. En «Identificador (ej. 2027-1)» escriba el semestre, por ejemplo `2027-1`. Admite letras, números, punto y guion.
3. Haga clic en «Crear y activar». El sitio copia la plantilla y deja ese semestre activo para todo el equipo.
4. Arriba aparece «Semestre activo» con `2027-1` y el aviso «⚠ falta la lista de alumnos», que se resuelve en la sección siguiente. Las preguntas no tienen aviso: el semestre nuevo trae un `preguntas.csv` vacío, solo con los nombres de las columnas.

Para probar el sistema sin tocar el semestre real, puede crear antes un semestre `prueba` con una lista de alumnos que tenga solo su correo, hacer en él las secciones 4.3 a 4.8, y después crear `2027-1` con «Nuevo semestre…» (como ya hay un semestre activo, el sitio pide confirmar el cambio). Cada semestre es independiente; el que está activo es el que usan los envíos.

## 4.3 Cargar la lista de alumnos

### El archivo

La lista es un archivo `alumnos.csv`: la primera fila tiene los nombres de las columnas, `Nombre` y `Correo`, escritos así, y después va un alumno por fila. Las columnas pueden ir separadas por coma o por punto y coma.

```
Nombre,Correo
Ana Pérez Soto,ana.perez@ejemplo.cl
Bruno Díaz Rojas,bruno.diaz@ejemplo.cl
Carla Muñoz Vega,carla.munoz@ejemplo.cl
```

Hay dos columnas opcionales. `Grupo` no hace falta: con los grupos activados, el sistema la llena con el número de su grupo (`g1`, `g2`…) en el primer envío real. `CorreosAlternativos` sirve para alumnos que responden desde otra cuenta; lleva esas otras direcciones separadas por punto y coma.

Ármelo en Excel o en Google Sheets:

1. En una hoja nueva, escriba `Nombre` en A1 y `Correo` en B1, y pegue debajo la lista del curso.
2. Guárdela como CSV. En Excel: «Archivo», «Guardar como» y, en el tipo de archivo, «CSV UTF-8 (delimitado por comas)» o «CSV (delimitado por comas)». En Google Sheets: «Archivo», «Descargar», «Valores separados por comas (.csv)».

Excel en español guarda el CSV separado por punto y coma, y el tipo «CSV (delimitado por comas)» lo guarda con la codificación antigua de Windows. El sitio y el motor leen las dos formas y conservan las tildes y las eñes.

### Subirlo

1. En «Configuración», abra la pestaña «Alumnos». Sin lista, muestra «Archivo no encontrado: alumnos.csv» y el botón «Subir alumnos.csv».
2. Haga clic en «Subir alumnos.csv» y elija el archivo.
3. Aparece la tabla con el aviso «Cargado desde tu archivo. Revísalo y guarda para aplicarlo.» Revise que haya dos columnas, Nombre y Correo, y que la cantidad de filas del pie («N filas · 2 columnas · alumnos.csv») sea la del curso.
4. Haga clic en «Guardar cambios». Aparece «Guardado.» y, unos segundos después, «Guardado. Los resultados ya muestran los cambios.»

Para cambios posteriores, la misma pestaña permite editar cada celda, agregar una fila («+ Agregar fila»), quitarla (la × al final de la fila) o reemplazar la lista completa («Reemplazar con un CSV…»). Cada cambio se aplica con «Guardar cambios».

## 4.4 Cargar las preguntas

Las preguntas se organizan por instancias: cada test, control o evaluación es una instancia con sus preguntas, su hora de envío y su cierre. No hace falta cargar todo el semestre al comienzo; las instancias se pueden crear a medida que avanza el curso.

1. En «Configuración», abra la pestaña «Preguntas». En un semestre nuevo dice «Todavía no hay instancias. Crea la primera con «+ Nueva instancia».»
2. Haga clic en «+ Nueva instancia». Queda en borrador. Complete:
   - «Tipo» (Control, Test, Evaluación u otro texto) y el número. Juntos forman el nombre que ven los alumnos, por ejemplo «Control 1».
   - «Tema»: va en el asunto y en el correo.
   - «Envío» y «Cierre», en hora de Santiago. El cierre es la fecha de entrega que lee el alumno y la hora en que el sistema evalúa.
   - Cada pregunta, con su «Pauta (solo la ve la IA)», que dice qué se espera de la respuesta. El editor avisa si falta una pauta. Son de una a tres por instancia; si el curso usa más, suba «Preguntas por test» en Configuración › Semestre › Notas y correo (hasta 9). Con grupos, «Distinta por grupo» permite escribir la versión de cada grupo; el que no tiene la suya recibe la del primero.
   - «Revisar las correcciones antes de enviarlas». Activado, cada corrección espera en Tests › Revisar hasta que alguien del equipo la envíe. La primera instancia del semestre parte con la revisión activada; déjela así en el primer ciclo.
3. «Vista previa del correo» muestra el correo tal como le llegará al alumno.
4. Deje la instancia en borrador hasta terminar la sección 4.6. En borrador se puede simular el envío, pero no sale ningún correo.

Para preparar varias instancias en una planilla, la vista «Tabla completa» tiene «Descargar CSV» y «Reemplazar con un CSV…». El manual describe las columnas en «CSV de preguntas». El archivo `preguntas.example.csv` de la plantilla está en el formato antiguo, por semanas: no lo use en un semestre nuevo.

Con alumnos y preguntas cargados, el aviso de arriba cambia a «✓ Alumnos y preguntas cargados».

## 4.5 Revisar los prompts

Los prompts son las instrucciones que recibe el modelo. Ahí está la política de corrección del curso: la escala, los criterios y el tono de los comentarios.

1. En «Configuración», abra la pestaña «Prompts». Arriba hay una lista «Prompt» con el nombre de cada uno y su archivo entre paréntesis.
2. Revise al menos los de Tests: «Cómo corrige la IA cada respuesta» (`evaluar_respuesta.md`; hoy da de 0 a 3 puntos por pregunta, y la nota la calcula el sistema con la escala que eligió en el cuestionario), «Correo con la pregunta de la semana» (`correo_pregunta.md`), «Correo con la corrección» (`correo_correccion.md`) y «Cómo responde la IA las dudas de los alumnos» (`tutoria.md`).
3. El nombre del curso y la firma de los correos ya están escritos donde corresponde. Si cambia algo, haga clic en «Guardar cambios»; vale desde el próximo envío o corrección.

Si edita `evaluar_respuesta.md`, deje las etiquetas `NOTA FINAL:` y `ORIGINALIDAD:` tal como están. El sistema lee la nota y la originalidad de la respuesta del modelo buscando esas etiquetas; sin ellas, la nota no se registra.

Si en el cuestionario eligió corregir con rúbrica, la IA corrige cada pregunta con una rúbrica de cinco niveles por criterio que el equipo revisa y aprueba. En Configuración › Tests › Rúbricas, elija la instancia y haga clic en «Generar las que faltan», o escriba la rúbrica usted con «Escribir a mano»; revise cada una con «Ver y editar» y apruébela. «Probar la rúbrica» la aplica a respuestas ya corregidas y compara las notas, sin mandar correos. Una instancia con alguna rúbrica sin aprobar no se corrige, ni con la pauta: la evaluación falla e Inicio dice qué rúbrica falta. La forma de corregir del semestre se cambia en Configuración › Tests › Corrección.

En esa misma pestaña, con rúbrica, hay dos pasadas extra de la IA. «Revisar cada corrección» comprueba que las citas de cada racional estén tal cual en la respuesta y que el nivel que nombra sea el que asigna; si algo falla, la IA corrige de nuevo con el problema a la vista, y si sigue, la corrección queda en Tests › Revisar con un aviso que empieza con «Revisión automática:», aunque la semana esté en automático. «Comentario enfocado» escribe para cada alumno un comentario corto con una fortaleza y una mejora, elegidas entre sus propios criterios más altos y más bajos, y va al final del correo con el rótulo «RETROALIMENTACIÓN» (se cambia en Configuración › Semestre › Notas y correo). En Tests › Revisar se edita como cualquier otra parte de la corrección. Su prompt es `comentario_enfocado.md`: si el semestre no tiene uno propio, se usa el de la plataforma.

## 4.6 Simular el primer envío

1. Abra «Tests» y la pestaña «1 · Enviar preguntas».
2. En «Instancia», elija la que creó (la lista la marca como borrador). Debajo aparecen su tarjeta, con las preguntas y la fecha de entrega, y un aviso con su estado.
3. Compruebe que «Solo simular» esté marcado (viene marcado). El botón dice «Simular envío».
4. Haga clic en «Simular envío». El trabajo corre en el motor y su salida aparece en la página: las preguntas de cada grupo, un correo de ejemplo por grupo con el destinatario, y al final `Se enviaría a N alumno(s).`
5. Compruebe que N sea la cantidad de alumnos del curso y que el correo de ejemplo se vea como quiere.

La simulación no envía ningún correo ni cambia la lista de alumnos. Con los grupos activados, la salida incluye `Asignaría grupo a N alumno(s) nuevo(s); la simulación no lo guarda.`: el envío real de la sección 4.7 los asigna.

Si la salida dice `Nada por enviar.`, el motor no encontró alumnos pendientes: revise en Configuración › Tests › Alumnos que la tabla tenga las columnas Nombre y Correo y una fila por alumno (sección 4.3).

## 4.7 El primer envío real

Una instancia confirmada se envía automáticamente a su hora de envío, y su evaluación se ejecuta automáticamente al cierre.

1. En Configuración › Tests › Preguntas, abra la instancia y haga clic en «Confirmar». El sitio revisa que tenga preguntas, un envío futuro y un cierre posterior, y deja programados el envío y la evaluación. «Confirmar y enviar ahora» la manda de inmediato.
2. Si quiere enviarla antes de su hora, en Tests › «1 · Enviar preguntas» elija la instancia y desmarque «Solo simular». El botón cambia a «Enviar preguntas» y aparece el aviso «Cada alumno pendiente recibe la pregunta por correo. No se puede deshacer.» Haga clic y confirme. Nadie la recibe dos veces: el envío programado omite a quien ya la tiene.
3. La salida muestra una línea con `✓` por cada alumno y termina con `N enviado(s), M fallido(s)`.

Si vuelve a pedir el envío de la misma instancia, solo les llega a quienes todavía no la tienen (por ejemplo, alumnos agregados después).

## 4.8 Evaluar las respuestas

Los alumnos responden al correo de la pregunta. El sistema busca las respuestas entre los correos **sin leer** de la bandeja de entrada del correo del curso. Por eso:

- No abra en Gmail las respuestas de los alumnos antes de evaluar. Si abrió alguna, entra igual si responde el correo de la pregunta de ese alumno; si no, aparece en «Respuestas fuera de la evaluación», debajo del formulario de evaluar, y se asigna ahí a su alumno.
- No mueva esas respuestas a otra carpeta ni las archive antes de evaluar. Revise también la carpeta de spam y devuelva a la bandeja de entrada lo que haya caído ahí.

La evaluación de una instancia confirmada corre sola al cierre. Para ejecutarla manualmente, o para ver antes qué encontraría:

1. Abra «Tests» y la pestaña «2 · Evaluar respuestas», y elija la instancia.
2. Con «Solo simular» marcado, haga clic en «Simular evaluación». La salida empieza con `Módulo N — X respuesta(s) encontrada(s)` y muestra qué haría con cada una, sin llamar al modelo, sin mandar correos y sin marcar nada como leído. Al terminar, el sitio permite elegir qué respuestas evaluar de verdad.
3. Para evaluar de verdad, desmarque «Solo simular». El botón cambia a «Evaluar y enviar feedback». Haga clic y confirme. El modelo corrige cada respuesta, la nota queda guardada y cada alumno recibe su corrección por correo.

Lo que llega después del cierre no entra en esta evaluación: aparece en «Respuestas tardías», en la misma pestaña, donde se elige corregirlo ahora, programarlo o no corregirlo. El manual lo explica en «Evaluar las respuestas».

Si la instancia se revisa antes de enviar, las correcciones esperan en la pestaña «3 · Revisar»: ahí se leen, se ajustan si es necesario y se envían. La pestaña «4 · Resumen semana» genera, con el modelo, un resumen para el equipo docente; no manda correos. La pestaña «Responder dudas» responde, cuando usted lo indica, las dudas de los alumnos sobre su corrección, con el mismo modo de simulación. Cuando quede conforme con el ciclo, puede prender la tutoría automática en Configuración › IA › Parámetros (sección 4.1).

La página «Resultados» muestra las notas, la tasa de respuesta y la comparación entre grupos del semestre. Las tareas grupales se operan desde la página «Tareas». Si el curso no usa Tests, ahí está también la pestaña «Responder dudas», que responde, cuando usted lo indica, las dudas de los alumnos sobre el feedback de sus tareas.
