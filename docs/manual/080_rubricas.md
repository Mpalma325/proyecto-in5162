---
titulo: Rúbricas
modulos: rubricas
---
<!--
Comportamiento descrito por el equipo y por modulos/tests/rubrica.py y
probar_rubrica.py. La pantalla de rúbricas y la opción «pauta»/«rubrica» del
semestre las agrega el módulo `rubricas`, que se integra aparte: al juntarlo,
revisar los nombres de botones y pestañas de esta sección contra la página.
-->

Una rúbrica dice, para cada pregunta, qué distingue una respuesta débil de una buena. Se genera a partir de criterios, se revisa en el sitio y se aprueba antes de usarla.

## Los criterios

Cada criterio es una dimensión con cinco niveles. Los que trae el sistema:

- **Precisión conceptual**: si lo que afirma la respuesta sobre los conceptos del curso es correcto y cubre lo que pide el enunciado.
- **Aplicación a casos y ejemplificación**: cuenta solo en las preguntas que piden un ejemplo, piden aplicar el concepto a una situación o traen un caso. En las que solo piden definir, explicar o comparar, la rúbrica lo marca «no aplica» y no entra a la nota de esa pregunta.
- **Solidez del argumento**: si el paso de la causa a la conclusión está justificado.
- **Originalidad**: si la elaboración es propia. Se evalúa, pero no suma a la nota.

## Generar, revisar y aprobar

La IA proyecta los criterios sobre cada pregunta y su pauta: escribe los cinco niveles de cada criterio para esa pregunta y lo que se espera de la respuesta. Lo generado queda como propuesta, que se edita y se aprueba en el sitio. Si después cambian la pregunta, la pauta o los criterios, la rúbrica figura como desactualizada.

Generar gasta API y no manda correos.

## Probarla antes de aprobarla

La prueba corrige con la rúbrica una muestra de respuestas ya corregidas (diez al azar, por defecto) y compara la nota que sale con la que propuso la IA con la pauta. No manda correos ni cambia notas. Gasta API.

Cada nivel vale un puntaje (0, 1, 2, 3 y 3). Por pregunta se promedian los criterios que van a la nota y que aplican a esa pregunta, y la nota sale de la escala del semestre.

## Corregir con pauta o con rúbrica

El semestre elige si Tests corrige con la pauta o con la rúbrica. Con «rúbrica», se usa solo en las instancias que tienen aprobadas las rúbricas de todas sus preguntas; las demás siguen corrigiendo con la pauta.
