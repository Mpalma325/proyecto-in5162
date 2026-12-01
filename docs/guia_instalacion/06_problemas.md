# 6. Problemas

<!-- enlace: avance -->
## Cómo falla el instalador

Cuando un paso no se puede completar, el instalador se detiene y muestra:

```
✗ <qué pasó y qué hacer>

Cuando esté corregido, corra de nuevo el mismo comando: retoma donde quedó.
```

Siempre se resuelve igual: corrija lo que dice el mensaje y corra de nuevo el mismo comando. Las preguntas ya respondidas no se repiten y lo que ya se creó no se duplica. Si lo detiene con Ctrl+C, muestra `Interrumpido. Se puede correr de nuevo: retoma donde quedó.`

Cuando la falla viene de un programa externo (`gcloud`, `wrangler`, `npm`, `node`), el mensaje empieza con `Falló:` seguido del comando, y debajo vienen las últimas líneas que escribió ese programa. La causa está en esas últimas líneas.

Algunas comprobaciones no pueden concluir porque el servicio no respondió. En ese caso el instalador pregunta:

```
No se pudo comprobar. ¿Continuar de todos modos? (s/N):
```

Presionar Enter (no) vuelve a preguntar el dato y a comprobarlo. Escribir `s` sigue sin comprobar; úselo solo si está seguro del dato y el servicio sigue sin responder después de varios intentos.

Si instala con el enlace, vea antes «En el enlace». Esta página sigue el orden de la instalación. Busque el mensaje con Ctrl+F.

## En el enlace

El enlace de instalación (página 3) corre el mismo instalador, así que los mensajes de esta página son los mismos. Cambia la forma de responder:

| En la terminal | En el enlace |
|---|---|
| Presione Enter (para seguir, o para dejar el mismo dato) | «Seguir», con el campo en blanco si lo hay |
| Responda `s` a `¿Sigo de todos modos?` | «Sí» |
| Presione Enter en `¿Sigo de todos modos? (s/N)` | «No» |
| Corra de nuevo el mismo comando | «Retomar» |
| Ctrl+C | «Detener la instalación» |
| Abra el enlace con Ctrl y clic | Haga clic en el enlace: se abre en otra pestaña |

Cuando la instalación se detiene, el último mensaje con `✗` dice qué pasó, y debajo aparece «Retomar». Lo que ya se creó no se vuelve a crear.

<!-- enlace: google -->
### Al entrar con Google

**`No se pudo abrir la ventana de Google. Revise que el navegador no bloquee las ventanas emergentes de esta página.`** El navegador bloqueó la ventana. En la barra de direcciones aparece un ícono de ventana bloqueada: haga clic en él, elija permitir las ventanas emergentes de esta página y vuelva a hacer clic en «Entrar con Google».

**`Se cerró la ventana de Google antes de terminar.`** Se cerró la ventana antes de elegir la cuenta o de aceptar los permisos. Si Google mostró «Acceso bloqueado» o `org_internal`, la cuenta no es `@uchile.cl`: vuelva a entrar y elija su cuenta de la Universidad de Chile. Con una cuenta de otra institución, instale desde la terminal (página 7).

**`El enlace admite solo cuentas @uchile.cl, y entró con ....`** Entre de nuevo con su cuenta `@uchile.cl`.

**`Google dio el permiso sin «Ver, editar, configurar y borrar sus datos de Google Cloud». ...`** En la pantalla de permisos de Google quedó sin marcar la casilla de Google Cloud. Entre de nuevo y déjela marcada.

**`Google no reconoce el permiso o ya venció. Entre de nuevo con Google.`** o **`La sesión venció o no existe. Entre de nuevo con Google.`** Haga clic en «Entrar con Google» (o en «Renovar el permiso», arriba) con la misma cuenta. Si tenía una instalación en curso, la página la vuelve a mostrar.

**`Entró con ..., pero la instalación es de .... Renueve el permiso con ....`** Al renovar eligió otra cuenta de Google. Haga clic de nuevo en «Renovar el permiso» y elija la cuenta que nombra el mensaje.

**`Demasiados intentos de entrar. Espere unos minutos.`**, **`Demasiados pedidos seguidos. Espere un minuto.`** o **`Demasiadas comprobaciones seguidas. Espere unos minutos.`** El servicio limita cuántas veces se puede entrar y comprobar claves seguidas. Espere y siga.

<!-- enlace: avance, revisar -->
### Durante la instalación

**`Al permiso de Google le queda poco. Renuévelo antes de empezar.`** Para empezar, al permiso le tienen que quedar 20 minutos. Haga clic en «Renovar el permiso», arriba, y después en «Instalar» o «Retomar».

**`Al permiso de Google le quedan ... minutos: renuévelo para seguir. La instalación espera.`** La instalación se pausó antes de un paso de Google Cloud. Haga clic en «Renovar el permiso» con la misma cuenta: sigue sola.

**`Nadie renovó el permiso de Google. Renuévelo y use «Retomar»: sigue donde quedó.`** o **`Google rechazó el permiso: venció o se revocó. ...`** Renueve el permiso y haga clic en «Retomar».

