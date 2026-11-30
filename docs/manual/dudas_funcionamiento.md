# Dudas de funcionamiento

Lo que el código no resuelve y tiene que decidir el equipo. Las preguntas del borrador que sí se respondían leyendo el código ya están en las secciones del manual (y con sus fuentes en `docs/manual_respuestas.md`). Este archivo no sale en el manual.

**1. Nombre del sistema.** El sitio no tiene nombre de producto: cada página se titula con el código del curso. El borrador dice «SISTEMA». Falta decidir el nombre, o dejar el del curso.

**2. Contacto y altas de usuarios.** El manual dice que el acceso lo da «el administrador» y no nombra a nadie. Falta decidir a quién se escribe para pedir acceso o reportar un problema, y por qué canal.

**3. Conservación de los datos.** Los semestres pasados quedan en Cloudflare sin plazo y no se borran solos. Falta decidir cuánto se guardan, quién responde ante un incidente y qué se les informa a los alumnos.

**4. Quién paga la API.** El gasto se cobra a la cuenta de OpenAI cuya clave se instaló, con saldo prepagado. Falta decidir de quién es esa cuenta en un curso nuevo y quién la recarga.

**5. Respuestas tardías.** Hoy la evaluación toma toda respuesta sin leer, llegue cuando llegue; una que llega después de evaluar se corrige en la corrida siguiente, sin marca de atraso. El borrador decía que no se consideran. Falta decidir si se descartan, se marcan o se aceptan.

**6. Rebotes.** Un correo a una dirección que no existe figura como enviado; el rebote llega al buzón del curso y nadie lo registra. Falta decidir si el sistema debe leerlos y avisar en «Requiere atención».

**7. Respuestas abiertas en Gmail.** Una respuesta de Tests que alguien abrió antes de evaluar aparece en «Respuestas fuera de la evaluación» y entra solo si alguien la asigna a su alumno. Falta decidir si basta con eso o si las leídas que responden al hilo deben evaluarse solas.

**8. Cambiar el grupo de un alumno.** El sitio permite cambiarlo a mitad de semestre, y Resultados lo cuenta en el grupo nuevo también en las instancias pasadas. Falta decidir si se bloquea después del primer envío o si se guarda el grupo de cada instancia.

**9. Mover el cierre después de enviar.** Se reprograma la evaluación, pero los alumnos siguen viendo la fecha antigua en su correo. Falta decidir si el sistema les avisa o si queda a cargo del equipo.

**10. Aclaraciones al curso.** No hay forma de mandar un correo libre a todos (una errata en una pregunta ya enviada, por ejemplo); hoy sale por el canal del curso. Falta decidir si hace falta, sabiendo que una respuesta a un correo con el nombre de la instancia en el asunto se tomaría como respuesta al test.

**11. Enviar a un solo alumno.** El envío de Tests va a todos los que no tienen la instancia; no se puede elegir a uno. Falta decidir si hace falta (un alumno que pide reenvío, por ejemplo).

**12. Preguntas repetidas.** El sistema avisa si dos instancias tienen el mismo tipo y número, pero no si una pregunta se repite entre instancias. Falta decidir si debe avisar.

**13. Permisos.** Todas las personas de la lista de acceso pueden hacer lo mismo, incluso mandar correos y cambiar notas. Falta decidir si hacen falta roles, por ejemplo un ayudante que solo mire.

**14. Sesión.** Dura 24 horas desde que se entra, sin cierre por inactividad. Falta decidir si se acorta en computadores compartidos.

**15. Respuestas al feedback de Tareas.** «Responder dudas» atiende solo Tests; las respuestas al feedback de una tarea quedan sin leer y nadie las ve en el sitio. Falta decidir si se atienden o si se avisa a los alumnos que no respondan ese correo.

**16. Celular.** La página se reacomoda en pantallas angostas, pero no se ha probado en un teléfono, y Resultados baja Pyodide. El borrador decía que es «completamente funcional». Falta probarlo antes de prometerlo.

**17. Trato.** El manual le habla al docente de tú, como el sitio; el borrador usaba usted. Falta decidir cuál queda.
