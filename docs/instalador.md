# Instalador en la nube (nota para quien mantiene el código)

`instalar.py` monta una copia del sistema para otro curso en las cuentas de Cloudflare y Google Cloud de quien lo corre. Está pensado para Google Cloud Shell, que ya trae `gcloud` con la sesión iniciada, Python 3, Node y git. Esta nota explica cómo está armado; la guía para el profesor está en `docs/guia_instalacion/`.

```
python3 instalar.py                  # instalar (o retomar una instalación a medias)
python3 instalar.py actualizar       # git pull, migraciones, motor y sitio
python3 instalar.py estado           # qué hay y qué falta, sin cambiar nada
python3 instalar.py credenciales     # cambiar la clave del correo, de OpenAI o el token de Cloudflare
python3 instalar.py acceso           # cambiar los correos del equipo que entran al sitio
python3 instalar.py cuestionario     # responder de nuevo qué quiere hacer el profesor
python3 instalar.py --simular        # cualquiera de los anteriores, mostrando lo que haría
```

## Cómo está armado

| Archivo | Qué hace |
|---|---|
| `instalar.py` | Revisa la versión de Python y llama a `instalador.principal.main`. |
| `instalador/comun.py` | `Ejecutor`: único punto por donde pasan los programas (`gcloud`, `npx wrangler`, `node`, `git`, `npm`) y los pedidos HTTP. `Entorno` lee y escribe el `.env`. `Preguntador` hace las preguntas. |
| `instalador/validar.py` | Formato de cada dato y prueba de cada credencial apenas se escribe. |
| `instalador/cloudflare.py` | Subdominio de workers.dev, D1, R2, `wrangler.<curso>.toml`, migraciones, publicación, Access y subida de la plantilla. |
| `instalador/gcp.py` | Lo mismo que `motor/desplegar.ps1`, en Python. |
| `instalador/plantilla.py` | Arma la plantilla de `semestres/_template` con las marcas `«CURSO»`, `«NOMBRE_CURSO»` y `«FIRMA»` llenas. |
| `instalador/cuestionario.py` | El cuestionario sobre qué quiere hacer el profesor, escrito como datos (tipo, límites y cuándo se pregunta), su validación y lo que cada respuesta configura. |
| `instalador/principal.py` | Las preguntas, el orden de los pasos y los seis comandos. |

Como todo pasa por el `Ejecutor`, `--simular` imprime cada comando y cada pedido en vez de hacerlo, y `pruebas/instalador.py` reemplaza `subprocess.run`, `urlopen`, `smtplib.SMTP` e `imaplib.IMAP4_SSL` por dobles. En simulación las consultas también se imprimen: el instalador supone que nada existe y muestra el camino completo.

El estado vive en el `.env` de la raíz, el mismo que usan la app y el motor. Cada paso anota ahí lo que obtuvo (`CLOUDFLARE_D1_ID`, `WEB_URL`, `MOTOR_URL`, `ACCESO_AUD`, etc.), y antes de crear algo pregunta si ya existe. Si una instalación se corta, se vuelve a correr `python3 instalar.py`: las preguntas ya contestadas se saltan y lo creado no se duplica.

## Qué pregunta y cómo lo comprueba

| Dato | Prueba (sin efectos, salvo el token de OpenAI) |
|---|---|
| Código, nombre del curso y firma | Formato. Rechaza `in5162`, que ya está montado a mano. |
| Gmail y contraseña de aplicación | SMTP a `smtp.gmail.com:587`, STARTTLS, login y QUIT; después IMAP a `imap.gmail.com:993` con SSL, login y LOGOUT. No manda ni lee nada. El mensaje dice cuál de los dos falló: un Workspace puede aceptar SMTP con IMAP desactivado. |
| Clave de OpenAI | `POST /v1/chat/completions` al modelo por defecto con `max_completion_tokens: 16`. Un 400 que dice que se alcanzó el tope cuenta como bueno: `gpt-5.4-mini` razona antes de contestar y con tope 1 siempre responde eso, pero OpenAI ya aceptó la clave y el saldo. `GET /v1/models` responde 200 aunque la cuenta no tenga saldo; esta llamada no. Traduce `insufficient_quota` y `billing_not_active`, 401, permisos restringidos, 429, `model_not_found` y 403 a qué hacer. |
| Token de Cloudflare | `GET /user/tokens/verify` (o el de tokens de cuenta, si ya hay una cuenta en el `.env`) antes de buscar la cuenta; después un GET por permiso: Workers Scripts (con `/workers/subdomain`, porque `/workers/scripts` responde 200 con la lista vacía a un token sin el permiso), D1, R2, Access Apps y Access Organizations, todos Edit. Detecta R2 o Zero Trust sin activar. |
| Proyecto de Google Cloud | No se prueba: se crea o se usa el que se escribe (ver abajo). |
| Correos del equipo | Formato. |

