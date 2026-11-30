---
titulo: Parámetros
modulos: siempre
---
Configuración › La IA › Parámetros. A diferencia del resto de Configuración, valen para todos los semestres, desde el próximo trabajo.

- **Módulos activos**: las partes del sitio que usa el curso. Lo que se apaga deja de verse en el menú, en las pestañas y en este manual; no se borra nada y al prenderlo vuelve como estaba. Hace falta dejar Tests o Tareas.
- **Modelo**: el modelo de la IA, la temperatura (más baja, más pareja) y el máximo de tokens por respuesta. Si el feedback llega cortado, se sube el máximo.
- **Remitente de los correos**: el nombre que ve el alumno, por ejemplo «Coordinación del curso». La dirección no cambia.
- **Precios de la API**: dólares por millón de tokens, de la página de precios del proveedor. Sirven para mostrar el gasto; sin precio, el sitio muestra tokens.
- **Credenciales**: la clave de la IA y la contraseña del correo no pasan por el sitio. Las cambia el administrador con `python3 instalar.py credenciales`.

Las secciones de un módulo (la escala de Tareas, los grupos, la tutoría automática) aparecen solo si su módulo está encendido. Los grupos y la tutoría siguen a la vista mientras estén encendidos, aunque su módulo esté apagado, para poder apagarlos.
