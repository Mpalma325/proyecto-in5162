# 6. Problemas

## Cómo falla el instalador

Cuando un paso no se puede completar, el instalador se detiene y muestra:

```
✗ <qué pasó y qué hacer>

Cuando esté corregido, corre de nuevo el mismo comando: retoma donde quedó.
```

Siempre se resuelve igual: corrija lo que dice el mensaje y corra de nuevo el mismo comando. Las preguntas ya respondidas no se repiten y lo que ya se creó no se duplica. Si lo detiene con Ctrl+C, muestra `Interrumpido. Se puede correr de nuevo: retoma donde quedó.`

Cuando la falla viene de un programa externo (`gcloud`, `wrangler`, `npm`, `node`), el mensaje empieza con `Falló:` seguido del comando, y debajo vienen las últimas líneas que escribió ese programa. La causa está en esas últimas líneas.

Algunas comprobaciones no pueden concluir porque el servicio no respondió. En ese caso el instalador pregunta:

```
No pude comprobarlo. ¿Sigo de todos modos? (s/N):
```

Presionar Enter (no) vuelve a preguntar el dato y a comprobarlo. Escribir `s` sigue sin comprobar; úselo solo si está seguro del dato y el servicio sigue sin responder después de varios intentos.

Esta página sigue el orden de la instalación. Busque el mensaje con Ctrl+F.

## Al abrir Cloud Shell

**`git clone` responde `Repository not found` o pide usuario y contraseña.** La dirección del repositorio está mal escrita o el repositorio no es público. Copie la dirección exacta de la página 3; si el error sigue, avise a quien mantiene el sistema.

**`ls instalar.py` responde `No such file or directory`.** No está en la carpeta del sistema. Escriba `cd ~/cloudshell_open/proyecto-in5162` (si usó el botón) o `cd ~/proyecto-in5162` (si clonó a mano).

**Cloud Shell abrió con otra cuenta de Google.** Cierre la pestaña de Cloud Shell, abra una ventana privada, inicie sesión solo con la cuenta del curso y abra Cloud Shell desde ahí.

## Antes de las preguntas

**`Este instalador necesita Python 3.11 o más nuevo (tienes ...).`** Cloud Shell trae una versión más nueva, así que este mensaje no debería aparecer ahí. Si aparece, escriba `python3 --version` y mande el resultado a quien mantiene el sistema.

**`No pude instalar Node.js 22. En Cloud Shell: nvm install 22 && nvm use 22, y corre de nuevo.`** Cloud Shell trae una versión de Node más antigua y el instalador no logró instalar la 22 con nvm. Escriba `nvm install 22`, luego `nvm use 22`, y corra de nuevo el instalador. Ver página 3, sección 3.2.

**`Falta npx. Cloud Shell lo trae; si corres en otro equipo, instálalo.`**, lo mismo con `gcloud`, o **`No encontré el programa «...». ¿Está instalado y en el PATH?`** Está corriendo el instalador fuera de Cloud Shell. Ábralo en Cloud Shell (página 3, sección 3.1).

**`Se cortó la entrada antes de terminar las preguntas.`** Se presionó Ctrl+D o se cortó la conexión mientras el instalador esperaba una respuesta. Corra de nuevo.

**`Falta este dato.`** Presionó Enter sin escribir nada en una pregunta que no tiene valor por defecto. Escriba el dato.

## El curso

**`Solo letras, números y guiones, empezando por una letra (ej. IN3401).`** El código tiene un carácter no permitido (espacio, punto, tilde) o empieza con un número. Escríbalo de nuevo, por ejemplo `ABC123`.

**`IN5162 ya está instalado a mano y se actualiza con motor/desplegar.ps1 y npm run deploy. Este instalador es para cursos nuevos.`** Escriba el código de su curso.

**`No puede quedar vacío: va en los prompts y en los correos.`** o **`Sin llaves { }: los correos las usan para sus campos.`** Escriba el nombre del curso o la firma sin llaves.

**`Parece una clave o un token, no un nombre: eso va más adelante, donde se pide.`** Pegó una clave donde iba el nombre del curso o la firma. Escriba el nombre; las claves se piden después, cada una en su pregunta.