Si la prueba no puede concluir (sin red, Cloudflare con un 5xx), pregunta si seguir igual.

## El cuestionario

Después del código, el nombre y la firma, el instalador pregunta qué quiere hacer el profesor con la plataforma (`instalador/cuestionario.py`). Ninguna respuesta es texto libre que interprete la IA: donde hay pocas opciones se elige de una lista, y un número, un porcentaje o una hora se escriben en un campo que se valida ahí mismo. Cada alternativa dice qué hace la plataforma si se elige; la nota de la primera pregunta dice lo que no hace. Todo lo que el instalador le muestra o le pregunta al profesor lo trata de usted, como el manual y esta guía; los correos de la plantilla, que leen los alumnos, siguen en tú (también las frases de `SIN_NOTA` y `SIN_NUMEROS`). La sección 17 de `pruebas/instalador.py` revisa que el cuestionario y «Lo que sigue» no tuteen.

El cuestionario está escrito como datos. Cada `Pregunta` tiene un tipo (`una`, `varias`, `numero`, `porcentaje`, `hora` o `texto`), sus límites (mínimo, máximo, decimales, mayor o menor que otra respuesta, hora en punto) y cuándo se pregunta (`cuando`, según lo ya respondido). Las reglas que cruzan respuestas están en `REGLAS`; los valores por defecto que salen de otras respuestas, en `DEFECTOS`, y los textos que cambian según otras respuestas, en `VARIANTES` (hoy solo la tutoría, que cambia con Tareas; las claves de las opciones no cambian). Una interfaz necesita cuatro funciones: `aplica`, `ficha` (la pregunta como diccionario que se pasa a JSON, con el valor por defecto ya calculado y los textos de `VARIANTES` ya elegidos), `describir` (todas las fichas) y `validar` (el valor normalizado o el error). La terminal (`Preguntador.responder`, en `instalador/comun.py`) no usa nada más, así que una interfaz gráfica puede mostrar el mismo cuestionario sin repetir la lógica. El tipo `texto` está listo, pero hoy ninguna pregunta lo usa.

| Pregunta | Tipo (valor por defecto) | Se pregunta | Qué configura |
|---|---|---|---|
| Qué quiere hacer | varias: Tests por correo, Tareas grupales, Seguir el avance, Analizar las respuestas, Experimento con grupos | siempre | `MODULOS`, `GRUPO_CONTROL_TRATAMIENTO`, qué preguntas siguen, «Lo que sigue» |
| ¿Llevan nota? | una: con nota, sin nota (con nota) | Tests | escala, `correo_muestra`, correos y `MODULOS` (ver abajo) |
| ¿Cómo se corrigen? | una: con pauta, con rúbrica (con pauta) | Tests | `correccion` de `configuracion.json`; `criterio` o `rubricas` en `MODULOS` |
| ¿Quién escribe la rúbrica? | una: la genera la IA y usted la revisa, la escribe usted (la IA) | con rúbrica | «Lo que sigue» |
| Quién decide cuándo sale la corrección | una: apruebo cada una, apruebo las primeras semanas, salen solas | Tests | `revision` de `configuracion.json` |
| Cómo se califica | una: con nota, con porcentaje, con puntaje (nota) | con nota | `escala_notas.json`, con `calificacion` |
| Nota mínima y máxima | número con un decimal (1,0 y 7,0) | con nota o con Tareas | `escala_notas.json`; `NOTA_MIN` y `NOTA_MAX` si hay Tareas |
| Exigencia | porcentaje de 0 a 99 (60) | con nota | `escala_notas.json`: con 0, lineal |
| Nota de aprobación | número entre la mínima y la máxima (la del medio) | con nota y exigencia mayor que 0 | `escala_notas.json` |
| Puntaje máximo | número de 1 a 1000 (10) | con puntaje | `escala_notas.json` |
| Qué números ve el alumno | una: todos, solo puntajes, ninguno (todos) | con nota | `correo_muestra` de `configuracion.json` y la encuesta del correo |
| Tutoría | una: sola una vez al día, cuando la lance, no se usa (cuando la lance) | Tests o Tareas | `TUTORIA_AUTOMATICA`, «Lo que sigue» |
| Hora de la tutoría | hora en punto (18:00) | tutoría diaria | `TUTORIA_HORA` |
| Cuántos grupos | número de 2 a 50 (2) | experimento | `grupos` de `configuracion.json`: «Grupo 1», «Grupo 2»… |

