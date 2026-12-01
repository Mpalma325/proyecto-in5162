# 3. Instalar

Necesita las cuatro cuentas de la página 2, con la sesión iniciada en la misma ventana del navegador. Cloud Shell trabaja con la cuenta de Google que tenga la sesión abierta, y el proyecto de Google Cloud queda a nombre de esa cuenta. Las claves se crean en esa misma ventana a medida que el instalador las pide.

## 3.1 Abrir Cloud Shell con el sistema

Cloud Shell es una terminal de Google que se abre en el navegador y ya trae los programas que usa el instalador. Hay dos formas de abrirla con el sistema descargado; use una.

### Opción A: el botón

1. Abra este enlace: [Abrir en Cloud Shell](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/Mpalma325/proyecto-in5162)

   La dirección completa es `https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/Mpalma325/proyecto-in5162`.
2. Cloud Shell pregunta si confía en el repositorio. Marque la casilla «Confiar en el repositorio» (Trust repo) y haga clic en «Confirmar» (Confirm). Sin esa casilla, Cloud Shell abre en modo temporal (ephemeral mode) y borra la carpeta al cerrar la sesión, y con ella todo lo que guarda el instalador. Si después ve un aviso de que la sesión está en modo temporal, cierre la pestaña y vuelva a abrir el enlace marcando la casilla.
3. Cloud Shell descarga el sistema en la carpeta `~/cloudshell_open/proyecto-in5162` y abre un editor con una terminal abajo, ya ubicada en esa carpeta. Si no ve la terminal, ábrala desde el menú «Terminal», «Nueva terminal» (New Terminal), y escriba:

   ```
   cd ~/cloudshell_open/proyecto-in5162
   ```

### Opción B: a mano

1. Entre a `shell.cloud.google.com`. También puede abrir `console.cloud.google.com` y hacer clic en el ícono «Activar Cloud Shell» (un recuadro con `>_`, arriba a la derecha).
2. En la terminal, escriba estas dos líneas, presionando Enter después de cada una:

   ```
   git clone https://github.com/Mpalma325/proyecto-in5162
   cd proyecto-in5162
   ```

   El sistema queda en la carpeta `~/proyecto-in5162`.

### Comprobar que está en la carpeta

Escriba `ls instalar.py` y presione Enter. La terminal debe responder `instalar.py`. Si dice `No such file or directory`, no está en la carpeta del sistema: repita el `cd` de la opción que usó.

### Cómo se usa la terminal

- Para pegar, use Ctrl+V o clic derecho y «Pegar» (Paste).
- Cada comando se ejecuta al presionar Enter.
- Para abrir un enlace que muestra el instalador, haga clic en él con la tecla Ctrl presionada; se abre en otra pestaña de la misma ventana. Si no se abre, selecciónelo con el mouse, haga clic derecho, elija «Copiar» (Copy) y péguelo en una pestaña nueva.
- Cuando el instalador pide una clave, lo que escribe o pega no aparece en pantalla. Es lo normal: pegue una sola vez y presione Enter. Después aparece `(recibidos N caracteres)`, que sirve para comprobar que llegó entera; por ejemplo, una contraseña de aplicación de Google pegada con sus espacios da 19. Si la pegó dos veces, el instalador la guarda una sola vez, y quita las marcas que algunas terminales agregan al pegar.
- Ctrl+C detiene el instalador. Se puede volver a correr y retoma donde quedó.
- Deje la pestaña abierta mientras dura la instalación. Si Cloud Shell se desconecta, vuelva a abrirlo, entre a la carpeta con `cd` y corra el mismo comando: el instalador retoma.

## 3.2 Node.js

El instalador necesita Node.js 22 o más nuevo. Si Cloud Shell trae uno más antiguo, el instalador instala la versión 22 con nvm, el programa de versiones de Node que trae Cloud Shell, y muestra algo así:

```
  Node.js v20.19.0: wrangler pide 22 o más. Lo instalo con nvm (un minuto)...
  + Node v22.12.0, instalado con nvm
```

**No verificado.** No se ha comprobado qué versión de Node trae Cloud Shell ni dónde guarda nvm. Si el instalador responde `No pude instalar Node.js 22`, escriba estas dos líneas y corra de nuevo el instalador:

```
nvm install 22
nvm use 22
```

## 3.3 Correr el instalador

