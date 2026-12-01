---
titulo: CSV de preguntas
modulos: tests
---
Una fila es una instancia (un test, un control, una evaluación), con hasta tres preguntas por grupo. Un semestre que subió «Preguntas por test» (Configuración › Semestre › Notas y correo) lee también `P4` y las que siguen, hasta ese número. Lo habitual es prepararla en Configuración › Tests › Preguntas, que escribe estas columnas automáticamente; manualmente conviene modificar solo los textos. La vista «Tabla completa» de esa pestaña tiene «Descargar CSV» para descargar el archivo con sus columnas.

| Columna | Descripción | Tipo de dato | Obligatoria |
|---|---|---|---|
| Instancia | Id de 1 a 999. Correlativo; un id usado no se vuelve a usar | Entero | Sí |
| Tipo | Control, Test, Evaluación, Instancia u otro texto | Texto | No. Vacía: «Instancia» |
| Numero | El número que ven los estudiantes: el «2» de «Control 2» | Entero | No. Vacía: el id |
| Estado | `borrador` o `confirmada` | Texto | No. Vacía: confirmada; un valor desconocido: borrador |
| Envio | Fecha y hora de envío con la zona de Santiago, por ejemplo `2026-10-19T10:15:00-03:00` | Fecha | No |
| Cierre | Fecha y hora de cierre, con el mismo formato. El correo la muestra como fecha de entrega | Fecha | No |
| Revision | `auto` (corrige y envía el feedback) o `revisar` (deja las correcciones en Tests › Revisar) | Texto | No |
| Tema | Va en el asunto y en el correo | Texto | No |
| Fecha de Entrega | Texto libre que se usa si Cierre está vacía | Texto | No |
| G1 P1 a P3 | Enunciados del primer grupo | Texto | Al menos una pregunta en algún grupo |
| G1 Pauta P1 a P3 | Pauta de cada pregunta; solo la ve la IA | Texto | No, pero el editor avisa si falta |
| G2 P1 a P3 y G2 Pauta P1 a P3, y así hasta el último grupo | La versión propia de ese grupo, si la tiene | Texto | No. Vacías o ausentes: el grupo recibe las del primero |

Un semestre con Control y Tratamiento (2026-2 y anteriores) usa `Control P1` a `Control Pauta P3` y `Tratamiento P1` a `Tratamiento Pauta P3`. Un archivo con esas columnas, como el de ejemplo, sirve también en un semestre con grupos: Control se lee como el grupo 1 y Tratamiento como el grupo 2, y al guardar desde la plataforma pasan a llamarse `G1 P1`, `G2 P1`… El formato antiguo, con la columna `Semana` en lugar de `Instancia`, se sigue leyendo.

## Reglas de redacción de las preguntas

- Una instancia por fila, con un id distinto. Cada instancia lleva de una a tres preguntas por grupo, o hasta el tope del semestre, cada una con su pauta.
- Enunciado claro y autocontenido: que se entienda sin necesidad de ver otras preguntas.
- Longitud: la plataforma no corta ni limita el enunciado; va completo al correo.
- Comillas dentro del texto: si el enunciado contiene comillas, escríbalas duplicadas dentro de una celda entre comillas. Por ejemplo: "Explique la frase ""pensar en voz alta""." Excel hace esto automáticamente al exportar.
- Comas y puntos y comas dentro del enunciado: no son un problema si el archivo se exporta correctamente, porque la celda queda entre comillas.
- Saltos de línea dentro de una celda: se respetan. Cada salto de línea del enunciado es un salto de línea en el correo.
- Fórmulas y símbolos matemáticos: escríbalos en texto plano (por ejemplo, x^2 + 3x - 5 = 0). La plataforma no admite LaTeX: el texto llega tal como se escribió, y signos como «x<y» se ven tal cual.
- Caracteres especiales: tildes, ñ, signos de interrogación (¿?) y exclamación (¡!) se admiten siempre que el archivo esté en UTF-8 o Windows-1252.
- Imágenes, tablas o adjuntos: el CSV solo contiene texto, y la plataforma no permite adjuntos.
- La respuesta esperada va en la pauta, que solo ve la IA. No la incluya en el enunciado.
- Revisión previa del contenido: verifique la ortografía y que no existan preguntas duplicadas o contradictorias antes de cargar el archivo. El buscador de la pestaña Preguntas encuentra un texto en todas las instancias.

## Asignación a estudiantes

Todos los estudiantes reciben las preguntas de la instancia. Si el curso usa grupos, la plataforma reparte a los estudiantes entre ellos de manera aleatoria y equilibrada en el primer envío real, y cada grupo recibe su versión de las preguntas o, si no tiene una propia, la del primer grupo.

## Errores comunes en el CSV de preguntas

| Error | Consecuencia | Cómo corregirlo |
|---|---|---|
| Ids repetidos (dos filas con Instancia 3) | La fila repetida no se usa y la plataforma avisa | Dar un id distinto a cada instancia |
| Dos instancias con el mismo tipo y número (dos «Control 2») | La plataforma avisa | Cambiar el número de una |
| La misma pregunta en dos instancias | La plataforma avisa, pero guarda de todos modos y las dos instancias se envían | Si no fue a propósito, cambiar el enunciado de una |
| Enunciado vacío | La instancia no se puede confirmar sin preguntas | Completar o eliminar la pregunta |
| Pauta vacía | El editor avisa que falta la pauta | Escribir la pauta |
| Comillas mal cerradas | El archivo se lee mal y las columnas se desplazan | Reexportar desde la hoja de cálculo; no editar el CSV manualmente |
| Columnas Semana e Instancia a la vez | El archivo da error al leerse | Dejar solo Instancia |
| Respuesta correcta incluida en el enunciado | Se filtra la respuesta a los estudiantes | Llevarla a la pauta |
| Tildes y ñ ilegibles | Preguntas con caracteres extraños | Guardar como CSV UTF-8 |

## Qué revisa la plataforma

Al guardar las preguntas, la plataforma revisa el id de cada instancia (que exista, que sea válido y que no se repita), que no estén a la vez las columnas Semana e Instancia, que no haya dos instancias con el mismo tipo y número, las preguntas vacías o sin pauta, y los cambios que no se permiten en una instancia ya enviada. También avisa si una pregunta se repite entre instancias: compara los enunciados sin tildes, mayúsculas, signos ni espacios de más. Dentro de una misma instancia no cuenta. Ese aviso no impide guardar.
