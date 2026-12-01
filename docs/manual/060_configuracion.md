---
titulo: Configuración inicial
modulos: siempre
---
Antes de enviar las primeras preguntas, la plataforma necesita conocer tres aspectos:

- De qué semestre se trata.
- Quiénes son los estudiantes y qué preguntas se usarán.
- Cómo debe corregir la inteligencia artificial (IA) y qué dicen los correos.

Todo esto se realiza en la pantalla Configuración. Se configura una vez por semestre y después solo se ajusta lo que cambie. La cuenta desde la que se envían los correos se fijó al instalar el curso y no se cambia aquí (ver «Cuenta de correo remitente»).

## Antes de comenzar

Tenga listo lo siguiente:

- Su sesión iniciada.
- La lista de estudiantes y, si el curso usa Tests, las preguntas: en CSV o para escribirlas en la plataforma.
- El nombre del semestre, por ejemplo `2027-1`.

## La pantalla de configuración

Para entrar, haga clic en Configuración en la barra superior.

La pantalla tiene dos zonas:

- Barra de estado del semestre: muestra el semestre con el que se trabaja y si lo básico está cargado.
- Pestañas de configuración: están agrupadas en cinco bloques.

| Bloque | Pestañas | Para qué sirve |
|---|---|---|
| Semestre | Alumnos · Historial | Quiénes son los estudiantes y el registro de los cambios hechos a los archivos |
| Tests | Preguntas · Corrección · Rúbricas · Criterios · Notas y correo | Las preguntas, cómo se corrigen, la escala de notas, cuántas preguntas lleva cada instancia y lo que muestra el correo de corrección |
| Tareas | Entregas · Feedback · Contexto · Escala y tolerancias | Configuración de las tareas y de su evaluación |
| IA | Prompts · Probar criterio · Modelo y tutoría | Las instrucciones de la IA y los textos de los correos, el modelo, la tutoría automática y los precios de la API |
| Todos los semestres | General | Las partes que usa el curso, el remitente de los correos, los grupos y las credenciales |

Casi todo es del semestre elegido arriba. Valen para todos los semestres General, Modelo y tutoría y la escala de Tareas; cada sección lo indica.

Solo se ven los bloques y las pestañas de las partes que usa el curso. Rúbricas, Criterios y Probar criterio dependen de cómo corrige el semestre (Tests › Corrección): con rúbrica se ven Rúbricas y Criterios, y con pauta, Probar criterio.

La pestaña activa aparece resaltada con una línea azul arriba.

## General

Lo que está en Configuración › General, en el bloque «Todos los semestres», rige para cualquier semestre desde el próximo trabajo.

- **Módulos activos**: las partes de la plataforma que usa el curso. Lo que se desactiva deja de verse en el menú, en las pestañas y en este manual; no se borra nada y al activarlo vuelve como estaba. Hace falta dejar Tests o Tareas. Afinar la pauta (Probar criterio) y Rúbricas no tienen casilla: van con la corrección del semestre, que se elige en Configuración › Tests › Corrección.
- **Remitente de los correos**: el nombre que ve el estudiante, por ejemplo «Coordinación del curso». La dirección no cambia.
- **Grupos**: si se reparte a los estudiantes en grupos y la semilla del sorteo; debajo, cuántos grupos tiene el semestre elegido arriba y cómo se llaman. Aparece con «Experimento con grupos» activado y sigue a la vista mientras el reparto esté activado, para poder desactivarlo.
- **Credenciales**: la clave de la IA y la contraseña del correo no pasan por la plataforma. Las cambia quien instaló el curso, con `python3 instalar.py credenciales`.
