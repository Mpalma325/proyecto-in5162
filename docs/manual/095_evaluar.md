---
titulo: Evaluar las respuestas
modulos: tests
---
La evaluación programada corre sola al cierre. Para correrla a mano, en Tests › «2 · Evaluar respuestas»:

1. Elija la instancia y deje marcada «Solo simular».
2. Haga clic en «Simular evaluación». La simulación no evalúa: lista las respuestas que encontró, con la cantidad de caracteres de cada una, y a quién no pudo identificar. No llama a la IA ni manda nada.
3. Revise la cantidad de respuestas recibidas. Debajo aparece la lista con casillas: se puede evaluar todo o solo las marcadas. Si la instancia se revisa antes de enviar, también está «Las corrijo yo», que deja esas respuestas para corregirlas a mano, sin IA.
4. Sin «Solo simular», el botón dice «Evaluar y mandar feedback» o «Corregir y dejar para revisión», según el modo de la instancia, y pide confirmación.

Una segunda corrida corrige solo las respuestas nuevas.

## Cómo encuentra las respuestas

La evaluación lee los correos no leídos del buzón del curso y reconoce cada respuesta por el hilo del correo o por la dirección del estudiante.

Dos casos quedan fuera: la respuesta que alguien abrió en Gmail antes de evaluar, y la que llegó desde otra dirección sin responder el hilo. La evaluación y la simulación los nombran en su salida, y debajo del formulario aparecen en «Respuestas fuera de la evaluación», con remitente, asunto, fecha y el texto. «Revisar el buzón» los busca sin evaluar ni mandar nada.

Cada una se asigna a un estudiante, o se marca «No es de un alumno», y se guarda con «Guardar lo asignado». Lo asignado entra en la evaluación siguiente, aunque esté leído en Gmail. Una respuesta leída que nadie asigna no se evalúa sola.

Una respuesta que llega después del cierre se evalúa en la corrida siguiente; la plataforma no descarta respuestas tardías. Si un estudiante responde dos veces, cuenta la primera y la segunda recibe el correo de duplicado.

## Lo que recibe el estudiante

En modo automático, el feedback sale apenas se corrige. Lo que muestra (puntajes y nota, solo puntajes o ningún número) se elige por semestre en Configuración › Semestre › Notas y correo. Si la IA devuelve algo que la plataforma no entiende, esa corrección queda esperando revisión aunque la instancia sea automática.