Hay que marcar Tests o Tareas. Seguimiento, análisis y experimento trabajan sobre las respuestas de los tests, así que piden Tests. Con Tareas, la nota mínima y la máxima son también las de Tareas y se validan con los límites del Worker: mínima de 1,0 a 6,9 y máxima hasta 10,0.

La tutoría se pregunta con Tests o con Tareas. Es un solo trabajo (`tests.tutoria`, en `modulos/tests/tutoria.py`): con Tests responde las dudas sobre la corrección y, si Tareas está encendido, también las del feedback de cada tarea; sin Tests responde solo las de Tareas, y el botón para lanzarla a mano está en Tareas › Responder dudas (`web/public/tareas.js`). Por eso la pregunta, el detalle de «Responde cuando yo la lance» y la nota del tope de vueltas cambian según lo marcado (`_tutoria_segun_usos`), igual que el paso de «Lo que sigue». `TUTORIA_AUTOMATICA` y `TUTORIA_HORA` salen igual en los tres casos: el cron del sitio corre la tutoría diaria con o sin Tests.

Cada uso prende módulos del sitio (`MODULOS_DE_USO`). Con Tests se agrega la herramienta de la forma de corregir (`MODULOS_DE_CORRECCION`): `criterio` (Afinar la pauta) con pauta, `rubricas` con rúbrica. Nadie la marca, y en el sitio va con la corrección del semestre aunque `MODULOS` diga otra cosa. Sin nota se agregan `seguimiento` y `analisis`. `MODULOS` lleva los módulos separados por coma y en el orden del sitio (`tests,experimento,criterio`). El sitio muestra solo eso; lo demás se prende después en Configuración › La IA › Parámetros › Módulos activos. Qué oculta cada módulo está en `web/SITIO.md`.

Tests sin nota sirve para estudiar cómo responde un grupo sin calificarlo. Usa el mismo envío y la misma corrección, con otra configuración: el logro de cada respuesta se guarda en porcentaje (escala lineal de 0 a 100, `calificacion: porcentaje`), `correo_muestra` queda en `nada`, el correo de la pregunta no promete una nota (`SIN_NOTA`) y la encuesta del correo de corrección no pide un número del 1 al 7 (`SIN_NUMEROS`, que se aplica también con nota y «ningún número»). Cada persona recibe los comentarios de su corrección: no hay un modo que corrija sin mandar ningún correo.

La corrección queda en `configuracion.json` (`"correccion": "pauta"` o `"rubrica"`) y se cambia en Configuración › Tests › Corrección. Con rúbrica no hay respaldo con la pauta: una instancia con alguna rúbrica sin aprobar no se corrige, y Inicio dice cuál falta. «Quién escribe la rúbrica» cambia solo «Lo que sigue»: generarlas y aprobarlas en Configuración › Tests › Rúbricas, o escribirlas ahí con «Escribir a mano».

`escala_notas.json` guarda en `calificacion` cómo se llama el número en el correo de corrección: «NOTA FINAL: 6,0», «LOGRO: 67 %» o «PUNTAJE: 6,5 / 10» (`modulos/escala.py`, `Escala.etiqueta`).

Las respuestas de antes de este cambio con «Preguntas sin nota» o «Corrección con rúbrica» entre los usos ya no se entienden, y el instalador vuelve a preguntar todo. Lo mismo pasa con un `.env` de solo Tareas de cuando la tutoría se preguntaba solo con Tests: le falta `CUESTIONARIO_TUTORIA`.

Con esos módulos el instalador deja el manual del curso en `manual_<curso>.html`, al lado del `.env` (`guardar_manual` en `instalador/principal.py`; ignorado por git). Lo hace al instalar y al correr `cuestionario`, y no lo escribe con `--simular`. Es el mismo manual que muestra `/ayuda` en el sitio. Para otra combinación: `python -m modulos.manual --modulos tests,tareas --html manual.html` (o `--md`).

