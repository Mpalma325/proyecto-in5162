# 5. Mantenimiento

Un curso instalado se mantiene con el enlace de instalación (sección 5.1) o con los comandos del instalador en Cloud Shell (sección 5.8). Los dos caminos hacen lo mismo y sirven para un curso instalado de cualquiera de las dos formas. Las secciones 5.2 a 5.7 explican cada operación, primero en el enlace y después en la terminal. El semestre nuevo se crea en el sitio (sección 5.9).

<!-- enlace: final, mantener -->
## 5.1 Mantener un curso desde el enlace

1. Abra el enlace de instalación, haga clic en «Empezar» y entre con la cuenta de Google con que instaló el curso.
2. La página busca los cursos instalados en los proyectos de Google Cloud que ve esa cuenta y los muestra en «Sus cursos», con la dirección del sitio y el id del proyecto. Con muchos proyectos, la búsqueda tarda unos segundos.
3. Haga clic en «Mantener» junto al curso. La página muestra los datos del curso y seis operaciones: revisar el estado, actualizar, cambiar quién entra, cambiar una clave, responder de nuevo el cuestionario y desmontar. Cada operación tiene su ayuda, que es la sección de esta página que le corresponde.
4. Si la operación lo pide, pegue el token de Cloudflare en su campo. Lo piden «Actualizar», «Cambiar quién entra al sitio», «Responder de nuevo el cuestionario» y «Desmontar el curso»; «Revisar el estado» lo usa si está. Tiene que ser un token de la cuenta de Cloudflare del curso: uno de otra cuenta se rechaza. Si no tiene uno, el enlace bajo el campo abre el formulario de Cloudflare con los permisos marcados (página 2, sección 2.3); ábralo con la sesión de Cloudflare del curso.
5. Abra la operación, complete lo que pide y haga clic en su botón. Debajo aparece el avance y, al final, el resultado. Si la operación necesita una respuesta en el camino, la pregunta aparece ahí mismo.

Como en la instalación, para empezar una operación al permiso de Google le tienen que quedar al menos 20 minutos (página 3, sección 3.2). Se corre una operación a la vez. Lo que pegó para una operación, el token o una clave nueva, se borra del servicio cuando termina, así que la siguiente lo pide de nuevo. Una operación que se detuvo no se retoma: corrija lo que dice el mensaje y haga clic otra vez en su botón. Ninguna duplica lo que ya existe.

### Qué queda guardado en Google Cloud

Al terminar la instalación, el instalador guarda la configuración del curso en su proyecto de Google Cloud, en el secreto `<curso>-config` de Secret Manager (para ABC123, `abc123-config`). Tiene el código y el nombre del curso, el correo del curso, las direcciones del sitio y del motor, la cuenta de Cloudflare, los datos de Access con la lista del equipo, las respuestas del cuestionario y la versión con que se instaló. Con ella el enlace encuentra el curso, y la terminal genera el `.env` en una carpeta nueva (sección 5.8). Las operaciones que cambian algo la guardan de nuevo. Si se borra el proyecto, se borra con él.

No tiene claves. La contraseña de aplicación, la clave de OpenAI y los tokens internos entre el sitio y el motor están en sus propios secretos del mismo proyecto (`abc123-correo-clave`, `abc123-openai` y otros), donde los lee el motor; las operaciones que los necesitan los leen de ahí. El token de Cloudflare no queda guardado en ninguna parte: el enlace lo pide cada vez y la terminal lo tiene en el `.env` de la carpeta.

### Si el curso no aparece

- Si lo instaló con otra cuenta de Google, entre con esa.
- Si la cuenta tiene muchos proyectos, abra «¿El curso no aparece?», escriba el id del proyecto del curso y haga clic en «Buscar en ese proyecto». El id está en el resumen final de la instalación y en `console.cloud.google.com`, en el selector de proyectos.
- Si lo instaló antes de que el instalador guardara la configuración, el proyecto no la tiene. Para crearla, instale de nuevo desde el enlace con los mismos datos: el mismo código de curso; en el paso Google Cloud, el id del proyecto; y las tres claves, las mismas si las guardó o nuevas si no (página 2, secciones 2.1, 2.2 y 2.3). La instalación encuentra lo que ya existe y no lo duplica, publica el sitio y el motor con la versión del enlace y deja guardada la configuración. Los datos del curso (alumnos, preguntas, notas) no se modifican, y los parámetros del sitio y los archivos de la plantilla que ya existen quedan como están. Desde la terminal basta con `python3 instalar.py actualizar` en la carpeta donde lo instaló.

<!-- enlace: op_estado -->
## 5.2 Revisar el estado

