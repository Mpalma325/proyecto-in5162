# 3. Instalar con el enlace

El enlace de instalación es una página web que hace la instalación por usted: pide los datos del curso, las respuestas del cuestionario y las tres claves, y después crea el sitio, el motor y todo lo demás mientras muestra cada paso. No se instala nada en su computador. La dirección del enlace se la da quien mantiene el sistema.

Necesita las cuatro cuentas de la página 2. Abra el enlace en la misma ventana privada donde tiene abiertas esas sesiones (el Gmail del curso, OpenAI, Cloudflare y su cuenta `@uchile.cl` en Google Cloud): las claves se crean en esa ventana a medida que la página las pide.

El enlace todavía no se ha probado con cuentas reales, solo con una nube de prueba que imita a Google, Cloudflare, OpenAI y Gmail. Si falla, la página 7 instala lo mismo desde la terminal de Google Cloud Shell.

<!-- enlace: inicio -->
## 3.1 Cómo es la página

A la izquierda está la lista de pasos (en un teléfono, arriba). Se avanza con «Siguiente» y se vuelve con «Atrás» o haciendo clic en un paso ya visitado. Debajo de cada paso hay una ayuda que se despliega con las secciones de esta guía que tratan ese paso, y arriba a la derecha está «Guía completa», que abre la guía entera en otra pestaña.

La página guarda en el navegador los datos que no son claves (el código del curso, el nombre, las respuestas del cuestionario, los correos del equipo), así que si la recarga no los pierde. Las claves no se guardan en el navegador: si recarga antes de instalar, hay que pegarlas de nuevo.

Qué pasa con las claves: la contraseña de aplicación, la clave de OpenAI y el token de Cloudflare viajan cifrados (HTTPS) al servicio que hace la instalación. Ahí viven solo en la memoria de su instalación: no se escriben en disco ni en ningún registro, y en lo que la página muestra aparecen tachadas como `••••`. Se borran al terminar la instalación, cuando usted hace clic en «Borrar mis claves de este servicio», o a las dos horas sin uso si la instalación quedó a medias. Las que usa el motor (la del correo y la de OpenAI) quedan guardadas en Secret Manager, en el proyecto de Google Cloud del curso. El token de Cloudflare no queda guardado en ninguna parte: el sitio no lo necesita.

<!-- enlace: google -->
## 3.2 Entrar con Google

El enlace crea el proyecto y el motor con su cuenta de Google, así que lo primero es darle permiso. El enlace admite solo cuentas de la Universidad de Chile (las que terminan en `@uchile.cl`): con esa cuenta se crea el proyecto de Google Cloud (página 2, sección 2.4). Si su cuenta es de otra institución, instale desde la terminal (página 7), que funciona con cualquier cuenta de Google.

1. Haga clic en «Entrar con Google». Se abre una ventana de Google. Si no se abre, el navegador la bloqueó: busque en la barra de direcciones el aviso de ventanas emergentes bloqueadas, permítalas para esta página y haga clic de nuevo.
2. Elija su cuenta `@uchile.cl`, la misma con que creó la cuenta de facturación en la página 2. El proyecto queda a nombre de esa cuenta. Si elige otra, Google responde «Acceso bloqueado» (o `org_internal`): cierre esa ventana y vuelva a hacer clic en «Entrar con Google».
3. Google muestra lo que pide la página: ver la dirección de correo de la cuenta y ver, editar, configurar y borrar sus datos de Google Cloud. Si aparecen casillas, deje marcadas las dos y haga clic en «Continuar». Sin el permiso de Google Cloud la página responde que falta y no deja seguir.
4. La ventana se cierra y la página muestra arriba la cuenta y cuánto le queda al permiso.

**No verificado.** Los rótulos exactos de las pantallas de Google se comprobarán cuando el enlace esté publicado.

### El permiso dura una hora

Google entrega el permiso por una hora. La franja de arriba muestra cuánto queda y el botón «Renovar el permiso», que abre de nuevo la ventana de Google; elija la misma cuenta. Renovarlo no interrumpe nada.

