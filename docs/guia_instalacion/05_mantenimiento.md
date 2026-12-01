# 5. Mantenimiento

Si instaló con el enlace, lea primero la sección 5.10: el enlace no deja la carpeta del sistema en Cloud Shell. Todo lo demás de esta página, salvo la sección 5.8, se hace en Cloud Shell, desde la carpeta del sistema. El instalador tiene seis comandos:

```
python3 instalar.py                  # instala, o completa lo que falte
python3 instalar.py actualizar       # trae la versión nueva y vuelve a publicar
python3 instalar.py estado           # qué existe y qué falta, sin cambiar nada
python3 instalar.py credenciales     # cambia la clave del correo, la de OpenAI o el token de Cloudflare
python3 instalar.py acceso           # cambia los correos del equipo que entran al sitio
python3 instalar.py cuestionario     # responde de nuevo qué quiere hacer con la plataforma
```

## 5.1 Volver a la carpeta del sistema

1. Entre a `shell.cloud.google.com` con la cuenta del curso, en una ventana privada o en un perfil donde solo esté esa cuenta.
2. Entre a la carpeta. Si instaló con el botón:

   ```
   cd ~/cloudshell_open/proyecto-in5162
   ```

   Si clonó a mano:

   ```
   cd ~/proyecto-in5162
   ```

3. Compruebe que está en la carpeta correcta con `ls .env`. Debe responder `.env`. Si responde `No such file or directory`, está en otra carpeta o la carpeta se perdió (sección 5.7).

## 5.2 Actualizar a una versión nueva

Cuando quien mantiene el sistema avise que hay una versión nueva:

1. Revise en el sitio que no haya un trabajo corriendo (el historial de trabajos aparece en «Tests semanales» y en «Tareas»). Si la tutoría automática está prendida, no actualice en la media hora antes ni después de su hora (Configuración › La IA › Parámetros; 18:00 si no la cambió).
2. En Cloud Shell, desde la carpeta del sistema:

   ```
   python3 instalar.py actualizar
   ```

3. Empieza con `=== Trayendo la última versión del código`. Si hay código nuevo, dice `Código nuevo: sigo con la versión recién traída.` y sigue con esa versión.
4. Después repite las etapas de publicación de la instalación: dependencias del sitio, migraciones de la base, construcción del motor (tarda unos minutos), publicación del sitio y plantilla.
5. Termina con `=== Listo: sitio y motor con la última versión`.

`actualizar` no hace preguntas y no toca los datos del curso. De la plantilla solo sube los archivos que no estaban, así que los prompts que el equipo editó en el sitio quedan como están. Los semestres ya creados conservan sus prompts; los cambios de la plantilla aplican a los semestres que se creen después.

## 5.3 Cambiar una credencial

Hace falta cuando:

- cambió la contraseña del Gmail del curso (Google anula las contraseñas de aplicación) o borró la contraseña de aplicación;
- creó una clave de OpenAI nueva o borró la anterior;
- el token de Cloudflare venció o lo borró.

Pasos:

1. Tenga a mano la credencial nueva: una contraseña de aplicación nueva (página 2, sección 2.1), una clave de OpenAI nueva (2.2) o un token nuevo (2.3). Para el token no hace falta prepararlo antes: la opción 3 muestra el enlace que abre el formulario con los cinco permisos marcados.
2. En Cloud Shell, desde la carpeta del sistema:

   ```
   python3 instalar.py credenciales
   ```

3. El instalador muestra:

   ```
   === Cambiar una credencial
     1. El correo del curso o su contraseña de aplicación
     2. La clave de OpenAI
     3. El token de Cloudflare
   ¿Cuál? (1, 2 o 3):
   ```

   Escriba el número y presione Enter.
4. Pregunta los datos de esa credencial, con el valor actual entre corchetes o con `(Enter para dejarla igual)`. Pegue el valor nuevo donde cambió y presione Enter donde no. Comprueba la credencial igual que en la instalación.
5. Con la opción 1 o 2, guarda el valor en Secret Manager y reinicia el motor. Termina con `✓ el próximo trabajo ya usa la credencial nueva`. Con la opción 3 termina con `Guardado en el .env. Lo usan instalar y actualizar; el sitio no lo necesita.`