## Qué quieres hacer con la plataforma

Si una respuesta no sirve, el instalador dice por qué con `✗` y repite la pregunta.

**`Marca Tests por correo o Tareas grupales: lo demás trabaja sobre sus respuestas.`** Marcó solo Seguir el avance, Analizar las respuestas o el experimento. Agregue Tests, Tareas o ambos.

**`... trabaja sobre las respuestas de los tests: marca también Tests por correo.`** (o `trabajan`, si son varios). Seguir el avance, Analizar las respuestas y Experimento con dos grupos necesitan Tests. Márquelo, o quite esas alternativas.

**`En Tareas la nota mínima va de 1,0 a 6,9.`** o **`En Tareas la nota máxima llega hasta 10,0.`** Con Tareas, la nota mínima y la máxima también son las de Tareas, que tienen esos límites. Escriba un valor dentro del rango.

**`Tiene que ser mayor que la nota mínima (...).`** o **`... menor que la nota máxima (...)`**. La nota máxima va sobre la mínima, y la de aprobación, entre las dos.

**`Solo horas en punto, como 18:00.`** La tutoría corre a la hora en punto. Escriba, por ejemplo, `18` o `18:00`.

## El correo

**`No parece un correo (nombre@dominio.cl).`** Revise que el correo esté completo, sin espacios.

El instalador inicia sesión primero en el servidor de envío (SMTP, `smtp.gmail.com`) y después en el de lectura del buzón (IMAP, `imap.gmail.com`). Cada mensaje dice cuál de los dos falló.

**`Gmail rechazó el correo o la contraseña de aplicación al iniciar sesión para enviar (SMTP, smtp.gmail.com). Revisa que la cuenta tenga verificación en dos pasos y que la contraseña sea una de aplicación (myaccount.google.com/apppasswords), no la de siempre.`** Las causas posibles son cuatro: pegó la contraseña normal de la cuenta, la verificación en dos pasos no está activa, la contraseña de aplicación se borró o se anuló (Google las anula al cambiar la contraseña de la cuenta), o el correo tiene un error. Cree una contraseña de aplicación nueva (página 2, sección 2.1) y péguela cuando el instalador la pida de nuevo.

**`Gmail aceptó la contraseña para enviar (SMTP), pero rechazó el inicio de sesión para leer el buzón (IMAP, imap.gmail.com): ...`** El correo y la contraseña están bien, pero la cuenta no deja leer el buzón por IMAP, que es como el sistema recibe las respuestas de los alumnos. Después de los dos puntos viene el motivo que dio Gmail.

- Si el correo es de Google Workspace (por ejemplo, de una universidad), el administrador desactivó IMAP. Use una cuenta @gmail.com: active en ella la verificación en dos pasos, cree una contraseña de aplicación (página 2, sección 2.1) y escriba ese correo y esa contraseña cuando el instalador los pida de nuevo.
- **No verificado.** Con una cuenta @gmail.com no debería pasar. Si pasa, abra Gmail con esa cuenta, haga clic en el engranaje, «Ver todos los ajustes», pestaña «Reenvío y correo POP/IMAP», y revise que el acceso IMAP esté habilitado. Guarde los cambios, vuelva a la terminal y presione Enter dos veces: el instalador deja el mismo correo y la misma contraseña y los prueba de nuevo.

**`No pude conectarme a smtp.gmail.com:587, el servidor de envío (SMTP) (...). ¿Hay conexión?`**, **`El envío (SMTP) funcionó, pero no pude conectarme a imap.gmail.com:993, el servidor de lectura (IMAP) (...). ¿Hay conexión?`** o **`El servidor de envío (SMTP, smtp.gmail.com) cortó la conexión (...).`** (o lo mismo con el de lectura). Gmail no respondió. Presione Enter para reintentar. Si sigue igual después de unos minutos y está seguro de la contraseña, responda `s`.

## OpenAI

El instalador prueba la clave pidiéndole al modelo una respuesta corta. Así sabe si la clave sirve y si la cuenta tiene saldo.