- Para empezar a instalar, al permiso le tienen que quedar al menos 20 minutos. Si queda menos, la página le pide renovarlo antes.
- Durante la instalación, si al permiso le quedan menos de 10 minutos antes de un paso de Google Cloud, la instalación se pausa y la franja de arriba se pone en negrita. Haga clic en «Renovar el permiso» y la instalación sigue sola. Si nadie lo renueva en 30 minutos, se detiene; después de renovarlo, use «Retomar».
- Las etapas de Cloudflare no usan el permiso de Google, así que siguen aunque esté por vencer.

### Si ya tenía una instalación empezada

Si la cuenta tiene una instalación sin terminar, o terminada hace poco, la página lo dice al entrar y ofrece «Ver esa instalación», que lleva a su avance. El servicio guarda una instalación hasta dos horas después de su último movimiento.

### Si ya instaló un curso

Al entrar, la página busca los cursos instalados en los proyectos de Google Cloud de la cuenta y los muestra en «Sus cursos». «Mantener», junto a cada uno, abre sus operaciones de mantenimiento (página 5). Para instalar un curso nuevo, haga clic en «Siguiente».

<!-- enlace: curso -->
## 3.3 El curso

- **Código del curso**, por ejemplo `ABC123`. Puede ir en minúsculas: se pasa a mayúsculas. Letras, números y guiones, empezando por una letra, entre 2 y 21 caracteres. Debajo del campo, la página muestra cómo quedan los nombres: la dirección del sitio y el id del proyecto de Google Cloud.
- **Nombre del curso**, por ejemplo `Taller de Datos`.
- **Firma de los correos automáticos.** Si la deja en blanco, los correos firman «Equipo ABC123». Si quiere otra, escríbala como debe aparecer al final de los correos.

El nombre y la firma no pueden llevar llaves `{ }`, y si parecen una clave o un token la página los rechaza: las claves se piden más adelante, cada una en su paso. Los errores aparecen en rojo bajo el campo al hacer clic en «Siguiente».

<!-- enlace: cuestionario -->
## 3.4 Qué quiere hacer con la plataforma

Ninguna pregunta pide texto libre. Las de alternativas se marcan con un clic, y debajo de cada alternativa aparece lo que hace la plataforma si la elige. Las notas, la exigencia y la hora se escriben en un campo, y si el valor no sirve la página dice por qué bajo la pregunta. Cada pregunta viene con su valor por defecto ya marcado. Solo aparecen las preguntas que corresponden a lo que marcó, así que cambian a medida que responde.

