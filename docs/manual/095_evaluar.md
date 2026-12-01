---
titulo: Evaluar las respuestas
modulos: tests
---
La evaluación programada se ejecuta automáticamente al cierre. Para ejecutarla manualmente, en Tests › «2 · Evaluar respuestas»:

1. Elija la instancia y deje marcada «Solo simular».
2. Haga clic en «Simular evaluación». La simulación no evalúa: lista las respuestas que encontró, con la cantidad de caracteres de cada una, y a quién no pudo identificar. No llama a la IA ni envía nada.
3. Revise la cantidad de respuestas recibidas. Debajo aparece la lista con casillas: se puede evaluar todo o solo las marcadas. Si la instancia se revisa antes de enviar, también está «Las corrijo yo», que deja esas respuestas para corregirlas manualmente, sin IA.
4. Sin «Solo simular», el botón dice «Evaluar y enviar feedback» o «Corregir y dejar para revisión», según el modo de la instancia, y pide confirmación.

Una segunda ejecución corrige solo las respuestas nuevas.

Si el semestre corrige con rúbrica y a la instancia le falta alguna rúbrica aprobada, la evaluación no corrige nada y el trabajo queda fallido (ver «Corregir con pauta o con rúbrica»).

## Cómo encuentra las respuestas

La evaluación lee los correos no leídos del buzón del curso y reconoce cada respuesta por el hilo del correo o por la dirección del estudiante. Una respuesta que alguien ya abrió en Gmail entra de todos modos si responde el correo de la pregunta que se le envió a ese estudiante en esa instancia.

Dos casos quedan fuera: la respuesta abierta en Gmail que no responde ese correo (también la que responde la pregunta de un estudiante desde la dirección de otro), y la que llegó desde una dirección que no es de ningún estudiante sin responder el hilo. La evaluación y la simulación los nombran en su salida, y debajo del formulario aparecen en «Respuestas fuera de la evaluación», con remitente, asunto, fecha y el texto. «Revisar el buzón» los busca sin evaluar ni enviar nada.

Cada una se asigna a un estudiante, o se marca «No es de un alumno», y se guarda con «Guardar lo asignado». Lo asignado entra en la evaluación siguiente, aunque esté leído en Gmail. Si el hilo dice de qué estudiante es, la lista lo ofrece arriba, bajo «Según el hilo», y la opción vacía dice «No evaluar por ahora». Una respuesta abierta que nadie asigna no se evalúa automáticamente.

Si la respuesta venía de una dirección que no es de ningún estudiante, asignarla deja esa dirección como del estudiante para todo el semestre: sus respuestas siguientes, en cualquier instancia, se reconocen automáticamente. La fila lo advierte antes de guardar («Si se asigna a un alumno, … cuenta como suya en todo el semestre.»), y el panel lista esas direcciones bajo «Direcciones asignadas a un alumno para todo el semestre», cada una con «Deshacer». Deshacer no cambia lo ya evaluado.

Si un estudiante responde dos veces, cuenta la primera y la segunda recibe el correo de duplicado.

## Respuestas tardías

Lo que llega después del cierre de la instancia no se corrige en la evaluación regular, tampoco en la que se ejecuta automáticamente al cierre: queda como está en el buzón y aparece en «Respuestas tardías», bajo «Respuestas fuera de la evaluación», con el estudiante, la hora de llegada y cuánto tarde llegó. Cuenta como tardía la primera respuesta de un estudiante que todavía no tiene corrección. Si su primera respuesta llegó a tiempo, la de después del cierre es una segunda respuesta y recibe el correo de duplicado.

La lista se genera automáticamente una vez al día, a la hora de la tutoría, y también al evaluar o con «Revisar ahora» y «Volver a revisar». Usted marca las respuestas y elige:

- «Corregir ahora»: las corrige de inmediato. Con revisión, quedan en Tests › Revisar; sin revisión, cada estudiante recibe su feedback por correo. Pide confirmación.
- «Programar», con fecha y hora: la misma corrección a esa hora. Hasta entonces se anula con «Cancelar» en su fila.
- «No corregir»: quedan marcadas «no se corrige» y no entran en ninguna corrección. «Deshacer» las devuelve a pendientes.

Este panel aparece en las instancias que tienen hora de cierre y no están en borrador.

## Lo que recibe el estudiante

En modo automático, el feedback sale apenas se corrige. Lo que muestra (puntajes y nota, solo puntajes o ningún número) y si el número va como nota, porcentaje o puntaje se eligen por semestre en Configuración › Semestre › Notas y correo. Si la IA devuelve algo que la plataforma no entiende, esa corrección queda esperando revisión aunque la instancia sea automática.