Si quiere ver antes todo lo que va a hacer, sin crear ni cambiar nada, corra `python3 instalar.py --simular`. Hace las mismas preguntas, no comprueba las claves, no guarda las respuestas y muestra cada comando en vez de ejecutarlo.

Para instalar, escriba:

```
python3 instalar.py
```

Lo primero que muestra es:

```
Instalación del sistema de tests y tareas para un curso nuevo.
Si algo falla, corríjalo y corra de nuevo: retoma donde quedó.

=== Revisando los programas
  ✓ Python 3.12.3, Node v22.12.0, npx y gcloud
```

Los números de versión pueden ser otros. Cada etapa empieza con una línea `===`. Las líneas con `✓` indican que algo quedó bien, las que tienen `+` indican algo creado y las que tienen `✗` indican un problema; la página 6 explica cada mensaje de error.

## 3.4 Las preguntas

El instalador pregunta en este orden y comprueba cada dato apenas lo escribe. Cada respuesta queda guardada en el archivo `.env` de la carpeta del sistema: si vuelve a correr el instalador, no pregunta de nuevo lo que ya está bien, solo lo muestra (las claves aparecen como `(ya guardada)`).

Cuando una pregunta trae un valor entre corchetes, como `[abc123-cursos]`, presionar Enter sin escribir nada acepta ese valor.

### El curso

```
=== El curso
Código del curso, como lo verán los alumnos (ej. IN3401):
```

Escriba el código, por ejemplo `ABC123`. Puede ir en minúsculas: el instalador lo pasa a mayúsculas.

```
Nombre del curso (ej. Economía de la Empresa):
```

Escriba `Taller de Datos`.

```
Firma de los correos automáticos [Equipo ABC123]:
```

Enter deja la firma que aparece entre corchetes: «Equipo» y el código del curso. Si quiere otra, escríbala como debe aparecer al final de los correos.

El nombre y la firma no pueden llevar llaves `{ }`, y si parecen una clave o un token el instalador los rechaza: las claves se piden más adelante.

### Qué quiere hacer con la plataforma

```
=== Qué quiere hacer con la plataforma
```

Ninguna pregunta pide texto libre. Las de alternativas se responden con el número; debajo de cada alternativa aparece lo que hace la plataforma si la elige. Las notas, la exigencia y la hora se escriben en un campo, y si el valor no sirve el instalador dice por qué y lo pide de nuevo. En todas, Enter acepta lo que aparece entre corchetes. Solo se pregunta lo que corresponde a lo que marcó, así que no siempre son las mismas.