1. Qué quiere hacer. Se pueden marcar varias: Tests por correo, Tareas grupales, Seguir el avance, Analizar las respuestas y Experimento con grupos. Hay que marcar Tests o Tareas, porque lo demás trabaja sobre sus respuestas, y los tres últimos necesitan Tests. Lo que no marque no aparece en el sitio: si elige solo Tests, el menú no muestra Tareas.
2. Con Tests, si llevan nota. «Sin nota» sirve para estudiar cómo responde un grupo: cada estudiante recibe solo comentarios, sin números, y usted ve el logro en porcentaje en Resultados. El correo de la pregunta no promete una nota, la encuesta del final del correo de corrección no pide un número del 1 al 7, y el sitio muestra también Seguir el avance y Analizar las respuestas. Sin nota no se pregunta cómo se califica, la escala ni qué números ve el correo.
3. Con Tests, cómo se corrigen las respuestas: con pauta (la IA pone de 0 a 3 puntos a cada pregunta) o con rúbrica (la IA califica cada criterio en cinco niveles con la rúbrica de la pregunta, y una instancia con alguna rúbrica sin aprobar no se corrige). Es una u otra, nunca las dos, y se cambia después en Configuración › Tests › Corrección. Según lo que elija, el sitio trae «Afinar la pauta» o «Rúbricas por criterio»; ninguna de las dos tiene casilla.
4. Con rúbrica, quién la escribe: la IA la genera y usted la revisa, o la escribe usted en Configuración › Tests › Rúbricas, con «Escribir manualmente». Esta respuesta solo cambia lo que dice «Lo que sigue» al final.
5. Con rúbrica, cuántas veces pasa la IA por cada respuesta. «Una vez» es la corrección de siempre. «Revisada» agrega una revisión del sistema: comprueba que las citas de cada racional estén tal cual en la respuesta y que el nivel que nombra sea el que asigna; si algo falla, la IA corrige de nuevo con el problema a la vista y, si sigue, la corrección espera su revisión con un aviso, aunque la semana esté en automático. «Revisada, y además un comentario enfocado» suma una pasada que escribe para cada alumno un comentario corto con una fortaleza y una mejora, elegidas entre sus propios criterios más altos y más bajos, con citas de su respuesta que el sistema comprueba; va al final del correo. Cada pasada extra es una llamada más a la IA, y se cambia en Configuración › Tests › Corrección.
6. Con Tests, quién decide cuándo le llega la corrección al alumno: usted aprueba cada una, las aprueba solo las primeras semanas, o salen solas.
7. Si llevan nota, cómo se califica: con nota, con porcentaje (de 0 a 100) o con puntaje (de 0 al máximo que elija). El correo de corrección lo rotula «NOTA FINAL», «LOGRO» o «PUNTAJE».
8. Si califica con nota: la nota mínima y la máxima (1,0 y 7,0), la exigencia (60 %, de 0 a 99) y la nota de aprobación, que parte en el punto medio entre la mínima y la máxima (4,0 con la escala de 1 a 7). Con exigencia 0 la nota sube pareja de la mínima a la máxima y no se pregunta la aprobación. Si marcó Tareas, la nota mínima y la máxima se preguntan aunque Tests no lleve nota, porque también son las de Tareas; ahí la mínima va de 1,0 a 6,9 y la máxima llega hasta 10,0.
9. Si califica con puntaje: el puntaje máximo (10).
10. Si llevan nota, qué números ve el alumno en el correo de su corrección: el puntaje de cada pregunta, el total y la calificación; solo el puntaje de cada pregunta; o ninguno. Con «Ningún número», la encuesta del final del correo tampoco pide uno.
11. Con Tests o con Tareas, qué hace la tutoría con las dudas de los alumnos: responde sola una vez al día, responde cuando usted la lance, o no se usa. Con Tests atiende las dudas sobre la corrección y se lanza desde Tests › Responder dudas; si además marcó Tareas, ese mismo botón atiende las dudas sobre el feedback de las tareas. Con solo Tareas, la pregunta habla del feedback de las tareas y se lanza desde Tareas › Responder dudas. Si elige que responda sola, pregunta a qué hora de Chile, en punto (18:00).
12. Con el experimento: en cuántos grupos se divide el curso, de 2 a 50 (2). Parten como «Grupo 1», «Grupo 2»… y en el sitio se les cambia el nombre y el número.

Con las respuestas, el curso parte configurado. Qué partes del sitio se muestran, la tutoría diaria y su hora, el reparto en grupos y las notas de Tareas quedan en los parámetros del sitio. La forma de corregir, la revisión, la escala, cuántos grupos tiene un semestre nuevo, lo que muestra el correo y los textos de los correos de Tests quedan en la plantilla con que se crea cada semestre. Todo se cambia después en el sitio (página 4).

<!-- enlace: correo -->
## 3.5 El correo del curso

Escriba el correo del curso y pegue la contraseña de aplicación. Para crearla, abra el enlace que muestra la página (`myaccount.google.com/apppasswords`) y siga la página 2, sección 2.1. Los espacios de la contraseña no importan. «Mostrar» deja ver lo que pegó, para revisar que llegó entera.