**`La pregunta quedó 30 minutos sin respuesta. Use «Retomar» para seguir.`** Haga clic en «Retomar»: la instalación vuelve a hacer la misma pregunta.

**`Ya tiene una instalación corriendo. Espere a que termine.`** o **`Ya hay una instalación de ABC123 corriendo.`** Hay otra instalación de su cuenta o de ese curso en marcha, quizá en otra pestaña. Entre con la misma cuenta y use «Ver esa instalación».

**`Hay varias instalaciones corriendo ahora. Pruebe de nuevo en unos minutos.`** El servicio atiende pocas instalaciones a la vez. Espere y haga clic de nuevo en «Instalar».

**`No encuentro esa instalación. Si pasaron más de dos horas, se borró.`**, o la página dice `El servicio ya no tiene su instalación anterior`. El servicio borra una instalación dos horas después de su último movimiento, y también la pierde si se reinicia. Lo creado sigue en sus cuentas: entre con Google, pegue de nuevo las tres claves y haga clic en «Instalar» con los mismos datos. Lo que ya existe no se vuelve a crear.

**`Hay datos que corregir antes de instalar.`** seguido de nombres de campos. La página lleva al paso del primero; el error está en rojo bajo el campo.

**`✗ Error inesperado del servicio: ...`** Haga clic en «Retomar». Si se repite en el mismo punto, mande el mensaje completo a quien mantiene el sistema; mientras tanto puede instalar desde la terminal (página 7).

## Al abrir Cloud Shell

**`git clone` responde `Repository not found` o pide usuario y contraseña.** La dirección del repositorio está mal escrita o el repositorio no es público. Copie la dirección exacta de la página 7; si el error sigue, avise a quien mantiene el sistema.

**`ls instalar.py` responde `No such file or directory`.** No está en la carpeta del sistema. Escriba `cd ~/cloudshell_open/proyecto-in5162` (si usó el botón) o `cd ~/proyecto-in5162` (si clonó el repositorio manualmente).

**Cloud Shell abrió con otra cuenta de Google.** Cierre la pestaña de Cloud Shell, abra una ventana privada, inicie sesión solo con la cuenta del curso y abra Cloud Shell desde ahí.

## Antes de las preguntas

**`Este instalador necesita Python 3.11 o más nuevo (tiene ...).`** Cloud Shell trae una versión más nueva, así que este mensaje no debería aparecer ahí. Si aparece, escriba `python3 --version` y mande el resultado a quien mantiene el sistema.

**`No se pudo instalar Node.js 22. En Cloud Shell: nvm install 22 && nvm use 22, y corra de nuevo.`** Cloud Shell trae una versión de Node más antigua y el instalador no logró instalar la 22 con nvm. Escriba `nvm install 22`, luego `nvm use 22`, y corra de nuevo el instalador. Ver página 7, sección 7.2.

**`Falta npx. Cloud Shell lo trae; si corre en otro equipo, instálelo.`**, lo mismo con `gcloud`, o **`No se encontró el programa «...». ¿Está instalado y en el PATH?`** Está corriendo el instalador fuera de Cloud Shell. Ábralo en Cloud Shell (página 7, sección 7.1).

**`Se cortó la entrada antes de terminar las preguntas.`** Se presionó Ctrl+D o se cortó la conexión mientras el instalador esperaba una respuesta. Corra de nuevo.

**`Falta este dato.`** Presionó Enter sin escribir nada en una pregunta que no tiene valor por defecto. Escriba el dato.

<!-- enlace: curso -->
## El curso

**`Solo letras, números y guiones, empezando por una letra (ej. IN3401).`** El código tiene un carácter no permitido (espacio, punto, tilde) o empieza con un número. Escríbalo de nuevo, por ejemplo `ABC123`.

**`IN5162 ya está instalado manualmente y se actualiza con motor/desplegar.ps1 y npm run deploy. Este instalador es para cursos nuevos.`** Escriba el código de su curso.

**`No puede quedar vacío: va en los prompts y en los correos.`** o **`Sin llaves { }: los correos las usan para sus campos.`** Escriba el nombre del curso o la firma sin llaves.

**`Parece una clave o un token, no un nombre: eso va más adelante, donde se pide.`** Pegó una clave donde iba el nombre del curso o la firma. Escriba el nombre; las claves se piden después, cada una en su pregunta.

<!-- enlace: cuestionario -->
## Qué quiere hacer con la plataforma

Si una respuesta no sirve, el instalador dice por qué con `✗` y repite la pregunta.

**`Marque Tests por correo o Tareas grupales: lo demás trabaja sobre sus respuestas.`** Marcó solo Seguir el avance, Analizar las respuestas o el experimento. Agregue Tests, Tareas o ambos.

**`... trabaja sobre las respuestas de los tests: marque también Tests por correo.`** (o `trabajan`, si son varios). Seguir el avance, Analizar las respuestas y Experimento con grupos necesitan Tests. Márquelo, o quite esas alternativas.

**`En Tareas la nota mínima va de 1,0 a 6,9.`** o **`En Tareas la nota máxima llega hasta 10,0.`** Con Tareas, la nota mínima y la máxima también son las de Tareas, que tienen esos límites. Escriba un valor dentro del rango.

