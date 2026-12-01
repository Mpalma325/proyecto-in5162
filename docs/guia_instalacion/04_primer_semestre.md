# 4. Primer semestre

Todo lo de esta página se hace en el sitio, con la sesión iniciada (página 3, sección 3.13). La página «Configuración» tiene arriba el semestre activo y, debajo, pestañas agrupadas: «Tests» (Alumnos, Preguntas, Corrección y, si el semestre corrige con rúbrica, Rúbricas), «Tareas» (Entregas, Feedback, Contexto), «La IA» (Prompts, Probar criterio si el semestre corrige con pauta, Parámetros), «Semestre» (Notas y correo) y «Registro» (Historial). El instalador y esta guía nombran cada pestaña con esa ruta, por ejemplo Configuración › La IA › Parámetros. Las pestañas de lo que no marcó en el cuestionario no aparecen: sin Tareas no está el grupo «Tareas», y sin Tests el grupo de Alumnos se llama «Semestre» y no están Preguntas ni Notas y correo.

## 4.1 Revisar los parámetros

Los parámetros valen para todos los semestres. Conviene fijarlos antes del primer envío, incluso del primer envío simulado.

1. Abra «Configuración» y la pestaña «Parámetros» (grupo «La IA»).
2. **Grupos.** El interruptor «Repartir a los alumnos en grupos» viene prendido si en el cuestionario marcó el experimento. Con él, cada alumno queda al azar en uno de los grupos del semestre y recibe la versión de la pregunta de su grupo. Debajo, en «Grupos de» y el nombre del semestre, se elige cuántos grupos son (de 1 a 50) y cómo se llaman. Si el curso va a mandar la misma pregunta a todos, apague el interruptor y haga clic en «Guardar» de esa sección. Decídalo ahora: el primer envío real asigna los grupos, y el grupo de un alumno no cambia después. La simulación solo dice a cuántos alumnos les asignaría grupo.
3. **Tutoría automática.** El interruptor «Responder dudas todos los días» viene apagado, salvo que en el cuestionario haya elegido que la tutoría responda sola. Prendido, cada día a la hora del campo «Hora» (hora de Santiago; 18:00 si no la cambió) el sistema responde por correo las dudas de los alumnos sobre su corrección, de Tests y, si el curso usa Tareas, también sobre el feedback de cada tarea. Déjelo apagado hasta terminar la sección 4.8.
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

Hay dos columnas opcionales. `Grupo` no hace falta: con los grupos prendidos, el sistema la llena con el número de su grupo (`g1`, `g2`…) en el primer envío real. `CorreosAlternativos` sirve para alumnos que responden desde otra cuenta; lleva esas otras direcciones separadas por punto y coma.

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

Las preguntas de todo el semestre van en un archivo `preguntas.csv`, con una fila por semana. Lo práctico es subir el archivo de ejemplo del sistema y editar cada semana en el sitio.

### Conseguir el archivo de ejemplo

Use una de estas dos vías:

- En GitHub, abra `https://github.com/Mpalma325/proyecto-in5162/blob/master/semestres/_template/tests_semanales/data/preguntas.example.csv` y descárguelo con el botón de descarga del archivo («Download raw file»).
- En Cloud Shell, abra el menú «Más» (⋮) de la terminal y elija «Descargar» (Download). Escriba la ruta del archivo dentro de su carpeta personal: `cloudshell_open/proyecto-in5162/semestres/_template/tests_semanales/data/preguntas.example.csv` si usó el botón de la página 3, o `proyecto-in5162/semestres/_template/tests_semanales/data/preguntas.example.csv` si clonó a mano.

### Subirlo

1. En «Configuración», abra la pestaña «Preguntas». En un semestre nuevo dice «Todavía no hay instancias. Crea la primera con «+ Nueva instancia».»
2. Haga clic en «Tabla completa». Aparece la tabla vacía, solo con los nombres de las columnas, y el botón «Reemplazar con un CSV…».
3. Haga clic en «Reemplazar con un CSV…», elija el archivo de ejemplo y haga clic en «Guardar cambios».

