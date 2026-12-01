---
titulo: Datos que procesa la plataforma
modulos: siempre
---
| Dato | De dónde proviene | Para qué se usa |
|---|---|---|
| Nombre y apellido del estudiante | CSV de alumnos | Personalizar el saludo del correo, con la primera palabra |
| Correo electrónico | CSV de alumnos | Dirección de destino, y reconocer de quién es cada respuesta |
| Grupo (control o tratamiento) | CSV de alumnos, o el reparto del primer envío | Elegir la versión de las preguntas, si el curso usa dos grupos |
| Enunciado y pauta de cada pregunta | CSV de preguntas | El enunciado va en el correo; la pauta solo la ve la IA, que corrige con ella |
| Tema, fechas y modo de revisión de la instancia | CSV de preguntas | Asunto del correo, programación del envío y de la evaluación |
| Informe de cada grupo | Entregas de Tareas | Generar la pregunta de cada integrante |
| Textos de los correos e instrucciones de la IA | Configuración › La IA › Prompts | Plantillas de los correos y cómo corrige la IA |
| Respuesta de cada estudiante | Buzón del curso | Corrección |
| Nota, corrección y originalidad | Generado por la plataforma | Retroalimentación, Resultados y reportes |
| Resultado de cada envío | Generado por la plataforma | Registro y reportes |

El detalle de cómo se almacenan y protegen estos datos se explica en la sección «Privacidad, seguridad y protección de datos».

## Resultados que obtendrá

Al finalizar un envío la plataforma entrega:

- El estado de cada correo, ya sea de preguntas o de retroalimentación, en la salida del trabajo: ✓ si se envió, o ✗ con el error si falló.
- Al final de esa salida, un resumen con cuántos se enviaron y cuántos fallaron.
- Las notas y respuestas de cada estudiante, en Resultados.

La salida se abre con un clic en la fila del trabajo, en «Últimos trabajos».

## Estados posibles de un correo

| Estado | Significado |
|---|---|
| Enviado (✓) | Gmail aceptó el correo |
| Fallido (✗) | El envío no pudo realizarse (por ejemplo, error de conexión o de autenticación). La salida muestra el error |

Que el correo aparezca como enviado no garantiza que el estudiante lo haya recibido en su bandeja de entrada: puede haber sido filtrado a spam. Si la dirección no existe, el rebote llega después al buzón del curso. El correo sigue como enviado en la salida del trabajo, y cuando la plataforma encuentra el rebote al revisar el buzón, Inicio avisa en «Requiere atención» qué correo rebota. Las preguntas frecuentes, en «Correos que no llegan», explican cómo hacer seguimiento.

## Estados de un trabajo

Cada envío, corrección u otra tarea que corre en la nube es un trabajo, y aparece en «Últimos trabajos» con su estado:

| Estado | Significado |
|---|---|
| programado · vie 14/11 10:00 | Corre solo a esa hora |
| pendiente | Espera que el motor lo tome |
| corriendo | Está en curso |
| terminado | Terminó. Su salida dice qué hizo |
| fallido | Se detuvo por un error. Su salida muestra cuál |
| cancelado | Alguien lo detuvo o lo anuló antes de que corriera |
