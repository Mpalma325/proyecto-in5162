---
titulo: Privacidad, seguridad y protección de datos
modulos: siempre
---
<!-- Hechos verificados en el código (web/src/index.ts, web/SITIO.md, modulos/mail/lectura.py,
     instalador/principal.py). Las garantías formales (plazo de conservación, quién responde ante
     un incidente, qué se informa a los estudiantes) no salen del código: las decide el equipo. -->

Esta sección describe dónde quedan los datos y quién los recibe. Las garantías formales, como cuánto tiempo se conservan o quién responde ante un incidente, las define el equipo del curso con su institución.

## Dónde quedan los datos

- Los archivos de cada semestre (estudiantes, preguntas, notas y el registro con las respuestas) están en Cloudflare R2, y el estado del sitio (semestres, trabajos, parámetros y el registro de cambios) en Cloudflare D1, en la cuenta de Cloudflare donde se instaló el curso.
- El motor que ejecuta los envíos y las correcciones está en Google Cloud Run, en la región elegida al instalar (`us-central1` si no se cambió). La clave de la IA y la contraseña del correo están en Google Secret Manager y nunca pasan por la plataforma.
- Los correos pasan por la cuenta de Gmail del curso. Las preguntas, la retroalimentación y las respuestas de los estudiantes quedan también en ese buzón.

## Cuánto se conservan

La plataforma no borra datos por su cuenta: los semestres pasados siguen guardados hasta que alguien los elimine de la cuenta de Cloudflare.

- Cada cambio a un archivo guarda la versión anterior, que se descarga desde Configuración › Registro › Historial. Borrar un archivo de contexto de Tareas también deja su versión en el historial.
- Al leer las respuestas, la plataforma solo marca los correos como leídos en Gmail; no los mueve ni los borra.
- Quitar a un estudiante de la lista lo saca de los envíos y de Resultados, pero sus respuestas y notas siguen guardadas.

## Quién puede entrar

Solo entran los correos de la lista de acceso, con un código de un solo uso enviado a ese correo y sesiones de 24 horas. La plataforma rechaza las escrituras que no vienen de su propia página. Cada cambio de archivo y cada trabajo queda registrado con el correo de quien lo hizo.

## Qué recibe el proveedor de IA

- Al corregir un test: los enunciados, las pautas y el texto de la respuesta, sin el nombre ni el correo del estudiante. Si el estudiante firma su respuesta, la firma va dentro del texto.
- Al responder una duda de Tests: lo mismo, más el nombre de pila.
- Al responder una duda sobre el feedback de una tarea: la pregunta que se le hizo al estudiante y su pauta, lo que respondió, el correo de revisión que recibió y su nombre de pila. La entrega del grupo no va.
- Al generar las preguntas de una tarea: el informe del grupo, que trae la tabla de roles con los integrantes.
- Los resúmenes y las pruebas de criterio o de rúbrica: correcciones y respuestas ya guardadas.

Qué hace el proveedor con eso lo fijan sus condiciones. No ponga en los prompts ni en el contexto información que no deba salir de la institución.

## Recomendaciones

- No muestre nombres, correos ni respuestas de estudiantes en capturas o reportes de problemas.
- Guarde los CSV y las descargas de Resultados en una ubicación con acceso restringido.
- Saque de la lista de acceso a quien deja el equipo.