### Editar cada semana

1. Haga clic en «Por semana». A la izquierda aparece la lista de semanas.
2. Elija una semana y complete:
   - «Tema»: el tema de la semana.
   - «Fecha de entrega»: tal como debe aparecer en el correo, por ejemplo `lunes 16/03/2027, 10:15`. El sitio la usa también para avisar cuándo toca evaluar.
   - Cada pregunta tiene «Pregunta» (lo que recibe el alumno) y «Pauta (solo la ve la IA)» (lo que se espera en la respuesta). Con grupos, «Distinta por grupo» permite escribir la versión de cada grupo que reciba una distinta; el que no tiene la suya recibe la del primero.
3. «+ Agregar pregunta» suma otra pregunta, hasta tres por semana. «+ Agregar semana» suma una semana.
4. Haga clic en «Guardar semana N».

Las semanas del ejemplo que no use se quitan desde «Tabla completa», con la × de su fila y «Guardar cambios».

Si prefiere armar el archivo completo en una planilla, estas son sus 15 columnas, en este orden: `Semana`, `Tema`, `Fecha de Entrega`, `Control P1`, `Control P2`, `Control P3`, `Control Pauta P1`, `Control Pauta P2`, `Control Pauta P3`, `Tratamiento P1`, `Tratamiento P2`, `Tratamiento P3`, `Tratamiento Pauta P1`, `Tratamiento Pauta P2`, `Tratamiento Pauta P3`. Puede ir separado por coma o por punto y coma, igual que la lista de alumnos. Con grupos, las columnas de Control son las del grupo 1 y las de Tratamiento, las del grupo 2; al guardar desde el sitio pasan a llamarse `G1 P1`, `G2 P1`… y un tercer grupo usa `G3 P1` a `G3 Pauta P3`.

Con alumnos y preguntas cargados, el aviso de arriba cambia a «✓ Alumnos y preguntas cargados».

## 4.5 Revisar los prompts

Los prompts son las instrucciones que recibe el modelo. Ahí está la política de corrección del curso: la escala, los criterios y el tono de los comentarios.

1. En «Configuración», abra la pestaña «Prompts». Arriba hay una lista «Prompt» con el nombre de cada uno y su archivo entre paréntesis.
2. Revise al menos los de Tests Semanales: «Cómo corrige la IA cada respuesta» (`evaluar_respuesta.md`; hoy da de 0 a 3 puntos por pregunta, y la nota la calcula el sistema con la escala que eligió en el cuestionario), «Correo con la pregunta de la semana» (`correo_pregunta.md`), «Correo con la corrección» (`correo_correccion.md`) y «Cómo responde la IA las dudas de los alumnos» (`tutoria.md`).
3. El nombre del curso y la firma de los correos ya están escritos donde corresponde. Si cambia algo, haga clic en «Guardar cambios»; vale desde el próximo envío o corrección.

Si edita `evaluar_respuesta.md`, deje las etiquetas `NOTA FINAL:` y `ORIGINALIDAD:` tal como están. El sistema lee la nota y la originalidad de la respuesta del modelo buscando esas etiquetas; sin ellas, la nota no se registra.

Si en el cuestionario eligió corregir con rúbrica, la IA corrige cada pregunta con una rúbrica de cinco niveles por criterio que el equipo revisa y aprueba. En Configuración › Tests › Rúbricas, elija la instancia y haga clic en «Generar las que faltan», o escriba la rúbrica usted con «Escribir a mano»; revise cada una con «Ver y editar» y apruébela. «Probar la rúbrica» la aplica a respuestas ya corregidas y compara las notas, sin mandar correos. Una instancia con alguna rúbrica sin aprobar no se corrige, ni con la pauta: la evaluación falla e Inicio dice qué rúbrica falta. La forma de corregir del semestre se cambia en Configuración › Tests › Corrección.

## 4.6 Simular el primer envío

