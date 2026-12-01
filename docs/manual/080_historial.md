---
titulo: El historial
modulos: siempre
---
La plataforma lleva dos registros: el Historial de los archivos y la lista de «Últimos trabajos». Mirarlos no cambia nada.

## Historial de archivos

Configuración › Registro › Historial lista los cambios hechos a los archivos del semestre (estudiantes, preguntas, prompts, configuración, entregas): cuándo, qué, archivo, quién, antes y después. Se filtra por archivo y muestra los últimos 300.

Cada cambio guarda la versión anterior, que se descarga con «Bajar versión anterior». Para deshacer un cambio, descargue esa versión y vuelva a subirla en su pestaña; el Historial no restaura automáticamente.

El Historial no registra envíos ni correcciones. Eso está en «Últimos trabajos».

## Últimos trabajos

Al pie de Inicio, Tests y Tareas está la lista de envíos, correcciones y demás trabajos (en Inicio, todos; en cada página, los suyos): cuándo, qué, modo (prueba o real), estado, gasto en API y quién lo pidió. Se actualiza automáticamente mientras hay alguno en curso, y «Ver más» trae los anteriores. Un clic en la fila abre la salida completa, con los errores. Los estados de un trabajo se explican en «Datos que procesa la plataforma».

- Un trabajo en curso se puede «Detener»: para antes del estudiante siguiente y lo ya hecho queda guardado.
- Uno programado se anula con «Cancelar».
- Si un trabajo queda «pendiente» mucho tiempo, el motor no lo tomó. Quien instaló el curso lo revisa con `python3 instalar.py estado`.