**`Tiene que ser mayor que la nota mínima (...).`** o **`... menor que la nota máxima (...)`**. La nota máxima va sobre la mínima, y la de aprobación, entre las dos.

**`Solo horas en punto, como 18:00.`** La tutoría corre a la hora en punto. Escriba, por ejemplo, `18` o `18:00`.

<!-- enlace: correo -->
## El correo

**`No parece un correo (nombre@dominio.cl).`** Revise que el correo esté completo, sin espacios.

El instalador inicia sesión primero en el servidor de envío (SMTP, `smtp.gmail.com`) y después en el de lectura del buzón (IMAP, `imap.gmail.com`). Cada mensaje dice cuál de los dos falló.

**`Gmail rechazó el correo o la contraseña de aplicación al iniciar sesión para enviar (SMTP, smtp.gmail.com). Revise que la cuenta tenga verificación en dos pasos y que la contraseña sea una de aplicación (myaccount.google.com/apppasswords), no la de siempre.`** Las causas posibles son cuatro: pegó la contraseña normal de la cuenta, la verificación en dos pasos no está activa, la contraseña de aplicación se borró o se anuló (Google las anula al cambiar la contraseña de la cuenta), o el correo tiene un error. Cree una contraseña de aplicación nueva (página 2, sección 2.1) y péguela cuando el instalador la pida de nuevo.

**`Gmail aceptó la contraseña para enviar (SMTP), pero rechazó el inicio de sesión para leer el buzón (IMAP, imap.gmail.com): ...`** El correo y la contraseña están bien, pero la cuenta no deja leer el buzón por IMAP, que es como el sistema recibe las respuestas de los alumnos. Después de los dos puntos viene el motivo que dio Gmail.

- Si el correo es de Google Workspace (por ejemplo, de una universidad), el administrador desactivó IMAP. Use una cuenta @gmail.com: active en ella la verificación en dos pasos, cree una contraseña de aplicación (página 2, sección 2.1) y escriba ese correo y esa contraseña cuando el instalador los pida de nuevo.
- **No verificado.** Con una cuenta @gmail.com no debería pasar. Si pasa, abra Gmail con esa cuenta, haga clic en el engranaje, «Ver todos los ajustes», pestaña «Reenvío y correo POP/IMAP», y revise que el acceso IMAP esté habilitado. Guarde los cambios, vuelva a la terminal y presione Enter dos veces: el instalador deja el mismo correo y la misma contraseña y los prueba de nuevo.

**`No se pudo conectar a smtp.gmail.com:587, el servidor de envío (SMTP) (...). ¿Hay conexión?`**, **`El envío (SMTP) funcionó, pero no se pudo conectar a imap.gmail.com:993, el servidor de lectura (IMAP) (...). ¿Hay conexión?`** o **`El servidor de envío (SMTP, smtp.gmail.com) cortó la conexión (...).`** (o lo mismo con el de lectura). Gmail no respondió. Presione Enter para reintentar. Si sigue igual después de unos minutos y está seguro de la contraseña, responda `s`.

<!-- enlace: openai -->
## OpenAI

El instalador prueba la clave pidiéndole al modelo una respuesta corta. Así sabe si la clave sirve y si la cuenta tiene saldo.

**`La clave sirve, pero la cuenta de OpenAI no tiene saldo (insufficient_quota). Cargue saldo en platform.openai.com/settings/organization/billing y presione Enter para probar de nuevo; ...`** La cuenta no tiene saldo o no tiene un medio de pago registrado. Cargue saldo como dice la página 2, sección 2.2, vuelva a la terminal y presione Enter: el instalador deja la misma clave y la prueba de nuevo. Un pago recién hecho puede tardar unos minutos en verse; si el mensaje se repite, espere y presione Enter otra vez.

**`OpenAI rechazó la clave (401). Se copió incompleta o se borró: cree otra en platform.openai.com/api-keys y péguela.`** Como OpenAI no vuelve a mostrar una clave, cree otra (página 2, sección 2.2) y péguela.

**`La clave no tiene permiso para usar los modelos (...). Cree otra en platform.openai.com/api-keys con «Permissions» en «All» y péguela.`** La clave se creó con permisos restringidos. Cree otra como dice la página 2, sección 2.2, con «Permissions» en «All», y péguela. La clave anterior se puede borrar en la misma página.

**`OpenAI respondió 429: demasiadas llamadas seguidas con esta clave. Espere un minuto y presione Enter dos veces: ...`** OpenAI limita cuántas llamadas por minuto acepta de cada cuenta. Espere un minuto y presione Enter dos veces: la primera responde que no a `¿Sigo de todos modos?` y la segunda deja la misma clave, que se prueba de nuevo.

**`OpenAI no deja usar esta clave (403: ...). Revise en platform.openai.com que la cuenta y el proyecto de la clave estén activos.`** Después de «403:» viene el motivo que dio OpenAI. Entre a `platform.openai.com` con la cuenta del curso y resuelva el aviso que muestre sobre la cuenta. Si el proyecto de la clave fue archivado, cree una clave nueva en el proyecto por defecto (página 2, sección 2.2) y péguela.