Las respuestas quedan en el `.env` como `CUESTIONARIO_USOS`, `CUESTIONARIO_NOTA_MIN`, etc., ya normalizadas (`1.0`, `18:00`); al volver a correr el instalador no se preguntan de nuevo, y una que ya no se entiende obliga a responder todo otra vez. Las de preguntas que dejaron de aplicar se vacían. Se aplican en dos lugares. Los parámetros van a la tabla `parametros` de D1 con `INSERT OR IGNORE`, para que reinstalar no pise lo que el profesor cambió en la página. `configuracion.json`, `escala_notas.json` y los dos correos de Tests (`correo_pregunta.md` y `correo_correccion.md`) van a la plantilla de R2 junto con el resto (`plantilla.archivos(..., reemplazos=...)`, que también les llena las marcas), y de ahí los copia cada semestre nuevo. Los correos van siempre, cambien o no: así, al pasar de sin nota a con nota, el comando `cuestionario` deja el texto de la plantilla. `python3 instalar.py cuestionario` pregunta todo otra vez y, con el curso instalado, aplica las respuestas con `ON CONFLICT ... DO UPDATE` y reemplaza esos cuatro archivos de la plantilla (sin `If-None-Match`: lo que se haya editado a mano en esos archivos de la plantilla queda solo en el historial del sitio). Es la única forma de cambiarlos después de instalar: `instalar` y `actualizar` nunca pisan archivos de la plantilla que ya están en R2, así que en un curso instalado antes del cuestionario responden «ya estaban». Los semestres que ya existen no cambian. Si la respuesta nueva deja fuera Tareas, Tests o la tutoría diaria, lo que se había configurado para ellos (`NOTA_MIN`, `NOTA_MAX`, `TUTORIA_HORA`, los archivos) queda como estaba.

El texto de cada alternativa es lo que el profesor va a esperar del sistema, así que se escribe después de comprobarlo en el código. La sección 17 de `pruebas/instalador.py` prueba cada tipo de pregunta en la terminal, que `describir()` se pase a JSON, las reglas de los usos, que cada escala sea válida para `modulos/escala.py` y dé la nota que dice, que las frases que cambian los correos estén tal cual en la plantilla, que las pestañas y botones del sitio que nombra el cuestionario existan en `web/public/*.js` y que el SQL respete lo que el profesor ya cambió.

## Lo que hace solo y antes era a mano

La meta es que la persona solo cree las cuentas (Gmail con verificación en dos pasos, OpenAI con saldo, Cloudflare, y la consola y la cuenta de facturación de Google Cloud) y corra el instalador.

- **Claves con enlace.** Antes de cada clave el instalador muestra la página donde se crea: `myaccount.google.com/apppasswords`, `platform.openai.com/api-keys` y la de saldo. El token de Cloudflare sale de una plantilla por URL (`validar.enlace_token_cf`): `dash.cloudflare.com/profile/api-tokens?permissionGroupKeys=...&accountId=*&zoneId=all&name=...`, con las claves `workers_scripts`, `d1`, `workers_r2`, `access` y `access_acct` en Edit, y `account_settings` en Read. Las claves se confirmaron el 21/11/2026 contra la página «API token template URLs» de la documentación de Cloudflare. En los tokens de usuario una clave que el panel no reconoce se descarta sin aviso, así que `probar_cloudflare` sigue revisando los cinco permisos. El enlace se vuelve a mostrar si el token no se reconoce o le faltan permisos.
- **Cuenta de Cloudflare.** `GET /accounts?per_page=50` con el token (`validar.cuentas_cf`): con una cuenta la usa, con varias da a elegir y, si la lista viene vacía o la API falla, explica dónde está el Account ID y lo pregunta. Con un token sin «Account Settings: Read» la lista viene vacía (visto con el token de IN5162); por eso el enlace lo pide en Read.
- **Zero Trust.** `POST /accounts/{id}/access/organizations` con `auth_domain` `<curso>.cloudflareaccess.com`, después `<curso>-curso` y uno al azar (`Cloudflare.crear_zero_trust`). Si los tres fallan, lee la organización por si ya existía; si tampoco, da el enlace a `one.dash.cloudflare.com/{id}/` y espera Enter.
- **R2.** No tiene API para activarse (pide aceptar condiciones y a veces un medio de pago): da el enlace a `dash.cloudflare.com/{id}/r2/overview` y espera Enter.
- **Proyecto.** Enter crea `<curso>-cursos` con `gcloud projects create`. El id es único en todo Google: si lo rechaza, propone `<curso, hasta 15>-cursos-<4 hex>`. Un proyecto existente se acepta si `lifecycleState` no es `DELETE_*`.
- **Facturación.** `gcloud billing accounts list --filter=open=true`: sin cuentas da el enlace para crearla y espera; con una la vincula (`billing projects link`); con varias da a elegir. Si `list` falla, no lo toma como «no hay cuentas»: muestra el error y deja escribir el id.
- **Presupuesto.** Habilita `billingbudgets.googleapis.com` y crea «`<CURSO>` motor» sobre el proyecto, en la moneda de la cuenta (`currencyCode`): 1000 CLP, 1 USD o 1 EUR, con avisos al 50 % y al 100 %. Con otra moneda no lo crea. Si sale bien anota `GCP_PRESUPUESTO=si`; si no, la instalación sigue y el resumen final lo recuerda.
- **Región.** No se pregunta: `us-central1`, salvo que el `.env` traiga otra válida en `GCP_REGION`.
- **Node.** Si `node --version` es menor que 22, instala la 22 con el `nvm.sh` de `NVM_DIR`, `~/.nvm` o `/usr/local/nvm`, la deja como `default` y antepone su carpeta al `PATH` del proceso, para que `npx` y wrangler la usen sin abrir otra terminal.
- **Subdominio de workers.dev.** Registra `<curso>-cursos` sin preguntar; solo si Cloudflare lo rechaza pide otro.