«Comprobar» inicia sesión en los dos servidores de Gmail que usa el sistema, el de envío (SMTP) y el de lectura del buzón (IMAP), y sale sin enviar ni leer ningún correo. Si funciona, responde en verde que el correo inició sesión en los dos. Si Gmail rechaza los datos, dice en cuál de los dos falló; la página 6, «El correo», explica cada mensaje.

Comprobar es opcional: la instalación vuelve a probar el correo al empezar y, si falla, le pide los datos de nuevo en el avance.

<!-- enlace: openai -->
## 3.6 OpenAI

Pegue la clave de la API de OpenAI. Para crearla, abra el enlace que muestra la página (`platform.openai.com/api-keys`) y siga la página 2, sección 2.2. La clave empieza con `sk-`.

«Comprobar» le pide al modelo una respuesta corta, que gasta una fracción de centavo del saldo. Así sabe si la clave sirve y si la cuenta tiene saldo. Si la cuenta no tiene saldo, la página lo dice con el enlace para cargarlo; cárguelo como dice la página 2 (2.2) y vuelva a comprobar. Un pago recién hecho puede tardar unos minutos en verse.

Si la clave sirve pero la cuenta no tiene el modelo que se usa por defecto, la página lo avisa en amarillo y la instalación sigue igual. En la página 4 se elige otro modelo.

<!-- enlace: cloudflare -->
## 3.7 Cloudflare

Haga clic en «el formulario del token». Se abre el formulario de Cloudflare con los seis permisos ya marcados, en la ventana donde tiene la sesión de Cloudflare del curso. Créelo como dice la página 2, sección 2.3, copie el token y péguelo en la página.

«Comprobar» busca la cuenta de Cloudflare con el token, revisa uno por uno los permisos de edición y dice si faltan R2 o Zero Trust:

- Si falta R2, muestra el enlace para activarlo. Actívelo como dice la página 2 (2.3); no cree ningún bucket. Si no lo activa ahora, la instalación se lo pide más adelante y espera.
- Si Zero Trust no está activado, la instalación intenta activarlo sola. Si no puede, le muestra el enlace en el avance y espera.
- Si el token alcanza a varias cuentas de Cloudflare, la instalación le pregunta en el avance cuál es la del curso.
- Si a la página le faltan permisos, los nombra. Lo más simple es crear otro token con el mismo enlace y pegarlo.

<!-- enlace: proyecto -->
## 3.8 Google Cloud

El motor va en un proyecto de Google Cloud solo para este curso. Deje el campo en blanco: la instalación crea el proyecto `abc123-cursos`, lo vincula a la cuenta de facturación y crea una alerta de presupuesto de 1.000 pesos (o 1 dólar o 1 euro, según la moneda de la cuenta de facturación) que avisa por correo a la mitad y al total, sin cortar el gasto.

- El id de un proyecto es único entre todos los proyectos de Google. Si `abc123-cursos` ya es de otra cuenta, la instalación usa otro con cuatro caracteres al final, por ejemplo `abc123-cursos-7f3a`. El id con que quedó aparece al final; anótelo. Para el mantenimiento el enlace encuentra el curso solo, pero si no aparece se lo pide (página 5, sección 5.1).
- Si ya creó un proyecto para el curso, escriba su id (no su nombre): 6 a 30 minúsculas, números y guiones, como aparece en el selector de proyectos de `console.cloud.google.com`. La instalación lo usa y solo lo vincula a la facturación si no lo estaba.
- Si la cuenta del curso no tiene cuenta de facturación, la instalación muestra el enlace para crearla (`console.cloud.google.com/billing/create`) y espera; créela como dice la página 2 (2.4) y haga clic en «Seguir». Si tiene más de una, pregunta con cuál se paga el curso.

El proyecto que crea una cuenta `@uchile.cl` queda dentro de la organización de la Universidad de Chile en Google Cloud. Esa organización deja publicar el motor con acceso abierto, que es lo que necesita el sitio para llamarlo: se comprobó el 21/11/2026 con un curso de prueba.

