# 2. Cuentas y claves

Antes de instalar se crean cuatro cuentas, todas con el correo del curso. Las claves se crean después, durante la instalación: el instalador muestra en cada paso el enlace directo a la página donde se crea esa clave. Las secciones «Durante la instalación» de esta página explican esos pasos con más detalle. Sirven para consultarlas mientras corre el instalador, o para cambiar una clave más adelante (página 5).

Trabaja en una ventana privada del navegador (en Chrome, Ctrl+Shift+N) o en un perfil donde solo esté abierta la cuenta del curso: así ninguna página toma por error tu cuenta personal. Deja esa ventana abierta para la página 3.

## 2.1 El correo del curso

### Crear la cuenta

Si el curso ya tiene un Gmail propio, salta a la sección siguiente.

1. Entra a `accounts.google.com/signup`.
2. Crea la cuenta, por ejemplo `curso.abc123@gmail.com`. Google pide un número de teléfono.
3. Deja la sesión abierta en esta ventana.

### Activar la verificación en dos pasos

Gmail solo entrega contraseñas de aplicación a cuentas con verificación en dos pasos.

1. Entra a `myaccount.google.com` con la cuenta del curso.
2. Abre la sección de seguridad y luego «Verificación en dos pasos».
3. Actívala y sigue los pasos: Google manda un código al teléfono y pide escribirlo.
4. Al terminar, la página indica que la verificación en dos pasos está activada.

### Durante la instalación: la contraseña de aplicación

El sistema entra al correo con una contraseña de aplicación, no con la contraseña de la cuenta. El instalador la pide y muestra el enlace.

1. Entra a `myaccount.google.com/apppasswords`. Google puede pedir de nuevo la contraseña de la cuenta.
2. En «Nombre de la app» escribe `Curso ABC123` y haz clic en «Crear».
3. Google muestra una contraseña de 16 letras en cuatro grupos, por ejemplo `abcd efgh ijkl mnop`. Pégala en el instalador. Los espacios no importan: el instalador los quita.
4. Haz clic en «Listo». Google no vuelve a mostrar esa contraseña; si la pierdes, crea otra y borra la anterior desde la misma página.

Si `myaccount.google.com/apppasswords` dice que la opción no está disponible para tu cuenta, hay dos causas posibles: la verificación en dos pasos no quedó activada (vuelve a la sección anterior), o la cuenta pertenece a una organización, como una universidad, que desactivó las contraseñas de aplicación. En el segundo caso usa una cuenta @gmail.com. Lo mismo vale si la organización desactivó IMAP, el acceso con que el sistema lee las respuestas de los alumnos: el instalador lo prueba en la página 3.

Google anula todas las contraseñas de aplicación cuando se cambia la contraseña de la cuenta. Si algún día la cambias, crea una contraseña de aplicación nueva y cárgala como dice la página 5.

## 2.2 OpenAI

### Crear la cuenta y cargar saldo

1. Entra a `platform.openai.com` y crea una cuenta con el correo del curso («Sign up»; sirve «Continue with Google»). OpenAI puede pedir un teléfono.
2. Abre «Settings» (el engranaje, arriba a la derecha) y luego «Billing».
3. Haz clic en «Add payment details», ingresa la tarjeta y elige el monto inicial del saldo.
4. Deja apagada la recarga automática («auto recharge»). Con el saldo prepagado y sin recarga, el gasto nunca pasa de lo que cargaste. Cuando el saldo se acaba, las correcciones fallan hasta que cargues más.

El instalador prueba la clave con una respuesta corta del modelo, así que la cuenta necesita saldo antes de la página 3: si está en cero, la prueba falla y el instalador espera a que lo cargues.

### Durante la instalación: la clave

1. Entra a `platform.openai.com/api-keys`.
2. Haz clic en «Create new secret key».
3. En «Name» escribe `ABC123 curso`. Deja «Project» en el proyecto por defecto y «Permissions» en «All».
4. Haz clic en «Create secret key» y luego en «Copy». La clave empieza con `sk-`. OpenAI no la vuelve a mostrar: pégala de inmediato en el instalador.

## 2.3 Cloudflare

Los rótulos de Cloudflare van en inglés, el idioma por defecto de su panel.

### Crear la cuenta

1. Entra a `dash.cloudflare.com/sign-up` y crea la cuenta con el correo del curso.
2. Abre el correo de Cloudflare que llega al Gmail del curso y confirma la dirección.
3. Si el panel ofrece agregar un dominio o un sitio, sáltalo. El sistema usa una dirección gratuita de workers.dev.

Nada más por ahora. El instalador encuentra solo el Account ID de la cuenta, activa Zero Trust y crea el sitio, la base de datos y el almacenamiento.

### Durante la instalación: el token

