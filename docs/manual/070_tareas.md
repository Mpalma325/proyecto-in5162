---
titulo: Tareas
modulos: tareas
---
El semestre también puede incluir tareas. En Tareas la IA lee el informe de cada grupo y escribe una pregunta distinta para cada integrante, con su pauta. Cada estudiante la recibe por correo y la responde en un plazo de minutos. La IA corrige y el estudiante recibe su comentario con la nota.

Las tareas se configuran en cuatro pestañas de Configuración:

| Pestaña | Para qué sirve |
|---|---|
| Entregas | Subir y procesar los informes que entregó cada grupo en cada tarea |
| Feedback | Ver el registro de cada tarea: las preguntas, las respuestas y las notas |
| Contexto | Entregar a la IA material del curso, para que escriba las preguntas con ese contexto |
| Escala y tolerancias | La escala de notas de las tareas, el atraso que se le tolera a un envío programado y el largo mínimo de una entrega |

## Preparar la tarea

En Configuración › Tareas:

- **Entregas**: se escribe la tarea (T1, T2…), se suben los informes (el .zip de U-Cursos, archivos .html o .rar) y se pulsa «Procesar entregas».
- **Contexto**: material del curso para la IA, en .html, .md, .txt, .R o .py. La IA lo usa al generar las preguntas.
- **Feedback**: el registro de cada tarea (`feedback_<T>.csv`), con las preguntas, las respuestas y las notas. Se crea al generar las preguntas.

La escala de notas de Tareas (nota mínima y máxima) y la tarea por defecto están en Configuración › Tareas › Escala y tolerancias, «Escala de las tareas». Valen para todos los semestres y son aparte de la escala de Tests.

## Tolerancias

Dos márgenes del semestre, en Configuración › Tareas › Escala y tolerancias. Valen desde el próximo trabajo.

- **Atraso tolerado del envío (minutos)**: un envío programado puede salir algo tarde. Si el atraso no pasa de este número, el plazo para responder se cuenta desde la hora programada; si pasa, desde que salió, y la recolección agendada puede llegar antes de que venza, así que conviene recolectar de nuevo después del plazo. Por defecto, 5; de 0 a 60.
- **Mínimo de caracteres de una entrega**: se suman las cuatro preguntas del informe. Una entrega más corta cuenta como casi vacía: la revisión de entregas la marca y no se le generan preguntas. Con 0 no se mira el largo. Por defecto, 8.000; de 0 a 100.000.

## Revisar las entregas

Antes de generar, la página Tareas revisa las entregas sin llamar a la IA: qué preguntas se generarían, qué integrantes no coincidieron con la lista de estudiantes y qué grupos se saltarían. A quien no coincidió se le elige el correo manualmente («Elegir de la lista de alumnos…») y se guarda con «Guardar lo elegido». Quien aparece en más de una entrega recibe una sola pregunta, la de la primera.