Solo consulta: no crea ni cambia nada. Muestra una línea por cada pieza del curso: `✓` si está, `✗` si falta y `?` si no se pudo saber (por ejemplo, porque Cloudflare no respondió). Úselo cuando el sitio no responde o un trabajo queda sin avanzar.

En el enlace, abra «Revisar el estado» y haga clic en «Revisar». El resultado aparece como una tabla. Sin el token de Cloudflare revisa los componentes de Google Cloud y el sitio, y la línea de Cloudflare dice `sin el token no se revisa`. Con el token revisa también la base, el almacenamiento, el sitio publicado, Access y las migraciones de la base.

En la terminal, desde la carpeta del sistema:

```
python3 instalar.py estado
```

La lista completa de una instalación sana está en la página 7, sección 7.7. La terminal agrega la línea `configuración guardada (abc123-config)`; si sale con `✗`, el enlace no encuentra el curso, y `python3 instalar.py actualizar` la guarda.

Las líneas `motor responde` y `plantilla de semestre en el sitio` muestran el código HTTP de la respuesta: `HTTP 200` si está bien y, si no, el código y el comienzo del texto que devolvió el servidor. La página 6, «El motor no responde», dice qué hacer con cada caso.

Si la línea de las migraciones sale con `✗`, actualice (sección 5.3). Si falta otra pieza, el curso quedó a medio instalar: en el enlace, instálelo de nuevo con los mismos datos; en la terminal, corra `python3 instalar.py`. Los dos crean lo que falta sin tocar lo que ya está.

<!-- enlace: op_actualizar -->
## 5.3 Actualizar a una versión nueva

Publica de nuevo el sitio y el motor con el código nuevo y aplica las migraciones de la base. No hace preguntas y no toca los datos del curso. De la plantilla solo sube los archivos que no estaban, así que los prompts que el equipo editó en el sitio quedan como están. Los semestres ya creados conservan sus prompts; los cambios de la plantilla aplican a los semestres que se creen después. Al final guarda de nuevo la configuración del curso con la versión nueva.

Antes de actualizar, revise en el sitio que no haya un trabajo corriendo (el historial de trabajos aparece en «Tests semanales» y en «Tareas»). Si la tutoría automática está activada, no actualice en la media hora antes ni después de su hora (Configuración › IA › Parámetros; 18:00 si no la cambió).

En el enlace, «Actualizar» deja el curso con la versión que trae el enlace. Si el curso quedó con otra, la página lo dice bajo los datos del curso. Pegue el token de Cloudflare, abra «Actualizar a la versión de este enlace» y haga clic en «Actualizar». Tarda entre 5 y 15 minutos, casi todo en construir el motor, y termina con «El sitio y el motor quedaron con la versión de este enlace».

En la terminal, cuando quien mantiene el sistema avise que hay una versión nueva:

1. Desde la carpeta del sistema:

   ```
   python3 instalar.py actualizar
   ```

2. Empieza con `=== Trayendo la última versión del código`. Si hay código nuevo, dice `Código nuevo: se continúa con la versión recién descargada.` y sigue con esa versión.
3. Después repite las etapas de publicación de la instalación: dependencias del sitio, migraciones de la base, construcción del motor (tarda unos minutos), publicación del sitio, plantilla y configuración guardada.
4. Termina con `=== Listo: sitio y motor con la última versión`.

<!-- enlace: op_credenciales -->
## 5.4 Cambiar una credencial

Hace falta cuando:

- cambió la contraseña del Gmail del curso (Google anula las contraseñas de aplicación) o borró la contraseña de aplicación;
- creó una clave de OpenAI nueva o borró la anterior;
- el token de Cloudflare venció o lo borró.

Tenga a mano la credencial nueva: una contraseña de aplicación (página 2, sección 2.1), una clave de OpenAI (2.2) o un token de Cloudflare (2.3). Antes de guardarla se comprueba igual que en la instalación. La contraseña de aplicación y la clave de OpenAI quedan en Secret Manager y el motor se reinicia con ellas, así que el próximo trabajo ya usa la nueva. Después borre la anterior: la contraseña de aplicación en `myaccount.google.com/apppasswords` y la clave en `platform.openai.com/api-keys`.

La opción del correo también permite cambiar el correo del curso por otro. Hágalo solo entre semestres: el sistema busca las respuestas en el buzón del correo configurado, y las respuestas a preguntas enviadas desde el correo anterior llegan al buzón anterior.

En el enlace, abra «Cambiar una clave», elija cuál y complete sus campos:

- El correo del curso o su contraseña de aplicación: el campo del correo trae el actual; pegue la contraseña de aplicación nueva, que tiene que ser de ese correo.
- La clave de OpenAI: pegue la clave nueva.
- El token de Cloudflare: no tiene campo propio. Se comprueba el token del campo de arriba y la página dice si sirve para la cuenta del curso. El enlace no lo guarda, así que esta opción solo sirve para probar un token antes de usarlo.

Haga clic en «Cambiar la clave». Las otras credenciales quedan como están.

En la terminal, desde la carpeta del sistema:

```
python3 instalar.py credenciales
```

El instalador muestra:

```
=== Cambiar una credencial
  1. El correo del curso o su contraseña de aplicación
  2. La clave de OpenAI
  3. El token de Cloudflare
¿Cuál? (1, 2 o 3):
```

Escriba el número. Después pregunta los datos de esa credencial, con el valor actual entre corchetes o con `(Enter para dejarla igual)`: pegue el valor nuevo donde cambió y deje vacío lo demás. Con la opción 1 o 2 termina con `✓ el próximo trabajo ya usa la credencial nueva`. La opción 3 muestra el enlace que abre el formulario del token con los permisos marcados, así que no hace falta crearlo antes, y termina con `Guardado en el .env. Lo usan instalar y actualizar; el sitio no lo necesita.`

<!-- enlace: op_acceso -->
## 5.5 Cambiar quién entra al sitio

La lista nueva reemplaza a la actual en Cloudflare Access: quien no esté en ella deja de entrar. Escriba la lista completa de quienes deben entrar, separados por coma, incluido usted: `profesor@ejemplo.cl, ayudante@ejemplo.cl, nuevo@ejemplo.cl`. Si un correo está mal escrito, el instalador lo dice antes de cambiar nada.

En el enlace, pegue el token de Cloudflare y abra «Cambiar quién entra al sitio». El campo trae la lista de hoy: corríjala y haga clic en «Cambiar la lista».

En la terminal, desde la carpeta del sistema:

```
python3 instalar.py acceso
```

El instalador muestra la lista de hoy y pide la nueva:

```
=== Cambiar quién entra al sitio
  Hoy entran: profesor@ejemplo.cl, ayudante@ejemplo.cl
  La lista nueva reemplaza a la actual: quien no esté en ella deja de entrar.
Correos del equipo docente, separados por coma [profesor@ejemplo.cl,ayudante@ejemplo.cl]:
```

Si deja la respuesta vacía, la lista queda como está. Para ver lo que haría sin cambiar nada, corra `python3 instalar.py acceso --simular`.

En el enlace (en «Registro de consola») y en la terminal, el cambio se ve así:

```
=== Cloudflare Access: quién puede entrar
Equipo de Access: abc123-curso.cloudflareaccess.com
Actualizada: ABC123 sitio (abc123.abc123-cursos.workers.dev)
Actualizada: ABC123 motor (abc123.abc123-cursos.workers.dev/api/motor)
Actualizada: ABC123 subir (abc123.abc123-cursos.workers.dev/api/subir)

Pueden entrar: profesor@ejemplo.cl, ayudante@ejemplo.cl, nuevo@ejemplo.cl
wrangler.abc123.toml actualizado. Falta publicar el sitio.

=== Guardando la configuración del curso en Google Cloud
  ✓ abc123-config: actualizado (sin claves; con esto se mantiene el curso desde el enlace)
  ✓ el sitio no necesita publicarse de nuevo: Access mantuvo la misma aplicación
```

La línea `Falta publicar el sitio.` la escribe el paso de Access; la última línea confirma que no hace falta. Si en su lugar aparece `Access cambió los datos con que el sitio verifica la sesión: lo publico de nuevo.`, publica el sitio con los datos nuevos y después termina igual. Si esa publicación falla, nadie puede entrar hasta publicarlo: actualice (sección 5.3).

Quien está en la lista nueva puede entrar apenas termina. Quien salió y tenía la sesión abierta sigue entrando hasta que venza esa sesión, que dura 24 horas. **No verificado.** Para cortarla antes, en `one.dash.cloudflare.com` abra Access, Applications, la aplicación «ABC123 sitio» y use la opción para revocar las sesiones abiertas («Revoke existing tokens»).

Cambie la lista con esta operación y no en el panel de Cloudflare. Un cambio hecho en el panel dura hasta la próxima instalación o cambio de lista, que dejan en Access la lista guardada. «Actualizar» no toca Access.

<!-- enlace: op_cuestionario -->
## 5.6 Responder de nuevo el cuestionario

Hace otra vez las preguntas de la instalación sobre qué quiere hacer con la plataforma (página 3, sección 3.4) y aplica las respuestas nuevas:

- cambia los parámetros del sitio que salen de ellas: qué partes del sitio se muestran, la tutoría diaria y su hora, el reparto en grupos y las notas de Tareas;
- reemplaza en la plantilla `configuracion.json`, `escala_notas.json` y los correos de la pregunta y de la corrección de Tests, con los que nace cada semestre nuevo. El sitio guarda la versión anterior en su historial: si había editado esos correos en la plantilla, copie sus cambios antes;
- deja el manual del curso con las secciones de lo que eligió: el enlace lo ofrece para descargar y la terminal lo escribe junto al `.env`.

El semestre activo y los anteriores no cambian. En ellos, la escala y lo que muestra el correo se cambian en Configuración › Semestre › Notas y correo; la forma de corregir (pauta o rúbrica), en Configuración › Tests › Corrección; y el modo de revisión de cada semana, en Configuración › Tests › Preguntas.

En el enlace, pegue el token de Cloudflare y abra «Responder de nuevo el cuestionario». Aparecen marcadas las respuestas de hoy. Cambie las que quiera y haga clic en «Aplicar las respuestas».

En la terminal, desde la carpeta del sistema:

```
python3 instalar.py cuestionario
```

Si la instalación todavía no termina, el comando solo guarda las respuestas en el `.env`, y `python3 instalar.py` las usa al seguir.

<!-- enlace: op_desmontar -->
## 5.7 Desmontar el curso

Elimina los recursos que el instalador creó para este curso en Cloudflare y en Google Cloud. Sirve cuando el curso deja de usar la plataforma o cuando se instaló uno de prueba. Antes de eliminar realiza cuatro pasos, en este orden:

1. Muestra la lista de lo que existe del curso: el sitio, sus aplicaciones de Access, la base de datos, el almacenamiento de los semestres, la alerta de presupuesto y el proyecto de Google Cloud. Busca solo por el código del curso, así que lo de otro curso en la misma cuenta no aparece en la lista ni se toca.
2. Prepara un respaldo con todos los archivos de los semestres y una copia de la base de datos. Si el respaldo falla, se detiene sin borrar nada.
3. Pide escribir el código del curso, con mayúsculas. Si no coincide, no borra nada.
4. Si el proyecto de Google Cloud no tiene el nombre que le pone el instalador (`<curso>-cursos`), puede contener otros recursos además del motor. En ese caso lo pregunta aparte y hay que escribir su id. Con la respuesta por defecto, `dejarlo`, el proyecto queda como está y de él solo se borra la configuración guardada del curso, para que el enlace no siga mostrando un curso sin sitio.

Después borra, en orden: el sitio primero, para que deje de responder; luego Access, la base y el almacenamiento, y al final la alerta y el proyecto. Los recursos de Cloudflare no se pueden recuperar. El proyecto de Google Cloud queda desactivado durante 30 días y en ese plazo se recupera con `gcloud projects undelete <id del proyecto>`; después Google lo elimina automáticamente.

Si algo de Cloudflare no se pudo borrar, la alerta y el proyecto quedan para el próximo intento, y con el proyecto la configuración guardada, así que el enlace sigue encontrando el curso. Desmonte de nuevo: los recursos que ya no existen se omiten.

No elimina la cuenta de facturación, el equipo de Zero Trust (que pueden usar otros cursos), el token de Cloudflare ni la clave de OpenAI. Si ya no los necesita, elimínelos manualmente: el token en Cloudflare, en My Profile › API Tokens, y la clave en la página de claves de OpenAI.

Para ver qué existe del curso sin borrar nada, revise el estado (sección 5.2).

### En el enlace

1. Pegue el token de Cloudflare, abra «Desmontar el curso» y haga clic en «Preparar el desmontaje». El navegador pide confirmar; todavía no se borra nada.
2. Aparecen la lista de lo que se va a borrar y el respaldo, un archivo `.zip` con datos de los alumnos. Haga clic en «Descargar el respaldo» y guárdelo: después de borrar es la única copia. Hasta que lo descargue, «Seguir» queda deshabilitado.
3. Escriba el código del curso y haga clic en «Seguir».
4. Al terminar, haga clic en «Borrar el respaldo de este servicio» para que el servicio no lo guarde más; si no, lo borra a las dos horas. En «Volver a sus cursos», el curso ya no aparece.

### En la terminal

```
python3 instalar.py desmontar
```

El respaldo queda en la carpeta `respaldos/desmontar/` del sistema. Esa carpeta tiene datos de alumnos y se pierde junto con la carpeta de Cloud Shell: si quiere conservarla, descárguela antes de confirmar (en el editor de Cloud Shell, clic derecho sobre la carpeta y «Download»). El archivo `.env` queda en la carpeta; bórrelo si ya no lo usa.

