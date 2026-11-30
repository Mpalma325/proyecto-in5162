---
titulo: Cómo funciona una tarea
modulos: tareas
---
En Tareas la IA lee el informe de cada grupo y escribe una pregunta distinta para cada integrante, con su pauta. Cada alumno la recibe por correo y la responde en un plazo de minutos. La IA corrige y el alumno recibe su comentario con la nota.

## Preparar la tarea

En Configuración › Tareas:

- **Entregas**: se escribe la tarea (T1, T2…), se suben los informes (el .zip de U-Cursos, archivos .html o .rar) y se aprieta «Procesar entregas».
- **Contexto**: material del curso para la IA, en .html, .md, .txt, .R o .py. La IA lo usa al generar las preguntas.
- **Feedback**: el registro de cada tarea (`feedback_<T>.csv`), con las preguntas, las respuestas y las notas. Se crea al generar las preguntas.

La escala de notas de Tareas (nota mínima y máxima) y la tarea por defecto están en Configuración › La IA › Parámetros, «Escala de las tareas». Es aparte de la escala de Tests.

## Revisar las entregas

Antes de generar, la página Tareas revisa las entregas sin llamar a la IA: qué preguntas se generarían, qué integrantes no calzaron con la lista de alumnos y qué grupos se saltarían. A quien no calzó se le elige el correo a mano («Elegir de la lista de alumnos…») y se guarda con «Guardar lo elegido». Quien aparece en más de una entrega recibe una sola pregunta, la de la primera.