**`La clave sirve, pero la cuenta de OpenAI no tiene saldo (insufficient_quota). Carga saldo en platform.openai.com/settings/organization/billing y presiona Enter para probar de nuevo; ...`** La cuenta no tiene saldo o no tiene un medio de pago registrado. Cargue saldo como dice la página 2, sección 2.2, vuelva a la terminal y presione Enter: el instalador deja la misma clave y la prueba de nuevo. Un pago recién hecho puede tardar unos minutos en verse; si el mensaje se repite, espere y presione Enter otra vez.

**`OpenAI rechazó la clave (401). Se copió incompleta o se borró: crea otra en platform.openai.com/api-keys y pégala.`** Como OpenAI no vuelve a mostrar una clave, cree otra (página 2, sección 2.2) y péguela.

**`La clave no tiene permiso para usar los modelos (...). Crea otra en platform.openai.com/api-keys con «Permissions» en «All» y pégala.`** La clave se creó con permisos restringidos. Cree otra como dice la página 2, sección 2.2, con «Permissions» en «All», y péguela. La clave anterior se puede borrar en la misma página.

**`OpenAI respondió 429: demasiadas llamadas seguidas con esta clave. Espera un minuto y presiona Enter dos veces: ...`** OpenAI limita cuántas llamadas por minuto acepta de cada cuenta. Espere un minuto y presione Enter dos veces: la primera responde que no a `¿Sigo de todos modos?` y la segunda deja la misma clave, que se prueba de nuevo.

**`OpenAI no deja usar esta clave (403: ...). Revisa en platform.openai.com que la cuenta y el proyecto de la clave estén activos.`** Después de «403:» viene el motivo que dio OpenAI. Entre a `platform.openai.com` con la cuenta del curso y resuelva el aviso que muestre sobre la cuenta. Si el proyecto de la clave fue archivado, cree una clave nueva en el proyecto por defecto (página 2, sección 2.2) y péguela.

**`La clave sirve, pero la cuenta no tiene el modelo gpt-5.4-mini, que es el que se usa por defecto, así que no pude comprobar el saldo. ...`** No detiene la instalación. Después de instalar, en el sitio, abra Configuración › La IA › Parámetros y cambie el modelo por uno que su cuenta de OpenAI tenga disponible (página 4, sección 4.1). Revise también el saldo en `platform.openai.com/settings/organization/billing`: esta prueba no alcanzó a comprobarlo.

**`No pude conectarme a OpenAI (...)`** o **`OpenAI respondió ...: ...`** OpenAI no respondió bien. Presione Enter para reintentar; si después del número viene un mensaje de OpenAI, ese mensaje dice la causa.

## Cloudflare: token, cuenta, Zero Trust y R2

**`Cloudflare no reconoce el token o no está activo. Revisa que lo hayas copiado entero, o crea otro con el enlace.`** El token se copió incompleto, venció o se borró. El instalador muestra de nuevo el enlace: cree otro token (página 2, sección 2.3) y péguelo. Cloudflare no vuelve a mostrar un token, así que el anterior no se puede recuperar.

**`El Account ID son 32 letras y números. Está en la barra de direcciones de dash.cloudflare.com, justo después de dash.cloudflare.com/.`** El instalador pregunta el Account ID solo si no pudo listar las cuentas con el token. Lo que pegó no tiene el formato: abra `dash.cloudflare.com` con la cuenta del curso y copie de la barra de direcciones las 32 letras y números que siguen a `dash.cloudflare.com/`.

**`El token es válido pero no encuentro la cuenta .... Revisa el Account ID.`** La cuenta guardada no es la que alcanza el token, o el token se creó apuntando a otra cuenta en «Account Resources». El instalador vuelve a pedir el token: presione Enter para dejar el mismo, y busca de nuevo la cuenta con él. Si el mensaje se repite, cree un token nuevo con el enlace.

**`Al token le faltan permisos: ... Edítalo en My Profile → API Tokens y agrégalos (sobre esta cuenta).`** El mensaje nombra los permisos que faltan, y el instalador muestra de nuevo el enlace del token. Lo más simple es crear un token nuevo con ese enlace, que trae los cinco permisos marcados, y pegarlo. También puede agregar los permisos al token que ya tiene:

