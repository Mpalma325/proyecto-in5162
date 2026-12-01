---
titulo: Escala de notas y correo de corrección
modulos: tests
---
Se fijan por semestre en Configuración › Semestre › Notas y correo.

## En el correo de corrección, mostrar

«Puntajes y nota», «Solo puntajes» o «Ningún número» (solo los comentarios). La nota se calcula y se guarda de todos modos en los tres casos.

Un curso cuyos Tests no llevan nota usa «Ningún número»: el estudiante recibe solo comentarios y el equipo ve el logro en Resultados. Es lo que deja el instalador cuando se responde «Sin nota».

## Escala de notas de Tests

«El alumno ve» elige cómo se presenta el número al estudiante:

| El alumno ve | El correo dice |
|---|---|
| Nota | `NOTA FINAL: 6,0` |
| Porcentaje | `LOGRO: 67 %` |
| Puntaje | `PUNTAJE: 6,5 / 10`, sobre la máxima de la escala |

Los cálculos son los mismos en los tres: cambia el rótulo, y los campos de abajo pasan a llamarse, por ejemplo, «Porcentaje mínimo» y «Porcentaje máximo». Con porcentaje, lo que corresponde es una escala de 0 a 100; con puntaje, de 0 al puntaje máximo. Con puntaje, el correo no trae además el puntaje total de las preguntas, para no confundirlo con la calificación.

Mínima, máxima y decimales. La escala es lineal o, con «Escala con nota de aprobación (exigencia)», de dos tramos: por ejemplo, un 4,0 al 60 %. La plantilla de los semestres nuevos trae la que se eligió al instalar.

«Ver qué cambia» simula la escala nueva sobre las notas ya guardadas: cuántas cambian y la media antes y después. No guarda nada. «Guardar y recalcular» se habilita después de simular esa misma escala y recalcula todas las notas de Tests del semestre, también las que el estudiante ya vio por correo, sin avisarle. Si alguna nota que cambia ya se comunicó con número, la plataforma pide escribir el identificador del semestre para confirmar. Una nota ajustada manualmente fuera de la escala queda como está.

## Preguntas por test

«Preguntas por instancia» fija cuántas preguntas puede tener cada instancia de Tests en cada grupo: tres si no se cambia, hasta nueve. Al subirlo, el editor de Configuración › Tests › Preguntas deja agregar más, y en el CSV se leen las columnas que correspondan (`G1 P4`, `G1 Pauta P4`…). Una pregunta por sobre ese número no se envía, y la plataforma lo avisa. No se puede bajar de la pregunta más alta que ya usa alguna instancia; el campo dice cuál la usa. Con rúbrica, cada pregunta más necesita su propia rúbrica aprobada.

## Partes del correo de corrección

Esta tabla elige qué partes del bloque de corrección ve el estudiante y con qué rótulo: el título, su respuesta, el puntaje y la justificación de cada pregunta, el puntaje total, la originalidad con su justificación y la retroalimentación. La respuesta, los puntajes y la justificación del puntaje existen solo cuando se corrige con pauta. Un rótulo vacío usa el de siempre, que se ve en gris; uno propio admite hasta 60 caracteres, sin `<` ni `>`.

La «Vista previa» genera el bloque con una corrección inventada, con pauta o con rúbrica, la escala del semestre y los números que este muestra. Lo que oculta «En el correo de corrección, mostrar» sigue oculto aunque aquí esté marcado, y la nota final se muestra u oculta solo con esa opción.

El cambio vale para los correos que se generen desde que se guarda. No cambia notas ni correos ya enviados. Las correcciones de 2026-2, guardadas en HTML, salen como siempre.