La opción 1 también permite cambiar el correo del curso por otro. Hágalo solo entre semestres: el sistema busca las respuestas en el buzón del correo configurado, y las respuestas a preguntas mandadas desde el correo anterior llegan al buzón anterior.

## 5.4 Revisar el estado

```
python3 instalar.py estado
```

Solo consulta. Muestra una línea por cada pieza: `✓` si está, `✗` si falta y `?` si no se pudo saber (Cloudflare no respondió). La lista completa de una instalación sana está en la página 7, sección 7.7. Si algo aparece con `✗`, `python3 instalar.py` lo crea sin tocar lo que ya existe.

Úselo cuando el sitio no responde o un trabajo queda sin avanzar: la línea `motor responde` dice si el motor está en pie. Esa línea y la de `plantilla de semestre en el sitio` muestran el código HTTP de la respuesta: `HTTP 200` si está bien y, si no, el código y el comienzo del texto que devolvió el servidor. La página 6, «El motor no responde», dice qué hacer con cada caso.

## 5.5 Cambiar quién entra al sitio

Para agregar o quitar a alguien del equipo docente:

1. En Cloud Shell, desde la carpeta del sistema:

   ```
   python3 instalar.py acceso
   ```

2. El instalador revisa los programas y muestra la lista actual:

   ```
   === Cambiar quién entra al sitio
     Hoy entran: profesor@ejemplo.cl, ayudante@ejemplo.cl
     La lista nueva reemplaza a la actual: quien no esté en ella deja de entrar.
   Correos del equipo docente, separados por coma [profesor@ejemplo.cl,ayudante@ejemplo.cl]:
   ```

3. Escriba la lista completa de quienes deben entrar, separados por coma, incluido usted: `profesor@ejemplo.cl, ayudante@ejemplo.cl, nuevo@ejemplo.cl`. Si presiona Enter sin escribir nada, la lista queda como está. Si un correo está mal escrito, el instalador lo dice y vuelve a preguntar.
4. El instalador cambia la lista en Cloudflare Access y la guarda en el `.env`. Termina así:

   ```
   === Cloudflare Access: quién puede entrar
   Equipo de Access: abc123-curso.cloudflareaccess.com
   Actualizada: ABC123 sitio (abc123.abc123-cursos.workers.dev)
   Actualizada: ABC123 motor (abc123.abc123-cursos.workers.dev/api/motor)
   Actualizada: ABC123 subir (abc123.abc123-cursos.workers.dev/api/subir)

   Pueden entrar: profesor@ejemplo.cl, ayudante@ejemplo.cl, nuevo@ejemplo.cl
   wrangler.abc123.toml actualizado. Falta publicar el sitio.
     ✓ el sitio no necesita publicarse de nuevo: Access mantuvo la misma aplicación

   === Listo
   Entran:  profesor@ejemplo.cl, ayudante@ejemplo.cl, nuevo@ejemplo.cl
   Quien salió de la lista y tenía la sesión abierta puede seguir entrando hasta que
   venza su sesión (24 horas).
   ```

   La línea `Falta publicar el sitio.` la escribe el paso de Access; la línea con `✓` que viene después confirma que no hace falta. Si en su lugar aparece `Access cambió los datos con que el sitio verifica la sesión: lo publico de nuevo.`, el instalador publica el sitio con los datos nuevos y después termina igual.

Quien está en la lista nueva puede entrar apenas termina el comando. Quien salió y tenía la sesión abierta sigue entrando hasta que venza esa sesión, que dura 24 horas. **No verificado.** Para cortarla antes, en `one.dash.cloudflare.com` abra Access, Applications, la aplicación «ABC123 sitio» y use la opción para revocar las sesiones abiertas («Revoke existing tokens»).

Para ver lo que haría sin cambiar nada, corra `python3 instalar.py acceso --simular`.

Cambie la lista con este comando y no en el panel de Cloudflare. Un cambio hecho en el panel dura hasta la próxima vez que corra `python3 instalar.py` o `python3 instalar.py acceso`, que dejan la lista guardada en el `.env`. `actualizar` no toca Access.