## Qué crea, en orden

1. `npm ci` en `web/` si falta `node_modules`.
2. Cloudflare, por API: subdominio de workers.dev si la cuenta no tiene (wrangler no lo registra sin terminal interactiva), base D1 `<curso>` y bucket R2 `<curso>-semestres`.
3. `web/wrangler.<curso>.toml` y `wrangler d1 migrations apply DB --remote` con esa configuración.
4. Los parámetros del cuestionario en la tabla `parametros`, con `INSERT OR IGNORE` (si el profesor ya los cambió, se respetan). `TUTORIA_AUTOMATICA` queda en `false` salvo que el profesor haya elegido que la tutoría responda sola; en ese caso va también `TUTORIA_HORA`. `MODULOS` lleva los módulos que prenden los usos marcados. Con ellos va `NOMBRE_REMITENTE` = «Coordinación <CURSO>», el nombre con que el alumno ve los correos automáticos; no es una respuesta del cuestionario, así que el comando `cuestionario` no lo reemplaza. Se cambia o se borra en Configuración › La IA › Parámetros.
5. Google Cloud, como `desplegar.ps1`: APIs, colas `<curso>-trabajos` (de a 1) y `<curso>-simulaciones` (de a 3), los 5 secretos `<curso>-*`, la cuenta de servicio `<curso>-motor` con permiso sobre cada secreto y cada cola, el repositorio `cloud-run-source-deploy` con su política de limpieza y `gcloud run deploy`. En el primer despliegue hace un `services update` para anotar `MOTOR_URL_PUBLICA`.
6. Access, con `node scripts/acceso.mjs --config wrangler.<curso>.toml <correos>`.
7. `wrangler deploy --config wrangler.<curso>.toml --secrets-file <temporal>`. El archivo temporal lleva `TOKEN_MOTOR` y `TOKEN_WEB`, queda con permisos 600 y se borra al terminar.
8. La plantilla de semestre a R2 por la API del sitio (`PUT /api/motor/archivo/_template/...` con `If-None-Match: *`), con `configuracion.json`, `escala_notas.json` y los dos correos de Tests según el cuestionario. Solo sube lo que falta, así que `actualizar` no pisa los prompts que el curso ya editó.

Al final muestra, sin correrlos, los comandos para quitarle a la cuenta de servicio por defecto (`<número>-compute@developer.gserviceaccount.com`) los roles `secretmanager.secretAccessor` y `cloudtasks.enqueuer`, solo los que de verdad tiene según `gcloud projects get-iam-policy` (si no puede leer la política, muestra los dos). En un proyecto creado por el instalador no tiene ninguno y el párrafo no aparece. No los corre porque no sabe qué más usa esa cuenta en el proyecto.

## Decisiones

**Una configuración de wrangler por curso.** `web/wrangler.toml` sigue siendo la de IN5162. El instalador genera `web/wrangler.<curso>.toml` copiándola y cambiando ocho valores (`name`, `database_name`, `database_id`, `bucket_name`, `CURSO`, `ACCESO_EQUIPO`, `ACCESO_AUD`, `MOTOR_URL`). Git ignora esos archivos, así que `git pull` en Cloud Shell no choca. Si alguien cambia la forma de `wrangler.toml` y una de esas claves deja de aparecer exactamente una vez, el instalador falla y lo dice. Si el archivo ya existe, `database_id`, `ACCESO_EQUIPO` y `ACCESO_AUD` no se pisan: cuando el `.env` no los tiene, se conservan los del archivo y vuelven al `.env`; cuando dice otra cosa, el instalador se detiene y nombra el valor. El cron, `migrations_dir` y `ACCESO = "cloudflare"` se heredan.