1. Entre a `dash.cloudflare.com/profile/api-tokens`.
2. En la fila del token, abra el menú «...» y elija «Edit».
3. Agregue una fila por cada permiso que falta, con «Account» en la primera lista y «Edit» en la tercera.
4. Haga clic en «Continue to summary» y luego en «Update token». El token sigue siendo el mismo.
5. Vuelva a la terminal y presione Enter: el instalador deja el mismo token y lo revisa de nuevo.

**`Falta activar R2, donde quedan los archivos de cada semestre. Actívalo con el plan gratuito en ...`** Abra el enlace, active R2 (página 2, sección 2.3), vuelva a la terminal y presione Enter. Si R2 todavía no aparece activado, el instalador muestra el mismo mensaje y espera otra vez.

**`✗ No pude activar Zero Trust desde aquí (...). Actívalo en ...: elige un nombre de equipo y el plan Free.`** El instalador intentó activar Zero Trust con tres nombres de equipo y Cloudflare no lo aceptó; entre paréntesis viene el motivo. Abra el enlace, actívelo (página 2, sección 2.3), vuelva a la terminal y presione Enter.

**`Cloudflare no respondió al revisar: ... No pude comprobar esos permisos.`** Presione Enter para reintentar.

**No verificado.** La revisión del token no se ha probado con tokens creados como tokens de la cuenta («Account API Tokens»). El enlace del instalador crea un token de usuario; si usó otro tipo y el instalador no lo reconoce, cree el token con el enlace.

## Google Cloud: proyecto y facturación

**`gcloud no tiene una sesión iniciada. En Cloud Shell viene iniciada; si no, corre: gcloud auth login`** Cierre Cloud Shell y vuelva a abrirlo. Si sigue igual, escriba `gcloud auth login`, abra el enlace que muestra, elija la cuenta del curso, copie el código que da Google, péguelo en la terminal y corra de nuevo el instalador.

**`✓ gcloud con la sesión de ...` muestra otra cuenta.** Presione Ctrl+C y abra Cloud Shell con la cuenta del curso (ver «Al abrir Cloud Shell»).

**`El id del proyecto (no el nombre): 6 a 30 minúsculas, números y guiones, como aparece en console.cloud.google.com.`** Escribió el nombre de un proyecto, o un id con caracteres no permitidos. Presione Enter para aceptar el id que propone el instalador, o copie el id desde el selector de proyectos de la consola.

**`✗ Google no creó el proyecto ... (...)`** Entre paréntesis viene el motivo que dio Google, y el instalador propone otro id. Según el motivo:

- Si dice que el id ya existe o está en uso, es de otra cuenta de Google. Presione Enter para aceptar el id nuevo.
- Si habla de las condiciones del servicio (Terms of Service), la cuenta del curso nunca entró a la consola. Entre a `console.cloud.google.com` con esa cuenta, acepte las condiciones (página 2, sección 2.4), vuelva a la terminal y presione Enter.
- Si habla de una cuota de proyectos («quota»), la cuenta llegó al máximo de proyectos que Google le permite. Borre un proyecto que no use en `console.cloud.google.com` o escriba el id de uno que ya exista.

**`Google Cloud pide una cuenta de facturación con tarjeta, aunque el uso de un curso quede dentro de la capa gratuita. Créala con la cuenta del curso en ...`** La cuenta del curso no tiene ninguna cuenta de facturación abierta. Créela como dice la página 2, sección 2.4, vuelva a la terminal y presione Enter.

**`✗ No pude listar las cuentas de facturación (...).`** Google no respondió a la consulta. Presione Enter para reintentar, o escriba el id de la cuenta de facturación: está en `console.cloud.google.com/billing`, en la columna «ID de la cuenta de facturación», y tiene la forma `XXXXXX-XXXXXX-XXXXXX`. Si lo escribe con otra forma, el instalador responde `✗ El id tiene tres grupos de 6 letras o números separados por guiones.` y pregunta de nuevo.

**`✗ No pude vincular la facturación (...). Vincúlala en ...`** Abra el enlace, elija la cuenta de facturación del curso, vuelva a la terminal y presione Enter. Entre paréntesis viene el motivo que dio Google; si habla de permisos, Cloud Shell está abierto con una cuenta que no administra esa cuenta de facturación.