El instalador usa un token de la API para crear y publicar el sitio. Muestra un enlace largo que empieza con `https://dash.cloudflare.com/profile/api-tokens?permissionGroupKeys=`. Ese enlace abre el formulario «Create Token» con los permisos ya marcados.

1. Abre el enlace en la ventana donde está la sesión de Cloudflare del curso. En Cloud Shell, mantén presionada la tecla Ctrl y haz clic en el enlace.
2. Revisa que en «Permissions» haya estas seis filas:

   | Primera lista | Segunda lista | Tercera lista |
   |---|---|---|
   | Account | Workers Scripts | Edit |
   | Account | D1 | Edit |
   | Account | Workers R2 Storage | Edit |
   | Account | Access: Apps and Policies | Edit |
   | Account | Access: Organizations, Identity Providers, and Groups | Edit |
   | Account | Account Settings | Read |

   Las cinco primeras son las que usa el instalador para crear el sitio. La sexta, de solo lectura, le permite encontrar la cuenta sin preguntar el Account ID.
3. Baja hasta el final y haz clic en «Continue to summary», luego en «Create Token».
4. Copia el token y pégalo en el instalador. Cloudflare no lo vuelve a mostrar.

Las claves de los permisos del enlace están confirmadas en la documentación de Cloudflare. Si aun así el formulario se abre sin alguna fila, agrégala a mano: haz clic en «+ Add more» y elige «Account» en la primera lista, el permiso en la segunda y «Edit» (o «Read» para Account Settings) en la tercera. Si el formulario se abre vacío, ve a «Create Token», haz clic en «Get started» de «Custom token» al final de la lista de plantillas y arma las seis filas; en «Account Resources» deja «Include» y la cuenta del curso. El instalador revisa uno por uno los cinco permisos de edición y dice cuál falta.

### Durante la instalación: Zero Trust y R2

Zero Trust es la parte de Cloudflare que da Access, el control de quién entra al sitio. R2 es el almacenamiento donde quedan los archivos de cada semestre. Los dos se activan una vez por cuenta.

El instalador intenta activar Zero Trust solo. Si lo logra, muestra `+ Zero Trust activado: el equipo inicia sesión en abc123.cloudflareaccess.com`. Si no puede, muestra un enlace a `one.dash.cloudflare.com` y espera:

1. Abre el enlace.
2. Elige el nombre del equipo («team name»), por ejemplo `abc123-curso`. Ese nombre forma la dirección donde el equipo docente inicia sesión: `abc123-curso.cloudflareaccess.com`.
3. Elige el plan «Free» (hasta 50 personas). Cloudflare puede pedir un medio de pago aunque el plan cueste 0.
4. No configures nada más. Vuelve a la terminal y presiona Enter.

R2 no se puede activar desde el instalador, porque pide aceptar condiciones y a veces un medio de pago. Si falta, el instalador muestra un enlace a `dash.cloudflare.com/<tu Account ID>/r2/overview` y espera:

1. Abre el enlace.
2. Sigue el paso que ofrece el panel para activar R2 con el plan gratuito (10 GB). Cloudflare puede pedir una tarjeta o PayPal aunque el plan no cobre.
3. No crees ningún bucket: lo crea el instalador. Vuelve a la terminal y presiona Enter.

## 2.4 Google Cloud

### Entrar a la consola

1. En la misma ventana del correo del curso, entra a `console.cloud.google.com`.
2. La primera vez, Google pide elegir el país y aceptar las condiciones del servicio. Acéptalas y continúa.

### Crear la cuenta de facturación

Google Cloud pide una cuenta de facturación con tarjeta para publicar el motor, aunque el uso de un curso quede dentro de la capa gratuita. Es lo único de Google Cloud que se hace en el navegador: el proyecto, su vínculo con la facturación y la alerta de presupuesto los crea el instalador.

1. Entra a `console.cloud.google.com/billing/create`.
2. Sigue los pasos: Google pide el país, los datos de facturación y la tarjeta.
3. Al terminar, la página «Facturación» muestra la cuenta nueva.

Si Google ofrece una prueba gratuita con crédito por tiempo limitado, al terminar la prueba hay que activar la cuenta completa (pasarla a cuenta pagada). Google detiene los recursos de las cuentas que no lo hacen, y con ellos el motor. Mientras el uso siga dentro de la capa gratuita, la cuenta pagada no cobra.

Si te saltas esta sección, el instalador la pide en la página 3 con el enlace, y espera a que la crees.

## Antes de pasar a la página 3

Revisa que estén listas:

- la cuenta de Gmail del curso, con la verificación en dos pasos activada;
- la cuenta de OpenAI, con saldo y sin recarga automática;
- la cuenta de Cloudflare, con el correo confirmado;
- la consola de Google Cloud, con las condiciones aceptadas y la cuenta de facturación creada.

Deja abierta la ventana del navegador con la sesión del curso en las cuatro. No hace falta anotar nada: el instalador pide cada dato en su momento.