## 5.6 Responder de nuevo el cuestionario

```
python3 instalar.py cuestionario
```

Hace otra vez las preguntas de la instalación sobre qué quiere hacer con la plataforma (página 3, sección 3.4) y aplica las respuestas nuevas:

- cambia los parámetros del sitio que salen de ellas: qué partes del sitio se muestran, la tutoría diaria y su hora, el reparto en grupos y las notas de Tareas;
- reemplaza en la plantilla `configuracion.json`, `escala_notas.json` y los correos de la pregunta y de la corrección de Tests, con los que nace cada semestre nuevo. El sitio guarda la versión anterior en su historial: si había editado esos correos en la plantilla, copie sus cambios antes de correr el comando;
- vuelve a dejar el manual del curso junto al `.env`, con las secciones de lo que eligió.

El semestre activo y los anteriores no cambian. En ellos, la escala y lo que muestra el correo se cambian en Configuración › Semestre › Notas y correo; la forma de corregir (pauta o rúbrica), en Configuración › Tests › Corrección; y el modo de revisión de cada semana, en Configuración › Tests › Preguntas.

Si la instalación todavía no termina, el comando solo guarda las respuestas en el `.env`, y `python3 instalar.py` las usa al seguir.

## 5.7 Si se pierde la carpeta de Cloud Shell

El archivo `.env` de la carpeta del sistema guarda todas las respuestas del instalador y lo que fue creando. Cloud Shell borra la carpeta personal si no se usa durante 120 días (Google avisa por correo antes). Para que no pase, abra Cloud Shell y corra `python3 instalar.py estado` al menos una vez por semestre.

Si la carpeta se perdió, los datos del curso no se pierden: están en Cloudflare. Para recuperar la instalación:

1. Abra Cloud Shell y descargue de nuevo el sistema (página 7, sección 7.1).
2. Corra `python3 instalar.py`. Las claves anteriores no se pueden volver a ver, así que cree otras cuando el instalador las pida, con los enlaces que muestra: contraseña de aplicación (página 2, sección 2.1), clave de OpenAI (2.2) y token de Cloudflare (2.3).
3. Responda el resto con los mismos datos de la instalación original: el mismo código de curso y, cuando pregunte el proyecto de Google Cloud, el id del proyecto original. Si era `abc123-cursos`, basta con Enter; si el instalador le había agregado cuatro caracteres al final, escríbalo completo (está en `console.cloud.google.com`, en el selector de proyectos). La cuenta de Cloudflare la encuentra el token.
4. El instalador encuentra el sitio, la base, el almacenamiento, el motor y Access que ya existen y no los duplica. Genera de nuevo los tokens internos entre el sitio y el motor, y publica los dos con ellos.

## 5.8 Cada semestre nuevo

No hace falta Cloud Shell. En el sitio, «Configuración», «Nuevo semestre…», escriba el identificador (por ejemplo `2027-2`), haga clic en «Crear y activar» y confirme. El semestre anterior queda guardado y se puede volver a mirar en «Resultados». Después cargue la lista de alumnos y las preguntas como en la página 4.

## 5.9 Desmontar el curso

```
python3 instalar.py desmontar
```

Borra en Cloudflare y en Google Cloud lo que el instalador creó para este curso. Sirve cuando el curso deja de usar la plataforma o cuando se instaló uno de prueba. Antes de borrar hace cuatro cosas, en este orden:

1. Muestra la lista de lo que existe del curso: el sitio, sus aplicaciones de Access, la base de datos, el almacenamiento de los semestres, la alerta de presupuesto y el proyecto de Google Cloud. Busca solo por el código del curso, así que lo de otro curso en la misma cuenta no aparece en la lista ni se toca.
2. Guarda un respaldo en la carpeta `respaldos/desmontar/` del sistema: todos los archivos de los semestres y una copia de la base de datos. Si el respaldo falla, se detiene sin borrar nada. Esa carpeta tiene datos de alumnos y se pierde junto con la carpeta de Cloud Shell: si quiere conservarla, descárguela antes (en el editor de Cloud Shell, clic derecho sobre la carpeta y «Download»).
3. Pide escribir el código del curso tal como está en el `.env`, con mayúsculas. Si no coincide, no borra nada.
4. Si el proyecto de Google Cloud no tiene el nombre que le pone el instalador (`<curso>-cursos`), puede tener otras cosas además del motor. En ese caso lo pregunta aparte y hay que escribir su id; con Enter, el proyecto queda como está.

