---
titulo: Preparación de los archivos
modulos: siempre
---
La calidad de los correos depende de la calidad de los archivos que se carguen. La plataforma no corrige errores en los datos: si un correo está mal escrito en el CSV, el mensaje sale a esa dirección equivocada (o falla, si la dirección no es válida) y deberá corregirse manualmente.

¿Qué necesita preparar?

| Archivo | Contenido | Obligatorio |
|---|---|---|
| CSV de alumnos | Un estudiante por fila, con su nombre y su correo | Sí |
| CSV de preguntas | Una instancia por fila, con sus preguntas y sus pautas | Solo en Tests |

Los dos se pueden escribir directamente en Configuración, sin pasar por una planilla. Si desconoce qué es un archivo CSV, revise «¿Qué es un archivo CSV?» en las preguntas frecuentes.

## Reglas generales de los archivos

Estas reglas aplican tanto al CSV de alumnos como al de preguntas.

| Regla | Detalle |
|---|---|
| Codificación | UTF-8 (con o sin BOM) o Windows-1252, la que usa Excel en Windows al guardar «CSV (delimitado por comas)». Es lo que permite que las tildes y la letra ñ se vean correctamente |
| Separador | Coma (,) o punto y coma (;). La plataforma lo detecta en la primera fila y, al guardar, conserva el que traía el archivo |
| Encabezados | La primera fila contiene los nombres de las columnas, sin filas previas de título |
| Nombres de columna | Exactamente como se indican en este manual, con sus mayúsculas, tildes y espacios. La plataforma distingue mayúsculas: «Correo» sirve y «correo» no. Los espacios al inicio y al final del encabezado no importan |
| Orden de columnas | No importa: las columnas se leen por su nombre |
| Una hoja, una tabla | El archivo contiene una sola tabla: sin celdas combinadas, sin subtotales, sin notas al pie |
| Sin filas vacías | No deje filas en blanco entre registros ni al final del archivo |
| Columnas que no se usan | Puede dejarlas: la plataforma las conserva al guardar y no las toma en cuenta |
| Espacios | La plataforma quita los espacios al inicio y al final de los correos y de las celdas de preguntas |
| Tamaño máximo | La plataforma no pone límite de filas ni de tamaño |
| Extensión | `.csv`. Un archivo `.xlsx` no se puede subir: hay que exportarlo antes |

## Cómo guardar y exportar correctamente

Desde una planilla, guarde una copia en formato CSV:

- Microsoft Excel: Archivo › Guardar como, y en el tipo de archivo elija «CSV UTF-8 (delimitado por comas)». «CSV (delimitado por comas)» también sirve.
- Google Sheets: Archivo › Descargar › «Valores separados por comas (.csv)».
- LibreOffice Calc: Archivo › Guardar como, tipo «Texto CSV (.csv)», y en las opciones de exportación elija el juego de caracteres Unicode (UTF-8).

Los nombres de los menús pueden variar un poco según la versión del programa.

Para cargar el archivo, use «Reemplazar con un CSV…» en la pestaña correspondiente de Configuración (en Preguntas, en la vista «Tabla completa») y después «Guardar cambios». También puede no exportar nada: la lista de estudiantes y las preguntas se editan directamente en Configuración, con «+ Agregar fila» y «+ Nueva instancia».

## Copias de seguridad

Conserve siempre el archivo original en Excel, además del CSV. No sobrescriba el CSV de un envío anterior. Guarde los archivos en una ubicación segura y con acceso restringido.

Cada cambio hecho desde la plataforma queda en Configuración › Semestre › Historial con la versión anterior, que se puede descargar.

## Validación de los archivos al cargarlos

Cuando guarda la lista de estudiantes, la plataforma la revisa antes de aceptarla. Verifica:

- Que exista la columna Correo.
- Que ninguna fila quede sin correo.
- Que ningún correo se repita (sin distinguir mayúsculas).

Si algo falla, no guarda la lista y el aviso dice qué filas revisar. Las preguntas de Tests tienen sus propias revisiones, que se explican con el CSV de preguntas.

La plataforma no revisa el tamaño ni la codificación del archivo, ni el formato de los correos. La validación es una ayuda y no detecta todo: por ejemplo, un correo con formato válido que pertenece a otra persona, o un nombre mal escrito. La revisión final siempre es del usuario.
