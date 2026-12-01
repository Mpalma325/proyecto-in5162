# Guía de instalación

Esta guía instala, para un curso, una copia propia del sistema de tests semanales y tareas: un sitio web desde el que el equipo docente opera el curso, un motor en Google Cloud que manda las preguntas y corrige las respuestas, y un correo del curso por donde salen y llegan los mensajes. Se sigue en orden, una página después de otra.

| Página | Qué se hace | Tiempo |
|---|---|---|
| [1. Antes de empezar](01_antes_de_empezar.md) | Qué se crea, qué se paga y qué hay que decidir antes | 10 minutos de lectura |
| [2. Cuentas y claves](02_cuentas_y_claves.md) | Crear las cuentas del curso en Gmail, OpenAI, Cloudflare y Google Cloud; cómo se crean las claves que pide la instalación | 30 minutos |
| [3. Instalar con el enlace](03_instalar.md) | Abrir el enlace de instalación, responder sus pasos, pegar las claves, seguir el avance y entrar al sitio | 30 a 40 minutos |
| [4. Primer semestre](04_primer_semestre.md) | Crear el semestre, cargar alumnos y preguntas, simular y hacer el primer envío | 30 minutos |
| [5. Mantenimiento](05_mantenimiento.md) | Desde el enlace o la terminal: revisar el estado, actualizar, cambiar una clave o quién entra, responder de nuevo el cuestionario, desmontar el curso | Consulta |
| [6. Problemas](06_problemas.md) | Cada mensaje de error de la instalación y del sitio, y qué hacer | Consulta |
| [7. Instalar desde la terminal](07_instalar_terminal.md) | Lo mismo que la página 3, con el instalador en Google Cloud Shell: para cuentas de otras instituciones, si el enlace falla, y para mantener desde la terminal | 30 a 40 minutos |

## Lo que necesita tener a mano

- Un computador con un navegador. No se instala nada en él: la instalación corre en un servicio en Google Cloud y se sigue desde la página del enlace. La dirección del enlace se la da quien mantiene el sistema.
- Una cuenta `@uchile.cl` para Google Cloud: el enlace admite solo cuentas de la Universidad de Chile. Con una cuenta de otra institución, use la página 7.
- Una tarjeta de crédito. Google Cloud la pide para activar la facturación aunque no cobre, OpenAI cobra por adelantado y Cloudflare puede pedirla para activar sus planes gratuitos.
- Un teléfono, para la verificación en dos pasos del correo del curso.
- Una hora sin interrupciones para las páginas 2 y 3.

En la página 2 se crean las cuatro cuentas, que es lo único que se hace manualmente de principio a fin. La instalación hace el resto: pide cada clave con el enlace a la página donde se crea, encuentra la cuenta de Cloudflare, activa Zero Trust, crea el proyecto de Google Cloud, lo vincula a la facturación y deja una alerta de presupuesto.

En la página del enlace, cada paso tiene abajo una ayuda con las secciones de esta guía que lo tratan, y «Guía completa» abre la guía entera.

## Cómo leer esta guía

Lo que aparece `así` se escribe o se copia tal cual. ABC123, «Taller de Datos», profesor@ejemplo.cl y curso.abc123@gmail.com son ejemplos: cámbielos por los datos de su curso.

Los botones y menús se nombran como aparecen en cada servicio. Google muestra su consola y su cuenta en español; Cloudflare y OpenAI muestran sus paneles en inglés, así que esos rótulos van en inglés.

La instalación todavía no se ha probado de punta a punta en una cuenta nueva, y el enlace solo se ha probado con una nube de prueba. Los puntos que no se han comprobado contra los servicios reales están marcados con **No verificado**, y cada uno dice cómo revisarlo y qué hacer si falla.
