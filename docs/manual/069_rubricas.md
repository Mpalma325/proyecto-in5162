---
titulo: Rúbricas
modulos: rubricas
---
<!--
Revisado contra web/public/rubricas.js, rubrica.js, datos.js (Notas y correo),
modulos/tests/rubrica.py, probar_rubrica.py, corregir_rubrica.py y
correccion.py, con el módulo ya integrado (master del 30/11/2026).
-->

Una rúbrica dice, para cada pregunta, qué distingue una respuesta débil de una buena. La IA la propone a partir de los criterios, la pregunta y su pauta; usted la revisa, la aprueba y la prueba antes de corregir con ella. Todo está en Configuración › Tests › Rúbricas, instancia por instancia.

## Los criterios

Cada criterio tiene cinco niveles. Los que trae la plataforma:

- **Precisión conceptual**: si lo que afirma la respuesta sobre los conceptos del curso es correcto y cubre lo que pide el enunciado.
- **Aplicación a casos y ejemplificación**: cuenta solo en las preguntas que piden un ejemplo, piden aplicar el concepto a una situación o traen un caso. En las que solo piden definir, explicar o comparar, la rúbrica lo marca como que no aplica y no entra a la nota de esa pregunta.
- **Solidez del argumento**: si el paso de la causa a la conclusión está justificado.
- **Originalidad**: si la elaboración es propia. Se evalúa, pero no va a la nota.

## Generar, revisar y aprobar

La tabla muestra cada pregunta de la instancia con su estado: «sin rúbrica», «propuesta», «aprobada» o «editada». Si la pregunta, la pauta o los criterios cambiaron desde que se generó, aparece además «desactualizada» y qué cambió.

1. «Generar las que faltan» pide a la IA las rúbricas que no existen y rehace las propuestas desactualizadas. No toca las aprobadas ni las editadas. Gasta API y no manda correos.
2. «Ver y editar» abre la rúbrica: los cinco niveles de cada criterio, la casilla «Aplica a esta pregunta» (con «Por qué no aplica») y los referentes: núcleo, elementos requeridos, respuesta esperada y la respuesta típica de un asistente de IA.
3. «Aprobar» la deja lista para corregir. «Guardar cambios» en el editor la deja «editada», que cuenta como aprobada.

«Generar de nuevo» en una fila rehace esa rúbrica. Si ya estaba aprobada o editada, la plataforma pide confirmar, porque vuelve a quedar como propuesta. Nada se regenera solo: si cambia la pregunta o la pauta después de aprobar, la rúbrica queda desactualizada hasta que la apruebe de nuevo o la genere otra vez. Si cambiaron los criterios, hay que generarla de nuevo.

## Probarla

En «Probar», la rúbrica corrige respuestas que ya tienen nota y compara las dos notas. Por defecto toma 10 respuestas al azar; se puede elegir otro número o «Todas». Antes de correr, la plataforma pide confirmar y dice cuántas llamadas a la API hace por respuesta (una por pregunta). No manda correos ni cambia notas. Se puede probar una propuesta antes de aprobarla, pero cada pregunta de la instancia necesita su rúbrica.

La última prueba queda como tabla: alumno, nota antes, nota con la rúbrica, la diferencia y los niveles. «Ver» muestra la respuesta y el porqué de cada nivel, y el archivo se puede descargar.

## Corregir con la rúbrica

En Configuración › Semestre › Notas y correo, «Corrección de Tests» elige «Con la pauta» o «Con la rúbrica». Con la rúbrica, cada instancia la usa solo si todas sus preguntas tienen la rúbrica aprobada o editada y al día. Si falta una, la instancia completa se corrige con la pauta y la salida de la evaluación dice qué falta. La pantalla de Rúbricas indica en cada instancia con qué se va a corregir.

Al corregir, la IA pone un nivel de 1 a 5 en cada criterio que aplica, con su porqué. La nota la calcula la plataforma: cada nivel vale 0, 1, 2, 3 y 3 puntos de 3, cada pregunta promedia sus criterios que van a la nota, la corrección promedia las preguntas y la escala del semestre da la nota. La originalidad sale del nivel de ese criterio: Baja bajo 2,5, Media hasta antes de 3,5 y Alta desde 3,5.

Si la IA no entrega una evaluación válida en dos intentos, esa respuesta se corrige con la pauta y queda esperando revisión, aunque la instancia sea automática. En Tests › Revisar se pueden cambiar los niveles y su porqué, y la nota se recalcula. El correo al alumno trae cada criterio que aplica con su porqué; el nivel y la nota salen según lo que el semestre muestra en el correo.