Después borra, en orden: el sitio primero, para que deje de responder; luego Access, la base y el almacenamiento, y al final la alerta y el proyecto. Lo de Cloudflare no se puede recuperar. El proyecto de Google queda apagado 30 días y en ese plazo se recupera con `gcloud projects undelete <id del proyecto>`; después Google lo borra solo.

No toca la cuenta de facturación, el equipo de Zero Trust (que pueden usar otros cursos), el token de Cloudflare ni la clave de OpenAI. Si ya no sirven, bórrelos a mano: el token en Cloudflare, en My Profile › API Tokens, y la clave en la página de claves de OpenAI. El archivo `.env` queda en la carpeta.

Si algo no se pudo borrar, el comando lo dice. Córralo de nuevo: lo que ya no existe se salta.

Para ver qué existe del curso sin borrar nada, use `python3 instalar.py estado` (sección 5.4).

<!-- enlace: final -->
## 5.10 Si instaló con el enlace

El enlace no deja la carpeta del sistema ni su archivo `.env`: lo que el instalador fue anotando vivió en la memoria del servicio y se borró al terminar. Lo instalado no depende de eso, porque todo quedó en Cloudflare y en Google Cloud. Las claves que usa el motor siguen en Secret Manager; el token de Cloudflare no quedó guardado en ninguna parte. Para el mantenimiento hay dos caminos.

### Con el enlace: cambiar una clave, cambiar quién entra o traer la versión nueva

Abra el enlace e instale de nuevo con los mismos datos:

1. El mismo código de curso.
2. En el paso Google Cloud, el id del proyecto que mostró el resumen final. Si era `abc123-cursos`, puede dejarlo en blanco.
3. Las tres claves. La que quiere cambiar, nueva; las otras, las mismas si las guardó o nuevas si no (página 2: secciones 2.1, 2.2 y 2.3). Después borre las que ya no use: la contraseña de aplicación en `myaccount.google.com/apppasswords` y la clave en `platform.openai.com/api-keys`.
4. En «Quién puede entrar al sitio», la lista completa como debe quedar.

La instalación encuentra lo que ya existe y no lo duplica. Guarda en Secret Manager las claves que cambiaron, deja la lista nueva en Access y publica el sitio y el motor con la versión que trae el enlace. Los datos del curso (alumnos, preguntas, notas) no se tocan.

Las respuestas del cuestionario no cambian lo que ya está configurado: los parámetros del sitio y los archivos de la plantilla que ya existen quedan como están. Para cambiarlos, use Configuración en el sitio (página 4) o el comando `cuestionario` desde la terminal (sección 5.6).

**No verificado.** Instalar de nuevo sobre un curso que ya existe se probó con la nube de prueba del enlace. Con los servicios reales lo respalda el mismo diseño que recupera una carpeta perdida (sección 5.7), sin una prueba propia.

### Desde la terminal: revisar el estado, responder el cuestionario o desmontar

Los comandos `estado`, `cuestionario` y `desmontar` corren en Cloud Shell y necesitan el `.env`. La primera vez:

1. Abra Cloud Shell con la cuenta dueña del proyecto (su cuenta `@uchile.cl`) y descargue el sistema (página 7, sección 7.1).
2. Corra `python3 instalar.py` con los mismos datos de la instalación, como en la sección 5.7. Cuando pregunte el id del proyecto, escriba el que mostró el resumen final del enlace. El instalador encuentra lo que existe, arma el `.env` de esa carpeta y vuelve a publicar el sitio y el motor.
3. Desde ahí sirven todos los comandos de esta página, en esa carpeta.

**No verificado.** Que la Universidad de Chile tenga Cloud Shell habilitado para las cuentas `@uchile.cl`. Si no abre, quien mantiene el sistema puede correr esos comandos por usted.
