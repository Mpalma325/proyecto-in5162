# 1. Antes de empezar

<!-- enlace: inicio -->
## Qué se crea

El instalador crea todo en cuentas del curso. En Cloudflare publica el sitio, con una base de datos (D1) y un almacenamiento de archivos (R2) donde quedan los alumnos, las preguntas, los prompts y las notas de cada semestre; el sitio queda cerrado con Cloudflare Access, que solo deja entrar a los correos que indique. En Google Cloud despliega el motor en Cloud Run, que es el que envía los correos, lee las respuestas y llama a OpenAI; las claves del correo y de OpenAI quedan guardadas en Secret Manager y no pasan por el sitio. Después de instalar, el curso se opera desde el sitio y no depende de ningún computador en funcionamiento.

<!-- enlace: inicio -->
## Qué se paga

Con el uso de un curso, el sitio y el motor quedan dentro de los planes gratuitos de Cloudflare y Google Cloud. Esto es lo que da cada plan gratuito y lo que usó IN5162, el curso donde se desarrolló el sistema:

- Cloud Run (el motor): 180.000 segundos de CPU al mes, unas 50 horas de trabajos. En IN5162, un mes normal ronda una hora.
- Cloudflare R2 (los archivos): 10 GB. IN5162 usa del orden de 100 MB por semestre, casi todo en entregas de tareas.
- Cloudflare Workers y D1 (el sitio y la base): 100.000 visitas y 5 millones de lecturas al día. IN5162 usa unos cientos.
- Cloudflare Access (quién entra): 50 personas.
- Secret Manager y Artifact Registry (claves e imágenes del motor): 6 versiones de secretos y 0,5 GB. El sistema usa 5 secretos y el instalador deja solo las 2 últimas imágenes del motor.

Lo que se paga es OpenAI, por cada llamada al modelo: al corregir una respuesta, al generar el resumen de una semana, al responder dudas y, en las tareas, al generar y corregir las preguntas. El monto depende de cuántos alumnos, preguntas y semanas tenga el curso y del modelo elegido; el proyecto no tiene medido el gasto de un semestre completo. Como referencia, la documentación del proyecto muestra un trabajo de 3 llamadas con el modelo por defecto (gpt-5.4-mini) que costó US$ 0,0097 con los precios de ese momento. Después de instalar, la página Inicio del sitio muestra el consumo de cada trabajo y del semestre: en dólares si carga los precios del modelo en Configuración › IA › Parámetros (página 4), y en tokens si no.

Para que no haya sorpresas hay dos topes. En OpenAI se carga un saldo prepagado sin recarga automática (página 2): el gasto no puede pasar de ese saldo. En Google Cloud el instalador crea una alerta de presupuesto de 1.000 pesos (o 1 dólar o 1 euro, según la moneda de la cuenta de facturación), que avisa por correo a la mitad y al total; la alerta no corta el gasto.

<!-- enlace: inicio, curso -->
## Qué decidir antes

1. **El código del curso**, por ejemplo `ABC123`. Va en el asunto de los correos que reciben los alumnos y en el nombre de todo lo que se crea: el sitio queda en `https://abc123.abc123-cursos.workers.dev`, el proyecto de Google Cloud se llama `abc123-cursos` y el motor `abc123-motor`. Admite letras, números y guiones, empieza con una letra y tiene entre 2 y 21 caracteres. Cambiarlo después equivale a instalar de nuevo.
2. **El nombre del curso** («Taller de Datos») y **la firma de los correos**. El nombre va en los prompts de corrección. Los correos los envía el sistema, así que por defecto firman con el equipo y el código, «Equipo ABC123», y no con una persona; así no hay que cambiar nada cuando el curso cambia de profesor. Si prefiere otra firma, el instalador la pregunta, y en cada semestre se puede editar en los prompts de correo. Ninguno de los dos puede llevar llaves `{ }`.
3. **Quiénes entran al sitio**: los correos del equipo docente. Todos tienen el mismo acceso, y ese acceso incluye enviar correos a los alumnos. Entran con un código que les llega al correo, así que no necesitan crear cuentas.
4. **Qué cuentas son dueñas de todo.** Use una cuenta de Gmail del curso (por ejemplo curso.abc123@gmail.com) para el correo, OpenAI y Cloudflare. Para Google Cloud use una cuenta `@uchile.cl`, que es la única que admite el enlace de instalación (página 3); si el curso tiene una propia, como in5162@uchile.cl, prefiérala a la suya. Los motivos:
   - Las cuentas del curso sobreviven al cambio de ayudantes o de profesor. Con una cuenta personal, el proyecto de Google Cloud queda a su nombre y hay que traspasarlo si usted deja el curso.
   - Las cuentas de la universidad (Google Workspace) pueden tener desactivadas las contraseñas de aplicación o el acceso IMAP, que el sistema necesita para el correo. No se ha probado con una cuenta `@uchile.cl`; una cuenta @gmail.com no tiene esas restricciones. Para Google Cloud, en cambio, la organización de la Universidad de Chile sí deja publicar el motor: se comprobó el 21/11/2026.
   - El correo tiene que ser solo de este curso. El sistema toma de la bandeja de entrada los correos sin leer que responden a sus preguntas; si otra persona u otro curso usa ese buzón, las respuestas se mezclan.

   Si su cuenta es de otra institución, instale desde la terminal (página 7): ahí Google Cloud puede ir con el Gmail del curso.

<!-- enlace: inicio -->
## Datos de los alumnos

El sistema guarda nombres, correos, respuestas y notas de los alumnos en Cloudflare, los procesa en Google Cloud (región us-central1, en Estados Unidos) y envía las respuestas a OpenAI para corregirlas. Si su universidad tiene reglas sobre dónde pueden estar los datos de los estudiantes, revíselas antes de cargar la lista real del curso.

## Qué hay que anotar

Nada antes de instalar. Las claves se crean durante la instalación: cuando el instalador necesita una, muestra el enlace a la página donde se crea, y la clave se pega apenas aparece. Así no quedan claves copiadas en un archivo del computador.

Al terminar, anote la dirección del sitio y el id del proyecto de Google Cloud, que el enlace muestra en su resumen final (página 3, sección 3.12). Para el mantenimiento (cambiar una clave, cambiar quién entra, traer una versión nueva) se vuelve al mismo enlace con la misma cuenta de Google, que encuentra el curso en su proyecto; el id sirve si no aparece (página 5).