**`Google respondió con un error pasajero (una cuota por minuto, o un permiso recién creado que todavía no rige); reintento en ... s...`** Es normal justo después de crear el proyecto. El instalador reintenta tres veces, esperando cada vez un poco más. Si después de eso el paso falla, corra de nuevo el instalador en unos minutos.

**`No pude confirmar que la facturación quedó activa; sigo.`** El vínculo se hizo, pero Google todavía no lo muestra. No hay que hacer nada. Si después falla `gcloud services enable` y el mensaje habla de facturación, espere unos minutos y corra de nuevo.

**`✗ No pude crear la alerta de presupuesto (...).`** La alerta no es obligatoria y la instalación sigue. Si el motivo dice `la cuenta cobra en ...`, la cuenta de facturación usa una moneda para la que el instalador no tiene un monto. Para crearla a mano, entre a `console.cloud.google.com/billing/budgets`, haga clic en «Crear presupuesto», elija como alcance el proyecto del curso, escriba un monto bajo y deje los umbrales en 50 % y 100 %.

La región no se pregunta: queda `us-central1`, que entra en la capa gratuita. Para usar otra, cambie la línea `GCP_REGION=` del `.env` antes de instalar.

## Quién entra

**`Escribe al menos un correo.`** o **`No parecen correos: ...`** Revise los correos que nombra el mensaje. Se separan con coma. Los mismos mensajes aparecen en `python3 instalar.py acceso`, que vuelve a preguntar la lista.

## Cloudflare: sitio, base y archivos

**`✗ Cloudflare no aceptó el subdominio abc123-cursos (...).`** El instalador intentó registrar el subdominio que sale del código del curso y Cloudflare lo rechazó, casi siempre porque ya es de otra cuenta. Pregunta otro, con uno propuesto entre corchetes: presione Enter.

**`✗ Solo minúsculas, números y guiones.`** El subdominio tiene un carácter no permitido. Escriba otro.

**`✗ Cloudflare no lo aceptó (...). Prueba con otro.`** El subdominio ya es de otra cuenta. Pruebe con otro nombre. Si Cloudflare rechaza todos los nombres, revise que el token tenga Workers Scripts con «Edit» o créelo en el panel como dice la página 3, sección 3.5, y corra de nuevo el instalador.

**`No pude leer el subdominio de workers.dev: ...`**, **`No pude listar las bases D1: ...`**, **`No pude crear la base D1 ...: ...`**, **`No pude consultar el bucket ...: ...`**, **`No pude crear el bucket ...: ...`** o **`La consulta a D1 falló: ...`** Después de los dos puntos viene el código y el mensaje de Cloudflare. Si el mensaje habla de autenticación o permisos (por ejemplo, el código 10000), revise que el token tenga las cinco filas con «Edit» (página 2, sección 2.3). Si habla de un error interno o de un servicio no disponible, espere unos minutos y corra de nuevo.

**`Falló: npx wrangler d1 migrations apply ...`** o **`Falló: npx wrangler deploy ...`** **No verificado:** el instalador revisa cinco permisos del token, pero la publicación con `wrangler` no se ha probado con un token limitado a esos cinco. Lea las últimas líneas. Si nombran un permiso que falta, agréguelo al token como en «Al token le faltan permisos» y corra de nuevo. Si no nombran un permiso, mande esas líneas a quien mantiene el sistema.

**`web/wrangler.abc123.toml tiene database_id = "...", y en el .env CLOUDFLARE_D1_ID es "...". No lo piso: ...`** (o lo mismo con `ACCESO_EQUIPO` o `ACCESO_AUD`). El archivo de configuración del sitio y el `.env` dicen cosas distintas, lo que suele pasar si se editó el `.env` a mano. El mensaje dice qué hacer en cada caso. Si no sabe cuál de los dos es el correcto, no borre nada y mande el mensaje a quien mantiene el sistema.

**`web/wrangler.toml cambió: no encuentro una sola línea «...». Hay que actualizar instalador/cloudflare.py.`** Es un error de la versión del sistema que descargó. Avise a quien mantiene el sistema.