La región no se pregunta: queda `us-central1`, que entra en la capa gratuita.

<!-- enlace: equipo -->
## 3.9 Quién puede entrar al sitio

Escriba los correos del equipo docente separados por coma, incluido el suyo: `profesor@ejemplo.cl, ayudante@ejemplo.cl`. Entran con un código que les llega al correo, así que no necesitan crear cuentas. Todos tienen el mismo acceso, que incluye enviar correos a los alumnos. Para cambiar la lista más adelante, siga la página 5.

<!-- enlace: revisar -->
## 3.10 Revisar e instalar

La página muestra todos los datos juntos. Las claves aparecen tapadas, con sus últimos cuatro caracteres para reconocerlas. Para cambiar un dato, haga clic en su paso en la lista de la izquierda y después vuelva a «Revisar e instalar».

Haga clic en «Instalar». Si falta un dato o alguno no sirve, la página lo dice y lleva al paso donde está. Si al permiso de Google le quedan menos de 20 minutos, pide renovarlo antes (sección 3.2).

<!-- enlace: avance -->
## 3.11 La instalación

La instalación tarda entre 20 y 40 minutos y sigue sola. La página muestra siete etapas, con la que está en curso marcada:

1. **Comprobar los datos y las cuentas.** Prueba de nuevo el correo, la clave de OpenAI y el token de Cloudflare, activa Zero Trust si hace falta, y crea el proyecto de Google Cloud con su facturación y su alerta.
2. **Sitio, base de datos y archivos en Cloudflare.** Registra la dirección del sitio en workers.dev, crea la base de datos y el almacenamiento, crea las tablas y guarda los parámetros que salen del cuestionario.
3. **El motor en Google Cloud.** Activa los servicios de Google Cloud, crea las colas de trabajos, guarda las claves en Secret Manager, crea la cuenta de servicio del motor con permiso solo sobre lo suyo, y construye y publica el motor. Es la etapa más larga: la construcción tarda varios minutos.
4. **Quién entra al sitio.** Crea en Cloudflare Access la aplicación que cierra el sitio, con la lista de correos.
5. **Publicar el sitio.**
6. **Plantilla de semestre.** Sube la plantilla con que se crea cada semestre: los prompts y correos con el código, el nombre y la firma ya escritos, y la configuración del cuestionario. Un sitio recién publicado puede tardar unos minutos en responder, y mientras tanto aparece `El sitio todavía no responde (...); nuevo intento en 20 s...`. Es normal.
7. **Listo.**

«Registro de consola», debajo de las etapas, muestra todo lo que escribe la instalación, con los mismos mensajes que la terminal: `✓` para lo que quedó bien, `+` para lo creado y `✗` para un problema. La página 7, sección 7.5, explica las líneas de cada etapa.

### Cuando la instalación pregunta algo

Algunos problemas no se resuelven automáticamente: una cuenta de OpenAI sin saldo, R2 sin activar, la cuenta de facturación que falta, un subdominio de workers.dev que ya es de otra cuenta. En esos casos aparece un recuadro azul con lo que pasó, lo que hay que hacer y cómo responder:

- **«Seguir»**, cuando la instalación espera que usted haga algo en otra pestaña (cargar saldo, activar R2, crear la cuenta de facturación). Hágalo y haga clic en «Seguir»: la instalación lo comprueba de nuevo.
- **Un campo con «Seguir»**, cuando pide un dato de nuevo, por ejemplo otra clave. Si lo deja en blanco, se queda el que tenía y se prueba otra vez.
- **Alternativas**, cuando hay que elegir, por ejemplo entre varias cuentas de facturación.
- **«Sí» y «No»**, cuando una comprobación no pudo concluir porque el servicio no respondió: «No» vuelve a pedir el dato y lo prueba de nuevo, y «Sí» sigue sin comprobarlo. Use «Sí» solo si está seguro del dato.

Una pregunta espera 30 minutos. Si nadie responde, la instalación se detiene y se sigue con «Retomar».

