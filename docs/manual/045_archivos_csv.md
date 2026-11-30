---
titulo: Archivos CSV
modulos: siempre
---
La lista de alumnos y las preguntas de Tests se guardan como CSV: una tabla en texto, con la primera fila de encabezados. Se pueden editar directo en Configuración, sin pasar por una planilla, o subir un archivo exportado desde Excel, Google Sheets o LibreOffice.

Lo que acepta el sistema:

- Extensión `.csv`. Un `.xlsx` no se puede subir: hay que exportarlo antes.
- Codificación UTF-8, con o sin BOM, o Windows-1252, que es la que usa Excel en Windows al guardar «CSV (delimitado por comas)».
- Separador coma o punto y coma. Se detecta en la primera fila, y al guardar desde el sitio se conserva el que traía el archivo.
- Encabezados con el nombre exacto, con su mayúscula: «Correo» sirve y «correo» no. Los espacios al inicio y al final del encabezado no importan. El orden de las columnas tampoco.
- Columnas que el sistema no usa: se conservan al guardar y no afectan nada.

El sistema no pone límite de filas ni de tamaño. Tampoco corrige datos: un correo mal escrito se manda tal cual.

Conviene guardar la planilla original aparte. Cada cambio hecho desde el sitio queda en Configuración › Registro › Historial con la versión anterior, que se puede bajar.
