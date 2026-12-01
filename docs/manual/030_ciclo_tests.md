---
titulo: Descripción general de un test
modulos: tests
---
La plataforma toma dos archivos CSV, uno con estudiantes y otro con preguntas, y los convierte en correos personalizados que envían las preguntas a cada estudiante. Después corrige sus respuestas. Esta sección explica qué ocurre desde que usted carga los archivos hasta que el estudiante recibe su corrección.

Entender este proceso le ayudará a saber qué parte depende de usted, cuál depende de la plataforma y cuál de la inteligencia artificial.

Los tests se organizan por instancias: un control, un test, una evaluación. Cada instancia tiene de una a tres preguntas (el semestre puede subir el tope hasta nueve), cada pregunta con su pauta, y una fecha de envío y otra de cierre. Todos los estudiantes reciben las mismas preguntas, salvo que el curso use grupos con versiones distintas.

```
Entradas (usted las prepara):
CSV de alumnos y CSV de preguntas
   ▼
1. Validación        ¿formato y datos correctos?
   ▼
2. Confirmación      usted confirma la instancia
   ▼
3. Asignación        qué preguntas recibe cada uno
   ▼
4. Generación        plantilla con nombre y preguntas
   ▼
5. Prueba            usted simula y revisa
   ▼  (usted envía, o se envía automáticamente a su hora)
6. Envío             desde la cuenta del curso
   ▼
7. Registro          enviado o fallido, por estudiante
   ▼
8. Evaluación        la IA corrige al cierre
   ▼  (usted revisa, si la instancia lo pide)
9. Retroalimentación cada estudiante recibe la suya
   ▼
10. Registro         la nota de cada respuesta
```

## Descripción de cada etapa

Entrada: usted prepara y carga el CSV de alumnos y el CSV de preguntas.

1. Validación: el usuario debe revisar que los archivos tengan las columnas obligatorias, el formato correcto y datos coherentes. Si identifica errores puede corregirlos directamente en la plataforma, que también revisa algunos datos al guardar.
2. Confirmación: usted confirma la instancia en Configuración › Tests › Preguntas. Una instancia en borrador se puede simular, pero no se envía. Al confirmarla quedan programados el envío y la evaluación.
3. Asignación: todos los estudiantes reciben las preguntas de la instancia. Si el curso usa grupos, cada estudiante recibe las de su grupo, o las del primer grupo si el suyo no tiene versión propia.
4. Generación: la plataforma genera el correo de cada estudiante con la plantilla del semestre, su nombre y las preguntas de la instancia. Este paso no usa IA.
5. Previsualización: usted realiza una simulación de envío.
6. Envío: los correos salen desde la cuenta del curso, a la hora de envío o cuando usted lo pida.
7. Registro: la plataforma guarda el estado de cada envío.
8. Evaluación: al cierre, la IA corrige cada respuesta con la pauta o con la rúbrica de su pregunta, según cómo corrija el semestre. Antes puede simular la evaluación, que muestra qué respuestas encontró sin llamar a la IA. Lo que llega después del cierre no entra en esta ejecución: queda aparte, como respuesta tardía.
9. Retroalimentación: cada estudiante recibe su corrección por correo. Según la instancia, sale de inmediato o después de que alguien del equipo la apruebe.
10. Registro: la plataforma guarda la nota de cada respuesta, que se ve en Resultados.

El envío de las preguntas y el de la retroalimentación son irreversibles: nunca envíe sin simular antes.

Con la instancia confirmada no hace falta pulsar nada más: el envío y la evaluación se ejecutan automáticamente. La página Tests sirve para adelantar un paso, repetirlo o revisar. Puede haber varias instancias abiertas a la vez.

## Estado de cada estudiante en una instancia

La ficha de cada estudiante, en Resultados › Alumnos, dice en qué estado está en cada instancia:

| Estado | Significado |
|---|---|
| sin responder | Recibió la instancia y no ha respondido |
| en curso, aún sin evaluar | Es la instancia en curso y no hay respuesta suya registrada todavía |
| respondió, sin evaluar | Su respuesta llegó y todavía no se corrige |
| corregida, esperando revisión | La IA la corrigió y la corrección espera que alguien del equipo la apruebe |
| descartada, sin feedback | Alguien del equipo descartó la corrección: no se le envió retroalimentación |
| nota (por ejemplo, «nota 6,5») | La corrección salió, con su nota |