**`La clave sirve, pero la cuenta no tiene el modelo gpt-5.4-mini, que es el que se usa por defecto, así que no se pudo comprobar el saldo. ...`** No detiene la instalación. Después de instalar, en el sitio, abra Configuración › IA › Parámetros y cambie el modelo por uno que su cuenta de OpenAI tenga disponible (página 4, sección 4.1). Revise también el saldo en `platform.openai.com/settings/organization/billing`: esta prueba no alcanzó a comprobarlo.

**`No se pudo conectar a OpenAI (...)`** o **`OpenAI respondió ...: ...`** OpenAI no respondió bien. Presione Enter para reintentar; si después del número viene un mensaje de OpenAI, ese mensaje dice la causa.

<!-- enlace: cloudflare -->
## Cloudflare: token, cuenta, Zero Trust y R2

**`Cloudflare no reconoce el token o no está activo. Revise que lo haya copiado entero, o cree otro con el enlace.`** El token se copió incompleto, venció o se borró. El instalador muestra de nuevo el enlace: cree otro token (página 2, sección 2.3) y péguelo. Cloudflare no vuelve a mostrar un token, así que el anterior no se puede recuperar.

**`El Account ID son 32 letras y números. Está en la barra de direcciones de dash.cloudflare.com, justo después de dash.cloudflare.com/.`** El instalador pregunta el Account ID solo si no pudo listar las cuentas con el token. Lo que pegó no tiene el formato: abra `dash.cloudflare.com` con la cuenta del curso y copie de la barra de direcciones las 32 letras y números que siguen a `dash.cloudflare.com/`.

**`El token es válido pero no encuentro la cuenta .... Revise el Account ID.`** La cuenta guardada no es la que alcanza el token, o el token se creó apuntando a otra cuenta en «Account Resources». El instalador vuelve a pedir el token: presione Enter para dejar el mismo, y busca de nuevo la cuenta con él. Si el mensaje se repite, cree un token nuevo con el enlace.

**`Al token le faltan permisos: ... Edítelo en My Profile → API Tokens y agréguelos (sobre esta cuenta).`** El mensaje nombra los permisos que faltan, y el instalador muestra de nuevo el enlace del token. Lo más simple es crear un token nuevo con ese enlace, que trae los cinco permisos marcados, y pegarlo. También puede agregar los permisos al token que ya tiene:

1. Entre a `dash.cloudflare.com/profile/api-tokens`.
2. En la fila del token, abra el menú «...» y elija «Edit».
3. Agregue una fila por cada permiso que falta, con «Account» en la primera lista y «Edit» en la tercera.
4. Haga clic en «Continue to summary» y luego en «Update token». El token sigue siendo el mismo.
5. Vuelva a la terminal y presione Enter: el instalador deja el mismo token y lo revisa de nuevo.

**`Falta activar R2, donde quedan los archivos de cada semestre. Actívelo con el plan gratuito en ...`** Abra el enlace, active R2 (página 2, sección 2.3), vuelva a la terminal y presione Enter. Si R2 todavía no aparece activado, el instalador muestra el mismo mensaje y espera otra vez.

**`✗ No se pudo activar Zero Trust desde aquí (...). Actívelo en ...: elija un nombre de equipo y el plan Free.`** El instalador intentó activar Zero Trust con tres nombres de equipo y Cloudflare no lo aceptó; entre paréntesis viene el motivo. Abra el enlace, actívelo (página 2, sección 2.3), vuelva a la terminal y presione Enter.

**`Cloudflare no respondió al revisar: ... No se pudieron comprobar esos permisos.`** Presione Enter para reintentar.

**No verificado.** La revisión del token no se ha probado con tokens creados como tokens de la cuenta («Account API Tokens»). El enlace del instalador crea un token de usuario; si usó otro tipo y el instalador no lo reconoce, cree el token con el enlace.

<!-- enlace: proyecto -->
## Google Cloud: proyecto y facturación

**`gcloud no tiene una sesión iniciada. En Cloud Shell viene iniciada; si no, corra: gcloud auth login`** Cierre Cloud Shell y vuelva a abrirlo. Si sigue igual, escriba `gcloud auth login`, abra el enlace que muestra, elija la cuenta del curso, copie el código que da Google, péguelo en la terminal y corra de nuevo el instalador.

**`✓ gcloud con la sesión de ...` muestra otra cuenta.** Presione Ctrl+C y abra Cloud Shell con la cuenta del curso (ver «Al abrir Cloud Shell»).

**`El id del proyecto (no el nombre): 6 a 30 minúsculas, números y guiones, como aparece en console.cloud.google.com.`** Escribió el nombre de un proyecto, o un id con caracteres no permitidos. Presione Enter para aceptar el id que propone el instalador, o copie el id desde el selector de proyectos de la consola.

**`✗ Google no creó el proyecto ... (...)`** Entre paréntesis viene el motivo que dio Google, y el instalador propone otro id. Según el motivo:

- Si dice que el id ya existe o está en uso, es de otra cuenta de Google. Presione Enter para aceptar el id nuevo.
- Si habla de las condiciones del servicio (Terms of Service), la cuenta del curso nunca entró a la consola. Entre a `console.cloud.google.com` con esa cuenta, acepte las condiciones (página 2, sección 2.4), vuelva a la terminal y presione Enter.
- Si habla de una cuota de proyectos («quota»), la cuenta llegó al máximo de proyectos que Google le permite. Borre un proyecto que no use en `console.cloud.google.com` o escriba el id de uno que ya exista.

