---
titulo: Cuenta de correo remitente
modulos: siempre
---
Todo sale de una sola cuenta de Gmail por instalación: preguntas, feedback, respuestas a dudas y avisos de ajuste. Los estudiantes responden a esa cuenta y la plataforma lee ahí sus respuestas. Se fija al instalar el curso; la plataforma no la muestra ni la cambia.

- La contraseña de aplicación de Google está guardada en Google Cloud y nunca pasa por la plataforma. Si se cambia la contraseña del Gmail, Google anula la de aplicación y quien instaló el curso tiene que poner una nueva con `python3 instalar.py credenciales`.
- Cambiar de cuenta conviene solo entre semestres: las respuestas a correos enviados desde la cuenta anterior llegan a esa cuenta.
- Una cuenta institucional sirve solo si la organización permite contraseñas de aplicación e IMAP.
- El nombre que ven los estudiantes como remitente se cambia en Configuración › IA › Parámetros.

Conviene no abrir en Gmail las respuestas de los estudiantes antes de que la plataforma las lea, y no borrarlas. En Tests, una respuesta abierta antes de evaluar se evalúa de todos modos si responde el correo de la pregunta de ese estudiante; si no, aparece en Tests › Evaluar respuestas, «Respuestas fuera de la evaluación», y se asigna ahí a su estudiante. Una duda sobre una corrección que alguien abrió en Gmail ya no la ve la tutoría, que responde solo las que siguen sin leer. Gmail limita cuántos correos envía una cuenta por día; con un curso grande conviene conocer ese límite.
