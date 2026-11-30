---
titulo: Qué hace el sistema
modulos: siempre
---
<!--
Fuentes del manual de usuario. Cada archivo es una sección; «modulos» dice con
qué módulos de MODULOS (web/public/modulos.js) se muestra: «siempre», o ids
separados por coma (basta uno encendido). El orden es el del nombre del archivo.
Se arma con `python -m modulos.manual` (ver modulos/manual.py); la página
/ayuda usa web/public/manual.js, que sale del mismo comando con --sitio.
Los comentarios como este no salen en el manual.
-->

El sistema manda preguntas por correo a los alumnos del curso, lee sus respuestas en el buzón del curso y las corrige con un modelo de lenguaje (la IA). Se usa desde el navegador y no hay nada que instalar.

Cada curso enciende las partes que usa. Este manual muestra solo las encendidas en este curso; las demás se prenden en Configuración › La IA › Parámetros › Módulos activos. Apagar una parte la oculta y no borra nada.

## Qué hace la IA y qué no

- Corrige cada respuesta con la pauta de su pregunta y redacta el comentario que recibe el alumno.
- No escribe los correos con las preguntas: salen de una plantilla del semestre, iguales para todos salvo el nombre.
- Puede equivocarse. Por eso las correcciones se pueden revisar y editar antes de que salgan.

El equipo docente responde por lo que se envía a los alumnos y por las notas, aunque la IA haya participado.

## Antes de usarlo con un curso real

Conviene confirmar con la institución que se puede mandar correos masivos desde la cuenta del curso, usar IA en la comunicación con los alumnos y procesar sus nombres y correos con proveedores externos. Lo que recibe cada proveedor está en «La IA y los datos».

Conviene también avisar a los alumnos desde qué dirección les llegarán los correos y que respondan siempre a ese mismo correo.