**`Google Cloud pide una cuenta de facturación con tarjeta, aunque el uso de un curso quede dentro de la capa gratuita. Créela con la cuenta del curso en ...`** La cuenta del curso no tiene ninguna cuenta de facturación abierta. Créela como dice la página 2, sección 2.4, vuelva a la terminal y presione Enter.

**`✗ No se pudieron listar las cuentas de facturación (...).`** Google no respondió a la consulta. Presione Enter para reintentar, o escriba el id de la cuenta de facturación: está en `console.cloud.google.com/billing`, en la columna «ID de la cuenta de facturación», y tiene la forma `XXXXXX-XXXXXX-XXXXXX`. Si lo escribe con otra forma, el instalador responde `✗ El id tiene tres grupos de 6 letras o números separados por guiones.` y pregunta de nuevo.

**`✗ No se pudo vincular la facturación (...). Vincúlela en ...`** Abra el enlace, elija la cuenta de facturación del curso, vuelva a la terminal y presione Enter. Entre paréntesis viene el motivo que dio Google; si habla de permisos, Cloud Shell está abierto con una cuenta que no administra esa cuenta de facturación.

**`Google respondió con un error pasajero (una cuota por minuto, o un permiso recién creado que todavía no rige); nuevo intento en ... s...`** Es normal justo después de crear el proyecto. El instalador reintenta tres veces, esperando cada vez un poco más. Si después de eso el paso falla, corra de nuevo el instalador en unos minutos.

**`No se pudo confirmar que la facturación quedó activa; la instalación continúa.`** El vínculo se hizo, pero Google todavía no lo muestra. No hay que hacer nada. Si después falla `gcloud services enable` y el mensaje habla de facturación, espere unos minutos y corra de nuevo.

**`✗ No se pudo crear la alerta de presupuesto (...).`** La alerta no es obligatoria y la instalación sigue. Si el motivo dice `la cuenta cobra en ...`, la cuenta de facturación usa una moneda para la que el instalador no tiene un monto. Para crearla manualmente, entre a `console.cloud.google.com/billing/budgets`, haga clic en «Crear presupuesto», elija como alcance el proyecto del curso, escriba un monto bajo y deje los umbrales en 50 % y 100 %.

La región no se pregunta: queda `us-central1`, que entra en la capa gratuita. Para usar otra, cambie la línea `GCP_REGION=` del `.env` antes de instalar.

<!-- enlace: equipo -->
## Quién entra

**`Escriba al menos un correo.`** o **`No parecen correos: ...`** Revise los correos que nombra el mensaje. Se separan con coma. Los mismos mensajes aparecen en `python3 instalar.py acceso`, que vuelve a preguntar la lista.

<!-- enlace: avance -->
## Cloudflare: sitio, base y archivos

**`✗ Cloudflare no aceptó el subdominio abc123-cursos (...).`** El instalador intentó registrar el subdominio que sale del código del curso y Cloudflare lo rechazó, casi siempre porque ya es de otra cuenta. Pregunta otro, con uno propuesto entre corchetes: presione Enter.

**`✗ Solo minúsculas, números y guiones.`** El subdominio tiene un carácter no permitido. Escriba otro.

**`✗ Cloudflare no lo aceptó (...). Pruebe con otro.`** El subdominio ya es de otra cuenta. Pruebe con otro nombre. Si Cloudflare rechaza todos los nombres, revise que el token tenga Workers Scripts con «Edit» o créelo en el panel como dice la página 7, sección 7.5, y corra de nuevo el instalador.

**`No se pudo leer el subdominio de workers.dev: ...`**, **`No se pudieron listar las bases D1: ...`**, **`No se pudo crear la base D1 ...: ...`**, **`No se pudo consultar el bucket ...: ...`**, **`No se pudo crear el bucket ...: ...`** o **`La consulta a D1 falló: ...`** Después de los dos puntos viene el código y el mensaje de Cloudflare. Si el mensaje habla de autenticación o permisos (por ejemplo, el código 10000), revise que el token tenga las cinco filas con «Edit» (página 2, sección 2.3). Si habla de un error interno o de un servicio no disponible, espere unos minutos y corra de nuevo.

**`Falló: npx wrangler d1 migrations apply ...`** o **`Falló: npx wrangler deploy ...`** **No verificado:** el instalador revisa cinco permisos del token, pero la publicación con `wrangler` no se ha probado con un token limitado a esos cinco. Lea las últimas líneas. Si nombran un permiso que falta, agréguelo al token como en «Al token le faltan permisos» y corra de nuevo. Si no nombran un permiso, mande esas líneas a quien mantiene el sistema.

**`web/wrangler.abc123.toml tiene database_id = "...", y en el .env CLOUDFLARE_D1_ID es "...". No se reemplaza: ...`** (o lo mismo con `ACCESO_EQUIPO` o `ACCESO_AUD`). El archivo de configuración del sitio y el `.env` tienen valores distintos, lo que suele pasar si se editó el `.env` manualmente. El mensaje dice qué hacer en cada caso. Si no sabe cuál de los dos es el correcto, no borre nada y mande el mensaje a quien mantiene el sistema.

