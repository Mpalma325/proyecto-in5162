---
titulo: Qué se hizo y quién lo hizo
modulos: siempre
---
Hay dos registros.

## Historial de archivos

Configuración › Registro › Historial lista los cambios hechos desde el sitio a los archivos del semestre (alumnos, preguntas, prompts, configuración, entregas): cuándo, qué, archivo, quién, antes y después. Se filtra por archivo y muestra los últimos 300. Mirarlo no cambia nada.

Cada cambio guarda la versión anterior, que se baja con «Bajar versión anterior». Para deshacer un cambio se baja esa versión y se vuelve a subir en su pestaña; el Historial no restaura solo.

## Últimos trabajos

Al pie de Inicio, Tests y Tareas está la lista de envíos, correcciones y demás trabajos (en Inicio, todos; en cada página, los suyos): cuándo, qué, modo (prueba o real), estado, gasto en API y quién lo pidió. Se actualiza sola mientras hay alguno en curso, y «Ver más» trae los anteriores. Un clic en la fila abre la salida completa, con los errores.

- Un trabajo en curso se puede «Detener»: para antes del alumno siguiente y lo ya hecho queda guardado.
- Uno programado se anula con «Cancelar».
- Si un trabajo queda «pendiente» mucho rato, el motor no lo tomó. El administrador lo revisa con `python3 instalar.py estado`.
