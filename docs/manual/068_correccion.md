---
titulo: Corregir con pauta o con rúbrica
modulos: tests
---
<!--
Revisado contra web/public/datos.js (vistaCorreccion, CORRECCIONES),
modulos.js (conCorreccion), inicio.js (avisoSinRubricas),
modulos/tests/corregir_rubrica.py y evaluar.py, master del 30/11/2026.
-->

Cada semestre corrige sus Tests de una sola forma: con la pauta o con la rúbrica de cada pregunta. Se elige en Configuración › Tests › Corrección y se aplica con «Guardar». Vale para lo que se corrija desde ese momento; lo ya corregido no cambia.

| Corrección | Qué hace la IA | Qué se ve en Configuración |
|---|---|---|
| Con pauta | Pone de 0 a 3 puntos a cada pregunta según su pauta | IA › Probar criterio |
| Con rúbrica | Califica cada criterio en cinco niveles con la rúbrica de la pregunta | Tests › Rúbricas |

Nunca se usan las dos a la vez, y la Ayuda muestra solo las secciones de la forma elegida.

## Si falta una rúbrica

Con rúbrica, cada pregunta de la instancia necesita su rúbrica aprobada (o editada) y al día con la pregunta, la pauta y los criterios. Mientras falte una, esa instancia no se corrige con nada: la evaluación no lee el buzón, no envía feedback y el trabajo queda fallido, con una salida que dice qué falta. Las respuestas quedan en el buzón. La evaluación fallida no se repite automáticamente: después de aprobar las rúbricas, ejecútela desde Tests › «2 · Evaluar respuestas».

Inicio lo avisa en «Requiere atención», por ejemplo «Control 2 no se corrige hasta aprobar sus rúbricas: P1 sin rúbrica.», con el enlace «Aprobarlas». El envío de las preguntas no depende de las rúbricas: la instancia se envía a su hora de todos modos.

Las rúbricas se generan, se escriben y se aprueban como explica la sección «Rúbricas».
