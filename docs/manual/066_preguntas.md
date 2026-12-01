---
titulo: Pestaña Preguntas
modulos: tests
---
Contiene las preguntas del semestre, organizadas por instancias (archivo `preguntas.csv`). No hay un banco del que se repartan preguntas: cada instancia trae las suyas, y las instancias se pueden crear a medida que avanza el semestre.

La vista «Por instancia» edita una a la vez; «Tabla completa» muestra el archivo entero como planilla. El buscador encuentra un texto en todas las instancias.

## Una instancia

«+ Nueva instancia» crea una en borrador. Sus campos:

- **Tipo**: Control, Test, Evaluación u otro texto. Con el número forma el nombre que ven los estudiantes, como «Control 2».
- **Tema**: va en el asunto y en el correo.
- **Envío** y **Cierre**, en hora de Santiago. El cierre es la fecha de entrega que lee el estudiante y la hora en que se evalúa.
- **Preguntas**: de una a tres, o hasta el número que fije «Preguntas por test» en Configuración › Semestre › Notas y correo. Cada una con su **Pauta (solo la ve la IA)**, que dice qué se espera de la respuesta. El editor avisa si falta una pauta.
- **Revisar las correcciones antes de enviarlas**: si está activado, las correcciones esperan en Tests › Revisar; si no, el feedback sale apenas la IA corrige. La primera instancia del semestre comienza con la revisión activada y las siguientes copian el modo de la anterior.

«Vista previa del correo» muestra el correo tal como le llegará al estudiante. El enunciado va como texto: los saltos de línea se respetan y signos como «x<y» se ven tal cual. No hay formato especial (LaTeX, imágenes) ni adjuntos.

## Borrador, confirmada, enviada

- **En borrador** se edita todo y se puede simular el envío, pero no sale nada. «Eliminar» la borra.
- **«Confirmar»** revisa que tenga preguntas, envío futuro y cierre posterior, y programa el envío y la evaluación. **«Confirmar y enviar ahora»** la envía de inmediato.
- **Confirmada y sin enviar**: se cambian enunciados, pautas y cierre. Para cambiar el tipo o el envío hay que volverla a borrador con «Volver a borrador», que anula lo programado.
- **Enviada**: el nombre y el tema quedan fijos, porque de ellos dependen el asunto del feedback y el reconocimiento de las respuestas. Cambiar un enunciado no les llega a quienes ya lo recibieron. Una pauta cambiada cuenta en la corrección siguiente. Mover el cierre reprograma la evaluación, pero los estudiantes siguen viendo la fecha antigua en su correo: hay que avisarles por otro medio.

La plataforma avisa si dos instancias tienen el mismo tipo y número, y si una pregunta ya está en otra instancia: la instancia lleva en la lista la etiqueta «pregunta repetida» y, bajo la pregunta, el aviso dice dónde está, por ejemplo «La pregunta 2 ya está en Control 5.». Es solo un aviso: se guarda de todos modos y las dos instancias se envían.