1. Qué quiere hacer. Acepta varios números separados por comas, por ejemplo `1,2`. Las alternativas son Tests por correo, Tareas grupales, Seguir el avance, Analizar las respuestas y Experimento con grupos. Hay que marcar Tests o Tareas, porque lo demás trabaja sobre sus respuestas, y los tres últimos necesitan Tests. Lo que no marque no aparece en el sitio: si elige solo Tests, el menú no muestra Tareas.
2. Con Tests, si llevan nota. «Sin nota» sirve para estudiar cómo responde un grupo: cada estudiante recibe solo comentarios, sin números, y usted ve el logro en porcentaje en Resultados. El correo de la pregunta no promete una nota, la encuesta del final del correo de corrección no pide un número del 1 al 7, y el sitio muestra también Seguir el avance y Analizar las respuestas. Sin nota no se pregunta cómo se califica, la escala ni qué números ve el correo.
3. Con Tests, cómo se corrigen las respuestas: con pauta (la IA pone de 0 a 3 puntos a cada pregunta) o con rúbrica (la IA califica cada criterio en cinco niveles con la rúbrica de la pregunta, y una instancia con alguna rúbrica sin aprobar no se corrige). Es una u otra, nunca las dos, y se cambia después en Configuración › Tests › Corrección. Según lo que elija, el sitio trae «Afinar la pauta» o «Rúbricas por criterio»; ninguna de las dos tiene casilla.
4. Con rúbrica, quién la escribe: la IA la genera y usted la revisa, o la escribe usted en Configuración › Tests › Rúbricas, con «Escribir a mano». Esta respuesta solo cambia lo que dice «Lo que sigue» al final.
5. Con Tests, quién decide cuándo le llega la corrección al alumno: usted aprueba cada una, las aprueba solo las primeras semanas, o salen solas.
6. Si llevan nota, cómo se califica: con nota, con porcentaje (de 0 a 100) o con puntaje (de 0 al máximo que elija). El correo de corrección lo rotula «NOTA FINAL», «LOGRO» o «PUNTAJE».
7. Si califica con nota: la nota mínima y la máxima (1,0 y 7,0), la exigencia (60 %, de 0 a 99) y la nota de aprobación, que parte en el punto medio entre la mínima y la máxima (4,0 con la escala de 1 a 7). Con exigencia 0 la nota sube pareja de la mínima a la máxima y no se pregunta la aprobación. Si marcó Tareas, la nota mínima y la máxima se preguntan aunque Tests no lleve nota, porque también son las de Tareas; ahí la mínima va de 1,0 a 6,9 y la máxima llega hasta 10,0.
8. Si califica con puntaje: el puntaje máximo (10).
9. Si llevan nota, qué números ve el alumno en el correo de su corrección: el puntaje de cada pregunta, el total y la calificación; solo el puntaje de cada pregunta; o ninguno. Con «Ningún número», la encuesta del final del correo tampoco pide uno.
10. Con Tests o con Tareas, qué hace la tutoría con las dudas de los alumnos: responde sola una vez al día, responde cuando usted la lance, o no se usa. Con Tests atiende las dudas sobre la corrección y se lanza desde Tests › Responder dudas; si además marcó Tareas, ese mismo botón atiende las dudas sobre el feedback de las tareas. Con solo Tareas, la pregunta habla del feedback de las tareas y se lanza desde Tareas › Responder dudas. Si elige que responda sola, pregunta a qué hora de Chile, en punto (18:00).
11. Con el experimento: en cuántos grupos se divide el curso, de 2 a 50 (2). Parten como «Grupo 1», «Grupo 2»… y en el sitio se les cambia el nombre y el número.

Con las respuestas, el curso parte configurado. Qué partes del sitio se muestran, la tutoría diaria y su hora, el reparto en grupos y las notas de Tareas quedan en los parámetros del sitio. La forma de corregir, la revisión, la escala, cuántos grupos tiene un semestre nuevo, lo que muestra el correo y los textos de los correos de Tests quedan en la plantilla con que se crea cada semestre. Todo se cambia después en el sitio. Para responder de nuevo el cuestionario, corra `python3 instalar.py cuestionario` (página 5).

### El correo del curso

```
=== El correo del curso (manda las preguntas y recibe las respuestas)
  La contraseña de aplicación se crea en https://myaccount.google.com/apppasswords
  con la sesión del correo del curso (pide la verificación en dos pasos activada).
  Póngale de nombre «Curso ABC123» y copie las 16 letras.
Correo del curso (Gmail o Google Workspace):
Contraseña de aplicación de ese correo (las 16 letras; los espacios no importan):
```

Escriba el correo. Abra el enlace, cree la contraseña de aplicación (página 2, sección 2.1) y péguela. El instalador inicia sesión en los dos servidores de Gmail que usa el sistema, el de envío (SMTP) y el de lectura del buzón (IMAP), y sale sin mandar ni leer ningún correo. Si funciona, responde:

```
  ✓ curso.abc123@gmail.com inició sesión en smtp.gmail.com (envío) y en imap.gmail.com (lectura).
```

Si Gmail rechaza los datos, el instalador dice en cuál de los dos servidores falló y pregunta otra vez los dos datos. El correo aparece entre corchetes (Enter lo deja igual) y la contraseña dice `(Enter para dejarla igual)`. La página 6, «El correo», dice qué hacer con cada mensaje.

### OpenAI

```
=== OpenAI (corrige las respuestas)
  La clave se crea en https://platform.openai.com/api-keys («Create new secret key»).
  La cuenta necesita saldo: https://platform.openai.com/settings/organization/billing
Clave de la API de OpenAI (sk-...):
```

Abra el primer enlace, cree la clave (página 2, sección 2.2) y péguela. El instalador le pide al modelo una respuesta corta, que gasta una fracción de centavo del saldo. Así comprueba que la clave sirve y que la cuenta tiene saldo. Si funciona, responde:

```
  ✓ La clave de OpenAI sirve y la cuenta tiene saldo (una respuesta corta de gpt-5.4-mini).
```