## Google Cloud: el motor

**`Falló: gcloud services enable ...`** Lea las últimas líneas. Si hablan de facturación («billing»), revise que el proyecto tenga la facturación vinculada en `console.cloud.google.com/billing/linkedaccount?project=` seguido del id del proyecto; si la acaba de vincular, espere unos minutos y corra de nuevo.

**`Falló: gcloud secrets add-iam-policy-binding ...`** o **`Falló: gcloud tasks queues add-iam-policy-binding ...`** con un mensaje de que la cuenta de servicio no existe. **No verificado:** el instalador espera 15 segundos después de crear la cuenta del motor, y no se ha comprobado si alcanza. Espere un minuto y corra de nuevo.

**`Falló: gcloud run deploy ...`** La construcción o la publicación del motor falló. Lea las últimas líneas y corra de nuevo una vez. Si vuelve a fallar con el mismo mensaje, mándelo a quien mantiene el sistema. Si el mensaje menciona una política de la organización, `allUsers` o un dominio no permitido, vaya a «El motor no responde».

**`Cloud Run no devolvió la dirección del motor.`** o **`No pude leer el número del proyecto ....`** Corra de nuevo.

## Access, publicación y plantilla

**`Falló: node scripts/acceso.mjs ...`** con `Zero Trust no está activado en esta cuenta. Actívalo en one.dash.cloudflare.com (plan Free).` Active Zero Trust (página 2, sección 2.3) y corra de nuevo. Si las últimas líneas muestran un error de Cloudflare con el código 10000, al token le faltan los permisos de Access: revise las dos filas «Access: ...» del token.

**`acceso.mjs terminó sin dejar ACCESO_EQUIPO y ACCESO_AUD.`** Corra de nuevo. Si se repite, avise a quien mantiene el sistema.

**`El sitio todavía no responde (...); reintento en 20 s...`** Es normal en un sitio recién publicado. El instalador reintenta hasta seis veces.

**`El sitio ... no responde. Si se acaba de crear, espera unos minutos y corre de nuevo el instalador: retoma desde aquí.`** Espere diez minutos y corra de nuevo.

**`El sitio rechazó el token del motor (...). ¿Se publicó con los secretos? Corre de nuevo el instalador.`** Corra de nuevo: vuelve a publicar el sitio con sus tokens.

**`No pude subir: ...`** Corra de nuevo. Solo sube los archivos que faltan.

## El motor no responde

Se detecta porque `python3 instalar.py estado` muestra `✗ motor responde`, o porque en el sitio los trabajos quedan en espera sin empezar. Entre paréntesis, esa línea muestra el código HTTP y el comienzo de lo que respondió el motor, por ejemplo `✗ motor responde  (HTTP 403: 403 Forbidden Error: Forbidden Your client does not have permission to get URL /salud from this serv…)`, o `sin respuesta: ...` si no respondió.

1. Corra `python3 instalar.py estado`. Si alguna línea del motor (colas, cuenta, secretos, `motor desplegado`) tiene `✗`, corra `python3 instalar.py` para que la cree.
2. Si todo está con `✓` salvo `motor responde`, mire lo que dice esa línea. Con `HTTP 403` y `Forbidden`, siga en el paso 3. Con otro código o con `sin respuesta`, abra en el navegador la dirección del motor que aparece en la línea `motor desplegado`, agregándole `/salud` al final (por ejemplo `https://abc123-motor-xxxxxxxxxx-uc.a.run.app/salud`). Si muestra un texto que empieza con `{"ok": true`, el motor está bien y el problema era pasajero: vuelva a consultar el estado en unos minutos. Si sigue fallando, mande la línea `motor responde` completa a quien mantiene el sistema.
3. Si la línea `motor responde` o el navegador muestran `Error: Forbidden` y un texto de que no tiene permiso para ver esa dirección, el proyecto está bajo una organización que no deja publicar servicios con acceso abierto (*Domain Restricted Sharing*). **No verificado:** puede pasar con cuentas universitarias de Google Workspace.

Para resolver el caso `Forbidden`, el motor tiene que ir en un proyecto sin organización:

1. Use una cuenta @gmail.com (la del curso) con una cuenta de facturación (página 2, sección 2.4). Los proyectos que crea una cuenta @gmail.com quedan «Sin organización».
2. Si esa cuenta es la misma con la que abre Cloud Shell, entre a la carpeta del sistema y abra el `.env` con `nano .env`. Borre la línea completa que empieza con `GCP_PROYECTO=` y, si está, la que empieza con `GCP_PRESUPUESTO=` (Ctrl+K borra la línea donde está el cursor). Guarde con Ctrl+O y Enter, salga con Ctrl+X, y corra `python3 instalar.py`. Cuando pregunte el id del proyecto, escriba uno nuevo, por ejemplo `abc123-motor`: no presione Enter, porque el id propuesto puede ser el del proyecto anterior. El instalador lo crea y lo vincula a la facturación.
3. Si esa cuenta es otra, su Cloud Shell no tiene la carpeta del sistema. Ábralo con esa cuenta, descargue el sistema (página 3, sección 3.1) y corra `python3 instalar.py` con los mismos datos de antes; las claves, créelas de nuevo cuando las pida (página 5, sección 5.7). Cuando pregunte el id del proyecto, escriba uno nuevo. El instalador encuentra lo que ya existe en Cloudflare y no lo duplica.

En los dos casos, el instalador despliega el motor en el proyecto nuevo y vuelve a publicar el sitio con la dirección nueva del motor.

## Actualizar, credenciales, estado y acceso

**`Al .env le falta ... ¿Se terminó la instalación? Corre: python3 instalar.py`** Está en otra carpeta o la instalación no terminó. Revise la carpeta (página 5, sección 5.1). Si está en la correcta, corra `python3 instalar.py` para completarla.

**`python3 instalar.py estado` muestra `✗ plantilla de semestre en el sitio`.** Con `HTTP 200, 0 archivos`, la plantilla no se subió. Con `HTTP 401` o `HTTP 403`, el sitio no aceptó el token del motor. En los dos casos corra `python3 instalar.py`: sube los archivos que faltan y vuelve a publicar el sitio con sus tokens.

**`Falló: node scripts/acceso.mjs ...` al correr `python3 instalar.py acceso`.** El `.env` queda con la lista anterior. Access puede haber quedado a medio cambiar: el script borra la regla de quién entra antes de crear la nueva, y si falla entre los dos pasos nadie puede entrar al sitio hasta que el comando termine bien. Lea las últimas líneas y siga lo que dice «Access, publicación y plantilla»; después corra de nuevo `python3 instalar.py acceso`.

**`✗ Access ya cambió, pero el sitio no se publicó y sigue con los datos de antes.`** al correr `python3 instalar.py acceso`. La lista nueva ya quedó en Access y en el `.env`, pero el sitio todavía verifica la sesión con los datos viejos y no deja entrar a nadie. Corra `python3 instalar.py actualizar`: publica el sitio con lo que hay en el `.env`. No repita `acceso`, porque no vería nada que publicar.

**`Hay archivos del repositorio cambiados en este equipo; git no puede traer la versión nueva encima:`** seguido de una lista de archivos. Alguien editó archivos del sistema en Cloud Shell. Si no fue a propósito, descarte esos cambios con `git checkout -- .` y corra de nuevo `python3 instalar.py actualizar`. Esto no toca el `.env`.

**`Elige 1, 2 o 3.`** En `credenciales`, escriba solo el número.

**`estado` muestra `✗ proyecto de Google Cloud` con `No encuentro el proyecto ..., o tu cuenta no tiene acceso.`** Cloud Shell está abierto con una cuenta que no es la dueña del proyecto, o el proyecto se borró. Abra Cloud Shell con la cuenta del curso y vuelva a consultar. Si el proyecto ya no aparece en `console.cloud.google.com`, siga los pasos de «El motor no responde» para usar uno nuevo.

