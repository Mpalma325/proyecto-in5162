---
titulo: Qué verá al ingresar
modulos: siempre
---
Al iniciar sesión se abre la pantalla Inicio. Sus áreas son la barra superior, el semestre, la zona «Requiere atención», el gasto en la API y, al pie, «Últimos trabajos». Si el curso usa Tests, aparecen además el buscador de estudiantes y la instancia en curso.

## Barra superior

La barra de arriba aparece en todas las pantallas. Con ella se mueve por la plataforma.

| Opción | Para qué sirve |
|---|---|
| Inicio | Resumen del semestre y de lo que necesita su atención (esta pantalla) |
| Tests | Enviar, evaluar y revisar las preguntas de cada instancia, si el curso usa Tests |
| Tareas | Generar, enviar y corregir las preguntas de cada tarea, si el curso usa Tareas |
| Resultados | Ver las notas y respuestas de los estudiantes |
| Configuración | Ajustes del semestre, archivos, textos de la IA y registro |
| Ayuda | Este manual |
| Tema: sistema | Cambia la apariencia: cada clic pasa por sistema, claro y oscuro. «Sistema» usa la misma que su computador |
| Cerrar sesión | Sale de la plataforma |

## Semestre y buscador de estudiantes

- Semestre: arriba aparece el semestre con el que trabaja (por ejemplo, «Semestre 2026-2»). Todo lo que ve en la pantalla corresponde a ese semestre. Un clic lleva a Configuración, donde se cambia.
- Buscar alumno: permite ir directamente a la ficha de un estudiante en Resultados. Aparece si el curso usa Tests.

Sin semestre activo, Inicio muestra solo el aviso «No hay un semestre activo» con el enlace a Configuración, donde se crea o se elige.

## Requiere atención

Esta lista muestra lo que tiene pendiente el equipo: respuestas sin nota, correcciones esperando revisión, trabajos que fallaron y precios de la API que faltan. Cada línea tiene un enlace («Ver», «Revisar» o «Cargarlos») que lleva a donde se resuelve.

Arriba de la lista van los avisos sobre los correos de los estudiantes:

- Un correo que rebota, por ejemplo «El correo de Ana Pérez (ana.perez@ejemplo.cl) rebota: corríjalo en Alumnos.». El aviso desaparece al corregir la dirección en la lista de estudiantes.
- Los que empiezan con «Atención:»: un correo repetido en la lista de estudiantes o, si el curso usa Tareas, un estudiante que en la última tarea revisada quedó con dos correos. No bloquean nada, porque hay casos válidos; sirven para revisar antes de que alguien reciba dos correos o quede mal contado.

Si el semestre corrige con rúbrica, la lista dice también qué instancia no se corrige hasta aprobar sus rúbricas, con el enlace «Aprobarlas».

Las dudas de los estudiantes aparecen un momento después que el resto. Si la IA dejó dudas sin responder en los últimos 7 días, la lista dice cuántas esperan a una persona, con el enlace «Ver». Debajo de la lista, una línea dice cuántas respondió la IA desde ayer. Ambas llevan a la lista de dudas, en Tests › «Responder dudas» (en Tareas, si el curso no usa Tests).

Revise esta zona cada vez que ingrese. Si no hay pendientes, la zona no aparece.

## Gasto en la API

Este apartado informa cuánto cuesta utilizar la inteligencia artificial, en dólares. La plataforma muestra tres periodos: los últimos 7 días, los últimos 30 días y el semestre completo. Cada uno incluye el número de llamadas, es decir, las veces que la plataforma consultó a la IA.

En la línea de abajo se desglosa el gasto por tipo de uso: evaluaciones, dudas de alumnos, resúmenes, pruebas de criterio, rúbricas y tareas. Enviar las preguntas no usa la IA y no tiene costo. Responder las dudas de los estudiantes sí: cada duda respondida es una llamada.

Los montos salen de los precios guardados en Configuración › IA › Modelo y tutoría; sin precio, la plataforma muestra los tokens. El gasto se registra desde la fecha indicada en la línea. Los trabajos anteriores que no registraron su costo se calculan con los precios actuales, por lo que esas cifras son aproximadas.

El gasto se cobra a la cuenta de OpenAI cuya clave se instaló. Recargarla es tarea del profesor a cargo del curso.

## Últimos trabajos

Al pie de Inicio está la lista de envíos, correcciones y demás trabajos del semestre, con su estado. Se explica en «El historial».

## Si es su primer ingreso

Si el semestre aún no está creado, Inicio muestra solo el aviso «No hay un semestre activo». Con un semestre recién creado, «Requiere atención» no aparece y el gasto dice «Todavía no hay trabajos con consumo registrado.».

Esto es normal. Para dejar la plataforma lista siga estos pasos en orden:

1. Cree el semestre del curso (sección «El semestre»).
2. Cargue la lista de estudiantes y, si el curso usa Tests, las preguntas.
3. Siga la guía de uso.
