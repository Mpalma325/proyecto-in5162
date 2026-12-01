---
titulo: Errores frecuentes en Tests y qué hacer
modulos: tests
---
| Situación | Qué hacer |
|---|---|
| Eligió la instancia equivocada y todavía no envía | Cambie la instancia en el selector y vuelva a revisar la tarjeta antes de enviar |
| Desmarcó «Solo simular» por error | Si no ha confirmado, vuelva a marcar la casilla o cancele la confirmación. Si ya envió, vea la fila siguiente |
| Envió la instancia equivocada | El envío no se puede deshacer. Avise de inmediato a los estudiantes por otro medio. Si queda programado algo que ya no corresponde, anúlelo en «Últimos trabajos» con «Cancelar» |
| Detectó un error en una pregunta ya enviada | No se puede corregir lo enviado, y la plataforma no envía aclaraciones al curso: avise a los estudiantes por otro medio. Si el error está en la pauta, corríjala en Preguntas antes de evaluar; la corrección siguiente usa la pauta nueva |
| Algunos correos fallaron | Revise la salida del envío, que muestra el error de cada uno. Corregida la causa, vuelva a pulsar «Enviar preguntas»: solo les llega a quienes no la tienen |
| Quiere evaluar antes del cierre | Se puede, desde «2 · Evaluar respuestas». Lo que llegue antes del cierre entra en la evaluación programada; lo que llegue después queda como respuesta tardía |
| Un estudiante respondió después del cierre | Su respuesta no se corrige automáticamente. Aparece en Tests › Evaluar respuestas, «Respuestas tardías»: elija «Corregir ahora», «Programar» o «No corregir» |
| La evaluación falló con «✗ No se corrige: este semestre corrige con rúbrica y falta aprobar alguna.» | Apruebe las rúbricas que faltan en Configuración › Tests › Rúbricas (Inicio dice cuáles) y vuelva a ejecutar la evaluación desde «2 · Evaluar respuestas». Las respuestas siguen en el buzón |
| Inicio dice que el correo de un estudiante rebota | Corrija la dirección en Configuración › Tests › Alumnos y vuelva a pulsar «Enviar preguntas»: le llega a quien no tiene la instancia |
| El botón no deja enviar de verdad | La instancia está en borrador. Confírmela en Configuración › Tests › Preguntas |
| Un trabajo se queda en «pendiente» | Espere unos minutos; puede cerrar la página, el trabajo sigue en la nube. Si no avanza, el motor no lo tomó: quien instaló el curso lo revisa con `python3 instalar.py estado` |
| Intentó enviar una instancia ya enviada | La plataforma no la envía dos veces: solo le llega a quien no la tiene. Si todos la tienen, el trabajo dice «Nada por enviar.» |
| Una pregunta muestra caracteres extraños | El CSV de preguntas venía en una codificación distinta de UTF-8 y Windows-1252. Corríjala en Preguntas, o guarde el archivo como «CSV UTF-8» y súbalo de nuevo, antes de enviar |