**`estado` muestra `✗ proyecto de Google Cloud` con `El proyecto ... no tiene la facturación activada. Actívala en ...`.** La facturación se desvinculó, por ejemplo porque se cerró la cuenta de facturación o terminó la prueba gratuita sin pasar a cuenta pagada (página 2, sección 2.4). Abra el enlace, vincule una cuenta de facturación abierta y vuelva a consultar. Mientras tanto, el motor no funciona.

**`estado` muestra `? proyecto de Google Cloud` con `No pude revisar la facturación del proyecto (...).`** La cuenta de Cloud Shell no puede leer la facturación. Si la página «Facturación» del proyecto la muestra vinculada, no hay nada que hacer.

## En el sitio

**No llega el código para entrar.** Revise la carpeta de spam. El correo tiene que estar escrito igual que en la lista del equipo. Para ver la lista, corra `python3 instalar.py acceso` en Cloud Shell: la muestra en la línea `Hoy entran:`. Si el correo falta o está mal escrito, escriba la lista corregida (página 5, sección 5.5); si está bien, presione Ctrl+C para salir sin cambiar nada.

**La página carga pero no muestra datos, o dice `No pude cargar la página: ...`.** Corra `python3 instalar.py estado`. Si `Access configurado` o `sitio publicado` tienen `✗`, corra `python3 instalar.py`.

**Al crear un semestre: `No encontré la plantilla de semestre en R2.`** La plantilla no se subió. Corra `python3 instalar.py` en Cloud Shell y vuelva a crear el semestre.

**Al crear un semestre: `Usa un identificador como 2027-1: letras, números, punto o guion.`** El identificador tiene espacios u otros caracteres. Escríbalo de nuevo.

**Al crear un semestre: `El semestre ... ya existe: elígelo en la lista de arriba.`** Ya está creado. Elíjalo en «Semestre activo».

**La simulación del envío dice `Nada por enviar.`** El motor no encontró alumnos pendientes para esa semana. Si todavía no mandó esa semana, la lista de alumnos no se leyó: revise en Configuración › Tests semanales › Alumnos que la tabla tenga las columnas `Nombre` y `Correo`, escritas así, y una fila por alumno (página 4, sección 4.3). Si no las tiene, corrija el archivo y súbalo de nuevo con «Reemplazar con un CSV…».

**La evaluación encuentra 0 respuestas.** El sistema toma los correos de la bandeja de entrada del correo del curso: los sin leer y, si ya se abrieron en Gmail, solo los que responden el correo de la pregunta de su alumno. Revise si las respuestas están archivadas o en spam y devuélvalas a la bandeja de entrada. Las que se abrieron sin responder ese correo aparecen en «Respuestas fuera de la evaluación», debajo del formulario de evaluar, y se asignan ahí. Lo que llegó después del cierre tampoco cuenta: queda en «Respuestas tardías». Revise también que los alumnos hayan respondido al correo de la pregunta.

**La evaluación falla con `✗ No se corrige: este semestre corrige con rúbrica y falta aprobar alguna.`** A esa instancia le falta alguna rúbrica aprobada, y sin ella no se corrige nada, ni con la pauta. Inicio dice cuál falta. Apruébela en Configuración › Tests › Rúbricas y vuelva a correr la evaluación: las respuestas quedaron en el buzón.

**Un envío o una evaluación falla y la salida dice `Username and Password not accepted` o `Invalid credentials`.** Gmail rechazó la contraseña de aplicación: se anuló o se borró. Cree una nueva (página 2, sección 2.1) y cárguela con `python3 instalar.py credenciales`, opción 1 (página 5, sección 5.3).

**La evaluación muestra líneas `✗ ...: error GPT: ...` con `insufficient_quota` o `You exceeded your current quota`.** Se acabó el saldo de OpenAI. Cargue saldo en `platform.openai.com` («Settings», «Billing») y repita la evaluación de esa semana: las respuestas que no se corrigieron quedaron sin leer en el buzón, y las que ya tienen nota no se corrigen de nuevo.

**La evaluación muestra `error GPT` con `Incorrect API key` o un error 401.** La clave de OpenAI se borró. Cree otra (página 2, sección 2.2), cárguela con `python3 instalar.py credenciales`, opción 2, y repita la evaluación.

**Los trabajos quedan en espera y no empiezan.** Ver «El motor no responde».