1. Abra «Tests semanales» y la pestaña «1 · Enviar preguntas».
2. En «Número de semana» deje `1`. Debajo aparecen las preguntas de esa semana.
3. Compruebe que «Solo simular» esté marcado (viene marcado). El botón dice «Simular envío».
4. Haga clic en «Simular envío». El trabajo corre en el motor y su salida aparece en la página: las preguntas de cada grupo, un correo de ejemplo por grupo con el destinatario, y al final `Se enviaría a N alumno(s).`
5. Compruebe que N sea la cantidad de alumnos del curso y que el correo de ejemplo se vea como quiere.

La simulación no manda ningún correo ni cambia la lista de alumnos. Con los grupos prendidos, la salida incluye `Asignaría grupo a N alumno(s) nuevo(s); la simulación no lo guarda.`: el envío real de la sección 4.7 los asigna.

Si la salida dice `Nada por enviar.`, el motor no encontró alumnos pendientes: revise en Configuración › Tests semanales › Alumnos que la tabla tenga las columnas Nombre y Correo y una fila por alumno (sección 4.3).

## 4.7 El primer envío real

1. En la misma pestaña, desmarque «Solo simular». El botón cambia a «Enviar preguntas» y aparece el aviso «Cada alumno pendiente recibe la pregunta por correo. No se puede deshacer.»
2. Haga clic en «Enviar preguntas». El sitio pide confirmar: «Vas a mandar la pregunta de la semana 1 a todos los alumnos que no la tienen. Son correos reales.» Confirme.
3. La salida muestra una línea con `✓` por cada alumno y termina con `N enviado(s), M fallido(s)`.

Si vuelve a pedir el envío de la misma semana, solo les llega a quienes todavía no la tienen (por ejemplo, alumnos agregados después).

## 4.8 Evaluar las respuestas

Los alumnos responden al correo de la pregunta. El sistema busca las respuestas entre los correos **sin leer** de la bandeja de entrada del correo del curso. Por eso:

- No abra en Gmail las respuestas de los alumnos antes de evaluar. Si abrió alguna, entra igual si responde el correo de la pregunta de ese alumno; si no, aparece en «Respuestas fuera de la evaluación», debajo del formulario de evaluar, y se asigna ahí a su alumno.
- No mueva esas respuestas a otra carpeta ni las archive antes de evaluar. Revise también la carpeta de spam y devuelva a la bandeja de entrada lo que haya caído ahí.

Después de la fecha de entrega:

1. Abra «Tests semanales» y la pestaña «2 · Evaluar respuestas», con la semana que corresponde.
2. Con «Solo simular» marcado, haga clic en «Simular evaluación». La salida empieza con `Módulo N — X respuesta(s) encontrada(s)` y muestra qué haría con cada una, sin llamar al modelo, sin mandar correos y sin marcar nada como leído. Al terminar, el sitio permite elegir qué respuestas evaluar de verdad.
3. Para evaluar de verdad, desmarque «Solo simular». El botón cambia a «Evaluar y mandar feedback». Haga clic y confirme. El modelo corrige cada respuesta, la nota queda guardada y cada alumno recibe su corrección por correo.

Lo que llega después del cierre no entra en esta evaluación: aparece en «Respuestas tardías», en la misma pestaña, donde se elige corregirlo ahora, programarlo o no corregirlo. El manual lo explica en «Evaluar las respuestas».

La pestaña «3 · Resumen semana» genera, con el modelo, un resumen de la semana para el equipo docente; no manda correos. La pestaña «Responder dudas» responde a mano las dudas de los alumnos sobre su corrección, con el mismo modo de simulación. Cuando quede conforme con el ciclo, puede prender la tutoría automática en Configuración › La IA › Parámetros (sección 4.1).

La página «Resultados» muestra las notas, la tasa de respuesta y la comparación entre grupos del semestre. Las tareas grupales se operan desde la página «Tareas». Si el curso no usa Tests, ahí está también la pestaña «Responder dudas», que responde a mano las dudas de los alumnos sobre el feedback de sus tareas.