**`web/wrangler.toml cambió: no encuentro una sola línea «...». Hay que actualizar instalador/cloudflare.py.`** Es un error de la versión del sistema que descargó. Avise a quien mantiene el sistema.

<!-- enlace: avance -->
## Google Cloud: el motor

**`Falló: gcloud services enable ...`** Lea las últimas líneas. Si hablan de facturación («billing»), revise que el proyecto tenga la facturación vinculada en `console.cloud.google.com/billing/linkedaccount?project=` seguido del id del proyecto; si la acaba de vincular, espere unos minutos y corra de nuevo.

**`Falló: gcloud secrets add-iam-policy-binding ...`** o **`Falló: gcloud tasks queues add-iam-policy-binding ...`** con un mensaje de que la cuenta de servicio no existe. **No verificado:** el instalador espera 15 segundos después de crear la cuenta del motor, y no se ha comprobado si alcanza. Espere un minuto y corra de nuevo.

**`Falló: gcloud run deploy ...`** La construcción o la publicación del motor falló. Lea las últimas líneas y corra de nuevo una vez. Si vuelve a fallar con el mismo mensaje, mándelo a quien mantiene el sistema. Si el mensaje menciona una política de la organización, `allUsers` o un dominio no permitido, vaya a «El motor no responde».

**`Cloud Run no devolvió la dirección del motor.`** o **`No se pudo leer el número del proyecto ....`** Corra de nuevo.

<!-- enlace: avance -->
## Access, publicación y plantilla

**`Falló: node scripts/acceso.mjs ...`** con `Zero Trust no está activado en esta cuenta. Actívelo en one.dash.cloudflare.com (plan Free).` Active Zero Trust (página 2, sección 2.3) y corra de nuevo. Si las últimas líneas muestran un error de Cloudflare con el código 10000, al token le faltan los permisos de Access: revise las dos filas «Access: ...» del token.

**`acceso.mjs terminó sin dejar ACCESO_EQUIPO y ACCESO_AUD.`** Corra de nuevo. Si se repite, avise a quien mantiene el sistema.

**`El sitio todavía no responde (...); nuevo intento en 20 s...`** Es normal en un sitio recién publicado. El instalador reintenta hasta seis veces.

**`El sitio ... no responde. Si se acaba de crear, espere unos minutos y corra de nuevo el instalador: retoma desde aquí.`** Espere diez minutos y corra de nuevo.

**`El sitio rechazó el token del motor (...). ¿Se publicó con los secretos? Corra de nuevo el instalador.`** Corra de nuevo: vuelve a publicar el sitio con sus tokens.

**`No se pudieron subir: ...`** Corra de nuevo. Solo sube los archivos que faltan.

## El motor no responde

Se detecta porque `python3 instalar.py estado` muestra `✗ motor responde`, o porque en el sitio los trabajos quedan en espera sin empezar. Entre paréntesis, esa línea muestra el código HTTP y el comienzo de lo que respondió el motor, por ejemplo `✗ motor responde  (HTTP 403: 403 Forbidden Error: Forbidden Your client does not have permission to get URL /salud from this serv…)`, o `sin respuesta: ...` si no respondió.

1. Corra `python3 instalar.py estado`. Si alguna línea del motor (colas, cuenta, secretos, `motor desplegado`) tiene `✗`, corra `python3 instalar.py` para que la cree.
2. Si todo está con `✓` salvo `motor responde`, mire lo que dice esa línea. Con `HTTP 403` y `Forbidden`, siga en el paso 3. Con otro código o con `sin respuesta`, abra en el navegador la dirección del motor que aparece en la línea `motor desplegado`, agregándole `/salud` al final (por ejemplo `https://abc123-motor-xxxxxxxxxx-uc.a.run.app/salud`). Si muestra un texto que empieza con `{"ok": true`, el motor está bien y el problema era pasajero: vuelva a consultar el estado en unos minutos. Si sigue fallando, mande la línea `motor responde` completa a quien mantiene el sistema.
3. Si la línea `motor responde` o el navegador muestran `Error: Forbidden` y un texto de que no tiene permiso para ver esa dirección, el proyecto está bajo una organización que no deja publicar servicios con acceso abierto (*Domain Restricted Sharing*). **No verificado:** puede pasar con cuentas universitarias de Google Workspace.

Para resolver el caso `Forbidden`, el motor tiene que ir en un proyecto sin organización:

1. Use una cuenta @gmail.com (la del curso) con una cuenta de facturación (página 2, sección 2.4). Los proyectos que crea una cuenta @gmail.com quedan «Sin organización».
2. Si esa cuenta es la misma con la que abre Cloud Shell, entre a la carpeta del sistema y abra el `.env` con `nano .env`. Borre la línea completa que empieza con `GCP_PROYECTO=` y, si está, la que empieza con `GCP_PRESUPUESTO=` (Ctrl+K borra la línea donde está el cursor). Guarde con Ctrl+O y Enter, salga con Ctrl+X, y corra `python3 instalar.py`. Cuando pregunte el id del proyecto, escriba uno nuevo, por ejemplo `abc123-motor`: no presione Enter, porque el id propuesto puede ser el del proyecto anterior. El instalador lo crea y lo vincula a la facturación.
3. Si esa cuenta es otra, su Cloud Shell no tiene la carpeta del sistema. Ábralo con esa cuenta, descargue el sistema (página 7, sección 7.1) y corra `python3 instalar.py` con los mismos datos de antes; las claves, créelas de nuevo cuando las pida (página 5, sección 5.8). Cuando pregunte el id del proyecto, escriba uno nuevo. El instalador encuentra lo que ya existe en Cloudflare y no lo duplica.

