---
titulo: Rúbricas
modulos: rubricas
---
<!--
Revisado contra web/public/rubricas.js, rubrica.js, datos.js (Corrección),
modulos/tests/rubrica.py, probar_rubrica.py, corregir_rubrica.py,
evaluar.py y correccion.py (master del 30/11/2026, con «pauta o rúbrica,
nunca las dos»).
-->

Una rúbrica dice, para cada pregunta, qué distingue una respuesta débil de una buena. La IA la propone a partir de los criterios, la pregunta y su pauta, o usted la escribe manualmente; después la revisa, la aprueba y la prueba antes de corregir con ella. Todo está en Configuración › Tests › Rúbricas, instancia por instancia. Esta pestaña aparece cuando el semestre corrige con rúbrica (ver «Corregir con pauta o con rúbrica»).

## Los criterios

Cada criterio tiene cinco niveles. Los que trae la plataforma:

- **Precisión conceptual**: si lo que afirma la respuesta sobre los conceptos del curso es correcto y cubre lo que pide el enunciado.
- **Aplicación a casos y ejemplificación**: cuenta solo en las preguntas que piden un ejemplo, piden aplicar el concepto a una situación o traen un caso. En las que solo piden definir, explicar o comparar, la rúbrica lo marca como que no aplica y no entra a la nota de esa pregunta.
- **Solidez del argumento**: si el paso de la causa a la conclusión está justificado.
- **Originalidad**: si la elaboración es propia. Se evalúa, pero no va a la nota.

## Cambiar los criterios

Cada semestre puede tener los suyos, en Configuración › Tests › Criterios, la pestaña que está junto a Rúbricas. Mientras no se guarde nada ahí, el semestre usa los de la plataforma; el primer «Guardar» los deja como propios del semestre, en `tests_semanales/criterios.json`. «Partir de los de la plataforma» vuelve a poner en pantalla los de la plataforma, sin guardar.

En cada criterio se edita el nombre, «Qué evalúa» y los cinco niveles, del 1 (el más bajo) al 5. La casilla «Solo se evalúa en las preguntas que cumplen una condición» abre «Cuándo aplica», que la IA usa para marcar el criterio como que no aplica en las demás preguntas. La «Guía para la IA» es opcional y lleva una indicación por línea. Las flechas cambian el orden; «Quitar» lo saca al guardar. «+ Agregar criterio» suma uno nuevo, que va a la nota como los demás; su id sale del nombre al guardar y después no cambia, porque las rúbricas guardadas lo usan. Arriba se elige además el «Largo esperado de una respuesta»: de tres a cinco líneas, un párrafo o de dos a cuatro párrafos.

El criterio de originalidad lleva la marca «no suma a la nota». Esa marca no se cambia en esta pestaña, que la guarda como estaba. Es también el que da la originalidad del correo: si lo quita, el correo de una corrección con rúbrica deja de traerla, y la plataforma lo advierte antes.

Cambiar qué evalúa un criterio, sus niveles, su condición, su guía, el orden o el largo esperado deja desactualizadas las rúbricas generadas antes. Cambiar solo el nombre, no. «Ver qué cambia» lo dice antes de guardar: qué criterios cambian y qué rúbricas guardadas quedan desactualizadas, por instancia y pregunta. Si alguna queda así, «Guardar» pide confirmar. Las correcciones ya hechas no cambian; las rúbricas desactualizadas se generan de nuevo en Rúbricas, y mientras tanto esas instancias no se corrigen.

## Generar, revisar y aprobar

La tabla muestra cada pregunta de la instancia con su estado: «sin rúbrica», «propuesta», «aprobada» o «editada». Si la pregunta, la pauta o los criterios cambiaron desde que se generó, aparece además «desactualizada» y qué cambió.

1. «Generar las que faltan» pide a la IA las rúbricas que no existen y rehace las propuestas desactualizadas. No modifica las aprobadas ni las editadas. Consume API y no envía correos.
2. «Ver y editar» abre la rúbrica: los cinco niveles de cada criterio, la casilla «Aplica a esta pregunta» (con «Por qué no aplica») y los referentes: núcleo, elementos requeridos, respuesta esperada y la respuesta típica de un asistente de IA.
3. «Aprobar» la deja lista para corregir. «Guardar cambios» en el editor la deja «editada», que cuenta como aprobada.

Para escribirla usted, use «Escribir manualmente» en la fila de una pregunta sin rúbrica. El editor se abre en blanco, con los criterios ya puestos; no se guarda nada hasta «Guardar cambios», y entonces queda «editada».

«Generar de nuevo» en una fila rehace solo esa rúbrica. Si los grupos tienen versiones distintas de la pregunta, cada versión tiene su fila y su rúbrica: rehace la de esa fila y no modifica las de los otros grupos. Si ya estaba aprobada o editada, la plataforma pide confirmar, porque vuelve a quedar como propuesta. Nada se regenera automáticamente: si cambia la pregunta o la pauta después de aprobar, la rúbrica queda desactualizada hasta que la apruebe de nuevo o la genere otra vez. Si cambiaron los criterios, hay que generarla de nuevo.

## Probarla

En «Probar», la rúbrica corrige respuestas que ya tienen nota y compara las dos notas. Por defecto toma 10 respuestas al azar; se puede elegir otro número o «Todas». Antes de ejecutar la prueba, la plataforma pide confirmar y dice cuántas llamadas a la API hace por respuesta (una por pregunta). No envía correos ni cambia notas. Se puede probar una propuesta antes de aprobarla, pero cada pregunta de la instancia necesita su rúbrica.

La última prueba queda como tabla: alumno, nota antes, nota con la rúbrica, la diferencia y los niveles. «Ver» muestra la respuesta y el porqué de cada nivel, y el archivo se puede descargar.

## Corregir con la rúbrica

Con la rúbrica elegida en Configuración › Tests › Corrección, una instancia se corrige solo si todas sus preguntas tienen la rúbrica aprobada o editada y al día. Si falta una, la instancia no se corrige ni sale feedback, y no se corrige con la pauta en su lugar. La pantalla de Rúbricas lo dice en cada instancia: «✓ Lista: se corrige con la rúbrica», o el aviso de que no se corrige mientras falte alguna aprobada.

Al corregir, la IA pone un nivel de 1 a 5 en cada criterio que aplica, con su porqué. La nota la calcula la plataforma: cada nivel vale 0, 1, 2, 3 y 3 puntos de 3, cada pregunta promedia sus criterios que van a la nota, la corrección promedia las preguntas y la escala del semestre da la nota. La originalidad sale del nivel de ese criterio: Baja bajo 2,5, Media hasta antes de 3,5 y Alta desde 3,5.

Si la IA no entrega una evaluación válida en dos intentos, esa respuesta cuenta como un error de la IA, igual que con la pauta: queda sin leer en el buzón y se corrige en la ejecución siguiente. En Tests › Revisar se pueden cambiar los niveles y su porqué, y la nota se recalcula. El correo al alumno trae cada criterio que aplica con su porqué; el nivel y la nota salen según lo que el semestre muestra en el correo.
