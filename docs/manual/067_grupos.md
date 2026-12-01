---
titulo: Grupos del experimento
modulos: experimento
---
Para comparar versiones de una pregunta, el curso se reparte en grupos y cada estudiante recibe la versión del suyo. Un semestre puede tener de 1 a 50 grupos, cada uno con su nombre.

## Los grupos del semestre

Se definen en Configuración › IA › Parámetros, en la sección «Grupos de» seguida del nombre del semestre. Ahí se elige cuántos son y cómo se llaman. Un semestre nuevo parte con dos, «Grupo 1» y «Grupo 2», o con los que se pidieron al instalar la plataforma.

El nombre se puede cambiar cuando quiera. La plataforma anota a cada estudiante con el número de su grupo (`g1`, `g2`…), así que cambiar el nombre no mueve a nadie. Si en la columna Grupo de la lista de estudiantes escribió el nombre en vez del número, la página pide cambiarlo por el número antes de renombrar ese grupo.

Los grupos se agregan y se quitan al final de la lista. No se puede quitar uno que ya tiene estudiantes o su propia versión de alguna pregunta.

Los semestres creados antes de esta lista (2026-2 y anteriores) siguen con sus dos grupos, Control y Tratamiento, y no se convierten.

## El reparto

Se hace en el primer envío real, solo entre quienes no tienen grupo. Es al azar, con una semilla fija, y equilibrado: cada estudiante nuevo va a un grupo con menos estudiantes. La simulación muestra cómo quedaría, sin guardarlo. El grupo queda en la columna Grupo de la lista de estudiantes y la plataforma no lo vuelve a cambiar. En los semestres con Control y Tratamiento el reparto es el de siempre, mitad y mitad.

Si agrega un grupo con el semestre en curso, quienes lleguen después irán primero a ese grupo, hasta equilibrar los grupos.

Para fijar un grupo manualmente, escriba en esa columna el número (`g3`) o el nombre del grupo antes del primer envío. Cuando el estudiante recibe su primer test, su grupo queda fijo y su celda se bloquea en Configuración › Tests › Alumnos: si cambiara, Resultados lo contaría en el grupo nuevo también en las instancias pasadas.

El reparto se activa o se desactiva en la misma pestaña, en la sección «Grupos», donde también está la semilla del sorteo. La semilla solo afecta a quienes aún no tienen grupo. Con el reparto desactivado, quien no tiene grupo recibe las preguntas del primero.

## Las preguntas de cada grupo

En Configuración › Tests › Preguntas, «Distinta por grupo» permite que una pregunta tenga otra versión, con su pauta, para algunos grupos. Con dos grupos se abre de inmediato la versión del segundo. Con más, se elige el grupo y se pulsa «Darle su versión», que parte de la del primero. «Quitar su versión» devuelve ese grupo a la del primero.

Un preguntas.csv preparado con las columnas de Control y Tratamiento, como el archivo de ejemplo, también sirve: Control se lee como el grupo 1 y Tratamiento como el grupo 2. La próxima vez que guarde una instancia, esas columnas quedan con los nombres nuevos (`G1 P1`, `G2 P1`…).

Un grupo sin versión propia recibe la del primer grupo, y la tarjeta de la pregunta lo dice, por ejemplo: «Rojo y Gris sin versión propia: reciben la de Azul». La tarjeta de la instancia en Tests muestra una columna por cada versión distinta.

## Comparar

Resultados › Grupos parte con un resumen por grupo de todo lo filtrado: cuántos estudiantes tiene, cuántas notas, la nota media con su desviación estándar, la mínima, la máxima y el porcentaje de respuesta. Debajo están la nota media y la tasa de respuesta de cada grupo por instancia. Cuando lo filtrado tiene exactamente dos grupos, se agrega la diferencia de nota entre el segundo y el primero. El filtro por grupo de Resultados recorta las demás pestañas.

En Correlaciones, la variable Tratamiento (1 en tratamiento, 0 en control) aparece solo cuando los grupos filtrados son Control y Tratamiento. Con otros nombres o con más grupos no hay variable de grupo.