Si responde `✗ La clave sirve, pero la cuenta de OpenAI no tiene saldo (insufficient_quota)...`, cargue saldo como dice la página 2 (2.2), vuelva a la terminal y presione Enter: el instalador deja la misma clave y la prueba de nuevo. Un pago recién hecho puede tardar unos minutos en verse; si el mensaje se repite, espere y presione Enter otra vez. Los demás mensajes de OpenAI están en la página 6.

También puede responder `✓ La clave sirve, pero la cuenta no tiene el modelo gpt-5.4-mini, que es el que se usa por defecto, así que no pude comprobar el saldo...`. La instalación sigue igual. En la página 4 se elige otro modelo; revise el saldo en `platform.openai.com/settings/organization/billing`.

### Cloudflare

```
=== Cloudflare (el sitio, la base de datos y quién entra)
  Abra este enlace con la sesión de Cloudflare del curso iniciada. Es el
  formulario del token con los permisos ya marcados:
  https://dash.cloudflare.com/profile/api-tokens?permissionGroupKeys=...
  Baje hasta el final, haga clic en «Continue to summary», luego en
  «Create Token», y copie el token (Cloudflare lo muestra una sola vez).
Token de la API de Cloudflare:
```

Abra el enlace, cree el token (página 2, sección 2.3) y péguelo. Desde ahí el instalador sigue solo:

```
  ✓ cuenta de Cloudflare: Curso.abc123@gmail.com's Account (0123456789abcdef0123456789abcdef)
  + Zero Trust activado: el equipo inicia sesión en abc123.cloudflareaccess.com
  ✓ El token de Cloudflare sirve y tiene los permisos que hacen falta.
```

La primera línea es la cuenta que encontró con el token; el nombre lo pone Cloudflare. La segunda aparece si Zero Trust no estaba activado y el instalador lo activó. El nombre del equipo sale del código del curso; si ya lo usa otra cuenta de Cloudflare, el instalador prueba con `abc123-curso` y luego con uno al azar. La dirección que muestra es donde el equipo docente inicia sesión.

Otras cosas que pueden pasar en este paso:

- Si Cloudflare no reconoce el token, el instalador responde `✗ Cloudflare no reconoce el token o no está activo...`, muestra de nuevo el enlace y vuelve a pedir el token. Suele pasar cuando el token se copió incompleto.
- Si el token alcanza a más de una cuenta de Cloudflare, el instalador las muestra numeradas y pregunta `¿Cuál es la del curso? (el número)`.
- Si no puede listar las cuentas, pregunta `Account ID de Cloudflare:`. Son 32 letras y números; están en la barra de direcciones de `dash.cloudflare.com`, justo después de `dash.cloudflare.com/`.
- Si no puede activar Zero Trust, responde `✗ No pude activar Zero Trust desde aquí (...)`, muestra un enlace a `one.dash.cloudflare.com` y espera. Actívelo como dice la página 2 (2.3) y presione Enter.
- Si R2 no está activado, muestra el enlace y espera: `Falta activar R2, donde quedan los archivos de cada semestre...`. Actívelo como dice la página 2 (2.3) y presione Enter.

**No verificado.** La activación de Zero Trust desde el instalador no se ha probado en una cuenta nueva. Si Cloudflare exige elegir el plan en el panel antes, el instalador cae en el enlace del punto anterior.

### Google Cloud

```
=== Google Cloud (el motor)
  ✓ gcloud con la sesión de curso.abc123@gmail.com
```

Esta línea dice con qué cuenta de Google trabaja Cloud Shell. Tiene que ser la cuenta del curso, porque el proyecto queda a su nombre. Si muestra otra cuenta, presione Ctrl+C, cierre Cloud Shell y vuelva a abrirlo desde una ventana privada donde solo esté abierta la cuenta del curso.

Al llegar aquí, Cloud Shell puede abrir una ventana «Autorizar Cloud Shell» (Authorize Cloud Shell). Haga clic en «Autorizar».

```
  El motor va en un proyecto de Google Cloud solo para este curso. Si ya
  creó uno, escriba su id; si no, presione Enter y lo creo.
Id del proyecto de Google Cloud [abc123-cursos]:
```

Presione Enter. El instalador crea el proyecto, lo vincula a la cuenta de facturación y crea la alerta de presupuesto:

```
  + proyecto abc123-cursos
  + facturación: abc123-cursos quedó con la cuenta «Mi cuenta de facturación»
  + alerta de presupuesto «ABC123 motor», 1000 CLP: avisa por correo, no corta el gasto
  Región: us-central1 (entra en la capa gratuita; para usar otra, cambie GCP_REGION en el .env antes de instalar)
```

El monto de la alerta va en la moneda de la cuenta de facturación: 1000 si es CLP, 1 si es USD o EUR. Con otra moneda el instalador no la crea y lo dice; en ese caso, o si la creación falla, la instalación sigue y el aviso final recuerda crearla a mano.

Otras cosas que pueden pasar en este paso:

- El id de un proyecto es único entre todos los proyectos de Google. Si `abc123-cursos` ya existe en otra cuenta, el instalador responde `✗ Google no creó el proyecto abc123-cursos (...)` y propone otro id con cuatro caracteres al final, por ejemplo `[abc123-cursos-7f3a]`. Presione Enter.
- Si la cuenta del curso no tiene una cuenta de facturación, el instalador muestra el enlace para crearla (`console.cloud.google.com/billing/create`) y espera. Créela como dice la página 2 (2.4) y presione Enter.
- Si hay más de una cuenta de facturación, las muestra numeradas y pregunta `¿Con cuál se paga este curso? (el número)`.
- Si ya tenía un proyecto, escriba su id en vez de presionar Enter. El instalador lo usa y solo lo vincula a la facturación si no lo estaba.

Google tarda a veces un minuto en dar por vigentes los permisos de un proyecto recién creado, y algunas de sus consultas tienen una cuota por minuto compartida. En esos casos el instalador muestra `Google respondió con un error pasajero (...); reintento en 20 s...` y vuelve a intentar solo; no hay que hacer nada. Si el instalador muestra `✗ No pude vincular la facturación (...)`, da el enlace a la página del proyecto donde se vincula y espera a que presione Enter.

### Quién puede entrar al sitio

```
=== Quién puede entrar al sitio
  Entran con un código que les llega al correo. Todos tienen el mismo acceso,
  que incluye mandar correos a los alumnos.
Correos del equipo docente, separados por coma:
```

Escriba los correos separados por coma, incluido el suyo: `profesor@ejemplo.cl, ayudante@ejemplo.cl`. Para cambiar esta lista más adelante, siga la página 5.

## 3.5 Lo que hace después

Con las respuestas completas, el instalador sigue solo. Muestra bastante texto de los programas que usa (`npm`, `wrangler`, `gcloud`); no hace falta leerlo mientras no aparezca una línea con `✗`. Estas son las etapas, en orden.

### Dependencias del sitio

```
=== Instalando las dependencias del sitio (npm ci)
```

Descarga lo que necesita el sitio para publicarse. Solo ocurre la primera vez.

### Dirección del sitio, base de datos y archivos

```
=== Cloudflare: dirección del sitio, base de datos y archivos
  ✓ el sitio quedará en https://abc123.abc123-cursos.workers.dev
  + base D1 abc123
  + bucket abc123-semestres
```

Si la cuenta de Cloudflare todavía no tiene un subdominio de workers.dev, el instalador registra `abc123-cursos`. El subdominio vale para toda la cuenta y no se puede repetir entre cuentas. Si otra cuenta ya lo usa, el instalador responde `✗ Cloudflare no aceptó el subdominio abc123-cursos (...)` y pregunta otro, con uno propuesto entre corchetes:

```
Subdominio (minúsculas, números y guiones) [abc123-cursos-7f3a]:
```

Presione Enter o escriba otro nombre.

Según la documentación de Cloudflare, el permiso Workers Scripts del token alcanza para registrar el subdominio. Si aun así el instalador responde `✗ Cloudflare no lo aceptó (...). Pruebe con otro.` con todos los nombres que prueba, presione Ctrl+C y créelo desde el panel: en `dash.cloudflare.com`, abra «Workers & Pages» y, en la columna derecha, la opción para elegir o cambiar el subdominio («Subdomain»). Después corra de nuevo `python3 instalar.py`: encuentra el subdominio y no vuelve a preguntar.

### Base de datos y parámetros

```
=== Base de datos: migraciones pendientes
=== Parámetros del sitio, según el cuestionario
```