**API de Cloudflare para los recursos y wrangler para lo demás.** Con la API se puede preguntar si algo existe sin crearlo y leer los errores por código. Algo cuenta como ausente solo si una respuesta exitosa no lo trae, o con el «no existe» propio del recurso (404 o 10006 en R2, 10007 en el subdominio). Un 5xx o un permiso que falta detiene el instalador, para que no cree un duplicado; en `estado` se muestra como «?». Wrangler queda para las migraciones y la publicación, que es donde aporta. Nunca se usa `wrangler login`: todo va con `CLOUDFLARE_API_TOKEN`.

**`acceso.mjs` ya no cae en IN5162.** Antes, sin `WEB_URL` ni cuenta en el `.env`, usaba la dirección y el account ID de IN5162. Ahora exige `WEB_URL`, toma la cuenta de `CLOUDFLARE_ACCOUNT_ID` o, si el token alcanza una sola cuenta, de `GET /accounts`, y acepta `--config`. El `.env` de IN5162 no tiene `CLOUDFLARE_ACCOUNT_ID`; conviene agregarlo antes de volver a correr `acceso.mjs`.

**Marcas en la plantilla.** `semestres/_template` ya no nombra a IN5162. Los prompts y correos llevan `«CURSO»`, `«NOMBRE_CURSO»` y `«FIRMA»`. Los correos los manda el sistema, así que `FIRMA` es opcional: sin ella firman «Equipo» y el código del curso (`firma_por_defecto`), y no el nombre de una persona. El repositorio queda con las marcas, y las llena una sola función (`llenar_marcas`, en `modulos/semestre/gestion.py`) en los tres lugares donde se copia la plantilla: `instalar.py` al subirla al sitio, `semestre.crear()` en la app del PC y `modulos.web.subir --archivos`. Si falta un dato, no se copia nada. En los archivos con HTML (los correos y prompts de `tests_semanales`) el valor va escapado, así que un `&` en el nombre del curso se ve bien en el correo. Las llaves `{...}` de los correos son de `str.format`: un nombre con llaves se rechaza al preguntarlo y al llenar la plantilla. El ejemplo de alumnos quedó en `semestres/_template/alumnos.example.csv` con las columnas que lee el código (`Nombre,Correo`).

Para IN5162 cambian dos cosas. Crear un semestre desde la app del PC pide ahora `NOMBRE_CURSO` en el `.env` (`FIRMA` es opcional). Y `subir --archivos --forzar` reemplazaría la plantilla que IN5162 tiene en R2, con su texto de siempre, por la neutra llena con esos datos; sin `--forzar` no la toca.

**`TUTORIA_AUTOMATICA` y `TUTORIA_HORA`.** Si `TUTORIA_AUTOMATICA` no existe, la tutoría corre como siempre, así IN5162 no cambia. Los cursos nuevos parten con `false`, salvo que el profesor elija en el cuestionario que responda sola. `TUTORIA_HORA` es la hora de Santiago, en punto (`18:00`); sin el parámetro, las 18:00. El cron de `wrangler.toml` corre cada hora en UTC y `programado()` deja pasar solo la hora elegida, así que el cambio de horario de Chile no la mueve. El día del cambio, Chile repite o salta una hora cerca de la medianoche: con 23:00 la tutoría puede correr dos veces ese día, y con 00:00, ninguna. El mismo cron encola los trabajos programados que esperaban en D1, ahora cada hora en vez de dos veces al día. Los dos parámetros se cambian en Configuración › La IA › Parámetros. Los leen `programado()` en `web/src/index.ts` (que valida la hora con `horaEnPunto`) y la lista de parámetros del motor y de `modulos/config.py`, para que la prueba de coherencia entre ambos siga pasando.

**`MODULOS`.** El sitio muestra todo si el parámetro no existe o está vacío, así que IN5162 y los cursos instalados antes no cambian hasta que alguien lo fije: con las casillas de Parámetros o con `python3 instalar.py cuestionario` (`actualizar` no toca los parámetros). Ocultar no borra datos ni archivos y no cambia lo que hacen los trabajos. Por eso un interruptor encendido sigue a la vista aunque su módulo esté apagado: la tutoría manda correos y el reparto en grupos sigue corriendo, y hay que poder apagarlos. Los ids son los módulos que prenden los usos del cuestionario (`MODULOS_DE_USO`), y la misma lista está en `web/public/modulos.js` y en el Worker (que valida nombres conocidos y sin repetir); `pruebas/web.py` revisa que coincidan. Un curso que guardó una lista no ve los módulos que se agreguen después hasta prenderlos.