En los dos casos, el instalador despliega el motor en el proyecto nuevo y vuelve a publicar el sitio con la dirección nueva del motor.

## Actualizar, credenciales, estado y acceso

**`Al .env le falta ... ¿Se terminó la instalación? Corra: python3 instalar.py`** Está en otra carpeta o la instalación no terminó. Revise la carpeta (página 5, sección 5.8). Si está en la correcta, corra `python3 instalar.py` para completarla.

**`python3 instalar.py estado` muestra `✗ plantilla de semestre en el sitio`.** Con `HTTP 200, 0 archivos`, la plantilla no se subió. Con `HTTP 401` o `HTTP 403`, el sitio no aceptó el token del motor. En los dos casos corra `python3 instalar.py`: sube los archivos que faltan y vuelve a publicar el sitio con sus tokens.

**`Falló: node scripts/acceso.mjs ...` al correr `python3 instalar.py acceso`.** El `.env` queda con la lista anterior. Access puede haber quedado a medio cambiar: el script borra la regla de quién entra antes de crear la nueva, y si falla entre los dos pasos nadie puede entrar al sitio hasta que el comando termine bien. Lea las últimas líneas y siga lo que dice «Access, publicación y plantilla»; después corra de nuevo `python3 instalar.py acceso`.

**`✗ Access ya cambió, pero el sitio no se publicó y sigue con los datos de antes.`** al correr `python3 instalar.py acceso`. La lista nueva ya quedó en Access y en el `.env`, pero el sitio todavía verifica la sesión con los datos viejos y no deja entrar a nadie. Corra `python3 instalar.py actualizar`: publica el sitio con lo que hay en el `.env`. No repita `acceso`, porque no vería nada que publicar.

**`Hay archivos del repositorio cambiados en este equipo; git no puede traer la versión nueva encima:`** seguido de una lista de archivos. Alguien editó archivos del sistema en Cloud Shell. Si no fue a propósito, descarte esos cambios con `git checkout -- .` y corra de nuevo `python3 instalar.py actualizar`. Esto no toca el `.env`.

**`Elija 1, 2 o 3.`** En `credenciales`, escriba solo el número.

**`estado` muestra `✗ proyecto de Google Cloud` con `No encuentro el proyecto ..., o su cuenta no tiene acceso.`** Cloud Shell está abierto con una cuenta que no es la dueña del proyecto, o el proyecto se borró. Abra Cloud Shell con la cuenta del curso y vuelva a consultar. Si el proyecto ya no aparece en `console.cloud.google.com`, siga los pasos de «El motor no responde» para usar uno nuevo.

**`estado` muestra `✗ proyecto de Google Cloud` con `El proyecto ... no tiene la facturación activada. Actívela en ...`.** La facturación se desvinculó, por ejemplo porque se cerró la cuenta de facturación o terminó la prueba gratuita sin pasar a cuenta pagada (página 2, sección 2.4). Abra el enlace, vincule una cuenta de facturación abierta y vuelva a consultar. Mientras tanto, el motor no funciona.

**`estado` muestra `? proyecto de Google Cloud` con `No se pudo revisar la facturación del proyecto (...).`** La cuenta de Cloud Shell no puede leer la facturación. Si la página «Facturación» del proyecto la muestra vinculada, no hay nada que hacer.

<!-- enlace: mantener -->
## El mantenimiento desde el enlace

Las operaciones del enlace corren los mismos comandos que la terminal, así que los mensajes de la sección anterior valen también aquí. Estos son propios del enlace:

**`No se encontraron cursos instalados en los proyectos de esta cuenta.`** La cuenta no es la que instaló el curso, el proyecto no aparece entre los que se revisaron o el curso se instaló antes de que el instalador guardara su configuración. La página 5, sección 5.1, «Si el curso no aparece», dice qué hacer en cada caso.

**`No se encontró la configuración de ABC123 en el proyecto ...`** Entre la búsqueda y la operación, el curso se desmontó o su configuración se borró. Haga clic en «Volver a sus cursos» y después en «Buscar de nuevo en todos», dentro de «¿El curso no aparece?».

**`El token no alcanza la cuenta de Cloudflare del curso (...). Créelo con la sesión de esa cuenta.`** El token es de otra cuenta de Cloudflare. El mantenimiento no cambia la cuenta del curso: cree un token con la sesión de la cuenta del curso (el enlace bajo el campo del token abre el formulario) y péguelo.

**`A la configuración guardada del curso le falta ...`** La instalación no terminó. Instale de nuevo desde el enlace con los mismos datos (página 5, sección 5.1): completa lo que falta sin duplicar lo que ya existe.