Crea las tablas del sitio y guarda los parámetros que salen del cuestionario, uno por línea. Por ejemplo:

```
  ✓ el sitio muestra: Tests por correo, Afinar la pauta (lo demás se prende en Configuración › La IA › Parámetros)
  ✓ tutoría automática apagada (se prende en Configuración › La IA › Parámetros)
  ✓ un solo grupo: todos reciben la misma pregunta
  ✓ los correos automáticos llegan a nombre de «Coordinación ABC123»
  (si ya los había cambiado en Configuración › La IA › Parámetros, quedan como los dejó)
```

La primera línea dice qué partes del sitio quedan a la vista; con rúbrica dice «Rúbricas por criterio» en lugar de «Afinar la pauta». Si eligió Tareas, aparecen también la nota mínima y la máxima. La tutoría automática queda apagada salvo que haya elegido que responda sola; en ese caso aparece también la hora. Si vuelve a correr el instalador, estos parámetros no cambian lo que haya cambiado en el sitio. Su lugar en el sitio es Configuración › La IA › Parámetros (la página 4 lo explica).

### El motor en Google Cloud

```
=== Google Cloud: activando las APIs en abc123-cursos
=== Colas de trabajos
=== Secretos (Secret Manager)
=== Permisos
=== Artifact Registry (donde quedan las imágenes del motor)
=== Construyendo y desplegando el motor (la primera vez tarda unos minutos)
```

Activa los servicios de Google Cloud que usa el motor, crea las dos colas (`abc123-trabajos` y `abc123-simulaciones`), guarda las cinco claves en Secret Manager, crea la cuenta de servicio `abc123-motor` con permiso solo sobre esas claves y esas colas, y construye y publica el motor. La construcción es la etapa más larga. Termina con:

```
  ✓ motor en https://abc123-motor-xxxxxxxxxx-uc.a.run.app
```

Un proyecto creado por el instalador con una cuenta @gmail.com no pertenece a ninguna organización, así que este paso no tiene restricciones. Si en cambio escribió el id de un proyecto de una organización (por ejemplo, la de una universidad), lea esto:

**No verificado.** Si la organización tiene la política *Domain Restricted Sharing*, Google no deja publicar el motor con acceso abierto, y el sitio no puede llamarlo. Se detecta así: durante esta etapa aparece un aviso o error de `gcloud` que menciona la política IAM o `allUsers`, o al final `python3 instalar.py estado` muestra `✗ motor responde` (sección 3.7). Si pasa, siga la página 6, «El motor no responde»: ahí está cómo mover el motor a un proyecto «Sin organización».

### Access

```
=== Cloudflare Access: quién puede entrar
Equipo de Access: abc123.cloudflareaccess.com
Agregado el inicio de sesión con código al correo.
Creada: ABC123 sitio (abc123.abc123-cursos.workers.dev)
Creada: ABC123 motor (abc123.abc123-cursos.workers.dev/api/motor)
Creada: ABC123 subir (abc123.abc123-cursos.workers.dev/api/subir)

Pueden entrar: profesor@ejemplo.cl, ayudante@ejemplo.cl
wrangler.abc123.toml actualizado. Falta publicar el sitio.
```

Crea en Cloudflare la aplicación que cierra el sitio, con la lista de correos. Las aplicaciones «motor» y «subir» son excepciones para que el motor pueda hablar con el sitio; esas rutas exigen su propio token.

### Publicar el sitio y subir la plantilla

```
=== Publicando el sitio
=== Plantilla de semestre, con el nombre del curso
```

Publica el sitio y sube la plantilla con la que se crea cada semestre: los prompts y correos, con el código, el nombre del curso y la firma ya escritos, y la configuración y la escala que eligió en el cuestionario. Un sitio recién creado puede tardar unos minutos en responder. Mientras tanto aparece, hasta seis veces:

```
  El sitio todavía no responde (...); reintento en 20 s...
```

Es normal. Termina con:

```
  ✓ 22 archivos nuevos, 0 ya estaban (esos no se tocan)
```

Si no eligió Tests en el cuestionario, son 21: falta la escala de Tests.

## 3.6 El final

Una instalación completa termina así (con sus datos):