### Si cierra la pestaña

La instalación corre en el servicio y sigue aunque se corte la conexión o cierre la pestaña por un tiempo. Para volver, abra el enlace en el mismo navegador: la página encuentra la instalación y muestra su avance. Desde otro navegador o computador, entre con la misma cuenta de Google y haga clic en «Ver esa instalación». Si la instalación pregunta algo o el permiso de Google está por vencer mientras usted no está, espera hasta 30 minutos.

Aun así, deje la pestaña abierta hasta el final. Google Cloud apaga el servicio cuando nadie lo consulta durante unos 15 minutos, y con él se pierde la instalación en curso. Lo creado hasta ese momento queda en sus cuentas: se termina instalando de nuevo con los mismos datos (página 6, «En el enlace»).

**No verificado.** Cuánto mantiene Google Cloud el servicio activo sin la página abierta.

### Detener y retomar

«Detener la instalación» la para antes del siguiente paso. Lo que ya se creó queda creado.

Cuando la instalación se detiene, por usted o por un problema, la página muestra el último mensaje con `✗` y el botón «Retomar». Corrija lo que dice el mensaje y haga clic en «Retomar»: la instalación vuelve a empezar desde el principio, pero lo que ya existe no se vuelve a crear, así que en unos minutos llega a donde quedó. Si el problema era una clave o un dato, cámbielo antes en su paso de la lista y después vuelva al avance. Una clave que corrigió en una pregunta del avance se mantiene al retomar.

«Borrar mis claves de este servicio» borra de inmediato las claves y la instalación detenida del servicio; lo creado en sus cuentas no se modifica. Úselo si va a dejar la instalación a medias. Para seguir después, pegue de nuevo las tres claves en sus pasos y haga clic en «Instalar»: lo que ya existe no se vuelve a crear.

<!-- enlace: final -->
## 3.12 El final

Una instalación completa termina con «ABC123 quedó instalado» y un resumen:

- **Sitio**: la dirección del sitio, por ejemplo `https://abc123.abc123-cursos.workers.dev`. Guárdela en sus marcadores y compártala con el equipo.
- **Entran**: los correos del equipo docente.
- **Inician sesión en**: la dirección de Cloudflare donde el equipo pide el código para entrar, por ejemplo `abc123.cloudflareaccess.com`.
- **Motor**: la dirección del motor. La usa el sitio; solo se abre para diagnosticar un problema (página 6).
- **Proyecto de Google Cloud**: el id del proyecto. Anótelo junto a la dirección del sitio.

«Descargar el manual del curso» baja el manual con solo las secciones de lo que eligió en el cuestionario. La Ayuda del sitio (`/ayuda`) muestra el mismo manual.

Después viene «Lo que sigue, en el sitio»: los pasos de la página 4 que corresponden a lo que eligió, con el lugar del sitio donde se hace cada uno. Si la alerta de presupuesto no se pudo crear, el último punto da la dirección donde se crea manualmente.

Al terminar, el servicio borra las claves de su memoria. La página lo confirma bajo el resumen. La configuración del curso, sin claves, queda guardada en su proyecto de Google Cloud: con ella este mismo enlace encuentra el curso para mantenerlo (página 5).

<!-- enlace: final -->
## 3.13 Entrar al sitio

1. Abra la dirección del sitio.
2. Aparece la página de inicio de sesión de Cloudflare Access, en la dirección del equipo (`abc123.cloudflareaccess.com`). Escriba su correo, que tiene que ser uno de la lista del equipo, y pida el código («Send me a code»).
3. Cloudflare envía un código a ese correo. Si no llega en unos minutos, revise la carpeta de spam.
4. Escriba el código en la página. Se abre el sitio en la página Inicio, con el menú «Inicio», «Tests», «Tareas», «Resultados», «Configuración» y «Cerrar sesión».

La sesión dura 24 horas; después Cloudflare vuelve a pedir el código. Con esto la instalación está completa. La página 4 sigue con el primer semestre.