## 5.8 Desde la terminal

Los comandos del instalador corren en Cloud Shell, desde la carpeta del sistema:

```
python3 instalar.py                  # instala, o completa lo que falte
python3 instalar.py actualizar       # trae la versión nueva y vuelve a publicar
python3 instalar.py estado           # qué existe y qué falta, sin cambiar nada
python3 instalar.py credenciales     # cambia la clave del correo, la de OpenAI o el token de Cloudflare
python3 instalar.py acceso           # cambia los correos del equipo que entran al sitio
python3 instalar.py cuestionario     # responde de nuevo qué quiere hacer con la plataforma
python3 instalar.py desmontar        # borra el curso, después de un respaldo
```

### Volver a la carpeta del sistema

1. Entre a `shell.cloud.google.com` con la cuenta dueña del proyecto de Google Cloud del curso, en una ventana privada o en un perfil donde solo esté esa cuenta.
2. Entre a la carpeta. Si instaló con el botón:

   ```
   cd ~/cloudshell_open/proyecto-in5162
   ```

   Si clonó el repositorio manualmente:

   ```
   cd ~/proyecto-in5162
   ```

3. Compruebe que está en la carpeta correcta con `ls .env`. Debe responder `.env`. Si responde `No such file or directory`, está en otra carpeta o no hay carpeta: siga la parte siguiente.

### Sin la carpeta: si instaló con el enlace o la carpeta se perdió

La carpeta del sistema guarda en el archivo `.env` las respuestas del instalador y lo que fue creando. El enlace no deja esa carpeta, y Cloud Shell borra la carpeta personal si no se usa durante 120 días (Google avisa por correo antes). Al curso no le pasa nada: los datos están en Cloudflare y la configuración, en Google Cloud (sección 5.1). Para trabajar desde una carpeta nueva:

1. Abra Cloud Shell con la cuenta dueña del proyecto y descargue el sistema (página 7, sección 7.1).
2. Corra el comando que necesite, por ejemplo `python3 instalar.py estado`. Como el `.env` no tiene el curso, pregunta:

   ```
   === El .env no tiene la configuración del curso
     Si el curso se instaló con el enlace o desde otra carpeta, su configuración está
     guardada en el proyecto de Google Cloud del curso.
   ¿La traigo de ahí? (S/n):
   ```

   Responda `s`. Busca el curso en los proyectos que ve la sesión de Cloud Shell: si encuentra varios, pregunta cuál, y si no encuentra ninguno, pide el id del proyecto.
3. Escribe la configuración en el `.env` de la carpeta. Las claves del motor las trae de Secret Manager cuando un comando las usa. El token de Cloudflare lo pide la primera vez que un comando lo necesita, y desde ahí queda en el `.env`.

Desde ahí sirven todos los comandos de esta página, en esa carpeta.

Si el proyecto no tiene la configuración guardada (el curso se instaló antes de que el instalador la guardara), recupere la instalación con las respuestas de siempre:

1. Corra `python3 instalar.py`. Las claves anteriores no se pueden volver a ver, así que cree otras cuando el instalador las pida, con los enlaces que muestra: contraseña de aplicación (página 2, sección 2.1), clave de OpenAI (2.2) y token de Cloudflare (2.3).
2. Responda el resto con los mismos datos de la instalación original: el mismo código de curso y, cuando pregunte el proyecto de Google Cloud, el id del proyecto original. Si era `abc123-cursos`, basta con Enter; si el instalador le había agregado cuatro caracteres al final, escríbalo completo (está en `console.cloud.google.com`, en el selector de proyectos). La cuenta de Cloudflare la encuentra el token.
3. El instalador encuentra el sitio, la base, el almacenamiento, el motor y Access que ya existen y no los duplica. Genera de nuevo los tokens internos entre el sitio y el motor, publica los dos con ellos y deja guardada la configuración.

Para que Cloud Shell no borre la carpeta, ábralo y corra `python3 instalar.py estado` al menos una vez por semestre.

**No verificado.** Que la Universidad de Chile tenga Cloud Shell habilitado para las cuentas `@uchile.cl`. Si no abre, use el enlace (sección 5.1).

## 5.9 Cada semestre nuevo

No hace falta el enlace ni Cloud Shell. En el sitio, «Configuración», «Nuevo semestre…», escriba el identificador (por ejemplo `2027-2`), haga clic en «Crear y activar» y confirme. El semestre anterior queda guardado y se puede volver a mirar en «Resultados». Después cargue la lista de alumnos y las preguntas como en la página 4.
