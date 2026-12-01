---
titulo: Presentación
modulos: siempre
---
<!--
Fuentes del manual de usuario. Cada archivo es una sección; «modulos» dice con
qué módulos de MODULOS (web/public/modulos.js) se muestra: «siempre», o ids
separados por coma (basta uno encendido). El orden es el del nombre del archivo.
Se arma con `python -m modulos.manual` (ver modulos/manual.py); la página
/ayuda usa web/public/manual.js, que sale del mismo comando con --sitio.
Los comentarios como este no salen en el manual.

La base es el borrador del usuario («Manual de Usuario», versión 1.0 del
08/11/2026): su estructura, su redacción y el trato de usted. Lo que el
borrador decía distinto de lo que hace el código está corregido según
docs/manual_respuestas.md. Las dudas sin decidir, en dudas_funcionamiento.md.
-->

## Propósito de la plataforma

La plataforma automatiza el envío de correos con preguntas del curso a cada estudiante. Recibe un listado de estudiantes y las preguntas del curso, y con ellos envía correos personalizados y corrige las respuestas mediante inteligencia artificial (IA).

Enviar preguntas a un curso completo de forma manual es lento y propenso a errores. El proceso suele implicar:

- Redactar o copiar reiteradamente un mismo documento.
- Asignar preguntas a cada estudiante de manera manual.
- Verificar que cada correo llegue efectivamente al estudiante.

La plataforma realiza ese proceso de manera automática, con menos tiempo de preparación previo al envío y menos errores al asignar y enviar el contenido.

## Qué hace

1. Crea un semestre propio del curso, con sus estudiantes, sus preguntas y sus notas.
2. Lee la lista de estudiantes desde un archivo CSV, o la recibe escrita en la plataforma.
3. En Tests, lee las preguntas de cada instancia (un control, un test, una evaluación) desde otro archivo CSV, que también se puede escribir en la plataforma. En Tareas, la IA escribe una pregunta para cada estudiante a partir del informe de su grupo.
4. Asigna a cada estudiante las preguntas que le corresponden.
5. Arma un correo personalizado para cada estudiante con una plantilla, su nombre y sus preguntas.
6. Envía los correos desde la cuenta de correo del curso, a la hora programada o cuando usted lo pida.
7. Registra las respuestas de cada estudiante, las corrige con IA y le envía su retroalimentación, de inmediato o después de que usted la revise.

Cada curso enciende las partes que usa. Este manual muestra solo las encendidas en este curso; las demás se encienden en Configuración › La IA › Parámetros › Módulos activos. Apagar una parte la oculta y no borra nada.

## Beneficios principales

- Ahorro de tiempo: una tarea que puede durar horas se completa en minutos.
- Personalización: cada estudiante recibe un correo con su nombre y su pregunta asignada.
- Consistencia: todos los estudiantes reciben el mensaje en el mismo formato y en el mismo intervalo de tiempo.
- Trazabilidad: queda un registro verificable de cada envío.
- Disminución de errores: se reducen las omisiones y los envíos duplicados.

## A quién va dirigido este manual

Este manual de usuario está dirigido a docentes y personal administrativo del curso, quienes utilizarán la plataforma en su trabajo diario.

## Conocimiento previo requerido

No se requieren conocimientos de programación para utilizar la plataforma. Sí se espera que el usuario sea capaz de:

- Abrir, editar y guardar archivos en Excel, Google Sheets o programas similares.
- Exportar una hoja de cálculo al formato CSV.
- Usar un navegador web y una cuenta de correo electrónico.
- Identificar aspectos básicos del curso (nombres y correos de los estudiantes).

En caso de no haber trabajado con archivos CSV, la sección «Preparación de los archivos» explica cómo crearlos y exportarlos. La lista de estudiantes y las preguntas también se pueden escribir directamente en la plataforma, sin pasar por una planilla.

## Alcance de la plataforma

Conocer los alcances de la plataforma evita expectativas erróneas y facilita su uso.

La plataforma sí puede:

- Leer la lista de estudiantes y las preguntas en formato CSV, o recibirlas escritas en la propia plataforma.
- Asignar a cada estudiante las preguntas que le corresponden.
- Armar correos personalizados con el nombre del estudiante y su pregunta.
- Enviar los correos de manera masiva desde la cuenta del curso, y programar el envío para una fecha y hora.
- Mostrar una previsualización de los correos antes del envío.
- Registrar qué correos se enviaron correctamente y cuáles fallaron.
- Reenviar solo los correos que presentaron errores.
- Corregir y evaluar las respuestas de los estudiantes.

La plataforma no puede:

- Garantizar que el correo llegue a la bandeja de entrada. La entrega depende del proveedor de correo y de los filtros de spam del destinatario.
- Verificar que las preguntas sean adecuadas pedagógicamente.
- Corregir los datos de los archivos CSV: un correo mal escrito se envía tal cual.
- Deshacer un envío masivo.

## Responsabilidad del usuario

Aunque la inteligencia artificial corrige las respuestas y redacta la retroalimentación, el usuario es responsable del contenido final que se envía a los estudiantes y de las notas. Antes de cada envío masivo previsualice los correos y haga una simulación.

El envío masivo es una acción irreversible.