**`El cambio quedó hecho, pero no se pudo guardar la configuración del curso en Google Cloud (...).`** Lo que pidió ya rige, pero la configuración guardada quedó con los datos de antes. Use «Actualizar»: la guarda de nuevo con lo que hay ahora.

**`Ya tiene una instalación u operación corriendo. Espere a que termine.`** El enlace corre una instalación u operación a la vez por cuenta, y una a la vez por curso. Espere a que termine la otra y haga clic de nuevo.

**`Descargue primero el respaldo (botón de arriba).`** Al desmontar, «Seguir» se habilita después de descargar el respaldo. Haga clic en «Descargar el respaldo», guarde el archivo y después escriba el código del curso.

**`No se pudo descargar ... (respondió ...). No se eliminó nada.`** Al preparar el respaldo, Cloudflare no entregó un archivo de los semestres. Pruebe de nuevo en unos minutos. Si se repite con el mismo archivo, ábralo en el panel de Cloudflare (R2, el bucket `<curso>-semestres`) y revise si se puede descargar.

**`... recurso(s) no se pudieron eliminar. Use «Desmontar» de nuevo: los que ya no existen se omiten.`** El desmontaje dejó para el próximo intento la alerta de presupuesto y el proyecto de Google Cloud, así que el curso sigue en «Sus cursos». Revise el mensaje con `✗` de cada recurso, corrija lo que diga (por ejemplo, un token sin el permiso que falta) y desmonte de nuevo.

<!-- enlace: final -->
## En el sitio

**No llega el código para entrar.** Revise la carpeta de spam. El correo tiene que estar escrito igual que en la lista del equipo. Para ver la lista, corra `python3 instalar.py acceso` en Cloud Shell: la muestra en la línea `Hoy entran:`. Si el correo falta o está mal escrito, escriba la lista corregida (página 5, sección 5.5); si está bien, presione Ctrl+C para salir sin cambiar nada.

**La página carga pero no muestra datos, o dice `No se pudo cargar la página: ...`.** Corra `python3 instalar.py estado`. Si `Access configurado` o `sitio publicado` tienen `✗`, corra `python3 instalar.py`.

**Al crear un semestre: `No se encontró la plantilla de semestre en R2.`** La plantilla no se subió. Corra `python3 instalar.py` en Cloud Shell y vuelva a crear el semestre.

**Al crear un semestre: `Usa un identificador como 2027-1: letras, números, punto o guion.`** El identificador tiene espacios u otros caracteres. Escríbalo de nuevo.

**Al crear un semestre: `El semestre ... ya existe: elígelo en la lista de arriba.`** Ya está creado. Elíjalo en «Semestre activo».

**La simulación del envío dice `Nada por enviar.`** El motor no encontró alumnos pendientes para esa instancia. Si todavía no la envió, la lista de alumnos no se leyó: revise en Configuración › Tests › Alumnos que la tabla tenga las columnas `Nombre` y `Correo`, escritas así, y una fila por alumno (página 4, sección 4.3). Si no las tiene, corrija el archivo y súbalo de nuevo con «Reemplazar con un CSV…».

**La evaluación encuentra 0 respuestas.** El sistema toma los correos de la bandeja de entrada del correo del curso: los sin leer y, si ya se abrieron en Gmail, solo los que responden el correo de la pregunta de su alumno. Revise si las respuestas están archivadas o en spam y devuélvalas a la bandeja de entrada. Las que se abrieron sin responder ese correo aparecen en «Respuestas fuera de la evaluación», debajo del formulario de evaluar, y se asignan ahí. Lo que llegó después del cierre tampoco cuenta: queda en «Respuestas tardías». Revise también que los alumnos hayan respondido al correo de la pregunta.

**La evaluación falla con `✗ No se corrige: este semestre corrige con rúbrica y falta aprobar alguna.`** A esa instancia le falta alguna rúbrica aprobada, y sin ella no se corrige nada, ni con la pauta. Inicio dice cuál falta. Apruébela en Configuración › Tests › Rúbricas y vuelva a correr la evaluación: las respuestas quedaron en el buzón.

**Un envío o una evaluación falla y la salida dice `Username and Password not accepted` o `Invalid credentials`.** Gmail rechazó la contraseña de aplicación: se anuló o se borró. Cree una nueva (página 2, sección 2.1) y cárguela con «Cambiar una clave» en el enlace o con `python3 instalar.py credenciales`, opción 1 (página 5, sección 5.4).

**La evaluación muestra líneas `✗ ...: error GPT: ...` con `insufficient_quota` o `You exceeded your current quota`.** Se acabó el saldo de OpenAI. Cargue saldo en `platform.openai.com` («Settings», «Billing») y repita la evaluación de esa semana: las respuestas que no se corrigieron quedaron sin leer en el buzón, y las que ya tienen nota no se corrigen de nuevo.

**La evaluación muestra `error GPT` con `Incorrect API key` o un error 401.** La clave de OpenAI se borró. Cree otra (página 2, sección 2.2), cárguela con `python3 instalar.py credenciales`, opción 2, y repita la evaluación.

**Los trabajos quedan en espera y no empiezan.** Ver «El motor no responde».