```
=== Listo
Sitio:   https://abc123.abc123-cursos.workers.dev
Motor:   https://abc123-motor-xxxxxxxxxx-uc.a.run.app
Entran:  profesor@ejemplo.cl, ayudante@ejemplo.cl
Manual:  /home/usuario/cloudshell_open/proyecto-in5162/manual_abc123.html (también en https://abc123.abc123-cursos.workers.dev/ayuda)
```

Guarde la dirección del sitio en sus marcadores y compártala con el equipo. La del motor la usa el sitio; solo se abre para diagnosticar un problema (página 6).

El manual del curso queda en la carpeta del sistema, junto al `.env`, con solo las secciones de lo que eligió en el cuestionario. La Ayuda del sitio muestra el mismo manual.

Después viene «Lo que sigue, en el sitio»: los pasos de la página 4 que corresponden a lo que eligió en el cuestionario, con el lugar del sitio donde se hace cada uno. Si la alerta de presupuesto no se pudo crear, el último punto da la dirección donde se crea a mano: `console.cloud.google.com/billing/budgets`.

Si usó un proyecto que ya existía, puede aparecer antes un párrafo que empieza con `El motor corre con su propia cuenta de servicio` y muestra uno o dos comandos `gcloud projects remove-iam-policy-binding ...`. Es un paso de seguridad opcional: le quita a la cuenta de servicio por defecto del proyecto permisos que el motor no usa. El sistema funciona sin hacerlo. Si el proyecto es solo para este curso, copie cada comando, péguelo en la terminal y presione Enter. En un proyecto creado por el instalador ese párrafo no aparece, porque la cuenta por defecto no tiene esos permisos.

## 3.7 Comprobar la instalación

En la terminal, escriba:

```
python3 instalar.py estado
```

Solo consulta; no crea ni cambia nada. Con la instalación completa responde:

```
=== Estado de la instalación
  ✓ .env completo
  ✓ token de Cloudflare
  ✓ base D1  (abc123)
  ✓ bucket R2  (abc123-semestres)
  ✓ sitio publicado  (abc123)
  ✓ Access configurado  (abc123.abc123-cursos.workers.dev)
  ✓ migraciones de la base al día
  ✓ proyecto de Google Cloud
  ✓ cola abc123-trabajos
  ✓ cola abc123-simulaciones
  ✓ cuenta del motor  (abc123-motor@abc123-cursos.iam.gserviceaccount.com)
  ✓ secreto abc123-openai
  ✓ secreto abc123-correo-remitente
  ✓ secreto abc123-correo-clave
  ✓ secreto abc123-token-motor
  ✓ secreto abc123-token-web
  ✓ motor desplegado  (https://abc123-motor-xxxxxxxxxx-uc.a.run.app)
  ✓ motor responde  (HTTP 200)
  ✓ plantilla de semestre en el sitio  (HTTP 200, 22 archivos)

Todo en su lugar.
```

Las dos últimas líneas muestran el código HTTP con que respondieron el motor y el sitio. Si alguna falla, la línea muestra el código y el comienzo del texto de la respuesta, por ejemplo `✗ motor responde  (HTTP 403: 403 Forbidden Error: Forbidden Your client does not have permission to get URL /salud from this serv…)`; la página 6, «El motor no responde», dice qué hacer.

Si alguna línea tiene `✗`, corra de nuevo `python3 instalar.py`: crea lo que falta sin tocar lo que ya existe. Una línea con `?` significa que Cloudflare no respondió al consultar; espere unos minutos y vuelva a consultar.

## 3.8 Entrar al sitio

1. Abra la dirección del sitio (`https://abc123.abc123-cursos.workers.dev`).
2. Aparece la página de inicio de sesión de Cloudflare Access, en la dirección del equipo (`abc123.cloudflareaccess.com`). Escriba su correo, que tiene que ser uno de la lista del equipo, y pida el código («Send me a code»).
3. Cloudflare manda un código a ese correo. Si no llega en unos minutos, revise la carpeta de spam.
4. Escriba el código en la página. Se abre el sitio en la página Inicio, con el menú «Inicio», «Tests», «Tareas», «Resultados», «Configuración» y «Cerrar sesión».

La sesión dura 24 horas; después Cloudflare vuelve a pedir el código.

Con esto la instalación está completa. Las claves quedaron guardadas en el `.env` de Cloud Shell y en Secret Manager; si alguna vez hay que cambiar una, la página 5 dice cómo.
