---
titulo: Los pasos de una tarea
modulos: tareas
---
En la página Tareas, con la tarea elegida:

1. **Generar preguntas**: una llamada a la IA por estudiante. No envía correos.
2. **Enviar preguntas**: antes se pueden leer y corregir las preguntas («Guardar cambios»). Se fijan los «Minutos para responder» (20 por defecto, hasta 1440) y, si se quiere, «Programar para» una fecha y hora. Un envío programado deja agendadas la recolección, 2 minutos después del plazo, y la corrección, 3 minutos después, sin enviar el feedback. Si el envío sale con más atraso que el tolerado (5 minutos, o lo que diga Configuración › Tareas › Escala y tolerancias), el plazo se cuenta desde que salió.
3. **Recolectar respuestas**: lee el buzón y guarda las respuestas. Se puede repetir.
4. **Corregir**: con «Solo simular» se ve qué se corregiría y se elige a quién. «Revisarlas antes de enviar el feedback» viene marcada: las correcciones quedan abajo para leerlas, editar la nota y el comentario, y enviarlas. Las respuestas fuera de plazo vienen marcadas y sin elegir.

El feedback llega como respuesta al correo de la pregunta, en el mismo hilo. La nota de una tarea cuenta cuando sale ese correo. Si la IA ve señales de que una respuesta la escribió una IA, lo anota para el equipo; el estudiante no lo ve.

## Aparte

- **Segunda oportunidad**: una pregunta nueva para quienes recibieron la primera y no respondieron, una vez vencido el plazo. Primero se preparan (una llamada a la IA por estudiante, sin correos) y después se envían; con «Solo ver los borradores» no sale nada.
- **Puntajes**: las notas de la tarea, de solo lectura, con descarga en CSV.

## Dudas sobre el feedback

Si un estudiante contesta el correo de feedback de una tarea con una duda, la IA le responde por correo, con las mismas reglas que en Tests: no cambia la nota y responde hasta cuatro veces por estudiante y tarea, o las que diga el «Límite de respuestas por conversación» del semestre (Configuración › IA › Modelo y tutoría). Para responder ve la pregunta que se le hizo, su pauta, lo que respondió y el correo de feedback que recibió; no ve la entrega del grupo.

Lo hace la tutoría automática, si está activada en Configuración › IA › Modelo y tutoría, «Tutoría automática»: todos los días a la hora del campo «Hora» (18:00 si no se cambió), con correos reales y gasto de API. Si el curso usa Tests, también se lanza manualmente con Tests › «Responder dudas», con «Todas» marcada: con una instancia elegida, las dudas de Tareas quedan sin leer para la vez siguiente.