**Cambiar credenciales.** La página de Parámetros decía que bastaba editar el `.env`, pero el motor lee los secretos de Secret Manager. `python3 instalar.py credenciales` prueba la clave nueva, crea una versión del secreto, destruye la anterior y saca una revisión nueva del motor sin reconstruirlo.

**Cambiar quién entra.** Antes había que editar `ACCESO_CORREOS` en el `.env` y correr `instalar` completo, que además reconstruía el motor. `python3 instalar.py acceso` pide la lista (con la actual por defecto), corre `acceso.mjs` con ella y solo entonces guarda `ACCESO_CORREOS`: si `acceso.mjs` falla, el `.env` queda como estaba. La política nueva rige en Access sin publicar el sitio; el sitio se publica de nuevo solo si cambiaron `ACCESO_EQUIPO` o `ACCESO_AUD`, con los que el Worker verifica la sesión.

**`estado`.** Las filas del motor (`GET /salud`) y de la plantilla muestran el código HTTP. Si no es 200, agregan un extracto del cuerpo de hasta 100 caracteres, sin etiquetas, estilos ni scripts, para que una página de error de Google se lea en una línea. `INSTALADO` se arma sin repetidos, porque `WEB_TOKEN` y `TOKEN_WEB` también vienen en `gcp.SECRETOS`.

**`desmontar`.** Borra solo lo del curso del `.env`, buscándolo por los nombres que deja el instalador: Worker `<curso>`, apps de Access cuyo dominio es el host de `WEB_URL` o empieza con él seguido de `/`, D1 `<curso>`, R2 `<curso>-semestres`, la alerta «<CURSO> motor» cuyo filtro es el número de ese proyecto, y el proyecto. Varios cursos pueden compartir la cuenta de Cloudflare y el equipo de Access (PRUEBA1 compartía los de IN5162), por eso el filtro es exacto y no por prefijo. Antes de pedir la confirmación respalda el bucket por la API (los objetos tal cual, con `pedir(..., crudo=True)`) y exporta la base con `wrangler d1 export`; si algo falla, no borra. El orden es Worker, Access, D1, R2 (vaciado objeto por objeto), alerta y proyecto. Un proyecto que no empieza con `<curso>-cursos` se confirma aparte escribiendo su id, porque el profesor pudo haber dado uno propio con otras cosas. Se niega con el curso de `web/wrangler.toml` (IN5162). Pruebas: `pruebas/desmontar.py`.

**`desplegar.ps1` sigue igual.** IN5162 lo puede seguir usando. La sección 7 de `pruebas/instalador.py` compara ambos: variables de entorno, secretos, colas y recursos de Cloud Run.

## Migraciones de la base

`web/schema.sql` pasó a ser `web/migrations/0001_inicial.sql` y `wrangler.toml` declara `migrations_dir = "migrations"`. Wrangler anota cada archivo aplicado en la tabla `d1_migrations` de la base.

Para cambiar la base se agrega `web/migrations/0002_<que>.sql`; los archivos ya publicados no se editan. `python3 instalar.py actualizar` aplica lo pendiente en cada curso. En local: `npm run db:local`.

IN5162 se creó con `schema.sql`, antes de las migraciones, y su base no tiene `d1_migrations`. Hay que marcarla una sola vez como que ya tiene la 0001. Antes, comprobar que `ediciones` tiene la columna `detalle` (la 0001 la incluye):

```
cd web
npx wrangler d1 execute in5162 --remote --command "PRAGMA table_info(ediciones)"
npx wrangler d1 execute in5162 --remote --command "CREATE TABLE IF NOT EXISTS d1_migrations(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL); INSERT OR IGNORE INTO d1_migrations (name) VALUES ('0001_inicial.sql');"
npx wrangler d1 migrations list in5162 --remote
```

El último comando debe responder que no hay migraciones pendientes. Si se olvida este paso, aplicar la 0001 sobre IN5162 tampoco rompe nada: todas sus sentencias son `CREATE ... IF NOT EXISTS`. La tabla `d1_migrations` es la que crea wrangler 4.136; se probó contra una base local construida con el `schema.sql` antiguo.

## Pruebas

`pruebas/instalador.py` (en `pruebas/todas.py`) corre sin red ni nube y con nombres inventados. Cubre la validación de cada credencial, que volver a correr no cree lo que existe, el recorrido completo con `--simular`, `actualizar`, `estado`, `credenciales`, `acceso` (con y sin cambio de AUD, y con `acceso.mjs` fallando), el cuestionario, la configuración por curso, la plantilla y la coherencia con `desplegar.ps1`. `web/scripts/probar-programado.mjs`, que corre desde `pruebas/web.py`, prueba el interruptor y la hora de la tutoría, y `web/scripts/probar-modulos.mjs`, qué se ve con cada combinación de `MODULOS`.

