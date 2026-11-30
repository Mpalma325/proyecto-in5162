---
titulo: La cuenta de correo del curso
modulos: siempre
---
Todo sale de una sola cuenta de Gmail por instalación: preguntas, feedback, respuestas a dudas y avisos de ajuste. Los alumnos responden a esa cuenta y el sistema lee ahí sus respuestas. La fija el administrador al instalar; el sitio no la muestra ni la cambia.

- La contraseña de aplicación de Google está guardada en Google Cloud y nunca pasa por el sitio. Si se cambia la contraseña del Gmail, Google anula la de aplicación y el administrador tiene que poner una nueva con `python3 instalar.py credenciales`.
- Cambiar de cuenta conviene solo entre semestres: las respuestas a correos mandados desde la cuenta anterior llegan a esa cuenta.
- Una cuenta institucional sirve solo si la organización permite contraseñas de aplicación e IMAP.
- El nombre que ven los alumnos como remitente se cambia en Parámetros.

Conviene no abrir en Gmail las respuestas de los alumnos antes de que el sistema las lea, y no borrarlas. Una respuesta de Tests abierta antes de evaluar no se evalúa sola: aparece en Tests › Evaluar respuestas, «Respuestas fuera de la evaluación», y se asigna ahí a su alumno. Gmail limita cuántos correos manda una cuenta por día; con un curso grande conviene conocer ese límite.