## Probado el 21/11/2026 con las cuentas de IN5162

Se instaló un curso de prueba, PRUEBA1, en las cuentas de in5162@uchile.cl, como si fueran nuevas, desde una copia del repositorio y con las preguntas respondidas por un guion. Lo que se probó y lo que cambió:

- **Correo.** El inicio de sesión SMTP e IMAP con la contraseña de aplicación real funciona.
- **OpenAI.** `gpt-5.4-mini` con `max_completion_tokens: 1` responde 400 («max_tokens or model output limit was reached»): razona antes de contestar. Ahora se piden 16 y ese 400 cuenta como clave buena.
- **Token de Cloudflare.** Con el token que ya tenía IN5162: `GET /accounts` responde bien con la lista vacía (le falta Account Settings: Read, que ahora pide el enlace) y `GET /workers/scripts` responde 200 vacío sin el permiso, así que el permiso de Workers se prueba con `/workers/subdomain`. Ese token no tiene D1 ni R2, y el instalador lo dijo.
- **Proyecto y facturación.** `gcloud projects create prueba1-cursos` quedó en la organización de uchile.cl, activo, y se vinculó a la cuenta de facturación. Las APIs de facturación devolvieron un 429 `RESOURCE_EXHAUSTED` de la cuota compartida de gcloud, y en el proyecto recién creado `USER_PROJECT_DENIED` durante cerca de un minuto, mientras rige el rol de dueño. `Ejecutor.correr` reintenta esos errores a los 20, 40 y 60 segundos; con eso se creó la alerta «PRUEBA1 motor» de 1000 CLP.
- **Motor.** El despliegue completo en el proyecto nuevo funcionó: APIs, colas, secretos, la cuenta de servicio (la espera de 15 segundos bastó), los permisos antes del primer `run deploy`, Artifact Registry con su política de limpieza, la construcción con la cuenta por defecto y `MOTOR_URL_PUBLICA`. La organización de uchile.cl acepta `--allow-unauthenticated`: `GET /salud` responde 200 sin sesión.
- **Mensajes.** Un error de gcloud se muestra con su línea `ERROR:` y no con la cola del YAML. gcloud en Windows escribía «facturaci?n» hasta que se le pasó `PYTHONIOENCODING=utf-8`.

La parte de Cloudflare (subdominio, D1, R2, Zero Trust, Access, publicación y plantilla) no se alcanzó a probar: necesita un token creado con el enlace del instalador, y crearlo requiere entrar al panel con la cuenta.

## Lo que no se probó contra servicios reales

- Qué Node trae Cloud Shell y dónde deja nvm (wrangler 4.136 exige 22). Si la instalación con nvm falla, el instalador pide `nvm install 22 && nvm use 22`. La prueba del 21/11 corrió en Windows.
- El enlace del token abierto en el panel real: que aparezcan las seis filas marcadas.
- Los GET que prueban los permisos con un token creado desde el enlace, los tokens de cuenta, y el `GET /accounts` con Account Settings: Read (aquí y en `acceso.mjs`).
- El `POST /access/organizations` en una cuenta nueva, sin haber elegido el plan Free en el panel. La cuenta de IN5162 ya tiene Zero Trust.
- El registro del subdominio de workers.dev por API. La cuenta de IN5162 ya tiene uno.
- `gcloud projects create` con una cuenta sin organización (condiciones del servicio, cuota de proyectos) y `billing projects describe` sin el rol de facturación.
- Otra organización con *Domain Restricted Sharing*, que impediría `--allow-unauthenticated`.
- Qué código devuelve OpenAI con una cuenta sin saldo (se espera `insufficient_quota` con 429).
- `acceso` contra Cloudflare: que `acceso.mjs` conserve el AUD al actualizar la aplicación, y cuánto sigue entrando alguien que sale de la lista con la sesión abierta (la aplicación tiene `session_duration: "24h"`).
- El `PUT` de la plantilla contra un sitio recién publicado (se reintenta seis veces cada 20 segundos mientras Access y el Worker se propagan), y con él los archivos del cuestionario.
- El cuestionario y el comando `cuestionario` contra un sitio real: hasta ahora, solo en simulación y en las pruebas.
- La política de limpieza de Artifact Registry compartida por varios servicios del mismo proyecto.
